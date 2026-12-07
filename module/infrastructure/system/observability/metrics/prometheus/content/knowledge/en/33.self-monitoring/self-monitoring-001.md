# Collecting Prometheus's Own Metrics and Recognizing Circular Dependencies

## 1. Opening Scenario: Why Is the Prometheus Dashboard Green, Yet No Alert Fires When Prometheus Dies?

Suppose an operations team has a Prometheus instance scraping metrics from multiple services, including Prometheus itself:

```yaml
scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

The operator uses PromQL:

```promql
up{job="prometheus-self"}
```

Normally the result is `1`. When a config change has a minor syntax error, Prometheus keeps running and an alerting rule can detect `prometheus_config_last_reload_successful == 0`. But when the **entire Prometheus process stops running**, what happens?

- There is no longer an HTTP server on `:9090` to serve `/metrics`.
- The self-scrape job **stops executing**.
- The local TSDB receives no new samples.
- The local query engine and rule evaluation loop **stop running**.
- Prometheus cannot generate **new alerts** or send alerts to Alertmanager.
- Grafana instances relying solely on this Prometheus may receive datasource errors or "No data", instead of seeing `up=0`.

This is a **circular dependency in self-observability and alerting**: the system must be running in order to prove that it is not running. *Self-scrape is valid and very useful*, but **it is not sufficient as independent liveness monitoring of itself**.

### Guiding Conclusion

**Use Prometheus self-scrape to monitor performance, cost, data, and internal errors while Prometheus is running; at the same time, use a monitoring signal in a different failure domain to detect when Prometheus stops running or becomes unable to serve.**

This lesson belongs to the **Internal Monitoring** chapter, titled **“Collecting Prometheus's Own Metrics and Recognizing Circular Dependencies”**, in the `OBSERVABILITY_METRICS_PROMETHEUS` module. The knowledge connects the scrape model, service discovery and relabeling, TSDB, PromQL, recording/alerting rules, Grafana, cardinality, and Prometheus system operations. There are no additional constraints from `SPECIAL_NOTE`.

### Learning Objectives

After this lesson, learners will be able to:

1. Configure Prometheus to minimally self-scrape `/metrics`, and read `up` and internal metrics.
2. Explain why self-scrape is not an infinite loop in the Prometheus engine, yet still creates a circular dependency for liveness alerting.
3. Distinguish between **process alive**, **HTTP ready**, **scrape successful**, **TSDB append healthy**, **rules evaluated**, **Alertmanager reached**, and **notification delivered to recipients**.
4. Identify metric families for target scrape, TSDB/cardinality, WAL, compaction, rule groups, config reload, query load, HTTP server, and remote write.
5. Write sample PromQL/alerting rules and state the limitations of each expression, especially when data disappears.
6. Understand `up == 0`, `absent`, `absent_over_time`, stale series, lookback, and "No data".
7. Design an **independent observer** such as Prometheus B, an external probe, a remote backend query ruler, or a watchdog/dead-man switch.
8. Explain why two cross-monitoring Prometheus instances still do not completely solve common-mode failures.
9. Implement a monitoring topology with at least one branch escaping the circular dependency.
10. Build a local two-Prometheus lab to demonstrate the difference between self-scrape and external scrape when one instance stops.
11. Establish checklists, runbooks, and methods for choosing thresholds suitable for actual versions and workloads.
12. Avoid exposing unauthenticated `/metrics`, `/-/reload`, admin APIs, or write receivers in production.

## 2. First, Distinguish Six Layers of "Prometheus Health"

A Prometheus instance can return HTTP `200` on one endpoint while part of its monitoring functionality is already broken.

| Layer | Question to answer | Typical signals | What it does NOT prove |
| --- | --- | --- | --- |
| Process | Is the process/container still running? | Container liveness, process uptime, TCP | Does not prove scrapes/rules succeed |
| Web server | Can the HTTP endpoint respond? | `/-/healthy`, `/-/ready`, request latency | Does not prove recent data ingestion |
| Self-scrape | Is Prometheus scraping its own `/metrics`? | `up{job="prometheus-self"}` | Cannot detect when the rule engine itself stops |
| Data ingest | Are targets scraped and samples written to TSDB? | `scrape_samples_scraped`, TSDB append rate | Does not prove every target has the right data |
| Rule/alert | Are alerting/recording rules running and sending alerts? | Rule failures/missed iterations, Alertmanager counters | Does not prove notifications reached a phone |
| End-to-end | Has the on-call engineer received the signal? | External watchdog heartbeat / synthetic notification | A single receiving path can be a common point of failure |

In real-world operations, you need to observe **all six layers**, rather than letting a single `up=1` indicator stand in for everything.

### 2.1. Availability Differs from Correctness

Prometheus can be running normally while:

- Relabeling accidentally drops 100% of monitored targets.
- A rule group is delayed or an expression errors out.
- TSDB experiences a sudden cardinality spike and is about to run out of RAM.
- WAL/compaction causes disk pressure.
- The remote write queue backlog grows for hours.
- Grafana queries return **stale** data after a remote ingest failure.
- External Alertmanager fails to receive notifications.

These are issues that self-metrics often help detect **before** the process dies completely.

### 2.2. Data Availability Requires an Independent Observer

If Prometheus A is killed, asking A itself "Is A healthy?" is a question with no one left to answer. Only a still-running **Prometheus B**, blackbox monitor, or external synthetic checker can record that **A is gone**.

## 3. How Does Self-Scrape Actually Work?

Prometheus exposes internal metrics at the HTTP endpoint `/metrics`, using the same exposition format as exporters. The scrape engine can be configured to target its own HTTP server.

```mermaid
flowchart TD
    P["Prometheus process"]
    P --> H["Internal metric registry<br/>/metrics HTTP"]
    P --> S["Scrape scheduler<br/>job=prometheus-self"]
    S -->|"HTTP GET /metrics"| H
    S -->|"Samples + labels"| T["Local TSDB"]
    T --> Q["PromQL + local rules"]
    Q --> A["Alertmanager"]
```

### 3.1. This Is Not Infinite Recursion

When Prometheus scrapes `/metrics`:

1. The scrape scheduler sends an HTTP GET.
2. The HTTP handler reads the **already-instrumented internal metric values** and returns the exposition.
3. The scrape engine parses, attaches labels, and writes samples to the TSDB.
4. The next scrape may see HTTP/scrape counters incremented since the previous run.

HTTP GET `/metrics` **does not run a PromQL query and call itself forever**. This is a **self-observation** relationship, not infinite recursion.

### 3.2. The Real Circular Dependency Lies in Alerting

```mermaid
flowchart LR
    FAIL["Prometheus process stopped"]
    FAIL --> SCRAPE["No self-scrape loop"]
    FAIL --> RULE["No local rule evaluation"]
    RULE --> ALERT["No new alert notification"]
    ALERT --> SILENCE["Operator may hear nothing"]
```

If the same server must detect that its own process has stopped, the detection/evaluation/alert-sending path all depends on the stopped process.

### 3.3. Self-Scrape Also Has Minor Side Effects

Each `/metrics` request consumes CPU/network, handler request metrics can increment, and the scrape engine has to parse/append samples. With a 15–30s interval and a normal volume of self-metrics, overhead is relatively small, however:

- Do not set a 100ms self-scrape interval and treat it as a better readiness check.
- Do not use `metric_relabel_configs` to copy dynamic labels, causing cardinality growth.
- If the query/rule engine is overloaded, self-scrape can also be delayed.
- If the same query backend holds multiple self-scrape replicas not properly distinguished by labels, aggregated numbers may be double-counted.

## 4. Configuring Prometheus to Self-Scrape /metrics

According to the official Prometheus Getting Started guide, a minimal configuration can be:

```yaml
# prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /metrics
    static_configs:
      - targets: ["127.0.0.1:9090"]
        labels:
          monitor_role: primary
```

### 4.1. Meaning of the Fields

- `scrape_interval: 15s`: internal HTTP GET schedule.
- `scrape_timeout: 10s`: timeout must be **no greater than** the interval.
- `metrics_path: /metrics`: endpoint exposing Prometheus's own metrics.
- `targets: ["127.0.0.1:9090"]`: only valid when the scraping server and HTTP endpoint share the same network namespace.
- `job: prometheus-self`: target label to query self-metrics separately.
- `monitor_role: primary`: a stable illustrative label; do not create metric labels from constantly changing request IDs or Pod UIDs.

### 4.2. Localhost Depends on Topology

| Architecture | Use `127.0.0.1:9090` for self-scrape? | Explanation |
| --- | --- | --- |
| Prometheus binary on the same host/network namespace | **Yes** if web listens on that address | Server calls its own HTTP listener |
| One Prometheus container in a Kubernetes Pod | **Yes** when web process listens on loopback/all interfaces in the same Pod | Pod shares its network namespace |
| Prometheus B wants to scrape Prometheus A | **No** | B's `127.0.0.1` is B itself |
| Grafana running in another Pod | **No** | Grafana's localhost is not Prometheus |
| Docker containers on different bridges | Usually **no** | Requires proper service DNS/network port |
| Prometheus behind a Kubernetes Service load-balancing A/B | Not suitable if each replica must scrape itself accurately | Service may route to another replica |

### 4.3. HTTP Listen Address Must Match

Lab example:

```bash
prometheus \
  --config.file=prometheus.yml \
  --storage.tsdb.path=./prom-data \
  --web.listen-address=127.0.0.1:9090
```

If the production web server only binds to another address, update the target accordingly. Do not solve this by binding `0.0.0.0` on a public network without TLS/auth/network policy.

### 4.4. Do Not Grant Admin Privileges Just to Scrape Metrics

GET `/metrics` is an HTTP read. You do not need to enable `--web.enable-admin-api` or `--web.enable-lifecycle` just for self-scrape. Those admin flags expose other endpoints and increase the attack surface.

If the Prometheus web interface uses basic auth/TLS via `--web.config.file` or a reverse proxy, self-scrape needs appropriate client-side `scheme`, `tls_config`, and `authorization`/`basic_auth`—do not disable authentication to make self-scrape work.

## 5. Verification Workflow from HTTP to PromQL

### 5.1. Is the HTTP Endpoint Working?

```bash
curl -fsS 'http://127.0.0.1:9090/-/healthy'
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9090/metrics' | head -n 20
```

In the lab, these commands assume the Prometheus HTTP listener is on loopback 9090. With production TLS/auth, use protected endpoints and authorized credentials.

### 5.2. Has Prometheus Scraped Itself?

```promql
up{job="prometheus-self"}
```

Expect `1` if the latest scrape succeeded and the series is still present at the query timestamp.

### 5.3. How Many Samples Were Collected?

```promql
scrape_samples_scraped{job="prometheus-self"}
```

This metric is **automatically generated by Prometheus per target scrape**; it is normally greater than 0. It does not mean all of those samples were kept after `metric_relabel_configs`.

```promql
scrape_samples_post_metric_relabeling{job="prometheus-self"}
```

If there is a large discrepancy, check `metric_relabel_configs`: a rule may be dropping internal metrics needed for troubleshooting.

### 5.4. Is the Scrape Close to Timing Out?

```promql
scrape_duration_seconds{job="prometheus-self"}
```

Compare against the configured 10-second `scrape_timeout`; a few hundred ms need not be treated as an error if the system is healthy. However, if duration increases alongside CPU/disk pressure, there may be contention.

### 5.5. Inspecting Targets and Runtime Config

- Prometheus UI → **Status → Targets**: self target, last scrape, last error, health.
- **Status → Service Discovery**: discovered targets and relabel results.
- **Status → Configuration**: whether the job has been loaded.
- Logs: reload errors, scrape failures, TSDB errors.
- Query API: verify exact `job`/`instance` labels.

**Note:** When Prometheus dies completely, there is no longer a web UI or query API on that server to inspect these signals.

## 6. Self-Monitoring Metric Families You Should Know

Prometheus exposes many metrics prefixed with `prometheus_`, in addition to Go runtime metrics `go_` and process metrics `process_`. There are also metrics generated by the scrape engine per target.

| Family | Example metrics | Primary meaning |
| --- | --- | --- |
| Self-target health | `up`, `scrape_duration_seconds`, `scrape_samples_scraped` | Whether Prometheus can scrape its own endpoint |
| Process | `process_cpu_seconds_total`, `process_resident_memory_bytes`, `process_start_time_seconds` | CPU, RAM, restarts |
| Go runtime | `go_goroutines`, `go_memstats_heap_alloc_bytes` | Go concurrency/heap |
| TSDB head | `prometheus_tsdb_head_series`, `prometheus_tsdb_head_samples_appended_total` | Active series in head, append throughput |
| TSDB compaction | `prometheus_tsdb_compactions_total` and version-specific failure/latency metrics | Compaction pressure/failures |
| Config reload | `prometheus_config_last_reload_successful`, `prometheus_config_last_reload_success_timestamp_seconds` | Result of most recent reload |
| Rule evaluation | `prometheus_rule_evaluation_failures_total`, `prometheus_rule_group_iterations_missed_total` | Rule failures/missed iterations |
| Rule timing | `prometheus_rule_group_last_evaluation_duration_seconds`, `prometheus_rule_group_interval_seconds` | Evaluation duration and interval |
| HTTP/query | `prometheus_http_requests_total`, `prometheus_engine_query_duration_seconds` (type structure varies by version) | Query/API load |
| Remote write | `prometheus_remote_storage_samples_pending`, `prometheus_remote_storage_samples_failed_total` (version-specific names) | Backpressure/failures |
| Scrape anomalies | `prometheus_target_scrapes_sample_out_of_order_total`, `prometheus_target_scrapes_sample_duplicate_timestamp_total` | Scraped sample timestamp conflicts |

**Do not treat the table above as an immutable fixed catalog.** Metrics can be renamed or have labels/types changed between versions; after updating a binary or using a fork, inspect actual `GET /metrics`, HELP/TYPE, and the corresponding dashboard/mixin for that version.

### 6.1. Three Metrics Not to Confuse

- `up{job="prometheus-self"}`: result of scraping HTTP `/metrics`; **not** the overall health of all jobs.
- `prometheus_tsdb_head_series`: number of series in the TSDB head; **not** the number of healthy applications/targets.
- `process_resident_memory_bytes`: resident memory of the **Prometheus process**, not representative of the entire Node/Pod and not a substitute for Kubernetes memory working set.

### 6.2. Why Are Stable Labels Necessary?

If two Prometheus instances A/B both self-scrape, they must be distinguished:

```text
up{job="prometheus-self",instance="prom-a:9090"} 1
up{job="prometheus-self",instance="prom-b:9090"} 1
```

If after relabeling both end up with the same `instance="prometheus"`, you can accidentally merge monitoring sources or create conflicting samples. If using `external_labels` such as `replica=a/b` with remote storage, understand that local and remote self-metrics have different labels; do not assume external labels automatically appear in the local TSDB.

## 7. Process Metrics: CPU, RAM, Goroutines, and Restarts

### 7.1. Process CPU Rate

```promql
rate(process_cpu_seconds_total{job="prometheus-self"}[5m])
```

The value is CPU-seconds/s, which can often be **greater than 1** if the process uses multiple CPU cores. Do not confuse `1` with 1% CPU.

For example, `0.7` is roughly 0.7 of one CPU core over the observation window, not 70% of all CPU cores on the node.

### 7.2. Resident RAM

```promql
process_resident_memory_bytes{job="prometheus-self"}
```

On dashboards, convert units to MiB/GiB. Compare with container `memory limit` when running on Kubernetes; `process_resident_memory_bytes` does not always equal container working set, and the kernel may OOMKill based on cgroup usage.

### 7.3. Go Heap/Goroutines

```promql
go_goroutines{job="prometheus-self"}
```

```promql
go_memstats_heap_alloc_bytes{job="prometheus-self"}
```

They help detect growing goroutines/heap, but do not by themselves prove a memory leak. You must compare with load/query concurrency, GC pressure, TSDB cardinality, and a sufficiently long observation window.

### 7.4. Process Restarts

```promql
changes(process_start_time_seconds{job="prometheus-self"}[1h])
```

If the process start time changes within the window, the Prometheus process restarted **assuming the series and samples were fully recorded/observed**.

If the process dies and self-scrape stops, you cannot rely on querying the dead process itself to alert. In HA/remote store setups, an external observer can query history to detect restarts.

### 7.5. Restarts Are Not Always Failures

Planned rolling upgrades/restarts during maintenance can be acceptable; alerts need appropriate annotations, `for` durations, and maintenance silences. However, if the process restarts repeatedly alongside rising TSDB head series/cardinality explosions, there may be OOM pressure.

## 8. Scrape Target Health Across All of Prometheus

Self-scrape only tells you that **Prometheus scraped itself successfully**; observe the other targets as well:

```promql
count by(job) (up)
```

```promql
sum by(job) (up == 0)
```

The query `sum by(job) (up == 0)` counts targets that have a sample `up=0`. **A target that disappears completely from discovery does not necessarily appear as `up=0`**; it may disappear from the vector. Therefore, a target inventory or `absent` with known selectors is needed.

### 8.1. Job-Specific Failures

```promql
sum by(job) (
  up == 0
)
```

This also does not detect when **no targets remain at all for a job**, because there are no input series. Depending on the use case, add a conditional alert using `absent(up{job="business-critical"})`.

### 8.2. Scrape Sample Counts

```promql
scrape_samples_scraped{job="checkout"}
```

If a target still returns HTTP 200 while its exporter fails to expose business metrics, `up=1` can still hold. Monitor expected sample counts or a canary metric family to distinguish an HTTP-healthy target from lost instrumentation.

### 8.3. Target Relabeling and Sample Limits

`relabel_configs` decides whether a target exists or is dropped **before scraping**, while `metric_relabel_configs` filters samples after scraping. If rule or relabel changes cause `up{job=...}` to vanish, inspect job config/Service Discovery rather than blaming the network for every incident.

### 8.4. Related Service Discovery

If Kubernetes API list/watch returns Forbidden or a ServiceMonitor configuration fails to select the right workloads, Prometheus may be healthy while having no monitored targets left. Thus, self-metrics on discovery refresh failures/targets and external inventory checks are both valuable.

## 9. TSDB: Series, Samples, and Cardinality

### 9.1. Active Head Series Count

```promql
prometheus_tsdb_head_series{job="prometheus-self"}
```

The result is the number of series currently in the Prometheus process's TSDB head. This is a **stock**, not requests/s.

If this number jumps from 1 million to 3 million right after a rollout and process memory rises, suspect label cardinality, target discovery, or new metrics.

### 9.2. Append Rate

```promql
rate(
  prometheus_tsdb_head_samples_appended_total{job="prometheus-self"}[5m]
)
```

The result is samples/s appended to the TSDB. It includes all data sources ingested into the local TSDB, not just samples from the self-scrape target.

### 9.3. Relationship to Series × Scrape Cadence

A simple estimate with 100,000 series scraped every 15s:

\[
100\,000 / 15 \approx 6\,667\ \text{samples/s}.
\]

Actual numbers may differ due to counter/histogram types, dropped metrics, target churn, missing samples, rule outputs, native histograms, and remote receivers.

### 9.4. Why Not Look Only at Disk Usage?

Growing cardinality can cause RAM/CPU pressure in the TSDB head **before** the filesystem fills up. Self-monitoring needs to observe head series, append rate, process RSS, and query latency together.

### 9.5. Do Not Equate One Metric with One Series

A classic histogram has multiple bucket time series; a single request duration instrument can create dozens of series across `le` × route × method × status. Merely enabling an additional label like `user_id` or `request_id` can multiply cardinality far more than a few rounds of Prometheus self-scraping.

## 10. WAL, Compaction, Retention, and Disk Pressure

Prometheus TSDB writes new samples into the head, writes the WAL, creates blocks, and performs compaction. These stages can partially fail while the HTTP server still returns `/-/healthy`.

### 10.1. Signs to Correlate

- Filesystem space or inodes nearly exhausted.
- Rising WAL/compaction latency, with errors appearing in logs.
- Local TSDB append errors, abnormal increases in head series/heap.
- Long startup recovery time after restarts, especially with many WAL segments.
- Retention deleting old blocks without relieving the actual bottleneck.

### 10.2. TSDB Metric Group

- `prometheus_tsdb_head_series` and `prometheus_tsdb_head_samples_appended_total`.
- `prometheus_tsdb_compactions_total` and version-specific duration/failure counters.
- Metrics for WAL fsync, checkpoints, head chunks, storage blocks, and mmap failures when present on the binary.
- `process_resident_memory_bytes` and disk/volume metrics from node exporter, kubelet, or external systems.

**TSDB metric names can vary between versions**; never guess a `prometheus_tsdb_*` name that does not exist. Always check `GET /metrics` of the actual binary before deploying rules.

### 10.3. Why Measure Disk Externally?

If a full disk prevents Prometheus from writing new samples, the self-metrics about disk status themselves may **fail to be saved in time**. Only an independent node exporter scraped by another Prometheus or cloud/PVC monitoring allows continued recording of the outage after the local TSDB has stopped.

### 10.4. Retention Does Not Guarantee Data Across Outages

A Prometheus instance with 15-day retention does not guarantee complete metrics across all 15 days. When the process dies, periods without scrapes/ingestion have **gaps**. If a prolonged outage must be investigated, an external observer or remote backend must have prior data and remain independently queryable.

## 11. Recording/Alerting Rules: Errors, Slowdowns, and Missed Evaluations

The Prometheus rule engine evaluates recording rules and alerting rules according to `evaluation_interval` or group interval. Query errors, memory pressure, or overly CPU-expensive rules can cause evaluations to fail or miss their schedule.

### 11.1. Rule Evaluation Failures

```promql
increase(
  prometheus_rule_evaluation_failures_total{job="prometheus-self"}[10m]
)
```

If greater than 0, inspect the rule group/file labels and logs to find the exact broken expression. Do not treat every rule failure as a process outage.

### 11.2. Missed Iterations

```promql
increase(
  prometheus_rule_group_iterations_missed_total{job="prometheus-self"}[10m]
)
```

Sustained missed iterations can prevent `for: 5m` in alerts from meeting expected timing. Investigate query duration, concurrent load, and group interval.

### 11.3. Measuring Rule Duration/Interval

```promql
(
  prometheus_rule_group_last_evaluation_duration_seconds{job="prometheus-self"}
/
  prometheus_rule_group_interval_seconds{job="prometheus-self"}
)
```

If the ratio approaches `1`, the rule group is close to exhausting its interval. This expression assumes both series have compatible labels; verify actual version output/labels and adjust vector matching if needed.

### 11.4. The Circular Dependency Trap

If Prometheus A itself evaluates the alert "A's rules are failing", when A's rule engine **stops completely**, the alert is no longer evaluated. This rule is useful for detecting errors **while the engine is alive**, not as a replacement for external availability checks.

## 12. Config Reload: Process Alive but New Configuration Not Applied

An invalid configuration can cause Prometheus to reject a reload and continue running with the old configuration.

### 12.1. Reload Metrics

```promql
prometheus_config_last_reload_successful{job="prometheus-self"}
```

A value of `1` means the last reload succeeded, `0` means it failed. The metric `prometheus_config_last_reload_success_timestamp_seconds` can be used to track the timestamp of the last successful reload.

### 12.2. Simple Alert

```promql
prometheus_config_last_reload_successful{
  job="prometheus-self"
} == 0
```

Combine with `for: 5m` when you want operators to have time to roll back or adjust.

### 12.3. Pre- and Post-Deploy Verification

```bash
promtool check config prometheus.yml
promtool check rules rules/self-monitor.yml
```

These are **syntax/schema** checks; they do not prove the running process has reloaded the corresponding files. Check Status → Configuration, logs, and the reload metric when applying changes.

### 12.4. Do Not Open Lifecycle/Admin APIs Casually

`GET /metrics` does not require `--web.enable-lifecycle` or `--web.enable-admin-api`. Reload endpoints and admin operations have privileges to modify runtime/TSDB state and must be strictly secured when genuinely needed.

### 12.5. When the Self-Scrape Job Is Removed

If a new configuration removes the `prometheus-self` job while the server stays alive, the `up{job="prometheus-self"}` series can become stale/disappear. A local rule using `absent` can detect this while the engine is running, but an external observer is still required to detect when the entire config/rule engine stops functioning.

## 13. HTTP, Query Engine, and "Server Alive but Grafana Queries Time Out"

### 13.1. HTTP Server Metrics

Prometheus provides HTTP metrics for request counts, latency, and status codes. For example, in some versions:

```promql
sum by(code) (
  rate(prometheus_http_requests_total{job="prometheus-self"}[5m])
)
```

In practice, handler metrics and `code`/`handler` label keys vary by version; inspect `/metrics` to confirm the right metric family exists before saving alerts.

### 13.2. Query Duration Metrics

Prometheus versions expose query engine metrics, such as the `prometheus_engine_query_duration_seconds` family. Do not write `histogram_quantile(..._bucket)` if that family's type is **Summary** rather than a classic histogram.

Check `# TYPE` in the exposition. If you need p95 across multiple replicas, use a true histogram with compatible buckets or dashboard per-instance summary quantiles while understanding aggregation limits.

### 13.3. When to Suspect Query Overload?

- Grafana panels time out, yet `/-/healthy` still returns 200.
- Rule group evaluation duration approaches the interval.
- CPU/Go heap/memory rises during hours when dashboards execute many queries.
- Queries use regexes or joins over high-cardinality labels.
- The query frontend experiences high concurrency or the API returns HTTP 422/503/504 depending on the situation.

### 13.4. `vector(1)` Does Not Prove Ingest Is Healthy

```promql
vector(1)
```

A constant query can return 1 even when Prometheus is no longer scraping any targets. It only partially proves the **query engine** works, without verifying recently ingested data.

A synthetic end-to-end check should **scrape/push a real canary metric**, then query its fresh value and timestamp through the exact query path users rely on.

## 14. Remote Write: Local Has Data but Remote Backend Lags

```mermaid
flowchart LR
    E["Exporters"] --> S["Prometheus scrape"]
    S --> WAL["Local TSDB/WAL"]
    WAL --> RW["Remote write queue"]
    RW -->|"HTTP remote write"| R["Backend Mimir / Cortex / Receive"]
    R --> G["Grafana / remote Ruler"]
```

### 14.1. Important Metrics

- `prometheus_remote_storage_samples_pending`: pending samples per receiver/queue.
- `prometheus_remote_storage_samples_failed_total` or an equivalently named family depending on version.
- `prometheus_remote_storage_samples_retried_total`: number of retries.
- `prometheus_remote_storage_queue_highest_sent_timestamp_seconds`: most recent timestamp reported sent by the remote queue.
- Shards/queue capacity, send rate, receiver errors.

Prometheus and its mixin have gone through periods of **renaming remote-write counters**, so verify actual metric names on the running binary.

### 14.2. Send Lag

```promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds{
  job="prometheus-self"
}
```

When data exists and this metric is present, the difference helps identify write lag. **The sent timestamp does not guarantee the remote backend has persisted and made it queryable**; end-to-end freshness requires querying the remote backend.

### 14.3. Pending Queue

```promql
prometheus_remote_storage_samples_pending{job="prometheus-self"}
```

Sustained high pending counts combined with send failures can indicate a network outage, backend quota, remote receiver failure, or insufficient queue capacity. A brief spike due to a restart is not necessarily a paging incident.

### 14.4. Circular Dependency of Remote Monitoring

If A remote-writes self-metrics to backend R and R has an **independent ruler** alerting on A's missing data, R can detect A not sending while R remains operational. However, the remote backend/Ruler is itself a dependency that must be monitored outside its own failure domain.

## 15. `up == 0`, `absent`, Staleness, and "No Data"

### 15.1. When Prometheus Is Running but Cannot Scrape the Self Target

If the scheduler is still running and the target remains configured, a failed scrape usually produces:

```text
up{job="prometheus-self",instance="127.0.0.1:9090"} 0
```

When the Prometheus process **is dead**, the scheduler does not run to write `up=0` for itself.

### 15.2. When the Job Disappears

If the self-scrape job is removed from config, the target no longer exists. After staleness/lookback, an instant query:

```promql
up{job="prometheus-self"} == 0
```

may return an **empty vector** rather than 0. An empty vector will not fire an alert just from a `== 0` comparison.

### 15.3. Using `absent` to Detect Missing Instant Series

```promql
absent(
  up{job="prometheus-self",instance="127.0.0.1:9090"}
)
```

When no matching series exists at query time, `absent` returns a vector of `1`. If the evaluator is still alive, a local rule can alert on the missing job. However, when the evaluator itself dies, the `absent` rule does not run either.

### 15.4. Using `absent_over_time` from Another Observer

```promql
absent_over_time(
  up{job="prometheus-observed",instance="prom-a:9090"}[5m]
)
```

Running on **Prometheus B** or a remote ruler holding A's data, this detects no matching samples for 5 full minutes. Choose the exact labels of the **series observing A in backend B**, rather than confusing them with A's local `job="prometheus-self"`.

### 15.5. Freshness Check

```promql
time() - timestamp(
  up{job="prometheus-observed",instance="prom-a:9090"}
)
```

Shows the age of the sample picked by the query engine while the series is still present within lookback. If the series disappears completely, the expression may be empty; pair it with `absent_over_time`.

### 15.6. No Data Does Not Automatically Equal 0

In Grafana, "No data" and "Error" have separate handling policies depending on alerting type. Do not default to silencing when a source returns no series; verify whether the Grafana-managed alert evaluation engine is independent, along with datasource URL, credentials, and No Data/Error configuration.

## 16. Six Circular Dependency Patterns and Risks

### 16.1. Self-Scrape Only

```text
Prometheus A --> A:/metrics --> A TSDB --> A alert rules
```

Sufficient for self-health while A is alive; fails to alert when A dies.

### 16.2. Only Grafana Reading A

```text
Grafana --> Prometheus A query API
```

When A dies, panels show no data/error. If Grafana has an independent alerting system and actively pings the endpoint, it may detect it; a dashboard alone does not send notifications.

### 16.3. Two Replicas A/B Watching Each Other

```text
A --> metrics of B
B --> metrics of A
```

If one replica dies, the other can alert. **If both die at the same time**, no one is left to alert.

### 16.4. Two Replicas Sharing Node/Region/PVC/Network

Even as two separate processes, they can still fail together due to a common node, cluster control plane, shared storage, DNS, credentials, or network.

### 16.5. Only a Remote Backend Operated by the Same Team

A remote-writes to R; R evaluates alerts about A. If A and R share a failure domain, the circular dependency has been relocated rather than fully broken.

### 16.6. Watchdog Sent Through a Single Channel

A rule → Alertmanager → internal webhook inside the same cluster. If the entire cluster/network fails, no notification reaches on-call. You need an **external receiver** that detects when **heartbeats stop arriving**, not only when an alert arrives in a firing state.

## 17. Self-Alert Rules: Detecting Errors While the Rule Engine Is Alive

An illustrative rules file for lab use (expressions assume the metric names exist on your binary):

```yaml
groups:
  - name: prometheus-self
    interval: 30s
    rules:
      - alert: PrometheusSelfScrapeFailed
        expr: up{job="prometheus-self"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus cannot scrape its own /metrics endpoint"

      - alert: PrometheusSelfScrapeMissing
        expr: absent(up{job="prometheus-self"})
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Self-scrape target is no longer present in Prometheus data"

      - alert: PrometheusConfigReloadFailed
        expr: |
          prometheus_config_last_reload_successful{
            job="prometheus-self"
          } == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Most recent Prometheus configuration reload failed"

      - alert: PrometheusRuleEvaluationFailures
        expr: |
          increase(
            prometheus_rule_evaluation_failures_total{
              job="prometheus-self"
            }[10m]
          ) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus has rule evaluation failures"
```

### 17.1. Limitations That Must Be Stated Explicitly

- If A dies, **no rules on A are evaluated anymore**.
- `up == 0` does not detect that process A itself has stopped.
- `absent(...)` only detects a missing target if the rule engine is still running.
- If the `job` label itself changes, rules using the old selector must also be reviewed.
- Rules only send alerts when Prometheus has a properly configured Alertmanager/notification path.
- Alertmanager itself may be down; an alert firing in Prometheus does not prove on-call engineers received the notification.

### 17.2. Check Rules Before Reloading

```bash
promtool check rules rules/self-monitor.yml
promtool check config prometheus.yml
```

Do not treat a syntax check as equivalent to an end-to-end alert delivery test.

## 18. Breaking the Circular Dependency with a Truly Independent Observer

Separate **the monitored subject** from **its health evaluator**.

```mermaid
flowchart TD
    PA["Prometheus A<br/>app monitoring"]
    PB["Prometheus B<br/>meta monitoring / peer"]
    EXT["External heartbeat/probe<br/>other failure domain"]
    AM["Alertmanager"]
    ON["On-call"]

    PA -->|"self /metrics"| PA
    PB -->|"GET A:/metrics + readiness"| PA
    PB -->|"alerts about A"| AM
    PA -->|"Watchdog firing"| AM
    AM -->|"periodic heartbeat"| EXT
    EXT -->|"No heartbeat within deadline"| ON
    AM -->|"normal alerts"| ON
```

The components in the diagram must be deployed with specifically evaluated network paths, permissions, and failure domains.

### 18.1. What Characteristics Does an Independent Observer Have?

An observer useful enough to detect A's outage needs:

- Its **own process/runtime** independent of A.
- Its own place to **store and/or evaluate** data; never query A while A is dead to decide whether A is dead.
- A **notification** path that survives even when A is down.
- An inventory identifying each expected Prometheus instance/cluster.
- Explicit heartbeat/probe timeouts, rather than just looking at a sample from a day ago.

### 18.2. How Much Independence Is Enough?

- B on the same Node as A: catches a single process A dying, **does not** catch a node failure taking out both A and B.
- B on another node, same Kubernetes cluster: catches node outages, **not guaranteed** to catch control-plane or regional network outages.
- B in another cluster/region: reduces regional common-mode failures, may still share DNS/provider/IAM.
- External watchdog service: helps detect when the alerting pipeline/cluster stops sending heartbeats, though the external service and paging channel still have their own dependencies.

There is no "zero dependency". Design around critical failure domains and acceptable risk levels.

### 18.3. Do Not Monitor Singularly via a Load-Balanced Service

If a Service load-balances across two Prometheus replicas A and B, an observer probing the Service gets `200` from B while A is dead; you lose visibility into **each individual instance**.

You should have:

- Direct endpoints for A and B for per-instance health.
- A service-level probe for availability of **the service as a whole**.
- Separate source labels for per-instance alerts and cluster-level alerts.

## 19. Prometheus B Scrapes Prometheus A for External Observation

A simple B configuration:

```yaml
# prometheus-b.yml — two-job example
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus-b-self
    static_configs:
      - targets: ["127.0.0.1:19091"]

  - job_name: prometheus-a-observed
    static_configs:
      - targets: ["prom-a.internal:9090"]
        labels:
          observed_role: primary
```

**Condition:** `prom-a.internal:9090` is A's address reachable by **B**, not B itself. Example `prom-a.internal` must be replaced with a deployed and secured DNS name. In the same-host lab later, B can call `127.0.0.1:19090` because A/B share the same host/network namespace.

### 19.1. B Can Tell When A Is Down

When A stops, B still has its scrape scheduler; B records:

```text
up{job="prometheus-a-observed",instance="prom-a.internal:9090"} 0
```

and B's rule engine can generate an alert.

### 19.2. Alert on B Monitoring A

```yaml
groups:
  - name: meta-monitoring
    rules:
      - alert: PrometheusAUnavailable
        expr: |
          up{job="prometheus-a-observed"} == 0
          or
          absent(up{job="prometheus-a-observed"})
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Prometheus A is no longer scraped by observer B"
          description: "Investigate A process, endpoint, network, and label/discovery."
```

`or absent(...)` covers the case where the job disappears completely while B is still able to evaluate rules. However, do not use too broad a matcher when a job has multiple targets: if one of two targets disappears while the other still has `up`, `absent(up{job=...})` will not detect the individually missing target; use an inventory/fixed `instance` or per-expected-source rules.

### 19.3. What If B Dies?

B's rules stop running. You need A monitoring B, plus a third independent observer/watcher to catch loss of both or loss of the alert pipeline.

### 19.4. B Cannot Distinguish "Process A Died" from "Network to A Failed" from `up` Alone

`up=0` on B says that **B cannot scrape A**, not necessarily that process A died. Correlate with:

- Probes from multiple network vantage points.
- Process/systemd/Kubernetes Pod status.
- Logs, TLS/auth/NetworkPolicy.
- Blackbox DNS/TCP/HTTP probing.

Phrasing the summary as "A cannot be scraped by observer" is more accurate than asserting "A has died".

## 20. Blackbox Probe: Checking HTTP Health from Elsewhere

Prometheus provides two common health endpoints:

```text
GET /-/healthy
GET /-/ready
```

- `/-/healthy` generally returns healthy when the web process is ready to handle health requests.
- `/-/ready` is used for readiness; it may reflect startup/TSDB preparation phases.
- Neither endpoint **proves** that targets are scraping successfully, rules/notifications work, or remote write is not lagging.

### 20.1. Blackbox Exporter with HTTP Module

A probe exporter with an `http_2xx` module and query:

```text
http://blackbox-exporter:9115/probe?module=http_2xx&target=https://prom-a.example.net/-/ready
```

It exposes `probe_success` along with HTTP/DNS/TLS/timing metrics. This is a topology example, not a real production URL.

### 20.2. Observer Scrape Config

```yaml
scrape_configs:
  - job_name: prometheus-readiness-probe
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://prom-a.example.net/-/ready
          - https://prom-b.example.net/-/ready
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter.monitoring.svc:9115
```

You need to deploy Blackbox Exporter with the `http_2xx` module, DNS, TLS/credentials, and appropriate network policies. This config is **only valid** if the observer Prometheus can scrape Blackbox Exporter and the exporter can reach the probed URLs.

### 20.3. Alert Expression

```promql
probe_success{job="prometheus-readiness-probe"} == 0
```

`probe_success=0` can mean wrong HTTP status, DNS, timeout, TLS, auth, or network failure. Do not immediately assume the Prometheus process is dead.

`absent_over_time(probe_success{instance="..."}[5m])` helps distinguish a vanished probe target, but the rule evaluator must still be running and source identity must be accurate.

### 20.4. Why Readiness Checks Differ from a Query Canary?

`/-/ready` returning 200 only proves readiness per the implementation; it **does not** run a query checking for fresh ingested data. For an end-to-end SLO:

1. Probe web readiness.
2. Query `/api/v1/query` on A or the remote frontend.
3. Read a canary metric with a recent timestamp.
4. Verify the alert notification pipeline.

A system can pass step 1 while failing step 3 or 4.

## 21. Watchdog / Dead-Man Switch: Detecting Alerting Pipeline Silence

One of the key patterns for breaking the circular dependency is **Watchdog**: a rule that is **always firing** while the Prometheus rule engine keeps evaluating. Alertmanager periodically forwards notifications to an **external heartbeat receiver**. That receiver tracks the **last heartbeat received time** and alerts when overdue.

```mermaid
flowchart LR
    P["Prometheus rule engine"] -->|"Watchdog vector(1)"| AM["Alertmanager"]
    AM -->|"repeat notifications"| D["External dead-man checker"]
    D -->|"Heartbeat missing"| N["Independent notification / on-call"]
```

### 21.1. Watchdog Rule

```yaml
groups:
  - name: watchdog
    interval: 30s
    rules:
      - alert: Watchdog
        expr: vector(1)
        labels:
          severity: none
        annotations:
          summary: "Prometheus alerting pipeline heartbeat"
```

`vector(1)` returns an instant vector independent of any source metrics, so while the rule engine is running, the alert is always firing.

### 21.2. Why Is This an End-to-End Check?

An always-firing alert is only meaningful if the **final receiver** expects repeated notifications.

- Prometheus stops → stops evaluating/sending Watchdog.
- Prometheus sends but Alertmanager stops → heartbeat does not arrive.
- Alertmanager runs but webhook credentials/network fail → heartbeat does not arrive.
- External checker sees **notifications no longer arriving on time** → raises an alarm via a separate alerting path.

### 21.3. Alertmanager Must Route Separately

Illustrative **route snippet** (not a complete Alertmanager config):

```yaml
route:
  receiver: primary-notifications
  routes:
    - receiver: external-deadman
      matchers:
        - alertname="Watchdog"
      group_wait: 0s
      group_interval: 1m
      repeat_interval: 5m
```

A complete configuration must declare `receivers`, credentials, timeouts, and specific delivery paths; do not copy this snippet as a deployable config without receivers.

### 21.4. Choosing the External Checker Timeout

If heartbeats are expected every 5 minutes, the external checker might alert after ~10–15 minutes without a heartbeat, **depending on actual SLA and jitter**. Measure repeat behavior, backoff, Alertmanager `group_interval`, network variance, and maintenance silences before finalizing.

Too short a timeout causes false pages; too long delays detection. This is an SLO for **silent monitoring failure**, not automatically identical to the checkout service SLO.

### 21.5. Watchdog Does Not Replace All Alert Types

Watchdog proves that a rule→Alertmanager→receiver path still has a heartbeat. It **does not** prove:

- Every metric source is being scraped.
- A business-critical alert has the right expression.
- Every notification route/channel is working.
- Remote write has no backlog.
- All Prometheus replicas are healthy if Watchdogs from two replicas are deduplicated into one by Alertmanager.

### 21.6. HA Watchdog Identities

If A and B send Watchdog with the same labels, Alertmanager can group/dedup them into a single logical alert. When one replica stops while the other remains up, the external heartbeat may **not disappear**.

To monitor **each replica**, use distinct stable identities and separate routing/expectations while avoiding duplicate paging. To monitor **cluster-level alert availability**, a shared Watchdog can make sense, supplemented by per-replica external scrapes.

### 21.7. Do Not Use Alertmanager Itself as the Sole Checker

Alertmanager showing Watchdog firing is useful while it is running. If Alertmanager itself is down, you cannot ask it whether the alert is still firing. Only a heartbeat receiver **outside Alertmanager** recognizes the absence of notifications.

## 22. Combining Three Observation Layers

| Layer | Observer | Detects | Does not fully detect |
| --- | --- | --- | --- |
| Internal (self) | Prometheus A self-scrapes | TSDB cardinality, rule failures, memory, reload, remote backlog while A is alive | A dying completely |
| Peer/external scrape | Prometheus B or external blackbox | A unreachable, HTTP not ready, A self-metrics missing | Both B and A lost if they share a failure domain |
| End-to-end external heartbeat | Independent dead-man receiver | Alerting pipeline stopped sending Watchdog | A business metric being wrong while the pipeline still sends heartbeats |

A critical deployment should have **at least two layers in two failure domains**, and if paging is critical, add an end-to-end heartbeat.

### 22.1. Multi-Cluster Design

```mermaid
flowchart TD
    subgraph prod["Production cluster"]
      PA["Prometheus A"]
      PB["Prometheus B"]
      AM["Alertmanager"]
      PA --> AM
      PB --> AM
    end
    subgraph observer["Observer cluster / service"]
      PX["Meta Prometheus / external probe"]
      DM["External Watchdog receiver"]
    end
    PX -->|"Scrape/query A and B"| PA
    PX -->|"Scrape/query A and B"| PB
    AM -->|"Watchdog"| DM
    PX -->|"Alerts via independent path"| DM
```

Actual deployments may use a managed synthetic monitor instead of a meta Prometheus. What matters is that **the service monitoring A does not wholly depend on A**.

## 23. Kubernetes and Prometheus Operator: Where Are Self-Metrics?

In Kubernetes, Prometheus typically runs as a StatefulSet/Pods, often managed by Prometheus Operator and kube-prometheus-stack.

### 23.1. Self-Scrape from Within the Pod

Each Prometheus Pod can expose `/metrics` on its web port (usually 9090). If scraping itself via `127.0.0.1:9090`, that is **that Pod replica itself**.

In an HA StatefulSet with 2 replicas, each replica collects local self-metrics; external/replica labels must be set accurately when shipping data to a cross-cluster query system.

### 23.2. Scraping from an Observer via Service

If an observer uses a Service load-balancing across two Prometheus Pods, it may only see one replica per scrape. Use PodMonitor/EndpointSlice discovery or a per-Pod headless Service/stable address when you need to **monitor each instance**.

### 23.3. Operator Self-Metrics Are a Different Layer

The Prometheus Operator controller, kube-state-metrics, Alertmanager, and Prometheus server are **separate processes**. Scraping Operator metrics does not replace scraping the Prometheus server; monitoring Alertmanager readiness does not by itself prove the Prometheus rule engine is running.

### 23.4. Pod Health vs TSDB Readiness

- Kubernetes liveness probes determine whether to restart a Pod.
- Readiness probes decide whether a Pod is ready to receive requests.
- Metrics probes/scrapes provide detailed internal visibility.
- An external observer needs a way to notice **a Pod vanishing completely** when the cluster/metrics server can no longer supply fresh samples.

### 23.5. RBAC Needs No Extra Permissions for Loopback Self-Scrape

Loopback self-scrape `127.0.0.1:9090/metrics` is Pod-internal HTTP and **does not** require Kubernetes API `get/list/watch pods`. However, if an observer uses Kubernetes Service Discovery to find Prometheus Pods, the observer's ServiceAccount needs appropriately scoped read RBAC for Pods/Services/EndpointSlices. Those are two different permissions.

### 23.6. Do Not Use Pod UID as the Sole Identifier

Pod UIDs change after restarts, easily causing series churn and complicating detection. For HA StatefulSets, use stable Pod names/Prometheus replica identities and stable cluster/namespace labels, while keeping `process_start_time_seconds` to detect restarts.

## 24. Grafana and "No Data" Alerts for a Prometheus Datasource

A Grafana dashboard showing Prometheus self-metrics from the Prometheus A datasource will lose data when A cannot be queried.

### 24.1. A Dashboard Is Not an Alert

A red panel, spinner, or "No data" message does not send notifications on its own. If you need alerts on datasource failures, use Grafana-managed alerting with its **own rule evaluator**, notification contact points, and explicit policies for "Error"/"No Data".

### 24.2. Grafana Has Failure Domains Too

If Grafana runs in the same cluster/node/network as A, a shared outage can also stop Grafana from evaluating/sending alerts. Do not treat Grafana as an independent external monitor if significant shared dependencies remain.

### 24.3. End-to-End Check via Grafana

- Which datasource/backend does the dashboard actually use?
- Is the query endpoint still available after process A stops?
- Does the Grafana rule evaluator continue running?
- How does the rule evaluate "Error/No Data"?
- Does the contact point still have network connectivity during a cluster outage?
- Is there a synthetic test verifying notifications reach the on-call system?

### 24.4. Avoid Dashboards Being Masked by Historical Data

A `last 24h` panel can still display historical lines when A has been gone for several minutes. Add a freshness panel, a recent-window query, and a "last sample age" indicator backed by an **observer backend**, rather than plotting only long-term trends.

## 25. Lab: Two Independent Prometheus Instances on One Host to Prove Self-Scrape Limitations

**Goal:** Run Prometheus A and B as two separate processes. A self-scrapes itself; B self-scrapes itself **and** scrapes A. When stopping A:

- A cannot be queried because A's HTTP server has stopped.
- B keeps running and records `up{job="observe-prom-a"}=0`.
- B's `PrometheusALost` rule can transition to firing.
- B's self-scrape does not replace Watchdog/Alertmanager if **notifications must be delivered**.

This is a lab on **a single host**, illustrating **process-level** independence, and does not prove HA if the entire host/network/storage fails. The worker **does not run the lab**; the code is for learners to execute in an authorized test environment.

### 25.1. Preparation and Limits

Required:

- Compatible versions of `prometheus` and `promtool` binaries.
- A Linux/WSL/macOS terminal with `curl` and permission to run two processes.
- Free ports `19090` and `19091`.
- Sufficient temporary disk space for two TSDBs.
- No production credentials or public endpoints.

Verify the lab directory does not exist before using it:

```bash
LAB="/tmp/prom-self-monitor-lesson"

test ! -e "$LAB" || {
  echo "Directory already exists; choose a new lab path" >&2
  exit 1
}

mkdir -p "$LAB/a-data" "$LAB/b-data"
```

Do not run `rm -rf` on an existing TSDB path or one still being written by another process.

### 25.2. Prometheus A Config

Save `/tmp/prom-self-monitor-lesson/a.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: prom-a-self
    static_configs:
      - targets: ["127.0.0.1:19090"]
        labels:
          observer_role: self
```

A only has a self-scrape job.

### 25.3. Prometheus B Config

Save `/tmp/prom-self-monitor-lesson/b.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

rule_files:
  - /tmp/prom-self-monitor-lesson/b-rules.yml

scrape_configs:
  - job_name: prom-b-self
    static_configs:
      - targets: ["127.0.0.1:19091"]

  - job_name: observe-prom-a
    static_configs:
      - targets: ["127.0.0.1:19090"]
        labels:
          observed_role: primary
```

Because both processes run on the **same host/network namespace**, B can use `127.0.0.1:19090` to reach A. Across two separate Kubernetes Pods, **do not copy this localhost address**; use the proper DNS/Pod address.

### 25.4. Rule on B to Detect A Missing

Save `/tmp/prom-self-monitor-lesson/b-rules.yml`:

```yaml
groups:
  - name: meta-monitoring
    interval: 5s
    rules:
      - alert: PrometheusALost
        expr: |
          up{
            job="observe-prom-a",
            instance="127.0.0.1:19090"
          } == 0
          or
          absent(
            up{
              job="observe-prom-a",
              instance="127.0.0.1:19090"
            }
          )
        for: 20s
        labels:
          severity: warning
        annotations:
          summary: "B cannot scrape Prometheus A"
          description: "Check A process, network, and target config."
```

Because the rule uses exact `job`/`instance`, if this job disappears completely from B while B still has a running rule engine, `absent` still produces a result. Do not use `absent(up{job=...})` for a multi-instance target set if you want to detect loss of a single instance.

### 25.5. Validate Config/Rules

```bash
promtool check config "$LAB/a.yml"
promtool check config "$LAB/b.yml"
promtool check rules "$LAB/b-rules.yml"
```

Note that `b.yml` references the rule file by absolute path. If you change the `LAB` path, **you must update the `rule_files` path inside `b.yml`**, as Prometheus does not expand shell environment variables in YAML paths.

### 25.6. Start Prometheus A

Terminal A:

```bash
prometheus \
  --config.file="$LAB/a.yml" \
  --storage.tsdb.path="$LAB/a-data" \
  --web.listen-address=127.0.0.1:19090
```

### 25.7. Start Prometheus B

Terminal B:

```bash
prometheus \
  --config.file="$LAB/b.yml" \
  --storage.tsdb.path="$LAB/b-data" \
  --web.listen-address=127.0.0.1:19091
```

Never let two processes write to the **same** TSDB directory; Prometheus does not support two independent writers on a single local TSDB path.

### 25.8. Verify While Both Are Healthy

Third terminal:

```bash
curl -fsS 'http://127.0.0.1:19090/-/ready'
curl -fsS 'http://127.0.0.1:19091/-/ready'

curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="prom-a-self"}'

curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="observe-prom-a"}'
```

After a few scrapes, expect A to see `up=1` for itself and B observing A to also see `up=1`.

### 25.9. Stop Only A

In Terminal A, gracefully stop Prometheus A with Ctrl+C. **Keep B running**.

Query A:

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="prom-a-self"}'
```

Connection will fail (if A has actually stopped). Crucially: you **do not see local `up=0` on A**, because A is no longer there to query.

### 25.10. Query B After Stopping A

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="observe-prom-a"}'
```

Expect `0` if B still has the job and scrapes are failing.

Once the rule on B has evaluated past `for: 20s`:

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=ALERTS{alertname="PrometheusALost",alertstate="firing"}'
```

Expect one firing alert series. If not present, check:

- B is running and the job target is correct.
- Enough time has passed beyond `for` and an evaluation cycle.
- The rule file is actually loaded.
- Whether `promtool check rules` had errors.
- Whether `up` is 0 or the job name differs.

### 25.11. Distinguish Firing from Sent Notification

The lab above **has no Alertmanager configured**, so it only proves B can **evaluate** the alert. Never claim "notification received" without configuring B→Alertmanager→receiver and verifying actual receipt.

To test delivery, deploy Alertmanager and a safe test channel, and verify the receiver gets the exact alert. That is a separate step and not strictly required to understand the self-scrape circular dependency.

### 25.12. Restart A

Restart process A using the command in section 25.6. B will return to seeing `up=1`; alert `PrometheusALost` can resolve according to rule evaluation and Alertmanager configuration.

Observe A's `process_start_time_seconds` to see that the restart timestamp changed.

### 25.13. Try Stopping B (Lab Only)

If A is running and B stops, **rules on B stop running**. Since A in this lab does not observe B, nothing detects B going down. This illustrates that cross-monitoring must be intentionally designed, and **even A+B cross-watching is not enough for common-mode outages**.

### 25.14. Explicit Limitations

The lab does not test:

- Two nodes, multi-zone/region setups, and HA storage.
- Kubernetes Operator reconciliation.
- Alertmanager delivery and external Watchdog.
- External checker latency SLOs.
- Remote write failover or HA dedup.
- Storage retention/TSDB corruption recovery.

Do not use a two-process single-host lab to claim an architecture achieves production HA.

### 25.15. Safe Cleanup

Stop A/B processes from their respective terminals. Only clean up lab-created folders after confirming no processes are using those TSDB paths; never accidentally delete real deployment data.

## 26. Extended Lab: Watchdog Losing Its Beat When the Pipeline Stops

This section is a **design exercise** requiring an authorized Alertmanager and external heartbeat receiver (staging) to run for real.

### 26.1. Add the Watchdog Rule

```yaml
groups:
  - name: watchdog
    interval: 30s
    rules:
      - alert: Watchdog
        expr: vector(1)
        labels:
          severity: none
        annotations:
          summary: "Alerting system heartbeat"
```

### 26.2. Route to the External Checker

Alertmanager needs a dedicated `route` matching `alertname="Watchdog"` and a webhook/paging integration receiver managed by the external checker. Configure a dedicated endpoint via secret/TLS; do not use an unauthenticated public webhook.

### 26.3. Establish Expected Timing

Assuming `repeat_interval=5m`, record:

- When the receiver first begins receiving Watchdog.
- Actual interval between heartbeat notifications.
- Alertmanager restart/silence durations.
- False positives during network jitter.
- Checker timeout used to page if nothing arrives within 10–15m or the SLO-chosen threshold.

### 26.4. Controlled Experiment

In staging only:

1. Verify the external checker receives at least a few heartbeats.
2. Temporarily block/stop exactly one staging alert pipeline component.
3. Observe the checker reporting missing heartbeat after the deadline.
4. Restore the pipeline.
5. Verify the checker marks recovery once heartbeats resume.

**Do not shut down the production alerting system to test watchdog**, unless there is an approved change window, owner/on-call sign-off, and a rollback plan.

### 26.5. Acceptance Outcomes

- The independent receiver does not need to query Prometheus A to know the heartbeat is lost.
- Pipeline failure in either Prometheus or Alertmanager results in a heartbeat timeout.
- A shared Watchdog for an HA pair **will not** report automatically when only one replica is lost if the other keeps the same alert identity.

## 27. Minimal Meta-Monitoring Dashboard Set

10 recommended panels, distinguishing **internal sources** from **independent sources**.

| Panel | Query/signal | Suitable observer | Why needed? |
| --- | --- | --- | --- |
| Prometheus instance reachability | `up{job="prometheus-observed"}` or `probe_success` | B/external | Catch A unreachable |
| Self-scrape health | `up{job="prometheus-self"}` | A, optionally remote | Check internal scrape loop |
| Process CPU | `rate(process_cpu_seconds_total[5m])` | A/B | Capacity/CPU saturation |
| Process RSS | `process_resident_memory_bytes` | A/B | RAM pressure |
| Head series | `prometheus_tsdb_head_series` | A/B | Cardinality |
| TSDB append rate | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | A/B | Throughput |
| Config last reload | `prometheus_config_last_reload_successful` | A/B | Deployment health |
| Rule failures/missed iterations | `increase(prometheus_rule_evaluation_failures_total[10m])`, `increase(prometheus_rule_group_iterations_missed_total[10m])` | A/B | Rules health |
| Remote write pending/lag | Version-appropriate remote queue metrics | A/B | Downstream data freshness |
| External heartbeat | External checker last-seen age | Out-of-band | Alert delivery still working |

### 27.1. Label Contract for Dashboards

Do not use `sum` to mix the process memory of Prometheus A and B and call it the memory of "a Prometheus instance". You may use `sum by(cluster)` when intentionally measuring total capacity, but per-instance panels still need distinct identities.

### 27.2. Time Windows and Data Freshness

- Raw process metrics may update every 15s; avoid overly short query ranges during startup.
- Rule errors use `increase(...[10m])` or load-appropriate thresholds.
- A 24h historical graph can still look normal when the last sample was 20m ago; supplement with an external freshness check.
- When a datasource errors, Grafana may not automatically plot `0`: distinguish Error/No Data.

### 27.3. Monitor of the Monitor

If B is a meta-monitor, B also needs self-metrics and an external checker that knows B is still working. You can use an external heartbeat from B or externally probe both A and B. Do not recurse infinitely: design a **final monitoring layer with a timeout on missing heartbeat**, instead of trying to give every monitor yet another Prometheus ad infinitum.

## 28. Runbook When Prometheus Stops Responding Completely

### Step 1 — Determine the Vantage Point

Who is reporting the error?

- A Grafana client cannot query A?
- Prometheus B fails to scrape A?
- Kubernetes liveness/readiness says the Pod is not ready?
- External Watchdog receiver is not getting heartbeats?
- Multiple tenants/service owners report missing metrics?

Observing from multiple vantage points helps distinguish an A outage from a local network issue.

### Step 2 — Check Reachability from Another Observer

In an authorized environment:

```bash
curl -fsS --max-time 5 'https://prom-a.example.net/-/ready'
```

This is an illustrative URL; use the real endpoint/TLS/auth. If it times out, check DNS, routing, proxy/LB, and firewall before concluding process A is dead.

### Step 3 — Check Process/Pod/Host Independently

Depending on deployment:

- Process/service manager status.
- Kubernetes Pod Ready/restarts/OOMKilled/scheduling.
- Node memory, CPU, filesystem, PVC availability.
- NetworkPolicy, TLS cert expiry, external secret mounts.
- Logs near the outage timestamp via an independent logging system.

Do not rely on querying `process_start_time_seconds` from A while A's API is unresponsive.

### Step 4 — Identify the Failure Domain

- Only A down, B still up?
- Both A/B down, query frontend still up?
- Alertmanager still sending?
- Remote backend/querier still able to query older data?
- Has the external heartbeat timed out?

Choosing remediation depends on scope, not just a `PrometheusDown` alert.

### Step 5 — Controlled Recovery

Per organizational runbook:

- Protect and do not delete TSDB data/WAL before investigating.
- Check resource pressure and storage errors.
- Fix broken config before restarting/reloading.
- If failing over to B, verify target discovery, labels, HA dedup, and alert routing.
- After recovery, check for data gaps and remote write backlog.

### Step 6 — External Acceptance Verification

- Observer B sees `up=1` again.
- External readiness probe succeeds.
- A self-scrape has fresh samples.
- TSDB append rate and key target scrapes return.
- Rule engine evaluates properly / Alertmanager receives alerts.
- External Watchdog has a normal beat.
- Grafana queries and datasource freshness are verified.

### Step 7 — Postmortem Record

Record outage timestamps, data loss, missed notifications, common causes across A/B, and improvements: health probes, resource limits, external heartbeat, independent network path, backup/retention.

## 29. Runbook When Self-Metrics Vanish While Prometheus Still Serves HTTP

A different situation from total outage: Prometheus web still responds, but self-scrape metrics do not show up in PromQL.

### Step 1 — Separate Endpoint from Data

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9090/metrics' | head -n 20
```

- Both fail: check process/network/TLS/web route.
- Ready 200 but `/metrics` fails: check authentication, handler, proxy.
- Both 200 but PromQL lacks series: check scrape job, relabeling, TSDB append.

### Step 2 — Check Status → Targets

Find `job="prometheus-self"`:

- Does the target exist?
- Does the target show `UP` or `DOWN`?
- Is the error text HTTP/TLS/parse/timeout?
- What are scrape interval/timeout and last scrape?
- Is the endpoint URL matching `127.0.0.1`/network namespace?

### Step 3 — Check Target Relabel and Metric Relabel

If the target was dropped in discovery/relabel, `up` may not be generated for that target. If `metric_relabel_configs` filters out many metrics, some self-metrics may be absent while `up=1`.

### Step 4 — Check TSDB/Rule Engine

```promql
prometheus_tsdb_head_series{job="prometheus-self"}
```

```promql
prometheus_config_last_reload_successful{job="prometheus-self"}
```

If an expression is empty, inspect raw series, metric names/labels, and reload status; do not jump to concluding the value must be 0.

### Step 5 — Verify Against Version

When upgrading a Prometheus binary, a metric family can change names/labels/types. Compare `GET /metrics` with dashboards/alert rules for that version. Do not patch all rules with `or vector(0)` for empty results, as that can **hide real metrics**.

### Step 6 — Acceptance

- Self-scrape job exists.
- `up=1`, scrape samples > 0.
- TSDB/head/process metrics have fresh samples.
- Rule evaluations follow the interval.
- External observer continues to see A and the Watchdog path works.

## 30. Choosing Alert Thresholds Based on Failure Modes, Not Pretty Numbers

### 30.1. Three Threshold Categories

| Category | Example | How to choose |
| --- | --- | --- |
| Availability | `probe_success=0` or `up=0` for 2–5 minutes | Based on outage detection target/SLO |
| Saturation | RAM/series, rule duration/interval | Based on baseline, capacity, and headroom |
| Data correctness/freshness | sample lag > 5m, canary missing | Based on scrape/push interval, jitter, and use case |

### 30.2. Why Does `for` Matter?

A 15s scrape interval can experience a single transient timeout during a deploy/network jitter. A rule `up == 0 for: 2m` reduces false pages for brief scrape failures.

However, if the goal is to detect a monitoring outage within 30s, a 2m `for` already misses the SLO. Balance alert latency against noise, backed by an appropriate external probe.

### 30.3. Rate Ranges Must Contain Enough Samples

With a 15s scrape interval, `rate(counter[1m])` typically has 4–5 points when healthy; `rate(counter[15s])` easily lacks 2 points or fluctuates wildly. For self-metrics process counters/rule failures, use 5m/10m or a range suitable for the volume.

### 30.4. Do Not Stack Multiple Alerts into a Notification Storm

A single A-down incident can trigger:

- Prometheus A unreachable.
- HTTP readiness 0.
- Self-metrics missing.
- Remote write freshness missing.
- Watchdog heartbeat timeout.
- Grafana datasource error.

All can describe one incident. Use labels, grouping, inhibitions, and routing to reduce flooding, but **never inhibit the external Watchdog itself** to the point of losing the alert when the whole pipeline dies.

### 30.5. How to Test Thresholds Before Production

1. Gather baselines during normal hours and peak load.
2. Record false alarm counts in staging.
3. Inject process failure, HTTP/TLS error, full disk, remote write failure, rule query timeout.
4. Measure end-to-end time-to-detect and time-to-notify.
5. Choose `for`/timeouts based on SLO and risk, rather than copying thresholds verbatim from another environment.

## 31. Security: Self-Monitoring Still Exposes Sensitive Data and Endpoints

### 31.1. The Metrics Endpoint Contains Operational Information

Prometheus `/metrics` can reveal target counts, queue destinations, handlers, internal errors, and operational metadata. Restrict access using network segmentation, a TLS/auth proxy, or Prometheus web config per policy.

### 31.2. Do Not Expose Admin/Reload APIs for Debugging

`--web.enable-lifecycle` and `--web.enable-admin-api` are not required for self-scrape. Those endpoints can alter runtime/TSDB state and must be strictly protected if enabled for operations.

### 31.3. External Observer TLS/Auth

A Prometheus B or Blackbox Exporter in another network needs appropriate read permissions on the endpoints. Never place credentials in `static_configs.labels` or embed bearer tokens in metric URLs where they can leak into logs/labels. Use secrets/credentials files or secure key management.

### 31.4. Watchdog Receiver Needs Protection

An external heartbeat service must authenticate the sender/secret/TLS; if anyone can spoof a heartbeat, the checker could show "alive" even when the real pipeline is dead. Include replay/clock-skew protections for high-assurance designs.

### 31.5. Separate Kubernetes RBAC for Discovery

A loopback self-scrape job does not need `list pods/nodes/secrets`. Only an external meta Prometheus using Kubernetes discovery needs a read-only ServiceAccount RBAC with scoped namespaces and API groups. Avoid granting `cluster-admin` to monitor Prometheus Pods.

### 31.6. Avoid Monitoring Loops Through a Shared Credential

If A/B/Alertmanager/Watchdog all rely on a single secret or identity that expires simultaneously, monitoring suffers a common-mode failure. Manage credential expiry/renewal and isolate appropriately per environment.

## 32. Implementation Checklist for Self-Monitoring and Eliminating Circular Dependencies

### 32.1. Self-Scrape

- [ ] Dedicated `prometheus-self` job exists in Prometheus A.
- [ ] Target URL matches the network namespace and web listener.
- [ ] `scrape_interval`/`scrape_timeout` are reasonable.
- [ ] `up=1` and `scrape_samples_scraped>0` after startup.
- [ ] Process/Go/TSDB/rules/reload metrics are present for the running version.
- [ ] Target labels are stable, distinguishing instance/replica where needed.
- [ ] `metric_relabel_configs` does not accidentally drop critical self-metrics.
- [ ] Lifecycle/admin APIs are not enabled solely for self-scrape.

### 32.2. TSDB, Rule Engine, and Remote Write

- [ ] Panels exist for head series and append rate.
- [ ] Panels exist for RAM/CPU and disk/PVC from appropriate sources.
- [ ] Compaction/WAL errors are monitored using actual present metric names.
- [ ] `prometheus_config_last_reload_successful` is monitored.
- [ ] Rule evaluation failures/missed iterations/duration are monitored.
- [ ] Remote write backlog/failures and remote data freshness are monitored when applicable.
- [ ] Alerts exist for disappearing critical targets, not only `up == 0`.
- [ ] Rule files/configs are checked with `promtool` and runtime readback.

### 32.3. Independent Observer

- [ ] Prometheus B / external probe reaches A's endpoint from another failure domain.
- [ ] B does not use A as the **only place** to store/query observations of A.
- [ ] Each A/B instance has a stable identity and expected target inventory.
- [ ] Service-level probes do not mask per-instance failures behind a load balancer.
- [ ] External evaluator has proper `up == 0` or `absent_over_time`/freshness rules.
- [ ] Common-mode A/B outages are detected by an external checker.
- [ ] An independent notification path exists that does not fully depend on A.

### 32.4. End-to-End Alerting

- [ ] Watchdog `vector(1)` rule evaluates regularly while the engine is alive.
- [ ] Alertmanager routes Watchdog properly to the external dead-man receiver.
- [ ] External checker has a heartbeat timeout and a separate notification route.
- [ ] Missing heartbeat has been tested under controlled staging conditions.
- [ ] Verified **notifications reach recipients**, not just `ALERTS=1`.
- [ ] Verified A/B Alertmanager grouping/dedup does not hide loss of a replica that must be monitored.
- [ ] Every alarm type has a runbook, severity, and owner/on-call.

### 32.5. Post-Rollout

- [ ] Prometheus A self-metrics are fresh and observer B sees A healthy.
- [ ] Grafana queries use the right datasource with clear No Data/Error policies.
- [ ] No double-counting across HA replicas in the remote backend.
- [ ] Fresh data-quality canary and alerting pipeline heartbeat are active.
- [ ] Tested stopping A in lab/staging → observer still detects it.
- [ ] Failover/alert timeouts align with recovery time objectives.
- [ ] Documented outage timestamps, gaps, false positives, and lessons learned.

## 33. Reasoning Exercises with Answers

**Exercise 1.** Prometheus A self-scrapes `127.0.0.1:9090/metrics` and querying `up{job="prometheus-self"}` returns 1. Does this prove A will alert when A itself dies?

*Answer:* No. When A dies, A's self-scrape and rule engine stop too and will not send new alerts.

**Exercise 2.** Does self-scrape cause infinite HTTP recursion?

*Answer:* No. `/metrics` returns an internal snapshot; one scrape request may increment handler counters seen next time without recursively triggering queries forever.

**Exercise 3.** A runs in a Pod, B runs in another Pod. Is it correct for B to use `127.0.0.1:9090` to scrape A?

*Answer:* No. B's loopback is B's network namespace. B needs a routable address for A.

**Exercise 4.** A Service load-balancing A/B returns 200 while A is dead. Does that prove both replicas are alive?

*Answer:* No. B might be answering; you must probe per-replica identities.

**Exercise 5.** What is the difference between `up == 0` and `absent(up)`?

*Answer:* `up == 0` selects series with value 0; `absent` returns 1 when no matching series exists. Both require the evaluator to be running.

**Exercise 6.** When A dies, does local `absent(up{job="prometheus-self"})` on A fire?

*Answer:* No, because A's rule engine is not evaluating.

**Exercise 7.** B observes A; when A is unreachable, what does B record?

*Answer:* `up{job="observe-prom-a"}=0` if B is still running and the job still exists.

**Exercise 8.** Have two cross-monitoring Prometheus instances eliminated all common-mode failures?

*Answer:* No, both can fail from the same node/cluster/region/network; an observer in another failure domain is needed.

**Exercise 9.** What is a Watchdog rule?

*Answer:* An always-firing alert, usually `expr: vector(1)`, sent periodically via Alertmanager to an external checker.

**Exercise 10.** Is seeing Watchdog firing in the Prometheus UI enough?

*Answer:* Not yet. An external checker must actually receive the heartbeat and page when it **fails to arrive** by the deadline.

**Exercise 11.** Two HA replicas both send Watchdog, but Alertmanager deduplicates them into one alert. What is the risk?

*Answer:* If one replica dies, the shared heartbeat might not stop; supplement with per-instance availability probes.

**Exercise 12.** Does `/-/ready` returning 200 prove remote write has no lag?

*Answer:* No. Monitor the remote queue and query remote data freshness.

**Exercise 13.** Does `vector(1)` returning data prove the TSDB is ingesting?

*Answer:* No. It is a constant query independent of real samples.

**Exercise 14.** What does a rapid increase in `prometheus_tsdb_head_series` indicate?

*Answer:* Growing cardinality/TSDB head size; investigate dynamic labels and new targets/metrics rather than automatically treating it as an error if capacity suffices.

**Exercise 15.** What does a CPU rate of `process_cpu_seconds_total` equal to 1.5 mean?

*Answer:* Approximately 1.5 CPU cores used over the observation window; not 150% of the entire host.

**Exercise 16.** If a config reload fails, does the process always die?

*Answer:* No. Prometheus can continue with the old config; `prometheus_config_last_reload_successful=0` helps detect it.

**Exercise 17.** What does rule group evaluation duration approaching the group interval mean?

*Answer:* Risk of missing evaluation iterations; optimize PromQL, cardinality, concurrency, or group interval.

**Exercise 18.** A remote backend has A's self-metrics from 2 hours ago. Does this prove A is healthy?

*Answer:* No. Check timestamp freshness and `absent_over_time`.

**Exercise 19.** Why can `time() - timestamp(series)` miss when a series disappears completely?

*Answer:* If the series is empty after lookback/staleness, the expression is also empty; add absent/no-data policies.

**Exercise 20.** If a Blackbox Exporter probe against A fails, is process A definitely dead?

*Answer:* No, it could be DNS, TLS, auth, network, or HTTP path issues. Multiple vantage points are needed.

**Exercise 21.** When Prometheus A dies, B is still running without Alertmanager configured. Querying `ALERTS` on B shows firing. Has on-call been paged?

*Answer:* No evidence of that. Firing inside B does not mean notifications were sent to on-call.

**Exercise 22.** Why must disk be monitored by another observer?

*Answer:* When the TSDB cannot write due to a full disk, new self-metrics may not be saved; another observer still records host/volume failure.

**Exercise 23.** Does Prometheus in Kubernetes scraping loopback need `list Pods` RBAC?

*Answer:* Not for HTTP self-scrape itself; external Kubernetes SD is what needs appropriate RBAC.

**Exercise 24.** A `last 24h` dashboard still shows graph lines after A dies. Should you conclude A is running?

*Answer:* No. Historical samples remain; check last sample age or an independent readiness probe.

**Exercise 25.** How do self-monitoring and meta-monitoring differ?

*Answer:* Self-monitoring reads internal metrics to observe health while the process is alive; meta-monitoring uses another observer to detect failures of the monitoring system itself, especially total outages and lost notifications.

## 34. Operations Engineer Interview Questions

**1.** Why does Prometheus scraping itself still leave a blind spot?

*Hint:* Alerting evaluation and the scrape scheduler are also parts of that same process.

**2.** What does `up{job="prometheus-self"}` reflect?

*Hint:* The result of an HTTP target scrape, not overall pipeline health.

**3.** Contrast `/-/healthy` and `/-/ready` with `/metrics` and a PromQL canary.

*Hint:* Liveness/readiness, internal exposition, ingest/query correctness.

**4.** What is wrong with B scraping `localhost:9090` to check A on another machine?

*Hint:* Network namespace/hostname resolution.

**5.** Why doesn't `absent` solve an evaluator outage on its own?

*Hint:* There is no rule engine left to evaluate the expression.

**6.** How do you detect when both A and B die together?

*Hint:* An external heartbeat checker or probe from a different failure domain.

**7.** How does the Watchdog / dead-man switch mechanism work?

*Hint:* Always-firing alert + Alertmanager repeat notifications + outside receiver alerting on silence.

**8.** Why doesn't Watchdog prove all business metrics are accurate?

*Hint:* `vector(1)` has no data dependencies; it only proves an alerting pipeline.

**9.** Which self-metrics should you watch when TSDB cardinality rises?

*Hint:* Head series/append rate, process memory, rule/query load, and disk.

**10.** What should be done when rule evaluation duration approaches the group interval?

*Hint:* Inspect PromQL, cardinality, concurrency, rule errors/missed iterations.

**11.** Why are remote write metrics insufficient to prove data reached Grafana?

*Hint:* Queue highest sent timestamp does not equal backend persistence/queryability; an end-to-end freshness query is required.

**12.** What tests should verify a meta-monitoring architecture?

*Hint:* Stop A in a lab; observer B stays up and alerts; test Watchdog delivery timeout in staging; test common-mode assumptions.

## 35. Summary and References

### 35.1. Key Takeaways

1. **Prometheus can scrape its own `/metrics`**, enabling visibility into CPU, memory, target scrapes, TSDB, rule engine, query performance, and remote write.
2. Self-scrape **does not cause infinite recursion**: it retrieves a snapshot of internal metrics just like a normal exporter.
3. The circular dependency lies in the fact that **Prometheus must be running to self-scrape, evaluate local alerts, and send notifications**; when the process dies, local self-alerts cannot newly trigger.
4. `up == 0` detects failed scrapes while the scheduler is running; `absent` detects missing series while the evaluator is running. **No PromQL function can rescue a dead evaluator on the same process.**
5. `process_*`/`go_*`, `prometheus_tsdb_*`, `prometheus_rule_*`, config reload, query/HTTP, and remote-write metrics help catch degradation early.
6. Liveness/readiness/`up`/TSDB append/rule evaluation/alert delivery are **distinct layers**.
7. **Prometheus B or an independent blackbox monitor** can see A unreachable when A cannot report itself.
8. Two cross-monitoring replicas still share common-mode failure risks; an observer in a sufficiently independent failure domain is needed to meet availability goals.
9. **Watchdog** with `vector(1)` + Alertmanager repeat + **external dead-man receiver** detects when the entire alerting pipeline goes silent.
10. Never treat a firing alert in local UI as proof on-call was paged; test end-to-end.
11. Monitor per-instance identities rather than only a load-balanced Service; check freshness, no-data, and historical lookback.
12. Secure web/`/metrics`, kube RBAC, TLS/auth, and do not enable admin APIs unnecessarily.
13. A two-process lab only demonstrates process independence, **not regional HA** or production notification delivery.
14. Content is written following STEP 4 NEW; technical verification/content QA in STEP 6 is a separate phase.

### 35.2. References

- [Prometheus — Getting Started](https://prometheus.io/docs/prometheus/latest/getting_started/): self-scrape `localhost:9090`, `/metrics`, basic configuration.
- [Prometheus — First Steps](https://prometheus.io/docs/introduction/first_steps/): hands-on with the Prometheus process and its own metrics.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `rule_files`, alerting, relabeling, remote write.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): web listen, lifecycle/admin flags, TSDB/OTLP controls.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, active/firing semantics.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `absent`, `absent_over_time`, `timestamp`.
- [Prometheus — Query basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): staleness, lookback, instant/range vectors.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, WAL, blocks, compaction, and retention.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): pending samples, queues/shards, WAL, and backlog.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): counters/gauges and metric design.
- [Prometheus official mixin alert definitions](https://github.com/prometheus/prometheus/blob/main/documentation/prometheus-mixin/alerts.libsonnet): config reload, rule failures, TSDB/remote write examples.
- [PromLabs — End-to-End Watchdog Alerts](https://training.promlabs.com/training/monitoring-and-debugging-prometheus/metrics-based-meta-monitoring/end-to-end-watchdog-alerts/): dead-man switch and heartbeat checks.
- [kube-prometheus Runbooks — Watchdog](https://runbooks.prometheus-operator.dev/runbooks/general/watchdog/): rationale for having a watchdog in the pipeline.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, dedup, repeat notifications, routing.
- [Prometheus Blackbox Exporter](https://github.com/prometheus/blackbox_exporter): HTTP, DNS/TLS probing, and `probe_success`.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): Prometheus/ServiceMonitor config, discovery, and Kubernetes diagnostics.
