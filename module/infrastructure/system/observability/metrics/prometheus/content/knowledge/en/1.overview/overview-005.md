# The Prometheus Ecosystem, Exporters, Alertmanager, and Grafana

## 1. The Big Picture

Prometheus is a monitoring system built on **time-series metrics**. Each observation consists of a metric name, a label set, a value, and a sampling timestamp. In a typical ecosystem, Prometheus actively **scrapes** metrics endpoints; exporters collect metrics from components that do not natively expose Prometheus-formatted data; Alertmanager handles alert notifications; and Grafana queries and visualizes the data.

This lesson belongs to the **Overview** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. The goal is to understand the roles, responsibility boundaries, and interactions among components before diving deeper into service discovery, relabeling, PromQL, recording/alerting rules, TSDB internals, and performance/cardinality challenges.

After this lesson, you will be able to:

- Describe the path of a metric from an application or host to charts and alerts.
- Distinguish between an instrumented application, an exporter, the Prometheus server, Alertmanager, and Grafana.
- Explain where scraping, storage, PromQL querying, alerting rule evaluation, and notification delivery occur.
- Stand up a minimal stack with Docker Compose and verify a `TargetDown` alert.
- Recognize common mistakes involving labels, cardinality, access control, and retention expectations.

### 1.1. Data Flow Diagram

```mermaid
flowchart LR
    A[Instrumented application] -->|HTTP /metrics| P[Prometheus server]
    E[Exporter: node, blackbox, DB...] -->|HTTP /metrics| P
    SD[Service discovery and relabeling] -->|Target list| P
    P -->|Metric samples| TSDB[(TSDB + WAL)]
    TSDB -->|PromQL over HTTP API| G[Grafana dashboards]
    TSDB -->|PromQL| R[Recording and alerting rules]
    R -->|Recording rule: new series| TSDB
    R -->|Alert firing / resolved| AM[Alertmanager]
    AM -->|Grouping, routing, deduplication| N[Email, chat, on-call, webhook]
    P -.->|Remote write if configured| L[(External metrics storage)]
```

*Arrows from `/metrics` to Prometheus depict the flow of data; in practice, **Prometheus initiates the HTTP request** to the endpoint on a scrape schedule, rather than exporters pushing samples to Prometheus.* Service discovery identifies targets prior to scraping; Grafana sends queries to Prometheus when rendering data.

| Component | Primary Responsibility | What Is **Not** Its Default Responsibility |
| --- | --- | --- |
| Instrumented application | Exposes counters, gauges, histograms, etc., via client libraries or a compatible endpoint | Hosting a centralized TSDB or paging on-call engineers |
| Exporter | Converts data from an OS, database, or external system into scrapeable metrics | Storing metric history or evaluating PromQL |
| Prometheus server | Discovers targets, scrapes, attaches labels, writes to TSDB, executes PromQL and rules | Delivering notifications across channels with full on-call scheduling |
| Alertmanager | Receives alerts from Prometheus, groups, deduplicates, routes, silences, inhibits, and sends notifications | Scraping metrics, running PromQL, or storing time series |
| Grafana | Connects to data sources, builds dashboards, explores data, and optionally runs its own alerting | Replacing the TSDB by default or scraping metrics for Prometheus |

> **Example:** A payment API exposes `http_requests_total` and `http_request_duration_seconds_bucket`. Prometheus scrapes them every 15 seconds. Grafana graphs the HTTP 5xx error ratio over time. If the error ratio stays above threshold long enough, a **Prometheus alerting rule** sends an alert to Alertmanager; Alertmanager selects the destination and groups notifications. Once the root cause is fixed, the chart returns to normal and the alert can transition to resolved.

## 2. Metric Sources: Instrumentation and Exporters

### 2.1. Direct Instrumentation

Applications instrumented with an appropriate client library can expose a `/metrics` endpoint directly. Common metric types:

| Metric Type | Meaning | Example |
| --- | --- | --- |
| Counter | Monotonically increasing total that can reset on process restart; typically used with `rate()` or `increase()` | `http_requests_total` |
| Gauge | Value that can go up or down | `active_connections` |
| Histogram | Observation counts per bucket, total count, and sum of values; enables aggregating distributions across instances | `http_request_duration_seconds_bucket` |
| Summary | Windowed distribution statistics computed in the client; precomputed quantiles generally cannot be merged directly across instances | `rpc_duration_seconds` |

A single scrape can return data in the text exposition format, such as:

```text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",route="/checkout",method="POST",code="200"} 1240
http_requests_total{service="checkout",route="/checkout",method="POST",code="500"} 12
```

Here `route="/checkout"` is a normalized route. Avoid replacing it with paths containing specific IDs like `/users/123456/orders/98765`, because each new label value creates additional time series.

### 2.2. Exporters as Adapters

Exporters are used when a target system lacks a built-in Prometheus endpoint or requires querying a specialized API or protocol:

| Exporter / Source | Typical Data | Notes |
| --- | --- | --- |
| **Node Exporter** | Host CPU, RAM, disk, network, filesystem metrics | Mount and namespace permissions determine host visibility when running inside a container |
| **Blackbox Exporter** | HTTP, TCP, DNS, ICMP probe results | Monitors reachability from the probe's vantage point; does not prove full business functionality |
| **Database exporter** (e.g., PostgreSQL) | Connections, queries, replication state, engine metrics | Requires least-privilege credentials and query cost control |
| **kube-state-metrics** | Desired/declared state of Kubernetes objects like Deployments and Pods | Distinct from container and node resource usage metrics |
| **cAdvisor / kubelet metrics** | Container CPU, memory, and runtime statistics | Endpoint accessibility depends on deployment environment |

The flow is typically **service or host → exporter → Prometheus**. The exporter reads the underlying source, builds metrics with appropriate names/labels, and serves HTTP `/metrics`; it does not need to know Prometheus's IP to push metrics.

**Pushgateway is a special case**, useful for certain batch jobs that are too short-lived to scrape directly. The job pushes metrics to Pushgateway, and Prometheus then scrapes Pushgateway. You must manage the lifecycle and deletion of pushed metrics to prevent stale data from lingering, and avoid using Pushgateway as a default path for long-running applications.

## 3. Prometheus Server: From Target to Time Series

A typical processing cycle includes:

1. **Discover:** retrieve the target list via static configuration or service discovery (Kubernetes, cloud providers, file-based discovery, etc.).
2. **Target relabel:** select, drop, or modify target addresses/labels **before** sending a scrape request.
3. **Scrape:** query the endpoint on `scrape_interval`, receive samples, and apply target labels such as `job` and `instance`.
4. **Metric relabel (if configured):** filter or rewrite sample labels **after** scraping and **before** writing to the TSDB. This step does not save the network cost of pulling data from the endpoint.
5. **Store/query/rules:** write samples into the TSDB, serve the HTTP API/PromQL, and evaluate recording/alerting rules on schedule.

A time series is uniquely identified by **metric name + full set of label pairs**. For example, `up{job="node",instance="node-exporter:9100"}` is distinct from `up{job="prometheus",instance="prometheus:9090"}`. The same metric name with different label sets represents different series.

### 3.1. `job`, `instance`, `up`, and Service Discovery

- `job` usually represents a group of targets serving the same scrape purpose; `instance` defaults to the target address after relabeling unless configured otherwise.
- `up` is generated by Prometheus for every monitored target: `1` when the scrape succeeds and `0` when it fails. `up == 0` can result from network, TLS, authentication, wrong endpoint, timeout, or a stopped application; by itself it does not prove the entire service is down.
- If a target **disappears from service discovery**, its `up` series may stop appearing rather than remaining at `0`. Therefore, add checks on expected total target/replica counts when you need to detect a service vanishing completely.

Example target relabeling using an environment label:

```yaml
scrape_configs:
  - job_name: "application"
    static_configs:
      - targets: ["api-a:8080", "api-b:8080"]
        labels:
          environment: "staging"
          service: "checkout"
    relabel_configs:
      - source_labels: [environment]
        regex: "staging"
        action: keep
```

In production environments, `static_configs` can be replaced with service discovery. Many discovery mechanisms expose temporary labels prefixed with `__meta_*`; relabeling typically promotes needed metadata into `service`, `namespace`, `team`, `environment`, etc., before temporary labels are dropped. Do not turn arbitrary metadata or dynamic IDs into Prometheus labels.

### 3.2. PromQL, TSDB, and Recording Rules

Prometheus stores samples in its local TSDB, consisting of an in-memory head for recent data, a write-ahead log (WAL) for crash recovery, and time-partitioned data blocks on disk. Data retention duration is governed by retention policies and disk capacity. **Grafana does not extend Prometheus retention**: dashboards only read whatever data the underlying source or configured long-term backends retain.

Basic PromQL examples:

```promql
# Request rate per second for each service over a 5-minute window
sum by (service) (rate(http_requests_total[5m]))

# Checkout HTTP 5xx error rate as a percentage of total requests,
# assuming instrumentation exposes code and service labels
100 *
sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))

# 95th percentile request latency (seconds) from a histogram
histogram_quantile(
  0.95,
  sum by (le, service) (rate(http_request_duration_seconds_bucket[5m]))
)
```

These examples assume the application actually exposes the corresponding metrics and labels. Guard division expressions against a zero denominator when used in alerting rules; explicitly define what zero traffic means rather than treating empty results as a service outage.

**Recording rules** periodically save the results of frequently used queries as new series, helping dashboards and alerts avoid repeating expensive calculations. **Alerting rules** evaluate PromQL conditions to produce alerts with pending/firing/resolved states. Both are evaluated by Prometheus; Alertmanager receives the resulting alerts and does not run PromQL itself.

When long-term storage or multi-cluster querying is needed, you can integrate remote write and a compatible metrics backend (such as Thanos, Grafana Mimir, or VictoriaMetrics, depending on your architecture). These are optional extensions and are **not required** for a standalone Prometheus deployment to function.

## 4. Alertmanager: Turning Alerts into Useful Notifications

Prometheus decides **which conditions warrant an alert**; Alertmanager decides **which notifications are sent, to whom, and when**.

```mermaid
flowchart LR
    A[Prometheus alerting rule] -->|Firing / resolved| B[Alertmanager]
    B --> C[Group by labels]
    C --> D[Dedup + silence + inhibition]
    D --> E{Routing tree}
    E -->|critical| F[On-call / pager]
    E -->|warning| G[Chat / email]
```

- **Grouping:** bundles alerts sharing common attributes (such as `alertname`, `cluster`, `service`) to reduce notification noise. `group_wait`, `group_interval`, and `repeat_interval` control group notification timing.
- **Deduplication:** avoids sending duplicate copies of the same alert/group when multiple sources or evaluation cycles emit matching alerts.
- **Routing:** traverses a routing tree based on labels such as `team`, `severity`, and `environment`; each route attaches a receiver (webhook, email, on-call system, etc.).
- **Silence:** temporarily mutes notifications matching specific label matchers during maintenance windows. Silencing does not delete alerts from the data source.
- **Inhibition:** a higher-level firing alert can suppress notifications for dependent alerts—for instance, suppressing per-instance alerts when a cluster-wide outage alert is already firing.

Operational alert design should establish clear owners/receivers, stable labels, informative `summary`/`description` fields, runbook links, and environment identifiers. Avoid firing one alert per request or placing `request_id`/`user_id` into alert labels: doing so inflates cardinality and breaks alert grouping.

**Distinction from Grafana Alerting:** Grafana includes its own system for defining, evaluating, and routing alerts. If you adopt Prometheus rules → Alertmanager, keep a single source of truth for alert definitions so you do not send duplicate notifications for the same condition. Systems can use both mechanisms, provided clear ownership and deduplication conventions exist.

## 5. Grafana: Where Humans Explore and Observe

Grafana connects to a **Prometheus data source** over its HTTP API. When a user opens a dashboard, Grafana issues PromQL queries to Prometheus and renders time series, stats, tables, heatmaps, and more. Prometheus still performs the actual query execution and sample retrieval.

Structure dashboards in priority order:

1. **Service overview:** traffic, error ratio, latency, and saturation, making service health immediately clear.
2. **Drill-down:** filter variables for `environment`, `service`, `instance`, and `job`, keeping variable cardinality and rendered series counts under control.
3. **Infrastructure:** CPU, memory, filesystem, network, and scrape health to explain underlying symptoms.
4. **Investigation:** links to logs/traces if the organization runs compatible data sources; metrics alone rarely contain single-request context.

Three common pitfalls:

- When Grafana runs inside Docker Compose on the same network, the data source URL is typically `http://prometheus:9090`. Inside the Grafana container, `http://localhost:9090` points to **the Grafana container itself**, not the Prometheus container.
- Panel queries must match the actual scraped metric names, labels, and time range; Grafana cannot fabricate data that does not exist.
- Dashboards with many template variables spanning thousands of label values, heavy queries, and long time ranges can slow down Prometheus. Recording rules, sensible query limits, and clean label design help reduce load.

## 6. Hands-On Lab: Running Four Components and Observing a Failing Target

This lab demonstrates **Node Exporter → Prometheus → Grafana** and **Prometheus alerting rule → Alertmanager**. You need Docker and Docker Compose; place the sample files **in their own dedicated lab directory**. Illustrative commands and paths are for learning environments, not hardened production security configurations.

### 6.1. Prometheus Configuration (`prometheus.yml`)

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/alerts.yml

scrape_configs:
  - job_name: "prometheus"
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: "node"
    static_configs:
      - targets: ["node-exporter:9100"]

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
```

`job_name` defines the scrape group. The hostnames `prometheus`, `node-exporter`, and `alertmanager` here are Compose service names on the shared network. In a real cluster, replace static targets with appropriate service discovery so monitoring keeps up with scaling up and down.

### 6.2. Recording/Alerting Rules (`alerts.yml`)

```yaml
groups:
  - name: "demo-availability"
    rules:
      - record: "job:up:sum"
        expr: "sum by (job) (up)"

      - alert: "TargetDown"
        expr: "up == 0"
        for: 5m
        labels:
          severity: "warning"
          team: "platform"
        annotations:
          summary: "Cannot scrape {{ $labels.job }} / {{ $labels.instance }}"
          description: "Target has been failing continuously for at least 5 minutes; check endpoint, network, and logs."
```

`job:up:sum` is a new time series periodically computed by the recording rule. The condition `up == 0` only enters **firing** if it stays true for at least `5m` (in addition to evaluation-interval wait time). This threshold filters out transient scrape glitches.

### 6.3. Alertmanager (`alertmanager.yml`)

```yaml
route:
  receiver: "demo-sink"
  group_by: ["alertname", "job"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
  - name: "demo-sink"
```

The `demo-sink` receiver **has no external delivery integration**, which is suitable when you only want to inspect alerts in the Alertmanager UI. To receive real notifications, configure a supported receiver integration (such as `webhook_configs` pointing to a running endpoint, or email/chat/on-call integrations) and route alerts to it; do not treat an alert appearing in the UI as proof that external notifications were delivered.

### 6.4. Running with Compose (`compose.yaml`)

```yaml
services:
  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./alerts.yml:/etc/prometheus/alerts.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"

  node-exporter:
    image: prom/node-exporter:latest
    ports:
      - "127.0.0.1:9100:9100"

  alertmanager:
    image: prom/alertmanager:latest
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
    ports:
      - "127.0.0.1:9093:9093"

  grafana:
    image: grafana/grafana:latest
    environment:
      GF_SECURITY_ADMIN_PASSWORD: "${GRAFANA_ADMIN_PASSWORD:?Set_GRAFANA_ADMIN_PASSWORD}"
    volumes:
      - grafana-data:/var/lib/grafana
    ports:
      - "127.0.0.1:3000:3000"

volumes:
  prometheus-data:
  grafana-data:
```

Set the `GRAFANA_ADMIN_PASSWORD` environment variable to a lab-specific password (for example, using `export` in a Unix shell or `$env:GRAFANA_ADMIN_PASSWORD = '...'` in PowerShell), then run:

```bash
docker compose up -d
docker compose ps
```

`latest` tags keep the lab example concise; in real deployments, **pin tested versions**, configure authentication and transport encryption, and manage secrets and resource limits. By default, `node-exporter` in Compose observes only the container/namespace it is given and **does not automatically provide full host visibility**. Measuring the entire host requires deployment flags, mounts, and security permissions appropriate to the OS and environment.

### 6.5. Verifying Data and Alerts

| Check | Action | Expected Result |
| --- | --- | --- |
| Prometheus discovers targets | Open `http://localhost:9090/targets` | Both `prometheus` and `node` targets show status UP |
| Metrics exist | Query `up` and `job:up:sum` in Prometheus | Receive samples for both jobs and the recording rule series after an evaluation cycle |
| Grafana reads Prometheus | Open `http://localhost:3000`, add Prometheus data source with URL `http://prometheus:9090` | Save & test succeeds; a panel for `up{job="node"}` displays data |
| Trigger alert | Run `docker compose stop node-exporter` | Target `node` switches to DOWN; after at least 5 minutes of evaluation, `TargetDown` enters firing |
| Alertmanager receives alert | Open `http://localhost:9093` | See the corresponding `TargetDown` alert after Prometheus sends it; the demo receiver emits no external notification |
| Recovery | Run `docker compose start node-exporter` | Scraping recovers; rule stops firing and Alertmanager handles resolution |

Note that real-world timings include additional delay from scrape intervals, rule evaluation intervals, and `group_wait`. Run `docker compose down` to stop the lab; volumes holding TSDB and Grafana data persist unless explicitly removed.

To replace `node-exporter` with a real application, expose a `/metrics` endpoint, add a scrape target and service labels, and build dashboards for request rate, error rate, and latency. You will need a load generator to send traffic to the application so counters and histograms produce meaningful samples.

## 7. Label Design and Operating the Ecosystem

### 7.1. Cardinality: Costs Grow with Label Combinations

For a metric with labels `service` (10 values), `instance` (20), `route` (50), and `code` (5), theoretical combinations can reach **10 × 20 × 50 × 5 = 50,000 series** for just a single metric name before counting any other metrics. Not every combination occurs in practice, but this estimation helps catch overly broad label schemas.

Avoid using `user_id`, `request_id`, `session_id`, client IPs, or timestamps as labels. Prefer labels with bounded value sets such as `service`, `environment`, `region`, `method`, normalized `route`, and `status_class`. Data needed to look up a single request belongs in logs or traces rather than time series.

Practical cost-reduction practices:

- Instrument only metrics that answer concrete operational questions; avoid exposing every conceivable dimension.
- Normalize labels at the source and monitor label churn (label values continually being replaced). `metric_relabel_configs` is a secondary filtering safeguard, not a substitute for sound instrumentation design.
- Monitor Prometheus's own health: current active series (`prometheus_tsdb_head_series`), scrape duration, sample ingestion volume, query execution time, and CPU/RAM/disk pressure.
- Use recording rules for repeated heavy queries while still keeping the output series count of recording rules controlled.

### 7.2. Ownership Boundaries and Reliability

| Symptom | Component to Check First | Questions to Answer |
| --- | --- | --- |
| Blank dashboard | Grafana data source → Prometheus `/targets` → exporter | Is the data source URL reachable on the network? Does the metric exist in the selected timeframe? |
| `up == 0` | Prometheus target details, endpoint connectivity, exporter logs | Is it DNS, TLS, auth, timeout, or a stopped process? |
| Metrics appear, but alert does not fire | Prometheus rules and PromQL expression | Has the condition held for the full `for` duration? Do labels and queries match? |
| Alert is firing, but no notification arrives | Alertmanager routing, silences, inhibitions, receivers, and logs | Does a route match a receiver? Is the receiver integration working? |
| Prometheus consumes high RAM | Cardinality, churn, scrape samples, queries | Which metric or label is creating too many series? |
| Old data disappeared | TSDB retention, volumes, remote-write backend | Did data age past retention, or was a volume lost? |

For high-availability systems, you can run multiple independent Prometheus servers to reduce the risk of lost scrapes or missed rule evaluations; this requires an appropriate query/replica identification and alert deduplication setup. **Two Prometheus instances do not automatically replicate local TSDBs to each other.** Alertmanager can run in cluster mode for HA notifications, but does not replace the metric store. Test the alerting pipeline when a node or receiver goes down.

On the security side, expose only necessary endpoints and ports; restrict access to `/metrics`, the Prometheus API, and Grafana; safeguard exporter credentials; and enforce TLS/authentication at appropriate network boundaries. Metrics can leak service names, topology, resources, and sensitive data if labels are designed carelessly.

## 8. Misconceptions to Avoid

| Misconception | Reality |
| --- | --- |
| "Exporters push metrics to Prometheus." | Normally Prometheus actively pulls/scrapes; Pushgateway is a special case. |
| "Grafana stores all metric history." | Grafana queries the data source; the TSDB or backend determines retention. |
| "Alertmanager computes error rates using PromQL." | Prometheus evaluates alerting rules; Alertmanager manages notification lifecycles. |
| "Target `up=1` means business logic is completely healthy." | `up=1` only confirms the scrape succeeded; application SLIs and synthetic checks are still required. |
| "Adding more labels always helps debugging." | Every label combination creates a series, increasing storage and query cost. |
| "Having a dashboard means you automatically get alerts." | You must define alerting rules and configure notification delivery; dashboards are only the visualization layer. |

## 9. Self-Assessment

1. When Grafana displays "No data" for `node_cpu_seconds_total`, in what order would you check components to distinguish a data source error, a scrape failure, and a missing metric?
2. If you have 200 instances and every request carries a unique `request_id` label, what happens to the series count? What label design could replace it?
3. A `TargetDown` alert is firing in Prometheus, yet no email arrives. Which component is responsible for verifying routing, silences, and receivers?
4. When hundreds of new Kubernetes Pods are added, which mechanism lets Prometheus discover targets without manually editing IP lists? Where does relabeling participate?
5. Why can't you rely solely on `up == 0` to detect every scenario where an application vanishes completely from service discovery?

**Connecting the knowledge:** understanding each component's responsibilities lets you follow the chain: **instrumentation/exporters → discovery & relabeling → scraping & labels → TSDB/PromQL → recording/alerting rules → Alertmanager/Grafana → operational optimization**. Each link has its own inspection points and performance pitfalls; when troubleshooting an incident, trace along the data and alert path instead of staring only at the final chart.
