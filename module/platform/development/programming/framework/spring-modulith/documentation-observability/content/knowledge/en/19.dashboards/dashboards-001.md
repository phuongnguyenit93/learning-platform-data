# Module Interaction Overview Dashboard

## 1. From Observability Data to an Operational Picture of Modules

In a Spring Boot application using Spring Modulith, application modules can collaborate through API calls or domain events. For example, the `ordering` module manages orders, `payment` handles payments, `inventory` holds stock information, and `notification` sends notifications. When the system runs, an order placement request can traverse multiple modules and publish domain events for listeners to continue processing.

Each observability tool only shows part of the picture:

- **Module graph** shows the recognized modules and their dependency relationships according to the source code structure.
- **Event metrics** show how many times domain events are published, broken down by module and event type.
- **Module-entry spans** show executions that pass through instrumented module APIs and their durations.
- **Application metrics** show request traffic, error rate, and application latency.
- **Logs** provide detailed information correlated by trace ID, span ID, and correlation ID.

An overview dashboard needs to combine these signals to answer operational questions: which module is being called frequently, which module is slow or failing, which event is spiking abnormally, which flow is broken, and which trace should be opened for investigation.

This lesson belongs to the **Dashboard** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. This module guides you through using Spring Modulith to generate application module boundary documentation and observe interactions in a Spring Boot application, including the module graph, Actuator, event metrics, tracing, and context propagation.

### Learning Objectives

After this lesson, you will be able to:

1. Design an overview dashboard that includes both structural and runtime perspectives.
2. Distinguish the module dependency graph from interactions that actually occurred.
3. Choose appropriate panels for request rate, error rate, latency, and event publication.
4. Connect metrics with module-entry spans and logs to investigate by trace.
5. Design filter variables by environment, service, module, and event type.
6. Identify which data Spring Modulith provides out of the box and which data the application must instrument additionally.
7. Write PromQL queries with proper aggregation while avoiding high cardinality.
8. Configure alerts based on operational symptoms and link alerts to dashboards/traces.

## 2. A Dashboard Is Not a Module Graph

Before designing panels, distinguish three types of information:

| Source | Question Answered | Nature |
| --- | --- | --- |
| Module graph and Spring Modulith documentation | Which module depends on which module? | Static structure recognized from the application. |
| Module-entry spans/traces | Which modules did a specific request pass through? | Execution history of an instrumented and collected trace. |
| Event metrics | Which module published which event type, and at what rate? | Count of instrumented publications. |

For example, having an `ordering → payment` edge in the module graph does not mean every order request calls `payment`. A processing branch might skip payment, or a trace might be dropped by sampling. Conversely, a trace containing a `payment` span indicates that an execution passed through an instrumented entry point of that module.

**A dashboard should display both perspectives:** the graph to understand the intended architecture and telemetry to understand actual behavior. Do not use a runtime chart as a replacement for architectural verification tests.

### 2.1. Module Graph from Spring Modulith

Spring Modulith Actuator provides the `/actuator/modulith` endpoint when the appropriate observability/Actuator integration is added. This endpoint exposes application module information so operators or integration tools can inspect the recognized structure.

It can be accessed in a local environment:

~~~bash
curl -s http://localhost:8080/actuator/modulith
~~~

To document the graph, Spring Modulith also has a documenter mechanism that generates module diagrams and related information. A dashboard can include a link to the generated documentation or display a graph snapshot/image aligned with the release process. Do not assume the graph endpoint directly provides all runtime metrics or a call count matrix.

### 2.2. Runtime Module-Entry Spans

When Spring Modulith observability is enabled, the framework can create an observation/span at the entry point of an instrumented Spring component belonging to a module API. These spans let you see:

- Which module was called.
- Which method was executed at the entry point.
- The invocation type, such as bean or event listener.
- The duration of the execution scope and errors if recorded.

Specific names and tags should be checked against the Spring Modulith version in use. Commonly published attributes include `module.identifier`, `module.name`, `module.method`, and `module.invocation-type`. Tracing dashboards can use them to filter and group spans.

Not every Java method automatically becomes a module-entry span. Private helpers, self-invocation, or code that does not cross a Spring-managed boundary may not be instrumented.

## 3. Data Architecture for the Dashboard

An overview dashboard typically requires multiple coordinating data sources:

~~~mermaid
flowchart TB
    APP["Spring Boot + Spring Modulith"]
    MOD["Module graph / Actuator"]
    OBS["ObservationRegistry"]
    MET["Micrometer metrics"]
    TR["Micrometer Tracing"]
    LOG["Application logs"]
    PROM["Prometheus"]
    TEMPO["Tempo / Jaeger / tracing backend"]
    LOKI["Loki / log backend"]
    G["Grafana dashboard"]
    APP --> MOD
    APP --> OBS
    OBS --> MET
    OBS --> TR
    APP --> LOG
    MET --> PROM
    TR --> TEMPO
    LOG --> LOKI
    MOD --> G
    PROM --> G
    TEMPO --> G
    LOKI --> G
~~~

| Component | Data Provided | Usage on the Dashboard |
| --- | --- | --- |
| Spring Modulith Actuator | Recognized module structure. | Link or static architecture panel, verifying existing modules. |
| Micrometer + Prometheus | Counters, timers, gauges, and histograms. | Panels for traffic, event rate, error rate, and latency. |
| Micrometer Tracing + backend | Traces and spans. | Module invocation table, waterfall, tracing errors/slowness. |
| Logging backend | Log records with timestamp and trace/span ID. | Open related logs from a trace or an alert. |
| Grafana | Presentation layer and datasource linking. | Dashboards, variables, annotations, and alert rules. |

**It is not mandatory to use the exact product stack in the diagram.** You can replace Prometheus, Tempo, or Loki with compatible systems. What matters is that telemetry has a consistent schema and datasources can be linked by service, environment, and trace ID.

### 3.1. Example Application Dependencies

For a Spring Boot/Spring Modulith project with a compatible BOM, an illustrative configuration is:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    // If trace export via OpenTelemetry/OTLP is needed:
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
~~~

The Insight Starter provides Spring Modulith's Actuator and observability integration. The Prometheus registry handles metrics export; the tracing bridge and exporter handle the trace export pipeline. Newer Spring Boot versions may provide different starters or auto-configuration approaches, so use dependency management matching your version line.

### 3.2. Exposing Actuator Endpoints

Example in a development environment:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus,modulith"
~~~

An endpoint may not exist if the corresponding dependency is missing or the integration is not enabled. The management port and base path may also differ. Production must protect management endpoints with authentication/authorization and network policies; do not expose them publicly just for dashboard convenience.

## 4. Designing the Overview Dashboard Layout

Do not cram all data onto a single screen. An overview dashboard can be organized into rows ordered from high-level summary to diagnostics:

~~~mermaid
flowchart TB
    A["Row 1 — Service health / RED"]
    B["Row 2 — Module topology"]
    C["Row 3 — Runtime module interactions"]
    D["Row 4 — Domain event flow"]
    E["Row 5 — Latency / failures"]
    F["Row 6 — Trace and log drill-down"]
    A --> B --> C --> D --> E --> F
~~~

| Row | Suggested Panels | Key Question |
| --- | --- | --- |
| 1. Overview | Request rate, error rate, p95 latency, service status. | Is the application healthy? |
| 2. Topology | Module graph and module list. | What boundaries exist in the application? |
| 3. Runtime | Module invocation rate, duration, errors; module-to-module flow if data is available. | Which modules are actual requests passing through? |
| 4. Event flow | Published event rate by module/type. | Which events are being published heavily or fluctuating? |
| 5. Investigation | Latency by module, event processing age, failures. | Where do slowness or errors start? |
| 6. Drill-down | Trace list, span waterfall, logs by trace ID. | How did a specific execution happen? |

The dashboard should clearly display the selected time range and timezone. Telemetry timestamps are normally stored in UTC; Grafana can display them in UTC or the viewer's timezone. Do not mix local timestamp strings that lack an offset.

## 5. Row 1 — Overall Service Health

This is the first row the on-call engineer sees. Four core panels should be used:

1. Request rate (requests/second).
2. Error rate (percentage of failed requests).
3. Latency p95/p99.
4. Service/instance availability or health status.

### 5.1. Request Rate

Spring Boot/Micrometer typically provides a timer for HTTP server requests. With the Prometheus exporter, the name is usually normalized to `http_server_requests_seconds_count`; confirm the actual name at `/actuator/prometheus`.

~~~promql
sum(
  rate(http_server_requests_seconds_count{
    application="shop-service"
  }[5m])
)
~~~

This query is an example; the `application` label only exists if the system attaches that label. If using `service`, `service_name`, or another resource attribute, adjust the selector to match actual data.

### 5.2. Error Rate

Example counting HTTP 5xx responses:

~~~promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
~~~

If the denominator is 0 or no series exist, the dashboard must handle the no-data/zero-traffic state clearly. Do not automatically interpret an absent series as a 0% error rate without verifying metric semantics.

HTTP 4xx responses may be expected client errors. Separate 4xx and 5xx if the SLO only cares about server errors. For payment workflows or event listeners, separate outcome metrics are needed; HTTP status does not cover all business failures.

### 5.3. Latency p95

If the HTTP server request histogram is enabled and bucket metrics exist:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

This is an aggregated p95 from a classic histogram. Without buckets, a query cannot compute p95 from count/sum alone. Configure histograms appropriately in Micrometer/the registry and verify the actual metric name.

### 5.4. Service Health

The health panel can source from the Actuator health endpoint or a platform-appropriate health metric. Avoid polling management endpoints too aggressively. If using health status on the dashboard, clearly define which states are UP, DEGRADED, or DOWN, and how to alert when the datasource is unreachable.

## 6. Row 2 — Topology and Module Graph

The module graph answers "which module depends on which module?" and helps operators orient themselves when reading traces.

Example architecture:

~~~mermaid
flowchart LR
    O["ordering"]
    P["payment"]
    I["inventory"]
    N["notification"]
    R["reporting"]
    O --> P
    O --> I
    O --> N
    P --> R
    I --> R
~~~

This is an illustrative graph, not output read from a real project. In a real application, use the data recognized by Spring Modulith and the graph documentation generated by Documenter.

### 6.1. Ways to Bring the Graph into the Dashboard

There are several approaches:

- Place a link from Grafana to an internally published module graph documentation page.
- Attach a graph image per release and display the corresponding release/version.
- Create a panel listing modules, their identifiers, and recent telemetry status.
- If a suitable integration exists, build a topology panel from the provided module data.

Do not take an old graph image and treat it as the current runtime topology. Display the commit/version or documentation generation timestamp so readers know which version the graph belongs to.

### 6.2. A Module Graph Is Not an Interaction Map

An `ordering → payment` edge in the graph represents a structural dependency; it does not tell you:

- How many calls occurred in the last 5 minutes.
- Whether the calls succeeded.
- What the average or p95 latency is.
- Whether any requests bypassed the payment module.

That information requires metrics or traces. The dashboard should place the graph alongside runtime panels so viewers can compare **design and execution**.

## 7. Row 3 — Runtime Module Interactions

This is the most important row for the goal of observing interactions between modules.

### 7.1. Module Invocation Table

A useful runtime table may include:

| Column | Data Source |
| --- | --- |
| Module identifier | Span attribute `module.identifier`. |
| Module name | Span attribute `module.name`. |
| Method | Span attribute `module.method` if received by the backend. |
| Invocation type | Span attribute `module.invocation-type`. |
| Calls | Number of matching spans in the time range. |
| Error count | Spans with status ERROR or a dedicated error metric. |
| Duration | Span duration or instrumented timer. |
| Trace link | Link to open the detailed trace in the backend. |

These columns can be built from a tracing backend capable of searching/grouping spans. Do not assume every attribute is present on every span or that every backend supports identical table queries.

### 7.2. Module-to-Module Interaction Matrix

An interaction matrix might look like:

| Caller module | Target module | Calls | Error rate | p95 |
| --- | --- | ---: | ---: | ---: |
| ordering | payment | 1,240 | 1.2% | 180 ms |
| ordering | inventory | 1,240 | 0.1% | 42 ms |
| ordering | notification | 1,180 | 0.0% | 25 ms |

These numbers are examples only. To build this matrix, the system must have sufficient data to identify the **caller module** and **target module** across parent-child relationships between spans. A Spring Modulith module-entry span can identify the target module, but you should not assume the framework automatically attaches a `caller.module` tag in all cases.

Caller/target can be inferred from the trace span tree when:

1. Both parent and child spans are instrumented.
2. Module attributes exist on both spans or there is a reliable mapping from the span operation.
3. The backend supports querying parent/child relationships or a pipeline generates derived telemetry.

If metadata is insufficient, start with a table of entry counts per module; only build a caller/target matrix after instrumenting the required data sources. Avoid inferring edges from method or package names using unverified heuristics.

### 7.3. Invocation Rate by Module Panel

If the application has a dedicated timer/counter for module invocations, you can group by module. Hypothetical custom metric example:

~~~promql
sum by (module_identifier) (
  rate(module_invocations_total[5m])
)
~~~

`module_invocations_total` is a **metric name provided by the application/telemetry pipeline in this example**, not claimed to be a default Spring Modulith meter. If you only have module-entry spans, use the tracing backend to count spans or consider creating an appropriate low-cardinality metric.

Do not create metric labels from `traceId`, `spanId`, `orderId`, or unique IDs. Those values are better suited for trace/log drill-down.

### 7.4. Latency/Error by Module Panel

If custom instrumentation creates a timer with a `module_identifier` tag, you can use the corresponding histogram query. If you only have spans, query duration and status directly in the tracing backend. Do not assume module-entry observations automatically export a Prometheus histogram with a fixed name.

## 8. Row 4 — Domain Event Flow

Spring Modulith provides Micrometer event metrics to track published domain events. Two important meter forms:

- `module.events.published`: an aggregated counter with module and event type tags.
- `module.events.published.$moduleIdentifier.$simpleEventTypeName`: a per-module, per-event-type counter that can be enriched with tags via `ModulithEventMetricsCustomizer`.

### 8.1. Event Rate by Module and Event Type

The following PromQL example assumes the Prometheus exporter normalizes meter names and tags to underscores:

~~~promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
~~~

Metric and label names may vary by version, registry, and naming convention. Check them:

~~~bash
curl -s http://localhost:8080/actuator/metrics/module.events.published
curl -s http://localhost:8080/actuator/prometheus
~~~

Actuator `/metrics` shows the meter and available tags; `/prometheus` shows the actual exported names and labels. Write queries based on that observed data rather than copying illustrative names verbatim.

### 8.2. Top Event Types

After verifying metric and label names, you can use `topk` to find event types with high publication rates:

~~~promql
topk(
  10,
  sum by (module_identifier, module_event_type) (
    rate(module_events_published_total[5m])
  )
)
~~~

This panel is useful for spotting traffic changes. An increasing event rate is not necessarily an error; compare it against baselines, deployment history, and business traffic.

### 8.3. Event Metrics Do Not Prove Listener Success

`module.events.published` reflects instrumented publications. On its own, it does not tell you:

- Whether the listener has started processing.
- Whether the listener completed or threw an exception.
- How many times the message was retried.
- Whether the notification was sent successfully.

If the dashboard needs a processing success rate, you must have a separate outcome metric in the listener or a reliable status source from the Event Publication Registry/monitoring. Do not use `published - processed` as the number of lost events without defining semantics, retries, and measurement timing.

### 8.4. Business Tags on the Per-Event Counter

If you need to break down `OrderPlaced` by channel, you can use `ModulithEventMetricsCustomizer` to add a low-cardinality tag such as `channel=web|mobile|pos` to the event's dedicated counter. Example:

~~~java
@Bean
ModulithEventMetricsCustomizer eventMetricsCustomizer() {
    return metrics -> metrics.customize(
        OrderPlaced.class,
        (event, builder) -> builder.tags(
            "channel",
            event.channel().name().toLowerCase(Locale.ROOT)
        )
    );
}
~~~

This snippet assumes `OrderPlaced` has a `channel()` enum. Verify that the tag appears on the **per-event counter** before building panels. Do not assume it automatically appears on the aggregated `module.events.published` counter.

## 9. Row 5 — Latency and Event Processing Delay

A module dashboard needs visibility into both execution time and waiting time between steps.

### 9.1. Module-Entry Span Duration

If the tracing backend receives module-entry spans, you can filter by `module.identifier` and inspect:

- Span count over the time range.
- Median/p95/p99 duration per module.
- Percentage of spans with status ERROR.
- Slowest sample traces to open the waterfall.

Specific queries depend on the backend (Tempo, Jaeger, or another system). There is no generic PromQL to query spans unless traces have been converted into metrics.

### 9.2. Event Age / Processing Delay

To measure event delay, define timestamp semantics:

- `occurredAt`: when the business event occurred.
- `publishedAt`: when publication was recorded, if available.
- `processingStartedAt`: when the listener started.
- `processedAt`: when the listener completed.

For example, a custom metric can record a histogram `module_event_processing_delay_seconds` from `publishedAt` to `processingStartedAt`, or `module_event_processing_duration_seconds` for how long the listener ran. These are application-defined metrics, not default Spring Modulith meter names.

If nodes have clock skew, subtracting timestamps between producer and consumer can be inaccurate. Synchronize clocks, use UTC, and distinguish source timestamps from observed timestamps before trusting event age.

### 9.3. Event Publication Registry

The Spring Modulith Event Publication Registry tracks publications to transactional listeners and completion status according to the configured mechanism. The dashboard can add the count of incomplete publications or publications needing recovery if the application exposes an appropriate metric/health indicator.

Do not assume every version automatically exports a Prometheus metric with a fixed name for pending publications. If you need this panel, identify the appropriate API/registry state and instrument it explicitly. Tracing shows how a specific execution ran; the Publication Registry helps track event reliability.

## 10. Variables and Filters in Grafana

Variables allow a single dashboard to serve multiple services, environments, and modules without duplicating the dashboard per application.

### 10.1. Recommended Variables

| Variable | Purpose | Examples |
| --- | --- | --- |
| `$environment` | Select environment. | `dev`, `staging`, `prod`. |
| `$service` | Select service/application. | `shop-service`. |
| `$module` | Select application module. | `ordering`, `payment`, `notification`. |
| `$eventType` | Filter domain events. | `OrderPlaced`, `PaymentAuthorized`. |
| `$region` | Select deployment region if applicable. | `ap-southeast-1`. |
| `$instance` | Drill down to a replica/pod during investigation. | `shop-7d9...`. |

Only create variables based on labels actually present in the datasource. Do not turn `traceId`, `orderId`, or `customerId` into general metric variables because of high cardinality and broad query scope.

### 10.2. Consistent Filters

If metrics have an `environment` label, queries should filter on it:

~~~promql
sum by (module_identifier) (
  rate(module_events_published_total{
    environment=~"$environment"
  }[5m])
)
~~~

The `environment` label in the example must be attached to the meter or resource pipeline. Spring Modulith does not infer the deployment environment solely from module names.

### 10.3. Intentional Drill-Down

An investigation flow should follow this order:

1. Select environment and service.
2. Identify the module with anomalous rate/error/latency.
3. Filter by module identifier or event type.
4. Open a sample trace that has an error span or high duration.
5. From the trace, open logs by trace ID/span ID.
6. If event-related, cross-reference message ID/correlation ID and publication status.

The dashboard should provide links or data links to jump from metrics panels to the tracing backend. Avoid putting trace IDs into metric labels just to build links; use exemplars or Grafana/backend linking mechanisms where available.

## 11. Linking Metrics, Traces, and Logs

### 11.1. Metrics Detect Problems; Traces Explain a Single Execution

Aggregated metrics are good for spotting trends:

- Event rate jumps several-fold.
- Payment error rate exceeds threshold.
- p95 HTTP latency increases.
- A module sees an abnormal spike in invocations.

Traces help you understand which modules a specific request traversed, which span was slow, and where an exception occurred. Logs provide detailed diagnostic content with trace/span correlation.

### 11.2. Trace ID Should Not Be a Metric Label

Do not attach `traceId` or `spanId` to Prometheus labels. Every request can generate a new ID, leading to millions of time series. Keep these IDs in traces/logs and use exemplars or data links for navigation.

### 11.3. Example Correlated Log

~~~text
2026-11-27T02:00:00.123Z ERROR traceId=4bf92f... spanId=00f067... module=payment event=PaymentAuthorized - gateway timeout
~~~

This is an illustrative log line. A dashboard log panel can filter by `traceId` obtained from the trace backend, provided the logger actually puts trace/span fields into MDC and the log pipeline preserves them.

### 11.4. Context Propagation for Async Listeners

If `@ApplicationModuleListener` runs on a different executor thread, trace context/MDC may not be preserved automatically. You must configure context propagation on the actual executor (for example `ContextPropagatingTaskDecorator`) and verify that the listener uses that executor. Across broker/process boundaries, trace context must be injected/extracted via message headers.

If context is lost, the dashboard may show the listener span as a new trace. This does not necessarily mean the event was not processed; check propagation and correlation IDs.

## 12. Alerting from the Dashboard

Alerts should reflect actionable conditions, not notify on every change.

| Alert | Signal | Suggested Action |
| --- | --- | --- |
| High HTTP server error rate | 5xx ratio exceeds threshold continuously. | Open the service dashboard and sample error traces. |
| High payment module latency | p95/p99 of payment spans/timers exceeds SLO. | Filter the payment module, inspect slow traces and external dependencies. |
| Event publication spike | Rate of an event type increases abnormally vs. baseline. | Check producer, recent deployments, and business traffic. |
| High event processing delay | Event age or queue lag exceeds threshold. | Check executor, consumer, broker, and listener. |
| Collector/trace export failure | Export queue/drops or collector errors increase. | Check telemetry pipeline; trace absence may be caused by exporter. |
| Module has no telemetry | No spans/metrics seen in expected window. | Check traffic, instrumentation, sampling, and scrape/export. |

Be careful with "no data" alerts: a module may simply not have been called during that window. Use expected traffic, operating schedules, or a heartbeat metric if you want to detect a disconnected telemetry pipeline.

### 12.1. PromQL Example for a 5xx Alert

~~~promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
> 0.05
~~~

The `5%` threshold is just an example. In production, use an appropriate SLO, traffic floor, and `for` duration; filter by service/environment to avoid mixing staging with production.

### 12.2. Alerting on Abnormal Event Rates

You can use recording rules or time-shifted baseline comparisons for event publication. Do not alert solely because `OrderPlaced` increases: campaigns, peak hours, or batch imports can create legitimate spikes. Combine event rate with error rate, processing delay, or business KPIs.

## 13. Misconceptions to Avoid

**"Having a module graph tells you which modules are being called at runtime."** No. The graph shows structural dependencies; runtime visibility requires spans/metrics.

**"Having an event counter proves the listener succeeded."** No. The counter measures publication; you need an outcome metric or publication status.

**"A module with no spans means the module was not called."** Not necessarily. Execution may not have crossed an instrumented boundary, may have been dropped by sampling, or the exporter/backend may not have received the spans.

**"Having module-entry spans automatically gives you a caller-target matrix."** Not necessarily. Determining caller and target requires parent-child span relationships with proper module metadata; sometimes extra instrumentation is needed.

**"Showing p95 on a dashboard doesn't require histogram configuration."** False. You need histogram buckets or appropriate quantile data; a timer with only count/sum cannot compute p95.

**"Combining all event types makes the dashboard simpler."** It can hide incidents on a rare event. You should have both module totals and a breakdown by event type.

**"Trace ID is a good label for clicking through from metrics."** No. Trace IDs have high cardinality; use exemplars or data links to trace/log backends.

## 14. Step-by-Step Dashboard Building Process

1. **Identify dashboard users:** developers, on-call engineers, platform teams, or product operations.
2. **Finalize the questions:** Is the service healthy, which module has issues, which event is anomalous, which trace needs to be opened.
3. **Inspect data sources:** Actuator endpoints, meter names/tags, module-entry spans, tracing backend, and log correlation.
4. **Define label schema:** standardize service/environment/module/event type; do not add unique IDs to metrics.
5. **Build the overview row:** request rate, error rate, latency, and health.
6. **Add topology:** graph generated from the deployed application version.
7. **Add runtime module panels:** span count/duration/status per module; only build a caller-target matrix when metadata is sufficient.
8. **Add event panels:** publication rate by module/event type and per-event custom tags when needed.
9. **Add drill-down:** links to traces and logs, filtering by trace ID in the appropriate datasource.
10. **Add variables:** environment, service, module, event type, and region if applicable.
11. **Design alerts:** based on SLOs and actionable signals.
12. **Test the dashboard:** generate successful requests, errors, async events, and high latency; verify panels reflect them accurately.
13. **Version it:** store dashboard provisioning alongside the release/commit or metric schema version.
14. **Review access control:** secure Actuator, Grafana, and the tracing backend.

## 15. Hands-On Exercises

### Exercise 1 — Service Overview Dashboard

Create four panels: request rate, 5xx error rate, p95 latency, and health status. Inspect the actual metric names from `/actuator/prometheus`; do not assume `application` or `environment` labels exist if the application has not attached them.

### Exercise 2 — Module Graph and Runtime

Obtain the module graph from Spring Modulith Documenter or `/actuator/modulith`. Then send a request flowing through `ordering → payment`. Compare the graph edge with the trace's module-entry spans. Explain why the graph has an edge even though not every request produces a `payment` span.

### Exercise 3 — Event Publication Dashboard

Create an event rate panel grouped by `module.identifier` and event type. Publish `OrderPlaced` and `OrderCancelled` in different volumes. Observe which trend gets hidden when event types are merged together.

### Exercise 4 — Event Processing Delay

Add custom metrics measuring the interval from `publishedAt` to `processingStartedAt` and the listener duration. Put both metrics on the dashboard. Explain why they measure two different aspects and why clock synchronization matters.

### Exercise 5 — Trace/Log Drill-Down

Enable Micrometer Tracing and place `traceId` and `spanId` into MDC. Trigger an error in the payment module, then open the corresponding trace and logs from the dashboard. Do not add trace ID as a Prometheus label.

### Exercise 6 — Context-Aware Alerting

Create alerts when the 5xx rate exceeds a threshold and when event processing delay exceeds the SLO. Attach dashboard/trace links and specify the alert recipient. Test a no-traffic scenario to avoid false alerts.

### Self-Check Questions

**Question 1.** How do a module graph and a runtime interaction dashboard differ?

**Answer:** A module graph represents structural dependency relationships; a runtime dashboard is based on spans/metrics from actual instrumented and collected executions.

**Question 2.** Does the `module.events.published` counter prove that listeners completed?

**Answer:** No. It measures event publication; you need an outcome metric or status from a publication tracking mechanism.

**Question 3.** When can a module-to-module interaction matrix be created?

**Answer:** When traces have parent/child spans and sufficient module metadata to identify both caller and target; otherwise additional instrumentation is needed.

**Question 4.** Why should trace ID not be used as a Prometheus label?

**Answer:** Trace IDs are nearly unique per request, causing very high cardinality; keep them in traces/logs and use exemplars/data links.

**Question 5.** Why does a p95 dashboard panel require histogram buckets?

**Answer:** p95 requires a latency distribution; classic histograms use `le` buckets. Count/sum alone is only enough to compute an average, not quantiles.

**Question 6.** If a dashboard shows no module spans, can you conclude that the module did not run?

**Answer:** No. You need to check instrumentation, sampling, whether calls crossed a Spring proxy, the exporter, and the backend before drawing conclusions.

## 16. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight Starter, module-entry spans, and event metrics.
- [Spring Modulith — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application module recognition and module structure.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): generating documentation and module diagrams.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer metrics and endpoints.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing, sampling, and correlation.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): ObservationRegistry, conventions, and handlers.
- [Prometheus — Querying](https://prometheus.io/docs/prometheus/latest/querying/basics/): PromQL and querying time-series data.
- [Prometheus — Histograms](https://prometheus.io/docs/practices/histograms/): histogram aggregation and quantiles.
- [Grafana — Dashboards](https://grafana.com/docs/grafana/latest/dashboards/): panels, variables, links, and dashboard design.
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/): linking from panels to traces/logs or investigation pages.

**Takeaway:** A module interaction overview dashboard needs to combine the static module graph, module-entry traces, event publication metrics, and service health signals. Keep the semantics of each source clear: the graph shows dependencies, spans show executions, event counters show publications, and logs show details. Design panels around operational questions, use low-cardinality labels, and build drill-down paths from metrics to traces/logs for investigation.
