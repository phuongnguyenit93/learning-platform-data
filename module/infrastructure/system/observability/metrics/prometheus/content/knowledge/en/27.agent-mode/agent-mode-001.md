# What is Agent Mode and When You Only Need to Collect and Forward Data

## 1. The Problem: When Prometheus Only Needs to Scrape and Forward Metrics

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, we operate Prometheus from the time series data model, scraping, service discovery, and relabeling to PromQL, recording/alerting rules, TSDB, Grafana, performance, and cardinality. However, not every cluster needs a **full Prometheus server** with a TSDB storing blocks, a PromQL engine, rules, and dashboards right on the cluster.

Imagine an organization with dozens of Kubernetes clusters, branch offices, or edge devices:

- Each cluster needs to **automatically discover exporters and scrape metrics** on its internal network.
- The observability team wants to **query PromQL centrally** on a shared backend.
- Recording rules, alerting rules, and Grafana are all placed in the **central system**.
- Clusters do not want to maintain a queryable TSDB, long retention, and local block compaction.
- When the network to the backend fails temporarily, a **temporary write buffer** is needed to resume sending once the network recovers, while still clearly understanding data loss limits.

That is a classic use case for **Prometheus Agent mode**: running the same Prometheus binary in a mode optimized for **discovery → scrape → temporary WAL storage → remote_write**, without providing the full functionality of server mode. Agent mode is an **operational mode**, not an exporter, not an Alertmanager instance, and not a central storage backend.

### Objectives After This Lesson

After this lesson, you can:

1. Explain Agent mode, pointing out **retained features** and **disabled features** compared to Prometheus server mode.
2. Distinguish **temporary Agent WAL** from TSDB head/chunks/blocks for long-term querying.
3. Start the Agent using the **`--agent`** flag and configure the storage path **`--storage.agent.path`** on supported versions.
4. Configure scraping, service discovery, metric relabeling, external labels, and remote write in the right places.
5. Design labels to avoid duplicate series or double counting in multi-agent/HA architectures.
6. Understand clearly that **PromQL and recording/alerting rules do not run on the Agent**; shift those responsibilities to the central backend.
7. Monitor backlog, retries, failed sends, data freshness, and WAL buffer duration when the receiver fails.
8. Practice a Docker Compose lab consisting of a Python exporter, a Prometheus Agent, and a Prometheus server receiving remote write.
9. Choose when to use Agent mode, when a full server is needed, and when to consider other collectors/remote-storage integrations.
10. Write a runbook to verify the exact chain **scrape succeeds → remote write succeeds → data is queryable at the backend**.

## 2. Agent Mode Is a Mode of the Same Prometheus Binary

Prometheus Agent is enabled via a **startup flag**:

```text
prometheus --agent
```

On modern Prometheus versions that support `--agent`, you do not need to install a separate exporter package to get this functionality. The Agent uses Prometheus's scrape and service discovery engine, keeping the appropriate scrape/relabeling/remote_write configuration options, but **does not build a full queryable TSDB**.

**Do not use the old `--enable-feature=agent` instruction without checking the version.** That flag was used when Agent was experimental in Prometheus 2.x; current CLI documentation uses **`--agent`**. When deploying, run `prometheus --help` or consult the CLI reference page specific to the running image version to verify flags. Do not run both arbitrarily.

### One-Sentence Summary

**Agent mode = Prometheus scrape/discovery + WAL optimized for forwarding samples + remote write, without local PromQL/rules/TSDB blocks to serve queries.**

This is a separation of responsibilities: the infrastructure team runs collection close to applications, while the monitoring team operates storage, querying, the rule engine, and alerting centrally.

## 3. Architecture Diagram: Pull Inside, Push Outside

```mermaid
flowchart LR
    A["Application / Exporter /metrics"] -->|"HTTP scrape (pull)"| B["Prometheus Agent"]
    SD["Service discovery + relabel"] --> B
    B --> C["Temporary Agent WAL"]
    C --> D["remote_write queues / shards"]
    D -->|"Remote Write protobuf over HTTP(S)"| E["Central receiver + durable TSDB"]
    E --> F["PromQL / recording + alerting rules"]
    F --> G["Grafana / Alertmanager"]
    H["Agent /metrics + targets/status"] --> I["Pipeline monitoring"]
    B -.-> H
```

Several key characteristics:

- **Pull does not disappear.** The Agent still calls exporters' `/metrics` on the scrape schedule, selects targets via service discovery, and creates samples according to the Prometheus data model.
- **Remote write is push between telemetry components**, not applications pushing metrics to the Agent themselves.
- **The Agent WAL provides buffering and recovery** when the backend is slow/down; it does not replace a TSDB storing long-term history.
- **Querying/recording/alerting** move to the central receiver or compatible query/rule layer.
- **The Agent still has operational HTTP endpoints** such as readiness, self metrics, and targets/config; however, it does not have a full query API to read scraped series.

### Two Questions Separating Responsibilities

**Who is responsible for receiving and retaining data long-term?** The central remote-write receiver/backend, according to that backend's own retention/replication contract.

**Who is responsible for detecting incidents and sending notifications?** A Prometheus server/ruler/query backend with a rule engine, plus Alertmanager/notification stack. **The Agent does not run alerting rules**, so by itself it cannot proactively page when remote write is interrupted without an external monitoring path.

## 4. Capabilities the Agent Retains

| Category | Still in Agent mode? | Operational meaning |
| --- | --- | --- |
| HTTP `/metrics` scraping | **Yes** | Still pulls Counter/Gauge/Histogram on interval |
| Service discovery | **Yes** | Static, file SD, Kubernetes SD... depending on version |
| Target relabeling | **Yes** | Select/drop/modify target labels before scrape |
| Metric relabeling | **Yes** | Select/drop samples before Agent WAL ingestion |
| External labels | **Yes** | Identify cluster/replica on the remote-write path |
| `remote_write` | **Yes**, primary goal | Send metrics to a protocol-supporting backend |
| Write relabeling | **Yes** | Filter/modify data per remote-write destination |
| Scrape health/target status | **Yes**, via diagnostics | Investigate exporter UP/DOWN and discovery |
| Self-monitoring `/metrics` | **Yes** | Track Agent state, queues, and WAL |
| Scrape configuration reload | By capability/version | Can reload via the appropriate Prometheus mechanism |
| TLS/auth/proxy for scrape and remote write | **Yes** | Protect connections and authenticate to the receiver |

**Not every `prometheus.yml` option from a full server makes sense in Agent mode.** For example, configuring rule files/alertmanagers may be unavailable or not operate as a server rule engine. Keep the Agent configuration focused on `global`, `scrape_configs`, and `remote_write`, then validate with `promtool` and test starting the exact version.

## 5. Capabilities the Agent Intentionally Drops

| Capability in full Prometheus server | Agent mode |
| --- | --- |
| PromQL instant/range queries over scraped samples | **No** |
| Local TSDB with index/chunks/blocks serving queries | **No** |
| Recording rules generating derived series locally | **No** |
| Alerting rules, `for`, `keep_firing_for` locally | **No** |
| Sending alert incidents to Alertmanager from local rule engine | **No** |
| Grafana querying scraped series directly from the Agent | **No** |
| Multi-week local retention for historical queries | **No** |
| Using the Agent as a query frontend for `remote_read` | **Not a function of Agent mode** |
| Targets/config/status UI and diagnostics | **Accessible** |

### Do Not Misunderstand "No Local Storage"

Agent documentation states there is no **local TSDB serving queries**, which does **not** mean the Agent never writes to disk. It uses a **dedicated WAL** to write temporarily and push data remotely. If you launch an Agent without providing a storage path/writable volume, you still risk write permission errors, disk full, and data loss during an outage.

### Operational HTTP Endpoints Are Not a PromQL Endpoint

The Agent can serve `/metrics`, `/-/ready`, `/api/v1/targets`, and status/targets information depending on the version. However, calling:

```text
GET /api/v1/query?query=up
```

against the Agent **is not how you read scraped metrics**. Send PromQL to the backend receiver/query server. The HTTP status code returned by the Agent for disabled query endpoints may vary across versions, so do not assert a single fixed error code.

## 6. Comparing Three Common Architectural Choices

| Criterion | Prometheus server mode | Prometheus Agent mode | Standalone exporter |
| --- | --- | --- | --- |
| Role | Scrape, local TSDB, query, rules | Scrape, forward remotely | Expose application/system metrics |
| Discovers targets itself | Yes | Yes | No |
| Scrapes exporters itself | Yes | Yes | No |
| Local PromQL | Yes | No | No |
| Recording/alerting rules | Yes | No | No |
| Long-term local storage | Depends on retention | No TSDB query blocks | No |
| Buffering WAL | TSDB WAL | **Dedicated Agent WAL** | Not following Prometheus storage model |
| Remote write | Optional | Primary goal | Not built-in |
| Requires another backend to query | Not necessarily | **Yes** | Needs a scraper/TSDB |
| Best suited for | Local operations, cluster-level SLO/rules | Forwarding-only at edge/cluster | Upstream instrumentation |

### Common Confusion

An **Exporter** produces/exposes metrics; an **Agent** scrapes multiple exporters, manages discovery, and forwards samples; a **Prometheus server/backend** stores data, executes PromQL queries, and runs rules. Placing an Agent next to an exporter **does not turn the exporter into a data store**, nor does it turn the Agent into a local Grafana server.

## 7. When Is Agent Mode a Reasonable Choice?

Typical scenarios:

1. **Many Kubernetes clusters:** each cluster scrapes targets on its private network and sends to a central Prometheus-compatible system; Grafana queries the central system.
2. **Edge/branch sites:** needing a smaller collector, avoiding long-term queryable TSDB on resource-constrained devices.
3. **Team responsibility split:** the application/platform team owns target discovery and scraping; the observability team owns retention, PromQL/rules, and alert routing.
4. **A centralized backend with appropriate HA/retention:** Agents only ship metrics and do not need to maintain a local query endpoint.
5. **Infrastructure with restricted inbound policies:** the Agent scrapes internally and opens controlled outbound connections to the backend, instead of the backend needing to reach every internal target.
6. **High raw data volume aggregated centrally:** reducing the number of Prometheus servers maintaining blocks, compaction, and local rule evaluation.

### Having Many Clusters Does Not Automatically Mandate Agent Mode

A cluster may still need **local alerts** for regional networks when the WAN link goes down, local SLO debugging, recording rules to reduce volume before remote write, or low-latency querying. In those cases, server mode with `remote_write` (or a hybrid architecture) may be more appropriate. Choose based on requirements **when the backend is unreachable**, not merely by cluster count.

## 8. When Should You **Not** Use Agent Mode?

### Need Immediate In-Cluster Alerts Even When WAN Is Down

A remote network site can suffer disk errors, HTTP 5xx, or prolonged connectivity loss. The Agent continues scraping and buffering data if the WAL has not expired, but **does not run alerting rules itself**. If the central backend receives no data, it may also not know the details of errors occurring while the link is severed.

The solution may be keeping a **full Prometheus server** or an independent local alerting system for critical risks. Do not use the reasoning "the Agent has `up`" to assume the Agent will page on-call with `TargetDown`: `up` is a metric, and only becomes an alert when **another rule engine evaluates it**.

### Need Local Grafana When the Backend Is Unreachable

Grafana cannot read scraped samples from the Agent via the Agent's PromQL Query API. If a local dashboard must work offline, there must be **another queryable TSDB** locally or a separately verified cache/query architecture.

### Need Recording Rules Before Forwarding Data

For example, you want:

```promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

to be computed **at the edge** and remote-write the aggregated result to save bandwidth. The Agent **does not run recording rules**, so it will not generate this aggregated series itself. Moving the recording rule to the backend only helps querying/reporting at the backend; **it does not reduce raw samples that must be sent to the backend**. If bandwidth reduction via preaggregation is a hard requirement, consider a full server with recording rules or a dedicated pipeline with equivalent semantics.

### Need to Retain Data Offline for Many Days

The Agent WAL is a finite buffer, not designed as a multi-week historical store. If a branch loses WAN for 48 hours or multiple days, you cannot just turn on Agent mode and assume every sample will remain to be sent when the network returns. You must design a separate retention/buffering/recovery mechanism tested under real outage conditions.

### Backend Has High Cost or Does Not Accept the Remote Write Protocol

The Agent depends on a remote-write-compatible receiver. If the backend only accepts OTLP, HTTP JSON, or requires specific tenant/header/protobuf versions, an appropriate gateway/collector converter or a different product is needed. **Prometheus Remote Write** is not just any HTTP POST.

### Decisions Should Not Be Based on RAM Alone

The Agent can save resources by not needing an index, query head, blocks, and rule engine; however, costs for scraping, service discovery, sample decoding, WAL, queues, network, and label caches **still exist**. If sources emit high-cardinality metrics, the Agent does not automatically turn them into fewer series. You must measure active series count, sample throughput, queue memory, and disk.

## 9. How Does the Agent WAL Differ from Server Mode TSDB WAL?

### Data Path in Server Mode

```text
scrape
  ↓
TSDB head + WAL
  ↓
index/chunks/blocks, retention
  ├─→ local PromQL / recording rules / alerting rules
  └─→ remote-write WAL reader / shards / remote receiver
```

### Data Path in Agent Mode

```text
scrape + discovery/relabeling
  ↓
Agent-optimized WAL (temporary durable queue)
  ↓
remote-write shards / HTTPS / receiver
  ↓
remote TSDB and query/rule/alerting stack
```

The Agent retains enough state to process series and send samples to external storage, but lacks **full TSDB blocks/index** for local PromQL. Once samples are sent successfully, the Agent can **release eligible WAL segments** according to truncation/retention policy rather than keeping them as queryable history.

### Understanding "No Local Storage" Correctly

| Statement | True or false? | Explanation |
| --- | --- | --- |
| Agent has no local historical queryable TSDB | True | Does not provide PromQL queries over scraped samples |
| Agent uses no disk | **False** | Needs a writable WAL/path and buffer capacity |
| A sample is deleted byte-for-byte immediately once sent | **Do not assert absolutely** | WAL is truncated/checkpointed per mechanism/version, not deleted sample-by-sample |
| Agent WAL is an unlimited backup | **False** | Subject to retention and truncation; risk of losing unsent samples |
| Agent uses `--storage.tsdb.path` | **False for Agent** | Uses the `--storage.agent.path` flag |
| Agent can restart and replay unsent WAL | Yes, within durability/version limits | Needs a durable volume and proper shutdown/restart |
| Agent can query forwarded history from WAL | **No** | Queries must go to the receiver/backend |

### Without a Persistent Volume

An Agent container using an ephemeral filesystem can lose its WAL when the Pod/container is recreated or deleted. Even when remote write usually succeeds, **there is always an unsent window**. In environments requiring delivery reliability, provision an appropriate volume for `--storage.agent.path`, monitor free disk and PVC pressure, and clearly define the storage lifecycle.

## 10. Important Agent Flags and Version Differences

In modern Prometheus releases, Agent-related flags include:

```text
--agent
--config.file=/etc/prometheus/prometheus.yml
--storage.agent.path=/prometheus
--storage.agent.wal-compression
--storage.agent.retention.min-time=5m
--storage.agent.retention.max-time=4h
--web.listen-address=0.0.0.0:9095
```

**This is a flag reference table, not a monolithic copy-paste run command:** retention parameters apply on versions that support them; paths/ports are choices for the lab.

| Flag | Function | Warning |
| --- | --- | --- |
| `--agent` | Run Prometheus in Agent mode | Verify the flag on the exact version |
| `--config.file` | Scrape/remote_write YAML file | Still requires a valid config |
| `--storage.agent.path` | Path for Agent WAL | Needs a writable disk/volume |
| `--storage.agent.wal-compression` | Compress WAL as supported by version | CPU/disk tradeoff |
| `--storage.agent.retention.min-time` | Minimum time before WAL data is eligible for truncation consideration | Not query retention |
| `--storage.agent.retention.max-time` | Maximum sample age before WAL may be forcibly deleted | Not a delivery success guarantee |
| `--web.listen-address` | Admin/metrics/targets HTTP endpoint | Open the right port/network policy |
| `--storage.remote.flush-deadline` | Wait limit for flushing on shutdown/reload | Does not guarantee draining entire backlog |

### A Common Pitfall: "The Agent Always Buffers Exactly Two Hours"

When Agent mode was introduced, older defaults/deployments mentioned **roughly a 2-hour buffer**, while current CLI flag documentation also describes **`--storage.agent.retention.min-time`** and **`--storage.agent.retention.max-time`** (in some recent versions defaulting to max **4h**). Do not rely on a number in an old blog post to write an SLA:

1. Run `prometheus --version` and inspect `prometheus --help` for your specific image.
2. Confirm the actually supported defaults of `--storage.agent.retention.*`.
3. Observe WAL truncation and recovery behavior on your actual version/traffic.
4. Accept that data loss will occur when a receiver outage exceeds the buffer **before** choosing Agent for networks with frequent long disconnects.

The max-age parameter describes **the age at which data may be deleted**, not a guarantee of retaining that exact number of hours regardless of disk full, corruption, container restarts, or backlog rate. Do not arbitrarily increase retention max-time to multiple days without calculating disk capacity and compatibility.

### Do Not Carry Server Mode Flags Over to Agent

Flags such as:

```text
--storage.tsdb.path
--storage.tsdb.retention.time
--query.max-concurrency
--query.timeout
```

are for **server/query mode** or have no meaning in Agent mode. In the lab, we only use `--storage.agent.path` to avoid mistakenly setting server TSDB block retention for the Agent WAL.

## 11. Rough Calculation of WAL Buffer Capacity Requirements

Suppose:

- Average ingest rate: **100,000 samples/second**.
- Continuous WAN outage: **30 minutes**.
- Each sample written to the WAL has an assumed average cost of **30 bytes** in a simplified scenario (merely an assumption for calculation, not an actual value guaranteed by Prometheus).

Samples generated:

\[
100{,}000 \times 1{,}800 = 180{,}000{,}000\ \text{samples}
\]

Corresponding data volume under the assumption:

\[
180{,}000{,}000 \times 30\ \text{bytes} \approx 5.4\ \text{GB}
\]

**This excludes** segment/checkpoint overhead, label metadata, WAL compression, filesystem, memory queues, and truncation timing factors. In real environments, you must measure **bytes/sample** for your workload and version.

### When the Receiver Recovers, How Long Does It Take to Drain?

Suppose an Agent continues collecting **100k samples/s**, while the receiver now accepts **160k samples/s** from that Agent. The useful backlog drain rate is:

\[
160{,}000 - 100{,}000 = 60{,}000\ \text{samples/s}
\]

With 180 million backlogged samples, ideal time:

\[
180{,}000{,}000 / 60{,}000 = 3{,}000\ \text{s} = 50\ \text{minutes}
\]

Total delay can be **longer than the network outage duration**; drain time must be accounted for. This is a simplified capacity model, excluding retries/tenant quotas, dynamic sharding, or series churn.

### Several Factors That Change the Result Significantly

- Bursts of new labels or service discovery churn increase WAL series records.
- Native histogram samples have a different footprint than float samples.
- Receiver rate-limits, network RTT, compression, and batch size.
- WAL segments/checkpoints and when data becomes eligible for truncation.
- Volume I/O, container memory throttling/CPU quota.
- Send ordering, per-series sample timestamps, and receiver duplicate/out-of-order policies.

Therefore, a 4-hour buffer does not mean a 30-minute backlog will always drain completely if receiver throughput **does not exceed** the rate of new data.

## 12. Remote Write in Agent: Destinations, Batches, Shards, and Retries

An example `prometheus.yml` focused on remote write:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: edge-eu-01
    replica: agent-a

scrape_configs:
  - job_name: node
    static_configs:
      - targets: ["node-exporter:9100"]

remote_write:
  - name: central
    url: https://metrics.example.invalid/api/v1/write
    remote_timeout: 30s
    queue_config:
      capacity: 10000
      max_shards: 4
      max_samples_per_send: 2000
      batch_send_deadline: 5s
```

The address `example.invalid` is a **placeholder** and does not work. The lab below uses a real receiver on the Compose network.

### Sequence

```text
scrape samples
   ↓
Agent WAL durable append
   ↓
Remote write reads WAL / series cache
   ↓
Queue shards assemble batches
   ↓
HTTP POST Remote Write protobuf/Snappy
   ↓
Receiver accepts / rejects
   ↓
Agent updates pending/success/retry/failure metrics
```

### Do Not Equate Retries with Data Loss

A receiver returning timeouts or HTTP 5xx can cause the Agent to retry, with backlog growing, yet **samples are not necessarily lost**. Conversely, invalid payload errors, wrong tokens, quotas, or duplicate/out-of-order errors may not recover via retries depending on HTTP status and configuration; and an aged-out WAL backlog can cause **loss of ability to send** even though scraping originally succeeded.

### Multiple Remote Destinations

```yaml
remote_write:
  - name: central-a
    url: https://a.example.invalid/api/v1/write
  - name: central-b
    url: https://b.example.invalid/api/v1/write
```

Each destination has its own queue/connection and can have its own write relabeling. Two destinations are not an atomic transaction: one may succeed while the other fails. If fan-out is used to improve resilience, you must measure **delivery and retention of each destination** and account for double ingestion/cost.

## 13. Scrape/Discovery/Relabeling Still Follow Prometheus Semantics

The Agent retains Prometheus discovery and scraping logic:

```text
Static/Kubernetes/File SD
      ↓
target_relabel_configs: select targets and labels
      ↓
GET /metrics and sample parser
      ↓
metric_relabel_configs: filter/modify samples before WAL
      ↓
Agent WAL
      ↓
external_labels + write_relabel_configs
      ↓
remote-write queues
```

### Target Relabel and Metric Relabel Are Different

`relabel_configs` in a `scrape_config` processes **target labels**, can rewrite `__address__`, `job`, `instance`, and decides whether a target is scraped. `metric_relabel_configs` processes **metric samples** after scraping and before ingestion; a metric dropped here **is not in the Agent WAL**.

`write_relabel_configs` applies **after adding external labels** on the send path to **a specific remote-write destination**. A metric dropped here may already exist in the Agent WAL, but **is not sent to that destination**. This is a key distinction when investigating "Agent scrape is UP but the metric is missing at the backend."

### Avoid Relabeling Two Identities into One

If two independent targets are relabeled to the same:

```text
http_requests_total{job="checkout",instance="shared"}
```

the backend may see interleaved samples, duplicate/out-of-order errors, or incorrect throughput. The Agent does not fix sample identity automatically. Preserve enough `cluster`/`namespace`/`instance`/`replica` labels per topology to avoid collisions and enable valid backend deduplication.

## 14. External Labels, HA, and the Risk of Double Counting

`external_labels` adds source context when time series are sent to a remote system. For example:

```yaml
global:
  external_labels:
    cluster: prod-vn-01
    environment: production
    replica: agent-a
```

If the Agent scrapes:

```text
http_requests_total{job="checkout",instance="10.0.0.12:8080",code="200"}
```

the receiver can receive a series with added `cluster="prod-vn-01"`, `environment="production"`, `replica="agent-a"`. These are **labels sent out remotely**, not local query labels on the Agent because the Agent **has no PromQL query engine**.

### Two Agents Scraping the Same Application

Two HA Agents A/B scraping the same job:

```text
agent-a ── remote_write ──┐
                         ├──> central backend
agent-b ── remote_write ──┘
```

If both produce equivalent business metrics with different `replica` labels, the backend may store **two series**. When querying:

```promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

and the backend **has no deduplication**, the result can be **double-counted**. If you try dropping `replica` before sending to "force merging," the two sources can write samples with different timestamps to the same identity, causing data collisions/OOO. You must choose one of the verified strategies:

1. The backend supports HA deduplication by `cluster/replica` and follows the proper conventions.
2. Only one Agent is responsible for scraping each target (sharding/partitioning) where appropriate.
3. Query each replica separately/compare data when debugging, rather than summing both as business volume.

**Agent mode does not perform HA deduplication itself**, nor does it run distributed leader election to pick a single writer.

### External Label Colliding with a Metric Label

If an exporter already emits `cluster="sandbox"` while the global external label is `cluster="production"`, do not treat external labels as an "unconditional overwrite." Standardize a single source of truth for the cluster label, verify precedence, and verify the final label set at the receiver. If staging gets labeled as production, alerting rules and SLOs can misfire on scope.

## 15. Cardinality Limits, Sensitive Data, and Remote Write Cost

The Agent consumes fewer resources than a full server on some workloads, but sample throughput and series churn can still overload the WAL/queues/backend.

### Example of a Bad Design

```text
http_requests_total{
  user_id="123456",
  request_id="abc-9876",
  path="/orders/873920/item/555"
}
```

Changing `request_id` on every request can continuously create **new series**, increasing:

- Series/label records in the Agent WAL.
- Memory for the remote-write series cache/queues.
- Network bytes and request count.
- Index/retention cost at the backend.
- PromQL, dashboard costs, and risk of queries returning too many series.

### Replace with Bounded Dimensions

```text
http_requests_total{
  method="GET",
  route="/orders/{order_id}/item/{item_id}",
  status_class="2xx",
  service="checkout"
}
```

Keep dimensions needed for analysis that have **finite values**. If per-request tracing is needed, use **logs/traces/exemplars** with their own policies, rather than creating unbounded metric labels.

### Why Write Relabeling Alone Is Not Optimal

`write_relabel_configs` filters after the Agent has already scraped and written to the WAL in Prometheus's pipeline. It can reduce traffic and storage at the backend, but **does not eliminate prior scraping/parsing cost**. If a metric is extremely expensive and does not need to go to any destination, consider fixing instrumentation, scrape sample limits, metric relabeling, or scrape job scope before ingestion.

### Useful Scrape Limits

Depending on the version, Prometheus scrape config provides settings such as `sample_limit`, `label_limit`, `label_name_length_limit`, `label_value_length_limit`, and `body_size_limit`. These limits prevent a target from sending uncontrolled volumes, but **can cause the entire scrape to fail** when exceeded; monitor target health and rejection reasons. Do not set arbitrary limits that silently drop critical metrics.

## 16. Security and Network Isolation with Agent

An advantageous property of Agent is internal scraping with outbound-only connections to the remote receiver. However, remote write often carries **sensitive infrastructure labels**, and the Agent exposes diagnostic APIs on an internal port.

### Minimum Measures

1. **Scrape targets:** appropriate auth/TLS for endpoints with internal data; protect service discovery credentials (e.g., Kubernetes tokens).
2. **Receiver:** use HTTPS/mTLS/authorization over untrusted networks; apply tenant isolation and ingest quotas.
3. **Agent web UI:** do not expose publicly unless necessary; `/metrics` and target/config endpoints can leak operational details.
4. **Credentials:** use secret files/workload identity; never hard-code bearer tokens in Git, URLs, or logs.
5. **Agent WAL:** provision a volume with appropriate write permissions, do not share a volume across multiple Agent processes, and protect on-disk data per policy.
6. **Network policy:** allow traffic from the Agent to exporters/receiver on exact endpoints; restrict external inbound traffic.
7. **Logs:** mask auth headers and sensitive labels when verbose/debug logging is enabled.
8. **Query backend:** enforce all query, alert, and Grafana authentication/authorization centrally; do not rely on the Agent to block queries.

### Example Remote-Write Bearer Token Configuration via File

```yaml
remote_write:
  - name: central
    url: https://metrics.example.invalid/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /run/secrets/remote-write-token
    tls_config:
      ca_file: /etc/ssl/certs/ca-certificates.crt
```

This is a fragment for an environment with **real secret files and CAs**, and cannot run automatically in the lab unless mounted properly. Never put plain-text tokens in `credentials` in public examples. In the Docker Compose lab below, the receiver runs HTTP **only on the Compose network**, with host ports bound to loopback—not suitable for Internet production.

## 17. Choosing Where to Run the Agent and Where to Run the Rule Engine

### Small Model: One Agent per Site

```text
Site A: Exporters -> Agent A ----\
                                  \
Site B: Exporters -> Agent B ------> Central metrics backend -> Grafana/Rules
                                  /
Site C: Exporters -> Agent C ----/
```

**Pros:** scrapes over local networks, remote backend receives data from multiple sites, no full server/TSDB index needed at each site. **Cons:** relies on network/remote write for alerting; prolonged backend or link loss can cause delayed alerts/data loss.

### Hybrid Model: Agent + Local Full Server

In some critical clusters, you can run a **local server** for essential alerts and an **Agent** for forwarding other telemetry. However, having both scrape the same targets increases exporter load and risks duplicate delivery if both remote-write the same data. Use only when roles, labels, recording/alerting scope, and query ownership are clearly separated.

### Full Server + Remote Write Model

If local PromQL, dashboards, and rules are still needed, a **full Prometheus server with `remote_write`** may fit better than Agent. The cost is operating TSDB, blocks/retention, the query engine, and local resources. Neither option is "universally better"; base the decision on alert availability when the WAN goes down.

### Agent Does Not Have to Be Installed on Every Application

The Agent supports service discovery and scrapes multiple exporters. One Agent can serve many targets within an appropriate network/permission scope. Running an Agent per Pod can create excessive replicas/queues/WALs and increase operational overhead; decide topology based on sample volume, tenant isolation, availability, and CPU/memory budget.

## 18. Target Lab: Agent → Receiver, No Local Querying

The lab consists of **three containers**:

```text
   Python DEMO EXPORTER
     /metrics :8000
          |
          | scrape every 5s
          v
   PROMETHEUS AGENT
     --agent
     WAL at /prometheus
     HTTP diagnostics :9095
          |
          | remote_write protobuf batches
          v
   PROMETHEUS RECEIVER (server mode)
     --web.enable-remote-write-receiver
     local TSDB at /prometheus (own volume)
     /api/v1/query :9090
          |
          v
   curl / Prometheus UI / Grafana
```

### What the Lab Must Prove

1. The Agent **scrapes** the exporter itself and reports **target status**.
2. The Agent has `/metrics` for viewing operational counters, but **cannot directly query** scraped exporter samples via PromQL.
3. The receiver **does not scrape the exporter** and only receives `demo_agent_*` via remote write.
4. The receiver has a full TSDB/query engine: able to query Counters/Gauges and run `rate`.
5. The Agent WAL is mounted on its **own volume**; the receiver uses a different TSDB volume.
6. When the receiver stops briefly, the Agent keeps scraping, queue backlog/retries can rise; when the receiver recovers, data can resume sending.
7. Do not expect the Agent to have recording/alerting rules; if alerts are needed, configure them at the receiver/central ruler.

### Lab Limitations

All `compose.yaml`, `agent.yml`, `receiver.yml`, and `exporter.py` files in the hands-on section are **files learners create themselves in their lab directory**; the Worker only writes to the assigned Markdown lesson. The lab has no auth/TLS and does not provide production HA, RBAC, backups, replication, or long-term storage SLAs.

## 19. Preparing the Lab Directory and Tools

Requirements:

- Docker Engine/Desktop with **Docker Compose V2**.
- Two free host ports: **9090** (receiver) and **9095** (Agent diagnostics).
- A Bash/zsh or equivalent terminal environment; the `mkdir -p` and `curl` shell commands below are for POSIX.
- Sufficient disk space for **two independent named volumes**.
- Do not connect to a production remote-write receiver; use synthetic data only inside the Compose network.

Create the structure:

```bash
mkdir -p prometheus-agent-lab/config
mkdir -p prometheus-agent-lab/exporter
cd prometheus-agent-lab
```

```text
prometheus-agent-lab/
├── compose.yaml
├── config/
│   ├── agent.yml
│   └── receiver.yml
└── exporter/
    └── exporter.py
```

On PowerShell, create the equivalent directories using `New-Item -ItemType Directory` or File Explorer. Subsequent Docker Compose commands do not require Python on the host, because Python runs inside the exporter container.

### Choosing Lab Versions

Example image tags:

```text
prom/prometheus:v3.5.0
python:3.12-alpine
```

These are **pinned versions for the lesson**, not guaranteed to be latest or supported with security patches forever. Check release notes, image digests, CPU architecture, and image scanning policies before deploying outside the lab.

## 20. Creating a Synthetic Python Metrics Exporter

Create `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

STARTED = monotonic()


def metrics_payload():
    elapsed = max(0, int(monotonic() - STARTED))

    rows = [
        "# HELP demo_agent_requests_total Synthetic HTTP requests.",
        "# TYPE demo_agent_requests_total counter",
        (
            'demo_agent_requests_total{service="checkout",method="GET"} '
            + str(7 * elapsed)
        ),
        (
            'demo_agent_requests_total{service="checkout",method="POST"} '
            + str(2 * elapsed)
        ),
        "# HELP demo_agent_temperature_celsius Synthetic room temperature.",
        "# TYPE demo_agent_temperature_celsius gauge",
        (
            'demo_agent_temperature_celsius{sensor="room-a"} '
            + str(25 + (elapsed // 30) % 3)
        ),
    ]
    return ("\n".join(rows) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is available")
            return
        body = metrics_payload()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Why Use Counter and Gauge?

| Metric | Type | Expected behavior |
| --- | --- | --- |
| `demo_agent_requests_total{method="GET"}` | Counter | Increases by approximately 7 requests/s |
| `demo_agent_requests_total{method="POST"}` | Counter | Increases by approximately 2 requests/s |
| `demo_agent_temperature_celsius{sensor="room-a"}` | Gauge | Fluctuates between 25–27 °C roughly every 30 seconds |

Once the receiver has collected at least two samples, PromQL on the receiver:

```promql
sum by (method) (
  rate(demo_agent_requests_total[1m])
)
```

can return values near **7** and **2**; if just started without two raw samples in the window, `rate` may return no data yet.

### Do Not Assume Scraped Samples Are Returned When Calling the Agent's API

The exporter application **only exposes `/metrics`**. The Agent scrapes and stores them in the WAL for sending. If you call `/metrics` on the Agent, you see **Prometheus Agent self metrics**, not a dump of scraped `demo_agent_requests_total`. To inspect the demo metrics, query the receiver.

## 21. Creating `agent.yml`: Scrape Exporter and Remote Write

Contents of `config/agent.yml`:

```yaml
global:
  scrape_interval: 5s
  scrape_timeout: 3s
  external_labels:
    cluster: agent-course
    replica: agent-a

scrape_configs:
  - job_name: demo-app
    metrics_path: /metrics
    static_configs:
      - targets: ["demo-exporter:8000"]

remote_write:
  - name: lab-receiver
    url: http://receiver:9090/api/v1/write
    remote_timeout: 10s
    queue_config:
      max_shards: 2
      capacity: 10000
      max_samples_per_send: 1000
      batch_send_deadline: 5s
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_agent_requests_total|demo_agent_temperature_celsius'
        action: keep
```

### Why Is There No `rule_files`?

The Agent does not evaluate recording/alerting rules. If you add a rule file with a `rate` expression into the Agent config, it will **not achieve the goal of generating recorded series**; on some versions the config may be rejected/disallowed in this mode. Rules must live on a server/query backend with a rule engine.

### Why Is There No `remote_read`?

The Agent has no PromQL query engine to query local/remote data. Remote read does not turn the Agent into a Prometheus query frontend. To query long-term data, use a backend Query API or a separate server mode instance.

### Why Keep Only Two Demo Metrics During Remote Write?

The `write_relabel_configs` rule makes the receiver receive exactly `demo_agent_requests_total` and `demo_agent_temperature_celsius`. The send path **does not** forward other metrics like `up` or the Agent's self-monitoring metrics. In the lab, the receiver will **scrape the Agent's self metrics directly** via a separate job, allowing us to observe queue/delivery without mixing them with remote-written demo samples.

### Cluster/Replica Configuration

`external_labels` adds context to remotely sent data, so at the receiver:

```promql
demo_agent_requests_total{cluster="agent-course",replica="agent-a"}
```

can match, whereas attempting that same query directly on the Agent will **not work** because the Agent does not support local PromQL.

## 22. Creating `receiver.yml`: Server Mode Storing and Querying

Contents of `config/receiver.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: receiver-self
    static_configs:
      - targets: ["receiver:9090"]

  - job_name: agent-health
    scrape_interval: 10s
    static_configs:
      - targets: ["agent:9095"]
```

Key points:

- The receiver **does not scrape** `demo-exporter:8000`.
- The receiver scrapes **itself** and the **Agent's `/metrics`** to monitor pipeline health.
- `demo_agent_*` samples arrive only via `remote_write` from the Agent.
- The receiver has a **full TSDB**, so it can run PromQL as well as recording and alerting rules if configured later.

### Remote Write Receiver Must Be Enabled

A Prometheus server acting as a receiver in the lab must be started with:

```text
--web.enable-remote-write-receiver
```

This flag enables the `POST /api/v1/write` endpoint. **Do not use `--web.enable-admin-api`** or `--web.enable-lifecycle` instead, and never expose an unauthenticated receiver to the Internet. Run it in proper server mode with `--storage.tsdb.path`, without adding `--agent` to the receiver.

## 23. Docker Compose: Agent and Receiver Have Separate Volumes

Create `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  receiver:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/receiver.yml:/etc/prometheus/prometheus.yml:ro
      - receiver-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
      - --web.enable-remote-write-receiver

  agent:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9095:9095"
    volumes:
      - ./config/agent.yml:/etc/prometheus/prometheus.yml:ro
      - agent-data:/prometheus
    command:
      - --agent
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.agent.path=/prometheus
      - --web.listen-address=0.0.0.0:9095
    depends_on:
      - demo-exporter
      - receiver

volumes:
  agent-data:
  receiver-data:
```

### Why Use `/prometheus` in Both Containers?

These are two **different Docker named volumes**: `agent-data` and `receiver-data`. Each container has the internal path `/prometheus`, but mounted to separate volumes. In the **Agent container**, that path is specified via `--storage.agent.path` for the Agent WAL; in the **Receiver container**, that path is specified via `--storage.tsdb.path` for the full TSDB.

**Never mount the same writable TSDB/WAL volume to two Prometheus processes** to "share data" or save disk. Doing so can cause lock conflicts or storage corruption.

### Ports and Roles

| Component | Host address | Container address | Content |
| --- | --- | --- | --- |
| Agent | `127.0.0.1:9095` | `agent:9095` | Metrics, targets, diagnostics |
| Receiver | `127.0.0.1:9090` | `receiver:9090` | PromQL API, TSDB, remote-write endpoint |
| Demo exporter | Not published | `demo-exporter:8000` | Exposition `/metrics` |

**Do not send remote write to `127.0.0.1:9090` from inside the Agent container.** Inside it, `127.0.0.1` is the Agent container itself, not the host. The URL must be `http://receiver:9090/api/v1/write` via Compose DNS.

### Health/Startup Ordering

`depends_on` only orders container creation; **it does not guarantee the Receiver is ready** before the Agent attempts remote write. The Agent will have to handle retries if the receiver starts slowly. This is also a realistic scenario to monitor.

## 24. Validating Configs and Starting the Lab

From the `prometheus-agent-lab` directory:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool agent \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool receiver \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
```

`promtool check config` verifies structure and supported parameters, but **does not** prove the remote receiver is reachable or that scraping/querying succeeds. If promtool errors, read the message and compare the schema with the **image version**; do not remove required config keys just to "make it run."

### Checking Actual Command-Line Flags

When you need to verify Agent flags:

```bash
docker compose run --rm --no-deps \
  --entrypoint=/bin/prometheus agent \
  --help
```

Look for `--agent`, `--storage.agent.path`, and the `--storage.agent.retention.*` flags supported by the image. Do not assume a blog using Prometheus 2.x has identical flags to Prometheus 3.x.

### Checking Readiness of Both Components

```bash
curl -fsS 'http://127.0.0.1:9095/-/ready'
curl -fsS 'http://127.0.0.1:9090/-/ready'
```

The receiver can become ready before the first remote-write batches arrive. Therefore, `/-/ready` only proves the service is ready **according to the health endpoint**, not that full data is already present.

### Viewing Startup Logs

```bash
docker compose logs --tail=80 agent
docker compose logs --tail=80 receiver
docker compose logs --tail=80 demo-exporter
```

If the Agent reports WAL write errors, check the volume and file permissions at `--storage.agent.path`. If the Agent reports remote write errors, check the URL, receiver flag, and network before changing queue sizes.

## 25. Experiment 1: Agent Has Target Status but No Local Querying

Open the Agent UI/diagnostics:

```text
http://127.0.0.1:9095
```

Depending on version, the UI displays Targets, Service Discovery, Configuration, and build information, but **has no full expression browser/query mode**. In the lab, the `job="demo-app"` target should transition to **UP** once the exporter HTTP server is ready.

### Targets API Endpoint

```bash
curl -fsS 'http://127.0.0.1:9095/api/v1/targets'
```

If this endpoint is present in the running Agent version, the response helps inspect target `demo-exporter:8000`, scrape URL, last scrape, health/error, and labels. If a version changes the exposed UI/API, use the Targets page and logs to verify rather than assuming endpoints are forever immutable.

### Inspecting Agent Self Metrics

```bash
curl -fsS 'http://127.0.0.1:9095/metrics'
```

You will see metric families about the Agent itself and the scrape/remote write paths, **not query results** for `demo_agent_requests_total`. Do not call `/metrics?query=...` expecting the PromQL engine to filter data for you.

### Trying a PromQL Query in the Wrong Place

```bash
curl -sS -iG \
  --data-urlencode 'query=demo_agent_requests_total' \
  'http://127.0.0.1:9095/api/v1/query'
```

Expect **not to receive a valid PromQL result from the Agent** because local querying is disabled. The exact HTTP status/error body depends on the version; in this scenario, **a query endpoint error does not mean the Agent is broken**.

### Checking the Right Layers After Getting a Query Error

1. Is the Agent target `demo-app` UP?
2. Do Agent self metrics `prometheus_remote_storage_*` show sending progressing?
3. Is the receiver receiving samples?
4. Do PromQL queries work on the **receiver**?

This is the proper verification sequence for a forwarding-only architecture.

## 26. Experiment 2: Querying on the Receiver

Open:

```text
http://127.0.0.1:9090
```

Once the receiver has received remote writes, run:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_agent_temperature_celsius{cluster="agent-course"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect a vector containing one series with labels:

```text
__name__="demo_agent_temperature_celsius"
cluster="agent-course"
replica="agent-a"
job="demo-app"
instance="demo-exporter:8000"
sensor="room-a"
```

The Gauge value fluctuates between 25–27 °C. If no sample is present yet, check the scrape target and remote-write pending/success before changing selectors. This data **was not scraped from the exporter by the receiver**, because the receiver config has no `demo-exporter:8000` target.

### Querying Raw Counters

```bash
curl -fsSG \
  --data-urlencode 'query=demo_agent_requests_total{cluster="agent-course"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect **two series** for GET/POST with Counter values increasing over time.

### Querying Counter Rates with PromQL

```bash
curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_agent_requests_total{cluster="agent-course"}[1m]))' \
  'http://127.0.0.1:9090/api/v1/query'
```

Once enough samples exist in the range, expect rates near **7** and **2** requests/s. Actual values may differ slightly due to scrape timing, Counter resets, or extrapolation. Note that the rate is computed by the **Prometheus receiver/query engine**, **not the Agent**.

### Two Cases Where Query Succeeds with `result=[]`

1. The receiver has not yet received enough samples due to remote-write queue or recent receiver startup.
2. `rate(metric[1m])` does not yet have at least two samples or samples are missing.

`data.result=[]` with HTTP status 200 and `status="success"` does not automatically mean the Agent config is wrong. Query the raw metric before using `rate`.

## 27. Experiment 3: Verifying Data Ownership and External Labels

To prove the receiver is where data is stored, compare:

| Place | Action | Expectation |
| --- | --- | --- |
| Agent `:9095` | Targets API/UI | Sees `demo-app` UP |
| Agent `:9095` | `/metrics` | Self-monitoring metrics |
| Agent `:9095` | `/api/v1/query?query=...` | Does not return valid local PromQL |
| Receiver `:9090` | `/api/v1/query?query=demo_agent_...` | Remote-written demo samples |
| Receiver `:9090` | `up{job="agent-health"}` | Agent's self-scrape health |
| Receiver `:9090` | `up{job="demo-app"}` | Usually **no series** due to write relabel filter |

### Why Can `up{job="demo-app"}` Be Empty at the Receiver?

With the lab's `agent.yml`, `write_relabel_configs` keeps only the two metric names `demo_agent_requests_total` and `demo_agent_temperature_celsius`. `up` exists in the Agent's scrape pipeline per Prometheus semantics, but is filtered out **before remote write**, so the receiver does not have `up{job="demo-app"}`.

The absence of the exporter's `up` at the receiver **does not prove the exporter is DOWN**. To monitor scrape health from the backend, choose one of two options:

1. **Add `up` to the write relabel allowlist** for relevant jobs (be careful if distinguishing internal jobs).
2. Read target status via Agent diagnostics and/or forward a dedicated set of scrape health metrics to the backend.

### Adding `up` to Remote Write When Needed

Example regex update on the Agent:

```yaml
write_relabel_configs:
  - source_labels: [__name__]
    regex: 'demo_agent_requests_total|demo_agent_temperature_celsius|up'
    action: keep
```

After the new configuration is loaded, the receiver can also receive `up{job="demo-app"}`. **This is only a fragment**; do not modify `agent.yml` on the host automatically in the lesson. If there are many jobs, evaluate the impact of forwarding all `up` series to the backend.

### Distinguishing Exporter `up` from Agent `up`

On the lab receiver:

```promql
up{job="agent-health"}
```

is generated **by the receiver scraping Agent diagnostics**, unrelated directly to the `demo-app` exporter. The Agent can be UP while the exporter is DOWN, or the exporter can be scraped UP by the Agent while remote write fails to deliver data. You must monitor **Agent availability, scrape target health, and remote-write delivery**.

## 28. Experiment 4: Simulating a Brief Receiver Disconnect

**Run only in the lab**; never perform on a production receiver. Before testing, confirm both Agent and Receiver are running stably and have demo metrics:

```bash
docker compose ps
```

Stop the receiver:

```bash
docker compose stop receiver
```

While the receiver is stopped, the Agent can still **scrape the exporter**, write samples to the **Agent WAL**, and attempt remote write. Check:

```bash
curl -fsS 'http://127.0.0.1:9095/-/ready'
curl -fsS 'http://127.0.0.1:9095/metrics'
docker compose logs --tail=80 agent
```

Expect Agent diagnostics to remain reachable if the Agent process is healthy; remote-write retries/backlog may increase. However, **do not query the Demo Counter on the Agent**, as it has no local query engine.

Restore the receiver after a short test interval:

```bash
docker compose start receiver
docker compose ps
```

Wait for batches to be sent, then query the receiver:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_agent_requests_total{cluster="agent-course"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

### What Is and Is Not Proven?

Proven at lab level:

- The Agent can continue scraping and maintaining a **temporary WAL buffer** while the remote is unavailable.
- The remote-write queue retries and can forward the backlog after the receiver recovers.
- Querying at the receiver shows samples once data arrives.

**Not proven**:

- All multi-hour outages preserve every sample.
- The Agent achieves an exactly-once delivery SLA.
- The receiver provides HA/replication/tenant isolation.
- Actual production alert latency.

If testing long outages, design dedicated tests with disk monitoring, WAL retention, generated sample counts, and received sample counts. Never run against production TSDBs or links.

## 29. Metrics for Monitoring the Agent

The Agent exposes `/metrics` for itself, and the lab receiver has the `agent-health` job scraping that endpoint. Therefore, you can run PromQL **on the receiver** to inspect Agent telemetry.

### Scrape Status and Errors

```promql
up{job="agent-health"}
```

```promql
scrape_samples_scraped{job="agent-health"}
```

These two metrics are **generated by the receiver when scraping Agent diagnostics**, not from the Agent ingesting demo metrics. `up=1` shows the receiver can reach the Agent; it does not mean the Agent can send data to the receiver via remote write.

### Remote Write Pending

```promql
prometheus_remote_storage_samples_pending{job="agent-health"}
```

When the receiver is stopped, you **cannot use the down receiver to query this metric**. Instead inspect `http://127.0.0.1:9095/metrics` via curl or Agent logs. Once the receiver restarts, self-monitoring metrics resume being scraped and queried on the receiver.

### Throughput and Send Errors

```promql
rate(prometheus_remote_storage_samples_in_total{job="agent-health"}[5m])
```

```promql
rate(prometheus_remote_storage_succeeded_samples_total{job="agent-health"}[5m])
```

```promql
rate(prometheus_remote_storage_samples_retried_total{job="agent-health"}[5m])
```

```promql
rate(prometheus_remote_storage_samples_failed_total{job="agent-health"}[5m])
```

Exact metric names and labels can change across Prometheus versions. `samples_pending` is the backlog size, `samples_retried_total` tracks retry attempts, and `samples_failed_total` typically counts **failed samples per client semantics**, not necessarily every retry attempt or every permanently lost sample. Inspect raw metrics before applying aggregations.

### Freshness and Age of Successfully Sent Samples

In versions that expose:

```promql
prometheus_remote_storage_highest_timestamp_in_seconds
```

you can reference:

```promql
time() - prometheus_remote_storage_highest_timestamp_in_seconds
```

This is the delta between query wall-clock time and the highest timestamp recorded as sent by the remote write client, **not an end-to-end durability SLA**. If the exporter is legitimately silent, the metric is uninitialized, or clocks are skewed, the expression may not reflect expected freshness. When self-monitoring the Agent, prefer combining client metrics **and** verifying the backend actually has new samples.

## 30. Where Should Recording and Alerting Rules Be Placed?

The Agent **has no rule evaluation engine**. Therefore, any expression like:

```promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

is placed on the **Prometheus receiver server**, a **ruler/query backend**, or an equivalent monitoring system—never in `agent.yml`.

### Example Central Recording Rule

If the remote backend receives Counter `demo_agent_requests_total`, a rule file **for the receiver** could be:

```yaml
groups:
  - name: agent-demo-rules
    interval: 30s
    rules:
      - record: service:demo_agent_requests:rate1m
        expr: |
          sum by (cluster, service) (
            rate(demo_agent_requests_total[1m])
          )
```

To enable the rule in the lab, learners must create an additional YAML file, mount it into the receiver, declare `rule_files`, and run `promtool check rules`/reload. **Do not** assume the snippet above is an existing file or running in the default lab.

### Example Alerting Rule on the Receiver

```yaml
groups:
  - name: agent-demo-alerts
    interval: 30s
    rules:
      - alert: DemoAgentRequestRateHigh
        expr: |
          sum by (cluster, service) (
            rate(demo_agent_requests_total[1m])
          ) > 100
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Request rate exceeded illustrative threshold"
```

The threshold `> 100` req/s **is not a production threshold** and in the current lab will likely never fire, because rates are around 9 req/s. To test state transitions, design a lab-appropriate threshold, verify `for`, and write unit tests with `promtool test rules`.

### Alertmanager Does Not Replace the Ruler

Alertmanager receives, groups, routes, and silences alerts **already generated by a rule engine**. Simply standing up Alertmanager next to an Agent **does not** give the Agent the ability to evaluate PromQL alerts. You need a central Prometheus server/ruler to evaluate conditions.

### Do Not Mistake Missing Data for Zero

When the Agent cannot send samples due to a receiver outage, on the receiver:

```promql
rate(demo_agent_requests_total[5m])
```

may gradually lose series or go stale, rather than returning 0. An alert `rate(...) > threshold` can disappear even while the application is failing. To observe lost metric sources, design **pipeline health, expected target inventory, data freshness, and absence** signals suited to your needs.

### Monitoring the Agent When the Receiver Is Also Down

In the lab, the receiver scrapes the Agent's self-metrics. However, if the receiver is **down**, that monitoring pipeline also pauses temporarily. In production, an **out-of-band** monitoring path (such as platform infrastructure monitors, logs/heartbeats/blackbox probes, or a secondary monitoring plane) detects Agent/remote receiver issues without relying completely on the failing data path.

## 31. Migrating from Prometheus Server Mode to Agent Mode

Switching server mode to Agent mode **is not just flipping one flag** while keeping all operational expectations unchanged.

### Pre-Migration Preflight

1. List all dashboards/Grafana data sources querying the **local Prometheus API**.
2. List recording rules and alerting rules running locally; identify where they will run after migration.
3. Check whether users need local PromQL when the network/receiver fails.
4. Verify the remote backend supports the wire protocol, native histograms/exemplars/metadata in use.
5. Verify `cluster`/`replica`/`instance` labels and the HA dedup mechanism.
6. Size Agent WAL capacity for expected outage durations and post-recovery drain throughput.
7. Define receiver retention and verify historical query capabilities.
8. Select the version-appropriate mode/flag; never point `--storage.tsdb.path` to the Agent.
9. Provide an observation path for the Agent pipeline independent of the receiver when needed.
10. Prepare a rollback plan that does not touch local data that still needs to be preserved.

### Do Not "Migrate Old Data" by Changing Storage Paths

Old server TSDB blocks **are not automatically imported** into the Agent WAL, and the Agent does not backfill those blocks to the receiver. If historical data matters, preserve/back up the server TSDB and design a separate **migration/backfill/remote backend import** before retiring the local server.

### Avoid Double Scraping During Parallel Runs

During a canary phase, the old server and new Agent may scrape the same exporter simultaneously. This increases exporter load; if both remote-write to the same backend, you must use labels/dedup and query controls to avoid **doubling metrics**. Isolating a test tenant/cluster or running only a canary subset of targets reduces risk.

### Verifying Parity

Once the new Agent is running:

| Criterion | Check |
| --- | --- |
| Discovery | Are the expected target sets present? |
| Scrape | Are target health and samples scraped equivalent? |
| Labels | Do labelsets at the receiver have complete cluster/instance/replica? |
| Metric coverage | Are critical series present at the receiver after filters? |
| Freshness | Is the latest sample timestamp keeping up? |
| Failure | Is a brief receiver outage buffered and flushed? |
| Alerts/rules | Running on central ruler with unit tests? |
| Dashboards | Grafana switched data source to the right backend? |
| Resources | Agent and receiver CPU/RAM/disk within budget? |
| Rollback | Can you revert to server mode per the change plan? |

Do not accept "Agent process UP" as proof of a successful migration if critical metrics were dropped by `write_relabel_configs` or the backend lacks alert rules.

## 32. Agent Mode in Kubernetes and Multi-Cluster Systems

A common topology:

```text
Kubernetes cluster A
  Agent A: kube SD + node/pod/service monitors
    └── remote_write → central receiver

Kubernetes cluster B
  Agent B: kube SD + cluster B targets
    └── remote_write → central receiver
```

### Issues Requiring Decisions

**Discovery and RBAC:** Kubernetes SD needs a ServiceAccount/permissions to list/watch Pods/Services/Endpoints/EndpointSlices/Nodes per job. The Agent does not "skip RBAC" just because it does not run PromQL. Use least privilege to avoid credential exposure.

**Scrape partitioning:** Does one Agent scrape all targets, or shard by namespace/tenant/node? If multiple Agent replicas scrape the same targets, duplicate data and HA dedup must be controlled.

**Pod lifecycle:** When an Agent Pod restarts, WAL data persists only if storage is configured properly. `emptyDir` has a different lifecycle from a PVC; node drain/eviction can lose buffered samples. Choose based on RPO and budget.

**External labels:** Always distinguish `cluster` and multi-tenancy dimensions; never merge labels across clusters into a single series. The backend may attach separate tenant labels/headers; a clear contract is required.

**Limits:** CPU/memory/PVC quotas, WAL disk growth, throttling, remote-write send bandwidth, and cardinality. Set requests/limits based on real measurements, not blindly copied templates.

**Networking:** The Agent must reach exporters inside the cluster and the remote-write receiver via egress policy. NetworkPolicies, service mesh, TLS certs, proxies, and DNS can cause queues to grow.

**Observability of observability:** When the WAN/central backend is down, the local platform needs a way to signal connectivity loss without depending solely on metrics traveling over the failed link.

### Key Security Practices

Do not bind Agent diagnostics `0.0.0.0` to the Internet without authentication; do not mount the Docker socket or Kubernetes admin credentials solely for service discovery. Use least-privilege RBAC, namespace restrictions, secure secret injection, and network policies.

### Prometheus Operator and Agent Resources

Operator/Helm-based deployments can provide resources/features to run Agent mode, but **CRD fields and flags do not necessarily match a manual `prometheus.yml` file**. Before applying, inspect the Operator/Chart version, resource constraints, and how it generates configs. This lesson demonstrates the **Prometheus binary/Compose** to establish core concepts; do not assume Operator YAML manifests work across all versions.

## 33. Identifying When Agent Is Healthy and Receiver Is Healthy, Yet Telemetry Is Missing

A pipeline monitoring system needs to inspect **three independent layers**:

### Layer A — Network and Scrape

Does the Agent have the target in discovery? Are scrapes succeeding? Is data being dropped by `sample_limit` or `metric_relabel_configs`?

### Layer B — WAL and Remote Write

Are samples entering the WAL? Is queue `samples_pending` growing? How are succeeded/failed/retried counters behaving? What about HTTP 4xx/5xx, backoff, and bandwidth? Are Agents writing to a writable volume?

### Layer C — Receiver and PromQL

Is the receiver ingesting from remote write? Are there rejected samples or quota/tenant issues? Is data queryable at the backend with the expected labels/time range? Are Grafana/rules pointing to the right backend?

### Layer Triage Table

| Symptom | Layer to inspect first |
| --- | --- |
| Exporter `/metrics` unreachable from Agent | A — network/scrape |
| Agent target DOWN | A — endpoint/credentials/discovery |
| Agent target UP but receiver missing metric | B — write relabel/queue/receiver |
| Agent `/-/ready` OK but pending growing | B — outbound remote write |
| Receiver returns HTTP 401/403 | B/C — auth/tenant |
| Receiver returns 400 due to label/timestamp | B/C — payload identity/ordering |
| Receiver has metric but Grafana does not show it | C — data source/query labels/time |
| Receiver has metric but alerts are silent | C — rule placement/health/no-data |
| Agent `/api/v1/query` errors | **By design** if querying is disabled |
| Receiver down, Agent `/metrics` still UP | B/C — remote path down, Agent scraping may still work |
| Lag grows after receiver restart | B — backlog drain capacity |
| Count doubles after HA rollout | A/C — duplicate scrape / backend dedup |

### Never Rely on a Single Signal

`up{job="agent-health"}==1` means the receiver can scrape Agent diagnostics. It does **not** prove target `demo-app` is UP, nor does it prove the receiver has all samples from the Agent's jobs. Similarly, `remote_storage_samples_pending==0` could mean no new samples, uninitialized metric, filters dropping everything, or broken observation. Conclusions require combining all three layers.

## 34. Incident Runbook for Agent Mode

### Symptom and Investigation Table

| Symptom | Possible cause | Priority check |
| --- | --- | --- |
| Agent container restarts repeatedly | Wrong flag/config, unwritable volume | Logs, `--agent`, `--storage.agent.path` |
| Agent fails to start due to TSDB lock | Two processes sharing volume, stale lifecycle | Check ownership/lockfile; do not delete data arbitrarily |
| Agent UI won't open | Port mapping/listen address/firewall | `--web.listen-address`, Compose ps, localhost |
| Query API on Agent returns no PromQL | **Query capability disabled by design** | Query at receiver, do not "enable queries" on Agent |
| Target missing | Service discovery/RBAC/relabel drop | Targets, discovery, config, Kubernetes permissions |
| Target DOWN | DNS, network, TLS, auth, exporter error | Scrape URL/error, exporter `/metrics` |
| Agent scrape UP, receiver missing series | Write relabel drop, queue lag, receiver ingest | Check `__name__` regex and queue |
| Receiver gets `400` | Invalid samples, duplicate/OOO, or schema | Receiver logs, labels, timestamps, protocol |
| Receiver gets `401/403` | Token, mTLS, tenant policy | Credentials, scopes, CA, policy |
| Receiver gets `404` | Wrong URL or receiver flag not enabled | `/api/v1/write`, `--web.enable-remote-write-receiver` |
| Receiver gets `413` | Batch exceeds gateway body limit | Batch size, proxy limits |
| Receiver returns `429` | Ingest quota/rate limiting | Tenant quota, retry policy, and load |
| Receiver returns `502/503/504` | Gateway/backend/network timeout | Receiver readiness, logs, latency |
| Samples pending growing continuously | Slow/down receiver, network, insufficient send shards | Send rate, queue, retries, resource saturation |
| Samples retried growing | Temporary errors or overloaded receiver | HTTP status, backoff, receiver |
| Samples failed growing | Non-recoverable errors per client semantics | Receiver error reason, payload, auth |
| Lag growing after recovery | Queue drain rate lower than new data + backlog | Receiver capacity, shards, throughput |
| WAL growing too fast | Prolonged outage, high sample rate/cardinality | Disk free, truncation, label churn |
| WAL volume vanishes after Pod restart | Ephemeral filesystem or wrong PVC mount | Volume lifecycle/storage class |
| Remote metric missing even though pending returned to 0 | Sample dropped in relabel, WAL expired, wrong tenant | Compare names/labels/time and filters |
| Query data only exists for one replica | Inconsistent HA labels/sharding | Replica configs, tenant/dedup |
| Grafana shows no data after Agent switch | Data source still points to Agent/old local server | Point to receiver/backend PromQL API |
| Alerts vanished after Agent switch | Local rules no longer have an engine | Migrate rules to central ruler |
| Wrong total throughput | Multiple Agent replicas scraping same targets | HA dedup, query labels, scrape partition |
| Cannot see Agent logs/metrics when receiver is down | Monitoring depends on the failing receiver | Out-of-band diagnostics/health |
| Agent sends insufficient metadata/histograms | Protobuf version, feature flags, receiver support | Sender/receiver format compatibility |

### Step 1 — Identify Mode and Version

Verify the Agent is actually running **`--agent`**, storage path is `--storage.agent.path`, and the receiver is in server mode. Cross-check the Docker image tag and version-specific `--help`; do not assume old configs using `--enable-feature=agent` remain valid.

In the lab:

```bash
docker compose ps
docker compose logs --tail=80 agent
docker compose logs --tail=80 receiver
```

### Step 2 — Verify Readiness and Diagnostics Port

```bash
curl -sS -i 'http://127.0.0.1:9095/-/ready'
curl -sS -i 'http://127.0.0.1:9090/-/ready'
```

Agent ready only means the Agent process/service is ready; receiver ready only means the receiver is ready. Neither proves end-to-end sample delivery is intact.

### Step 3 — Inspect Agent Targets

```bash
curl -fsS 'http://127.0.0.1:9095/api/v1/targets'
```

Inspect target labels, last scrape, last error, and health. If the target is absent, investigate discovery/relabeling; if present but DOWN, investigate network/exporter path—do not increase Agent WAL retention.

### Step 4 — Read the Agent's Own Metrics

```bash
curl -fsS 'http://127.0.0.1:9095/metrics'
```

Look for actual `prometheus_remote_storage_*`, `prometheus_sd_*`, or `prometheus_target_*` metrics for your version. Do not confuse them with `demo_agent_requests_total` scraped series—the Agent does not expose raw scraped series here for PromQL.

### Step 5 — Confirm Receiver URL and Protocol

In the lab's `agent.yml`, destination:

```text
http://receiver:9090/api/v1/write
```

The name `receiver` is the service DNS name on the Compose network. The receiver must enable `--web.enable-remote-write-receiver`. Calling `curl -X POST` with a raw JSON body against this endpoint and getting 400 **is not proof** the receiver is broken: Remote Write uses **protobuf/Snappy per the protocol**, not a JSON/form Query API.

### Step 6 — Check Labels After Write Relabel

`write_relabel_configs` currently keeps only the two `demo_agent_*` metrics. On the receiver:

```promql
demo_agent_temperature_celsius{cluster="agent-course"}
```

If empty while the queue is healthy, check the name regex, cluster/replica labels, config reload, and receiver scrape/ingest logs. Do not remove all write filters in production just to debug if doing so could push PII/high cardinality remotely.

### Step 7 — Check Queue Backlog and Retries

When the receiver is healthy, run PromQL on the receiver:

```promql
prometheus_remote_storage_samples_pending{job="agent-health"}
```

```promql
increase(
  prometheus_remote_storage_samples_retried_total{job="agent-health"}[10m]
)
```

When the receiver is down, use the Agent's `/metrics` directly or logs because you cannot query the receiver. Do not conclude rising retries equals lost samples; cross-check receiver data and WAL age.

### Step 8 — Check Storage/Disk

Look for signs of:

- Agent volume not writable or mounted read-only.
- Disk full, filesystem errors, IOPS throttling, PVC pressure.
- WAL/checkpoint/truncation errors.
- Container restart losing data due to ephemeral storage.
- Agent WAL retention max-time insufficient for outage + drain.

**Do not delete WAL files to clear alerts.** Doing so can permanently lose unforwarded samples. If storage corruption must be repaired, follow backup/recovery procedures, verify data scope, and obtain operational approval.

### Step 9 — Read Query from Receiver/Backend

```bash
curl -fsSG \
  --data-urlencode 'query=demo_agent_requests_total{job="demo-app"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

If HTTP 200 `status=success` returns `result=[]`, distinguish between metric not yet received, no samples in time range, filters dropping it, or a different receiver query context. If `rate[1m]` is empty while the raw Counter exists, wait for enough raw samples.

### Step 10 — Confirm Whether Missing Alert Signals Are Due to Agent

When migrating from server mode, local rules do not move automatically. Check on the receiver/ruler:

```text
Rule files loaded?
Rule groups healthy?
Recording series present?
Alert instance pending/firing?
Alertmanager routing and receiver?
No-data / pipeline health alerts configured?
```

If rules are missing, fix deployment/rule ownership rather than enabling `--web.enable-admin-api` on the Agent.

### Step 11 — Check Throughput and Cost

While backlog remains after receiver recovery, measure:

```text
incoming samples/second
successful remote-write samples/second
pending samples
remote write latency
number of shards
receiver CPU/RAM/ingest quota
Agent WAL disk free and age
```

If the successful sending rate is **≤ incoming rate**, the backlog cannot drain to 0 in steady state. You must fix receiver throughput, tune shards/batches with verification, or legitimately reduce source cardinality/ingest rate.

### Step 12 — Confirm Recovery and Save Regression Test

Before closing the incident:

1. Agent discovers/scrapes the right targets.
2. WAL/queue is neither dropping nor overflowing uncontrollably.
3. Remote-write success rate is normal; retries/failures are properly understood.
4. Receiver queries show **complete series and timestamps** for the required range.
5. Dashboards and recording/alerting rules are in the right place and working.
6. Tenant/cluster/replica labels are accurate, with no double counting.
7. Root cause, impact on data freshness, and potential sample loss are documented.
8. A repeatable test exists for the network/config/version issue encountered.

## 35. Monitoring and Alerting Plan for the Pipeline Itself

A forwarding-only deployment needs at least **two layers of monitoring**:

| Target | Signal | Where to observe |
| --- | --- | --- |
| Agent process | Readiness, restarts, CPU/RAM, disk | Platform/blackbox; can scrape Agent `/metrics` |
| Scrape jobs | Target health, sample counts, duration | Agent targets, exporter/agent self metrics |
| Remote write | Pending, retries, failed sends, sent timestamp | Agent `/metrics`, central scrape |
| Receiver | API health, ingest rejects, TSDB disk | Receiver self metrics |
| Data freshness | Latest actual sample timestamp at backend | Query backend/receiver, data contract |
| Rules/alerts | Evaluation failures, no-data, alert deliveries | Central ruler + Alertmanager |
| Multi-cluster quality | Expected clusters, HA duplicates, series churn | Central query/analytics |

### Suggested Rule on Receiver: Prolonged Backlog

If the receiver scrapes Agent self-metrics (as in the lab):

```yaml
groups:
  - name: agent-pipeline
    interval: 30s
    rules:
      - alert: AgentRemoteWriteBacklog
        expr: |
          max by (instance) (
            prometheus_remote_storage_samples_pending{
              job="agent-health"
            }
          ) > 10000
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Agent remote-write backlog is prolonged"
          description: "Check receiver, queue, WAN, and WAL."
```

The **10,000 samples / 5 minutes threshold is illustrative only**; for different sample rates, choose thresholds based on throughput, backlog age, and buffer budget. This rule **only takes effect if loaded into the receiver/ruler**; it does not run inside the Agent or in the default lab.

### Suggested Rule: Receiver Cannot Scrape Agent Diagnostics

```yaml
groups:
  - name: agent-health
    rules:
      - alert: AgentDiagnosticsUnreachable
        expr: |
          up{job="agent-health"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Agent diagnostics endpoint is unreachable"
```

If an Agent is **completely removed from discovery**, its `up` series can vanish; `==0` will not detect a target that is no longer known. Use expected inventory/heartbeats/`absent` where appropriate to detect **absence**. And if **the entire receiver goes down**, rules inside the receiver cannot evaluate, so external health monitoring is still required.

### Freshness via Application Data

One way to check recent data at the backend:

```promql
time() - timestamp(
  demo_agent_temperature_celsius{cluster="agent-course"}
)
```

This expression returns the age of the **sample selected by the instant selector**, not a delivery SLA across all sources. When the series is stale/absent, the expression can return an **empty vector**. For production freshness monitoring, combine missing-metric detection and expected inventory, and avoid treating empty results as zero.

## 36. Practice Exercises with Answers

### Exercise 1 — Defining Agent Mode

Is Agent mode an exporter, a full Prometheus server, or a different operational mode of the same binary?

**Answer:** It is **an operational mode of the Prometheus binary**, optimized for discovery/scrape/remote_write. It is not an exporter or a server with full PromQL/query/rules.

### Exercise 2 — Retained Features

List three capabilities the Agent still uses like Prometheus server mode.

**Answer:** **Scraping `/metrics`**, **service discovery**, and **target/metric relabeling**; additionally external labels, remote write, and diagnostics.

### Exercise 3 — Missing Features

List three capabilities Agent mode does not provide locally.

**Answer:** **PromQL queries over scraped data**, **recording rules**, and **alerting rules**. There are no TSDB blocks/index for local queries.

### Exercise 4 — Startup Flag

On modern Prometheus versions supporting Agent mode, which flag is used?

**Answer:** `--agent`. Check `prometheus --help` for the exact image; older documentation may use `--enable-feature=agent` from the experimental phase.

### Exercise 5 — Storage Path

Does the Agent store its WAL at `--storage.tsdb.path` or `--storage.agent.path`?

**Answer:** `--storage.agent.path`. `--storage.tsdb.path` is the server-mode TSDB flag.

### Exercise 6 — Does the Agent Really Not Write to Disk?

Someone states: "The Agent has no query TSDB, so it doesn't need a persistent volume." Is that true?

**Answer:** **No**. The Agent needs a temporary WAL and may need a persistent volume to preserve unsent samples across restarts/outages; having no local queryable TSDB does not mean using no disk.

### Exercise 7 — Where Does Remote Write Send Data?

What protocol does the Agent use after scraping an exporter to send data to the central receiver?

**Answer:** The **Prometheus Remote Write protocol** (typically HTTP POST carrying protobuf/Snappy appropriate to the version), not the JSON query API.

### Exercise 8 — Can You `curl` GET Query API on the Agent?

Querying `/api/v1/query?query=up` on the Agent returns an error. Is the Agent broken?

**Answer:** **No**. The PromQL query API for scraped series is disabled by Agent mode design. Query at the receiver/backend that has a query engine.

### Exercise 9 — What Happens When the Agent Scrapes a Target?

Does the application push telemetry into the Agent or does the Agent pull `/metrics`?

**Answer:** The Agent still **pulls** via scraping. **Push** only occurs when the Agent `remote_write`s data out to the receiver.

### Exercise 10 — One-Way Pipeline Failure

Agent target is UP, but the receiver shows no metric. Name at least four causes.

**Answer:** `write_relabel_configs` dropping the metric, remote-write queue backlog, wrong URL/receiver flag, auth/TLS error, receiver ingestion rejection, wrong external labels, query range/time lacking data yet.

### Exercise 11 — Unlimited WAL Buffer?

The receiver loses connectivity for a day; can you guarantee the Agent will backfill everything when the receiver recovers?

**Answer:** **No**. Buffer/WAL retention, disk space, retry policies, and drain speed limit recovery; samples can be lost.

### Exercise 12 — Default Buffer Duration

An old doc says two hours, while a new CLI version has `--storage.agent.retention.max-time`. How should you handle this?

**Answer:** **Verify the exact version/CLI defaults** and run real outage/recovery tests. Do not treat "2 hours" or "4 hours" as an SLA across all releases/infrastructures; max-time does not guarantee delivery if the disk fills or errors occur.

### Exercise 13 — Calculating a 30-Minute Backlog

The Agent ingests 100,000 samples/s and the remote is down for 30 minutes. Roughly how many samples accumulate?

**Answer:** `100000 × 1800 = 180,000,000 samples`. This is raw sample count, not WAL bytes.

### Exercise 14 — Calculating Assumed WAL Size

With 180 million samples and an assumed 30 bytes/sample, roughly how many GB of WAL data is needed preliminarily?

**Answer:** `180,000,000 × 30 = 5,400,000,000 bytes ≈ 5.4 GB` in decimal GB, excluding metadata, checkpoints, and filesystem overhead. Actual bytes/sample can vary significantly.

### Exercise 15 — Calculating Drain Time

The Agent produces 100k samples/s, the receiver accepts 160k samples/s, backlog is 180 million. Minimum time under an ideal model?

**Answer:** Drain rate = 160k−100k = **60k/s**; `180,000,000 / 60,000 = 3,000s = 50 minutes`. If the receiver only achieves 100k/s, the backlog will **not shrink** while input stays at 100k/s.

### Exercise 16 — External Labels

Why attach `cluster="agent-course"` on the Agent when multiple clusters remote-write together?

**Answer:** To distinguish series that may share `job/instance` across clusters at the backend. Do not mislabel clusters to reduce series count, as that can cause collisions.

### Exercise 17 — HA Double Counting

Two Agents A/B scrape the same target, each with a different `replica` label. How can `sum(rate(...))` at a non-deduplicating backend go wrong?

**Answer:** It can **double-count** a single traffic source. Backend deduplication or scrape partitioning is needed; do not force-drop `replica`, which causes interleaved writes to the same identity.

### Exercise 18 — Metric Relabeling vs. Write Relabeling

How does a metric dropped by `metric_relabel_configs` differ from one dropped by `write_relabel_configs`?

**Answer:** Metric relabeling happens **before WAL ingestion**; metrics dropped here do not enter the Agent WAL. Write relabeling filters **on the send path to a remote destination** after external labels, so the sample may already have been scraped/written to the Agent WAL.

### Exercise 19 — Exporter Metric vs. Agent Self Metrics

Is `curl http://127.0.0.1:9095/metrics` the API to fetch all `demo_agent_requests_total` scraped by the Agent?

**Answer:** **No**. It exposes the **Agent's self-monitoring metrics**. To inspect the demo Counter, query the remote receiver.

### Exercise 20 — Port in Docker Compose

Should the Agent container send to `http://receiver:9090/api/v1/write` or `http://127.0.0.1:9090/api/v1/write`?

**Answer:** `http://receiver:9090/api/v1/write` via service DNS on the Compose network. `127.0.0.1` inside the Agent is the Agent container itself.

### Exercise 21 — Receiver Flag

What flag does a Prometheus server acting as a receiver in the lab need?

**Answer:** `--web.enable-remote-write-receiver`. Do not add `--agent` to the receiver; the receiver runs in server mode with local TSDB and PromQL.

### Exercise 22 — Backend Has Gauge 7

Does querying `demo_agent_temperature_celsius{cluster="agent-course"}` on the receiver return Gauge 7? In the lab, what is the expected temperature?

**Answer:** The synthetic lab temperature is **25–27 °C**, not Gauge 7. The value "7" comes from a Gauge example in another context; always verify the **exact metric name and exporter data contract** rather than assuming a number from an unrelated context.

### Exercise 23 — Querying Counter Rate

The exporter emits GET ≈7/s and POST ≈2/s. Write a PromQL query on the receiver to compute rate by method.

**Answer:**

```promql
sum by (method) (
  rate(demo_agent_requests_total[1m])
)
```

There must be at least two samples in each range for `rate` to be meaningful; **do not run this expression on the Agent**.

### Exercise 24 — Agent Remote-Write Outage

In the lab the receiver is stopped briefly, while the Agent still returns 200 on `/-/ready`. Does this prove data has been delivered to the backend?

**Answer:** **No**. The Agent process remains ready and can continue scraping/WAL buffering, but the receiver is down so new data has not arrived. Check pending/retries, then verify samples on the receiver after recovery.

### Exercise 25 — Agent Pod Deletion

An Agent container/Pod is recreated and uses an ephemeral filesystem. What is the risk?

**Answer:** Buffered unsent WAL can be lost. Persistent storage/restart semantics matching the RPO plus disk/queue monitoring are required.

### Exercise 26 — Alerts After Migration

Before migration, the Prometheus server had a local `HighErrorRate` rule. After switching to Agent mode, alerts stop appearing. Solution?

**Answer:** Move and test **recording + alerting rules on the receiver/ruler** and ensure Alertmanager routing and data freshness/no-data alerts. The Agent does not run rules.

### Exercise 27 — Grafana Has No Data

After switching to Agent mode, Grafana still points to `http://agent:9095`. Why?

**Answer:** The Agent has no PromQL Query API for scraped metrics. Update the Grafana data source to the **receiver/backend Query API** with proper access.

### Exercise 28 — Data Freshness

`time() - timestamp(metric)` on the receiver returns an empty vector. Does that mean age=0?

**Answer:** **No**. The series may be absent/stale, filtered out, or the query scope may be wrong. Design dedicated missing-data/expected-inventory monitoring.

### Exercise 29 — When Local Preaggregation Is Needed

A system wants to send remotely only a single recorded service-level error ratio every 30 seconds. Can Agent mode generate that series itself?

**Answer:** **No**. You need a full server/rule engine that can precompute before forwarding, or an appropriate processing pipeline. If the rule is placed on the remote backend, raw samples still traverse the network.

### Exercise 30 — Mode Selection Conclusion

A branch office needs local Grafana and local critical alerts during multi-day WAN outages, yet still wants central reporting. Is standalone Agent mode enough?

**Answer:** **No**, given those requirements. Use a full Prometheus server with local TSDB/rules and optionally `remote_write` centrally, or a hybrid solution with explicitly designed offline alerts, retention, data ownership, and HA.

## 37. Operational Checklist Before and After Using Agent Mode

### A. Architecture and Requirements

- [ ] Confirmed **Agent mode is forwarding-only** for the current use case, not a full Prometheus server.
- [ ] Direct PromQL querying on the Agent is not needed when the backend is unreachable.
- [ ] Recording/alerting rules are not needed on the Agent; a suitable **central ruler/query backend** is in place.
- [ ] Alertmanager/notification stack and monitoring path when the central backend is down are defined.
- [ ] Retention, durability/replication, query API, and data freshness SLOs exist at the receiver.
- [ ] Distinguished Prometheus Agent, Prometheus server mode, exporters, and other collector types.
- [ ] If applications require offline local rules/dashboards, selected server mode or a hybrid architecture.
- [ ] Defined a process to archive/migrate old server TSDB blocks; not expecting the Agent to ingest historical data automatically.
- [ ] Budgeted WAL buffer, network throughput, and post-outage drain time.

### B. Flags and Configuration

- [ ] Using `--agent` per the **running Prometheus version**, not reusing an old experimental flag blindly.
- [ ] Configured `--storage.agent.path` pointing to the Agent's **dedicated** writable volume.
- [ ] Not using server-mode `--storage.tsdb.path`/retention in place of Agent WAL configuration.
- [ ] Verified `--storage.agent.retention.min-time/max-time` and defaults for the exact version.
- [ ] Not treating 2h or 4h as an unconditional sample preservation SLA.
- [ ] `promtool check config` succeeds on the exact image/version.
- [ ] Agent has schema-valid `scrape_configs` and `remote_write`; no local `rule_files` expecting rules to run.
- [ ] Configured `--web.listen-address` for diagnostics per network policy.
- [ ] No unnecessary admin/lifecycle/remote-write-receiver flags enabled on the Agent.
- [ ] Config changes have a version-appropriate reload/rollout/rollback process.

### C. Scraping and Labels

- [ ] Target discovery matches namespaces/services/hosts and access permissions.
- [ ] Target relabeling does not accidentally drop required targets.
- [ ] Scrape interval, timeout, `sample_limit`/`label_limit` chosen based on workload.
- [ ] Metric relabeling does not drop metrics that must be forwarded.
- [ ] Write relabeling reviewed per destination/metric, not confused with metric relabeling.
- [ ] External labels include proper `cluster`/`replica` and avoid collisions.
- [ ] Not arbitrarily dropping `replica`/`instance` labels if the backend lacks a dedup contract.
- [ ] Not adding raw `user_id`, `request_id`, `trace_id`, or unbounded dynamic URL paths.
- [ ] When running canary/server+Agent in parallel, have a plan to avoid double scraping/double counting.

### D. WAL, Queues, and Receiver

- [ ] Agent WAL volume has disk capacity, write permissions, and lifecycle matching RPO.
- [ ] Measured actual sample rate × downtime × bytes/sample to size the buffer.
- [ ] When the receiver is down, the Agent continues scraping and WAL buffering within limits.
- [ ] When the receiver recovers, successful send rate sufficiently exceeds incoming sample rate to drain backlog.
- [ ] Monitoring `prometheus_remote_storage_samples_pending` when present.
- [ ] Monitoring retries/failures/succeeded samples and sent timestamps per version.
- [ ] Neither treating retries as immediate data loss nor treating `pending=0` as proof the backend has complete data.
- [ ] Monitoring disk full, WAL truncation, checkpoints, and container restarts/evictions.
- [ ] Remote receiver supports the protobuf message version, native histograms/metadata if used.
- [ ] Tested a brief receiver outage and verified data is queryable after recovery.
- [ ] Configured alerts for prolonged outages/large lag before backlog exceeds the WAL buffer.

### E. Queries, Rules, and Alerting

- [ ] Grafana data source points to a receiver/backend **with a query engine**, not Agent diagnostics.
- [ ] Counter rate queries execute on the central backend over appropriate raw time series.
- [ ] Recording/alerting rules migrated and tested with `promtool` on the central ruler.
- [ ] Alertmanager connected to the rule engine, not just the Agent.
- [ ] Alerts configured for missing expected metrics/targets, stale data, and WAN/receiver health.
- [ ] Understood that `up{job="agent-health"}` differs from `up{job="demo-app"}`.
- [ ] Not treating HTTP success on Agent diagnostics as proof the receiver ingested everything.
- [ ] Have external/out-of-band monitoring in case receiver downtime blinds Agent observation.

### F. Security and Deployment

- [ ] Receiver protected by TLS/authorization/tenant policies; ingest not left public.
- [ ] Scrape credentials, Kubernetes RBAC, and Agent web UI adhere to least privilege.
- [ ] No tokens in URLs/command history or verbose logs.
- [ ] Agent/receiver volumes are never shared writable across processes.
- [ ] Lab uses host loopback; not treated as production configuration by default.
- [ ] Kubernetes Agent uses proper PVC/ephemeral semantics, readiness, requests/limits, and network policies.
- [ ] Image/tag/flags checked against version release notes and security patches.
- [ ] Rollback plan preserves old TSDB blocks when migrating server → Agent.

### G. Minimum Hands-On Outcomes

- [ ] `docker compose config` and `promtool check config` both PASS.
- [ ] Agent `:9095` shows Targets/Diagnostics with `demo-app` UP.
- [ ] Agent `/metrics` shows self-monitoring metrics, not mistaken for a raw scraped series Query API.
- [ ] Agent `/api/v1/query` does not return PromQL data like server mode.
- [ ] Receiver `:9090` has two Counter series and one Gauge sent via remote write.
- [ ] Receiver has external labels `cluster="agent-course"` and `replica="agent-a"` on demo metrics.
- [ ] `rate(demo_agent_requests_total[1m])` on receiver yields values near 7 and 2 once enough samples exist.
- [ ] Receiver self-scrapes the Agent via `agent-health` and distinguishes it from exporter health.
- [ ] Stopping/starting the receiver in the lab does not give the Agent local PromQL.
- [ ] After recovery, verified pending/retries and **actual received data**, not just readiness.

## 38. References, Lab Cleanup, and Conclusion

### Official Documentation

- **Prometheus Agent Mode — Agent nature, query/rule limitations, and how to enable:** https://prometheus.io/docs/prometheus/latest/prometheus_agent/
- **Prometheus command-line flags — `--agent`, `--storage.agent.path`, retention, and web listener:** https://prometheus.io/docs/prometheus/latest/command-line/prometheus/
- **Prometheus Configuration — scraping, service discovery, relabeling, and `remote_write`:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus Remote Write Tuning — WAL queues, shards, retries, and resource costs:** https://prometheus.io/docs/practices/remote_write/
- **Prometheus Storage — local TSDB, WAL, and remote-storage integrations:** https://prometheus.io/docs/prometheus/latest/storage/
- **Prometheus Remote Write 1.0 specification:** https://prometheus.io/docs/specs/prw/remote_write_spec/
- **Prometheus Remote Write 2.0 specification:** https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/
- **Prometheus data model — samples/labels and series identities:** https://prometheus.io/docs/concepts/data_model/
- **Prometheus HTTP API — Query API on server/query backend:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Prometheus best practices: instrumentation and label naming:** https://prometheus.io/docs/practices/naming/

`latest` docs may describe a newer Prometheus version than your image. With Agent mode, pay special attention to **flags that changed across versions**, differing default buffer retention, remote-write protocol/metadata/native histogram options, and exposed APIs. Always cross-check instructions against your **running version** and test in staging before applying to production.

### Safely Stopping the Lab

Inside `prometheus-agent-lab`:

```bash
docker compose down
```

By default, this stops/removes the project's containers and network while **preserving named volumes**. On restart, exporter Counters may reset, Agent WAL still holds untruncated data, and the receiver retains its TSDB. To start completely fresh, use a **new Compose project/volumes** or clean up **only the lab volumes whose ownership you have verified**—never run `docker compose down --volumes` on production systems or projects with unclear scope.

### Final Cheat Sheet

| Question | Answer |
| --- | --- |
| What is Agent mode used for? | **Scraping, temporary WAL storage, and `remote_write`** |
| Is the Agent an exporter? | **No**, the Agent scrapes exporters itself |
| Does the Agent have local PromQL? | **No** |
| Does the Agent have recording/alerting rules? | **No** |
| Does the Agent need a storage path? | **Yes: `--storage.agent.path`** |
| Is Agent WAL a long-term TSDB? | **No**, it is a finite buffer |
| Modern Agent flag? | **`--agent`**, verify against version |
| Where do you query data? | Receiver/query backend with a PromQL API |
| Where are alerts evaluated? | Central ruler/Prometheus server, not on the Agent |
| Does a `remote_write` failure stop scraping immediately? | Not necessarily; WAL/queues exist, though the buffer is finite |
| Do two Agents scraping together automatically dedup? | **No**, requires an explicit label/HA contract |
| Does Agent `up` prove all jobs are healthy? | **No**, inspect targets and delivery separately |
| How many hours is the WAL buffer? | **Depends on version/retention flags and operating conditions**; do not treat as unlimited |

**Conclusion:** **Prometheus Agent mode** is ideal when a site only needs to **discover targets, scrape metrics, and forward data** to a central observability system. It keeps Prometheus's discovery/relabeling logic and remote write while replacing the full queryable TSDB with a **temporary Agent WAL**, with no local PromQL, recording rules, or alerting rules. Consequently, the architecture must place **querying/recording/alerting/Grafana** in the central backend, define clear source labels, and monitor the three layers **scrape → WAL/remote-write → receiver** separately. The WAL helps survive brief network outages within limits, **without guaranteeing multi-day retention or zero sample loss**. Choose Agent only when product requirements accept the lack of local queries/alerts; if independent monitoring during WAN outages is required, full server mode or a hybrid architecture must be seriously evaluated.
