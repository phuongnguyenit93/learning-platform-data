# Distinguishing Server Mode, Agent Mode, and Remote Storage Systems

In the Prometheus architecture, **Server mode** and **Agent mode** are two operating modes of the Prometheus process; a **remote storage system** is an **external** component or service that receives, stores, and may serve metrics data for queries. These three concepts are closely related yet operate at different architectural layers.

This lesson belongs to the **Architecture** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. This knowledge helps you decide where to scrape and store time-series data, distribute collection across multiple clusters, build PromQL and recording/alerting rules, connect Grafana, and manage TSDB, retention, performance, and cardinality. The starting point is a practical question: **does data need to be queried right where it is scraped, or only shipped to a central system?**

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the flow **target → scrape → WAL/TSDB or Agent WAL → remote_write → remote storage → query**.
2. Fully distinguish the capabilities of Server mode, Agent mode, and remote storage: storage, PromQL querying, rules, alerting, fault tolerance, and operations.
3. Configure a Prometheus Server with local storage and `remote_write`; configure the same scraping mechanics in Agent mode.
4. Distinguish `remote_write`, `remote_read`, federation, and enabling the remote write receiver.
5. Choose the right model for a lab, production cluster, multi-cluster setup, long-term storage, or unreliable network links.
6. Diagnose scenarios where **scraping succeeds yet remote has no data**, queues back up, and samples risk being lost when the backend is unavailable.

## 2. What Roles Do the Three Concepts Play?

### Server Mode: Prometheus Both Collects and Serves Queries

This is Prometheus's standard operating mode (the default if `--agent` is not enabled):

- Discovers targets via `static_configs` or service discovery, applies relabeling, **scrapes over HTTP**, and records time series.
- Writes data to the **local TSDB** consisting of the active ingestion area (head), **WAL** for crash recovery, and compacted on-disk blocks.
- Answers PromQL via its HTTP API and query UI; Grafana can use the Prometheus Server itself as a data source.
- Evaluates **recording rules** and **alerting rules**; alerts can be forwarded to Alertmanager.
- Can additionally configure `remote_write` to **send copies of samples** to another store, or `remote_read` to retrieve data from a compatible backend.

The local TSDB **does not automatically become a distributed database**. One Prometheus Server holds its own data according to its retention configuration; high availability, backups, long-term storage, and multi-cluster querying must be designed separately.

### Agent Mode: Prometheus Focused on Scraping and Forwarding

**Prometheus Agent mode** uses **the same Prometheus binary** as Server mode, enabled with `--agent` in current releases. It keeps **service discovery, relabeling, HTTP scraping, and remote_write**, without operating a full TSDB for local querying.

- Scraped data enters an **Agent WAL** optimized for forwarding, then is shipped via `remote_write`.
- The Agent buffers unsent data in a **time-bounded buffer** on disk when the destination is temporarily unreachable; it is not intended for long-term historical storage or local re-querying.
- **Does not execute local PromQL queries**, evaluate recording rules, or evaluate alerting rules.
- Still exposes a UI for inspecting configuration, targets, discovery, and self-monitoring metrics; however, this UI **does not replace** the Server mode Prometheus query API.

Consequently, Agent mode suits acting as an **edge collector close to applications** in architectures where querying, storage, and rule evaluation have been offloaded to a central system.

**Naming distinction:** Agent mode here refers to **Prometheus's operating mode**, not every external ecosystem tool carrying the word "Agent" (such as dedicated collector agents). Other collectors may ship via remote write or OTLP with their own configuration and features.

### Remote Storage: Receiving and Retaining Data Outside the Collector

A remote storage system is a backend capable of **receiving metrics** via a compatible protocol, commonly **Prometheus Remote Write**. Depending on the product, the backend can:

- Retain metrics much longer than local retention.
- Distribute data across multiple machines/disks/object storage; scale ingestion and queries.
- Support multiple clusters, tenants, security policies, compression, or downsampling.
- Provide a PromQL-compatible query API for Grafana, rule evaluation, and alerting; **not every ingestion-capable backend supports all of these capabilities**.

Examples of deployment options to evaluate by product include **Grafana Mimir**, **Thanos** (with appropriate receive/query/store components), **VictoriaMetrics**, and managed metrics services supporting remote write. These are **separate systems from Prometheus Agent mode**: the Agent ships data to them, while the backend governs retention, distribution, HA, and query features.

## 3. Quick Comparison Table

| Criterion | Prometheus Server Mode | Prometheus Agent Mode | Remote Storage / Backend |
|---|---|---|---|
| Nature | Default operating mode of Prometheus | Operating mode of **the same binary** | Independent service/system chosen per requirements |
| Service discovery and HTTP scraping | Yes | Yes | Usually does not scrape directly in this architecture; product-dependent |
| Local data storage | **TSDB** with WAL, head, and blocks | Time-bounded **forwarding WAL**, no blocks stored for local query | Storage mechanism depends on backend (disk, object storage, distributed...) |
| Local PromQL querying | **Yes** | **No** | Yes if the backend provides a compatible query API/engine |
| Recording/alerting rules | **Yes** | **No** | Product-dependent; may require a separate rule evaluator component |
| Outbound `remote_write` | **Optional** | **Primary operating path** | Can act as the **receiver** for remote write |
| Queryable data retention | Per local TSDB config | Does not serve local historical queries | Per backend policy |
| Dependency on backend connectivity for central data | Yes if shipping remotely; **local queries can still work** if remote fails | **Yes**, because there is no local query capability | Depends on availability of ingest, storage, and query components |
| Strengths | Local observability, rules, and fast debugging | Lightweight collection, scales across many locations | Long-term storage and/or centralized queries with design-dependent scalability |
| Main limitations | Bounded to a single TSDB node; storage/query cost per site | Cannot query or alert locally; send buffer has limits | Adds operations, networking, cost, access control, and API compatibility concerns |

**Two common logical errors:** "If `remote_write` is configured, Prometheus must be in Agent mode" is false, because **Server mode also supports remote_write**. "Using Agent mode means no disk is needed" is also false, because the Agent **requires disk space for its forwarding WAL**, even without a full TSDB.

## 4. Data Flows and Responsibility Boundaries

### 4.1. Standalone Server Mode

```mermaid
flowchart LR
    App["App / exporter<br/>HTTP /metrics"] -->|"Prometheus actively scrapes"| Server["Prometheus Server"]
    Server --> WAL["WAL + head + TSDB blocks"]
    WAL --> Query["PromQL + recording/alerting rules"]
    Query --> Grafana["Grafana / Alertmanager"]
```

**Data is stored and queried right where it is collected.** With this model, you still must plan for full disks, node failures, local data loss, and retention limits. Grafana points directly to Prometheus Server; the Server evaluates alerting rules if configured.

### 4.2. Server Mode Combined with Remote Storage

```mermaid
flowchart LR
    A["App / exporter"] -->|"HTTP scrape"| S["Prometheus Server"]
    S --> L["Local TSDB<br/>PromQL + rules"]
    S --> W["WAL / remote_write queue"]
    W -->|"HTTP Remote Write"| R["Remote storage"]
    L --> G1["Local Grafana"]
    R --> G2["Backend Query API<br/>/ Central Grafana"]
```

The Server performs **two parallel responsibilities**: serving queries/rules from the local TSDB and shipping selected samples to a remote backend. If the backend fails temporarily, local scraping and querying continue operating; the `remote_write` queue retries within the limits of data retained in the WAL. Remote storage **does not automatically become a mirror of everything**: verify filters, metadata, exemplars/native histograms, protocol versions, and backend ingestion capacity.

### 4.3. Agent Mode with Remote Storage

```mermaid
flowchart LR
    A["App / exporter"] -->|"HTTP scrape"| Agent["Prometheus Agent"]
    Agent --> WAL["Agent WAL<br/>temporary buffer"]
    WAL --> Q["Remote Write queue<br/>batch + retry"]
    Q -->|"HTTP Remote Write"| R["Remote storage"]
    R --> API["Query API / rule engine<br/>backend-dependent"]
    API --> G["Central Grafana / alerting"]
```

The Agent **does not evaluate rules and has no local query TSDB**. Those capabilities must be supplied by the backend or another query/rules component. The diagram illustrates the common flow; some backends only handle storage and require a separate query component.

**Data flow direction:** applications are still **scraped via the pull model**, even though Prometheus subsequently **pushes** scraped data using remote write. Therefore remote write **is not the same as Pushgateway**: Pushgateway receives pushes from batch jobs and is then scraped by Prometheus, whereas remote write transmits samples between monitoring components.

## 5. Inside Server Mode: TSDB and WAL

Server mode writes samples into time series identified by metric name and label set. A sample might look like:

```text
http_requests_total{
  job="checkout",
  instance="checkout-1:8080",
  method="GET",
  status="200"
} 54211
```

Condensed path during a scrape:

1. Service discovery supplies targets; `relabel_configs` determines target labels and can drop targets.
2. HTTP scrape fetches samples; `metric_relabel_configs` can filter/transform samples before ingestion.
3. Prometheus writes samples into the **head** of the TSDB, using the **WAL** to recover from unexpected process stops.
4. Samples are organized into on-disk **blocks** and compacted over time. Old data is purged per retention.
5. PromQL and rules read the local TSDB; queries return computed values ready for dashboards and alerts.

The Server's WAL is **part of the local storage engine**, not a separate queryable store and does not imply the Server is shipping remote write. When `remote_write` is enabled, the outbound shipper reads the write stream from the WAL into sharded queues, batches payloads, and retries on failures.

Example configuring retention on a Server:

```bash
prometheus \
  --config.file=server.yml \
  --storage.tsdb.path=./server-data \
  --storage.tsdb.retention.time=7d \
  --web.listen-address=:9090
```

This command assumes a Bash-like shell and a valid `server.yml`. Seven-day retention is an **example**, not a default or mandatory value. You can also set a size limit with `--storage.tsdb.retention.size`; the right choice depends on ingestion rate and disk capacity. Server retention **does not replace** retention policies on the remote backend.

## 6. Inside Agent Mode: Collection and Forwarding

An Agent still supports:

- `scrape_configs`, `job_name`, `scrape_interval`, `scrape_timeout`, service discovery, and target auth/TLS.
- `relabel_configs` and `metric_relabel_configs` to control target lists and samples.
- `remote_write` with authentication, queue buffering, retry/backoff, and `write_relabel_configs`.
- Admin/status endpoints and self-monitoring metrics for operators to observe the Agent itself.

An Agent **cannot** serve as a PromQL endpoint for Grafana and does not execute `rule_files` as a Server does. The `--storage.agent.path` directory stores the **Agent WAL**, distinct from the Server's `--storage.tsdb.path`. Never reuse the same data directory across both modes.

In current Prometheus Agent documentation, unsent data is buffered in a **WAL buffer bounded to roughly two hours** under the default behavior described. Because mechanisms and flags can vary by version, **verify the backlog retention behavior of your exact version** before relying on it for zero-data-loss requirements. Network outages longer than the buffer window can drop unsent samples; **Agent is not durable storage replacing a remote backend**.

Example running the Agent:

```bash
prometheus \
  --agent \
  --config.file=agent.yml \
  --storage.agent.path=./agent-wal \
  --web.listen-address=:9095
```

This assumes `agent.yml` contains a valid `remote_write` configuration. `--agent` is the invocation documented in current Prometheus releases; older documentation may mention the experimental flag `--enable-feature=agent`, so verify against your running version. The Agent UI often runs on port `9095` and exposes targets/configuration pages, yet **provides no local PromQL querying** like Server mode.

## 7. Remote Write: Protocol for Shipping Samples to a Backend

`remote_write` is the **sender-side configuration**, allowing Prometheus Server or Agent to transmit collected data to a compatible endpoint. Prometheus reads data from the WAL, shards queues, and batches samples over HTTP. Each destination maintains its own queue.

```mermaid
flowchart LR
    Scrape["Scrape + labels"] --> WAL["WAL"]
    WAL --> Shards["Remote Write queue<br/>shards + batches"]
    Shards -->|"HTTP / retry / backoff"| Receiver["Remote Write receiver"]
    Receiver --> Storage["Backend storage"]
```

Terms to separate clearly:

| Term | Exact Meaning |
|---|---|
| `remote_write` | **Sender side** shipping samples/series and protocol-dependent metadata to a receiver. |
| `remote_write receiver` | **Receiver side** accepting the Remote Write protocol on an HTTP endpoint. |
| `remote_read` | Prometheus Server fetching **raw samples** from a Remote Read-capable backend to execute PromQL on the **reading Prometheus**; not `remote_write` itself. |
| Backend Query API | Query API exposed by the backend, often PromQL/Grafana-compatible; capabilities vary by backend. |
| `/federate` | Mechanism where **one Prometheus scrapes selected or aggregated series from another Prometheus**, distinct from streaming samples via Remote Write. |
| `Pushgateway` | Gateway receiving pushes from batch jobs and then **scraped by Prometheus**, not a general-purpose remote TSDB. |

**Remote Write 1.0 and 2.0:** the ecosystem includes multiple Remote Write message versions. Support for metadata, exemplars, or native histograms differs by protocol/version and backend. **Do not change `protobuf_message` or enable newer features just because the sender supports them; verify receiver compatibility first**.

### Relabeling Order to Know

```text
Service discovery
   -> relabel_configs             (filter / edit targets before scrape)
   -> HTTP scrape
   -> metric_relabel_configs      (filter / edit samples before ingestion)
   -> TSDB/WAL or Agent WAL
   -> attach external_labels when shipping externally if not already present
   -> write_relabel_configs       (filter / edit series before remote_write)
   -> remote backend
```

In Server mode, if `write_relabel_configs` drops a series, that series **can still remain in the local TSDB** because filtering applies only prior to remote shipping. In Agent mode, a series dropped from remote write has **no local query store to recover it via PromQL**. Relabel rules must be carefully reviewed and tested.

## 8. Sample Config: Server Shipping to Remote Storage

Example `server.yml`:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-east
    collector: server-a

scrape_configs:
  - job_name: node
    static_configs:
      - targets: ["node-exporter:9100"]
        labels:
          environment: prod

remote_write:
  - name: central_metrics
    url: https://metrics.example.internal/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
```

**Example scope:** `node-exporter:9100`, the remote URL, and the token path are **illustrative values**. Replace them with real endpoints and paths reachable by the Prometheus process; do not assume every backend uses `/api/v1/push`. Grant token read permissions only to the appropriate process, configure TLS with proper CAs, and never commit real tokens into YAML.

A Prometheus Server running this config:

1. Scrapes metrics from `node_exporter` every 15 seconds.
2. Stores samples in the local TSDB at `--storage.tsdb.path`.
3. Serves local queries like `up{job="node"}` and evaluates `rule_files` if configured.
4. Reads the WAL and ships data via `remote_write` to the backend.

If the remote backend suffers a brief outage, the **local TSDB can keep collecting and serving queries**. However, unsent `remote_write` samples accumulate. Never confuse a 7-day local retention with the ability to **replay 7 days of unsent data**: the `remote_write` pipeline has **its own WAL and queue limits**.

### Filtering Data Before Remote Shipping

To ship only a subset of metrics to the central system:

```yaml
remote_write:
  - name: central_node
    url: https://metrics.example.internal/api/v1/push
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "node_.*|up"
        action: keep
```

This is a **replacement `remote_write` snippet** for the example above in an isolated exercise; it **omits authentication**, so production setups must include proper auth/TLS config. `keep` here retains metrics matching the name regex, meaning **all other metrics are excluded from remote shipping**. Never apply this filter without auditing which dashboards, SLOs, and alerts rely on the dropped metrics. `external_labels` are applied before `write_relabel_configs` runs.

## 9. Sample Config: Agent Collecting at the Edge

Suppose each cluster needs a lightweight collector while storage and querying live centrally. `agent.yml` can use:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: prod-west
    collector: agent-west-1

scrape_configs:
  - job_name: node
    static_configs:
      - targets: ["node-exporter:9100"]
        labels:
          environment: prod

remote_write:
  - name: central_metrics
    url: https://metrics.example.internal/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
```

Run `prometheus --agent --config.file=agent.yml --storage.agent.path=./agent-wal` as shown in Section 6. On the Agent:

- **Status → Targets** helps verify scrape destinations and HTTP connection errors.
- The Agent's own `/metrics` and logs help track backlog, retries, and dropped samples.
- **Do not** point Grafana to the Agent's API URL expecting to query collected metrics. Grafana must point to the **central query API** supporting PromQL.
- Recording/alerting rules must reside on a **Server or compatible remote ruler**; the Agent itself does not evaluate them.

If running Server and Agent **in parallel** for lab comparison, do not let them emit identical source labels and identical series from the same target into the backend without a duplicate-sample handling plan. Typically, when testing both modes against one source, **run one mode at a time** or use distinct labels and filter queries by collector.

## 10. What Does Remote Storage Mean for HA, Retention, and Querying?

### 10.1. Long-Term Retention Is a Backend Decision

A Prometheus Server has a local TSDB holding, say, 7 or 15 days. Adding `remote_write` only means **shipping starts toward the receiver**; backend retention must be configured and verified independently. Some systems use object storage for long-term retention, some use dedicated storage nodes, and others are managed services. When selecting a backend, evaluate:

- **Ingestion capacity:** samples/second, burst spikes, series/tenant limits, rejected sample rates.
- **Durability:** replication, backups, failure domains, object storage, and disaster recovery.
- **Query behavior:** PromQL API availability; range/concurrency limits, caching, downsampling, and freshness of recent data.
- **Retention:** whether historical data actually stays readable per SLA.
- **Compatibility:** Remote Write protocol version, metadata, exemplars, histograms, auth, and multi-tenancy.

**Long-term retention does not automatically mean fast queries:** a dashboard running high-cardinality queries or scanning years of data can still be very expensive. Recording rules, label optimization, query limits, and sensible time ranges remain essential.

### 10.2. High Availability on the Scrape Side

To avoid losing visibility when a collector fails, you can run **two Servers or two Agents** scraping the same set of targets. Distinguish **redundant collection** from **read-time deduplication**.

Example external labels:

```yaml
# First collector
global:
  external_labels:
    cluster: production-east
    replica: collector-a
```

```yaml
# Second collector
global:
  external_labels:
    cluster: production-east
    replica: collector-b
```

Both collectors send two copies of the same measurements, differing in the `replica` label. The backend **must implement appropriate HA deduplication** if queries are expected to see one logical stream. Without backend deduplication, `sum(rate(http_requests_total[5m]))` will **double-count** by summing both replicas. Do not strip the `replica` label via relabeling on both senders: forcing two streams into identical label sets causes sample collisions, out-of-order rejections, or corrupted aggregations.

### 10.3. Remote Read Does Not Turn Prometheus into a Query Cluster

`remote_read` allows a Prometheus Server to fetch **raw samples** from a supporting endpoint and **evaluate PromQL itself** over the fetched samples. It is an auxiliary read path, **not automatically a distributed query system**. A backend with its own query API lets Grafana query it directly, which differs from Prometheus pulling raw data via Remote Read.

**Do not enable the receiver on a Prometheus Server as production remote storage by default:** Prometheus can accept Remote Write at `/api/v1/write` via `--web.enable-remote-write-receiver`, yet turning one standalone Server into a central ingestion endpoint does not replace a distributed backend, HA, and controlled ingestion.

## 11. Monitoring the `remote_write` Path and Troubleshooting

### Metrics Worth Tracking

Common Prometheus self-monitoring metrics (verify exact names for your version and mode):

| Metric | Operational Meaning |
|---|---|
| `up{job="node"}` | Target scrape status; **does not tell whether remote_write delivered successfully**. |
| `scrape_duration_seconds` | How long a scrape took; helps spot slow targets or scrapes near timeout. |
| `prometheus_remote_storage_samples_pending` | Samples waiting in queue shards; rises when the backend is slow or unreachable. |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Highest timestamp successfully sent by the queue; measures **shipping lag**. |
| `prometheus_remote_storage_samples_failed_total` | Samples that permanently failed delivery; correlate with reason and endpoint labels. |
| `prometheus_remote_storage_samples_retried_total` | Sample retries on recoverable errors; sustained increases warrant network/backend investigation. |
| `prometheus_tsdb_head_series` (Server) | Active series in TSDB head; helps detect cardinality growth/local memory bloat. |

These PromQL examples work on a **Prometheus Server storing its own self-monitoring metrics**, or on a **central backend** if the Agent/Server itself is scraped and pushes its own metrics to the backend:

```promql
# Samples waiting to be sent, grouped by remote_write configuration.
sum by (remote_name) (prometheus_remote_storage_samples_pending)
```

```promql
# Approximate lag relative to the newest successfully sent sample.
# Exclude cases where no samples have been sent yet (timestamp equals 0).
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 120
```

```promql
# Detect unrecoverable delivery failures over the last 5 minutes.
sum(rate(prometheus_remote_storage_samples_failed_total[5m]))
```

Lag between `time()` and the highest sent timestamp can also grow when **no new samples exist** or ingestion is idle, not only from network faults. Always correlate with sample rate, scrape activity, queue pending, and sender logs. Pending metrics reflect samples in queue shards, **not necessarily all data queued in the WAL**.

### Symptom-Based Diagnosis

| Symptom | What to Check | Remediation Direction |
|---|---|---|
| `up=0` on sender | Target/config, DNS, network policy, auth, TLS, scrape timeout, exporter logs | Fix the scrape path before debugging remote write |
| `up=1` yet remote has no series | Check `remote_write.url`, HTTP status, auth, `write_relabel_configs`, external labels, time/query selectors | Fix URL/credentials or misconfigured filters; check whether receiver accepts samples |
| Pending continuously climbing | Queue, highest sent timestamp, 429/5xx responses, backend ingest limits, network | Resolve bottleneck; only tune `queue_config` based on measurements |
| Sender reports 401/403 | Credentials, permissions, tenancy headers, TLS/proxy | Fix permissions and auth config; never disable security as a "quick fix" |
| Sender reports 400 | Invalid labels/samples, protocol mismatch, or payload rejected by receiver | Read specific error logs; check protocol/version and backend limits |
| Backend recovers from long outage with a data gap | Outage length, WAL window, dropped samples, logs, local Server data if any | Assess data loss; redesign HA/backpressure and recovery strategy |
| Remote queries return double numbers | Two senders scraping same target, replica labels, backend dedup | Add/verify HA dedup, or filter to a single source when querying |

### Important Note on Outage Durations

Remote write is not an **infinite-retention message broker**. The WAL buffers backlog only for a bounded window; Prometheus operational docs describe scenarios where an extended remote endpoint outage (often around two hours in documented setups) causes unsent samples to be lost when the WAL compacts or truncates. Server mode retains history locally per its retention; **that does not mean `remote_write` can replay every old sample**. Agent mode depends even more tightly on backend availability because it has no local queryable TSDB.

For data integrity needs, engineer according to risk: load limits, sender/receiver HA, redundant networking, verified buffer sizing, gap detection on charts, and recovery procedures; never treat remote write as a zero-loss accounting ledger.

## 12. Design Scenarios and Architectural Choices

| Scenario | Recommended Model to Evaluate | Rationale |
|---|---|---|
| Lab / single service with a few targets | **Standalone Server mode** | Simple direct PromQL querying, rule execution, and learning TSDB. |
| Small cluster needing local dashboards and alerting | **Server mode** (optionally with `remote_write`) | Autonomous local queries, resilient when central links fail. |
| Multiple clusters, lightweight edge collection, central querying | **Agent per cluster + remote backend** | Reduces edge TSDB/query footprint; centralizes retention and Grafana. |
| Multiple clusters needing local dashboards and alerts even during WAN loss | **Server per cluster + `remote_write`** | Local queries/rules keep running while central receives data when connected. |
| Multi-month/year retention, cross-region, multi-team | **Remote backend with long-term storage + query/HA** | Overcomes single-node TSDB capacity/durability limits, though cost and query tuning must be assessed. |
| Network links to backend frequently fail longer than WAL buffer window | **Avoid Agent as sole source if zero loss is required** | Evaluate outage duration and add local retention/operational resilience. |

There is no rule saying "Agent is always lighter so it is always better." Agent removes edge query/block overhead, yet brings responsibility for **monitoring `remote_write`** and **deciding where rules evaluate**. Server supports local autonomy, yet requires operating TSDBs and sizing each site.

### Estimating Ingest Scale to Choose Architecture

An initial rough estimate:

\[
\text{samples/s} \approx
\frac{\text{target count} \times \text{average series per target}}
{\text{scrape interval (seconds)}}
\]

For example, **200 targets**, averaging **500 series** each, scraped every **20 seconds**:

\[
\frac{200 \times 500}{20}=5{,}000\ \text{samples/s}
\]

One day generates roughly **432 million samples** before counting recording rules, cardinality changes, or differing scrape cadences. This estimates incoming samples only, **not exact disk space or bandwidth**: actual footprint depends on format, label churn, compression, histograms, index, WAL, replication, and remote write protocol. Before production, measure real metrics and peak loads.

## 13. Lab Exercise: Verifying Differences Between Server and Agent

### Preparation

Have compatible `prometheus` and `promtool` binaries, a reachable `/metrics` target, and—for the remote shipping part—a Remote Write-compatible backend with valid credentials. Examples below use placeholder hostnames; adapt to your environment. Run **each mode separately**, avoiding two collectors simultaneously pushing identically labeled series from the same target to the same backend.

**Part A — Server Mode:**

1. Save `server.yml` from Section 8 after updating the URL, token path, and target.
2. Validate with `promtool check config server.yml`, then launch per Section 5.
3. Open `http://localhost:9090/targets` to confirm target `node` is **UP**.
4. Run `up{job="node"}` and a node exporter metric like `node_cpu_seconds_total` in the Prometheus Expression Browser. If the metric exists and scrapes succeed, data appears from the Server's TSDB.
5. Check the rules status page or add rules later; Server mode supports evaluating and storing recording rule results in TSDB.

**Part B — Agent Mode:**

1. Stop the test Server to avoid mixing sources; create `agent.yml` from Section 9.
2. Run `promtool check config agent.yml`, then launch with `--agent --storage.agent.path=./agent-wal`.
3. Open `http://localhost:9095/targets` and verify the target remains **UP**.
4. Look for a local PromQL query interface: Agent **does not provide one**. Use the central backend's query API to inspect `up{job="node"}` once samples arrive.
5. Inspect the Agent's `/metrics`, `remote_write` logs, queue pending, and sent timestamp; confirm data reached the backend with a valid query.

**Part C — Simulated Remote Backend Outage (Lab Only):**

1. Simulate the `remote_write` endpoint becoming unreachable for a short controlled period; **never disrupt a production backend**.
2. Observe `remote_write` retries, queue depth, and last successful sent timestamp. In Server mode, local queries still return data; in Agent mode, you cannot use local PromQL to view recently scraped history.
3. Restore the endpoint and confirm backlog drains, highest sent timestamp catches up to current time, and backend queries show new samples.
4. Explain why you **cannot** infer "zero samples were lost" solely from the queue returning to 0: you must also verify time gaps, non-retryable errors, filters, and WAL retention.

### Three Self-Check Questions

1. *Can Agent mode evaluate `up == 0` and fire alerts right at the cluster?* — **No**, not as alerting rules running inside the Agent itself; you need Server mode or a central rule evaluator.
2. *If a Server has `remote_write` enabled and the remote backend fails, does Prometheus immediately stop scraping?* — **Not necessarily**; scraping and local TSDB operate independently, though queues and resources face pressure during prolonged outages.
3. *Will two HA Agents scraping the same target automatically yield one logical series in the backend?* — **Not automatically**; you need replica labels and a backend/query layer supporting deduplication to avoid double-counted results.

## 14. Official References

- [Prometheus — Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): Agent capabilities and limits, `--agent`, Agent WAL, and querying.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB, WAL, retention, remote read/write, and single-node storage limits.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `remote_write`, `remote_read`, external labels, and relabeling types.
- [Prometheus — Remote Write tuning](https://prometheus.io/docs/practices/remote_write/): queues, shards, batches, backoff, lag, and backlog risks.
- [Prometheus — Command line](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): distinguishing `--storage.tsdb.path`, `--storage.agent.path`, and `--agent`.
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/), [Remote Write 2.0 specification](https://prometheus.io/docs/specs/remote_write_spec_2_0/): checking sender and receiver protocol compatibility.

**Takeaway:** **Server mode = scrape + local TSDB + PromQL/rules, optional remote_write. Agent mode = scrape + temporary WAL + remote_write, no local querying/rules. Remote storage = external receiver and store, with query/HA capabilities depending on the backend.** Choose your architecture based on local autonomy, data durability, network reliability, series volume, retention, and where alerts are evaluated.
