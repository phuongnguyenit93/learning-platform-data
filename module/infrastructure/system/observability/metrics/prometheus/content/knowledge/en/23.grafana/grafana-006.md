# Dashboards for Traffic, Errors, Latency, and Resource Usage with Grafana and Prometheus

## 1. Problem: A Pretty Dashboard That Fails During Incident Triage

A payment service runs six replicas across two Kubernetes clusters. During a traffic surge, users report slow checkouts and some transactions return HTTP 503. The existing dashboard has three tiles: "CPU 45%", "Memory 78%", and "Requests 120000". None of them clarifies which machines are measured, over what time window, or whether the request number is a cumulative total since startup or requests over the last 5 minutes.

The operations team needs fast answers to:

1. **Traffic:** how many requests/second, and did traffic change after a rollout?
2. **Errors:** how many HTTP 5xx responses, and what is the error ratio over total requests?
3. **Latency:** what are p50, p95, and p99, and which routes are slow?
4. **Resource usage:** how busy are CPU, RAM, disk, and network? Is there throttling, queueing, or resource pressure?
5. **Blast radius:** production or staging, which cluster, which service, which instance?
6. **Is the data trustworthy?** Is Prometheus scraping completely, and does the dashboard use valid labels and units?

A Grafana dashboard is valuable when it answers these operational questions **within the same time range, matching label scope, and with clear drill-down paths**—not merely a collection of charts.

This lesson belongs to the **Grafana** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module: operating Prometheus from scraping, service discovery, relabeling, time-series data models, label design, PromQL, recording/alerting rules, and TSDB to Grafana integration and cardinality/performance optimization. The direct topic is **"Dashboards for Traffic, Errors, Latency, and Resource Usage"**. Examples state assumed exporters and labels explicitly; cross-check against your real metrics when applying.

### Learning Objectives

After this lesson, you will be able to:

- Design a dashboard combining **RED** (Rate–Errors–Duration) and **USE** (Utilization–Saturation–Errors).
- Configure a Grafana Prometheus data source and verify access permissions, URL, and scrape interval.
- Build `cluster`, `namespace`, `service`, `route`, and `instance` variables supporting single/multi/All selection and accurate PromQL filtering.
- Distinguish `$__interval`, `$__rate_interval`, `$__range`, and fixed windows in recording/alerting rules.
- Write PromQL for requests/s, error rate/s, error ratio, request volume, p50/p95/p99, and latency heatmaps.
- Write PromQL for CPU, memory, disk, filesystem, network, and container CPU throttling.
- Choose Time series, Stat, Gauge, Table, and Heatmap panels with appropriate units, legends, and thresholds.
- Distinguish **no traffic**, **no data**, **zero errors**, and **scrape failed**.
- Compute and interpret SLO thresholds and burn rates without treating percentiles as exact measurements.
- Design multi-tier dashboards, recording rules, and query optimizations that avoid overloading Prometheus.
- Verify dashboards using Grafana Query inspector, the Prometheus expression browser, and controlled test events.

## 2. Data Flow: From Request to Panel

```mermaid
flowchart LR
    REQ["HTTP request"] --> APP["Service instrumentation<br/>counters, histograms, gauges"]
    HOST["Node Exporter / cAdvisor"] --> PROM["Prometheus scrape + TSDB"]
    APP --> PROM
    PROM --> RUL["Recording rules<br/>when needed"]
    PROM --> DS["Grafana Prometheus data source"]
    RUL --> DS
    DS --> RED["RED panels<br/>RPS, errors, latency"]
    DS --> USE["USE panels<br/>CPU, RAM, I/O, network"]
    RED --> DEC["Triage + drill-down"]
    USE --> DEC
```

Grafana **is not where raw HTTP or Node Exporter metrics are generated**. It sends PromQL through a data source to Prometheus or a Prometheus Query API–compatible system.

An empty panel can happen because:

- The application has not instrumented the metric.
- Prometheus is not scraping the right target.
- Target relabeling dropped the target or metric relabeling dropped the series.
- The metric uses different names/labels than the query.
- The Grafana data source points to the wrong Prometheus/cluster.
- Dashboard variables filtered out all series.
- The query window is too short or lacks samples for `rate`.
- A recording rule has not run yet or its inputs are empty.
- There genuinely was zero traffic in the time range.

A trustworthy dashboard lets responders tell these cases apart.

### 2.1. Two Complementary Frameworks

| Framework | Subject | Questions |
| --- | --- | --- |
| RED | A service/endpoint | How many requests are users sending, how many fail, how long do they take? |
| USE | A resource | How busy is it, is work queueing/saturating, what errors occurred? |
| Scrape health | Metric sources | Does Prometheus still see all expected targets? |
| Change context | Releases, deploys, autoscaling, maintenance | Which change coincides with the incident? |

RED generally belongs **at the top** to show user impact immediately. USE locates bottlenecks at infrastructure and application resource layers, usually placed lower down or in drill-down dashboards.

## 3. Declare the Metric and Label Contract Before Designing

Queries in this lesson use an **assumed instrumentation contract**:

```text
http_requests_total{
  cluster="prod-east",
  namespace="commerce",
  service="checkout",
  route="/api/orders/{id}",
  method="POST",
  status="200",
  instance="10.0.0.12:8080"
}

http_request_duration_seconds_bucket{...,le="0.3"}
http_request_duration_seconds_sum{...}
http_request_duration_seconds_count{...}
```

Here:

- `http_requests_total` is a **counter** incremented for processed HTTP requests.
- `http_request_duration_seconds` is a **classic histogram** with cumulative buckets in seconds.
- `cluster, namespace, service` define the service scope.
- `route` is a **route template**, not a raw URL containing arbitrary IDs.
- `status` holds HTTP status codes as strings like `"200"`, `"503"`.
- `instance` identifies a target/replica within the scope.

**Never assume this exact naming exists in every app.** Micrometer/Spring Boot may emit `http_server_requests_seconds_count`, `http_server_requests_seconds_bucket`, and `uri` instead of `route`. Ingresses, service meshes, OpenTelemetry Collector, and other exporters each have their own conventions.

### 3.1. Data Source Checklist Table

| Panel Type | Required Metric | Type | Typical Source |
| --- | --- | --- | --- |
| Request rate | `http_requests_total` | Counter | App / ingress / proxy |
| Error rate | Counter on the same scope as request rate with `status`/`code` | Counter | App / ingress |
| Duration p95 | `http_request_duration_seconds_bucket` | Classic histogram | Client library / app |
| Host CPU | `node_cpu_seconds_total` | Counter | Node Exporter |
| Host memory | `node_memory_MemAvailable_bytes`, `node_memory_MemTotal_bytes` | Gauge | Node Exporter |
| Disk I/O | `node_disk_*_total` | Counter | Node Exporter |
| Filesystem | `node_filesystem_*_bytes` | Gauge | Node Exporter |
| NIC | `node_network_*_total` | Counter | Node Exporter |
| Container CPU | `container_cpu_usage_seconds_total` | Counter | cAdvisor/kubelet |
| CPU throttling | `container_cpu_cfs_*_total` | Counter | cAdvisor/kubelet |
| Pod limits | `kube_pod_container_resource_limits` | Gauge | kube-state-metrics |
| HTTP scrape health | `up` | Gauge | Prometheus |

Metric availability depends on exporter version, collector flags, kernel/OS, metric relabeling, and configuration. If a metric does not exist, **do not alter the dashboard to draw 0**.

### 3.2. Consistent Scope Is Mandatory

If RPS comes from ingress across two clusters while 5xx comes from only one cluster, the error ratio is wrong. If CPU covers all nodes in a cluster while p95 covers only `checkout`, correlations mislead.

For service-level dashboards, choose a scope chain:

```text
environment → cluster → namespace → service → route → instance/pod
```

Not every metric has every label. Never assume `node_cpu_seconds_total` carries `service`: host CPU normally has only `job/instance/cpu/mode`. Drilling down to the host serving a Pod requires a reliable inventory mapping (Kubernetes metadata or similar).

## 4. Recommended Dashboard Layout

A logical sketch:

```text
┌─────────────────────────────────────────────────────────┐
│ Cluster [prod-east] Namespace [commerce] Service [checkout] │
│ Time range [Last 1h]  Refresh [30s]                    │
├─────────────────────────────────────────────────────────┤
│ RPS          Error ratio (%)     P95 (ms)       Up targets │
├─────────────────────────────────────────────────────────┤
│ Requests/s over time          │  5xx/s by status         │
│ Error ratio over time         │  Latency p50/p95/p99     │
├─────────────────────────────────────────────────────────┤
│ Latency heatmap               │  Top routes by error/RPS │
├─────────────────────────────────────────────────────────┤
│ CPU host/container            │  CPU throttling / load   │
│ RAM available/working set     │  Memory pressure / OOM   │
│ Disk I/O throughput/latency   │  Network errors/drops    │
├─────────────────────────────────────────────────────────┤
│ Change annotations / deployment events / drill-down links │
└─────────────────────────────────────────────────────────┘
```

This is a conceptual layout, not an official JSON dashboard. Panel sizes, options, and UI vary across Grafana versions.

### 4.1. Reading Order for On-Call

1. **Top row:** RPS, error ratio, p95, and scrape coverage—at-a-glance status in seconds.
2. **RED row:** time-series charts showing when the incident started; breakdown by route/status.
3. **USE row:** corresponding CPU, memory, disk, network, queues, and throttling.
4. **Drill-down:** links to logs, traces, node/Pod dashboards, and runbooks.
5. **Reliability metadata:** panels explicitly state units, scope, and calculation method.

Never bury HTTP error ratio at the bottom below 40 technical panels when the dashboard's goal is user impact.

## 5. Connecting Grafana to the Prometheus Data Source

Prometheus is a built-in Grafana data source; you do not need to install an external plugin for standard PromQL.

Typical setup flow:

1. Open Connections/Data sources and select Prometheus.
2. Name the datasource to identify the environment, e.g., `prometheus-prod-east`.
3. Enter the Prometheus URL **reachable from the Grafana server**.
4. Configure authentication/TLS/proxy if required by your environment.
5. Set the data source's Scrape interval to match your Prometheus/job configuration.
6. Run Save & test, then open Explore and query `up`.
7. With multiple clusters, verify the datasource/tenant and labels distinguishing them.

### 5.1. `localhost` Is a Major Source of Errors

If Grafana runs in container A and Prometheus in container B:

```text
Grafana data source URL = http://localhost:9090
```

points to **the Grafana container itself**, not Prometheus. Use a DNS/service name or endpoint reachable from the Grafana server:

```text
http://prometheus:9090
```

Use that name only if container networking resolves it and permits access.

### 5.2. Example Data Source Provisioning (Lab)

This is a **YAML file for Grafana provisioning**, not a Prometheus config, and does not belong to any other lesson file.

```yaml
apiVersion: 1

datasources:
  - name: prometheus-lab
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    jsonData:
      timeInterval: 15s
      httpMethod: POST
```

`timeInterval: 15s` illustrates a typical scrape cadence. In real deployments, match your actual scrape cadence and verify in the datasource UI. Docker DNS `prometheus` works only when containers share an appropriate network.

Never commit tokens/passwords directly in Git. When authentication is required, use Grafana provisioning secrets, a secret store, TLS, and RBAC per policy. Never expose internal Prometheus HTTP APIs publicly "just so Grafana connects easily".

### 5.3. Three-Layer Verification of Success

| Layer | Check | Meaning |
| --- | --- | --- |
| Network/auth | Save & test datasource, TLS/auth | Grafana can call the endpoint |
| Prometheus TSDB | Explore → `up` | Target data exists in Prometheus |
| Application RED | Explore → `http_requests_total` and `_bucket` | App actually instruments the expected metrics |

**Data source Save & test PASSING does not prove application metrics exist**; it primarily verifies API connectivity.

## 6. Creating Variables: `cluster`, `namespace`, `service`, `route`, and `instance`

Variables let users switch dashboard scope without editing PromQL. Choose a sensible **dependency order**:

```text
$cluster → $namespace → $service → $route
                               → $instance
```

Illustrative setup in the Grafana Query variable editor:

| Variable | Query Type | Query / Source | Multi-value? |
| --- | --- | --- | --- |
| `cluster` | Label values | Label `cluster`, metric `http_requests_total` | Yes if comparing clusters |
| `namespace` | Label values | Label `namespace`, metric `http_requests_total{cluster=~"$cluster"}` | Yes |
| `service` | Label values | Label `service`, metric `http_requests_total{cluster=~"$cluster",namespace=~"$namespace"}` | Yes |
| `route` | Label values | Label `route`, metric `http_requests_total{service=~"$service"}` | Yes, though potentially heavy |
| `instance` | Label values | Label `instance`, metric `up` or app metric with matching selector | Yes |

In modern Grafana UIs, **Query type: Label values** provides separate Label and Metric fields. Something like "Label=service, Metric=http_requests_total{cluster=~"$cluster"}" is a UI config choice, **not** a PromQL expression to type into Prometheus Console.

Legacy **Classic query** used syntax like:

```text
label_values(http_requests_total{cluster=~"$cluster"}, service)
```

Grafana's `label_values()` Classic query **is not a PromQL function**; pasting it into the Prometheus expression browser fails. Classic query type exists for backward compatibility and may be deprecated.

### 6.1. Multi-Value and Include All Require Regex Matchers

When a variable allows multi-value or All, Grafana typically interpolates selections into a regex such as:

```text
checkout|payments|billing
```

Therefore panels must use:

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
```

Do not write:

```promql
http_requests_total{service="$service"}
```

when selecting multiple services, because `=` performs exact string matching rather than matching a regex alternation.

### 6.2. Selecting All Is Not Always Harmless

When `All` selects 300 routes, a panel broken down by route returns hundreds of series, spiking CPU/RAM on both dashboard and query engine and becoming unreadable.

- Allow `All` only on `cluster/service` on overview dashboards.
- On detail dashboards, prefer a single `route` or top-N grouping.
- Never enable `Include All` on raw URL or user ID labels if cardinality is already broken.
- If setting `Custom all value=.*`, note this regex also matches empty label values (when present); never assume every service/namespace makes sense across every metric.

### 6.3. Be Careful When Variables Become Regex Strings

Grafana applies data-source-specific escaping/formatting. With multi-value variables, `$service` inside `=~"..."` works cleanly.

If you use raw formatting to inject arbitrary expressions, escaping protections are bypassed; never let viewers inject complex arbitrary PromQL/regex expressions across every panel unchecked.

### 6.4. Chained Variables Need Refresh Configuration

When `cluster` changes from `prod-east` to `prod-west`, dependent `namespace` or `service` variables must refresh in Grafana. If a variable query depends on time range, set refresh on time range change. Each refresh triggers Prometheus label API calls—avoid chaining ten heavy variables on dashboards viewed by hundreds of users.

## 7. Time Windows: `$__interval`, `$__rate_interval`, and `$__range`

This is the most common reason a query that works in Prometheus returns empty in Grafana.

| Macro | Meaning | Common Usage |
| --- | --- | --- |
| `$__interval` | Calculated step interval from time range and panel width | Grouping/binning; not ideal by default for counter rates |
| `$__rate_interval` | Guaranteed-sized window based on step and scrape interval | `rate(counter[$__rate_interval])` |
| `$__range` | Full length of the viewed time range | `increase(counter[$__range])` for window totals |
| `$__range_s` | Time range length in seconds | Calculations needing duration |
| `$__interval_ms` | Corresponding step in milliseconds | Certain transforms / client-side logic |

### 7.1. Why Not Use `rate(...[$__interval])`?

Suppose Prometheus scrapes every 30 seconds, and a wide panel on a short time range makes Grafana compute `$__interval=10s`.

```promql
rate(http_requests_total[$__interval])
```

With a 10-second window, there may not be **two scrape samples** to compute rate. Panels turn blank or show gaps.

Grafana provides:

```promql
rate(http_requests_total[$__rate_interval])
```

According to current Grafana documentation, the formula is:

```text
$__rate_interval =
  max($__interval + scrape_interval, 4 * scrape_interval)
```

where `scrape_interval` uses the **query's Min step** if set, or the **data source's Scrape interval**. A general panel Min interval does not substitute for scrape interval in this calculation.

### 7.2. Worked Calculation

If actual scrape = 15s and `$__interval=20s`:

```text
max(20 + 15, 4 × 15) = max(35s, 60s) = 60s
```

Grafana expands `[$__rate_interval]` to `[1m]`. If the panel is wider/longer and `$__interval=2m`:

```text
max(2m + 15s, 60s) = 2m15s
```

This is the **computed rate window**, not a new scrape interval.

### 7.3. Misconfigured Data Source Scrape Interval

If Prometheus actually scrapes every 60s while the Grafana datasource stays at 15s, `$__rate_interval` can shrink to ~60s instead of ≥4 minutes and miss samples. This is a very common error when copying dashboards between clusters.

Inspect and align:

1. Actual `scrape_interval` of the job in Prometheus.
2. Scrape interval in the Grafana Prometheus data source.
3. Panel query Min step if a job uses a different cadence.
4. Query inspector to verify what `$__rate_interval` expanded to.

### 7.4. Grafana Macros Do Not Work in Prometheus Rule Files

Valid in Grafana:

```promql
sum by(service) (
  rate(http_requests_total[$__rate_interval])
)
```

Valid in Prometheus `recording_rules.yml`:

```yaml
- record: service:http_requests:rate5m
  expr: sum by(service) (rate(http_requests_total[5m]))
```

**Never** put `$__rate_interval` into Prometheus recording or alerting rules: Grafana expands macros at query render time; they are not valid PromQL syntax.

### 7.5. A Wide-Enough Window Is Not Always Good for Catching Incidents

`$__rate_interval` keeps enough samples in `rate` across zoom levels, yet over a 7-day range it widens substantially, smoothing the chart and hiding brief spikes.

If a dashboard tracks a fixed 5-minute SLO, use `rate(...[5m])` with clear units/windows once scrape cadence permits. Separate **exploratory dashboards** from **business-defined SLO windows**.

## 8. RED — Traffic: Requests/Second

Counter `http_requests_total` accumulates since process start. Never put a raw counter into a Stat panel and call it "requests in 5 minutes".

### 8.1. Service-Wide RPS by Cluster

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    namespace=~"$namespace",
    service=~"$service"
  }[$__rate_interval])
)
```

- `rate` converts the counter into average per-second growth, in **requests/second**.
- `sum by(cluster,service)` sums across instances/routes/methods/statuses while preserving scope.
- Time series panel should use legend `{{cluster}} / {{service}}`.
- When viewing a single service, use Stat for "Current RPS" and Time series for history.

**Never sum** raw counters first and then take `rate` across Pods: per-instance counter resets get masked. Always compute `rate` per counter series before aggregating.

### 8.2. Requests Over the Entire Selected Time Range

```promql
sum by(cluster, service) (
  increase(http_requests_total{
    cluster=~"$cluster",
    namespace=~"$namespace",
    service=~"$service"
  }[$__range])
)
```

Use an **Instant query** for a Stat or Table: estimates request count over the selected span, not the cumulative raw counter.

`increase` can extrapolate to range boundaries, so results may be fractional despite integer events. Never use it as an exact financial audit count.

### 8.3. Converting to Requests/Minute

```promql
60 *
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
```

Units are **requests/minute**, not requests/second. Title the panel "RPM" or "Requests/min". If a dashboard shows both RPS and RPM, label both clearly so numbers aren't miscompared.

## 9. RED — Traffic by Route, Method, Status

When overall RPS climbs, you need to see **which route carries the load**.

### 9.1. Top 10 Routes by RPS

```promql
topk(
  10,
  sum by(cluster, service, route) (
    rate(http_requests_total{
      cluster=~"$cluster",
      service=~"$service"
    }[$__rate_interval])
  )
)
```

Well suited for Table or Bar gauge. Avoid using `topk` in Time series without realizing the top 10 can shift at every step, causing lines to enter and exit the legend over time.

A cleaner approach: use an **Instant** query at current time for ranking, then let users click a route to open a Time series in another panel.

### 9.2. Comparing Traffic by HTTP Method

```promql
sum by(method) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
```

Use stacked Time series to inspect traffic composition, or Table for current numbers. Only stack series that share **the same unit and non-overlapping groups**; if one request is counted at two instrumentation layers, the stacked total exceeds actual traffic.

### 9.3. Never Use Raw URLs as the `route` Label

Bad instrumentation:

```text
route="/api/users/12345"
route="/api/users/12346"
route="/api/users/12347"
```

Properly generalized:

```text
route="/api/users/{id}"
```

Raw URLs or `request_id` explode cardinality with user traffic, slow queries, and bog down route dropdowns. To trace a specific request, use logs/traces with correlation IDs rather than high-cardinality Prometheus labels.

## 10. RED — Errors: Errors/Second

HTTP 5xx is a common proxy for server errors. It does not capture every business failure: a failed transaction may return HTTP 200 with an error payload, while HTTP 4xx may be valid client errors.

### 10.1. 5xx/s by Service

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service",
    status=~"5.."
  }[$__rate_interval])
)
```

Time series panel, unit **requests/s**. When 5xx/s jumps from 0.1 to 12 at 100 total RPS, user impact is significant.

### 10.2. Breakdown by HTTP Status

```promql
sum by(cluster, service, status) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service",
    status=~"5.."
  }[$__rate_interval])
)
```

Use a Table or stacked Time series to distinguish 500/502/503/504, keeping in mind whether the metric comes from **app, ingress, or proxy**. An HTTP 502 at ingress will not appear in an app metric `status="502"`.

### 10.3. Why Not Use Only Absolute Error Counts?

12 errors/s at 100 RPS is **12%**; 12 errors/s at 20,000 RPS is **0.06%**. Both absolute counts and ratios matter.

Place two panels side by side:

- "5xx/s": volume of failing requests users experience.
- "5xx ratio (%)": error share of total requests over the same scope/window.

## 11. RED — Error Ratio: Matching Denominator and Scope

Basic 5xx ratio:

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service",
    status=~"5.."
  }[$__rate_interval])
)
/
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
```

This returns a fraction such as `0.025`, meaning **2.5%**, not `0.025%`.

### 11.1. Grafana Has Two Percentage Formats

- If the query returns **0 to 1**, select **Percent (0.0–1.0)** or equivalent ratio unit.
- If the query already **multiplies by 100** to return **0 to 100**, select **Percent (0–100)**.

Never both multiply by 100 in PromQL and pick Percent (0–1), which displays numbers 100× too large.

### 11.2. Numerator Missing When No 5xx Status Has Occurred

If an exporter only creates counters for statuses that have occurred, a service serving only HTTP 200s may **have no 5xx series**. The division above can return **no series** instead of 0%.

A **conditional** zero-fill pattern:

```promql
(
  sum by(cluster, service) (
    rate(http_requests_total{
      cluster=~"$cluster",
      service=~"$service",
      status=~"5.."
    }[$__rate_interval])
  )
  or on(cluster, service)
  (
    0 *
    sum by(cluster, service) (
      rate(http_requests_total{
        cluster=~"$cluster",
        service=~"$service"
      }[$__rate_interval])
    )
  )
)
/
on(cluster, service)
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
```

This emits a zero error series **only where total rate has a series**. It never marks a service that lost all metrics as healthy.

### 11.3. Zero Traffic Is Different from Zero Errors

When the denominator is 0, error ratio is **undefined**. Queries may return `NaN` or nothing depending on inputs. Never replace the denominator with 1 just to keep dashboards pretty.

If a service must always receive traffic, add a `NoTraffic` alert or coverage check. Dashboards should distinguish:

| Condition | RPS | 5xx/s | 5xx Ratio |
| --- | ---: | ---: | --- |
| Heavy traffic, no 5xx | >0 | 0 or missing numerator | 0% if properly zero-filled |
| Zero requests, target still scraping | 0 | 0 or missing | Undefined |
| Target scrape failing | Stale/missing metrics | Likely missing | Undefined |
| Service gone from discovery | No current series | No series | No series |

### 11.4. Avoid Spurious Ratios from Mismatched Labels

If the numerator retains only `service` while the denominator retains `cluster,service`, vector division may fail to match or apply the wrong scope under careless matching modifiers.

Keep **identical grouping labels**, identical time ranges/windows, and identical request definitions on both sides.

## 12. RED — Latency via Classic Histograms

A classic histogram `http_request_duration_seconds` exposes:

- `http_request_duration_seconds_bucket{le="..."}` — cumulative bucket counters.
- `http_request_duration_seconds_sum` — total duration sum.
- `http_request_duration_seconds_count` — total observation count.

### 12.1. Service-Wide p95 Latency

```promql
histogram_quantile(
  0.95,
  sum by(cluster, service, le) (
    rate(http_request_duration_seconds_bucket{
      cluster=~"$cluster",
      service=~"$service"
    }[$__rate_interval])
  )
)
```

Key pattern:

1. `rate` on **each bucket counter**.
2. `sum by(cluster,service,le)` sums across instances while preserving `le` boundaries.
3. `histogram_quantile(0.95,...)` estimates p95 from the combined histogram.

**Never drop `le`** before `histogram_quantile` on classic histograms. **Never average per-instance p95s** to produce a service-wide p95.

### 12.2. Unit Is Seconds

The metric suffix is `_seconds`. A query returning `0.28` means **280 milliseconds**, not 0.28 milliseconds.

Either:

- Keep query output in **seconds** and set Grafana unit to **seconds (s)** so Grafana displays ms automatically when small.
- Or multiply by `1000` and select **milliseconds (ms)**—never both.

### 12.3. p50 and p99

Change the quantile parameter:

```promql
histogram_quantile(
  0.50,
  sum by(cluster, service, le) (
    rate(http_request_duration_seconds_bucket{
      cluster=~"$cluster",
      service=~"$service"
    }[$__rate_interval])
  )
)
```

```promql
histogram_quantile(
  0.99,
  sum by(cluster, service, le) (
    rate(http_request_duration_seconds_bucket{
      cluster=~"$cluster",
      service=~"$service"
    }[$__rate_interval])
  )
)
```

For a "Latency percentiles" panel, add three queries (p50/p95/p99) with clear custom legends. If selecting multiple services, include both service name and percentile in the legend to avoid colliding labels.

### 12.4. p95 Is an Estimate, Not an Exact Measurement

Classic histograms estimate quantiles by interpolating between bucket boundaries. If buckets are sparse around 200–500ms, p95 can lose accuracy. Histograms must include `le="+Inf"` and at least two valid buckets to define a quantile.

If replicas expose **different bucket schemas**, `sum by(le)` merges distributions wrongly even though it returns numbers. When dashboards back SLOs, keep bucket configurations consistent across replicas and rollouts.

### 12.5. Do Not Average Summary Quantiles for p95

`http_request_duration_seconds{quantile="0.95"}` from a Summary is computed client-side. Taking `avg` of Pod quantiles does not produce overall p95; use classic or native histograms for service-level aggregation.

## 13. Mean Latency and Total Processing Time

From a classic histogram, mean duration is:

```promql
sum by(cluster, service) (
  rate(http_request_duration_seconds_sum{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
/
sum by(cluster, service) (
  rate(http_request_duration_seconds_count{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
```

This is the **arithmetic mean duration across observations**, not p95. In systems with long-tail latency, mean can stay low while p99 climbs steeply.

When the denominator is 0, mean is undefined. Never mask that as 0ms.

### 13.1. Choosing Panels for Latency

| Panel | What to Show | Purpose |
| --- | --- | --- |
| Stat | Current p95 by service | Quick check against target |
| Time series | p50, p95, p99 | Separate median from tail and pinpoint onset |
| Heatmap | Duration distribution over time | Spot shifts, bimodal distributions, and tails |
| Table | Top routes by p95 | Select route for drill-down |
| Time series | Mean latency | Compare with p95 for overall trend |

Keep units and query windows aligned across adjacent panels.

## 14. Native Histograms: Querying Differs from Classic

Prometheus supports the native histogram sample type. With **true native histograms** supported end-to-end across ingest and query, p95 needs no `le`:

```promql
histogram_quantile(
  0.95,
  sum by(cluster, service) (
    rate(http_request_duration_seconds{
      cluster=~"$cluster",
      service=~"$service"
    }[$__rate_interval])
  )
)
```

Never run this formula on a `http_request_duration_seconds` gauge/Summary or when only classic `_bucket` series exist; verify **sample type** and actual metric first.

| Model | Service-Wide p95 Syntax |
| --- | --- |
| Classic | `histogram_quantile(0.95, sum by(cluster,service,le)(rate(name_bucket[5m])))` |
| Native | `histogram_quantile(0.95, sum by(cluster,service)(rate(name[5m])))` |
| Summary with per-instance quantiles | Never average quantiles to create overall p95 |

In Grafana, panels still plot p95 as float values returned by `histogram_quantile`. The difference lies in the **source and histogram aggregation**, not panel styling.

## 15. Heatmaps: Seeing the Whole Distribution, Not Just Three p95 Lines

Three lines (p50/p95/p99) cannot reveal whether latency is **bimodal**. A Heatmap over time displays observation density across latency bands.

With a **classic histogram** filtered to a single service:

```promql
sum by(le) (
  rate(http_request_duration_seconds_bucket{
    cluster=~"$cluster",
    service=~"$service"
  }[$__rate_interval])
)
```

In the Grafana Prometheus query editor, choose **Format: Heatmap** for classic cumulative buckets and select the **Heatmap** panel. Grafana converts cumulative buckets into non-cumulative bins sorted by bucket boundary in this mode.

### 15.1. Why Not Plot Cumulative Buckets as Independent Histogram Bins?

If buckets are:

```text
le=0.1    50
le=0.3    90
le=0.6    98
le=+Inf  100
```

then observations inside each **disjoint interval** are:

```text
(-Inf,0.1] = 50
(0.1,0.3]  = 90 - 50 = 40
(0.3,0.6]  = 98 - 90 = 8
(0.6,+Inf) = 100 - 98 = 2
```

Plotting 50/90/98/100 directly as independent bins double-counts fast observations across multiple buckets and distorts the distribution.

### 15.2. Be Careful When Selecting Multiple Services

`sum by(le)` merges all selected services into **one shared distribution**. That makes sense for group-wide p95, but to **compare services**, view one service per heatmap via variable selection or repeated panels.

Never mix histograms with different units (seconds vs. milliseconds) or incompatible bucket schemas into one distribution.

### 15.3. Heatmap Settings to Document Clearly

- X-axis: time.
- Y-axis: duration in seconds/ms, optionally logarithmic for heavy tails.
- Color: density/rate of observations per bin, clarifying bucket/s units.
- Verify bucket ordering and `+Inf`.
- Pick span and resolution to avoid returning hundreds of thousands of points.
- Cross-check against p95 Time series: does a rising tail correspond to denser high-latency bands?

## 16. RED — Comparing by Route and Filtering Noise

### 16.1. p95 by Route

```promql
histogram_quantile(
  0.95,
  sum by(cluster, service, route, le) (
    rate(http_request_duration_seconds_bucket{
      cluster=~"$cluster",
      service=~"$service",
      route=~"$route"
    }[$__rate_interval])
  )
)
```

Retain `route` for route comparison tables. If `route` contains request IDs, the query becomes massive and per-raw-URL p95 loses aggregation value.

### 16.2. Health Endpoints Can Artificially Improve Numbers

Frequent `/health` probes inflate total RPS, lower median latency, and shrink error ratios while checkout endpoints fail.

A **user-facing traffic** dashboard should decide explicitly whether to exclude health/internal probes:

```promql
sum by(cluster, service) (
  rate(http_requests_total{
    cluster=~"$cluster",
    service=~"$service",
    route!~"/health|/ready|/metrics"
  }[$__rate_interval])
)
```

This regex is illustrative. Verify real routes/labels and apply identical exclusions to numerator, denominator, histograms, and companion panels. Never exclude `/health` from RPS while leaving it inside the error ratio denominator.

### 16.3. Should HTTP 4xx Be Excluded from Errors?

Depends on your SLO definition. HTTP 404 from invalid client URLs may not be a server error; HTTP 429 from rate limiting may signal degraded user experience depending on context. Document clearly which status/semantic labels count as **bad events**.

## 17. USE — Host CPU from Node Exporter

On Linux, Node Exporter emits `node_cpu_seconds_total{cpu="0",mode="idle"}`. This is a CPU-seconds counter, not a percentage gauge.

Host CPU busy %:

```promql
100 * (
  1 -
  avg by(cluster, instance) (
    rate(node_cpu_seconds_total{
      job="node",
      mode="idle",
      cluster=~"$cluster"
    }[$__rate_interval])
  )
)
```

A value of 75 means ~75% **non-idle CPU time** averaged across the host's logical CPUs. Notes:

- Adjust job/label filters if Node Exporter uses another job name.
- `cluster` must exist on node metrics; otherwise the query returns empty. Configure target relabeling/collection properly.
- Low host busy % does not guarantee containers have CPU headroom.
- Inspect `iowait` separately when suspecting storage bottlenecks.

### 17.1. Breakdown by CPU Mode

```promql
100 *
avg by(cluster, instance, mode) (
  rate(node_cpu_seconds_total{
    job="node",
    cluster=~"$cluster"
  }[$__rate_interval])
)
```

Use stacked Time series by `mode` for **a single host**. Check whether modes sum cleanly to 100% across your kernel/exporter version.

### 17.2. CPU Saturation Requires Other Signals

`node_load1` is the 1-minute load average, including runnable threads plus tasks in uninterruptible I/O wait; never assume it is purely CPU run queue.

To normalize by logical CPUs:

```promql
node_load1{job="node",cluster=~"$cluster"}
/
on(cluster, instance)
count by(cluster, instance) (
  node_cpu_seconds_total{
    job="node",
    mode="idle",
    cluster=~"$cluster"
  }
)
```

Use `on(cluster,instance)` to match keys since `count` drops other labels. If node metrics **lack `cluster`**, adjust both sides to `instance` or fix ingestion labels instead of forcing an empty matcher.

`load/cores > 1` warrants investigation, **not automatic proof** of CPU saturation: I/O wait also drives Linux load.

## 18. USE — Container CPU: Usage, Quota, and Throttling

A host at 40% busy can still have Pods heavily throttled by CPU limits.

### 18.1. CPU Cores Used per Container

```promql
sum by(namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    namespace=~"$namespace",
    container!="",
    container!="POD",
    pod!=""
  }[$__rate_interval])
)
```

`0.42` means roughly **0.42 CPU cores used on average**, not 42% of cluster CPU.

### 18.2. Percentage of Throttled CFS Periods

```promql
100 *
sum by(namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace=~"$namespace",
    container!="",
    pod!=""
  }[$__rate_interval])
)
/
sum by(namespace, pod, container) (
  rate(container_cpu_cfs_periods_total{
    namespace=~"$namespace",
    container!="",
    pod!=""
  }[$__rate_interval])
)
```

This measures **% of scheduling periods experiencing throttling**, not % of CPU time lost or % of slow requests. If cgroup/runtime metrics are absent, panels can be blank—never treat blank as 0% throttling.

### 18.3. CPU Usage vs. Declared Limit

If kube-state-metrics exposes `kube_pod_container_resource_limits{resource="cpu",unit="core"}`:

```promql
sum by(namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    namespace=~"$namespace",
    container!="",
    container!="POD",
    pod!=""
  }[$__rate_interval])
)
/
on(namespace, pod, container)
max by(namespace, pod, container) (
  kube_pod_container_resource_limits{
    namespace=~"$namespace",
    resource="cpu",
    unit="core"
  } > 0
)
```

When multiple clusters share Pod names, retain matching `cluster` labels in both `by` and `on`. The result is a **0–1 ratio**; pick the matching Grafana percent unit.

When a container has no CPU limit, this is not 0%: the denominator is absent. Distinguish limits from CPU requests.

## 19. USE — Host RAM: `MemAvailable`, Not Just `MemFree`

Linux uses free RAM for page cache that can be reclaimed when apps need memory. "Used RAM" = Total − Free looks alarmingly high even when plenty of memory is actually available.

### 19.1. Available Memory %

```promql
100 *
node_memory_MemAvailable_bytes{
  job="node",
  cluster=~"$cluster"
}
/
node_memory_MemTotal_bytes{
  job="node",
  cluster=~"$cluster"
}
```

Output is 0–100 percent. Division matches series one-to-one if both metrics carry identical node labels.

### 19.2. Memory Used % Based on Available

```promql
100 * (
  1 -
  node_memory_MemAvailable_bytes{
    job="node",
    cluster=~"$cluster"
  }
  /
  node_memory_MemTotal_bytes{
    job="node",
    cluster=~"$cluster"
  }
)
```

This estimates the share **not readily available** per the kernel, not the exact sum of process RSS.

### 19.3. Available GiB

```promql
node_memory_MemAvailable_bytes{
  job="node",
  cluster=~"$cluster"
} / 1024^3
```

Label as `GiB`, not decimal `GB`. For alerting, watch both **percentage** and **absolute GiB**.

### 19.4. Memory Saturation

If the kernel/Node Exporter supports PSI:

```promql
100 *
rate(node_pressure_memory_waiting_seconds_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval])
```

This is the percentage of time experiencing memory pressure ("some") under PSI, not memory usage %. It may be absent depending on kernel/collector. Pair with major page faults and OOM/restarts to confirm memory exhaustion.

## 20. USE — Disk: Capacity, IOPS, Throughput, and Latency

Disk **capacity** and disk **I/O saturation** are two separate axes:

- A filesystem can be 98% full with low I/O latency.
- A filesystem can be 50% free while the device saturates its I/O queue.
- Cloud disks impose provisioned IOPS/throughput caps; busy time alone does not capture full capacity.

### 20.1. Filesystem Space Unavailable (%)

```promql
100 * (
  1 -
  node_filesystem_avail_bytes{
    job="node",
    cluster=~"$cluster",
    fstype!~"tmpfs|overlay|squashfs"
  }
  /
  node_filesystem_size_bytes{
    job="node",
    cluster=~"$cluster",
    fstype!~"tmpfs|overlay|squashfs"
  }
)
```

`avail_bytes` reflects space available to non-root users, so "unavailable" includes reserved blocks rather than exact file bytes.

The `fstype` regex is illustrative; select mountpoints relevant to your workload. Stacked mounts can share backing storage; never blindly sum all filesystems.

### 20.2. Disk Read/Write Throughput in MiB/s

```promql
rate(node_disk_read_bytes_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval]) / 1024^2
```

```promql
rate(node_disk_written_bytes_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval]) / 1024^2
```

Display per `instance,device` to avoid double-counting I/O across `dm-*`, partitions, and backing devices along one storage stack.

### 20.3. IOPS

```promql
rate(node_disk_reads_completed_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval])
+
rate(node_disk_writes_completed_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval])
```

Both sides must share identical labelsets. Result is **I/O operations/s**. Use Time series or per-device Table.

### 20.4. Average Read Latency (ms/read)

```promql
1000 *
rate(node_disk_read_time_seconds_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval])
/
rate(node_disk_reads_completed_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval])
```

If read IOPS = 0, division has no meaningful latency value. Never display 0ms when zero read operations occurred.

### 20.5. Disk Busy Time (%)

```promql
100 *
rate(node_disk_io_time_seconds_total{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval])
```

Near-100% busy time is worth checking, yet on NVMe, multipath, RAID, or multi-queue devices it should not be read as "the disk has used exactly 100% of its IOPS capacity". Read alongside latency, throughput, in-flight I/O, and cloud volume caps.

## 21. USE — Network: Throughput, Errors, Packet Drops

### 21.1. RX Throughput in bytes/s

```promql
rate(node_network_receive_bytes_total{
  job="node",
  cluster=~"$cluster",
  device!="lo"
}[$__rate_interval])
```

For bits/s:

```promql
8 *
rate(node_network_receive_bytes_total{
  job="node",
  cluster=~"$cluster",
  device!="lo"
}[$__rate_interval])
```

Choose Grafana unit **bits/sec** if multiplying by 8; choose **bytes/sec** otherwise. Never claim "75% network utilization" without knowing the effective link speed or NIC cap as the denominator.

### 21.2. RX Errors/s

```promql
rate(node_network_receive_errs_total{
  job="node",
  cluster=~"$cluster",
  device!="lo"
}[$__rate_interval])
```

### 21.3. Packet Drops/s

```promql
rate(node_network_receive_drop_total{
  job="node",
  cluster=~"$cluster",
  device!="lo"
}[$__rate_interval])
```

You may need to filter `veth`, overlay, or bond interfaces depending on topology. Never sum every interface and call it "total physical network throughput": one packet often traverses multiple virtual network devices.

### 21.4. TCP Retransmissions and Their Meaning

If exposed by the exporter:

```promql
rate(node_netstat_Tcp_RetransSegs{
  job="node",
  cluster=~"$cluster"
}[$__rate_interval])
```

measures retransmitted TCP segments/s on the host, not failed HTTP requests. Correlate with 5xx/latency, network drops, and connection logs/traceroutes within authorized access.

## 22. USE for Logical Resources: Connection Pools and Queues

Applications can stall even when host CPU, RAM, and disk have ample headroom. Logical resources such as database connection pools or worker queues can still saturate.

Suppose an app instruments these **illustrative metrics**:

```text
app_db_pool_active{service="checkout",pool="orders"} 20
app_db_pool_max{service="checkout",pool="orders"} 20
app_db_pool_pending{service="checkout",pool="orders"} 12
app_db_pool_acquire_timeouts_total{service="checkout",pool="orders"} 8
```

A dashboard can show:

**Utilization:**

```promql
100 * app_db_pool_active / app_db_pool_max
```

**Saturation:**

```promql
app_db_pool_pending
```

**Errors:**

```promql
rate(app_db_pool_acquire_timeouts_total[$__rate_interval])
```

Metric names are illustrative. For Micrometer/HikariCP, inspect `/actuator/prometheus` for real names. When pool Active/Max reaches 100% with rising pending waiters and timeouts, the pool bottleneck is clear even at 35% node CPU.

Find the root cause (slow queries, lock contention, long transactions, downstream outage) before blindly raising max pool size on an already overloaded database.

## 23. Choosing Panel Types, Units, and Legends by Purpose

| Goal | Panel | Query Mode | Unit and Notes |
| --- | --- | --- | --- |
| Current RPS | Stat | Instant | requests/s |
| Error ratio | Stat + Time series | Instant + Range in respective panels | Percent 0–1 or 0–100 matching query |
| p95 latency | Stat + Time series | Instant/Range | Consistent s or ms |
| RPS by route | Table / Bar gauge | Instant | top-N, requests/s |
| p50/p95/p99 history | Time series | Range | seconds with clear legends |
| Duration distribution | Heatmap | Range, Format Heatmap | Matching unit bucket boundaries |
| CPU busy % | Time series / Gauge | Range/Instant | Percent 0–100 |
| Filesystem capacity | Table / Bar gauge | Instant | % or GiB per mountpoint |
| Network throughput | Time series | Range | bytes/s or bits/s |
| Disk I/O latency | Time series | Range | ms/op |
| Per-target scrape health | Table / State timeline | Instant/range as needed | 0/1; never equate 1 with user SLO |
| Deployment events | Annotations | Event datasource/query | Change timestamps |

### 23.1. Instant and Range Are Not the Same

In the Grafana Prometheus query editor:

- **Instant:** evaluates the expression once at the end of the time range; fits current Stat/Gauge/Table.
- **Range:** evaluates across steps in the time range; fits Time series/Heatmap.
- **Both:** runs both instant and range queries, increasing cost; use only when both are needed.

When displaying "Current RPS" via an Instant query, the value is still the rate over the **range vector** `[$__rate_interval]` at that timestamp. Instant does not mean reading a single raw counter sample.

### 23.2. Legends That Do Not Hide Scope

Across multiple clusters/services, legend:

```text
{{cluster}} / {{service}}
```

identifies each line's scope. For per-instance panels:

```text
{{instance}} — {{device}}
```

Never use `{{instance}}` alone in multi-cluster environments where instance labels can collide.

### 23.3. Meaningful Thresholds

A 300ms p95 threshold must match the unit: if the query returns seconds, set the threshold to `0.3`, not `300`.

A 1% error ratio threshold equals `0.01` when the query returns 0–1 fractions. Display the SLO objective line directly on charts so responders don't have to memorize numbers.

### 23.4. Never Stack Percentiles or Latencies

Stacked visualizations belong to **non-overlapping** traffic groups. Never stack p50 + p95 + p99 and read total height as latency. Likewise, never stack host CPU % across distinct hosts as "cluster CPU %" without proper normalization/weighting.

## 24. SLO Dashboards: Good/Bad Event Ratios and Burn Rate

Suppose `checkout`'s SLO is **99.9% successful requests over a rolling 30 days**. The error budget ratio is:

```text
1 - 0.999 = 0.001 = 0.1%
```

### 24.1. Bad Event Ratio

From counters sharing identical scope:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout"
  }[5m])
)
```

A ratio of 0.004 means 0.4% error rate in that window—above the long-term 0.1% target.

### 24.2. Burn Rate

```promql
(
  sum(
    rate(http_requests_total{
      service="checkout",
      status=~"5.."
    }[1h])
  )
  /
  sum(
    rate(http_requests_total{
      service="checkout"
    }[1h])
  )
)
/ 0.001
```

A burn rate of `4` means if the current error ratio **persists continuously**, the error budget is consumed **4 times faster** than the steady-state budget allowance for this SLO. It does not strictly mean "4 hours left before budget exhaustion" without calculating elapsed period and remaining budget.

### 24.3. Distinguish SLOs from p95 Thresholds

A "99.9% success SLO" is computed from good/bad event counts, not directly from p95.

A latency SLO like "95% of requests ≤300ms" can be measured using a bucket with `le="0.3"`:

```promql
sum(
  rate(http_request_duration_seconds_bucket{
    service="checkout",
    le="0.3"
  }[5m])
)
/
sum(
  rate(http_request_duration_seconds_count{
    service="checkout"
  }[5m])
)
```

Key requirement: **every instance must share the exact 0.3s bucket** and identical scope. Never assume interpolated p95 from sparse buckets is exact at a threshold.

### 24.4. Dashboards Are Only for Observation

For SLO **paging**, use Prometheus/Grafana alerting rules with fixed windows, `for`, owners, severities, runbooks, and proper burn-rate rules. Dashboard variables like `$service` and `$__rate_interval` do not work in Prometheus rule YAML.

## 25. Context: Deployment Annotations and Drill-Down Links

A p95 spike at 10:05 might coincide with a 10:03 deployment or a 10:04 autoscaling event.

Grafana supports annotations/events depending on datasource and version. You can:

- Record release versions/tags/deployments from managed CI/CD sources.
- Overlay rollout markers onto key Time series panels.
- Jump to logs/traces preserving the exact time range and labels.
- Add dashboard links from service overview to node, Pod, JVM, and database dashboards.
- Include `runbook_url` in panel info or dashboard links.

### 25.1. Correlation Does Not Prove Causality

Latency rising right after a deploy is a strong hypothesis, yet still verify:

- Compare pre- and post-deploy metrics under equivalent traffic/load.
- Check whether the rollout altered routes, dependencies, or instrumentation.
- Compare old vs. new version instances where compatible data exists.
- Confirm with logs/traces and perform a controlled rollback if warranted.

Never look solely at a rollout annotation line and assume every p95 change came from the deploy.

### 25.2. Exemplars and Traces

When histograms emit exemplars and Grafana/Prometheus support them, points on metric graphs can carry trace IDs linking to representative traces.

An exemplar **does not mean every request has a trace**; it is a sampled trace link. Check data source, remote storage, trace backend, access permissions, and sampling settings before designing drill-down workflows.

## 26. Recording Rules for Frequently Queried Panels

A dashboard with hundreds of viewers and dozens of complex PromQL panels can place heavy load on Prometheus.

When many dashboards share RPS and classic histogram bucket rates, precompute them using recording rules.

Illustrative rule file:

```yaml
groups:
  - name: service-red-recordings
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by(cluster, service) (
            rate(http_requests_total[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by(cluster, service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )

      - record: service:http_duration_seconds_bucket:rate5m
        expr: |
          sum by(cluster, service, le) (
            rate(http_request_duration_seconds_bucket[5m])
          )
```

In Grafana:

**RPS:**

```promql
service:http_requests:rate5m{
  cluster=~"$cluster",
  service=~"$service"
}
```

**P95:**

```promql
histogram_quantile(
  0.95,
  service:http_duration_seconds_bucket:rate5m{
    cluster=~"$cluster",
    service=~"$service"
  }
)
```

### 26.1. Recorded Metrics Are Already Rates — Do Not Apply `rate` Again

`service:http_requests:rate5m` holds a **gauge-like derived rate** (requests/second). Never write:

```promql
rate(service:http_requests:rate5m[5m])
```

because that computes the rate of change of a rate, not RPS.

### 26.2. Recording Rules Have Their Own Update Cadence

If the rule group runs at `interval=30s`, a dashboard refreshing every 5s still reads the same sample until the next evaluation.

The `rate5m` output window is fixed and does not scale dynamically with `$__rate_interval` or Grafana time ranges.

### 26.3. Keep Drill-Down Needs in Mind

Recording `sum by(cluster,service)` **drops** route, method, and instance. Dashboards cannot recover those dimensions from the recorded series.

Record at the granularity **actually needed**, or keep raw-metric panels for drill-downs, and always measure recording output cardinality.

### 26.4. Watch Evaluation Timing on Dependent Alerts

If dashboards read a 30s recording rule while alerts depend on rules in another group, check evaluation timing, staleness, and missing series. For tight dependencies, place producer before consumer inside the same rule group when appropriate.

## 27. Optimizing Queries, Step, and Rendering Cost

A dashboard set to "All clusters, All routes, Last 30 days" can scan millions of series and return massive point payloads, timing out both Grafana and Prometheus.

### 27.1. Key Controls

| Parameter | Meaning | Effect |
| --- | --- | --- |
| Time range | 15m, 1h, 24h, 7d... | Increases scan span and point count |
| Max data points | Caps returned resolution per panel | Query step grows on narrow panels / long ranges |
| Min step | Minimum spacing between Prometheus query points | Participates in `$__rate_interval` calculation |
| Scrape interval | Underlying data cadence | Bounds useful resolution |
| Query type | Instant, Range, Both | Controls request count and data point count |
| Variable `All` | Number of services/routes/instances included | Can spike query cardinality |
| Recording rules | Pre-aggregation | Reduces repeated heavy queries while adding TSDB series |

### 27.2. Query Inspector Is Mandatory for Debugging

In panel edit mode, open **Query inspector** to see:

- PromQL after Grafana expands variables and macros.
- Data source query URL/response, start/end/step.
- Query latency and response size.
- HTTP 4xx/5xx errors, timeouts, or empty results.
- Query Type (Instant/Range/Both).

A `$service` placeholder in the editor may expand to a huge regex. Inspector reveals the **actual expression** sent to Prometheus.

### 27.3. Avoid Broad Regex Matchers When Unneeded

`{service=~".*"}` can match every service—and even label-less series depending on semantics—scanning massive series sets. On single-service dashboards, prefer exact match or properly escaped selections.

### 27.4. `topk` Does Not Cure Upstream Query Cost

`topk(5, sum by(route)(rate(...)))` only caps output **after Prometheus reads and aggregates all raw series**. If millions of raw routes exist, the query stays heavy.

Fixing cardinality in instrumentation via route templates and bounded labels is the only sustainable fix.

### 27.5. Refresh Is Not Scraping

A 5s refresh makes Grafana query Prometheus every 5s; it does not make Prometheus scrape exporters every 5s. With 30s scrapes, aggressive refreshes mostly re-query identical samples and add load.

## 28. Reliability: Never Paint "No data" Green

Service dashboards must separate three states:

- **Normal:** valid data exists and stays within threshold.
- **Problem:** data exists and breaches threshold.
- **Unknown:** no data exists or monitoring itself is broken.

### 28.1. `up` Does Not Mean the User-Facing Service Is Healthy

```promql
up{job="checkout"}
```

A value of 1 only means **scraping the metrics endpoint succeeded**. HTTP requests may still fail, pools may saturate, or the database may be down.

### 28.2. `up == 0` Does Not Catch Targets Dropped from Discovery

When a target disappears from service discovery, no current `up` series exists. `up==0` does not alert on vanished targets. Tracking coverage requires an **expected inventory** (Kubernetes/CMDB or separate metric).

### 28.3. `No data` on p95 Does Not Mean 0ms

With zero observations, p95 is `NaN` or absent. Never set Grafana "No value → 0" to fake "great latency".

Show "N/A / No data" or a neutral state alongside an "RPS" panel so viewers see whether missing p95 stems from zero traffic, insufficient samples, or scrape failure.

### 28.4. Test Scenarios Table

| Data State | RPS | Error Ratio | P95 | Proper Display |
| --- | --- | --- | --- | --- |
| Traffic present, low errors | >0 | Near 0 | Valid number | Normal |
| Traffic present, high errors | >0 | High | Often elevated | Alert per policy |
| Zero traffic, scrapes still up | 0 | Undefined | Undefined | No traffic; do not declare healthy |
| Target down | Missing/stale | Undefined | Undefined | Monitoring/source problem |
| Target vanished | Series likely gone | Undefined | Undefined | Coverage/inventory problem |

## 29. Lab: Building a RED + USE Dashboard in a Test Environment

This lab assumes you have **Prometheus, Grafana, Node Exporter, and an HTTP app instrumented with counters and histograms**. Do not use production without explicit authorization. Configs/commands below are instructional only and must not be written outside assigned files.

### 29.1. Step 1 — Check Source Metrics Before Opening Grafana

In Prometheus:

```promql
up
```

```promql
http_requests_total
```

```promql
http_request_duration_seconds_bucket
```

```promql
node_cpu_seconds_total{mode="idle"}
```

Ensure fresh samples exist with `cluster,service` labels if your queries require them. If metric names differ, note the mapping from `/metrics` instead of blindly guessing in every panel.

### 29.2. Step 2 — Create Data Source

Add the Grafana Prometheus data source with a reachable URL and matching scrape interval (e.g., 15s), then verify `up` in Explore.

### 29.3. Step 3 — Create Dashboard and Variables

- Create `cluster` (Query/Label values).
- Create `service` chained to `cluster`.
- Add `namespace` and `route` if needed.
- For multi-value, use `=~"$cluster"` and `=~"$service"` in PromQL.
- Select one specific cluster/service first to verify before using All.

### 29.4. Step 4 — Overview Stat Row

Create panels:

1. **RPS:** `sum by(cluster,service)(rate(http_requests_total[$__rate_interval]))` with matching filters.
2. **5xx ratio:** 5xx/s numerator divided by total RPS denominator, unit Percent (0–1) if not multiplied by 100.
3. **p95 latency:** `histogram_quantile(0.95,sum by(cluster,service,le)(rate(..._bucket[$__rate_interval])))`, unit seconds.
4. **Scrape targets up:** `sum(up{job="checkout"})` or per-instance state, alongside an independent expected target count.

Never substitute scrape `up` for availability SLO.

### 29.5. Step 5 — RED Time Series

- RPS history.
- 5xx/s history by status.
- p50/p95/p99 history.
- Top 10 routes by current RPS or error rate.

Keep all panels on **the same time range** with accurate legends and units.

### 29.6. Step 6 — Heatmap

Pick one service, use `sum by(le)(rate(..._bucket[$__rate_interval]))`, Format Heatmap, and Heatmap visualization. Verify `+Inf`, bucket schema, and cumulative-to-disjoint bin conversion.

### 29.7. Step 7 — USE Resources

With Node Exporter:

- Per-instance CPU busy %.
- Available memory in GiB / %.
- Filesystem used % per mountpoint.
- Disk read/write throughput and read latency.
- NIC receive bytes/s, drops/errors.

With cAdvisor if available:

- Container CPU cores.
- Throttled periods %.
- Container memory working set.

Never filter host metrics by `service` if the target lacks that label. In a single-node lab, select that node; in real clusters, use a Pod→Node topology mapping.

### 29.8. Step 8 — Verify with Query Inspector

For each panel:

1. Capture/record the expanded PromQL.
2. Check series count (clusters/services/instances) matches expectations.
3. Compare against the Prometheus expression browser at identical timestamp/window.
4. Narrow time range and switch cluster/service to verify variables work.
5. Test zero traffic and disconnected datasource in an authorized environment to verify No data handling.

### 29.9. Step 9 — Run a Safe Test Event

Against the lab service, use an authorized load generator to send a small HTTP burst within lab limits. Observe:

- Does RPS rise?
- Does a Counter reset after restart produce a fake `rate` spike?
- Does p95 shift appropriately?
- Does 5xx ratio show 0 or N/A accurately?
- Does CPU rise around the same time?

Never run infinite load loops or test against production without approval.

### 29.10. Step 10 — Save and Export Dashboard

Set environment-clear name/UID, owner, description, folder, and permissions. If managing dashboards as code, export/provision JSON matching your Grafana version/schema; avoid arbitrary hand-editing when UI schemas evolve.

## 30. Incident Investigation Walkthrough Using the Dashboard

Simulated `checkout` service telemetry:

| Time | RPS | 5xx Ratio | p95 | Node CPU | Pod Throttling | DB Pending |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10:00 | 120 | 0.1% | 120ms | 42% | 2% | 0 |
| 10:05 | 180 | 0.3% | 400ms | 48% | 35% | 2 |
| 10:10 | 180 | 4% | 980ms | 55% | 42% | 25 |
| 10:15 | 170 | 8% | 1.2s | 56% | 40% | 30 |

Hypotheses:

1. RPS rose, coinciding with Pod throttling spiking even though node CPU was not saturated.
2. p95 climbed before HTTP 5xx errors surged.
3. DB pending rose next: either pool exhaustion or slow DB queries forced requests to queue.
4. Multiple cascading factors may interact; CPU throttling is not necessarily the sole cause.

### 30.1. Verification Steps

- Filter strictly to `cluster/service`.
- Check p95 by `route`—all routes or only checkout writes?
- Check Pod CPU limit/usage and throttling for the same Pods.
- Check DB pool active/max/pending, query latency, and errors.
- Check deployment/rollout timestamps if any.
- Inspect logs/traces around the p95 inflection point.
- After controlled remediation, verify **RPS, error ratio, and p95 return to baseline**, not merely CPU dropping.

Dashboards support **inference**; confirm causality with traces, profiling, or controlled tests.

## 31. Common Design Mistakes and Fixes

| Symptom | Common Mistake | Fix |
| --- | --- | --- |
| Panel has no data | Wrong metric/label/variable | Inspect raw metrics in Explore and Query inspector |
| RPS keeps growing endlessly | Plotted raw counter `http_requests_total` | Use `rate` or `increase` over a window |
| RPS occasionally blank | `rate(counter[$__interval])` shorter than scrape interval | Use `$__rate_interval` and accurate data source scrape interval |
| Error ratio shows 250% instead of 2.5% | Multiplied by 100 and selected Percent 0–1 | Align unit with scale |
| Error ratio N/A when all 200s | 5xx counter series does not exist yet | Conditional zero-fill when total series is present |
| No traffic shows green 0% errors | Zero denominator or missing metrics | Show N/A/unknown plus coverage panel |
| p95 = 0.2ms while users see 200ms | Seconds metric with wrong unit | Use unit `s`, or multiply by 1000 with `ms` |
| Service p95 too low / confusing | Averaged per-instance p95s | Aggregate bucket rates by `le` first |
| p95 is NaN | Missing `+Inf`, zero traffic, or bucket mismatch | Inspect raw histogram |
| Heatmap concentrates color in `+Inf` | Treated cumulative counts as disjoint bins | Query Format Heatmap and check conversion |
| Datasource fails from Grafana container | Used `localhost` pointing to Grafana container | Use DNS/Service reachable from Grafana |
| Node CPU 40% yet Pod is slow | CPU quota throttling | Check cgroup throttling metrics |
| RAM "90% used" without pressure | Computed `MemTotal - MemFree` | Use `MemAvailable`, PSI, and OOM metrics |
| Disk 30% used assumed healthy | Confused disk space with I/O | Check IOPS, latency, queue, and busy time |
| Network throughput off by 8× | Confused bytes/s with bits/s | Match unit and `* 8` conversion |
| Node CPU blank when filtered by service | Node metrics lack `service` label | Use topology mapping or proper node drill-down |
| RPS differs between Explore and panel | Different window/step/time range | Use Query inspector and synchronize timestamps |
| Table has thousands of rows | Grouped by raw URLs or request IDs | Enforce bounded labels |
| 5s refresh overloads Prometheus | Frequent queries over wide ranges | Raise refresh, use recording rules, bound max points |
| Time series `topk` flickers lines constantly | `topk` recomputed per step | Use Instant Table for ranking |
| Alert disagrees with panel threshold | Dashboard variables vs. alert fixed windows/filters | Align SLI/rule definitions and test |
| Missed a vanished replica | Only checked `up==0`; target left SD | Check inventory coverage and target API |
| Graph looks overly smooth when zoomed out | `$__rate_interval` grew with step | Use fixed SLO window when comparing short incidents |

## 32. Production Dashboard Acceptance Checklist

- [ ] Data source has accurate URL/TLS/auth and targets the right tenant/cluster.
- [ ] Metric names and labels verified via `/metrics` or Explore.
- [ ] RPS, 5xx, and histograms share identical `service/cluster/namespace` scope.
- [ ] Counters use `rate`/`increase` properly; gauges are not wrapped blindly in `rate`.
- [ ] Grafana Scrape interval and query Min step match actual scrape cadence.
- [ ] `$__rate_interval` used appropriately; recording rules use fixed windows.
- [ ] Multi/All variables use `=~` with safe escaping.
- [ ] Label selectors do not silently drop metrics from a cluster.
- [ ] Error ratio uses matching denominator; never zero-fills monitoring loss.
- [ ] Percent units match 0–1 or 0–100 scale.
- [ ] Latency s/ms units are accurate; replica p95s are never averaged.
- [ ] Classic histogram queries preserve `le`, with compatible `+Inf` and bucket schemas.
- [ ] Heatmaps convert cumulative buckets into disjoint intervals.
- [ ] Node metrics and Pod metrics are never mixed by scope or double-counted.
- [ ] Host CPU % is separated from container throttling/limits.
- [ ] `MemAvailable` and memory pressure are interpreted accurately.
- [ ] Disk capacity and disk latency are displayed separately.
- [ ] Network uses accurate bytes/s or bits/s units.
- [ ] Dashboard includes RPS, 5xx/s, error ratio, p50/p95/p99, and resource health.
- [ ] Verified No data / No traffic / scrape down states are never painted green by default.
- [ ] Query inspector confirms reasonable series count, step, and time range.
- [ ] Top-N and variables cannot expand to millions of series.
- [ ] Refresh interval is reasonable and avoids query overload.
- [ ] Includes owner, scope description, SLO target, and runbook/dashboard links.
- [ ] Tested across multiple time ranges and a lab load/incident scenario.
- [ ] Dashboard is version-controlled, reviewed, and rollback-ready per process.

## 33. Practice Questions and Self-Assessment

**Q1.** `http_requests_total` rises from 10000 to 10500 in 5 minutes. A dashboard wants RPS: raw counter or `rate`?

*Answer:* Use `rate(http_requests_total[5m])`; average rate is 500/300 ≈ **1.67 requests/s** assuming no resets and full samples. Raw counter 10500 is not RPS.

**Q2.** Error numerator is 3 RPS, total is 100 RPS. Error ratio and unit?

*Answer:* `3/100=0.03`, equal to **3%**. Choose Percent (0–1) if returning 0.03, or multiply by 100 and use Percent (0–100).

**Q3.** Why does multi-select service variable require `=~"$service"`?

*Answer:* Grafana multi/All usually expands to regex alternation like `checkout|billing`; `=` requires an exact literal match.

**Q4.** `$__interval=10s`, actual scrape=30s; should you use `rate(x[$__interval])`?

*Answer:* No. The window usually lacks two raw samples. Set accurate data source scrape interval and use `$__rate_interval`.

**Q5.** Can `$__rate_interval` be put directly into `prometheus.rules.yml`?

*Answer:* No. It is a Grafana macro, not server-side PromQL syntax. Use `[5m]` or a fixed window in rules.

**Q6.** A service returns 100% HTTP 200 yet the 5xx ratio panel shows No data. Is the service failing?

*Answer:* Not necessarily. The exporter may not have created a 5xx counter series yet; check the denominator, apply conditional zero-fill, and verify scrape health.

**Q7.** With zero requests in 5 minutes, p95 shows N/A. Should it be converted to 0ms?

*Answer:* No. With zero observations, quantile is undefined. Display No data / No traffic.

**Q8.** Three instances have p95 of 50ms, 100ms, and 900ms. Is service p95 their average?

*Answer:* No. Merge distribution/histogram bucket rates first, then compute the shared quantile.

**Q9.** Why must classic histograms keep `le`?

*Answer:* `le` defines cumulative bucket boundaries. Dropping it before `histogram_quantile` destroys the distribution.

**Q10.** Do native histograms need `le`?

*Answer:* No; native histograms embed bucket structure inside a different sample type. Verify the source actually emits native histograms before using that formula.

**Q11.** Node CPU busy is 35% while throttled periods are 40%. What could explain this?

*Answer:* The container hits its CPU quota limit despite node headroom; check CPU limits and p95/queueing.

**Q12.** Disk capacity is 50% used while read latency climbs to 80ms. Can disk I/O be ruled out?

*Answer:* No. Space and I/O performance are independent; check IOPS, queue depth, busy time, backing volume, and workload.

**Q13.** A dashboard shows 400 Mbps while querying `rate(node_network_receive_bytes_total)` without `* 8`. What is wrong?

*Answer:* The query returns bytes/s while Mbps is bits/s. Multiply by 8 or change the unit to bytes/s.

**Q14.** Grafana Save & test passes, yet `checkout` RPS is blank. What should you do?

*Answer:* Run `up` in Explore, inspect `http_requests_total`/labels/target relabel/metric relabel, datasource scope, and Query inspector.

**Q15.** Is `up==1` enough to prove an HTTP service's availability SLO is met?

*Answer:* No. It only confirms scraping the metrics endpoint succeeded, not HTTP success ratio or latency.

**Q16.** Why not set refresh=1s when `scrape_interval=30s`?

*Answer:* Grafana mainly re-queries stale samples, adding load without adding new raw samples.

**Q17.** How do you compute a "95% of requests ≤300ms" latency SLO from a classic histogram?

*Answer:* When all instances share a `le="0.3"` bucket, divide the summed rate of the 0.3 bucket by the summed `_count` rate across identical scope and window.

**Q18.** Should you use `topk(5,...)` to fix a raw URL metric label with millions of values?

*Answer:* No. `topk` caps output only after the backend processes the dataset; it never fixes ingest cardinality.

**Q19.** Why can RPS in Grafana differ from Explore using the same expression?

*Answer:* Differences in time range, evaluation timestamp, step, `$__rate_interval`, data source, variables/labels, or Instant vs. Range mode. Compare via Query inspector.

**Q20.** When does a RED+USE dashboard achieve its goal?

*Answer:* When responders can pinpoint error blast radius and impact, detect missing data, isolate bottlenecked resources, and drill down to logs/traces/runbooks—not merely when charts look attractive.

## 34. Summary and Further Study

- **RED** captures user impact via traffic, errors, and latency; **USE** inspects utilization, saturation, and errors of underlying resources.
- Properly configuring the **Grafana Prometheus data source**, Scrape interval, and scope labels comes first. Grafana never replaces scraping, service discovery, or instrumentation.
- **Counters use `rate`/`increase`; gauges use current values or appropriate range functions.** Never treat raw request counters as RPS.
- Multi-value or All variables require `=~` with proper interpolation to avoid broken filters or overly broad scans.
- **Grafana's `$__rate_interval`** derives from step and scrape interval; never confuse it with `$__interval` or place Grafana macros inside Prometheus rules.
- Error ratios require **matching numerator/denominator scope**, accurate percent units, and clear no-traffic/no-data policies.
- Classic histogram p95 follows `rate(..._bucket) → sum by(...,le) → histogram_quantile`. Never average per-instance p95s; native histograms use separate query syntax.
- Heatmaps show distribution over time; classic histograms have **cumulative** buckets that must be converted to non-cumulative bins when rendering.
- Host CPU busy, container quota throttling, `MemAvailable`, disk capacity, disk I/O latency, and network drops are distinct signals needing matching panels and units.
- A panel with **no data** never equals 0 or healthy. Verify `up`, discovery coverage, and Query inspector.
- Recording rules and dashboard variables improve reuse and query performance, provided cadence, labels, and cardinality remain controlled.
- Production dashboards need SLO targets, owners, drill-down links to logs/traces/runbooks, QA under synthetic/incident cases, and version control.

### References

- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): datasource capabilities and PromQL connectivity.
- [Grafana — Configure the Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): URL, scrape interval, timeout, auth, and performance.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Code/Builder, Instant/Range/Both, Format Heatmap, Min step, Query inspector.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): Label values, Multi/All, `$__rate_interval`, and chaining.
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): connectivity errors, empty query results, wrong scrape interval.
- [Grafana — Heatmap](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/heatmap/): configuring distributions over time.
- [Grafana — Introduction to histograms and heatmaps](https://grafana.com/docs/grafana/latest/fundamentals/intro-histograms/): pre-bucketed histograms and heatmap interpretation.
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): creating/editing query variables, refresh, and permissions.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, range functions.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`, `on`, vector matching, set operators.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic bucket aggregation and quantile limitations.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job`/`instance`, `up`, scraping.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): recording rules and group evaluation.
- [Brendan Gregg — USE Method](https://www.brendangregg.com/usemethod.html): analyzing utilization, saturation, and errors.
