# Retries, Backpressure, and Recovery Limits When the Receiver Is Interrupted

## 1. Context: Prometheus Keeps Scraping, Yet Remote Storage Has Missing Data

Suppose a Prometheus in a production Kubernetes cluster collects HTTP metrics for the `checkout` service every 15 seconds, stores data locally for on-call use, and uses `remote_write` to send time series to a long-term metrics store. The receiver suffers an outage, returning HTTP 503 for over an hour before recovering.

During the outage, you observe:

- PromQL/Grafana querying **local Prometheus** still returns `up`, request rate, and p95 latency.
- Dashboards querying the **remote backend** lag or show gaps.
- Remote write metrics show rising retries, and sample queues trend toward full.
- After the receiver recovers, remote write continues lagging because the **backlog has not finished draining**.
- If the interruption lasts too long, data that has left the WAL window readable by the sender will **not automatically be re-sent**, even though the local TSDB still retains historical data in persisted blocks.

This lesson belongs to the **Remote Storage** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, connecting across the full path of scraping, discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, performance, and cardinality. The focus is explaining three mechanisms: **retries**, **backpressure**, and **recovery limits when the receiver is interrupted**.

### Learning Objectives

After this lesson, you will be able to:

1. Describe the sample flow through local TSDB/WAL to remote write shards/queues.
2. Distinguish transient HTTP errors requiring retries, non-retryable errors, and policy-dependent 429s.
3. Explain why a full queue blocks WAL reading while local scraping can continue.
4. Understand why the WAL is **not** an infinitely durable queue; recognize the roughly two-hour limit.
5. Make informed choices for `capacity`, `min_shards`, `max_shards`, `max_samples_per_send`, `batch_send_deadline`, `min_backoff`, `max_backoff`, `retry_on_http_429`, and `sample_age_limit`.
6. Monitor pending, retried, failed, dropped, sent timestamps, sharding, and write throughput.
7. Estimate backlog size, catch-up time, and when data-loss risk begins.
8. Write a receiver-outage runbook without manually deleting the WAL or losing data.
9. Distinguish remote write recovery from manual backfills or specialized durable buffers in other senders.

## 2. Sample Path and Scope of Impact

~~~mermaid
flowchart LR
    A["Application / Exporter<br/>/metrics"] -->|"Scrape"| P["Prometheus<br/>Local TSDB / Head"]
    P --> W["WAL"]
    W --> R["Remote-write reader"]
    R --> Q1["Shard 1<br/>Memory queue"]
    R --> Q2["Shard 2<br/>Memory queue"]
    R --> QN["Shard N<br/>Memory queue"]
    Q1 -->|"Batched HTTP POST"| B["Remote receiver"]
    Q2 -->|"Batched HTTP POST"| B
    QN -->|"Batched HTTP POST"| B
    B --> L["Long-term storage"]
    P --> G["Local PromQL / Alerts / Grafana"]
~~~

This is a **semantic** diagram, not a literal trace of every cache or checkpoint. Key principles:

- Prometheus **scrapes and ingests locally** before the sender ships data to the remote receiver.
- The WAL is the read source for the standard remote-write pipeline.
- **Each `remote_write` destination** has its own queue manager and may use multiple shards to ship in parallel.
- Shard queues are **finite in-memory buffers**, not long-term storage.
- A failing sender path can fall behind while local Prometheus stays completely healthy.
- Receiver returning HTTP 2xx does not necessarily mean every backend frontend can query the data immediately if it has separate indexing/ingestion lag.

### 2.1. Separate Three Data Quality States

| Layer | Question | How to Observe |
| --- | --- | --- |
| Scrape / local TSDB | Is Prometheus receiving samples? | `up`, target health, TSDB ingest |
| Remote write transport | Are samples being sent/ACKed? | Retries, failures, queue lag, sent timestamps |
| Remote data availability | Can the remote backend query complete history? | Query remote backend, ingestion/read SLO, compare with local |

Looking at a single blank Grafana panel cannot tell you whether the fault lies in scraping, remote write, or the receiver query layer.

### 2.2. Each Endpoint Has Its Own Queue

Example:

~~~yaml
remote_write:
  - name: primary
    url: https://primary-metrics.example.com/api/v1/push

  - name: archive
    url: https://archive-metrics.example.com/api/v1/push
~~~

Hostnames are illustrative. When `archive` goes down, `primary`'s queue can keep shipping smoothly. Filter metrics by the **actual remote name/endpoint label**, never summing all queues and assuming both recovered.

With multiple Prometheus replicas, each instance has its own WAL and backlog. When triaging individual replicas, never sum or average timestamps in ways that hide the worst-off replica.

## 3. Backpressure: When the Receiver Processes Slower Than the Data Source

### 3.1. When Everything Is Healthy

Suppose:

~~~text
Remote write incoming rate: 8,000 samples/second
Sustainable send capacity:  10,000 samples/second
~~~

Shards send fast enough and backlog does not grow long-term. Fluctuations in `samples_pending` are normal due to batching; pending need not sit at 0 on every scrape tick.

### 3.2. When the Receiver Accepts Only 5,000 Samples/Second

~~~text
Incoming rate:  8,000 samples/s
Send rate:      5,000 samples/s
Backlog growth: 3,000 samples/s
10 minutes:     3,000 × 600 = 1,800,000 samples (estimated)
~~~

This is a **logical rate estimate**, not a claim Prometheus shows `samples_pending=1,800,000`. Shard buffers have finite capacity; most of the backlog may still sit in the WAL **waiting to be read into the queue**.

### 3.3. A Full Shard Blocks WAL Reading

Per the Prometheus Remote Write Tuning guide:

1. The reader pulls samples from the WAL and distributes them into shard queues.
2. One shard sends slowly, retries, or cannot push batches to the receiver.
3. That shard's queue fills up to `capacity`.
4. The reader **cannot keep reading the WAL into the shards** as before.
5. Local ingestion can continue writing to the WAL while Prometheus and disk remain healthy.
6. The gap widens between the newest sample in local storage and the last sample sent remotely.

This is **backpressure on the remote write pipeline**, not an automatic controlled slowdown of scraping. One stalled shard can cause a **head-of-line blocking** effect on the others.

### 3.4. Three Distinct Backlog Regions

| Region | Where Stored | Crucial Detail |
| --- | --- | --- |
| Pending in shards | Memory queues | Visible via `prometheus_remote_storage_samples_pending` |
| Unread WAL | Local Prometheus WAL segments | **Not fully reflected** by `samples_pending` alone |
| Receiver-side ingest | Remote backend queues/ingesters | Sender may already have ACK while queries still lag per backend semantics |

If pending sits steady at 100,000 samples during a receiver outage, it likely means the queue **is full**, not that the backlog stopped growing. Also watch timestamp lag and WAL reader progress.

### 3.5. Adding Shards Does Not Always Rescue You

Raising `max_shards` helps only if the bottleneck is **sender concurrency** and the receiver still has spare capacity. It makes things worse if:

- The receiver is near CPU, quota, or I/O saturation.
- The gateway returns heavy `429`s.
- Network/TLS/DNS cut all connectivity.
- Prometheus memory is running out.
- One shard stays blocked while the reader stalls globally.

Tune only after verifying the true limit, never solely because pending rose.

## 4. Retries: Which Errors Resend and Which Do Not?

### 4.1. HTTP Outcome Matrix

| Outcome | Typical Sender Behavior | Operational Meaning |
| --- | --- | --- |
| HTTP `2xx` | Succeeded, no retry | Verify receiver persisted per contract |
| HTTP `5xx` | Retry with backoff | Transient receiver/gateway failure |
| Timeout/network failure | Typically retried as transient | Check DNS, TLS, network, and timeout |
| HTTP `429` | May retry **if config supports/enables it** | Receiver rate-limiting, backlog risks growing |
| HTTP `400/401/403/404/413` | Typically never retries same request | Fix payload, auth, URL, permissions, or batch size |
| Dropped by `write_relabel_configs` | Not sent by policy | Intentional filtering, not a receiver outage |
| Dropped by `sample_age_limit` | Aged samples skipped | Intentional data loss per age-limit policy |

The Remote Write 1.0 specification mandates retrying **5xx** with backoff; **4xx other than 429 do not retry**; 429 is optional. Prometheus configuration has `retry_on_http_429` defaulting to `false` and marked **experimental**. Never assume 429 will definitely retry without checking version and config.

### 4.2. HTTP 5xx Does Not Mean Infinite Retries

A brief 503 is normally retried; if the receiver recovers before the WAL loses unsent segments and no other failures occur, the backlog can drain. However, if down too long, the reader loses access to old segments and a slice of samples **cannot be automatically resent from the WAL**.

Distinguish **retrying a current batch** from **replaying all history**. Prometheus does not automatically switch to scanning persisted blocks to fill remote gaps.

### 4.3. 4xx Errors Require Fixing the Root Cause

Examples:

- `400`: invalid payload/schema/labels.
- `401`: wrong or expired token/Basic Auth.
- `403`: tenant/permission policy forbids writing.
- `404`: wrong remote write URL path.
- `413`: batch/request body exceeds gateway limit.
- `429`: receiver rate-limited; review retry policy.

Raising shard count during 401/403 only generates more failing requests. For 413, check receiver/proxy limits and consider shrinking `max_samples_per_send`.

### 4.4. Retrying 429: Preserve Data or Relieve Pressure?

There are two tradeoffs:

- **No retry:** drops 429-rejected batches so the stream moves forward, losing those samples remotely.
- **Retry:** preserves a chance for full delivery if rate-limiting is brief, but stalls queues, grows backlog, and risks hitting the WAL limit.

Never enable `retry_on_http_429` assuming “retrying is safe.” Agree on sustainable quotas/throughput with the backend owner and define acceptable data loss.

### 4.5. Exponential Backoff

Suppose:

~~~yaml
queue_config:
  min_backoff: 100ms
  max_backoff: 5s
~~~

An illustrative sequence across consecutive failures:

~~~text
100ms → 200ms → 400ms → 800ms → 1.6s → 3.2s → 5s → 5s ...
~~~

This is an explanatory model; implementations may add scheduling/jitter. Backoff dampens retry storms, but cannot make the receiver process faster.

### 4.6. Duplicate Attempts and Ordering

If the receiver wrote a batch yet the connection dropped before the client read the ACK, the sender may retry. The receiver must handle **duplicate timestamps/series** appropriately; meanwhile, Prometheus remote write preserves sample ordering **within each series** even as different series ship concurrently across shards.

Out-of-order errors, duplicate samples with mismatched values, or schema incompatibilities must be investigated using logs from both sides. Never assume an HTTP error means zero samples were persisted by the receiver.

## 5. Recovery Limits: The WAL Is Not an Infinite Buffer

### 5.1. The Roughly Two-Hour Mark Published by Prometheus

Prometheus's **Remote Write Tuning** docs state: if the remote endpoint is down **for more than two hours**, the WAL compacts/truncates and unsent samples can be lost from automatic replay.

Treat this as a **design limit of standard WAL-based remote write**, not a guarantee of exact 120-minute durability:

- Samples can be lost **sooner** due to non-retryable 4xx, `sample_age_limit`, filtering, or disk failure.
- Actual loss depends on WAL checkpoint/truncation timing, pre-outage lag, samples/s, and version.
- Even an outage under two hours still requires **catch-up time** after the receiver returns.
- Never make two hours your only alert threshold: alert **much earlier** to leave remediation headroom.

### 5.2. Data in Local TSDB Does Not Mean Remote Auto-Backfills

Old samples can still sit in local TSDB blocks under 15-day retention while the WAL segments used for remote-write replay have been cleaned up.

~~~text
Local Prometheus:
  WAL: old region already truncated
  TSDB blocks: still holds queryable history
  remote-write reader: does not scan old blocks automatically

Remote backend:
  missing a historical slice
~~~

Moving data from local blocks to a remote receiver requires a **dedicated backfill workflow** supported by the backend/sender, checking timestamp ordering, labels, tenants, and duplicate handling. Merely restarting Prometheus or raising retention will not heal remote gaps.

### 5.3. `capacity` Does Not Extend WAL Retention

`queue_config.capacity` is **in-memory queue capacity per shard**. It absorbs short bursts, yet with zero receiver throughput, queues still fill up. Raising capacity does not preserve the WAL forever and can OOM Prometheus.

If your business RPO for remote requires zero data loss across multi-day receiver outages, architect **durable disk buffering, replication, or a sender with verified persistent WAL policies**—never just tweak one queue parameter.

### 5.4. Prometheus Agent Has Its Own Limits Too

Prometheus Agent Mode specializes in scraping/forwarding data, omitting server-mode querying/alerting and using an optimized WAL. Current Agent Mode docs also cite roughly a **two-hour** remote buffer, similar to server mode.

Do not assume an agent provides a one-week durable spool. For Grafana Alloy, OTel Collector, or managed agents, read **the exact sending component's policy** rather than transferring Prometheus server assumptions onto another product.

### 5.5. Risks of Loss Before WAL Cleanup

- `write_relabel_configs` intentionally filters out series before remote.
- `sample_age_limit` drops aged samples.
- Non-retryable HTTP 4xx can drop data immediately.
- Receiver 429s may not retry under default config.
- Storage/host failure, WAL corruption, full disks, or manually deleting the WAL can lose samples.

Hence monitor **drop/failure metrics** alongside queue lag.

## 6. Math of Backlog and Catch-Up Time

Notation:

~~~text
R_in  = new samples/s needing remote write (samples/s)
R_out = successful send rate when receiver is healthy (samples/s)
B     = samples not yet received by receiver
~~~

When the receiver is completely down for T seconds:

~~~text
B ≈ R_in × T
~~~

When the receiver recovers and `R_out > R_in`:

~~~text
T_catch_up ≈ B / (R_out - R_in)
~~~

If `R_out <= R_in`, the backlog **never shrinks to 0** under those conditions.

### 6.1. Example: 30-Minute Outage, Requiring One Hour to Catch Up

~~~text
R_in = 8,000 samples/s
Outage = 1,800s
B ≈ 8,000 × 1,800 = 14,400,000 samples

Recovered R_out = 12,000 samples/s
Spare throughput = 12,000 - 8,000 = 4,000 samples/s

T_catch_up ≈ 14,400,000 / 4,000
           = 3,600s = 60 minutes
~~~

This estimate ignores retry overhead, histograms, metadata, traffic swings, receiver quotas, and WAL expiry. **The receiver coming back online does not mean remote dashboards are near real-time.**

### 6.2. Example: Receiver Still Cannot Keep Up

~~~text
R_in = 8,000 samples/s
R_out = 7,000 samples/s
Ongoing backlog growth = 1,000 samples/s
In one hour: +3,600,000 samples
~~~

When sustainable receiver capacity sits below ingest rate, adding shards can drive up 429/5xx errors without helping. Increase backend capacity, trim non-essential data at the **source/target/metric stage**, adjust quotas, or redesign storage topology.

### 6.3. Pending Queue Reflects Only Part of the Backlog

Example:

~~~text
10 shards × 10,000 capacity = 100,000 slots in memory
Queues full = 100,000 samples_pending
Unread WAL = 5,000,000 more samples
~~~

`samples_pending≈100,000` can sit flat while WAL backlog keeps growing. **Never treat pending as total unsent samples** when the reader is blocked; check timestamp lag and WAL progress.


## 7. Tuning `queue_config`: Raising Buffers Does Not Stop All Data Loss

Illustrative config:

~~~yaml
remote_write:
  - name: primary
    url: https://metrics.example.com/api/v1/push
    remote_timeout: 30s
    queue_config:
      capacity: 10000
      min_shards: 1
      max_shards: 50
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
      retry_on_http_429: false
      sample_age_limit: 0s
~~~

The address is a placeholder lacking authentication, TLS/tenant settings, and is not for direct production use. Values match current Prometheus docs defaults; check the schema for **your deployed version**.

| Parameter | Role | What It Does Not Solve |
| --- | --- | --- |
| `capacity` | Buffered samples per shard queue | Does not extend WAL retention |
| `min_shards` | Minimum/initial shards | Does not increase receiver ingest quota |
| `max_shards` | Sender concurrency cap | Does not fix an overloaded receiver |
| `max_samples_per_send` | Batch size by sample count | Does not extend retry duration |
| `batch_send_deadline` | Flushes partial batch after wait | Not a recovery timeout |
| `min_backoff/max_backoff` | Retry wait on recoverable errors | Does not alter WAL storage durability |
| `retry_on_http_429` | Retries 429 when enabled and supported | Does not retry all 4xx |
| `sample_age_limit` | Drops samples past age policy | Does not extend local TSDB retention |

### 7.1. `capacity` and Memory

Remote Write Tuning recommends considering `capacity` around **3–10× `max_samples_per_send`**. With batch size 2,000, capacity 10,000 equals five batch-size slots per shard.

Raising capacity helps ride out minor bursts, yet raises RAM, risks OOM, and slows resharding. During a long outage with an unresponsive receiver, queues still fill and block the WAL reader.

### 7.2. `min_shards` and `max_shards`

Prometheus estimates needed shards from incoming sample rate, backlog, and send duration. When `shards_desired` approaches `max_shards`, check whether the receiver truly has headroom.

- Sender lacks concurrency, healthy receiver: raising shards **can** improve throughput.
- Receiver returning 429/5xx, CPU/quota saturated: raising shards usually **worsens** things.
- Prometheus short on RAM: consider lowering `max_shards`, capacity, or series count.

### 7.3. `max_samples_per_send`

Larger batches reduce HTTP overhead while raising request size, latency, retry cost, and 413 risk. Smaller batches shrink per-request payload while raising request count. Tune using throughput, duration histograms, 429/5xx, receiver CPU, and network rather than one fixed number across all backends.

### 7.4. `batch_send_deadline`

If a queue lacks enough samples for a full batch, the deadline flushes early. Under low traffic, short deadlines cut latency while increasing requests; long deadlines cut overhead while raising ingestion lag. It is **not** WAL data lifetime and not equivalent to `remote_timeout`.

### 7.5. Backoff

Example:

~~~yaml
queue_config:
  min_backoff: 100ms
  max_backoff: 5s
~~~

Illustrative sequence on consecutive recoverable errors:

~~~text
100ms → 200ms → 400ms → 800ms → 1.6s → 3.2s → 5s → 5s ...
~~~

Implementations may apply jitter/scheduling; exact timings are not guaranteed. Backoff curbs retry storms, though overly long caps slow catch-up after receiver recovery.

### 7.6. `retry_on_http_429` and `sample_age_limit`

`retry_on_http_429` defaults to `false` and is marked experimental in Prometheus docs. Enable when 429s stem from transient rate limits, catch-up capacity exists, and RPO prioritizes preserving samples; if sustained quota sits below input rate, retrying just piles up backlog.

`sample_age_limit: 0s` disables age-based drops by this setting. Setting `30m` drops samples older than 30 minutes; this is **intentional data loss to avoid shipping stale data**, not extended WAL retention.

### 7.7. RAM Estimate

Prometheus docs state buffer memory typically grows with:

~~~text
number_of_shards × (capacity + max_samples_per_send)
~~~

With 20 shards, capacity 10,000, batch 2,000, estimated slots/buffer units equal 240,000—**not 240,000 bytes**. RAM also includes label caches, native histograms, exemplars, protocol encoding, resharding, and Go heap/GC. High series churn can bloat the WAL-ref → labels cache.

## 8. Observing Retries, Backlog, Successful Sends, and Loss

Prometheus exports remote storage metrics; names/labels vary by version. Before building alerts, **inspect `/metrics` on your running Prometheus**, especially with vendor builds, remote write v2, or other collectors.

### 8.1. Core Metrics Table

| Metric | Type | Purpose |
| --- | --- | --- |
| `prometheus_remote_storage_samples_pending` | Gauge | Samples currently waiting in shard queues |
| `prometheus_remote_storage_samples_total` | Counter | Float samples sent successfully |
| `prometheus_remote_storage_samples_retried_total` | Counter | Samples retried due to recoverable failures |
| `prometheus_remote_storage_samples_failed_total` | Counter | Samples failing unrecoverably |
| `prometheus_remote_storage_samples_dropped_total` | Counter | Samples dropped before sending, possibly with `reason` |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Gauge | Latest timestamp successfully sent from queue |
| `prometheus_remote_storage_queue_highest_timestamp_seconds` | Gauge | Latest timestamp enqueued |
| `prometheus_remote_storage_highest_timestamp_in_seconds` | Gauge | Latest input timestamp seen by sender, version-dependent |
| `prometheus_remote_storage_shards` | Gauge | Currently active shards |
| `prometheus_remote_storage_shards_desired` | Gauge | Desired shards estimated from load |
| `prometheus_remote_storage_shards_max` | Gauge | Concurrency cap |
| `prometheus_remote_storage_sent_batch_duration_seconds` | Histogram | Batch send duration |
| `prometheus_remote_storage_enqueue_retries_total` | Counter | Enqueue waits/retries due to full queue |

Some older sources use names like `retried_samples_total` or `samples_retries_total`. **Never treat an empty vector as 0 errors** if the metric name is wrong or absent.

### 8.2. Pending per Endpoint

~~~promql
prometheus_remote_storage_samples_pending
~~~

If the metric carries `remote_name`:

~~~promql
sum by(remote_name) (
  prometheus_remote_storage_samples_pending
)
~~~

Never `sum` across all replicas/endpoints and hide a troubled queue. Crucial: pending counts only **what is enqueued in memory**. When queues fill and the WAL reader stops reading, millions of samples can accumulate **behind the reader position in the WAL** without pending rising further.

### 8.3. Retries and Non-Recoverable Failures

~~~promql
sum by(remote_name) (
  rate(prometheus_remote_storage_samples_retried_total[5m])
)
~~~

~~~promql
sum by(remote_name) (
  rate(prometheus_remote_storage_samples_failed_total[5m])
)
~~~

Units are samples/s, **not requests/s**. One retried batch increments the counter by every sample in the batch. Rising `failed_total` is high priority because those errors do not retry, even while other requests return 2xx.

### 8.4. Dropped Samples and `reason` Label

~~~promql
sum by(remote_name, reason) (
  increase(prometheus_remote_storage_samples_dropped_total[1h])
)
~~~

Reasons can include relabeling, sample age, or unknown series reference depending on implementation. Separate **intentional policy drops** from **unintended data loss**. Sample types like histograms/exemplars have separate counters; do not rely only on float metrics when sending native histograms.

### 8.5. Successful Send Rate

~~~promql
sum by(remote_name) (
  rate(prometheus_remote_storage_samples_total[5m])
)
~~~

This is the rate of float samples confirmed sent by the sender, not proof all metric families succeeded when using histograms/exemplars. Also track compressed egress bytes, receiver ingest rate, and TSDB append rate when evaluating end-to-end throughput.

### 8.6. Lag Relative to Current Time

~~~promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Result is seconds from the newest sent sample timestamp to current evaluation time. However, if no new samples arrive because traffic stopped, this value also climbs; do not automatically assume remote is down. Check incoming samples, zero-initialized timestamps, scrape health, and clock skew.

### 8.7. Enqueue → Sent Difference

~~~promql
prometheus_remote_storage_queue_highest_timestamp_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

This is the timestamp gap between enqueued and sent within the same queue. **It can understate backlog** when the reader is blocked and stops enqueueing even as the WAL writer keeps advancing.

If your version provides `prometheus_remote_storage_highest_timestamp_in_seconds` for newest input timestamp, compare it against highest sent timestamp. Note these metrics may carry different labels from queue metrics; check vector matching rather than subtracting directly and misreading an empty result as zero lag.

### 8.8. WAL Segment Progress

Some Prometheus builds provide:

~~~promql
prometheus_wal_watcher_current_segment
~~~

and:

~~~promql
prometheus_tsdb_wal_segment_current
~~~

If the WAL writer advances many segments ahead while the remote WAL watcher stalls on an old segment, the reader is falling behind. **Segment counts do not equal duration** since segment generation speed depends on ingest rate. Check timestamps, logs/checkpoints, and version to assess replay-loss risk.

### 8.9. Keep Proper Labels on Every Metric

For instance, two Prometheus replicas both remote-write to a receiver with `remote_name="primary"`. Never sum/average timestamps across two replicas as one source.

Preserve replica/cluster distinguishing labels so one failing replica is not hidden by a healthy peer. For Counters, apply `rate()` per series before aggregating; never sum raw Counters across replicas without accounting for resets/dedup.

## 9. Alerting Before the WAL Loses Recovery Ability

### 9.1. Lag Alert (Template Requiring Calibration)

~~~yaml
groups:
  - name: remote-write-health
    rules:
      - alert: PrometheusRemoteWriteLagHigh
        expr: |
          (
            time() -
            prometheus_remote_storage_queue_highest_sent_timestamp_seconds
          ) > 900
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Remote write has not sent new samples for over 15 minutes"
          description: "Check input samples, receiver, and WAL reader."
~~~

**Do not deploy verbatim** if metric sources can go silent: lag climbs even without remote errors. Guard on incoming rate > 0, initialized timestamps, and accurate endpoint/replica labels. This is an explanatory pattern, not a complete production SLO.

### 9.2. Alerting on Non-Recoverable Failures

~~~yaml
- alert: RemoteWriteNonRecoverableFailure
  expr: increase(prometheus_remote_storage_samples_failed_total[5m]) > 0
  for: 2m
  labels:
    severity: critical
  annotations:
    summary: "Remote write has non-retried sample failures"
~~~

Also monitor `samples_dropped_total` with `reason`, plus histogram/exemplar counters if using remote write v2/native histograms.

### 9.3. Example Alert Escalation Tiers

| Level | Signal | Response |
| --- | --- | --- |
| Early Warning | Lag > 5m, retry rate rising | Inspect network/receiver |
| High | Lag > 15m, high pending | SRE evaluates capacity, queue stall |
| Critical | Lag > 45–60m, no progress | Incident priority before WAL horizon |
| Data-loss risk | Lag approaching sender WAL limit | Prepare reconciliation/backfill |
| Confirmed loss | Failed/dropped rising or remote query shows post-catchup gap | Report missing interval and remediate |

Thresholds are not Prometheus defaults; set them from RPO/SLO, ingest rate, response time, and real buffer margins. Never wait until 120 minutes to page on-call.

### 9.4. Place Local and Remote Metrics Side by Side

~~~promql
sum by(job) (up)
~~~

~~~promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_retried_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

Pull metrics from the **exact local sender Prometheus**. If your remote-write health dashboard queries only the failing remote backend, the dashboard itself **goes blind right when needed**; maintain independent/local visibility into the remote pipeline.

## 10. Troubleshooting by Receiver Error Class

| Symptom | Hypothesis | First Checks |
| --- | --- | --- |
| Rising HTTP 503/502 | Upstream receiver/ingester down or gateway failing | Backend readiness, logs, CPU/disk/network |
| Rising HTTP 429 | Ingest quota/throttling | Tenant quota, senders, batch/request rates |
| HTTP 401 | Wrong or expired token/Basic Auth | Credentials, rotation, auth headers |
| HTTP 403 | Insufficient permissions or tenant policy | IAM/ACL, namespace/tenant |
| HTTP 404 | Wrong remote write path | Receiver base URL and endpoint |
| HTTP 400 | Invalid payload/schema/labels | Message type, receiver support, logs |
| HTTP 413 | Batch/body too large | Gateway/receiver limits, batch size |
| Timeout/connection reset | Network/receiver slow or flaky | DNS, TLS, proxy, timeouts, receiver saturation |
| Pending full and retries rising | Sender backpressure | Check sent throughput, WAL progress |
| Low pending yet huge lag | Reader blocked/stalled or zero incoming | Watch input timestamps and WAL watcher |
| `shards_desired` near max | Sender wants higher concurrency | Check receiver capacity before raising max |
| Local has metrics, remote missing | Receiver outage / WAL loss / remote filtering | Compare time ranges, dropped/failed counters |
| Remote ACK 2xx yet unqueryable | Receiver indexing/query lag or retention/tenant mismatch | Backend ingest/query SLO and tenant |
| Old WAL truncated | Outage too long | Confirm replay loss, plan separate backfill |

### 10.1. 5xx and Receiver Capacity

Inspect receiver logs, readiness, ingester CPU/memory/disk, object storage, gateway, and network. When the receiver is overloaded, raising sender shards can worsen 5xx errors. Once recovered, compare sent rate vs incoming rate; 2xx from the receiver **does not mean the backlog is cleared**.

### 10.2. 429 and Quotas

Check ingest rate/burst quotas, tenant, number of sending Prometheus replicas, and actual sample rate. If quota is 7,000 samples/s while sender needs 8,000, enabling 429 retries will not fix it. Raise quotas/scale receiver or trim non-essential series/samples via source/target/metric filtering.

### 10.3. 400/413 and Protocol

Message-type/batch-size errors require checking **Remote Write 1.0 vs 2.0**:

- 1.0 normally uses `prometheus.WriteRequest`.
- 2.0 uses `io.prometheus.write.v2.Request` adding metadata/histogram semantics.
- Sender and receiver must support the same protocol version/schema.
- Never switch message types just because a Grafana query is blank.

HTTP 413 can be eased with smaller batches, though also check byte limits, compression/proxies, and receiver policy. Remote write is **compressed protobuf HTTP POST**, not GET JSON like `/api/v1/query`.

### 10.4. DNS, TLS, and Credentials

Verify URL/port/path from **Prometheus runtime**, DNS, NetworkPolicy, mTLS/CA, tokens, proxy headers, and firewalls. Keep credentials out of incident logs and dashboard labels.

Running `curl GET` against the remote write path and seeing HTTP 405 may simply mean the server rejects GET; it does **not** prove POST remote write is broken. Check receiver logs/health and sender metrics properly.


## 11. Runbook: Receiver Interrupted, Backlog Growing

### Phase A — Detection and Scoping

When remote write lag or failure alerts fire:

1. Identify **which Prometheus instance/cluster** is affected.
2. Identify **which `remote_write` endpoint/tenant** is affected.
3. Record detection time, newest **local** sample timestamp, and newest **remote sent** timestamp.
4. Check if local scraping/TSDB remain healthy.
5. Collect HTTP statuses/timeouts, remote queue metrics, and logs **with credentials redacted**.
6. Distinguish complete receiver outage vs rate-limiting vs broken auth config.

Example incident log template:

~~~text
Incident: remote write lag
Sender: prometheus-prod-a
Remote endpoint: primary
Start of impact: 2026-12-01 10:00 UTC (example)
Local scrape: healthy; TSDB appends continuing
Remote response: HTTP 503
Last sent timestamp: 2026-12-01 09:59:45 UTC
Pending trend: increasing/at capacity
WAL reader progress: falling behind
Owner: platform-oncall
~~~

Timestamps above are **illustrative data**, not real system telemetry.

### Phase B — Keep Local Ingestion Healthy

Never disrupt scraping/local TSDB merely because the receiver cannot ingest:

- Check disk free space, WAL/checkpoints, memory, CPU.
- Watch `up` and TSDB append rate for collateral impact.
- If approaching OOM, inspect remote queue memory, series churn, and shard count.
- Never manually delete the WAL, `chunks_head`, or ULID blocks to “make room” for queues.
- Never disable SLO targets/metrics just to make the backlog look smaller.

If load shedding is forced under critical resource pressure, prioritize **dropping non-essential metric families at the source** or applying approved ingest policies. Note clearly that filtering alters outbound data and does not restore lost backlog.

### Phase C — Recover Receiver or Connectivity

Prioritize by error class:

| Symptom | Priority Action |
| --- | --- |
| 503 from backend down | Restore ingester/gateway/storage, check dependencies |
| 429 from quotas | Add ingest capacity/adjust quotas, avoid retry storms |
| 401/403 | Fix token, tenant, ACL, or auth proxy immediately |
| DNS/TLS | Restore network path, CA chain, certificates, and SNI |
| 413 | Adjust batch size/body limits carefully |
| 400 unsupported protocol | Select message type supported by receiver |
| Network partition | Check policy/firewall/routing; do not alter labels arbitrarily |

Inspect receiver logs to see which layer ACKs requests. Never divert traffic to another endpoint or tenant before verifying authentication, deduplication, and retention at the new destination.

### Phase D — Observe Catch-Up

Once the receiver returns 2xx again:

1. Check that `rate(prometheus_remote_storage_samples_total[5m])` increases.
2. Check that retry/failure rates drop back to baseline.
3. Check that timestamp lag shrinks instead of growing.
4. Check that the WAL reader advances toward newer segments.
5. Measure `R_out - R_in` to estimate remaining drain time.
6. Check receiver ingest health, query delay, and out-of-order rejections.
7. Never declare the incident resolved merely because pending is low while remote has not caught up or still misses series.

**Catch-up condition:** sustained successful throughput must **exceed** new incoming sample rate long enough to drain. Merely matching it stops queue growth without shrinking the old backlog.

### Phase E — Reconcile and Quantify Data Loss

Once lag returns to normal:

- Query a few key SLI metrics from **local Prometheus** and the **remote backend** over the same time range.
- Verify label selectors, external labels, HA replica labels, and tenant.
- Check for gaps caused by `samples_failed_total`, `samples_dropped_total`, or WAL expiry.
- Inspect remote receiver ingestion error/out-of-order/duplicate counters if available.
- Clearly mark intervals unrecoverable via WAL.
- Decide whether to backfill, accept the gap, or log an RPO violation.

Example reconciliation query:

~~~promql
sum by(service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Run the exact expression at the same evaluation times and labels on both systems. If local keeps metrics while remote lacks an interval, also check write relabeling, receiver retention, HA dedup, and remote query consistency before blaming the WAL alone.

### Phase F — Restore RPO/SLO and Prevent Recurrence

After identifying root cause:

1. Tune receiver capacity/quotas or remote queue settings with measurement.
2. Place lag alerts well ahead of the WAL horizon.
3. Test receiver failover/load balancing if required by design.
4. Trim ingest rate/cardinality if exceeding ingest budgets.
5. Architect durable buffering/backfill if business RPO demands surviving outages longer than the WAL window.
6. Write an incident report covering duration, peak lag, lost samples, dashboard/alert impact, and follow-up changes.

Never conclude “Prometheus retried so zero samples were lost” without comparing actual remote data availability.

## 12. Backfill: When the Receiver Missed the WAL Window

### 12.1. Default Replay Differs from Backfill

| Mechanism | Data Source | Automatic? | Limit |
| --- | --- | --- | --- |
| Remote write retry | Readable batches/queue/WAL | Yes, per error policy | WAL, queue, and sample age |
| Local TSDB retention | Blocks on disk | Managed by local Prometheus | Does not resend all stored blocks |
| Historical backfill | Snapshots/TSDB blocks/exports or backend-supported pipeline | **Not by default** | Must verify receiver schema/limits |
| Long-term object storage | Data already ingested/compacted remotely | Backend-dependent | Cannot recover samples that never reached backend |
| Dedicated durable spool | Sender/collector's own persistent queue | Product-dependent | Its own RPO/disk/retention |

A crucial operational question: **Local data still exists, so how does the remote system accept historical imports?** There is no universal API/command making every `remote_write` receiver ingest a week of old samples.

### 12.2. Verify Before Backfilling

- Over what window does the backend support out-of-order/historical inserts?
- Does it support block imports or dedicated backfill tooling?
- How does it handle conflicts/duplicates for partially received samples?
- Must external/tenant/cluster/replica labels be preserved?
- Are there native histograms, exemplars, metadata, or special timestamps?
- Does the receiver enforce quota/batch/body limits on historical ingest?
- Could backfilling trigger alert storms, spike billing, or distort queries?
- Does local TSDB still hold the data or has local retention expired it?
- Is there a consistent backup/snapshot and post-import verification plan?

Without checking these, backfilling can create **duplicate series, out-of-order errors, or double counting** rather than clean recovery.

### 12.3. Never Delete the WAL and Restart to “Re-Read”

Deleting the WAL can lose unpersisted local Head samples and **does not make remote write re-read old blocks**. Likewise, shrinking local retention does not erase an existing remote gap.

Never copy raw TSDB files into a remote backend's directory unless the vendor explicitly supports that format/import procedure.

### 12.4. When the Business Needs to Survive Multi-Day Outages

If retaining every sample across a 24–72 hour receiver outage is mandatory, evaluate an architecture with:

- Durable disk queues/spools with dedicated retention and disk sizing.
- Multi-receiver/multi-region setups or tested failover.
- WAL/collectors engineered for that RPO, not default Prometheus server alone.
- Remote ingestion quotas high enough to drain quickly upon recovery.
- Provider-supported replay/backfill and deduplication.
- End-to-end receipt monitoring and gap reporting.

Every added component also requires monitoring capacity, write failures, and checkpoint progression. Never promise zero data loss without proving the architecture.

## 13. Safe Simulation Before Production

You do not need—and must never cause—a production outage to learn. In an **isolated lab environment**, deploy Prometheus, a compatible receiver, and an exporter emitting bounded samples.

### 13.1. Lab Setup

Example sender config, strictly for authorized environments:

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: demo
    static_configs:
      - targets: [demo-exporter:9100]

remote_write:
  - name: demo-remote
    url: http://demo-receiver:9009/api/v1/push
    remote_timeout: 5s
    queue_config:
      capacity: 4000
      max_samples_per_send: 1000
      min_shards: 1
      max_shards: 5
      min_backoff: 100ms
      max_backoff: 3s
~~~

Address/port are illustrative. Specific receivers may use other paths; check docs. Only in this lab can you force the receiver to return 503 or temporarily sever the network to observe effects; **never do this in production**.

### 13.2. Observing Along the Timeline

| Step | Expected Behavior | Metrics to Watch |
| --- | --- | --- |
| Healthy receiver | Sent rate tracks ingest rate, low lag | `samples_total`, `highest_sent` timestamp |
| Receiver starts 503 | Retries rise, sent rate falls | `retried`, `pending`, HTTP logs |
| Queue near full | Pending hits cap, WAL reader slows | `pending`, WAL watcher |
| Receiver recovers | Retries drop, sent rate exceeds incoming | `sent` rate, lag |
| Backlog drained | Lag returns to baseline | `highest_sent`, queue progress |
| Outage too long | Older WAL replay ability may be lost | `dropped`/`failed`, remote query gaps |

**Conditional observation note:** pending behaves slightly differently depending on series count, batch size, shard rebalancing, and version. Never assume a fixed queue threshold fits every deployment.

### 13.3. Experiment Comparing Capacity and Batch Size

Run two independent lab passes under identical exporter load, changing one knob per pass:

- Pass A: `capacity=4000`, `max_samples_per_send=1000`.
- Pass B: `capacity=8000`, `max_samples_per_send=1000`.

Compare pending peaks, RSS, catch-up time, and WAL reader stalls. If B has higher pending without raising post-recovery throughput, extra capacity only adds RAM buffering without fixing the receiver bottleneck.

Next, hold capacity constant, vary batch size, and observe duration/413/429 aligned with receiver constraints.

### 13.4. Testing Non-Retried 4xx at Receiver

In the lab, simulate a bad URL path (404) or bad credentials (401). Observe:

- Non-recoverable failure counters rise.
- Retry behavior differs from 503.
- Some samples never arrive remotely even though local stays complete.
- Fixing config does not guarantee the sender resends batches already marked permanent failures.

Fake errors in the lab suffice; never break a production receiver.

## 14. Common Operational Mistakes

| Mistake | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| “Prometheus keeps 15d locally so remote auto-backfills 15d” | Remote writer reads WAL, not old blocks | Use a separate backfill workflow if backend supports it |
| “Receiver returns 2xx so remote queries are complete immediately” | May have ingest/index/query lag | Verify against backend SLO |
| “Pending stopped rising so backlog stopped growing” | Queue may be full and reader blocked | Watch timestamp lag / WAL progress |
| “Raising `max_shards` rescues a 429 receiver” | Often overloads the receiver further | Size receiver quotas and concurrency |
| “Huge `capacity` survives multi-day outages” | Memory queues are finite and WAL still truncates | Architect appropriate buffering/replication |
| “Retrying every 4xx is safe” | 401/400/413 need fixes; retries are futile | Classify errors by HTTP status |
| “429 always retries” | May default to false | Check `retry_on_http_429` |
| “5xx retries mean zero sample loss” | Outage outlasting WAL still loses data | Alert well before WAL expiry |
| “Local `up=1` means remote is healthy” | Local scraping is independent of remote | Monitor sender and receiver separately |
| “Rising `samples_total` means every metric type shipped” | Histograms/exemplars have separate counters | Check type-specific metrics |
| “`sample_age_limit` preserves full history” | It can intentionally drop old samples | Use only when data loss is acceptable |
| “Immediately disable `remote_write` to clear backlog” | Can lose progress and backfire | Plan controlled changes/restarts |
| “Deleting WAL when disk fills speeds up remote” | Causes data loss and prevents replay | Keep WAL, fix root cause/disk |
| “Watch only retries, ignore failed/dropped” | 4xx and policy drops lose samples without raising retries | Watch all counters |
| “Protocol v2 is always faster” | Receiver may not support it | Test compatibility, metadata/ACK semantics |
| “Use cron curl POST JSON to remote write” | Protocol is not JSON | Use a schema-compliant remote-write sender/tool |
| “Summing replica timestamp lags gives exact backlog” | Timestamps are not counts; labels/clocks differ | Monitor per instance/endpoint |
| “Alerting lag at 120 minutes is enough” | Leaves no margin for response/catch-up | Alert early per SLO |
| “Replace no-data with 0 in Grafana” | Masks missing telemetry | Distinguish missing from zero |
| “Rolling back filter recovers previously dropped history” | Old dropped samples do not replay | Audit gaps and recover separately |

## 15. Self-Assessment Exercises with Answers

### Exercise 1 — Sample Path

Through which main components does a new sample from `checkout` travel to remote?

**Answer:** Scrape → local TSDB/WAL → remote-write WAL reader → shard queue → HTTP batch POST → receiver. Local PromQL/Grafana still work from local TSDB when receiver is down.

### Exercise 2 — Full Shard Queue

One shard fills up while other shards still have room. Can the reader keep reading from the WAL into all shards indefinitely?

**Answer:** No. Prometheus docs note that when one shard queue fills, reading/distributing from the WAL into shards can block.

### Exercise 3 — HTTP 503

The receiver returns HTTP 503 for 10 minutes. What does the sender normally do?

**Answer:** Retries requests with backoff since 5xx is recoverable. Still monitor backlog and WAL availability.

### Exercise 4 — HTTP 401

The receiver returns 401 due to an expired token. Does raising `max_shards` help?

**Answer:** No. This is typically a non-recoverable 4xx requiring auth/credential fixes; adding shards just fires more rejected requests.

### Exercise 5 — HTTP 429

Does Prometheus retry 429 by default?

**Answer:** Per inspected config reference, `retry_on_http_429` defaults to **false** and is marked experimental; check version/config before concluding.

### Exercise 6 — WAL Capacity

Local Prometheus retains TSDB for 15 days. Remote receiver goes down for three hours then recovers. Is it guaranteed to automatically resend all three hours from blocks?

**Answer:** No. WAL-based remote write typically has a ~2-hour replay horizon; local persisted blocks are not automatically scanned to backfill.

### Exercise 7 — Backlog After Outage

Source emits 8,000 samples/s, receiver down 30 minutes. Ideal accumulated backlog?

**Answer:** `8,000 × 1,800 = 14,400,000 samples`.

### Exercise 8 — Catch-Up Time

After recovery, successful send throughput is 12,000/s while source continues producing 8,000/s. How long for the 14.4M backlog?

**Answer:** Spare throughput 4,000/s; needs `14,400,000/4,000 = 3,600s = 60 minutes`, assuming no WAL loss and steady rates.

### Exercise 9 — Insufficient Capacity

Source 8,000/s, receiver sustains 7,000/s. Will backlog shrink?

**Answer:** No. Backlog grows by ~1,000/s, or ~3.6 million samples per hour if conditions persist.

### Exercise 10 — Pending and WAL

`samples_pending` sits flat at 100,000 during receiver downtime. Does that mean backlog stopped growing?

**Answer:** No. Queues may be full and reader blocked; unread WAL continues accumulating samples.

### Exercise 11 — `capacity`

You raise capacity from 10,000 to 100,000. Does WAL retention increase tenfold?

**Answer:** No. Capacity is an in-memory buffer per shard, raising RAM and burst tolerance without altering WAL checkpoint/truncation.

### Exercise 12 — `max_shards`

`shards_desired` hits max while the receiver steadily returns 429 from quota exhaustion. Better action?

**Answer:** Verify/raise quota or cut ingest rate; raising concurrency typically worsens throttling.

### Exercise 13 — `sample_age_limit`

What happens if you set `sample_age_limit: 30m` during a multi-hour backlog?

**Answer:** Sender may intentionally drop samples older than 30 minutes to catch up to present; remote loses history. Avoid if RPO requires preserving that data.

### Exercise 14 — Why Retries Aren't Enough

`samples_retried_total` rises while `samples_failed_total` stays flat. Can you guarantee zero data loss?

**Answer:** No. Loss can still happen via WAL expiry, `sample_age_limit`, filtering, or receiver-side gaps; check dropped counters, timestamps, and remote query gaps.

### Exercise 15 — Local vs Remote Divergence

Local `up{job="checkout"}=1`, remote queries show no `up` for 20 minutes. Can you conclude scraping failed?

**Answer:** No. Could be remote write backlog/receiver down, differing labels/tenant/retention, or write relabel filtering.

### Exercise 16 — Batch Size

Receiver returns 413 on large batches. Which field can be lowered?

**Answer:** Check `max_samples_per_send`, body limits, compression, and receiver settings. Lower batch size only after confirming the cause.

### Exercise 17 — Timestamp Lag

`time() - queue_highest_sent_timestamp_seconds` climbs steadily when there are zero incoming samples. Is the receiver definitely down?

**Answer:** No. With no new samples, sent timestamp also stops moving; guard on incoming rate and active time series.

### Exercise 18 — Alerting Before WAL Limit

Why is alerting first at exactly 120 minutes lag too late?

**Answer:** The WAL may already have truncated older regions, leaving no response margin or catch-up time. Set early thresholds with RPO buffer margin.

### Exercise 19 — Remote Write 2.0

Should you switch `protobuf_message` to v2 just to cut retries?

**Answer:** No. Sender and receiver must both support the protocol; schema mismatches can cause permanent HTTP 400 failures. Test interoperability first.

### Exercise 20 — Backfill

WAL truncated while local TSDB blocks remain. Will restarting Prometheus automatically replay those blocks?

**Answer:** No. You need a backend-supported import/backfill workflow checking duplicates, out-of-order, and tenant labels.

### Exercise 21 — Testing Without Causing Incidents

You want to learn how Prometheus reacts to 503s. Must you stop a production receiver?

**Answer:** No. Use an isolated lab sender and receiver, observe queues/retries/lag, then recover.

### Exercise 22 — Failures vs Retries

How do `samples_retried_total` and `samples_failed_total` differ?

**Answer:** Retried tracks samples retried after recoverable send errors; failed tracks samples hitting non-recoverable errors. Check dropped counters and receiver-side ingest too to confirm data loss.

## 16. Operational Checklist When Receiver Is Interrupted

- [ ] Know the exact sender Prometheus, receiver, and remote endpoint name/tenant.
- [ ] Distinguish local scrape/TSDB availability from remote data availability.
- [ ] Understand each `remote_write` endpoint has its own queue manager/shards.
- [ ] Know the pipeline WAL reader → shard queue → batch POST.
- [ ] Understand a full queue can block the WAL reader on that pipeline.
- [ ] Never mistake in-memory queue pending for total WAL backlog.
- [ ] Know 5xx generally retries with backoff; 4xx other than 429 generally do not.
- [ ] Check `retry_on_http_429` policy and receiver quotas.
- [ ] Never raise shards while the receiver is overloaded without measurements.
- [ ] Calculate RAM budget before raising capacity/shards/batch size.
- [ ] Distinguish `batch_send_deadline` from `remote_timeout` and WAL retention.
- [ ] Understand `sample_age_limit` can intentionally drop stale samples.
- [ ] Alert significantly earlier than the ~2-hour limit of standard WAL-based remote write.
- [ ] Never assume 15-day local TSDB automatically backfills remotely.
- [ ] Monitor `samples_pending`, sent rate, retries, failed, and dropped samples.
- [ ] Preserve endpoint/replica labels when aggregating metrics.
- [ ] Monitor type-specific counters for histograms/exemplars if used.
- [ ] Monitor highest sent timestamp while guarding against zero incoming samples.
- [ ] Cross-check newest enqueued timestamp and WAL reader progress.
- [ ] Compute backlog and catch-up time from actual spare throughput.
- [ ] Know `R_out <= R_in` means backlog will never drain on its own.
- [ ] Monitor receiver query/ingest health beyond sender metrics alone.
- [ ] Classify DNS/TLS/auth/429/5xx/400/413 instead of retrying blindly.
- [ ] Maintain a runbook protecting local TSDB and disk/WAL during outages.
- [ ] Never delete WAL/chunks/blocks to fix remote backlog.
- [ ] Switch 1.0/2.0 protocol only when receiver supports it and tests pass.
- [ ] After receiver recovery, wait for verified catch-up before closing the incident.
- [ ] Reconcile time ranges and metric labels between local and remote.
- [ ] Quantify real remote data loss and never assume auto-backfill.
- [ ] For multi-day outage tolerance, architect proper durable buffering/failover.
- [ ] Test recovery in a lab and verify real backend retry/backpressure behavior.
- [ ] Document RPO, owner, escalation, rollback, and Grafana/alert impacts.


**Core takeaway:** Prometheus remote write **ships from the WAL through shard queues with retries/backoff**, yet when the receiver falls behind, a full shard can block the WAL reader and pile backlog outside memory queues. The sender retries transient errors, but **WAL-based replay is not infinite**; prolonged outages create gaps that will not automatically refill even when local TSDB holds history. A safe operational plan tracks **lag, pending, retries, failed, dropped, WAL progress, and receiver capacity**, while clearly defining when backfills or stronger buffering architectures are needed.

## References

- [Prometheus — Remote write tuning: WAL, shard queues, backpressure, 2-hour limit, and parameters](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Configuration: remote_write, queue_config, sample_age_limit, retry_on_http_429](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#remote_write)
- [Prometheus — Storage: WAL segments, Head, TSDB blocks, and retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Remote Write 1.0 specification: retries, ordering, HTTP status](https://prometheus.io/docs/specs/prw/remote_write_spec/)
- [Prometheus — Remote Write 2.0 specification: HTTP 429, 5xx, backoff, and protocol](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/)
- [Prometheus — Agent mode: separate WAL buffer limits](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)
- [Prometheus — Remote write implementation metrics: queue manager](https://github.com/prometheus/prometheus/blob/main/storage/remote/queue_manager.go)
- [Grafana Labs — How to troubleshoot remote write issues in Prometheus](https://grafana.com/blog/how-to-troubleshoot-remote-write-issues-in-prometheus/)
- [Prometheus — promtool: configuration validation](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
