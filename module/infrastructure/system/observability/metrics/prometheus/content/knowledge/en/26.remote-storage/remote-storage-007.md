# Monitoring Lag, Pending Data, and Failed Samples

## Lesson Objectives

In the **Remote Storage** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, after Prometheus scrapes metrics, updates the TSDB, and possibly runs PromQL/recording/alerting rules, the data is often sent to a remote storage system via `remote_write`. A system can **scrape successfully locally while `remote_write` is lagging**, **building up a queue backlog**, **retrying deliveries repeatedly**, or **dropping samples**. If an operations team only monitors `up` on Prometheus while ignoring the path from the WAL to the remote receiver, it can easily assume that the observability pipeline has complete data.

This lesson focuses on the three direct questions in the title:

1. **Lag:** how far behind the incoming data is the latest timestamp accepted/successfully sent by the queue?
2. **Backlog (pending data):** how many samples are waiting in the shard queues, is the WAL watcher falling behind ingestion, and is there enough send throughput to catch up?
3. **Failures:** which errors are retried, which errors are non-recoverable, which samples are dropped by policy or due to faults, and what has the remote receiver actually accepted?

Beyond these questions, you will learn how to distinguish send latency from lag, detect queue saturation, design dashboards and alerts, calculate catch-up budgets, read the differences between Remote Write 1.0 and 2.0, and troubleshoot incidents without recklessly altering production data or configuration.

After this lesson, you will be able to:

- Describe the `scrape → WAL → WAL watcher → queue shards → batch HTTP → remote receiver` pipeline, including what happens when a shard fills up.
- Identify `prometheus_remote_storage_*` self-metrics and destination-identifying labels (`remote_name`, `url` depending on version).
- Write PromQL queries to measure lag from `queue_highest_timestamp_seconds` and `queue_highest_sent_timestamp_seconds`, while understanding the limitations of computing `time() - highest_sent_timestamp`.
- Monitor `samples_pending`, `enqueue_retries_total`, shard count, `shards_desired`, and `shards_max`.
- Distinguish `samples_failed_total`, `samples_retried_total`, and `samples_dropped_total{reason=...}`; do not treat every retry as permanent data loss.
- Compute send throughput from `samples_total`, HTTP batch latency via `sent_batch_duration_seconds`, and compare with the ingest rate to predict whether the backlog is growing or shrinking.
- Understand the WAL lifecycle risk during prolonged remote outages; never promise that data is always safe just because local Prometheus can still query it.
- Use dashboards, alert rules, runbooks, and a read-only lab to isolate faults caused by the sender, network, proxy, receiver, queue configuration, or write relabeling.
- Check v1/v2 `protobuf_message` compatibility and interpret response headers reporting the number of samples/histograms/exemplars accepted by the receiver.
- Design safe policies for secrets, endpoint labels, and independent sender monitoring while `remote_write` is failing.

**Scope:** This is an independent technical knowledge document for Prometheus server/remote-write senders. Exact metric names, labels, and detailed behaviors must be verified against `/metrics`, your Prometheus version, and your actual receiver; Thanos, Grafana Mimir, Cortex, VictoriaMetrics, Grafana Alloy, and cloud receivers have different limits, quotas, retention, and ingestion confirmation mechanisms. All URLs, hostnames, tokens, and measurements in this lesson are illustrative examples, not test results from a live production system.

## 1. Remote Write Pipeline Architecture and Three Signal Groups

### 1.1. Sender and Receiver Are Two Distinct Roles

The Prometheus server scrapes metric targets, writes samples to the local TSDB/WAL, and can serve queries and run alerts independently of remote storage. When `remote_write` is enabled, each destination has its own delivery path with a queue manager reading from the WAL.

```mermaid
flowchart LR
  A["Exporters / applications"] --> B["Prometheus scrape"]
  B --> C["Local TSDB Head + WAL"]
  C --> D["WAL watcher for destination"]
  D --> E["Queue shard 1"]
  D --> F["Queue shard 2"]
  D --> G["Queue shard N"]
  E --> H["Batch HTTP remote_write"]
  F --> H
  G --> H
  H --> I["TLS / proxy / network"]
  I --> J["Remote receiver"]
  J --> K["Remote backend ingest, storage, query"]
  C --> L["Local PromQL / recording / alerting"]
```

- **Healthy local ingestion** does not prove **healthy remote ingestion**.
- **A successful HTTP request** confirms acceptance according to the protocol/receiver contract, and does not automatically guarantee that the data has been replicated or durably stored across every backend.
- **Healthy remote read/query** does not prove that another destination is not falling behind.
- A server configured with multiple `remote_write` destinations must be monitored **per destination**, rather than summing them together and masking a failing destination.

### 1.2. Three Kinds of Time Must Not Be Conflated

| Term | Example | Meaning |
| --- | --- | --- |
| Scrape timestamp | 10:00:00 | Point in time the sample reflects for the metric |
| Send request duration | 230 ms | Time for an HTTP batch request to be sent and receive a response |
| Remote-write lag | 90 s | Timestamp distance between queue progress and sent samples |
| Remote receiver visibility delay | 120 s | Delay until the backend query layer sees the data, potentially including ingest/indexing/caching |
| Alert evaluation time | 10:02:00 | Point in time the rule evaluates the expression, not the sent sample timestamp |

**Low send request duration does not guarantee low lag**: a queue holding 500,000 pending samples can send each batch in just 100 ms and still lag by several minutes. Conversely, a batch taking 1 second in a low-traffic system does not necessarily mean a backlog is building.

### 1.3. The Three Shortest Triage Questions

1. **Is there a backlog?** Check `prometheus_remote_storage_samples_pending` and the WAL watcher position.
2. **Is there lag?** Check the pair `prometheus_remote_storage_queue_highest_timestamp_seconds` / `queue_highest_sent_timestamp_seconds`, along with the ingest source.
3. **Are there errors or drops?** Check `samples_failed_total`, `samples_retried_total`, `samples_dropped_total` with `reason`, plus logs and HTTP status codes.

Your investigation must answer all three rather than applying a single default pending-sample threshold across every system.

## 2. Minimal Configuration and Destination Identity

### 2.1. A Clearly Named `remote_write`

Illustrative configuration snippet in `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-a
    prometheus_replica: replica-1

remote_write:
  - name: longterm-a
    url: https://metrics-receiver.example.org/api/v1/push
    remote_timeout: 30s
    queue_config:
      capacity: 10000
      min_shards: 1
      max_shards: 50
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
```

The configuration above is **illustrative to explain fields** and should not be copied verbatim into production. Defaults vary by version and receiver; not all of the numbers shown here need to be specified manually. The address is a placeholder and does not include real authentication, TLS trust chains, or secret-management mechanisms.

`name` helps distinguish destinations in metrics and logs. Prometheus typically attaches `remote_name` and `url` labels to queue manager self-metrics; **verify the actual labels** using a Table query before relying on selectors. Do not embed tokens into `url` or custom headers in practice; secrets should reside in a secret manager or a protected credentials file reference.

### 2.2. Two Destinations Must Be Monitored Separately

```yaml
remote_write:
  - name: regional-a
    url: https://rw-a.example.org/api/v1/push
  - name: archive-b
    url: https://rw-b.example.org/api/v1/push
```

If receiver A is working while B fails, `sum(prometheus_remote_storage_samples_total)` may keep rising, making an aggregated dashboard look normal. You should graph:

```promql
rate(prometheus_remote_storage_samples_total[5m])

prometheus_remote_storage_samples_pending

prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

while preserving destination and server labels (`job`, `instance`, `remote_name`/`url`) so you know exactly which target is affected.

### 2.3. Write Relabeling Alters the Sent Dataset

`write_relabel_configs` is applied to samples before sending and **after external labels**. Example narrowing the metric scope:

```yaml
remote_write:
  - name: longterm-a
    url: https://metrics-receiver.example.org/api/v1/push
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'http_.*|up'
        action: keep
```

This is an **intentional data-selection change**: non-matching metrics are dropped **on purpose** and must not be treated as a remote receiver fault. If `node_cpu_seconds_total` is missing from a remote storage dashboard, inspect `write_relabel_configs` before concluding the queue is dropping data unexpectedly.

### 2.4. Self-Monitoring Risk During a `remote_write` Outage

If `prometheus_remote_storage_*` metrics are only shipped to the very receiver that is failing and Grafana queries that receiver, the on-call team may **fail to see the latest error signals**. You need an **independent** observability path:
- Local Prometheus self-scraping and local alerting rules.
- An Alertmanager receiver independent of the failing remote storage system.
- Or an external monitoring/secondary channel designed for high availability.

**Never** rely on the remote receiver as the sole data source for dashboards monitoring the health of the delivery pipeline into that same receiver.

## 3. From WAL to Queue: Why Pending Does Not Equal Total Backlog

### 3.1. Per-Destination WAL Reading Path

Each destination has a WAL watcher that reads matching sample and metadata records and enqueues them into shard queues for batched delivery. The queue manager can dynamically resize the shard count based on incoming sample rate, backlog, and send duration.

Suppose:
- Local Prometheus ingests 20,000 samples/s.
- The receiver can steadily accept 15,000 samples/s.
- The 5,000 samples/s gap accumulates over time.

Over an ideal 10-minute window:

\[
B = (20\,000 - 15\,000) \times 600 = 3\,000\,000\ \text{samples}
\]

This is a **total backlog estimate** excluding relabeling, dropped samples, retries, histograms/exemplars, and blocking effects. **Do not** expect `samples_pending` to equal exactly 3 million when the queues only hold the subset of data already read from the WAL.

### 3.2. One Full Shard Can Block WAL Reading Across All Shards

Prometheus documentation explains that when a single shard's queue fills up, reading from the WAL into the shards can **block** until space frees up. This causes the backlog to accumulate **on the WAL side**, not solely inside `samples_pending`.

Therefore:

- High `samples_pending`: the shard queues currently hold many unsent samples.
- `samples_pending` near its ceiling with rising `enqueue_retries_total`: the queue is likely blocking.
- Moderate `samples_pending` while the WAL watcher falls far behind: reading may be blocked or unable to keep pace, so the backlog has not entered the in-memory queues yet.
- `samples_pending=0` when there is no traffic: normally healthy; however, if paired with a very old sent timestamp, verify whether the sender is still receiving new data.

### 3.3. Reading WAL Position Traces

Commonly used metrics:

```promql
prometheus_tsdb_wal_segment_current

prometheus_wal_watcher_current_segment
```

The first metric indicates the latest WAL segment currently written by TSDB (version-dependent); the second indicates the WAL segment currently being read by the remote write WAL watcher. Segment distance helps identify when the watcher falls behind, though **a segment count difference does not convert directly into seconds or samples**: segment size and sample throughput per segment vary.

On modern servers or components that do not use the traditional local TSDB WAL, metric names or labels may differ or be absent. Verify against your specific version and sender/receiver implementation.

### 3.4. In-Memory Queues Do Not Replace WAL Retention

`queue_config.capacity` specifies how many samples a queue can buffer **per shard**, not how many samples Prometheus guarantees to preserve on disk after a crash. The `WAL` has its own checkpointing and truncation lifecycle; during a prolonged receiver outage, the sender may lose access to old unsent WAL records.

**Do not** increase queue capacity thinking it guarantees data will never be lost: it increases RAM usage and does not make the WAL persist indefinitely.

## 4. Key Metrics and Units

The table below is based on Prometheus documentation and the current queue manager implementation. Some other exporters use the reversed name `failed_samples_total`, whereas the **Prometheus server** metric is `prometheus_remote_storage_samples_failed_total` — always verify from `/metrics` rather than relying on blog posts written for different versions or tools.

| Metric | Type | Primary Meaning |
| --- | --- | --- |
| `prometheus_remote_storage_queue_highest_timestamp_seconds` | Gauge Unix seconds timestamp | Highest timestamp **enqueued** into the destination's queue |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Gauge Unix seconds timestamp | Highest timestamp the queue recorded as **successfully sent** |
| `prometheus_remote_storage_samples_pending` | Gauge | Number of **float samples** currently waiting in shard queues |
| `prometheus_remote_storage_samples_total` | Counter | Total float samples recorded as sent to remote storage |
| `prometheus_remote_storage_samples_failed_total` | Counter | Float samples that failed to send due to **non-recoverable** errors |
| `prometheus_remote_storage_samples_retried_total` | Counter | Float samples that failed to send and were **retried** due to recoverable errors |
| `prometheus_remote_storage_samples_dropped_total` | CounterVec, `reason` | Samples dropped after WAL read before sending, including policy or unknown ref |
| `prometheus_remote_storage_enqueue_retries_total` | Counter | Failed enqueue attempts because a shard queue was full |
| `prometheus_remote_storage_sent_batch_duration_seconds` | Histogram | Duration of batch send calls to the receiver |
| `prometheus_remote_storage_shards` | Gauge | Current number of active shards |
| `prometheus_remote_storage_shards_desired` | Gauge | Number of shards estimated as needed by the autoscaler |
| `prometheus_remote_storage_shards_min` / `_max` | Gauge | Configured shard count bounds |
| `prometheus_remote_storage_shard_capacity` | Gauge | Capacity per shard |
| `prometheus_remote_storage_max_samples_per_send` | Gauge | Maximum samples per send request |
| `prometheus_remote_storage_bytes_total` | Counter | Bytes of data sent after compression |
| `prometheus_remote_storage_samples_in_total` | Counter | Samples entering the remote storage queue path |
| `prometheus_remote_storage_histograms_*` | Gauge/Counter by suffix | Dedicated statistics for native histograms |
| `prometheus_remote_storage_exemplars_*` | Gauge/Counter by suffix | Dedicated statistics for exemplars |

**Version warning:** The legacy `prometheus_remote_storage_highest_timestamp_in_seconds` metric may still appear but is marked **deprecated** in the Prometheus codebase; prefer `queue_highest_timestamp_seconds` because it is accurately scoped per destination. Other agents or remote systems may rename metrics or labels, so inspect actual `HELP` text and labels on the sender.

### 4.1. Float Samples Do Not Represent All Data Types

On systems using **native histograms** and exemplars, looking solely at `samples_total`/`samples_pending` misses dedicated data types. Include:
- `histograms_total`, `histograms_pending`, `histograms_failed_total`, `histograms_retried_total`, `histograms_dropped_total`.
- `exemplars_total`, `exemplars_pending`, `exemplars_failed_total`, `exemplars_retried_total`, `exemplars_dropped_total`.

Never add one histogram sample to one float sample and assume equal wire bytes or payload size. Native histograms have distinct payload structures and semantics; wire and CPU costs depend on bucket layout and protocol version.

### 4.2. The `remote_name` and `url` Labels

Example labelset:

```text
prometheus_remote_storage_samples_pending{
  job="prometheus",
  instance="prom-a:9090",
  remote_name="longterm-a",
  url="https://metrics-receiver.example.org/api/v1/push"
} 32000
```

This is a structural illustration only. In real deployments, `url` may reveal internal paths or non-sensitive tenant identifiers controlled by Prometheus. Do not export these self-metrics to public observability backends if URLs or labels expose sensitive topology or internal system names.

### 4.3. Rule of Not Losing Identity During Aggregation

If operating multiple Prometheus replicas and multiple destinations, do not run:

```promql
sum(prometheus_remote_storage_samples_pending)
```

and label it "pending for remote endpoint A." That sums across all endpoints and instances, masking the failing source. Prefer preserving identity:

```promql
sum by (job, instance, remote_name, url) (
  prometheus_remote_storage_samples_pending
)
```

On some systems where `url` is long or labels differ, you may keep `instance,remote_name` if `remote_name` is unique per server. Verify uniqueness before dropping identity dimensions.

## 5. Measuring Lag: The Two Queue Timestamps and Their Semantics

### 5.1. Queue Progress Lag (`queue-to-sent lag`)

Modern Prometheus exposes two gauges **per `remote_write` destination**:

```promql
prometheus_remote_storage_queue_highest_timestamp_seconds

prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Definitions:
- `queue_highest_timestamp_seconds`: highest timestamp **enqueued**, meaning it has entered the queue path for the remote destination.
- `queue_highest_sent_timestamp_seconds`: highest timestamp the queue **recorded as successfully sent**.
- Both are **Unix timestamps in seconds**, not "lag durations" by themselves.
- In the source code, gauges may initialize to **0** before any data has been processed.

A basic expression:

```promql
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
  -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
```

The result is in **seconds**. For example, if enqueued = 1,800,000,120 and sent = 1,800,000,030, progress lag is 90 seconds. `clamp_min` prevents unexpected negative results during startup or resharding, but it **does not** substitute for checking that both gauges hold valid non-zero values.

**Important:** Vector subtraction only matches series with identical labelsets. Never attempt to `sum` timestamps across destinations; summing Unix timestamps is meaningless. Check `remote_name`/`url` and server identity labels before aggregating.

### 5.2. Filtering Out Queues Without Valid Timestamps

To avoid a huge spurious number while `highest_sent_timestamp` is still 0, use:

```promql
(
  clamp_min(
    prometheus_remote_storage_queue_highest_timestamp_seconds
    -
    prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
    0
  )
)
and
(
  prometheus_remote_storage_queue_highest_timestamp_seconds > 0
)
and
(
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
)
```

The `and` operators match series sharing the same labelset and keep only pairs where both timestamps are positive. However, **filtering out a queue that has never sent makes the expression empty, not healthy**: configure **a separate alert** for cases where the source has enqueued data while the sent timestamp remains 0 over time.

### 5.3. Absolute Freshness: `time() - sent_timestamp`

A common expression is:

```promql
time()
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

This reports the **age of the newest sample timestamp recorded as successfully sent by the queue**, relative to the query evaluation time. This is data *freshness age*, not pure queue lag.

Key differences:
- If traffic stops completely at midnight after `remote_write` has drained every sample, `time() - sent` **keeps growing indefinitely**, even though the queue is empty and healthy.
- If samples arrive with **clock-skewed timestamps** or from historical backfills, this age does not reflect network latency.
- If `sent=0`, the result is roughly the current Unix epoch in seconds (a massive number)—do not label that "decades of remote lag."
- If timestamps come from the future, the result is negative; investigate clock skew or source timestamps instead of blindly clamping to 0.

Use freshness age as a **supplementary signal**, especially alongside evidence that the ingest source is actively producing data.

### 5.4. Risk of Relying Solely on the Highest Timestamp

"Highest sent timestamp" tracks only the **maximum timestamp**, not proof that every **older** sample arrived completely and was durably persisted by the receiver.

A queue can:
- Fail on certain series while still advancing the maximum timestamp.
- Drop samples due to relabeling or age limits.
- Perform retries or overlapping sends so timestamps and counts do not align one-to-one.
- Have separate native histogram or exemplar counters not reflected in float sample metrics.

Therefore, **low lag is necessary but not sufficient** to conclude zero data loss. Always cross-check `failed`, `retried`, `dropped`, WAL watcher metrics, and receiver-side verification.

### 5.5. Distinguishing Old vs. New Timestamp Metrics

Some older documentation and blog posts use the formula:

```promql
prometheus_remote_storage_highest_timestamp_in_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

`highest_timestamp_in_seconds` is a **legacy global metric** (marked deprecated in newer source code). In modern Prometheus, measuring with **queue highest timestamp** from the specific destination is superior because the global timestamp may reflect a different ingest path.

Do not swap metric names by habit if your Prometheus server version does not yet expose the newer metric; verify against your exact version via `/metrics` and document migration notes.

### 5.6. Comparison of Lag Measures

| Measure | PromQL / Source | Purpose |
| --- | --- | --- |
| Queue progress lag | `queue_highest_timestamp_seconds - queue_highest_sent_timestamp_seconds` | How far ahead queue enqueueing is versus successful delivery |
| Sent sample freshness | `time() - queue_highest_sent_timestamp_seconds` | How old the latest sent sample timestamp is |
| Receiver visibility delay | Comparing sample timestamps/queries at the receiver or backend ingestion lag metrics | How long until the receiver accepts and makes data queryable |
| HTTP batch latency | `sent_batch_duration_seconds` | How long one batch takes to complete a send call |

**Do not** collapse all four into a single "remote write latency" panel without clearly stating the exact definition and units.

## 6. Monitoring Backlog: Pending, WAL Segments, and Trends

### 6.1. Samples Waiting in Shard Queues

```promql
prometheus_remote_storage_samples_pending
```

This gauge tracks the **number of float samples waiting** to be sent. A high pending count can be normal during brief ingest bursts, especially if it quickly drains back to baseline.

When multiple endpoints exist, keep destination labels. Avoid setting a static global threshold like "pending > 1000 is always broken" across all senders: 1,000 pending samples at 10 samples/s is completely different from 1,000 samples at 100,000 samples/s.

### 6.2. Backlog Growth / Drain Rate

```promql
delta(prometheus_remote_storage_samples_pending[10m])
```

Because pending is a **gauge**, `delta` is appropriate to estimate the net start-to-end change (note that Prometheus extrapolates to the window boundaries). An increase of +60,000 over 10 minutes means the pending queue tends to accumulate samples; -60,000 means the queue is draining.

`delta` does not mean "lost samples" and does not capture the full WAL backlog if the watcher is blocked. Inspect the **time series curve** of pending rather than a single delta snapshot.

You can use `deriv` for longer-term slope:

```promql
deriv(prometheus_remote_storage_samples_pending[30m])
```

This approximates the gauge's rate of change in samples/second via linear regression. If the backlog oscillates repeatedly, an average slope can hide spikes; combine with max and the raw series.

### 6.3. Pending Relative to Shard Capacity

Using:

```promql
prometheus_remote_storage_shards

prometheus_remote_storage_shard_capacity
```

A reference saturation indicator is:

```promql
prometheus_remote_storage_samples_pending
/
(
  prometheus_remote_storage_shards
  *
  prometheus_remote_storage_shard_capacity
)
```

This is an **estimated queue fill ratio** based on shard count and per-shard capacity, not a guaranteed exact formula across every implementation. It does not strictly account for in-flight samples, WAL backlog, native histograms/exemplars, or transient resharding states, and the denominator shifts during autoscaling.

If capacity or shard metrics are missing, do not fill with 0 and conclude "0% capacity." If shard count is 0 or the queue is initializing, the expression may return empty or `NaN`.

### 6.4. `enqueue_retries_total` as a Queue-Full Signal

```promql
rate(prometheus_remote_storage_enqueue_retries_total[5m])
```

In the current implementation, this metric increments when enqueuing fails because a **shard queue is full**—not HTTP retry counts. Distinguish clearly:
- `enqueue_retries_total`: failures inserting samples into the in-memory queue, usually due to capacity/backpressure.
- `samples_retried_total`: samples that failed an HTTP send with a recoverable error and are being retried.

Both rising together typically indicates a slow receiver filling up the queue; `enqueue_retries` rising alone warrants checking shard/watcher behavior or batch sizing.

### 6.5. WAL Watcher Position vs. Head Writer Position

```promql
prometheus_tsdb_wal_segment_current

prometheus_wal_watcher_current_segment
```

How to interpret:
1. Which newest WAL segment is the TSDB WAL writer creating?
2. Which segment is the destination's WAL watcher currently reading?
3. Is the gap **growing over several minutes** or merely fluctuating normally?
4. Do pending counts and sent timestamps corroborate that the sender is falling behind?
5. Could a restart, config reload, resharding, or backfill explain the difference?

Never subtract segment IDs and label the unit "seconds"; measure timestamp lag separately. Different segments can hold vastly different volumes of data.

### 6.6. Estimating Backlog Catch-Up Time

Suppose the queue already holds 120,000 pending float samples, incoming rate is 10,000 samples/s, the sender achieves a **steady** 14,000 samples/s delivery rate, and we temporarily ignore drops, retries, and histograms:

\[
R_{\mathrm{drain}} = 14\,000 - 10\,000 = 4\,000\ \text{samples/s}
\]

\[
T_{\mathrm{catchup}} = 120\,000 / 4\,000 = 30\ \text{s}
\]

This is only an **estimate for the pending in-memory queue**. If the WAL watcher is millions of samples behind, total recovery time will be much longer. If send throughput does not exceed incoming throughput, the backlog **cannot drain to 0 on its own**, even if shard counts scale up.

## 7. Tracking Errors: Failed, Retried, and Dropped Are Three Distinct Categories

### 7.1. Non-Recoverable Send Failures

```promql
rate(prometheus_remote_storage_samples_failed_total[5m])

increase(prometheus_remote_storage_samples_failed_total[15m])
```

Per the current queue manager source code, this metric counts **float samples that could not be sent due to non-recoverable errors**. When it increases, inspect HTTP status codes, receiver logs, and sample/label validation rules. It is an indicator of **actual data loss risk** on that destination, not just "tried one more time."

However, do not treat `increase` as an exact audit of every lost sample: retries, partial writes, drops, version differences, receiver-specific semantics, and counter resets all affect counts. Furthermore, `increase` extrapolates at window boundaries and can return fractional values.

### 7.2. Recoverable Errors and Retries

```promql
rate(prometheus_remote_storage_samples_retried_total[5m])
```

This metric counts samples that failed to send and were **retried** because the error was classified as recoverable. A single sample can be retried multiple times, so this counter increment rate does not necessarily equal the number of **unique samples** affected. Spikes can result from:
- HTTP 5xx responses from the receiver.
- Transient timeouts or network/TLS errors.
- HTTP 429 if the sender is configured to retry on 429.
- Backend overload/quota throttling, backoff, and recovery.

**Do not label every retry as data loss.** If retries succeed before the WAL ages out and without permanent failures or drops, data may arrive completely; however, lag and backlog may already degrade dashboard freshness and remote alerts.

### 7.3. Dropped Samples: Always Break Out `reason`

```promql
sum by (instance, remote_name, url, reason) (
  rate(prometheus_remote_storage_samples_dropped_total[5m])
)
```

Current Prometheus source code includes reasons such as:

| `reason` | Common Interpretation | Investigation Direction |
| --- | --- | --- |
| `dropped_series` | Series intentionally dropped by relabeling | Confirm policy; often normal |
| `too_old` | Sample older than configured `sample_age_limit` | Inspect backlog, WAL outage, age policy |
| `unintentionally_dropped_series` | Missing series ref mapping / unintended drop | Check watcher, WAL, restarts, or bugs |
| `nhcb_in_rw1_not_supported` | NHCB native histogram unsupported on RW1 path | Check protocol, receiver, and histogram options |
| `nhcb_to_classic_conversion_error` | Failure converting NHCB to classic histogram | Check bucket compatibility/conversion |

The exact list can change across versions and protocols. Never hardcode an alert matching only `reason="too_old"` while silently ignoring all other drop reasons.

### 7.4. Intentional Drops vs. Abnormal Drops

- Drops with `reason="dropped_series"` via `write_relabel_configs` may be **by design**, since those metrics should not be sent to the destination.
- Drops with `reason="too_old"` in a system not meant to discard aged data represent **policy/lag-induced data loss** and typically require remediation.
- Drops with `unintentionally_dropped_series` warrant investigation because they are not expected relabel drops.
- Rising permanent send failures indicate non-recoverable HTTP or receiver rejections.

A well-designed dashboard separates **expected filtered samples** from **unexpected dropped samples**; lumping everything into "data loss" triggers false alarms and obscures real incidents.

### 7.5. Do Not Forget Histograms, Exemplars, and Metadata

For native histograms:

```promql
rate(prometheus_remote_storage_histograms_failed_total[5m])

rate(prometheus_remote_storage_histograms_retried_total[5m])

sum by (reason) (
  rate(prometheus_remote_storage_histograms_dropped_total[5m])
)
```

Exemplars have matching counters: `exemplars_failed_total`, `exemplars_retried_total`, `exemplars_dropped_total`. When sending metadata under Remote Write 1.0, there is a `metadata_*` metric group, though **several metadata metrics are deprecated or RW1-only**; under RW2, metadata travels inline with messages under a different mechanism.

A system with `samples_failed_total=0` but `histograms_failed_total>0` can lose latency distributions while CPU and Gauge time series still arrive normally. Monitor every data type actually configured for export.

### 7.6. Example Symptom Matrix and Initial Diagnosis

| Pending | Retries | Failed / Unexpected Drops | Interpretation |
| --- | --- | --- | --- |
| Rising | Rising | None | Receiver or network experiencing slow/recoverable errors; lag risk |
| Rising | Low / None | None | Capacity/bandwidth/shard/watcher limit or slow receiver not yet erroring |
| Falling | Falling | None | Possibly catching up; verify timestamp lag and receiver visibility |
| Near 0 | None | Failed rising | Samples rejected immediately; empty queue does not mean healthy |
| Near 0 | None | Drop `dropped_series` rising | Likely intentional write relabeling |
| Any | Any | `too_old` rising | Aged samples being discarded; assess impact and recovery |

## 8. Send Throughput and HTTP Batch Latency

### 8.1. Float Samples Sent per Second

```promql
rate(prometheus_remote_storage_samples_total[5m])
```

Unit: **float samples/second** recorded by the queue as sent to remote storage. With multiple destinations, each series maps to a specific destination; never sum across multiple endpoints and call it the throughput of **a single receiver**.

To plot trends, use a Grafana **Range/Time series** panel. To show a recent average throughput snapshot, use **Instant/Stat** with the same `rate(...[5m])`. The 5-minute rate window does not mean the server sends only one batch every 5 minutes.

### 8.2. Comparing Against Queue Input Rate

Some versions expose:

```promql
rate(prometheus_remote_storage_samples_in_total[5m])
```

This helps estimate samples entering the remote queue manager path. An initial comparison:

```promql
rate(prometheus_remote_storage_samples_in_total[5m])
-
rate(prometheus_remote_storage_samples_total[5m])
```

Sustained positive values suggest samples are entering faster than they are sent; negative values during recovery indicate the queue may be catching up.

**This is not an exact "samples about to be lost" formula.** Counters may account at slightly different phases, and relabeled/dropped samples, retries, native histograms/exemplars, and shard/remote config changes create discrepancies. Always inspect pending trends, lag, drops, and receiver acceptance together.

### 8.3. HTTP Batch Send Latency from Histograms

Metric:

```promql
prometheus_remote_storage_sent_batch_duration_seconds
```

For classic histograms exposing `_bucket`, `_sum`, `_count`, calculate the mean:

```promql
rate(prometheus_remote_storage_sent_batch_duration_seconds_sum[10m])
/
rate(prometheus_remote_storage_sent_batch_duration_seconds_count[10m])
```

The result is in **seconds/batch**, not seconds/sample.

Measure p95 per destination/server:

```promql
histogram_quantile(
  0.95,
  sum by (job, instance, remote_name, url, le) (
    rate(
      prometheus_remote_storage_sent_batch_duration_seconds_bucket[10m]
    )
  )
)
```

This gives the p95 **duration of observed batch send calls**, not the p95 lag of samples or remote query visibility delay. If a destination sends very few batches over 10 minutes, quantile estimates have high uncertainty; pick a window with enough events and check batch counts.

### 8.4. High Batch Duration Does Not Necessarily Mean High Receiver CPU

A send call's duration can include:
- DNS lookup, TCP/TLS handshake, or connection pooling delays.
- HTTP proxy/load-balancer queueing and network traversal.
- Receiver request validation, authorization, and ingestion.
- Waiting for HTTP responses or server-side overload.
- Retries/backoff may be tracked by separate metrics depending on implementation.

Isolate the cause using sender logs/timings, proxy access logs, receiver HTTP latency, quota metrics, and network errors. Never blame "slow receiver database" without receiver-side telemetry.

### 8.5. Byte Throughput and Payload Size

```promql
rate(prometheus_remote_storage_bytes_total[5m])

rate(prometheus_remote_storage_bytes_total[5m])
/
rate(prometheus_remote_storage_samples_total[5m])
```

The first query yields **bytes/s transmitted** (per the remote storage metric); the second yields **bytes per sent float sample** if scoped to the same destination with float samples. However, if batches also carry native histograms, exemplars, or other data types, the ratio does not represent the true payload size of an individual sample. Division by zero produces `NaN`/`Inf`.

Do not assume a single measured ratio reflects a universal compression ratio across all samples. Cardinality, labels, metadata, histogram layouts, and batching all affect bytes per sample.

### 8.6. Handling Counter Resets Properly

All metrics ending in `_total` are Counters; apply `rate`/`increase` **per server and destination** before aggregating. When Prometheus restarts or a `remote_write` reload recreates queues, counters can reset or labelsets can disappear/change.

Do not run:

```promql
rate(
  (sum(prometheus_remote_storage_samples_total))[5m:]
)
```

across multiple senders because summing Counters beforehand can hide resets. Instead use:

```promql
sum by (remote_name) (
  rate(prometheus_remote_storage_samples_total[5m])
)
```

**Aggregate only** when you explicitly want total throughput across multiple Prometheus instances sharing a remote name. To debug individual senders, keep `instance`/`job`/`cluster`.

## 9. Shard Autoscaling and Backpressure

### 9.1. Shards as the Unit of Send Concurrency

Each `remote_write` destination maintains queue shards that buffer samples and send HTTP batches. Prometheus adjusts the number of active shards dynamically based on incoming sample rate, backlog, and send latency.

Gauges:

```promql
prometheus_remote_storage_shards

prometheus_remote_storage_shards_desired

prometheus_remote_storage_shards_min

prometheus_remote_storage_shards_max
```

Reading them:
- `shards`: currently active shards.
- `shards_desired`: number of shards the algorithm estimates are needed to keep up with load.
- `shards_max`: ceiling set by `queue_config.max_shards`.
- `shards_min`: floor set by `queue_config.min_shards`.

A `shards_desired` value exceeding `shards_max` for several minutes while pending/lag rises signals that **the delivery path lacks capacity under current config** — though it does not prove raising max will help if the receiver is already overloaded.

### 9.2. When Is the Shard Ceiling the Bottleneck?

```promql
prometheus_remote_storage_shards_desired
>
prometheus_remote_storage_shards_max
```

Returns queues whose desired count exceeds the configured limit. A brief snapshot may just reflect a short spike or resharding; combine with:

```promql
max_over_time(
  (
    prometheus_remote_storage_shards_desired
    /
    prometheus_remote_storage_shards_max
  )[15m:]
)
```

This is a subquery example checking whether the ceiling was exceeded at any point in the past 15 minutes; across large fleets, subqueries carry evaluation cost. If your goal is simply alerting on a sustained condition, a PromQL comparison combined with `for` is simpler.

### 9.3. Simple Capacity Model

Suppose:
- Each batch averages 2,000 float samples.
- One shard completes 5 batches/s on average (including send time and overhead).
- 4 shards are active.

Ideal throughput:

\[
R_\mathrm{send}\approx 2\,000\times5\times4
=40\,000\ \text{samples/s}
\]

If ingestion is 30,000 samples/s, there is a theoretical 10,000 samples/s catch-up margin. In practice, however:
- Batches are often only partially filled.
- Receivers enforce per-tenant or per-connection quotas.
- HTTP 429/5xx responses trigger backoff and retries.
- The WAL watcher may not read fast enough.
- Encoding/compression and network bandwidth can bottleneck.
- Multiple shards compete against the same receiver.

Treat this formula as an **intuitive model**, not an SLA. Measure `samples_total`, `sent_batch_duration_seconds`, pending counts, and CPU/RAM before changing `max_shards`.

### 9.4. Increasing Shards Can Make Things Worse

Raising `max_shards`:
- Opens more concurrent HTTP requests toward the receiver.
- Increases RAM consumption for queue buffers and series caches.
- Increases encoding/compression CPU and network connections.
- Can push the receiver into 429/5xx errors, triggering even more retries/backoff.
- Can degrade overall Prometheus performance as RAM/CPU compete with TSDB and querying.

Only test increasing shards after confirming the receiver has spare capacity, the network is unthrottled, resource budgets allow it, and rollout is controlled. Never jump from 50 to 500 just because pending is high.

### 9.5. Relationship Between Capacity and `max_samples_per_send`

Prometheus recommends setting `capacity` roughly **3–10× `max_samples_per_send`** to buffer enough data for multiple in-flight requests. This is a heuristic, not a universally optimal rule.

Example:
- `capacity=10000` samples/shard.
- `max_samples_per_send=2000` samples/batch.
- Buffer-to-batch ratio = 5.

With 20 shards:

\[
\text{queued sample slots}\approx20\times10\,000=200\,000
\]

The remote write tuning documentation notes that queue memory scales roughly with:

\[
N_\mathrm{shards}\times(\mathrm{capacity}+\mathrm{max\_samples\_per\_send})
\]

This excludes the series ID-to-label cache, Head/WAL memory, metadata, histogram samples, and Go runtime overhead. Never convert slot counts directly into "exact x bytes."

### 9.6. `batch_send_deadline` and `max_samples_per_send`

- `max_samples_per_send`: maximum batch size, constrained by receiver limits.
- `batch_send_deadline`: maximum wait time before sending a partially filled batch.
- Larger batches can reduce per-second HTTP overhead if the receiver handles them well, at the expense of higher per-request latency, encoding CPU, and memory.
- Longer deadlines improve efficiency at low throughput at the cost of staler delivered samples.

If an SLO requires remote visibility under one minute, an overly long deadline on a low-traffic workload is misaligned. Conversely, a historical analytics system without real-time requirements can tolerate longer batching.

### 9.7. Backoff Must Balance Recovery Against Overload

`min_backoff` and `max_backoff` control retry intervals via exponential backoff. When a receiver recovers from an outage, too many clients retrying simultaneously can cause a **thundering herd**.

Never force `min_backoff=0` or disable retries/backoff simply to drain queues faster. Review logs, HTTP status codes, and quotas, and tune within what the receiver can absorb.

## 10. WAL Lifecycle and Data Loss Risk During Prolonged Outages

### 10.1. The WAL Is Not an Infinite Queue

Remote write relies on the local WAL to replay samples after temporary disruptions. However, the WAL serves local TSDB and follows its own checkpointing and truncation lifecycle. Prometheus remote write tuning docs warn that if a destination **fails to receive data continuously for longer than roughly two hours**, unsent WAL records may be truncated and lost due to WAL cleanup.

**Do not promise "every system has exactly 2 hours."** The two-hour mark is a **critical risk guideline for the default WAL model**, not a substitute for checking your release, server mode, storage config, alternative agent remote-write paths, and recovery design.

### 10.2. Outage Impact Timeline

```text
00:00  Sender healthy; sent timestamp keeps pace with enqueued.
00:05  Remote endpoint starts returning 503/timeouts.
00:06  samples_retried_total rises; batch duration increases.
00:10  samples_pending rises; shards_desired climbs.
00:20  A shard fills up; enqueue_retries_total increases.
00:30  WAL watcher falls far behind; pending may plateau at ceiling.
01:30  High WAL backlog and disk pressure risk.
02:10  If older records are truncated before being read/sent,
       remote samples may be permanently lost via normal queue replay.
02:15  Receiver recovers; send rate exceeds new ingest rate.
02:30  Pending drains, but permanent failures and drops still require verification.
```

This timeline illustrates the mechanism and **is not a literal replay of a specific version**. A receiver may recover before data loss occurs, while setups with multiple sources, blocks, or backfills behave differently.

### 10.3. Why Increasing Local Retention Time Does Not Extend Remote WAL Replay

`storage.tsdb.retention.time` governs retention of **completed TSDB blocks**. It does not turn the `remote_write` WAL replay window into an unbounded buffer, because WAL checkpointing and truncation follow the Head lifecycle.

Increasing local retention lets you query older history **inside local Prometheus**, but **does not automatically re-send** samples lost from the remote queue. To backfill a lost window, follow an approved import/backfill/remote-storage-provider procedure with proper duplicate and out-of-order handling—never copy raw block files straight at a remote write endpoint.

### 10.4. Recovery Backlog vs. Permanent Data Gap

- **Recovery backlog:** unsent samples still exist in the WAL/queue and will resume transferring once the receiver recovers.
- **Permanent gap:** samples were dropped, truncated from WAL, or permanently rejected by the receiver; a healthy queue afterward will not automatically fill that hole.
- **Receiver visibility gap:** the sender records successful delivery, yet backend queries do not show the data due to indexing, cache, tenant mismatch, or receiver failure; investigate on the receiver side.

Never declare historical data fully restored solely because `samples_pending` drops back to 0. Query the receiver for the same labelsets and timestamps, and inspect failure/drop counters.

### 10.5. Runbook When an Outage Approaches the WAL Limit

Priorities:
1. Quickly assess **remote-write lag**, watcher segment gap, and outage duration.
2. Protect **local Prometheus ingestion**, disk space, and local query availability; avoid compounding failures.
3. Contact the receiver/platform owner to investigate 429/5xx, network, auth, or quota issues.
4. Never delete the WAL or queue, or disable `remote_write` just to "silence errors."
5. If the receiver cannot recover in time, activate an approved DR or alternate destination plan, confirming duplicate and backfill semantics.
6. Upon receiver recovery, monitor recovery throughput, `too_old` drops, permanent failures, and query visibility.
7. Quantify any real data gap and file a data-loss ticket if backfilling is impossible.

## 11. Remote Write 1.0 and 2.0: Why "Successful" Delivery Still Needs Verification

### 11.1. Two Protobuf Messages

Prometheus configuration provides:

```yaml
remote_write:
  - name: longterm-a
    url: https://metrics-receiver.example.org/api/v1/push
    protobuf_message: prometheus.WriteRequest
```

According to current documentation, the legacy default is `prometheus.WriteRequest` (Remote Write 1.0). When supported, you can configure:

```yaml
protobuf_message: io.prometheus.write.v2.Request
```

Remote Write 2.0 supports a more efficient message format carrying metadata, start timestamps, and native histograms under updated semantics. **Do not switch just because you heard RW2 is faster**: the receiver must support the new message schema, validation, and response headers.

Specifically, **the Remote Write 2.0 specification remains in experimental/release-candidate status as of October 2026 docs**; verify versions, specs, and provider implementations before rolling out. Written-count acknowledgment headers and sample types directly affect data completeness policies.

### 11.2. V2 Acknowledges Counts of Accepted Elements

The Remote Write 2.0 specification defines response headers:

```text
X-Prometheus-Remote-Write-Samples-Written: <number>
X-Prometheus-Remote-Write-Histograms-Written: <number>
X-Prometheus-Remote-Write-Exemplars-Written: <number>
```

These are **response header** formats, not YAML request settings. They indicate how many elements of each type **the receiver accepted for writing under the receiver's contract**. They do not confirm offsite backups or indefinite retention.

A 2xx response with missing or zero headers does not guarantee all data was processed:
- For synchronous receivers, the spec requires appropriate written headers.
- `202 Accepted` with asynchronous processing is an exception and does not strictly require synchronous final counts.
- An RW2 sender talking to an older RW1 receiver might receive 2xx while the receiver fails to decode the new protobuf properly; verify compatibility and 415 detection.

### 11.3. HTTP Status Codes and Initial Retry Behavior

| HTTP / Error | Common Meaning | Investigation |
| --- | --- | --- |
| 2xx | Receiver accepted per contract | Check ack headers (RW2) and query visibility |
| 400 Bad Request / 422 | Validation, labels, out-of-order, invalid samples | Check receiver body/logs; often non-recoverable |
| 401 / 403 | Invalid authentication/authorization | Check secrets/tenant/permissions; do not add shards |
| 404 | Wrong endpoint path/route | Proxy URL, protocol, receiver config |
| 415 | Unsupported protobuf/content type | RW1/RW2 compatibility, content negotiation |
| 429 | Rate limit / overload | Sender `retry_on_http_429`, Retry-After, quotas |
| 5xx | Receiver failure / overload | Retry/backoff, receiver health/capacity |
| TCP/TLS timeout | Network, proxy, certificate, DNS | TCP/TLS diagnostics, proxy logs, retry |
| Deadline exceeded | `remote_timeout` or slow network/receiver | Batch duration/timeout, payload size, server logs |

**Retry details depend on sender version and protocol.** In current Prometheus config, `retry_on_http_429` is an experimental option defaulting to `false`; never assume 429 always retries. The Remote Write 2.0 spec allows retrying 429 and requires retrying 5xx with backoff, but actual implementation behavior must be verified.

### 11.4. Do Not Confuse Accepted With Query-Visible

Verification requires both sides:
1. The sender sends a batch, receives an ack, and updates `samples_total` and highest sent timestamp.
2. The receiver logs accepted samples/histograms/exemplars and HTTP status.
3. The backend completes ingestion, validation, indexing, and replication per its architecture.
4. Query the remote backend for the exact tenant, labelset, and time range to confirm samples appear.
5. If a gap exists, cross-check relabeling, deduplication, receiver quotas, retention, and query-layer latency.

An increasing `samples_total` proves only **that the sender believes delivery succeeded**; it does not replace end-to-end user-perspective checks.

## 12. Grafana Dashboards and PromQL for `remote_write`

A good dashboard needs more than a single "remote write healthy" tile. It should organize **one row per destination/sender** so the affected pipeline is immediately obvious, covering **lag, queue, throughput, errors, shards, and sender WAL position**.

### 12.1. Ten-Panel Design Table

| Panel | Primary PromQL | Visualization | Unit |
| --- | --- | --- | --- |
| Queue lag | `queue_highest_timestamp_seconds - queue_highest_sent_timestamp_seconds` | Time series per destination | seconds |
| Sent data freshness | `time() - queue_highest_sent_timestamp_seconds` | Stat/Time series, only when data exists | seconds |
| Samples pending | `prometheus_remote_storage_samples_pending` | Time series | samples |
| Watcher vs TSDB WAL | `prometheus_wal_watcher_current_segment` and `prometheus_tsdb_wal_segment_current` | Time series / Table | segment index |
| Successful float send rate | `rate(prometheus_remote_storage_samples_total[5m])` | Time series | samples/s |
| Permanent errors | `rate(prometheus_remote_storage_samples_failed_total[5m])` | Time series | samples/s |
| Retry events | `rate(prometheus_remote_storage_samples_retried_total[5m])` | Time series | attempts-related samples/s |
| Drops by reason | `sum by(remote_name,reason)(rate(...samples_dropped_total[5m]))` | Stacked bar / time series | samples/s |
| Batch p95 | `histogram_quantile(0.95,sum by(remote_name,le)(rate(...duration_seconds_bucket[10m])))` | Time series | seconds |
| Shard pressure | `shards`, `shards_desired`, `shards_max` | Time series | shards |

Ellipses `...` in the table are **abbreviated descriptions**, not literal metric names. The snippets below show complete PromQL queries you can adapt to your actual labels.

### 12.2. Lag Panel Guarded for Valid Timestamps

```promql
(
  clamp_min(
    prometheus_remote_storage_queue_highest_timestamp_seconds
    -
    prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
    0
  )
)
and
(
  prometheus_remote_storage_queue_highest_timestamp_seconds > 0
)
and
(
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
)
```

Use **Range/Time series** to watch lag rise and recover. Include at least `instance` and `remote_name` in the legend; if `remote_name` is non-unique, include allowed `url`/`cluster` labels. Set the unit to seconds—never display seconds values with a "milliseconds" unit.

### 12.3. Pending and Enqueue Pressure Panel

```promql
prometheus_remote_storage_samples_pending

rate(prometheus_remote_storage_enqueue_retries_total[5m])
```

These two queries belong on **separate axes or separate panels**, because one measures queued samples (gauge) and the other measures enqueue failures/s (counter rate). Plotting them on one unseparated axis misleads readers.

Annotate deployments, restarts, and config reloads on the dashboard to distinguish brief spikes from sustained degradation.

### 12.4. Separate Permanent Failure and Retry Panels

```promql
sum by (instance, remote_name) (
  rate(prometheus_remote_storage_samples_failed_total[5m])
)

sum by (instance, remote_name) (
  rate(prometheus_remote_storage_samples_retried_total[5m])
)
```

Never combine these two into a single "error samples" curve: they carry very different severity and operational meaning. Preserve sender identity across HA replicas so a healthy replica never masks a broken one.

### 12.5. Dropped Samples Breakdown Panel

```promql
sum by (instance, remote_name, reason) (
  rate(prometheus_remote_storage_samples_dropped_total[5m])
)
```

A legend such as `{{instance}} / {{remote_name}} / {{reason}}` separates expected relabeling drops (`dropped_series`) from `too_old` and `unintentionally_dropped_series`. If an older release does not export `reason`, note that limitation and inspect per metric/HELP.

### 12.6. Shard Pressure Panel

```promql
prometheus_remote_storage_shards

prometheus_remote_storage_shards_desired

prometheus_remote_storage_shards_max
```

When `shards_desired` meets or exceeds `shards_max` for several minutes alongside rising lag, the sender may lack concurrency—though if the receiver is returning 429/503, adding shards can worsen failures. Display batch p95 duration nearby to tell whether receiver latency is stalling the queue.

### 12.7. Non-Float Data Panels

If `send_native_histograms`/RW2 or `send_exemplars` is enabled, add:

```promql
prometheus_remote_storage_histograms_pending

rate(prometheus_remote_storage_histograms_total[5m])

rate(prometheus_remote_storage_histograms_failed_total[5m])

prometheus_remote_storage_exemplars_pending

rate(prometheus_remote_storage_exemplars_total[5m])
```

Do not infer "native histograms are transferring fine" solely from float `samples_total`. Histogram metrics count histogram samples, not individual buckets.

### 12.8. Never Mask Missing Data (`No data`)

Do not blindly append `or vector(0)` across dashboard panels. If self-scraping breaks, **a missing metric** is completely different from **a metric reporting 0**:
- `samples_pending=0`: queue metric exists and no float samples are currently waiting in shard queues.
- `samples_pending` missing: sender self-metrics may not be scraped, or the `remote_write` config may not exist.
- `samples_failed_total=0`: counter exists and has recorded no failures since startup (or last reset).
- `increase(samples_failed_total[5m])=0`: no counter increase observed in the window, which **does not prove the receiver received the data**.

Dedicate a separate panel to `up{job="prometheus"}`, self-scrape availability, and `remote_write` configuration state.

## 13. Alerting Rules: Lag, Backlog, Permanent Failures, and Drops

The rules below are **sender monitoring templates** assuming Prometheus self-scraping and a `remote_name` label. Tune thresholds and `for` durations to your approved SLOs and ingest scale. Above all, alert routing must remain **independent** of any failing remote receiver.

### 13.1. Reference Complete Rule Group

```yaml
groups:
  - name: remote-write-health
    interval: 30s
    rules:
      - alert: PrometheusRemoteWriteLagging
        expr: |
          (
            prometheus_remote_storage_queue_highest_timestamp_seconds
            -
            prometheus_remote_storage_queue_highest_sent_timestamp_seconds
          ) > 120
          and
          prometheus_remote_storage_queue_highest_timestamp_seconds > 0
          and
          prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Remote write lag on {{ $labels.instance }} / {{ $labels.remote_name }}'
          description: >-
            Queue-to-sent lag has exceeded 120 seconds continuously for 10 minutes.
            Check pending samples, retries, WAL watcher, shards, and receiver health.
          runbook_url: 'https://runbooks.example.org/prometheus/remote-write-lag'

      - alert: PrometheusRemoteWriteNeverSent
        expr: |
          (prometheus_remote_storage_queue_highest_timestamp_seconds > 0)
          and
          (prometheus_remote_storage_queue_highest_sent_timestamp_seconds == 0)
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Remote write has never succeeded for {{ $labels.remote_name }}'
          description: >-
            The queue has enqueued samples, but the highest sent timestamp remains 0.
            Check configuration, permissions, HTTP errors, and receiver compatibility.

      - alert: PrometheusRemoteWritePermanentFailures
        expr: |
          increase(
            prometheus_remote_storage_samples_failed_total[15m]
          ) > 0
        for: 2m
        labels:
          severity: critical
          team: observability
        annotations:
          summary: 'Non-recoverable send failures on {{ $labels.remote_name }}'
          description: >-
            Non-recoverable sample send errors occurred in the last 15 minutes.
            Inspect HTTP response codes, receiver logs, and sample labels/metadata.

      - alert: PrometheusRemoteWriteTooOldDrops
        expr: |
          increase(
            prometheus_remote_storage_samples_dropped_total{
              reason="too_old"
            }[15m]
          ) > 0
        for: 2m
        labels:
          severity: critical
          team: observability
        annotations:
          summary: 'Remote write dropping samples as too old'
          description: >-
            Destination {{ $labels.remote_name }} on {{ $labels.instance }}
            is dropping samples past sample_age_limit; check data gaps,
            WAL backlog, and backfill options.

      - alert: PrometheusRemoteWriteQueueBackpressure
        expr: |
          (
            prometheus_remote_storage_samples_pending > 100000
          )
          and
          (
            rate(
              prometheus_remote_storage_enqueue_retries_total[5m]
            ) > 0
          )
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Remote write queue under backpressure on {{ $labels.remote_name }}'
          description: >-
            Pending samples exceed 100000 with rising enqueue retries.
            This threshold is illustrative; verify against shards/capacity and WAL lag.
```

**Pre-production checks:**
- Comparison expressions omit `bool` so alerts only produce firing elements when the condition holds.
- `$labels.instance` and `$labels.remote_name` must actually exist in query output; never assume every environment uses identical labels.
- The 100,000-sample threshold is illustrative only—**do not** use it for a queue whose max capacity is just a few thousand samples.
- `for` verifies the condition across evaluations; `increase(...[15m])` can stay positive after a single failure for the remainder of the 15-minute window.
- If queue metrics **have no data**, these rules will not fire. Monitor self-scraping and missing metrics separately.
- In some cases, `samples_failed_total` rises because the receiver rejects batches immediately, without high pending counts.
- Alertmanager routing, silences, and inhibitions are outside the scope of this STEP 4 knowledge lesson.

### 13.2. Alerting When a Required Destination Reports No Samples

Assuming a single destination named `longterm-a`:

```promql
absent(
  prometheus_remote_storage_samples_pending{
    remote_name="longterm-a"
  }
)
```

`absent` signals when the selector returns nothing. It **does not** tell you why: self-scraping failed, the destination was omitted from config, metrics were renamed, or the queue stopped existing. Check self-scrape `up` and config status before touching `remote_write`.

Across multiple HA Prometheus replicas, matching only `remote_name` detects when **every replica** loses the metric, not when a single replica drops out while another continues reporting. Monitor expected sender instances or per-instance inventory separately.

### 13.3. Never Treat Retry Rate as Certain Data Loss

For example:

```promql
rate(prometheus_remote_storage_samples_retried_total[5m]) > 1000
```

This can serve as a **degradation warning** when retry rates remain high, but never configure `severity=critical` claiming "losing 1000 samples/s." Retried samples may still recover cleanly. Check lag, pending, permanent failures, drops, recovery trends, and receiver visibility.

### 13.4. Separate Alert for Native Histogram Quality

```yaml
- alert: PrometheusRemoteWriteHistogramFailures
  expr: |
    increase(
      prometheus_remote_storage_histograms_failed_total[15m]
    ) > 0
  for: 2m
  labels:
    severity: warning
    team: observability
  annotations:
    summary: 'Remote write native histogram send failures'
    description: >-
      Float samples may still succeed while histogram samples fail.
      Check protocol, receiver histogram support, and HTTP responses.
```

This is a **fragment of a `rules:` list**—merge into a complete rule group only after syntax validation. Do not deploy it where native histograms are unused and assume an absent metric means zero errors.

### 13.5. Testing Rules Before Rollout

```bash
promtool check rules remote-write-alerts.yml
promtool test rules remote-write-test.yml
```

`promtool check rules` checks syntax, while `promtool test rules` requires a test suite with matching `input_series` and `alert_rule_test` expectations. To test lag, provide pairs of gauges with **the same labelset** covering zero and positive values, verifying pending and firing transitions against `for`.

Do not run these commands while authoring documentation; they are intended for learners practicing on dedicated lab files with appropriate permissions.

## 14. Configuration Parameters Directly Affecting the Three Signals

This is not advice to "turn everything up when lag is high"; every parameter carries trade-offs and resource costs.

| Parameter | Role | Risk if Raised / Misconfigured |
| --- | --- | --- |
| `queue_config.capacity` | Per-shard buffer in RAM | Higher RAM, slower resharding, does not extend WAL |
| `queue_config.max_shards` | Max send concurrency | Receiver overload, 429/5xx, higher CPU/RAM |
| `queue_config.min_shards` | Initial/minimum shard count | Wasted overhead at low workload |
| `queue_config.max_samples_per_send` | Maximum batch size | Oversized payloads, timeouts or receiver rejections |
| `queue_config.batch_send_deadline` | Wait before flushing partial batch | Increases data staleness at low throughput |
| `queue_config.min_backoff` | Initial retry wait | Too low causes retry storms; too high slows recovery |
| `queue_config.max_backoff` | Maximum backoff cap | Slow recovery or aggressive bursts depending on value |
| `queue_config.retry_on_http_429` | Retry on receiver rate limit (experimental) | Can grow backlog during long outages |
| `queue_config.sample_age_limit` | Drop samples older than limit | Increases `dropped_total{reason="too_old"}` |
| `remote_timeout` | HTTP send request timeout | Too low triggers premature retries; too high stalls shards |
| `protobuf_message` | RW1/RW2 wire format | Unsupported on receiver: rejections or missing ingest |
| `write_relabel_configs` | Filter/relabel before send | Intentional gaps or unintended drops from bad regex |
| `send_native_histograms` / `send_exemplars` | Sample types exported | Receiver unsupported or higher resource cost |

### 14.1. Staging Config Example for Capacity/Batch Testing

```yaml
remote_write:
  - name: longterm-staging
    url: https://metrics-staging.example.org/api/v1/push
    queue_config:
      capacity: 12000
      min_shards: 1
      max_shards: 20
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
```

This snippet merely illustrates a **capacity/batch ratio of 6** and shard bounds, omitting TLS, auth, and tenant policies. It is not a universal default recommendation.

### 14.2. Safe Single-Parameter Tuning Process

1. Pick an evidence-backed hypothesis (e.g., `shards_desired` hits max while receiver CPU has ample headroom).
2. Record a 30–60 minute baseline: lag, pending, send rate, retries/failures/drops, batch duration, RSS/CPU.
3. Verify receiver quotas, backpressure behavior, and throughput budget.
4. Change **one parameter** in staging/canary; never bump shards, batch size, and capacity all at once.
5. Validate config and reload via approved change control.
6. Compare under matching time windows and ingest rates; also check memory usage and data visibility.
7. If latency or error rates worsen, roll back.
8. Update runbooks/ownership and archive evidence.

Never follow a "raise capacity until pending drops to 0" strategy, as the backlog may just sit behind the WAL watcher or drive Prometheus into OOM.

### 14.3. Caution Around `sample_age_limit`

Per current configuration docs, `sample_age_limit: 0s` means **no age limit is enforced by this setting**. Setting `sample_age_limit: 1h` drops samples older than one hour read by the queue after an outage; that shrinks the backlog at the cost of **intentionally discarding historical data**.

Never set `sample_age_limit` to "fix remote lag" without explicit owner sign-off on completeness trade-offs. If freshness takes priority over completeness, document the **data loss policy** explicitly.

### 14.4. Retrying 429 Requires Receiver Agreement

If the receiver returns HTTP 429 and the sender does not retry by default, permanent failures can occur. Enabling `retry_on_http_429: true` where supported changes this policy and may allow recovery once quota resets, but also extends queue backlogs and WAL pressure.

Before enabling:
- Check receiver `Retry-After` behavior and per-tenant limits.
- Verify outage/retry duration stays within WAL recovery limits.
- Add dashboard tracking for `samples_retried_total`, pending/lag, and drops.
- Address the **root cause** via quota adjustments or sender filtering rather than retrying indefinitely.

### 14.5. Never Change `protobuf_message` Without Testing

If the sender switches to `io.prometheus.write.v2.Request` while the receiver does not understand v2 protobuf, the sender may see 415 errors or, with broken receivers, misleading 2xx responses lacking acknowledgment headers. Test response headers, sample visibility, and compatibility in staging; setting an "RW2 enabled" flag does not guarantee proper backend ingestion.

## 15. Diagnosing Scenarios from Signal Patterns

This section turns multi-chart dashboards into an **initial diagnosis**, though every conclusion must still be confirmed against logs, receiver telemetry, and backend state.

### 15.1. Receiver Timeouts or 503 for 15 Minutes

Hypothetical measurements:

```text
T0:
  pending: 5,000 samples
  lag: 4 s
  send rate: 10,000 samples/s
  retries rate: near 0
T0+5m:
  pending: 190,000 samples
  lag: 210 s
  send rate: 800 samples/s
  retries rate: 16,000 attempts-related samples/s
  batch p95: 30 s
  receiver: 503/timeout
```

Interpretation:
- The receiver or network path is experiencing recoverable errors.
- The sender retries and the queue builds because ingress exceeds delivery.
- Active shards may scale up via the autoscaler, but **if 503 is caused by receiver overload**, more shards can worsen overload.
- Inspect receiver request duration, CPU, indexing/backpressure, proxy timeouts, TLS, and networking.

During recovery, verify pending and lag decrease without `samples_failed_total` or `samples_dropped_total{reason="too_old"}` climbing. If the outage exceeded WAL retention, check separately for data gaps.

### 15.2. Empty Queue While Permanent Failures Climb

```text
pending: 0–100
lag: small or absent
samples_failed_total: rising steadily
samples_retried_total: near 0
remote logs: HTTP 400/403
```

This is **not healthy**. The receiver may be rejecting samples **immediately** due to auth, tenant, invalid labels, or protocol errors, keeping pending low. Inspect `samples_failed_total` and logs; check endpoint, token scope, HTTP schema/body, and RW1/RW2 compatibility.

### 15.3. High Pending Samples With Low Batch Latency

```text
pending: 150,000
sent batch p95: 60 ms
samples sent rate: 8,000/s
samples in rate: 13,000/s
desired shards: 40
max shards: 20
```

Likely insufficient sender parallelism/bandwidth or receiver connection quotas. Because individual batches complete quickly, increasing concurrency in staging may help **if the receiver has capacity** and sender RAM/bandwidth allow—watch closely for 429/5xx afterward.

Do not diagnose solely from p95 without inspecting actual batch sizes and head-of-line blocking.

### 15.4. Low Pending While WAL Watcher Lags Far Behind

```text
samples_pending: 300
WAL writer segment: 18,420
WAL watcher segment: 18,350
queue highest timestamp: 10:00:00
highest sent timestamp: 09:59:59
Now: 10:25:00
```

Queue-to-sent lag looks great at ~1 s, yet the queue is processing **data enqueued 25 minutes ago**; the watcher trails the TSDB WAL. `time() - sent_timestamp` at ~25 minutes flags the discrepancy. Correlate segment gap, sender input rate, and local scrape health.

**Key takeaway:** Subtracting the two queue timestamps can yield a tiny value even while **end-to-end freshness is severely degraded** because the queue has not read up to the latest WAL records.

### 15.5. Desired Shards Exceeds Max With Zero Errors

The receiver may respond 2xx successfully while throughput only covers a fraction of ingestion. Check:
- `samples_pending` and queue lag rising hour over hour.
- `enqueue_retries_total` and segment gap.
- Network bandwidth, TLS, and CPU on both sender and receiver.
- Server-side ingest quotas.
- Workload growth from post-deploy cardinality spikes.

If increasing `max_shards`, do so via canary and measure real impact. If the receiver cannot ingest faster, **scaling the receiver or intentionally filtering data** is the proper fix.

### 15.6. Data Loss from `sample_age_limit`

Suppose a team sets `sample_age_limit: 30m` and the receiver goes down for 45 minutes; upon reconnection:
- Samples older than 30 minutes are discarded.
- `dropped_total{reason="too_old"}` increases.
- Pending may drain rapidly, leaving a **gap** in remote data.

This matches policy if the team only needs near-real-time metrics and accepts losing history, but **fails** full-retention requirements. Record explicit SLO/RPO expectations rather than simply marking the dashboard "recovered."

### 15.7. Partial Failure During Remote Write 2.0 Migration

Suppose:
- Float `samples_total` increases normally.
- `histograms_failed_total` rises.
- Receiver logs report payload/unsupported schema errors.
- Remote latency SLO dashboards lack histograms.

Never label the pipeline healthy just because float counts look normal. Verify v1/v2 protobuf settings, receiver histogram ack headers, `send_native_histograms`/conversion options, and receiver version. Never fall back to classic histograms without measuring duplicate series and cost impacts.

### 15.8. WAL Disk Almost Full While `samples_pending` Is Small

WAL disk usage grows with high local scrape ingestion, checkpoint/truncation behavior, Head lifecycle, or remote watcher lag. Even when pending is small, inspect segment positions, local disk space, TSDB compaction, WAL replay, and remote write failures. Never delete WAL files manually to "clear the queue."

### 15.9. HA Prometheus Replicas Do Not Automatically Heal One Broken Sender

Two Prometheus replicas may scrape the same targets with distinct `external_labels.prometheus_replica` labels and `remote_write` to the same backend. If one replica fails:
- The surviving replica continues sending data, though labelsets, timestamps, and exemplars may not match identically.
- The backend may or may not deduplicate HA replicas depending on configuration.
- Aggregated `samples_total` may keep increasing, hiding the broken sender.
- Monitor **per instance/replica** and understand receiver deduplication and tenant rules.

Never conclude "zero data loss" from the sum of two replicas without verifying HA protocols and checking for gaps.

## 16. End-to-End Verification at the Remote Receiver

### 16.1. Why Sender Self-Metrics Are Insufficient

The sender only observes the HTTP exchange. The receiver may:
- Accept requests synchronously into memory and process asynchronously.
- Have internal ingest queues and indexing/caching delays.
- Enforce separate tenant routing, quotas, deduplication, or relabeling.
- Drop unsupported data types or omit proper acknowledgment headers.
- Enforce different retention or query limits than local TSDB.

**Always verify data directly at the receiver** when completeness matters, rather than trusting sender dashboards alone.

### 16.2. Selecting a Stable Canary Metric

A self-monitoring metric like:

```promql
up{job="prometheus"}
```

works if `write_relabel_configs` permits sending `up`. Note that it serves as a sentinel only and does not guarantee other metrics or histograms arrive intact.

Choose a metric with:
- Steady series and stable labels.
- No confidential data.
- Presence in local sender TSDB and explicit permission to ship remotely.
- Clear cluster, replica, and tenant dimensions.
- Enough retention to compare historical timestamps.

### 16.3. Comparing at Exact Timestamps and Labelsets

On both local Prometheus and the remote backend (if PromQL API is available), execute:

```promql
up{job="prometheus"}

count_over_time(up{job="prometheus"}[30m])

timestamp(up{job="prometheus"})
```

For a valid comparison:
1. Pin a fixed **evaluation timestamp** instead of comparing two "now" queries issued 30 seconds apart.
2. Query the exact labelset expected after external labels, relabeling, and intentional deduplication.
3. Account for backend query aggregation or HA deduplication; do not compare raw sample counts directly when deduplication is expected.
4. Confirm samples fall within remote retention and query windows.
5. For Counters, check reset handling and metric type; for histograms, verify bucket or native sample compatibility.

**Important:** `timestamp(up)` returns the timestamp of the sample selected by an instant selector. If the receiver has ingestion delay or selects a different sample due to staleness/lookback windows, minor differences do not automatically prove data loss; inspect raw samples across the same range.

### 16.4. Measuring Remote Visibility Age

If the backend exposes PromQL and a steady canary exists:

```promql
time() - timestamp(up{job="prometheus"})
```

evaluated **on the receiver** estimates the age of the newest queryable sample. This reflects "backend sample freshness" for that selector and evaluation time—not pure `remote_write` network latency. Verify scrape interval, exporter timestamps, remote relabeling, and clock skew.

Do not run `time() - timestamp(...)` on a downed/stale target and blame the remote backend when the sender itself stopped producing samples.

### 16.5. Receiver-Specific Ingest Telemetry

For Mimir, Thanos Receive, Cortex, VictoriaMetrics, or cloud providers, look up the **receiver's** metrics covering:
- HTTP request rates, latencies, and status codes.
- Ingester append rate, successes, and failures.
- Per-tenant rate limits/quotas and 429/5xx responses.
- Rejections for out-of-order, duplicate, or out-of-range timestamps.
- Ingest queue health, replication, and object storage write latency.
- Query visibility delay per tenant.

Metric names vary across products; **never invent a generic metric name like `remote_ingest_lag_seconds`** assuming all backends expose it. Always check product- and version-specific docs.

### 16.6. Cross-Check Evidence Template

```text
SENDER:
  prometheus version/instance:
  remote_name / endpoint:
  queue highest timestamp:
  highest sent timestamp:
  samples pending:
  sent samples/s:
  failed/retried/dropped rates and reasons:
  WAL watcher vs writer segments:

RECEIVER:
  product/version/tenant:
  response code/headers:
  accepted samples per second:
  rejected samples by reason:
  ingest queue/replication status:
  query-visible newest sample timestamp:
  retention and remote relabeling:

CROSS-CHECK:
  metric/labels:
  exact UTC time window:
  expected vs observed samples:
  known dedup/HA semantics:
  missing-gap decision:
  owner / next action:
```

Never place raw bearer tokens, full tenant credentials, or PII-containing logs into this form.

## 17. Read-Only Lab: From Self-Metrics to Identifying Backlog

### 17.1. Preparation and Guardrails

This lab targets an active Prometheus instance with `remote_write` or an authorized staging dataset. **Never deliberately break receivers, block networks, modify secrets, or inflate queues in production just to trigger errors.**

Prerequisites:
- Read-only access to the Prometheus expression browser or HTTP API.
- Active self-scraping of the sender's `/metrics`.
- Knowledge of expected `remote_write` destinations and actual labels.
- Read access to the remote backend if performing receiver cross-checks.
- Known Prometheus version to distinguish legacy vs. current metric names.
- Accurate UTC timestamp alignment when reading alerts and query results.

### 17.2. Step 1 — Inspect Actual Self-Metrics

In the Prometheus expression browser:

```promql
prometheus_remote_storage_samples_pending

prometheus_remote_storage_queue_highest_timestamp_seconds

prometheus_remote_storage_queue_highest_sent_timestamp_seconds

prometheus_remote_storage_samples_total

prometheus_remote_storage_samples_failed_total

prometheus_remote_storage_samples_retried_total

prometheus_remote_storage_samples_dropped_total
```

Switch to **Table** view to inspect `job`, `instance`, `remote_name`, `url`, and `reason` labelsets. Do not rely solely on Graph view, where legends can obscure labels.

If these metrics are absent:
- Check self-scrape `up`.
- Confirm `remote_write` is configured on the server.
- Check version/mode (Prometheus vs. Agent/Alloy).
- Inspect `/metrics` directly (when permitted).
- Never fill missing entries with 0 manually.

### 17.3. Step 2 — Measure Valid Lag

Run:

```promql
(
  clamp_min(
    prometheus_remote_storage_queue_highest_timestamp_seconds
    -
    prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
    0
  )
)
and
prometheus_remote_storage_queue_highest_timestamp_seconds > 0
and
prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
```

Record the lag in seconds per destination, then also run:

```promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

**Check question:** If queue lag is 2 s while sent freshness age is 20 m, the WAL watcher may be lagging behind or new samples may have stopped arriving; compare WAL writer position, remote input rate, self-scrape health, and source traffic.

### 17.4. Step 3 — Compare Pending Queue vs. Input/Output Rates

```promql
prometheus_remote_storage_samples_pending

rate(prometheus_remote_storage_samples_in_total[5m])

rate(prometheus_remote_storage_samples_total[5m])

delta(prometheus_remote_storage_samples_pending[10m])
```

Record the series per destination. Do not call `rate(samples_in_total) - rate(samples_total)` "data loss"; use it solely to see whether input exceeding output is driving queue buildup.

### 17.5. Step 4 — Inspect Error Breakdown

```promql
increase(prometheus_remote_storage_samples_failed_total[15m])

increase(prometheus_remote_storage_samples_retried_total[15m])

sum by (instance,remote_name,reason) (
  increase(prometheus_remote_storage_samples_dropped_total[15m])
)
```

Record separately:
- Non-recoverable failures.
- Recoverable retries.
- Expected drops from relabeling.
- Unexpected drops such as `too_old`.

If no errors appear in the lab, **that indicates a healthy baseline**—do not intentionally sabotage the receiver just to force errors.

### 17.6. Step 5 — Check Shards and Latency

```promql
prometheus_remote_storage_shards

prometheus_remote_storage_shards_desired

prometheus_remote_storage_shards_max

rate(prometheus_remote_storage_sent_batch_duration_seconds_count[10m])
```

And p95:

```promql
histogram_quantile(
  0.95,
  sum by (instance,remote_name,le) (
    rate(prometheus_remote_storage_sent_batch_duration_seconds_bucket[10m])
  )
)
```

If `_count` is near 0, p95 is statistically unreliable; record **INSUFFICIENT_DATA** for the percentile instead of claiming "p95=0."

### 17.7. Step 6 — WAL Watcher

```promql
prometheus_tsdb_wal_segment_current

prometheus_wal_watcher_current_segment
```

Confirm that watcher and TSDB WAL metrics carry different labelsets; do not directly subtract them when labels fail to match. Plot both time series side by side or construct an explicit identity join verified for your labels and version.

### 17.8. Step 7 — Read-Only HTTP API Calls (Optional)

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_remote_storage_samples_pending'

curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=prometheus_remote_storage_samples_pending' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z' \
  --data-urlencode 'step=30s'
```

Substitute URLs and timestamps matching your data environment. `query` returns an instant snapshot while `query_range` returns historical points. These commands **were not executed while authoring this lesson** and do not modify remote storage.

### 17.9. Step 8 — Cross-Check Receiver (If Authorized)

Pick a canary metric permitted by export policy:
- Query local sender at a fixed UTC timestamp.
- Query remote backend with matching tenant, labels, and deduplication rules.
- Compare sample presence, timestamps, and values.
- If a discrepancy appears, record receiver metadata and investigate rather than assuming sender data loss by default.

### 17.10. Lab Report Template

```text
PROMETHEUS_VERSION:
SENDER_INSTANCE:
REMOTE_NAME / URL:
EXPECTED_REMOTE_WRITE:
QUEUE_HIGHEST_TS:
HIGHEST_SENT_TS:
QUEUE_TO_SENT_LAG_SEC:
SENT_FRESHNESS_AGE_SEC:
PENDING_SAMPLES:
DELTA_PENDING_10M:
SAMPLES_IN_RATE:
SAMPLES_SENT_RATE:
FAILED_15M:
RETRIED_15M:
DROPPED_BY_REASON_15M:
SHARDS / DESIRED / MAX:
BATCH_P95_SECONDS:
WAL_WRITER_SEGMENT:
WAL_WATCHER_SEGMENT:
RECEIVER_VISIBLE_SAMPLE_TS:
RECEIVER_REJECT_ERRORS:
DATA_GAP_CHECK:
VERDICT: PASS | NEEDS_ACTION | INSUFFICIENT_DATA
```

**PASS** requires valid observed measurements and accurate interpretation; never fabricate sample numbers to report a live lab pass.

## 18. Operational Runbook: Sender Lagging, Queue Full, or Failing Delivery

### 18.1. Goals and Priority Order

When `RemoteWriteLagging`, `TooOldDrops`, or `PermanentFailures` fires, the goal is to **restore delivery without losing additional samples and without interrupting local Prometheus scraping**.

Handling order:
1. Confirm local ingestion and local alerting availability.
2. Identify the affected **server + destination**.
3. Read lag, pending, WAL watcher, retries/failures/drops, and receiver HTTP codes.
4. Estimate data-loss risk from the outage approaching WAL replay limits.
5. Fix the root cause across receiver, network, auth, quota, or sender configuration.
6. Verify throughput recovery and query-visible data—not just pending dropping to 0.
7. Assign an owner, log the incident timeline and recovery time, and decide on backfills or gap reporting.

### 18.2. 12-Step On-Call Procedure

1. **Assess impact:** Is the remote backend serving alerts, dashboards, or SLOs, or solely long-term archive? Ensure local alerts stay operational if enabled.
2. **Confirm target identity:** Check sender self-scrape `up`, `remote_name`, `url`, cluster, tenant, and replica so you do not investigate the wrong endpoint.
3. **Measure queue lag:** Compute `queue_highest_timestamp_seconds - queue_highest_sent_timestamp_seconds` guarded for valid positive timestamps.
4. **Measure freshness:** Compute `time() - highest_sent_timestamp`, cross-checking incoming ingest rate and watcher position so idle traffic is not mistaken for sender lag.
5. **Measure pending:** Inspect `samples_pending`, 10–30 minute trends, and `enqueue_retries_total`.
6. **Check WAL backlog:** Compare `prometheus_wal_watcher_current_segment` against `prometheus_tsdb_wal_segment_current` and review server logs.
7. **Classify errors:** Break down `samples_failed_total`, `samples_retried_total`, and `samples_dropped_total` by `reason`, plus histograms/exemplars if enabled.
8. **Check HTTP/receiver:** Review 401/403/404/415/429/5xx/timeouts, proxy/TLS/auth, tenant quotas, and receiver ingest metrics/logs.
9. **Measure delivery capacity:** Check `samples_total`/s, `sent_batch_duration_seconds`, actual/desired/max shards, RSS/CPU/network; determine whether sender or receiver is the bottleneck.
10. **Protect WAL/data:** If the outage is prolonged, trigger an approved DR/backfill plan; never delete the WAL or disable `remote_write`.
11. **Controlled recovery:** Coordinate with the receiver owner; test **one** parameter or config adjustment in staging/canary if needed, watch pending/lag/counters, and keep rollback ready.
12. **End-to-end cross-check:** Query matching metrics and timestamps on both sender and remote backend, separate temporary lag from permanent gaps, file the report, and update thresholds/runbook.

### 18.3. Decisions by HTTP Status

| Error Group | First Action | What to Avoid |
| --- | --- | --- |
| 401/403 | Verify secrets, tenant permissions, key rotation | Raising `max_shards`, infinite retries |
| 404/415 | Verify URL path, protocol v1/v2, proxy routing | Resending the same invalid payload endlessly |
| 400/422 | Inspect receiver validation logs, labels, out-of-order/duplicates | Dropping series labels arbitrarily to bypass validation |
| 429 | Check quotas/rate limits, retry config, receiver scaling policy | Creating a retry storm that knocks the receiver down further |
| 5xx | Check receiver logs/resources, retry/backoff, recovery capacity | Calling it permanent loss without evidence |
| TLS/DNS/timeout | Check network, trust chain, DNS, proxy/LB | Disabling TLS verification as a "quick fix" |
| Samples too old | Review `sample_age_limit`, WAL backlog, incident duration | Changing age limit and claiming complete data |
| RW2 ack mismatch | Check response headers and receiver implementation | Assuming 2xx means complete when headers show 0 or mismatch |

### 18.4. When Must an Incident Be Escalated as Data Loss?

Escalate when one or more pieces of evidence hold:
- `samples_failed_total` rises due to non-recoverable errors.
- `samples_dropped_total{reason="too_old"}` or unexpected drops increase.
- The outage exceeds the WAL's ability to retain unsent records, paired with a receiver query gap.
- An RW2 receiver confirms fewer samples/histograms/exemplars written than sent based on verified headers/metrics.
- Remote queries miss samples at a fixed timestamp present locally, after ruling out relabeling, deduplication, retention, and query lag.

**Never** infer data loss solely from rising pending counts or a single 503. Conversely, never assert "zero loss" solely because pending dropped back down.

### 18.5. Actions Never to Take

- Deleting `wal`, `chunks_head`, or completed blocks to clear the queue.
- Editing production Prometheus configs without authorization or safe testing.
- Disabling TLS verification, stripping authentication, or exposing the admin API publicly to "get delivery moving."
- Cranking up `max_shards`/`capacity` en masse while the receiver returns 429/503.
- Lowering `sample_age_limit` to flush backlog without approved data-loss sign-off.
- Enabling `retry_on_http_429` without checking receiver quotas and retry capacity.
- Pasting secrets, tenant credentials, or sensitive raw series logs into public tickets.
- Triggering an outage in production solely to test an alert.
- Observing `samples_total` on receiver A and assuming receiver B is also healthy.
- Claiming all lost data can be recovered simply by raising local retention.

### 18.6. Ticket / Postmortem Template

```text
INCIDENT_UTC_START:
SENDER_INSTANCE / CLUSTER:
REMOTE_NAME / RECEIVER_URL:
PRODUCT_VERSIONS / PROTOCOL:
TENANT / AUTH_METHOD (without secrets):
LOCAL_SCRAPE_HEALTH:
WAL_WRITER_SEGMENT:
WAL_WATCHER_SEGMENT:
QUEUE_HIGHEST_TS:
HIGHEST_SENT_TS:
LAG_SECONDS:
SENT_FRESHNESS_AGE_SECONDS:
PENDING_AND_DELTA:
INPUT_RATE / OUTPUT_RATE:
BATCH_LATENCY_P95:
SHARDS_ACTUAL / DESIRED / MAX:
HTTP_STATUS_DISTRIBUTION:
FAILED / RETRIED / DROPPED_BY_REASON:
HISTOGRAMS_AND_EXEMPLARS_STATUS:
RECEIVER_ACCEPTANCE_AND_INGEST:
REMOTE_QUERY_VISIBLE_TIMESTAMP:
WAL_RECOVERY_RISK:
SUSPECTED_ROOT_CAUSE:
AUTHORIZED_CHANGE_AND_ROLLBACK:
DATA_GAP_VERIFIED:
RECOVERY_TIMESTAMP:
FOLLOW_UP_OWNER:
```

## 19. Scenario Exercises With Answers

### Exercise 1 — Lag vs. Send Duration

A queue shows 8 minutes of lag, yet p95 batch duration is only 80 ms. Is this contradictory?

**Answer:** No. Batch requests can finish quickly while the queue still builds a large backlog because ingest exceeds delivery throughput or the WAL watcher trails behind. Lag measures timestamp progress separation; duration measures the time to send a single batch.

### Exercise 2 — Pending Is Not the Entire WAL Backlog

`samples_pending=3,000`, yet the WAL watcher sits 100 segments behind the WAL writer. Could millions of samples be waiting?

**Answer:** Yes. Pending counts only samples inside shard queues, excluding WAL records not yet read into memory by the watcher. Segment differences cannot be converted directly into exact sample counts or seconds.

### Exercise 3 — Computing Queue Lag

Enqueued timestamp is 1,800,000,120; highest sent timestamp is 1,800,000,000. What is the lag?

**Answer:** 120 seconds. This is not HTTP request latency and does not prove every sample prior to the sent timestamp was delivered completely.

### Exercise 4 — Newly Initialized Queue

`queue_highest_sent_timestamp_seconds=0` while highest enqueued timestamp > 0. Computing `time() - sent` yields a massive number; is remote storage decades behind?

**Answer:** No. Gauges may initialize to 0 before any successful send. Check never-sent state, HTTP errors, and pending counts rather than interpreting epoch 0 as a real sample timestamp.

### Exercise 5 — Near-Zero Queue Lag With 20-Minute-Old Data

The two queue timestamps differ by 1 second, yet `time() - sent` = 1,200 seconds. What should you investigate?

**Answer:** Either the WAL watcher is lagging far behind or the ingest source stopped producing new samples. Check WAL writer/watcher segments, incoming sample rates, self-scrape health, and clock skew. Queue lag does not reflect end-to-end freshness when the queue has not yet enqueued recent data.

### Exercise 6 — Continuously Positive Pending Delta

`delta(samples_pending[10m])` is about +60,000. What does this indicate?

**Answer:** Queued samples rose by roughly 60,000 over the window per `delta`; it does not mean 60,000 samples were lost. Compare input/output rates and segment gaps.

### Exercise 7 — Ingress 15,000/s, Sent 10,000/s

After 20 minutes, what is the theoretical backlog growth assuming no drops and steady rates?

**Answer:** (15,000 − 10,000) × 1,200 = **6,000,000 samples**. In-memory `samples_pending` may remain well below 6 million if queue capacity blocks the WAL watcher.

### Exercise 8 — Catch-Up Time

Backlog is 600,000 samples, incoming rate is 10,000/s, and sent rate is 12,000/s. What is the theoretical minimum drain time?

**Answer:** 600,000 / (12,000 − 10,000) = 300 s = 5 minutes, assuming steady surplus send throughput and that the measured backlog covers the entire backlog rather than just pending RAM queues.

### Exercise 9 — Rising 5xx Retries

`samples_retried_total` rises, `samples_failed_total` stays flat, and pending is shrinking. Can all data still arrive intact?

**Answer:** Possibly. Retries do not automatically mean permanent loss. Still verify unexpected drops, WAL horizon, and query-visible data before concluding completeness.

### Exercise 10 — Zero Pending With Rising Failures

The receiver returns 403 due to a bad token, and the queue quickly fails non-recoverably. Does low pending mean the pipeline is healthy?

**Answer:** No. Rising `samples_failed_total` is critical; inspect auth/tenant config and receiver logs, and do not increase shards.

### Exercise 11 — Drop Reason `dropped_series`

This metric rises after adding a `write_relabel_configs` rule with `action: keep` to forward only a metric subset. Is this an error?

**Answer:** Not necessarily. It is likely an **intentional** policy drop. Compare against the expected exported metric inventory and avoid confusing it with `too_old` or `unintentionally_dropped_series`.

### Exercise 12 — Drop Reason `too_old`

After a 45-minute outage, the sender starts dropping samples due to `sample_age_limit=30m`. What should be reported?

**Answer:** Historical data is being dropped per policy; raise a data-loss risk notice, inspect receiver data gaps and outage root cause, and coordinate backfill/retention decisions with the owner.

### Exercise 13 — Desired Shards Exceed Max

`shards_desired=60`, `shards_max=30`, `samples_pending` grows, and the receiver shows idle CPU with no 429/5xx. What is a sensible next test?

**Answer:** Check network/batching behavior and resource budgets; consider a controlled increase of `max_shards` in staging/canary while watching latency, errors, and RAM. Do not assume higher `max_shards` always helps if another bottleneck exists at the receiver.

### Exercise 14 — Desired Exceeds Max With Heavy 429s

The receiver rejects many requests due to tenant quotas. Should you increase shards?

**Answer:** Not as a first move. Raising concurrency can worsen 429 errors and overload. Coordinate quotas, filtering, batching, and retry policy with the receiver owner.

### Exercise 15 — Enqueue Retries vs. Sample Retries

`enqueue_retries_total` rises while `samples_retried_total` stays unchanged. What does this mean?

**Answer:** Enqueueing is blocked by full shard queues; it is not evidence of HTTP send retries. Inspect capacity, resharding, WAL watcher progress, and send throughput.

### Exercise 16 — `capacity = 10,000`, `max_samples_per_send = 2,000`

What is the buffer-to-batch ratio?

**Answer:** 5:1. This sits within the tuning guide's 3–10× batch heuristic, though suitability still depends on the specific receiver.

### Exercise 17 — 20 Shards, Capacity 10,000

Roughly how many sample slots can shard queues hold, ignoring in-flight batches?

**Answer:** Approximately 200,000 slots. This is not a hard bound on total WAL backlog or total RAM usage.

### Exercise 18 — High Send p95 With Very Low Request Rate

The receiver takes 2 seconds per batch, but only 10 samples arrive per minute and queues never back up. Is this always an outage?

**Answer:** No. High per-request latency under low volume may still satisfy freshness SLOs; inspect requirements, `batch_send_deadline`, lag, and data visibility. Remediate if SLOs demand lower latency.

### Exercise 19 — Unusually High Byte-to-Sample Ratio

`bytes_total / samples_total` looks huge on a system exporting native histograms. Does this prove label compression is failing?

**Answer:** Not enough evidence. Batches contain histograms, exemplars, or metadata whose sizes differ from float samples. Account for data types, batching, and receiver payload characteristics rather than treating the ratio as the size of a single float sample.

### Exercise 20 — WAL Outage Over Two Hours

The receiver was unreachable for several hours, and after recovery `samples_pending` drops to 0. Are we guaranteed zero data loss?

**Answer:** No. Prometheus docs warn that the WAL can truncate unsent records during prolonged outages, leaving gaps. Inspect `too_old`/failed/dropped counters, watcher position, and receiver query gaps, and run approved backfills if required.

### Exercise 21 — Enabling Remote Write 2.0

The sender switches to `io.prometheus.write.v2.Request`, an older receiver returns 2xx with no Written headers, and remote queries miss samples. Should delivery be considered successful?

**Answer:** No. The receiver may be misdecoding v2 payloads; check the 2.0 spec, `Content-Type`, response headers/415, and sender/receiver versions in staging. Never accept a bare 2xx as proof of completeness.

### Exercise 22 — `202 Accepted`

The receiver responds 202 without full Written headers. Does this always violate the 2.0 spec?

**Answer:** Not necessarily. The spec grants exceptions for **asynchronous** receivers returning 202 when write counts are not yet known; monitor ingestion status and errors via separate receiver telemetry.

### Exercise 23 — Failing Native Histograms With Healthy Floats

`samples_failed_total=0`, `histograms_failed_total>0`. Is the pipeline healthy?

**Answer:** Not completely. Histogram delivery is failing on its own path, which can break latency distributions and SLO dashboards. Check receiver, protobuf, and native histogram support.

### Exercise 24 — One Replica Failing, One Healthy

Total `sum(samples_total)` keeps rising. Does that prove the entire HA cluster is healthy?

**Answer:** No. Keep `instance`/replica labels, inspect every destination, and account for HA deduplication/tenant rules. One healthy sender can mask a broken peer.

### Exercise 25 — Missing Self-Scrape Metric

`prometheus_remote_storage_samples_pending` returns no data. Should you wrap it in `or vector(0)` so the dashboard stays green?

**Answer:** No. Missing data could mean self-scraping is down, `remote_write` is unconfigured, or metric names differ across versions. Check `up` and configuration inventory; absent does not equal zero.

### Exercise 26 — Enabling `retry_on_http_429`

Does turning on 429 retries automatically solve data loss?

**Answer:** Not guaranteed. It turns immediate rejections into retries and backpressure, but receiver quotas and WAL retention limits still apply. Address rate limits, backoff, and backlog growth together.

### Exercise 27 — Measuring "Lag" Using Series Age

A team alerts on `time() - highest_sent_timestamp`; a scraped service shuts down on schedule, causing the alert to fire despite an empty queue.

**Answer:** That measures **sample freshness**, not pure queue lag. Guard alerts with expected active ingestion checks and policies for idle periods.

### Exercise 28 — When Is It PASS?

After increasing `max_shards`, pending and lag both drop, yet `failed_total` rises and remote queries are missing 10 minutes of data.

**Answer:** Not PASS; delivery speed improved while data completeness broke. Analyze rejections/drops, restore missing data if possible, and roll back config changes that induce failures.

## 20. Pre-Sign-Off Checklist for `remote_write` Monitoring

- [ ] Understand the `scrape → WAL → watcher → queues → HTTP → receiver` path.
- [ ] Dashboards and alerts monitor **each destination** and Prometheus instance individually.
- [ ] `remote_name`/`url` and sender identity labels verified; aggregations do not hide faults.
- [ ] Sender monitoring runs **independently** of the remote receiver being monitored.
- [ ] `queue_highest_timestamp_seconds` and `queue_highest_sent_timestamp_seconds` are treated as Unix timestamps, not durations.
- [ ] Timestamp gauge value `0` is never interpreted as a sample from Unix epoch.
- [ ] Queue lag is computed as the timestamp difference within the same destination.
- [ ] Sample freshness `time() - highest_sent_timestamp` is distinguished from queue lag.
- [ ] Recognized that low queue lag can mask a lagging WAL watcher.
- [ ] `samples_pending` is monitored alongside trends rather than rigid static thresholds alone.
- [ ] `enqueue_retries_total` is tracked to detect full shard queue blocking.
- [ ] Recognized that pending tracks RAM queues, not the full WAL backlog.
- [ ] WAL writer vs. watcher segments are observed where supported by version.
- [ ] Sent throughput `rate(samples_total)` is compared against incoming sample rates.
- [ ] Batch duration histograms track p95 over windows with sufficient events.
- [ ] HTTP batch latency is never confused with end-to-end remote sample freshness.
- [ ] `samples_failed_total` and `samples_retried_total` are shown on **separate panels/alerts**.
- [ ] `samples_dropped_total` is broken down by `reason`, separating intentional `dropped_series` from unexpected drops.
- [ ] When native histograms or exemplars are shipped, dedicated metrics are monitored beyond floats.
- [ ] Missing self-metrics are never coerced to 0 via blanket fallbacks.
- [ ] `pending=0` is never treated as proof of backend data completeness.
- [ ] `shards`, `shards_desired`, and `shards_max` are correlated with errors and receiver capacity.
- [ ] When `max_shards` is hit, sender/network/receiver bottlenecks are isolated before scaling shards.
- [ ] Capacity and batch tuning are checked alongside RSS/CPU rather than raised unboundedly.
- [ ] `sample_age_limit` has an explicit policy acknowledging potential intentional aged-sample drops.
- [ ] `retry_on_http_429` behavior is verified per version and receiver quota, not assumed enabled.
- [ ] WAL recovery window limits are documented in prolonged-outage runbooks.
- [ ] Team avoids deleting WAL files, blocks, or disabling `remote_write` to flush backlogs.
- [ ] Remote Write 1.0/2.0 differences and receiver compatibility are checked before changing `protobuf_message`.
- [ ] Under RW2, Written headers and `202 Accepted` exceptions are handled in verification procedures.
- [ ] Operators can inspect receiver HTTP logs, per-tenant ingest rates, quotas, and rejection reasons.
- [ ] A canary metric and comparison procedure verify identical timestamps/labels on sender and receiver.
- [ ] HA replica deduplication and remote tenant behavior are understood when comparing raw counts.
- [ ] Appropriate alerts cover lag, never-sent, permanent failures, unexpected drops, and backpressure.
- [ ] Pending, lag, and `for` thresholds reflect actual workload/SLO targets rather than hardcoded examples.
- [ ] Alert rules are verified with `promtool check rules` and unit tests before production rollout.
- [ ] If staging/receiver access is unavailable, verdict is recorded as **INSUFFICIENT_DATA**, never faked as PASS.
- [ ] Ownership, canary process, rollback path, independent alert routing, and post-incident templates exist.
- [ ] Public tickets omit internal URLs, credentials, tenant IDs, and sensitive labels.
- [ ] Final verdicts explicitly report **PASS / NEEDS_ACTION / INSUFFICIENT_DATA**, distinguishing delivery recovery from data gaps.

## 21. Official References

- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL-to-sharded-queues architecture, backpressure, prolonged outage data limits, memory/CPU sizing, and tuning capacity, shards, batches, and backoff.
- [Prometheus — Configuration, remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `name`, `url`, `queue_config`, `remote_timeout`, `protobuf_message`, `sample_age_limit`, `retry_on_http_429`, `write_relabel_configs`, histogram and exemplar options.
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/remote_write_spec/): wire format for shipping samples and retry semantics.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/remote_write_spec_2_0/): `io.prometheus.write.v2.Request`, acknowledgment headers, partial writes, 202, and 429/5xx handling; verify experimental status in 2026 releases.
- [Prometheus source — queue manager metrics](https://github.com/prometheus/prometheus/blob/main/storage/remote/queue_manager.go): exact metric names `samples_failed_total`, `samples_retried_total`, `samples_dropped_total{reason}`, timestamps, pending, shards, and batch duration.
- [Prometheus source — remote write storage](https://github.com/prometheus/prometheus/blob/main/storage/remote/write.go): queue/storage timestamps and deprecated global metric notes.
- [Prometheus — TSDB storage](https://prometheus.io/docs/prometheus/latest/storage/): WAL/Head/block lifecycle, retention, and local recovery bounds.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): timestamps, instant/range queries, staleness, and missing data.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `delta`, `deriv`, `histogram_quantile`, and Counter/Gauge semantics.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): comparisons, vector matching, `and`, `by`, and label preservation.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, labels, annotations, and firing behavior.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): testing pending/firing transitions with `promtool test rules`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range queries and checking samples over time.
- [Grafana Labs — Troubleshooting remote write](https://grafana.com/blog/how-to-troubleshoot-remote-write-issues-in-prometheus/): analyzing WAL watcher position, sharding, highest timestamps, pending counts, retries, and receiver bottlenecks.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): building Instant/Range panels, variables, and using Query inspector.
- [Prometheus Operator — Prometheus Remote Write Behind](https://runbooks.prometheus-operator.dev/runbooks/prometheus/prometheusremotewritebehind/): runbook for alerting on lagging remote write senders and related signals.
- [Prometheus Operator — Prometheus Remote Write Desired Shards](https://runbooks.prometheus-operator.dev/runbooks/prometheus/prometheusremotewritedesiredshards/): diagnosing desired vs. max shard pressure.
