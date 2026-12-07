# WAL Reading, Queues, Shards, and Batching Flow to Receiving Systems

A Prometheus Server scrapes 80,000 samples/second. Data is still queryable in the local TSDB, yet charts in the central metrics store lag 15 minutes behind real-time data. The remote storage endpoint occasionally returns HTTP 429/503; the shard count gradually rises and the queue grows fuller. Should you increase `max_shards`, `capacity`, `max_samples_per_send`, or reduce load on the receiver side? If the network drops for an extended period, will the WAL hold samples forever to resync later?

Answering accurately requires understanding the **remote write data path**: each `remote_write` destination has a **queue manager** reading records from the **Write-Ahead Log (WAL)**, reconstructing series labels, partitioning samples across **shards**, forming **batches**, and sending them over HTTP to a **Remote-Write-compatible receiver**. When a shard stalls, backpressure can block WAL reading for that destination. When the backlog grows large, limits on how long data survives in the WAL pose a **risk of losing samples at the remote side**, even though the local TSDB still retains historical data.

This lesson belongs to the **Remote Storage** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module, covering time series collection via scraping, discovery, and relabeling through PromQL, TSDB, Grafana, recording/alerting rules, and performance/cardinality management. The focus **is not how to query from remote storage** but **the mechanism for pushing data out with ordering, queues, shards, and batches**, how to verify shipping progress, control errors, and avoid data loss.

**Mental summary:** `scrape → local append/WAL → WAL watcher → per-destination queue manager → per-shard buffer → batch encode/compress → HTTP POST → remote receiver`. Observe both ends of the pipeline: the sender may report successful delivery while the backend has only acknowledged **acceptance**, not necessarily making data immediately queryable if it uses an asynchronous ingestion pipeline.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Draw the exact path from **samples in TSDB/WAL** to one or more remote-write receivers.
2. Distinguish the **physical WAL**, **WAL watcher/reader**, **queue manager**, **shard**, **batch**, and **receiver**.
3. Explain why each `remote_write` configuration has its own queue and why one slow destination does not automatically imply another is slow.
4. Understand the mechanism assigning **the same series to the right shard** to preserve timestamp ordering while multiple series ship in parallel.
5. Properly configure `capacity`, `min_shards`, `max_shards`, `max_samples_per_send`, `batch_send_deadline`, `min_backoff`, `max_backoff`, and `remote_timeout`.
6. Approximate required throughput, batches/second, concurrent shards, and buffer memory under given assumptions.
7. Distinguish **retryable HTTP 5xx/429**, **non-retryable 4xx** errors, partial acceptance cases, and remote-write protocol versions 1 and 2.
8. Explain the relationship between **WAL retention/compaction**, prolonged outages, and the risk of **data loss on the receiver**.
9. Monitor backlog, queue lag, desired/current/max shards, retried/failed samples, batch latency, and receiver acceptance.
10. Build a stage-by-stage runbook for network outages, overloaded receivers, wrong auth/TLS, high label cardinality, and configuration changes.

## 2. Remote Write Data Path Diagram

```mermaid
flowchart LR
    EXP["Application / Exporter"] --> SCR["Scrape / metric relabeling"]
    SCR --> HEAD["TSDB Head + WAL"]
    HEAD --> WAL["WAL reader / watcher"]
    WAL --> Q["Queue manager for remote A"]
    Q --> SH1["Shard 1 queue"]
    Q --> SH2["Shard 2 queue"]
    Q --> SHN["Shard N queue"]
    SH1 --> B1["Batch + encode + HTTP POST"]
    SH2 --> B2["Batch + encode + HTTP POST"]
    SHN --> BN["Batch + encode + HTTP POST"]
    B1 --> REMOTE["Remote-write receiver A"]
    B2 --> REMOTE
    BN --> REMOTE
    WAL --> Q2["Queue manager for remote B"]
    Q2 --> REMOTE2["Remote-write receiver B"]
    HEAD --> QUERY["Local PromQL query"]
```

Prometheus **still scrapes using the pull model** from exporters. Remote write is a **push path after local ingest**, not a replacement for application scraping. In **Server mode**, local PromQL can keep functioning even if a remote receiver is temporarily unavailable; however, remote write backlogs/errors can increase CPU, RAM, and I/O of the same process.

| Layer | Data Held / Processed | Potential Issues |
|---|---|---|
| Exporter, scrape | Exposition samples, target labels | Scrape timeouts, missing metrics |
| Local TSDB Head + WAL | New samples, series references, append log | WAL disk, compaction, ingest pressure |
| WAL watcher | Reads records in order from WAL | Slower than WAL writer, old records aged out |
| Queue manager | Caches series IDs → labels, manages shards | Churn causes cache memory, resharding, reloads |
| Per-shard queues | Buffers samples waiting to send | Buffer full, backpressure |
| Batch sender | Groups samples, encodes protobuf, compresses, HTTP POST | Batches too small/large, retries, timeouts |
| Receiver | Receives, validates, stores/forwards data | 429, 4xx, 5xx, backend queue, ingestion limits |

**Do not confuse `remote_write` with `remote_read`:** remote read retrieves samples from external storage during queries; it is not a worker pushing samples from the WAL.

## 3. How Is a New Sample Appended and Written to the WAL?

Consider:

```text
http_requests_total{job="checkout",instance="checkout-a",code="200"} 1025
```

After scrape/relabel, TSDB identifies **series identity** from metric name (`__name__`) and labels, then appends the sample with a timestamp. The WAL records what is needed for replay, such as series definitions and samples; labels do not need to be repeated as full strings on every sample record.

```text
Series ref 73:
  labels:
    __name__="http_requests_total"
    job="checkout"
    instance="checkout-a"
    code="200"

Sample append:
  series ref=73, timestamp=..., value=1025
```

This is a **logical diagram**, not a byte-for-byte WAL dump. The remote-write reader must map **series reference → labelset** when converting a sample into a network request. This label map is one reason memory usage rises when remote write is enabled, especially when new series appear continuously.

### 3.1. Distinct Roles of the WAL

- **Local TSDB:** the WAL recovers recent appends not yet flushed into persistent blocks.
- **Remote write:** the WAL acts as a sequential source for the watcher to read new samples and enqueue them.
- **The WAL is not an infinite retention message broker:** local TSDB has its own WAL truncation/checkpoint/compaction lifecycle and does not guarantee all data stays readable if a receiver is down for a long time.

Do not view remote write as a system that automatically “reads every historical block and resends them.” Under the standard model, it **follows the WAL append stream**; if a window of data leaves the WAL before the sender reads it, adding shards later will not recreate records already lost from the stream.

### 3.2. WAL Watcher vs WAL Writer

```text
Scrape → WAL writer (writes new samples)
               |
               └→ WAL watcher for remote A → shard queues → receiver A
               └→ WAL watcher for remote B → shard queues → receiver B
```

The writer and watchers maintain **independent progress**. Continued local appends do not guarantee watcher A is keeping up, nor that receiver A has stored the samples. To observe this, check dedicated metrics for WAL-reader progress, backlog, and sent timestamps.

## 4. One or Multiple Remote-Write Destinations?

```yaml
remote_write:
  - name: metrics-primary
    url: https://remote-a.example.internal/api/v1/push
  - name: metrics-secondary
    url: https://remote-b.example.internal/api/v1/push
```

**URLs are illustrative only, not mandatory standard endpoints.** Each receiving product (Prometheus receiver, Mimir/Cortex/Thanos Receive, or managed service) publishes its own path, auth, tenant headers, and limits.

Architecturally, **each `remote_write` entry creates one queue manager**. Each destination has its own configuration, shards, progress, and retries. Thus:

- A receives fast while B stalls, raising B's `samples_pending` while A remains stable.
- A rejects with HTTP 401 auth errors while B accepts 2xx.
- Both fail together if Prometheus's network/DNS is disrupted.
- Prometheus sends identical data to both A and B unless filtered, **doubling total egress** and increasing sender resource use.

Assign a **unique, meaningful `name`** for logs/labels on remote-write metrics. With multiple destinations, inspect metrics by the actual `remote_name`/`url` present in that Prometheus version; do not `sum` all queues and conclude a specific endpoint failed.

### 4.1. Remote Write Is Not One Global Queue

`capacity` and `max_shards` are **per-destination queue settings**, not a single shared queue across all receivers. One slow receiver can consume RAM/CPU and indirectly affect Prometheus, but you should not assume it stalls every independent queue manager.

## 5. Reconstructing Series Labels, External Labels, and Write Relabeling

After reading the WAL, the sender knows the series identity to encode requests. When shipping remotely, **external labels** can be attached and **`write_relabel_configs` are applied after external labels** prior to sending.

```yaml
global:
  external_labels:
    cluster: production
    prometheus_replica: replica-a

remote_write:
  - name: central
    url: https://metrics.example.internal/api/v1/push
    write_relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep
```

**Interpretation:** only series with label `environment` matching `production` are kept for sending to `central`. This is **filtering on the remote write path**; it does not delete samples from the **local TSDB**. If a metric lacks `environment` or the label was altered during scrape/relabel, it is dropped from remote write even though local queries still see it.

**Do not confuse the three layers:**

| Mechanism | When | Effect |
|---|---|---|
| `relabel_configs` in `scrape_configs` | Before scrape / target discovery | Targets and target labels |
| `metric_relabel_configs` | After scrape parse, before local append | Samples kept/dropped **before TSDB** |
| `write_relabel_configs` | Before remote send, after external labels | Samples sent to **one remote destination** |

### 5.1. Labelsets and Sharding

Prometheus must preserve sample timestamp ordering **for the same series** when sending Remote Write. Therefore, sharding assigns samples of a given series to the right sending stream, while different series can travel across many shards in parallel. Do not equate one shard with one exporter, job, or remote destination: **one shard carries many series**, and one remote destination has many shards.

Changing `write_relabel_configs` can reduce queue load to a destination, but it also changes the **set of labels/series visible to the receiver**. Verify dashboards, alerting rules, and backend queries before using filtering to “optimize”.

## 6. Queue Manager: Coordinator of WAL Reading and Sharding

A simplified diagram:

```text
Remote A:
  WAL watcher → queue manager → shard 0: [sample A1, A2, ...]
                               → shard 1: [sample B1, C1, ...]
                               → shard 2: [sample D1, D2, ...]
                                        └→ HTTP batches → A
```

The queue manager is responsible for:

1. Reading records from the WAL and looking up series labels.
2. Applying filtering/labeling policies for that remote-write destination.
3. Distributing samples to shards following rules preserving **per-series ordering**.
4. Adjusting **shard count dynamically** based on ingress rate, backlog, and outbound throughput/latency.
5. Managing batch sends, retries/backoff, metrics, and resharding.

### 6.1. Why Are Multiple Shards Needed?

A receiver or network path may handle each HTTP request with significant latency. With only **one** worker sending sequentially, throughput is capped at samples/batch divided by time per batch. Multiple shards enable **multiple concurrent requests** to the receiver, as long as ordering within each series is preserved.

Example:

```text
Each request holds ~2,000 samples.
One request latency ~200 ms.
One sequential shard theoretical max ~2,000 / 0.2 = 10,000 samples/s.
Eight shards ideally can reach ~80,000 samples/s if receiver/network
handle it without overhead, retries, or backend limits.
```

This is only a **theoretical upper-bound estimate**, not a benchmark. The receiver may hit limits on requests/second, compression/decoding CPU, ingestion rate, or throttling; throughput **does not scale linearly** forever with shard count.

### 6.2. Why Must Per-Series Ordering Be Preserved?

```text
Series {instance="a"}:
  (t1, 100), (t2, 105), (t3, 110)
```

Receivers typically expect samples of a series in **increasing timestamp order**. If t3 arrives before t2 and the receiver rejects out-of-order samples, data is lost/unwritable. Remote-Write 1.0 and 2.0 allow requests for **different series** in parallel, but require samples for **any single series** to be ordered.

During resharding, the queue manager must drain/rebuild appropriately to protect ordering. **Do not distribute individual samples randomly across multiple HTTP workers** if building your own sender or proxy.

## 7. Backpressure: One Full Shard Can Block the WAL Reader

```mermaid
flowchart TD
    W["WAL watcher reads samples"] --> E{"Target shard has capacity?"}
    E -->|Yes| Q["Enqueue sample into shard queue"]
    Q --> B["Batch POST / retry"]
    B --> R["Receiver"]
    E -->|No| BLOCK["Block WAL reading for destination"]
    BLOCK --> LAG["WAL reader lag grows"]
    LAG --> RISK["Risk of record retention expiry"]
```

According to Prometheus's tuning guide, **when a shard queue fills up, reading from the WAL into the shards of that queue manager blocks**. This creates backpressure:

- The queue cannot accept more samples from the WAL.
- Local WAL writer/scrapes may continue advancing, widening the gap between the **newest WAL position** and the **reader position**.
- The longer the backlog persists, the greater the risk that old records vanish from the WAL due to compaction.

**Important:** when viewing `prometheus_remote_storage_samples_pending`, that is the number of samples **waiting inside shard queues** per the metric—it **does not necessarily count all samples not yet read from the WAL by the watcher**. The queue may sit near full without pending growing further because the WAL reader is blocked, while true lag keeps climbing.

### 7.1. Raising Capacity Does Not Fix Chronic Throughput Shortfalls

If ingestion is 60,000 samples/s while the receiver can sustain only 45,000 samples/s:

```text
Backlog grows at rate:
60,000 - 45,000 = 15,000 samples/s
Per minute ≈ 900,000 unsent samples
After 10 minutes ≈ 9,000,000 accumulated backlog samples
```

A queue holding 100,000 total buffered samples only absorbs brief fluctuations; a **chronically** slow receiver causes unbounded backlog unless capacity or input load changes. Raising buffer size alone merely **delays when the reader blocks**, without changing the negative backlog rate.

## 8. Configuring Queue Parameters at the Right Layer

`remote_write[].queue_config` typically includes:

| Parameter | Meaning | Current Prometheus Docs Default* |
|---|---|---:|
| `capacity` | Max buffered samples **per shard** before blocking WAL enqueue | 10,000 |
| `min_shards` | Minimum shards, also used at queue startup | 1 |
| `max_shards` | Maximum parallel shards | 50 |
| `max_samples_per_send` | Max batch size by **sample count** per request | 2,000 |
| `batch_send_deadline` | Max wait between sends when a batch is not full | 5s |
| `min_backoff` | Initial retry delay | 30ms |
| `max_backoff` | Exponential retry delay ceiling | 5s |
| `retry_on_http_429` | Allow retrying 429 throttling (version/config dependent) | false |
| `sample_age_limit` | Drop samples older than limit; 0 means disabled | 0s |

*Defaults described in recent configuration docs; check `prometheus --version` and matching docs before deployment as values may change. `remote_timeout` sits at the **remote-write endpoint level**, not inside `queue_config`.

### 8.1. Recommended Capacity Around 3–10× Batch Size

The tuning guide suggests:

```text
capacity ≈ 3–10 × max_samples_per_send
```

With `max_samples_per_send=2,000`, `capacity=10,000` equals five batches of sample capacity **per shard**. The goal is keeping enough small buffer so the sender does not starve while a request is in flight, without over-allocating RAM.

**Do not confuse:** `capacity=10,000` is **not** the cap for the entire remote-write queue when there are 20 shards. As shard count scales up, total buffer capacity scales too.

### 8.2. Dynamic Sharding

The sender continuously estimates needed shards based on **incoming samples, outstanding count, and send duration**. It scales shards up/down within `min_shards`…`max_shards`. It does not always run at `max_shards`.

Setting `max_shards` too high can:

- Increase RAM buffers and series bookkeeping.
- Create too many concurrent requests, overwhelming the receiver or triggering 429s.
- Increase network/CPU/TLS overhead and resharding instability.

Setting `max_shards` too low can cap throughput even when the receiver and network still have headroom. Inspect **`shards_desired`, `shards`, `shards_max`, latency, and errors** before changing it.

## 9. Complete Illustrative Configuration

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: learning-lab
    prometheus_replica: replica-a

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: [localhost:9090]

remote_write:
  - name: metrics-lab
    url: https://metrics-receiver.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    remote_timeout: 30s
    send_exemplars: false
    send_native_histograms: false
    queue_config:
      capacity: 10000
      min_shards: 1
      max_shards: 10
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
      retry_on_http_429: true
      sample_age_limit: 0s
    tls_config:
      ca_file: /etc/prometheus/certs/ca.crt
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-token
```

**This is an educational template, not a guaranteed runnable config:** `metrics-receiver.example.internal` is a placeholder and works only with a real receiver supporting **Remote-Write 1.0**, TLS, and Bearer auth as configured. `/api/v1/write` **is not a fixed path for every vendor**; some systems use `/api/v1/push` or another endpoint.

Choosing `protobuf_message: prometheus.WriteRequest` illustrates 1.0 compatibility. When a receiver supports 2.0, check format, metadata, histograms, protocol modes/headers, and compatibility policy instead of switching arbitrarily in production.

**Do not mistake `retry_on_http_429: true` for a capacity increase:** controlled retries preserve backlog and retry, but if the receiver continuously throttles, the queue still falls behind; address receiver capacity/quotas or reduce outbound rate.

### 9.1. Syntax Check Before Making Changes

```bash
promtool check config /etc/prometheus/prometheus.yml
```

The command validates structure/syntax; **it does not verify receiver reachability, actual TLS certificate chains, valid tokens, or ingest capacity**. Test URL reachability from Prometheus's network namespace and canary before full rollout.

## 10. Why Does Batching Improve Efficiency?

Sending one HTTP POST per sample creates excessive requests, header overhead, and TLS/CPU/network cost. The remote-write sender **packs many samples into one protobuf request**, compresses it, and sends it. On a shard, a batch may be sent when:

- It reaches `max_samples_per_send`; or
- `batch_send_deadline` elapses even if not full; or
- A flush/drain occurs during resharding/shutdown, depending on runtime behavior.

In practice, the deadline is not a promise that “every sample ships within exactly 5 seconds”: retries/backoff, congested shard queues, slow WAL readers, and network delays can add further latency.

### 10.1. Math of Batches/Second

Suppose you need to send `R=48,000` float samples/s, with each batch up to `B=2,000` samples:

```text
Ideal requests/s if every batch is full = R / B
                                       = 48,000 / 2,000
                                       = 24 requests/s
```

If the receiver averages 250 ms latency per request and each shard sends sequentially, ideal throughput:

```text
One shard = 2,000 / 0.25 = 8,000 samples/s
Ideal minimum shards = 48,000 / 8,000 = 6
```

This is a **rough lower bound**; stability requires headroom for variance, retries, and receiver throttling. If each shard only sends 500-sample batches due to spread traffic/deadlines, estimate using **actual batch size**, not the max.

### 10.2. Choosing `batch_send_deadline`

A destination receiving little data, e.g., 200 samples/s, with `max_samples_per_send=2000`:

```text
With one shard and steady traffic: ~10 seconds needed to fill 2,000 samples.
With batch_send_deadline=5s: batch can ship early with ~1,000 samples.
```

Lowering the deadline can improve delivery latency at the cost of more requests/second; raising it yields fuller batches at the cost of metric delay at the receiver. With workloads spread over many shards, samples **per shard** drop, so batches more frequently trigger on the deadline.

### 10.3. The Protocol Is Not JSON or the PromQL HTTP API

The Remote-Write sender transmits **binary protobuf via HTTP POST** with protocol-supported compression. Do not send JSON like:

```json
{"metric":"up","value":1}
```

to `/api/v1/write` expecting the receiver to accept it. HTTP APIs `/api/v1/query`/`query_range` are the **PromQL read path**, not remote write format. When debugging with `curl`, use it to test readiness/TLS/auth **against appropriate endpoints**, not by crafting a JSON request and concluding Remote-Write is broken due to a 400.

## 11. Retries, Backoff, and Classifying HTTP Responses

Remote write must both prevent data loss from transient errors and avoid overloading the backend. Common categories:

| HTTP / Error | Common Semantics | Action |
|---|---|---|
| `2xx` | Receiver accepted request per contract | Count sent; verify backend data accessibility separately |
| `500/502/503` | Recoverable receiver/gateway error | Retry with exponential backoff within practical limits |
| `429 Too Many Requests` | Receiver throttling | Retry only if policy/version allows; resolve quota/capacity |
| `400 Bad Request` | Bad payload, invalid samples, out-of-order, unsupported content | **Do not retry blindly**; fix protocol/labels/timestamps |
| `401/403` | Missing permissions or bad secret | Fix auth/permissions |
| `404` | Wrong endpoint path | Fix URL/ingress rewrite |
| `415` | Unsupported schema/content type/encoding | Check Remote-Write 1.0 vs 2.0 and encoding |
| Timeout/network refused | Connection lost or receiver unresponsive | Check network, DNS, TLS, `remote_timeout`, and retries |

Under **Remote-Write 1.0**, the spec requires retrying 5xx with backoff; 4xx other than 429 **must not be retried**. Prometheus's implementation includes `retry_on_http_429`: depending on version, the default is typically **false**, so if the receiver frequently returns 429, establish an explicit strategy instead of assuming the sender will always wait and resend.

### 11.1. Exponential Backoff Is Not an Exact Rate Limit

```text
min_backoff: 30ms
max_backoff: 5s

After consecutive errors (schematic):
30ms → 60ms → 120ms → 240ms → ... → max 5s
```

This is a **capped doubling rule**, not exact wall-clock timestamps since code/versions can add jitter plus request wait time up to `remote_timeout`. Backoff slows sending cadence on error, yet backlog still grows if incoming rate exceeds processing capacity.

### 11.2. Distinguishing Retried vs Failed and Dropped

- `samples_retried_total`: samples that hit **transient** send errors and were queued for retry; does not mean all eventually reached the receiver.
- `samples_failed_total`: samples failing due to **non-retryable** errors; typically requires investigating data loss at the receiver.
- `samples_dropped_total`: samples **discarded after reading the WAL prior to sending**, e.g., due to `write_relabel_configs`, sample age, or reference errors, per the `reason` label.
- `enqueue_retries_total`: times enqueueing to a shard queue failed because the queue was full, helping identify backpressure.

**Note:** these metrics count sender-side events, not total missing samples over an entire historical range. In particular, if the reader fell behind and records were removed by WAL compaction before the watcher read them, cross-check **WAL progress** and **receiver coverage**, not just `samples_failed_total`.

## 12. WAL Retention/Compaction Sets the Recovery Bound

Prometheus's tuning guide states that if an endpoint fails to recover after roughly **two hours**, the WAL may have been compacted and unsent samples lost from the Remote-Write stream. Treat this as an **important operational warning**, not an SLA promising Prometheus buffers remote write data for exactly 120 minutes under every condition.

```text
08:00  Receiver down.
08:00–08:10  Shards retry, queues fill, WAL watcher slows down.
08:10–09:00  WAL writer continues appending local metrics.
09:00–10:00  WAL backlog grows steadily.
After long enough:
  WAL checkpoint/compaction may drop records not yet read by watcher.
Receiver recovers, but sender no longer has all records needed to replay.
```

**Risk:** the remote receiver suffers a **data gap** across the outage; local TSDB Server may still retain those samples in blocks per local retention. However, remote write **does not automatically scan historical blocks to backfill** once the corresponding WAL is gone.

### 12.1. Why Doesn't `retention_time=15d` Mean 15-Day Remote Replay?

`--storage.tsdb.retention.time` or local retention settings govern **historical blocks**; the WAL is a journal serving the Head/replay with its own compaction/checkpoint lifecycle. Long local retention **does not infinitely extend** remote write recovery.

When backfill is needed after WAL loss, use a **dedicated backfill workflow** supported by the receiver/remote-write tooling with checks for ordering, duplication, and sample types. **Do not manually delete the WAL or forge HTTP requests to “re-read blocks.”**

### 12.2. How Does `sample_age_limit` Affect the Outbound Path?

```yaml
queue_config:
  sample_age_limit: 30m
```

This setting instructs the sender **not to send samples older than 30 minutes**. Useful when a receiver only accepts recent data and you want to shed catch-up backlog, but it intentionally **accepts losing older data at the remote**.

Leaving `sample_age_limit: 0s` (default) means the sender **applies no age-based drop policy via this setting**. That **does not** keep the WAL forever, bypass backend limits, or fix prolonged outages.

### 12.3. Does Recovery Require More Throughput Than Incoming?

Suppose an outage builds a 10-million-sample backlog. When the receiver returns:

```text
New incoming               = 30,000 samples/s
Sustained remote outbound  = 50,000 samples/s
Spare throughput           = 20,000 samples/s
10M backlog / 20,000       ≈ 500s ≈ 8 minutes 20 seconds
```

This is the **ideal backlog drain time** assuming the WAL still holds all records, the receiver ingests steadily, there are no retries/resharding overhead, and 50,000 samples/s is throughput **to that same destination**. If outbound is only 25,000 samples/s, the backlog keeps **growing by 5,000/s**, unable to “catch up” even after the network outage ends.

## 13. Remote Write 1.0 and 2.0: Wire Format Compatibility

Two settings to verify before changing receiver/protocol:

```yaml
# Select 1.0 format (default in many current Prometheus releases).
protobuf_message: prometheus.WriteRequest
```

```yaml
# Use only when both sender and receiver support 2.0 format.
protobuf_message: io.prometheus.write.v2.Request
```

The Remote Write 2.0 specification still carries **experimental** status in the referenced documentation (October 2026); some details may continue evolving. Never assume a “Prometheus-compatible” receiver supports every new schema/header. Check docs and **run an end-to-end canary**.

| Aspect | Remote-Write 1.0 | Remote-Write 2.0 |
|---|---|---|
| Protobuf message | `prometheus.WriteRequest` | `io.prometheus.write.v2.Request` |
| Compression | Snappy block per 1.0 spec | Snappy mandatory; 2.0 spec adds negotiated encodings |
| Samples/labels | Timeseries and samples, labels sent per request | Symbol table deduplicating strings, structure supporting metadata/start timestamp |
| Metric metadata | Separate `metadata_config` mechanism | Metadata sent inline with message per 2.0 structure |
| Native histograms | Depends on `send_native_histograms`/compatibility | Transmitted natively by default; receiver must support it |
| Written response headers | Not part of 1.0 contract | `X-Prometheus-Remote-Write-*-Written` headers confirming accepted counts |
| Safe format change | When receiver supports 1.0 | Must check `Content-Type`, schema, headers, server policy |

### 13.1. Why Is a 2xx Response Not Enough to Verify Data?

An older reverse proxy/receiver may fail to validate `Content-Type` properly and mistakenly decode a 2.0 request as an empty message while still returning HTTP 2xx. Hence Remote Write 2.0 defines headers counting written samples/histograms/exemplars:

```text
X-Prometheus-Remote-Write-Samples-Written: <count>
X-Prometheus-Remote-Write-Histograms-Written: <count>
X-Prometheus-Remote-Write-Exemplars-Written: <count>
```

These are the spec header names (`<count>` values are placeholders). They confirm what the receiver **accepted** per protocol semantics; **they do not guarantee data was fsynced to disk** or is immediately queryable in a backend with an async pipeline. For HTTP `202 Accepted`, the new spec allows an exception for async receivers that may not know counts immediately.

### 13.2. Receivers Can Return Partial-Write Errors

A batch spanning multiple series may contain some invalid samples. A receiver may accept the valid portion while reporting an error per protocol. If the sender retries the whole request on a transient error, the receiver must handle **idempotency/deduplication** appropriately to avoid duplicate samples. 400 errors from invalid data should not be retried infinitely; inspect labels/timestamps/limits and fix at the source.

**Do not confuse** Remote-Write with `/api/v1/query`, and do not change `protobuf_message` while watching only requests/s. Check source/receiver metrics and end-to-end sample validation.

## 14. Does the Receiver Need Anything Enabled?

Remote write **requires an HTTP receiver speaking the right protocol**. Common systems include:

- Dedicated metrics backends such as Grafana Mimir, Cortex, Thanos Receive, or managed TSDBs, each with its own path/auth/tenant/quotas.
- Prometheus Server exposes the **`/api/v1/write`** receiver endpoint when started with `--web.enable-remote-write-receiver`.

Prometheus docs warn the built-in receiver is not an efficient ingest solution for high-volume push workloads; use it in **labs or controlled volumes**, not as a replacement for scrape architectures or dedicated remote backends.

### 14.1. Lab Pattern Sending to a Prometheus Receiver (Non-Production)

Suppose Prometheus A sends to Prometheus B on a test machine, and B is started with:

```bash
prometheus --config.file=/etc/prometheus/prometheus-b.yml \
  --storage.tsdb.path=/tmp/prometheus-b-tsdb \
  --web.listen-address=127.0.0.1:9091 \
  --web.enable-remote-write-receiver
```

Then A can configure:

```yaml
remote_write:
  - name: lab-b
    url: http://127.0.0.1:9091/api/v1/write
    queue_config:
      max_shards: 2
      max_samples_per_send: 200
      capacity: 1000
      batch_send_deadline: 2s
```

**This works only if A and B run directly on the same host or have suitable port forwarding.** Inside containers, `127.0.0.1` is the container's own loopback, not another container. In multi-container labs, replace with the proper hostname/port and ensure receiver listen/address policies align.

**Safety:** The receiver flag opens a write API; restrict network access, protect with auth/TLS, and never share a production TSDB path across two processes. **Never run two Prometheus instances on the same TSDB directory.**

## 15. Memory, CPU, Network: The Cost of Queues/Shards

Remote write consumes extra resources for:

1. **Series IDs → labels cache** to build requests from the WAL; high cardinality/churn enlarges this cache.
2. **Per-shard queue buffers**; RAM grows with shard count and capacity.
3. **Batch encode buffers** for protobuf/compression and in-flight/retrying requests.
4. TLS, HTTP client connections, remote-write timers, and metadata/exemplar/histogram processing.

The tuning guide notes shard queue RAM cost is **roughly proportional to**:

```text
Number of shards × (capacity + max_samples_per_send)
```

This measures **sample/buffer element counts** for comparing configurations, **not exact RAM bytes**. Total RSS also includes the label cache, Go heap/GC, Head, TSDB mmap, query load, and other destinations.

### 15.1. Comparing Two Configs by Buffer Units

```text
Config A:
  max_shards = 10
  capacity = 10,000
  max_samples_per_send = 2,000
  Upper-bound comparison units ≈ 10 × (10,000 + 2,000) = 120,000

Config B:
  max_shards = 50
  capacity = 50,000
  max_samples_per_send = 5,000
  Units ≈ 50 × (50,000 + 5,000) = 2,750,000
```

Config B has a modeled buffer footprint **roughly 22.9 times** A when scaled to max shards—not meaning RSS rises by an exact factor of 22.9. It can also overload the receiver with 50 parallel sends. If larger batches are needed, consider **lowering `max_shards` or `capacity`** rather than raising all three without bound.

### 15.2. Series Churn Consumes RAM Even When Pending Is Low

If 100,000 new labelsets appear every minute due to `request_id`, the remote-write label cache still tracks those series mappings. The queue may drain quickly with `samples_pending≈0` while RSS climbs from metadata/index/cache churn.

**Solution:** fix instrumentation/source labels, normalize `route`; `write_relabel_configs` reduces remote outbound data, **not local TSDB ingest**, and is no substitute for fixing cardinality at the source.

## 16. Important Sender Metrics to Monitor

On `/metrics` of a Prometheus Server with remote write enabled, check which metric names actually exist. Common names in recent releases include:

| Metric | Type | What to Read |
|---|---|---|
| `prometheus_remote_storage_samples_pending` | Gauge | Samples sitting in shard queues waiting to send |
| `prometheus_remote_storage_samples_total` | Counter | Samples successfully sent per sender |
| `prometheus_remote_storage_samples_retried_total` | Counter | Samples hitting transient errors and retried |
| `prometheus_remote_storage_samples_failed_total` | Counter | Samples failing with non-recoverable send errors |
| `prometheus_remote_storage_samples_dropped_total` | Counter, often with `reason` | Samples dropped after WAL reader before sending |
| `prometheus_remote_storage_enqueue_retries_total` | Counter | Enqueue retries due to full shard queue |
| `prometheus_remote_storage_shards` | Gauge | Active shard count |
| `prometheus_remote_storage_shards_desired` | Gauge | Shards the autoscaler wants |
| `prometheus_remote_storage_shards_max` | Gauge | Configured shard ceiling |
| `prometheus_remote_storage_shard_capacity` | Gauge | Per-shard capacity |
| `prometheus_remote_storage_queue_highest_timestamp_seconds` | Gauge (timestamp) | Highest timestamp enqueued |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Gauge (timestamp) | Highest timestamp successfully sent from queue |
| `prometheus_remote_storage_sent_batch_duration_seconds` | Histogram | Duration of batch send requests |
| `prometheus_remote_storage_bytes_total` | Counter | Compressed bytes sent to remote |

**Version warning:** some older dashboards reference `prometheus_remote_storage_highest_timestamp_in_seconds` or other names; newer releases expose `queue_highest_timestamp_seconds`. Names and labels can change, so **inspect actual `/metrics`** before designing alerts. With histogram samples or exemplars, the server also exposes corresponding `..._histograms_*` and `..._exemplars_*` metrics; do not assume float sample metrics cover all data.

### 16.1. Two Separate Metrics for WAL Position

If your Prometheus build exposes:

```promql
prometheus_tsdb_wal_segment_current
```

```promql
prometheus_wal_watcher_current_segment
```

compare the **WAL writer segment** against the **remote-write WAL watcher current segment** matching labels/queues. A wide segment gap can indicate **a lagging reader**. However, segment index does not translate directly to exact time or sample counts; combine with timestamps, pending, retries, and logs.

**A backlog might not show in `samples_pending`:** when queues fill and block the reader, un-enqueued samples stay in the WAL; therefore also monitor **WAL lag** and **receiver sent timestamps**.

### 16.2. Filter by the Right Queue Labels

Remote write metrics typically carry labels like `remote_name` or `url` depending on build. Example filter:

```promql
prometheus_remote_storage_samples_pending{
  remote_name="metrics-lab"
}
```

Use only if the server actually exports `remote_name="metrics-lab"`. Do not aggregate across remote destinations when hunting a broken receiver; if you need a sum, title the panel “**total pending across all destinations**”, not “unique unsent samples”.

## 17. PromQL Queries for Monitoring Queues and Throughput

**Pending samples per remote destination:**

```promql
prometheus_remote_storage_samples_pending
```

**Successful samples/s:**

```promql
rate(prometheus_remote_storage_samples_total[5m])
```

**Retried samples/s:**

```promql
rate(prometheus_remote_storage_samples_retried_total[5m])
```

**Permanently failed samples over 15 minutes:**

```promql
increase(prometheus_remote_storage_samples_failed_total[15m])
```

**Dropped samples by reason:**

```promql
sum by (remote_name, reason) (
  rate(prometheus_remote_storage_samples_dropped_total[5m])
)
```

In practice, verify whether `remote_name`/`reason` exist; if the metric lacks a label, PromQL grouping still runs cleanly without automatically identifying the source. **Drops from intentional relabeling** must be separated from drops due to age/unknown references; they carry very different severity.

**Shard count vs desired/max:**

```promql
prometheus_remote_storage_shards
```

```promql
prometheus_remote_storage_shards_desired
```

```promql
prometheus_remote_storage_shards_max
```

If `shards_desired` consistently exceeds `shards_max` while pending/lag rises, you may be hitting a concurrency cap; **this alone is insufficient** to blindly raise max because the receiver may be throttling.

### 17.1. Comparing Enqueued vs Sent Timestamps

```promql
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
    -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
```

Units are **seconds of sample timestamp difference** (not HTTP request execution seconds). When the queue receives data with near-present timestamps, a widening gap suggests send lag.

**Very important limitations:**

- If the WAL reader **blocks before enqueueing** new samples, `highest_timestamp_seconds` can stall while the WAL writer keeps advancing; the difference above **does not capture backlog sitting outside the queue**.
- If the receiver has never received a sample, sent timestamp may be 0; the expression yields a huge number and needs separate “not initialized” handling.
- If source metrics carry old/future timestamps, the difference does not always equal scrape-to-receiver latency.
- Subtract only matching **remote queue labelsets**; never subtract A's timestamp from B's.

To check **freshness relative to wall clock**:

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

However, this query **reports false staleness when the system stops producing new samples**, or when samples have old timestamps. Use it only when continuous input data is known and timestamp 0 is handled.

### 17.2. Average Batch Latency

```promql
rate(
  prometheus_remote_storage_sent_batch_duration_seconds_sum[5m]
)
/
rate(
  prometheus_remote_storage_sent_batch_duration_seconds_count[5m]
)
```

Units are seconds/batch across observed sends. If the denominator is 0 (no sends), the result does not represent normal latency. For p95 with classic histogram buckets:

```promql
histogram_quantile(
  0.95,
  sum by (remote_name, le) (
    rate(
      prometheus_remote_storage_sent_batch_duration_seconds_bucket[5m]
    )
  )
)
```

Use the classic `_bucket` formula only if the server exports buckets; if exported as a native histogram, use the matching structure/functions. Watch actual labels so destinations are not mixed.

### 17.3. Egress Compressed Bytes/s

```promql
rate(prometheus_remote_storage_bytes_total[5m])
```

Units are bytes/s as recorded by the sender; **not** total wire bytes including all HTTP/TLS headers and retries in every case. With Remote Write 2.0, metadata may be counted alongside data bytes; always read the metric's `HELP` on your actual version.

## 18. Stage-by-Stage Diagnosis Instead of Looking Only at Remote Dashboards

A healthy remote-write pipeline needs **source samples, WAL, a keeping-up reader, unblocked queues, accepted requests, and queryable backend data**. Check in order:

### Stage 1 — Are Samples Entering Prometheus Server?

```promql
up{job="application"}
```

```promql
rate(
  prometheus_tsdb_head_samples_appended_total[5m]
)
```

Confirm scraping succeeds and TSDB appends samples. If `up=0` or target series are absent, this may be a **scrape/discovery/relabeling failure**, not the remote-write queue.

### Stage 2 — Is Remote Filtering Dropping Series?

Inspect `global.external_labels` and `write_relabel_configs`. A series can be locally queryable yet skipped because remote write keeps only `environment="production"` while the exporter lacks that label. Check:

```promql
rate(prometheus_remote_storage_samples_dropped_total[5m])
```

Inspect the `reason` label on dropped samples and compare against your filter policy.

### Stage 3 — Is the WAL Watcher Keeping Up with the Writer?

Compare `prometheus_wal_watcher_current_segment` with `prometheus_tsdb_wal_segment_current` when present, alongside `samples_pending` and `enqueue_retries_total`.

**If the watcher lags while queue pending is not high**, there may be issues reading the WAL, label cache pressure, reloads, or pre-enqueue stages; do not assume the receiver is fine.

### Stage 4 — Are Shards Draining the Queue?

```promql
prometheus_remote_storage_samples_pending
```

```promql
prometheus_remote_storage_shards
```

```promql
prometheus_remote_storage_shards_desired
```

If pending rises steadily, compare sent throughput and HTTP errors. If `shards_desired` exceeds max, parallelism may be constrained; if retries/throttling are simultaneously high, raising shard count can **make the receiver worse**.

### Stage 5 — Are Requests Succeeding or Retrying/Failing?

```promql
rate(prometheus_remote_storage_samples_total[5m])
```

```promql
rate(prometheus_remote_storage_samples_retried_total[5m])
```

```promql
increase(prometheus_remote_storage_samples_failed_total[15m])
```

Cross-check sender logs and receiver access logs/metrics to distinguish HTTP 429, 5xx, 401/403, or 400 invalid samples. **Do not watch only `samples_total` rising** and assume the receiver got every series; only a subset of samples might be getting through.

### Stage 6 — Can the Receiver Query the Data?

On the **receiver's own read backend**, query a test metric with a stable identity in the right tenant/namespace. For example:

```promql
up{job="prometheus",cluster="learning-lab"}
```

A sample carries `cluster` only if external labels were attached, not dropped by `write_relabel_configs`, and preserved by the backend. An empty query may result from **wrong tenant header/query tenant, ingest delay, rules/retention/relabeling**; verify both request acceptance and the read datasource.

**End-to-end criterion:** seeing the sample with right labels/timestamps on the receiver, latency within SLO, and zero unintended failures/drops.

## 19. Operational Evidence Matrix

| Stage | Healthy Sign | If Abnormal, Ask |
|---|---|---|
| Scrape and append | `up`/append rate matches baseline | Is target/relabel/local TSDB failing? |
| WAL writer | Appending and rotating segments normally | Disk full, slow I/O, WAL replay? |
| WAL watcher | Reading near writer, not steadily falling behind segments | Blocked by queue? Reader worker error? |
| Label cache | Cardinality/churn within bounds | Dynamic labels, OOM, eviction/reload? |
| Queue | Pending fluctuates and drains | One shard full? `enqueue_retries_total` rising? |
| Shards | Desired/current/max not pinned for long | Does receiver have headroom? |
| Batch | Normal latency/batch size | Deadline, network, `remote_timeout`? |
| HTTP sender | Low retries, permanent failures near 0 | 429, 5xx, 400, TLS/auth? |
| Receiver | Accepting samples accurately | Tenant/labels/quotas/ingestion backlog? |
| Freshness | Remote receives near-real-time samples | Old source timestamps, WAL lag, or query delay? |

**Do not collapse everything into a single “remote write health = 1” signal.** An HTTP 200 API response from the receiver proves only one layer; sender warnings may show partial filtering or loss even as the receiver accepts some batches.

## 20. Resharding: Changing Shard Count While Sending

The queue manager scales shards up/down as workload shifts. This involves:

- **Series-to-shard mapping:** if shard count changes, series may remap to different shards for future samples.
- **Per-series order:** older in-flight requests must be drained/handled cleanly before sending subsequent samples on the new shard mapping.
- **Temporary memory/latency:** during transitions, active queues/buffers can cause throughput fluctuations.
- **Queue restart on reload:** a `remote_write` change can reinitialize queue managers per config reload behavior; inspect logs and actual destinations.

**Mistake:** seeing `shards` drop or fluctuate and locking `min_shards=max_shards=50` for “stability.” That increases memory and request rates unnecessarily; verify **desired shards, incoming/s, outbound/s, and batch duration** first.

### 20.1. Warning on Raising `max_shards` When Backend Is Overloaded

Suppose remote returns 429 on 80% of requests. Raising `max_shards: 20 → 60`:

1. Sender can spawn even more concurrent requests.
2. Already-overloaded receiver returns even more 429s.
3. Retries/backoff escalate and queues fail to drain sustainably.
4. Buffer memory climbs with shard count.

**Right approach:** check **throttling/quotas** on the receiver first. Only if the receiver has headroom and sender concurrency cap is truly the bottleneck should you raise `max_shards` after benchmarking.

## 21. Timeouts and Network Errors

`remote_timeout` belongs to each remote-write endpoint and sets the request deadline to the receiver:

```yaml
remote_write:
  - name: central
    url: https://metrics.example.internal/api/v1/push
    remote_timeout: 30s
```

Do not confuse `remote_timeout` with:

- `scrape_timeout`: how long Prometheus waits for an exporter to return metrics.
- `--query.timeout`: PromQL execution limit.
- `batch_send_deadline`: flush deadline for a partial batch.
- `min_backoff`/`max_backoff`: pause between retries.
- Reverse proxy/server timeouts or receiver-provided `Retry-After`/rate limits.

### 21.1. Long Timeouts Do Not Mean Fewer Lost Samples

If a receiver stalls, each request holds a shard busy until timeout; backlog builds. Raising `remote_timeout` to several minutes keeps concurrency tied up longer without adding processing power. Conversely, too short a timeout causes valid batches to retry repeatedly when backend latency spikes.

**Measure actual batch durations**, gateway read/write timeouts, receiver processing time, and network RTT; pick a balanced value rather than letting senders wait indefinitely.

### 21.2. DNS, TLS, and Access Permissions

| Error | Evidence | Check |
|---|---|---|
| DNS resolution failure | Name resolution failure log | DNS from **sender host/pod** |
| Connection refused | Socket not listening, wrong port | Receiver service, ingress, NetworkPolicy |
| TLS cert invalid | x509/hostname/unknown CA | CA bundle, cert SAN/expiry, SNI |
| HTTP 401/403 | Unauthorized/forbidden | Bearer secret/tenant token, RBAC |
| HTTP 404 | No write route | Endpoint path/ingress rewrite |
| HTTP 415 | Schema/encoding mismatch | Remote-Write 1 vs 2 content type |
| HTTP 429 | Receiver throttling | Quota/ingest capacity/Retry policy |
| HTTP 5xx | Receiver/gateway overload/error | Server logs, availability, capacity |

Do not disable TLS certificate verification with `insecure_skip_verify: true` for a “quick test” in production. Never paste tokens into curl arguments or shell history logs.

## 22. Security and Data Identity at the Receiver

A remote-write request can carry **labels, metric metadata, exemplars, and potentially sensitive operational values**. Protect it with:

1. HTTPS/mTLS or backend-supported authentication.
2. Tokens from files/secret managers (`authorization.credentials_file`) instead of hardcoded plaintext.
3. Tenant isolation at the receiver; never assume tenant A's token can read tenant B.
4. Egress policies/DNS pinning as appropriate; prevent the endpoint from becoming an exfiltration vector.
5. Keep PII out of label values and uncontrolled exemplars.
6. Govern `external_labels` to avoid colliding cluster/replica/tenant identities.
7. Access receiver/query APIs with least privilege and audit logs.

### 22.1. Remote Write Config Using Secrets

```yaml
remote_write:
  - name: production-central
    url: https://metrics.example.internal/api/v1/push
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-write-token
    tls_config:
      ca_file: /etc/prometheus/pki/ca.crt
    remote_timeout: 30s
```

This is a **conditional typical config**: the receiver/proxy must validate Bearer tokens and present a trusted certificate chain. If the backend requires basic auth, mTLS, SigV4, or tenant headers, use the exact mechanism in the backend docs; do not stack conflicting auth methods.

## 23. Server Mode, Agent Mode, and Remote Write

| Aspect | Prometheus Server Mode | Prometheus Agent Mode |
|---|---|---|
| Scrape targets | Yes | Yes |
| Remote write | Yes | Core focus of mode |
| Local queryable TSDB Head/blocks | Yes | Not like Server; Agent uses WAL/log for forwarding |
| Local PromQL/alerting rules | Yes | Not provided like Server mode |
| Where users query data | Prometheus Server or remote layer | Remote backend |
| WAL backlog/outage risk | Yes | Yes, though Agent has its own options/limits |

**Do not copy Server mode WAL replay descriptions verbatim onto Agent mode.** Agent mode uses a WAL format/retention optimized for remote write; consult Agent docs for your version regarding `agent wal` and receiver-outage data handling.

### 23.1. Remote Write Is Not a Long-Term Query Layer

Remote write ships samples to a receiver; Grafana querying can use a separate **backend endpoint** (Mimir/Thanos/managed service). It does not automatically forward Server PromQL queries to the receiver. Dashboards on local Prometheus and on the remote backend can differ due to backlog, relabeling/tenancy, or retention.

## 24. When to Adjust Which Parameter?

| Observation | Investigate First | Consider Adjusting |
|---|---|---|
| Batches too small, high HTTP req/s, healthy receiver | Actual batch size and `batch_send_deadline` | Raise deadline or `max_samples_per_send` with testing |
| Desired shards exceed max, receiver has capacity | Concurrency/latency and network | Raise `max_shards` incrementally, watch RAM |
| Shards near max, receiver returns 429 | Quota/receiver overload | **Do not raise shards first**; reduce rate or raise receiver quota |
| Queue frequently fills briefly, receiver catches up after burst | Burst pattern, `enqueue_retries_total` | Raise `capacity` within RAM budget |
| Queue perpetually full, reader lag growing | Outbound < incoming | Fix sustained bottleneck; buffers do not solve it |
| Heavy retries on transient network errors | Backoff/network health | Tune `min_backoff`/`max_backoff` with benchmarks |
| Permanent failed samples rising | HTTP 4xx, labels/timestamps/schema | Fix **root cause**; never add shards blindly |
| Drops due to `sample_age_limit` | Policy accepting old sample loss | Raise/remove age cap only if WAL/receiver constraints allow |
| High RAM from label cache/churn | Label cardinality, dynamic IDs | Fix instrumentation; do not just shrink batch buffer |
| V2 2xx but empty data | V1 receiver swallowing schema or wrong tenant | Check Written headers, content-type, receiver compatibility |
| Missing data after long outage | WAL records compacted away | Verify gaps, plan controlled backfill |
| Send throughput drops after reload | Queue managers restart/reshard | Check reload logs, replay/queue stats, config diff |

### 24.1. Safe Change Sequence

1. Record baseline **per destination**: samples/s, pending, shards, retries, batch latency, RSS, and receiver ingest.
2. Identify bottleneck: sender CPU/RAM/network, receiver capacity, auth/TLS, or invalid data.
3. Change **one parameter** or a planned dependent pair (e.g., `max_shards` alongside RAM cap).
4. Run canary/realistic load and compare before/after.
5. Observe through reshard/reload settling rather than judging the first minute as steady state.
6. Roll back if backlog, failed samples, latency, or receiver 429/5xx worsen.
7. Document impact on freshness/retention/cost for that endpoint.

## 25. Lab Exercise A — Building an End-to-End Outbound Pipeline

**Goal:** confirm **Prometheus A scrape + append → remote-write WAL queue → Prometheus B receiver → query on B**. This is a low-traffic lab, not a recommended production architecture.

### 25.1. Preparation

- Two Prometheus processes A and B with **separate TSDB paths**.
- Two distinct ports, e.g., A `:9090` and B `:9091`.
- Receiver B started with `--web.enable-remote-write-receiver`, exposed only inside the lab network.
- A has `remote_write` pointing to B with a clear `name`.
- No production tokens/tenants/quotas involved.
- Remember `localhost` is valid only on the same host; in Docker/Kubernetes use service DNS.

### 25.2. File A — Self-Scrape and Send to B

```yaml
# prometheus-a.yml — educational configuration, lab use only.
global:
  scrape_interval: 5s
  external_labels:
    cluster: remote-write-lab
    replica: a

scrape_configs:
  - job_name: prometheus-a
    static_configs:
      - targets: [127.0.0.1:9090]

remote_write:
  - name: lab-to-b
    url: http://127.0.0.1:9091/api/v1/write
    queue_config:
      min_shards: 1
      max_shards: 2
      capacity: 1000
      max_samples_per_send: 200
      batch_send_deadline: 2s
```

### 25.3. File B — Test-Only Receiver

```yaml
# prometheus-b.yml — no remote_write to avoid creating a send loop.
global:
  scrape_interval: 15s

scrape_configs: []
```

### 25.4. Example Commands

```bash
promtool check config /etc/prometheus/prometheus-a.yml
promtool check config /etc/prometheus/prometheus-b.yml

# Two independent lab processes. Can run in two terminals.
prometheus \
  --config.file=/etc/prometheus/prometheus-b.yml \
  --storage.tsdb.path=/tmp/remote-write-lab-b \
  --web.listen-address=127.0.0.1:9091 \
  --web.enable-remote-write-receiver

# Other terminal:
prometheus \
  --config.file=/etc/prometheus/prometheus-a.yml \
  --storage.tsdb.path=/tmp/remote-write-lab-a \
  --web.listen-address=127.0.0.1:9090
```

**Important condition:** run only in a lab with clear filesystems/ports; if paths do not exist yet, prepare mounts/configs first. Never use `/tmp` in production and never share a TSDB directory between processes.

### 25.5. Verification Steps

1. Query `http://127.0.0.1:9090/api/v1/query?query=up` on A: verify self-scrape target.
2. Query `http://127.0.0.1:9090/metrics` for `prometheus_remote_storage_samples_pending`, `samples_total`, and `shards`.
3. Check B readiness: `GET http://127.0.0.1:9091/-/ready`.
4. Query on **B**:

   ```promql
   up{job="prometheus-a",cluster="remote-write-lab"}
   ```

5. Compare timestamps/values of `up` on A and B. Because of queue/batch delay, do not require every timestamp to appear simultaneously in the first second.
6. Watch A's `samples_pending`: normally fluctuates slightly around batch accumulation when receiver is healthy.
7. Stop the lab and clean up data/ports per your environment's safety procedures; never expose the receiver to public networks.

**Success criteria:** A generates samples; A's queue ships successfully; B queries the series with accurate labels and times, not just returning HTTP 200 on readiness.

## 26. Lab Exercise B — Calculating Shards, Batches, and Backlog

### Given Data

```text
Incoming rate (R):        72,000 samples/s
Average batch size (B):    1,800 samples/request
Average request latency:   0.30s
Current shards:            8
capacity/shard:           10,000 samples
max_samples_per_send:      2,000 samples
Receiver max sustainable: 65,000 samples/s
```

### Question 1 — Minimum HTTP Requests/Second

```text
R / B = 72,000 / 1,800 = 40 requests/s
```

This is an **assumed 40 requests/s** if all actual batches average 1,800 samples. Metadata/exemplars/other payloads and uneven traffic change real numbers.

### Question 2 — Ideal Throughput of One Shard

```text
B / latency = 1,800 / 0.30 = 6,000 samples/s per shard.
8 shards ideal = 8 × 6,000 = 48,000 samples/s.
Ideal shards to match R = ceil(72,000 / 6,000) = 12.
```

**However**, the receiver sustains only 65,000 samples/s. Even raising 8 → 12 shards, total actual throughput remains capped around **65,000**, potentially driving 429s/latency up. You cannot sustainably eliminate backlog unless receiver capacity rises or incoming falls.

### Question 3 — How Fast Does the Backlog Grow?

```text
Net backlog growth ≥ 72,000 - 65,000 = 7,000 samples/s.
After 10 minutes: 7,000 × 600 = 4,200,000 samples.
```

Assuming the sender is already tuned to saturate the receiver's 65,000/s capacity. With current 8 shards reaching only 48,000/s in the ideal model, backlog could grow by **24,000/s** before accounting for other bottlenecks.

### Question 4 — Total Queue Buffer Available Now?

```text
8 shards × 10,000 samples/shard = 80,000 samples queue capacity.
If 24,000 samples/s go undrained: 80,000 / 24,000 ≈ 3.33 seconds.
```

**This is purely an “initially empty buffer, zero sends” math exercise**; in reality shards send continuously and samples distribute unevenly, so one shard can fill before total capacity is reached.

### Question 5 — What If `max_shards: 8 → 50`?

Buffer comparison footprint at max shards:

```text
50 × (capacity + max_samples_per_send)
= 50 × (10,000 + 2,000)
= 600,000 sample/buffer units
```

Do not convert directly to 600,000 bytes. Raising shard count also increases concurrent requests and can overload the receiver. **Better answer:** investigate and scale receiver capacity/reduce input; only raise shard count with benchmarks when the receiver truly has headroom.

## 27. Lab Exercise C — Theoretical Outage and Recovery Simulation

**Never intentionally cut production remote-write just to test this lesson.** In the A→B lab from Section 25, you can deliberately stop **B** for a very brief period and observe:

1. Does A continue scraping/appending locally?
2. Does `prometheus_remote_storage_samples_retried_total` rise?
3. Does `prometheus_remote_storage_samples_pending` climb and hit its limit?
4. Does `prometheus_remote_storage_enqueue_retries_total` rise?
5. If the WAL reader blocks, does `queue_highest_timestamp_seconds` stall while local WAL keeps growing?
6. Restart B: how does pending drop and B receive data?
7. Does receiver B miss samples from the outage, or do all remain within the WAL recovery window?

**Keep the outage short and load bounded.** Do not drag it out until WAL compaction drops data just to “prove the 2-hour mark”; analyze long-term risk via Section 12's diagram.

### 27.1. Recovery Calculation Scenario

```text
Local ingest:     20,000 samples/s
Remote outage:    8 minutes
Ideal backlog:    20,000 × 480 = 9,600,000 samples

After recovery:
Remote sustainable send: 40,000 samples/s
New incoming:            20,000 samples/s
Net catch-up:            20,000 samples/s
Ideal drain time:        9,600,000 / 20,000 = 480s = 8 minutes
```

This is an optimistic estimate **assuming no sample drops, WAL retains all records, sender hits throughput, and receiver accepts everything**. Some sample timestamps may age out or hit receiver out-of-order/retention limits; returning 2xx does not prove complete ingestion in every case.

### 27.2. What Happens If the Outage Drags On?

With WAL compaction/retention, the backlog can lose older records. Local TSDB can still query that history, yet **remote write does not automatically backfill from blocks**. Once the receiver recovers, inspect:

- Are there timestamp gaps in the receiver?
- Did the sender report `samples_dropped_total`, permanent failures, or WAL-read issues?
- Is a backfill workflow needed using vendor/supported tools?
- Could backfilling introduce duplicates/out-of-order errors?

Do not try “raising `sample_age_limit` to 30d” thinking it gives 30 days of WAL replay; age limit and WAL retention are separate mechanisms.

## 28. Lab Exercise D — Detecting Protocol Mismatch

### Scenario

Sender A changes configuration:

```yaml
protobuf_message: io.prometheus.write.v2.Request
```

while receiver B only supports 1.0's `prometheus.WriteRequest` format.

### What to Check

1. Does receiver return `415 Unsupported Media Type` or `400 Bad Request`?
2. If returning 2xx, can the receiver actually read samples? Check backend queries.
3. Are `X-Prometheus-Remote-Write-*-Written` headers present per 2.0 spec?
4. Do sender `samples_failed_total`/`samples_retried_total` counters rise?
5. Should you **revert `protobuf_message: prometheus.WriteRequest`** for compatibility or upgrade the receiver?
6. For native histograms, which sample types/schemas does the receiver support? Are send/metadata config changes needed?

### Answer

- **Most accurate:** use the format the receiver explicitly advertises; test a canary and query results back from the receiver.
- HTTP 2xx alone is insufficient proof that the full 2.0 payload was processed.
- Spec 2.0 provides Written headers to verify how many float/histogram/exemplar samples the receiver **accepted**; an exception exists for `202 Accepted` from async receivers.
- Do not blame “remote write network failure” when the root error is **protobuf schema/content type**.
- Do not use `retry_on_http_429` to fix HTTP 415 or 400.

## 29. Lab Exercise E — Analyzing Tuning Decisions

In the following five cases, choose what to do **first**, rather than raising every parameter:

| Observation | Priority Answer |
|---|---|
| `samples_pending` rising, `shards_desired > shards_max`, receiver latency steady, 429≈0 | Try raising `max_shards` step-by-step and measure RAM/receiver throughput |
| `samples_pending` rising, receiver returns heavy 429s, shards near max | Investigate receiver quotas/cause, ease pressure; do not raise shards first |
| Pending spikes briefly during short bursts then drains immediately | Consider modest `capacity` increase, monitor memory |
| Sending 100-sample batches every second over high-latency network | Evaluate raising `batch_send_deadline`/`max_samples_per_send` within freshness SLO |
| `samples_failed_total` rising with HTTP 400 out-of-order | Fix timestamps/labels/receiver constraints, do not retry blindly |

**Additional note:** “desired > max” is an indicator, not proof the receiver has spare capacity. Inspect sender and receiver metrics **for the same time window** and test changes incrementally.

## 30. Real-World Incidents: Distinguishing Three Places Backlog Can Form

### 30.1. Case A — Backlog Inside Shard Queues

```text
samples_pending rising
enqueue_retries_total rising
queue_highest_sent_timestamp_seconds stalled or advancing slowly
HTTP sends failing / receiver slow
```

**Likely cause:** buffers filling due to slow outbound shipping. **Action:** inspect retry codes, batch latency, receiver capacity; increase `capacity` only to absorb brief bursts.

### 30.2. Case B — Backlog Sitting in WAL Before Enqueue

```text
WAL writer segment keeps increasing
WAL watcher current segment falling behind
samples_pending stops climbing because queues are already full
```

**Likely cause:** queue manager under backpressure, reader stalled. **Action:** prioritize restoring outbound flow and watch WAL compaction risk; never conclude “pending stopped rising ⇒ backlog cleared.”

### 30.3. Case C — Receiver Accepted, Yet Queries Lag

```text
Sender samples_total rising and pending near 0
Receiver HTTP 2xx
Backend Grafana/queries do not show new samples yet
```

**Likely cause:** async backend ingestion/query pipeline, wrong tenant, caching, retention, or label filtering. **Action:** monitor receiver ingest lag, verify tenant/query path, compare labels and timestamps.

**Do not label all three cases “remote write queue lag” and raise `max_shards`.** Each location demands different evidence and remediation.

## 31. Troubleshooting Table for WAL, Queues, Shards, and Batches

| Symptom | Hypothesis to Verify | First Evidence / Action |
|---|---|---|
| No remote storage metrics | Remote write not configured, no queue, wrong selector | Check config/reload logs and `/metrics` on the right sender |
| Local `up` fine, receiver lacks metrics | `write_relabel_configs` filter, bad auth/path, queue unsent | Compare source labelsets, remote queue, receiver API |
| `samples_pending` rising steadily | Outbound throughput < incoming | Compare `samples_total` rate, retries, batch duration |
| Pending flat at ceiling while WAL lag grows | One full shard blocking WAL reader | `enqueue_retries_total`, watcher segment |
| `shards_desired` exceeds `shards_max` | Concurrency cap may throttle throughput | Raise only after confirming receiver headroom |
| Shards at max while 429s climb | Receiver throttling/quota | Investigate receiver quotas, do not raise concurrency first |
| Sustained HTTP 5xx | Receiver/backend unavailable | Retry/backoff, capacity, incident response |
| HTTP 401/403 | Bad token or tenant auth | Secrets, auth method, receiver permissions |
| HTTP 400 out-of-order | Invalid timestamps/labelsets/duplicate samples | Compare source timestamps and receiver ordering policy |
| HTTP 404 | Wrong `url` path | Route, ingress path rewrite |
| HTTP 415 on enabling v2 | Receiver does not support new proto/encoding | Content type/schema, revert v1 or upgrade receiver |
| Network/TLS timeout | DNS/CA/firewall/proxy/listener | Test from sender namespace and receiver logs |
| `samples_failed_total` rising | Permanent send failures | Fix root cause, inspect gaps at receiver |
| `samples_dropped_total{reason="..."}` rising | Relabel, age cap, or ref mapping issue | Inspect exact `reason` and filters/labels |
| Sent count rising yet data missing | Receiver async ingest, wrong tenant/query, filtering | Cross-check timestamps/labels/receiver query |
| Receiver outage lasting hours | Unsent WAL records may compact away | Assess gaps, run controlled backfill |
| `samples_pending` low yet RAM soaring | Series cache/churn, queries/mmap, buffers | Head series/churn, Go heap, RSS |
| Send rate drops after config reload | Queue restart/reshard, new auth/url | Diff config, restart logs, watch backlog |
| One remote destination failing, another fine | Each queue has its own config/receiver | Split metrics by `remote_name` |
| `batch_send_deadline` too short | Many small batches, HTTP overhead | Measure batch size, latency, request rate |
| `max_samples_per_send` too high | Large requests/413/timeouts/receiver limits | Check receiver max request size and shrink batch |
| High CPU despite zero queue pending | Protobuf encode/compression, labels, churn | Controlled profiling, network bytes, cardinality |
| Unusual WAL disk growth | High ingest, slow compaction/checkpoint | Local TSDB metrics, disk I/O; never delete WAL manually |

### 31.1. Triage Order When Remote Storage Lacks Data

1. Identify the exact **sender and remote destination**: config `name`, URL, `remote_name`/`url` labels.
2. Confirm **samples exist in local TSDB** at the timestamp in question.
3. Check whether **write relabeling** and external labels dropped or altered the series.
4. Check **WAL watcher/read lag** vs writer and queue logs.
5. Inspect **pending, enqueue retries, desired/current/max shards**.
6. Inspect **samples total/retried/failed/dropped** and HTTP error codes.
7. Check sender **batch duration/bytes, CPU/RAM/network**.
8. Check **receiver ingestion/quotas/tenant** and query the specific sample.
9. If beyond the WAL retention window, confirm gaps and plan backfill.
10. Change `capacity`/`max_shards`/`batch`/`backoff` only after proving the bottleneck.

## 32. Operational Alerts: Set by Baseline and SLO

The following rules are **examples needing label and threshold tuning**, not files to copy straight into production. Verify metrics exist on your version and separate destinations by labels.

### 32.1. Permanent Remote-Write Failures

```yaml
groups:
  - name: remote-write-health
    interval: 1m
    rules:
      - alert: PrometheusRemoteWriteSamplesFailed
        expr: |
          increase(
            prometheus_remote_storage_samples_failed_total[10m]
          ) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Remote write permanently failing to send samples"
          description: "Inspect remote_name/url, receiver HTTP 4xx, payload, and timestamps."
```

**Note:** the expression evaluates increase over a 10-minute window; `for: 5m` requires the query value to stay positive across evaluations. It does not completely prevent false positives across Counter resets/restarts; verify alert source availability.

### 32.2. Sustained Pending Backlog (Illustrative Threshold)

```yaml
- alert: PrometheusRemoteWriteQueueBackedUp
  expr: |
    prometheus_remote_storage_samples_pending > 100000
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Remote write queue backed up for {{ $labels.remote_name }}"
    description: "Pending high; inspect shard capacity, WAL lag, and HTTP errors."
```

**The 100,000 threshold is illustrative**, meaningless for a queue whose total buffer is under 100,000 or for a very large receiver. Pick thresholds from ingest rate, shard count, and freshness SLO; remember `pending` can plateau when the WAL reader blocks.

### 32.3. Unsent Time Gap Growing (Initialized Guard)

```promql
(
  prometheus_remote_storage_queue_highest_timestamp_seconds
    -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds
) > 120
and
prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
```

This expresses **enqueued vs sent sample timestamp gap > 120 seconds**, once the sent timestamp is initialized. It **cannot see un-enqueued WAL backlog**; pair with WAL watcher metrics and receiver coverage. Keep labelsets aligned when using binary vector operators.

### 32.4. Receiver Outages and Missing Metrics

If Prometheus Server goes down completely, it cannot evaluate the rules above itself. A reliable production monitoring setup requires **external observation**: another Prometheus, blackbox checks, a heartbeat/dead-man's switch, or independent receiver monitoring.

**Never convert every “No data” to “0 pending”** in Grafana; if sender `/metrics` stops being scraped, empty remote-write health queries are themselves an incident signal.

## 33. Self-Check Questions

1. **Where does Prometheus remote write get its samples?** From the local TSDB append stream read through the WAL.
2. **Do different `remote_write` URLs share one global queue?** No; each configured destination has its own queue manager.
3. **Is a shard one target or one job?** No; a shard is a sending stream with its own queue holding samples from many series.
4. **Why must samples of the same series be sent in order?** Receivers normally require non-decreasing timestamps to avoid out-of-order rejections.
5. **Does `capacity` limit the whole queue or each shard?** Each shard.
6. **If one shard is full, can that destination's WAL reader keep enqueueing to other shards forever?** No; backpressure can block the entire reader for that queue manager.
7. **Is `max_shards` the active shard count or a ceiling?** A ceiling; active shards adjust dynamically.
8. **Does `max_samples_per_send=2000` mean every HTTP POST always holds 2,000 samples?** No; the deadline can flush a partial batch.
9. **Is `batch_send_deadline` the HTTP request timeout?** No; `remote_timeout` governs the request deadline.
10. **Is HTTP 429 always retried by default?** No; check `retry_on_http_429` and your version.
11. **Should HTTP 400 invalid samples be retried infinitely?** No; fix the data/schema/timestamps.
12. **When the receiver goes down for 4 hours, does raising buffer size after recovery guarantee recovering all samples?** No; WAL records may already be compacted away.
13. **Does 15-day local retention guarantee 15-day remote write replay?** No; WAL lifecycle differs from blocks.
14. **Does `sample_age_limit=0s` guarantee samples are never dropped?** No; it only disables this specific age cap.
15. **Does `samples_pending=0` guarantee zero WAL lag?** No; records may not be enqueued yet or input may have stopped.
16. **Do `samples_failed_total` and `samples_retried_total` mean the same thing?** No; permanent failures differ from recoverable retries.
17. **Does `write_relabel_configs` delete samples from local TSDB?** No; it filters only before sending to the remote destination.
18. **Can receivers A and B see different throughput from the same sender?** Yes; queues/receiver policies and errors are separate.
19. **If Remote Write 2.0 is enabled on the sender, will a 1.0 receiver definitely read it?** No; compatibility and right content type are required.
20. **Why might v2 2xx responses still need checking Written headers?** To verify how many samples/histograms/exemplars the receiver accepted per protocol.
21. **Does async HTTP 202 prove data is queryable yet?** Not yet.
22. **Is raising `max_shards` the right first step when the receiver continuously returns 429?** Usually no; prioritize receiver quotas/capacity first.
23. **Why does high series churn raise remote-write RAM?** The sender must cache series IDs → labels and manage queue/chunk processing.
24. **Does Agent mode share the exact same local queryable TSDB as Server mode?** No; Agent optimizes for scraping + remote write.
25. **Besides sender `samples_total`, what is needed for end-to-end verification?** Querying real samples on the backend with right tenant/labels/timestamps and checking receiver ingest.

## 34. Operational Checklist Before Modifying Remote Write

| Item | Pass Criterion |
|---|---|
| Destination | Real URL/path published by receiver, unique config `name` |
| Auth/TLS | Right token/CA/tenant, no secrets in Git/logs |
| Protocol | Receiver supports configured `protobuf_message` and content encoding/headers |
| Exposition | Samples exist in local TSDB before remote write |
| Filtering | `write_relabel_configs` keeps required series, external labels consistent |
| WAL | Reader keeps pace with writer, no sustained backlog |
| Capacity | `capacity` handles bursts without excessive RAM consumption |
| Shards | `min_shards`/`max_shards` fit receiver headroom and RAM |
| Batch | `max_samples_per_send` and deadline fit freshness and request limits |
| Retry | Backoff/HTTP 429 policy clear, no futile 4xx retries |
| Timeout | `remote_timeout` aligned with receiver/gateway and observed latency |
| Sample age | `sample_age_limit` set deliberately; data-drop implications understood |
| Freshness | Sent timestamp near expected and receiver has accurate samples |
| Error metrics | Permanent failed/dropped/retried and queue lag monitored |
| Queue diagnostics | Pending, enqueue retries, desired/current/max shards |
| Buffer memory | RAM/cache/churn checked when raising shards/capacity |
| Receiver load | Quotas, latency, ingestion concurrency, out-of-order/retention |
| Reload | Canary/rollback plan ready, queue restart/reshard monitored |
| Outage response | WAL window runbook, gap assessment, controlled backfill |
| Multi-destination | Monitored per `remote_name`, queue metrics not mixed |
| HA | Local replicas distinguished, external labels, duplicate/tenant policy |
| Query verification | Samples verified at the right backend and datasource |
| Security | No PII/secret labels shipped, egress restricted |
| Lab isolation | Production receiver never used for failure injection |
| Documentation | Version/config/baseline and test results recorded |

## 35. Common Pitfalls

| Misconception | Correct Understanding |
|---|---|
| “Remote write sends each sample in its own HTTP POST.” | Shards **group batches**, then encode/compress and POST |
| “One shared queue serves all remote URLs.” | Each destination has its own queue manager |
| “One shard corresponds to one metric name.” | Shards hold many series while preserving per-series ordering |
| “Capacity is the total buffer across all shards.” | Capacity is **per shard** |
| “Raising max shards always boosts throughput.” | Receiver/network/CPU have ceilings; more shards can overload |
| “Batch deadline is the HTTP timeout.” | `batch_send_deadline` differs from `remote_timeout` |
| “Low pending guarantees zero WAL backlog.” | Reader may be blocked before enqueueing |
| “The WAL retains all data per block retention.” | WAL is checkpointed/compacted on its own lifecycle |
| “4xx errors are transient so retry them all.” | Most 4xx are non-retryable; 429 is policy-dependent |
| “Enabling retry on 429 fixes quota limits.” | No; receiver quota still caps sustained rate |
| “HTTP 2xx guarantees data is immediately queryable.” | Receivers may process asynchronously or have query lag |
| “Remote Write 2.0 works automatically with every v1 receiver.” | Check schema/content type and Written headers |
| “Write relabeling lowers local TSDB RAM.” | It filters only the remote write path, not local ingest |
| “`samples_total` equals the number of metric names.” | It counts sample send events, not series counts |
| “The remote receiver is the Prometheus Alerts API.” | No; it is a separate write protocol |
| “Prometheus B's built-in receiver handles massive push scale.” | Docs advise against it; suited only for controlled low-volume cases |

## 36. Official References

- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): **core source** on WAL → queues → shards → remote endpoint, backpressure, memory, backlog, and tuning parameters.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `remote_write`, `queue_config`, `remote_timeout`, `protobuf_message`, auth/TLS, `write_relabel_configs`, exemplars/histograms.
- [Prometheus — Storage / Remote storage integrations](https://prometheus.io/docs/prometheus/latest/storage/): roles of remote write, remote read, receivers, and local TSDB.
- [Prometheus — Remote-Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): ordered samples per series, protobuf/Snappy HTTP POST, status codes, retries/backoff.
- [Prometheus — Remote-Write 2.0 specification (experimental)](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): `io.prometheus.write.v2.Request`, content negotiation, batch response counts, partial failures, and protocol modes.
- [Prometheus — Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): WAL/remote-write pipeline when using the scrape-only agent.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/write` receiver when enabled, query readback for end-to-end verification.
- [Prometheus — Prometheus command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--web.enable-remote-write-receiver`, TSDB/WAL/Agent mode flags by version.
- [Prometheus — Internal architecture](https://github.com/prometheus/prometheus/blob/main/documentation/internal_architecture.md): per-remote-write queue manager and dynamic sharding.
- [Prometheus source — Remote queue manager](https://github.com/prometheus/prometheus/blob/main/storage/remote/queue_manager.go): implementation, sender metrics, and shard/batch mechanics; cross-check source for your running version.
- [Prometheus source — WAL watcher](https://github.com/prometheus/prometheus/blob/main/storage/remote/wal_watcher.go): reading the WAL and feeding the queue manager.

**Key takeaway:** Remote write is not simply “Prometheus POSTing metrics to a backend.” The **WAL watcher** reads appended samples, the **queue manager** manages series/labels, **shards** enable parallel sending while keeping per-series ordering, and **batches** cut HTTP overhead with their own deadline. When outbound shipping slows down, **full shard queues exert backpressure onto the WAL reader**; lag can outgrow WAL retention and create **data gaps at the receiver**. Monitor pending **and** WAL progress, sent timestamps, retries/failures, and receiver query results. Tune the right bottleneck; never raise capacity, shard count, and batch size simultaneously without measuring memory and receiver capacity.
