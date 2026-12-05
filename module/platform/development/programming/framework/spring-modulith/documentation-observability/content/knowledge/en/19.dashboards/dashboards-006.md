# Error and Error Rate Panels by Module

## 1. Dashboard Goals

In a Spring Boot application using **Spring Modulith**, a business request can traverse multiple application modules such as **ordering**, **inventory**, **payment**, and **notification**. When a module throws an exception, operations teams need quick answers to:

- Which module is generating errors?
- How many errors per second are occurring?
- What is the error percentage out of total module calls?
- Are errors concentrated in one invocation type (`bean` or `event listener`) or spread broadly?
- When did the errors start, and are they correlated with the latest deployment?

A good dashboard should display **error count**, **total traffic**, and **error rate** along the same grouping dimension. Showing only exception counts makes high-traffic modules always appear at the top; showing only percentages makes a single error on a single request look like a severe incident.

This lesson builds Grafana panels based on **module invocation metrics** instrumented by Spring Modulith via Micrometer. Examples use Prometheus as the data source, though the principles regarding numerator, denominator, and the module dimension apply to other metrics systems as well.

> **Scope:** the dashboard measures errors on instrumented application module calls. It does not automatically represent every error in the application, every HTTP 5xx response, or every failed event publication. Those failure types require dedicated panels and data sources.

## 2. Data Source: Module Invocation Observation

### 2.1. Spring Modulith Instruments Module Entry Points

When observability is enabled, Spring Modulith decorates Spring components belonging to an application module's API with an interceptor. A call crossing a module entry point creates a **Micrometer Observation** with the default name:

```text
module.invocations
```

This name is declared by `ModulithContext.DEFAULT_CONVENTION_NAME`. The observation supplies metadata about the module and invocation, and Micrometer Observation handlers can then turn that metadata into spans and metrics.

Default low-cardinality keys for module invocations:

| Observation Key | Illustrative Value | Meaning |
| --- | --- | --- |
| `module.identifier` | `inventory` | Technical identifier of the application module |
| `module.name` | `Inventory` | Display name of the module |
| `module.invocation-type` | `bean` or `event listener` | Type of module entry point |

`module.method` is a high-cardinality key. This key is useful when inspecting spans/traces, but **is not included in default metric tags**. Therefore, the dashboard aggregates by module; when you need to find a specific method, drill down to traces.

### 2.2. Micrometer Creates a Timer and the `error` Tag

Spring Boot automatically registers `DefaultMeterObservationHandler` on `ObservationRegistry`. This handler creates a **Timer** when an observation finishes:

- The Timer takes the observation name, here `module.invocations`.
- The Timer carries all low-cardinality key-values of the observation.
- The Timer adds an `error` tag: the exception class name if the observation recorded an error, or `none` if there was no error.
- High-cardinality keys such as `module.method` do not become metric tags.

Thus, an illustrative set of series might look like:

```text
module.invocations{
  module.identifier="inventory",
  module.name="Inventory",
  module.invocation-type="bean",
  error="none"
}

module.invocations{
  module.identifier="inventory",
  module.name="Inventory",
  module.invocation-type="bean",
  error="IllegalStateException"
}
```

The label names above are shown for readability. The Prometheus registry normalizes metric names and tag keys; when scraped, you typically see `module_identifier`, `module_name`, and `module_invocation_type`. The `error` value is the exception class name following Micrometer's convention; the example uses the simple class name for illustration. Verify both keys and values against actual `/actuator/prometheus` output before saving queries into a dashboard.

**Condition for an error to be counted:** the exception must be recorded on the Observation. Errors escaping an instrumented invocation are typically recorded by the Observation; if code catches an exception and handles it as a normal result, the metric may not carry an error tag. Verify your module's own exception-handling semantics.

### 2.3. How Does Prometheus Represent the Timer?

With Micrometer's Prometheus registry, the `module.invocations` Timer typically produces these time series:

| Series | Meaning |
| --- | --- |
| `module_invocations_seconds_count` | Total number of completed invocations |
| `module_invocations_seconds_sum` | Total duration of invocations, in seconds |
| `module_invocations_seconds_max` | Maximum duration within the configured window |
| `module_invocations_seconds_bucket` | Appears only when percentile histograms are enabled |

The error dashboard uses `_seconds_count`: this is the total number of completed invocations, broken down by labels such as module and `error`. It lets you calculate throughput, error rate, and total error counts using `rate()` or `increase()`.

## 3. Distinguishing Module Invocation Errors from Other Errors

Do not lump every error category into one panel and call it "module error". Different signals have distinct meanings:

| Source | Measures | Cannot Conclude on Its Own |
| --- | --- | --- |
| `module.invocations` Timer | Errors escaping invocations instrumented by Spring Modulith at module boundaries | Every exception inside private methods or every application error |
| `module.events.published` | Number of events published, groupable by event type and module | Whether listeners succeeded or failed |
| Event Publication Registry | Publication/listener state such as pending, processing, completed, or failed per registry mechanism | Whether a request trace was exported |
| `http.server.requests` | HTTP request metrics, including status/outcome per instrumentation | Which internal module in the request caused the error |
| Traces/spans | Execution path of a single call and exceptions attached to spans | System-wide error rate if traces are sampled |

For example: `ordering` publishes `OrderPlaced`, and a listener in `inventory` throws an exception. The `module.events.published` counter can still increment because the event was published. To find out whether the listener publication failed, inspect the Event Publication Registry. The `module.invocations` panel only counts errors of invocations that were instrumented and recorded an exception.

## 4. Enabling Module Metrics and the Prometheus Endpoint

### 4.1. Dependencies

A convenient way to enable Spring Modulith Actuator and observability is the Insight starter:

```kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

`spring-modulith-starter-insight` includes Spring Modulith's actuator and observability support along with the required Spring Boot actuator parts. `micrometer-registry-prometheus` adds the registry so Prometheus can scrape metrics. Use a BOM/dependency management compatible with your project's Spring Boot and Spring Modulith versions; do not pin example versions manually if the project already manages them via a BOM.

If the application already uses `spring-modulith-observability-core` and `spring-modulith-actuator` separately, do not add a duplicate Insight starter.

### 4.2. Exposing Endpoints

Example `application.yml` for a monitoring environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus,modulith
```

Key endpoints:

- `/actuator/prometheus`: scrape format for Prometheus.
- `/actuator/metrics`: inspect meter names and tags in the instance's registry.
- `/actuator/modulith`: view application module structure and dependencies.

Only expose management endpoints over an internal network or behind appropriate protection. Do not expose all Actuator endpoints to the public Internet.

### 4.3. Prometheus Scraping

A minimal `scrape_config`:

```yaml
scrape_configs:
  - job_name: spring-modulith
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - app-host-1:8080
          - app-host-2:8080
```

In Kubernetes, service discovery is normally used instead of static target declarations. What matters is that each instance is scraped individually; Prometheus attaches labels such as `job` and `instance` to distinguish them.

## 5. Verifying Metrics Before Creating the Dashboard

Do not write PromQL based on metric names guessed from code. Inspect the real registry after the application has executed a few module invocations.

### 5.1. Listing Meter Names

```bash
curl -sS http://localhost:8080/actuator/metrics
```

Find `module.invocations`, then inspect the meter:

```bash
curl -sS http://localhost:8080/actuator/metrics/module.invocations
```

The Actuator response contains `measurements` and `availableTags`. Inspect tags such as `module.identifier`, `module.name`, `module.invocation-type`, and `error`. You can drill down with query parameters:

```bash
curl -G http://localhost:8080/actuator/metrics/module.invocations --data-urlencode "tag=module.identifier:inventory" --data-urlencode "tag=error:none"
```

Tag names in `/actuator/metrics` follow Micrometer's Meter ID, with dots such as `module.identifier`. Do not substitute Prometheus's `module_identifier` form when querying this endpoint.

### 5.2. Inspecting Prometheus Series

```bash
curl -sS http://localhost:8080/actuator/prometheus | grep '^module_invocations_seconds_count'
```

An illustrative line:

```text
module_invocations_seconds_count{
  error="none",
  module_identifier="inventory",
  module_invocation_type="bean",
  module_name="Inventory",
  instance="app-host-1:8080",
  job="spring-modulith"
} 125
```

Label names and infrastructure labels in the example are illustrative only. Actual output depends on the Micrometer version, Prometheus registry, and application common tags. If you do not see any series:

1. Call an exposed API bean belonging to a module.
2. Check observability dependencies and module detection.
3. Confirm `ObservationRegistry` has a meter handler.
4. Check `/actuator/metrics/module.invocations` before checking Prometheus.
5. Check whether exceptions actually escape the invocation and get recorded by the Observation.

## 6. Core Panels in Grafana

Order panels as: **total traffic**, **absolute errors**, **error rate**, and then top modules. Viewers will then understand percentages in the context of call volume.

### 6.1. Panel A — Invocation Throughput by Module

**Purpose:** shows how many invocations per second each module is handling.

```promql
sum by (module_identifier) (
  rate(module_invocations_seconds_count[5m])
)
```

| Setting | Suggested Value |
| --- | --- |
| Visualization | Time series |
| Unit | calls/sec |
| Legend | `{{module_identifier}}` |
| Window | 5 minutes |

This panel serves as the **denominator** for the error ratio. When a module has very low traffic, the error percentage can swing wildly.

### 6.2. Panel B — Errors by Module (errors/sec)

**Purpose:** measures the rate at which invocation errors occur.

```promql
sum by (module_identifier) (
  rate(
    module_invocations_seconds_count{
      error=~".+",
      error!="none"
    }[5m]
  )
)
```

The `error=~".+"` condition selects only non-empty `error` labels; `error!="none"` excludes non-error invocations. The result is errors per second, summed across instances.

| Setting | Suggested Value |
| --- | --- |
| Visualization | Time series or bar gauge |
| Unit | errors/sec |
| Legend | `{{module_identifier}}` |
| Reduce | Do not aggregate again by instance in Grafana if PromQL already uses `sum by` |

If you want to view **error count over 1 hour** instead of a rate:

```promql
sum by (module_identifier) (
  increase(
    module_invocations_seconds_count{
      error=~".+",
      error!="none"
    }[1h]
  )
)
```

`rate()` is suited for time series and rate-based alerts. `increase()` is suited for counting increases over a time window; both handle counter resets much better than subtracting two raw counter values.

### 6.3. Panel C — Error Rate by Module (%)

**Purpose:** compares error severity across modules with different traffic levels.

```promql
100 *
sum by (module_identifier) (
  rate(
    module_invocations_seconds_count{
      error=~".+",
      error!="none"
    }[5m]
  )
)
/
sum by (module_identifier) (
  rate(module_invocations_seconds_count[5m])
)
```

Formula:

\[
\text{Error rate (\%)} =
\frac{\text{failed module invocations}}
{\text{all completed module invocations}}
\times 100
\]

Both numerator and denominator use the same metric, the same 5-minute window, and the same `module_identifier` grouping. `sum by` drops the `instance` dimension to aggregate across all replicas of the same module.

| Setting | Suggested Value |
| --- | --- |
| Visualization | Time series or bar gauge |
| Unit | Percent (0–100) |
| Legend | `{{module_identifier}}` |
| Decimals | 1 or 2 |
| Window | 5 minutes; optionally offer a 15-minute option |

If a module has no invocations in the window, the denominator is 0 and the ratio is undefined (Prometheus may return `NaN`, and Grafana may display `No data` depending on configuration). Do not replace this value with 0%; having no traffic does not mean the module is healthy.

### 6.4. Panel D — Top 5 Modules by Error Rate

**Purpose:** quickly identifies the modules with the highest error rates.

```promql
topk(
  5,
  100 *
  sum by (module_identifier) (
    rate(
      module_invocations_seconds_count{
        error=~".+",
        error!="none"
      }[5m]
    )
  )
  /
  sum by (module_identifier) (
    rate(module_invocations_seconds_count[5m])
  )
)
```

Top 5 ranks only series that have data. At very low traffic, one error out of one invocation yields 100%; therefore read it alongside the throughput panel or enforce a minimum traffic condition for alerts.

### 6.5. Panel E — Splitting Errors by Invocation Type

Spring Modulith classifies invocations as `bean` or `event listener`. When you need to see which interaction type errors come from:

```promql
sum by (module_identifier, module_invocation_type) (
  rate(
    module_invocations_seconds_count{
      error=~".+",
      error!="none"
    }[5m]
  )
)
```

This panel helps reveal whether a module is failing mostly in synchronous bean calls or event listeners. Actual label values should be confirmed in `/actuator/prometheus`; the key name may be normalized to `module_invocation_type`.

### 6.6. Panel F — Error Breakdown by Exception Class

For deeper investigation, you can group errors by exception class:

```promql
sum by (module_identifier, error) (
  rate(
    module_invocations_seconds_count{
      error=~".+",
      error!="none"
    }[5m]
  )
)
```

This panel should only be used for drill-down. Exception classes can add extra series; never group by exception message, stack trace, request ID, or dynamic data. If an overview dashboard generates too many series, keep panels grouped by module and move exception analysis to logs/traces.

## 7. Configuring a Complementary Latency Panel

Error panels show failed invocations, but do not show which module is slowing down before errors start appearing. You can enable histograms for the `module.invocations` Timer to calculate p95/p99 in Prometheus.

Example:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        "module.invocations": true
```

After enabling histograms, the Prometheus registry can export `_seconds_bucket` series. Query p95 by module:

```promql
histogram_quantile(
  0.95,
  sum by (le, module_identifier) (
    rate(module_invocations_seconds_bucket[5m])
  )
)
```

This is an approximate p95 from histogram buckets. Verify that `_seconds_bucket` series appear after configuration and choose buckets/SLOs matching real processing times. Histograms increase the number of time series; enable them only when a latency dashboard genuinely needs them.

## 8. Filter Variables and Dashboard Layout

### 8.1. Recommended Variables

| Variable | Source | Purpose |
| --- | --- | --- |
| `job` | Prometheus scrape label | Select application/job |
| `environment` | Common tag if attached by application | Select `dev`, `staging`, or `prod` |
| `module_identifier` | Module invocation label | Select one or multiple modules |
| `module_invocation_type` | Invocation type label | Select `bean` or `event listener` |

Do not create variables from labels that do not exist. Verify labels in Prometheus first, then configure Grafana variable queries.

When using `job` or `environment` filters, apply the **same selector** to both numerator and denominator. For example:

```promql
sum by (module_identifier) (
  rate(
    module_invocations_seconds_count{
      job="$job",
      environment="$environment",
      error=~".+",
      error!="none"
    }[5m]
  )
)
```

If `environment` is not attached as a common tag, omit that selector. Putting a filter only in the numerator will produce an inaccurate ratio.

### 8.2. Recommended Layout

```text
┌──────────────────────────────────────────────────────────────┐
│ Filters: Environment | Job | Module | Invocation type       │
├──────────────────────────────┬───────────────────────────────┤
│ Invocation throughput        │ Errors / second              │
├──────────────────────────────┴───────────────────────────────┤
│ Error rate (%) by module                                     │
├──────────────────────────────┬───────────────────────────────┤
│ Top 5 modules by error rate  │ Error rate by invocation type │
├──────────────────────────────┴───────────────────────────────┤
│ Exception class drill-down / p95 latency                     │
└──────────────────────────────────────────────────────────────┘
```

The error rate panel should be widest since it is the primary overview indicator. Throughput and errors/sec provide context to prevent misinterpreting percentages.

## 9. Setting Thresholds and Alerts

Alert thresholds depend on your system's SLOs and traffic. A starting configuration might look like:

| Level | Illustrative Condition | Response |
| --- | --- | --- |
| Watch | Error rate exceeds warning threshold in a 5-minute window | Highlight on dashboard, inspect related module |
| Warning | Error rate climbs continuously with sufficient throughput | Notify the team owning the module |
| Critical | Sustained high error rate, rising absolute error count, and SLO impact | Trigger incident process |

Do not alert on percentage alone if a module has low traffic. Combine:

1. **Error ratio:** percentage of failed invocations.
2. **Error throughput:** errors per second or error count in the window.
3. **Minimum traffic:** evaluate the ratio only when enough invocations exist.
4. **Duration:** require the condition to persist for a time period to reduce false positives.

Example rule logic:

```text
error_rate_percent > configured_threshold
AND total_invocations_per_second > minimum_traffic
FOR 10m
```

Threshold and minimum traffic values must come from your SLOs, baselines, and actual application traffic; do not treat example numbers as a universal production standard.

## 10. Reading the Dashboard in a Realistic Scenario

Suppose the dashboard shows:

| Module | Invocations/s | Errors/s | Error rate |
| --- | ---: | ---: | ---: |
| `ordering` | 120 | 0.2 | 0.17% |
| `inventory` | 80 | 4 | 5.0% |
| `payment` | 15 | 0.1 | 0.67% |
| `notification` | 2 | 0.2 | 10.0% |

`notification` has the highest error rate, but very low traffic. `inventory` has a lower percentage yet a substantially higher absolute error count and error rate velocity. Operations should prioritize investigating `inventory` first while also checking `notification` since its percentage is notable.

Drill-down workflow:

1. Select `inventory` on the error rate panel.
2. Inspect the errors/s panel to see whether errors spiked suddenly or persisted.
3. Filter by `module_invocation_type` to see whether errors concentrate in beans or event listeners.
4. Switch to the exception class panel to identify the exception group.
5. Open sampled traces to inspect the involved method and dependencies.
6. Correlate logs by `traceId`/`spanId`, then check the Event Publication Registry if the error involves listener publication.

The dashboard shows only **aggregated trends**. Logs and traces supply the context of individual executions; the publication registry helps inspect the event lifecycle.

## 11. Cardinality and Metric Reliability

Default module observation dimensions are designed to stay low-cardinality: identifier, name, and invocation type. However, a dashboard can grow series if common tags or custom conventions are added.

Recommended practices:

- Use `module_identifier` as the primary grouping dimension because it is stable and concise.
- Add `environment`, `region`, `cluster`, or `instance` only when operationally needed.
- Never add `orderId`, `customerId`, request ID, exception message, or stack trace as metric labels.
- Do not group overview dashboards by `module.method`; that key is high-cardinality metadata for investigating in traces.
- When using exception classes in the `error` tag, drill down only in a secondary panel if the actual number of classes is controlled.
- If customizing `ModulithObservationConvention`, preserve `module.identifier` and tags required by dashboards, or update queries in sync.

Changing a module name/identifier or convention can cause new series to appear and old dashboards to go blank. When refactoring modules, review dashboard variables, alert rules, and recording rules.

## 12. Diagnosing Panels with No Data

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| No `module_invocations_seconds_count` | No invocations yet, observability core not running, or missing meter handler | Check Insight starter, `/actuator/metrics/module.invocations`, and call module APIs |
| Timer exists without `error` tag | Registry/version/handler differs from expectation or viewing partial output | Check `/actuator/metrics` and a complete scrape line |
| All invocations show `error="none"` despite app errors | Exceptions caught/handled inside methods or errors did not cross module entry instrumentation | Check where exceptions originate and inspect traces/logs |
| Error series exist yet error rate is 0 | Query uses wrong label name, `job`/`environment` selector mismatch, or window too short | Check actual labels and test unfiltered total query |
| Very high error rate with only a few requests | Small denominator | Display throughput, widen window, and enforce minimum traffic on alerts |
| Modules repeat across multiple rows | Query does not aggregate across `instance` or groups by extra unnecessary labels | Use `sum by (module_identifier)` |
| Dashboard lacks `module.method` | It is a high-cardinality key, not exported as a default metric tag | Drill down using traces |
| Event counter rises yet module error panel doesn't change | Publication counter and module invocation Timer measure two different things | Check Event Publication Registry and listener traces |
| Histogram p95 has no data | Histogram not enabled or Prometheus has not scraped bucket series | Check `module_invocations_seconds_bucket` |
| Metric name differs from examples | Different naming convention or registry version | Inspect `/actuator/prometheus` and update queries to match real output |

### 12.1. Short Verification Sequence

```mermaid
flowchart TD
    A["Panel has no data"] --> B["Does /actuator/metrics/module.invocations have the meter?"]
    B -->|"No"| C["Check dependencies, module calls, and ObservationRegistry"]
    B -->|"Yes"| D["Does /actuator/prometheus have module_invocations_seconds_count?"]
    D -->|"No"| E["Check Prometheus registry and endpoint exposure"]
    D -->|"Yes"| F["Check module_identifier and error labels"]
    F --> G["Run unfiltered query"]
    G --> H["Add selectors step by step"]
    H --> I["Check scrape target and dashboard time range"]
```

## 13. Self-Check Exercises

**Exercise 1.** `module_invocations_seconds_count` records 1,000 invocations in 5 minutes, of which 20 invocations carry an `error` value other than `none`. What is the error ratio?

**Hint:** \(20 / 1000 \times 100 = 2\%\).

**Exercise 2.** The `notification` module has a 25% error rate with 4 invocations, while `inventory` has 3% with 10,000 invocations. Which module should be investigated first?

**Hint:** Compare both error ratio and error throughput. `notification` has a high percentage but a tiny sample; `inventory` likely produces far more absolute errors. Also factor in business impact.

**Exercise 3.** Why should `module.method` not be used as a label on an overview dashboard?

**Hint:** It is a high-cardinality key; turning it into metric labels can generate too many time series. Use module identifier in metrics and method in traces.

**Exercise 4.** `module.events.published` increases while the module error panel stays flat. Is the dashboard broken?

**Hint:** Not necessarily. The publication counter measures published events, whereas the module invocation Timer measures errors at instrumented module entry points. Check publication status and listener traces.

**Exercise 5.** A module has zero invocations over 5 minutes. Should the dashboard show an error rate of 0%?

**Hint:** No. Without a denominator, the ratio is undefined. Display `No data` or `N/A` to distinguish it from a module with traffic and zero errors.

## 14. Summary

To build **error and error rate panels by module**, use the `module.invocations` Timer instrumented by Spring Modulith and converted into metrics by Micrometer. The `error` tag distinguishes invocations with exceptions from normal ones; `module.identifier` serves as the primary grouping dimension.

Key panels:

- **Invocation throughput:** total invocations per second by module.
- **Errors/sec:** rate of failed invocations.
- **Error rate (%):** failed invocations divided by total invocations over the same time window.
- **Top modules:** ranking modules by error ratio while always reading alongside throughput.
- **Invocation type / exception drill-down:** helps pinpoint where errors concentrate.
- **p95 latency:** complementary panel when histograms are enabled.

Verify metric names and labels from `/actuator/prometheus`, use matching selectors for numerator and denominator, keep cardinality under control, and combine the dashboard with traces, logs, and the Event Publication Registry. That enables the development team to identify failing modules, assess impact, and pick the right investigation path without confusing invocation errors with event publication errors.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, module invocation observations, tags, and event publication metrics.
- [Spring Modulith — ModulithContext API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html): default observation name and module invocation metadata.
- [Spring Boot — Metrics and Prometheus](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `DefaultMeterObservationHandler`, `/actuator/metrics`, `/actuator/prometheus`, and registries.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): Timer created from observation, `error` tag, and low/high cardinality.
- [Micrometer — Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): Timer series `_seconds_count`, `_seconds_sum`, `_seconds_max`, and histogram buckets.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): count, total time, and time distributions.
- [Prometheus — Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): label selectors, range vectors, and PromQL.
