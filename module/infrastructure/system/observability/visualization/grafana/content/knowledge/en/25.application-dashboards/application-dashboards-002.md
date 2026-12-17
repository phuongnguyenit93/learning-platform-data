# Grouping Metrics by Traffic, Errors, and Latency

An application dashboard often has many panels: CPU, memory, request count, status code, database calls, queue length, logs, and traces. When an incident occurs, the on-call engineer needs a clear starting point: **how much traffic is the application receiving, how many requests are failing, and how long do users have to wait?**

This lesson guides grouping application metrics using the **RED** method: **Rate (traffic), Errors, Duration (latency)**. Together, the three groups form a unified picture of request experience. Saturation metrics such as queue depth, connection pool, CPU, and memory add context to explain why RED changes.

This lesson belongs to the **Application Dashboards** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents.

> **Design principle:** Place traffic, errors, and latency side by side, using the same service/environment/time range and the same request scope. Every number must have a clear name, unit, filter, and definition. When RED changes, the dashboard must help the on-call engineer follow through to the related route, log line, trace, and dependency.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain RED and the relationship between traffic, errors, and latency in application dashboards.
2. Distinguish request rate, request count, error count, error rate, and error percentage.
3. Choose the right metric type: Counter, Gauge, Histogram, and Summary.
4. Design a metric contract with service, environment, route, method, and status class.
5. Write PromQL using `rate()`, `increase()`, `sum by()`, and `histogram_quantile()` to group data.
6. Calculate error ratios with numerator and denominator sharing the same scope.
7. Read p50/p90/p95/p99 and understand histogram/quantile limitations.
8. Distinguish classic histograms from native histograms.
9. Design dashboards organized into Overview, Traffic, Errors, Latency, and Saturation context rows.
10. Choose appropriate visualizations, units, legends, thresholds, and time ranges.
11. Use dashboard variables to reuse a dashboard across multiple services/environments.
12. Use transformations when formatting data presentation, while keeping primary aggregations in PromQL.
13. Link RED panels to Loki logs, Tempo traces, and Explore.
14. Design alerts around user symptoms and SLOs rather than alerting solely on resources.
15. Identify missing series, zero traffic, query errors, sampling, and cardinality issues.
16. Verify dashboards using the lab, Query inspector, Viewer permissions, and provisioning.

## 2. RED and the four Golden Signals

RED is a request-focused service observability method:

| Group | Question | Example |
|---|---|---|
| **Rate — Traffic** | How many requests is the system handling? | requests/s by service and route |
| **Errors** | How many requests are failing? | failed requests/s, error percentage |
| **Duration — Latency** | How long do requests take? | p50, p90, p95, p99 latency |

RED fits services/APIs because it directly measures symptoms experienced by users. A service may have low CPU yet still return errors due to downstream issues; conversely, high CPU does not necessarily mean users are impacted if latency/errors remain good.

### 2.1. RED differs from USE

| Method | Focus | Metrics |
|---|---|---|
| RED | Service request experience | Rate, Errors, Duration |
| USE | Resource usage | Utilization, Saturation, Errors |

RED answers **whether users are experiencing problems**. USE helps explain **which resource might be causing the problem**. Application dashboards should prioritize RED at the top and place USE/saturation panels in diagnostic support sections.

### 2.2. Four Golden Signals

The Four Golden Signals consist of:

- **Latency:** time taken to serve a request.
- **Traffic:** amount of demand placed on the system.
- **Errors:** rate of failing requests.
- **Saturation:** how full/congested the system is, such as queues, worker pools, or connection pools.

The three RED groups map directly to Latency, Traffic, and Errors. Saturation is an important complementary group to explain why requests are slow or failing. Do not let CPU/memory overshadow user-facing indicators in the top row of the dashboard.

### 2.3. From operational questions to panels

| Question | Recommended panel |
|---|---|
| Is traffic rising or falling? | Request rate over time |
| Which route receives the most requests? | Top routes by RPS |
| Where are failed requests increasing? | Error percentage by service/route/status class |
| Where are users waiting long? | p50/p95/p99 latency |
| Are there unusually slow requests? | Histogram heatmap or trace samples |
| Where is the system bottlenecked? | Queue depth, active workers, DB pool, CPU/memory |
| Which log/trace explains the spike? | Data link from panel to Loki/Tempo |

## 3. Standardizing the metric contract before building the dashboard

A dashboard is only trustworthy when metrics have consistent definitions. Before creating panels, confirm which metrics the application emits, their units, labels, and what each counter increment represents.

### 3.1. Illustrative metric set

This lesson uses an illustrative Prometheus contract:

| Metric | Type | Meaning | Illustrative labels |
|---|---|---|---|
| `http_server_requests_total` | Counter | Number of HTTP server requests processed | `service`, `environment`, `route`, `method`, `status_code` |
| `http_server_request_duration_seconds_bucket` | Histogram bucket | Number of latency observations ≤ bucket boundary | Above labels + `le` |
| `http_server_request_duration_seconds_sum` | Histogram sum | Total observed duration | Above labels |
| `http_server_request_duration_seconds_count` | Histogram count | Total number of observations | Above labels |
| `http_server_active_requests` | Gauge | Requests currently being processed | `service`, `environment` |
| `http_server_inflight_requests` | Gauge | In-flight requests, if provided by instrumentation | `service`, `environment` |
| `process_cpu_seconds_total` | Counter | Process CPU time | `service`, `instance` |
| `process_resident_memory_bytes` | Gauge | Resident memory | `service`, `instance` |

Metric and label names here are **consistent examples for this lesson**, not mandatory names for all SDKs/exporters. Some applications use `http_requests_total`, OpenTelemetry exporters may translate semantic convention names differently, or emit native histograms. Before copying queries, inspect the actual metrics in Prometheus Explore or Grafana Query inspector.

### 3.2. Counter, Gauge, Histogram, and Summary

| Type | Characteristics | Used for |
|---|---|---|
| Counter | Only increases, can reset on process restart | Request count, failed request count, bytes sent |
| Gauge | Increases/decreases with current state | Active requests, queue length, memory |
| Histogram | Distribution of observations in buckets, with sum/count | Request duration, response size |
| Summary | Quantiles calculated client-side with count/sum | Some latency use cases, but quantiles usually cannot be aggregated across replicas |

Use `rate()` or `increase()` with Counters. Do not use `rate()` on Gauges. Histograms allow aggregating latency across multiple instances before computing quantiles; Summary quantiles from multiple replicas cannot be correctly combined by averaging the quantiles.

### 3.3. Choosing operationally valuable labels

Appropriate labels typically include:

- `service`: normalized service name.
- `environment`: production, staging, development.
- `route`: route template, e.g., `/orders/{order_id}`.
- `method`: GET, POST, PUT, DELETE.
- `status_code` or `status_class`: HTTP code or 2xx/4xx/5xx class.
- `cluster`/`region`: if deployment environments need to be distinguished.

Do not put `request_id`, `trace_id`, user ID, email, session ID, raw URL, or SQL literals into regular Prometheus labels. Each new value creates an additional time series; high-cardinality labels can increase storage, ingestion, and query costs.

### 3.4. Routes must be normalized

Use route templates:

- Good: `/orders/{order_id}`.
- Bad: `/orders/981273`, `/orders/981274`, `/orders/981275`.

If raw paths are used as labels, every ID creates a separate series. That makes top-routes panels unreadable and causes Prometheus cardinality to grow rapidly. Specific IDs belong in logs/traces when investigating an individual request.

### 3.5. Consistent request and error definitions

Before comparing metrics, align on:
- Does the counter increment once per incoming request or per outgoing dependency call?
- Are retries counted as one business request or multiple attempts?
- Which 4xx codes count as service errors, and which 5xx codes are included?
- Are timeouts/cancelled requests counted in the denominator?
- Does instrumentation record requests rejected before reaching the application handler?
- Is duration measured from request receipt to response completion, or only handler time?

If two services use different definitions, the dashboard can produce wrong ratios even with valid PromQL.

## 4. Traffic group — measuring demand and throughput

Traffic shows how many requests the application is receiving/handling. The primary metric is usually **requests per second (RPS)** by service or route.

### 4.1. Total request rate

With Counter `http_server_requests_total`:

```promql
sum by (service) (
  rate(http_server_requests_total[5m])
)
```

The query returns average requests per second over a 5-minute window by service. In a Grafana dashboard, you can use `$__rate_interval` so the rate window automatically adjusts to the time range and scrape interval:

```promql
sum by (service) (
  rate(http_server_requests_total[$__rate_interval])
)
```

`rate()` handles counter resets upon process restart and estimates the per-second rate of increase. Too short a window can be noisy or lack enough samples; too long a window slows reaction to spikes.

### 4.2. Request rate by route and method

```promql
sum by (service, route, method) (
  rate(http_server_requests_total{
    service=~"checkout|payment",
    environment="production"
  }[$__rate_interval])
)
```

This query helps spot routes with abnormal traffic increases. Group only by low-cardinality dimensions that are useful for operational action. For dashboards with many routes, display Top N via controlled queries/transforms or create a separate Table panel.

### 4.3. Total requests over a time period

If you need total requests in 1 hour:

```promql
sum by (service) (
  increase(http_server_requests_total[1h])
)
```

`increase()` returns the counter increase over the window; results can be fractional because Prometheus extrapolates to the time boundaries. Use `rate()` for rate charts and alerts; use `increase()` when readers need total volume over an interval.

Do not confuse:
- `rate(counter[5m])`: requests/second.
- `increase(counter[1h])`: estimated number of requests in one hour.
- Current counter value: cumulative total since startup/reset, not traffic within the dashboard time range.

### 4.4. Traffic by status class

```promql
sum by (status_code) (
  rate(http_server_requests_total{
    service="checkout",
    environment="production"
  }[$__rate_interval])
)
```

This panel shows 2xx/4xx/5xx request rates if status code is recorded as a label. You can normalize into `status_class` in instrumentation for a cleaner table. If using full codes, 100–599 is still a bounded set of values; avoid putting free-form error text into labels.

### 4.5. Traffic does not equal user count

RPS is the number of recorded requests per unit of time. It is not:
- Number of online users.
- Number of login sessions.
- Number of orders created.
- Number of successful business transactions.

One user can send multiple requests; one business transaction can call multiple endpoints. If the dashboard needs business throughput, instrument a separate metric such as `orders_created_total` with a clear definition.

### 4.6. Reading spikes and traffic drops

When RPS increases:
- Check which route/method increased.
- Compare against batch, campaign, cron, or release schedules.
- Check whether error rate and latency increased simultaneously.
- Check queue/in-flight requests and downstream saturation.

When RPS drops:
- Confirm whether this is normally a low-traffic period.
- Check ingress/load balancer, routing, DNS, and client errors.
- Check if scrape targets/metric series are missing.
- Compare against business counters or gateway traffic to distinguish lower demand from missing telemetry.

A panel at 0 may genuinely mean zero requests. A No data panel may mean the metric does not exist, target scrape failed, filters do not match, or the query failed. Do not conclude traffic is 0 solely from an empty panel.
## 5. Errors group — measuring failed requests

Errors indicate which requests failed to complete according to service criteria. A good dashboard must distinguish **error count**, **error rate**, **error percentage**, and **error type**.

### 5.1. Define errors before writing queries

Common categories:

- HTTP 5xx: the server failed to complete the request as expected.
- HTTP 4xx: invalid client request, unauthorized, or resource not found; not all 4xx are service errors.
- HTTP 429: rate limit; may be normal protective behavior yet still affects users.
- Timeout/cancelled: must define how the request is recorded and what status is assigned.
- Business failure: HTTP 200 but business logic failed, e.g., payment rejected by rule. This may be a valid outcome or an error depending on the SLI definition.
- Dependency failure: errors from database/payment provider may fail the overall request; do not count the same event across multiple layers and sum them as failed requests.

The "failed request" definition must match the SLI/SLO and application semantics. If only 5xx is used, explicitly label the panel as measuring **HTTP 5xx rate**, rather than calling it all business errors.

### 5.2. Failed requests per second

Example viewing 5xx request rate:

```promql
sum by (service, route) (
  rate(http_server_requests_total{
    status_code=~"5..",
    environment="production"
  }[$__rate_interval])
)
```

The result is **5xx requests per second**, not a percentage. Use a Time series panel to see spikes over time and a Table to rank routes with high failed request rates.

If the application has an `error=true` or `status_class="5xx"` label, change the matcher to match the real metric contract. Do not assume every exporter uses the same label names.

### 5.3. Error percentage

Error ratio requires numerator and denominator with the same service, environment, route scope, and time window:

```promql
100 *
sum by (service, route) (
  rate(http_server_requests_total{
    status_code=~"5..",
    environment="production"
  }[$__rate_interval])
)
/
sum by (service, route) (
  rate(http_server_requests_total{
    environment="production"
  }[$__rate_interval])
)
```

For example, a result of 2.5 means roughly 2.5% of requests in the selected set are HTTP 5xx. To include 429 or business failures, define a separate numerator and name the panel accordingly.

**Do not** divide one service's error count by system-wide traffic; do not use a 5xx numerator with a 2xx-only denominator; do not add error percentages across multiple routes.

### 5.4. Error rate by status code

```promql
sum by (service, status_code) (
  rate(http_server_requests_total{
    environment="production",
    status_code=~"4..|5.."
  }[$__rate_interval])
)
```

This panel shows 2xx/4xx/5xx request rates if status code is recorded as a label. You can normalize into `status_class` in instrumentation for a cleaner table. If using full codes, 100–599 is still a bounded set of values; avoid putting free-form error text into labels.

### 5.5. Top routes by error ratio

You can create a Table by service/route with numerator and denominator aggregated over the same labels. Example query per route:

```promql
100 *
sum by (service, route) (
  rate(http_server_requests_total{status_code=~"5.."}[$__rate_interval])
)
/
sum by (service, route) (
  rate(http_server_requests_total[$__rate_interval])
)
```

Sort descending by error percentage, but also display request rate or request count. A route receiving 1 request with 1 error has a 100% ratio; a route receiving 10,000 requests with 2% errors can have a much larger impact. Use a minimum volume threshold or an RPS column to avoid over-prioritizing tiny sample groups.

### 5.6. Zero denominator and No data

If there are no requests in the window, error percentage is undefined because the denominator is 0. Do not force the result to 0% by replacing all missing values with zero; that can make the panel report "no errors" when there is actually no traffic or telemetry.

Distinguish:
- **0 failed requests, with traffic:** denominator > 0, numerator = 0; valid error percentage is 0%.
- **No traffic:** denominator = 0; ratio is undefined.
- **No series:** metric is not emitted, filter does not match, or target/telemetry is lost.
- **Query error:** PromQL or datasource error; panel has no valid result.

The dashboard can use a Stat panel for error percentage and a Traffic panel next to it to provide context. When the denominator is 0, show No data/Not applicable per policy and add a note.

### 5.7. Availability SLI does not default to 1 minus error ratio

An availability SLI is often defined as the ratio of good events to eligible events. Example:

```promql
100 *
sum(rate(http_server_requests_total{
  status_code!~"5..",
  environment="production"
}[$__rate_interval]))
/
sum(rate(http_server_requests_total{
  environment="production"
}[$__rate_interval]))
```

This is only an example if the organization defines every non-5xx status as good. In practice, you may need to exclude health checks, internal calls, synthetic traffic, or treat 429/timeouts according to policy. Clearly document **good request** and **eligible request** before publishing availability/SLO.

## 6. Duration group — measuring latency and latency distributions

Duration describes how long requests take to process. Users often feel slow requests in the tail, so dashboards need percentiles alongside averages.

### 6.1. Why use Histograms?

Histograms record observations into buckets and store total observation count and total duration. With classic histograms, Prometheus generates series:
- `..._bucket` — count of observations less than or equal to bucket boundary `le`.
- `..._sum` — total duration.
- `..._count` — total number of observations.

Histograms allow summing buckets across instances before calculating quantiles. This is critical when a service runs multiple replicas.

### 6.2. p50/p90/p95/p99 with classic histograms

Example p95 latency by service and route:

```promql
histogram_quantile(
  0.95,
  sum by (le, service, route) (
    rate(http_server_request_duration_seconds_bucket{
      environment="production"
    }[$__rate_interval])
  )
)
```

To plot multiple percentiles, create separate queries for 0.50, 0.90, 0.95, and 0.99, or use appropriate panels/legends. Keep `le` in `sum by` when aggregating classic histograms; omitting `le` prevents `histogram_quantile()` from computing the bucket distribution correctly.

### 6.3. Aggregate buckets first, compute quantile afterward

Correct order:

1. Take `rate()` of each bucket counter.
2. Sum buckets across desired dimensions while preserving `le`.
3. Call `histogram_quantile()` on the aggregated histogram.

Do not compute per-pod p95 separately and then take the average p95 across pods. Percentiles are not linearly additive/averageable; that approach does not produce a service-wide percentile.

### 6.4. p50, p95, and p99 answer different questions

| Percentile | Interpretation | Used for |
|---|---|---|
| p50 | 50% of observations are at or faster than this value | Typical request experience |
| p90 | 90% of observations are at or faster than this value | Detecting a significantly slow cohort |
| p95 | 95% of observations are at or faster than this value | Tracking tail latency and common SLOs |
| p99 | 99% of observations are at or faster than this value | Seeing very slow tail; requires sufficient traffic |

p95 = 800 ms does **not** mean every request takes 800 ms. It means roughly 95% of observations lie at or below the 800 ms threshold and roughly 5% lie above it, as estimated by the histogram.

### 6.5. Average latency is still useful, but does not replace percentiles

Average duration can be calculated from histogram sum/count:

```promql
sum by (service, route) (
  rate(http_server_request_duration_seconds_sum[$__rate_interval])
)
/
sum by (service, route) (
  rate(http_server_request_duration_seconds_count[$__rate_interval])
)
```

Average helps track overall performance, but a small group of very slow requests can be masked by many fast requests. Use average alongside p95/p99, not as the sole proof that latency is good.

### 6.6. Native histograms

If Prometheus stores the metric as a **native histogram**, the query may not use the `_bucket` suffix or `le` label. Example:

```promql
histogram_quantile(
  0.95,
  sum by (service, route) (
    rate(http_server_request_duration_seconds[$__rate_interval])
  )
)
```

This is a native histogram pattern. Do not use classic histogram queries for native histograms if the metric backend/exporter does not emit corresponding bucket series. Verify sample type and Prometheus/Grafana versions before changing queries.

### 6.7. Choosing buckets based on SLO and workload

Classic histograms need bucket boundaries suited to real latencies. For instance, an interactive API might need buckets around 50 ms, 100 ms, 250 ms, 500 ms, 1 s, 2.5 s, 5 s, and `+Inf`. This is only an illustrative suggestion; choose boundaries based on:
- Latency SLO.
- Actual latency distribution.
- Timeouts/client expectations.
- Levels operators need to distinguish.

If the SLO is 300 ms, there should be a bucket boundary at or near 300 ms to calculate the proportion of requests meeting the threshold with better accuracy. A histogram without suitable buckets can still interpolate quantiles, though accuracy may be low.

### 6.8. Few observations make percentiles unstable

At low traffic, p99 can jump sharply because only a few observations fall in the tail. Display RPS/request count alongside percentiles; use a longer time window for low-volume services or prefer p90/p95 when sample counts are insufficient.

Do not interpret a single p99 point as a long-term trend. Check histogram bucket counts, time range, and scrape completeness.

### 6.9. Summary quantiles cannot be aggregated like histograms

If a client library emits Summary quantiles, each instance calculates quantiles independently. You cannot take each instance's p95 and `avg()` them to get a service-wide p95. If the dashboard needs aggregated latency percentiles for a distributed service, prefer consistently instrumented Histograms (classic or native).
## 7. Application dashboard layout

A RED dashboard should let the on-call engineer see the overall status first, then move from service to route and specific request. Reference layout:

```mermaid
flowchart TD
    A["Dashboard filters: environment / service / region / time range"] --> B["Overview: RPS / Error % / p95 / SLO"]
    B --> C["Traffic: rate / routes / status distribution"]
    B --> D["Errors: failed rate / error % / top failing routes"]
    B --> E["Latency: p50 / p95 / p99 / histogram"]
    C --> F["Saturation context: queue / workers / DB pool / CPU"]
    D --> G["Loki logs / Explore"]
    E --> H["Tempo traces / exemplars"]
    G --> I["Incident detail"]
    H --> I
```

### 7.1. Overview row

Place 3–5 Stat panels at the top of the dashboard:

| Stat | Query/source | Unit |
|---|---|---|
| Request rate | Total RPS by service | req/s |
| Error percentage | Failed requests / eligible requests | percent (0–100) |
| p95 latency | Histogram quantile 0.95 | seconds or milliseconds |
| Availability/SLO | Good events / eligible events | percent |
| Saturation | Queue depth or active workers, if useful | count/percent |

Each Stat needs:
- A name clearly stating the service and scope.
- Exact unit.
- Time range or window used.
- Operationally meaningful threshold.
- Link to detail panel/dashboard if the on-call engineer needs deeper analysis.

Do not place an "Error Rate" number without indicating whether it is errors/s or percent. If the dashboard aggregates multiple services, display both the service filter and how it is aggregated.

### 7.2. Traffic row

Recommended panels:
1. **RPS over time:** Time series of total requests/s by service.
2. **Top routes by RPS:** Table or Bar chart ranking routes by traffic.
3. **Status distribution:** 2xx/4xx/5xx over time or by route.

Avoid stacked area charts if many series make totals hard to read or hide smaller lines. If a stacked chart is needed, verify that the sum of components shares the same unit and does not overlap.

### 7.3. Errors row

Recommended panels:
1. **Error percentage over time:** Stat/Time series by service.
2. **Failed requests/s:** rate of 5xx/timeouts.
3. **Status code distribution:** distinguish 401/403/404/429/5xx.
4. **Top failing routes:** route, error percentage, RPS, failed requests.

Always display volume alongside ratios. A low-traffic route may have a high error percentage with small impact; a high-traffic route with a low error percentage can still generate many failures.

### 7.4. Latency row

Recommended panels:
1. **p50/p95/p99 over time:** compare typical and tail latency.
2. **Latency heatmap:** observe duration distribution across buckets.
3. **Slow routes table:** route, p95, RPS, and error percentage.
4. **SLO threshold:** reference line at the committed latency threshold.

Use the same time range, service, and route filters for compared percentiles. If p95 rises while p50 is stable, the tail is degrading; if both rise, most traffic may be slowing down.

### 7.5. Saturation as diagnostic context

Place saturation panels after the RED rows:
- CPU utilization/throttling.
- Memory working set/pressure.
- Queue depth and oldest message age.
- Worker/thread pool utilization.
- Database connection pool usage/waiters.
- Active/in-flight requests.
- Rate limit, circuit breaker, or retry count.

High saturation is a potential explanatory sign, not proof of root cause on its own. For example, 90% CPU with healthy p95/errors may not require paging; conversely, rising DB pool saturation alongside p95 and errors is a clue worth investigating.

### 7.6. Unit, legend, and threshold

| Panel | Suggested unit | Suggested legend |
|---|---|---|
| Request rate | requests/sec | service, route |
| Failed requests | requests/sec | service, status class |
| Error percentage | percent (0–100) | service, route |
| Latency | seconds or milliseconds | p50, p95, p99 |
| Queue depth | count | queue, consumer group |
| CPU | percent (0–100) | service, instance |
| Memory | bytes/GiB | service, instance |

Set thresholds based on SLOs or accepted baselines, not arbitrary colors. Add panel descriptions explaining metrics, filters, query windows, and how to read them. Use short legends and avoid displaying hundreds of instances when the goal is a service-level view.

### 7.7. The dashboard should tell a story

An effective layout guides the viewer in sequence:
1. Are users impacted?
2. How is traffic changing?
3. Which service/route/status are errors concentrated in?
4. Where is latency increasing?
5. Is there any abnormal saturation or dependency behavior?
6. Which log/trace helps identify a specific request?

Do not put every collectable metric onto a single dashboard. If a panel does not help answer a question or lead to action, consider moving it to another specialized dashboard.

## 8. PromQL and query performance

### 8.1. Always take rate before aggregating counters

Correct:

```promql
sum by (service) (
  rate(http_server_requests_total[5m])
)
```

Do not aggregate raw counters first and then call rate. The `rate` function needs to inspect each individual time series to detect counter resets on process restarts. Summing counters beforehand can mask one instance's reset with another instance's growth and produce wrong results.

### 8.2. Use `$__rate_interval` for Grafana panels

Grafana provides `$__rate_interval` to choose a range suited to the query resolution and scrape interval. This reduces the risk of too short a range leaving Prometheus without enough samples for `rate`.

- Do not mechanically replace it with `$__interval` for every counter query.
- Check the scrape interval of the datasource/targets.
- If the query uses a recording rule, choose an explicit window per alert/dashboard requirement.
- Use a longer time range when traffic is low and scrapes are sparse.

### 8.3. Keep needed labels, drop labels causing cardinality

Keep only labels that serve the panel:
- service/route/status class for RED overview.
- environment/region when the dashboard needs comparisons.
- instance/pod only in drill-down panels.

Do not group by trace ID, request ID, user ID, or raw URL. If a panel has thousands of series, narrow filters or switch to an appropriate Table/Top N.

### 8.4. Query Inspector and Explore

When a panel looks wrong:
1. Open Query inspector to view PromQL after interpolation, query duration, and series count.
2. Run the query directly in Explore.
3. Remove filters step by step to find the label matcher causing empty results.
4. Check the metric's unit/type and scrape freshness.
5. Compare against another panel with the same time range.
6. Document the actual query in the panel description if complex logic is involved.

Do not tweak transformations to hide a bad query. First verify PromQL returns the right series and right units.

### 8.5. Transformations for presentation

Transformations can:
- Rename fields to "Requests/s", "Error %", "p95 latency".
- Sort Tables by RPS/error percentage.
- Join frames by service/route when keys truly match.
- Hide internal fields not needed by viewers.

However:
- Do not Join on non-unique fields.
- Do not Join two queries with different time ranges/label scopes and assume they share the same population.
- Do not calculate the average of already-aggregated per-instance percentiles.
- Do not use Reduce/Group by to turn semantically wrong data into a nice-looking number.

Prefer aggregating properly in PromQL; use Grafana transformations for display structure and interactivity.

### 8.6. Recording rules for frequently used dashboards

If a dashboard has many panels repeating the same calculation or expensive queries, consider recording rules:
- Create RPS series by service/route.
- Create failed request rate by service.
- Create pre-aggregated histogram buckets by service/route.
- Use documented recording rule naming conventions.

Recording rules must preserve needed semantics/labels. Do not record an already-computed per-instance p95 and average it in the dashboard. For classic histograms, recording rules typically record bucket rates before quantile calculation.

## 9. Variables and dashboard interactivity

Variables let one dashboard be reused across multiple services/environments without copying the dashboard.

### 9.1. Suggested variables

| Variable | Source | Purpose |
|---|---|---|
| `environment` | label values from request metric | production/staging |
| `service` | label values from request metric | checkout/payment/catalog |
| `region` or `cluster` | label values from metrics | deployment zone |
| `route` | label values by service | route drill-down |
| `method` | label values | filter HTTP method |

Prometheus variable query example:

```promql
label_values(http_server_requests_total, service)
```

Environment dependent on service:

```promql
label_values(
  http_server_requests_total{service=~"$service"},
  environment
)
```

Variable query syntax may differ across variable types/Grafana versions; choose the right Prometheus query type in the variable editor and check Preview values.

### 9.2. Multi-value and All

If a variable allows selecting multiple services, use a regex matcher:

```promql
service=~"${service:regex}"
```

If an equality matcher `service="$service"` is used with multi-value, the query may not match as expected. When enabling All, verify the All value and formatter. Do not assume an "All" string automatically means "all values" if the variable is not configured.

### 9.3. Cascading variables

You can make `route` depend on `service` and `environment`. When the viewer changes service:
- Route options refresh according to the service.
- Panels use the same variable values.
- Tables/drill-downs keep the same scope.

If route values are too numerous, avoid huge dropdowns; use a textbox/regex or narrow query by service.

### 9.4. Links between overview and detail

The overview dashboard can link to a service detail dashboard using URL variables:

```text
/d/application-service-detail/service?var-environment=${environment:percentencode}&var-service=${__data.fields["service"]:percentencode}&from=${__from}&to=${__to}
```

This is an illustrative example. UID, slug, and variable names must match the real dashboard. For Table, use the corresponding row field; for Stat/time series, choose the data-link variable suited to the visualization. Use URL encoding for values with special characters and keep from/to so the destination dashboard opens at the right time range.

### 9.5. Keep the same filter scope

A reliable dashboard must ensure:
- Traffic, Errors, and Latency share the same service/environment/region.
- Same dashboard time range.
- Same route/method definition.
- Same treatment of health checks and synthetic traffic.
- Links to Logs/Traces preserve exact time and service scope.

If numerator and denominator use different variables or a panel has hidden filters, error percentage can be wrong without viewers noticing.

## 10. Linking RED with Loki logs and Tempo traces

Metrics only show **what is happening statistically**. Logs provide event details; traces show the request path and time spent in each span.

### 10.1. From Errors panel to Loki

If the log stream has service/environment labels and JSON fields level/error_code, a Logs panel can query:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
| json
| level="ERROR"
```

Label/field names depend on the log pipeline. Do not assume `service` in Prometheus equals `service_name` in Loki unless mapping is aligned.

A data link from an error row can pass service, route, status class, and time range to a log detail dashboard. To locate a specific request, you need request ID/trace ID in raw log fields; a summary row by route does not represent a single log line.

### 10.2. From latency panel to Tempo

Tempo allows opening traces to inspect:
- Root span and child spans.
- Which service/downstream takes the most time.
- Which span reports ERROR or has an exception event.
- Retries, DB calls, network waits, and parallel operations.
- Whether Trace ID is linked to exemplars or logs.

If the histogram has exemplars and backend/Grafana is configured, viewers can open a sample trace from a metric point. Exemplars only attach to selected samples; not every latency point has a trace ID.

### 10.3. Do not infer missing logs/traces mean no requests

Logs may have different filtering/retention; traces may be sampled; metrics may be generated before or after sampling. Therefore:
- RED counters having traffic without visible traces does not necessarily mean instrumentation is broken.
- Having traces without logs may mean the app didn't log or log correlation is missing.
- Error logs increasing without error counters increasing may mean parser/metric instrumentation definitions differ.

Compare signals across the same service, time range, tenant, and semantics before concluding.
## 11. SLOs and alerts based on RED

Dashboards help observe; alerts must notify when symptoms are severe enough for the on-call engineer to act.

### 11.1. Define SLIs before SLOs

SLI examples:
- **Availability:** proportion of eligible requests completing per good criteria.
- **Latency:** proportion of eligible requests with duration below a threshold, e.g., 300 ms.
- **Throughput:** number of successful business transactions in a window if that is a product objective.

An SLO is a target within a time window, e.g., 99.9% of eligible requests succeed over 30 days. The 99.9% figure is only an example; pick targets based on service commitments and user impact.

### 11.2. Error budget

If the availability SLO is 99.9%, the error budget is the 0.1% of requests allowed to miss the SLI within the SLO window. The dashboard can show current SLI, SLO target, remaining error budget/burn rate if defined, and error ratio over short/long time windows.

Do not compute error budget from all ERROR logs if the SLI is defined over requests. Numerator/denominator must use the same eligible population.

### 11.3. Alert on symptoms

Prioritize alerting when:
- Error percentage exceeds a meaningful threshold with sufficient traffic.
- p95/p99 exceeds the SLO for a sustained duration.
- Availability SLI or error budget burn worsens.
- Traffic drops abnormally if this is a meaningful signal for the service.

CPU, memory, or queue alerts can supplement diagnosis; they do not replace alerts on request experience.

### 11.4. Error percentage alert example

PromQL representing 5xx error ratio by service:

```promql
sum by (service) (
  rate(http_server_requests_total{status_code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_server_requests_total[5m])
)
```

If policy requires paging when error rate exceeds 5% for 5 minutes, the rule can use a greater-than-0.05 condition and an appropriate pending duration. The 5% figure is illustrative only; choose thresholds based on SLO, volume, baseline, and impact.

Add a minimum traffic condition to avoid alerting on one or two requests. If the denominator is 0, evaluate No data per policy rather than treating it as 0% errors.

### 11.5. Histogram latency alert

If the SLO requires 95% of requests under 300 ms, you can compute the proportion of observations in the 0.3 seconds boundary bucket when the histogram has a suitable boundary. Example:

```promql
sum by (service) (
  rate(http_server_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_server_request_duration_seconds_count[5m])
)
```

The query is only valid when the histogram has compatible labels/dimensions and the 0.3 seconds bucket exists. If only successful requests should be counted, a consistent status label is required on both the histogram and the denominator. Verify the metric contract before using it as an SLI.

### 11.6. Alerts need actionable context

A useful alert should include service/environment and route if applicable, current value/threshold/time window, dashboard link with variables/time range, runbook or first investigation step, owning team, and the meaning of No data/Error along with controlled silencing procedures.

An alert should not just say "High latency". Specify which service, which percentile, which threshold, and which dashboard/runbook supports investigation.

## 12. Troubleshooting RED dashboards

| Symptom | Causes to check | Resolution |
|---|---|---|
| RPS is 0 | No traffic, counter not emitted, wrong label filter | Check gateway/business counters, open Explore |
| RPS No data | Missing metric/target, datasource/query error | Check scrape freshness and Query inspector |
| RPS doubled after deploy | Duplicate instrumentation or double-counted retries | Verify counter increment point and semantics |
| Error percentage 100% on one request | Volume too small | Display RPS/count and volume threshold |
| Error percentage > 100% | Numerator/denominator differ in scope or counting multiple error events/request | Use failed request counter and eligible request counter with the same definition |
| Error logs rise but error metric does not | Log parser/metric instrumentation differ | Compare level, status, filters, and definitions |
| p95 NaN | Insufficient buckets/samples, missing +Inf, overly narrow filter | Check histogram series and volume |
| p95 is 0 but logs show requests | Duration metric not emitted or wrong histogram type query | Verify bucket, count, native histogram |
| p95 rises while p50 is stable | Slow tail requests | Drill down routes/traces and downstream |
| Average is good but p99 is bad | Small group of very slow requests | Check percentiles/heatmap, do not rely on average |
| Service p95 wrong after aggregation | Quantile calculated before aggregation | Aggregate bucket rates before histogram_quantile |
| Percentiles across pods unreasonable | Averaging per-pod p95 or Summary quantiles | Use histogram aggregation |
| Top routes has many strange series | Raw URL/path ID used as label | Normalize route templates |
| Panel query slow | Too many series, broad regex, large time range | Reduce labels, add filters, recording rules |
| Traffic and error panels mismatch | Different time range, variables, or filters | Synchronize scope and query definitions |
| Dashboard link opens wrong service | Wrong variable interpolation or field mapping | Check actual URL and target variables |
| Logs/traces won't open from panel | Missing correlation field, permissions, or retention | Check trace ID, tenant, datasource permissions |
| Viewer sees No data while Editor sees data | RBAC/data source permissions | Check folder and datasource permissions |
| SLO panel reports good when no traffic | No data replaced with 0 | Separate no traffic from 0% errors |
| Dashboard numbers change on refresh | Rate window/time range/late scrape | Check rate interval, scrape, and time alignment |

### 12.1. Step-by-step RPS debugging

1. Run a simple selector on the counter metric.
2. Remove service/environment matchers to confirm series exist.
3. Check the latest sample and target scrape.
4. Test `rate` on a single series.
5. Add `sum by (service)` after confirming `rate` is accurate.
6. Compare against ingress/gateway or business counters.
7. Check counter resets, duplicate instrumentation, and retry semantics.

### 12.2. Step-by-step error percentage debugging

1. Run the failed requests numerator separately.
2. Run the eligible requests denominator separately.
3. Confirm labels/service/route/time range of both queries match.
4. Verify the numerator does not count error events multiple times per request.
5. Verify the denominator does not accidentally exclude status classes.
6. Only then divide and multiply by 100.
7. When traffic is low, inspect both count and RPS.

### 12.3. Step-by-step latency debugging

1. Confirm whether the metric is Histogram or Summary/native histogram.
2. Verify bucket, sum, count, or native sample series exist.
3. Inspect bucket counts and boundaries.
4. Compute `rate` before aggregating.
5. Keep `le` when aggregating classic histograms.
6. Call `histogram_quantile` after aggregation.
7. Compare p50/p95 against average and request volume.
8. Open a sample trace for the same service/route/time range if available.

## 13. Investigation scenario: checkout sees rising traffic, errors, and latency

### 13.1. Initial observation

In the 15 minutes following a campaign, the checkout dashboard shows:

| Metric | Baseline | Current |
|---|---:|---:|
| Request rate | 120 req/s | 210 req/s |
| HTTP 5xx percentage | 0.3% | 3.8% |
| p50 latency | 90 ms | 130 ms |
| p95 latency | 280 ms | 1.6 s |
| DB connection pool usage | 45% | 92% |

These numbers are **simulated data**. They show traffic rising alongside error percentage, tail latency, and DB pool usage; this is not yet enough to conclude the database is the sole cause.

### 13.2. Investigation workflow

1. Select service checkout and environment production.
2. Confirm the time range covers the campaign/release.
3. Open the Traffic panel and identify which route increased in RPS.
4. Open the Errors panel and check status codes and routes with rising 5xx.
5. Open the Latency panel and compare p50/p95/p99 to see whether tail or all requests slowed down.
6. Inspect DB pool, queue, active requests, and retry metrics.
7. Open Loki logs by service/route/status/time range.
8. Pick a slow trace from Tempo/exemplars and read checkout → payment → database spans.
9. Compare multiple traces to avoid relying on a single outlier request.
10. Check release/config changes, traffic mix, and dependency metrics.
11. Record evidence, hypotheses, and next actions.

### 13.3. Proportionate conclusion

Example conclusion:

> In the period after the campaign, checkout RPS rose from 120 to 210 req/s; HTTP 5xx increased to 3.8% and p95 increased to 1.6 s. DB connection pool usage reached 92%. Several sample traces show prolonged payment/database spans, while logs record timeouts. These signals support the hypothesis that downstream database/payment is under high load; pool wait, query latency, and configuration changes must be cross-checked before confirming root cause.

Do not conclude "CPU is low so the app is healthy" or "database is definitely root cause" from a single panel. RED points to symptoms; trace/log/resource metrics help find the cause.

## 14. Lab exercise: building a RED dashboard for a service

### Lab prerequisites

You need Grafana, a Prometheus data source, and a service or test dataset emitting metrics similar to the metric contract in section 3. To practice correlation, you also need Loki/Tempo datasources and logs/traces with service/environment/time context. If any datasource or permission is missing, mark the corresponding part **NOT TESTED**.

### Part A — Explore the metric contract

1. Open Explore and select Prometheus.
2. Find `http_server_requests_total` or the equivalent request counter metric.
3. Record label names and sample type.
4. Confirm route is a template, not a raw path.
5. Find the duration histogram and check classic/native type.
6. Check scrape interval, service, and environment labels.

### Part B — Create variables

1. Create dashboard variables environment, service, route.
2. Configure queries and Preview values.
3. Enable Multi-value/All if the dashboard needs them.
4. Use proper regex matchers when multi-selecting.
5. Verify panels update when changing service/environment.

### Part C — Create Traffic panels

1. Create Time series RPS by service.
2. Create Table Top routes by RPS.
3. Create status distribution.
4. Use `rate` with `$__rate_interval`.
5. Add unit requests/sec and clear legends.

### Part D — Create Errors panels

1. Create failed requests/s by service/route.
2. Create error percentage with matching numerator/denominator scope.
3. Create status code distribution for 4xx/5xx.
4. Add RPS/count next to error percentage.
5. Test a time range with no traffic and verify No data semantics.

### Part E — Create Latency panels

1. Create p50/p95/p99 from histogram.
2. Aggregate classic buckets by le, service, and route before calling quantile.
3. Create average latency from histogram sum/count.
4. Add Heatmap if bucket data is suitable.
5. Check bucket boundaries near the SLO target.
6. Compare p95 with traffic and open sample traces if available.

### Part F — Create saturation context

1. Add queue depth or active workers.
2. Add DB connection pool/latency if available.
3. Add CPU/memory panels as diagnostic info.
4. Place saturation after the RED rows.
5. Do not treat a resource spike as proof of root cause without proper correlation.

### Part G — Correlation and permissions

1. Create a Loki Logs panel by service/environment.
2. Create a link from the Errors panel to log details with the appropriate time range.
3. If trace ID/exemplar is available, create a link to Tempo.
4. Verify viewers have permissions on the dashboard and both datasources.
5. Test with the Viewer role.
6. Save/reload the dashboard; if provisioned, verify source-of-truth/readback.

### Part H — Test edge cases

1. Counter reset after restart.
2. No requests in time range.
3. Metric series disappears.
4. Error numerator is 0 while denominator has traffic.
5. Denominator is 0.
6. p99 lacks samples.
7. Route label contains dynamic IDs.
8. Multi-value variable selects multiple services.
9. Loki has error logs while error metric counter does not increase.
10. Tempo trace is sampled out/expired past retention.

### Acceptance criteria sheet

| Code | Acceptance criterion |
|---|---|
| **AC-01** | Can explain RED and the four Golden Signals |
| **AC-02** | Metric contract distinguishes Counter/Gauge/Histogram/Summary |
| **AC-03** | Labels service/environment/route are normalized |
| **AC-04** | Does not use request/trace/user IDs as default metric labels |
| **AC-05** | Request rate uses rate on Counter |
| **AC-06** | Total requests uses increase with the proper time window |
| **AC-07** | Error numerator/denominator share the same scope |
| **AC-08** | Distinguishes errors/s and error percentage |
| **AC-09** | Handles zero denominator and No data properly |
| **AC-10** | Classic histogram preserves le during aggregation |
| **AC-11** | Percentile is computed after aggregation |
| **AC-12** | Native histogram query is distinguished from classic histogram |
| **AC-13** | Dashboard has Overview, Traffic, Errors, and Latency |
| **AC-14** | Saturation is used as diagnostic context |
| **AC-15** | Units, legend, thresholds, and panel descriptions are clear |
| **AC-16** | Variables and Multi-value/All work properly |
| **AC-17** | Correlation to Loki/Tempo is tested with Viewer permissions |
| **AC-18** | Save/reload/provisioning and SLO/alert context are verified |
## 15. Pre-release checklist for a RED dashboard

- [ ] The dashboard has a clear goal: monitoring service request experience.
- [ ] Traffic, Errors, and Latency are grouped into readable rows.
- [ ] Saturation is placed as diagnostic context.
- [ ] Service/environment/route labels follow a consistent convention.
- [ ] Routes use templates, not raw paths with dynamic IDs.
- [ ] Counters only increment per the agreed request definition.
- [ ] Rate is computed before aggregating counters.
- [ ] Grafana rate queries use windows suited to the scrape interval.
- [ ] Error numerator and denominator share scope/time window.
- [ ] Panels distinguish failed requests/s from error percentage.
- [ ] 4xx/5xx/429 are interpreted per application policy.
- [ ] Zero denominator is shown as undefined/No data per policy.
- [ ] Histograms have buckets aligned with latency SLOs.
- [ ] Classic histograms keep the `le` label during aggregation.
- [ ] Percentiles are calculated after aggregating bucket rates.
- [ ] Native histograms are queried according to sample type.
- [ ] Does not average per-pod percentiles to form a service percentile.
- [ ] RPS/count is displayed beside error percentage and latency.
- [ ] Unit, legend, panel title, description, and threshold are clear.
- [ ] Variables service/environment/route work with Multi-value/All.
- [ ] Traffic, Errors, and Latency use the same filter scope.
- [ ] Query inspector/Explore verified queries and series.
- [ ] Data links preserve service/time range and open the right detail dashboard.
- [ ] Loki/Tempo correlation tested when datasources exist.
- [ ] Viewer role has required permissions on dashboard and datasources.
- [ ] No PII/request IDs in metric labels.
- [ ] Alerts are based on symptoms/SLOs and include owner/runbook.
- [ ] Save/reload and provisioning source-of-truth/readback pass.

## 16. Self-check questions

1. Which metric groups make up RED?
2. Which operational question separates RED from USE?
3. What are the four Golden Signals?
4. Why should application dashboards prioritize RED at the top?
5. How does a Counter differ from a Gauge?
6. Why is request count typically a Counter?
7. How do Histograms support calculating latency percentiles across multiple instances?
8. Why can't Summary quantiles be aggregated by taking an average?
9. Why shouldn't raw URLs or request IDs be Prometheus labels?
10. How does RPS differ from total requests in one hour?
11. Why use rate before summing counters?
12. When should `increase` be used instead of `rate`?
13. Are HTTP 4xx codes always service errors?
14. How must error percentage numerator and denominator share scope?
15. Why can error percentage be 100% while actual impact is low?
16. When the denominator is 0, what should the panel display?
17. Which label must classic histograms keep when aggregating?
18. Why shouldn't you average p95 across pods?
19. What aspects of latency do p50/p95/p99 show?
20. How do native histograms differ from classic histograms in PromQL?
21. Why is a bucket boundary needed near the latency SLO?
22. When traffic is low, how can p99 be misleading?
23. Why place saturation next to RED without letting it replace RED?
24. What matcher type does a Multi-value dashboard variable need?
25. How do you preserve service/time range when linking to Loki detail?
26. How do exemplars help open traces from a metric point?
27. Why does a missing trace not prove a request did not occur?
28. Which symptoms should alerts be based on and what context do they need?
29. What conditions can cause RPS to double after a deploy?
30. What evidence is needed before concluding a dependency is root cause?

## Remember

**RED is the starting point for application dashboards:** Rate tells you how many requests the system is handling, Errors tell you how many requests failed criteria, Duration tells you how long requests took. Place all three side by side with the same service/environment/time range and the same request definition.

Counters need `rate`/`increase`; error percentages need matching numerator and denominator scope; latency percentiles need properly aggregated Histograms. For classic histograms, keep the `le` label and calculate quantiles after aggregating bucket rates. For native histograms, use queries matching the sample type. Never average Summary/pod quantiles to represent service-wide percentiles.

Saturation, logs, and traces supply the explanation. Queues/DB pools/CPU help spot bottlenecks; Loki gives log content; Tempo shows the request path. A trustworthy dashboard must distinguish zero from No data, display clear units, avoid high cardinality, maintain proper variables/permissions, and guide the on-call engineer to primary evidence.

## References

- [Grafana Docs — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): RED/USE/Golden Signals strategies and dashboard design principles.
- [Grafana Docs — Variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/): variables, dropdowns, query values, and dashboard interactions.
- [Grafana Docs — Manage dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): dashboard linking and passing variables/time ranges.
- [Grafana Docs — Alerting best practices](https://grafana.com/docs/grafana/latest/alerting/guides/best-practices/): symptom-based alerts, context, and actionable guidance for on-call engineers.
- [Prometheus Docs — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, and histogram_quantile.
- [Prometheus Docs — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic/native histograms, quantiles, and aggregation.
- [Prometheus Docs — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming conventions, units, and label cardinality.
- [Prometheus Docs — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/): counter/gauge, request metrics, and instrumentation patterns.
- [Grafana Docs — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/): queries, transformations, and data frames.
- [Grafana Loki Docs — LogQL](https://grafana.com/docs/loki/latest/query/): log querying and filtering by labels/fields.
- [Grafana Tempo Docs — Visualize tracing data](https://grafana.com/docs/tempo/latest/visualize-traces/): trace search, TraceQL, and signal correlation.
