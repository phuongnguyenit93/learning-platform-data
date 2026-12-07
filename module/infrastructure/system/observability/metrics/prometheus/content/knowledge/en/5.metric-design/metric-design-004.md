# Risks of Using user_id, request_id, or Unnormalized URLs as Prometheus Labels

## 1. Opening Scenario: Adding One Seemingly Small Label Slows the Metrics System Down

A `checkout-api` service emits a metric counting requests:

```text
http_requests_total{method="GET",route="/orders/{order_id}",status_class="2xx"} 15240
```

A development team wants to know which user experienced errors, so they add `user_id` and `request_id`; at the same time, they replace `route` with the actual URL path. The metric sample becomes:

```text
http_requests_total{
  method="GET",
  user_id="user-10482",
  request_id="req-904a8f2c",
  url="/orders/942318?expand=items&token=example"
} 1
```

Each request can now create a brand-new label combination. Although the application still has only **one metric name**, Prometheus may have to manage hundreds of thousands or millions of distinct **time series**. Finished requests can leave series lingering in the TSDB for a long time. Scrapes grow larger, memory climbs, queries slow down, and remote storage costs escalate.

This example also introduces another problem: `user_id` and tokens inside URLs can appear on `/metrics`, inside Prometheus, dashboards, query APIs, exported data files, or remote storage systems. Prometheus labels are **not an appropriate place to store identifiers for individuals or individual requests**.

This lesson belongs to the *Metric Design* chapter of the Prometheus operations module. Its goal is to identify sources of rising cardinality, understand impacts on scraping, TSDB, PromQL, recording/alerting rules, and Grafana, and design stable labels that still observe system behavior effectively.

### After This Lesson, You Will Be Able To

- Explain why `user_id`, `request_id`, and raw URLs typically cause **high cardinality** and **series churn**.
- Estimate time series counts when multiple label value sets multiply together, especially on histograms.
- Construct safe HTTP labels such as `method`, `route`, and `status_class`.
- Use route templates or finite taxonomies instead of paths with IDs, query strings, or tokens.
- Choose logs, traces, and exemplars when looking up individual requests.
- Spot signs of excessive metric cardinality, fix it at the source, and roll out changes safely.

## 2. How Is a Time Series Created?

Prometheus stores samples as a metric name, a label set, and timestamped values. A **time series** is identified by **the metric name plus its complete set of labels**.

For example:

```text
http_requests_total{job="checkout",instance="api-1:8080",method="GET",route="/orders/{id}"} 100
http_requests_total{job="checkout",instance="api-1:8080",method="POST",route="/orders"} 25
http_requests_total{job="checkout",instance="api-2:8080",method="GET",route="/orders/{id}"} 95
```

There are three distinct series here, even though the metric name is identical. The `job` and `instance` labels typically come from Prometheus target configuration; `method` and `route` typically come from the application or instrumentation library. Both groups of labels participate in series identity once Prometheus scrapes them.

If a new label is added:

```text
user_id="user-10482"
```

Prometheus treats each distinct `user_id` value as a different label set. If a unique `request_id` is added for every request, each new request can bring a new series along with it.

### 2.1. Cardinality Differs from Sample Volume

- **Cardinality** in the metrics context is the number of distinct time series, depending on how many metric-name-and-labelset combinations actually exist.
- **Sample** is a single value of a series at a scrape timestamp. One series can receive many samples over time without increasing cardinality.
- **Series churn** is the rate of creating and retiring series as labelsets keep changing—such as new Pods, new request IDs, or new URLs.

Three scenarios with the same samples per minute behave very differently:

| Measurement Approach | Label Set | Characteristics |
| --- | --- | --- |
| 1 shared counter, incremented per request | `method="GET"` | Low series count; many samples across scrape intervals |
| 1 separate counter per user | `user_id="..."` | Series grow with the number of active users |
| 1 separate counter per request | `request_id="..."` | Constant new series, especially high churn |

**One shared counter incrementing from 100 to 101 does not create a new series.** A counter with a new request ID label typically creates another series, even when the series value is only `1`.

### 2.2. Estimation Formula and Its Limits

Suppose a metric has independent labels with these observed value counts:

```text
instance:      6 values
route:         8 values
method:        4 values
status_class:  5 values

Max combinations ≈ 6 × 8 × 4 × 5 = 960
```

This is an **illustrative upper bound**; the system will not always emit all 960 combinations. Actual series count depends on which combinations are genuinely observed or pre-created by the client.

If `route` is replaced by URLs containing IDs with 20,000 values instead of 8 route templates, potential combinations jump dramatically. Likewise, adding `user_id` with 10,000 values multiplies in another huge dimension. Do not assume those products equal the exact live series count: verify against real data, observation timing, and the client's labelset initialization policy.

Cardinality is not solely about the distinct values of a single label. **Products across multiple labels** can make even a seemingly finite label expensive when combined with other dimensions.

## 3. Why Is `user_id` a Dangerous Label?

`user_id` makes sense at the business layer, yet is usually ill-suited for aggregation via metrics.

### 3.1. Value Count Scales with Users

A service with 100,000 active users can generate tens of thousands of `user_id` values within one observation window. As each user hits multiple endpoints, methods, and statuses, combinations grow rapidly.

For example:

```text
requests_total{user_id="u-1001",route="/checkout",status_class="2xx"}
requests_total{user_id="u-1002",route="/checkout",status_class="2xx"}
requests_total{user_id="u-1003",route="/checkout",status_class="5xx"}
...
```

In most operational dashboards, the questions are "what is the error rate of `checkout`?" or "which route has high p95 latency?", not "what is every individual user's counter?". Per-user metrics force the system to pay a steep price for a dimension rarely needed to assess service health.

### 3.2. Sensitive Data Exposure Risks

Even when a user ID is not an email address or phone number, it can still be a **personal identifier**, especially when joinable with other databases. Labels can travel to:

- The application's `/metrics` endpoint.
- Prometheus's TSDB and index.
- PromQL APIs, Grafana, alert annotations, and dashboard screenshots.
- Recording rules, remote write, and centralized metric stores.
- Backups, analytical data exports, or test environments.

Replacing `user_id` with a deterministic hash **does not solve cardinality** if each user still maps to a unique value. Hashing also does not automatically eliminate re-identification or data linkage risks. The problem must be addressed in telemetry design and access control, not merely in label naming.

### 3.3. Matching the Actual Need Properly

If you need to find errors for a specific user, use logs or traces with proper access controls, retention limits, and data handling policies. If you need to track service quality by customer segment, use a **finite-set** label such as:

```text
customer_tier="free" | "standard" | "enterprise"
region="ap-southeast" | "eu-west" | "us-east"
```

Even segment labels should only be added when they serve a genuine operational question and have a managed value count.

## 4. Why Does `request_id` Often Cause Even Stronger Churn?

`request_id`, `trace_id`, or `correlation_id` are specifically designed to **differ on every request**. That is great for tracing, but terrible as a metric label.

Look at this flawed instrumentation:

```python
# Example NOT to apply:
REQUESTS.labels(
    method=request.method,
    request_id=request.request_id,
).inc()
```

If the system receives 1,000 requests/second and every request has its own ID, instrumentation can generate huge numbers of new labelsets in just seconds. After a few minutes, most of those labelsets are never updated again.

Consequences can appear across multiple layers simultaneously:

1. **In the application:** the metrics library tracks countless child metrics/labelsets, increasing memory, bookkeeping overhead, and `/metrics` payload size.
2. **During scraping:** Prometheus must fetch and parse many series; scrape duration grows, potentially timing out or exceeding sample limits.
3. **In the TSDB:** new series require metadata, indexing, WAL entries, and storage work; memory and series creation rate climb.
4. **At query time:** PromQL must scan many series whose per-request granularity yields little proportional value.
5. **In remote storage:** network bandwidth and cardinality burden are pushed onto centralized backends.

A series created from `request_id` might carry only one or a few samples. The waste lies in managing **vast numbers of short-lived series identities**.

### 4.1. What Happens If a `request_id` Does Not Appear on Every Scrape?

Even if the client builds a labelset per request, Prometheus only sees series exposed by the exporter at scrape time. Depending on the library, labelsets may linger in process memory long-term or follow custom lifecycles. You should not assume "one request = one ingested series" across every system.

Nevertheless, attaching request IDs to labels creates major risk because the labelset list **can grow with request rate**, straining both the exporter and the metrics pipeline. This risk must be prevented while writing instrumentation.

### 4.2. The Right Place to Keep `request_id`

Put request IDs as attributes in **structured logs** or **traces**, where the primary purpose is investigating a specific execution. If your stack supports **exemplars**, you can attach a trace ID as a reference on a histogram observation/exemplar, jumping from Grafana to your tracing backend. Exemplars are distinct from the labelset identifying a time series; they do not turn every trace into a separate time series the way adding `trace_id` to labels does.

Collecting, displaying, and storing trace/request IDs must still comply with security policies, access permissions, and retention rules. Never put auth tokens or secrets into exemplars.

## 5. Why Do Unnormalized URLs Cause Series Explosions?

One logical route often has countless concrete URLs:

```text
GET /orders/1001
GET /orders/1002
GET /orders/1003
GET /orders/1003?include=items
GET /orders/1003?include=items&sort=price
```

If the full `request.url` is used as a label, every ID value and every query parameter combination can become a new label value:

```text
http_requests_total{url="/orders/1001"}
http_requests_total{url="/orders/1002"}
http_requests_total{url="/orders/1003?include=items"}
```

Nor is it limited to URLs with numeric IDs: paths with UUIDs, free-form slugs, filenames, hashes, timestamps, or client-supplied input can also generate vast numbers of values.

### 5.1. Normalizing with Route Templates

For HTTP applications, a sound measurement usually labels by the **route pattern** declared in the router:

| Actual Request URL | Suggested `route` Label |
| --- | --- |
| `GET /orders/1001` | `/orders/{order_id}` |
| `GET /orders/1002?expand=items` | `/orders/{order_id}` |
| `POST /orders` | `/orders` |
| `GET /users/7182/orders/9421` | `/users/{user_id}/orders/{order_id}` |
| `GET /health` | `/health` |
| `GET /unknown/abcdef123` unmatched by router | `unmatched` or `not_found` |

This label is the **route template name**, not the concrete `order_id` or `user_id` values. The `{user_id}` token inside the fixed string merely denotes a route parameter; it contains no user identity.

Use the matched pattern metadata supplied by the router/framework, such as `/orders/{order_id}`. Avoid replacing every all-digit path segment with `{id}` yourself when the router already knows the exact pattern, because paths may contain API versions, status codes, or numeric segments with other meanings.

### 5.2. Query Strings, Fragments, and Hosts Can Increase Dispersion

- **Query strings** can hold free-form filters, search terms, page tokens, tracking IDs, access tokens, or sensitive fields.
- **Paths** can contain record IDs, document names, or user-entered values.
- **Hosts** can vary by customer subdomain, such as `customer-123.example.com`.
- **Fragments** are normally not sent in HTTP requests to servers, though they can still appear if an application captures client-side URLs and forwards them into telemetry.

Do not use raw URLs, raw paths, full query strings, or per-tenant hosts as default labels. If statistics by query category are needed, define a classification label with a **predefined finite set of values**.

### 5.3. Handling Unmatched Routes

A common mistake occurs when a router provides no template for 404 requests, so middleware falls back to the raw path "just to be informative." Unmatched requests—including bots and endpoint scanners—tend to have wildly diverse paths.

Assign a label such as `route="unmatched"` for unmatched cases. If you need to know the exact requested paths, record them in logs under proper security policies. Never use raw paths as a fallback for metric labels.

## 6. Calculating Cardinality Cost on a Realistic Metric

Suppose a service runs:

- 6 instances.
- 8 controlled route templates.
- 4 HTTP methods to distinguish.
- 5 status classes (`1xx` through `5xx`).

If every combination occurs, a single counter has at most:

```text
6 × 8 × 4 × 5 = 960 series
```

This counts only the **label dimensions** of that metric, excluding any other metrics.

### 6.1. With Classic Histograms, Each Labelset Multiplies by Buckets

A classic histogram with `B` finite buckets typically emits `B + 1` `_bucket` series (including `+Inf`), one `_sum`, and one `_count`. Thus:

```text
Series per label combination ≈ B + 3
```

If 10 finite bucket boundaries are configured:

```text
13 series / label combination
960 × 13 = 12,480 series
```

That is the count for **a single histogram metric**, assuming every combination actually receives data. Other metrics, extra target labels, and historical churn increase the total managed series further.

If 8 route templates are replaced by 20,000 distinct URLs, the dimensional upper bound becomes vastly larger. If a distinct `request_id` is added per request, potential labels scale with traffic with no small fixed ceiling.

### 6.2. Cardinality and Churn Impact Multiple Layers

```mermaid
flowchart TD
    A["Instrumentation uses user_id, request_id, raw URL"] --> B["Increases label combinations"]
    B --> C["Exporter manages many metric children"]
    B --> D["Scrapes carry more samples"]
    D --> E["TSDB: head series, WAL, index, blocks"]
    E --> F["PromQL, recording rules, Grafana consume resources"]
    E --> G["Remote write / long-term storage costs rise"]
    B --> H["Series churn as IDs and URLs constantly change"]
    H --> E
    A --> I["Risk of leaking identifiers and tokens"]
```

Higher cardinality increases RAM, CPU, storage footprint, and query latency. High series churn also creates pressure even when active series at a single instant look modest.

Moreover, if labels come directly from user input, external actors can intentionally send diverse paths or parameters to amplify series count. That turns unbounded labels into an availability risk for the observability system as well.

## 7. Designing HTTP Labels Around Controlled Value Sets

A good metric usually has dimensions that answer operational questions, have stable value counts, and contain no per-request data.

| Label | Good Example | Rationale |
| --- | --- | --- |
| `job` | `checkout-api` | Scrape group, usually set by Prometheus |
| `instance` | `api-1:8080` | Distinguishes targets, usually set by Prometheus |
| `route` | `/orders/{order_id}` | Groups URLs by handler |
| `method` | `GET`, `POST`, `PUT`, `DELETE`, `OTHER` | Bounded category list |
| `status_class` | `2xx`, `4xx`, `5xx` | Aggregates response health |
| `service` | `checkout` | Logical service name |
| `env` | `production`, `staging` | Environment grouping |
| `region` | `ap-southeast-1` | Managed infrastructure region set |
| `customer_tier` (if truly needed) | `free`, `pro`, `enterprise` | Predefined analysis tiers |

Not every metric needs all of these labels. Every extra label can multiply combinations.

### 7.1. Comparing Labels to Avoid vs. Labels to Use

| Avoid | Suggested Alternative | When More Detail Is Needed |
| --- | --- | --- |
| `user_id="u-10312"` | `customer_tier="pro"` if useful | Look up in access-controlled logs/traces |
| `request_id="r-f82..."` | Omit request IDs from metric labels | Correlation ID in logs/traces; suitable exemplar |
| `url="/orders/123?token=..."` | `route="/orders/{order_id}"` | Structured logs, redacted query details |
| `client_ip="203.0.113.44"` | `source_class="internal/external"` | Network/security logs per policy |
| `error_message="user 123 not found"` | `error_type="not_found"` | Logs with detailed error text |
| `timestamp="2026-12-06T..."` | Sample timestamp managed by metrics system | Traces/events to inspect individual occurrences |

There is no absolute cutoff where "fewer than N values is always safe": safe limits depend on system scale, metric count, traffic, and resource budget. What matters is that every label dimension serves a query goal and has a **controlled value set**.

### 7.2. Be Thoughtful About `instance` and `pod`

`instance` normally changes when Pods or endpoints are replaced. That creates some series churn, but with clear purpose: identifying which replica is failing scrapes or malfunctioning. Do not equate a useful target label like `instance` with a `request_id` label generated anew for every request.

Still, do not copy every Kubernetes annotation/label onto every metric. Labels containing a build SHA or Pod ID can turn over on every deployment; keep the dimensions needed for diagnostics and aggregate along stable workload labels.

## 8. Instrumentation Examples: From Wrong to Right

Goal: count requests and measure HTTP latency for an application, broken down by route and status class without creating per-request labels.

### 8.1. Wrong Approach: Taking Request Data Directly as Labels

```python
# Anti-pattern illustration, do not use in production:
request_counter.labels(
    user_id=user.id,
    request_id=request.id,
    url=request.full_url,
).inc()
```

This snippet pulls from three sources whose values can grow virtually without bound; `full_url` also risks carrying sensitive query parameters.

### 8.2. Better Approach: Using Router Templates and Bounded Lists

Example with Python `prometheus_client`, assuming the application obtains the **matched** route template from its router (not the raw path):

```python
from prometheus_client import Counter, Histogram

REQUESTS = Counter(
    "http_requests",
    "HTTP requests by method, normalized route and status class",
    ["method", "route", "status_class"],
)

DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP server request duration in seconds",
    ["method", "route"],
    buckets=(0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.5, 5.0),
)

ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
ALLOWED_ROUTES = {
    "/orders",
    "/orders/{order_id}",
    "/users/{user_id}/orders",
    "/health",
}

def record_http_request(method, matched_route_template, status_code, duration_s):
    # matched_route_template must come from the router; never from request.path.
    safe_method = method if method in ALLOWED_METHODS else "OTHER"
    safe_route = (
        matched_route_template
        if matched_route_template in ALLOWED_ROUTES
        else "unmatched"
    )
    status_class = (
        f"{status_code // 100}xx"
        if 100 <= status_code <= 599
        else "other"
    )

    REQUESTS.labels(safe_method, safe_route, status_class).inc()
    DURATION.labels(safe_method, safe_route).observe(duration_s)
```

This illustrates the concept. In a real framework, use built-in middleware/instrumentation to capture the matched route template post-routing and measure duration consistently, including errors and aborted requests. `ALLOWED_ROUTES` must match the deployed router; when adding new APIs, update the list or pull from registered routes in a controlled way.

In Prometheus exposition, the `http_requests` counter typically exports as `http_requests_total`. The histogram emits `http_request_duration_seconds_bucket`, `_sum`, and `_count` series.

Two different requests:

```text
GET /orders/1001
GET /orders/1002
```

both increment the **same labelset**:

```text
http_requests_total{
  method="GET",
  route="/orders/{order_id}",
  status_class="2xx"
} 2
```

When a third request arrives for the same route/method/status class, the counter increments **without creating a new series**.

### 8.3. Framework Instrumentation That Normalizes Out of the Box

Many HTTP server observability libraries provide a templated route label, such as `http.route` in tracing/metrics semantic conventions or `uri`/`route` depending on the library. Never assume every version normalizes automatically. Inspect **live `/metrics` output** after calling two URLs with different IDs.

In Java/Spring Boot with Micrometer, the reliable check is inspecting the URI tag emitted by the HTTP server integration and ensuring it holds the handler pattern rather than the raw path. Exact metric/tag names and options depend on library version. When configuring custom metrics, never call `request.getRequestURI()` and place it directly into a tag.

## 9. PromQL Still Answers Operational Questions with Fewer Labels

A lean, well-chosen label design usually makes queries clearer.

Suppose `http_requests_total` has labels `job`, `instance`, `route`, `method`, and `status_class`.

### 9.1. Request Rate by Route

```promql
sum by (route) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

This gives average requests/second over 5 minutes per route template. No `user_id` or `request_id` is required.

### 9.2. Server Error (5xx) Ratio by Route

```promql
sum by (route) (
  rate(http_requests_total{
    job="checkout-api", status_class="5xx"
  }[5m])
)
/
sum by (route) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
```

If a route had no requests in the window, or lacks a matching denominator, handle missing data/zero denominators according to dashboard and alerting needs.

### 9.3. p95 Latency by Route from a Classic Histogram

```promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api"
    }[5m])
  )
)
```

With classic histograms, preserve `le` when aggregating buckets. Normalized buckets and route labels let you compare handlers across all replicas.

### 9.4. Investigating a Specific Instance

```promql
sum by (instance, route) (
  rate(http_requests_total{
    job="checkout-api",
    status_class="5xx"
  }[5m])
)
```

The `instance` label remains useful for isolating a misbehaving replica. You only need to distinguish by target and route, not by request ID.

## 10. How to Inspect and Detect High Cardinality

No single metric tells the whole story; look at active series count, series creation rate, and scrape payload size together.

### 10.1. Inspecting Prometheus Self-Monitoring Metrics

Useful metrics include:

| Metric | Practical Meaning |
| --- | --- |
| `prometheus_tsdb_head_series` | Number of series in the TSDB head at observation time |
| `prometheus_tsdb_head_series_created_total` | Total head series created; use `rate` to see creation velocity |
| `prometheus_tsdb_head_series_removed_total` | Total head series evicted; use alongside created to understand churn |
| `scrape_samples_scraped` | Samples Prometheus read from a target in the latest scrape, before metric relabeling |
| `scrape_samples_post_metric_relabeling` | Samples remaining after metric relabeling in the latest scrape |
| `scrape_duration_seconds` | Duration of scraping the target |

Examples:

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

```promql
topk(10, scrape_samples_scraped)
```

The `topk` query finds targets with high scraped sample counts, though **sample count is not directly equivalent to series caused by a single label**. A target with many legitimate metrics can also have a high sample count. Combine this with label analysis to pinpoint the cause.

### 10.2. Viewing TSDB Stats and Label Value Counts

Prometheus provides the TSDB status API:

```text
GET /api/v1/status/tsdb
```

Depending on version, the API returns statistics on series counts, label names/values, top series-heavy metrics, and resource-heavy label pairs. Use these figures alongside the status UI and self-monitoring dashboards to spot abnormal labels.

If the system is already overloaded, avoid running full-series scans just to "count every label value." A heavy cardinality query can slow the server down further.

When scale permits, illustrative queries include:

```promql
# Series count of the metric at query time
count(http_requests_total)

# Distribution of this metric's series by route
topk(
  10,
  count by (route) (http_requests_total)
)
```

If routes like `/orders/1001`, `/orders/1002`, and `/orders/1003` appear as separate groups, instrumentation is not normalizing paths properly.

### 10.3. Common Operational Symptoms

- Prometheus memory grows disproportionately relative to traffic and target count.
- `head_series_created_total` rate spikes after a release.
- `/metrics` grows large; scrapes take longer or time out.
- Grafana queries take high latency even over short time ranges.
- Remote write consumes heavy bandwidth, or external storage rejects series limit overages.
- Certain labels hold endless UUIDs, timestamps, IDs, or URLs with query strings.

**Rising cardinality does not automatically mean Prometheus has a software bug.** Usually the root cause is instrumentation producing data with too many dimensions or too many values.

## 11. Remediation: Fix at the Source, Limit Blast Radius, Verify Effects

The lasting fix is changing where **labels are created**, not merely adjusting dashboards.

### 11.1. Fixing Instrumentation

Practical workflow:

1. Identify the exploding metric and label using TSDB stats, scraped sample counts, and `/metrics` inspection.
2. Confirm monitoring goals: do you need counts by route, method, status, region, or segment?
3. Remove `user_id`/`request_id` from labelsets; replace raw URLs with route templates or finite categories.
4. Ensure requests with different IDs on the same route produce the same labelset.
5. Test happy paths, 404s, 500s, unmatched routes, and invalid traffic.
6. Roll out carefully while watching series count, churn, scrape duration, query latency, and alert behavior.

Fixing a metric does not **retroactively relabel** historical series. Old series gradually stop being current once no longer scraped, while historical data persists according to retention and storage policies. Dashboards and recording rules referencing old labels must be reviewed.

### 11.2. Metric Relabeling Is Only a Limited Mitigation

Prometheus lets `metric_relabel_configs` process samples after scraping and before ingestion. If a metric causes severe overload and the app cannot be patched immediately, you can **temporarily drop the entire metric** at ingress:

```yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["checkout-api.internal:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "http_requests_by_user_total"
        action: drop
```

This is an emergency example: once applied, Prometheus **stops ingesting that metric**, breaking dashboards/alerts that rely on it. Because metric relabeling runs after scraping, it also **does not save labelset generation cost in the app or HTTP transfer/parsing cost**.

Do not automatically apply:

```yaml
# Do not use as the default fix for this issue:
metric_relabel_configs:
  - action: labeldrop
    regex: "user_id|request_id|url"
```

Dropping labels after the exporter has produced distinct series can cause **previously distinct series to collapse onto the same metric name and labelset within one scrape**, causing duplicate sample errors or broken counting. If counters were initialized per user and you strip `user_id`, those separate counters do not turn into a meaningful aggregated counter. Fix the measurement at the source or emit a proper aggregated metric from the app.

### 11.3. Scrape Limits Are Guardrails, Not Good Design

Prometheus supports limit options such as:

- `sample_limit`: caps accepted samples in one scrape after metric relabeling.
- `label_limit`: caps labels per sample.
- `label_name_length_limit` and `label_value_length_limit`: caps label name/value lengths.

Limits help detect or stop runaway scrapes. They **do not block a label that generates millions of distinct values over time** if each individual scrape stays under sample and length caps. Exceeding limits fails the scrape; appropriate alerts/monitoring are needed.

Never throw hardware or loosen limits indefinitely just to mask an unbounded label.

## 12. Replacing Per-Entity Tracking with Logs, Traces, and Exemplars

Three observability pillars complement one another:

| Tool | Suitable Question | Granularity |
| --- | --- | --- |
| **Metrics** | "Over 5 minutes, what are requests/s, error %, and p95 by route?" | Aggregated across requests; finite labelsets |
| **Logs** | "Why was this request rejected? What events happened?" | Individual events, optionally with correlation IDs |
| **Traces** | "Which services/spans did this request traverse, and which step was slow?" | Specific execution flow |
| **Exemplars** | "Which representative trace can I open from this histogram bucket?" | Reference linking a metric observation to a specific trace |

A common workflow:

```mermaid
flowchart LR
    A["Application"] --> B["Metrics: route, method, status_class"]
    A --> C["Structured logs: request_id per policy"]
    A --> D["Traces: trace_id and spans"]
    B --> E["Prometheus"]
    E --> F["Grafana: dashboards and alerts"]
    D --> G["Trace backend"]
    F -. "Exemplar / trace link" .-> G
    C --> H["Log backend"]
```

For example, a dashboard shows route `/orders/{order_id}` has poor p99. An operator clicks an exemplar carrying a trace ID, opens the tracing backend, and sees whether the specific request stalled in the database or an RPC. Metrics keep low cardinality without sacrificing investigative detail.

If tracking quality by customer tier, use an approved finite segment; if investigating an individual user, query the event system under proper access controls and retention. Never blindly copy log attributes into metric labels.

## 13. Impact on Recording Rules, Alerting, and Grafana Dashboards

High cardinality affects not only storage, but also query and alert design.

### 13.1. Recording Rules Can Add Series Too

Example recording rule normalizing throughput by route:

```yaml
groups:
  - name: checkout-metrics
    rules:
      - record: job_route:http_requests:rate5m
        expr: |
          sum by (job, route) (
            rate(http_requests_total{job="checkout-api"}[5m])
          )
```

This rule deliberately retains only `job` and `route`, suitable for overview dashboards. However, it **does not remove input cardinality**: Prometheus still has to ingest and read all the user/request-fragmented series before summing them. Recording rules also generate new series for their outputs.

### 13.2. Alerts Broken Out by User/Request Cause Noise

If an alert groups by `request_id`, one systemic outage can trigger countless separate alerts. That strains alert evaluation, routing, and buries the real incident for on-call responders. Alerts should usually group by actionable entities such as `service`, `route`, `cluster`, or `instance`, depending on intent.

Example service 5xx error-ratio alert:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHTTP5xxHigh
        expr: |
          (
            sum by (job) (
              rate(http_requests_total{
                job="checkout-api",
                status_class="5xx"
              }[5m])
            )
            /
            sum by (job) (
              rate(http_requests_total{job="checkout-api"}[5m])
            )
          ) > 0.05
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "HTTP 5xx error ratio for checkout-api exceeds 5%"
```

This is an illustrative alert pattern; in production add minimum traffic thresholds, zero-denominator handling, request-type conventions, and tuned evaluation windows. Never include dynamic per-user labels in alerts.

### 13.3. Dashboards Must Distinguish Routes from Raw URLs

In Grafana, a dropdown variable for `route` is only helpful if its value set is bounded. If a dashboard tries to list hundreds of thousands of paths, template variables, autocomplete, and queries quickly overload.

Normalized route names also keep dashboards consistent across rollouts: `/orders/{order_id}` stays the same even as record IDs change. A query like `sum by (route) (rate(...))` shows long-term trends instead of countless disconnected short-lived lines.

## 14. Practical Exercise: Normalizing Metrics for an Ordering System

An API exposes these endpoints:

```text
GET  /api/orders/4381
GET  /api/orders/4382?expand=items
POST /api/orders
GET  /api/customers/1201/orders/4381
GET  /this-route-does-not-exist/anything
```

Legacy instrumentation emitted:

```text
http_requests_total{
  user_id="1201",
  request_id="req-fb93",
  url="/api/orders/4382?expand=items",
  method="GET",
  status="200"
} 1
```

New requirements: monitor requests/s by route, 5xx errors by route, p95 latency by route, and trace individual requests via logs/traces.

### 14.1. New Label Design

Choose:

```text
method="GET"
route="/api/orders/{order_id}"
status_class="2xx"
```

Valid route templates include:

```text
/api/orders/{order_id}
/api/orders
/api/customers/{customer_id}/orders/{order_id}
unmatched
```

Keep `user_id` and `request_id` in event systems under appropriate policies; exclude them from metric labelsets.

### 14.2. Pre-Deployment Verification Tests

1. Send 100 GET requests to `/api/orders/{order_id}` with 100 distinct IDs. Counter metrics should only increment on the corresponding route/method/status labelsets, **without creating 100 new per-ID series**.
2. Send identical URLs with different query strings; verify `route` remains the template.
3. Send several non-existent paths; ensure all map to `route="unmatched"` or a bounded convention.
4. Verify `/metrics` contains no `user_id`, `request_id`, query tokens, or dynamic IDs in labels.
5. Check that `http_request_duration_seconds_bucket`, `_sum`, and `_count` carry the proper labels and that p95 queries by `route` return sensible values.
6. After rollout, compare TSDB series, series creation rate, scraped sample count, and query latency against baseline.
7. Confirm new dashboards and alerts use normalized `route`, while logs/traces still allow finding specific requests by correlation ID under proper access controls.

### 14.3. Self-Assessment Questions

**Question 1.** Two requests have different IDs but share `method`, `route`, and `status_class`. How many new series should they create?

*Hint:* If all other labels match and the counter already exists, no new series is needed; simply increment the counter.

**Question 2.** Why doesn't hashing `user_id` before putting it into a label solve cardinality?

*Hint:* A deterministic hash per user still yields roughly as many distinct values as users, and still poses data-linkage risks.

**Question 3.** Why can using `labeldrop` to strip `request_id` inside Prometheus cause errors even though fewer final labels remain?

*Hint:* Multiple distinct source series can collapse onto the same labelset within a single scrape, producing duplicate samples and breaking counter semantics.

**Question 4.** Where should you look to see the exact URL that triggered an error for request `req-123`?

*Hint:* Structured logs or traces with correlation IDs and sensitive-data redaction; metrics answer aggregate statistics by route group.

**Question 5.** With 9 finite buckets, 4 instances, 5 routes, and 3 methods, what is the maximum number of series for a classic histogram if all combinations appear and no other labels exist?

```text
(9 + 3) × 4 × 5 × 3 = 720 series
```

## 15. Key Takeaways

- A time series is **metric name + labelset**. Adding a high-cardinality label increases label combinations and multiplies against other dimensions.
- `user_id` typically causes high cardinality and introduces data-exposure risks; hashing IDs does not meaningfully reduce value count.
- `request_id` changes on nearly every request, driving severe **series churn**.
- Unnormalized URLs containing path parameters, query strings, or dynamic values inflate series count and can leak tokens.
- For HTTP metrics, prefer **route templates** with finite value sets, categorized HTTP methods, and status classes; map 404s to `unmatched`.
- Use **logs, traces, and exemplars** when looking up an individual request. Keep metrics focused on aggregatable statistics.
- Fixing instrumentation at the source is the primary solution. `metric_relabel_configs` and scrape limits only mitigate certain impacts and risk data loss or ingestion errors.
- Monitor **series count, series creation rate, scraped samples, scrape duration, and query cost** together; verify dashboards and alerts after label schema changes.

### References

- [Prometheus — Instrumentation: Do not overuse labels](https://prometheus.io/docs/practices/instrumentation/#do-not-overuse-labels).
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/).
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/).
- [Prometheus — Configuration: metric relabeling and scrape limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
