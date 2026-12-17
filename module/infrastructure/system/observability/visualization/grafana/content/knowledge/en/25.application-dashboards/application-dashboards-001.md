# Designing a Health Overview Page for a Service

An operations team has dozens of dashboards, yet when checkout slows down, the on-call engineer still has to open multiple tabs to find which service is failing, whether the request rate has changed, which endpoint has elevated latency, and which dependency is affecting users. A service health overview page answers the first question: **how is the service performing right now, what is changing, and where should we investigate next?**

A good application dashboard is not a collection of charts. It is an ordered investigation interface: starting from overall health and user-facing indicators, then narrowing down by endpoint, instance, or dependency, and finally leading to logs and traces to find evidence. Each panel must answer a clear operational question.

This lesson belongs to the **Application Dashboards** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. This lesson focuses on designing a health overview page for **a single service**, from metric selection, layout, and queries to drilldown and dashboard operations.

After this lesson, you will be able to:

- Identify the audience and operational questions the dashboard needs to answer.
- Use RED (Rate, Errors, Duration) as the foundation for observing service health; supplement with USE (Utilization, Saturation, Errors) when inspecting resources.
- Define SLIs/SLOs, error ratios, latency percentiles, and error budgets with clear time windows.
- Design layouts progressing from overview to endpoints/dependencies and instance details.
- Choose the right Stat, Time series, Bar gauge, Heatmap, Table, State timeline, Logs, and Traces panels.
- Create variables for environment, cluster, namespace, and service; understand All, multi-value, and refresh behavior.
- Use links, annotations, and Explore to transition from aggregated signals to logs/traces.
- Control access permissions, provisioning, UIDs, and dashboard performance.
- Complete a lab to build a service health dashboard with acceptance criteria.

## 1. Which questions does a service health dashboard answer?

### 1.1. Identify the audience before choosing charts

A dashboard may serve multiple roles, but you must identify the **primary user** to choose the right level of detail:

| Audience | Primary question | Appropriate display level |
| --- | --- | --- |
| On-call/SRE | Is the service impacting users? Where to start? | Health, RED, SLO, errors, latency, drilldown |
| Developer | Which endpoint/dependency has an issue? | Route, status code, version, traces, and logs |
| Team lead | Is service quality stable over time? | SLO, error budget, trends, release markers |
| Platform engineer | Is infrastructure causing issues for the service? | CPU, memory, saturation, queue, connection pool |

Do not try to show everything for everyone on a single screen. The overview serves triage; specialized dashboards or Explore serve further investigation.

### 1.2. Turn questions into panels

Before creating a panel, write down the question the panel must answer:

- Are users experiencing errors? → Error ratio and request rate.
- Are requests slower than normal? → p50/p95/p99 latency.
- Which route is the issue concentrated on? → Errors/latency by route.
- Is a single instance abnormal? → Rate/error/latency by instance.
- Which dependency is slowing down requests? → Client spans and dependency metrics.
- Did the incident start after a specific release? → Deploy annotations and version breakdown.
- Is there enough data to draw a conclusion? → No-data state, scrape health, trace/log availability.

One panel should answer only one primary question. If a panel has many series that do not help distinguish the cause, split it or move it to a more detailed dashboard.

### 1.3. Dashboard scope is a single service

This dashboard should have a clear **service identity**. Commonly used dimensions:

- Environment: production, staging, development.
- Cluster/region: where the workload is running.
- Namespace: deployment scope.
- Service: the monitored service.
- Version/revision: the deployed version.
- Route/operation: normalized endpoint or operation name.

A service may run multiple replicas/instances; the overview typically aggregates all instances. The dashboard must allow drilldown when the aggregate shows anomalies.

### 1.4. Distinguish overview dashboards from specialized dashboards

| Dashboard | Purpose | Example |
| --- | --- | --- |
| Service health overview | Rapid triage for one service | Checkout health |
| Endpoint/API detail | Analyze routes and status codes | API latency by route |
| Dependency detail | Investigate database, queue, downstream | Inventory dependency |
| Infrastructure detail | View CPU, memory, saturation | Kubernetes workload |
| SLO/reliability | Track objectives and error budget | Checkout availability SLO |

The overview page can contain links to detailed dashboards. Do not cram every CPU, JVM, database, queue, endpoint, and trace chart onto the first page.

## 2. Choosing foundational signals: RED and USE

### 2.1. RED for application health

RED is a way to organize the key metrics of a service:

| Letter | Metric | Question |
| --- | --- | --- |
| Rate | Requests/operations per second | How much traffic is passing through the service? |
| Errors | Error count or error rate | How many requests are failing? |
| Duration | Processing duration | How long do users have to wait? |

This is the right group for the top row of a service health dashboard because it is close to user experience. You must align the definitions of request, error, and duration across metrics, alerts, and SLOs.

### 2.2. Rate: traffic over time

Rate shows whether the service is receiving traffic and whether traffic is increasing or dropping abnormally. For a total requests counter, use `rate()` or `irate()` appropriately instead of displaying the raw counter:

```promql
sum(
  rate(http_requests_total{
    service=~"$service",
    environment=~"$environment"
  }[5m])
)
```

This is an example with illustrative metric and label names. Actual names may be `http_server_request_duration_seconds_count`, `http_server_requests_total`, or names defined by your instrumentation. Verify the metric in Prometheus before putting it on the dashboard.

`rate()` calculates the per-second average rate over the window; counter resets are handled. For an overview dashboard, a 5-minute window usually smooths out short-term noise. Shorter windows react faster but fluctuate more.

### 2.3. Errors: count and ratio

Error count shows the absolute number of errors. Error ratio shows the proportion of errors out of total requests:

\[
\text{Error ratio}=\frac{\text{Failed requests}}{\text{All requests}}
\]

PromQL example assuming the `status_code` label uses HTTP status:

```promql
sum(rate(http_requests_total{
  service=~"$service",
  environment=~"$environment",
  status_code=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service=~"$service",
    environment=~"$environment"
  }[5m])),
  1e-9
)
```

In this example, an error is defined as HTTP 5xx. An application may need to include certain business 4xx or RPC statuses; do not automatically treat all 4xx as server errors. Document the error policy clearly in the panel description and use the same definition for SLIs/alerts.

If there is no traffic, the ratio is meaningless. Use a clear No data/No traffic state instead of showing 0% errors as if confirming the service is healthy.

### 2.4. Duration: latency percentiles

Latency requires viewing the distribution, not just the average. p50 describes the typical experience; p95/p99 expose tail latency experienced by a small group of requests.

With a Prometheus histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service=~"$service",
      environment=~"$environment"
    }[5m])
  )
)
```

Replace `0.95` with `0.50` or `0.99` to get p50/p99. With multiple services or routes in the same query, keep additional labels in `sum by (le, service, route)` to compute percentiles separately for each group.

**Do not average per-instance p95 values** to create a service-wide p95. You must aggregate histogram buckets first and then call `histogram_quantile()`. If the metric is a summary quantile, you cannot aggregate quantiles across instances the same way as a histogram.

### 2.5. USE for resources and saturation

USE is useful when RED indicates a service issue and the on-call engineer needs to check resources:

| Letter | Metric | Example |
| --- | --- | --- |
| Utilization | Resource usage level | CPU usage / CPU limit |
| Saturation | Queued work or backlog | Queue depth, pending requests, throttling |
| Errors | Resource-related errors | OOM, connection failures, disk errors |

There is no need to put all USE metrics on the front page. Choose resources practically related to the service: CPU throttling, memory pressure, thread pool, connection pool, queue depth, or database connections.

### 2.6. RED and USE complement each other

RED describes **the output the service produces**. USE describes **the state of resources the service depends on**. High CPU alone does not prove users are impacted; rising latency while CPU is low may suggest waiting on network, queue, or dependency.

When investigating:

1. Start from RED to confirm the symptom.
2. Break down by route/status/version.
3. Check USE of the workload and related dependencies.
4. Open traces to find where time is spent waiting.
5. Open logs to read specific errors.

## 3. SLIs, SLOs, and error budgets on the dashboard

### 3.1. An SLI is a measurable quantity

A **Service Level Indicator (SLI)** is a quantitative measure of service quality from the user's or service contract's perspective. Examples:

- Availability SLI: proportion of valid requests that succeed.
- Latency SLI: proportion of requests completing below a chosen threshold.
- Freshness SLI: proportion of data updated within the required time.

An SLI definition needs:

- Event population: which requests are counted?
- Good event: what condition counts as good?
- Bad event: what condition counts as bad?
- Window: the evaluation window.
- Exclusions: are health checks, synthetic tests, or internal traffic excluded?

Without these conditions, the same dashboard can produce two sets of results even if the query does not change.

### 3.2. An SLO is a target within a window

Example:

```text
Service: checkout
Availability SLO: 99.9%
Window: rolling 30 days
Good event: valid request not returning 5xx
Bad event: valid request returning 5xx
```

This is only an illustrative example. Actual SLOs must be agreed upon with the product/service owner. Do not pick 99.9% just because it is a popular number.

### 3.3. Error budget

With a 99.9% availability SLO, the fractional error budget is:

\[
1-0.999=0.001=0.1\%
\]

In a window with 1,000,000 requests in the population, the theoretical budget is 1,000 bad events. If there have already been 700 bad events, 300 bad events remain in that window, per the example definition.

The dashboard should display:

- SLO target.
- Current SLI in the window.
- Remaining error budget or percentage of budget consumed.
- Burn rate if available.
- Clear time window and event population.

Do not display an "availability" percentage without stating the window and population.

### 3.4. Latency SLI

Latency SLI example: proportion of valid requests completing within 300 ms:

\[
\text{Latency SLI}=
\frac{\text{Requests with duration}\leq 300ms}
{\text{Total valid requests}}
\]

This is a threshold-based SLI, distinct from p95 latency. p95 is a percentile of the distribution; a latency SLI is the proportion of events below a threshold. Both can be used on the dashboard, but their meanings must be clearly stated.

### 3.5. Burn rate

Burn rate indicates how fast the error budget is being consumed compared to the allowable rate to meet the SLO over the window. With a 99.9% SLO, the error budget fraction is 0.001. If the actual error ratio is 0.5%, the burn rate is:

\[
\text{Burn rate}=\frac{0.005}{0.001}=5
\]

A burn rate of 5 means the budget is being consumed 5 times faster than the allowable average rate. This is a signal of the speed of reliability degradation, not error count.

An overview dashboard may show short-term and long-term burn rates; the alerting policy must be designed separately according to impact severity and SLO window.

## 4. Time range, refresh, and dashboard variables

### 4.1. Time range determines chart meaning

A dashboard must make clear what time window is being viewed. Common choices:

| Time range | Purpose |
| --- | --- |
| Last 15 minutes | Triage an ongoing incident |
| Last 1 hour | View recent trends and impact of changes |
| Last 6 hours | Compare periods within a shift |
| Last 24 hours | View daily traffic cycles |
| Last 7 days | Compare weekly trends |
| Rolling 30 days | SLI/SLO and error budget if defined monthly |

Do not use a single time range for every panel if their meanings differ. For example, operational p95 latency may use a 5-minute rate window within a 1-hour dashboard time range; a 30-day SLO needs its own query window or recording rule.

### 4.2. Auto refresh and sampling interval

Refreshing too fast can create heavy query load without providing fresher data than the scrape interval or ingestion delay. Choose refresh based on:

- Scrape interval and ingestion latency.
- Rate of change of the service.
- Query cost and panel count.
- Dashboard role (NOC live view vs. trend analysis).

A common starting point is 30 seconds or 1 minute for a service overview; long-term analysis dashboards may not need auto refresh. This is a starting point, not a rule for every system.

### 4.3. Dashboard variables create a reusable template

The variable order should usually be:

1. `environment`
2. `cluster`
3. `namespace`
4. `service`
5. `route` (if drilldown is needed)

Higher-level variables filter the value set of lower-level variables. For instance, when switching environment to staging, the cluster/service lists should update to match staging.

### 4.4. Query examples for Prometheus variables

In a Prometheus datasource, Grafana variable queries can use `label_values()` syntax in supported versions:

```text
environment:
label_values(http_requests_total, environment)

cluster:
label_values(http_requests_total{environment=~"$environment"}, cluster)

namespace:
label_values(http_requests_total{
  environment=~"$environment",
  cluster=~"$cluster"
}, namespace)

service:
label_values(http_requests_total{
  environment=~"$environment",
  cluster=~"$cluster",
  namespace=~"$namespace"
}, service)
```

Metric and label names in the example must be replaced according to your actual schema. With newer datasource/plugin versions, the query editor may offer different variable query types; use the current UI to select label values and metric selectors.

### 4.5. Multi-value and All

If a variable allows multiple values, use a regex matcher in PromQL:

```promql
http_requests_total{
  environment=~"$environment",
  service=~"$service"
}
```

If a variable allows only a single value, an equality matcher may be clearer. When enabling Include All, configure Custom all value as `.*` if the query uses a regex matcher. Do not use All value `.*` with an equality matcher because it will look for a label value literally equal to the string `.*`.

### 4.6. Refresh behavior

Choose variable refresh based on how the data changes:

- **On dashboard load:** suitable for service/namespace lists that change frequently.
- **On time range change:** use when the value list depends on the time range, such as labels appearing only within the viewed period.
- **Never:** use for static, manually managed variables.

Do not continuously refresh every variable every few seconds if label lists are large. Variable queries can be resource-intensive and slow down dashboard loading.

### 4.7. Display variables so on-call engineers know the scope

Keep key variables like environment/service at the top of the dashboard. Technical variables that rarely need interaction can be hidden, but the filter scope must be clearly described. Avoid having the dashboard show production while the user thinks they are viewing staging.

## 5. Dashboard layout: from health to investigation

### 5.1. Top row: recognize status in seconds

The top row should answer three questions:

- Does the service have traffic?
- Are errors exceeding normal levels?
- Is latency exceeding the target?

A starting layout:

| Panel | Content | Visualization |
| --- | --- | --- |
| Service status | Healthy / Degraded / No traffic / No data | Stat |
| Request rate | Requests per second | Time series or Stat |
| Error ratio | % errors in a short window | Stat |
| p95 latency | ms or s | Stat |
| SLO / budget | Current SLI, remaining budget | Stat or Gauge |

Do not mark Healthy based solely on a single query returning 0 errors. You must check traffic, scrape health, and data freshness; distinguish No traffic from No data.

### 5.2. Second row: RED trends

Place Rate, Errors, and Duration along the same time axis so on-call engineers see simultaneous changes:

- Request rate rising alongside error ratio may indicate overload or a new traffic burst.
- Latency rising while rate is stable may suggest a dependency or saturation.
- A sudden rate drop may be due to outage, routing, or a telemetry gap.
- Error count rising while ratio is stable may simply be due to higher traffic.

Use the same time range and timezone to avoid misaligned comparisons.

### 5.3. Third row: breakdown by route and dependency

Suitable panels:

- Top routes by request rate.
- Routes with high error ratio.
- Routes with high p95/p99 latency.
- Dependency request rate/error/duration.
- Endpoint table with data links to a detailed dashboard or Explore.

Limit the number of series. If route labels have paths containing dynamic IDs, normalize the route template such as `/orders/{id}`; otherwise, cardinality and legends can grow very large.

### 5.4. Bottom row: resources and release context

Place USE metrics and deploy annotations at the bottom:

- CPU usage/throttling.
- Memory working set/limit or OOM events.
- Connection pool active/idle/waiting.
- Queue depth/backlog.
- Pod/instance availability.
- Deployment/version markers.

These panels help explain RED, but should not occupy a higher position than user-facing symptoms.

### 5.5. Reference layout diagram

```text
┌─────────────────────────────────────────────────────────────┐
│ Environment | Cluster | Namespace | Service | Time range     │
├─────────────────────────────────────────────────────────────┤
│ Service status | RPS | Error % | p95 latency | SLO budget    │
├─────────────────────────────────────────────────────────────┤
│ Request rate over time       | Error ratio over time         │
│ Latency p50/p95/p99          | Latency distribution/heatmap  │
├─────────────────────────────────────────────────────────────┤
│ Top routes by error/latency  | Dependency health              │
│ Route details table          | Trace/log drilldown            │
├─────────────────────────────────────────────────────────────┤
│ CPU / throttling             | Memory / OOM                   │
│ Queue / pool saturation      | Deployments / annotations      │
└─────────────────────────────────────────────────────────────┘
```

This is a logical layout, not a requirement to use the exact number of columns or dimensions. Rearrange according to common questions for the service.

## 6. Choosing visualizations and panel presentation

### 6.1. Stat

Use **Stat** for a single summary value over the current range or the latest value:

- Current request rate.
- Error ratio.
- p95 latency.
- SLO compliance.
- Active instances.

A Stat panel should have:

- Clear unit: req/s, %, ms, s, bytes, count.
- Appropriate decimals.
- Meaningful thresholds tied to SLO/operational policy.
- Description stating the query window and calculation.
- Clear No value/No data behavior.

Do not use Stat for data where trends need to be understood; use Time series if viewers need to know when a value increased.

### 6.2. Time series

Use Time series to observe trends over time:

- RPS and error ratio.
- p50/p95/p99 latency.
- CPU/memory/queue.
- Request duration per dependency.

Configure clear series names in the legend. Units must be consistent; do not mix seconds and milliseconds on the same axis without explanation. If series differ greatly in scale, consider separate axes or separate panels.

### 6.3. Heatmap

Heatmap is suitable for latency distributions across histogram buckets over time. It helps reveal tail latency and distribution shifts that a single p95 line cannot fully show.

Histogram buckets query example:

```promql
sum by (le) (
  rate(http_request_duration_seconds_bucket{
    service=~"$service",
    environment=~"$environment"
  }[5m])
)
```

Select the Heatmap visualization and configure the bucket format to match Prometheus histogram data. If the panel does not recognize bucket series as expected, check the query format and mapping; do not use a Heatmap just because the data is numeric.

### 6.4. Bar gauge

Use Bar gauge to compare a set of current values:

- CPU usage by instance.
- Error ratio by route.
- Queue depth by worker.
- Active connections by pool.

Sort descending by value and limit to top N. Display instance/route names clearly; do not put hundreds of series into one gauge panel.

### 6.5. Table

Table is suitable for detailed investigation and creating data links:

| Service/Route | RPS | Error % | p95 | Action |
| --- | ---: | ---: | ---: | --- |
| GET /catalog | 120 | 0.1% | 85 ms | Explore |
| POST /orders | 45 | 2.4% | 680 ms | Trace |

The example shows illustrative data. You can use transformations to join query results or organize fields, but avoid turning a simple table into a hard-to-maintain transformation pipeline.

### 6.6. State timeline and annotations

State timeline is suitable for states over time such as:

- Deployment rollout status.
- Pod ready/unready.
- Circuit breaker open/closed.
- Queue consumer state.
- Maintenance window.

Annotations mark deploys, rollbacks, incidents, or config changes. Markers help correlate timing, but do not prove causation.

### 6.7. Logs and Traces panels

A Logs panel shows specific events, while a Traces panel shows the structure of a request:

- Logs: message, severity, service, trace ID, request ID.
- Traces: waterfall, parent-child, span status, duration, attributes.

Place links from overview panels to Explore or specialized dashboards. Do not embed a fixed trace in the overview and let viewers mistake it as representative of all requests.

### 6.8. Thresholds and colors

Thresholds must reflect agreed SLOs or operational limits:

- Error ratio: alert when exceeding the error policy.
- p95: compared against latency objective.
- CPU: based on limit/capacity and sustained duration.
- Queue depth: based on backlog processing capacity.

Do not set the same threshold for all services if workloads and SLOs differ. Use colors purposefully with text labels; do not rely solely on color to convey status.

### 6.9. No data, null, and zero

These three states are different:

- **Zero:** the query has data and the value equals 0.
- **Null:** there is a timestamp point, but the value is empty/undefined.
- **No data:** the query returns no series/points within the range.

Do not mechanically convert No data to 0. For instance, missing request metrics could mean no traffic, scrape failure, service not running, or wrong label filter. Use an auxiliary panel checking target health or traffic to explain it.

### 6.10. Panel title, description, and unit

Name panels by quantity and scope, for example:

- `Request rate — req/s`
- `5xx error ratio — last 5m`
- `p95 request duration — ms`
- `CPU throttling — by pod`

The panel description should state the query window, population, metric assumptions, threshold, and a link to SLO documentation if available. Avoid generic titles like `Overview 1`, `Graph`, or `Value`.

## 7. Building RED panels with PromQL

The queries below use illustrative metric names and labels. Before using them, check the actual metrics in Prometheus Explore; metric names, label keys, and error semantics may vary by SDK/exporter.

### 7.1. Total request rate

```promql
sum(
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

`$__rate_interval` automatically picks a rate window suited to the scrape interval and Grafana display range. If the datasource/version does not support this macro, use an explicit range vector such as `[5m]` and adjust according to scrape frequency.

### 7.2. Request rate by route

```promql
sum by (route) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

Routes must be normalized into route templates, e.g., `/orders/{id}`. Avoid labels containing URL paths with actual IDs.

### 7.3. Service-wide error ratio

```promql
sum(rate(http_requests_total{
  environment=~"$environment",
  service=~"$service",
  status_code=~"5.."
}[$__rate_interval]))
/
clamp_min(
  sum(rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])),
  1e-9
)
```

Set Unit = Percent (0.0–1.0) or Percent (0–100) matching how Grafana formats the value. Do not multiply by 100 if the panel unit already converts fractions to percentages.

### 7.4. Error ratio by route

```promql
sum by (route) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service",
    status_code=~"5.."
  }[$__rate_interval])
)
/
clamp_min(
  sum by (route) (
    rate(http_requests_total{
      environment=~"$environment",
      service=~"$service"
    }[$__rate_interval])
  ),
  1e-9
)
```

To avoid top routes with very low traffic showing a high ratio despite low impact, view RPS/error count alongside it. You can set a minimum request threshold in the query or filter the results.

### 7.5. p95 latency by route

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket{
      environment=~"$environment",
      service=~"$service"
    }[$__rate_interval])
  )
)
```

Set Unit = seconds or convert to milliseconds in the panel using field unit/scale. Keep the bucket label `le` in the aggregation; omitting it prevents histogram_quantile from computing properly.

### 7.6. p50, p95, and p99 on the same panel

You can create three queries against the same histogram buckets, each using a different quantile. Set explicit legends `p50`, `p95`, `p99`. If using multiple queries in one panel, ensure every query shares the same time range and service selector.

### 7.7. SLO latency threshold ratio

If the histogram has a bucket exactly at 300 ms, the proportion of requests under the threshold can be calculated:

```promql
sum(rate(http_request_duration_seconds_bucket{
  environment=~"$environment",
  service=~"$service",
  le="0.3"
}[$__rate_interval]))
/
clamp_min(
  sum(rate(http_request_duration_seconds_count{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])),
  1e-9
)
```

The query is only accurate if the bucket `le="0.3"` actually exists and the count metric uses the same event population. If histogram buckets lack the exact boundary, use an appropriate bucket or a recording rule designed for the SLI; do not interpolate precisely from a non-existent bucket.

### 7.8. Instance count and availability

A service may still have successful requests while only one replica remains active. Monitor the number of instances/targets:

```promql
count(up{
  job=~"$service",
  environment=~"$environment"
} == 1)
```

Metric labels and job naming must match the scrape configuration. Cross-check the available target count against desired replicas from Kubernetes metrics if needed. Do not use Prometheus target count alone to assert application readiness.

### 7.9. CPU utilization and throttling

Illustrative query for CPU usage by pod:

```promql
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace=~"$namespace",
    pod=~"$service-.*",
    container!="",
    image!=""
  }[$__rate_interval])
)
```

The result is in CPU cores currently used. To get utilization relative to limit, divide by the corresponding CPU limit and ensure both queries share the same labels/granularity. Container metrics may differ across cAdvisor, kubelet, and platforms.

### 7.10. Recording rules for repeated queries

If a dashboard has multiple panels reusing the same error ratio or latency histogram calculation, you can create recording rules in Prometheus to precompute them. Example:

```yaml
groups:
  - name: service-health
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (environment, service) (
          rate(http_requests_total[5m])
        )
      - record: service:http_errors:rate5m
        expr: sum by (environment, service) (
          rate(http_requests_total{status_code=~"5.."}[5m])
        )
```

This is an example where you need to verify your team's label schema, rule evaluation interval, and naming convention. Dashboards can use recording rules to reduce query cost; rule changes require review and deployment through managed Prometheus configuration.

## 8. Transformations and data aggregation

### 8.1. When is a transformation needed?

Transformations process query results in Grafana to create readable tables or visualizations. Use them when you need to:

- Join two query results by service/route/instance.
- Organize fields and rename display names.
- Reduce time series into a single current value.
- Filter fields/rows.
- Sort or limit top N.
- Convert labels into columns.

If you can compute it accurately in PromQL/LogQL/TraceQL, it is usually better to keep logic in the datasource so results remain reusable and independently testable.

### 8.2. Join by a stable key

For example, to build a route table with RPS and p95:

- Query A returns route and RPS.
- Query B returns route and p95.
- Transformation join by field uses route as the key.
- Organize fields to set column order and display names.

Both queries must use the same route normalization and the same environment/service filters. If one query has route `/orders/123` and the other has `/orders/{id}`, the join will fail or produce missing rows.

### 8.3. Reduce

Reduce converts time series into a single value or set of values using calculations like Last, Mean, Max, Min. Use Last for current Stat; use Max when the question is the peak in the time range. Do not use Mean on a p95 series and call the result the p95 of the entire range.

### 8.4. Organize fields

Organize fields can:

- Rename fields.
- Hide technical fields.
- Reorder columns.
- Keep important fields for data links.

Do not hide Trace ID/route/service fields if data links need them. After editing transformations, re-test the links and panel queries.

### 8.5. Merge and join are not the same

Merge combines series/frames based on the data structure Grafana receives; join by field merges rows based on a key. If results have duplicate key rows or incompatible time fields, the table may duplicate rows or produce nulls. Inspect input frames before adding transformations.

### 8.6. Avoid hard-to-understand transformation chains

A panel with many consecutive transformations can make results hard to debug. Name queries clearly (A, B with meaningful aliases), keep transformations minimal, write descriptions, and test the panel under both single-service and All selections. If the logic gets too complex, move it to a recording rule or clearer query.

## 9. Drilldown: from dashboard to logs and traces

### 9.1. Dashboard links and panel links

Dashboard links are suitable for navigating to a related dashboard, e.g., from Checkout health to Checkout API details. Panel links open a dashboard/URL from panel context. Data links attach to a specific field/series/row, suited for opening the selected route, instance, or Trace ID.

| Link type | When to use |
| --- | --- |
| Dashboard link | Switch to another dashboard with the same service/environment |
| Panel link | Open an investigation page tied to the panel |
| Data link | Pass values of the selected series/row |
| Derived field | Generate a link from a log field such as Trace ID |
| Explore link | Open a prefilled query in Explore |

### 9.2. Linking from route table to detailed dashboard

In the route table, configure a data link that takes the route value from the selected row and passes it into the API details dashboard. Preserve environment, cluster, namespace, and service so the target dashboard keeps the same scope.

Illustrative URL pattern example:

```text
/d/checkout-api/checkout-api-details?var-environment=production&var-service=checkout&var-route=%2Forders%2F%7Bid%7D
```

This is a path template; replace the dashboard UID and variables with your actual dashboard. Properly encode the route so `/`, `{}`, and query characters do not break the URL.

### 9.3. Linking from logs to traces

Loki datasources can configure Derived fields to extract `trace_id` and create an internal link to Tempo. The log line must contain a properly formatted Trace ID, the target datasource must have the right UID/tenant, and the trace must exist. A derived field creates a link to the extracted value; it does not create the trace or guarantee it was stored.

If a log only has `request_id`, do not send it to Tempo as if it were a Trace ID. Search for the request ID in Loki or open a request console that understands that ID.

### 9.4. Linking from traces to logs

Tempo datasources can configure Trace to logs pointing to Loki. Tag mapping must match Loki labels; time shifts must be wide enough around the span; filtering by trace ID/span ID only works when log records contain those IDs.

A link filtering only by time may return logs from other requests. Check Trace ID, Span ID, service, and tenant before assuming a log line belongs to that span.

### 9.5. LogQL panel for a service

Example querying service logs:

```logql
{service_name=~"$service", environment=~"$environment"}
  |= "error"
```

If label names differ, adjust the selector. You can parse JSON to filter by severity:

```logql
{service_name=~"$service", environment=~"$environment"}
  | json
  | level="error"
```

Do not put high-cardinality trace ID, request ID, or user ID into Loki stream labels just for dashboard filtering.

### 9.6. TraceQL panel/search for a service

Example finding traces with Error spans from the service:

```traceql
{ resource.service.name =~ "$service" && status = error }
```

Example finding traces with duration greater than 1 second:

```traceql
{ resource.service.name =~ "$service" && trace:duration > 1s }
```

Ensure resource attribute names match actual spans and the Tempo datasource supports TraceQL. Use Explore to test the query before placing it on the dashboard.

### 9.7. Preserving context across signals

A useful drilldown must preserve:

- Environment/tenant.
- Service and namespace.
- Time range or window around the event.
- Route/operation if available.
- Trace ID or request ID when data exists.

If a dashboard link drops the time range, on-call engineers may open logs and miss the event. Test URLs/data links after saving the dashboard and try them from an actual row/series.

## 10. Annotations, alerting, access permissions, and provisioning

### 10.1. Annotations create context markers

Annotations can record:

- Deploy/release start and end.
- Rollback.
- Configuration changes.
- Incident start/mitigation/resolution.
- Maintenance windows.

A good annotation has a timestamp, event type, service/version, and link to the release/incident record if permitted. Do not put secrets, tokens, or customer data in annotations.

Place annotations on RED panels so viewers can compare change timestamps with rate/error/latency. An event occurring before a symptom is only a temporal correlation; multiple pieces of evidence must be cross-checked before concluding causation.

### 10.2. Panel thresholds are not alert rules

Thresholds in visualizations primarily change how values are displayed. They do not send notifications on their own and do not replace alert rules.

An alert rule needs:

- Clear query and condition.
- Evaluation interval.
- Pending period/for duration to avoid alerting on brief spikes.
- Labels such as service, environment, severity.
- Annotations describing the symptom and runbook.
- Separately managed contact points/notification policies.

The dashboard should link to alert rules/runbooks if available. Avoid creating two different error ratio definitions between the dashboard and the alert; ideally use the same recording rule or query contract.

### 10.3. Access permissions by folder and datasource

A production health dashboard may contain sensitive information about topology, logs, traces, internal URLs, and user activity. You must manage:

- Folder/dashboard view permissions by team or role.
- Dashboard edit permissions by owner.
- Access permissions for Loki/Tempo/Prometheus datasources.
- Tenant and data source permissions if using multi-tenant setups.
- Detailed log/trace viewing permissions per data policy.

Hiding a panel or variable is not a security mechanism. Users with datasource query permissions can access data according to their backend permissions. Verify permissions in both Grafana and source systems.

### 10.4. Stable datasource UIDs

Dashboard JSON typically references datasources by UID. Set explicit and stable UIDs for Prometheus, Loki, and Tempo; avoid relying solely on display names. When renaming a datasource or deploying across environments, re-verify UIDs and mappings.

Datasource configuration example with UID:

```yaml
apiVersion: 1
datasources:
  - name: Prometheus - production
    uid: prometheus-prod
    type: prometheus
    access: proxy
    url: http://prometheus.monitoring.svc:9090
    isDefault: true
```

This is an illustrative configuration; URL, authentication, TLS, and access mode must match your environment. Do not include real passwords or tokens in examples/dashboard JSON.

### 10.5. Provisioning dashboards from files

For dashboards managed via Git/configuration management, file provisioning can be used:

```yaml
apiVersion: 1
providers:
  - name: service-dashboards
    orgId: 1
    folder: Application Services
    type: file
    disableDeletion: false
    editable: false
    options:
      path: /var/lib/grafana/dashboards/services
```

The provider above illustrates how Grafana loads dashboards from a directory. The path must exist in the Grafana container/host and dashboard files must contain valid JSON.

Certain dashboard metadata should be explicitly managed:

```json
{
  "uid": "checkout-health",
  "title": "Checkout Service Health",
  "tags": ["service-health", "checkout", "production"],
  "timezone": "browser",
  "refresh": "30s",
  "time": {
    "from": "now-1h",
    "to": "now"
  }
}
```

This is an illustrative fragment, not a full dashboard JSON. A dashboard needs panels, datasource references, variables, and a schema compatible with the deployed Grafana version.

### 10.6. Dashboard change workflow

1. Edit the dashboard in a development environment or managed source file.
2. Review queries, UID, variables, links, permissions, and panel descriptions.
3. Export/commit JSON or update the source file per workflow.
4. Deploy to staging; verify datasource mappings and data availability.
5. Test the dashboard over short/long time ranges and single/multi-value variables.
6. Publish to the production folder according to granted permissions.
7. Monitor dashboard load time and query errors after rollout.

If datasources/dashboards are provisioned and UI-read-only, update the source of truth; do not rely on temporary UI edits.

### 10.7. Owner and operational documentation

Every production dashboard should have:

- Owner/team.
- Service and environment description.
- Runbook link.
- SLO/SLI definition link.
- Datasource/UID list.
- Contact or escalation path per organizational process.
- Last reviewed date if the dashboard changes frequently.

Dashboards without an owner easily become a dumping ground for old queries and outdated thresholds.

## 11. Performance and maintainability

### 11.1. Reduce unnecessary queries

A dashboard with 30 panels, each running 3 queries and refreshing every 10 seconds, can generate heavy load. Optimize by:

- Keeping only panels that serve operational questions.
- Using recording rules for repeated/heavy calculations.
- Limiting time range and series.
- Using the right query type: Range for trends, Instant for a single current value.
- Avoiding duplicate identical queries across panels when shared queries/recording rules can be used.

### 11.2. Use `$__rate_interval` and sensible Min interval

`$__rate_interval` helps select a range vector suited to the scrape interval and query resolution. If the rate window is smaller than the gap between samples, `rate` may lack enough points to compute.

Min interval/max data points affect query resolution. Setting it too low can produce too many points and high load; setting it too high can hide spike details. Check Query Inspector and real data when tuning.

### 11.3. Label cardinality

Do not put per-request/user/order unique values into metric labels. High-cardinality labels increase time series counts, memory usage, and query cost. Common examples to avoid:

- request_id, trace_id, span_id.
- user_id, session_id, order_id.
- URL paths containing dynamic IDs.
- raw SQL or exception messages.

Use route templates, service, environment, status class, and dimensions with controlled cardinality. Trace IDs belong in exemplars/correlation or logs/traces per appropriate design.

### 11.4. Limit top N and legends

Route/dependency panels should limit Top N by rate/error/latency. Use concise legends, meaningful aliases, and avoid showing full pod UIDs/hashes if on-call engineers do not need them.

If all instances must be viewed, use a Table or detailed dashboard rather than stuffing hundreds of series onto one Time series panel.

### 11.5. Repeat panels and variables

Repeating panels by service/instance can be handy when comparing a small group. However, many variable values can multiply panels and queries very quickly. Set selection limits and avoid repeating by every route if route cardinality is high.

### 11.6. Query caching and dashboard load

Long dashboard time ranges, many users, and continuous refreshes can create concurrent load. Consider query caching at the datasource/backend if appropriate; reduce refresh rates for long-term dashboards; prefer recording rules; and measure load time rather than just panel count.

### 11.7. Inspecting with Query Inspector

When a panel is slow or failing:

1. Open Inspect/Query inspector.
2. View the actual query after variables/macros are interpolated.
3. Check time range, step, max data points, and response size.
4. Identify which query is slowest.
5. Test the query directly in datasource Explore.
6. Narrow selectors/time range or use a recording rule if needed.

Do not conclude the datasource is slow solely from total dashboard render time; a panel may be waiting on multiple queries or Grafana-side transformations.

## 12. Checking dashboard quality before putting into operation

### 12.1. Metric contract

Every metric panel must know:

- Metric type (counter, gauge, histogram, summary).
- Unit.
- Label keys and cardinality.
- Scope (service, route, instance, region).
- Error/success definition.
- Scrape/recording interval.

If the metric name looks right but the label schema differs, the query may return No data without a syntax error.

### 12.2. Consistency checks

Compare:

- Service-wide RPS vs. sum of RPS by route.
- Error count vs. error ratio and request volume.
- p95 by route vs. service-wide p95.
- Availability SLI vs. error policy.
- Dashboard queries vs. alert rules/recording rules.

Do not expect the sum of route p95s to equal service-wide p95; quantiles are not additive. However, request counts by route can be reconciled against the total if populations/labels are not excluded.

### 12.3. No traffic and telemetry failure

If request rate = 0:

- Check target up and scrape health.
- Check whether the service is deployed/receiving routing.
- Check time range and environment/service variables.
- Check metric name/label selectors.

If a target is down or metrics are missing, the dashboard must reflect telemetry/No data status—do not display Healthy just because error ratio has no samples.

### 12.4. Test variables in every state

Test:

- Single environment, single service.
- All services if allowed.
- Multi-value selection.
- No data in the time range.
- Changing time range after the dashboard has loaded.
- Dependent variables (cluster → namespace → service).

Ensure All values, regex matchers, and variable refresh work consistently across all panels.

### 12.5. Test links and permissions

Click and test:

- Dashboard links and panel links.
- Data links from route/instance rows.
- Logs/Trace links.
- Runbook/SLO links.

Verify links preserve environment, service, tenant, and time range; unauthorized users must not view source data through a link that accidentally broadens scope.

### 12.6. Test panel rendering

View the dashboard on:

- Laptop screen and large monitor.
- Dark/light theme if the team uses both.
- Short and long time ranges.
- Many series and few series.
- No data and query error states.

Avoid truncated titles, duplicate legends, unclear units, misleading axis scaling, or inconsistent threshold colors.

## 13. Investigation scenario: checkout enters degraded state

**Hypothetical scenario:** the on-call engineer receives reports that some customers cannot create orders. The checkout dashboard shows:

| Metric | Before incident | Current |
| --- | ---: | ---: |
| Request rate | 80 req/s | 82 req/s |
| 5xx error ratio | 0.1% | 4.8% |
| p95 latency | 240 ms | 1,420 ms |
| Active instances | 6 | 6 |
| CPU utilization | 45% | 48% |

These numbers are illustrative only. They suggest the service still receives traffic and replicas still exist; errors/latency increased while CPU remained nearly steady. Cause cannot be concluded from this table alone.

### 13.1. Confirm the symptom with RED

1. Select environment production and service checkout.
2. Set time range 1 hour, refresh 30 seconds.
3. Compare request rate before and during the incident.
4. Confirm error ratio increased over the same event population.
5. Compare p95/p99 latency and observe when it started rising.
6. Check no-data/target health to rule out a telemetry gap.

### 13.2. Narrow down by route

Open Top routes by error ratio and the route details table. Suppose POST /orders has a high error ratio while GET /catalog is normal. This narrows the scope to the order creation flow.

Check request volume simultaneously; a route with 1 error on 1 request has a 100% ratio, but its impact differs from a route with hundreds of errors per second.

### 13.3. Check USE and dependencies

CPU has not risen significantly, so there is no clear evidence of CPU saturation. Check:

- Connection pool active/waiting.
- Database latency and connection errors.
- Inventory dependency error/latency.
- Queue backlog or timeouts.
- Pod restarts and memory pressure.

If connection pool waiting increases alongside p95, this is a hypothesis to verify using traces/logs.

### 13.4. Drill down to traces and logs

From the route table, open Explore or the endpoint details dashboard while preserving service/environment/time range. Search for traces with Error status or high duration. Open a trace, inspect the critical path and span details; then open Logs for this span if configured.

Logs may show `connection acquisition timed out`; traces may show the database client span waiting for nearly the entire request duration. Check connection pool metrics to confirm this is a pattern across many requests.

### 13.5. Check release annotations

If an annotation shows a new release was deployed right before latency increased:

- Compare new/old versions by error ratio and p95.
- View rollout timeline and instance count.
- Check connection pool or timeout configuration changes.
- Cross-check logs and traces before/after release.

A deploy marker is a clue. Conclude a release caused the failure only with consistent evidence; if rollback is needed, follow the organization's change/incident procedure.

### 13.6. Evidence-based operational conclusion

Good assessment:

> "Checkout is still receiving traffic and all six instances are being scraped. Error ratio and p95 increases are concentrated on POST /orders. CPU is largely unchanged; connection pool waiting increased and traces show prolonged database client spans. Need to check connection pool/configuration changes in the latest release and verify with database metrics/logs."

Unproven assessment:

> "CPU is not high so infrastructure is unrelated" or "the latest release is definitely the cause."

The overview dashboard helps identify where to investigate; causal evidence must be verified across multiple signals.

## 14. Lab exercise: building a health dashboard for a service

### Lab objectives and prerequisites

Create a Grafana dashboard for a sample `checkout` service featuring:

- Variables environment, cluster, namespace, service.
- Top row showing service status, request rate, error ratio, p95 latency, and SLO/budget.
- RED time series and a latency distribution panel.
- Routes/dependencies table for drilldown.
- Appropriate USE panels.
- Links to Loki/Tempo Explore.
- Release/incident annotations.
- Verified access permissions, UID, and provisioning.

Prerequisites:

- Grafana with permissions to create dashboards in the lab folder.
- Prometheus datasource returning metrics for the sample service.
- If available, Loki and Tempo datasources containing corresponding logs/traces.
- Learner has read permissions on datasources and configuration permissions for the lab dashboard.

If real telemetry is unavailable, you may build the dashboard using mock queries/CSV test datasources per lab rules, but mark it **SIMULATED/NOT_VERIFIED**. Do not claim panels were verified against production Prometheus/Loki/Tempo.

### Part A — Define the metric contract

1. Record service name, owner, environment, and datasource UID.
2. Identify the actual request counter metric and label keys.
3. Identify the latency histogram/summary metric and unit.
4. Document the error definition: HTTP 5xx, RPC errors, or business failures.
5. Define the event population for availability/latency SLIs.
6. Record the SLO target, rolling window, and error budget policy confirmed by the owner; if unavailable, mark NOT_DEFINED.
7. Verify route labels are normalized and contain no dynamic IDs.
8. Check that service/route labels have appropriate cardinality.

### Part B — Create dashboard and variables

9. Create the dashboard in the Application Services (lab) folder.
10. Set a clear title like `Checkout Service Health` and a stable UID if the dashboard is provisioned.
11. Create variable `environment` from label values.
12. Create variable `cluster` dependent on environment.
13. Create variable `namespace` dependent on cluster.
14. Create variable `service` dependent on namespace; configure Include All/multi-value as needed.
15. Verify variable regex matchers and Custom All value `.*` if queries use `=~`.
16. Test variable refresh behavior; change environment and verify dependent variable lists.

### Part C — Create RED/SLO overview row

17. Create Stat panel Service status with Healthy/Degraded/No traffic/No data states and documented logic.
18. Create Stat request rate with unit req/s.
19. Create Stat error ratio with a clear error definition.
20. Create Stat p95 latency with unit ms or s.
21. Create SLI/SLO or budget panel; if no SLO is defined by the owner, clearly write NOT_DEFINED instead of inventing a target.
22. Verify zero, null, no data, and no traffic are distinguished.

### Part D — Create trends and route analysis

23. Create Time series request rate over time.
24. Create Time series error ratio on the same time axis.
25. Create Time series p50/p95/p99 from histogram buckets.
26. Create Heatmap latency histogram if bucket data is compatible.
27. Create Table/Bar gauge top routes by error ratio and request volume.
28. Create p95 by route and verify route normalization.
29. Add dependency panel if downstream metrics exist.
30. Add USE panels relevant to the service: CPU/throttling, memory, queue, or connection pool.

### Part E — Drilldown and annotations

31. Add a Dashboard link to endpoint/API detail preserving environment/service/time range.
32. Add a Data link from a route row to the target dashboard preserving the encoded route.
33. Add a Logs panel/Explore link using Loki selector by service/environment.
34. Add a TraceQL query or Traces panel if Tempo has data.
35. Verify Trace ID/request ID correlation; do not use request ID in place of Trace ID.
36. Add sample release/incident annotation with a valid timestamp and link in the lab.
37. Click and test all links, verifying UID, tenant, time range, and permissions.

### Part F — Review, performance, and handover

38. Inspect queries with Query Inspector; record the slowest query.
39. Evaluate refresh interval and max data points.
40. Limit top N/series and avoid high-cardinality labels.
41. Test the dashboard across 15m, 1h, 24h, and 7d time ranges.
42. Verify folder permissions, datasource permissions, and owner.
43. If provisioned, verify source file, datasource UIDs, and dashboard UID; test in staging before publishing.
44. Complete the results sheet with PASS, FAIL, or NOT_VERIFIED.

### Results sheet

| Item | Record |
| --- | --- |
| Grafana version / folder | … |
| Dashboard title / UID | … |
| Service owner / environment | … |
| Datasource names / UIDs | … |
| Metric names / label schema | … |
| Error policy / SLI definition | … |
| SLO / window / budget | … |
| Variables and All value | … |
| RED panels | PASS / FAIL |
| SLO/error budget panel | PASS / FAIL / NOT_DEFINED |
| Route/dependency drilldown | PASS / FAIL |
| USE panels | PASS / FAIL |
| Logs/Traces links | PASS / FAIL / NOT_VERIFIED |
| Annotations | PASS / FAIL |
| No data/zero/null behavior | PASS / FAIL |
| Query performance | … |
| Folder/datasource permissions | PASS / FAIL |
| Provisioning/UID checks | PASS / FAIL / NOT_VERIFIED |
| Final result | PASS / FAIL / NOT_VERIFIED |

**Acceptance criteria:** the dashboard answers whether the service is healthy or degraded, displays RED with correct units/time windows, provides route/dependency drilldown, distinguishes No data from zero, preserves environment/time range when opening Explore, and avoids high-cardinality labels. Any SLO not confirmed by the owner must be marked NOT_DEFINED.

## 15. Self-check questions

**1. What is the first question a health dashboard for a service should answer?**  
Is the service operating normally from the user's perspective, what is changing, and where should we investigate next?

**2. Which signals make up RED?**  
Rate, Errors, and Duration: traffic rate, errors, and processing duration.

**3. Which signals make up USE?**  
Utilization, Saturation, and Errors: usage level, queueing/saturation level, and resource errors.

**4. How do RED and USE complement each other?**  
RED describes the output the service produces; USE helps check whether resources the service depends on are saturated or failing.

**5. Why should error ratio be viewed alongside request volume?**  
A high ratio on a single request has a different impact than a lower ratio occurring across hundreds of requests per second.

**6. What definitions must an error ratio have?**  
Event population, good/bad events, status/error policy, exclusions, and time window.

**7. How does an SLI differ from an SLO?**  
An SLI is a quality measurement; an SLO is the target to achieve for that SLI within a defined window.

**8. What is the error budget of a 99.9% availability SLO?**  
0.1% bad events within the defined event population and window.

**9. What does a burn rate of 5 mean?**  
The error budget is being consumed 5 times faster than the allowable average rate per the SLO.

**10. How does p95 latency differ from a threshold-based latency SLI?**  
p95 is a percentile of the distribution; a latency SLI is the proportion of requests completing below a specific threshold.

**11. Why shouldn't you average per-instance p95 values to calculate service-wide p95?**  
Quantiles cannot be aggregated by averaging; histogram buckets must be aggregated before computing the quantile.

**12. When should you use Stat vs. Time series?**  
Stat for a single summary value; Time series for trends and when changes occurred.

**13. Why shouldn't No data be automatically converted to zero?**  
No data may be due to no traffic, scrape failure, wrong selector, or a telemetry gap; zero only means the query returned data with value 0.

**14. Which matcher does a multi-value variable need in PromQL?**  
Usually the regex matcher `=~`; Include All value `.*` works with the regex matcher.

**15. Why must routes be normalized into templates?**  
To avoid each path containing an ID creating a separate label/series, causing high cardinality and unreadable legends.

**16. Do dashboard thresholds automatically send alerts?**  
No. Thresholds usually only format visualizations; notifications require separate alert rules and contact/notification policies.

**17. How do dashboard links, panel links, and data links differ?**  
Dashboard links navigate between dashboards; panel links attach to a panel; data links pass specific values from the selected series/row.

**18. Why do datasource UIDs need to be stable?**  
Dashboard JSON and links reference datasources by UID; changing a UID can break panels/correlations.

**19. Why inspect with Query Inspector?**  
To view the query after variable/macro interpolation, time range, step, response size, and which query is causing slowness.

**20. Can an overview dashboard prove root cause on its own?**  
No. It helps identify symptoms and investigation direction; root cause must be verified with traces, logs, detailed metrics, and release context.

## 16. References and version limits

Official documentation to cross-check design and configuration:

1. [Grafana — Dashboards](https://grafana.com/docs/grafana/latest/dashboards/): creating, managing, sharing, and organizing dashboards.
2. [Grafana — Variables](https://grafana.com/docs/grafana/latest/dashboards/variables/): template variables, query variables, multi-value, All, and refresh.
3. [Grafana — Panels and visualizations](https://grafana.com/docs/grafana/latest/panels-visualizations/): panel editor, Stat, Time series, Heatmap, Table, Bar gauge, and visualization options.
4. [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/): Reduce, Join, Merge, Organize fields, and transformations.
5. [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/): dashboard, panel, and data links.
6. [Grafana — Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/): managing dashboards via provisioning files.
7. [Grafana — Dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/): folder/dashboard permissions and role access.
8. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, histogram_quantile, increase, and PromQL functions.
9. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing and storing frequently used query expressions.
10. [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): SLIs, SLOs, and defining reliability targets.
11. [Grafana Tempo — Trace to logs](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/): correlation between traces and logs.

Documentation paths may vary by Grafana/Prometheus version. Menu names, variable query editors, visualization options, and provisioning schemas may differ across versions. Before deployment, confirm your environment's **Grafana version, datasource plugins, metric/label schema, UIDs, permissions, and SLO contracts**.

## Remember

**A service health dashboard must help on-call engineers recognize symptoms and reach evidence.** Start with RED to view rate, errors, and duration; supplement with USE to inspect resources; display SLIs/SLOs with clear windows and event populations. Organize the page from overall status to routes, dependencies, and instances; use Stat for summary values, Time series/Heatmap for trends and distributions, and Table for drilldown. Variables must maintain the right environment/service; links must preserve time range, tenant, and datasource UID. Panel thresholds do not replace alert rules. Use provisioning and folder/datasource permissions to operate dashboards reliably; verify No data, cardinality, and query cost before going to production. **The dashboard is a triage map; detailed traces, logs, and metrics provide the evidence to conclude root cause.**
