# The Role of remote_write and remote_read Relative to Local TSDB

## 1. Starting from an Operational Question: Where Does Data Live and How Is It Queried?

In the **Remote Storage** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus is operated from scraping, discovery/relabeling, label design, TSDB, PromQL querying, recording/alerting rules, through Grafana integration. After understanding the local TSDB and its retention limits, common needs include **retaining data longer**, centralizing data from **multiple Prometheus instances**, or **querying an external storage system**.

Prometheus has two important interfaces:

- **`remote_write`**: Prometheus **sends** ingested time series data to a remote receiving system, typically via an asynchronous queue reading from the write-ahead log (**WAL**).
- **`remote_read`**: Prometheus **reads** raw time series data from a remote-read endpoint when running queries; **PromQL is still executed by the querying Prometheus** in the standard remote read model.

The two features are **independent**. Enabling remote write does **not automatically** enable remote read; enabling remote read does **not automatically sync/backfill** data into the local TSDB.

Suppose a company has 20 clusters, each with a Prometheus scraping application metrics. The goals include: keeping dashboards for the last few days working locally at each cluster, while storing one year on a central backend. **`remote_write`** helps forward samples to the central backend; when querying central data through a querying Prometheus, **`remote_read`** is one integration capability. However, many large backends also provide their own **Prometheus-compatible Query API**, which Grafana can query directly **without** needing `remote_read` on Prometheus.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the relationship between scraping, **TSDB head/WAL/blocks**, `remote_write`, and `remote_read`.
2. Distinguish the **outbound write path** from the **inbound read path**, and understand which one modifies the local TSDB.
3. Configure `remote_write` and `remote_read` with valid schemas; do not confuse them with `scrape_configs`, `rule_files`, or OTLP.
4. Explain queues, shards, batching, retries, backpressure, external labels, `write_relabel_configs`, and data loss during prolonged remote outages.
5. Understand `read_recent`, remote-read raw series, PromQL evaluation, local/remote overlap, and query scaling limits.
6. Analyze retention, HA deduplication, cardinality, native histograms/exemplars, and security responsibilities.
7. Build a **source Prometheus → remote receiver Prometheus ← remote reader Prometheus** lab with separate TSDBs to demonstrate the data flow.
8. Operate using self-monitoring metrics, APIs, failure-path testing, and a diagnostic runbook.

## 2. Overall Architecture: Three Directions That Must Not Be Equated

```mermaid
flowchart LR
    E["Exporter / target /metrics"] --> S["Prometheus SOURCE: scrape + relabel"]
    S --> L["Local TSDB: head / WAL / blocks"]
    L --> W["remote_write WAL reader + queues/shards"]
    W -->|"Remote Write protocol"| R["Remote receiver / long-term TSDB"]
    Q["Prometheus READER: PromQL engine"] -->|"remote_read: raw series request"| R
    R -->|"raw samples/chunks"| Q
    Q --> D["Prometheus HTTP query API / Grafana"]
    L --> LS["Source query API / local Grafana"]
```

The arrows have distinct meanings:

1. **Exporter → Source:** pull-based scrape to collect metrics; the target can also be an exporter using text/OpenMetrics.
2. **Source → Local TSDB:** samples are ingested as data of the current Prometheus; the WAL supports durability prior to compaction.
3. **Local WAL → Remote receiver:** the remote-write queue transfers samples **asynchronously** using the remote write protocol.
4. **Reader → Remote receiver:** the remote-read client sends selectors and a time range, and receives **raw time series data**.
5. **Reader → Grafana:** Prometheus evaluates PromQL over the returned samples and serves results via the query API.

**There is no “reverse remote_write”** in this diagram: the receiver does not push samples back to the source. **There is no “remote_read → persist as local blocks” path**: the read data is input for query execution, not a TSDB import job.

### When There Is Only One Prometheus

A single Prometheus can configure both:

```yaml
remote_write:
  - url: https://metrics.example.invalid/api/v1/write

remote_read:
  - url: https://metrics.example.invalid/api/v1/read
```

However, this is **not** the default nor always a good design. If both local and remote contain **the same series/timestamps**, queries may have to process overlapping data, download more data, and face potential duplicate/divergent data depending on the backend. A dedicated reader or using the backend's Query API can be simpler, depending on the goal.

The address `example.invalid` is only a **placeholder**, not an active service; do not run sample commands with this hostname and conclude Prometheus is broken.

## 3. Local TSDB Remains the Central Component of Prometheus Server

A typical server-mode Prometheus has:

| Component | Role |
| --- | --- |
| **Head** | Receives recent samples not yet compacted into long-term blocks |
| **WAL** | Logs writes to recover head data after restart/crash |
| **Chunks / blocks** | Stores compacted/compressed samples by time, with index and metadata |
| **Retention** | Controls local data lifecycle by time/size |
| **PromQL engine** | Reads local/remote data (if configured) and evaluates expressions |
| **Rules** | Recording/alerting rules evaluated on schedule, which can generate additional local samples |
| **Remote-write queue** | Reads the WAL and sends batches to the receiver, decoupled from query/compaction |

### With remote write enabled, is local TSDB still needed?

**In normal Prometheus server mode: yes.** Enabling `remote_write` does not turn the server into an HTTP proxy without head/WAL. Scrapes still ingest locally, recording rules can still write locally, queries default to using local data, and local retention still runs as configured.

Prometheus also has **Agent mode** designed for a scrape-and-forward-remotely model, with different query/rule capabilities and storage than server mode. Do not equate **server mode with remote_write** and **Agent mode**; choose the mode based on architecture and version. The exercise below uses **server mode** so local and remote TSDBs can be compared and observed easily.

### Local and Remote Retentions Are Not Automatically Linked

For example, source retains 2 days, central backend retains 180 days:

```text
source local TSDB:  --- 2 days ---
remote backend:     ---------------------- 180 days ---------------------
```

After 2 days, data may no longer be queryable from the **local TSDB**. If it was sent successfully and the receiver retains it longer, it can still be queried from the receiver **via an interface the receiver supports**. However, enabling `remote_write` does not automatically:

- Change `storage.tsdb.retention` on the source.
- Change the receiver's retention.
- Transfer all historical blocks from the source to the receiver.
- Guarantee every sample was received by the receiver if the queue failed.
- Allow Grafana to automatically see new data if the data source still points to the local source.

## 4. Remote Write: An “Outbound Sample Shipping” Contract, Not a Full TSDB Backup

When `remote_write` is configured, Prometheus tracks appended samples, reads from the WAL, and organizes **queues/shards** to send over HTTP to the receiver. Its strength is decoupling scraping from the network, supporting batching/retries and multiple destinations.

```text
scrape + local TSDB append
          |
         WAL
          |
    WAL tailer per destination
          |
       shard queues
          |
  HTTP POST batches (Remote Write protocol)
          |
      remote receiver
```

### “Sent” Differs from “Permanently Stored”

A sample accepted by the local TSDB might not reach the receiver at the same instant. The receiver returns a success response according to **its protocol and implementation**, but the storage system may still have separate replication/compaction or persistence steps. Do not treat “Prometheus source scrape UP” or “remote_write is enabled” as a guarantee that samples are in long-term storage with every desired durability property.

### Why Is It Called Asynchronous?

Scraping does not have to wait for every remote receiver to finish each batch before samples can appear in the local TSDB. The queue reading from the WAL can **lag by several seconds or longer** when the receiver is slow, the network errors, backlog builds up, or shards change. Therefore:

```text
local query sees sample
    ≠
remote receiver received sample
    ≠
remote querying certainly sees sample immediately
```

### Is Remote Write a Backup?

**It is not a bit-for-bit backup of the TSDB.** It transmits time series samples (and additional data types/metadata supported by the protocol and config), not an exact copy of every block, index, tombstone, WAL file, config file, dashboard, or Alertmanager state. If disaster recovery is required, you must separately design a backup/restore strategy, remote storage durability, missing-sample verification, and periodic restore drills.

## 5. Remote Read: Fetching Remote Samples for Query Execution, Not “Reverse Sync”

`remote_read` provides a path to query data outside the local TSDB. Under the standard Prometheus remote-read model, the client sends:

- **Label matchers/series selectors** to select series.
- **A time range** for the required samples.
- Response encoding/streaming capabilities compatible with client and server versions.

The receiver returns **raw samples/chunks** so the querying Prometheus executes PromQL functions and operators:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

In the traditional `remote_read` model, the remote endpoint **is not required to run the entire PromQL expression** above and return an aggregated result. Prometheus must read the matching series over the 5-minute range, compute `rate` on each Counter, and then `sum`. Therefore, queries with high cardinality or spanning multiple years **can consume substantial network, RAM, and CPU on the querying Prometheus**.

### Does Reading Remotely Store Data into Local TSDB?

**Not automatically.** The query returns data to the engine, not as an ingestion stream re-entering local head/blocks. To copy data from one system to another, a separate validated import/migration/remote write workflow is needed.

### Reading Near Present and `read_recent`

In `remote_read` configuration:

```yaml
remote_read:
  - url: https://metrics.example.invalid/api/v1/read
    read_recent: false
```

`read_recent` defaults to **`false`**: Prometheus may skip reading remote for ranges where local storage is expected to already have complete data. This avoids unnecessary network load when local has recent samples. In our lab with a reader Prometheus **that does not scrape source metrics**, we will set `read_recent: true` so the remote can also serve recent data.

**Do not enable `read_recent: true` indiscriminately** on a server whose local and remote contain the same data: it can increase query cost and cause overlap. The right value depends on topology, whether local data is complete, and the storage/backend's deduplication/merge capabilities.

## 6. Quick Comparison Table: `remote_write` vs `remote_read`

| Aspect | `remote_write` | `remote_read` |
| --- | --- | --- |
| Transfer direction | From source Prometheus **out** to receiver | From querying Prometheus **to** remote endpoint to pull data back |
| Trigger | WAL tailing and queue sending batches | Query execution needing remote data |
| Data on the wire | Time series samples via remote-write protocol | Series samples/chunks via remote-read protocol |
| Modifies local TSDB? | Samples are still ingested locally as usual | Does **not** write remote-read samples to local TSDB |
| Purpose | Centralize, fan-out, retain data in another backend | Expand read/query scope to remote data |
| Immediacy | **Eventually delivered** per backlog/network | Depends on request latency/backend |
| Durability | Requires queue/WAL and receiver durability | Does not create data copies on its own |
| When endpoint fails | Backlog/retry, risk of losing unsent samples after long outage | Queries may fail or miss remote portion depending on engine/backend |
| Performance | Network/CPU/memory for queues, shards | Network/CPU/RAM when fetching raw series for PromQL |
| Retention | Does not automatically change local retention | Does not automatically change local or remote retention |
| Enabled together? | **Optional** | **Optional, independent** |

**Remember one sentence:** `remote_write` is the **outbound path for samples after ingest**, `remote_read` is **a source for querying**; neither replaces all local TSDB functions on its own.

## 7. Use Cases and Architectural Limits

| Problem | Usually Suitable Choice | Key Conditions |
| --- | --- | --- |
| Cluster Prometheus retains short-term, central stores long-term | `remote_write` to backend with long retention | Receiver durability, cost, per-tenant labels |
| Multiple clusters centralizing into one system | Multiple `remote_write` sources | Clear `cluster` labels and dedup/HA contract |
| One querying Prometheus wants to see remote data | `remote_read` when backend supports it | Accept raw-data transfer/query CPU |
| Grafana viewing long-term backend data | Backend's query API data source **or** remote-read reader | Check whether backend has its own PromQL API |
| Need to read metrics of a job residing in another TSDB | Remote read or suitable query layer | Avoid duplicates/overlap |
| Need to transfer full blocks from TSDB A to B | Separate backup/restore/import/block shipping | Remote write is not block copying |
| Need to send alerts to on-call | Alertmanager routing | Do not use remote write as a notification protocol |
| Need to ingest OTLP telemetry | Suitable OTLP receiver/collector | OTLP is not the same as remote-write format |
| Need fast global PromQL across billions of samples | Suitable distributed query/backend | Remote read raw series has scaling limits |

For example, **Thanos, Cortex, Mimir, VictoriaMetrics**, and other remote-storage services offer various storage/query architectures, but do not assume every product has the same remote-read support, remote-write versions, retention, dedup, or APIs. Check the contract of the specific backend you are using.

## 8. Configuring `remote_write`: URL, Queue, and Sample Filtering

In `prometheus.yml`, `remote_write` is a **top-level list**, where each entry represents a destination. The following **design fragment** example uses an illustrative URL; it lacks auth/TLS details for production:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-eu
    replica: prometheus-a

remote_write:
  - name: metrics-central
    url: https://metrics.example.invalid/api/v1/write
    remote_timeout: 30s
    queue_config:
      capacity: 10000
      max_shards: 4
      max_samples_per_send: 2000
      batch_send_deadline: 5s
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'http_requests_total|http_request_duration_seconds_.*'
        action: keep
```

This is a **selective metrics configuration**; do not copy it straight into production because it only forwards metric names matching the regex. In particular, if you expect recording metrics or `up` on the remote, they **are not sent** with the rule above.

### Key Fields

| Field | Meaning | Common Mistake |
| --- | --- | --- |
| `url` | Receiver endpoint supporting remote-write protocol | Misusing `/api/v1/query` or `/metrics` |
| `name` | Identifier for the remote-write configuration, helps distinguish metrics/logs | Omitting names when there are multiple destinations |
| `remote_timeout` | HTTP timeout for send requests | Too short causes retries when receiver is slow |
| `queue_config.capacity` | Sample queue capacity per shard | Too large uses excessive RAM; too small blocks easily |
| `queue_config.max_shards` | Limit on parallel sending shards | Increasing indefinitely easily overloads the receiver |
| `queue_config.max_samples_per_send` | Desired batch size | Large batches cause timeouts/payload limits |
| `queue_config.batch_send_deadline` | Max wait time before sending a batch | Setting too small increases request overhead |
| `write_relabel_configs` | Keep/drop/modify labels and metrics **before sending** | Accidentally dropping required telemetry |

Illustrative values are not optimal for every workload. Start with version-appropriate defaults, then tune based on **pending samples, send latency, error rate, CPU/RAM, request rate, and receiver capacity**.

### One Destination or Multiple?

```yaml
remote_write:
  - name: primary
    url: https://primary.example.invalid/api/v1/write
  - name: secondary
    url: https://secondary.example.invalid/api/v1/write
```

Prometheus creates corresponding sending streams/queues for each destination. If one fails, the other can continue operating **within its own resource/queue limits**; however, both send the same metrics (unless different `write_relabel_configs` are set). This is **fan-out**, not a replication protocol guaranteeing atomic commits or automatic dedup at the destination.

### Position in the Pipeline

```text
target discovery → target relabeling → scrape
      → metric_relabel_configs → local TSDB append/WAL
      → external labels (if not already in sample)
      → write_relabel_configs → remote-write queues → receiver
```

This is a critical mental model: `metric_relabel_configs` can prevent a sample from **being ingested locally**, whereas `write_relabel_configs` can keep a sample **locally while not sending it remotely**. Do not use the two relabel types interchangeably when explaining behavior.

## 9. External Labels: Identifying Cluster/Replica When Data Leaves Prometheus

`external_labels` injects external context into integration paths such as remote write, federation, and alerting. For example:

```yaml
global:
  external_labels:
    cluster: prod-eu
    environment: production
    replica: prometheus-a
```

In a multi-cluster system, `http_requests_total{job="checkout",instance="a"}` from two clusters may share the same initial labelset. If the remote receiver receives both **without a cluster/tenant label**, they risk being treated as the same series or creating indistinguishable duplicate data.

### Distinguishing Labels in Local Queries vs Remote Write

Suppose the raw source metric is:

```text
demo_remote_requests_total{job="demo-exporter",instance="exporter:8000",route="/checkout"}
```

The source has:

```yaml
global:
  external_labels:
    cluster: course-lab
```

In **local PromQL on the source**, the scraped metric **does not automatically have the `cluster` label** merely because `external_labels` is configured. On the remote-write wire, `cluster="course-lab"` can be added (if the sample does not already have `cluster`). Therefore:

```promql
# On local SOURCE:
demo_remote_requests_total{job="demo-exporter"}
```

and:

```promql
# On RECEIVER after remote write:
demo_remote_requests_total{job="demo-exporter",cluster="course-lab"}
```

can return labelsets **differing on `cluster`** while representing the same source. This is intentional behavior in the integration path, **not** two independent scrapes.

### External Labels Do Not Overwrite Existing Labels

If a sample already has `cluster="prod-apac"` from instrumentation/scraping, external label `cluster="prod-eu"` is not an “override all labels” policy. Verify precedence/label conflicts and maintain **a single source of truth** for each important dimension. Do not slap production labels onto staging samples to make a dashboard look tidier.

### HA Replicas and the Risk of Double-Counting Traffic

Two Prometheus replicas scraping the same target:

```text
replica="a" → central
replica="b" → central
```

If the receiver stores both as **two separate series**, a query like `sum by(cluster,service)(rate(...))` can **double-count** throughput. A backend with HA dedup can merge logically duplicate replicas, but **this is not a default feature of the remote_write protocol**. Clear conventions for `cluster`, `replica`, deduplication mechanism, and where Grafana queries are required.

## 10. `write_relabel_configs`: Remote Filtering Differs from Local Filtering

Suppose the source scrapes:

```text
http_requests_total{job="checkout"} 100
process_resident_memory_bytes{job="checkout"} 40000000
go_gc_duration_seconds_sum{job="checkout"} 0.1
```

To forward only business metrics:

```yaml
remote_write:
  - url: https://metrics.example.invalid/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'http_requests_total'
        action: keep
```

The receiver will receive only `http_requests_total`. **The local source still retains all three metrics** unless removed by metric relabeling on the scrape path.

### Why Must the Metric Name Be Kept?

`__name__` is the special label carrying the metric name. When `write_relabel_configs` modifies or drops `__name__` or identity labels, you can cause collisions between otherwise distinct series. Do not arbitrarily use rules that strip labels like `instance`/`cluster` just to reduce cardinality at the receiver.

### A Better Way to Reduce Volume

If dashboards/alerts only need throughput by service, you can create **recording rules** such as `service:http_requests:rate5m` with valid aggregation and then remote write the **recorded metrics** instead of all raw high-cardinality series. However:

- Remote only has **pre-aggregated** data and cannot drill down to dropped instances/routes.
- A recording rule is a rate estimate, not a Counter; do not re-apply `rate` as if it were a raw Counter.
- You must check rule dependencies, evaluation intervals, missing data, and windows.
- Do not name an aggregate with the raw metric name if the semantics have changed.

### Reducing Volume via Relabeling Does Not Reduce Local TSDB Footprint

`write_relabel_configs` only filters the **remote outbound path**. Head series, WAL, and local retention still bear the cost of ingested metrics. To reduce local cost, examine instrumentation, scrape limits, and `metric_relabel_configs`, weighing dashboard/alerting impacts before dropping samples at the source.

## 11. Remote Write Queues and Backpressure

Each remote-write destination maintains **queue shards**. Chunks of samples are read by the WAL tailer and distributed into shards, with batch size/deadline, and shard count scales according to backlog/throughput in supporting implementations.

```text
WAL tail
  │
  ├── shard 1 → batch → HTTPS → remote
  ├── shard 2 → batch → HTTPS → remote
  ├── shard 3 → batch → HTTPS → remote
  └── shard N → batch → HTTPS → remote
```

### When the Receiver Is Slow

1. Send latency and **pending samples** queues increase.
2. Shards can scale up concurrent sending up to the configured limit.
3. When a shard fills up, reading/distributing from the WAL can block; queue backlog propagates to other shards.
4. Source CPU/memory increases due to queue buffers, series cache, and more shard goroutines.
5. If the outage lasts longer than the version's **WAL retention/truncation and recovery window**, unsent samples can be **lost from the remote write stream** even though the source once stored them locally.

### Memory Implications

A design estimate for the queue memory portion is proportional to:

\[
\text{shards} \times
(\text{capacity} + \text{max\_samples\_per\_send})
\]

This represents only the **sample slots** involved, not total RAM in bytes. There are also the series label cache, Go runtime, compression buffers, WAL reader, and TSDB head. When increasing `capacity` or `max_samples_per_send`, also review `max_shards` to avoid increasing concurrency and memory simultaneously.

### WAL Is Not an “Infinite Queue”

Prometheus's remote-write tuning guide describes recovery limits when a receiver is down long enough for the WAL to be compacted/truncated; traditional documentation cites an example of roughly **2 hours** to warn of the risk of losing untransferred samples. **Do not turn that number into a fixed SLA** across all versions, modes, or custom configurations. In practice, monitor backlog age, WAL lifecycle, remote endpoint recovery, and run controlled outage tests.

### Backoff and Retries Do Not Provide Absolute Fault Tolerance

Remote write can retry transient errors per configuration (e.g., network/5xx). **Non-recoverable** errors such as invalid payloads, authentication failures, or requests rejected by the receiver can cause samples to be marked failed/dropped depending on HTTP code and version. HTTP 429 retry policy depends on configuration/protocol; do not assume every 4xx retries or every 5xx loses no data.

## 12. Remote Write Protocol: Distinct from HTTP JSON and Prometheus Query API

`remote_write` sends requests using the **Prometheus Remote Write protocol** to the receiver, commonly **HTTP POST containing Snappy-compressed binary protobuf** in standard versions/formats. Do not try:

```bash
# Wrong protocol: a remote-write receiver is not an HTTP form/JSON query API.
curl -X POST \
  -H 'Content-Type: application/json' \
  -d '{"metric":"http_requests_total","value":1}' \
  'http://127.0.0.1:9091/api/v1/write'
```

and expect it to create a sample. The payload must follow the protobuf schema, content encoding, headers, timestamps/labels, and spec rules; **Prometheus source will construct and send it properly** when `remote_write` is configured.

### Remote Write 1.x and 2.x

| Aspect | Common Model |
| --- | --- |
| Remote-write 1.x | `prometheus.WriteRequest`, Snappy compression, widely supported |
| Remote-write 2.x | `io.prometheus.write.v2.Request`, adds encoding/metadata/semantics and response contract |
| Receiver support | Version-dependent, must negotiate/read docs |
| Native histograms | Depends on Prometheus version and receiver/format capability |
| Exemplars/metadata | Not retained by default in every system; requires corresponding config/protocol |

According to current documentation, Remote Write 2.0 introduces significant changes and the spec may be in **experimental/release-candidate** status. Do not switch `protobuf_message: io.prometheus.write.v2.Request` in production when the receiver only understands `prometheus.WriteRequest`; this can cause negotiation failures or even subtle compatibility bugs. Test on the **actually installed** versions on both sides.

### Remote Read Protocol Is Also Not a JSON GET Query

A remote-read endpoint is typically `/api/v1/read` and accepts requests under the remote-read protocol for samples/chunks. Users and Grafana normally call **`/api/v1/query` or `/api/v1/query_range`** on the **querying Prometheus** (or backend PromQL API)—do not send a raw PromQL string straight to `/api/v1/read` expecting a JSON vector.

### Relationship to OpenTelemetry

OTLP has a broader scope and data model supporting multiple observability signals; Prometheus Remote Write primarily transmits metric time series. A collector can convert OTLP metrics to remote write depending on exporter capabilities/configuration, but **OTLP receiver ≠ remote-write receiver** in endpoint and payload.

## 13. Configuring `remote_read` and Remote Source Selection Policies

A reader wanting to fetch data from an external system can configure:

```yaml
remote_read:
  - name: long-term
    url: https://metrics.example.invalid/api/v1/read
    remote_timeout: 30s
    read_recent: false
```

This is an **illustrative fragment**; the endpoint must actually support the remote-read protocol, and production systems require authentication/TLS. Do not confuse `/api/v1/read` with `/api/v1/query`.

### Key Fields

| Field | Effect | Notes |
| --- | --- | --- |
| `name` | Distinguishes remote read config in metrics/logs | Should be set when multiple endpoints exist |
| `url` | Remote read endpoint | Requires correct path/API protocol |
| `remote_timeout` | Query timeout to remote | Large queries easily overload client and backend |
| `read_recent` | Whether to read remote for time ranges where local is expected complete | Defaults to `false`; lab uses `true` |
| `required_matchers` | Queries remote only when selector has required equality matchers | Reduces overly broad queries, can yield empty results if matcher is missing |
| `filter_external_labels` | Controls how external labels are used when sending selectors to remote | Verify semantics with external labels/HA |
| HTTP/TLS/auth settings | Access control, proxy, mTLS, bearer token | Do not store secrets in publicly committed YAML |

### What Is `required_matchers`?

A reader serving multiple users may not want to send every broad query to long-term storage:

```yaml
remote_read:
  - url: https://metrics.example.invalid/api/v1/read
    required_matchers:
      cluster: prod-eu
```

With this policy, a selector like:

```promql
http_requests_total{cluster="prod-eu",service="checkout"}
```

satisfies the equality matcher condition; whereas:

```promql
http_requests_total{service="checkout"}
```

may **not trigger remote read from this endpoint**. If the local TSDB lacks the metric, an empty result does not prove remote storage lost data. This is a **query source selection guard**, not a replacement for authorization/tenant isolation.

### Querying Recent Data from Remote with `read_recent: true`

A reader dedicated to remote queries, not scraping application metrics itself, can use:

```yaml
remote_read:
  - url: http://receiver:9090/api/v1/read
    read_recent: true
    remote_timeout: 30s
```

Thus Prometheus can reach out to the remote endpoint even for near-real-time data that the reader's own local TSDB does not have. This is an intentional choice for the lab, **not a default recommendation for every production Prometheus**.

## 14. Local + Remote in Queries: Scope, Overlap, and Consistency

A Prometheus with `remote_read` does not offload the entire engine to external storage. The engine can fetch data from local and from selected remote read endpoints, and then evaluate PromQL.

### Do Not Treat `remote_read` as an “Automatic Fallback Only When Local Is Missing”

Suppose the source retains 15 days locally, remote writes to a 180-day backend, and also configures `remote_read` against that backend:

```text
Day -180 ......................... -15 .......... present
remote:  *************************** **************
local:                                **************
                                          OVERLAP
```

If a query reads 30 days, part of the local/remote data **overlaps**. Do not assume Prometheus will always “prefer local and drop remote” exactly as the application expects or that the backend deduplicates perfectly. Actual results may depend on time boundaries, sample identity, the backend, and how the queryable layer merges series.

### Two Testing Questions to Ask

1. **Does overlapping data have matching labelsets/timestamps?** External labels and replica labels can give remote series **a different identity** from local series.
2. **Is the query evaluated meaningfully?** A `sum` or `rate` over independent copies can double-count or alter results, depending on selectors and deduplication.

For large-scale long-term needs, consider the **backend's query layer** that supports dedup/distributed PromQL and appropriate labeling, rather than relying on raw-series `remote_read` from a small Prometheus.

### Pick an Overlapping Query Range to Test

With matching timestamps in local and remote:

```promql
http_requests_total{service="checkout"}
```

inspect labelsets and sample timestamps on local, receiver, and the unified Prometheus query. Then test:

```promql
sum by (cluster, service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

If local source lacks `cluster` while remote data has it, summing by cluster can yield results differing from business intent. This is a **label contract and query topology** issue, not a math bug in `rate`.

## 15. Remote Read Is Not “Pushdown PromQL to the Backend” by Default

With the standard remote-read protocol, returned data is typically **raw series samples/chunks**. When a user queries:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Prometheus must fetch the matching bucket series, then compute `rate`, `sum`, and `histogram_quantile`. If buckets × instances × routes × clusters is huge, a Prometheus query frontend may have to transfer huge volumes of data, consuming RAM and network bandwidth.

### Things to Monitor When Using Remote Read

- Query latency and timeouts from remote read.
- Number of series/samples/chunks fetched per query.
- CPU/RAM of the **querying Prometheus**, not just the storage backend.
- Retries/connection errors, TLS handshake/auth.
- Cache/query fan-out at reverse proxies or backends.
- Backend retention/downsampling/compaction and resolution effects.

### When Should You Use the Backend Query API Directly?

If the backend supports **Prometheus-compatible `/api/v1/query(_range)`** or has a distributed query engine, Grafana can use that backend as a data source. This can be much better suited for long-range queries because queries are processed closer to the data. Do not assume all remote-write-capable backends support **`remote_read`** or a **full PromQL Query API**; the two capabilities are independent.

### “Successful Remote Read” Does Not Prove Local TSDB Has Data

If the reader runs:

```promql
demo_remote_requests_total{cluster="course-lab"}
```

and the query returns samples, the reason can simply be that the remote endpoint returned the data; the reader **never scraped the exporter** and **never wrote** those samples into local blocks. This scenario will be proven in the lab.

## 16. Security and Access Control for Remote Storage

Remote write often sends **labels identifying infrastructure, services, routes, namespaces**, and sometimes accidentally user IDs, query URLs, or sensitive labels. Treat this as data sent to **a system outside the local cluster** and apply organizational access and storage policies.

### Minimum Requirements

1. Use HTTPS/TLS/mTLS when traffic crosses untrusted networks.
2. Configure authorization and tenant isolation on the **receiver/query backend**, not only blocking at the source.
3. Do not commit bearer tokens/passwords directly to Git; use secret files, workload identity, Vault, or an appropriate secret manager.
4. Do not expose a remote-write receiver to the Internet uncontrolled. An ingest endpoint can incur heavy **resource and cardinality costs** and is easily abused.
5. Filter PII, raw URLs, and user IDs at instrumentation before metrics are scraped/forwarded.
6. Limit series/sample rate, request size, max labels, and retention per tenant if supported by the backend.
7. Check TLS CA, certificates, proxy routing, and network policies; do not use `insecure_skip_verify` just to “silence errors”.
8. Monitor access logs/usage and delete/retain data according to compliance policies.

### Auth Fragment Using a Secret File

```yaml
remote_write:
  - url: https://metrics.example.invalid/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /run/secrets/remote-write-token
    tls_config:
      ca_file: /etc/ssl/certs/ca-certificates.crt
```

The secret file and CA must actually exist and be mounted with least-privilege read permissions. This is a **design example**, not a ready-to-run config without secrets. Do not embed real tokens in markdown, alert annotations, `curl -v`, or logs.

### Lab Uses HTTP Only Within a Docker Network

In the hands-on section, the receiver accepts HTTP on a local Docker Compose network and host ports bind to `127.0.0.1`. This is only a simulation to observe data flow; do not reuse it as-is as a public production remote-write service.

## 17. Lab Architecture: Three Prometheus Instances with Three Separate TSDBs

To demonstrate clearly, the lab uses:

```text
                 GET /metrics
Python exporter --------------> Prometheus SOURCE
                                   │ local TSDB
                                   └── remote_write → Prometheus RECEIVER
                                                       │ receiver TSDB
Prometheus READER ←── remote_read /api/v1/read ────────┘
       │ local TSDB contains self-scrape only
       └── /api/v1/query → learner / Grafana
```

### Why Three Prometheus Instances Instead of Two?

If the source both `remote_write`s to and `remote_read`s from the same receiver that receives source samples, queries could read the same data from **local** and **remote**. That makes it hard to prove “remote-read data is not automatically written locally” and introduces overlap risk.

With **three servers**:

- **SOURCE** scrapes the exporter, writes to local TSDB, and remote writes **only two demo metrics**.
- **RECEIVER** does not scrape the exporter; it receives remote write and writes to **its own** TSDB.
- **READER** does not scrape the exporter; it has remote read pointing to the receiver and a local TSDB storing **self-monitoring**, not recording demo metrics via scrape.

A demo metric appears on READER via `/api/v1/query` because of **remote read**, not because reader became a local replica of SOURCE/RECEIVER.

### Prerequisites and Scope

The lab is for Linux/macOS/Windows with Docker Compose, requiring at least three Prometheus containers and one Python container. Each Prometheus instance has its own volume and config; only synthetic data is used. There is no authentication/TLS on the Docker network, so **do not use it on open networks**.

### Expected Results

| Where Queried | Demo Metric Visible? | `cluster` Label | Source |
| --- | --- | --- | --- |
| SOURCE `:9090` | Yes, when scrape UP | Usually **absent** in local series (only external label set) | Source TSDB |
| RECEIVER `:9091` | Yes, after remote-write sends succeed | **`cluster="course-lab"`** | Receiver TSDB |
| READER `:9092` | Yes, when remote-read works | **`cluster="course-lab"`** | Read via remote-read from receiver |

Do not expect receiver/reader to see a new sample **at the exact same millisecond** as source: remote write is an asynchronous stream, and remote read also depends on network/receiver query.

## 18. Creating the Lab Directory and Python Exporter

On Linux/macOS or a POSIX terminal with Docker Compose:

```bash
mkdir -p prometheus-remote-storage-lab/config
mkdir -p prometheus-remote-storage-lab/exporter
cd prometheus-remote-storage-lab
```

File structure you will create:

```text
prometheus-remote-storage-lab/
├── compose.yaml
├── config/
│   ├── source.yml
│   ├── receiver.yml
│   └── reader.yml
└── exporter/
    └── exporter.py
```

On PowerShell, create the equivalent directories with the appropriate tool. These files are **lab inputs described in the lesson**, not files created inside the module repository itself.

### Creating `exporter/exporter.py`

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

STARTED = monotonic()


def expose():
    elapsed = max(0, int(monotonic() - STARTED))
    lines = [
        "# HELP demo_remote_requests_total Simulated HTTP requests.",
        "# TYPE demo_remote_requests_total counter",
        (
            'demo_remote_requests_total{route="/checkout",'
            'method="GET"} ' + str(3 * elapsed)
        ),
        (
            'demo_remote_requests_total{route="/checkout",'
            'method="POST"} ' + str(1 * elapsed)
        ),
        "# HELP demo_remote_queue_depth Simulated queue depth.",
        "# TYPE demo_remote_queue_depth gauge",
        'demo_remote_queue_depth{route="/checkout"} 7',
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is supported")
            return

        data = expose()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Expected Data

| Metric | Labels from Exporter | Value / Semantics |
| --- | --- | --- |
| `demo_remote_requests_total` | `route="/checkout",method="GET"` | Counter increasing ~3 req/s |
| `demo_remote_requests_total` | `route="/checkout",method="POST"` | Counter increasing ~1 req/s |
| `demo_remote_queue_depth` | `route="/checkout"` | Constant Gauge 7 |

Source Prometheus automatically adds `job="demo-exporter"` and `instance="exporter:8000"` on the scrape path. Receiver can receive additional external labels `cluster` and `replica` on the remote write path.

### Why Use Both a Counter and a Gauge?

The difference lets the lab verify both **sample transfer** and **PromQL computation**:

```promql
sum by (method) (
  rate(demo_remote_requests_total[1m])
)
```

returns approximately **3** and **1** once enough samples exist; while:

```promql
demo_remote_queue_depth
```

returns a Gauge of **7**. When reader can query both, we know it receives **suitable raw data** to compute PromQL itself, rather than merely receiving a fixed pre-aggregated number from the receiver.

## 19. Configuring SOURCE: Scrape, Local TSDB, and Remote Write

Create `config/source.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s
  external_labels:
    cluster: course-lab
    replica: writer-a

scrape_configs:
  - job_name: source-self
    static_configs:
      - targets: ["source:9090"]

  - job_name: demo-exporter
    scrape_interval: 5s
    metrics_path: /metrics
    static_configs:
      - targets: ["exporter:8000"]

remote_write:
  - name: receiver-lab
    url: http://receiver:9090/api/v1/write
    remote_timeout: 10s
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_remote_requests_total|demo_remote_queue_depth'
        action: keep
```

### What Will Be in SOURCE Local TSDB?

Source scrapes both self-metrics (`source-self` job) and the exporter (`demo-exporter` job). Because `write_relabel_configs` only applies **after local ingest**, source **retains** self-metrics such as `up` and `prometheus_tsdb_head_series`.

### What Is Sent to RECEIVER?

Only samples whose metric name matches:

```text
demo_remote_requests_total
demo_remote_queue_depth
```

The remote receiver is **not** sent source's `up` or `prometheus_*` metrics in the lab because `write_relabel_configs` `keep` excludes them from the **outbound path**. This avoids creating overlapping data with the receiver's self-scrape.

### Why Is the Remote URL `receiver:9090` Instead of localhost?

In a Docker Compose network, the service name `receiver` resolves to its container. Inside the source container, `localhost:9090` is **source** itself, not receiver. The URL must be:

```text
http://receiver:9090/api/v1/write
```

Do not use `http://127.0.0.1:9091` inside the source container thinking 9091 is the receiver's port on the host. Port 9091 is published **for browser/curl access from the host**, not needed for container-to-container communication.

## 20. Configuring RECEIVER: Separate TSDB and Enabling Remote Write Receiver

Create `config/receiver.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: receiver-self
    static_configs:
      - targets: ["receiver:9090"]
```

This receiver **has no `demo-exporter` scrape job**. It will only see the demo metrics when **`remote_write` from source** successfully delivers samples.

### Enabling the Remote-Write Receiver Endpoint

In the Compose file below, receiver runs with the command-line flag:

```text
--web.enable-remote-write-receiver
```

This flag opens the receive endpoint:

```text
POST /api/v1/write
```

using the Remote Write protocol. **By default the receiver endpoint is disabled** on a standard Prometheus server. If you forget the flag, source may report 404/fail to send data. Do not confuse this with `--web.enable-admin-api` or `--web.enable-lifecycle`—neither is needed for the lab and both carry risk if exposed to public networks.

### Is This a Recommended Production Long-Term Backend?

No. Using a Prometheus server to **receive remote write** is only an exercise demonstrating protocol/TSDB behavior. In production, a Prometheus remote-write receiver **does not by default provide the semantics and scale/dedup/tenant isolation capabilities of a dedicated distributed remote-storage system**. Evaluate a real storage backend with retention, replication, quotas, and HA.

## 21. Configuring READER: Remote Read, No Application Scraping

Create `config/reader.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: reader-self
    static_configs:
      - targets: ["reader:9090"]

remote_read:
  - name: receiver-lab
    url: http://receiver:9090/api/v1/read
    remote_timeout: 30s
    read_recent: true
```

### Why Does Reader Still Have a Local TSDB?

Reader is a **Prometheus server** with the `reader-self` self-scrape job. It ingests its own metrics into its local TSDB, but **does not scrape `demo-exporter`**. Therefore, reader being able to query `demo_remote_requests_total` happens solely via **`remote_read`**, not because data was copied into local TSDB via remote read.

### Why `read_recent: true`?

The lab needs to query samples close to the time they were just scraped/remote-written. If reader kept the default `false`, remote read might not be invoked for ranges where Prometheus expects local storage to have enough data; queries for current data from reader **could return empty** even when receiver already has samples. `true` makes reader ask receiver for recent data as well.

In production, if a reader both ingests application metrics locally and remote-reads that same data, enabling `true` can increase query cost and overlap. Hence **only use `true` when you know why**.

### Is the `/api/v1/read` Endpoint Available by Default?

Prometheus server exposes the `/api/v1/read` remote read endpoint by design for remote-storage integration. It is **different** from the `/api/v1/write` remote-write receiver endpoint, which requires an enablement flag. Do not add `--web.enable-remote-write-receiver` to reader just to use `remote_read`; reader does not receive remote-write in this lab.

## 22. Docker Compose: Four Containers, Three Separate Volumes

Create `compose.yaml`:

```yaml
services:
  exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  source:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/source.yml:/etc/prometheus/prometheus.yml:ro
      - source-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - exporter
      - receiver

  receiver:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9091:9090"
    volumes:
      - ./config/receiver.yml:/etc/prometheus/prometheus.yml:ro
      - receiver-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
      - --web.enable-remote-write-receiver

  reader:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9092:9090"
    volumes:
      - ./config/reader.yml:/etc/prometheus/prometheus.yml:ro
      - reader-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - receiver

volumes:
  source-data:
  receiver-data:
  reader-data:
```

### Port Map

| Service | Host Port | Purpose |
| --- | --- | --- |
| SOURCE | `127.0.0.1:9090` | View local TSDB/scrapes |
| RECEIVER | `127.0.0.1:9091` | View samples delivered by remote-write |
| READER | `127.0.0.1:9092` | Query via remote read |
| Python exporter | Not published to host | Scraped only by source over Compose network |

`depends_on` does not verify that receiver is ready. Source may attempt to send before receiver is ready and will retry via the remote-write queue. In the lab, we observe state after the services stabilize. Production deployments need clearer health checks/restarts/rolling changes.

### About Image Versions

The two image tags are fixed examples for the hands-on environment, **not** claims that they are the latest. In practice, verify versions and pin digests/security patches if policy requires. The lab uses unauthenticated HTTP in a private network; host API ports bind only to loopback—do not use this config for an internet-facing service.

## 23. Validating and Starting the Lab

From inside `prometheus-remote-storage-lab` after creating all four files:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool source \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool receiver \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool reader \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
```

### Checking Prometheus Readiness

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9091/-/ready'
curl -fsS 'http://127.0.0.1:9092/-/ready'
```

If an endpoint is not ready, check Compose logs and config mounts. Then open the three UIs:

- SOURCE: `http://127.0.0.1:9090`.
- RECEIVER: `http://127.0.0.1:9091`.
- READER: `http://127.0.0.1:9092`.

In SOURCE, **Status → Targets** should show `job="demo-exporter"` UP once the HTTP exporter is ready. In RECEIVER/READER, you **should not see target `demo-exporter` in the scrape targets list**, because those Prometheus servers do not scrape the exporter.

### Verifying Loaded Configurations

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9091/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9092/api/v1/status/config'
```

In JSON `data.yaml`, SOURCE must have `remote_write` and `external_labels`; READER has `remote_read` and `read_recent:true`; RECEIVER only needs self-scrape config (the receiver flag is on the **command line**, not in YAML config). Do not rely solely on host files: verify the **effective config loaded by Prometheus**.

### When Receiver Does Not Have Data Immediately

Remote write is asynchronous, and the exporter must be scraped successfully. Confirm in order:

1. SOURCE scrape is UP.
2. Raw demo metric is present on SOURCE.
3. SOURCE remote-write queue does not report sustained send failures.
4. RECEIVER has remote-write receiver enabled and does not report HTTP 404/405/auth errors.
5. Demo metric appears at RECEIVER after a batch is sent.
6. READER queries it via remote read.

Do not debug queries by guessing when step (1) has not yet succeeded.

## 24. Experiment 1: The Same Metric Across Local, Receiver, and Reader

### A — On SOURCE, View the Local Metric

```bash
curl -fsSG \
  --data-urlencode 'query=demo_remote_queue_depth{job="demo-exporter"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect **one Gauge series**, value `7` with labels `job="demo-exporter"`, `instance="exporter:8000"`, and `route="/checkout"`. Labels `cluster`/`replica` **do not necessarily** appear on the local metric because they are `external_labels`.

### B — On RECEIVER, View the Forwarded Metric

```bash
curl -fsSG \
  --data-urlencode 'query=demo_remote_queue_depth{job="demo-exporter",cluster="course-lab",replica="writer-a"}' \
  'http://127.0.0.1:9091/api/v1/query'
```

Expect **one Gauge series**, value `7`, with added external labels `cluster` and `replica`. If missing, investigate remote write from SOURCE to RECEIVER; do not confuse this with remote read, since receiver does not yet involve reader.

### C — On READER, View the Metric via Remote Read

```bash
curl -fsSG \
  --data-urlencode 'query=demo_remote_queue_depth{cluster="course-lab",replica="writer-a"}' \
  'http://127.0.0.1:9092/api/v1/query'
```

Expect one series value `7`, labels matching receiver. **READER has no job scraping the exporter**. Data appears via the remote read path, not by copying blocks/samples to the local TSDB.

### D — Query Counter Rates from All Three Servers

SOURCE:

```bash
curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_remote_requests_total{job="demo-exporter"}[1m]))' \
  'http://127.0.0.1:9090/api/v1/query'
```

RECEIVER:

```bash
curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_remote_requests_total{cluster="course-lab"}[1m]))' \
  'http://127.0.0.1:9091/api/v1/query'
```

READER:

```bash
curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_remote_requests_total{cluster="course-lab"}[1m]))' \
  'http://127.0.0.1:9092/api/v1/query'
```

Expected once enough samples exist for `rate`:

| `method` Label | Approximate Throughput |
| --- | ---: |
| GET | 3 requests/s |
| POST | 1 requests/s |

These are **Counter rate estimates**; initial scrapes without two samples may return empty vectors, and queue lag may mean receiver/reader do not yet have the very latest samples. Do not expect all three responses to have identical timestamps/values when queried at three different moments.

## 25. Experiment 2: External Labels and Remote-Write-Only Filtering

SOURCE config:

```yaml
global:
  external_labels:
    cluster: course-lab
    replica: writer-a

remote_write:
  - url: http://receiver:9090/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_remote_requests_total|demo_remote_queue_depth'
        action: keep
```

### Comparing a Self-Monitoring Metric

On SOURCE:

```promql
up{job="source-self"}
```

Expect local data. On RECEIVER, try:

```promql
up{job="source-self"}
```

Expect **no `source-self` series**, because the `write_relabel_configs` rule dropped `up` on the outbound remote path. RECEIVER can still have `up{job="receiver-self"}` from its own self-scrape; that is different data.

### Why Is This Test Important?

If an operator only checks that SOURCE queries return `up` and assumes `up` also exists in the central backend, dashboards/alerts running on remote may go silent. `write_relabel_configs` must be reviewed against the **downstream consumers' metric contract**.

### Changing an External Label After Running

If `replica: writer-a` changes to `replica: writer-b`, the receiver may record **a new series** because the labelset changed. Historical data for `writer-a` remains until retention expires; hardcoded selectors `replica="writer-a"` will not see new samples. When changing a label contract, plan migration, HA dedup, and monitoring dashboards accordingly.

## 26. Experiment 3: Observing That Remote Read Does Not Persist to Local TSDB

READER's `scrape_configs` contains only:

```yaml
- job_name: reader-self
  static_configs:
    - targets: ["reader:9090"]
```

and has neither `remote_write` nor the `demo-exporter` job. Therefore:

1. `demo_remote_*` data on READER comes from `remote_read`.
2. Querying Prometheus reads raw series from RECEIVER and computes PromQL.
3. That data is **not added to READER's local blocks** merely by being queried.

### A Controlled Failure Test

Only in an **isolated lab**, never in production:

```bash
docker compose stop receiver
```

Then try on READER:

```bash
curl -sS -iG \
  --data-urlencode 'query=demo_remote_queue_depth{cluster="course-lab"}' \
  'http://127.0.0.1:9092/api/v1/query'
```

Depending on Prometheus/remote-read error handling and request timing, the query may **return an error** (HTTP/JSON error) or fail to provide remote data; do not expect remote samples to remain stored locally on reader. If READER ingested demo data from another ingestion source (not this lab), results could differ.

Restore receiver:

```bash
docker compose start receiver
```

Once receiver is ready and remote-write backlog recovers, reader queries can see data again. **Note that source continues scraping and queuing remote-write while receiver is down**, so this experiment simultaneously creates a temporary outage on the remote-write path; observe both sides.

## 27. Experiment 4: When Receiver Fails, SOURCE Local Still Retains Data

Still in the lab, after stopping receiver, query on SOURCE:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_remote_requests_total{job="demo-exporter"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

If the exporter is still UP and local TSDB is healthy, SOURCE **continues receiving local samples** even when it cannot send remotely right away. Simultaneously check on SOURCE:

```promql
prometheus_remote_storage_samples_pending
```

```promql
increase(prometheus_remote_storage_samples_retried_total[5m])
```

```promql
increase(prometheus_remote_storage_samples_failed_total[5m])
```

**Explanation:** rising pending indicates backlog; retried can increase due to transient errors; `failed_total` across Prometheus versions typically counts **non-recoverable send failures**, and should not be equated with all retries. Metric labels may include `remote_name`, `url`, or config name depending on version; inspect raw series before aggregating.

### When Receiver Recovers

```bash
docker compose start receiver
```

Watch pending samples drop and receiver resume receiving samples. **There is no guarantee all samples will recover** after any long outage: this depends on queue/WAL retention, backoff, post-recovery throughput, and receiver capacity.

### Comparing Three Meaningful Outcomes

| Observation Point | When Receiver Is Down | When Receiver Recovers |
| --- | --- | --- |
| SOURCE local | Continues receiving demo samples if scrape is healthy | Still has them |
| SOURCE remote-write queue | Pending/retries may rise, backlog grows | Can drain |
| RECEIVER TSDB | Receives no new samples during outage | Starts receiving batches when source resends |
| READER remote_read | Queries may error/fail to fetch demo data | Queries can see data once receiver is ready |

**No scenario in the table automatically turns reader into local storage for demo samples.**

### Inspecting HTTP Status Instead of Only HTTP 200

When debugging remote read, use `curl -i` to inspect headers/status if a query fails. For remote write, sending raw JSON with `curl` to `/api/v1/write` is **not** a valid protocol test. Instead inspect source remote-write metrics and receiver logs/status, or use a real client/protocol compliance test when needed.

## 28. Monitoring the Remote Write Path: Backlog, Throughput, and Failures

Remote write requires **self-monitoring metrics**, not just `up` on the source Prometheus or local `/api/v1/query` health.

Common metric names of the Prometheus remote-write client (verify against your actual version):

```promql
prometheus_remote_storage_samples_pending
```

```promql
rate(prometheus_remote_storage_samples_in_total[5m])
```

```promql
rate(prometheus_remote_storage_succeeded_samples_total[5m])
```

```promql
rate(prometheus_remote_storage_samples_retried_total[5m])
```

```promql
rate(prometheus_remote_storage_samples_failed_total[5m])
```

### Reading by Meaning, Not Just Name

| Metric / Group | Question | Caution |
| --- | --- | --- |
| `samples_pending` | How many samples are waiting for remote write? | Low pending does not prove receiver has full historical data |
| `samples_in_total` | How much data enters the queue? | May already be filtered by `write_relabel_configs` |
| `succeeded_samples_total` | Which samples were counted as sent successfully? | Not every backend has the same durability semantics |
| `samples_retried_total` | How many samples had to be retried? | Retries do not automatically mean lost data |
| `samples_failed_total` | How many samples had non-recoverable failures? | Some failures/rejections may appear at the receiver or another layer |
| Queue shards/desired shards | Is concurrency hitting its limit? | Increasing shards does not guarantee receiver can handle it |
| Send duration/batch metrics | Is slowdown in network or receiver? | Depends on labels/version |
| Highest sent timestamp | How close to wall clock has outbound data progressed? | Must distinguish clock/time skew from silent source |

### Measuring Send Lag

In Prometheus versions that expose `prometheus_remote_storage_highest_timestamp_in_seconds`, you can use:

```promql
time() - prometheus_remote_storage_highest_timestamp_in_seconds
```

The expression shows the gap between the **PromQL engine's wall clock** and the highest timestamp the remote-write client recorded as sent, per the metric/version semantics. It is **not proof that the backend is durable/replicated**, and is misleading if upstream metrics are legitimately silent or clocks are skewed.

If the metric does not exist in your version, do not assume a value of 0; check raw `/metrics` and the replacement metrics in that release.

### Measuring Throughput at the Receiver to Cross-Check

On RECEIVER, you can query `demo_remote_requests_total` or self-monitoring ingestion metrics to confirm data actually arrived. Do not rely solely on `samples_succeeded_total` on SOURCE as the only verification; a resilient pipeline requires **cross-checking** between sender and receiver across label/time ranges.

### Conceptual Chart for Identifying Queue Issues

```text
Remote endpoint healthy:
pending       __    __
sent/s        /──────────────
failed/s      0

Remote endpoint slow/down:
pending       / / / / / increasing
sent/s        ──┐___
retried/s     ___/^^^^^

Recovery:
pending       \\____
sent/s        /^^^^^ then settles
```

This is a conceptual sketch, not an actual metric plot. The queue can scale shards and produce different oscillation patterns. To conclude “recovered,” verify **pending returned to normal, highest sent timestamp advances, and receiver queries actually see samples**.

## 29. Evidence-Based Tuning of the Remote-Write Queue

Familiar tuning parameters:

```yaml
remote_write:
  - name: receiver-lab
    url: https://metrics.example.invalid/api/v1/write
    queue_config:
      capacity: 10000
      max_shards: 8
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
```

**These values are illustrative for reading configuration**, not mandatory recommendations. Check the schema/`promtool` of your running version and measure before rollout.

### `capacity`

Increasing `capacity` adds buffer room **per shard**; it can help absorb bursts but increases RAM and makes resharding/recovery slower. Do not increase it to millions just to mask a chronically slow receiver.

### `max_shards`

Increasing it can send more batches concurrently, but:

- Receiver may be overloaded by concurrency.
- Network/proxy may rate-limit.
- Memory increases because each shard has its own queue/buffers.
- Some backends/tenants have throughput caps; adding shards will not beat a quota.

### `max_samples_per_send`

Larger batches can reduce HTTP request count but increase request body size, latency, and memory. If a proxy has body limits, overly large batches trigger HTTP 413 or timeouts. Watch send duration histograms and receiver errors.

### `batch_send_deadline`

With low sample rates, waiting for the deadline helps fill batches. Shorter deadlines increase request frequency; longer deadlines increase latency. Optimize for dashboard freshness requirements and network cost.

### Backoff/Retry

Backoff prevents request floods when a receiver fails. However, queues do not have infinite memory, so prolonged outages require **alerting and remediation**, not just raising backoff and hoping no data is lost.

### Caution About Retrying Every HTTP 4xx

A 400 from out-of-order/duplicate samples or a 401 from an invalid token will **not heal itself** via retries. Other codes such as 429 have retry policies when configuration and receiver align. Client protocol/backend version determines behavior; do not infer backwards from a single HTTP status number.

## 30. Time Consistency, Retention, and Backfill

### Sample Timeline

Suppose:

```text
09:00 - source scrapes sample A
09:00 - local query sees A
09:01 - remote queue sends A
09:01 - receiver ingests A
09:01 - reader remote_read query sees A
```

This order is only a **happy-path scenario**. When receiver is down:

```text
09:00 - local has A
09:01 - remote write retries, receiver does not have A yet
09:30 - remote receiver returns
09:30+ - backlog drains if samples remain within WAL/recovery window
```

Latest remote queries can **lag behind local** due to the pipeline. Design SLOs for **data freshness**, not only API availability.

### When Local Retention Deletes Blocks

If source retains 2 days locally and receiver retains 180 days, a sample from 10 days ago is gone from local source but may remain in remote. However, **after a long outage or misconfigured filter**, receiver may be missing those samples while source has already expired them. Remote write does not automatically re-copy old blocks to fill gaps.

### Remote Read Does Not Backfill Automatically

A reader querying 10 days back via remote read sees the samples. Querying **does not create local TSDB blocks** for those 10 days. When the remote endpoint goes down, reader does not automatically serve yesterday's queried data as durable local storage today.

### Recording Rules and Historical Reports

Recording rules running on source can produce local derived series, and **`remote_write`** will send them if allowed by filters. If only raw metrics are sent, reader can compute PromQL at query time; if recorded metrics are sent, receiver gets precomputed series at each evaluation timestamp.

A remote-write receiver receiving late or replayed samples does **not cause recording rules on source/reader to automatically re-evaluate historical timestamps**. Plan separate backfills if SLO reports require recomputing historical data.

### Choosing Retention by Need

| Where Data Is Kept | Goal | Things to Verify |
| --- | --- | --- |
| Local source TSDB | Fast debugging, local alerts, recent queries | Disk, retention, data loss on node failure |
| Remote receiver | Long-term storage, multi-cluster centralization | Durability, replication, long-term cost |
| Querying reader TSDB | Self-scrape/own metrics only, in this lab | Does not persist samples read from remote |
| Object storage blocks (backend-dependent) | Block shipping/archival and long retention | Not the default remote-write queue |

## 31. HA, Duplicate Series, and Labels Across Clusters

### Two Sources Scraping the Same Target

```text
Prometheus A → remote_write → backend
Prometheus B → remote_write → backend
```

If A and B scrape the same exporter, the time series are identical from a business perspective, but timestamps do not match exactly due to scrape schedules. Receivers typically need **HA dedup logic** if one logical time series is desired; do not delete the `replica` label expecting interleaved writes to the same labelset to work properly.

### Identity-Preserving Labelsets

A reasonable contract includes:

```text
cluster
environment
namespace
job
instance
service
replica (depending on HA/dedup topology)
```

Not every label above is needed on every metric. What matters is that **each independent source has a non-colliding identity**, and backend dedup knows which label denotes only the replica.

### Common Mistakes

- **Missing `cluster`**: two clusters send identical `job/instance` labelsets.
- **Having `replica` without dedup**: total throughput queries can double-count.
- **Dropping `instance` via write relabel**: loses source identity and risks collisions.
- **Changing `team`/`cluster` between versions**: history splits into distinct series identities.
- **Recording metrics with unstandardized units**: same metric name has ms in one cluster and seconds in another, corrupting aggregations.
- **Adding raw URL/user ID**: remote write cardinality and network cost spike.

### Do Not Use Remote Write as an HA Sync Protocol

Remote write is not a distributed consensus/leader election protocol. Receiver accepts samples, while choosing a healthy replica, deduplicating, HA failover, and query fan-out are the responsibility of the **backend/architecture**. If storage does not support dedup, configure to avoid double ingestion or adjust queries with evidence.

## 32. When to Choose Agent Mode Instead of Server + Remote Write?

For some edge deployments, you only need to scrape and forward metrics centrally without local PromQL/rules or long retention. Prometheus **Agent mode** is an architecture designed for this workflow, with storage/write paths and query capabilities distinct from server mode.

| Criterion | Server Mode with Remote Write | Agent Mode |
| --- | --- | --- |
| Local PromQL queries | Yes, in server mode | Does not provide the same full server TSDB/query engine |
| Recording/alerting rules | Can evaluate locally | Does not provide the same server rule engine |
| Local retention blocks | Has local TSDB | Limited to agent storage/WAL model |
| Sending metrics to backend | Yes | Yes; core focus of Agent |
| Backend dependency for viewing data | Can query locally when backend fails | Typically depends on querying at the backend |
| Operations | Useful when local alerts/debugging are needed | Useful when simple scrape/forward is desired |

**Do not replace server with Agent just to save disk** if you rely on local recording rules, alerting rules, or local Grafana queries. Check specific features, flags, WAL behavior, scaling, and failure modes for your Prometheus version before migrating.

## 33. Runbook: Remote Write Not Arriving, Remote Read Returning No Data

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| SOURCE has data, RECEIVER does not | Queue not sent yet, wrong endpoint, receiver disabled | Source remote-write metrics/logs, receiver flag |
| `404` on remote_write | Wrong path or receiver flag not enabled | `/api/v1/write` and `--web.enable-remote-write-receiver` |
| `401/403` | Token, mTLS, RBAC, or tenant mismatch | Gateway auth/access logs (redact credentials) |
| TLS certificate error | Wrong CA/trust store/SNI/hostname | Certificate chain, server name, secret mounts |
| `400` from receiver | Payload/protocol, duplicate/out-of-order, invalid labels | Receiver logs and HTTP error category |
| `415` | Unsupported Protobuf content type/version | Sender `protobuf_message` and receiver capabilities |
| `429` | Receiver quota/rate limit | Ingest limits, tenant quota, retry policy |
| `5xx`, network timeout | Overloaded receiver, DNS, network, proxy | Connectivity, receiver health, pending/retries |
| Pending samples rising | Receiver slow/down or send rate too low | Queue shards, send latency, resource saturation |
| Pending drops while receiver lacks history | Old data passed WAL recovery, filtered, or failed send | Compare timestamps, reject counters, receiver query |
| SOURCE has `up`, RECEIVER lacks `up` | Filtered by `write_relabel_configs` | Check source write relabel |
| RECEIVER has metric, READER empty | `read_recent:false`, required matchers, remote-read error | Reader config/query time/logs |
| READER query reports network error | Cannot reach receiver or wrong URL | `receiver:9090/api/v1/read` and reader logs |
| READER reports no data for recent query | `read_recent` not suitable | Intentionally enabled in lab reader |
| READER has data while local TSDB does not | Remote read only serves queries | Expected by design, not a bug |
| Grafana data source only shows recent | Grafana still points to local source | Check data source/backend query path |
| Total throughput doubled | Two HA replicas sending data, missing dedup | External labels, backend HA config |
| Series collide across two clusters | Missing `cluster` / identity labels | Review source/external/write labels |
| Receiver query slow over long ranges | Storage/query scale or remote read pulling too many raw samples | Narrow selector breadth, use distributed query engine |
| Remote read returns strange results in overlap | Overlapping local/remote labelsets and timestamps | Compare raw series at each place, scope query |
| Rules on source do not see remote-only data | Source lacks remote_read or rules only query local | Review query topology and rule locations |
| Receiver has Counter but p95/alerts differ | Sample lag, resets, separate recording rule schedules | Compare raw time ranges and evaluation timestamps |
| Remote read client fails after backend change | Protocol/chunk/headers/version mismatch | Receiver docs, supported response types |

### Step 1 — Identify the **Failing Path**

Split into three cases:

1. **Scrape/local ingest failure:** SOURCE lacks the demo metric.
2. **Remote write failure:** SOURCE has the metric but RECEIVER lacks it or lags heavily.
3. **Remote read failure:** RECEIVER has the metric but READER cannot retrieve it.

Do not change all three configs at once. Each failure requires **locating the first broken link** in the data chain.

### Step 2 — Check SOURCE Local Scrape

```promql
up{job="demo-exporter"}
```

```promql
demo_remote_requests_total{job="demo-exporter"}
```

If the source has not emitted the metric, there are no samples to remote write. Check exporter port, `metrics_path`, labels, `metric_relabel_configs`, scrape errors, and TSDB ingestion counters.

### Step 3 — Check the Remote Write Queue

```promql
prometheus_remote_storage_samples_pending
```

```promql
increase(prometheus_remote_storage_samples_failed_total[10m])
```

```promql
increase(prometheus_remote_storage_samples_retried_total[10m])
```

If a metric does not exist on this Prometheus version, read actual self-metrics before writing replacement queries. When authoring alerts, distinguish **missing metric** from a counter with value 0.

### Step 4 — Read Logs Safely

In the lab:

```bash
docker compose logs --tail=80 source
docker compose logs --tail=80 receiver
docker compose logs --tail=80 reader
```

Identify HTTP status, DNS/timeouts, TLS, partial writes, rejected samples, and active flags/config. **Never paste logs containing bearer tokens, tenant IDs, or sensitive labels to public systems**.

### Step 5 — Compare Actual Data on Receiver vs Source

```promql
# On SOURCE
demo_remote_queue_depth{job="demo-exporter"}
```

```promql
# On RECEIVER
demo_remote_queue_depth{cluster="course-lab"}
```

If RECEIVER is empty, check `write_relabel_configs`, receiver flag, and queue. If RECEIVER has data without the expected labels, check external labels and label conflicts.

### Step 6 — Check Remote Read Independently

```promql
# On READER
demo_remote_queue_depth{cluster="course-lab"}
```

Check remote read endpoint, `read_recent`, `required_matchers`, query time range, and TLS/auth. If READER query errors, do not call it “local TSDB lost data” when local reader never ingested demo metrics.

### Step 7 — Investigate Missing Historical Data

Compare timestamps from source and receiver, when the queue stopped sending, WAL recovery/truncation, and source/receiver retention. Prolonged remote-write backlogs can exceed recovery limits, and remote read does **not** recover samples that never reached the receiver.

### Step 8 — Control Performance

If the queue is slow, check receiver capacity, CPU/RAM/network, send latency, shards, and batch size. If remote read is slow, inspect raw series volume/regex, time range, query timeout, backend index, and whether a distributed query engine is needed.

### Step 9 — Handle HA/Labels

Compare `cluster`/`replica`/`instance` across SOURCE, RECEIVER, and READER. If HA duplicates exist, establish a dedup policy; do not drop labels arbitrarily to “silence alerts,” as this can collide time series and corrupt data.

### Step 10 — Save Evidence and Verify Recovery

After fixing, verify **SOURCE raw**, **receiver raw**, **reader query**, pending backlog, and dashboards/alerts over the same time window. Save regression tests for remote endpoint config, labels, and the error classes encountered.

## 34. Hands-on Exercises with Answers

### Exercise 1 — Data Direction

Does `remote_write` send or receive samples?

**Answer:** Source Prometheus **sends** time series samples to the configured receiver. This interface does not make the receiver sync back to the source's TSDB.

### Exercise 2 — What Does Remote Read Do?

Does `remote_read` copy all series into the local TSDB for offline querying later?

**Answer:** **no**. It fetches raw series/chunks for query execution; that data is not ingested by default into local blocks/WAL simply because it was read once.

### Exercise 3 — Must Both Be Enabled Together?

Once `remote_write` is enabled, can Prometheus automatically query remote storage?

**Answer:** no. `remote_read` is an **independent** configuration; additionally, Grafana can use the remote backend's Query API directly if the backend supports it.

### Exercise 4 — Does Local TSDB Remain?

A server-mode Prometheus enables remote write and keeps scraping applications. Do local metrics disappear right after sending succeeds?

**Answer:** **no**. Local TSDB head/WAL/blocks and local retention continue operating. Remote write does not delete samples after the receiver accepts them.

### Exercise 5 — Does Remote Write Guarantee 180 Days of Data?

Source sets `remote_write` to a backend without knowing the backend's retention config. Can you conclude data is kept for 180 days?

**Answer:** no. Receiver retention and durability are **independent**; you must verify the storage backend, replication, quotas, and retention policy.

### Exercise 6 — WAL and Queue

Which component of the source Prometheus does remote write pull data from?

**Answer:** it reads from the **WAL** via a tailer and pushes batches into queues/shards to send to the remote endpoint. Looking at local TSDB blocks does not mean there is a command sending all historical blocks.

### Exercise 7 — Source Has Data, Receiver Is Empty

In the lab, SOURCE queries `demo_remote_queue_depth` and gets 7, but RECEIVER is empty. In what order should you investigate?

**Answer:** inspect source remote-write queue/logs, `write_relabel_configs`, URL `receiver:9090/api/v1/write`, receiver flag, receiver logs, and time lag; do not start by modifying reader's `remote_read`.

### Exercise 8 — Source Local Keeps `up`, Receiver Does Not

Why does the lab receiver lack `up{job="source-self"}` even though SOURCE has it?

**Answer:** `write_relabel_configs` only `keep`s `demo_remote_*` metrics; `up` stays in SOURCE's local TSDB but is not sent to the receiver.

### Exercise 9 — External Labels

SOURCE has external label `cluster=course-lab`, yet local `demo_remote_requests_total` lacks that label while RECEIVER has it. Is this a bug?

**Answer:** not necessarily. `external_labels` are applied on integration paths such as remote write; locally scraped metrics are not automatically tagged with them in the same way.

### Exercise 10 — Docker Hostnames

Why must the source container call `http://receiver:9090/api/v1/write` instead of `http://127.0.0.1:9091/api/v1/write`?

**Answer:** `127.0.0.1` inside a container is that container itself. `receiver:9090` is the service DNS name on the Compose network; port `9091` is the host-published port, not the receiver's internal port.

### Exercise 11 — Remote-Write Receiver Flag

SOURCE gets HTTP 404 when sending `/api/v1/write` to the Prometheus receiver. What configuration should be checked?

**Answer:** verify the receiver actually supports remote write and has `--web.enable-remote-write-receiver` enabled, along with the right URL/path and proxy routes. Do not substitute `--web.enable-admin-api`.

### Exercise 12 — `read_recent`

A READER scrapes no application metrics and only `remote_read`s RECEIVER. Queries for current samples return empty when `read_recent:false`. Why does the lab set `true`?

**Answer:** `read_recent:true` allows querying remote for near-present time ranges where Prometheus might otherwise assume local is complete when `false`.

### Exercise 13 — `required_matchers`

Reader has `required_matchers: {cluster: prod-eu}`. Will a query containing only `service="checkout"` send a remote read to that endpoint?

**Answer:** **no**, per the required equality matchers policy; lacking `cluster="prod-eu"`, reader may skip that remote source. Do not conclude the backend lost data solely from an empty vector.

### Exercise 14 — Does Remote Read Run PromQL on the Backend?

In traditional Prometheus remote-read, where is `sum(rate(Counter[5m]))` evaluated?

**Answer:** the **querying Prometheus** fetches raw series/chunks from remote and evaluates `rate`/`sum`. This is why remote read has scaling limits for broad queries.

### Exercise 15 — Why Not Enable `read_recent:true` Everywhere?

A server has both local and remote containing the same series. What are the risks?

**Answer:** higher raw-data transfer load, query latency, and **overlapping/duplicate series** handling. You need a query topology/label contract strategy, rather than treating remote read as a transparent cache.

### Exercise 16 — Stopping the Receiver

The lab receiver is stopped. SOURCE still scrapes the exporter UP. Does SOURCE local stop receiving metrics immediately?

**Answer:** **no**, if local TSDB/scraping remains healthy. The remote-write queue can backlog/retry independently of the local path.

### Exercise 17 — When Receiver Is Down for a Long Time

Is every sample in the backlog guaranteed to be resent after days of downtime?

**Answer:** **no**. WAL retention/truncation, queue memory, max throughput, and failure policies limit recovery. Monitor lag and check for data gaps at the receiver.

### Exercise 18 — Pending Counter

What does a steadily rising `prometheus_remote_storage_samples_pending` indicate?

**Answer:** the number of samples waiting for remote write is increasing. Causes include slow/down receiver or network, shard saturation, or send errors; inspect retries/failures/send durations/receiver health.

### Exercise 19 — Retried vs Failed

Does rising `samples_retried_total` prove the remote lost data?

**Answer:** **no**. Retries are retransmission attempts that may succeed afterward. Non-recoverable failures and checking receiver samples/timestamps relate to data loss.

### Exercise 20 — HA Double Count

Two Prometheus replicas scrape the same application and remote-write with `replica=a`/`b` labels. How can `sum(rate(requests_total[5m]))` on a backend without dedup go wrong?

**Answer:** it can **double-count throughput** across the two replica series. You need backend-supported dedup policy or appropriate query/grouping; remote write does not dedup on its own.

### Exercise 21 — Historical Data Before Enabling Remote Write

SOURCE has TSDB blocks from six months ago. Today `remote_write` is added. Does receiver automatically receive all six months?

**Answer:** **no**. Remote write primarily tails the WAL and is not a tool to automatically import all past TSDB blocks. Backfill/migration requires a separate workflow.

### Exercise 22 — JSON Payloads

Can you POST `{"metric":"requests_total","value":1}` to `/api/v1/write` and treat it as a valid remote-write request?

**Answer:** **no**. Remote write uses binary protobuf, corresponding encoding/headers, and message schemas; plain HTTP JSON is not the protocol's wire format.

### Exercise 23 — Agent Mode

A team only wants to scrape at the edge and ship metrics centrally, with no need for local recording/alerting/queries. Which architecture is worth considering?

**Answer:** **Prometheus Agent mode** may fit, though you must check the version's query/rule/storage limits and outbound path. Do not replace server mode if you still rely on local PromQL/alerts.

### Exercise 24 — What Defines a Successful Lab Test?

SOURCE sees Gauge 7, RECEIVER sees Gauge 7 with `cluster="course-lab"`, READER queries Gauge 7 despite not scraping the exporter. What can be concluded?

**Answer:** this proves **local scrape → remote_write → receiver TSDB → remote_read → PromQL query** works in the lab. It does not prove production durability, HA, security, long-term retention, or multi-million-series scale.

## 35. Remote Storage Design and Deployment Checklist

### A. Architecture and Data Ownership

- [ ] Identified **which Prometheus scrapes**, which Prometheus/backend **receives remote write**, and where **PromQL runs**.
- [ ] Understood `remote_write` is an **outbound write path** from WAL/queues, not a full migration of TSDB blocks.
- [ ] Understood `remote_read` is a **remote raw-data read path** for the query engine, not importing samples into local head.
- [ ] Not assuming enabling remote write automatically enables remote read or vice versa.
- [ ] Separate retention contracts defined for local source, backend, and query reader.
- [ ] Defined SLOs for data delivery lag and historical completeness, not merely checking receiver UP.
- [ ] Chosen between **direct Grafana backend query API** and Prometheus `remote_read` based on cost/compatibility.
- [ ] With multiple clusters, verified `cluster`, `replica` labels, and HA dedup semantics.
- [ ] Not using remote write as distributed consensus, bit-for-bit backup, or replication of rules/Alertmanager state.

### B. Source and Queue Configuration

- [ ] `remote_write` placed at **top-level** in `prometheus.yml`, URL matches the remote-write receiver path.
- [ ] Not confusing `/api/v1/write` with `/api/v1/query`, `/api/v1/read`, or `/metrics`.
- [ ] `write_relabel_configs` reviewed per metric to forward; aware local TSDB keeps samples filtered from remote.
- [ ] `external_labels` carry accurate cluster/replica identities and do not override data from other environments.
- [ ] Ran `promtool check config` on the exact Prometheus version.
- [ ] Checked effective config and verified endpoints are reachable under network policy.
- [ ] `capacity`, `max_shards`, `max_samples_per_send`, `batch_send_deadline` have tuning/baseline justification.
- [ ] Queue memory and series cache fit within RAM budget without unbounded shard/batch increases.
- [ ] Alerts configured for pending backlog, retry/failure rates, and send lag appropriate to the version.
- [ ] Plan exists for receiver outages exceeding WAL/recovery limits.
- [ ] Aware `remote_write` does not guarantee backfilling historical blocks predating configuration.

### C. Receiver, Remote Read, and Query Correctness

- [ ] Actual receiver supports the chosen remote-write protocol/Protobuf version.
- [ ] If the receiver is a lab Prometheus, `--web.enable-remote-write-receiver` is enabled within environment limits.
- [ ] `remote_read` is configured only when the backend supports a remote-read endpoint.
- [ ] `read_recent` chosen intentionally; lab reader does not scrape applications, so it uses `true`.
- [ ] When `required_matchers` is used, dashboards/queries include the required equality matchers.
- [ ] Not assuming remote-read queries execute full PromQL on the backend; measured raw series volume and query frontend RAM.
- [ ] Checked local/remote data overlap, differing labels, and double-counting risk.
- [ ] Tested remote-read timeouts/network failures and understood impact on query API/Grafana.
- [ ] Checked Counter `rate`, recording/alerting rules, and data lag when remote data arrives late.
- [ ] For long-range/distributed queries, evaluated a suitable backend query engine instead of pulling huge raw series into one Prometheus.

### D. Security and Data Hygiene

- [ ] Receiver protected with TLS/auth/tenant isolation, ingest rate/cardinality limits, and query permissions.
- [ ] No hardcoded tokens in YAML/Markdown/command history or verbose logs.
- [ ] TLS verification not disabled to bypass certificate errors.
- [ ] PII, user IDs, raw URLs/query strings, or trace IDs excluded from high-cardinality metric labels.
- [ ] Real deduplication, replication, and backup/restore mechanisms in place if DR/HA is required.
- [ ] Unauthenticated remote-write receiver not exposed to the Internet.
- [ ] Production TSDB never stopped/deleted/restarted just to run lab checks.

### E. Lab Verification and Operations

- [ ] SOURCE/RECEIVER/READER have separate configs and **separate TSDB volumes**.
- [ ] SOURCE scrapes `demo-exporter` UP and queries two Counters + one Gauge.
- [ ] RECEIVER does **not** scrape the exporter itself; it receives demo metrics only via remote write.
- [ ] READER does **not** scrape the exporter; it sees demo metrics only via `remote_read`.
- [ ] Source local metric may lack external labels while receiver/reader show `cluster="course-lab"`.
- [ ] `write_relabel_configs` keeps demo metrics but does not forward `up{job="source-self"}`.
- [ ] Measured send lag and matched labels/timestamps across source, receiver, and reader.
- [ ] When receiver stops in lab, source keeps scraping locally and remote-write queue shows backlog/retries.
- [ ] When receiver recovers, verified backlog drain **and** actual data arrival at receiver.
- [ ] When remote read fails, empty data is not interpreted as “metric missing at source”.
- [ ] Runbook and regression tests exist for endpoint, auth, filters, HA labels, retention, and receiver outages.

## 36. Wrapping Up the Lab, References, and Conclusion

### Stopping Containers Safely

Inside `prometheus-remote-storage-lab`:

```bash
docker compose down
```

This command stops/removes containers/networks but **does not delete named volumes by default**. If rerun later with the same volumes, receiver may already contain old metric samples while the Python exporter restarts its Counter from 0. Prometheus will handle resets and retention per its semantics; the new lab will no longer be completely clean. To start fresh from scratch, use a **new Compose project/volumes** avoiding host port conflicts, or clean up *only lab volumes with verified ownership*. **Never run `docker compose down --volumes` on production or any project whose data origin is uncertain.**

### Answers in One Table

| Question | Conclusion |
| --- | --- |
| What does `remote_write` do? | Sends samples from WAL/queue to an external receiver |
| What does `remote_read` do? | Fetches samples/chunks from remote for the PromQL engine |
| Does enabling write enable read? | **No** |
| Does it delete local TSDB after write? | **No** |
| Does querying remote read import data locally? | **No** |
| Does write automatically send old blocks? | **No full historical backfill by default** |
| Does remote endpoint down immediately stop scraping? | No if local scrape/TSDB is healthy, though queue may backlog |
| Does WAL buffer forever? | **No**; prolonged outages risk losing unsent samples |
| Do external labels appear in local queries? | Not automatically on raw local series just from configuring external labels |
| Does HA remote write auto-dedup? | **No**; determined by backend/contract |
| When is `read_recent:true` used? | When remote data is truly needed for ranges expected to be complete locally |
| Does remote read run distributed PromQL? | **Not in the standard model**; Prometheus evaluates PromQL over fetched raw data |
| What does Prometheus receiver need? | Flag `--web.enable-remote-write-receiver` in the lab |
| What to choose for production long-term storage? | A backend with retention, replication, query/dedup, and security meeting SLOs |

### Official Documentation

- **Prometheus Storage — remote read/write overview, data paths, and receiver endpoints:** https://prometheus.io/docs/prometheus/latest/storage/
- **Prometheus Configuration — `remote_write`, `remote_read`, queues, and HTTP auth/TLS:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus Remote Write Tuning:** https://prometheus.io/docs/practices/remote_write/
- **Prometheus Remote-Write 1.0 specification:** https://prometheus.io/docs/specs/prw/remote_write_spec/
- **Prometheus Remote-Write 2.0 specification and compatibility notes:** https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/
- **Prometheus native histograms:** https://prometheus.io/docs/specs/native_histograms/
- **Prometheus HTTP API `/api/v1/query` and `query_range`:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **PromQL querying basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Prometheus configuration flags/receiver enablement:** https://prometheus.io/docs/prometheus/latest/command-line/prometheus/

The `latest` documentation may describe versions, Protobuf message types, and metrics not yet supported on your current server/backend. In particular, Remote-Write 2.0 and changes to metadata/exemplars/native histograms must be tested end-to-end on the **specific sender and receiver**, rather than relying solely on a YAML file passing syntax validation.

**Conclusion:** `remote_write` and `remote_read` are two complementary integration directions for the local TSDB, **not two names for the same feature**. In server mode, Prometheus still scrapes and writes to local head/WAL/blocks; `remote_write` reads from the WAL, queues, and sends to a receiver, with potential lag and backlog/sample-loss risk during prolonged outages. `remote_read` allows querying Prometheus to fetch raw samples/chunks from a remote endpoint to evaluate PromQL, but **does not copy them into a local TSDB**. Scaling observability across multiple clusters requires clear label/external-label and dedup design, independent retention, queue/receiver monitoring, and query limits, verified with real samples across **SOURCE → RECEIVER → READER**. Understanding those boundaries enables Grafana, recording/alerting rules, TSDB, and long-term storage to work together without confusing scraped data with sent data or remotely read data.
