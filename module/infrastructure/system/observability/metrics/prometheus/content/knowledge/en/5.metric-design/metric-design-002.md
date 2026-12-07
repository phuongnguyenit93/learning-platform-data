# Choosing Labels to Represent Analytical Dimensions with Controlled Cardinality

## 1. Goal: Every Label Must Serve an Operational Question

In the **Metric Design** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, label design is one of the decisions that directly shapes the quality of the entire monitoring system. Prometheus stores measurements as *time series*, collects them via scrape and discovery, uses labels for filtering and aggregation in PromQL, and feeds data to Grafana, recording rules, and alerting rules. A useful label answers a question; an uncontrolled label can inflate series count, TSDB memory, query duration, and operational cost.

**Key principle:** only add a label when its value is a **meaningful analytical dimension**, its value set is manageable, and there is at least one clear operational question or action that requires distinguishing along that dimension.

For example, for a checkout API:

- "Is the error rate of service **checkout** increasing?" requires the `service` dimension.
- "Which **route** are errors concentrated on?" requires a normalized `route`.
- "Which **environment** are errors happening in?" requires `env`.
- "Which replica has high latency?" requires `instance` or a replica label with a clear lifecycle.
- "Did the request with ID `7e6f...` fail?" is a question best solved with **logs or traces**—you should not create a separate time series per request ID.

After completing this lesson, you will be able to:

1. Propose a minimal label set sufficient to analyze traffic, error rate, latency, and saturation.
2. Distinguish labels with finite value domains from labels that cause **high cardinality** or **label churn**.
3. Estimate the series count when combining multiple label dimensions, especially with histograms.
4. Normalize routes, status codes, and service names before exporting metrics.
5. Decide when to attach labels in instrumentation, in scrape/discovery configuration, or at the query layer.
6. Verify a label change using PromQL, alerting rules, Grafana, and Prometheus internal metrics.

## 2. Labels Are Analytical Dimensions, Not a Dump for All Metadata

A sample in Prometheus text exposition format might look like:

```text
# HELP checkout_http_requests_total Total HTTP requests handled by checkout.
# TYPE checkout_http_requests_total counter
checkout_http_requests_total{service="checkout",route="/orders/{id}",method="GET",code="200"} 9412
checkout_http_requests_total{service="checkout",route="/orders/{id}",method="POST",code="500"} 24
```

These two lines are two **different time series** because their label value sets differ. The identity of a series consists of the **metric name and the full set of label pairs**. Sample values like 9412 or 24 do not participate in identity. If the value changes over time while the labels stay unchanged, it remains the same series. Adding, removing, or changing a non-empty label creates a new series identity; historical data is not automatically rewritten.

For the metric above:

| Label | Analytical Dimension | Question Answered |
| --- | --- | --- |
| `service` | Service providing functionality | Which service has traffic or errors? |
| `route` | Normalized API route template | Which business endpoint has errors or high latency? |
| `method` | HTTP method | Is GET or POST having issues? |
| `code` | HTTP status code | What is the rate of 5xx, 4xx, or specific error groups? |
| `env` (often attached at scrape) | Environment | How does production differ from staging? |
| `job`, `instance` (usually attached by Prometheus) | Scraped job/target | Which target supplies the data and has scrape errors? |

For the same metric name, adding a label such as `user_id="12345"` allows the series count to grow with every user. It also makes per-user grouping queries very expensive and can even expose personal information inside the monitoring system. Labels are not log storage or a bag of per-event attributes.

### Every Label Needs a "Contract"

Before introducing a label into production, document:

1. **Label name and meaning:** e.g., `route` is the route template provided by the application router, not the raw URL.
2. **Value source:** middleware/router, deployment configuration, or service discovery.
3. **Allowed value set:** e.g., `method ∈ {GET, POST, PUT, PATCH, DELETE, OTHER}`.
4. **Estimated value count and rate of change:** 20 fixed routes are completely different from hundreds of thousands of request paths.
5. **Consumers and queries:** who needs `sum by (route)`, and when is triage needed by that label?
6. **Handling unexpected values:** controlled mapping into `other`/`unknown` vs. omitting from labels, without masking instrumentation bugs.
7. **Impact when renaming/changing values:** dashboards, recording rules, alerting rules, remote storage, and TSDB.

Not every metric needs every label. In particular, adding `route` to a process-level metric like `process_resident_memory_bytes` usually creates meaningless duplicate series: a process has one RAM usage at a point in time, not separate RAM per URL.

## 3. Decision Table: Which Labels Are Worth Keeping?

| Label Candidate | Typical Value Domain | Recommended Decision | Rationale |
| --- | --- | --- | --- |
| `service` | Managed service catalog | **Keep** | Most dashboards/alerts need breakdown by service |
| `env` | `dev`, `staging`, `prod`... | **Keep** | Isolates environments, avoids mixing signals |
| `cluster` | Finite set of clusters | **Keep when needed** | Cluster-level analysis and incident blast radius |
| `route` | Fixed route templates from router | **Keep with budget** | Pinpoints failing/slow endpoints, useful for SLOs |
| `method` | GET, POST, PUT... | **Keep when useful** | Very small value domain |
| `code` | Actual HTTP statuses returned | **Keep when needed** | Error analysis; only creates series for actually observed codes |
| `queue` | Declared queue names | **Keep with bounds** | Helps inspect per-queue backlog |
| `instance` | Active target/replica | **Keep for diagnostics** | Varies with autoscaling, but needed for target-level analysis |
| `version` / `build_sha` | Differs per deployment | **Consider carefully** | Helps track rollouts; introduces churn and changes series identity |
| `customer_tier` | `free`, `business`, `enterprise` | **Can keep** | Answers a clear business question with a finite domain |
| `tenant_id` | Potentially thousands/millions | **Avoid by default** | Scales cardinality by customer; carries data sensitivity risks |
| `request_id`, `trace_id` | New value per request/trace | **Do not use** | Practically unbounded; belongs in logs/traces |
| `user_id`, email | Many values, sensitive | **Do not use** | Cost, privacy, and data leakage risks |
| Raw `path` | `/orders/18493`, `/orders/18494`... | **Do not use** | Unbounded route variants |
| `error_message` | Free-form string, may include IDs | **Do not use** | Churn, sensitive data, hard to group |

**There is no single cardinality threshold that fits every Prometheus instance.** A service with 1,000 series on a small machine may be significant, whereas a large system can run millions of series with appropriate architecture. "Controlled" means you know why it exists, can bound its limits, monitor its growth, and have a remediation plan if it exceeds budget.

### Distinguishing Good Labels from Labels That Only Look Good

`code="500"` is a useful dimension because operators want to calculate error rates. `error_message="Cannot connect to db pod-4 at 10:31..."` is usually not an appropriate dimension; the message varies by situation and contains per-event data. Replace it with `error_class="dependency_timeout"` using a small standardized error taxonomy, and use logs/traces to find detailed messages.

Similarly, `country` may have a finite domain, yet it should not automatically be attached to **every** metric. If a metric only serves process CPU alerting, `country` answers no sensible question. Being finite is a **necessary condition**, not a sufficient one.

## 4. Quantifying Cardinality Before Releasing a Metric

**Cardinality** is the number of distinct time series identities. Each **combination of label values that actually occurs** can create a distinct series for the same metric.

Suppose a request metric has:

| Dimension | Expected Values |
| --- | ---: |
| `route` | 12 |
| `method` | 4 |
| `code` | 5 observed codes/groups |
| `instance` | 20 |
| `env` | 2 |

If **all** combinations exist, the combinatorial upper bound is:

```text
12 routes × 4 methods × 5 codes × 20 instances × 2 env
= 9,600 time series for one metric name
```

In reality it may be smaller because not every route supports every method or returns every code. Still, multiplying reveals which label blows up the budget. If you add a `user_id` dimension with 50,000 values, the theoretical combinatorial bound jumps to **480,000,000**. This is not a measured prediction, but a warning sign that the design lacks reasonable bounds.

### Histograms Multiply the Series Count Further

With a **classic histogram**, each label set has `_bucket` series for every `le` boundary (including `+Inf`), plus `_sum` and `_count`. If 10 finite buckets are configured, there are typically **11 bucket series + 1 sum + 1 count = 13 series per label set**.

Suppose a histogram retains all 9,600 label combinations from the example above and has 10 finite boundaries:

```text
9,600 combinations × (11 buckets + 1 sum + 1 count)
= up to 124,800 series
```

This is an **estimation model for classic histograms**. Native histograms have a different representation and cost model and do not mechanically apply this bucket multiplier. For latency, consider whether you genuinely need all of `code`, `method`, `route`, and `instance` simultaneously; usually service/route p95 targets matter more than percentiles broken down by every HTTP status code.

### Cardinality and Churn Are Two Different Questions

- **Current cardinality:** how many series are active/retained in the TSDB head?
- **Churn:** how many new series appear or disappear per unit of time?

A `pod_uid` label that changes on every deployment can cause high churn even when the number of concurrently running Pods is small. A bad `route` label carrying order IDs can make **both cardinality and churn** spike rapidly. Old series are not deleted immediately when an application changes labels; historical data remains according to TSDB retention policies.

Therefore, a label budget must consider **concurrent value count**, **rate of new value creation**, **replica count**, and **data retention duration**.

## 5. Normalizing Data Before Assigning Labels

### 5.1. Route Templates Instead of Raw URL Paths

Wrong:

```text
http_requests_total{path="/orders/100101"} 1
http_requests_total{path="/orders/100102"} 1
http_requests_total{path="/orders/100103"} 1
```

Right:

```text
http_requests_total{route="/orders/{id}",method="GET",code="200"} 3
```

In web frameworks, prefer obtaining the **matched route template from the router** (such as `/orders/{id}`) rather than applying incomplete regexes to generated URLs. This matters for APIs with UUIDs, integers, slugs, query strings, tokens, or nested routes. For unmatched URLs, use a shared value such as `route="__unmatched__"` instead of emitting the verbatim client-sent path.

```mermaid
flowchart LR
    A["GET /orders/100101"] --> R["Router resolves route template"]
    B["GET /orders/100102"] --> R
    C["GET /orders/100103?debug=1"] --> R
    R --> D["route = /orders/{id}"]
    D --> E["One label dimension with a stable value<br/>Counter increments from 0 to 3"]
```

Do not put query strings, raw paths, or free-form header values into metric labels. Those belong in logs/traces for single-request investigation and may contain sensitive information.

### 5.2. Normalizing Business Outcomes and Error Codes

A managed taxonomy helps reduce label count:

```text
outcome = "success" | "validation_error" | "dependency_timeout" | "internal_error"
```

Define these groups upfront: should `validation_error` count as a service error? Does `dependency_timeout` map to 5xx? Alert authors must agree on the answers. If `outcome` is a useful dimension, maintain an explicit, testable mapping table from actual errors to the small outcome set.

Do not silently lump all errors into `other` without monitoring the volume of unexpected values; keep a dedicated Counter for cases falling into `other` so mapping drift can be spotted.

### 5.3. Bounding Values from External Sources

Suppose clients send an `X-Client-Type` header. Never pass the raw received value directly into a label, because clients can fabricate thousands of values. Map only against an allowlist:

```python
ALLOWED_CLIENT_TYPES = {"web", "mobile", "partner"}

def normalize_client_type(raw_value: str | None) -> str:
    if raw_value in ALLOWED_CLIENT_TYPES:
        return raw_value
    return "other"
```

This is an example normalization function, not a complete service. It caps the `client_type` label to at most four values. Handling of invalid inputs should be measured/recorded in a controlled manner if needed for investigation.

### 5.4. Avoid Using Labels to Encode Timestamps or Measurements

Wrong:

```text
checkout_queue_depth{depth="10"} 10
checkout_queue_depth{depth="11"} 11
```

`depth` is the **measured value**, not an analytical dimension; making it a label creates a new series every time queue depth changes. The right way:

```text
checkout_queue_depth{queue="payments"} 10
checkout_queue_depth{queue="payments"} 11
```

These two lines illustrate **two samples at different timestamps** for the same series. Likewise, never put timestamps, request durations, or byte counts into label values.

## 6. Choosing Label Sets by Metric Type and Measurement Question

Avoid applying one large label set to every metric. Choose specifically per measurement:

| Metric | Type | Recommended Labels | Question Supported |
| --- | --- | --- | --- |
| `checkout_http_requests_total` | Counter | `service`, `route`, `method`, `code` | API traffic and error rate |
| `checkout_http_request_duration_seconds` | Histogram | `service`, `route`, `method` | p95 latency by route, aggregated across instances |
| `checkout_inflight_requests` | Gauge | `service` (and `instance` from scrape) | In-flight requests per replica |
| `checkout_queue_depth` | Gauge | `service`, `queue` | Backlog of each fixed queue |
| `checkout_job_results_total` | Counter | `service`, `queue`, `outcome` | Success/failure rate by queue |
| `process_resident_memory_bytes` | Gauge | Target labels `job`/`instance` | Process memory, independent of route |

The metrics in the table are **example names** and can only be queried once an application/exporter actually publishes them. In production, `job`, `instance`, `env`, or `cluster` are typically attached during scraping/target discovery rather than copied manually into every instrumentation call.

Choose labels alongside choosing the **unit** and **metric type**: request counters use `_total`; durations use `_seconds`; memory uses `_bytes`. A finite label cannot fix a semantically wrong metric. For example, to measure requests/second, you need a Counter and `rate`, not a `per_second="true"` label on an arbitrary Gauge.

## 7. Instrumentation Practice: Fixed Routes Instead of Dynamic IDs

The Python example below builds a minimal HTTP API and a separate Prometheus endpoint. Requests to `/orders/101` or `/orders/202` both receive the same `route="/orders/{id}"` label. The code uses `prometheus-client` and Python standard libraries, suitable for a lab; in a real application, use your framework's middleware/router to determine route templates.

Create `checkout_demo.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic
from urllib.parse import urlsplit
import re

from prometheus_client import Counter, Gauge, Histogram, start_http_server

REQUESTS = Counter(
    "checkout_http_requests_total",
    "Total HTTP requests handled by checkout.",
    ["service", "route", "method", "code"],
)
DURATION = Histogram(
    "checkout_http_request_duration_seconds",
    "Duration of HTTP requests handled by checkout in seconds.",
    ["service", "route", "method"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)
INFLIGHT = Gauge(
    "checkout_inflight_requests",
    "Current number of HTTP requests being processed.",
    ["service"],
)

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Never assign self.path to a label: path may contain IDs/query strings.
        path = urlsplit(self.path).path
        if path == "/health":
            route, code = "/health", 200
        elif re.fullmatch(r"/orders/[0-9]+", path):
            route, code = "/orders/{id}", 200
        else:
            route, code = "__unmatched__", 404

        started = monotonic()
        INFLIGHT.labels(service="checkout").inc()
        try:
            self.send_response(code)
            self.end_headers()
            self.wfile.write(b"ok" if code == 200 else b"not found")
        finally:
            REQUESTS.labels(
                service="checkout",
                route=route,
                method="GET",
                code=str(code),
            ).inc()
            DURATION.labels(
                service="checkout", route=route, method="GET"
            ).observe(monotonic() - started)
            INFLIGHT.labels(service="checkout").dec()

# Listen only on the lab machine's loopback interface.
start_http_server(8001, addr="127.0.0.1")
ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
```

Install and run in the lab directory:

```bash
python -m pip install prometheus-client
python checkout_demo.py
```

In another terminal:

```bash
curl -fsS http://127.0.0.1:8000/orders/101
curl -fsS http://127.0.0.1:8000/orders/202
curl -fsS http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8001/metrics
```

In the metrics output, locate `checkout_http_requests_total` and `checkout_http_request_duration_seconds_bucket`. Two requests with different IDs but the same method and HTTP code will increment **one series with `route="/orders/{id}"`** from 1 to 2. If you `curl` an unknown path, the endpoint returns HTTP 404 and the metric is grouped under `route="__unmatched__"`. The program never records the raw URL in a label.

**Lab note:** in this simple code, when a request is processed and how often instrumentation runs depend on the process remaining alive. The histogram is updated after the response is written; in real systems, standard middleware and error measurement policies are needed to ensure every request path is observed. Label children of Counters/Histograms may not appear until a matching request occurs; "no 5xx series present" does not automatically prove a measured and confirmed error rate of 0.

## 8. Scraping and Label Sources: Avoiding Duplicates or Collisions

Configure `prometheus.yml` on a **Prometheus running on the same host** as the Python lab:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: checkout-demo
    static_configs:
      - targets: ["127.0.0.1:8001"]
        labels:
          env: lab
          cluster: local
```

Prometheus will attach `job="checkout-demo"`, `instance="127.0.0.1:8001"`, `env="lab"`, and `cluster="local"` to the scraped series alongside labels emitted by the application. If Prometheus runs inside Docker, `127.0.0.1` refers to the container itself; choose an endpoint address reachable from the container network instead of copying the config verbatim.

Validate with `promtool check config prometheus.yml` (if `promtool` is available), reload the configuration, and inspect `/targets`. Do not replace an active production configuration with this minimal example.

### Instrumentation Labels vs. Target Labels

| Label Origin | Examples | Responsibility |
| --- | --- | --- |
| Instrumentation | `route`, `method`, `code`, `outcome` | Classify business events or observations |
| `static_configs.labels` | `env`, `cluster`, `team` | Add deployment context to targets |
| Service discovery + `relabel_configs` | Normalize `service`, namespace, node, target address | Decide and label targets **before** scraping |
| `metric_relabel_configs` | Filter samples/labels after scraping | Drop unwanted data before ingestion; must check for series collisions |
| PromQL aggregation | `sum by (service, route)` | Produce the label set of **query results**, leaving raw TSDB series unchanged |

If the same label name both appears in an application metric and is attached at the target level, you must check conflict resolution policies (`honor_labels` and label renaming behavior). The most maintainable approach is to assign one **owning source** per dimension: the application owns `route`/`code`, the platform owns `env`/`cluster`, avoiding accidental dual assignment.

### Do Not Use Relabeling to Fix Every Bad Label

A config snippet like:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "request_id|trace_id"
```

can drop those two labels before sample ingestion. However, if the exporter emits multiple metric lines in **the same scrape** differing only by `request_id`, dropping the label can make those lines **collide in identity**. Prometheus does not sum them automatically; ingestion can produce duplicate sample errors or conflicts. Filtering after scrape also does not reduce the overhead of generating metrics in the application or transferring the HTTP response. The right fix is **never instrumenting per request ID** in the first place.

Target relabeling is for keeping/dropping entire targets or normalizing metadata before scraping; metric relabeling is for filtering already-scraped samples. They belong to different stages and do not replace proper label design at the source.

## 9. PromQL Leverages Labels Without Increasing Raw Series Count

The expressions below use the metrics published in the lab. Run **each expression separately** in the Prometheus Query page; `rate(...[5m])` needs at least two valid samples, and a few minutes of data will yield steadier results.

### 9.1. Traffic by Route

```promql
sum by (service, route) (
  rate(checkout_http_requests_total{job="checkout-demo"}[5m])
)
```

`rate` computes requests/second from each individual Counter series (by `route`, `method`, `code`, etc.), and then `sum by (service, route)` aggregates across methods, codes, and instances to return load per route. Do not sum Counters across multiple instances **before** computing rate, because individual instances may reset at different times.

### 9.2. Breakdown by Method and Code

```promql
sum by (method, code) (
  rate(checkout_http_requests_total{job="checkout-demo"}[5m])
)
```

On-call engineers can see whether 404 errors are concentrated on GET or POST. This is a legitimate purpose for `method` and `code` labels. There is no need to create a new label like `status_family` if 5xx filtering can be expressed with existing label matchers.

### 9.3. HTTP 5xx Error Ratio

```promql
sum by (service) (
  rate(checkout_http_requests_total{job="checkout-demo",code=~"5.."}[5m])
)
/
sum by (service) (
  rate(checkout_http_requests_total{job="checkout-demo"}[5m])
)
```

This expression measures the 5xx ratio over total requests per service when the denominator has data and the `code` label is properly instrumented. **The lab only generates 200 and 404**, so there are no 5xx series; in that case the numerator is empty and the division returns no elements—it **does not automatically produce 0**. In production, define how finite-label Counters are pre-initialized or how conditional zero-filling and missing-telemetry alerts are handled so scrape failures are never masked.

If you need to display a percentage, multiply the ratio by `100` and select the percentage unit in Grafana. If traffic is 0, handle zero/missing denominators explicitly.

### 9.4. p95 Latency by Route

Using the **classic histogram** from the lab:

```promql
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(checkout_http_request_duration_seconds_bucket{job="checkout-demo"}[5m])
  )
)
```

The result is in **seconds**, estimated from histogram buckets. You must keep `le` when summing classic buckets before computing the quantile. Bucket count and boundary placement affect quantile accuracy. Never average per-instance p95 values to treat the result as service-wide p95.

### 9.5. Checking Series Presence and Label Cardinality

```promql
# Number of Counter series with current samples per route
count by (route) (checkout_http_requests_total{job="checkout-demo"})

# How many method + code combinations are currently present?
count by (method, code) (
  checkout_http_requests_total{job="checkout-demo"}
)

# Scrape volume of the target
scrape_samples_scraped{job="checkout-demo"}

# Number of TSDB head series on Prometheus (whole instance)
prometheus_tsdb_head_series
```

Commented blocks should be run as separate queries. `count by (route)` counts the number of active series for a route, **not** the number of requests; it is a tool for inspecting current cardinality of a metric family. `prometheus_tsdb_head_series` covers the entire Prometheus head, not just checkout. For target counts or growth over time, combine internal scrape metrics with actual data from the operating environment.

## 10. Recording/Alerting Rules and Grafana: Which Labels to Keep?

A shared recording rule for dashboards can reduce repeated query cost:

```yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service_route:checkout_http_requests:rate5m
        expr: |
          sum by (service, route) (
            rate(checkout_http_requests_total[5m])
          )
```

The rule outputs series preserving `service` and `route`, while dropping `method`, `code`, and `instance`. Do not name this rule "rate by instance" or expect to use it for investigating individual replicas: those dimensions have already been aggregated away in the output. When an instance-level dashboard is needed, write queries or recording rules suited to the `instance` dimension.

### Alerts Need Enough Context to Act

Example error-ratio alert retaining `service` and `route`:

```yaml
groups:
  - name: checkout-error-ratio
    rules:
      - alert: CheckoutHigh5xxRatio
        expr: |
          (
            sum by (service, route) (
              rate(checkout_http_requests_total{code=~"5.."}[5m])
            )
            /
            sum by (service, route) (
              rate(checkout_http_requests_total[5m])
            )
          ) > 0.05
          and on (service, route)
          sum by (service, route) (
            rate(checkout_http_requests_total[5m])
          ) > 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High HTTP 5xx ratio in checkout"
          description: "Inspect route, request rate, and downstream dependencies."
```

The thresholds `5%`, `1 request/second`, and `for: 5m` are **learning examples only**; production thresholds must reflect SLOs, baselines, and response expectations. This rule only works when 5xx series exist to populate the numerator. If you must alert even before 5xx series appear, design conditional zero-filling alongside metric presence checks. Alertmanager receives and routes firing alerts, but does not fabricate missing data.

Do not attach `request_id` or free-form error messages to alerts. Each distinct label combination creates a separate alert instance, causing duplicate notifications and breaking grouping in Alertmanager. Use stable labels for routing (`service`, `env`, `severity`, possibly `team`), and put investigation instructions into annotations or runbooks.

### Grafana Panel Suggestions

| Panel | PromQL or Recording Rule | Labels Kept on Panel |
| --- | --- | --- |
| Traffic by route | `service_route:checkout_http_requests:rate5m` | `service`, `route` |
| Request rate by instance | `sum by(instance) (rate(checkout_http_requests_total[5m]))` | `instance` |
| 5xx by service | `sum by(service) (rate(checkout_http_requests_total{code=~"5.."}[5m]))` | `service` |
| p95 latency by route | `histogram_quantile(0.95, sum by(service,route,le)(rate(checkout_http_request_duration_seconds_bucket[5m])))` | `service`, `route` |
| Target health | `up{job="checkout-demo"}` | `job`, `instance`, `env` |

Do not try to plot hundreds of lines split by every label on a single panel. Dashboards should start at service/route and allow drill-down during incidents. If a selector matches empty data, keep "No data" distinct from a genuine 0 value.

## 11. Lab: Evaluating Cardinality Impact Before and After Normalization

The goal is to observe **series count growing with label values**, even while a Counter measures the exact same number of requests.

### Step 1 — Record the Properly Normalized Label Set

In the lab from the previous section, send three requests with different IDs:

```bash
curl -fsS http://127.0.0.1:8000/orders/111
curl -fsS http://127.0.0.1:8000/orders/222
curl -fsS http://127.0.0.1:8000/orders/333
```

Wait at least one scrape interval, then query:

```promql
count(checkout_http_requests_total{job="checkout-demo",route="/orders/{id}",method="GET",code="200"})
```

If the lab has one target and all three requests succeed, the result is **1 series** for this label combination. That series's Counter will increase by 3. Request count and series count are two completely different quantities.

### Step 2 — Calculate the Wrong Scenario Without Changing Running Code

Suppose `route="/orders/{id}"` were replaced by `path="/orders/111"`, `path="/orders/222"`, and `path="/orders/333"` in instrumentation. Each request would have a different label set, producing **3 series** for the same three requests. With 100,000 distinct IDs, up to 100,000 series could appear for those paths alone, before accounting for other labels.

For the same request volume, the difference in cost is **how many series must be stored and queried**. You can model the multiplication in a separate spreadsheet, without intentionally generating hundreds of thousands of series on a real Prometheus server just to prove it.

### Step 3 — Monitor Bounds and Anomaly Signals

Record these observations before and after changing a label in a test environment:

| Measurement | How to Observe | What to Verify |
| --- | --- | --- |
| Application series count | `count(checkout_http_requests_total{job="checkout-demo"})` | Increases when genuinely new label combinations are added |
| Series by route | `count by(route) (checkout_http_requests_total{job="checkout-demo"})` | Route template keeps value count finite |
| Scraped samples | `scrape_samples_scraped{job="checkout-demo"}` | Whether exporter output is larger than expected |
| Head series | `prometheus_tsdb_head_series` | Whether an instance shows an unusual upward trend |
| Target status | `up{job="checkout-demo"}` | Whether scraping still succeeds |
| Scrape duration | `scrape_duration_seconds{job="checkout-demo"}` | Whether duration approaches the scrape timeout |

For small experiments, a tiny change of a few series may be hidden inside Prometheus's overall head series total. Use both per-metric counts and the Targets page for a clearer view. If cardinality rises after a rollout, identify the metric name and the label values driving the growth, and fix the instrumentation source.

### Step 4 — Derive Design Rules

For every label you plan to add, build a table:

| Label | Why Is It Needed? | Expected Max Values | Who Controls the Value Set? | Queries That Need It |
| --- | --- | --- | --- | --- |
| `route` | Analyze errors/latency by endpoint | e.g., 30 | Router and API tests | `sum by(route)` |
| `method` | Distinguish GET/POST | e.g., 6 | Normalization middleware | `sum by(method)` |
| `code` | Compute error ratio | Only actually returned codes | HTTP server | `code=~"5.."` |
| `env` | Isolate production/staging | e.g., 3 | Platform/config | `env="prod"` |
| `request_id` | Look up a single request | Practically unbounded | Client/runtime | Move to logs/traces |

Numbers in the expected max values column are **budget examples**, not hard limits enforced by Prometheus itself. If the owning team cannot define a bound or a consumer for a label, consider dropping that label.

## 12. Controlling Labels Across Deployments, Discovery, and Schema Changes

In real operations, a small label change can constitute a metrics schema change:

```text
Before: http_requests_total{service="checkout",route="/orders/{id}",env="prod"}
After:  http_requests_total{service="checkout",endpoint="/orders/{id}",env="prod"}
```

Renaming `route` to `endpoint` alters series identity. Prometheus does not rename historical samples. Dashboards using `sum by(route)`, recording rules keeping `route`, or alert selectors filtering by `route` must all be reviewed.

A safe label-change workflow:

1. **Inventory:** do PromQL queries, recording/alerting rules, dashboards, API clients, or remote storage readers depend on the label?
2. **Design contract:** name, source, value domain, normalization rules, and ownership of the new label.
3. **Estimate budget:** calculate combinations with `job`, `instance`, `env`, replica count, and histogram buckets; also consider rollout churn.
4. **Test in staging:** sample `/metrics`, compare series count, and test queries, rules, and dashboards across the transition window.
5. **Controlled rollout:** update selectors/aggregations alongside the label schedule; monitor `up`, scraped samples, and TSDB head.
6. **Verify outcome:** confirm new data carries the right labels, old series remain in history without being mistaken for current, and no collisions occur after relabeling.
7. **Rollback plan:** be able to revert instrumentation/config when needed; remember that rolling back can also create another series identity transition window.

With `version` or `build_sha` labels, deployments can run old and new series concurrently; if those labels do not serve an essential query, consider putting version into a dedicated build-info metric (e.g., a build identification metric with a finite label set) or logs, rather than adding them to every high-cardinality metric.

## 13. Runbook When Cardinality or TSDB Cost Increases

| Symptom | Root Cause Check | Remediation |
| --- | --- | --- |
| `prometheus_tsdb_head_series` rises rapidly | Which release introduced new metrics or labels? | Audit instrumentation and label budget |
| `/metrics` too large, slow scrapes | Many path/ID labels, too many histogram buckets | Normalize routes, remove unbounded labels, trim metric set |
| Memory and WAL grow | Ingested series and sample count, label change frequency | Reduce series sources/churn; set appropriate retention |
| Queries by `route` run slowly | Route contains dynamic IDs or excessive cardinality | Switch to route templates; reduce dimensions and optimize queries |
| Alerts suddenly fan out into duplicates | New label appeared in result vector, altering grouping | Choose appropriate grouping labels, inspect `sum by(...)` and Alertmanager grouping |
| Dashboard vanishes after deploy | Label name/value changed, old selector no longer matches | Compare `/metrics`, target labels, and PromQL; update selectors |
| Gauge/counter broken after `labeldrop` | Multiple series collided on the same labels after drop | Fix instrumentation; do not expect Prometheus to sum samples |
| `up=1` but metric missing | Metric renamed, dropped by relabel, child uninitialized | Read raw exposition, inspect metric relabel and label contract |

Investigate from **metric source → scrape/discovery → relabeling → TSDB → PromQL/rules → Grafana**:

1. Capture exposition lines or selectors at the time of the anomaly, identifying the metric name and label set.
2. Classify the label values causing growth: finite, varying by deploy, or generated per event?
3. Cross-check against required dimensions and drop labels that serve no queries.
4. Inspect `sum by` aggregations and `rate` functions to avoid mis-aggregation or suspected Counter resets.
5. Verify state after fixing: total series, scrape duration, query latency, and alerts/dashboards.

**Do not treat adding RAM/disk or enabling remote_write as a fix for bad label design.** Those measures may help absorb load temporarily, yet unbounded dynamic labels will still increase resource consumption and cost in downstream systems. Also never directly delete live blocks/WAL to handle cardinality.

## 14. Practice Exercises and Suggested Answers

### Exercise 1 — Choosing Labels for an Ordering System

A team proposes:

```text
order_requests_total{
  service="checkout",
  route="/orders/182736",
  method="POST",
  status_code="500",
  user_id="u-98123",
  error_message="timeout from 10.2.3.4",
  env="prod"
}
```

Propose the list of labels to keep and explain why.

**Suggested answer:** Keep `service`, `method`, `status_code` (or standardize on `code`), `env`, and `route` **after normalizing** to `/orders/{id}`. Remove `user_id` and `error_message` from metrics; they belong in logs/traces. If cause aggregation is needed, add an `error_class` label from a small predefined value set. There is no need to turn every order attribute into a metric label.

### Exercise 2 — Estimating Series Count

A metric has 8 routes, 3 methods, 4 outcomes, 10 instances, and 2 environments. Suppose every combination actually occurs:

```text
8 × 3 × 4 × 10 × 2 = 1,920 series
```

If `session_id` with 1,000 values is added, the combinatorial upper bound rises to **1,920,000 series**. Explain why the theoretical upper bound does not equal the actual series count, and why the new label is still dangerous.

**Suggested answer:** Only combinations that actually occur are created; however, new per-session values can be generated continuously, causing churn and growing historical TSDB data.

### Exercise 3 — Goal-Driven PromQL

Assume metric `checkout_http_requests_total{service,route,method,code,instance,env}`:

```promql
# Traffic by service and route
sum by (service, route) (
  rate(checkout_http_requests_total{env="prod"}[5m])
)

# Traffic by instance to investigate an overloaded replica
sum by (instance) (
  rate(checkout_http_requests_total{env="prod"}[5m])
)

# 5xx errors by route
sum by (route) (
  rate(checkout_http_requests_total{env="prod",code=~"5.."}[5m])
)
```

These three queries are **three independent expressions**. Explain how the output labels of `sum by(...)` change and how each serves a different question **without altering the underlying series identity in TSDB**.

### Exercise 4 — Catching Bad Design in Code Review

A development team has two proposals:

- A: add `trace_id` to the latency histogram to correlate individual requests easily.
- B: use router-supplied `route`, `method`, and `outcome` with controlled value sets; locate individual requests using tracing.

**Suggested answer:** Choose B. Histograms already produce many series for their buckets; adding `trace_id` creates a new combination per request and explodes costs. Keep trace IDs in traces/logs and use exemplars where tooling supports them, instead of per-request metric labels.

### Exercise 5 — Setting a Budget and Reacting to Overages

Suppose a team agrees on a budget of **no more than 20,000 active series** for checkout metrics in one environment and reviews whenever usage rises over 20% after a release. This is **an illustrative team threshold**, not a Prometheus limit. Propose a checklist:

1. Does the new metric have a clear purpose and specific PromQL queries?
2. How many route/method/code/instance combinations are expected?
3. Are any histogram buckets unnecessary?
4. Do any labels originate from free-form/untrusted values?
5. Was it tested in staging with realistic load and instance counts?
6. If the budget is exceeded, who is responsible for narrowing labels or fixing instrumentation?

**Passing criteria:** clearly explain the meaning of each label, show the series estimation math, state how label sources are normalized, illustrate the PromQL needed, and outline a post-deployment cardinality monitoring and control plan.

## 15. Key Takeaways

A useful metric contains **the measured value** and **a few analytical dimensions sufficient to drive decisions**. Ask: *"If I drop this label, what critical operational question do I lose?"* and *"If I keep it, what is the maximum number of values it can generate?"*.

Choose labels from meaningful, finite, and actively controlled value sets; normalize routes, outcomes, and target context; avoid user, request, session, and trace IDs as well as free-form error messages. Always account for replica counts, histogram buckets, deployment changes, and retention length. Stable labels make PromQL, Grafana, and recording/alerting rules easier to understand and make Prometheus TSDB behavior far more predictable.
