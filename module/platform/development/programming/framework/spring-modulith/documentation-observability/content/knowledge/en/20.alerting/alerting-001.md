# Alerting on Increased Module Span Duration

## 1. Alerting Goal

In a Spring Boot application using **Spring Modulith**, a request can pass through application modules such as `orders`, `inventory`, `payments`, and `notifications`. Spring Modulith instruments supported module entry points to create Micrometer observations/spans. When a module's processing time increases abnormally, the operations team needs to detect it early, determine the scope of impact, and open traces to find the slow operation.

For example, `POST /orders` previously completed the `orders` module invocation in 180 ms. After a deployment, p95 rises to 900 ms. Overall HTTP metrics show that requests are slow; module entry spans with `module.identifier` help identify which module is consuming the time.

This guide covers measuring module invocation duration, enabling histograms, writing PromQL for p95 and SLOs, creating Prometheus alert rules, building a Grafana dashboard, and combining traces with the module graph to investigate root causes.

## 2. What Time Interval Does a Module Entry Span Measure?

Spring Modulith Observability intercepts calls entering Spring components that belong to an application module's API and creates Micrometer spans for supported invocations. A module entry span has the following attributes:

| Attribute | Meaning |
| --- | --- |
| `module.identifier` | Technical identifier of the module, e.g., `orders` |
| `module.name` | Display name of the module |
| `module.invocation-type` | Invocation type, e.g., `bean` or `event listener` |
| `module.method` | Method invoked on the module |

`module.identifier` is suitable for aggregating metrics by module. `module.method` can take many values and should not be included as a metric label by default without evaluating cardinality.

The duration of a module entry span is the duration of the intercepted invocation. If `orders` synchronously calls `inventory`, the duration of `orders` may include the time spent waiting for `inventory` to return a result. Nested module spans can therefore **overlap in time**; do not sum their durations to infer the total request time.

For asynchronous processing, distinguish between the time spent publishing an event and the time the listener actually spends processing it. The producer may finish its invocation right after publishing; the listener has its own module entry invocation when it runs. If a method returns a `CompletionStage`, `Mono`, or reactive pipeline and returns immediately, the method duration may only measure pipeline construction time. To measure asynchronous completion time, instrument the actual completion lifecycle properly.

```mermaid
flowchart TD
    A[HTTP request] --> B[orders module entry]
    B --> C[inventory module entry]
    B --> D[orders publishes event]
    D --> E[notifications listener entry]
```

## 3. From Observation to Duration Metric

Spring Modulith uses `ModulithContext` for module invocation observations. The default convention name defined by the API is **`module.invocations`**. Spring Boot automatically registers `DefaultMeterObservationHandler` on `ObservationRegistry`; this handler produces metrics for completed observations. In a standard Spring Boot/Micrometer setup, check the `module.invocations` Timer in the registry to confirm that duration metrics are being generated.

```mermaid
flowchart LR
    A[Module API invocation] --> B[ModulithContext observation]
    B --> C[Timer: module.invocations]
    B --> D[Module entry span]
    C --> E[Prometheus histogram]
    D --> F[Tracing backend]
    E --> G[PromQL alert rules]
```

| Source | Question Answered |
| --- | --- |
| Timer `module.invocations` | Which module has increased duration across many invocations? |
| Histogram buckets | How many invocations completed within each time range? |
| p95/p99 from PromQL | What level is the tail of the latency distribution at? |
| Trace | Which database, HTTP client, and modules did a single slow invocation pass through? |
| Module graph / `/actuator/modulith` | Which module depends on which according to the running structure? |

The metric name `module.invocations` is the Micrometer name. When exported to Prometheus, the naming convention typically converts it to `module_invocations_seconds` because it is a Timer measuring duration in seconds. Classic histograms usually expose `_bucket`, `_count`, and `_sum` series. Check the actual exposition before using series names in dashboards or alerts.

## 4. Defining SLI and SLO

Example: **The SLO for the `orders` module is that at least 95% of module invocations complete in no more than 500 ms**, calculated over a 30-day window. The SLI is the ratio of invocations with duration less than or equal to 500 ms; 500 ms is the latency threshold; the remaining 5% is the latency error budget.

This is an illustrative threshold. Real thresholds must be based on business characteristics, the latency budget of upstream APIs, production baselines, and user commitments. Modules can have different SLOs: `payments` may require a tighter target than a low-priority synchronization job.

| Metric | Meaning | When to Use? |
| --- | --- | --- |
| p50 | Median duration | Tracking typical latency levels |
| p95 | 95% of invocations are faster than or equal to this value | Alerting on latency increases across most traffic |
| p99 | Higher latency tail | Detecting a small group of very slow invocations |
| Ratio `duration <= 500 ms` | Share of invocations meeting the threshold | Evaluating SLO by bucket |
| Invocation rate | Invocations per second | Evaluating load and sample reliability |

Do not use **average duration** as the sole indicator. A handful of very slow invocations can be masked when averaged. Also do not average p95 values across multiple instances; aggregate histogram buckets first and then compute quantiles over the entire sample.

## 5. Enabling Histograms for `module.invocations`

To compute p95 in Prometheus, histogram buckets are required. With Spring Boot and Micrometer, you can configure distributions by meter ID. Example `application.yml`:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        module:
          invocations: true
      slo:
        module:
          invocations: 100ms, 250ms, 500ms, 1s, 2s
```

The SLO buckets create cumulative boundaries aligned with targets of 100 ms, 250 ms, 500 ms, 1 second, and 2 seconds. For the 500 ms SLO example, ensure there is an exact **500 ms** bucket so you can query the ratio of invocations within the threshold. `percentiles-histogram` adds distribution buckets for backend quantile calculation; it can generate additional time series, so consider cardinality cost.

Equivalent properties format:

```properties
management.metrics.distribution.percentiles-histogram.module.invocations=true
management.metrics.distribution.slo.module.invocations=100ms,250ms,500ms,1s,2s
```

These properties apply to meter IDs starting with `module.invocations`. Verify property binding for your specific Spring Boot version and the actual meter name in `/actuator/metrics`.

### 5.1. Required Dependencies and Endpoints

The Spring Modulith Insight starter activates Actuator integration and Modulith observability. Maven example:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>

<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>
```

Manage Spring Modulith and Spring Boot versions through compatible BOMs. In a development environment, you can expose the necessary endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus,modulith
```

The `metrics` endpoint is used to diagnose meters in the application; `prometheus` serves Prometheus scraping. In production, restrict network access and permissions for management endpoints.

## 6. Verifying Metrics Before Writing Alerts

Check the list of meters:

```bash
curl -sS http://localhost:8080/actuator/metrics | jq .
```

Inspect the Timer:

```bash
curl -sS http://localhost:8080/actuator/metrics/module.invocations | jq .
```

Filter specifically for the `orders` module:

```bash
curl -sS "http://localhost:8080/actuator/metrics/module.invocations?tag=module.identifier:orders" | jq .
```

`/actuator/metrics` uses Micrometer meter names and tags, not the Prometheus-normalized names. The response should contain Timer measurements and corresponding tags after traffic has entered the module.

Check the Prometheus exposition:

```bash
curl -sS http://localhost:8080/actuator/prometheus | grep "module_invocations_seconds"
```

Example series after histograms are enabled:

```text
module_invocations_seconds_bucket{module_identifier="orders",le="0.5"} 1532
module_invocations_seconds_bucket{module_identifier="orders",le="1.0"} 1588
module_invocations_seconds_count{module_identifier="orders"} 1600
module_invocations_seconds_sum{module_identifier="orders"} 780.3
```

These values are illustrative data. Bucket `le="0.5"` is the number of invocations with duration less than or equal to 0.5 seconds; `_count` is the total number of observed invocations; `_sum` is the total duration. Labels may also include `module_name`, `module_invocation_type`, `job`, `instance`, and other infrastructure dimensions.

If the meter does not appear, check in order: the Insight/Observability dependency, whether the module API component is instrumented, whether actual invocations have occurred, whether `ObservationRegistry` has a meter handler, and whether the histogram is enabled for the right meter ID.

## 7. Querying p95 Duration by Module

With Prometheus classic histograms, use `histogram_quantile()` to compute p95. First take the bucket rate on each instance, then aggregate by `le` and module ID:

```promql
histogram_quantile(
  0.95,
  sum by (le, module_identifier) (
    rate(module_invocations_seconds_bucket[5m])
  )
)
```

The result is the p95 duration per module over a 5-minute window, in seconds. If multiple services or environments report into the same Prometheus, add appropriate filters such as `job="shop-app"`, `namespace="production"`, or the service label in use.

To view a single module only:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(module_invocations_seconds_bucket{module_identifier="orders"}[5m])
  )
)
```

Similarly, replace `0.95` with `0.50` or `0.99` to view p50/p99. `histogram_quantile()` estimates quantiles based on bucket boundaries; accuracy depends on bucket choices and the actual duration distribution.

### 7.1. Why Must Buckets Be Aggregated Before Computing Quantiles?

Suppose `shop-app` has 4 instances. Each instance has its own histogram. Do not compute p95 per instance and average those four p95 values, because percentiles cannot be summed or averaged directly. You must sum the rates of corresponding buckets across all instances, preserve the `le` label, and then compute the quantile. If you drop `le` when aggregating, Prometheus no longer has bucket boundaries to compute the quantile. If you drop `module_identifier`, the result mixes all modules into a single distribution.

## 8. Querying the Ratio of Invocations Meeting the SLO

For an SLO requiring at least 95% of invocations to complete within 500 ms, the ratio of invocations falling within the `le="0.5"` bucket is:

```promql
sum by (module_identifier) (
  rate(module_invocations_seconds_bucket{le="0.5"}[5m])
)
/
sum by (module_identifier) (
  rate(module_invocations_seconds_count[5m])
)
```

The result ranges from 0 to 1. If `orders` returns `0.97`, about 97% of recorded invocations in that window completed in at most 500 ms.

To calculate the ratio of invocations **exceeding** 500 ms:

```promql
1 - (
  sum by (module_identifier) (
    rate(module_invocations_seconds_bucket{le="0.5"}[5m])
  )
  /
  sum by (module_identifier) (
    rate(module_invocations_seconds_count[5m])
  )
)
```

If the result is `0.08`, about 8% of invocations exceeded the 500 ms threshold. With a 95% SLO, the target exceedance allowance is 5%; therefore you can alert when the slow ratio exceeds `0.05` continuously over a period of time.

**Important condition:** the bucket query must have the exact `le="0.5"` boundary. If the histogram lacks that bucket, you cannot pick the nearest bucket and assume it equals 500 ms. Add an SLO bucket at the exact threshold and verify the series appears in Prometheus.

## 9. Creating Prometheus Alert Rules

The following example fires an alert when a module's p95 exceeds 500 ms for at least 10 minutes. The threshold and wait duration are examples only:

```yaml
groups:
  - name: spring-modulith-module-duration
    rules:
      - alert: ModulithModuleP95DurationHigh
        expr: |
          (
            histogram_quantile(
              0.95,
              sum by (le, module_identifier) (
                rate(module_invocations_seconds_bucket[5m])
              )
            ) > 0.5
          )
          and on (module_identifier)
          (
            sum by (module_identifier) (
              rate(module_invocations_seconds_count[5m])
            ) > 0.1
          )
        for: 10m
        labels:
          severity: warning
          service: shop-app
        annotations:
          summary: "Module {{ $labels.module_identifier }} has high p95 duration"
          description: "The p95 module invocation duration is {{ $value }} seconds for at least 10 minutes. Check the module trace and downstream dependencies."
```

The second condition is a volume guard: it only triggers an alert when the module has more than 0.1 invocations/second in the evaluation window. This corresponds to roughly 6 invocations/minute and avoids strong conclusions from a few sparse samples. Adjust or remove the guard for low-traffic but critical modules; synthetic probes or a dedicated completion-time alert may be more suitable.

`for: 10m` requires the expression to remain true for a full 10 minutes before the alert transitions from pending to firing. `severity: warning` is appropriate when a slow module needs investigation but user impact has not yet been proven. Only escalate to a page when there is a clear link to a user-facing SLO or severe business impact.

### 9.1. Alerting Directly on Latency SLO Violations

For an SLO of 95% of invocations within 500 ms, you can alert when the ratio exceeding 500 ms is greater than 5%:

```yaml
groups:
  - name: spring-modulith-module-slo
    rules:
      - alert: ModulithModuleLatencySLOViolation
        expr: |
          (
            1 - (
              sum by (module_identifier) (
                rate(module_invocations_seconds_bucket{le="0.5"}[5m])
              )
              /
              sum by (module_identifier) (
                rate(module_invocations_seconds_count[5m])
              )
            )
          ) > 0.05
        for: 10m
        labels:
          severity: warning
          service: shop-app
        annotations:
          summary: "Module {{ $labels.module_identifier }} is outside its latency SLO"
          description: "More than 5% of module invocations exceeded 500 ms in the evaluation window."
```

This alert evaluates the **ratio of invocations exceeding the threshold**, not the estimated p95. It is well suited for expressing the SLO directly. In production, you can add a volume guard, filter by environment/job, and consider multiple time windows to avoid alerts triggered by very low traffic.

### 9.2. Validating Rules Before Loading

Save the rules into a YAML file loaded by Prometheus via `rule_files`. Use `promtool` to validate syntax:

```bash
promtool check rules alerting-rules.yml
```

Once loaded, inspect Pending/Firing status in the Prometheus Alerts page. Prometheus evaluates rules periodically; Alertmanager receives firing alerts to group, deduplicate, silence, and send notifications according to configuration.

## 10. Duration Alerting and Low Traffic

Percentiles over small sample sets fluctuate heavily. For example, if the `notifications` module receives only 2 invocations in 5 minutes, a single 1.5-second invocation can spike p95 even without a sustained trend. Therefore, choose a measurement window long enough relative to traffic and scrape interval, use `for` to filter out brief spikes, consider a volume guard, and define separate policies for low-traffic modules.

Do not apply a single global volume guard to all modules without considering importance. A payment module may have few invocations, yet every slow one has a major impact. In such cases, use a longer window or a dedicated synthetic probe instead of ignoring the module due to low traffic.

## 11. Designing the Grafana Dashboard

A module duration operations dashboard should quickly answer: which module is slow, since when, how many invocations are affected, and which traces explain the cause.

| Panel | Query / Data | Purpose |
| --- | --- | --- |
| p50/p95/p99 by module | `histogram_quantile()` from `module_invocations_seconds_bucket` | View latency distribution and tail |
| Invocation rate | `rate(module_invocations_seconds_count[5m])` | Understand traffic volume and sample reliability |
| Ratio below SLO threshold | Bucket `le="0.5"` divided by `_count` | Track the SLI directly |
| Ratio above threshold | `1 - good_ratio` | Track latency error budget |
| Top modules by p95 | p95 sorted descending | Prioritize investigating slow modules |
| Error/trace links | Trace backend and correlated logs | Jump from aggregated signals to a specific invocation |

Include template variables for `service`, `environment`, `module_identifier`, and time range. Keep module ID as the primary label; do not put `traceId`, `spanId`, or `orderId` into metric labels to avoid high cardinality.

When a histogram has many buckets, the number of time series grows with the number of modules, invocation types, and buckets. Enable only the buckets needed for SLOs and required quantile accuracy. If dashboards perform many repeated queries, consider recording rules to precompute p95 or SLIs per module.

## 12. From Alert to Trace: Finding the Root Cause of a Slow Module

An alert tells you which module has high duration across invocations, but does not explain why on its own. When you receive an alert:

1. Open the dashboard and confirm when p95 and the threshold-exceeding ratio started rising.
2. Check invocation rate and instance count; rule out scrape errors or overly low traffic.
3. Open traces with the corresponding `module.identifier` during the affected time window.
4. Inspect child spans to determine whether time is spent in the database, HTTP client, message broker, or a dependent module.
5. Correlate with deployments/versions, CPU, memory, GC, thread pools, and connection pools.
6. Compare against the module graph and `GET /actuator/modulith` to verify the running build's dependencies.
7. If the module span is an event consumer, check listener duration and backlog/event publication state using the corresponding tools.

Example trace:

```text
HTTP POST /orders
  orders module entry          920 ms
    inventory module entry     610 ms
      database query           540 ms
    orders save and publish    120 ms
```

In this example, `orders` duration includes the synchronous call to `inventory`; `inventory` in turn spends most of its time waiting on the database. The two nested durations must not be summed to 1,530 ms. The trace points to a more specific investigation path: the database call inside `inventory`.

If `notifications` processes events asynchronously, it may appear in a separate trace or have trace links depending on how propagation is configured. Do not assume a producer span's duration includes the full time until the listener finishes.

## 13. Choosing Severity and Reducing Alert Noise

Prometheus recommends alerting on symptoms that affect users, keeping the number of actionable alerts small, and providing dashboards to diagnose root causes. For module duration, you can tier severity as follows:

| Level | Illustrative Condition | Action |
| --- | --- | --- |
| Dashboard only | Brief p95 fluctuation, SLO still met | Monitor trend |
| Warning | p95 exceeds threshold for 10 minutes or SLI begins violating | Inspect traces and deployments |
| Critical / page | User-flow SLO is significantly violated or module latency causes clear business impact | On-call investigates and mitigates impact |

Do not create a separate alert for every module and every span type without a concrete action. Group alerts by `service` and `module_identifier` in Alertmanager; add annotations including p95, threshold, evaluation window, and links to internal dashboards/runbooks. Do not put dynamic IDs in alert labels.

## 14. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| No `module.invocations` | No module invocation instrumented or meter handler not generating metrics | Check Insight/Observability, module API, and `ObservationRegistry` |
| Timer exists without `_bucket` | Histogram not enabled or registry not exporting classic buckets as configured | Enable histogram/SLO buckets and check `/actuator/prometheus` |
| p95 query returns no data | Wrong metric/label, missing bucket, no samples yet, or mismatched filter | Check exposition and progressively drop label filters to isolate |
| Very high p95 on low-traffic module | Small sample size, one outlier invocation dominates the percentile | Use a volume guard / longer window or synthetic probe |
| Service-wide p95 is low while one module is high | Aggregation dropped `module_identifier` or low-traffic module is drowned out | Preserve module ID in `group by` and view per module |
| Averaging p95 across instances yields strange results | Averaging individual percentiles | Aggregate histogram buckets before `histogram_quantile()` |
| Flapping alert | Window too short, missing `for`, unstable traffic | Increase window/`for` and check volume guard |
| Alert firing but users see no slowdown | Nested module spans or slow part does not yet affect end-to-end latency | Inspect traces and page only on user SLOs |
| Module span finishes before async task | Method returns before pipeline/listener completes | Instrument completion lifecycle or monitor consumers separately |
| Cannot find traces from alert | Incomplete sampling, export, or context propagation | Check sampling, trace exporter, and correlation |
| Series explosion after adding a label | Using `module.method`, IDs, or dynamic values as metric labels | Keep tags low-cardinality and use traces/logs for details |
| Missing 500 ms SLO bucket | Exact 500 ms bucket not configured | Add `500ms` to `management.metrics.distribution.slo.module.invocations` |

## 15. Hands-On Lab: Creating an Alert for the `orders` Module

**Scenario:** `shop-app` has `orders`, `inventory`, `payments`, and `notifications`. The illustrative target is for 95% of `orders` invocations to complete within 500 ms. Prometheus scrapes metrics from `/actuator/prometheus`.

| Step | Action | Completion Criteria |
| --- | --- | --- |
| 1 | Enable Spring Modulith Insight/Observability and Prometheus registry | Application exports module observation metrics |
| 2 | Generate traffic through the `orders` module API | Samples appear in Timer `module.invocations` |
| 3 | Enable histogram and `500ms` bucket | Exposition includes `module_invocations_seconds_bucket{le="0.5"}` |
| 4 | Inspect `/actuator/metrics/module.invocations` | Tag `module.identifier=orders` is present |
| 5 | Write PromQL for p95 by module | Query returns p95 per `module_identifier` |
| 6 | Write PromQL for good ratio | Calculates share of invocations within 500 ms |
| 7 | Load alert rules and run `promtool check rules` | Rules are valid and show Pending/Firing based on data |
| 8 | Simulate database slowdown in staging | p95/SLI reflects the controlled change |
| 9 | Open traces for the `orders` module | Identify the slow child span |
| 10 | Cross-check module graph/Actuator | Confirm running dependencies and finalize runbook |

### 15.1. Self-Check Questions

1. **Where does Spring Modulith attach the module ID?** Module entry spans/observations use `module.identifier`, `module.name`, and `module.invocation-type`.
2. **What is the default meter name for module invocation observations?** `module.invocations`.
3. **Why is a histogram needed to compute p95 in Prometheus?** Histograms store observation counts per bucket, allowing aggregation across instances before computing quantiles with `histogram_quantile()`.
4. **Why shouldn't you average p95 across instances?** Percentiles cannot be summed or averaged directly; buckets must be aggregated before computing quantiles.
5. **What does the `le="0.5"` bucket represent?** The number of invocations with duration less than or equal to 0.5 seconds.
6. **Why is a volume guard needed?** To avoid strong alerts based on too few observations; low-traffic modules need separate policies.
7. **Is module span duration the same as end-to-end request latency?** No. It measures the invocation at the module entry; it may include synchronous downstream calls but does not automatically include asynchronous work running after the method returns.
8. **When an alert fires for increased `orders` module duration, what should you do next?** Open traces by module ID, inspect child spans, check dependencies, database/HTTP calls, and compare with the module graph.

## 16. Key Takeaways

To alert when module span duration increases, first ensure module invocation observations are instrumented and the `module.invocations` Timer is recorded. Use `module.identifier` as the aggregation dimension to identify which module is slow; enable histograms/SLO buckets in Micrometer to compute p95 and threshold compliance ratios.

PromQL must aggregate histogram buckets by `le` and `module_identifier` before calling `histogram_quantile()`. With a 95% within 500 ms SLO, the `le="0.5"` bucket allows calculating the ratio of compliant invocations; alert when the exceedance ratio stays above 5% long enough with sufficient traffic. Use `for`, volume guards, and appropriate severity to reduce alert noise.

Alerts tell you **which module has increased duration**; traces help pinpoint **which sub-operation is slow**. Combine module entry spans, Prometheus, Grafana, Actuator, and the module graph to inspect both runtime behavior and dependency structure. Always distinguish synchronous invocation duration from asynchronous work, and only page when there is significant impact on users or business-flow SLOs.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry spans, tags, and observability.
- [Spring Modulith — `ModulithContext` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html): default convention name `module.invocations`.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Observation metrics, histograms, percentiles, SLO buckets, and Actuator metrics endpoint.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): buckets, `histogram_quantile()`, aggregation, and quantile accuracy.
- [Prometheus — Alerting practices](https://prometheus.io/docs/practices/alerting/): symptom-based alerting, noise reduction, and dashboard links.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels, annotations, and pending/firing states.
