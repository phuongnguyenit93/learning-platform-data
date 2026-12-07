# Scraping Multiple Application Instances with Consistent Service and Environment Labels

## 1. Project Problem Statement

An e-commerce platform runs two services, `checkout` and `catalog`. Each service has two instances for load serving and fault tolerance:

| Service | Instances | Environment | Owning team |
| --- | --- | --- | --- |
| `checkout` | `checkout-1`, `checkout-2` | `staging` | `payments` |
| `catalog` | `catalog-1`, `catalog-2` | `staging` | `commerce` |

The SRE team needs to collect metrics from all four instances into a single Prometheus server, then answer operational questions:

- Which instances are being scraped successfully?
- What is the total request rate for each service?
- Does the staging environment have an abnormal HTTP 5xx ratio or p95 latency?
- When an instance stops, does the dashboard pinpoint the exact service and instance?
- When adding a third instance, do labels remain consistent without editing every dashboard?
- When a new metric appears, could the configuration accidentally create excessive cardinality?

This is a capstone hands-on project for the `OBSERVABILITY_METRICS_PROMETHEUS` module. Learners will set up four synthetic applications, Prometheus, Alertmanager, and Grafana; configure scraping, target relabeling, and recording/alerting rules; build dashboards by service/environment; generate synthetic traffic; inject failures; and verify acceptance.

**Expected outcome:** every application sample carries a consistent label contract, containing at minimum `job`, `instance`, `instance_id`, `service`, `environment`, and bounded-domain metric labels. Operators can aggregate by service/environment or drill down to a single instance without writing per-container queries.

### 1.1. Learning Objectives

Upon completing the project, learners will be able to:

1. Design a shared **label contract** across multiple instances and services.
2. Distinguish exporter-emitted labels from Prometheus-assigned target labels.
3. Use static service discovery in Docker Compose and explain how to replace it with Kubernetes/dynamic service discovery.
4. Use `relabel_configs` to derive a stable `instance_id` from the target address.
5. Keep `service` and `environment` consistent across all series without duplicating label logic inside every metric.
6. Understand the order of scrape, target relabeling, HTTP scrape, metric relabeling, and local TSDB.
7. Create recording rules aggregating RPS and error ratio by service/environment.
8. Create alerts for instance DOWN, high error ratio, and high p95 latency.
9. Integrate Alertmanager and verify notifications via a lab webhook sink.
10. Build a Grafana dashboard covering overview, per-service, per-instance, and telemetry health.
11. Verify label coverage, missing targets, cardinality, and the impact of adding an instance.
12. Write a runbook and evidence-backed acceptance criteria.

### 1.2. Scope

| Component | Included in project | Purpose |
| --- | --- | --- |
| 4 app instances | Yes | Same codebase, different instance configuration |
| Exporter `/metrics` | Yes | Synthetic Counter, Histogram, Gauge |
| Prometheus | Yes | Scrape, discovery, relabeling, TSDB, PromQL |
| Alertmanager | Yes | Grouping, routing, and webhook delivery |
| Webhook sink | Yes | Log notifications in the lab console |
| Grafana | Yes | Datasource and operational dashboard |
| Kubernetes Operator | Extension | Mapping to ServiceMonitor/PodMonitor |
| Remote storage | Extension | Discussing `remote_write` and label consistency |
| HA Prometheus/Thanos/Mimir | Outside base lab | Scaling direction and dedup risks |

The lab uses only synthetic data, connects to no real systems, and requires no production credentials. Sample configurations must be reviewed and image versions/secrets pinned before use in an enterprise environment.

## 2. Overall Architecture

### 2.1. Component Diagram

~~~mermaid
flowchart TB
    subgraph APPS["Docker network: monitoring"]
      C1["checkout-1<br/>app :8080 / metrics :9100"]
      C2["checkout-2<br/>app :8080 / metrics :9100"]
      K1["catalog-1<br/>app :8080 / metrics :9100"]
      K2["catalog-2<br/>app :8080 / metrics :9100"]
    end
    P["Prometheus<br/>service discovery + relabel<br/>scrape + TSDB + rules"]
    AM["Alertmanager<br/>group + route"]
    SINK["Webhook sink<br/>lab notifications"]
    G["Grafana<br/>datasource + dashboard"]
    C1 -->|"scrape"| P
    C2 -->|"scrape"| P
    K1 -->|"scrape"| P
    K2 -->|"scrape"| P
    P -->|"alerts"| AM
    AM -->|"webhook"| SINK
    G -->|"PromQL / HTTP API"| P
~~~

Prometheus actively scrapes targets; exporters do not push metrics to Prometheus. Each application exposes an HTTP API on port `8080` to generate synthetic requests and a metrics endpoint on port `9100` for Prometheus to scrape. Grafana queries Prometheus; Alertmanager receives alerts from Prometheus and sends webhooks to the internal sink.

### 2.2. Data and Label Flow

~~~text
Application event
  → Python client library Counter/Histogram
  → exporter /metrics
  → Prometheus target discovery
  → relabel_configs (target labels)
  → HTTP scrape + parse
  → metric_relabel_configs (if configured)
  → local TSDB
  → PromQL / recording rules
  → Grafana panels
  → alerting rules → Alertmanager → webhook sink
~~~

Labels `service`, `environment`, and `team` are declared at the **target level** in Prometheus `static_configs`, because they represent application/target metadata. `instance_id` is derived from `__address__` during the target relabel stage. The exporter only emits per-observation labels such as `method`, `code`, and `operation`; it does not repeat `service` and `environment` on every metric.

### 2.3. Responsibility Boundaries

| Component | Responsible for | Should NOT be used to |
| --- | --- | --- |
| Exporter | Defining metrics, types, bounded event labels | Guess cluster/environment from hostname when platform manages metadata |
| Service discovery | Finding target addresses and metadata | Replace the metric contract |
| `relabel_configs` | Selecting/modifying target labels before scraping | Drop individual metric samples |
| `metric_relabel_configs` | Filtering/modifying sample labels after scraping, before local ingestion | Change target discovery or label unscraped targets |
| TSDB | Storing series/samples | Infer service/team semantics |
| PromQL | Selecting, transforming, and aggregating series | Backfill unscraped data |
| Grafana | Querying, transforming, formatting, and displaying | Fix raw labels stored in TSDB |
| Alertmanager | Grouping, routing, inhibiting, silencing, and notifying | Collect metrics or evaluate PromQL |

## 3. Designing the Label Contract Before Implementation

### 3.1. Target Label Contract

| Label | Source | Example | Value domain | Purpose |
| --- | --- | --- | --- | --- |
| `job` | Prometheus scrape config | `app-instances` | A stable job name | Group scrape targets |
| `instance` | Auto-attached by Prometheus from target address | `checkout-1:9100` | A scrape address | Identify target endpoint |
| `instance_id` | Target relabeling | `checkout-1` | A stable lab ID | Drill down / match inventory |
| `service` | Target metadata | `checkout`, `catalog` | Approved service list | Aggregate by service |
| `environment` | Target metadata | `staging` | `dev`, `staging`, `production` per policy | Distinguish environments |
| `team` | Target metadata | `payments`, `commerce` | Registered team | Ownership/routing |
| `method` | Exporter | `GET` | `GET`, `POST` | Request breakdown |
| `code` | Exporter | `200`, `500` | HTTP status class/allowlist | Error ratio |
| `operation` | Exporter | `ok`, `error`, `slow` | Three synthetic operations | Distinguish lab scenarios |

All instances of the same service must use the same `service` and `environment`. `instance` and `instance_id` differ across targets. The `team` label is kept consistent within a service; if ownership changes, follow a controlled metadata change process.

### 3.2. Which Labels Are Identity vs. Dimensions?

A Prometheus time series is identified by its **metric name and full label set**. Changing even one label value creates a different series. In this project:

- `service`, `environment`, and `instance_id` are dimensions with finite expected cardinality.
- `method`, `code`, and `operation` are metric dimensions, also bounded.
- `instance` depends on target inventory; series count scales with instance count.
- Never use `request_id`, `user_id`, `email`, URLs containing IDs, trace IDs, or raw exception messages as labels.

Good example:

~~~text
app_http_requests_total{
  job="app-instances",
  service="checkout",
  environment="staging",
  instance_id="checkout-1",
  method="GET",
  code="500",
  operation="error"
}
~~~

Bad example:

~~~text
app_http_requests_total{
  user_id="user-849302",
  request_id="req-20261206-...",
  path="/orders/849302"
}
~~~

The three dynamic labels in the second example can create nearly as many series as requests/users, inflating RAM, WAL, disk, and query cost while potentially storing sensitive data in TSDB.

### 3.3. Do Not Repeat Metadata in the Exporter When Prometheus Owns It

In this project, the exporter does **not** expose `service` and `environment` labels. Prometheus attaches them from target metadata. This enables:

- Reusing the same binary/container across `checkout` and `catalog`.
- Changing environments via scrape metadata without changing code.
- Applying one consistent labeling rule across all metrics from a target.
- Preventing instances of the same service from declaring conflicting environments.

If an exporter emits a `service` label colliding with a target label, Prometheus's default `honor_labels: false` keeps the target label and handles the conflicting label using the `exported_...` mechanism. Do not rely on this mechanism to patch schema; establish **one source of truth for metadata** and avoid conflicts.

### 3.4. Normalization Rules

- Use lowercase and one consistent naming convention: `checkout`, not a mix of `Checkout`/`check-out`.
- `environment` must come from inventory/deployment metadata, not be guessed from part of a hostname in production.
- `instance_id` must be stable enough for investigation, without embedding a Pod UID if the goal is long-lived logical identity.
- Do not substitute `job` for `service` if a service has multiple scrape jobs; each label has a distinct meaning.
- Do not drop `service`/`environment` in `metric_relabel_configs` when dashboards, recording rules, and alert routing depend on them.
- Use identical label names and casing across all services.

## 4. Project Directory Structure

Create a dedicated sandbox directory, e.g. `prometheus-multi-instance-lab/`:

~~~text
prometheus-multi-instance-lab/
├── compose.yaml
├── app/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── prometheus/
│   ├── prometheus.yml
│   └── rules/
│       └── app-rules.yml
├── alertmanager/
│   └── alertmanager.yml
├── alert-sink/
│   └── alert_sink.py
└── grafana/
    └── provisioning/
        └── datasources/
            └── prometheus.yml
~~~

The files in the following sections are sample contents for learners to create in their own lab directory. This article does not create extra repository files outside the assigned Markdown. Docker images are pinned in examples for reproducibility; in real deployments, choose organization-approved, scanned, and tested versions.

## 5. Building a Shared Synthetic Exporter for All Instances

### 5.1. File `app/requirements.txt`

~~~text
prometheus-client==0.21.1
~~~

Pin the library version in the lab for stable exposition output. In real projects, update dependencies via the development team's lockfile/security review process.

### 5.2. File `app/Dockerfile`

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

ENV PYTHONUNBUFFERED=1
EXPOSE 8080 9100
USER 10001
CMD ["python", "app.py"]
~~~

The image runs as a non-root user. Two ports: `8080` for the synthetic HTTP app and `9100` for Prometheus metrics. Only the application ports need to be published to the host for traffic generation; the metrics port only needs to reside inside the Docker network.

### 5.3. File `app/app.py`

~~~python
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from prometheus_client import Counter, Gauge, Histogram, start_http_server


APP_INSTANCE = os.environ.get("APP_INSTANCE", "unknown")

# Exporter only emits bounded event dimensions.
# service/environment/instance are attached by Prometheus at target level.
REQUESTS = Counter(
    "app_http_requests",
    "Synthetic HTTP requests handled by this application instance.",
    ["method", "code", "operation"],
)

REQUEST_DURATION = Histogram(
    "app_request_duration_seconds",
    "Synthetic request duration in seconds.",
    ["method", "operation"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

APP_READY = Gauge(
    "app_ready",
    "Whether this synthetic application process is ready.",
)
APP_READY.set(1)

# Pre-initialize bounded label tuples so metrics have 0 samples from startup.
# This is an intentional choice for the lab contract.
for operation, code in (
    ("ok", "200"),
    ("error", "500"),
    ("slow", "200"),
):
    REQUESTS.labels(method="GET", code=code, operation=operation)
    REQUEST_DURATION.labels(method="GET", operation=operation)


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/healthz":
            return self.respond(200, "ok\n")

        operations = {
            "/work/ok": ("ok", "200", 0.02),
            "/work/error": ("error", "500", 0.05),
            "/work/slow": ("slow", "200", 0.80),
        }
        if path not in operations:
            return self.respond(404, "not found\n")

        operation, code, delay = operations[path]
        started = time.monotonic()
        time.sleep(delay)
        elapsed = time.monotonic() - started

        REQUESTS.labels(
            method="GET",
            code=code,
            operation=operation,
        ).inc()
        REQUEST_DURATION.labels(
            method="GET",
            operation=operation,
        ).observe(elapsed)

        status = int(code)
        return self.respond(status, f"operation={operation}\n")

    def log_message(self, fmt, *args):
        # Do not log arbitrary request paths or query strings.
        print(f"[{APP_INSTANCE}] request completed", flush=True)


if __name__ == "__main__":
    start_http_server(9100, addr="0.0.0.0")
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print(f"starting instance={APP_INSTANCE}", flush=True)
    server.serve_forever()
~~~

**Contract explanation:** `Counter` is declared with the name `app_http_requests`; the Python client exposes the `_total` suffix as `app_http_requests_total`. Histogram exposes `_bucket`, `_sum`, and `_count`. Label tuples are initialized at startup, allowing dashboards to observe 0 values before traffic arrives. When uninitialized, absence differs from zero; this project chooses pre-initialization because `operation` has three bounded values and the metric contract expects presence.

`service`, `environment`, `team`, and `instance_id` are not generated by the exporter. Prometheus attaches them to all scraped series. Thus the same image serves all four instances without producing code-driven label differences.

### 5.4. Three Endpoints for Traffic Generation

| Endpoint | HTTP status | Simulated latency | Metric labels |
| --- | ---: | ---: | --- |
| `/work/ok` | 200 | ~20 ms | `operation="ok"` |
| `/work/error` | 500 | ~50 ms | `operation="error"` |
| `/work/slow` | 200 | ~800 ms | `operation="slow"` |

`/healthz` does not increment business request counters. Other paths return 404 without creating new operation labels. This design keeps label values bounded and lets us test histograms and error ratios without hard-to-reproduce randomness.

## 6. Configuring Prometheus to Scrape Four Instances

### 6.1. File `prometheus/prometheus.yml`

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager:9093

scrape_configs:
  - job_name: app-instances
    honor_labels: false
    static_configs:
      - targets:
          - checkout-1:9100
          - checkout-2:9100
        labels:
          service: checkout
          environment: staging
          team: payments

      - targets:
          - catalog-1:9100
          - catalog-2:9100
        labels:
          service: catalog
          environment: staging
          team: commerce

    relabel_configs:
      - source_labels: [__address__]
        regex: '([^:]+):9100'
        target_label: instance_id
        replacement: '$1'
~~~

### 6.2. Why Does This Configuration Produce Consistent Labels?

- All four targets share `job="app-instances"`, giving them a common job identity.
- Both checkout targets sit in one static target group with `service="checkout"`, `environment="staging"`, and `team="payments"`.
- Both catalog targets sit in another target group with `service="catalog"`, `environment="staging"`, and `team="commerce"`.
- Prometheus automatically attaches `instance` from the target address, e.g. `checkout-1:9100`.
- `relabel_configs` derives `instance_id` from `__address__`, e.g. `checkout-1`.
- The exporter does not emit `service`, `environment`, `team`, or `instance_id`, so there are no competing metadata sources.

The regex `([^:]+):9100` fits lab DNS names and does not handle IPv6 addresses containing colons. If targets are IPv6 or use dynamic ports, design dedicated regex/relabel rules and verify against actual target labels.

### 6.3. Target Relabeling Runs Before Scraping

In Prometheus, internal labels such as `__address__` exist during target processing. `relabel_configs` executes before the HTTP scrape request is sent. `__meta_*` labels provided by service discovery are also commonly used here. Internal labels starting with `__` are not retained as regular series labels unless explicitly mapped to target labels.

Target relabel example:

~~~yaml
relabel_configs:
  - source_labels: [__address__]
    regex: '([^:]+):9100'
    target_label: instance_id
    replacement: '$1'
~~~

This is the proper place to derive `instance_id` from target metadata. Never use `metric_relabel_configs` to rewrite target addresses or filter target discovery.

### 6.4. Do Not Add `metric_relabel_configs` Unless Required

The base project **does not need** metric filtering. When dropping debug metrics is required, add a narrowly scoped rule:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'app_debug_.*'
    action: drop
~~~

This rule drops samples starting with `app_debug_` after scraping and before local TSDB ingestion; the target can still be `up=1`. Do not use broad allowlists or drop `service`/`environment` to fix dashboards. Measure impact via `scrape_samples_scraped` and `scrape_samples_post_metric_relabeling`, and verify required metrics remain intact.

### 6.5. Static Discovery Is a Lab Choice, Not the Production Default

Docker Compose DNS lets Prometheus resolve service names on the lab network. In production:

- Kubernetes typically uses Kubernetes service discovery or Prometheus Operator.
- VMs/cloud may use cloud service discovery, `file_sd`, or DNS SD.
- `service`/`environment`/`team` metadata should come from managed inventory, deployment metadata, or governed selectors.
- When a target disappears from discovery, its `up` series can become stale/absent; do not rely solely on `up == 0` to detect targets removed from inventory.

## 7. Recording Rules and Alerting Rules

### 7.1. File `prometheus/rules/app-rules.yml`

~~~yaml
groups:
  - name: app.recording
    interval: 15s
    rules:
      - record: service_environment_team:app_http_requests:rate5m
        expr: |
          sum by (service, environment, team) (
            rate(app_http_requests_total[5m])
          )

      - record: service_environment_team:app_http_5xx:ratio_rate5m
        expr: |
          sum by (service, environment, team) (
            rate(app_http_requests_total{code=~"5.."}[5m])
          )
          /
          clamp_min(
            sum by (service, environment, team) (
              rate(app_http_requests_total[5m])
            ),
            1e-9
          )

  - name: app.alerts
    interval: 15s
    rules:
      - alert: AppInstanceDown
        expr: up{job="app-instances"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Application instance is not scrapeable"
          description: "{{ $labels.service }} / {{ $labels.instance_id }} in {{ $labels.environment }} is down."

      - alert: AppHigh5xxRatio
        expr: |
          (
            sum by (service, environment, team) (
              rate(app_http_requests_total{code=~"5.."}[5m])
            )
            /
            clamp_min(
              sum by (service, environment, team) (
                rate(app_http_requests_total[5m])
              ),
              1e-9
            )
          )
          and on (service, environment, team)
          (
            sum by (service, environment, team) (
              rate(app_http_requests_total[5m])
            ) > 0.1
          )
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "HTTP 5xx ratio is high"
          description: "{{ $labels.service }} in {{ $labels.environment }} has a 5xx ratio above 5%."

      - alert: AppHighP95Latency
        expr: |
          histogram_quantile(
            0.95,
            sum by (le, service, environment, team) (
              rate(app_request_duration_seconds_bucket[5m])
            )
          ) > 0.5
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Application p95 latency is high"
          description: "{{ $labels.service }} p95 latency exceeded 0.5 seconds."
~~~

### 7.2. Why Record by `service`/`environment`/`team`?

`sum by (service, environment, team)` merges instances of the same service within the same environment and ownership. It drops `instance`, `instance_id`, `method`, `code`, and `operation` from the output because those dimensions are unnecessary for top-level KPIs.

This ensures:

- Overview dashboards do not repeat queries per instance.
- Recording rule names describe aggregation level and metric.
- Ratio alerts keep numerator and denominator across identical label dimensions.
- Alert expressions compute directly from raw samples so they do not depend on evaluation order between two rule groups; the ratio recording rule is retained for dashboards.
- Output series count is smaller than queries retaining all instance/operation labels.

For per-instance panels, query the raw metric and group by `instance_id`; do not stuff `instance` into aggregate recording rules.

### 7.3. Why Does the Ratio Use `clamp_min` and a Volume Guard?

If total request rate is 0, division can produce NaN/Inf or unhelpful results. `clamp_min(..., 1e-9)` guards division in the recording expression. The alert additionally requires total traffic `> 0.1` requests/s over 5 minutes so it does not fire on a high ratio computed from a tiny sample size.

In production, define an explicit **no traffic** policy. Zero requests on a service may be normal in a test environment or a routing outage in production. Never treat `clamp_min` as telemetry absence detection.

### 7.4. Alert Conditions and Detection Delay

`AppInstanceDown` only detects targets still in the scrape pool whose scrapes fail (`up=0`). If a target is completely removed from service discovery, its `up` series may disappear; an independent expected inventory/target coverage monitor is needed.

`AppHigh5xxRatio` uses a `rate(...[5m])` window and `for: 2m`. Thus the alert does not fire immediately after one 500 request. Learners must send sufficient error traffic, wait for scrapes/evaluations, and satisfy the `for` duration; this is intentional to reduce noise.

`AppHighP95Latency` computes p95 from classic histogram buckets. Preserve the `le` label in `sum by` so `histogram_quantile` has bucket boundaries. Never average per-instance p95s.

### 7.5. Validating Configuration and Rules

~~~bash
docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check rules /etc/prometheus/rules/app-rules.yml
~~~

`promtool` checks syntax and structure; it does not prove target labels are right, traffic has occurred, or alerts route to the right receiver. Those require runtime verification after startup.

## 8. Alertmanager and the Webhook Sink

### 8.1. File `alertmanager/alertmanager.yml`

~~~yaml
global:
  resolve_timeout: 5m

route:
  receiver: lab-webhook
  group_by:
    - alertname
    - service
    - environment
    - instance_id
  group_wait: 10s
  group_interval: 1m
  repeat_interval: 2h

receivers:
  - name: lab-webhook
    webhook_configs:
      - url: http://alert-sink:8080/alerts
        send_resolved: true
~~~

The lab uses an internal receiver so learners can inspect payloads. `group_wait`, `group_interval`, and `repeat_interval` govern notification cadence; they are not the same as `scrape_interval` or `evaluation_interval`.

### 8.2. File `alert-sink/alert_sink.py`

~~~python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/healthz":
            self.send_error(404)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok\n")

    def do_POST(self):
        if self.path != "/alerts":
            self.send_error(404)
            return

        length = int(self.headers.get("Content-Length", "0"))
        if length > 1024 * 1024:
            self.send_error(413)
            return

        payload = json.loads(self.rfile.read(length) or b"{}")
        for alert in payload.get("alerts", []):
            labels = alert.get("labels", {})
            annotations = alert.get("annotations", {})
            print(
                "alert status={status} name={name} service={service} "
                "environment={environment} instance={instance} summary={summary}".format(
                    status=alert.get("status", "unknown"),
                    name=labels.get("alertname", "unknown"),
                    service=labels.get("service", "unknown"),
                    environment=labels.get("environment", "unknown"),
                    instance=labels.get("instance_id", "service-level"),
                    summary=annotations.get("summary", ""),
                ),
                flush=True,
            )

        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"accepted\n")

    def log_message(self, fmt, *args):
        print(fmt % args, flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
~~~

The webhook sink prints only a bounded subset of fields; it does not dump the entire alert payload. This is a demo **without authentication/TLS**, intended strictly for the loopback lab network. Production receivers require AuthN, TLS/mTLS, access control, durable queue/state, rate limits, input validation, and log redaction.

### 8.3. Validating Alertmanager Config

~~~bash
docker compose run --rm --no-deps \
  --entrypoint /bin/amtool alertmanager \
  check-config /etc/alertmanager/alertmanager.yml
~~~

If your image places `amtool` at a different path, check the pinned image's shell/container documentation to locate the binary. Do not assume example paths apply to every image variant.

## 9. Grafana Datasource and Dashboard

### 9.1. File `grafana/provisioning/datasources/prometheus.yml`

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus-Lab
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    jsonData:
      timeInterval: 15s
~~~

The Grafana container reaches Prometheus over the Docker network via hostname `prometheus`. The host browser does not need to resolve this hostname; the browser opens Grafana on its published port.

### 9.2. Initializing the Dashboard

Open Grafana at `http://127.0.0.1:13000`, log in with the lab credentials in the Compose file, create a new dashboard, and choose datasource `Prometheus-Lab`. Create the following panels. Queries must maintain the same label contract; changing range or step must not silently alter KPI semantics.

#### Panel 1 — Target Health per Instance

~~~promql
up{job="app-instances"}
~~~

- Visualization: State timeline or Table.
- Legend/table columns: `service`, `environment`, `team`, `instance_id`, `instance`.
- Value `1` means scrape succeeded; `0` means target is known but scrape failed.
- If a target disappears from discovery completely, the `up` series can become stale/absent; the dashboard cannot automatically know expected targets without inventory.

#### Panel 2 — Scraped Instance Count by Service/Environment

~~~promql
count by (service, environment, team) (
  up{job="app-instances"}
)
~~~

Expected: checkout/staging/payments = 2; catalog/staging/commerce = 2.

#### Panel 3 — Healthy Instances by Service/Environment

~~~promql
count by (service, environment, team) (
  up{job="app-instances"} == 1
)
~~~

Place next to Panel 2 to compare known targets against successfully scraped targets. If all instances of a service are DOWN, the group may drop out of the healthy result; never interpret an empty group as zero traffic.

#### Panel 4 — Total Request Rate by Service

~~~promql
service_environment_team:app_http_requests:rate5m
~~~

- Visualization: Time series.
- Unit: requests/second.
- Legend: `{{service}} / {{environment}}`.
- This is a recording rule already summed across instances; do not sum it again in Grafana.

#### Panel 5 — Request Rate per Instance

~~~promql
sum by (service, environment, team, instance_id) (
  rate(app_http_requests_total[5m])
)
~~~

This panel uses raw series for drill-down. Compare the sum of instances against Panel 4 over the same evaluation window; discrepancies can arise when an instance lacks samples, a target is new/stale, or query times differ.

#### Panel 6 — HTTP 5xx Ratio

~~~promql
service_environment_team:app_http_5xx:ratio_rate5m
~~~

- Unit: Percent (0.0–1.0) when the query returns a fraction.
- Example threshold: 5%.
- Separate missing telemetry from the ratio by monitoring Panels 1 and 3.

#### Panel 7 — p95 Latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, environment, team) (
    rate(app_request_duration_seconds_bucket[5m])
  )
)
~~~

- Unit: seconds (or milliseconds if converted appropriately).
- Do not average per-instance p95s.
- Keep the `le` label inside `sum by` so `histogram_quantile` has bucket boundaries.

#### Panel 8 — Scrape Samples Before/After Metric Relabeling

~~~promql
scrape_samples_scraped{job="app-instances"}

scrape_samples_post_metric_relabeling{job="app-instances"}
~~~

These two metrics detect how many samples are dropped in the metric relabel stage. When the project configures no filter, the two values are usually equal; do not use a total difference to deduce which specific metric was dropped.

### 9.3. Template Variables

Create label-based variables:

| Variable | Suggested query | Multi-value |
| --- | --- | --- |
| `environment` | `label_values(up{job="app-instances"}, environment)` | Yes |
| `service` | `label_values(up{job="app-instances",environment=~"$environment"}, service)` | Yes |
| `instance_id` | `label_values(up{job="app-instances",service=~"$service"}, instance_id)` | Yes |

Apply filters consistently:

~~~promql
sum by (service, environment) (
  rate(app_http_requests_total{
    environment=~"$environment",
    service=~"$service",
    instance_id=~"$instance_id"
  }[5m])
)
~~~

When dashboard variables allow multiple selections, use regex matchers `=~` and verify query expansion. Do not allow empty or `All` variables to accidentally scan out-of-scope services/tenants.

### 9.4. Intentional Display Settings

- Default overview dashboard to Last 1h, with a refresh interval suited to 15s scrapes (e.g., 30s).
- Use a 5m window for RPS/ratio consistent with recording rules.
- Show `No data`/`Unknown` when telemetry is missing; do not convert null to 0.
- Per-instance panels must display `instance_id` to avoid showing identical `service` labels on multiple lines.
- Turn Stacking Off for instance-comparison charts; if stacking is enabled, clearly note the top line represents the cumulative sum.
- Document units and evaluation windows in panel titles/subtitles.
- For SLIs, prefer clear PromQL query semantics over hard-to-audit transformation chains.

## 10. Docker Compose: Connecting the Entire Project

### 10.1. File `compose.yaml`

~~~yaml
x-app-common: &app-common
  build:
    context: ./app
  restart: unless-stopped
  networks:
    - monitoring
  healthcheck:
    test:
      - CMD
      - python
      - -c
      - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2)"
    interval: 10s
    timeout: 3s
    retries: 5

services:
  checkout-1:
    <<: *app-common
    environment:
      APP_INSTANCE: checkout-1
    ports:
      - "127.0.0.1:18081:8080"

  checkout-2:
    <<: *app-common
    environment:
      APP_INSTANCE: checkout-2
    ports:
      - "127.0.0.1:18082:8080"

  catalog-1:
    <<: *app-common
    environment:
      APP_INSTANCE: catalog-1
    ports:
      - "127.0.0.1:18083:8080"

  catalog-2:
    <<: *app-common
    environment:
      APP_INSTANCE: catalog-2
    ports:
      - "127.0.0.1:18084:8080"

  alert-sink:
    image: python:3.12-slim
    command: ["python", "/app/alert_sink.py"]
    volumes:
      - ./alert-sink/alert_sink.py:/app/alert_sink.py:ro
    networks:
      - monitoring
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 5

  alertmanager:
    image: prom/alertmanager:v0.28.1
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
      - --storage.path=/alertmanager
    volumes:
      - ./alertmanager/alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager-data:/alertmanager
    networks:
      - monitoring
    ports:
      - "127.0.0.1:19093:9093"
    depends_on:
      alert-sink:
        condition: service_healthy

  prometheus:
    image: prom/prometheus:v3.5.0
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=24h
    volumes:
      - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./prometheus/rules:/etc/prometheus/rules:ro
      - prometheus-data:/prometheus
    networks:
      - monitoring
    ports:
      - "127.0.0.1:19090:9090"
    depends_on:
      checkout-1:
        condition: service_healthy
      checkout-2:
        condition: service_healthy
      catalog-1:
        condition: service_healthy
      catalog-2:
        condition: service_healthy
      alertmanager:
        condition: service_started

  grafana:
    image: grafana/grafana:11.5.2
    environment:
      GF_SECURITY_ADMIN_USER: labadmin
      GF_SECURITY_ADMIN_PASSWORD: lab-only-change-me
      GF_USERS_ALLOW_SIGN_UP: "false"
      GF_AUTH_ANONYMOUS_ENABLED: "false"
    volumes:
      - ./grafana/provisioning/datasources/prometheus.yml:/etc/grafana/provisioning/datasources/prometheus.yml:ro
      - grafana-data:/var/lib/grafana
    networks:
      - monitoring
    ports:
      - "127.0.0.1:13000:3000"
    depends_on:
      - prometheus

networks:
  monitoring: {}

volumes:
  prometheus-data: {}
  alertmanager-data: {}
  grafana-data: {}
~~~

### 10.2. Port and Network Explanation

| Component | Container port | Host port | Who accesses it? |
| --- | ---: | ---: | --- |
| checkout-1 app | 8080 | 18081 | Learner generating traffic |
| checkout-2 app | 8080 | 18082 | Learner generating traffic |
| catalog-1 app | 8080 | 18083 | Learner generating traffic |
| catalog-2 app | 8080 | 18084 | Learner generating traffic |
| Prometheus | 9090 | 19090 | Learner/Grafana |
| Alertmanager | 9093 | 19093 | Learner inspecting routes |
| Grafana | 3000 | 13000 | Browser |
| Exporter metrics | 9100 | Not published | Prometheus inside network only |
| Alert sink | 8080 | Not published | Alertmanager inside network only |

All host bindings target loopback `127.0.0.1`. Do not expose Prometheus/Grafana/Alertmanager to LAN or Internet in the lab. Services communicate internally using DNS names on the `monitoring` network.

### 10.3. Image and Security Notes

- Image tags in examples are **intentional lab baselines**, not recommendations for the latest release. Verify approved versions and update consistently before running.
- `labadmin`/`lab-only-change-me` are for isolated lab machines only. Never reuse these credentials.
- The webhook sink has no auth and should only be used on a disposable internal network.
- Do not enable `--web.enable-admin-api`, `--web.enable-lifecycle`, or the remote write receiver purely for lab convenience.
- Named volumes preserve TSDB/Grafana/Alertmanager state across restarts; `docker compose down` does not delete volumes.
- `depends_on` with health conditions only orders startup and app health checks; still verify Prometheus Targets after startup.

## 11. Starting Up and Generating Traffic

### 11.1. Validate Compose and Configurations Before Starting

~~~bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check rules /etc/prometheus/rules/app-rules.yml

docker compose run --rm --no-deps \
  --entrypoint /bin/amtool alertmanager \
  check-config /etc/alertmanager/alertmanager.yml
~~~

If a command fails to find a binary, check the pinned image/tag and its binary path. Never bypass parse errors just to get services running.

### 11.2. Build and Start

~~~bash
docker compose up --build -d
docker compose ps
docker compose logs --tail=50 prometheus
docker compose logs --tail=30 alertmanager
docker compose logs --tail=30 grafana
~~~

Wait for all four app instances to become healthy. Open:

- Prometheus: `http://127.0.0.1:19090`
- Alertmanager: `http://127.0.0.1:19093`
- Grafana: `http://127.0.0.1:13000`

Log into lab Grafana with user `labadmin` and password `lab-only-change-me`. If Grafana already has state in the named volume from a prior run, environment user/password may not overwrite initialized credentials; use a fresh disposable volume or reset per lab procedure, never deleting production volumes.

### 11.3. Checking Exporters from the Host

~~~bash
curl --fail --silent --show-error http://127.0.0.1:18081/healthz
curl --fail --silent --show-error http://127.0.0.1:18082/healthz
curl --fail --silent --show-error http://127.0.0.1:18083/healthz
curl --fail --silent --show-error http://127.0.0.1:18084/healthz
~~~

These endpoints only verify the app HTTP servers; they do **not** replace checking metrics port `9100` or Prometheus scrape health.

### 11.4. Generating Successful Traffic

~~~bash
for port in 18081 18082 18083 18084; do
  for i in $(seq 1 30); do
    curl --silent --show-error --output /dev/null \
      "http://127.0.0.1:$port/work/ok"
  done
done
~~~

Each instance receives 30 synthetic requests. Because request duration is ~20ms, actual runtime varies by machine.

### 11.5. Generating Error and Slow Traffic

~~~bash
# Generate 5xx on checkout-1.
for i in $(seq 1 40); do
  curl --silent --show-error --output /dev/null \
    "http://127.0.0.1:18081/work/error"
done

# Generate high latency on catalog-2.
for i in $(seq 1 30); do
  curl --silent --show-error --output /dev/null \
    "http://127.0.0.1:18084/work/slow"
done
~~~

`/work/error` returns HTTP 500; curl omits `--fail` so the loop completes and the Counter increments. `/work/slow` intentionally sleeps ~800ms to push observations into higher histogram buckets.

### 11.6. Generating Traffic from Windows PowerShell

If not using Bash, you can use `curl.exe`:

~~~powershell
1..30 | ForEach-Object {
  curl.exe --silent --show-error --output NUL "http://127.0.0.1:18081/work/ok"
}

1..40 | ForEach-Object {
  curl.exe --silent --show-error --output NUL "http://127.0.0.1:18081/work/error"
}

1..30 | ForEach-Object {
  curl.exe --silent --show-error --output NUL "http://127.0.0.1:18084/work/slow"
}
~~~

On Windows, use `curl.exe` to avoid PowerShell's `curl` alias in some versions. These commands generate synthetic data and call no external APIs.

### 11.7. Verifying Prometheus Targets

Open `Status → Targets` in Prometheus or call:

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:19090/api/v1/targets
~~~

Expect four active targets:

| Target | `job` | `service` | `environment` | `team` | `instance_id` |
| --- | --- | --- | --- | --- | --- |
| checkout-1:9100 | app-instances | checkout | staging | payments | checkout-1 |
| checkout-2:9100 | app-instances | checkout | staging | payments | checkout-2 |
| catalog-1:9100 | app-instances | catalog | staging | commerce | catalog-1 |
| catalog-2:9100 | app-instances | catalog | staging | commerce | catalog-2 |

Each target must be `UP`. Check **Discovered labels**, **Target labels**, and scrape URL. If `instance_id` is missing, inspect the target relabel regex and target address. If service/environment are wrong, fix target group labels rather than patching metadata in dashboards.

## 12. Querying and Verifying the Label Contract with PromQL

### 12.1. Listing Stored Services and Environments

~~~promql
count by (service, environment, team) (
  up{job="app-instances"}
)
~~~

Expect two groups:

~~~text
{service="checkout", environment="staging", team="payments"} 2
{service="catalog", environment="staging", team="commerce"} 2
~~~

This is the count of targets currently known in the scrape pool. It is not an independent inventory; if someone deletes a target from config/service discovery, Prometheus no longer has a series to count. Production needs comparison against expected inventory or dedicated target-discovery monitoring.

### 12.2. Counting Healthy Targets

~~~promql
count by (service, environment, team) (
  up{job="app-instances"} == 1
)
~~~

If `checkout-1` is DOWN while `checkout-2` is UP, checkout's result becomes 1. To view individual instances:

~~~promql
up{
  job="app-instances",
  service="checkout",
  environment="staging"
}
~~~

### 12.3. Checking Instance Identity

~~~promql
count by (service, environment, team, instance, instance_id) (
  up{job="app-instances"}
)
~~~

Expect four labelsets, each with value 1. Both `instance` and `instance_id` distinguish targets in the lab, but they are not interchangeable everywhere: `instance` is typically the scrape address, whereas `instance_id` is the logical identifier produced by relabeling.

### 12.4. Total Request Rate by Service

~~~promql
sum by (service, environment, team) (
  rate(app_http_requests_total[5m])
)
~~~

This query aggregates across all instances and bounded operations for each service. Because Counters are initialized at startup, once at least two scrape samples exist in the window, a service with no traffic yet can return a rate of 0 instead of an empty vector.

### 12.5. Request Rate per Instance

~~~promql
sum by (service, environment, team, instance_id) (
  rate(app_http_requests_total[5m])
)
~~~

Use this to find instances receiving no load or uneven traffic. When comparing with service totals, use the exact same evaluation time and 5m window.

### 12.6. Error Ratio by Service

~~~promql
sum by (service, environment, team) (
  rate(app_http_requests_total{code=~"5.."}[5m])
)
/
clamp_min(
  sum by (service, environment, team) (
    rate(app_http_requests_total[5m])
  ),
  1e-9
)
~~~

The result is a fraction between 0 and 1. To display as percentage, select Grafana unit Percent (0.0–1.0) or multiply by 100 once and choose the corresponding unit. Never multiply by 100 while also using a unit that scales by 100.

### 12.7. p95 Latency from Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, environment, team) (
    rate(app_request_duration_seconds_bucket[5m])
  )
)
~~~

Histogram buckets are summed before computing the quantile. Preserve `le`; never average per-instance p95s because percentiles are non-linear. The result is an estimate based on configured bucket boundaries.

### 12.8. Inspecting Real Series and Labels

~~~promql
app_ready{job="app-instances"}

app_http_requests_total{job="app-instances"}

app_request_duration_seconds_count{job="app-instances"}
~~~

Verify `service`, `environment`, `team`, `instance_id`, `instance`, `method`, `code`, and `operation`. If a series lacks metadata, check target labels and `honor_labels` conflicts before adding labels in dashboards.

### 12.9. Using the HTTP API to Save Evidence

~~~bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=count by (service,environment,team) (up{job="app-instances"})'

curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/label/service/values'

curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/label/environment/values'
~~~

Save sanitized JSON responses when collecting evidence. The instant query API returns results at a single evaluation time; when comparing against a Grafana range query, record `start`/`end`/`step`.

## 13. Scaling Out: Adding an Instance Without Breaking the Label Contract

### 13.1. Adding `checkout-3`

In `compose.yaml`, declare a new service using the same anchor:

~~~yaml
  checkout-3:
    <<: *app-common
    environment:
      APP_INSTANCE: checkout-3
    ports:
      - "127.0.0.1:18085:8080"
~~~

In `prometheus/prometheus.yml`, add the target to the matching static group:

~~~yaml
      - targets:
          - checkout-1:9100
          - checkout-2:9100
          - checkout-3:9100
        labels:
          service: checkout
          environment: staging
          team: payments
~~~

Do not invent `service="checkout-3"` or `environment="checkout-3"`. The new instance belongs to the `checkout` service, so it keeps the same service/environment/team; only `instance` and `instance_id` change.

### 13.2. Validate and Apply the Lab Change

~~~bash
docker compose config

docker compose up --build -d checkout-3

docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d --force-recreate --no-deps prometheus
~~~

Lab Prometheus does not enable the lifecycle API; recreate the service to pick up the updated mounted config. In production, use a reviewed rollout/reload process without enabling admin/lifecycle APIs solely to bypass change control.

### 13.3. Verify the Result

~~~promql
count by (service, environment, team) (
  up{job="app-instances"}
)
~~~

Expect `checkout/staging/payments = 3` and `catalog/staging/commerce = 2`. Per-instance query:

~~~promql
up{
  job="app-instances",
  service="checkout",
  instance_id="checkout-3"
}
~~~

should appear with value 1 after a successful scrape. Service-level dashboards need no query edits; per-instance panels automatically pick up the new series.

### 13.4. Adding Another Environment

When adding `checkout-prod-1`, create a separate target group:

~~~yaml
      - targets:
          - checkout-prod-1:9100
        labels:
          service: checkout
          environment: production
          team: payments
~~~

Do not reuse `environment="staging"` just because the exporter binary is identical. Environment is deployment/target metadata, not a fixed property of code. Check dashboard/tenant permissions so production data is not inadvertently exposed to staging-only users.

### 13.5. Rules to Prevent Drift as Instance Count Grows

- Every target of the same service/environment must flow through the same metadata source.
- Use templates/Helm/Kustomize/GitOps to generate reviewed target metadata; avoid copy-pasting mismatched labels.
- Check for duplicate `instance_id` within the same job/service/environment.
- Never reuse an `instance_id` for two concurrently running targets.
- When Pod/VM addresses change, keep a stable logical identity if appropriate, while `instance` continues to reflect the scrape address.
- When changing team/service/environment, treat it as a metadata contract change and review downstream dashboards/alerts.

## 14. Failure Drills and Alert Path Verification

### 14.1. Drill A — Stop One Instance

~~~bash
docker compose stop checkout-1
~~~

After one or a few scrape intervals:

~~~promql
up{
  job="app-instances",
  service="checkout",
  instance_id="checkout-1"
}
~~~

Expect value 0. After `for: 1m`, `AppInstanceDown` can transition to FIRING. Inspect:

- Prometheus Alerts/Rules.
- Alertmanager UI/API.
- Webhook sink console: `docker compose logs --tail=100 alert-sink`.

Restore:

~~~bash
docker compose start checkout-1
~~~

Wait for a successful scrape; the alert resolves per rule/notification lifecycle. Do not expect a webhook within a single scrape cycle because Alertmanager applies grouping/retry timings.

### 14.2. Drill B — High 5xx Ratio

Send enough error traffic to `checkout-1`:

~~~bash
for i in $(seq 1 40); do
  curl --silent --show-error --output /dev/null \
    http://127.0.0.1:18081/work/error
done
~~~

Query:

~~~promql
service_environment_team:app_http_5xx:ratio_rate5m
~~~

Expect the checkout ratio to rise within the 5-minute window once requests are scraped. The alert only fires when the ratio exceeds 5%, total request rate exceeds 0.1/s, and the condition persists for 2 minutes. If the burst is too short or background traffic shifts, outcomes may differ; inspect numerator, denominator, and `for` instead of guessing.

### 14.3. Drill C — High p95 Latency

Send slow requests to `catalog-2`:

~~~bash
for i in $(seq 1 30); do
  curl --silent --show-error --output /dev/null \
    http://127.0.0.1:18084/work/slow
done
~~~

Query:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, environment, team) (
    rate(app_request_duration_seconds_bucket[5m])
  )
)
~~~

Expect catalog's p95 to climb into the higher bucket range. Because the histogram merges all instances of a service, normal requests on `catalog-1` affect the distribution. To inspect `catalog-2` alone, include `instance_id` in `sum by` during investigation while keeping the service-wide alert global.

### 14.4. Drill D — An Instance Receives No Traffic While Still Scraping UP

Do not stop the container; simply stop sending requests to `checkout-2`. The target remains `up=1`, while `rate(app_http_requests_total{instance_id="checkout-2"}[5m])` drops toward 0 after enough samples. This is not `AppInstanceDown`.

Distinguish:

- `up=0`: target scrape failed.
- `up=1` and request rate 0: exporter is scrapeable, but no requests were observed in the window.
- Target missing from discovery: requires an inventory/coverage check.

Do not page for application availability solely because one instance has zero traffic when a load balancer might simply not route requests to it; use dedicated health/readiness checks and expected-traffic contracts.

### 14.5. Drill E — Wrong Label in a Target Group

In a lab copy, intentionally change `environment: staging` to `environment: stage` for one target group. Check:

~~~promql
count by (service, environment, team) (
  up{job="app-instances"}
)
~~~

The dashboard will show a separate `stage` group instead of merging into `staging`. Restore the standard label from config and recreate Prometheus. Never add a regex matcher like `stage|staging` as a workaround for metadata drift.

### 14.6. Drill F — Target Removed from Discovery

In the sandbox, remove `checkout-2:9100` from the static target list and recreate Prometheus. After staleness, the target's `up` series disappears. An `up == 0` alert cannot detect a target removed from the list.

Production requires an expected-inventory metric, file-based expected targets, or control-plane monitoring to compare **expected targets** against **scraped targets**. Never create a single `absent(up{job="app-instances"})` and claim it checks every instance.

### 14.7. Drill Results Log

| Scenario | Expected result | Evidence |
| --- | --- | --- |
| Four healthy instances | 4 targets UP, label contract accurate | `/api/v1/targets`, `up` query |
| Stop `checkout-1` | One target `up=0`, alert FIRING after `for` | Prometheus Alerts, Alertmanager, sink log |
| Restore `checkout-1` | Target UP, alert resolved | Targets + resolved notification |
| 5xx burst | Checkout ratio rises, alert when conditions met | Recording rule + alert state |
| Slow requests | Catalog histogram buckets/p95 rise | Bucket + quantile queries |
| Add `checkout-3` | Checkout group count rises to 3 | `up` labels and targets API |
| Wrong environment label | Group drift visible | `count by(service,environment,team)` |
| Target disappears | `up` series stale/absent | Target inventory vs. scrape pool |

## 15. Mapping the Project to Kubernetes and Prometheus Operator

### 15.1. From Docker Static Targets to a Kubernetes Service

In Docker Compose, Prometheus scrapes DNS names `checkout-1:9100` and `checkout-2:9100`. On Kubernetes, a Service can select many Pods; Prometheus Operator uses a ServiceMonitor to discover each endpoint/Pod target via Kubernetes service discovery.

Example Service for `checkout`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-metrics
  namespace: staging
  labels:
    app: checkout
    service: checkout
    environment: staging
    team: payments
spec:
  selector:
    app: checkout
  ports:
    - name: metrics
      port: 9100
      targetPort: metrics
      protocol: TCP
~~~

Deployment Pods must expose a container port named `metrics`:

~~~yaml
spec:
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.invalid/checkout:approved-version
          ports:
            - name: metrics
              containerPort: 9100
              protocol: TCP
~~~

The image and registry above are placeholder examples, not directly pullable images. The port name `metrics` must match `targetPort` and `ServiceMonitor.endpoints[].port`.

### 15.2. ServiceMonitor Attaching Metadata at Target Level

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: monitoring
  labels:
    monitoring: platform
spec:
  namespaceSelector:
    matchNames:
      - staging
  selector:
    matchLabels:
      app: checkout
  targetLabels:
    - service
    - environment
    - team
  endpoints:
    - port: metrics
      path: /metrics
      interval: 15s
      scrapeTimeout: 10s
      relabelings:
        - sourceLabels:
            - __meta_kubernetes_pod_name
          targetLabel: instance_id
~~~

`targetLabels` copies labels from Kubernetes Service metadata onto scraped targets/series. `relabelings` maps the Pod name metadata into `instance_id` during the target relabel stage. This keeps `service`/`environment`/`team` identical across all `checkout` Pods while keeping instance identity distinct.

If a service needs to distinguish multiple ports or endpoint types, use `jobLabel`, endpoint labels, and an explicit scrape config contract; do not let job names/labels change arbitrarily across releases.

### 15.3. Prometheus CR Must Select the Right ServiceMonitor

A Prometheus Operator config snippet:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  serviceMonitorSelector:
    matchLabels:
      monitoring: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      monitoring: enabled
~~~

In this example, namespace `monitoring` must carry label `monitoring=enabled` for Prometheus to select ServiceMonitors in that namespace. Two selectors serve two roles:

- `serviceMonitorSelector`: selects ServiceMonitor objects by the CR's own labels.
- `serviceMonitorNamespaceSelector`: selects namespaces containing ServiceMonitor objects.

Inside ServiceMonitor:

- `spec.namespaceSelector`: selects namespaces containing target Services to monitor.
- `spec.selector`: selects Services by metadata labels.

Do not confuse the namespace holding the ServiceMonitor with the namespace holding the Service/Pods. If a selector is wrong, Prometheus may generate no targets even when the Service and Pods are Ready.

### 15.4. PrometheusRule Instead of Raw Rule Files in Operator

In the Docker lab, `rule_files` reads YAML files directly. With Prometheus Operator, rule groups can be packaged inside a CR:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: app-observability
  namespace: monitoring
  labels:
    monitoring: platform
spec:
  groups:
    - name: app.recording
      interval: 15s
      rules:
        - record: service_environment_team:app_http_requests:rate5m
          expr: |
            sum by (service, environment, team) (
              rate(app_http_requests_total[5m])
            )
~~~

The Prometheus CR also requires `ruleSelector` and `ruleNamespaceSelector` matching the `PrometheusRule` objects/namespaces. After applying, check Operator reconciliation, Prometheus `/rules`, and rule group health; Kubernetes API acceptance of the CR does not prove Prometheus has loaded the rules.

### 15.5. Enforcing the Label Contract via Deployment Metadata

In Kubernetes, standardize:

- Service labels `service`, `environment`, and `team` managed by Helm/GitOps or platform inventory.
- Pod labels serve deployment selection; copy only necessary Pod labels via `podTargetLabels`.
- `instance_id` can be the Pod name for per-Pod troubleshooting; if stable identity across restarts is required, consider StatefulSet ordinals or a logical replica ID.
- Do not copy all Pod labels onto every metric; Deployment/ReplicaSet labels (like pod-template-hash) change on releases and cause series churn.
- `namespace` and `cluster` can be additional dimensions; standardize naming/ownership before building multi-cluster dashboards.

### 15.6. When a ServiceMonitor Creates No Targets

Check in order:

1. Does the Prometheus CR select the namespace containing the ServiceMonitor?
2. Does `serviceMonitorSelector` match the ServiceMonitor's labels?
3. Does ServiceMonitor's `namespaceSelector` point to the Service's namespace?
4. Does the Service `selector` match the Pods?
5. Does the named port `metrics` exist and match `targetPort`?
6. Does NetworkPolicy permit Prometheus to reach the metrics port?
7. Does the target appear in Prometheus `/targets` and `service-discovery`?
8. If the target is UP but lacks labels, inspect `targetLabels`/`relabelings`.

Never tweak PromQL or dashboards to mask an unselected ServiceMonitor.

## 16. Performance, TSDB, and Cardinality

### 16.1. Estimating Series Count for the Lab Exporter

The exporter intentionally has a small label space:

- Counter: 3 tuples (`ok/200`, `error/500`, `slow/200`).
- Histogram: 3 operation tuples; each tuple has 7 finite buckets + `+Inf` bucket + `_sum` + `_count` = 10 series.
- Gauge `app_ready`: 1 series.

Series created by the exporter per instance:

~~~text
3 + (3 × 10) + 1 = 34 series / instance
~~~

Across four instances:

~~~text
4 × 34 = 136 exporter series
~~~

This estimate counts **application series only**; it excludes `up`, scrape self-metrics, Prometheus internal metrics, and extra client-library series (like `_created`). With a 15s scrape interval, exporter sample rate is about 136/15 ≈ 9.1 samples/second when all series are exposed every scrape.

Adding `checkout-3` increases application series by roughly 34 without multiplying dimensions across existing metrics. Adding a label with 100 values to every metric tuple multiplies series across combinations rather than adding only 100 samples.

### 16.2. Cardinality Grows Multiplicatively with Label Values

A conservative estimate for a metric with independent dimensions:

~~~text
series_count ≈ instance_count
             × method_values
             × code_values
             × operation_values
~~~

Actual emitted combinations may be fewer than the theoretical maximum, but never rely on sparsity to excuse unbounded labels. Adding a `user_id` with hundreds of thousands of values creates huge numbers of series per method/code/operation.

**Never add:**

- `request_id`, `trace_id`, `session_id`, `user_id`, email.
- Raw URLs with path parameters like `/orders/123456`.
- SQL queries, exception text, payloads, or dynamic client IPs without bounded classification.
- Timestamps or random UUIDs as labels.

To trace an individual request, use distributed tracing/logging with trace IDs; keep metrics to bounded dimensions like `service`, `environment`, `operation`, and status class.

### 16.3. Histogram Buckets Have an Intentional Cost

Every histogram label tuple creates multiple bucket series plus `_sum` and `_count`. Increasing buckets or label tuples increases series roughly linearly with buckets × combinations. Before adding bucket boundaries:

1. Identify latency SLOs and regions needing resolution.
2. Place bucket boundaries around operational thresholds.
3. Verify histogram type and consumer compatibility.
4. Estimate added series and sample rate.
5. Assess memory, WAL, disk, remote-write, and query costs.

Do not add hundreds of buckets just to make p99 "more exact"; classic histogram quantiles are approximations over bucket boundaries.

### 16.4. Target Labels and Series Churn

Every label-value change creates a new series. In the lab, `instance_id` uses stable DNS names, so restarting or recreating a container with the same name preserves label identity while counters still reset on process restart.

In Kubernetes, Pod IPs and Pod names change across rollouts. If `instance_id` is the Pod name, every Pod replacement creates a new labelset. This may be necessary for per-Pod debugging, though it increases churn. For workloads needing stable replica identity, consider StatefulSet ordinals or logical replica IDs; for ephemeral Deployments, keep `instance_id` for troubleshooting while aggregating dashboards/rules at `service`/`environment`.

Never assign the same `instance_id` to two concurrently running Pods; that makes identity ambiguous and risks TSDB collisions.

### 16.5. Self-Metrics to Monitor

Exact metric names depend on the Prometheus version; check Prometheus `/metrics` before creating alerts:

~~~promql
# Active series in the Head block.
prometheus_tsdb_head_series

# Samples appended to TSDB per second.
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Scrape duration for app targets.
scrape_duration_seconds{job="app-instances"}

# Samples scraped and retained post metric relabeling.
scrape_samples_scraped{job="app-instances"}

scrape_samples_post_metric_relabeling{job="app-instances"}

# Query engine duration (if present in your version).
prometheus_engine_query_duration_seconds
~~~

Also monitor:

- Rule evaluation failures and group duration.
- TSDB Head memory, WAL size, compaction duration/failures.
- Scrape timeouts/failures, target churn, and sample limits.
- Query latency, concurrency, timeouts/partial responses.
- Remote write queues/rejections if integrated with remote storage.

Do not assume self-metric names are invariant across all Prometheus versions; verify against runtime and pinned-version docs.

### 16.6. Estimating Storage and Retention

A rough estimate:

~~~text
samples_in_retention ≈ samples_per_second × retention_seconds
~~~

Actual disk depends on compression, label indexes, series churn, WAL, Head block, compaction, and block retention. Do not extrapolate a fixed bytes/sample constant from the lab to forecast production without benchmarking on comparable data.

Lab Prometheus retains 24h to limit footprint. Production must define retention, capacity, backup/restore, persistent volumes, disk alerts, and scaling plans; never treat a Docker named volume as an HA backup.

### 16.7. Reducing Query Cost with Recording Rules

Dashboards queried concurrently by many users:

~~~promql
sum by (service, environment, team) (
  rate(app_http_requests_total[5m])
)
~~~

can use the recording rule `service_environment_team:app_http_requests:rate5m` to precompute and reuse values. This cuts repeated query work at the expense of writing extra series on an evaluation cadence. Do not record every label combination if consumers only need service totals.

### 16.8. Scrape Interval and Timeout

The lab uses `scrape_interval: 15s`, `scrape_timeout: 10s`. In production:

- Timeout must be less than or equal to the interval.
- Scraping too frequently raises CPU/network/TSDB sample load.
- Scraping too infrequently reduces spike visibility and can starve `rate()` of samples on short ranges.
- Jobs of differing criticality/cadence can use distinct intervals, provided the contract for Grafana `$__rate_interval` and alert windows is documented.
- Do not lower the global interval solely to make one dashboard look smoother.

### 16.9. Capacity Checklist Before Scaling

- [ ] Baseline active series established per service/instance.
- [ ] Samples/s and histogram bucket counts estimated.
- [ ] Label cardinality and churn audited.
- [ ] Head memory, WAL, disk growth, and compaction measured.
- [ ] Queries/dashboards use reasonable time-range and step limits.
- [ ] Recording rules store only necessary aggregates.
- [ ] Alerting rules do not fan out unnecessary alert instances.
- [ ] Remote-write/long-term backend capacity sized separately if used.
- [ ] Retention, backup, and restore policies defined.

## 17. Security and Operational Access Control

### 17.1. Minimizing Exposure Surface

In the lab, app ports, Prometheus, Alertmanager, and Grafana bind host loopback; metrics ports exist only inside the Docker network. Production requires:

- NetworkPolicies/firewalls allowing only Prometheus to reach exporter metrics ports.
- Never exposing `/metrics` publicly over the Internet or uncontrolled shared ingresses.
- AuthN/TLS/mTLS or appropriate network trust boundaries for scrape endpoints.
- Grafana SSO/RBAC and datasource permissions scoped by team/environment.
- Restricting Prometheus/Alertmanager admin APIs and never exposing lifecycle/admin endpoints publicly.
- Alertmanager receivers/webhooks with AuthN, TLS, allowlists, retry policies, and secret rotation.

### 17.2. Metric Labels Can Leak Data

Never put PII, tokens, secrets, raw queries, emails, customer IDs, or request paths containing IDs into labels. Labels are stored in TSDB, forwarded via `remote_write`, exposed in query APIs, rendered in Grafana, and sent to alert providers; data persists far beyond the exporter.

Stick to approved dimensions: `service`, `environment`, `team`, `method`, `code`, `operation`. For customer-level analysis, use analytics/tracing systems built for such data with proper access control and retention.

### 17.3. Separating Metadata Change Rights and Query Access

| Role | Appropriate permissions |
| --- | --- |
| Application owner | Change instrumentation/metric schema via review |
| Platform/SRE | Change scrape discovery/relabeling and Prometheus rules |
| Service owner | View dashboards and alerts for authorized services |
| Grafana editor | Edit dashboards/panels per folder permissions |
| Grafana admin | Manage datasources/auth; tightly restricted |
| Alertmanager config owner | Edit routes/receivers/silences under change control |

Anyone able to modify `service`/`environment` metadata can impact dashboards, alert routing, tenant filters, and ownership. Treat it as an operational change, not decorative labeling.

### 17.4. Secrets and Webhooks

Lab credentials in Compose are not production secret patterns. In production:

- Use a secret manager or Kubernetes Secrets with encryption and proper access controls.
- Never commit webhook URLs containing tokens to Git.
- Never log `Authorization` headers or full webhook payloads.
- Validate content length/schema and protect against spoofed/replayed requests per your threat model.
- Monitor webhook receiver failures and delivery lag.
- Maintain backup notification paths for critical alerts.

## 18. Troubleshooting and Runbook

### 18.1. Symptom Matrix

| Symptom | Layer to check first | Evidence |
| --- | --- | --- |
| No targets in Prometheus | Service discovery/selectors/config | `/service-discovery`, `/targets`, config |
| Target present but DOWN | DNS/network/TLS/port/path/timeout | `up=0`, `lastError`, exporter health |
| Target UP but missing `service`/`environment` | Target labels/relabeling | Discovered labels vs. Target labels |
| `instance_id` empty/wrong | `relabel_configs` regex | Target address and relabel output |
| Raw metric present but missing in TSDB/query | Metric relabeling/limits/ingestion | Payload, scraped/post-relabel sample counts |
| Metric present but dashboard empty | Datasource/query labels/time range | Expanded PromQL, Explore, Query inspector |
| RPS is 0 after deploy | Counter reset/traffic/window | Counter samples, `rate`, scrape timestamps |
| High error ratio | Traffic/error codes/window/denominator | Numerator, denominator, request volume |
| p95 stays flat despite slow endpoint | Histogram scrape/buckets/range | `_bucket`, `rate`, `le`, query window |
| Alert not sent | Rule load/state, Alertmanager route/sink | `/rules`, `/alerts`, AM UI/logs |
| One service split into two near-identical groups | Metadata drift/casing | `count by(service,environment,team)(up)` |
| Cardinality spiking rapidly | Dynamic labels/churn/histogram | Head series, label values, deployment diff |

### 18.2. Runbook A — Target Does Not Appear

1. Confirm the target exists in `static_configs` or discovery source.
2. Check Prometheus `Status → Service Discovery`.
3. Inspect target relabel `keep/drop` rules and label selectors.
4. Verify the DNS name within the Docker/Kubernetes network.
5. If using Operator, verify Prometheus selectors and ServiceMonitor namespace/Service selectors.
6. Only once the target is active should you investigate HTTP scraping and metric payloads.

### 18.3. Runbook B — Target DOWN

1. Check `up{job="app-instances"}` and `lastError`.
2. Confirm the container/Pod is Ready and metrics port `9100` is listening.
3. Check DNS, NetworkPolicy, port, `/metrics` path, TLS/auth, and timeout.
4. Curl the endpoint from the same network/fault domain as Prometheus if permitted.
5. After recovery, verify the target is UP and fresh samples enter TSDB.

### 18.4. Runbook C — Inconsistent `service`/`environment` Labels

1. Query `count by(service,environment,team)(up{job="app-instances"})`.
2. Inspect each target in `/api/v1/targets`.
3. Verify labels attached from the right `static_configs` group or Service metadata.
4. Check whether the exporter emits conflicting labels with the same names.
5. Fix source inventory/config; never use Grafana transformations to rename labels.
6. Recreate/reload Prometheus per change control, then verify all instances.

### 18.5. Runbook D — An Instance Is UP With Zero Traffic

1. Check `app_ready` and target `up`.
2. Inspect the Counter by `instance_id` and `operation`.
3. Verify whether the load balancer/client routes requests to that instance.
4. Distinguish zero traffic from missing metrics; verify the series has a 0 sample.
5. If the service contract requires every instance to serve traffic, create dedicated traffic-distribution monitoring.

### 18.6. Runbook E — Alert Does Not Reach Webhook

1. Verify the alert expression produces series and the rule group is healthy in Prometheus `/rules`.
2. Check PENDING/FIRING state in Prometheus `/alerts`.
3. Confirm Prometheus reaches Alertmanager.
4. Inspect Alertmanager route label matching, silences/inhibitions, and receiver config.
5. Check Alertmanager logs and webhook sink logs.
6. Distinguish HTTP acceptance by the sink from actual on-call delivery; the lab sink only proves the webhook arrived.

### 18.7. Runbook F — Cardinality or Query Cost Spikes

1. Compare active series/Head series against baseline.
2. Check new label values and growing combination counts.
3. Diff deployment and metric schemas.
4. Identify dynamic labels, histogram bucket counts, or target churn.
5. Fix instrumentation/relabeling with the owner; never blindly drop `service`/`environment`.
6. Assess impact on dashboards/alerts and retention before rollout.
7. Monitor Head memory, WAL, disk, and query latency post-change.

### 18.8. Incident Evidence Sheet

~~~text
Incident ID / owner:
Observed at UTC:
Prometheus instance / version:
Target job / instance / instance_id:
Expected service / environment / team:
Discovered labels:
Final target labels:
Target state / lastError:
Exporter /metrics check:
scrape_samples_scraped:
scrape_samples_post_metric_relabeling:
Relevant PromQL and evaluation time:
Rule group / alert state:
Alertmanager route / receiver:
Grafana datasource / panel / expanded query:
Root cause and change revision:
Post-change verification:
~~~

Never include tokens, secrets, or raw PII in evidence. Retain only necessary labels/metrics according to organizational audit/retention policies.

## 19. Project Acceptance and Handover

### 19.1. Deliverables List

| Deliverable | Required contents |
| --- | --- |
| Exporter | Single codebase serving four instances, metrics with clear types/labels |
| Label contract | `service`, `environment`, `team`, `instance_id`, `job`, `instance` |
| Prometheus config | Four targets, target relabeling, scrape interval/timeout |
| Recording rules | Request rate and 5xx ratio by service/environment/team |
| Alert rules | Instance DOWN, high 5xx ratio, high p95 latency |
| Alertmanager | Grouping/routing to lab webhook sink |
| Grafana | Datasource, overview, per-service, per-instance, and health panels |
| Failure drills | Instance down/recovery, 5xx, slow, metadata drift, target removal |
| Runbook | Procedures for investigating targets, labels, queries, rules, and cardinality |
| Evidence | Target lists, query outputs, alert notifications, and acceptance record |

### 19.2. Technical Acceptance Checklist

#### A. Discovery and Labels

- [ ] Prometheus has all four active targets.
- [ ] Every target has `job="app-instances"`.
- [ ] Checkout targets have `service="checkout"`, `environment="staging"`, `team="payments"`.
- [ ] Catalog targets have `service="catalog"`, `environment="staging"`, `team="commerce"`.
- [ ] `instance` differs by target address.
- [ ] `instance_id` is correctly derived from `__address__`.
- [ ] No exporter/target label conflicts.
- [ ] No dynamic labels such as request ID/user ID/raw URL.
- [ ] `count by(service,environment,team)(up)` yields the expected target counts.

#### B. Metrics and PromQL

- [ ] `app_ready` has a series for each target.
- [ ] `app_http_requests_total` has the defined operation/code labels.
- [ ] Histogram has `_bucket`, `_sum`, `_count`.
- [ ] Service RPS matches the sum of instances over the same evaluation window.
- [ ] Error ratio is a proper fraction, not scaled by 100 twice.
- [ ] p95 is computed from bucket aggregation preserving `le`.
- [ ] No traffic/No data is distinguished from scrape failures.
- [ ] Gauges are not treated as Counters, and mean-of-percentiles is avoided.

#### C. Rules and Notifications

- [ ] `promtool check config` PASSes.
- [ ] `promtool check rules` PASSes.
- [ ] Prometheus `/rules` shows both recording and alerting groups healthy.
- [ ] Stopping an instance yields `up=0` and triggers the alert after `for`.
- [ ] Alertmanager receives the alert and routes it to `lab-webhook`.
- [ ] The webhook sink logs firing/resolved notifications.
- [ ] Restoring the instance brings the target UP and resolves the alert.
- [ ] Clearly understood that `up=0` does not detect targets completely removed from discovery.

#### D. Grafana

- [ ] Datasource `Prometheus-Lab` connects properly.
- [ ] Overview displays `service`/`environment` labels.
- [ ] Per-instance panel includes `instance_id`.
- [ ] RPS/error ratio/p95 use the right units.
- [ ] Panels display No data/Unknown when telemetry is missing.
- [ ] Dashboard variables accurately filter service/environment/instance.
- [ ] Transformations are not used to mask label drift or missing data.

#### E. Operations and Security

- [ ] `checkout-3` can be added without altering `service`/`environment`/`team`.
- [ ] Cardinality/sample rate has been estimated.
- [ ] Metrics ports are not publicly exposed.
- [ ] No production credentials are used in the lab.
- [ ] Runbooks exist for target DOWN, label drift, alert delivery, and cardinality.
- [ ] Change/rollback record and owner are documented.

### 19.3. Suggested Grading Rubric

| Category | Points |
| --- | ---: |
| Discovery and valid label contract | 25 |
| Exporter metrics and semantically valid PromQL | 20 |
| Recording/alerting rules and Alertmanager | 20 |
| Grafana panels/variables/units | 15 |
| Failure drills and evidence | 10 |
| Cardinality/security/runbook | 10 |
| **Total** | **100** |

Suggested passing threshold: 80/100 with **no critical failures** such as PII in labels, wrong service/environment, failure to detect instance DOWN, semantically invalid ratio queries, or publicly exposed lab webhook endpoints. Scores do not replace organizational operational reviews.

### 19.4. Handover and Reporting Results

Report template:

~~~text
Project:
Environment:
Prometheus version:
Grafana version:
Alertmanager version:
Expected app instances:
Observed targets UP:
Label contract verified:
Recording rules healthy:
Alert tests passed:
Grafana panels verified:
Cardinality estimate:
Known limitations:
Runbook owner:
Change/revision:
Acceptance status:
~~~

Do not record secrets/PII in the report. If unresolved bugs remain, document status and owner rather than marking PASS.

### 19.5. Stopping the Lab

~~~bash
docker compose down
~~~

This stops the Compose project's containers and network while preserving named volumes. To reset the lab completely, delete only volumes **verified to belong to the disposable project** once evidence is no longer needed; never run broad volume-deletion commands on machines running other workloads.

## 20. Extension Exercises and Self-Check Questions

### 20.1. Exercise 1 — Add a `search` Service with Two Instances

The platform adds a `search` service owned by team `discovery` in `staging`, with two instances `search-1` and `search-2`.

Requirements:

1. Add two app services sharing the same exporter code and label contract.
2. Publish distinct host ports while keeping metrics ports internal.
3. Add target group `service="search"`, `environment="staging"`, `team="discovery"`.
4. Do not modify exporter code to hardcode service/team.
5. Verify `instance_id` is generated automatically.
6. Confirm total target counts by service are `checkout=2`, `catalog=2`, `search=2`.
7. The overview dashboard should automatically display `search` without adding a service-specific query.

**Pass criterion:** `service`/`environment`/`team` labels are accurate on all series; no label conflicts; dashboard filters `search` and supports per-instance drill-down.

### 20.2. Exercise 2 — Safely Add a `production` Environment

Create a `checkout-prod-1` target for the `checkout` service in the `production` environment.

Requirements:

1. Keep the same metric schema and label names.
2. Set `environment="production"` via deployment metadata.
3. Use appropriate datasources/folders/permissions so staging-only users cannot read production data.
4. Create an `environment` filter variable and verify query expansion.
5. Do not use dashboard transforms to merge staging and production.
6. Document retention/access policies if production shares the same Prometheus.

**Pass criterion:** same service name with clearly separated environments; queries filter each environment accurately; access permissions are not broadened beyond requirements.

### 20.3. Exercise 3 — Assess Cardinality When Scaling

Suppose there are 20 instances, 3 methods, 5 code values, 4 operations, and a histogram with 12 finite buckets.

Estimate approximate application series:

- Counter: `20 × 3 × 5 × 4` if every combination is instantiated.
- Histogram: `20 × 3 × 4 × (12 + 1 + 2)` if histogram labels are method/operation, with 12 finite buckets + `+Inf` + `_sum` + `_count`.
- Gauge: 20 series if one gauge has no metric labels.

Compare against the base lab and propose:

1. Which label values need bounding/normalization?
2. Are all histogram buckets necessary?
3. Should aggregate recording rules retain `method`/`code`/`operation`?
4. Estimate samples/s at a 15s scrape interval.
5. Which self-metrics should be monitored during rollout?

**Pass criterion:** calculations state assumptions clearly; distinguish series count from samples/s; propose cardinality reductions without losing dimensions needed for SLIs.

### 20.4. Thirty Self-Check Questions

1. Why should `service` and `environment` be attached at the target level in this project?
2. Which label does Prometheus auto-attach to identify a scrape target?
3. How does `instance` differ from `instance_id` in the lab?
4. Can `job` replace `service` in every dashboard?
5. At what stage does `relabel_configs` execute?
6. How does `metric_relabel_configs` differ from `relabel_configs`?
7. Why can a target still show `up=1` when a metric is dropped by metric relabeling?
8. Does `write_relabel_configs` affect the local TSDB or remote write?
9. Why shouldn't the exporter emit `service` when Prometheus owns target metadata?
10. How does `honor_labels: false` resolve target/exporter label conflicts?
11. Why shouldn't `request_id` be used as a metric label?
12. With what suffix is Python Counter `app_http_requests` exposed?
13. How many bucket series does a classic histogram with 7 finite buckets create per label tuple, including `+Inf`?
14. Why must `le` be preserved when aggregating classic histogram buckets?
15. Why should `rate()` be computed before summing counters across instances?
16. Which labels do the service/environment/team recording rules drop?
17. Why does the 5xx alert include a volume guard?
18. Does `AppInstanceDown` detect a target completely removed from discovery?
19. Why doesn't a target that is UP with zero traffic necessarily mean the application is DOWN?
20. Which component owns `group_wait`/`group_interval`/`repeat_interval`?
21. What does HTTP 200 from the lab webhook sink prove and not prove?
22. Why does the Grafana per-instance panel need `instance_id` in its legend?
23. Why isn't `count by(service,environment,team)(up)` an independent expected inventory?
24. When adding `checkout-3`, which labels must stay unchanged?
25. In Kubernetes, which object's namespace does ServiceMonitor `namespaceSelector` select?
26. Which objects' labels does Prometheus `serviceMonitorSelector` match?
27. Where does `targetLabels` in a ServiceMonitor copy metadata from?
28. Why shouldn't all Pod labels be copied onto every metric?
29. If 4 instances emit 34 application series each, what is the approximate total?
30. List the minimum evidence required to accept the project end-to-end.

### 20.5. Guided Answers

- **1–4.** (1) Shared target metadata applied uniformly to all samples. (2) `instance` (and `job`). (3) `instance` is typically the scrape address; `instance_id` is a logical ID from relabeling. (4) No; one service can span multiple jobs.
- **5–8.** (5) Before HTTP scraping, on target labels. (6) Metric relabel runs post-scrape on samples before local ingestion. (7) Because the target HTTP scrape still succeeded; `up` is generated separately by Prometheus. (8) Remote write samples, without deleting from local TSDB.
- **9–12.** (9) Avoids competing metadata sources/conflicts and keeps code reusable. (10) Target labels win; conflicting exporter labels are handled via `exported_...` semantics. (11) Huge cardinality and potential sensitive data exposure. (12) `app_http_requests_total`.
- **13–16.** (13) 8 bucket series: 7 finite + `+Inf`. (14) `histogram_quantile` needs bucket boundaries. (15) Preserves per-counter reset semantics before aggregation. (16) `instance`, `instance_id`, `method`, `code`, `operation`.
- **17–20.** (17) Prevents alerting on high ratios caused by tiny traffic volume. (18) No; an inventory/coverage monitor is required. (19) The load balancer may not be routing requests or there may simply be no traffic. (20) Alertmanager.
- **21–24.** (21) The sink received the webhook; it does not prove provider/human ACK. (22) To distinguish instances within the same service. (23) If a target is deleted, its `up` series can also vanish. (24) `service=checkout`, `environment=staging`, `team=payments`.
- **25–28.** (25) Namespaces containing Services selected by the ServiceMonitor. (26) ServiceMonitor objects. (27) Kubernetes Service labels. (28) Pod labels can contain changing values/churn and inflate cardinality.
- **29–30.** (29) 136 application series. (30) Target list/UP, labels, raw metric schema, recording/alert rules, notification path, Grafana panels, failure drills, cardinality/security, and evidence.

## 21. References and Conclusion

### 21.1. Prometheus Documentation

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — scrape configs, static/file/service discovery, `relabel_configs`, `metric_relabel_configs`, alerting, and rule files.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — metric names, labels, time series identity, and samples.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/) — Counter, Gauge, Histogram, Summary, and native histograms.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/) — metric naming conventions, units, and bounded labels.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/) — designing instrumentation for applications.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range selectors, lookback, staleness, and label matchers.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `histogram_quantile`, and range functions.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — rule groups, evaluation intervals, and recording outputs.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — alert expressions, `for`, labels, and annotations.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — bucket aggregation and percentile semantics.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — local TSDB, retention, and disk considerations.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — remote write queues, throughput, and tuning.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/) — validating configs, rules, and unit testing.

### 21.2. Prometheus Operator / Kubernetes Documentation

- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/) — Prometheus CR, ServiceMonitor, PodMonitor, PrometheusRule, and selectors.
- [Prometheus Operator — Getting started](https://prometheus-operator.dev/docs/getting-started/introduction/) — Operator deployment model.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/) — unselected resources, rule/target reconciliation.
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/) — Service selectors, ports, and endpoints.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — restricting network access to metrics ports.
- [Kubernetes — Labels and selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) — metadata and selection semantics.

### 21.3. Grafana / Alertmanager Documentation

- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — datasource setup and query options.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/) — Instant/Range, resolution, `$__interval`, `$__rate_interval`.
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/) — transformations and data frames.
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/) — units, axes, stacking, and null behavior.
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/) — Stat calculations and field display.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/) — grouping, routing, silences, inhibition, and notification lifecycle.
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/) — routes, receivers, webhooks, and notification timings.

Cross-check documentation against the **actual pinned versions** of Prometheus, Operator, Grafana, and client libraries. Self-metric names, image paths, UI controls, and feature flags can change across releases.

### 21.4. Conclusion

This project establishes a shared label contract across multiple instances: `service`, `environment`, and `team` describe application metadata; `instance` and `instance_id` identify individual targets; `method`, `code`, and `operation` capture bounded metric dimensions. Prometheus attaches metadata at the target level, scrapes instances, relabels targets before scraping, stores samples in TSDB, and powers PromQL/recording rules for dashboards and alerting.

When adding a new instance, operators simply register the target with the right metadata; service/environment aggregate queries and dashboards automatically include it. When scaling to Kubernetes, ServiceMonitor/Prometheus selectors and Service labels preserve the same contract. This remains durable only when metadata has a single authoritative owner, avoids exporter label conflicts, avoids dynamic labels, and is verified after every change.

**The project is accepted only with runtime evidence:** all expected targets UP, valid labelsets, accurate aggregate and per-instance PromQL, semantically correct histograms/ratios, alerts delivered to the receiver, dashboards reflecting service/environment cleanly, contract-safe scale-out, and failure drills proving both instance DOWN and discovery-removed detection. A pretty dashboard or a valid config file alone does not prove the end-to-end pipeline works. Keep runbooks, capacity/cardinality budgets, security controls, and regression tests alongside your configs so the label contract stays trustworthy as services, instances, and environments grow.
