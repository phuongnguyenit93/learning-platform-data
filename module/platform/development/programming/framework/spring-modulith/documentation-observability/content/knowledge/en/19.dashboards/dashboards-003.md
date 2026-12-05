# Dashboard by Module Identifier

> **Chapter:** Dashboard  
> **Context:** Spring Modulith Documentation & Observability — building per-application-module dashboards to inspect invocation frequency, latency, errors, and domain event publications in a Spring Boot application.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **module.identifier** is the central dimension when observing a Spring Modulith application.
2. Distinguish the module entry Timer from event publication counters.
3. Enable metrics for module invocations, configure Prometheus scraping, and inspect metrics with Actuator.
4. Write PromQL queries to compare throughput, p95 latency, error ratio, and event publication rate by module.
5. Build a Grafana dashboard with variables to select module, environment, and application.
6. Choose operationally meaningful panels and alerts, avoiding false alarms when a module has no traffic.
7. Control cardinality and recognize when to use traces instead of metrics.
8. Cross-check the runtime dashboard with the module graph to verify architecture and actual behavior.

## 2. Why Does a Dashboard Need a Per-Module Dimension?

In a Spring Modulith application, each application module is responsible for a business domain slice. A single request may traverse multiple modules:

~~~mermaid
flowchart LR
    Client["Client"] --> API["HTTP API"]
    API --> Orders["orders"]
    Orders --> Inventory["inventory"]
    Orders --> Payments["payments"]
    Orders --> Events["Domain events"]
    Events --> Notifications["notifications"]
~~~

Dashboards that only aggregate across the whole application often obscure localized issues. For example:

- Overall service latency looks stable, yet the `payments` module starts slowing down.
- Request volume stays constant, yet the `inventory` module receives more invocations due to a retry flow.
- The `orders` module emits events normally, yet `notifications` fails while handling events.
- One module has a high error rate while the remaining modules remain healthy.

**module.identifier** lets you group data by the stable technical identifier of an application module. From there, the dashboard answers:

| Operational Question | Suitable Panel |
| --- | --- |
| Which module is receiving the most invocations? | Invocation rate by module |
| Which module is processing slowly? | p95/p99 latency by module |
| Where are errors concentrated? | Error ratio by module |
| Which module is emitting the most domain events? | Event publication rate by module/type |
| When did the change begin? | Time series by module and deployment |

## 3. Using Module Identifier as the Primary Dimension

Spring Modulith observes calls entering Spring components that belong to an application module's API. For module entry observations, the default metadata includes:

| Key | Cardinality | Meaning | Usage on Dashboard |
| --- | --- | --- | --- |
| **module.identifier** | Low | Technical identifier of the module | **Primary dimension** |
| **module.name** | Low | Display name of the module | Human-readable label or selector variable |
| **module.invocation-type** | Low | Invocation type, e.g., bean or event listener | Secondary filter/grouping |
| **module.method** | High | Method called on the module | Used for investigation in traces |

Under current Spring Modulith conventions, `module.identifier`, `module.name`, and `module.invocation-type` are low-cardinality keys; `module.method` is a high-cardinality key. Therefore, method metadata can be useful on spans, but should not become a metric label.

**Use `module.identifier` as the primary grouping key**, because it is the module's technical identifier. `module.name` is suitable for display. If a display name changes, the dashboard can still group reliably by the stable identifier.

Do not use `orderId`, `customerId`, `requestId`, `traceId`, or dynamic method names as metric labels. Every new value can create a new time series, increasing memory usage, ingestion cost, and query difficulty.

## 4. Two Metric Groups Needed on the Dashboard

A per-module dashboard should separate two types of signals.

### 4.1. Module Invocation Timer

The module entry observation has the default name **module.invocations**. When `DefaultMeterObservationHandler` is registered on `ObservationRegistry` (Spring Boot registers this handler automatically in its default metrics configuration), a completed observation is turned into a Timer:

- Meter name: **module.invocations**.
- Measures the number of completed observations and execution duration.
- Tags include low-cardinality key-values and the **error** tag.
- With the default module entry convention, the useful dimensions are **module.identifier**, **module.name**, and **module.invocation-type**.
- **module.method** is high-cardinality and therefore not used as a default Timer tag.

The Timer is suitable for building throughput, latency, and error ratio panels per module. It measures the duration of instrumented module entry operations, not the total time of every internal method inside the module.

### 4.2. Domain Event Publication Counters

Spring Modulith provides two counters for event publication:

| Meter | Meaning | Key Tags |
| --- | --- | --- |
| **module.events.published** | Aggregated count of published domain events | `module.event.type`, `module.identifier`, `module.name` |
| **module.events.published.$moduleIdentifier.$simpleEventTypeName** | Individual counter for a single event type | `module.identifier`, `module.name` |

This group shows which modules are emitting domain events and which types are emitted. Publication counters do not prove that listeners processed successfully or completed. To observe listeners, inspect the corresponding module entry invocation/span and the Event Publication Registry when publication status tracking is needed.

Do not mix event publication counts with module invocation counts in the same metric quantity: a single publication can trigger zero, one, or multiple listeners depending on application structure.

## 5. Dependencies and Metrics Configuration

### 5.1. Adding Spring Modulith Insight and the Prometheus Registry

With a compatible project BOM, you can use the Spring Modulith Insight starter to obtain Actuator module metadata and observability support:

~~~xml
<!-- pom.xml: version managed by Spring Modulith BOM -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>

<!-- Export Micrometer metrics in Prometheus format -->
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

The Insight starter includes Spring Modulith's Actuator and observability support; an appropriate registry/exporter is still needed to ship metrics to the monitoring system. If you do not use the Insight starter, explicitly declare the required Actuator and Modulith observability dependencies separately.

### 5.2. Exposing Endpoints and Enabling Histograms for Module Invocations

Example monitoring profile configuration:

~~~yaml
spring:
  application:
    name: shop-service

management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus,modulith"

  metrics:
    tags:
      application: shop-service
      environment: local
    distribution:
      percentiles-histogram:
        module.invocations: true
~~~

Explanation:

- `spring.application.name` sets the application name; the `application` tag helps filter multiple applications sharing Prometheus.
- `environment` is a common tag with a bounded value set such as `local`, `staging`, `production`.
- `metrics` enables inspecting meters at `/actuator/metrics`.
- `prometheus` provides the scrape exposition format at `/actuator/prometheus`.
- `modulith` exposes application module metadata at `/actuator/modulith`.
- `percentiles-histogram.module.invocations` enables histograms so Prometheus can compute aggregated percentiles from buckets.

Only enable histograms when the dashboard needs p95/p99 or SLO buckets; histograms generate additional series per label combination. Without histograms, the Timer still provides count and sum to compute throughput/average, but classic histogram p95 queries will have no bucket data.

Actuator endpoints should not be exposed publicly without authentication. Only expose the endpoints you need and restrict access via network controls, authentication/authorization, and environment governance policies.

## 6. Prometheus Scraping Metrics from Spring Boot

Prometheus typically scrapes each application instance via `/actuator/prometheus`.

~~~yaml
# prometheus.yml — example for a test environment
scrape_configs:
  - job_name: "spring-modulith"
    metrics_path: "/actuator/prometheus"
    scrape_interval: 15s
    static_configs:
      - targets:
          - "shop-service:8080"
~~~

In Kubernetes or autoscaling environments, use service discovery/relabeling instead of a static target list. Ensure Prometheus can reach the management port/path and has credentials/TLS if endpoints are protected.

Meter names in Micrometer and series names in Prometheus can differ due to naming conventions. For example, the `module.invocations` meter may be normalized to:

~~~text
module_invocations_seconds_count
module_invocations_seconds_sum
module_invocations_seconds_bucket
~~~

These are the expected series names for a Prometheus Timer using seconds and classic histograms; verify actual output at `/actuator/prometheus` before building the dashboard.

## 7. Verifying Metrics with Actuator Before Creating Panels

First list the available meters:

~~~bash
curl -i http://localhost:8080/actuator/metrics
~~~

Then inspect the module invocation Timer:

~~~bash
curl -i http://localhost:8080/actuator/metrics/module.invocations
~~~

Filter by module:

~~~bash
curl -i "http://localhost:8080/actuator/metrics/module.invocations?tag=module.identifier:orders"
~~~

If you need to filter by invocation type and the meter actually carries this tag:

~~~bash
curl -i "http://localhost:8080/actuator/metrics/module.invocations?tag=module.identifier:payments&tag=module.invocation-type:bean"
~~~

Actuator uses the original meter name (`module.invocations`), not the Prometheus-normalized name (`module_invocations_seconds_count`). The `tag=KEY:VALUE` parameter lets you filter by tags listed in `availableTags`.

Inspect the event publication counter:

~~~bash
curl -i http://localhost:8080/actuator/metrics/module.events.published
~~~

If a meter is missing, check whether the application has actually executed a module API or published a domain event, whether Insight/observability runtime dependencies are installed, whether the metrics registry is active, and whether the endpoint is exposed.

## 8. Per-Module Dashboard Layout

A useful dashboard should progress from overview status to detail:

| Row | Panel | Visualization | Question |
| --- | --- | --- | --- |
| 1 | Invocation rate by module | Time series | Which module is receiving the most operations? |
| 1 | p95 latency by module | Time series | Which module is slow? |
| 1 | Error ratio by module | Time series / stat | Where are errors concentrated? |
| 2 | Invocation volume by module | Bar chart | Compare load across modules |
| 2 | Event publication rate | Time series | Which modules are emitting events? |
| 2 | Event type by producer module | Bar/table | Which event types are spiking abnormally? |
| 3 | Invocation type split | Stacked time series | Is load coming from beans or event listeners? |
| 3 | JVM / executor / datasource context | Time series | Are there underlying resource signs causing slowness? |

Place selector variables for `application`, `environment`, and `module` at the top of the dashboard. When an operator selects a module, related panels update together to reflect that choice.

~~~mermaid
flowchart TB
    Variables["Dashboard variables<br/>application / environment / module"]
    Variables --> A["Invocation rate"]
    Variables --> B["p95 latency"]
    Variables --> C["Error ratio"]
    Variables --> D["Event publication rate"]
    Variables --> E["Invocation type split"]
    A --> F["Select anomalous module"]
    B --> F
    C --> F
    D --> F
    E --> F
    F --> G["Open trace or log to investigate"]
~~~

Do not try to turn the metrics dashboard into a dynamic module graph by extracting every tag from metrics. The module graph is architectural data; the metrics dashboard is runtime data. You can place a link to `/actuator/modulith` or the graph documentation next to the dashboard to cross-reference both views.

## 9. PromQL: Invocation Rate by Module

The Prometheus Timer provides `_count` to count completed observations. Use `rate()` to calculate the rate over a time window:

~~~promql
sum by (module_identifier) (
  rate(module_invocations_seconds_count[$__rate_interval])
)
~~~

If filtering for a specific application/environment with common tags:

~~~promql
sum by (module_identifier) (
  rate(module_invocations_seconds_count{
    application="$application",
    environment="$environment",
    module_identifier=~"$module"
  }[$__rate_interval])
)
~~~

In Grafana:

- `$__rate_interval` automatically picks a window suited to the scrape interval and dashboard time range.
- `=~"$module"` allows multi-value or `All` variables using regular expressions.
- Omit the `application`/`environment` selectors if your registry does not attach those common tags.
- `sum by (module_identifier)` merges instances of the same module, preventing each replica from rendering as a separate line.

The resulting unit is invocations/second. This is the rate at which module entry observations complete, not the HTTP request count if a single request can invoke a module multiple times.

## 10. PromQL: p95 Latency by Module

To compute aggregated p95 across multiple instances, use histogram buckets and `histogram_quantile()`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, module_identifier) (
    rate(module_invocations_seconds_bucket{
      module_identifier=~"$module"
    }[$__rate_interval])
  )
)
~~~

Prerequisites:

1. Histograms are enabled for the `module.invocations` meter.
2. Prometheus scrapes the `_bucket` series.
3. The `le` label is preserved so Prometheus can compute percentiles for classic histograms.
4. Aggregation sums buckets across instances before computing the quantile.

The result is the p95 duration in seconds for each module. You can replace `0.95` with `0.50` for median or `0.99` for p99.

Do not average per-instance p95 values to derive an application-wide p95. With classic histograms, sum the bucket rates by `le` and module before calling `histogram_quantile()`.

### 10.1. Average Latency When Histograms Are Not Enabled

If buckets are unavailable, you can compute the average from total duration and observation count:

~~~promql
sum by (module_identifier) (
  rate(module_invocations_seconds_sum[$__rate_interval])
)
/
sum by (module_identifier) (
  rate(module_invocations_seconds_count[$__rate_interval])
)
~~~

The unit is seconds. Average is useful for tracking trends, but it can mask a small number of very slow operations. For SLO dashboards, histograms and p95/p99 usually give a better view.

## 11. PromQL: Error Ratio by Module

A Micrometer Timer derived from an Observation has an `error` tag: the value is usually `none` when no error is recorded, or the exception name when the observation records an error.

~~~promql
sum by (module_identifier) (
  rate(module_invocations_seconds_count{error!="none"}[$__rate_interval])
)
/
sum by (module_identifier) (
  rate(module_invocations_seconds_count[$__rate_interval])
)
~~~

Format the panel as a percentage. If your application's meters use a different error tag convention, check the actual labels and adjust the filter condition.

To view the absolute error rate:

~~~promql
sum by (module_identifier) (
  rate(module_invocations_seconds_count{error!="none"}[$__rate_interval])
)
~~~

The error ratio can be unstable when a module has very few invocations. Set a minimum traffic threshold or combine it with request count before triggering alerts.

## 12. PromQL: Domain Event Publication Rate

For the aggregated `module.events.published` counter, Prometheus typically normalizes the name to `module_events_published_total`. The `module.event.type` tag is normalized to the `module_event_type` label.

Event publication rate by module:

~~~promql
sum by (module_identifier) (
  rate(module_events_published_total[$__rate_interval])
)
~~~

Broken down by module and event type:

~~~promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[$__rate_interval])
)
~~~

If your registry's scrape output uses different metric or label names, use the actual names instead of the illustrative normalized names above. In particular, per-event-type counters may be exported under dynamic meter names; summary panels should prefer `module.events.published` when it provides all required low-cardinality tags.

Event publication rate helps detect:

- A module unexpectedly emitting far more events than baseline.
- An event type nearly disappearing during normal operating hours.
- Shifts in event distribution across producer modules.

Do not interpret publication counts as successful listener completions. To track listeners, check module entry invocation observations with `module.invocation-type=event listener`, traces, and the corresponding publication status.

## 13. Creating a Module Selector Variable in Grafana

Grafana's Prometheus datasource supports query variables that fetch label values from metrics. Create the variable:

| Property | Suggested Value |
| --- | --- |
| Name | `module` |
| Type | Query |
| Data source | Prometheus |
| Query type | Label values |
| Metric | `module_invocations_seconds_count` |
| Label | `module_identifier` |
| Multi-value | Enable if selecting multiple modules is needed |
| Include All | Enable if the dashboard needs an all-modules view |

When Multi-value or Include All is enabled, use the `=~` selector instead of `=`:

~~~promql
module_invocations_seconds_count{
  module_identifier=~"$module"
}
~~~

You can also add `application`, `environment`, or `module_name` variables if those labels are attached to metrics. Do not turn `module.method` into a metric variable if it is a high-cardinality key; method details belong in the tracing backend.

## 14. Designing Per-Module Alerts

Dashboards aid detection and investigation; alerts must focus on conditions that are meaningful to operators.

| Alert | Reference Condition | Notes |
| --- | --- | --- |
| High module p95 latency | p95 exceeds SLO for a sustained period | Works only when histograms are enabled |
| High module error ratio | Error ratio exceeds threshold with sufficient invocations | Avoid ratio-based alerts when the denominator is too small |
| Event publication spike | Rate is several times higher than baseline | Check for retries or publish loops |
| Event publication drops to 0 | No events during hours expected to have activity | A module might not publish events on every request |
| Prometheus scrape failure | Target `up` equals 0 | This is a scrape infrastructure alert, not module business logic |

Example expression for p95 exceeding 500 ms:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, module_identifier) (
    rate(module_invocations_seconds_bucket[5m])
  )
) > 0.5
~~~

`0.5` is an example threshold, not a default SLO. Choose thresholds based on business latency requirements and evaluation windows; add a `for` clause in the alert rule to avoid paging on brief spikes.

Example error ratio above 2%:

~~~promql
(
  sum by (module_identifier) (
    rate(module_invocations_seconds_count{error!="none"}[5m])
  )
  /
  sum by (module_identifier) (
    rate(module_invocations_seconds_count[5m])
  )
) > 0.02
~~~

Before enabling alerts, confirm the module has sufficient traffic in the query window. With zero invocations, the error ratio may evaluate to `NaN` or return no series; that is not necessarily an incident.

## 15. Cardinality, Module Names, and Additional Dimensions

A good dashboard does not mean adding as many labels as possible.

| Dimension | Recommendation | Reason |
| --- | --- | --- |
| `module.identifier` | Use | Bounded set of modules and primary dimension |
| `module.name` | Can be used for display | Small, readable value set |
| `module.invocation-type` | Use when separating beans/event listeners | Small value set |
| `module.method` | Do not use as default metric tag | High cardinality by convention |
| `traceId`, `spanId` | Do not use | Unique ID per request/span |
| `orderId`, `customerId`, `requestId` | Do not use | Number of values grows with traffic |
| `environment`, `application`, `region` | Use in a controlled way | Supports operational partitioning |

When you need to find a slow method:

1. Identify the module with elevated p95 on the dashboard.
2. Open representative traces from the same time range.
3. Filter module entry spans by `module.identifier`.
4. Read `module.method` on the span to pinpoint the specific operation.
5. Use log/trace IDs to inspect errors or processing branches.

That keeps metrics lean while preserving diagnostic depth through tracing.

## 16. Distinguishing Runtime Dashboards from the Module Graph

Spring Modulith provides `/actuator/modulith` to inspect recognized module structure and dependencies between modules. This is architectural information, distinct from metrics:

| Source | Represents | When Does It Change? |
| --- | --- | --- |
| `/actuator/modulith` | Module, base package, dependency target, and dependency type | When code/module configuration structure changes |
| `module.invocations` | Invocations and durations of module entry observations | With runtime activity |
| `module.events.published` | Domain event publications by module/type | When events are published |
| Trace backend | Span chain of a single execution | Per sampled/exported trace |

A module absent from the dashboard over a period may simply have had no invocations. It does not mean the module was removed or the dependency graph changed.

Conversely, a module appearing heavily on the dashboard does not prove its static dependencies are wrong. Use the module graph to verify architectural relationships, and use dashboards and traces to inspect runtime behavior.

## 17. Diagnosing Missing or Incorrect Dashboard Data

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `module.invocations` missing | Modulith observability not installed or no instrumented module entry point called | Check Insight/runtime dependencies and real requests |
| Timer exists without module tags | Non-default convention/handler or meter is not a module entry observation | Inspect `availableTags` and span attributes |
| No `_bucket` series | Histograms not enabled or registry does not export classic buckets | Check `percentiles-histogram` and scrape output |
| Event counter does not increment | No events published in that interval | Check event publisher and counter via Actuator |
| Metric name does not match PromQL | Naming convention normalized name or different registry | Read `/actuator/prometheus` for actual series names |
| Panel empty when selecting a module | Variable value mismatches label or `=` used with multi-value | Check variable and use `=~` |
| High p95 but low average | A few very slow invocations | Open sample traces and inspect span durations |
| Error ratio spikes at very low traffic | Small denominator | Add a minimum invocation threshold |
| Event publish rate rises while listeners don't run | Counter measures publication, not listener completion | Inspect listener invocation spans and Event Publication Registry |
| Each instance draws a separate line | Query does not aggregate by module | Use `sum by (module_identifier)` |
| Dashboard has too many series | High-cardinality tags or too many dimensions | Remove method/IDs from metric labels, reduce dimensions |
| Endpoint returns 401/403/404 | Security, exposure, or management path/port | Check access permissions and endpoint config |

## 18. Hands-On Exercise: Building a Dashboard for orders, payments, and inventory

**Scenario:** An application has three modules: `orders`, `payments`, and `inventory`. The `orders` module receives requests, calls `inventory` to reserve stock, calls `payments` to process payment, and publishes `OrderPlaced`.

Steps:

1. Add the Spring Modulith Insight starter and Prometheus registry under a compatible BOM.
2. Enable Actuator `metrics`, `prometheus`, and `modulith` endpoints; secure management endpoints.
3. Enable histograms for `module.invocations` in the learning profile.
4. Execute several successful requests and several requests with a simulated error in `payments`.
5. Publish the `OrderPlaced` domain event from `orders` and verify the `module.events.published` counter increments.
6. Inspect meter names/tags at `/actuator/metrics` and normalized series at `/actuator/prometheus`.
7. Configure Prometheus to scrape the application.
8. Create a Grafana dashboard with `application`, `environment`, and `module` variables.
9. Add panels for invocation rate, p95 latency, average latency, error ratio, and event publication rate using the queries above.
10. Select only the `payments` module and verify panels display only that module's data.
11. Create a test alert when p95 exceeds a threshold over a sustained window.
12. Open a trace of a slow invocation to inspect `module.method` and downstream spans.
13. Cross-check `/actuator/modulith` to distinguish static dependencies `orders → inventory/payments` from invocations that occurred within the dashboard time range.

Sample verification checklist:

| Check | Expected Result |
| --- | --- |
| Invocation Timer | `module.invocations` exists and count increases after module entry calls |
| Module identifier | Can filter separately by `orders`, `payments`, `inventory` |
| Histogram | Buckets exist to calculate p95/p99 |
| Error ratio | Increases when simulated errors are triggered in `payments` |
| Event publication | Counter increments when `OrderPlaced` is published |
| Grafana variable | Selecting one or multiple modules updates the panels |
| Trace drill-down | Can open traces to inspect method and downstream operations |
| Cardinality | No order ID, trace ID, or customer ID in metric labels |

**Completion criteria:** The dashboard shows which module is receiving load, slowing down, or failing; distinguishes invocations from event publications; filters by module identifier; and lets you pivot from an anomalous panel to a trace for detailed investigation.

## 19. Takeaway

A dashboard by module identifier should keep three question groups distinct:

~~~text
MODULE INVOCATIONS
  module.invocations
  → throughput, latency, error ratio by module.identifier

DOMAIN EVENT PUBLICATIONS
  module.events.published
  → event rate by module.identifier and module.event.type

ARCHITECTURE / DIAGNOSTICS
  /actuator/modulith + traces + logs
  → static dependencies and details of each execution
~~~

`module.identifier` is the primary dimension for grouping runtime data. `module.method` and per-request IDs belong in traces/logs, not metric labels. Combine the dashboard with the module graph, event publication metrics, and module entry spans to validate application module boundaries while the system operates.

### References

- [Spring Modulith 2.2 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html) — Insight starter, `/actuator/modulith`, module entry spans, and event publication counters.
- [Spring Modulith 2.2 — ModulithObservations.LowKeys API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.LowKeys.html) — low-cardinality keys of module entry observations.
- [Spring Modulith 2.2 — ModulithObservations.HighKeys API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.HighKeys.html) — high-cardinality `module.method`.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — registry, Prometheus endpoint, histograms, and Actuator metrics endpoint.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html) — `DefaultMeterObservationHandler`, Timer, and low-cardinality tags.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — histogram aggregation and percentile queries.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/) — module selector variables from label values.

> **Version note:** meter names, normalized labels, and histogram output depend on the Micrometer registry and Spring Boot configuration. The queries in this lesson use common Prometheus names for illustration; always verify `/actuator/prometheus` before deploying to a production dashboard. This lesson was authored in STEP 4; technical Content QA belongs to a separate step.
