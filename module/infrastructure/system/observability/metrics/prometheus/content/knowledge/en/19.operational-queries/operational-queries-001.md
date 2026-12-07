# Calculating Request Throughput by Service, Route, and Method

## 1. Operational Problem: Where Are 2,000 Requests/Minute Coming From?

A `checkout` service experiences a sudden traffic spike. The dashboard only displays "2,000 requests/minute" for the entire system, but the on-call operator needs to know:

- Which service increased in load: `checkout`, `catalog`, or `payment`?
- Which route spiked: `/api/orders/{id}`, `/api/checkout`, or `/api/search`?
- Which method increased: `GET`, `POST`, `PUT`, or `DELETE`?
- How many requests per second are on each instance; is any replica carrying an unbalanced load?
- Is the traffic increase accompanied by more HTTP 5xx responses, a higher error ratio, or worse p95 latency?

Prometheus answers most of these questions from a **Counter counting requests**, the `rate()` calculation, and `sum by (...)` aggregation by label. The hard part is not the short syntax, but properly defining the **unit of observation**, **route label**, **time range**, and **aggregation scope**.

This lesson belongs to the **Operational Queries** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module. The content connects the time-series and scrape model, service discovery/relabeling, label design, PromQL, recording/alerting rules, Grafana, TSDB, and performance/cardinality considerations.

**Expected outcome:** from a single Counter metric, build a "RPS by service → route → method" dashboard with drill-down by instance/status, a runbook for empty queries or anomalous numbers, and a hands-on lab for self-verification.

## 2. Aligning on Concepts Before Writing PromQL

### 2.1. Request count, throughput, and RPS

| Concept | Example | Meaning |
| --- | --- | --- |
| Raw Counter | `http_requests_total = 12_000` | Cumulative events recorded since the process started or reset |
| Request rate | `rate(http_requests_total[5m]) = 15` | Estimated rate of **15 requests/second** over a 5-minute window |
| Request increase | `increase(http_requests_total[1h]) = 54_000` | Estimated Counter increase over 1 hour |
| Requests/minute | `60 * rate(http_requests_total[5m])` | Rate converted to requests/minute, **not the exact number of events recorded in 1 calendar minute** |
| Error ratio | `RPS_5xx / RPS_total = 0.02` | 2% of requests resulted in 5xx errors per the definition and calculation window |

**RPS (requests per second)** is a rate, not a raw Counter value. `sum(http_requests_total)` adds cumulative counters, which can drop when a replica restarts or the replica count changes; **do not use that value as current traffic**.

In operational communication, explicitly state "5m RPS", "requests increased over 1h", or "current RPS per instance", and avoid calling everything "request count".

### 2.2. Where Is a Request Counted?

You can measure at the **ingress/proxy**, **application HTTP server**, **API gateway**, or **service mesh**. Each measurement point answers a different question:

- Ingress counts requests arriving at the gateway, including requests blocked before reaching the application.
- The application server counts requests that actually reach the instrumented framework/middleware.
- A proxy may count a single retry as multiple downstream exchanges.
- Client-side metrics measure **outgoing** requests, not **incoming** requests.

**Choose one source of truth per SLI.** Do not add gateway `requests_total` and application `requests_total` together if they represent the same user request: it is very easy to double-count.

### 2.3. Example of a Suitable Counter Schema

For example, an exporter emits:

~~~text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",instance="api-a:8000",route="/api/orders/{id}",method="GET",status="200"} 1500
http_requests_total{service="checkout",instance="api-a:8000",route="/api/checkout",method="POST",status="200"} 300
http_requests_total{service="checkout",instance="api-a:8000",route="/api/checkout",method="POST",status="500"} 15
http_requests_total{service="checkout",instance="api-b:8000",route="/api/orders/{id}",method="GET",status="200"} 2700
~~~

This is an **illustrative exposition**, not a capture from a running lab. All lines sharing the same metric name with different label sets are **distinct time series**.

| Label | Example | Reason to keep |
| --- | --- | --- |
| `service` | `checkout` | Aggregate and filter by logical service |
| `environment` | `prod`, `staging` | Avoid mixing environments when calculating RPS |
| `route` | `/api/orders/{id}` | Read traffic by route template |
| `method` | `GET`, `POST` | Break down by HTTP method |
| `status` | `200`, `404`, `500` | Break down by HTTP status or error group |
| `instance` | `api-a:8000` | Check load distribution and target health |
| `job` | `app-http` | Identify the scrape job/telemetry source |

The `service`, `environment`, and `job` labels can be attached by Prometheus from **target labels** after service discovery/relabeling; the application does not necessarily have to emit them directly on every metric.

## 3. HTTP Metric Names and Labels Depend on Instrumentation

Not all frameworks expose the same names:

| Common measurement source | Common Prometheus metric | Common route label |
| --- | --- | --- |
| Custom Prometheus client instrumentation | `http_requests_total`, or custom Counter name | `route`, `handler`, `endpoint` depending on design |
| Spring Boot/Micrometer HTTP server Timer | `http_server_requests_seconds_count` | `uri` (usually a route template) |
| Go HTTP instrumentation/custom middleware | Library/app-chosen name, e.g. `http_requests_total` | `handler` or `route` depending on configuration |
| Ingress/gateway or service mesh | Product-specific metric | `route`, `destination_service`, `response_code`... depending on exporter |

The `_count` and `_sum` suffixes of a **Timer/Histogram** are also Counter series usable for counting requests if their semantics match. For example, in Spring Boot:

~~~promql
sum by (application, uri, method) (
  rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
)
~~~

In this example, `uri` acts as the route template and `application` is a label added by Spring Boot/Micrometer if configured. If you want a consistent `service` label across the system, you can configure a common tag or attach it via scrape/discovery; **do not copy a query using `route` to a metric that only has `uri` and conclude traffic is missing**.

**Verification step before building a dashboard:**

~~~promql
# Inspect actual series and labels.
http_requests_total

# For Spring Boot/Micrometer when using the HTTP server Timer.
http_server_requests_seconds_count

# Verify targets are managed and scraped successfully.
up
~~~

Open the Prometheus Table view to inspect labels and metric names, and send a test request to the desired route if the application only initializes a meter after its first observation.

## 4. Core Principle: Apply rate() Per Counter Before Summing

### 4.1. Writing correctly from series to service

Suppose job `app-http` exposes Counter `http_requests_total`. To calculate RPS:

~~~promql
# RPS of each time series, still distinguishing status, route, method, and instance.
rate(http_requests_total{job="app-http"}[5m])

# Total RPS by service.
sum by (service) (
  rate(http_requests_total{job="app-http"}[5m])
)

# Total RPS by service and environment.
sum by (environment, service) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Three mental steps:

1. **Counter → rate:** compute the per-second change on each series individually; handles per-instance Counter resets.
2. **Choose labels to keep:** use `sum by (...)` to sum rows across labels not needed in the output.
3. **Interpret the result:** one row per service or per `(environment,service)` pair.

~~~mermaid
flowchart LR
    A["Raw http_requests_total: status, route, method, instance"] --> B["rate per Counter [5m]"]
    B --> C{"Choose aggregation level"}
    C --> S["sum by(service) → service RPS"]
    C --> R["sum by(service,route) → route RPS"]
    C --> M["sum by(service,route,method) → method RPS"]
    S --> D["Dashboards & alerts"]
    R --> D
    M --> D
~~~

### 4.2. Why not sum raw Counters first and then call rate()?

Some people write:

~~~promql
# Not recommended: summing Counters before handling resets.
rate(
  (sum by (service) (http_requests_total))[5m:]
)
~~~

This is a type-valid subquery, but when one instance restarts/resets its Counter while other instances keep increasing, the summed raw Counter can **mask the reset**. As a result, `rate()` on the raw sum can produce inaccurate estimates.

Always prefer:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Especially when service discovery continuously changes replicas, taking **raw Counters** per target and handling resets before aggregation provides much sounder semantics. If series vanish due to churn, the current query may still miss contributions; inspect target inventory alongside it.

### 4.3. Do not confuse sum() with count()

~~~promql
# Total RPS by service.
sum by (service) (rate(http_requests_total[5m]))

# Count how many series currently have a rate for the service.
count by (service) (rate(http_requests_total[5m]))

# Count how many targets have an up time series.
count by (job) (up)
~~~

`count()` counts **the number of vector elements**, not requests. If one instance has 12 route/method/status combinations, `count(rate(...))` can return 12 even though the service only has 1 instance. `count(up)` counts targets with a selected `up` series, **including `up=0`**.

## 5. Querying Traffic by Service, Route, and Method

### 5.1. One dimension: service

~~~promql
sum by (service) (
  rate(http_requests_total{job="app-http",environment="prod"}[5m])
)
~~~

Sample output:

~~~text
{service="checkout"}   27.4
{service="catalog"}     7.6
{service="payment"}    12.0
~~~

Each value is **requests/second**, not the number of requests in 5 minutes. These numbers are illustrative only; compare against actual data when running the lab.

### 5.2. Two dimensions: service and route

~~~promql
sum by (service, route) (
  rate(http_requests_total{job="app-http",environment="prod"}[5m])
)
~~~

Output:

~~~text
{service="checkout",route="/api/orders/{id}"}  20.0
{service="checkout",route="/api/checkout"}       7.4
{service="catalog",route="/api/products/{id}"}   5.6
{service="catalog",route="/api/search"}          2.0
~~~

If both GET and POST hit the same route, this query **sums all methods** for that route. Do not interpret `route="/api/products/{id}"` as a single per-request URL: `{id}` is a template placeholder so thousands of product IDs produce only one route group.

### 5.3. Three dimensions: service, route, and method

~~~promql
sum by (service, route, method) (
  rate(http_requests_total{job="app-http",environment="prod"}[5m])
)
~~~

Example:

~~~text
{service="checkout",route="/api/orders/{id}",method="GET"}  20.0
{service="checkout",route="/api/checkout",method="POST"}       7.4
{service="catalog",route="/api/products/{id}",method="GET"}   5.0
{service="catalog",route="/api/products/{id}",method="POST"}  0.6
{service="catalog",route="/api/search",method="GET"}          2.0
~~~

This is the **foundational** form for an endpoint RPS table in Grafana. If a dashboard only needs top routes, you can omit `method`; if you are investigating a write-heavy POST route, keep `method`.

### 5.4. Filtering a single method and route

~~~promql
# Total POST requests/second per service.
sum by (service) (
  rate(http_requests_total{
    job="app-http",environment="prod",method="POST"
  }[5m])
)

# GET requests/second for the orders route.
sum by (service, route) (
  rate(http_requests_total{
    job="app-http",
    environment="prod",
    method="GET",
    route="/api/orders/{id}"
  }[5m])
)

# Common write methods only.
sum by (service, method) (
  rate(http_requests_total{
    job="app-http",
    method=~"POST|PUT|PATCH|DELETE"
  }[5m])
)
~~~

The PromQL regex matcher `method=~"POST|PUT|PATCH|DELETE"` matches full method values according to anchored regex rules for label selectors. This grouping is an operational convention; **it does not prove every POST mutates data or every GET is side-effect-free**.

### 5.5. Filtering multiple routes safely

~~~promql
sum by (service, route, method) (
  rate(http_requests_total{
    job="app-http",
    route=~"/api/orders/\\{id\\}|/api/checkout"
  }[5m])
)
~~~

When a route contains regex metacharacters like `{`, you must escape according to **both PromQL string rules and regex rules**; the expression quickly becomes hard to read. For a fixed list of routes, it is safer to use explicit matchers in separate queries, or standardize a finite grouping label like `api_group="orders"` during instrumentation. **Never create a dynamic label from raw paths just to make regexes easier to write.**

## 6. Investigating Status Codes and Error Ratios Alongside Traffic

### 6.1. RPS by status and status class

~~~promql
# RPS by service and HTTP status.
sum by (service, status) (
  rate(http_requests_total{job="app-http"}[5m])
)

# 5xx RPS by route and method.
sum by (service, route, method) (
  rate(http_requests_total{
    job="app-http",status=~"5.."
  }[5m])
)

# 4xx RPS by service.
sum by (service) (
  rate(http_requests_total{
    job="app-http",status=~"4.."
  }[5m])
)
~~~

The `status` label in these examples holds 3-digit HTTP code strings. If an exporter only provides `status_class="5xx"` or `code="500"`, adjust the selector accordingly. Do not assume 4xx is always a client bug: 400/404 may come from client requests, while 429s are still an important signal for capacity/rate limiting.

### 6.2. Error ratio is total errors/s divided by total requests/s

~~~promql
# 5xx ratio by service, fraction 0–1.
sum by (service) (
  rate(http_requests_total{job="app-http",status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Error ratio by `service,route,method`:

~~~promql
sum by (service, route, method) (
  rate(http_requests_total{job="app-http",status=~"5.."}[5m])
)
/
sum by (service, route, method) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Both sides must share the **same service/route/method/source scope and the same time window**. Since Counter labels differ on `status`, you must drop `status` from the aggregation label set before dividing.

**Do not average per-instance 5xx ratios when you want the ratio across all requests.** An instance handling 2 RPS and an instance handling 200 RPS do not have equal weight to users. Calculating **`sum(error RPS)/sum(total RPS)`** gives the true request-weighted ratio.

### 6.3. Converting to percentages without double-multiplying

PromQL typically returns `0.025` for **2.5%**. Grafana has a **Percent (0.0–1.0)** unit that displays 2.5%; if your query already multiplies by 100, select the unit corresponding to 0–100 values. Multiplying by 100 and then selecting the fractional percent unit easily causes the dashboard to display 250%.

### 6.4. When there are no 5xx series

Some clients only initialize the Counter label combination `status="500"` after the first error occurs. If the system has traffic but has never recorded a 5xx, the numerator of the division can be **empty**, making the ratio empty instead of 0.

One approach to zero-fill **for services that already have a total request rate**:

~~~promql
(
  sum by (service) (
    rate(http_requests_total{job="app-http",status=~"5.."}[5m])
  )
  or on (service)
  (
    0 * sum by (service) (
      rate(http_requests_total{job="app-http"}[5m])
    )
  )
)
/
sum by (service) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Explanation:

- If 5xx series exist, use the real numerator.
- If the numerator is absent while the denominator service exists, create a zero numerator element for that service.
- If the **denominator is also absent** (e.g., missing metrics), the expression remains empty and does not fabricate a fake service.
- If the denominator is present and equals **0**, `0/0` returns `NaN`, not 0% errors.

**Note:** the denominator may still have older samples inside the window even while scraping is failing. Monitor `up`/completeness independently and consider adding a minimum traffic threshold for alerting.

## 7. Comparing Rate Against Total Requests Over an Interval

### 7.1. rate(), increase(), and irate()

~~~promql
# Average RPS over a 5m window.
sum by (service) (
  rate(http_requests_total[5m])
)

# Estimated total request increase over 1 hour.
sum by (service) (
  increase(http_requests_total[1h])
)

# RPS based on the two most recent samples; noisy.
sum by (service) (
  irate(http_requests_total[2m])
)
~~~

| Function | Output unit | Characteristics |
| --- | --- | --- |
| `rate(counter[W])` | requests/second | Per-second average, handles Counter resets, extrapolates to window boundaries |
| `increase(counter[W])` | requests increased in `W` | Estimated increase, may be non-integer due to extrapolation |
| `irate(counter[W])` | requests/second | Near-instantaneous rate from the last two samples, sensitive to spikes |

For operational dashboards, `rate(...[5m])` usually balances noise and detection speed. `irate()` can be useful for exploratory graphs of very fast changes, but you should not automatically replace every `rate()` in alerts with it; using only the last two samples easily causes rules to flap.

### 7.2. Why overly short windows return empty queries

Suppose the scrape interval is `S=15s`. A range selector `[15s]` may contain **only one sample** because the selected interval is `(t-15s,t]`. `rate()` needs at least **two suitable samples** to compute, so it may return no series.

~~~promql
# Likely to lack samples with a 15s scrape interval.
rate(http_requests_total[15s])

# More samples when scraping is steady.
rate(http_requests_total[1m])

# Generally more stable for aggregated charts.
rate(http_requests_total[5m])
~~~

A good starting point is a window around **4× the scrape interval**, then tune for traffic and SLO needs. This is a practical rule of thumb, **not a guarantee** of sufficient samples when targets go stale, scrapes are missed, or an exporter just started.

### 7.3. Graph step is not the scrape interval

A range query in Grafana with `step=30s` and PromQL `rate(...[5m])`:

- **Scrape interval** determines when Prometheus collects a new Counter sample.
- **Range selector `[5m]`** determines how much history `rate()` reads at each evaluation.
- **Graph step 30s** determines that the expression is evaluated once every 30 seconds to plot results.

Reducing `step` from 30s to 5s **does not make the exporter produce more data**. With many series, it also significantly increases evaluations and returned points.

### 7.4. Grafana $__rate_interval

In a Grafana panel using a Prometheus data source:

~~~promql
sum by (service, route, method) (
  rate(http_requests_total{job="app-http"}[$__rate_interval])
)
~~~

`$__rate_interval` is a **Grafana template variable**, computed from panel resolution and the scrape interval configured in Grafana. It helps prevent overly short rate windows across zoom levels.

In recording/alerting rules executed directly by Prometheus, **do not use `$__rate_interval`**; use fixed durations like `[5m]`.

## 8. Service Discovery, Relabeling, and Reliable Labels

### 8.1. Distinguishing application labels from target labels

A metric may be exposed by an application **without `service`/`environment`**:

~~~text
http_requests_total{route="/api/checkout",method="POST",status="200"} 350
~~~

Prometheus can add:

~~~text
job="app-http"
instance="api-a:8000"
service="checkout"
environment="prod"
~~~

via target scrape configuration. Only then does `sum by(service,route,method)` have the `service` dimension to aggregate on.

Example static target configuration:

~~~yaml
scrape_configs:
  - job_name: app-http
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          service: checkout
          environment: prod

      - targets: ["catalog-a:8000"]
        labels:
          service: catalog
          environment: prod
~~~

In Kubernetes, DNS/service discovery and `relabel_configs` replace static targets; the principle remains **deriving grouping labels from controlled metadata**. If `service` is inconsistently emitted by applications and `honor_labels` changes precedence, a service can be split or merged incorrectly; standardize the label source.

### 8.2. Checking for missing labels after discovery/relabeling

~~~promql
# Inspect managed targets.
up{job="app-http"}

# Set of services with request count metrics at query time.
count by (service) (
  http_requests_total{job="app-http"}
)

# Check for missing service labels via selector.
http_requests_total{job="app-http",service=""}
~~~

In PromQL, the matcher `service=""` also matches series **that lack the `service` label**, making it useful for finding missing labels, though you should distinguish that from an actual empty-string label. If `service` from target metadata is inaccurate, fix discovery/relabeling or instrumentation—**do not infer `service` from `route` with speculative regexes**.

### 8.3. Target relabeling vs. metric relabeling

- `relabel_configs` processes **target labels** before scraping; it can modify `job`/`instance` or drop targets from the scrape list.
- `metric_relabel_configs` processes individual samples after scraping; it can drop or modify ingested labels/series.
- If a job is dropped during target discovery, its `up` series may **not exist**.
- If the HTTP Counter is dropped during metric relabeling, `up=1` can still exist while `http_requests_total` **has no data**.

This is why you should check `/targets`, `up`, raw exposition, and labels before concluding "the service has 0 RPS".

## 9. Load Distribution by Instance: Finding Imbalances

### 9.1. Inspecting RPS per instance

~~~promql
sum by (service, instance) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

From there, check the share of traffic each instance handles relative to the whole service:

~~~promql
sum by (service, instance) (
  rate(http_requests_total{job="app-http"}[5m])
)
/
on (service) group_left
sum by (service) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

The numerator has `(service,instance)` and the denominator has `service`; `on(service) group_left` allows multiple instances to match a single service total. The result is a **0–1 fraction** per instance.

**Unlike error ratios:** here `group_left` is used intentionally because we want to **divide the service total back across each instance**. Do not use it to patch a broken query where both sides were aggregated inconsistently.

### 9.2. Breaking down traffic by route and instance

~~~promql
sum by (service, route, instance) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

If one replica receives most checkout POSTs while GET orders are evenly distributed, routing, load balancing, or affinity may be distributing traffic differently. Check sticky sessions, proxy retries, caching, connection reuse, request routing policies, and load balancers before concluding an instance is overloaded.

### 9.3. RPS per instance does not automatically reflect capacity

Two instances can both handle 100 RPS yet differ in CPU, GC, DB connections, or request complexity. A 300 ms POST does not equal a 5 ms cached GET in resource cost. To evaluate saturation, pair RPS with:

- HTTP p95 latency from a histogram.
- CPU, memory, GC, Tomcat worker/async executor, or queue metrics.
- HikariCP active/idle/pending and DB query latency.
- HTTP 5xx, timeouts, circuit breakers, and downstream errors.

RPS measures **incoming/recorded work**, not concurrent in-flight requests or maximum throughput capacity directly.

## 10. Top Routes, Ranking, and Per-Route Traffic Share

### 10.1. Top 5 routes by RPS

~~~promql
topk(
  5,
  sum by (service, route) (
    rate(http_requests_total{job="app-http"}[5m])
  )
)
~~~

This query returns the **five elements with the highest RPS** across the entire selected `(service,route)` set. If you want the top 5 routes **per service**, add the appropriate grouping modifier and verify PromQL syntax for your version:

~~~promql
topk by (service) (
  5,
  sum by (service, route) (
    rate(http_requests_total{job="app-http"}[5m])
  )
)
~~~

`topk by(service)` ranks within each service group. Note that in **range queries**, which routes make the top list can change over time, so Grafana may plot the **union of routes that appeared in the top N at different timestamps**; do not assume there will always be exactly 5 lines across the whole graph.

### 10.2. Percentage of service RPS per route

~~~promql
sum by (service, route) (
  rate(http_requests_total{job="app-http"}[5m])
)
/
on (service) group_left
sum by (service) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

Prerequisites: both sides use the **same source, label scope, and window**, and the service denominator has a positive rate. This expression returns each route's share of traffic, not the route's error ratio. If a route is instrumented across multiple endpoints or proxy layers, check to avoid double-counting.

### 10.3. Top methods by service

~~~promql
topk by (service) (
  3,
  sum by (service, method) (
    rate(http_requests_total{job="app-http"}[5m])
  )
)
~~~

Normally the method set has few values (GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS), so ranking top methods is compact. However, if instrumentation populates `method` from unvalidated input, cardinality can grow abnormally; restrict labels to standard HTTP methods.

## 11. Zero, No Data, Target DOWN, and Missing Labels

### 11.1. Four situations that look like "0 RPS"

| Symptom | Possible cause | Proper interpretation |
| --- | --- | --- |
| `rate(counter[5m]) = 0` and series has enough samples | Counter did not increase during the window | Data exists; estimated request rate is 0 |
| `rate(counter[5m])` returns empty vector | Series absent or fewer than ≥2 samples in range | **No result**; cannot assert RPS is 0 |
| `up{job="app-http"} = 0` | Scrape failed for a still-managed target | Does not prove the application is receiving no requests |
| `up{job="app-http"}` is empty | Target unmanaged, dropped, or no recent sample | Do not assume target DOWN equals 0 |

In particular, when an exporter stops running, the application may **still be serving requests** while Prometheus receives no metrics. If a dashboard fills every gap with 0, viewers can easily mistake it for "no traffic".

### 11.2. Inspecting raw metrics and sample age

~~~promql
# Target scrape success.
up{job="app-http"}

# Raw request Counter per instance.
http_requests_total{job="app-http"}

# Count samples per Counter series over 5 minutes.
count_over_time(http_requests_total{job="app-http"}[5m])

# Age of the most recent up sample.
time() - timestamp(up{job="app-http"})
~~~

`count_over_time` counts **samples inside the window**, not requests. `time() - timestamp(up)` uses timestamps relative to query evaluation time; it can help detect stale samples, though staleness and lookback behavior must be considered.

### 11.3. Counter resets, deployments, and series loss

When an application restarts, its Counter resets; `rate()` normally handles detectable resets within the range. However, when a replica **disappears** or a label changes (such as a pod UID), the service aggregate can drop due to missing contributions. That does not necessarily mean system-wide traffic fell—new targets may not yet have enough scrapes.

When traffic drops sharply after a rollout, check:

1. `up` and expected vs. actual target counts.
2. Labels `job`, `service`, `route`, `method` before/after deployment.
3. Whether `[W]` has enough samples for new replicas yet.
4. Scrape errors, metric relabeling, target relabeling, and service discovery.
5. Gateway-side traffic for cross-checking when application-side metrics are lost.

### 11.4. Should you use or vector(0)?

~~~promql
# Not a general-purpose zero-fill per service.
http_requests_total{job="app-http"} or vector(0)
~~~

`vector(0)` produces a single **unlabeled** element, which can add an anonymous 0 row instead of filling each `service`. Nor does it prove the exporter is still running. Only zero-fill when you have a **presence baseline** and understand the semantics of "no events"; never hide a failed scrape.

## 12. From RPS to Latency, Concurrency, and Capacity

### 12.1. Reading latency alongside throughput

High RPS alone does not prove a bottleneck. When an HTTP Timer/Histogram metric has classic buckets:

~~~promql
# RPS from Timer count.
sum by (service) (
  rate(http_server_requests_seconds_count[5m])
)

# p95 HTTP latency, seconds.
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

If histogram buckets are not enabled, `_count` may exist while `_bucket` does not. Do not derive p95 from `_sum/_count`: that is the mean, not a percentile.

### 12.2. Little's Law: approximating concurrency from RPS

In a relatively stable system with consistent measurement scope and few drops/errors, Little's Law states:

\[
L=\lambda \times W,
\]

where `L` is the average number of requests inside the system, `λ` is throughput in requests/second, and `W` is time spent in the system in seconds.

For example, `λ=100 RPS` and `W=0.2s` yields average concurrency near `20 requests`, **provided** population and steady-state assumptions hold. This is an approximation and **does not replace** busy worker, inflight request, or queue depth metrics; with retries, timeouts, asynchronous processing, or rapidly changing traffic, the calculation is easily misinterpreted.

### 12.3. Reading incoming RPS against processing capacity

If RPS rises while p95 and 5xx stay flat, the system likely still has headroom. If RPS stays flat while p95 and queues climb, the bottleneck may be downstream/DB or CPU/threads. If RPS drops while 5xx and pending requests climb, the system may be **failing to complete** requests as fast as before.

Therefore, an operational dashboard should pair **traffic, errors, latency, and saturation** rather than showing only an RPS panel.

## 13. Recording Rules: Building Reusable RPS Measures

### 13.1. Service-level rules

~~~yaml
groups:
  - name: app-traffic
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="app-http"}[5m])
          )

      - record: service_route_method:http_requests:rate5m
        expr: |
          sum by (service, environment, route, method) (
            rate(http_requests_total{job="app-http"}[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              job="app-http",status=~"5.."
            }[5m])
          )
~~~

These rules evaluate roughly every `30s` per `interval`, while `[5m]` remains the window used to compute the rate. Rule cadence does not cause exporters to be scraped more frequently.

Querying from the recorded series:

~~~promql
service:http_requests:rate5m

service_route_method:http_requests:rate5m

service:http_5xx:rate5m
/
service:http_requests:rate5m
~~~

The final query uses default vector matching because both recorded metrics share the `(service,environment)` label set. If there are no 5xx series, the ratio may be empty; refer to section 6 for conditional fallback.

### 13.2. Cardinality considerations when recording multiple dimensions

Recording `service_route_method:http_requests:rate5m` preserves three dimensions and can generate many output series if routes are not normalized. Do not create recording rules for every `service,route,method,status,instance,pod_uid` combination unless there is a clear need and TSDB budget.

Conversely, recording too aggressively down to just `service` loses the ability to investigate route/method/instance from **that recorded metric itself**. Raw metrics can still be used for drill-down while retention lasts.

## 14. Traffic Alerts: Spikes, Drops, and Lost Observability

### 14.1. Absolute RPS alert for a route

~~~yaml
groups:
  - name: app-traffic-alerts
    rules:
      - alert: CheckoutRouteHighTraffic
        expr: |
          sum by (service, route, method) (
            rate(http_requests_total{
              job="app-http",
              service="checkout",
              route="/api/checkout",
              method="POST"
            }[5m])
          ) > 500
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High POST RPS on {{ $labels.route }}"
          description: "Check gateway limits, latency, 5xx, and capacity."
~~~

The `500 RPS` threshold is only an **example**; for a service normally seeing 5 RPS or 50,000 RPS, this threshold would make no sense. Base alerts on actual SLOs/normal load/capacity and avoid thousands of per-route alerts without sound routing/grouping.

### 14.2. Alert when traffic drops while targets remain UP

~~~yaml
groups:
  - name: app-traffic-presence
    rules:
      - alert: CheckoutTrafficVeryLow
        expr: |
          (
            sum by (service) (
              rate(http_requests_total{
                job="app-http",service="checkout"
              }[5m])
            ) < 0.1
          )
          and on (service)
          (
            sum by (service) (
              up{job="app-http",service="checkout"} == 1
            ) > 0
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout traffic near zero despite UP scrape targets"
~~~

This rule is only suitable when **the service is expected to always have traffic**. If traffic follows business hours or scheduled batches, "near 0" can be normal. Moreover, `up=1` only proves the metrics endpoint scraped successfully, not that business routes are healthy.

### 14.3. Missing metrics alerts must be independent

~~~yaml
groups:
  - name: app-metrics-presence
    rules:
      - alert: AppScrapeFailed
        expr: up{job="app-http"} == 0
        for: 2m
        labels:
          severity: warning

      - alert: AppJobMissing
        expr: absent(up{job="app-http"})
        for: 5m
        labels:
          severity: critical
~~~

`up == 0` detects targets that are **still managed** but failing scrapes; `absent(up{job="app-http"})` detects when no `up` series remain for the job. They **do not** detect losing one of ten replicas while other replicas continue to be scraped; you need an independent inventory/expected target count if that is an operational SLO.

If Prometheus itself stops, it cannot send alerts from its own rules; external monitoring or HA is required.

## 15. Docker Compose Lab: Three Exporters, Two Services, Multiple Routes/Methods

The lab below uses **synthetic Counters** and does not serve real business HTTP requests. Each exporter increments Counters on a fixed profile every 5 seconds. Prometheus scrapes over the Docker Compose network; learners compute RPS across dimensions and verify arithmetically.

Create the files **in a dedicated lab directory**; do not write extra files into the Markdown module tree.

### 15.1. Expected data

Every 5-second tick, the profiles increment Counters by:

| Exporter | Service | Route | Method | Status | Events/tick |
| --- | --- | --- | --- | --- | ---: |
| `checkout-a` | checkout | `/api/orders/{id}` | GET | 200 | 40 |
| `checkout-a` | checkout | `/api/checkout` | POST | 200 | 10 |
| `checkout-a` | checkout | `/api/checkout` | POST | 500 | 2 |
| `checkout-b` | checkout | `/api/orders/{id}` | GET | 200 | 60 |
| `checkout-b` | checkout | `/api/checkout` | POST | 200 | 20 |
| `checkout-b` | checkout | `/api/checkout` | POST | 500 | 5 |
| `catalog-a` | catalog | `/api/products/{id}` | GET | 200 | 25 |
| `catalog-a` | catalog | `/api/products/{id}` | POST | 201 | 3 |
| `catalog-a` | catalog | `/api/search` | GET | 200 | 10 |

With an ideal 5-second increment period:

~~~text
checkout-a: 52 events/tick → 10.4 RPS
checkout-b: 85 events/tick → 17.0 RPS
checkout:   137 events/tick → 27.4 RPS
catalog:     38 events/tick → 7.6 RPS
whole lab:  175 events/tick → 35.0 RPS
~~~

Inside checkout: GET orders `(40+60)/5 = 20 RPS`, POST checkout `(10+2+20+5)/5 = 7.4 RPS`, 5xx `(2+5)/5 = 1.4 RPS`. Checkout error ratio is approximately `7/137 = 5.11%`. These are **arithmetic expectations**, not a guarantee that `rate()` values match to every decimal when scrape jitter is present.

### 15.2. File `app.py`

~~~python
import os
import time
from prometheus_client import Counter, start_http_server

PROFILE = os.getenv("PROFILE", "checkout-a")

PROFILES = {
    "checkout-a": [
        ("/api/orders/{id}", "GET", "200", 40),
        ("/api/checkout", "POST", "200", 10),
        ("/api/checkout", "POST", "500", 2),
    ],
    "checkout-b": [
        ("/api/orders/{id}", "GET", "200", 60),
        ("/api/checkout", "POST", "200", 20),
        ("/api/checkout", "POST", "500", 5),
    ],
    "catalog-a": [
        ("/api/products/{id}", "GET", "200", 25),
        ("/api/products/{id}", "POST", "201", 3),
        ("/api/search", "GET", "200", 10),
    ],
}

if PROFILE not in PROFILES:
    raise ValueError(f"Unknown PROFILE: {PROFILE}")

requests = Counter(
    "demo_http_requests",
    "Synthetic HTTP request count for PromQL grouping lab.",
    ["route", "method", "status"],
)

# Initialize a small, known label set upfront.
samples = [
    (requests.labels(route=route, method=method, status=status), count)
    for route, method, status, count in PROFILES[PROFILE]
]

start_http_server(8000, addr="0.0.0.0")

while True:
    for metric, count in samples:
        metric.inc(count)
    time.sleep(5)
~~~

The Counter name exposed to Prometheus is `demo_http_requests_total`. The code uses route templates with **finite** values; it does not create labels from real IDs or raw URLs. The `/metrics` endpoint is served by `start_http_server`; there are no real HTTP business routes in this lab.

### 15.3. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: app-http
    metrics_path: /metrics
    static_configs:
      - targets: ["checkout-a:8000", "checkout-b:8000"]
        labels:
          service: checkout
          environment: lab

      - targets: ["catalog-a:8000"]
        labels:
          service: catalog
          environment: lab
~~~

The two checkout exporters share `service="checkout"` but have **different `instance` labels**, assigned by Prometheus from the target address. The catalog exporter has `service="catalog"`. This creates enough labels for `sum by(service,route,method)` to work.

### 15.4. File `compose.yaml`

~~~yaml
services:
  checkout-a:
    image: python:3.12-slim
    environment:
      PROFILE: checkout-a
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  checkout-b:
    image: python:3.12-slim
    environment:
      PROFILE: checkout-b
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  catalog-a:
    image: python:3.12-slim
    environment:
      PROFILE: catalog-a
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - checkout-a
      - checkout-b
      - catalog-a

volumes:
  prometheus-data:
~~~

The exporters **do not publish ports to the host**; Prometheus scrapes them over the Compose network. Port 9090 is bound only to `127.0.0.1` on the lab machine. For learning purposes, Compose installs `prometheus-client` at container startup; production should pin dependency versions/image digests and prebuild images, restrict permissions, and secure network/TLS/auth.

### 15.5. Running and verifying the source

Inside the lab directory:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 checkout-a
docker compose logs --tail=30 checkout-b
docker compose logs --tail=30 catalog-a

docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Open:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/
~~~

Verify:

~~~promql
up{job="app-http"}

demo_http_requests_total{job="app-http"}

count by (service, instance) (
  demo_http_requests_total{job="app-http"}
)
~~~

Each exporter may take a moment to start after installing the package; wait for subsequent scrapes and check logs if a target is not yet UP. `count by(service,instance)` counts **the number of series corresponding to route/method/status label combinations**, not RPS.

### 15.6. Exercise A — RPS by service

~~~promql
sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Expected near:

~~~text
checkout  27.4 RPS
catalog    7.6 RPS
~~~

Lab total:

~~~promql
sum(rate(demo_http_requests_total{job="app-http"}[1m]))
~~~

Expected around **35 RPS**. If the query is empty right after starting, at least two samples per series are needed in the window; use `[5m]` or wait for scrapes to stabilize in the lab.

### 15.7. Exercise B — RPS by service, route, and method

~~~promql
sum by (service, route, method) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Expected near:

~~~text
checkout /api/orders/{id}    GET    20.0 RPS
checkout /api/checkout       POST    7.4 RPS
catalog  /api/products/{id}  GET     5.0 RPS
catalog  /api/products/{id}  POST    0.6 RPS
catalog  /api/search         GET     2.0 RPS
~~~

Compare:

~~~promql
# Collapse method, keep route.
sum by (service, route) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)

# Collapse route, keep method.
sum by (service, method) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

The two expressions answer different questions. Dropping `route` sums requests across all routes sharing the same method within a service. Dropping `method` sums GET/POST for a given route.

### 15.8. Exercise C — 5xx RPS and error ratio

~~~promql
sum by (service) (
  rate(demo_http_requests_total{job="app-http",status=~"5.."}[1m])
)

sum by (service) (
  rate(demo_http_requests_total{job="app-http",status=~"5.."}[1m])
)
/
sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Expected: checkout 5xx around **1.4 RPS**, error ratio around **0.0511 = 5.11%**. Catalog has no 5xx Counter in the lab; therefore the direct error ratio query **does not return a catalog row**, rather than returning 0.

Try the conditional numerator fallback:

~~~promql
(
  sum by (service) (
    rate(demo_http_requests_total{job="app-http",status=~"5.."}[1m])
  )
  or on (service)
  (
    0 * sum by (service) (
      rate(demo_http_requests_total{job="app-http"}[1m])
    )
  )
)
/
sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

When catalog has traffic and no 5xx, catalog appears with a **ratio of 0**. Do not apply this technique to mask a down scraper; always inspect `up`.

### 15.9. Exercise D — Share of an instance within a service

~~~promql
sum by (service, instance) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
/
on (service) group_left
sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Expected: `checkout-a` accounts for roughly `52/137 ≈ 37.96%`, `checkout-b` roughly `85/137 ≈ 62.04%`; `catalog-a` accounts for 100% of catalog since it has only one instance. Discuss whether balancing should be based on raw request count or per-route processing cost.

### 15.10. Exercise E — Top routes

~~~promql
topk(
  3,
  sum by (service, route) (
    rate(demo_http_requests_total{job="app-http"}[1m])
  )
)
~~~

Inspect the top three service/route combinations by RPS across the whole lab. Next, try:

~~~promql
topk by (service) (
  2,
  sum by (service, route) (
    rate(demo_http_requests_total{job="app-http"}[1m])
  )
)
~~~

The second expression selects up to two routes **within each service** at each evaluation timestamp. In a Graph range query, the routes entering the top list can change over time.

### 15.11. Exercise F — Stopping or restarting an exporter

Try this in an **isolated lab environment**:

~~~bash
docker compose stop checkout-b
~~~

Check:

~~~promql
up{job="app-http"}

sum by (service, instance) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)

sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[5m])
)
~~~

While the target is stopped, `up{instance="checkout-b:8000"}` becomes **0**. That exporter's Counter series become stale; depending on the window, older samples may still influence range functions briefly before aging out of the range. **Do not** treat an RPS drop in metrics as proof that actual business traffic dropped by the same proportion.

Restart:

~~~bash
docker compose start checkout-b
~~~

Synthetic Counters reinitialize from 0, creating a normal reset. `rate()` computed per Counter handles the reset, though immediately after restart there may not yet be enough samples for a stable result.

### 15.12. Ending the lab

~~~bash
docker compose down
~~~

This command does not delete the named volume `prometheus-data` by default; TSDB history may persist on the next run. If you need to reset the lab, consider data-loss risks before removing volumes.

## 16. Designing a Grafana Dashboard for On-Call Operators

| Panel | Sample PromQL | Role |
| --- | --- | --- |
| Service RPS | `sum by(service)(rate(http_requests_total[5m]))` | Total traffic by service |
| Route RPS | `sum by(service,route)(rate(http_requests_total[5m]))` | Which route increased in load |
| Route + method RPS | `sum by(service,route,method)(rate(http_requests_total[5m]))` | Distinguish GET/POST/PUT on the same route |
| Top 10 routes | `topk(10,sum by(service,route)(rate(http_requests_total[5m])))` | Focus on the highest-traffic groups |
| Status RPS | `sum by(service,status)(rate(http_requests_total[5m]))` | Separate 2xx/4xx/5xx |
| 5xx RPS | `sum by(service)(rate(http_requests_total{status=~"5.."}[5m]))` | Absolute error frequency |
| Error ratio | `sum(rate(5xx))/sum(rate(total))` with aligned scope | Error rate relative to total traffic |
| RPS per instance | `sum by(service,instance)(rate(http_requests_total[5m]))` | Load imbalance |
| Target scrape health | `up{job="app-http"}` | Cross-check scrape loss/missing data |
| HTTP p95 | `histogram_quantile(0.95,sum by(service,le)(rate(..._bucket[5m])))` | Read latency alongside traffic |

In the table, `rate(5xx)`, `rate(total)`, and `..._bucket` are **descriptive shorthand**, not copy-pasteable queries. In a real dashboard, use the full expressions from section 6 and metric names verified at the source.

### 16.1. Dashboard variables

You can create `environment`, `service`, `route`, and `method` dropdowns from finite labels, constraining panel queries:

~~~promql
sum by (service, route, method) (
  rate(http_requests_total{
    job="app-http",
    environment=~"$environment",
    service=~"$service",
    method=~"$method"
  }[$__rate_interval])
)
~~~

This example uses multi-value Grafana variables in regex form. **The variables `$environment`, `$service`, `$method`, and `$__rate_interval` are substituted only by Grafana** and are not standalone PromQL syntax in the Prometheus UI.

In real dashboards, follow Grafana's variable interpolation/escaping guidance and inspect with Query Inspector, avoiding overly broad regexes or untrusted label values.

### 16.2. Choosing units and legends

- RPS: **requests/second**.
- `increase(counter[1h])`: **requests**.
- Error ratio in `0–1` form: **percent fraction**.
- Histogram latency: **seconds/milliseconds** matching the source.
- Legend: `{{service}} · {{method}} {{route}}` (common Grafana placeholder syntax); never display raw user identifiers.

When viewing a 30-day dashboard with thousands of service/route/method series, increase `step` appropriately and use recording rules to avoid heavy queries; do not confuse panel pixel width with the number of scraped samples.

## 17. Cardinality, TSDB Cost, and Label Safety

### 17.1. Series count grows as the product of dimensions

Suppose you have 20 services, 10 instances per service, 30 route templates, 5 HTTP methods, and 5 status classes:

\[
20 \times 10 \times 30 \times 5 \times 5
=150{,}000\ \text{series}
\]

for the request Counter metric alone if **every combination** is emitted. With a 15-second scrape interval, ingestion is roughly:

\[
150{,}000 \times \frac{60}{15}
=600{,}000\ \text{samples/minute}
\]

before accounting for other metrics, index/head overhead, histogram buckets, series churn, and replication. This is a **theoretical estimate**; actual numbers depend on which label combinations occur.

Note that `sum by(service)` may return only 20 output series, but **it does not delete the 150,000 raw series already ingested** into the TSDB. Reduce cardinality via instrumentation/label design and collection configuration where appropriate.

### 17.2. Route templates are a critical cardinality boundary

**Do not** attach:

~~~text
route="/api/orders/891723"
route="/api/orders/891724"
route="/api/orders/891725"
~~~

for each order ID. Use:

~~~text
route="/api/orders/{id}"
~~~

Emails, session IDs, request IDs, user IDs, tokens, raw query strings, SQL text, or exception messages should likewise never become request Counter labels: they both explode series counts and leak data through the Prometheus API, Grafana, and alert annotations.

### 17.3. Practical deployment rules

1. Use only a valid set of HTTP methods.
2. Map unmatched routes into finite groups such as `UNKNOWN` or `NOT_FOUND` per framework conventions; **never put raw paths into labels**.
3. Standardize whether `status` is a 3-digit code or `status_class` and use it consistently; avoid emitting both on every metric unnecessarily.
4. Attach `service`/`environment` from trusted metadata consistently through discovery.
5. Filter `job`/`environment` before aggregating; do not scan the whole TSDB when investigating one service.
6. Monitor `prometheus_tsdb_head_series` and scrape sample counts before/after instrumentation changes.
7. Keep only the dimensions operators need in recording rules; do not copy every raw label into recording rules.
8. Protect `/metrics`, the Prometheus API, and Grafana with appropriate network policies, access controls, and TLS/auth; label data can expose topology and business details.

## 18. Troubleshooting: When RPS by Service/Route/Method Is Wrong

| Symptom | Common cause | Verification |
| --- | --- | --- |
| RPS empty right after restart | `rate[W]` lacks ≥2 samples | `count_over_time`, startup timestamp, widen W |
| `up=1` but request Counter missing | Meter not yet initialized, different metric name, `metric_relabel` drop | Raw `/metrics`, Prometheus Table, config |
| Query `by(route)` yields only empty labels | Metric uses `uri`/`handler` instead of `route` | Inspect actual labels; standardize dashboard |
| Service RPS mixes prod and staging | `environment` dropped in aggregation | Keep `by(service,environment)` or filter env |
| Sudden RPS spike after deployment | Reset misattributed or new instrumentation added | `resets()`, inspect `sum(rate())`, rollout |
| RPS drops when a replica dies | Source metrics missing from replica, stale target | `up`, expected targets, and gateway RPS |
| RPS much higher than access logs | Counting retries, duplicate instrumentation, summing multiple sources | Pick source-of-truth, compare proxy/app |
| Series count grows for route RPS | Raw path contains IDs, dynamic route labels | Switch to route templates, check cardinality |
| POST method does not appear | No POST events yet or label is `http_method` | Query raw Counter, inspect actual labels |
| Error query uses wrong `status` label | Exporter uses `code`/`response_code` | Inspect raw labels, adjust selector |
| `count(rate(...))` returns 100 for 2 instances | Counting label combinations | Use `sum(rate(...))` for RPS; `count(up)` for present targets |
| Error ratio empty when no errors | No 5xx Counter series exists yet | Conditionally zero-fill numerator from denominator |
| Error ratio is NaN or +Inf | Denominator is 0 | Check total RPS and traffic guard |
| One method shows 100% despite multiple routes | Aggregation/matching accidentally dropped labels | Compare `by(service,route,method)` and raw query |
| Topk shows more than 5 lines in Graph | Top 5 set changes at each evaluation step | Account for temporal topk or use instant ranking |
| Grafana shows No data while Prometheus has results | Wrong data source, variables, time range, or step | Query Inspector, Prometheus Table |
| Cardinality jumped after adding status/route | Label combinations multiplied | `prometheus_tsdb_head_series`, sample ingestion |
| "Traffic low" alert does not fire when job vanishes | Ratio/rate query empty, no alert vector | `up == 0`, `absent(up)`, expected inventory |

### 18.1. Eight-step runbook

1. **Check the measurement source:** is it the right Counter or Timer `_count` for HTTP server requests?
2. **Verify labels:** what are the actual names and values of `service`, `route/uri`, `method`, `status/code`, and `environment`?
3. **Check scraping:** `/targets`, `up`, last error, service discovery/relabeling, and metric relabeling.
4. **Check timing:** scrape interval, window `[W]`, sample count, and Counter resets.
5. **Compute per-series rate:** run `rate(counter[5m])` without aggregation to inspect per-instance output.
6. **Aggregate step-by-step:** `sum by(service)` → `sum by(service,route)` → `sum by(service,route,method)`, cross-checking totals across dimensions.
7. **Separate statuses:** compare 5xx RPS, total RPS, and error ratio; distinguish zero, empty vector, and missing target.
8. **Check presentation/cost:** Grafana variables, query step, recording rules, cardinality, data source, and alerts.

Do not solve every No data case with `or vector(0)`. Find the **first stage** where data diverges from expectations.

## 19. Self-Check Questions and Exercises

1. Why is raw `http_requests_total` not RPS?
2. Distinguish `rate(counter[5m])`, `increase(counter[1h])`, and `irate(counter[2m])`.
3. Why must `rate()` be applied to each Counter series before `sum()` when there are multiple replicas?
4. Write an RPS query grouped by `service` and `environment`.
5. Write an RPS query grouped by `service,route,method` for production only.
6. If an application uses Spring Boot HTTP Timer, what are the typical metric and route label names?
7. When both `route="/orders/123"` and `route="/orders/124"` emit metrics, what risk arises? How do you fix it?
8. Why do `sum by(service,route)` and `sum by(service,route,method)` answer two different questions?
9. How do you count 5xx requests/second by `service,route,method`?
10. Why can't `count(rate(...))` be used to measure total requests?
11. Write a service-wide 5xx ratio expression avoiding averaging per-instance ratios.
12. Why can the ratio be empty if no Counter series carries `status="500"`?
13. When can a service have `up=0` yet still handle real traffic?
14. If `up` for an entire job is empty, does that mean real RPS is 0?
15. What problem does a `[15s]` window have with `rate()` under a 15s scrape interval?
16. Why does lowering Grafana's Graph step not make raw scrape data denser?
17. Write a query calculating each instance's RPS share of the service total; explain `group_left`.
18. Write queries for the top 5 routes system-wide and the top 3 routes per service.
19. In the lab, calculate RPS for `checkout-a`, `checkout-b`, `catalog-a`, and the entire system.
20. In the lab, calculate checkout POST RPS and the checkout 5xx ratio.
21. Why might `catalog` in the lab not appear in the 5xx ratio query while still having traffic?
22. When an exporter stops, why is an RPS drop in Prometheus insufficient to prove business traffic dropped?
23. Distinguish metric ingestion from ingress, application, and client-side: what can be double-counted?
24. Name four panels that should sit alongside service RPS to determine whether a system is saturated.
25. Calculate the theoretical series count for 20 services × 10 instances × 30 routes × 5 methods × 5 status classes.
26. Design a low-traffic alert for a 24/7 service alongside a separate scrape-failure alert.

**Suggested answers:**

- (1) A Counter is a cumulative total; RPS is an estimated per-second derivative. (2) Average RPS / estimated increase / rate from the last two samples.
- (3) To handle per-series resets properly. (4) `sum by(service,environment)(rate(counter[5m]))`. (5) Also keep `route,method` and filter `environment="prod"`.
- (6) `http_server_requests_seconds_count`, `uri`. (7) Cardinality explosion and ID exposure; use route templates.
- (8) One sums methods per route, the other keeps each method separate. (9) `sum by(service,route,method)(rate(counter{status=~"5.."}[5m]))`. (10) `count` counts series.
- (11) `sum(rate(5xx))/sum(rate(all))` with matching labels and time window. (12) Numerator has no series to match. (13) Exporter/network issue while business app still runs. (14) No, targets may simply be unmanaged.
- (15) Usually lacks two samples. (16) Step is query evaluation cadence, not scraping. (17) Per-instance rate divided with `on(service) group_left` by service rate.
- (18) `topk(5,sum by(service,route)(rate(...)))` and `topk by(service)(3,sum by(service,route)(rate(...)))`.
- (19) `10.4`, `17.0`, `7.6`, total `35 RPS`. (20) `7.4 POST RPS`; `7/137 ≈ 5.11%`. (21) No 5xx label combination exists yet, so numerator is empty.
- (22) Series may be stale/unscraped while gateway still sees traffic. (23) Same request observed at multiple tiers or retries. (24) Latency p95, 5xx ratio, CPU/threads, DB/queue saturation.
- (25) `150,000 series` if all combinations occur. (26) Low rate conditioned on active scrape; separate `up==0`/`absent(up)` and inventory checks.

## 20. Pre-Production Query Deployment Checklist

- [ ] Identified whether the metric counts **HTTP server requests** or gateway/client requests; not merging multiple sources causing double-counting.
- [ ] Verified actual metric name, Counter semantics, and route label (`route`/`uri`/`handler`).
- [ ] `service` and `environment` come from explicitly governed metadata; not accidentally mixing staging/prod.
- [ ] `route` is normalized to a **template**, not a raw path containing IDs.
- [ ] `method` and `status` have finite value sets; no user/request/session/token values in labels.
- [ ] Using **per-series `rate()` before `sum()`** to handle Counter resets.
- [ ] Keeping exact labels `by(service)`, `by(service,route)`, `by(service,route,method)` matching the operational question.
- [ ] For error ratios, using `sum(error RPS)/sum(total RPS)`; not averaging per-instance ratios for a request SLI.
- [ ] Defined behavior for zero traffic, absent numerator, absent denominator, NaN, and target DOWN.
- [ ] Dashboard shows service RPS, route/method breakdown, 5xx rate/ratio, latency, and saturation.
- [ ] Tuned window to scrape interval; not confusing Graph step with scrape cadence.
- [ ] Grafana `$__rate_interval` used in the right context; recording/alerting rules use explicit durations.
- [ ] Tracking per-instance RPS and expected target counts to catch load skew or missing sources.
- [ ] `topk` scope defined (per-service vs. system-wide); not misreading time-varying `topk` in Graphs.
- [ ] Recording rules keep needed labels without exploding cardinality.
- [ ] Separate alerts exist for scrape failures/missing jobs; low-traffic alerts apply only to services expected to carry traffic.
- [ ] Reviewed series counts, TSDB cardinality, query latency, and `query_range` step before scaling out dashboards.
- [ ] Secured metrics endpoints/API and ensured labels do not leak PII/secrets.

## 21. References and Conclusion

Cross-check against your running Prometheus, exporter, and framework **versions**:

- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate()`, `increase()`, `irate()`, Counter reset handling.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — `sum by`, `topk`, vector matching, and `group_left`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — label selectors, range vectors, lookback, and staleness.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/) — counting events, labels, and observation boundaries.
- [Prometheus — Naming practices](https://prometheus.io/docs/practices/naming/) — units, metric names, and labels.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).
- [Spring Boot Actuator metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — HTTP server observations and Prometheus registry.
- [Grafana Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — dashboard query variables and rate interval.

**Conclusion:** To calculate HTTP traffic at each level, start from a **request Counter from the right source**, apply **`rate(counter[W])` per series**, and then **`sum by(service)`**, **`sum by(service,route)`**, or **`sum by(service,route,method)`**. Route labels must be templates, and service/environment labels must be trustworthy; an empty rate query is not the same as true 0 RPS. Place throughput beside errors, latency, and saturation while checking `up`/target inventory so lost monitoring is never mistaken for dropped traffic.
