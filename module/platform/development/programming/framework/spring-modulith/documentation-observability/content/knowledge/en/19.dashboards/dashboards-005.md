# Module Entry Span Duration Panel

## 1. Panel Goals

In a Spring Boot application using **Spring Modulith**, an order placement request can traverse application modules such as `order`, `payment`, and `inventory`. Spring Modulith can observe entries into a module's API with a module entry observation/span. When trying to find out which module is running slowly, operations teams need a dashboard showing duration by module and invocation type.

Example flow:

```text
HTTP POST /orders
└── module entry: order.place()
    ├── module entry: inventory.reserve()
    └── module entry: payment.authorize()
```

A good duration panel helps answer:

- Is each module's average processing time increasing or decreasing?
- Which module has p95/p99 above target?
- How does duration differ between bean calls and event listeners?
- Did a module slow down at the same time its error rate climbed?
- Which module is the problem in, so we can open detailed traces and inspect child spans?

This lesson **"Module Entry Span Duration Panel"** belongs to the **Dashboard** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The module teaches how to use Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation.

After this lesson, you will be able to:

1. Understand what time interval a module entry span measures and where it is created.
2. Distinguish span duration in traces from Timer metrics used for aggregated dashboards.
3. Inspect the `module.invocations` meter and its tags.
4. Build Grafana panels for average duration, p95, throughput, and error ratio.
5. Enable histograms with the proper scope so percentile queries can aggregate across instances.
6. Interpret panels in context, avoiding mistakes with nested durations, sampling, and cardinality.

## 2. What Does a Module Entry Span Measure?

Spring Modulith observability instruments Spring components that belong to an application module's API. When a call enters a module through an observed component, an interceptor creates a Micrometer Observation for the module entry. When tracing is configured, that observation can become a span in a distributed trace.

Module entry spans carry these attributes:

| Attribute | Meaning | Example |
| --- | --- | --- |
| `module.identifier` | Technical identifier of the module | `inventory` |
| `module.name` | Display name of the module | `Inventory Management` |
| `module.invocation-type` | Invocation type | `bean` or `event listener` |
| `module.method` | Method executed | `reserve` |

Module tags let dashboards group duration by architectural boundaries. `module.method` is high-cardinality detail suitable for investigating in traces; it should not be turned into a Prometheus label by default.

**Scope to remember:** a module entry span represents a single entry into a module API instrumented by Spring Modulith. It is not a span for every internal method. Calls between beans within the same module do not necessarily create a new module entry span. Thus, the panel shows the duration of observed entry points, not the total CPU time of all code inside the module.

### 2.1. Where Does Duration Start and End?

The observation starts when the interceptor enters the observed method and stops when the method returns or throws an exception. The Timer measures the interval between those two points.

For synchronous methods, duration closely matches the execution time of the method inside the module. For methods that only schedule asynchronous work and return immediately, duration may reflect only the scheduling overhead. If a method returns a `CompletableFuture` or a reactive publisher, do not assume the Timer includes the entire subsequent pipeline execution; instrumentation suited to async/reactive lifecycles is required if you want to measure completion work.

### 2.2. Span Duration vs. Metric Duration

| Perspective | Data | Suitable Question |
| --- | --- | --- |
| **Trace span** | A single invocation, with span ID, parent, start/end timestamps, and error status | Why did this specific call take 1.8 seconds? |
| **Timer metric** | Aggregated duration distribution across many invocations | What was the `inventory` module's p95 over the last 5 minutes? |
| **Module graph** | Static dependencies between modules | Is `order` allowed to depend on `inventory`? |

Duration dashboards should generally use **Timer metrics** because Prometheus/Grafana can aggregate huge volumes of invocations. When a panel shows p95 rising, open corresponding traces to locate the slow child span. Traces and metrics complement each other; a metric panel does not replace trace analysis.

## 3. How Is the `module.invocations` Meter Created?

Spring Modulith defines an observation for module entry. When Spring Boot has a `MeterRegistry` and registers `DefaultMeterObservationHandler` on `ObservationRegistry`, each completed observation is converted into a Timer metric. Under the default module entry convention, the meter name used for duration is:

```text
module.invocations
```

The Timer stores duration and completion count. With the Prometheus registry, names are usually normalized to:

```text
module_invocations_seconds_count
module_invocations_seconds_sum
```

When histograms are enabled, bucket series also exist:

```text
module_invocations_seconds_bucket
```

Final metric and label names depend on the registry, naming convention, and configuration. Always verify at `/actuator/metrics` and `/actuator/prometheus` of a running application before placing queries on a dashboard.

### 3.1. Tags Used to Slice Panels

The primary low-cardinality tags of a module entry observation:

| Tag in Micrometer | Common Prometheus Label | Used For |
| --- | --- | --- |
| `module.identifier` | `module_identifier` | Filtering by technical module |
| `module.name` | `module_name` | Displaying readable names |
| `module.invocation-type` | `module_invocation_type` | Distinguishing `bean` and `event listener` |
| `error` | `error` | Distinguishing failed invocations |

Prometheus converts characters such as dots and hyphens in label names into underscores. Actual label names must be verified on the scrape endpoint.

`module.method` may appear as a span attribute/high-cardinality data for trace investigation. Do not add arbitrary method names or business IDs to metric labels without evaluating cardinality.

### 3.2. Prerequisites for Having the Timer

For the duration panel to have data, you need:

1. Spring Modulith observability enabled, typically via `spring-modulith-starter-insight` or suitable observability support.
2. A `MeterRegistry`, such as the Prometheus registry.
3. The observation registry has `DefaultMeterObservationHandler` or an equivalent meter handler.
4. Code actually traverses an instrumented module entry point.
5. The meter is not excluded by an `ObservationPredicate`, `management.observations.enable` properties, or a `MeterFilter`.
6. Prometheus successfully scrapes the application's metrics endpoint.

Spring Boot registers `DefaultMeterObservationHandler` automatically when suitable meter infrastructure is present. If the application creates its own `ObservationRegistry` or replaces handlers, verify that the meter handler is registered on the exact registry used by Spring Modulith.

## 4. Application Dependencies and Configuration

Gradle example for Spring Modulith 2.2.x, using a BOM compatible with Spring Boot:

```groovy
dependencies {
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
    runtimeOnly "io.micrometer:micrometer-registry-prometheus"
}
```

The Insight starter includes Actuator support and application module observation. The Prometheus registry exposes meters via the Prometheus endpoint. A separate tracer/exporter is needed if you want to view traces in Zipkin, Tempo, or a corresponding backend; producing Timer metrics does not require a trace backend.

### 4.1. Exposing Metrics and Prometheus

Example `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus,modulith"
```

In production environments, restrict Actuator access according to your system's security policies. Prometheus needs permission to scrape the endpoint; end users viewing the dashboard do not necessarily need direct access to this endpoint.

### 4.2. Enabling Histograms Specifically for `module.invocations`

The default Timer provides count and sum, which suffice for average duration. To compute p50/p95/p99 aggregatable across multiple instances using Prometheus histograms, enable histograms for that specific meter:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        "[module.invocations]": true
```

If you want buckets aligned with service targets, you can add SLO boundaries:

```yaml
management:
  metrics:
    distribution:
      slo:
        "[module.invocations]":
          - 100ms
          - 250ms
          - 500ms
          - 1s
          - 2s
```

Choose buckets based on real latencies and system SLOs. Do not mechanically enable histograms for every meter, because every tag combination multiplies the number of time series.

**If histograms are not enabled**, `histogram_quantile(...)` queries have no buckets to compute p95. Count and sum can still compute averages, but accurate p95 cannot be inferred from those two numbers alone.

## 5. Verifying Meters Before Building Panels

### 5.1. Checking the Meter List

Call:

```powershell
curl.exe http://localhost:8080/actuator/metrics
```

Look up the meter:

```powershell
curl.exe http://localhost:8080/actuator/metrics/module.invocations
```

The metrics endpoint uses the original Micrometer meter name `module.invocations`, not the Prometheus-normalized name `module_invocations_seconds`.

### 5.2. Filtering by Module

Example checking specifically the `inventory` module and `bean` calls:

```powershell
curl.exe "http://localhost:8080/actuator/metrics/module.invocations?tag=module.identifier:inventory&tag=module.invocation-type:bean"
```

The response returns measurements such as count, total time, and max time for meters matching the tag set. This verifies tags and values before writing PromQL.

### 5.3. Inspecting Prometheus Scrape Output

```powershell
curl.exe http://localhost:8080/actuator/prometheus
```

Look for lines prefixed with:

```text
module_invocations_seconds_count
module_invocations_seconds_sum
module_invocations_seconds_bucket
```

If `_bucket` is missing, check the histogram configuration. If both `_count` and `_sum` are missing, check whether observations are created, the meter handler, registry, filters, and whether the module entry point was called.

## 6. Designing the Duration Dashboard

An operational dashboard can be split into rows:

| Panel | Content | Purpose |
| --- | --- | --- |
| Average module entry duration | Average duration by module | Detect sustained slowness trends |
| p95 module entry duration | 95th percentile by module | Track experience of most slower invocations |
| p99 module entry duration | 99th percentile by module | Detect long latency tails |
| Invocation rate | Invocations per second | Put latency in the context of load |
| Error ratio | Percentage of failed invocations | See whether slowness coincides with errors |
| Duration by invocation type | Compare `bean` vs. `event listener` | Spot differences between sync calls and listeners |

Dashboard filters should include:

- Time range.
- Service/application or `job`.
- Module identifier.
- Invocation type.

Use `module.identifier` as the technical filter value; display `module.name` for operator readability. If a dashboard aggregates multiple services, retain the service dimension so modules with identical identifiers from different apps are not merged.

## 7. PromQL for the Panels

The queries below assume Prometheus exports the Timer as `module_invocations_seconds_*` and labels are normalized with underscores. If actual scrape output differs, adjust metric/label names to match real data.

### 7.1. Average Duration by Module

A Timer exposes `_sum` as total recorded seconds and `_count` as completed invocations. Take the rate of both over the same window and divide:

```promql
sum by (job, module_identifier, module_name, module_invocation_type) (
  rate(module_invocations_seconds_sum[5m])
)
/
sum by (job, module_identifier, module_name, module_invocation_type) (
  rate(module_invocations_seconds_count[5m])
)
```

The result is average duration in seconds over a 5-minute window. In Grafana, set the unit to **seconds (s)** or display in milliseconds. Do not directly average per-instance averages; dividing total rate sum by total rate count weights properly by invocation volume.

If you do not need to distinguish invocation type, omit `module_invocation_type` from both `by(...)` clauses.

### 7.2. p95 Duration by Module

After enabling histograms:

```promql
histogram_quantile(
  0.95,
  sum by (le, job, module_identifier, module_name, module_invocation_type) (
    rate(module_invocations_seconds_bucket[5m])
  )
)
```

This is an approximate percentile calculated from histogram buckets. `le` is the bucket boundary and must be preserved in the aggregation before calling `histogram_quantile`. If `le` is dropped, the query loses the bucket data needed to compute percentiles.

### 7.3. p99 Duration by Module

Simply change the quantile to `0.99`:

```promql
histogram_quantile(
  0.99,
  sum by (le, job, module_identifier, module_name) (
    rate(module_invocations_seconds_bucket[5m])
  )
)
```

p99 is sensitive to latency tails and low sample counts. During low traffic, the p99 line may jump sharply or lack reliable data. Read p99 alongside invocation count/rate and p95; do not draw conclusions from a single point.

### 7.4. Invocation Rate

```promql
sum by (job, module_identifier, module_name, module_invocation_type) (
  rate(module_invocations_seconds_count[5m])
)
```

This panel shows how many module entries complete per second. If duration rises alongside a steep rate jump, the module may be under heavier load. If duration rises while rate remains steady, open traces to find a slow dependency or operation.

### 7.5. Error Ratio

The default meter observation handler attaches an `error` tag when an observation records an exception; the value is typically the exception class name or `none` when there is no error:

```promql
sum by (job, module_identifier, module_name) (
  rate(module_invocations_seconds_count{error=~".+", error!="none"}[5m])
)
/
sum by (job, module_identifier, module_name) (
  rate(module_invocations_seconds_count[5m])
)
```

Format as percentage in Grafana. Verify that the `error` label actually exists in scrape output; if a custom convention/handler changes tags, update the filter condition to match real data. This ratio reflects exceptions recorded on the module entry observation, not business errors caught and swallowed inside the method.

## 8. Customizing SLO Buckets and Reading Compliance Ratio

If the `inventory` module's SLO requires 95% of invocations to finish within 500 ms, you can add a 500 ms bucket as configured earlier. Query the ratio of invocations falling within this bucket:

```promql
sum by (job, module_identifier) (
  rate(module_invocations_seconds_bucket{le="0.5"}[5m])
)
/
sum by (job, module_identifier) (
  rate(module_invocations_seconds_count[5m])
)
```

The value `0.5` represents 0.5 seconds. Set the unit to percent or multiply by 100 in the query if the panel does not format automatically. The `le="0.5"` bucket only exists if the histogram defines that boundary; check scrape output to confirm.

Example SLO bucket configuration:

```yaml
management:
  metrics:
    distribution:
      slo:
        "[module.invocations]":
          - 100ms
          - 250ms
          - 500ms
          - 1s
```

For an SLO, define clearly:

- Which module is being measured.
- Which invocation types are included.
- Evaluation window length.
- Duration threshold.
- Target ratio.
- Minimum traffic for the data to be meaningful.

Do not average durations across all modules into a single SLO if modules serve different roles and have different requirements.

## 9. Analyzing Traces When a Panel Reports Slowness

Metrics tell you which module has rising duration. Traces explain where a specific invocation spent its time.

For example, a panel shows `order` p95 rising. Open a slow trace and examine:

```text
HTTP POST /orders
└── module entry: order.place()                 1.40 s
    ├── database client: INSERT order           0.08 s
    ├── module entry: inventory.reserve()       0.92 s
    │   └── database client: UPDATE stock       0.81 s
    └── module entry: payment.authorize()       0.25 s
        └── HTTP client: payment gateway        0.21 s
```

In this example, `inventory` has high duration and the database client accounts for most of the time inside it. The panel narrows down the module; the trace pinpoints the operation to investigate.

### 9.1. Module Entry Duration Can Include Child Spans

If `order.place()` calls `inventory.reserve()` synchronously, the `order` span's duration includes the `inventory` call duration. Parent and child spans **overlap in time**:

- `order` duration: 1.40 seconds.
- `inventory` duration: 0.92 seconds.
- `payment` duration: 0.25 seconds.

Do not add `1.40 + 0.92 + 0.25` to calculate request time; these intervals are not independent. Likewise, do not sum module durations to infer total CPU time. Parent duration is wall-clock time of the method, including child calls nested within that interval.

### 9.2. Trace Spans and Metric Histograms Can Differ

- Traces can be sampled, so the backend only stores a fraction of invocations.
- Timer metrics typically record completed observations independently of trace sampling, as long as the meter handler is active.
- The trace exporter may fail even while the meter registry still records the Timer.
- Observations dropped by a predicate/filter may produce neither metrics nor traces.

Therefore, the number of spans visible in the backend does not necessarily equal the Timer's `_count`. Do not use the count of stored traces as the denominator for an aggregated duration dashboard.

## 10. Cardinality and Dashboard Stability

Default module entry tags have a relatively bounded value set:

- Module identifier and module name: proportional to the number of modules in the application.
- Invocation type: a few invocation types such as `bean` and `event listener`.
- Error: `none` or the exception type; verify the actual number of exception types.

Do not add dimensions whose values grow per request, such as:

- `orderId`, `eventId`, `customerId`.
- Trace ID/span ID.
- URLs with concrete IDs instead of route templates.
- Exception messages or payloads.

`module.method` is useful in traces, but putting every method name into a metric label multiplies series by the number of methods and tag combinations. If you need duration by method, use the tracing backend or selectively add a small low-cardinality group of methods after reviewing budget impact.

Histograms multiply series by the number of buckets and tag combinations. Only enable histograms for meters that need percentiles/SLOs; do not enable globally without evaluating the impact on Prometheus.

## 11. Limitations When Interpreting Panels

| Situation | Accurate Interpretation |
| --- | --- |
| Module was not called in the time window | Panel may have no series; does not mean the module does not exist |
| Module entry duration rises while HTTP requests don't | Listeners or internal calls from another module may have increased |
| Parent module duration is much higher than child modules | Parent may do extra work itself or wait on I/O outside instrumented child spans |
| Module entry duration is low while overall request is slow | Time may be spent in controllers, filters, serialization, or waiting outside module entries |
| p95 fluctuates at low sample counts | Histogram has few observations; inspect rate/count alongside |
| Trace backend has fewer spans than Timer count | Trace sampling or export; metrics are not necessarily sampled with traces |
| Method returns an async type very quickly | Observation may stop when the method returns, not measuring full async work |
| Error ratio is 0 yet logs show errors | Exceptions may be caught and handled inside the method, not recorded on the observation |
| Parent + child durations exceed request duration | Intervals are nested; do not sum them like sequential tasks |

## 12. Diagnosing Empty or Inaccurate Panels

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `module.invocations` meter missing | Missing Modulith observability or no instrumented module entry called | Check Insight starter and module API call paths |
| Traces exist but no Timer | Missing `MeterRegistry`/`DefaultMeterObservationHandler` or different custom registry | Check `ObservationRegistry` and meter handler |
| Timer exists but no Prometheus series | Missing Prometheus registry, endpoint not exposed, or scrape failure | Check dependencies, Actuator, and scrape target |
| `_sum/_count` exist but p95 is empty | Histogram not enabled or query uses wrong bucket name | Enable histogram for `module.invocations`, check `_bucket` |
| Panel splits modules incorrectly | Query uses wrong label key or custom convention changed tags | Check labels in `/actuator/prometheus` |
| p95 stays 0 or jumps wildly | Window too short, low traffic, or unsuitable buckets | Increase window and inspect invocation rate |
| Duration is doubled | Dashboard sums parent and child durations | Display each module separately; do not sum nested spans |
| Error ratio stays 0 | Exceptions caught, `error` tag absent, or wrong filter query | Inspect `error` tag and exception handling flow |
| Duration is only a few ms despite long-running task | Method returns async/publisher before work finishes | Instrument the async lifecycle separately |
| Series disappear after deploy | Meter name/tags changed or module identifier changed | Check conventions and naming contract |

### Investigation Flow

```mermaid
flowchart TD
    A["Module duration panel has no data"] --> B{"Does Actuator metrics have module.invocations?"}
    B -- "No" --> C["Check Modulith observation and MeterRegistry"]
    B -- "Yes" --> D{"Does Prometheus have _count and _sum?"}
    D -- "No" --> E["Check Prometheus registry, endpoint, and scrape"]
    D -- "Yes" --> F{"Does _bucket exist?"}
    F -- "No" --> G["Enable histogram for module.invocations"]
    F -- "Yes" --> H["Check PromQL, labels, and Grafana unit"]
```

## 13. Hands-On Exercise

Practice with an application containing `order`, `inventory`, and `payment` modules:

1. Add Spring Modulith Insight and the Prometheus registry matching the BOM.
2. Enable Actuator `metrics` and `prometheus` in the development environment.
3. Call a Spring component in each module's API to generate module entry observations.
4. Inspect `/actuator/metrics/module.invocations` and note the tags.
5. Inspect `/actuator/prometheus` to verify `module_invocations_seconds_count` and `_sum`.
6. Enable histograms specifically for `module.invocations`; check the `_bucket` series.
7. Build an average duration panel by dividing rate of sum by rate of count.
8. Build a p95 panel using `histogram_quantile(0.95, ...)`.
9. Build invocation rate and error ratio panels.
10. Filter by module identifier and invocation type; compare `bean` vs. `event listener`.
11. Trigger an intentionally slow invocation in a test environment, observe the panel spike, and open the trace to locate the child span.
12. Observe overlapping parent/child durations; do not sum durations to infer total request time.

Completion checklist:

- [ ] Can explain what time interval a module entry observation/span measures.
- [ ] Distinguish span duration from Timer metrics.
- [ ] Verified the `module.invocations` meter in Actuator.
- [ ] Verified Prometheus `_count` and `_sum` series.
- [ ] Enabled scoped histograms specifically for module invocations.
- [ ] Wrote average duration and p95 queries.
- [ ] Grouped panels appropriately by module, service, and invocation type.
- [ ] Understand why `module.method` should not be a metric label by default.
- [ ] Know that parent/child module spans can overlap in time.
- [ ] Know how trace sampling differs from Timer metric recording.
- [ ] Used traces to explain root causes when a metric panel flags slowness.

## 14. References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry spans, tag keys, observability support, and Insight starter.
- [Spring Modulith — ModulithObservations API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.html): `MODULE_ENTRY` observation and key definitions.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `DefaultMeterObservationHandler`, Timer metrics, Actuator metrics endpoint, and Prometheus registry.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, low/high cardinality, and handler registration.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): how `DefaultMeterObservationHandler` turns observations into Timer, LongTaskTimer, and Counter.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): histogram buckets, percentiles, and SLOs.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): computing quantiles and aggregating histograms.
- [Grafana — Prometheus Query Editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): writing and testing PromQL in panels.
