# Displaying Spring Boot and Micrometer Metrics by Their Actual Names

## 1. Objective: the dashboard must query the exact metrics the application actually exports

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents. Within the **Application Dashboards** chapter, this lesson focuses on **identifying Spring Boot/Micrometer metrics by their actual names in Prometheus**, then using the exact names and labels in PromQL to build dashboards.

A dashboard may display No data even when the application is running normally. A common cause is that the query uses metric names from generic docs or a different version while Prometheus stores names normalized by the registry, or the query filters on a label the application does not export. For example, a Micrometer meter name may be **http.server.requests**, whereas Prometheus series are typically named **http_server_requests_seconds_count**, **http_server_requests_seconds_sum**, and when histograms are enabled, **http_server_requests_seconds_bucket**.

This lesson helps you:
1. Distinguish **Micrometer meter name**, **Prometheus metric name**, **series**, and **labels/tags**.
2. Use Actuator to inspect metrics registered by the application and Prometheus exposition data.
3. Verify Prometheus scrapes the right endpoint and attaches needed labels.
4. Identify common Spring Boot metrics: HTTP requests, JVM memory, CPU, uptime, GC, threads, and connection pools.
5. Write PromQL for request rate, error ratio, p95/p99 latency, heap utilization, CPU, and pool saturation.
6. Understand histograms, counters, gauges, timers, and limitations when a metric lacks buckets.
7. Create variables, units, legends, and panels in Grafana based on the real schema.
8. Investigate No data, label mismatches, counter resets, cardinality, and wrong dashboard units.

> **Version note:** The names and labels below are common names from Spring Boot Actuator + Micrometer Prometheus registry. Actual results depend on Spring Boot/Micrometer version, registry, dependencies, application server, histogram configuration, and instrumentation. Always inspect your application's own endpoint before copying queries into a dashboard.

## 2. Four layers to distinguish: meter, metric name, series, and label

| Component | Meaning | Example |
| --- | --- | --- |
| **Micrometer meter name** | Logical name registered by the application | **http.server.requests** |
| **Prometheus metric name** | Name exported by the registry per Prometheus convention | **http_server_requests_seconds_count** |
| **Time series** | A metric name combined with a specific label set | The metric above with `method="GET", status="200"` |
| **Label/tag** | Attribute classifying a series | `application="checkout", uri="/orders/{id}"` |

One meter can produce multiple Prometheus series:
- A Timer usually generates count, sum, and max; and may include buckets when histograms are configured.
- A Counter is usually exported with the **_total** suffix per registry convention.
- A Gauge usually generates one series per label set.
- Each distinct label value produces a distinct time series.

For example, the HTTP server meter can be exported as:

```text
http_server_requests_seconds_count{method="GET",status="200",uri="/orders"} 1240
http_server_requests_seconds_sum{method="GET",status="200",uri="/orders"} 18.42
http_server_requests_seconds_max{method="GET",status="200",uri="/orders"} 0.82
```

If percentile histograms are enabled, buckets are added:

```text
http_server_requests_seconds_bucket{method="GET",status="200",uri="/orders",le="0.1"} 810
http_server_requests_seconds_bucket{method="GET",status="200",uri="/orders",le="0.25"} 1100
http_server_requests_seconds_bucket{method="GET",status="200",uri="/orders",le="+Inf"} 1240
```

This is an illustrative example of data shape; actual measurements, labels, and bucket boundaries must come from the real endpoint.

## 3. Micrometer names are normalized when exported to Prometheus

Micrometer uses logical meter names that can contain dots, e.g., **jvm.memory.used**. The Prometheus registry converts names according to backend naming conventions and appends suffixes representing units/statistic types where appropriate.

| Micrometer meter name | Common Prometheus name | Meaning |
| --- | --- | --- |
| **http.server.requests** | **http_server_requests_seconds_count**, **_sum**, **_max**, and possibly **_bucket** | HTTP server request duration/count |
| **jvm.memory.used** | **jvm_memory_used_bytes** | JVM memory currently used |
| **jvm.memory.max** | **jvm_memory_max_bytes** | Memory limit of memory pool |
| **jvm.threads.live** | **jvm_threads_live_threads** | Number of live JVM threads |
| **jvm.gc.pause** | **jvm_gc_pause_seconds_count**, **_sum**, **_max**, and possibly **_bucket** | GC pause duration |
| **process.cpu.usage** | **process_cpu_usage** | Process CPU ratio |
| **system.cpu.usage** | **system_cpu_usage** | System CPU ratio |
| **process.uptime** | **process_uptime_seconds** | Time process has been running |
| **application.started.time** | **application_started_time_seconds** | Recorded application startup time |
| **jdbc.connections.active** | **jdbc_connections_active** | Active JDBC connections |
| **hikaricp.connections.active** | **hikaricp_connections_active** | Active Hikari connections |
| **hikaricp.connections.pending** | **hikaricp_connections_pending** | Threads waiting for a connection |
| **tomcat.threads.busy** | **tomcat_threads_busy_threads** | Busy Tomcat threads, if Tomcat metrics are enabled |

This table guides exploration, not a guarantee every application exposes every series. For example:
- HikariCP metrics only appear when the application uses HikariCP and its binder is registered.
- Tomcat metrics depend on running on Tomcat with binder/container integration.
- HTTP bucket series only appear when histogram buckets are exported.
- A WebFlux/Netty or other server application will have different container metrics.
- Some versions/registries may differ in suffixes or names; the exposition endpoint is the final source of verification.

## 4. Enabling Spring Boot Actuator and the Prometheus registry

For Prometheus to scrape metrics from Spring Boot, you typically need Actuator and the Micrometer Prometheus registry.

Gradle example:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

With Maven, add the corresponding dependencies for Spring Boot Actuator and the Micrometer Prometheus registry via your Spring Boot project's dependency management.

Example application configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  metrics:
    tags:
      application: checkout
      environment: prod
```

In this configuration:
- The Prometheus endpoint is exposed via Actuator.
- Two common tags `application` and `environment` are added to metrics supported by the registry.
- The endpoint must still be protected per internal security policy.

If Actuator uses a different base path, a dedicated management port, or Spring Security, the URL and scrape permissions must match the actual configuration. Never expose metrics endpoints publicly on the Internet just for Grafana to reach them; typically Prometheus scrapes over an internal network with authentication/TLS or appropriate protection.

## 5. Distinguishing two inspection endpoints: `/actuator/metrics` and `/actuator/prometheus`

These two endpoints serve two different purposes.

| Endpoint | Purpose | Naming format |
| --- | --- | --- |
| **/actuator/metrics** | Lists logical meter names registered in Micrometer | **http.server.requests** |
| **/actuator/metrics/{name}** | Shows measurements and available tags of one meter | Logical meter name |
| **/actuator/prometheus** | Exposition format for Prometheus to scrape | **http_server_requests_seconds_count** |

Example inspecting the HTTP meter:

```bash
curl -s http://localhost:8080/actuator/metrics/http.server.requests
```

A response may include measurements and available tags. Response shape depends on version and active tags.

Inspecting exposition output:

```bash
curl -s http://localhost:8080/actuator/prometheus
```

Look directly for lines starting with `http_server_requests`, `jvm_memory`, `process_cpu`, or `hikaricp_connections`. `# HELP` lines describe the metric; `# TYPE` lines indicate the Prometheus type; sample lines show labels and values.

**Rule of thumb:** use `/actuator/metrics` to understand logical meters and tags; use `/actuator/prometheus` to get the exact series names Prometheus/Grafana must query.

## 6. Configuring Prometheus to scrape the right endpoint

A minimal scrape job:

```yaml
scrape_configs:
  - job_name: spring-boot
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets:
          - checkout:8080
```

Prometheus attaches scrape labels such as `job` and `instance`. For example:
- `job="spring-boot"` comes from `job_name`.
- `instance="checkout:8080"` usually comes from the target address.
- `application` and `environment` can come from Micrometer common tags if configured.
- Other labels can be added via scrape relabeling or service discovery.

If the application uses HTTPS, basic auth, bearer tokens, Kubernetes service discovery, or a separate management port, the scrape config must reflect those connection and authentication details. Do not copy demo configs into production while omitting TLS/authentication.

### 6.1. Checking scrape status

In the Prometheus UI:
1. Open **Status → Targets**.
2. Find the Spring Boot job.
3. Verify the target is UP.
4. Check scrape error, last scrape, and scrape duration.
5. Open the Graph/Expression browser and run:

```promql
up{job="spring-boot"}
```

`up=1` only proves scraping the endpoint succeeded at that scrape; it does not prove every business metric is registered or has non-empty samples.

## 7. Default labels and common tags: do not assume `application` exists

HTTP metrics typically include tags such as `method`, `status`, `uri`, `outcome`, and `exception`. Exact tags depend on instrumentation/version. Scrape labels typically include `job` and `instance`. Application-configured common tags may add `application`, `environment`, `region`, and `team`.

For example, a query with `application="checkout"` only works if that label actually exists on the series. If common tags are not configured, this query may return empty:

```promql
http_server_requests_seconds_count{application="checkout"}
```

Whereas if the actual series only has `job` and `instance`, the appropriate query may be:

```promql
http_server_requests_seconds_count{job="spring-boot"}
```

Check labels in Explore or Prometheus table view. A label that does not exist on the series cannot be conjured simply by typing its name in a query.

### 7.1. URI must have controlled cardinality

HTTP instrumentation usually tries to use route templates such as `/orders/{id}` instead of raw paths `/orders/12345`. If custom instrumentation puts user IDs or order IDs into `uri`, series counts can explode quickly.

Check actual `uri` values. Do not use raw paths, emails, tokens, or request IDs as high-cardinality labels.

## 8. HTTP request metrics: count, sum, max, and histogram buckets

The common Micrometer meter for server requests is `http.server.requests`. In Prometheus, series typically use the prefix `http_server_requests_seconds`.

| Series | Meaning | Used for |
| --- | --- | --- |
| **http_server_requests_seconds_count** | Number of recorded observations/requests | Request count/rate |
| **http_server_requests_seconds_sum** | Total request duration, in seconds | Mean latency over a window |
| **http_server_requests_seconds_max** | Latest max value per timer window/behavior | Observing outliers, not a substitute for histogram |
| **http_server_requests_seconds_bucket** | Observations less than or equal to each bucket boundary | Quantiles and SLO bucket calculation |

`count` and `sum` series are normally present on a Timer. Bucket series require proper histogram configuration; without `_bucket` suffixes, you cannot run `histogram_quantile` on that metric.

Commonly seen labels include `method`, `status`, `outcome`, `uri`, and `exception`; check real output before filtering.

## 9. Request rate panel: requests per second

The `count` counter is a cumulative value. Use `rate()` to compute the per-second growth rate while handling counter resets:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job="spring-boot"
  }[5m])
)
```

To use Grafana's adaptive interval:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job=~"$job"
  }[$__rate_interval])
)
```

The panel unit should be **requests/second** or `req/s`. You can group by `method`, `uri`, `status` if analysis requires it. Do not group by all labels simultaneously if that produces too many series.

Use `increase(counter[5m])` when the question is the number of events in a 5-minute window; use `rate(counter[5m])` when you need average speed per second over the window.

## 10. Error ratio panel: HTTP 5xx ratio

If the series has a `status` label, query the ratio of 5xx responses to total responses:

```promql
100 *
sum(
  rate(http_server_requests_seconds_count{
    job="spring-boot",
    status=~"5.."
  }[5m])
)
/
clamp_min(
  sum(
    rate(http_server_requests_seconds_count{
      job="spring-boot"
    }[5m])
  ),
  1e-9
)
```

The unit is **percent (0–100)**. If the metric uses a different label, e.g., only `outcome`, change the matcher to match the real schema. Matcher `status=~"5.."` only makes sense when the `status` label holds string HTTP codes like `500`, `503`.

You can display error ratio by URI:

```promql
100 *
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job="spring-boot",
    status=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (uri) (
    rate(http_server_requests_seconds_count{
      job="spring-boot"
    }[5m])
  ),
  1e-9
)
```

If traffic is 0, the denominator approaches 0; `clamp_min` prevents undefined division but does not turn absence into proof the service is healthy. Panels should distinguish No data/No traffic from 0% errors.

When you want to display 0% if traffic exists without 5xx series yet, you can use **or vector(0)** on the aggregated numerator. Do not apply this trick mechanically per URI: `vector(0)` does not generate a zero series for every URI currently receiving traffic. For per-route breakdowns, preserve the route set from the total-requests query and merge/reconcile intentionally.

## 11. p50, p95, and p99: only use histograms when buckets exist

To compute p95 HTTP server latency by route:

```promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{
      job="spring-boot"
    }[5m])
  )
)
```

For p99, change the quantile to `0.99`; for p50, use `0.50`.

Key points:
- Keep label `le` in `sum by`, as it holds the bucket boundary.
- `rate()` applies to bucket counters before aggregating.
- You can additionally group by `application` or `method` if the label exists and series count remains manageable.
- `histogram_quantile` results are estimates based on bucket boundaries.
- Timer units in Prometheus are typically seconds; choose seconds or milliseconds consistently in Grafana.

### 11.1. Enabling percentile histograms

Micrometer can configure histograms for timers per specific metric. Spring Boot properties example:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
```

Depending on version, distribution/SLO bucket configs may vary. After enabling:
1. Restart/deploy per standard procedure.
2. Call application endpoints to generate request observations.
3. Verify `/actuator/prometheus` has `_bucket` suffixes.
4. Verify Prometheus has scraped samples.
5. Run the p95 query in Explore.

Do not assume a meter has buckets simply because it is a Timer. Without `_bucket`, `histogram_quantile` queries have no valid data.

### 11.2. Summary quantiles vs. histograms

A Summary can export client/process-computed quantiles. Quantiles from multiple instances **cannot be summed or averaged to produce a service-wide quantile**. Histogram buckets can be summed across relevant dimensions and then used to compute quantiles in Prometheus. Therefore, for service-level dashboards across multiple replicas, histograms are generally the better choice for aggregating p95/p99.

## 12. Mean latency: use sum/count, not average of averages

Mean latency over a window:

```promql
sum(rate(http_server_requests_seconds_sum{job="spring-boot"}[5m]))
/
sum(rate(http_server_requests_seconds_count{job="spring-boot"}[5m]))
```

This is total request duration divided by total requests in the window. Across multiple instances, aggregate total `sum` and total `count` before dividing.

Do not average per-instance mean latencies because instances carry different request volumes. An instance with 10 requests and an instance with 10,000 requests must not have equal weight.

Mean helps understand the average level; p95/p99 help reveal tail latency. Do not substitute one for the other.

## 13. JVM heap: bytes used vs. max

Common metrics:
- `jvm_memory_used_bytes`
- `jvm_memory_committed_bytes`
- `jvm_memory_max_bytes`

The `area` label usually separates `heap` and `nonheap`; the `id` label can distinguish memory pools.

Heap used:

```promql
sum by (application) (
  jvm_memory_used_bytes{area="heap"}
)
```

Heap utilization relative to max:

```promql
100 *
sum by (application) (
  jvm_memory_used_bytes{area="heap"}
)
/
sum by (application) (
  jvm_memory_max_bytes{area="heap", application=~".+"} > 0
)
```

The query above assumes the `application` label exists. If not, remove that label from selectors and `by`. Some memory pools have undefined max; do not treat negative values or missing max as available capacity. Inspect raw samples and avoid division by 0.

In Grafana:
- Unit: bytes for used/committed/max.
- Unit: percent (0–100) for utilization queries already multiplied by 100.
- Use Time series for trends, Stat/Gauge for current values.
- Separate heap and non-heap into two panels to avoid mixing meanings.

## 14. CPU: process usage and system usage

Micrometer typically provides:
- `process_cpu_usage`: process CPU utilization, typically in the 0–1 range.
- `system_cpu_usage`: system CPU utilization, typically in the 0–1 range.

Display process CPU as a percentage:

```promql
100 * process_cpu_usage{job="spring-boot"}
```

System CPU:

```promql
100 * system_cpu_usage{job="spring-boot"}
```

If Grafana unit is already set to percent (0–1), keep the raw query and configure the unit accordingly. If the query multiplies by 100, use percent (0–100). Do not multiply by 100 while also selecting an auto-scaling unit.

CPU usage may be unavailable on some platforms/runtimes or have missing samples. This is a gauge—do not apply `rate()` as if it were a counter. Check target and metric presence before concluding CPU is 0.

## 15. Uptime, startup, threads, and GC

Common JVM/process metrics:

| Prometheus metric | Meaning | How to display |
| --- | --- | --- |
| `process_uptime_seconds` | How long the process has been running | Stat or Time series |
| `application_started_time_seconds` | Recorded startup duration | Stat in seconds |
| `jvm_threads_live_threads` | Current live threads | Time series |
| `jvm_threads_daemon_threads` | Daemon threads | Time series |
| `jvm_threads_peak_threads` | Peak threads | Stat/Time series |
| `jvm_gc_pause_seconds_count` | Number of GC pause observations | Rate |
| `jvm_gc_pause_seconds_sum` | Total GC pause time | Rate/seconds per second |

Example GC pause events per second:

```promql
rate(jvm_gc_pause_seconds_count{job="spring-boot"}[5m])
```

Accumulated GC pause time increase per second:

```promql
rate(jvm_gc_pause_seconds_sum{job="spring-boot"}[5m])
```

The `rate(sum)` result has units of seconds of pause per second. This is not CPU percentage. If you need p95 GC pause, corresponding histogram buckets must be exported; `count`/`sum` alone cannot reconstruct quantiles.

## 16. Connection pool: HikariCP and JDBC

If the application uses HikariCP, common series include:
- `hikaricp_connections_active`
- `hikaricp_connections_idle`
- `hikaricp_connections_pending`
- `hikaricp_connections_max`
- `hikaricp_connections_min`

Active connections:

```promql
hikaricp_connections_active{job="spring-boot"}
```

Pool utilization:

```promql
100 *
hikaricp_connections_active{job="spring-boot"}
/
hikaricp_connections_max{job="spring-boot"}
```

Threads waiting for a connection:

```promql
hikaricp_connections_pending{job="spring-boot"}
```

Active and max metrics must be matched across the same labels such as `pool`, `instance`, `application`. If multiple pools exist, group/filter by the `pool` label when present. Do not aggregate `active` across all pools and divide by `max` of a single pool.

Some applications expose generic JDBC metrics like `jdbc_connections_active`, `jdbc_connections_idle`, `jdbc_connections_max`, though names and binders depend on configuration. HikariCP metrics only exist if the datasource actually uses Hikari and the registry binds the pool.

## 17. Custom metrics: application-chosen names must still be checked after export

Applications can register Counters, Timers, Gauges, or DistributionSummaries via Micrometer.

Timer example:

```java
Timer.builder("payment.processing")
    .description("Time spent processing a payment")
    .tag("provider", provider)
    .register(meterRegistry)
    .record(() -> paymentService.process(request));
```

Prometheus names typically start like `payment_processing_seconds_*`, such as `_count`, `_sum`, `_max`, and `_bucket` if histograms are enabled. Final names depend on registry conventions and meter type.

Counter example:

```java
Counter.builder("checkout.completed")
    .tag("channel", channel)
    .register(meterRegistry)
    .increment();
```

Prometheus series typically appear as `checkout_completed_total` with `channel` labels.

For custom metrics:
- Use names describing **the measured quantity**, without embedding dynamic values in the name.
- Use clear units, e.g., seconds, bytes, items.
- Tags must have a bounded value set.
- Do not add user ID, email, order ID, raw URL, or trace ID as tags.
- Check `/actuator/metrics` and `/actuator/prometheus` after registering meters.
- Do not assume `@Timed` automatically enables histograms; configure distribution appropriately if buckets are needed.

## 18. Dashboard variables: selecting job, application, and instance

Dashboards commonly need variables:
- `job`: Prometheus scrape job.
- `application`: common tag if exported by the app.
- `instance`: target instance.
- `environment`: common tag or external label if configured.

Variable query examples in Grafana:
- Job: `label_values(up, job)`
- Instance by job: `label_values(up{job=~"$job"}, instance)`
- Application: `label_values(http_server_requests_seconds_count, application)` — use only if the `application` label exists.

In panel PromQL, use variables:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job=~"$job",
    instance=~"$instance"
  }[$__rate_interval])
)
```

Check Query preview after selecting single value, multi-value, and All. If the `application` variable has no values, go back and check actual common tags and labels; do not add fake filters to hide a schema mismatch.

For multi-value, use a regex matcher like **job=~"$job"**; verify the All value (usually regex `.*`) and query preview to ensure queries do not expand beyond dashboard scope.

## 19. Spring Boot dashboard layout by operational questions

An application dashboard should answer quickly: is the app being scraped, how is traffic doing, are errors rising, how is latency, is the runtime exhausting resources, and is the dependency pool bottlenecked?

| Area | Suggested panel | Metric/query |
| --- | --- | --- |
| **Availability** | Scrape status | `up{job="spring-boot"}` |
| **Traffic** | Request rate by route | `rate(http_server_requests_seconds_count[...])` |
| **Errors** | 5xx ratio | 5xx count / total count |
| **Latency** | p50/p95/p99 | Histogram buckets |
| **JVM memory** | Heap used/max/utilization | `jvm_memory_*_bytes` |
| **CPU** | Process/system CPU | `process_cpu_usage`, `system_cpu_usage` |
| **GC/threads** | Pause rate, live threads | `jvm_gc_pause_seconds_*`, `jvm_threads_live_threads` |
| **Database** | Active/pending/max pool | `hikaricp_connections_*` or JDBC metrics |

Suggested layout:
1. Top row: availability, request rate, error ratio, p95 latency.
2. Second row: request breakdown by method/URI/status and p99 latency.
3. Third row: heap, CPU, GC pause, and thread count.
4. Fourth row: Hikari/JDBC pool, dependency latency, and custom business metrics.

Use:
- **Time series** for trends/rates/latency.
- **Stat** for a single aggregated value in the time range.
- **Gauge** for utilization with clear thresholds.
- **Table** for route/status breakdowns.
- **Logs/trace links** to drill down from metric spikes to specific events.

Do not create panels just to display every possible metric. Each panel should answer an operational question and have a clear title, unit, legend, and scope.

## 20. Units, legends, and transformations in Grafana

A correct query can still mislead if panel formatting is wrong.

| Data | Unit to use | Notes |
| --- | --- | --- |
| Request rate | req/s | Query uses `rate(counter[...])` |
| Error ratio | percent (0–100) | Query already multiplied by 100 |
| Latency | seconds or milliseconds | Pick the right scale; do not convert units twice |
| Heap used/max | bytes (IEC/SI per dashboard standard) | Do not label MB if query returns unformatted bytes |
| CPU usage | percent | Check whether query is 0–1 or 0–100 |
| Threads/connections | short/integer | Do not display as seconds |
| GC pause rate | seconds/second or events/s | State semantics clearly |

Legends should include helpful labels such as `{{uri}}`, `{{method}}`, `{{instance}}`; do not stuff too many dimensions. Transformations like Organize fields, Rename, Join, or Reduce only adjust how panel results are presented; they cannot create metrics/labels missing from Prometheus.

When joining multiple queries:
- Use meaningful field/key names at the same granularity.
- Do not join request-level data with instance-level data just because field names match.
- Check for nulls/missing series.
- Avoid transforms that drop important labels needed for drilldown.

## 21. Cardinality, labels, and sensitive data

Every label combination creates a series. Attaching nearly unique values to labels causes series counts to skyrocket, straining Prometheus and slowing dashboards.

Generally appropriate labels:
- application/service
- environment
- region/cluster
- method
- status/outcome
- route templates with bounded value sets
- pool names in small numbers

Avoid labels:
- user ID, email, session ID
- trace ID, request ID
- raw URLs containing path parameters/query strings
- dynamic SQL text
- exception messages containing input data

To correlate specific requests, use logs/traces and trace IDs; never turn trace ID into a metric label. Metrics are meant for aggregating along cardinality-controlled dimensions.

## 22. Case study: dashboard shows No data even though Actuator has metrics

A production Spring Boot dashboard shows no request rate. The application is running and the health endpoint reports UP.

### 22.1. Hypotheses

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Target DOWN | Wrong host/path/port, auth/TLS, or endpoint not exposed | Prometheus Targets |
| Target UP but HTTP series absent | No request observations yet or meter not bound | Call app endpoints, check Actuator |
| Query uses `http.server.requests` | Using logical Micrometer name instead of Prometheus name | Inspect exposition |
| Query filters `application="checkout"` but label missing | Common tag not configured | Inspect sample labels |
| p95 query has no data | Histogram buckets not exported | Search for `_bucket` |
| Metric has data in Prometheus but Grafana shows No data | Wrong datasource, time range, or query variables | Explore and Query Inspector |
| Only some routes have data | Different URI tags or instrumentation | Inspect `uri`, `method`, `status` |
| Abnormal heap utilization | Undefined max memory or wrong division query | Check `jvm_memory_max_bytes` |
| CPU always 0/No data | Metric unsupported or wrong label query | Check raw exposition |
| Hikari panel empty | App uses another pool or binder absent | Check `/actuator/metrics` |

### 22.2. Investigation procedure

1. Open Prometheus **Status → Targets**, confirm target is UP and scrape path is right.
2. Call `/actuator/metrics` to view logical meters.
3. Call `/actuator/metrics/http.server.requests` to inspect measurements/tags if the meter exists.
4. Call `/actuator/prometheus` and find the actual exported names.
5. In Prometheus Explore, run an unfiltered query first, e.g., `http_server_requests_seconds_count`.
6. Expand sample labels and identify `job`, `instance`, `application`, `environment`, `uri`, `status`.
7. Run the query with minimal matchers, then add filters one by one.
8. For p95, check for `_bucket`; if absent, configure histograms and verify again.
9. In Grafana, inspect datasource, dashboard time range, variables, and Query Inspector.
10. Set the right unit and reload the panel.

**Lesson:** Actuator health UP does not mean HTTP metrics already have samples; metrics existing in Actuator do not mean Prometheus scraped successfully; successful scraping does not mean Grafana queries use the right names/labels.

## 23. Hands-on lab: building a Spring Boot dashboard from the real schema

Work on a sandbox application or an authorized environment. Never expose production management endpoints publicly to run lab exercises.

### Step 1 — Prepare the application

Verify Actuator and Prometheus registry dependencies. Expose the `prometheus` endpoint via a secured management interface. If the application already has configuration, record base path, port, and authentication instead of modifying them arbitrarily.

### Step 2 — Discover meter names

Call `/actuator/metrics`. Record actual meters:
- `http.server.requests`
- `jvm.memory.used`
- `process.cpu.usage`
- `jvm.gc.pause`
- `hikaricp.connections.active` if using HikariCP.

Pick at least three meters and inspect their available tags.

### Step 3 — Discover Prometheus exposition

Call `/actuator/prometheus`. Find the corresponding series. Build a table:
- Meter name.
- Prometheus series name.
- Type/HELP.
- Actual labels.
- Unit.
- Whether buckets exist.

Do not guess names from meter names; copy verified names.

### Step 4 — Verify scraping

Add/check the Prometheus job with `metrics_path: /actuator/prometheus`. Confirm target UP and `up=1`. Check the latest scrape timestamp.

### Step 5 — Query request rate

In Prometheus/Grafana Explore, run:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
)
```

If metric names or labels differ, substitute real data. Set unit `req/s`.

### Step 6 — Query error ratio

Use the `status` label if it exists. Compare 5xx rate to total request rate; test while traffic is flowing and verify the denominator is non-zero.

### Step 7 — Query p95

Check `_bucket` first. If present, run `histogram_quantile(0.95, ...)`; if missing, enable percentile histograms for the HTTP timer per your version's config and re-check exposition after the app records observations.

### Step 8 — Add JVM and pool panels

Create panels for heap used/max, process CPU, GC pause, live threads, and Hikari active/pending/max if metrics exist. Clearly document units and labels used to join/group.

### Step 9 — Create variables

Create `job` and `instance` variables from real labels. Only create `application`/`environment` variables if those labels exist. Test single-select, multi-select, and All; check query preview.

### Step 10 — Design and verify the dashboard

Arrange panels as availability → traffic/errors/latency → JVM → dependencies. Use justified units, legends, and thresholds. Change time ranges and variables to confirm queries still return proper series.

### Step 11 — Save and readback

Save the dashboard per permissions. If provisioning/Git manages dashboards, update the source via the proper workflow. Reload and inspect panel titles, queries, variables, units, and links.

## 24. Quick diagnostic table

| Symptom | Common cause | Action |
| --- | --- | --- |
| `/actuator/metrics` lacks meter | Binder/dependency/instrumentation not registered | Check registry and instrumentation modules |
| `/actuator/metrics` has meter but Prometheus lacks series | Registry/export endpoint disabled or wrong scrape | Check `/actuator/prometheus` and Targets |
| Query with dots returns No data | Using Micrometer name in PromQL | Use exported name from exposition |
| `_bucket` query empty | Histogram disabled or metric has no buckets | Configure histogram, verify after scrape |
| `application` label missing | Common tag or relabel not declared | Inspect sample labels |
| `uri` creates thousands of series | Raw path contains dynamic IDs | Use route templates, control tags |
| Request rate negative/jumps weirdly | Counter reset or scrape gap | Use `rate`, check restarts and scrape health |
| p95 differs between instance and service | Wrong aggregation or different histogram buckets | Keep `le`, sum buckets before `histogram_quantile` |
| Unreasonable mean latency | Average-of-averages | Sum `rate(sum)` divided by sum `rate(count)` |
| CPU panel exceeds 100% | Query/unit scaled by 100 twice or different semantics | Check raw 0–1 values and unit |
| Heap utilization over 100% | Undefined max or wrong pool aggregation | Check `area`, `id`, max values |
| Hikari panel No data | Using another datasource pool or binder missing | Check actual metric names |
| Hikari utilization wrong | Mixing active/max across pools/instances | Match on the same pool/instance labels |
| Grafana No data while Prometheus has data | Datasource, time range, variables, or query syntax | Explore and Query Inspector |
| Dashboard slow | Too many labels/cardinality and too many series | Reduce dimensions, use aggregation |
| Route breakdown missing routes | Metric uses different `uri` label or custom instrumentation | Inspect label keys |
| `up=1` but request metrics empty | Scraped successfully but no observations yet | Generate traffic and inspect meter |
| GC p95 has no data | No histogram buckets | Enable histogram if quantile is truly needed |

## 25. Pre-release checklist for a Spring Boot dashboard

- [ ] I distinguish Micrometer meter names from Prometheus metric names.
- [ ] I verified series names in `/actuator/prometheus`.
- [ ] I inspected meters and tags in `/actuator/metrics`.
- [ ] Prometheus scrapes the right path, port, auth/TLS, and target is UP.
- [ ] I know which labels come from Micrometer common tags and which come from Prometheus scraping.
- [ ] Queries do not assume `application`, `environment`, or `uri` if labels do not exist.
- [ ] HTTP request count/rate uses the `_count` series.
- [ ] Error ratio uses schema-accurate `status`/`outcome` labels with a valid denominator.
- [ ] p95/p99 uses existing `_bucket` series and keeps the `le` label.
- [ ] I do not aggregate Summary quantiles across instances like histograms.
- [ ] Mean latency uses total sum divided by total count.
- [ ] JVM heap queries use accurate `area`/`id` and valid max.
- [ ] CPU queries and Grafana units do not scale twice.
- [ ] GC pause, threads, and connection pool panels are only added when metrics exist.
- [ ] Hikari active/max are paired by matching `pool`/`instance` labels.
- [ ] Custom metric names and units are verified after export.
- [ ] Labels have controlled cardinality and contain no IDs/PII/trace IDs.
- [ ] Variables pull values from real labels and query preview has been tested.
- [ ] Panels have clear titles, legends, units, time ranges, and aggregations.
- [ ] Dashboard has been Saved/reloaded; Viewer permissions and provisioning verified.

## 26. Self-assessment questions and reference answers

**Question 1 — metric naming:** Why might meter `http.server.requests` in Micrometer appear as `http_server_requests_seconds_count` in Prometheus? Which name should be used in Grafana queries?

**Question 2 — endpoints:** Distinguish `/actuator/metrics` and `/actuator/prometheus`. Which shows logical meters, and which verifies series names?

**Question 3 — labels:** Why might a query filtering `application="checkout"` return No data even though the metric exists? Where do you check?

**Question 4 — rate:** Why use `rate(http_server_requests_seconds_count[5m])` to plot RPS? How are counter resets handled?

**Question 5 — histograms:** Why does `histogram_quantile(0.95, ...)` need `_bucket` and label `le`? What if only `_count`, `_sum`, and `_max` exist?

**Question 6 — mean:** Why shouldn't you average per-instance mean latencies? Write the correct aggregated mean formula.

**Question 7 — JVM:** `process_cpu_usage` is usually in the 0–1 range. If the query multiplies by 100, how must the Grafana unit be chosen to avoid double scaling?

**Question 8 — cardinality:** Why not add trace ID or user ID to HTTP request metric labels? Which signals should be used to drill down to a single request?

### 26.1. Reference answers

1. Micrometer uses logical meter names and the Prometheus registry normalizes separators/adds unit and statistic suffixes. Query using the actual series name in `/actuator/prometheus`.
2. `/actuator/metrics` lists logical meters and measurements/tags; `/actuator/prometheus` outputs exposition for Prometheus scraping with metric names/labels.
3. Common tag `application` may not be configured or scrape/relabel may not add the label. Inspect raw samples in Prometheus and the exposition endpoint.
4. `count` is a cumulative counter; `rate` calculates per-second growth rate and handles counter resets within the range. Choose a window suited to the scrape interval.
5. Buckets distribute observations across thresholds; `le` preserves boundaries for aggregation. If only count/sum/max exist, there is insufficient data to compute histogram p95.
6. Instances receive different traffic volumes. Use `sum(rate(sum[5m])) / sum(rate(count[5m]))`, not an average of averages.
7. If the query already multiplies by 100, choose percent (0–100); if kept as 0–1, choose the corresponding fractional percent unit. Do not scale twice.
8. Trace ID/user ID cause extreme cardinality and may expose data. Use logs/traces and trace correlation to drill down into a single request.

**Remember:** **the meter name in code is not necessarily the series name in Prometheus**. Verify via `/actuator/metrics` and `/actuator/prometheus`, inspect actual labels, and only then write PromQL. A reliable dashboard needs exact names, right units, proper aggregations, and accurate semantics for every metric; when investigating a specific request, move from aggregated metrics to logs/traces using proper correlation.
