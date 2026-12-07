# Prerequisites and Learning Sequence from Collection to Operating Prometheus

## 1. Goals and the Big Picture

Prometheus is a system for monitoring and storing **time-series metrics**. A time series is identified by a metric name and its set of **labels**; each data sample carries a value and a sampling timestamp. Prometheus usually **actively pulls** data over HTTP from metrics endpoints (**scrapes**), stores samples in a local time-series database (**TSDB**), supports querying with **PromQL**, and evaluates **recording rules** and **alerting rules**. Grafana can query Prometheus to build dashboards; Alertmanager receives alerts to group, route, and deliver notifications.

This lesson belongs to the **Overview** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. The goal is not just to get a single Prometheus instance running, but to know **what to learn and verify, and in what order**, to operate a useful, reliable, and cost-controlled metrics system. After this lesson, learners will be able to:

1. Explain the data flow from an application/exporter to the TSDB, queries, dashboards, and alerts.
2. Identify the foundational knowledge required before configuring scrapes, discovery, relabeling, and PromQL.
3. Deploy a small lab, verify targets, validate label correctness, and observe the alert lifecycle.
4. Plan next steps for metric design, recording/alerting rules, storage, Grafana, cardinality, and troubleshooting.

The processing flow to keep in mind:

```mermaid
flowchart LR
    A["Application / exporter<br/>HTTP /metrics"] --> B["Service discovery<br/>Find targets"]
    B --> C["Target relabeling<br/>Select targets, normalize labels"]
    C --> D["HTTP scrape<br/>Check up status"]
    D --> E["Metric relabeling<br/>Filter samples before ingestion"]
    E --> F["Prometheus TSDB<br/>WAL, blocks, retention"]
    F --> G["PromQL and recording rules"]
    G --> H["Grafana / API"]
    G --> I["Alerting rules"]
    I --> J["Alertmanager"]
```

Prometheus does not invent your application's business metrics. You must **instrument** the application with a suitable library or deploy an **exporter** to convert another system's telemetry into Prometheus format. These stages have separate responsibilities: scraping handles collection; PromQL answers questions about collected data; alerting turns signals into actionable conditions.

## 2. Prerequisites to Master

### 2.1. Systems, Networking, and Application Operations

| Foundation | How Deeply Do You Need It? | Why Does Prometheus Need It? |
| --- | --- | --- |
| Linux and processes | Understand CPU, RAM, file descriptors, disk, processes, services, and reading logs | Diagnosing broken exporters, overloaded Prometheus instances, or full disks |
| HTTP and networking | Understand URLs, DNS, IPs, ports, status codes, timeouts, TLS, and firewalls | Verifying whether Prometheus can reach `/metrics` |
| Containers / Kubernetes | Understand containers, network namespaces, service DNS, and inspecting Pods/Services in Kubernetes | `localhost` inside a container does not reach other containers; targets can change dynamically |
| YAML and configuration | Read nested structures, lists, strings, and indentation | Authoring and validating `prometheus.yml`, rules, and discovery configs |
| Monitoring and SRE | Distinguish metrics, logs, traces; understand SLI/SLO, errors, latency, and availability | Selecting signals and alert conditions that reflect real user experience |
| Time and statistics | Understand timestamps, sampling intervals, rates/sec, averages, and percentiles | Avoiding miscalculations of `rate`, `increase`, p95, or misreading sparse data |

Example: for an application on port 8080, running `curl -i http://app:8080/metrics` from **the same network environment where Prometheus runs** is much more informative than testing only from your laptop. An HTTP 200 status and valid payload are the first requirement; you still must verify that the target appears as `UP` in the Prometheus UI.

### 2.2. Time-Series, Metric, and Label Model

One metric can contain multiple distinct series:

```text
http_requests_total{service="checkout",method="GET",code="200"} 12500
http_requests_total{service="checkout",method="POST",code="500"} 38
```

The two lines above share the same metric name but have different label combinations, making them **two separate time series**. Labels let you filter and aggregate along meaningful dimensions such as `service`, `instance`, `method`, `code`, or `env`. Conversely, labels holding `user_id`, `request_id`, UUIDs, or URLs with random parameters can create a massive number of series.

Master the commonly used metric types:

| Type | Meaning | Example | Proper Usage |
| --- | --- | --- | --- |
| **Counter** | Value that normally increases and can reset to 0 on process restart | `http_requests_total` | Compute rate using `rate(...[5m])`, or increase using `increase(...)` |
| **Gauge** | Value that can increase or decrease | `process_resident_memory_bytes` | Read instantaneous values, `avg_over_time`, `max_over_time` as appropriate |
| **Histogram** | Records distribution of observations across buckets, along with count and sum; *classic* form uses `_bucket`, `_count`, `_sum` suffixes | `http_request_duration_seconds_bucket` | Compute p95 via `histogram_quantile` after summing bucket rates |
| **Summary** | Tracks total count and sum of observations; can expose client-computed quantiles | `rpc_duration_seconds` | Avoid directly adding or averaging quantiles from multiple instances for a service-wide quantile |

Prometheus now also supports the **native histogram** variant. Beginners should get comfortable reading classic histograms first before learning native histogram syntax in advanced topics. Metrics should carry **clear units**: durations usually use seconds (`_seconds`), sizes use bytes (`_bytes`), and counters typically carry the `_total` suffix.

### 2.3. Choose the Signal Before Choosing the Dashboard

For an API, start with four signal groups:

- **Traffic:** requests/second by service and normalized endpoint.
- **Errors:** failed request ratio (explicitly define 5xx, timeouts, or business errors).
- **Latency:** p50/p95/p99 from a histogram with suitable buckets.
- **Saturation:** CPU, RAM, queue depth, connection count, thread or pool limits.

An example of a good operational question is: "Over the last 10 minutes, did checkout's 5xx rate exceed the SLO threshold?" A question like "What metrics does this server have?" often leads to lots of charts without actionable signals.

## 3. Recommended Learning Order and Milestone Criteria

Learn in the sequence **emit data → collect → organize labels → query → detect anomalies → visualize → operate**. Do not design complex alerts before confirming that counters, labels, and scraping behave as expected.

| Stage | Core Focus | Mandatory Lab Exercise | Sign of Mastery |
| --- | --- | --- | --- |
| **0. Foundations** | HTTP, DNS, containers, counter/gauge/histogram, time series | Inspect several lines of exposition format | Can explain how many series a metric produces and why |
| **1. Emitting metrics** | Instrumentation, exporters, metric names, units | Query a `/metrics` endpoint | Can point out useful metrics and their types |
| **2. Collection** | `scrape_interval`, `scrape_timeout`, targets, `up` | Configure at least two scrape jobs | Both targets `UP`; can diagnose why a target goes `DOWN` |
| **3. Discovery and labels** | Static, file/service discovery, `relabel_configs`, `metric_relabel_configs`, stable labels | Add `env`/`service` labels; distinguish target filtering vs metric filtering | Avoids unbounded IDs as labels; understands cardinality impact |
| **4. Querying** | Instant/range vectors, selectors, `rate`, `increase`, `sum by`, histograms | Write throughput, error rate, and p95 queries | Can explain units and query windows |
| **5. Rules and alerting** | Recording rules, alerting rules, `for`, Alertmanager | Stop an exporter and observe alert state transitions | Distinguishes `pending`/`firing`/`resolved`; knows where notification channels are configured |
| **6. Visualization** | Grafana data sources, dashboards, template variables, query range | Create panels for `up`, request rate, and CPU | Dashboard accurately reflects service, environment, and time range |
| **7. Operations** | TSDB, retention, WAL, backup/HA, security, performance | Inspect `prometheus_tsdb_head_series`; simulate timeout/disk issues | Has verification runbooks, storage plan, and label budget |

These stages form a **dependency chain**, not a requirement to master every topic at an expert level in one sitting. Conclude each stage with observable evidence: endpoint URLs, the Targets page, PromQL expressions, alert states, dashboard screenshots, or incident root-cause notes.

## 4. End-to-End Lab: From Scrape to Alert and Grafana

The lab uses Docker Compose with Prometheus, Node Exporter, and Grafana. Node Exporter provides system metrics; Prometheus also exposes its own operational metrics. Images use the `latest` tag to keep examples concise; **for long-term use or production deployments, pin tested versions**, manage configuration cleanly, and secure exposed ports.

### Step 1 — Create Three Files in a Lab Directory

File `compose.yml`:

```yaml
services:
  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=7d
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules.yml:/etc/prometheus/rules.yml:ro
      - prometheus-data:/prometheus

  node-exporter:
    image: prom/node-exporter:latest

  grafana:
    image: grafana/grafana:latest
    ports:
      - "127.0.0.1:3000:3000"
    volumes:
      - grafana-data:/var/lib/grafana

volumes:
  prometheus-data:
  grafana-data:
```

File `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]
        labels:
          env: lab
          service: prometheus

  - job_name: node
    static_configs:
      - targets: ["node-exporter:9100"]
        labels:
          env: lab
          service: node
```

File `rules.yml`:

```yaml
groups:
  - name: lab-rules
    interval: 15s
    rules:
      - record: job:prometheus_http_requests:rate5m
        expr: sum by (job) (rate(prometheus_http_requests_total[5m]))

      - alert: TargetDown
        expr: up{job="node"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Node Exporter cannot be scraped"
          description: "Check container, network, and metrics endpoint."
```

**Why declare it this way?** All containers share Compose's default network, so Prometheus reaches the exporter via the service name `node-exporter:9100`. `localhost` inside the Prometheus container refers only to the Prometheus container itself. TSDB data uses a volume so it survives container recreation; `retention.time=7d` caps retention by time, though actual disk usage still needs monitoring. Ports 9090 and 3000 bind to the lab host's loopback interface, preventing accidental exposure of admin UIs to external networks.

### Step 2 — Run and Verify Collection

```bash
docker compose up -d
docker compose ps
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:9090/api/v1/targets
```

Open `http://127.0.0.1:9090/targets` or `Status → Target health` (depending on version). Both `prometheus` and `node` jobs should show **UP**. On the Query page, try:

```promql
up
up{job="node"}
scrape_duration_seconds{job="node"}
scrape_samples_scraped{job="node"}
prometheus_tsdb_head_series
```

A discovered target whose scrape fails usually produces `up = 0`. If a selector **returns no series**, inspect the job configuration, service discovery, labels, query time, and whether the target ever existed. The two cases—"0" and "no data"—have different meanings.

### Step 3 — Read PromQL from Simple to Aggregated

Practice in this order:

```promql
# 1. Instant value: scrape status
up{env="lab"}

# 2. Request rate per second for Prometheus HTTP handlers
rate(prometheus_http_requests_total{job="prometheus"}[5m])

# 3. Total rate by job, aggregating remaining labels
sum by (job) (rate(prometheus_http_requests_total[5m]))

# 4. CPU utilization (excluding idle time)
100 * (1 - avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])))

# 5. Available RAM in MiB
node_memory_MemAvailable_bytes / 1024 / 1024

# 6. Query the series persisted by the recording rule
job:prometheus_http_requests:rate5m
```

Each line above is **a separate query**. Do not paste the whole block into the query input at once. `rate(counter[5m])` calculates the average per-second rate of increase while handling counter resets; never compute simple subtraction between two samples for a counter. `sum by (job)` drops labels outside the grouping clause, changing the resulting series set. `scrape_interval` controls collection frequency; the `[5m]` window defines the data range used to calculate the rate—these two parameters serve different roles.

When you add an application exposing the classic histogram `http_request_duration_seconds_bucket`, you can estimate p95 per service with:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

This p95 query **only returns results when an application emits the matching histogram metric**; the Node Exporter lab does not generate HTTP histograms on its own. For classic histograms, preserve the `le` label when aggregating buckets. The estimated p95 depends on bucket boundaries and differs from average latency computed via `rate(_sum[5m]) / rate(_count[5m])`. With multiple instances, never average per-instance p95 values to estimate system-wide p95.

### Step 4 — Observe the Alert Lifecycle

Open `/rules` and `/alerts` to confirm the `lab-rules` group loaded. Then simulate an unreachable exporter:

```bash
docker compose stop node-exporter
```

After a few scrape cycles, `up{job="node"}` drops to `0`. The `TargetDown` alert moves from **inactive** to **pending**; once the condition holds continuously for `for: 2m`, it transitions to **firing**. Restart the exporter:

```bash
docker compose start node-exporter
```

Once scraping succeeds again and the expression no longer evaluates as true, the alert stops firing. This lab only defines an **alerting rule inside Prometheus**; sending emails, Slack messages, or on-call pages requires deploying **Alertmanager**, configuring `alerting.alertmanagers`, and defining routes/receivers in Alertmanager. Learn `group_wait`, `group_interval`, `repeat_interval`, silences, and inhibition before operating multi-team alerting.

### Step 5 — Connect Grafana

Visit `http://127.0.0.1:3000` and complete initial setup. Add a **Prometheus** data source using URL `http://prometheus:9090` since Grafana runs on the same Compose network. Build a minimal dashboard with these panels:

- **Target health:** `up{env="lab"}` by `job` and `instance`.
- **Scrape duration:** `scrape_duration_seconds{env="lab"}`, unit set to seconds.
- **Prometheus traffic:** `sum by(job) (rate(prometheus_http_requests_total[5m]))`, unit requests/sec.
- **Node Exporter CPU:** the CPU expression from Step 3, unit percent.

Test the panels while stopping and starting the exporter. A dashboard is only trustworthy when its queries, labels, time filters, and display units are all accurate. Never assume a green panel proves the system is healthy if an entire group of metrics has disappeared.

### Step 6 — Clean Up the Lab

```bash
docker compose down
```

This stops the services while preserving data volumes. Only run `docker compose down -v` **when you intentionally want to delete the lab data**.

## 5. Deepening Knowledge Along the Data Flow and Key Decisions

### 5.1. Instrumentation and Scraping: Laying an Accurate Foundation

Prometheus samples at discrete points in time. Not every event is preserved individually as in logs; metrics represent aggregated measurements. When adding a metric to an application, clarify: "Who uses this metric?", "What is the unit?", "Which labels are needed for operational decisions?", and "How does the metric behave when the process restarts?"

A scrape job configuration must have a clear purpose. Key points to remember:

- `scrape_configs` defines jobs and targets. `job` and `instance` are common labels identifying the data source.
- `scrape_interval` sets how often Prometheus scrapes; `scrape_timeout` must not exceed that interval.
- `up` is generated by Prometheus to reflect scrape success, **not whether the business API is ready to serve requests**.
- `scrape_samples_scraped` and `scrape_duration_seconds` help spot overly heavy endpoints or scrapes nearing timeout.
- Standard exporters cover operating systems, databases, and external services; avoid writing custom exporters when standard instrumentation libraries already work.

A measurement can still be wrong even when a target is `UP`—for instance, if the app stops updating a gauge, system clocks drift, metrics are renamed during a deploy, or an exporter lacks permissions to read its source. Always verify both **scrape reachability** and **data semantics**.

### 5.2. Discovery, Relabeling, and Label Stability

With a few fixed targets, `static_configs` suffices to get started. When instance counts fluctuate, use file discovery, Kubernetes service discovery, or another platform-appropriate discovery mechanism. Discovery yields targets with metadata; **target relabeling** decides which targets to keep or drop, rewrites addresses, or normalizes labels before scraping.

| Mechanism | When Does It Run? | Typical Tasks |
| --- | --- | --- |
| `relabel_configs` | After discovery, **before scraping** | Select Pods with matching annotations, rewrite `__address__`, assign `service` from metadata |
| `metric_relabel_configs` | After scraping, **before ingesting samples** | Drop unwanted metrics/labels to reduce ingested series count |
| `write_relabel_configs` | Before sending to `remote_write` | Filter/relabel samples forwarded to external storage |

Example snippet added to a specific job to drop high-cardinality labels at ingestion:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "request_id|trace_id"
```

This is a **configuration snippet** placed inside a `scrape_configs` entry, not a standalone file. Dropping labels can cause previously distinct series to collide on identical label sets; the best practice remains **not emitting** per-request labels in instrumentation at all. Post-scrape filtering also does not eliminate generation cost inside the app or network transfer from the endpoint; target relabeling is more appropriate when dropping an entire target.

Label design should follow conventions: `env`, `cluster`, `namespace`, `service`, `instance`, and business labels with bounded value sets. Avoid unbounded labels such as email, user ID, session ID, or URLs containing order IDs. Normalize `/orders/123456` to `/orders/{id}` before exposing metrics.

### 5.3. Cardinality: The Multiplication Often Overlooked

Suppose a metric has 20 endpoints, 5 methods, 6 status-code groups, and 30 instances. If every combination occurs, that single metric alone can produce:

```text
20 × 5 × 6 × 30 = 18,000 series
```

If each request also carries a distinct `user_id`, the series count can scale dramatically with user count. Every series consumes memory for indexing and head series, WAL/block storage, scrape overhead, query cost, and potentially remote storage. Classic histograms multiply this further by the number of buckets plus `_sum` and `_count` series; therefore, estimate total series across **the entire metric family**, not just a single metric name.

Monitor `prometheus_tsdb_head_series` and scraped sample counts per job to spot trends. When series counts spike unexpectedly, trace down the metric and label driving the growth, then fix instrumentation, reduce label dimensions, or drop unused metrics. Adding RAM or disk only treats the symptom short term.

### 5.4. PromQL: Connecting Measurements to Operational Questions

How to read a PromQL query:

1. **Selector:** choose the metric name and label matchers, e.g., `{service="checkout",env="prod"}`.
2. **Time range:** use an instant vector or a range vector `[5m]`; ranges that are too short may lack enough samples.
3. **Functions:** `rate`, `increase`, `max_over_time`, `histogram_quantile`, etc., matching the metric type.
4. **Aggregation:** `sum by(...)` or `sum without(...)`, deciding which labels to preserve.
5. **Comparison:** evaluate against baselines/SLOs; interpret units and timestamps clearly.

Assuming the app emits metrics with `service` and `code`, the 5xx ratio can be written as:

```promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
```

This query is a **template to adapt to real labels**: if the app uses `status` instead of `code`, update the selector. A service with zero traffic may have no samples or a zero denominator; define an explicit policy for "no traffic" before turning the query into an alert. Request error rate is distinct from restart counts or `up` status.

Recording rules save periodically evaluated query results as new series. They work well for repeated, expensive expressions or keeping definitions consistent across dashboards and alerts. Rule names should reflect aggregation dimensions and operations, such as `job:prometheus_http_requests:rate5m` in the lab. Whenever labels or PromQL expressions change, review dashboards and alerts depending on that rule.

### 5.5. Alerting: From Signal to Action

A useful alert must carry **a verifiable cause, severity, impact, and first response action**. `up == 0` is an infrastructure indicator; 5xx ratio or latency breaching an SLO reflects user impact much more clearly. Use a `for` clause to suppress transient blips, without setting it so long that urgent incidents go unnoticed.

Prometheus evaluates the expression and transitions the alert to firing. Alertmanager performs deduplication, grouping, routing, silencing, and notification delivery through receivers. A firing rule **does not guarantee anyone receives a notification** unless delivery to Alertmanager and notification channels are configured.

Before putting an alert into on-call rotation, practice:

- Intentionally triggering a controlled fault to verify state transitions and routing labels.
- Confirming the runbook explains which dashboards, logs, service states, and recovery steps to check.
- Verifying the alert auto-resolves when signals return to normal, avoiding thresholds that flap repeatedly.
- Testing actual delivery to the target person/team in an allowed environment; never stop at "the rule syntax is valid."

### 5.6. TSDB Storage, Performance, and Data Lifecycle

Prometheus writes incoming data into the head block and a **write-ahead log (WAL)** for crash recovery; older data is compacted into TSDB blocks. Storage consumption depends on series count, samples/sec, retention duration, label churn, and compression efficiency. Keeping more days of data increases disk demand, while lowering `scrape_interval` will not save you if label counts grow unboundedly.

Topics to study sequentially as you move toward operations:

| Aspect | Question to Answer | Signals to Monitor |
| --- | --- | --- |
| Retention | How long to retain data, where, and at what cost? | Volume size, data growth rate, queryable time span |
| Ingestion | How many samples/sec are ingested, and from which jobs? | Target count, samples/scrape, scrape errors, head series |
| Querying | Are dashboards or rules running overly heavy queries? | Query latency, timeouts, queries scanning excessive series |
| Availability | If one Prometheus dies, do data and alerts survive? | Recovery capability, HA topology, duplicate alert handling |
| Long-term data | Do we need remote write/query or extended storage? | Long-term query needs, multi-cluster aggregation, budget, latency |

Prometheus TSDB is by default **local storage for a single instance**, not an automatically distributed database. When HA or long-term retention is required, design the architecture explicitly: multiple replicas, duplicate-alert handling, verified snapshots/backups, or a compatible remote storage platform. Never treat a container volume alone as a complete backup strategy. Never modify active WAL/block files directly without proper recovery procedures.

In production, lock down access to the UI, API, and exporters; allow only required networks to reach endpoints, use TLS/authentication where appropriate, manage secrets safely, and scope service discovery permissions. A metrics endpoint can leak service names, hosts, routes, and internal topology; treat it as operational data worth protecting.

## 6. Troubleshooting Flow When Data or Alerts Look Wrong

Trace from the **data source** toward the **display layer**, verifying each checkpoint with evidence:

| Symptom | First Check | Next Step |
| --- | --- | --- |
| Target `DOWN`, `up=0` | `/targets`, HTTP/TLS/timeout errors; test `/metrics` from Prometheus's network | Fix DNS/port, firewall, TLS, endpoint, or exporter resources |
| No targets visible | Job config, discovery, `relabel_configs`, and label filters | Check discovery source, keep/drop rules, and label names |
| Target `UP` but expected metric missing | `/metrics` output, metric name, `metric_relabel_configs`, query time | Fix instrumentation, selector, or sample-dropping rules |
| Slow queries, rising memory | `prometheus_tsdb_head_series`, label counts, overly wide ranges, aggregations | Reduce labels/cardinality, optimize queries, add recording rules where sensible |
| Wrong or suspiciously "clean" p95 | Bucket boundaries, `le` label, `rate` window, aggregation grouping | Fix histogram configuration and aggregation queries |
| Alert firing but no message received | `/alerts` page, Alertmanager connectivity, routes/receivers, silences | Verify the delivery path from rule evaluation to notification channel |
| Blank dashboard | Data source URL from Grafana's network, permissions, time range, selector | Check data source, then run the exact PromQL query in Prometheus directly |
| Disk nearly full | Retention, samples/s, head series, data growth | Audit labels, tune retention to real needs, plan scaling or remote storage |

Example: when a dashboard shows "No data," ask "Does this query return series in the Prometheus UI?", then "Is the target UP?", and finally "Is the exporter emitting the metric?" If Prometheus has the data while Grafana does not, focus on the data source, label selectors, and time window instead of randomly tweaking the exporter.

## 7. Capstone Exercise and Completion Criteria

Suppose operations runs three instances of a checkout service. Sketch a monitoring setup answering: **is the service reachable, how fast are requests arriving per second, what is the 5xx error ratio, is p95 breaching its target, and when should on-call be paged?**

Work through these steps in order:

1. **Metric specification:** specify the request counter, latency histogram, and resource gauges; choose `env`, `service`, `instance`, `route`, and `code` labels while listing labels that must be excluded.
2. **Collection path:** trace endpoint/exporter → discovery → target relabeling → scrape → metric relabeling → TSDB. Explain why an instance vanishing from discovery differs from a target showing `up=0`.
3. **Queries:** write expressions for requests/sec, 5xx/total request ratio, and p95 per service; explicitly state which metrics the application must expose.
4. **Operations:** define one shared recording rule, one alert with `for`, and a brief runbook. Identify which parts of Prometheus and Alertmanager handle each step.
5. **Verification:** run the lab, capture/record `UP` → `DOWN` → `UP` transitions, and observe `pending` → `firing` and recovery. Inspect volume/retention and current series count.

A solution meets expectations when it provides **empirical evidence** for every step, uses queries aligned with metric types and units, keeps label cardinality controlled, and defines clear actions when alerts fire. You do not need a Kubernetes cluster or remote storage on day one; scale out only after understanding your data and the limits of a single-Prometheus model.

## 8. Next-Steps Roadmap After the Overview

After this lesson, study topics in dependency order:

1. **Collection and discovery:** exporters, service discovery, target lifecycles, scrape failures.
2. **Labels and relabeling:** label schemas, keep/drop rules, metric filtering, cardinality budgets.
3. **PromQL:** selectors, vector matching, `rate`/`increase`, aggregations, histogram quantiles.
4. **Recording/alerting rules:** evaluation, alert states, SLOs, Alertmanager routing.
5. **Grafana and interpretability:** service dashboards, template variables, ranges, units, linking to logs/traces when needed.
6. **TSDB and operations:** WAL, retention, query/ingestion performance, backup/HA, security, troubleshooting, and storage scaling.

The guiding principle throughout is **signal quality before chart quantity**. Once you understand a sample's journey, you can pinpoint whether an issue lives in instrumentation, scraping, labels, PromQL, rules, Grafana, or storage infrastructure—fixing the right layer without adding unnecessary cost.
