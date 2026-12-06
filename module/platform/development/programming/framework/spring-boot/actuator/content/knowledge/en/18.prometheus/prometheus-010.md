# Connecting Grafana dashboards and validating queries before alerting

A dashboard displaying charts does not automatically mean the data is trustworthy enough to trigger alerts. A wrong data source, mismatched unit, missing series, or mis-aggregated instances can render plausible-looking graphs that cause false pages or silent outages.

With Spring Boot Actuator, the typical observability flow is: the application exports metrics, Prometheus scrapes and stores them, and Grafana queries Prometheus for visualization. This lesson walks through connecting the pieces, building a small HTTP dashboard, and validating queries before turning them into alert conditions.

## 1. Understanding the connection flow

```mermaid
flowchart LR
    A[Spring Boot Actuator\n/actuator/prometheus] -->|Prometheus actively scrapes| B[Prometheus\nStores time series]
    B -->|Grafana queries API| C[Grafana\nExplore and dashboards]
    B -->|Evaluation queries| D[Alerting evaluator]
    D --> E[Notifications per policy]
```

Arrows depict data flow; in the pull model, Prometheus initiates scrape requests to the application, while Grafana sends query requests to Prometheus.

A Grafana Prometheus data source must point to the **Prometheus server**, not to `/actuator/prometheus`. The Actuator endpoint serves scrape exposition; it does not provide the historical query API Grafana requires.

| Component | Local address example | Role |
|---|---|---|
| Spring Boot application | `http://localhost:8080` | Runs business logic and serves Actuator |
| Scrape endpoint | `http://localhost:8080/actuator/prometheus` | Source of samples for Prometheus |
| Prometheus | `http://localhost:9090` | Scrapes, stores, and executes PromQL |
| Grafana | `http://localhost:3000` | Visualizes and manages corresponding observability features |

These addresses assume every process runs directly on the same host. When using containers or separate machines, evaluate addresses from each process's own network vantage point, not solely from your browser.

## 2. Preparing the data source from Spring Boot

The project needs Actuator and the Prometheus registry, for example with Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
```

Sample test application configuration:

```yaml
spring:
  application:
    name: checkout-service

management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  metrics:
    tags:
      application: ${spring.application.name}
    distribution:
      percentiles-histogram:
        http.server.requests: true
      minimum-expected-value:
        http.server.requests: 5ms
      maximum-expected-value:
        http.server.requests: 10s
      slo:
        http.server.requests: 300ms,1s
```

Histograms are enabled so the dashboard can compute percentiles on the HTTP timer. If you only need counts and average durations, you do not need histograms on every meter. Adjust boundaries and ranges in the example to match service characteristics.

After startup, send some business requests and confirm the export endpoint emits HTTP metrics. Some meters or tag combinations only appear once corresponding activity occurs.

Exposure only governs which endpoints publish over web. Permissions, authentication, management ports, and network restrictions must adhere to your environment's security configuration. Grafana does not need direct access to every management endpoint just to draw metrics dashboards.

## 3. Confirm Prometheus scrapes successfully first

Example `prometheus.yml` for local processes:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: checkout-service
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ['localhost:8080']
```

If Prometheus runs inside a container, `localhost:8080` points inside the Prometheus container. Replace it with a hostname or address reachable by Prometheus. For instance, two containers on one network can use a service name like `checkout-app:8080` when configured in that environment.

Check the Prometheus Targets status page and run:

```promql
up{job="checkout-service"}
```

You should see expected targets and values matching scrape outcomes. `up = 1` confirms scraping succeeded; it does not prove all business functionality is healthy.

Next, verify the HTTP metric actually exists:

```promql
http_server_requests_seconds_count{job="checkout-service"}
```

If `up` succeeds yet this metric is missing, check metric names, meter filters, and instrumentation traffic before moving to Grafana. Wait through enough scrape cycles so `rate` queries have sufficient samples.

## 4. Adding a Prometheus data source in Grafana

In Grafana's data source configuration:

1. Add a Prometheus-type data source.
2. Give it a recognizable name, such as `prometheus-local` or the environment name.
3. Enter the base URL of the Prometheus server, such as `http://localhost:9090` when Grafana backend runs directly on the same host.
4. Configure authentication and TLS if required by the server.
5. Set the scrape interval matching actual collection cadence so window helpers know the real collection period.
6. Save and run the data source connection test.

When Grafana runs inside a container, the URL might be `http://prometheus:9090` if both services share a network and `prometheus` is the configured name. Opening `localhost:9090` in your browser does not prove the Grafana backend can reach that address.

| Configured URL | Assessment |
|---|---|
| `http://localhost:9090` | Valid if this reaches the Prometheus server from Grafana's backend |
| `http://prometheus:9090` | Valid if that hostname resolves and connects from Grafana's network |
| `http://localhost:8080/actuator/prometheus` | Not a Prometheus data source URL |
| `http://localhost:3000` | Grafana itself in the example, not Prometheus |

A passing connection test only proves Grafana can reach the query API. It does not prove Spring Boot targets have data, dashboards filter the right job, or business queries return accurate numbers.

## 5. Using Explore to inspect each data layer

Before building numerous panels, use Grafana's Explore view against the right data source.

### 5.1. Start from simple queries

Run:

```promql
up
```

Then narrow down:

```promql
up{job="checkout-service"}
```

Read `job`, `instance`, and any environment labels. Confirm they match the deployment you intend to observe.

If Prometheus aggregates multiple data sources or environments, a single `job` name may not isolate scope sufficiently. Add labels like `cluster` or `environment` per your schema and apply them consistently across panels.

### 5.2. Inspect raw data before transformations

View raw HTTP count:

```promql
http_server_requests_seconds_count{job="checkout-service"}
```

Then view rate:

```promql
sum(
  rate(http_server_requests_seconds_count{job="checkout-service"}[5m])
)
```

If count exists yet rate is empty, check sample count inside the window, recent startup time, and scrape health. Do not replace missing data with zero merely to make a line appear.

### 5.3. Pick an appropriate time range

Start with a recent span like `15m` or `1h` once enough data exists. Verify server clocks and how Grafana renders timezones.

Distinguish:

- Dashboard time range: time-axis span currently displayed.
- `[5m]` window: input samples evaluated by each `rate` step.
- Query step: spacing between points requested by Grafana.
- Refresh interval: how often Grafana re-runs queries.

Refreshing every `5 s` does not create new samples if Prometheus scrapes only every `15 s`. Overly fast refreshes add query load without adding information.

## 6. Building a small HTTP dashboard with clear units

An initial dashboard can cover six views. Give panels titles stating quantity, scope, and unit instead of generic labels like "Performance."

### 6.1. Successfully scraped target count

```promql
sum(up{job="checkout-service"})
```

A stat panel can show how many targets are scraping cleanly. Compare against expected target count from deployment metadata; seeing `2` alone does not tell whether that is two out of two or two out of ten targets.

To inspect each target individually:

```promql
up{job="checkout-service"}
```

Show `instance` in legends or render as a table. Avoid reductions or stale-value carryovers that make a disconnected target look healthy.

### 6.2. Request rate

```promql
sum(
  rate(http_server_requests_seconds_count{job="checkout-service"}[5m])
)
```

Set the unit to requests/second. This measures the completion rate of requests recorded by the HTTP timer in the window, not total requests since startup.

### 6.3. HTTP 5xx ratio

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="checkout-service", status=~"5[0-9][0-9]"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

This query returns a ratio in `0–1`. Select the `0–1` percentage display format, or multiply by `100` and pick the `0–100` percentage display format. Never apply both conversions.

For instance, a query result of `0.02` must read `2%`, not `0.02%` or `200%`.

### 6.4. Average processing duration

```promql
sum(
  rate(http_server_requests_seconds_sum{job="checkout-service"}[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{job="checkout-service"}[5m])
)
```

The unit is seconds. Set an appropriate duration unit so Grafana renders milliseconds when suitable. If you multiply by `1000` manually, set the panel unit to milliseconds accordingly.

Total sum divided by total count preserves traffic weighting across instances; never take an unweighted average of per-instance averages.

### 6.5. p95 of HTTP duration

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-service"
    }[5m])
  )
)
```

This query applies to classic histograms and returns duration in the bucket's unit—here, seconds. Keep `le` during aggregation so bucket boundaries are preserved.

If `_bucket` is missing, confirm histograms are enabled and the meter has been triggered. Never substitute an average of per-instance client-side p95s.

### 6.6. Traffic by route

```promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{job="checkout-service"}[5m])
)
```

Display legends showing route and method. Verify `uri` uses templated routes like `/orders/{id}` when supported by instrumentation; dynamic paths with order IDs explode series counts.

Depending on dashboard purpose, exclude health checks or management endpoints using a consistent policy across related panels. For error ratios, numerator and denominator must cover the exact same eligible request set.

## 7. Validating data before trusting chart shapes

### 7.1. Sanity-check units with a hand-calculable example

In a test environment, send a stream totaling `600` requests over roughly one minute, corresponding to roughly `10 requests/s` under steady traffic. Trigger a small deliberate share of errors and check the expected ratio.

Prometheus computes rates from samples with boundary extrapolation, so individual points need not hit exact integers. Verify order of magnitude, trends, and quantity definitions.

### 7.2. Verify filters and aggregation dimensions

Compare a single instance or route in Grafana against the identical query in Prometheus. If one aggregates cluster-wide while the other filters one instance, two different numbers can both be right.

Check collector-added labels too. A panel missing an environment filter can merge staging into production if both share one data source.

### 7.3. Inspect raw data and the query inspector

When a graph looks odd, switch to table view, inspect raw results, or use Query Inspector to see:

- The exact query after template variable substitution.
- The time range and step sent to the backend.
- Returned series and labels.
- Warnings or errors from the backend.
- Panel transformations executing client-side.

A panel transformation or reduction can make the displayed value differ from direct PromQL output. Understand that processing before building alerts on top of any number.

## 8. Distinguishing zero, no data, and scrape failure

A missing line does not automatically mean `0`.

| State | Example | How to assess |
|---|---|---|
| Valid zero | Stable counter samples exist, rate is zero | No new events recorded in the window |
| Error series absent | No `status=500` combination ever occurred | Error numerator may be missing rather than zero |
| Zero traffic | Error ratio denominator is zero | Ratio is undefined; requires dedicated handling |
| Insufficient samples | Newly started app, overly short window | Wait for scrapes or adjust window |
| Scrape failure | Tracked target has `up=0` | Investigate collection path |
| Target vanished | Gone from discovery | Check expected target count and deployment lifecycle |
| Wrong query | Wrong job, label, metric name, or data source | Fix query scope |

If a dashboard should render zero when no error series exists yet total traffic is present, synthesize zeros aligned with the denominator's groups. Never use a blanket zero to hide every missing-data case.

Do not pad the denominator with an arbitrary constant just to prevent division by zero, as that distorts ratios, especially on low-traffic services.

Panel settings should let operators spot data gaps. Connecting lines across gaps or holding stale values indefinitely can make a dashboard look healthy while observability has actually gone dark.

## 9. Dashboard variables help filter, but verify substitution

Once static dashboards work cleanly, add template variables for `job`, `application`, or `instance` from existing labels.

When a variable allows multi-value selection, queries usually need regex selectors rather than single-value equality. Inspect the substituted query string after selecting multiple items or "All" so you don't accidentally match too broadly.

A controllable workflow:

1. Write the query with fixed selectors and verify accuracy.
2. Convert one selector to a variable.
3. Test single selection, multi-selection, and "All" if enabled.
4. Check returned series counts and labels.
5. Keep selected scope clearly visible on the dashboard.

Never create variables backed by unbounded labels like request IDs. A convenient dropdown filter does not fix the cost of already-ingested series.

## 10. Prerequisites before promoting to alerts

Before creating an alert from a panel, verify these points.

### 10.1. Query has stable semantics

- Metric names and labels match real sources.
- Counters use `rate` before aggregation.
- Ratios align numerator and denominator windows and scopes.
- Threshold units match query units.
- Percentiles have histograms with adequate resolution in the evaluated region.

### 10.2. Query runs independently outside the dashboard

Dashboards can rely on template variables, panel transformations, and display math that alert evaluators do not execute identically. Grafana-managed alert rules should not rely on interactive dashboard variables to define scope.

When writing rules, use explicit selectors or supported multi-instance alert mechanisms. Put essential calculations inside the query or backend-supported alert expressions, then test independently.

A panel turning red does not mean an alert rule exists. Conversely, an alert rule can fire while nobody has the dashboard open.

### 10.3. Policy exists for low volume or signal loss

For error ratios, set minimum total traffic or observation count criteria. For no-data or query-error states, pick deliberate behavior matching service criticality rather than leaving defaults unexamined.

Monitor scrape loss separately from business errors. If an application stops exporting metrics, HTTP error ratios may go missing even while users are impacted.

### 10.4. Pending duration and actionability exist

Thresholds should tie to SLOs or actionable symptoms. Pick evaluation intervals and pending hold durations balancing fast response against noise.

Every alert needs an owner, explanatory context, and links to dashboards or runbooks. Creating dozens of thresholds simply because panels exist increases noise without helping incident response.

## 11. Example converting an error ratio into an alert condition

Suppose the `5xx` ratio query is validated. An illustrative condition might be: ratio exceeds `2%`, total traffic is at least `1 request/s`, and the condition persists for `10m`.

PromQL condition:

```promql
(
  sum by (job) (
    rate(http_server_requests_seconds_count{
      job="checkout-service", status=~"5[0-9][0-9]"
    }[5m])
  )
  /
  sum by (job) (
    rate(http_server_requests_seconds_count{
      job="checkout-service"
    }[5m])
  )
  > 0.02
)
and on (job)
(
  sum by (job) (
    rate(http_server_requests_seconds_count{
      job="checkout-service"
    }[5m])
  ) >= 1
)
```

Next configure evaluation cadence and pending duration in your chosen alerting tool. The `[5m]` window and `10m` hold duration are distinct concepts: one governs input data, while the other governs how long the condition must remain true across evaluations.

The numbers above are illustrative. Low-traffic services or different SLOs may require different evaluation logic. Before enabling operational notifications, replay historical windows covering normal load, quiet hours, deployments, and known incidents.

## 12. Test failure states rather than only looking at happy-path charts

In a controlled test environment:

| Scenario | What to confirm |
|---|---|
| Only successful requests | RPS rises, error ratio does not falsely alert |
| Portion of requests return 5xx | Errors/s and error ratio move in expected direction |
| Increased latency | Average and p95 respond per distribution |
| Zero requests | Dashboard renders intended low-traffic/no-traffic state |
| Instance restart | Counter reset causes neither negative RPS nor false spikes from bad queries |
| Stopping test app | Scrape state and business data remain distinguishable |
| Prometheus unreachable | Grafana surfaces data-source error instead of healthy zero |
| One instance vanishes from discovery | Active target count checked against expected count |

You do not need to break production just to verify rendering. Use test traffic, a staging environment, or recorded historical incident windows.

## 13. Quick troubleshooting when a dashboard shows no data

| Symptom | Where to check |
|---|---|
| Data source test fails | URL as seen by Grafana backend, DNS, port, TLS, and auth |
| Data source succeeds yet `up` is empty | Right Prometheus instance, targets present, time range and filters valid |
| `up=1` yet HTTP metric missing | Instrumentation, traffic, metric name, meter filters |
| Count exists yet rate is empty | Sample count, scrape interval, window length, startup timing |
| p95 is empty | `_bucket` exported, `le` preserved during aggregation |
| Latency off by 1,000x | Seconds vs. milliseconds mismatch between query and panel unit |
| Error ratio off by 100x | `0–1` vs. `0–100` mismatch |
| Grafana differs from Prometheus | Query after variable substitution, timestamp, step, transformations, label scope |
| Panel looks right yet alert behaves differently | Rule lacks dashboard variables or panel-only transforms |

Work from data source to target, metric, query, and finally panel. Layered checks prevent tweaking UI settings while input data is still broken.

## 14. Hands-on exercise

Build a dashboard for a Spring Boot application already scraped by Prometheus:

1. Connect the data source and verify `up` in Explore.
2. Create panels for targets, RPS, error ratio, average duration, and p95.
3. State units and calculation windows explicitly in panel titles or descriptions.
4. Add a per-route panel to verify aggregation dimensions.
5. Cross-check at least one result with manual calculations on test data.
6. Test zero errors, `5xx` errors, zero traffic, and lost scrapes.
7. Test an alert query independently of dashboard variables.
8. Document threshold, hold duration, minimum load, and no-data policies before enabling notifications.

Exercise deliverables should prove data and scope accuracy, not merely screenshots of pretty lines.

## 15. Completion criteria

A dashboard is ready to back alerts when:

- Grafana queries the right Prometheus server, and Prometheus scrapes the right Actuator endpoint.
- Targets, metric names, labels, and environment scopes are verified.
- Queries specify units, windows, and aggregations unambiguously.
- Zero, no traffic, absent series, and lost collection are clearly separated.
- Histograms and percentiles are verified with real data.
- Rules evaluate independently of dashboard display choices.
- Thresholds and no-data behaviors have been exercised across representative states.

A working connection is step one; query validation lays the groundwork for reliable alerts. A compact dashboard built from well-understood queries outperforms a sprawling screen of unverified panels during incident response.
