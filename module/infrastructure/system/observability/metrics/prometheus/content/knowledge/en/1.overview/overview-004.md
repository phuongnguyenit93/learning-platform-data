# Active HTTP Pull Collection Model and Push Ingestion Scenarios

Prometheus is a monitoring system that stores **metrics as time series**. In the `OBSERVABILITY_METRICS_PROMETHEUS` module, mastering how metrics flow from applications into Prometheus is the foundation for configuring scrapes, service discovery, relabeling, querying with PromQL, building recording/alerting rules, integrating Grafana, and controlling TSDB and cardinality costs. This lesson focuses on **active collection over HTTP (pull)**, why Prometheus chose this model, and the scenarios that call for receiving metrics via **push**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the path of a sample from a `/metrics` endpoint to the TSDB and distinguish **target**, **job**, **scrape**, and **time series**.
2. Configure an HTTP scrape job, verify `up`, and tell the difference between a failing target and a target that disappeared from discovery.
3. Choose the right approach for long-running applications, short-lived batch jobs, host-bound tasks, and network-isolated infrastructure.
4. Accurately describe the roles of Pushgateway, `remote_write`, and the OTLP receiver, including their limitations and operational risks.

## 2. Default Flow: Prometheus Actively Pulls Metrics

In the pull model, **the application or exporter opens an HTTP endpoint exposing its current state**; Prometheus actively sends periodic HTTP requests to that endpoint. The application does not need to know Prometheus's address and does not have to actively push individual events.

```mermaid
flowchart LR
    SD["Static config /<br/>service discovery"] -->|"Target list"| P["Prometheus<br/>scrape manager"]
    P -->|"1. HTTP GET /metrics"| A["Instrumented application<br/>/metrics"]
    A -->|"2. Metrics response"| P
    P -->|"1. HTTP GET /metrics"| E["Exporter<br/>/metrics"]
    E -->|"2. Metrics response"| P
    P --> TSDB["Local TSDB<br/>samples + labels"]
    TSDB --> Q["PromQL / rules"]
    Q --> G["Grafana, API, alerts"]
```

> **Note the arrow direction:** Prometheus initiates the `GET /metrics` request; the application or exporter simply responds with metric payloads when asked.

A scrape cycle proceeds as follows:

1. **Discover targets.** Prometheus obtains a list of addresses from `static_configs` or a discovery mechanism such as Kubernetes, Consul, or file-based discovery. `relabel_configs` can keep, drop, or rewrite target labels/addresses **before scraping**.
2. **Send HTTP request.** When scheduled, Prometheus sends a `GET` request to `scheme://host:port/metrics` (defaulting to HTTP and the `/metrics` path). Protocol, authentication, TLS, path, and timeout are all configurable.
3. **Parse response.** The endpoint returns metric families in Prometheus exposition format, OpenMetrics, or another format supported by that Prometheus version. Each sample has a metric name, numeric value, and label set.
4. **Label and ingest samples.** Prometheus attaches target labels such as `job` and `instance`, applies `metric_relabel_configs` if configured, checks limits, and writes valid samples into the TSDB. Samples are timestamped at scrape time by default; certain formats may carry explicit timestamps.
5. **Query and consume.** PromQL reads time series; recording rules can store computed results as new metrics, alerting rules evaluate conditions and fire alerts, and Grafana queries data through the Prometheus API.

**Example of a scrape.** An orders service exposes:

```text
# HELP http_requests_total Total HTTP requests processed.
# TYPE http_requests_total counter
http_requests_total{method="GET",status="200"} 1527
http_requests_total{method="POST",status="500"} 8
# HELP process_resident_memory_bytes Resident memory in bytes.
# TYPE process_resident_memory_bytes gauge
process_resident_memory_bytes 22523904
```

When Prometheus scrapes target `orders-api:8080` under job `orders_api`, a series may be stored as:

```promql
http_requests_total{job="orders_api",instance="orders-api:8080",method="GET",status="200"}
```

The number `1527` is the **counter value at the time of measurement**, not the number of requests that happened only within that scrape interval. To compute the request rate per second over 5 minutes, use:

```promql
sum by (status) (rate(http_requests_total{job="orders_api"}[5m]))
```

Two samples with the same metric name and identical full label sets belong to the **same time series**. Changing even one label value, such as `status="500"` instead of `status="200"`, produces a different series. Consequently, label design directly impacts how many series the TSDB must manage.

### Commonly Confused Concepts

| Concept | Meaning in the Pull Mechanism |
|---|---|
| **Exporter / instrumented app** | Process providing an HTTP endpoint that exposes metrics. An exporter can translate metrics from systems lacking native Prometheus instrumentation (for example, node exporter). |
| **Target** | A specific endpoint that Prometheus scrapes, typically identified by the `instance` label. |
| **Job** | A group of targets serving the same purpose, configured via `job_name`; the job name normally becomes the `job` label. |
| **Scrape** | A single retrieval and processing pass of metrics from a target by Prometheus. |
| **Scrape interval** | The scheduled time interval between scrapes for a target. |
| **Scrape timeout** | Maximum duration allowed for a single scrape; must not exceed the scrape interval. |
| **Sample** | A single metric value at a timestamp, belonging to a specific time series. |
| **Service discovery** | Mechanism for finding targets when IP addresses, pods, or instances change dynamically. |

For example, with a **15-second** interval, Prometheus attempts to take state snapshots at marks near `00:00`, `00:15`, `00:30`... Even if a counter increments hundreds of times between scrapes, the application only exposes the **current cumulative value**; Prometheus does not receive hundreds of separate events. A job lasting only 2 seconds can start and exit between two scrapes, leaving Prometheus unable to observe its endpoint.

## 3. Why Is Pull over HTTP the Default Choice?

**Easy target health checking:** Prometheus knows when a target is supposed to be scraped and whether the scrape succeeded. For every scraped target, Prometheus generates the `up` metric: `1` if the scrape succeeded and `0` if it failed. This helps separate network/endpoint issues from business-layer issues.

**Centralized collection scheduling:** operations teams control `scrape_interval`, `scrape_timeout`, auth/TLS, and target counts on the Prometheus side. The same endpoint can be scraped independently by multiple Prometheus instances, which is useful when testing rules or running a redundant monitoring server.

**Discoverability and manual inspection:** you can inspect a target's metrics immediately using a browser or `curl`. When a pod is replaced, discovery updates the target list; old time series eventually stop appearing in instant queries via staleness/lookback mechanics, while historical data remains stored according to retention.

**Minimal two-way coupling:** the application only needs to serve an endpoint. You do not need to configure Prometheus's address inside every application or funnel all outbound traffic through a central collector.

The pull model does have prerequisites: Prometheus **must be able to reach the endpoint**, and the endpoint must stay alive long enough to be scraped. NAT, firewalls, isolated networks, or very short-lived processes are cases that require additional design.

## 4. Configuring and Observing an HTTP Scrape Job

The `prometheus.yml` example below scrapes Prometheus itself, an orders service, and a Pushgateway to prepare for the next section:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: orders_api
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets: ["orders-api:8080"]
        labels:
          environment: lab

  - job_name: pushgateway
    honor_labels: true
    static_configs:
      - targets: ["pushgateway:9091"]
```

`orders-api:8080` and `pushgateway:9091` are **illustrative addresses** and must be replaced with hostnames/IPs reachable **from the Prometheus process**. If Prometheus runs inside a container, `localhost` points to that container itself; keep `localhost:9090` only when Prometheus can reach itself at that address. The `pushgateway` job becomes meaningful once Pushgateway is actually running.

A few verification commands:

```bash
# Read the application's endpoint directly.
curl --fail --silent --show-error http://orders-api:8080/metrics

# Validate the configuration before loading it into Prometheus.
promtool check config prometheus.yml

# API check for current targets; or open Prometheus UI > Status > Targets.
curl --fail --silent --show-error http://localhost:9090/api/v1/targets
```

In the Prometheus Expression Browser, you can run:

```promql
# Status of each target belonging to the job.
up{job="orders_api"}

# Duration of the most recent scrape, in seconds.
scrape_duration_seconds{job="orders_api"}

# Number of samples read before the metric relabeling step.
scrape_samples_scraped{job="orders_api"}
```

The comment lines in the block above are only explanations; enter **each expression individually** in the query box. `up == 1` confirms a **successful scrape**, not that the API is serving business requests properly. `up == 0` indicates a failed scrape (such as timeout, connection error, or invalid metrics response). If a target is removed from discovery, that target's `up` series itself may **disappear**, so filtering only on `up == 0` will not cover every lost-target scenario.

Example distinguishing the two cases:

```promql
# Target is still in the scrape list, but the scrape attempt failed.
up{job="orders_api"} == 0

# No up series remains for the entire job at query time.
absent(up{job="orders_api"})
```

`absent()` only flags when the entire set of series matching the selector is missing; it does **not** automatically detect a single missing replica if other replicas in the job still exist. Monitoring expected replica counts requires additional signals from Kubernetes/service discovery or group comparison rules.

### Scrape Interval Is Not Final Alerting Latency

An incident can occur between two scrapes. Detection latency depends on the scrape interval, processing time, alerting rule evaluation interval, and any configured `for` duration. Shortening the interval speeds up detection, but increases HTTP requests, ingested samples, CPU, network traffic, and storage costs. Choose an interval aligned with SLO requirements and system characteristics, while monitoring `scrape_duration_seconds`, `scrape_samples_scraped`, and query latency.

## 5. When Do You Need Push Ingestion? Pushgateway for Short-Lived Batch Jobs

Suppose a `nightly_cleanup` job runs at 02:00, finishes in 3 seconds, and exits. With a 15-second scrape interval, Prometheus might never catch the process while it is running. For **service-level batch jobs** (whose result represents the service as a whole rather than a specific host or pod), the appropriate pattern is:

```mermaid
flowchart LR
    B["Short-lived<br/>batch job"] -->|"HTTP PUT/POST<br/>metrics after run"| PG["Pushgateway<br/>holds latest result"]
    P["Prometheus"] -->|"Scheduled<br/>GET /metrics"| PG
    PG -->|"Metrics response"| P
    P --> D["TSDB / PromQL<br/>dashboards + alerts"]
```

**Core point:** the batch job **pushes to Pushgateway**, and then **Prometheus still scrapes Pushgateway over HTTP**. Pushgateway is an intermediary cache that retains the most recent push per metric group; it is not an event queue, does not store history on Prometheus's behalf, and does not turn arbitrary targets into a push-based system.

The following example runs **after the batch confirms success** with Pushgateway available at `localhost:9091`:

```bash
printf '# TYPE batch_last_success_timestamp_seconds gauge\nbatch_last_success_timestamp_seconds %s\n' "$(date +%s)" \
  | curl --fail --show-error --request PUT --data-binary @- \
      'http://localhost:9091/metrics/job/nightly_cleanup'
```

In this example:

- `batch_last_success_timestamp_seconds` is a gauge holding the **Unix timestamp of the most recent successful run**, not a counter.
- The path `/metrics/job/nightly_cleanup` creates a **grouping key** of `job="nightly_cleanup"`. Do not attach `instance` or `pod` for a job whose semantics are service-wide.
- HTTP `PUT` replaces the entire metric group at that grouping key with the newly sent payload. With `POST`, update behavior per metric family differs from `PUT`; choose carefully to match your update lifecycle and avoid leaving stale metrics behind unintentionally.
- Prometheus samples the new value on its next scrape. Subsequent scrapes continue observing the same value until another push occurs.

Setting `honor_labels: true` on the Pushgateway scrape job preserves `job`/`instance` labels from pushed metrics when they collide with server-assigned labels; this is usually required so batch job identities are not overwritten. Check configuration docs before enabling this option on normal exporters.

You can build a schedule-staleness check like this:

```promql
# How many seconds have elapsed since the last successful batch run?
time() - batch_last_success_timestamp_seconds{job="nightly_cleanup"}

# For a job expected to succeed at least every 24 hours,
# exceeding 26 hours warrants investigation (e.g., 2-hour buffer).
time() - batch_last_success_timestamp_seconds{job="nightly_cleanup"} > 26 * 60 * 60

# Job has never pushed, metric was deleted, or Pushgateway is not being scraped.
absent(batch_last_success_timestamp_seconds{job="nightly_cleanup"})
```

The commented queries are **standalone examples**. In production, alerts should also check whether Pushgateway itself has `up == 1` to avoid mistaking a Pushgateway outage for a batch execution failure. The `push_time_seconds` metric exposed by Pushgateway records when a **push to the gateway succeeded**, which does not mean the batch completed **successfully**; therefore, maintain a separate metric reflecting business completion status.

### Risks That Must Be Actively Managed

1. **Stale data does not vanish on its own.** Pushgateway keeps exposing pushed series even if the source batch job, pod, or machine no longer exists. Have a deletion plan when jobs are retired or label sets change.
2. **`up` only reflects the gateway.** `up{job="pushgateway"} == 1` means Prometheus successfully scraped Pushgateway; it **does not prove** the batch job is still running or recently succeeded.
3. **Cardinality grows from changing labels.** If each run adds `run_id`, `pod_uid`, or `timestamp` as a label, Pushgateway accumulates many grouping keys and series. Keep label sets stable.
4. **The gateway is a dependency.** Monitor its availability, push ingestion capacity, persistence (if needed), and storage; do not treat one shared gateway as a default aggregation point for every instance.

When a job is permanently decommissioned, you can delete its metric group via the API (only when certain it is no longer used):

```bash
curl --fail --show-error --request DELETE \
  'http://localhost:9091/metrics/job/nightly_cleanup'
```

Deleting from Pushgateway **does not erase historical data in the TSDB**. Already scraped data remains in Prometheus until retention expires, and instant queries follow normal staleness/lookback rules.

### Do Not Use Pushgateway for Every Short-Lived Task

A cron job **tied to a specific host** (such as security updates on each server) should expose metrics through the **node exporter textfile collector**: a script writes a `.prom` file in exposition format into the textfile collector directory, and node exporter reads that file on Prometheus's next scrape. That preserves host lifecycle and machine labels cleanly.

If the issue is strictly **NAT/firewall** traversal, consider placing Prometheus on the same network side as the targets, running a local Prometheus/agent in that network to scrape and forward data, or using a suitable proxy mechanism such as **PushProx**. Pushing thousands of continuously running applications through Pushgateway just to bypass inbound connectivity fails to provide proper per-instance health checks and series lifecycles.

## 6. Other Push Mechanisms and Their Data Directions

The term "push" is used for several distinct protocols. Distinguish **applications pushing metrics into a receiver** from **Prometheus forwarding already-scraped data to another store**:

| Mechanism | Who Initiates Sending? | Destination | Typical Role |
|---|---|---|---|
| **HTTP scrape (pull)** | Prometheus | Application/exporter `/metrics` endpoint | Default option for long-running services and reachable targets. |
| **Pushgateway** | Batch job pushes to gateway; Prometheus pulls from gateway | Pushgateway then Prometheus | Retains short-lived **service-level** batch results so the next scrape does not miss them. |
| **Prometheus `remote_write` (outbound)** | Prometheus or Prometheus Agent | Compatible remote storage/receiver | Sends collected data to another system for storage/aggregation; **does not change the pull nature of the original source**. |
| **Prometheus Remote Write receiver** | A remote-write sender | `/api/v1/write` on Prometheus | Accepts remote write in deliberate scenarios; not recommended as a default ingestion path replacing scraping. |
| **Prometheus OTLP HTTP receiver** | OTLP HTTP–compatible OpenTelemetry SDK/Collector | `/api/v1/otlp/v1/metrics` | Integrates OpenTelemetry sources when the architecture requires sending OTLP directly to Prometheus. |
| **Node exporter textfile collector** | Script writes local file; Prometheus scrapes node exporter | Node exporter `/metrics` | Job outcomes tied to the state of **a single host**. |

In supported Prometheus versions, the two receivers below are **disabled by default**:

```bash
# Example Prometheus startup flag when the architecture genuinely needs OTLP HTTP ingestion.
prometheus --config.file=prometheus.yml --web.enable-otlp-receiver

# If Prometheus needs to receive Remote Write at /api/v1/write.
prometheus --config.file=prometheus.yml --web.enable-remote-write-receiver
```

**Never expose ingestion receiver endpoints openly to the Internet by default.** Prometheus may be deployed without built-in HTTP authentication; when enabling receivers, restrict network access, apply TLS/auth or an appropriate reverse proxy, and account for ingestion load. The OTLP receiver here is **HTTP**, not the default OTLP gRPC port used by many OpenTelemetry tools. Mapping resource attributes to labels must be designed carefully to prevent unbounded series creation.

A collector can **receive OTLP push from applications** while **exposing an endpoint for Prometheus to scrape**; data direction does not have to be identical at every hop. Similarly, Prometheus can **pull from applications and then remote-write to another backend** within the same architecture.

## 7. Choosing an Approach for a Real System

| Scenario | Approach to Consider | Why |
|---|---|---|
| Long-running API/worker with reachable endpoint | Instrument and scrape directly over HTTP | Per-instance `up`, discovery/relabeling, clear target lifecycle. |
| MySQL, Linux host, or service without `/metrics` | Deploy an appropriate exporter and scrape it | Converts existing system metrics into Prometheus format. |
| Shared nightly cleanup job running a few seconds | Pushgateway with a stable grouping key | Holds the result until the next scrape; track last success timestamp. |
| Per-host update cron job | Node exporter textfile collector | Metrics follow host lifecycle semantics without accumulating stale grouping keys. |
| Targets behind NAT/firewall | Local Prometheus/agent near targets or appropriate proxy | Still monitors individual instances and detects scrape failures. |
| Observability source emitting OpenTelemetry OTLP | Suitable collector/exporter; OTLP HTTP receiver if warranted | Adds an ingestion path when needed, with label, security, and load controls. |
| Centralized long-term metrics across multiple clusters | Scrape locally and `remote_write` to a compatible backend | Separates collection near applications from centralized storage and aggregation. |

Do not default to push just because it sounds "faster": data freshness still depends on scrape intervals, queues/receivers, network transit, rule evaluation, and dashboard refresh. Define **observability goals, workload lifecycle, network reachability, and missing-data detection** before choosing.

## 8. Hands-On Lab: Observing Pull and Push on the Same Prometheus

**Prerequisites:** Prometheus, Pushgateway, `curl`, and a `prometheus.yml` configured with addresses matching your environment. You can run this locally on a laptop using binaries or containers; if using containers, ensure DNS/networking works for the targets in your config.

1. **Enable the self-scraping `prometheus` job** from section 4. Open `http://localhost:9090/targets` and confirm the Prometheus target is **UP**; query `up{job="prometheus"}` to verify it returns `1`.
2. **Inspect raw HTTP output** with `curl http://localhost:9090/metrics`. Locate `prometheus_http_requests_total` or another self-monitoring metric. Compare the name, labels, and value against the query results in the UI.
3. **Start Pushgateway** and verify the `pushgateway` target shows **UP**. At this stage, `up{job="pushgateway"} == 1` only confirms the gateway scrape succeeds.
4. **Simulate a successful batch run** using the `printf | curl --request PUT` command from section 5; wait at least one scrape interval. Query `batch_last_success_timestamp_seconds{job="nightly_cleanup"}`, then `time() - batch_last_success_timestamp_seconds{job="nightly_cleanup"}`.
5. **Verify series lifecycle:** stop pushing new updates from the batch job and keep querying. The timestamp value remains constant while elapsed time since last success increases. Run the `DELETE` command in the lab, wait for the next scrape, and observe that the series no longer appears as an active current series.
6. **Test scrape failure:** stop Pushgateway in the lab. Observe `up{job="pushgateway"}` transition from `1` to `0` while the target remains configured. Restart the gateway and confirm recovery. If you remove the target from config/discovery, observe the difference between `up == 0` and the `up` series disappearing.

After finishing the lab, explain three operational questions in your own words: **(a)** did the batch job fail or is the gateway merely unreachable, **(b)** what signal shows a batch job missed its schedule, and **(c)** what happens to series when a Pushgateway group is forgotten? Base your answers on metrics representing **batch outcome**, gateway `up`, and how stale series persist in the gateway.

## 9. Production Risk Controls

- **Label hygiene:** use labels with bounded value sets (such as `service`, `environment`, `method`, `status`), and avoid attaching `request_id`, `user_id`, timestamps, or URLs containing IDs. Every new label combination adds a series; high cardinality consumes RAM, CPU, and TSDB storage and can slow PromQL queries.
- **Scrape limits:** monitor sample counts, scrape duration, and failure rates; consider `sample_limit`, `label_limit`, and relabeling as needed. If a scrape still exceeds limits after metric relabeling, **the entire scrape can fail**, so test configs carefully and watch `up`.
- **Distinguish the two relabel steps:** `relabel_configs` runs at the **target level before scraping**; `metric_relabel_configs` runs at the **sample level before ingestion** and does not apply to synthetic series like `up`. Do not use metric relabeling to try to keep or drop targets.
- **Endpoint security:** expose `/metrics` only to authorized networks, protect endpoints containing sensitive details with TLS/auth/network policies, and control push/delete permissions on Pushgateway because senders can overwrite batch results.
- **Observation accuracy guarantees:** metrics are sampled data; they are great for trends, alerts, and SLOs, but unsuitable as an exact source of truth for billing or audits requiring zero event loss.
- **Proper alert definitions:** combine `up`, expected target counts, batch completion staleness, and an appropriate `for` duration to reduce false alarms. On dashboards, clearly note the meaning of pushed data that has not been updated for a long time.

## 10. Official References

- [Prometheus — Overview and architecture](https://prometheus.io/docs/introduction/overview/): pull model, components, and where metrics are stored.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `static_configs`, relabeling, `honor_labels`, scrape limits.
- [Prometheus — Frequently asked questions](https://prometheus.io/docs/introduction/faq/): rationale behind pull.
- [Prometheus — When to use the Pushgateway](https://prometheus.io/docs/practices/pushing/): valid use cases, labels, and series lifecycle pitfalls.
- [Prometheus — Pushing metrics](https://prometheus.io/docs/instrumenting/pushing/): sending batch metrics to Pushgateway.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): receiver endpoints.
- [Prometheus — Using Prometheus as your OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/): OTLP HTTP receiver and how to enable it.

**Key takeaway:** Prometheus's standard pipeline is **target discovery → HTTP scrape → labeling/TSDB storage → PromQL/rules/Grafana**. When sources are too short-lived, Pushgateway retains state so Prometheus can keep scraping; with OTLP or remote write, identify exactly who sends, who receives, and who owns the time-series lifecycle.
