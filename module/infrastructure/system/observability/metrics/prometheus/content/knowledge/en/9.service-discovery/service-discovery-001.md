# Static Targets and Additional Labels in `static_configs`

## 1. What Need Do Static Targets Solve?

Prometheus collects metrics using a **pull** model: periodically, Prometheus proactively sends HTTP requests to application or exporter endpoints, typically `/metrics`. To scrape, Prometheus must first know the **addresses of the targets** — the endpoints to monitor.

`static_configs` is a way to declare the list of targets directly in the Prometheus configuration. It is suitable for self-scraping, hands-on labs, exporters whose addresses rarely change, and infrastructure where the list of endpoints is managed manually. In addition to the `targets` list, each static target group can carry **additional labels** such as `service`, `environment`, `team`, or `region`. These labels enable analysis, dashboard creation, and alert routing based on operational context.

This lesson belongs to the **Service Discovery** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module. Mastering static targets is the foundation for operating the entire pipeline **discovery → target relabeling → scrape → metric relabeling → TSDB → PromQL → Grafana/recording/alerting rules**, as well as transitioning to file-based, DNS, or Kubernetes service discovery as the system scales.

After this lesson, learners can:

- Write `scrape_configs` containing one or more static target groups.
- Use `labels` in each group to attach shared context to the corresponding targets.
- Explain the origin of `job`, `instance`, and the difference between target labels and labels exposed by the application.
- Distinguish `relabel_configs` (before scraping) from `metric_relabel_configs` (after scraping).
- Verify using `/targets`, the HTTP API, and PromQL `up`; identify DNS, port, label, and unloaded configuration errors.
- Choose labels with low churn, reasonable cardinality, and no sensitive information.

## 2. Basic Syntax of `static_configs`

Minimal example for Prometheus to scrape its own metrics:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    metrics_path: /metrics
    static_configs:
      - targets:
          - "localhost:9090"
~~~

| Configuration key | Meaning |
| --- | --- |
| `global.scrape_interval` | Default scrape interval if the job does not override it |
| `scrape_configs` | List of scrape jobs |
| `job_name` | Job name, by default generates the target's `job` label |
| `metrics_path` | Path to fetch metrics, defaults to `/metrics` |
| `static_configs` | List of static target groups |
| `targets` | Array of endpoint addresses to scrape, usually `host:port` |
| `labels` | Shared labels attached to targets in the same group |

**An element of `static_configs` is a static target group.** A job can contain multiple groups, and a group can have multiple targets. Each target is scraped individually even when sharing labels.

### 2.1. A Target Is an Address, Not a Full URL

~~~yaml
scrape_configs:
  - job_name: node-exporters
    static_configs:
      - targets:
          - "node-a.internal.example:9100"
          - "node-b.internal.example:9100"
          - "10.10.20.30:9100"
~~~

The `targets` field normally contains a hostname/IP with a port; do not enter `https://host:port/metrics` directly there. If you want to use HTTPS, a different path, or a specific timeout, place those properties **at the job level**:

~~~yaml
scrape_configs:
  - job_name: secure-exporters
    scheme: https
    metrics_path: /custom/metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - "metrics-a.internal.example:9443"
          - "metrics-b.internal.example:9443"
~~~

Prometheus then uses URLs like `https://metrics-a.internal.example:9443/custom/metrics`. Targets that require different `scheme`, `metrics_path`, authentication, TLS, or scrape schedules should be **split into separate jobs** for easier control. A label in `static_configs.labels` cannot replace configuration keys like `scrape_timeout` or `scheme`.

**Address rule:** the endpoint must be reachable **from the environment where Prometheus is running**, not just from the learner's local browser.

### 2.2. Why Does `localhost` Often Cause Confusion?

`localhost:9090` makes sense for **Prometheus self-scraping**: the running process accesses its own HTTP port. However, when Prometheus runs inside a Docker container, `localhost:8000` refers to port 8000 inside the **Prometheus container**, not inside the application container. With Docker Compose, if the application has the service name `sample-app` and runs on the same network, the correct target is usually `sample-app:8000`.

Similarly, in Kubernetes, `localhost` of the Prometheus Pod does not automatically point to an exporter Pod. If the target is an IP or hostname in another environment, you must consider DNS, firewalls, network policies, TLS, and network ports from the scraper's location.

## 3. Attaching Additional Labels with `static_configs.labels`

### 3.1. Multiple Targets Sharing Labels

Suppose there are three checkout replicas in the staging environment:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    scrape_interval: 15s
    static_configs:
      - targets:
          - "checkout-01.internal.example:8000"
          - "checkout-02.internal.example:8000"
          - "checkout-03.internal.example:8000"
        labels:
          service: checkout
          environment: staging
          team: payments
~~~

All three targets are tagged with `service="checkout"`, `environment="staging"`, and `team="payments"`. They still have different `instance` addresses; three separate endpoints receive separate HTTP scrapes. Information such as `team` or `environment` does not necessarily have to be instrumented in the application.

Suppose the exporter on the first target emits:

~~~text
# HELP checkout_requests_total Total completed checkout requests.
# TYPE checkout_requests_total counter
checkout_requests_total{route="/checkout",result="success"} 1250
~~~

When Prometheus ingests this, the series can carry the full set of labels:

~~~text
checkout_requests_total{
  job="checkout-api",
  instance="checkout-01.internal.example:8000",
  service="checkout",
  environment="staging",
  team="payments",
  route="/checkout",
  result="success"
} 1250
~~~

This is a **multi-line representation for explanation**. The metric name and **all labels** form the series identity; the value `1250` is the Counter's sample at that scrape.

### 3.2. Multiple Static Groups Within the Same Job

If staging and production groups share the same protocol, path, timeout, and scrape interval but differ in environment labels, use two groups:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets:
          - "staging-checkout-01.internal.example:8000"
          - "staging-checkout-02.internal.example:8000"
        labels:
          service: checkout
          environment: staging
          team: payments

      - targets:
          - "prod-checkout-01.internal.example:8000"
          - "prod-checkout-02.internal.example:8000"
        labels:
          service: checkout
          environment: production
          team: payments
~~~

There is still only **one** `job_name: checkout-api`; the different static groups provide their own labels. In production, if mTLS, credentials, scrape policies, or intervals differ from staging, consider **splitting into two scrape jobs**. The `environment` label does not automatically change the security mechanism per target.

### 3.3. Roles of `job` and `instance`

| Label | Typical source | Role |
| --- | --- | --- |
| `job` | From `job_name`, unless modified by target relabeling | Groups targets configured for scraping |
| `instance` | Defaults to the target address after target relabeling, if not already assigned | Identifies each individual target |
| `service` | `static_configs.labels` or discovery metadata | Groups by service for SLI/traffic calculations |
| `environment` | Static/discovery label | Distinguishes dev, staging, production |
| `team` | Static/discovery label | Operational owner |
| `route`, `result` | Usually exposed by the application on `/metrics` | Business-specific dimensions of the measurement |

`job` and `instance` are very useful for pinpointing failures:

~~~promql
up{job="checkout-api",instance="checkout-01.internal.example:8000"}
~~~

You can intentionally override `job` or `instance` via relabeling or fixed labels, but you must preserve **an identifier that distinguishes targets**. Do not assign the same `instance` to multiple replicas and inadvertently cause series to have identical label sets, creating data collisions or making it hard to detect a failing instance.

## 4. Order of Target Discovery, Relabeling, and Scraping

~~~mermaid
flowchart TD
    SC["static_configs: targets + labels"] --> T["Target labels: __address__, job, custom labels"]
    T --> R["relabel_configs: target relabeling"]
    R --> K{"Keep target?"}
    K -->|No| D["Do not send scrape to this target"]
    K -->|Yes| H["HTTP GET /metrics"]
    H --> X["Exporter returns metric name, labels, values"]
    X --> M["Merge target labels, handle collisions"]
    M --> MR["metric_relabel_configs: process samples before ingest"]
    MR --> TS[("TSDB stores series/samples")]
    TS --> Q["PromQL / Grafana / rules"]
~~~

General sequence:

1. Prometheus reads `static_configs` and builds the list of targets along with declared labels.
2. It has special internal labels such as `__address__`, along with job information and custom labels.
3. `relabel_configs` runs **before scraping**, and can change the address, modify labels, or drop targets.
4. For kept targets, the scraper sends an HTTP request to the endpoint and receives the exposition.
5. Target labels and metric labels are combined; duplicate label names are handled according to `honor_labels`.
6. `metric_relabel_configs` runs **after scraping, before ingestion**, and can filter metrics or modify labels.
7. Remaining samples are written to the TSDB for use by PromQL, Grafana, and recording/alerting rules.

Special labels prefixed with `__` such as `__address__` serve the pipeline; they normally do not appear on samples stored in the TSDB. To retain metadata, you need relabeling to map it to a meaningful public label.

### 4.1. Differences Between Target Relabeling and Metric Relabeling

| | `relabel_configs` | `metric_relabel_configs` |
| --- | --- | --- |
| Timing | Before HTTP scrape | After HTTP scrape, before TSDB ingest |
| Scope | Targets and target labels | Samples/metric labels |
| Can skip the entire HTTP request? | Yes | No; the endpoint has already been fetched |
| Example | Keep production targets, normalize `instance` | Drop debug metrics not needed for storage |

Example keeping only targets with `environment="production"`:

~~~yaml
scrape_configs:
  - job_name: checkout-production-only
    static_configs:
      - targets: ["prod-01.internal.example:8000"]
        labels:
          environment: production
      - targets: ["staging-01.internal.example:8000"]
        labels:
          environment: staging
    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep
~~~

The staging target is dropped **before the scraper connects**. For a small, known list, putting only the production target in `static_configs` is simpler; the example only illustrates the relabeling order.

### 4.2. When a Target Label Collides with an Exporter Label

Suppose an exporter exposes:

~~~text
checkout_requests_total{environment="local",route="/checkout"} 100
~~~

But the target configuration has `environment="production"`. By default (`honor_labels: false`), the target label takes precedence; the colliding label from the exposition may be renamed to `exported_environment="local"`. If `honor_labels: true`, the label exposed by the exporter takes precedence on collision and the conflicting target label is not used for that series.

This can cause dashboards or alerts to filter by the wrong environment. You should **define clear label ownership**: infrastructure manages `environment` and `team`, while the application manages `route`/`result`. Only use `honor_labels` when you clearly understand the impact.

### 4.3. PromQL Aggregation Does Not Alter Stored Labels

~~~promql
# Total requests/second by service and environment.
sum by (service, environment) (
  rate(checkout_requests_total[5m])
)
~~~

This query aggregates the **result** by labels; it does not change the labels of raw series in the TSDB. If a metric contains sensitive `user_id` or `request_id`, `sum by` does not remove the ingested data. You must fix the instrumentation or ingestion policy at the source.

## 5. Querying Static Targets

### 5.1. The `up` Metric and the Meaning of "Target Exists"

Suppose three checkout targets are loaded, resulting in:

~~~text
up{job="checkout-api",instance="checkout-01.internal.example:8000",environment="staging"} 1
up{job="checkout-api",instance="checkout-02.internal.example:8000",environment="staging"} 1
up{job="checkout-api",instance="checkout-03.internal.example:8000",environment="staging"} 0
~~~

`up = 1` means the most recent scrape succeeded; `up = 0` means the scrape failed. `up = 1` does **not** prove that the checkout business logic has no HTTP 500 errors.

~~~promql
# Targets currently failing to scrape.
up{job="checkout-api"} == 0

# Number of targets with an up series by environment.
count by (environment) (up{job="checkout-api"})

# Total targets successfully scraped by environment.
sum by (environment) (up{job="checkout-api"})

# Duration of the most recent scrape (seconds).
scrape_duration_seconds{job="checkout-api"}

# Number of samples in the most recent scrape.
scrape_samples_scraped{job="checkout-api"}

# Timestamp of the selected up sample (Unix seconds).
timestamp(up{job="checkout-api"})
~~~

**Note:** `count(up)` counts the number of `up` series present, including values of 0; `sum(up)` sums the existing 0/1 values. If a target is completely removed from the configuration, its `up` series can become stale and **disappear** from instant queries rather than continuing to return 0. To detect missing replicas, you must compare against the expected target count or monitor from an independent discovery source.

### 5.2. Static Labels Support PromQL Aggregation

The application exposes Counter `checkout_requests_total{route="/checkout",result="success"}`; Prometheus adds labels `service` and `environment`:

~~~promql
# Request rate/second by service and environment.
sum by (service, environment) (
  rate(checkout_requests_total[5m])
)

# Error rate by instance.
sum by (service, instance) (
  rate(checkout_requests_total{result="error"}[5m])
)

# Total request increase over 10 minutes (estimated).
sum by (environment) (
  increase(checkout_requests_total{route="/checkout"}[10m])
)
~~~

Counters can reset whenever an instance restarts; therefore, **`rate()`/`increase()` must be computed per series before `sum()`**. Summing raw Counters first and then computing the rate can mask or produce false spikes when replicas restart independently.

### 5.3. Why Changing a Static Label Creates a New Series

Series identity is **metric name + all labels**. Changing `environment="staging"` to `environment="production"` in the configuration does not modify stored history; new scrapes will create series carrying the new label. Old data can still be queried within retention, but the old series no longer receives new samples.

Therefore, labels must have clear semantics and be **stable over time**. Unintentional changes to `team`, `region`, or `instance` can cause churn, increase stored series, and leave graphs with multiple lines or "breaks" across groups.

## 6. Docker Compose Lab: Two Jobs and Static Labels

This lab demonstrates **Prometheus self-scraping** and **a Python application emitting metrics**. All files below are examples that learners create in a **separate lab directory**, not files to add to the documentation module. Docker/Compose and the ability to pull images and the `prometheus-client` library are required.

### 6.1. File `app.py`

~~~python
import random
import time
from prometheus_client import Counter, Gauge, start_http_server

REQUESTS = Counter(
    "checkout_requests",
    "Total completed simulated checkout requests.",
    ["route", "result"],
)
IN_FLIGHT = Gauge(
    "checkout_requests_in_flight",
    "Number of requests being processed.",
)

REQUESTS.labels(route="/checkout", result="success")
REQUESTS.labels(route="/checkout", result="error")
start_http_server(8000, addr="0.0.0.0")

while True:
    IN_FLIGHT.inc()
    try:
        time.sleep(random.uniform(0.05, 0.3))
        result = "error" if random.random() < 0.1 else "success"
        REQUESTS.labels(route="/checkout", result=result).inc()
    finally:
        IN_FLIGHT.dec()
    time.sleep(0.3)
~~~

Notably, the application only instruments the `route` and `result` labels. The `environment`, `team`, `job`, and `instance` labels will be added by Prometheus during scraping.

### 6.2. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
        labels:
          environment: lab
          team: platform

  - job_name: checkout-api
    metrics_path: /metrics
    static_configs:
      - targets:
          - "sample-app:8000"
        labels:
          service: checkout
          environment: lab
          team: payments
~~~

**Explanation:** `localhost:9090` in the `prometheus` job is used to self-scrape from inside the Prometheus container itself. `sample-app:8000` in the `checkout-api` job is the service name in Docker Compose, resolvable within the Compose network. Labels in the configuration are fixed for the group, not data emitted by the application.

### 6.3. File `compose.yaml`

~~~yaml
services:
  sample-app:
    image: python:3.12-slim
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro
    ports:
      - "127.0.0.1:8000:8000"

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"

volumes:
  prometheus-data:
~~~

In the lab, bind ports to `127.0.0.1` to avoid accidentally exposing endpoints to external networks. Two containers on the same Compose network can still communicate via service hostnames. Do not use a configuration that opens the HTTP API unprotected on the Internet; production should pin image versions, build fixed dependencies, secure the network/API, and allocate sufficient resources/retention.

Start from the directory containing the three files:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=40 prometheus
~~~

Validate the configuration inside the container:

~~~bash
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

`promtool check config` validates syntax and structure, but does **not** prove that a target is reachable. The Python app needs to install its dependency when the container first starts; the target may temporarily appear `DOWN` before `sample-app` is actually ready.

### 6.4. Inspecting Targets and Labels in Prometheus

Open from the host:

~~~text
http://127.0.0.1:9090/targets
~~~

| Job | Scrape endpoint | Labels to observe |
| --- | --- | --- |
| `prometheus` | `http://localhost:9090/metrics` | `job="prometheus"`, `instance="localhost:9090"`, `environment="lab"`, `team="platform"` |
| `checkout-api` | `http://sample-app:8000/metrics` | `job="checkout-api"`, `instance="sample-app:8000"`, `service="checkout"`, `environment="lab"`, `team="payments"` |

Once the application is ready and scraping succeeds, both targets should show **UP**. You can verify immediately in PromQL:

~~~promql
up

up{job="checkout-api",service="checkout",environment="lab"}

checkout_requests_total{job="checkout-api"}

sum by (service, environment) (
  rate(checkout_requests_total{job="checkout-api"}[1m])
)

checkout_requests_in_flight{job="checkout-api"}
~~~

For a Counter metric, at least two appropriate samples are needed in the window before `rate()` returns a useful result. Since the lab scrapes every 10 seconds, wait a few cycles and check the queries. The raw `checkout_requests_total` result can split into `result="success"` and `result="error"` series; both carry the target labels from `static_configs`.

Inspect via API:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets'
~~~

An active target in the API typically has fields such as `discoveredLabels`, `labels`, `scrapeUrl`, `health`, and `lastError`. Content varies by Prometheus version; compare labels **before/after relabeling** and actual scrape errors.

### 6.5. Testing Label Changes and Understanding Series Churn

In the **lab**, change `team: payments` to `team: checkout-platform` in `prometheus.yml`, then check and reload:

~~~bash
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
docker compose restart prometheus
~~~

After a few scrape cycles, run `checkout_requests_total{job="checkout-api"}`. You will see a new series with `team="checkout-platform"`. The old series carrying `team="payments"` can still be viewed on historical charts, but will stop receiving new samples.

**Why?** Changing a target label creates a **different series identity**. Prometheus does not rewrite historical labels already stored in the TSDB. Avoid unnecessary label changes in production to reduce churn.

Finish the lab:

~~~bash
docker compose down
~~~

`docker compose down` by default **does not delete named volumes**; lab data can be preserved. Do not add a volume deletion option if you need to preserve the TSDB.

## 7. Limitations of Static Target Lists

`static_configs` is suitable for a small, relatively stable number of endpoints, but does not automatically add or remove addresses when:

- A Kubernetes Pod is replaced by a Pod with a new IP.
- Autoscaling creates or removes replicas.
- VM infrastructure or migrations change DNS or ports.
- An operations team manages hundreds or millions of endpoints and cannot update YAML manually.

**Caution with load balancers:** scraping a single address in front of multiple replicas does **not** mean collecting from every replica individually. Each scrape can hit a different backend; Counters from independent replicas can jump up and down unpredictably within the same `instance` series, breaking `rate()`. When per-replica metrics are needed, scrape **each replica individually** with a stable identifying label.

### 7.1. Comparing Target Discovery Methods

| Mechanism | How the target list is obtained | When to use? |
| --- | --- | --- |
| `static_configs` | Targets and labels written directly in `prometheus.yml` | Self-scraping, labs, rarely changing services |
| `file_sd_configs` | Reads target groups from JSON/YAML files, auto-updates via file watch/refresh | When an external system generates the endpoint list |
| `dns_sd_configs` | Fetches targets from DNS records | Endpoints dynamically published via suitable DNS records |
| `kubernetes_sd_configs` | Discovery via the Kubernetes API and metadata | Frequently changing Pods/services/endpoints |
| Other cloud discovery | Fetches lists via platform APIs | VMs, autoscaling, or cloud-native environments |

Switching to dynamic discovery does not eliminate label design requirements. Discovery metadata must be mapped via `relabel_configs` into safe, low-churn labels; do not automatically store all high-cardinality metadata in the TSDB.

### 7.2. Conceptual Equivalent Example with File SD

With `file_sd_configs`, instead of declaring all targets in `prometheus.yml`, you can reference a file:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    file_sd_configs:
      - files:
          - /etc/prometheus/discovery/checkout-targets.json
        refresh_interval: 1m
~~~

Contents of `checkout-targets.json`:

~~~json
[
  {
    "targets": [
      "checkout-01.internal.example:8000",
      "checkout-02.internal.example:8000"
    ],
    "labels": {
      "service": "checkout",
      "environment": "staging",
      "team": "payments"
    }
  }
]
~~~

The **targets + labels** target group structure is similar to `static_configs`, but the list source resides in an external file. If using Docker/Kubernetes, the file must be mounted at a **path visible to the Prometheus process** with appropriate read permissions. Do not configure duplicate scrapes of the same endpoints in both static and file discovery unless duplicate ingestion is actually intended.

## 8. Cardinality and Data Safety of Labels

Static labels are attached to many metrics of a target. If an exporter exposes 500 series and Prometheus scrapes 10 instances, there can be around 5,000 series distinguished by `instance`. Adding a fixed `environment="production"` label does not double the existing series count; however, changing a label value creates **new series**, increasing historical churn.

For example, 20 instances × 50 route templates × 5 status classes = **5,000 series** if all combinations occur. Scraping every 15 seconds equates to roughly **20,000 samples/minute** for that single metric when all series are continuously emitted, excluding other metrics and overhead.

| Label | What to do? | Notes |
| --- | --- | --- |
| `service` | Use a managed, stable name | Used for SLI aggregation |
| `environment` | Use a small set: dev/staging/production | Environment analysis and comparison |
| `team` | Use when routing/ownership is needed | Needs clear convention when ownership changes |
| `region`/`cluster` | Use when regional/cluster breakdown is needed | Bound the value set |
| `instance` | Keep targets distinct; prefer default when appropriate | Do not assign one value to all replicas |
| `user_id`, `request_id`, `email` | **Do not put in labels** | Risks leaking PII and causes high cardinality |
| `password`, `token`, `api_key` | **Never put in labels** | Can be stored in TSDB/API/alerts |
| Frequently changing `deployment_id` | Consider carefully | Creates unnecessary series churn |

Do not treat `static_configs.labels` as a place to store credentials. Scrape authentication details must be configured in dedicated fields such as `basic_auth.password_file` or `authorization.credentials_file`, with proper filesystem permissions and secure transport.

## 9. Troubleshooting Step by Step

| Symptom | Possible cause | Check/remediation |
| --- | --- | --- |
| `promtool check config` reports error | Wrong YAML indentation, `labels` at wrong level, `targets` not a list | Fix scrape job/static group structure |
| Job not visible on `/targets` | Config not loaded, wrong file mounted, not reloaded | Check `--config.file`, logs, config status |
| Target exists but `DOWN` | DNS, port, timeout, TLS/auth, HTTP endpoint returns error | Inspect `lastError` and `scrapeUrl` |
| Target is `localhost` in a container | Address points to the Prometheus container | Replace with hostname/address reachable from Prometheus |
| `UP` but missing app metrics | App not exposing metrics, metric relabel drop, wrong selector | Check `/metrics`, raw metrics, `metric_relabel_configs` |
| `service`/`environment` missing | Labels placed in wrong group, target relabel drop | Compare `discoveredLabels` and `labels` |
| Conflicting `environment` label | Collision with label exposed by exporter; `honor_labels` | Define label source ownership; check `exported_environment` |
| Query `up{job="..."}` is empty | Wrong job name, target dropped/not yet scraped or stale | Check raw `up` and Targets |
| Counter spikes/resets when scraping an LB | Each scrape hits a different replica | Scrape each replica individually, do not share identity |
| Dashboard shows old and new lines after changing team | Changing label changes series identity | Limit label churn, inspect time range |
| TSDB/CPU increases after adding targets | Too many series, dynamic labels, or duplicate scraping | Check `prometheus_tsdb_head_series`, scrape samples, config |

**Quick investigation workflow:** first check config and target discovery, next target labels and `up` status, then raw metrics, PromQL, Grafana, and rules. Do not edit `rate()` expressions when the root cause is an incorrect target address or failed scrape.

## 10. Integration with Recording and Alerting Rules

### 10.1. Recording Rule Leveraging Static Labels

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(checkout_requests_total[5m])
          )
~~~

The recording rule creates a new series carrying the `requests/second` rate by `service` and `environment`. It does not turn the source Counter into another Counter; this is a quantity that can go up or down. Control the output labels to avoid generating large additional cardinality.

### 10.2. Alerting Rule for Target DOWN

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutTargetDown
        expr: |
          up{job="checkout-api"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Cannot scrape checkout at {{ $labels.instance }}"
          description: "Environment={{ $labels.environment }}; check Targets to inspect the endpoint."
~~~

Prometheus evaluates the rule and sends alerts to Alertmanager as configured; Alertmanager can route by `team`, `severity`, or `environment` if the corresponding labels are present on the alert.

**Limitation:** if a target is completely removed from the configuration, there may be **no `up=0` series** to trigger this alert. If Prometheus stops completely, it also cannot self-evaluate and send alerts. Production should have appropriate expected targets/replicas conditions or external monitoring.

### 10.3. Grafana Breakdown by Environment

~~~promql
sum by (service, environment) (
  rate(checkout_requests_total{job="checkout-api"}[5m])
)
~~~

With labels from static groups, Grafana can plot one request rate line per `service/environment` without the application needing to know its deployment location. If a panel shows `No data`, test the raw metric in Prometheus and verify labels and time range before adjusting Grafana.

## 11. Exercises and Self-Check Questions

**Exercise 1.** Write an `inventory-api` job containing two staging targets and two production targets, all having `service=inventory`, `team=core` but differing in `environment`. Why use two groups in the same job?

**Exercise 2.** An application only exposes `http_requests_total{route="/health",status="200"}`. The job has `job_name: inventory-api`, target `inventory-01:8000`, and static label `environment: staging`. What labels might the result carry after scraping?

**Exercise 3.** Prometheus and the exporter run in two containers on the same Compose network. Why does `targets: ["localhost:8000"]` fail even though the host browser opens `http://localhost:8000/metrics`?

**Exercise 4.** `static_configs` has staging and production targets, but `relabel_configs` keeps only `environment="production"`. Which targets will still receive HTTP scrapes?

**Exercise 5.** The exporter exposes `environment="local"` while the static group sets `environment="production"`. Distinguish `honor_labels: false` and `honor_labels: true`.

**Exercise 6.** A metric has 12 instances × 20 route templates × 4 status classes. Calculate the maximum series and samples/minute if all series are emitted every 30 seconds.

**Exercise 7.** Why does changing `team` from `payments` to `checkout-platform` create a new series? Is old data rewritten?

**Exercise 8.** Why might the alert `up{job="checkout-api"} == 0` fail to detect targets removed from config? Suggest an independent source of comparison.

**Exercise 9.** Why can scraping a load balancer in front of three replicas cause Counters to fluctuate abnormally? How should the target model be changed?

**Exercise 10.** When should you switch from `static_configs` to `file_sd_configs` or Kubernetes service discovery?

**Suggested answers:** (1) Group by shared labels; a single job still shares the same scrape settings. (2) `route`/`status` from the app, default `job`/`instance`, `environment` from the static group. (3) `localhost` points to the network namespace of the Prometheus container. (4) Production only. (5) By default the target label is kept and the metric label may be renamed to `exported_environment`; `honor_labels: true` prioritizes the exporter value. (6) `12 × 20 × 4 = 960 series`, two scrapes/minute ≈ **1,920 samples/minute**. (7) Labels are part of identity; history is not altered. (8) A target removed from the list will no longer have `up=0`; an expected-replica/discovery source or external monitoring is needed. (9) Replicas have independent Counters, so scrape each replica individually and keep separate `instance` values. (10) When addresses/replicas change continuously, automatic updates are needed, or discovery metadata is useful.

## 12. Conclusion and References

`static_configs` is the simplest mechanism to supply **targets + labels** to Prometheus. Each static group bundles targets with shared labels, while each scrape job defines how to reach endpoints (interval, scheme, path, authentication...). Static labels become part of the series identity and are key for slicing by service, environment, region, and team, while avoiding secrets, PII, and excessive label churn.

Remember the pipeline **static targets → target relabeling → scrape → label merging → metric relabeling → TSDB → PromQL**. Verify on `/targets` and `up` before concluding a query or Grafana is broken. When infrastructure autoscales, transition to dynamic discovery while keeping the same principles for labels, cardinality, and instance identification.

Official Prometheus documentation for verifying syntax according to the version in use:

- [Configuration: scrape_config, static_config, relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).
- [PromQL querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [File-based service discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#file_sd_config).
- [Metric and label naming practices](https://prometheus.io/docs/practices/naming/).
