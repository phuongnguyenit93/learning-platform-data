# Monitoring remote_write, Pending Data, and Receiver Latency

## 1. Scenario: Prometheus Scrapes Well, but the Central Dashboard Is Missing Data

The `checkout` service has two Prometheus HA replicas in two availability zones. Both scrape exporters and write to local TSDB; each sends data via `remote_write` to the central receiver system. After the remote receiver becomes resource-constrained, the on-call engineer sees:

- The **Targets** page on each Prometheus is still green, `up=1`.
- PromQL queries **directly against Prometheus** return fresh samples.
- Grafana using the remote backend only has data up to about 12 minutes ago.
- The `prometheus_remote_storage_samples_pending` metric increases and then sometimes stays flat.
- Logs show 429/503 responses, timeouts, and occasionally 401 after credential rotation.
- The on-call engineer plans to set `queue_config.capacity` very high to "hold enough data".

What is actually happening? Samples have been scraped, but they may currently be:

1. Sitting in the local WAL, **not yet read by the WAL watcher**.
2. Read from the WAL, but **waiting in the shard queues**.
3. Being sent or retried due to network/receiver errors.
4. Acknowledged by the remote HTTP endpoint, yet **not queryable** through the receiving system.
5. Dropped by `write_relabel_configs`, `sample_age_limit`, or non-recoverable errors.
6. Never scraped at all, so there is nothing to backfill.

This lesson belongs to the **Self-Monitoring** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. It connects scraping/discovery/relabeling, WAL/TSDB, PromQL, recording/alerting rules, Grafana, remote storage, and performance/cardinality concerns into an operational methodology for **remote_write per endpoint and per replica**.

### After This Lesson, You Will Be Able To

- Trace the path of a sample from exporter to remote receiver and query system.
- Distinguish **in-RAM pending**, **WAL backlog**, **sample-time lag**, **wall-clock age**, and **receiver query freshness**.
- Accurately interpret `samples_total`, `samples_failed_total`, `samples_retried_total`, `samples_dropped_total`, and `enqueue_retries_total`.
- Observe current/desired/max shard counts, batch latency, CPU/RAM, and WAL watcher progress.
- Build dashboards and PromQL alerts for remote write lag, permanent failures, no-data, max shards, stalled senders, and receiver freshness.
- Estimate catch-up time, required capacity, and the risk of backlog exceeding WAL limits.
- Distinguish receiver 5xx/429 from 401/403, tenant errors, expired samples, and network issues.
- Execute a safe runbook without deleting WAL files, blindly raising concurrency, or declaring the remote system healthy just because of HTTP 2xx.
- Monitor two HA replicas and multiple independent `remote_write` destinations.
- Design controlled labs, failover tests, and a production readiness checklist.

## 2. Write Path Architecture: One Queue Manager per remote_write

~~~mermaid
flowchart TB
    E["Exporter / Applications"] -->|"Scrape"| S["Prometheus TSDB head / WAL"]
    S -->|"WAL watcher per remote destination"| W["Remote write queue manager"]
    W --> Q1["Shard queue 1"]
    W --> Q2["Shard queue 2"]
    W --> QN["Shard queue N"]
    Q1 --> H["HTTP Remote Write client"]
    Q2 --> H
    QN --> H
    H -->|"HTTPS, protobuf + snappy"| R["Receiver / Distributor"]
    R --> I["Ingestion / Replication / Storage"]
    I --> Q["Query API / Grafana"]
    M["Independent monitor"] -. "Scrape /metrics" .-> S
    M -. "Receiver health" .-> R
    M -. "Query canary" .-> Q
~~~

According to the [Prometheus remote write tuning](https://prometheus.io/docs/practices/remote_write/) documentation, each endpoint in the `remote_write` configuration has a queue manager. It reads the WAL, distributes samples into **in-memory per-shard queues**, sends batches in parallel, retries recoverable errors, and scales the shard count based on rate and latency.

### 2.1. Local Ingest and Remote Delivery Are Two Different Successes

~~~text
Successful scrape -> successful local append/WAL
                  != remote request accepted by receiver
                  != sample visible in remote query API
~~~

`up{job="checkout"}=1` proves that Prometheus most recently scraped the exporter successfully. It does **not** guarantee that the receiver token is valid, network egress is healthy, or all samples reached the remote store.

A `remote_write` request returning 2xx shows that the receiver accepted the request under the API contract. It does **not replace** checking whether samples are queryable: many systems have a pipeline of distributor -> ingester -> blocks/store gateway, ring replication, caches, query frontend, and tenant mapping.

### 2.2. When a Shard Queue Fills Up

~~~mermaid
flowchart LR
    A["WAL reader"] --> B{"Shard queue has capacity?"}
    B -->|"Yes"| C["Enqueue sample"]
    B -->|"No"| D["Block WAL reader<br/>stop feeding into shards"]
    C --> E["Batch send / retry"]
    E -->|"Receiver slow / failing"| F["Pending + backlog increase"]
    F --> D
    E -->|"Send succeeds"| G["Queue frees space"]
    G --> B
~~~

When a shard fills up, reading from the WAL into the shards can be blocked. At that point, **`samples_pending` may hit a ceiling or flatten out**, while **the gap from WAL writer to watcher keeps growing**. This disproves the assumption that "pending stopped growing means the backlog is gone".

### 2.3. Backpressure Does Not Mean Local TSDB Stops Writing

In Prometheus server mode, local scrape/WAL can continue writing while remote write falls behind, as long as CPU, memory, and disk remain sufficient and TSDB is not corrupted. However, a prolonged remote backlog can increase disk pressure and CPU/goroutine/memory usage, eventually affecting local ingestion itself.

When running **Prometheus Agent Mode**, the architecture only writes/buffers for forwarding and differs from server TSDB (no full local query/rules). Do not blindly apply all Prometheus server local TSDB, compaction, and "two-hour" semantics to Agent or other sender versions.

### 2.4. Separating Sender, Transport, Receiver, and Query Path

| Layer | Question | Evidence |
| --- | --- | --- |
| Scrape/append | Are samples collected and written locally? | Targets, `up`, TSDB append counters |
| WAL watcher | How far ahead of the reader is the writer? | WAL segment writer vs watcher, queue timestamps |
| In-memory queue | How many samples are waiting in shards? | `samples_pending`, capacity, enqueue retries |
| HTTP transport | Are sends succeeding, retrying, or failing? | Sent/retried/failed counters, batch duration, logs |
| Receiver ingestion | Is the remote accepting/writing samples for the right tenant? | Receiver ingest/reject metrics, ring/quota, logs |
| Remote query | Are samples queryable and complete over time/series? | Query canary, latest sample timestamp, warnings |

A "Prometheus health" dashboard showing only process up and CPU is **not enough** to prove remote_write is healthy.

## 3. Five Quantity and Latency Concepts Not to Confuse

### 3.1. In-Memory Pending

`prometheus_remote_storage_samples_pending` is a **gauge counting samples waiting inside shard queues**, not every sample stored in the WAL that has not reached the receiver.

- Pending equal to 0 can mean the queue has flushed **or the sender is no longer receiving samples**.
- Pending equal to 5,000 can simply be a normal burst.
- Pending hitting its ceiling can block the WAL reader while the WAL backlog grows much larger.
- Native histograms, exemplars, and metadata have separate counters/queues; do not treat sample pending as representing all data types.

### 3.2. WAL Backlog

Concept: records/samples written to the WAL that have not yet been successfully processed by the sender. This is **not a single standard gauge** that can be obtained via `sum(samples_pending)`.

To observe progress:

- `prometheus_tsdb_wal_segment_current`: the segment TSDB is currently writing (on supporting Prometheus servers/versions).
- `prometheus_wal_watcher_current_segment`: the segment the remote WAL watcher is currently reading.
- Watermark `prometheus_remote_storage_queue_highest_timestamp_seconds`: highest timestamp enqueued.
- Watermark `prometheus_remote_storage_queue_highest_sent_timestamp_seconds`: highest timestamp successfully sent.

Segment difference is a **coarse progress signal**, not an exact sample count or byte backlog; segments vary in size and record types, and self-metrics may vary by version. Combine it with throughput and timestamp lag.

### 3.3. Queue Timestamp Lag — Gap Between Input and Output

Notation:

~~~text
T_queue = highest enqueued sample timestamp
T_sent  = highest successfully sent sample timestamp

L_queue = T_queue - T_sent                 (in seconds)
~~~

PromQL for the **same remote_name/endpoint/Prometheus instance**:

~~~promql
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
-
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
~~~

This is the timestamp gap between the highest enqueued and sent samples. When the queue has recent data arriving, it is a key **leading indicator** of lag.

**Limitations:** Gauges initialize to 0 before any samples arrive; quiet systems, missing labels, or samples with historical timestamps can skew expectations. A high-watermark does not tell you whether *all* older samples were completely delivered if there were drops, write relabeling, or out-of-order behavior.

### 3.4. Wall-Clock Age — How Long Since the Latest Sent Timestamp

~~~promql
time() -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

This measures the age of the successfully sent sample-time watermark relative to query time. It is useful when **new samples are known to arrive continuously**, but insufficient to conclude there is a backlog during idle workloads.

Example:

~~~text
System A has no new input for 45 minutes; all old samples were sent:
  T_queue = 10:00, T_sent = 10:00, now = 10:45
  L_queue = 0, wall-age = 45 minutes

System B has continuous new input; receiver is slow:
  T_queue = 10:45, T_sent = 10:30, now = 10:45
  L_queue = 15 minutes, wall-age = 15 minutes
~~~

Both systems show increasing wall-age, but for different reasons. With **backdated** samples (historical timestamps) or clock skew, wall-age does not represent pure network latency either.

### 3.5. Receiver Freshness and End-to-End Visibility

A receiver may **accept** a batch while the query layer does not surface it immediately due to buffering, replication, object storage, query frontend, or caches. To measure data availability for consumers, send a synthetic canary carrying a source timestamp over **the same remote_write path**, then query it **from the remote backend**:

~~~promql
time() - observability_remote_canary_timestamp_seconds
~~~

`observability_remote_canary_timestamp_seconds` is a **user-defined source metric**, not built into Prometheus. It must be updated periodically, carry labels distinguishing tenant/replica/shard, and have a dedicated alert for when the series is **absent**. If the canary value is static, the subtraction only measures elapsed time since the old emission rather than delivery freshness.

### 3.6. Three Independent Operational Problems

| Problem | Core Signal | Action |
| --- | --- | --- |
| **Backlog/latency** | `T_queue - T_sent` increasing; watcher behind | Inspect throughput, retries, shards, receiver |
| **Permanent loss** | `failed_total` or `dropped_total` increasing | Classify error/policy; reconcile lost samples |
| **Query invisibility** | Sender sends successfully but remote canary stale/missing | Debug receiver/tenant/ring/query path |

A single "remote_write lag" alert does not replace alerts for **permanent failed samples** and **receiver query completeness**.

## 4. Metrics Names and Labels to Inspect on Live Prometheus

Read `/metrics` from **each Prometheus sender** or from an **independent monitor scraping those senders**. The examples below are based on metrics emitted by the Prometheus remote queue manager; some metrics depend on version, feature flags, and data types.

### 4.1. Key Self-Metrics Table

| Metric | Type/Unit | Meaning |
| --- | --- | --- |
| `prometheus_remote_storage_samples_pending` | Gauge, samples | Samples waiting **in shard queues** |
| `prometheus_remote_storage_samples_total` | Counter, samples | Float samples sent successfully to remote according to queue manager |
| `prometheus_remote_storage_samples_failed_total` | Counter, samples | Samples failed due to **non-recoverable** errors |
| `prometheus_remote_storage_samples_retried_total` | Counter, samples | Samples encountering recoverable errors and retried |
| `prometheus_remote_storage_samples_dropped_total` | Counter, samples, label `reason` | Samples dropped after reading WAL: relabel, age limit, unknown series ref, etc. |
| `prometheus_remote_storage_enqueue_retries_total` | Counter, retry events | Enqueue retry count because a shard queue was full |
| `prometheus_remote_storage_queue_highest_timestamp_seconds` | Gauge, Unix seconds | Highest timestamp enqueued |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Gauge, Unix seconds | Highest timestamp successfully sent |
| `prometheus_remote_storage_shards` | Gauge, shards | Currently active shards |
| `prometheus_remote_storage_shards_desired` | Gauge, shards | Algorithm's desired shard count |
| `prometheus_remote_storage_shards_max` | Gauge, shards | Configured maximum shards |
| `prometheus_remote_storage_shard_capacity` | Gauge, samples/shard | Capacity per shard |
| `prometheus_remote_storage_sent_batch_duration_seconds` | Histogram, seconds | Latency distribution of remote send calls |
| `prometheus_remote_storage_bytes_total` | Counter, bytes | Data sent after compression |
| `prometheus_wal_watcher_current_segment` | Gauge, segment index | Current WAL segment being read by watcher |
| `prometheus_tsdb_wal_segment_current` | Gauge, segment index | Current WAL segment being written by TSDB |
| `prometheus_tsdb_head_samples_appended_total` | Counter, samples, label `type` | Local appends (not 1:1 with remote payload) |

Inspect native histogram/exemplar metrics separately when used, such as `prometheus_remote_storage_histograms_total`, `histograms_pending`, `histograms_failed_total`, `exemplars_total`, etc. Counting only `samples_total` and claiming total remote payload is complete is incorrect for workloads using native histograms.

### 4.2. Labels for Observing Remote Destinations

Each queue's self-metrics usually carry `remote_name` and `url`; when Prometheus A/B are scraped externally, the monitor adds `job`/`instance` labels. Check actual labels instead of assuming `cluster` or `replica` exists in local TSDB.

**Watch out for external labels**: `global.external_labels` in Prometheus are applied for outbound integrations and are not automatically attached to all self-metrics in local TSDB. To compare A/B, the external monitor needs source-identifying labels like `instance="prom-a:9090"` and `instance="prom-b:9090"`; do not enable query dedup in a way that hides a failing replica.

Example selecting a queue:

~~~promql
prometheus_remote_storage_samples_pending{
  remote_name="primary"
}
~~~

The name `primary` must match the configured `remote_write.name` or actual label. Never place bearer tokens or tenant secrets inside `remote_name` or the URL, as metric labels can appear in UIs and logs.

### 4.3. Checking Live Metrics via API

On a host/lab permitted to access the Prometheus sender:

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:9090/metrics \
  | grep '^prometheus_remote_storage_'
~~~

Or via API to discover series by name:

~~~bash
curl --get --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode \
  'match[]=prometheus_remote_storage_samples_pending' \
  | jq '.data'
~~~

If the metric is missing, distinguish among: remote_write not configured, queue not yet initialized, Prometheus process not scraped, missing permissions, changed metric name/version, or querying the wrong TSDB/labels. **Do not treat absent values as 0** before verifying the sender exists.

## 5. PromQL Dashboard: Viewing Queue, Lag, and Throughput Together

A Grafana dashboard for `remote_write` should not contain just a pending chart. Design at least four rows: **delivery freshness**, **pending/backpressure**, **throughput/errors**, and **capacity/receiver**. Select a data source reading **sender self-metrics** independently: if the main remote backend goes down, Grafana querying that remote backend may lose all diagnostic metrics too.

### 5.1. Panel 1 — Queue Lag (Sample-Time Seconds)

~~~promql
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
-
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
~~~

Display time series by `instance,remote_name,url` or actual labels. Set unit = seconds and clearly identify sender and endpoint. A sustained rising line while **input continues** indicates slow remote sends.

**Do not sum lag across two remote endpoints**: one endpoint 10 seconds behind and another 300 seconds behind does not mean "310 seconds of total lag". You can use `max by(remote_name)` to see the worst endpoint, while keeping per-instance lines so A/B asymmetry is not hidden.

### 5.2. Panel 2 — Wall-Clock Age of Latest Sent Sample

~~~promql
time() -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Interpret this only when the queue has corresponding input activity. Add another panel:

~~~promql
time() -
  prometheus_remote_storage_queue_highest_timestamp_seconds
~~~

If **both lines age together** while the gap between them stays near 0, no new sample timestamps are being enqueued (idle workload, stuck WAL watcher, stopped writer, or broken self-metrics scrape). If only `T_sent` ages while `T_queue` stays fresh, suspect sender/receiver backlog.

When a queue first starts, the gauge may be 0 -> `time()-0` becomes decades. Guard with `high watermark > 0` on the dashboard or mask the initial uninitialized state; do not treat 50 years of lag as a real outage.

### 5.3. Panel 3 — Samples Pending

~~~promql
prometheus_remote_storage_samples_pending
~~~

If a shard queue stalls, pending can rise. If it hits the RAM queue ceiling, pending may **flatten** while the WAL watcher continues falling behind. Therefore add an enqueue retries panel:

~~~promql
rate(
  prometheus_remote_storage_enqueue_retries_total[5m]
)
~~~

A rising value shows that feeding samples from the WAL into shards is retrying because queues are full. This is a closer root-cause signal of backpressure than pending alone.

### 5.4. Panel 4 — Send Throughput

~~~promql
rate(
  prometheus_remote_storage_samples_total[5m]
)
~~~

Compare per remote destination. When the queue has a backlog and throughput stays sustainably below incoming eligible samples, the system **cannot catch up**; if throughput is 0 despite input, investigate receiver/network/auth.

Do not use this metric as "total metrics stored" if applications emit native histograms/exemplars/metadata; those have separate counters, and write relabeling can drop samples before sending.

### 5.5. Panel 5 — Failed, Retried, and Dropped

~~~promql
rate(
  prometheus_remote_storage_samples_failed_total[5m]
)
~~~

~~~promql
rate(
  prometheus_remote_storage_samples_retried_total[5m]
)
~~~

~~~promql
sum by(instance,remote_name,url,reason) (
  rate(prometheus_remote_storage_samples_dropped_total[5m])
)
~~~

Adjust groupings if actual labels differ. **Failed** = non-recoverable send; **retried** = recoverable attempt; **dropped** = discarded after WAL due to relabeling, age, or unknown ref, including intentional drops. Do not add failed + retried + dropped as "total lost samples", because retried does not imply lost, dropped may be policy-based, and the counters reflect different stages.

### 5.6. Panel 6 — Shard Pressure

~~~promql
prometheus_remote_storage_shards
~~~

~~~promql
prometheus_remote_storage_shards_desired
~~~

~~~promql
prometheus_remote_storage_shards_max
~~~

To detect desired exceeding max:

~~~promql
prometheus_remote_storage_shards_desired
>
prometheus_remote_storage_shards_max
~~~

The `>` operator **filters** and keeps only series above threshold; use `> bool` to return 0/1. Both metrics must share matching labels or use verified vector matching, and do not sum shard counts across destinations to judge per-endpoint concurrency.

### 5.7. Panel 7 — Remote Batch Latency

Classic histogram emitted by some Prometheus versions:

~~~promql
histogram_quantile(
  0.95,
  sum by(instance,remote_name,url,le) (
    rate(
      prometheus_remote_storage_sent_batch_duration_seconds_bucket[5m]
    )
  )
)
~~~

This measures latency of batched **HTTP send calls**, not the time a sample waits from scrape to query. Distinguish batch duration from end-to-end sample freshness. If a version uses native histograms or different labels, adjust the query for the actual format rather than forcing classic histogram syntax.

### 5.8. Panel 8 — Queue Capacity / Headroom

~~~promql
prometheus_remote_storage_shard_capacity
~~~

~~~promql
prometheus_remote_storage_shards
~~~

~~~promql
prometheus_remote_storage_shards_desired
/
clamp_min(
  prometheus_remote_storage_shards_max, 1
)
~~~

The last ratio is **desired concurrency / configured maximum**, not bytes or queue memory utilization. Seeing this ratio approach 1 warrants investigating network/receiver first, not automatically increasing `max_shards`.

### 5.9. Grafana Panels Labels and No-Data Rules

| Panel | Unit | Grouping | No data |
| --- | --- | --- | --- |
| Queue timestamp gap | Seconds | Instance + remote endpoint | Unknown/monitor missing, do not auto-zero |
| Wall age enqueued/sent | Seconds | Instance + endpoint | Verify input |
| Pending samples | Samples | Instance + endpoint | Unknown |
| Enqueue retry rate | Events/s | Instance + endpoint | Distinguish non-existent queue |
| Sent rate | Samples/s | Instance + endpoint | 0 may be idle or stalled |
| Failed/retried/dropped rates | Samples/s | Instance + endpoint, reason | Missing differs from true zero |
| Shards current/desired/max | Count | Instance + endpoint | Do not sum together |
| Receiver canary freshness | Seconds | Tenant + shard/cluster | Alert on missing canary |
| CPU/memory/disk | CPU, bytes | Sender Pod/node | Resource saturation |

In Grafana, use a `remote_name` variable to select a destination, but **keep `instance`** when comparing HA replicas. Never put tokens into panel URLs, dashboard variables, or metric labels.

## 6. Interpreting Counters Correctly: Success, Retry, Failure, and Drop

### 6.1. Success Means Sample Send, Not "Every Sample Is Queryable"

`prometheus_remote_storage_samples_total` increments when the queue manager successfully sends samples according to its implementation definition. It is a **transport accepted** signal; the receiver may still have downstream ingest/index/querier stages. With Remote Write 2.0, also inspect headers/receiver semantics and native histogram/exemplar metrics if enabled.

### 6.2. Retry Does Not Mean Lost

For example, the receiver temporarily returns HTTP 503:

~~~text
T=00s:  2,000 samples fail with recoverable error
T=01s:  client retries with backoff
T=04s:  receiver recovers, 2,000 samples accepted
~~~

`samples_retried_total` increments, yet **permanently lost** samples remain 0 as long as replay limits are not exceeded and the receiver ingests everything. A single batch may be retried multiple times, so do not equate `retried_total` with **unique samples** that failed once.

### 6.3. Non-Recoverable Failures Need Immediate Attention

According to queue manager source code, `samples_failed_total` counts samples that **failed to send due to non-recoverable errors**. For instance, 401/403 authorization errors are generally not fixed by retrying, depending on sender/receiver implementation.

Cases to distinguish:

- 400 invalid protobuf/unsupported message: format/protocol error; resending the same payload will not fix it.
- 401/403: invalid token/tenant/permissions; requires fixing identity/scope.
- 404: wrong URL/route on backend.
- 429: may not retry depending on `retry_on_http_429` (false by default in Prometheus config) and receiver quotas.
- 5xx/timeouts: usually recoverable via backoff/retry, bounded by WAL limits.

**Do not collapse all HTTP failures into one state.** Inspect redacted response codes, logs, and receiver metrics. Even HTTP 2xx still needs a query canary to confirm end-to-end data.

### 6.4. Dropped Can Be Intended Configuration or Unintended Data Loss

`prometheus_remote_storage_samples_dropped_total{reason=...}` can increase when:

- `write_relabel_configs` intentionally drops metrics before remote send (e.g., high-cardinality labels).
- `sample_age_limit` drops stale samples after a backlog.
- A WAL record references a series ref that cannot be resolved or is too old per implementation.
- Other internal filtering/policies depending on version.

With **intentional write relabeling**, do not page solely because the counter increments. Establish a baseline/allowlist by `reason`; sudden spikes after a rollout may indicate an unintended config change. Drops due to **age/unknown reference** require investigating data quality and potential historical gaps.

### 6.5. Comparing Throughput Against Local Append Requires Knowing Sample Types and Filtering

Example on **local Prometheus server**:

~~~promql
sum by(instance,type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
~~~

This self-metric shows appends by sample type (if your version includes the `type` label). However, it is **not a 1:1 remote input equivalent**:

- Multiple remote endpoints can receive the same stream.
- `write_relabel_configs` filters samples per destination.
- External labels are applied on the send path, potentially altering labels.
- Native histograms/exemplars have separate counters.
- Some samples or metadata do not travel as simple float samples.
- When the WAL watcher falls behind, the counters reflect different phases in time.

Thus `rate(remote_samples_total)/rate(local_appended_total)` is only a **conditional heuristic**, not an authoritative loss ratio.

### 6.6. Another Data Type Not to Forget: Native Histograms

If using native histograms:

~~~promql
rate(prometheus_remote_storage_histograms_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_histograms_failed_total[5m])
~~~

These metric names appear in current Prometheus queue managers; always verify sender/Agent version and protobuf message type. With Remote Write 1.0, native histogram support may require different flags/config than Remote Write 2.0; with unsupported receivers, explicit migration and protocol compatibility planning are required.

**Do not treat 100% float sample success as proof that histogram buckets and exemplars arrived completely.**

## 7. Queue Configuration: Increasing Concurrency Is Not a Cure-All

### 7.1. Illustrative Configuration

~~~yaml
remote_write:
  - name: primary
    url: https://metrics-receiver.example.internal/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write/token
    queue_config:
      capacity: 10000
      max_shards: 50
      min_shards: 1
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
      retry_on_http_429: false
      sample_age_limit: 0s
    remote_timeout: 30s
~~~

These are **illustrative values compatible with common defaults** in Prometheus documentation, **not a recommendation to increase or copy verbatim to production**. Validate against your real version with `promtool check config`. If the backend uses another remote_write path, update `url`/auth/tenant/TLS accordingly; `remote_timeout` and queue parameters must align with receiver SLOs.

### 7.2. `capacity` Is Samples per Shard in RAM

Increasing it:

- Helps absorb bursts and avoid blocking the WAL reader early.
- Increases memory proportionally to `shards × (capacity + max_samples_per_send)`.
- May lengthen queue drain or resharding time.
- Does **not** extend **WAL replay retention** indefinitely.
- Does **not** fix receiver rejections due to 401/403 or invalid schemas.

The remote write tuning guide suggests starting with `capacity` at around **3–10× `max_samples_per_send`**; always measure traffic, RAM limits, and receiver throughput.

### 7.3. `max_shards` Is the Parallelism Limit

When input grows or the receiver slows down, Prometheus calculates desired shards automatically. If desired > max, concurrency may be constrained. However:

- If the receiver is already CPU/network/quota saturated, raising concurrency **can make things worse**.
- If sender memory is tight, raising shards adds queue memory pressure and OOM risk.
- With 401/403 bad credentials, more shards only generate more failing requests.
- With 429 quota/rate-limits, raising shards is usually the wrong fix.
- Shard rebalancing has overhead; avoid oscillating tuning changes.

Increase `max_shards` only with evidence that the receiver has headroom, network RTT/batch size needs more parallelism, and sender sizing supports it.

### 7.4. `max_samples_per_send` and `batch_send_deadline`

- Larger batches can improve amortized network and compression overhead.
- Overly large batches can increase p95 request latency, retry cost, or exceed receiver limits.
- Lower batch deadlines reduce latency during low traffic; overly low values increase request overhead.
- If the receiver enforces a max payload size, match the vendor/backend limit.
- Batches carrying native histograms/exemplars vary in byte size beyond float sample count alone.

Do not trade memory/CPU for lower latency without watching receiver rejects, timeouts, and cost.

### 7.5. `retry_on_http_429` and Backoff

Prometheus config includes `retry_on_http_429`, typically false by default in documentation and marked experimental in some versions. When true, 429s retry with backoff, which can help for short-lived receiver rate limits while WAL capacity remains. When false, 429s may be treated as non-recoverable and samples lost.

However, **do not enable endless retries to mask persistent quota exhaustion**. If input exceeds steady-state receiver ingestion, the backlog grows until catch-up is impossible. Resolve via capacity, quotas, or metrics budgeting with the receiver owner.

### 7.6. `sample_age_limit` Can Silently Drop Backlogged Data

With:

~~~yaml
sample_age_limit: 30m
~~~

samples older than 30 minutes at send time may be dropped due to age limit; after a 45-minute outage, the receiver will not see the historical gap filled. The documented default `0s` means **this specific limit** is disabled (not that WAL replay is infinite). Monitor `samples_dropped_total{reason=...}` and inspect actual `reason` labels.

### 7.7. `write_relabel_configs` Applies Independently per Destination

~~~yaml
remote_write:
  - name: primary
    url: https://metrics.example.internal/api/v1/push
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

In Prometheus, write relabeling runs **after external labels** and before remote send. Debug series are dropped by design; the remote holds fewer samples than local. Do not mistake policy-compliant drops for accidental data loss.

If a source emits ultra-high-cardinality labels (`trace_id`/`order_id`), fix instrumentation/labels at the source first. Write relabeling constrains remote egress but **does not fix cardinality already stored in local TSDB**.

## 8. WAL/Backlog Limits and Real Data Loss Risks

### 8.1. Remote WAL Queue Replay Has a Time Window Limit

The Remote Write Tuning guide warns that if a remote endpoint is **unreachable for longer than roughly two hours** on a Prometheus server, the WAL may undergo checkpointing/compaction/truncation and unsent samples are lost. This is an important operational warning, **not a guaranteed timer firing at exactly 120 minutes** or an SLA across all versions and modes.

A short outage can be recovered once the receiver returns, provided samples are still readable, not filtered/dropped, and the sender has enough catch-up throughput.

### 8.2. 15-Day Local Retention Does Not Mean 15-Day Auto Remote Backfill

Local TSDB may retain chunks/blocks for days, while the WAL-based sender **does not automatically scan persisted blocks** to backfill once the WAL reader loses old offsets. Backfilling requires a procedure supported by your remote backend, accounting for duplicate/out-of-order handling, labels/tenants, and quotas.

**Never delete WAL files or copy blocks from another Prometheus into a running sender** to "re-push data". These operations risk data loss and corruption.

### 8.3. Restarts and Reloads During Congestion

Remote queues may be recreated when `remote_write` config reloads; a restart also incurs WAL replay and TSDB startup delay. Pending spikes, resharding, and temporary lag may occur. Do not label a brief post-restart lag as data loss unless failed/dropped counters increment or remote gaps are reconciled.

Conversely, when queues have been blocked for a long time, do not assume restarting Prometheus fixes the root cause. If the receiver still returns 503/429 or quotas are unchanged, restarting only adds disruption and replay cost.

### 8.4. When the WAL Watcher Falls Behind

On the same sender monitor (after verifying available metrics):

~~~promql
prometheus_tsdb_wal_segment_current
-
prometheus_wal_watcher_current_segment
~~~

The two segment metrics have different label scopes, so subtraction **only works when vector matching aligns**; for example, select a single Prometheus instance and remote queue on a dashboard, or use `on(instance) group_right(...)` after verifying labels. In short, **do not copy the subtraction and trust an empty vector**. Segment difference is a coarse indicator, not exact bytes or samples.

### 8.5. Four Missing-Data Scenarios to Separate

| Scenario | Local Scrape | Remote Visibility | Consequence |
| --- | --- | --- | --- |
| Target unscrapeable | No valid app samples | Nothing to send | **Scrape gap**, history cannot be fabricated |
| Local has samples, remote sender waiting in WAL | Present | Delayed | Can replay/catch up while WAL remains |
| Sample non-recoverable fail/drop | Present | Missing timestamps | May need manual backfill/reconciliation |
| Receiver accepted, query frontend/store broken | Present | Query empty/partial | Data may exist; fix read path |

### 8.6. Receiver HA Dedup Does Not Eliminate Cost of Two Senders

With Prometheus A/B HA:

- Each sender maintains its own TSDB, WAL, queue manager, and remote requests.
- If a backend like Mimir enables an HA tracker, it may **only ingest the elected replica**, yet both A and B still scrape and send.
- Pending/lag on A and B differ; one healthy replica can mask degradation of the other in global queries.
- Do not use `sum by(remote_name)(samples_pending)` without `instance` as if watching "a single queue".
- When the elected replica goes down, the receiver incurs a failover timeout; watch remote continuity and gaps.

**Rule:** self-monitor A and B individually and check a receiver canary rather than relying solely on a global HA-deduped graph.

## 9. Recording Rules for Self-Monitoring Independent of the Remote Backend

### 9.1. Place Rules in the Right Location

A Prometheus **server** can evaluate recording/alerting rules on self-metrics, but if that process fails it cannot alert on itself. **Agent Mode** lacks full local PromQL/rule evaluation like server mode and needs another monitor or Ruler. Therefore, critical alerts for `remote_write` should run on **an independent monitoring system** that scrapes both senders directly and uses a notification path independent of the failing receiver.

Recording rules standardize calculations for queue lag, throughput, and failed samples across Grafana and alerting while preserving `instance,remote_name,url` labels so one HA replica's failure is never hidden.

### 9.2. Example Rules File

~~~yaml
groups:
  - name: remote-write-observability
    interval: 30s
    rules:
      - record: instance_remote_write:queue_lag_seconds
        expr: |
          clamp_min(
            prometheus_remote_storage_queue_highest_timestamp_seconds
            -
            prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
            0
          )
      - record: instance_remote_write:sent_samples_per_second
        expr: |
          rate(prometheus_remote_storage_samples_total[5m])
      - record: instance_remote_write:retry_samples_per_second
        expr: |
          rate(prometheus_remote_storage_samples_retried_total[5m])
      - record: instance_remote_write:failed_samples_10m
        expr: |
          increase(prometheus_remote_storage_samples_failed_total[10m])
      - record: instance_remote_write:pending_samples
        expr: |
          prometheus_remote_storage_samples_pending
~~~

`instance_remote_write:*` are **custom recording metric names defined for this lesson**, not built-ins. If labels per remote destination differ by version/backend, verify outputs before production use. Do not `sum without(instance)` when sender A and sender B must remain distinguishable.

Validate rules in a **lab or authorized environment**:

~~~bash
promtool check rules remote-write-observability.rules.yml
~~~

A syntactically valid rule still does not prove input series exist or the remote backend sees data; inspect the Prometheus Rules API and query expressions directly.

### 9.3. Missing Self-Metrics Is a Failure State Distinct From Zero

If the monitor fails to scrape Prometheus A, A's recording series **disappear** rather than turning into 0. Use `up{job="prometheus-self"}==0` and an expected-sender inventory to know when a sender or queue has vanished.

If all self-metrics are sent solely into **the failing remote backend itself**, the remote-write health dashboard may also show No data. Designing an isolated failure domain for monitoring and notifications is a prerequisite.

## 10. Alerting Rules for Lag, Loss, Backpressure, and Lost Monitoring

### 10.1. Set Explicit SLOs and Thresholds

Illustrative examples, **not Prometheus defaults**:

| SLI | Sample Threshold | Suggested Severity |
| --- | --- | --- |
| Sustained queue timestamp lag | Greater than 120 seconds for 15 minutes | Warning |
| Permanent failed samples | New failed samples over 10 minutes | Critical or immediate investigation |
| Dropped samples outside expected filtering | Unexpected drops over 15 minutes | Warning |
| Desired shards > max | Sustained for 15 minutes | Capacity warning |
| Remote query canary freshness | Older than 180 seconds or missing | Critical depending on consumer |
| Unable to scrape sender A/B | Two monitor cycles | Critical when redundancy is lost |
| WAL remote backlog nearing risk zone | Sustained increase vs time window | Critical/incident |

Set thresholds based on data SLOs, receiver throughput, scrape interval, and WAL window—do not copy illustrative numbers blindly.

### 10.2. Sample Timestamp Lag Alert (Prometheus Mixin Style)

~~~yaml
groups:
  - name: remote-write-alerts
    interval: 30s
    rules:
      - alert: PrometheusRemoteWriteBehind
        expr: |
          (
            max_over_time(
              prometheus_remote_storage_queue_highest_timestamp_seconds[5m]
            )
            -
            max_over_time(
              prometheus_remote_storage_queue_highest_sent_timestamp_seconds[5m]
            )
          ) > 120
          and
          (
            max_over_time(
              prometheus_remote_storage_queue_highest_timestamp_seconds[5m]
            ) > 0
          )
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Remote write behind on {{ $labels.instance }}"
          description: "Remote {{ $labels.remote_name }}:{{ $labels.url }} is behind by ~{{ $value }}s in sample timestamp."
~~~

Using `max_over_time` reduces sensitivity to a missed monitor scrape, matching the Prometheus Mixin pattern. It does not synthesize data if the entire sender disappears. Checking `queue_highest_timestamp_seconds > 0` prevents uninitialized edge cases; test against queue restarts and no-sample sources.

### 10.3. Permanent Failures Alert

Add a rule under `rules:` in an appropriate group:

~~~yaml
- alert: PrometheusRemoteWritePermanentFailures
  expr: |
    increase(prometheus_remote_storage_samples_failed_total[10m]) > 0
  for: 2m
  labels:
    severity: critical
  annotations:
    summary: "Remote write has non-recoverable samples"
    description: "Sender {{ $labels.instance }}, remote {{ $labels.remote_name }}, {{ $value }} samples in 10m."
~~~

Note that a YAML snippet starting with `- alert` is **an element inside a rules list**, not a standalone file for `promtool check rules`. If `failed_total` is absent (queue not created, self-metrics lost), this alert will not fire; a separate no-data rule is needed.

### 10.4. Dropped Samples Alert Classified by Reason

~~~yaml
- alert: PrometheusRemoteWriteDropsChanged
  expr: |
    increase(prometheus_remote_storage_samples_dropped_total[15m]) > 0
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Remote write has dropped samples"
    description: "Check reason={{ $labels.reason }} on {{ $labels.remote_name }}."
~~~

The counter carries a `reason` label. It can increment because `write_relabel_configs` intentionally drops metrics; therefore **do not page critical without filtering/baselining reasons** per policy. Unlike `retried_total`, retries may succeed without losing samples.

### 10.5. Desired Shards Exceeding Limit Alert

~~~yaml
- alert: PrometheusRemoteWriteDesiredShardsExceeded
  expr: |
    prometheus_remote_storage_shards_desired
      >
    prometheus_remote_storage_shards_max
  for: 15m
  labels:
    severity: warning
  annotations:
    summary: "Remote write desires more shards than limit"
    description: "Check CPU/RAM/network/receiver quota before raising max_shards."
~~~

A positive result signals concurrency pressure, **not proof that `max_shards` is the root cause**.

### 10.6. Detecting Ongoing Input With a Stalled Sender

Heuristic query looking for an advancing enqueued high-watermark while sent remains flat:

~~~promql
(
  max_over_time(
    prometheus_remote_storage_queue_highest_timestamp_seconds[10m]
  )
  -
  min_over_time(
    prometheus_remote_storage_queue_highest_timestamp_seconds[10m]
  )
) > 60
and
(
  max_over_time(
    prometheus_remote_storage_queue_highest_sent_timestamp_seconds[10m]
  )
  -
  min_over_time(
    prometheus_remote_storage_queue_highest_sent_timestamp_seconds[10m]
  )
) < 1
~~~

When a queue restarts or resets to 0, `max - min` can produce false positives. Do not rely on this query alone to page production; correlate with `process_start_time_seconds`, WAL watcher, `failed/retried`, and the receiver.

### 10.7. Do Not Let Alerts Disappear When a Sender Dies

An external monitor watching the Prometheus pair can use:

~~~promql
up{job="prometheus-self"} == 0
~~~

If a target drops out of discovery, `up==0` may not appear. With a concrete inventory, for instance:

~~~promql
absent_over_time(
  prometheus_remote_storage_samples_pending{
    job="prometheus-self",
    instance="prom-a:9090",
    remote_name="primary"
  }[10m]
)
~~~

This query alerts on **no samples for 10 minutes**, distinct from `pending = 0`. Deliberately removing a `remote_write` destination from config will also trigger it; keep inventory and alerts aligned with deployments.

### 10.8. Canary Query From the Receiving System Itself

Suppose the organization emits a periodically updated source metric:

~~~promql
time() - observability_remote_canary_timestamp_seconds > 180
~~~

and checks for disappearance:

~~~promql
absent_over_time(
  observability_remote_canary_timestamp_seconds{
    cluster="production-a",
    flow="primary"
  }[5m]
)
~~~

`observability_remote_canary_timestamp_seconds` and its labels are **user-defined example metrics**, not built-ins. Evaluate the expression on the receiving backend and add an external probe to catch backend query outages. If the source fails to refresh the canary value periodically, freshness loses meaning.

### 10.9. Avoid Improperly Aggregating Alerts Across HA Replicas

If A is 10 minutes behind while B is healthy, owners need to see **degraded redundancy on A**, not a max/sum that strips source labels. Alertmanager may deduplicate alerts sharing identical labels, so do not strip `instance` when the failing sender must be pinpointed.

## 11. Estimating Backlog and Catch-Up Time With Math

### 11.1. Model With Explicit Units

~~~text
R_in       eligible remote sample rate [samples/s]
R_out      receiver accepted sample rate [samples/s]
B          unsent backlog [samples]
T_outage   duration receiver cannot ingest [s]
T_drain    time to drain backlog after recovery [s]
~~~

Assuming steady rates and a completely unavailable receiver:

~~~text
B ≈ R_in × T_outage

T_drain ≈ B / (R_out - R_in), if R_out > R_in
~~~

This is a **conditional capacity model**, not a formula for computing actual backlog from `samples_pending`. It omits variable input rates, histogram payloads, write relabeling, retries, receiver quotas, and WAL truncation.

### 11.2. 20-Minute Outage Requiring 40 Minutes to Catch Up

~~~text
R_in = 8,000 samples/s
T_outage = 20 minutes = 1,200s
R_out after recovery = 12,000 samples/s

B ≈ 8,000 × 1,200 = 9,600,000 samples
Excess throughput = 12,000 - 8,000 = 4,000 samples/s
T_drain ≈ 9,600,000 / 4,000 = 2,400s = 40 minutes
~~~

Even after the receiver returns HTTP 2xx again, remote queries remain behind during catch-up. If the WAL holds and all samples eventually arrive, **sample-loss RPO can be 0**, yet the freshness SLO was violated.

### 11.3. Receiver Recovers Without Enough Capacity

~~~text
R_in = 20,000 samples/s
R_out = 16,000 samples/s
Backlog keeps growing = 4,000 samples/s

Over 30 minutes:
Delta B = 4,000 × 1,800 = 7,200,000 samples
~~~

Raising `queue_config.capacity` only enlarges RAM wait space and does not reverse `R_out < R_in`. Shrinking the backlog requires increasing steady-state receiver capacity or reducing eligible samples per policy. Adding shards when the receiver is saturated or quota-limited can worsen things.

### 11.4. RAM Queue Sizing: Slots Are Not Bytes

~~~text
max_shards = 50
capacity = 10,000 samples per shard
max_samples_per_send = 2,000 samples per shard

50 × (10,000 + 2,000) = 600,000 sample slots
~~~

This is **not** 600,000 bytes, nor durable buffering replacing the WAL. Actual RAM includes series-label caches, batch payloads, native histograms, compression, and Go heap/GC. Track `process_resident_memory_bytes` and sender OOM events before and after tuning.

### 11.5. Network Sizing With Actual Compressed Bytes

~~~promql
rate(prometheus_remote_storage_bytes_total[5m])
~~~

This metric helps measure compressed payload throughput, while network interfaces still incur HTTP/TLS/TCP/IP overhead and retries. Bytes per sample vary with label count, series churn, histogram format, and batching. Do not apply one fixed "bytes per sample" constant to all services.

### 11.6. Local Appends Are Not Eligible Remote Input

~~~promql
sum by(instance,type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
~~~

compared with:

~~~promql
rate(prometheus_remote_storage_samples_total[5m])
~~~

These two metrics have different scopes because of multiple destinations, write relabeling, native histograms/exemplars, stale/late samples, and WAL watcher lag. Use the comparison only as a **heuristic after understanding the dataset**, never declaring a formal "loss percentage" by subtracting the two counters.

### 11.7. WAL Replay Has Limits

Prometheus documentation warns that a remote receiver outage exceeding **roughly two hours** can cause WAL checkpointing/truncation and loss of unsent samples. Treat this as a danger zone, not a guarantee of an exact 7,200-second timer across every version or Agent setup.

To reduce risk:

1. Detect lag and sender outages early.
2. Ensure `R_out > R_in` after recovery.
3. Monitor timestamp gaps and WAL reader progress.
4. Track `samples_failed_total`, `samples_dropped_total`, and sample age.
5. Reconcile the remote query canary after catch-up.
6. If data fell past WAL limits, use a backend-supported backfill/reconciliation procedure if needed.
7. Never delete WAL files or mass-restart senders to compensate for receiver capacity.

## 12. Three Very Different Patterns of "Remote Lag"

### 12.1. Receiver Down, Source Writing Continuously

~~~text
T_queue rises near real time
T_sent stays flat or advances slowly
T_queue - T_sent rises
samples_pending rises, may plateau when queues fill
enqueue retries increase
samples_total rate drops
failed/retried depend on HTTP status
~~~

Preliminary conclusion: remote transport or receiver is congested. Check HTTP status and receiver health to separate 503, 429, 401, and network timeouts.

### 12.2. No Eligible Input or Stalled WAL Watcher

~~~text
T_queue stays flat
T_sent stays flat
T_queue - T_sent near 0
time() - T_sent rises
pending low or 0
~~~

Do not conclude the receiver is down. Possible causes include an idle workload, missing exporter, write relabel dropping everything, stopped source Prometheus, a watcher stuck on an old WAL segment, or unscraped self-metrics. Check `up`, local append rate, current WAL segment, watcher progress, and queue presence.

### 12.3. HTTP Sends Succeed, Yet Remote Queries Miss Samples

~~~text
T_queue ≈ T_sent
pending low
samples_total rate > 0
failed_total not increasing
remote canary still stale/missing
~~~

Suspect receiver tenant/quota/ring issues, HA dedup election, query frontend/store gateway/caches, or incorrect label filters. Do not tune `max_shards` when the sender is already doing its job.

### 12.4. Masked Native Histogram / Exemplar Failures

Healthy float sample sends do not guarantee exemplars or native histograms are arriving. Inspect histogram/exemplar counters and Remote Write protocol support when changing v1/v2 or enabling native histograms.

### 12.5. Uneven HA Replicas

~~~text
Prometheus A: pending=200,000, queue lag=900s, failed_total rising
Prometheus B: pending=0, queue lag=0s, normal sent throughput
~~~

When an HA-deduping backend uses data from B, Grafana may still show continuous series—yet A has lost redundancy. Never strip sender `instance` labels from all dashboards/alerts; inspect A's AZ network egress, credentials/tenant, CPU/RAM, and queue config separately.

## 13. Root-Cause Matrix: Same "High Lag", Different Actions

| Observation | Likely Cause | Next Check | Initial Action |
| --- | --- | --- | --- |
| Queue lag rising, `retried_total` rising, HTTP 503 | Receiver overloaded/down | Receiver pods, logs, rate, ingress | Restore receiver; monitor backlog |
| Lag rising, many 429s, `retry_on_http_429=false` | Quota/rate limit, likely non-recoverable | Tenant ingest quota, rejected samples | Adjust quota/capacity/sender load |
| High lag, 401 | Expired/wrong credentials | Authorization/token, secret rotation | Fix auth, reconcile permanent failures |
| High lag, 403 | Disallowed tenant/role | Tenant header, RBAC, policy | Fix least-privilege permissions for endpoint |
| High lag, 400 | Invalid payload/schema/protobuf | Remote Write 1.0/2.0 support, receiver response | Fix protocol/data type, do not raise retries |
| High lag, network timeout/TLS error | DNS/firewall/proxy/CA/mTLS | Network vantage, cert SAN, TLS logs | Restore connectivity/trust |
| Pending near ceiling + enqueue retries rising | Shard queues full | Receiver RTT, shard capacity, WAL watcher | Unblock endpoint; tune afterward |
| Desired shards exceed max, receiver has headroom | Sender concurrency capped | CPU/RAM/network, batch duration | Test raising `max_shards` safely |
| Desired shards exceed max, receiver quota-limited | Receiver lacks capacity | Quota, CPU, 429/5xx | Do not merely add shards |
| `T_queue=T_sent` but high wall age | Idle source, no new input | Local samples appended, targets | Do not alert backlog on wall age alone |
| `T_queue` flat, TSDB WAL segment ahead of watcher | WAL watcher blocked/stalled | Logs, enqueue retry, watcher progress | Find backpressure; avoid blind restarts |
| `failed_total` rising without retry rate rising | Non-recoverable HTTP/protocol errors | Status 400/401/403/429, rejected samples | Verify data loss and fix root cause |
| `dropped_total{reason=...}` rises after config rollout | Write relabel/sample age/unknown refs | Config diff, `reason` labels | Check intended vs unexpected drops |
| Sent rate > 0, low queue lag, remote query missing | Receiver/query pipeline or tenant | Ingest metrics, remote canary, query logs | Investigate receiver, do not tune sender |
| One HA replica lags, other healthy | AZ, token, queue, or egress issue | Compare per-instance metrics/Secrets | Fix failing replica; preserve redundancy |
| All remote destinations lag | Common failure: sender CPU/WAL or network | Process resources, DNS, WAL | Isolate shared dependency |
| Only one remote destination lags | Endpoint-specific auth/quota/backend | Queue `remote_name`/`url`, receiver | Avoid disrupting healthy destinations |
| Queue metrics vanish | Sender down, queue removed, scrape broken | `up`, config, expected inventory | Alert on missing sender/queue |
| TSDB disk full, heavy WAL replay | Local resource pressure | Disk/WAL/compaction/OS | Prioritize local data safety and capacity |
| Spikes after version rollout | Metrics/labels/protocol changed | Changelog, self-metrics, message type | Test backward compatibility |

This table is a **hypothesis map**, not automated diagnosis. For instance, HTTP 400 can also occur if a sender transmits timestamps outside the receiver's allowed window; inspect exact error codes and backend contracts.

### 13.1. Commonly Confused Error Classes

**HTTP 400:** Protobuf message config, label validation, timestamps too old/future, out-of-order samples, or receiver-specific policies. Retrying the identical payload usually does not fix it.

**HTTP 401/403:** Authentication/authorization; Prometheus secret rotation may update one replica slower than another. Never log bearer tokens or `Authorization` headers while debugging.

**HTTP 429:** Rate limiting, quotas, or backpressure. `retry_on_http_429` lives under `queue_config` and its semantics must be verified on your running version; enabling retries still fails if steady-state receiver capacity stays below input.

**HTTP 5xx/timeouts:** Usually recoverable, though not indefinitely. A retry period exceeding WAL retention creates unrecoverable replay loss risk.

**HTTP 2xx:** Request accepted by remote API, not proof that every metric is queryable. Verify receiver-side ingestion and canaries.

### 13.2. Self-Failure of the Monitoring System

If Prometheus A sends all self-metrics into the failing remote receiver itself, the remote dashboard can lose *both symptoms and alerts*. Recommended architecture:

~~~text
Prometheus A -----> failing remote backend
      |
      +-- /metrics --> Independent monitor --> Alertmanager in another failure domain

Prometheus B -----> failing remote backend
      |
      +-- /metrics --> Independent monitor
~~~

If the independent monitor also depends solely on that receiver for rules or notifications, it is not truly independent. Audit query, rule, and notification failure domains operationally.

## 14. Runbook: remote_write Lagging or Pending Data Growing

### Step 1 — Establish Timing, Scope, and Impact

Create an incident table:

~~~text
Incident start / last known healthy:
Prometheus version/mode: server / agent / vendor
Sender instance/cluster/replica/shard:
remote_write name and destination URL (no token):
Tenant/environment/receiver:
Scrape interval and sample volume:
T_queue, T_sent, L_queue:
Pending and enqueue retries:
Sent/retried/failed/dropped rates:
Current/desired/max shards:
Receiver HTTP status and auth errors:
WAL writer/watch segment state:
Local scrape/TSDB status:
Remote query canary freshness and completeness:
Data SLO/RPO/owner:
~~~

**Avoid logging credentials, personal data, or full high-cardinality labels.** Use remote name, non-sensitive endpoint hostname, timestamps, and correlation IDs.

### Step 2 — Verify Sender Still Scrapes and Writes Locally

On the **Prometheus sender**:

~~~promql
up{job="checkout"}
~~~

~~~promql
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))
~~~

~~~promql
prometheus_tsdb_head_series
~~~

Inspect Targets/SD, disk usage, WAL corruption/compaction errors, and CPU/memory. If the source produces no samples, `time() - T_sent` may grow from idleness; do not immediately blame the receiver.

### Step 3 — Read Queue Metrics Correctly per Endpoint

~~~promql
prometheus_remote_storage_queue_highest_timestamp_seconds
~~~

~~~promql
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_enqueue_retries_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_total[5m])
~~~

Filter by `remote_name`, `instance`, `url`, or actual labels. With multiple Prometheus replicas, inspect A and B separately; do not query through an HA-deduped endpoint and treat it as each sender's status.

### Step 4 — Classify Retries, Failures, and Drops

~~~promql
increase(prometheus_remote_storage_samples_failed_total[10m])
~~~

~~~promql
increase(prometheus_remote_storage_samples_retried_total[10m])
~~~

~~~promql
sum by(reason) (
  increase(prometheus_remote_storage_samples_dropped_total[10m])
)
~~~

- New failures: investigate HTTP status/payload/auth and assess permanent loss.
- Rising retries: check receiver/network/5xx/429 and backlog age.
- Rising drops: check `reason`, write relabeling, and sample age policies.
- Missing metrics: first confirm the queue actually exists and the sender is being scraped.

### Step 5 — Check Logs and Receiver, Not Just Sender

In Kubernetes, read-only examples:

~~~bash
kubectl -n monitoring get pods -o wide

kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c prometheus --since=30m \
  | grep -Ei 'remote|queue|wal|failed|retry'
~~~

Pod/container names are illustrative; pull actual names from your cluster. Never paste tokens or sensitive sample label payloads into tickets. Inspect receiver ingress, auth service, distributor/ingester health, quotas, network policy, DNS, and TLS.

**Do not** send synthetic `curl POST` remote_write payloads to production to "test", as that can pollute TSDB with junk series; rely on controlled input canaries.

### Step 6 — Compare Shard/Queue Capacity With Receiver Throughput

~~~promql
prometheus_remote_storage_shards
~~~

~~~promql
prometheus_remote_storage_shards_desired
~~~

~~~promql
prometheus_remote_storage_shards_max
~~~

~~~promql
prometheus_remote_storage_sent_batch_duration_seconds_count
~~~

If desired > max while the receiver still has CPU/quota headroom and the sender has RAM, test raising `max_shards` via change control. If the receiver is quota-limited or returning 401, fix the backend/identity first. Monitor memory and retry amplification while tuning.

### Step 7 — Choose Actions With Rollback

| Condition | Priority |
| --- | --- |
| Auth 401/403 | Fix Secret/tenant/scope, verify 2xx and sample queries |
| Receiver 503 | Restore service/quorum/ingest capacity, avoid sender restarts |
| Receiver 429 | Adjust quota and eligible sample rate; enable retry if policy permits |
| Network/TLS fail | Fix DNS/routes/CA trust/SAN/mTLS |
| High sender CPU | Reduce cardinality/churn, review concurrency and memory limits |
| Queue config mismatched to workload | Tune batch/shards/capacity with benchmarks |
| Disk/WAL nearly full | Prioritize TSDB safety and relieve pressure, never delete active files |
| Dropped via write relabel | Confirm intentional filter; fix source if misconfigured |
| Receiver HTTP 2xx but query missing | Debug receiver/tenant/query pipeline |

### Step 8 — Verify True Recovery

Criteria:

1. `T_queue - T_sent` shrinks, not merely pending flattening out.
2. `R_out > R_in` long enough to drain the backlog.
3. `enqueue_retries_total` stops climbing from full queues.
4. Failed/dropped counters do not grow outside policy.
5. WAL watcher does not keep falling behind the writer.
6. Receiver confirms ingestion under the right tenant and labels.
7. Remote query canary and business metrics show fresh timestamps.
8. Historical outage intervals are reconciled; record any RPO violation if data was lost.
9. Errors clear on both HA replicas and all required destinations.
10. Change record, owner, rollback path, and postmortem learnings are documented.

### Step 9 — Close Incident Based on SLOs

Returning HTTP 200 on the receiver is **not enough** to close an incident if the backlog lingers or remote queries still lack data. Close only when freshness/completeness meet SLO, permanent loss is quantified, and the system has margin for future bursts.

## 15. Multi-Destination, HA, Agent Mode, and Remote Write Protocol Monitoring

### 15.1. One Prometheus With Multiple remote_write Queues

Example:

~~~yaml
remote_write:
  - name: primary
    url: https://primary-receiver.example.internal/api/v1/push
    queue_config:
      capacity: 10000
      max_shards: 40
  - name: disaster-recovery
    url: https://dr-receiver.example.internal/api/v1/push
    queue_config:
      capacity: 10000
      max_shards: 20
~~~

Each destination has separate queue metrics and failure domains. A 401 on one destination does not mean the other is failing. Never add `samples_pending` across primary and DR as "one queue"; a single sender may hold **two copies of the same samples** bound for two receivers.

### 15.2. Two Prometheus HA Replicas Do Not Automatically Reduce Remote Egress

~~~text
Exporter target X -> Prometheus A -> Remote backend
                  -> Prometheus B -> Remote backend
~~~

Both A and B scrape and send; if an HA tracker is enabled on a backend like Mimir, the backend may **ingest only the elected replica**, yet both machines still incur scrape, WAL, and egress costs. If A lags while B stays healthy, global queries remain green. Alert on **lost redundancy on A** and monitor per-replica queues.

Healthy receiver metrics alone do not confirm both queues are healthy: HA dedup can hide a broken sender from business queries.

### 15.3. Choosing Group Labels Properly With Sharding + HA

With two shards, each having two replicas:

~~~text
shard-0: prom-0a + prom-0b
shard-1: prom-1a + prom-1b
~~~

This is **4 Prometheus instances**, one HA pair per shard. When a backend uses an HA tracker, each shard needs a distinct group ID so distinct target sets are not mistaken for replicas and valid data is not dropped. Remote write self-metrics on the independent monitor must preserve both `shard` and `replica` identity.

### 15.4. Prometheus Agent Mode Is Not Full Prometheus Server

Agent Mode is designed for collection and remote write, and **does not provide full local TSDB querying, recording rules, or alerting rules** like server mode. Do not write a runbook instructing engineers to "query local TSDB to reconcile history" on an Agent lacking that capability; use a remote backend or another monitor/Ruler.

Agent Mode also maintains a WAL and buffer, though lifecycle and retention semantics do not necessarily match Prometheus server's "2-hour WAL" guidance. Check Agent storage flags and version behavior before calculating RPO. Long network outages on Agent deployments require empirical testing rather than assuming everything backfills automatically.

### 15.5. Remote Write 1.0 and 2.0 Differ in Data Model

Current Prometheus configurations allow selecting:

~~~yaml
remote_write:
  - name: receiver-v2
    url: https://metrics.example.internal/api/v1/push
    protobuf_message: io.prometheus.write.v2.Request
~~~

**Verify the receiver supports Remote Write 2.0** before switching. Protocol v2 changes metadata, native histogram handling, and response semantics. Do not measure success using only float `samples_total` if workloads include histograms or exemplars. During migration, compare counters per sample type alongside receiver ingest metrics.

If the receiver only supports Remote Write 1.0, do not blindly switch message types: requests may be rejected as non-retryable errors.

### 15.6. How Cardinality and Series Churn Impact the Sender

Prometheus remote write caches `series ID -> labels`. An application exporting `order_id`, `trace_id`, or dynamic IP labels can spawn millions of new series even if samples/s barely rises. As a result:

- Series cache and memory grow, risking sender OOM.
- The WAL accumulates many series records, increasing watcher/replay CPU.
- Payloads and receiver indexing costs climb.
- Dashboard queries slow down; queue tuning only treats symptoms.
- Both HA replicas suffer double resource pressure.

Sustainable fix: **fix instrumentation**, use route templates, bound label cardinality, apply `metric_relabel_configs`/`write_relabel_configs` where warranted, enforce sample/label limits, and align with SLOs. Do not rely on `max_shards` to mask unbounded labels.

### 15.7. Separating Self-Monitor Source and Sink

To monitor remote_write across all senders:

~~~mermaid
flowchart LR
    PA["Prometheus A"] -->|"remote_write"| R["Receiver"]
    PB["Prometheus B"] -->|"remote_write"| R
    MON["Independent monitor"] -->|"scrape /metrics"| PA
    MON -->|"scrape /metrics"| PB
    MON -->|"probe/query"| R
    MON --> AM["Alertmanager / Paging"]
    R --> G["Grafana remote dashboards"]
~~~

If the independent monitor still needs receiver R to evaluate queries or alert, it is not independent in **failure domain**. In multi-zone architectures, use local recording/alerting on the monitor, a separate Alertmanager, or an external synthetic check against the receiver.

## 16. Controlled Labs to Verify remote_write

**Never inject faults into a production receiver, change TLS/tenant credentials, delete WAL files, or run fault injection without change approval.** The labs below assume a test environment with a rollback plan.

### Lab A — Set Up Self-Monitoring for Two Senders

1. Stand up two Prometheus instances A and B scraping the same test exporter, with separate storage.
2. Give each sender `remote_write.name=primary`.
3. Use an independent monitor scraping `/metrics` of A and B, preserving separate `instance` labels.
4. Build a dashboard for queue timestamp lag, pending, sent rate, failed/retried/dropped, and shards.
5. Verify healthy baseline: input flows, sent high-watermark tracks enqueued, and receiver query canary stays fresh.
6. Stop A in the lab and confirm the monitor reports A missing while B stays healthy.
7. Restore A, observe WAL/queue recovery, and verify query continuity.

**Pass criteria:** Do not rely on a global HA-deduped query to declare both senders healthy; detect degraded state when one replica drops.

### Lab B — Receiver 503 for 2–5 Minutes

1. In the lab, configure the receiver endpoint to return temporary recoverable HTTP 503 errors.
2. Run a test exporter with steady input (simple synthetic gauge/counter).
3. Watch `samples_retried_total`, `samples_pending`, `T_queue - T_sent`, and enqueue retries.
4. Restore the receiver and observe send throughput and shrinking queue lag.
5. Query the remote test metric before, during, and after the outage to verify historical coverage.
6. Measure `T_drain` and compare against `B / (R_out - R_in)`.

**Pass criteria:** Do not confuse retries with loss; prove receiver recovery and backlog delivery.

### Lab C — Receiver 401/403 or Wrong Tenant

1. Use a lab receiver requiring a test token and test tenant.
2. Switch to an invalid token **in the lab**.
3. Inspect response status codes and permanent failure counters.
4. Restore the valid token and confirm new samples return 2xx.
5. Reconcile timestamps during the bad-token window; samples may have been dropped.
6. Never pass tokens in CLI arguments or logs; use prepared Secret/file mechanisms.

**Pass criteria:** Show that 401/403 cannot be cured with `max_shards` and explain why fixing credentials does not auto-backfill lost samples.

### Lab D — Receiver Quota 429 and max_shards

1. Configure a lab receiver with an adjustable ingestion quota.
2. Drive input past the quota to trigger HTTP 429 responses.
3. Verify `retry_on_http_429` behavior on your running version.
4. Compare `shards_desired`, active `shards`, `shards_max`, and sender RAM.
5. Lower input or raise quota **in the lab** and observe backlog reduction.
6. If testing `max_shards`, confirm receiver headroom first and record before/after metrics.

**Pass criteria:** Identify the bottleneck with evidence instead of raising concurrency and amplifying 429s.

### Lab E — Pending Plateau While WAL Watcher Lags Behind

1. Create a slow test receiver so shard queues begin filling.
2. Watch pending climb and approach queue capacity.
3. Record enqueue retries, queue timestamp gap, and WAL writer vs watcher segments.
4. Increase receiver throughput and observe queue draining and watcher catching up.
5. Avoid leaving the receiver down long enough to trigger WAL truncation.
6. Verify the remote canary once the backlog returns to normal.

**Pass criteria:** Explain why a pending plateau **does not** mean "no remaining backlog".

### Lab F — Write Relabel/Drop and sample_age_limit

1. Emit a metric named `debug_lab_metric_total` from the test exporter.
2. Add `write_relabel_configs` dropping `debug_.*` on the lab remote destination.
3. Compare local queries (metric present) vs remote queries (metric absent).
4. Observe `samples_dropped_total{reason=...}` when emitted by your version.
5. In a separate lab run, test an appropriate `sample_age_limit` to see aged backlogged samples dropped.
6. Restore config and run `promtool check config` before reloading.

**Pass criteria:** Distinguish intentional policy drops from non-recoverable error drops.

### Lab G — Data Accepted, Yet Remote Queries Miss It

1. Use a lab receiver with separate ingester and query API components.
2. Continuously emit a synthetic timestamp metric with source/tenant labels.
3. Verify sender queue lag, sent rate, and receiver ingest counters.
4. Delay, cache, or temporarily break the query layer in the lab while keeping ingestion healthy.
5. Observe the sender reporting successful sends while the remote query canary goes stale/missing.
6. Restore querying and reconcile data availability.

**Pass criteria:** Separate **transport success** from **end-to-end remote query freshness**.

### Lab H — Recording/Alerting Rules and No Data

1. Create a rules file on the independent monitor containing `PrometheusRemoteWriteBehind`.
2. Validate with `promtool check rules` and inspect the Rules API.
3. Induce sender queue lag on a lab endpoint and observe alert Pending -> Firing past `for`.
4. Stop sender A and watch A's queue lag metric disappear.
5. Confirm `up{job="prometheus-self"}==0` or an inventory guard flags sender down.
6. Confirm Alertmanager receives notifications even while the lab remote receiver is down.

**Pass criteria:** Alerts fire reliably without converting No data to zero, and paging does not depend on the failing receiver.

## 17. Self-Check Questions and Answers

### Question 1 — What Does `up=1` Prove?

An exporter shows `up=1`, yet remote Grafana lacks fresh metrics. What is guaranteed true?

**Answer:** Prometheus scraped the exporter successfully on the last scrape. It **does not prove** remote_write sent the samples or that remote queries can see them.

### Question 2 — Is `samples_pending` the Entire WAL Backlog?

Does `prometheus_remote_storage_samples_pending=10,000` mean only 10,000 unsent samples remain?

**Answer:** No. That counts samples inside RAM shard queues; the WAL watcher may still have many unread records when queues fill up.

### Question 3 — Pending Reaches a Plateau

Pending stays flat at 500,000 samples for 30 minutes while queue timestamp lag keeps climbing. Has the backlog stopped growing?

**Answer:** No. The queue may have hit capacity and blocked the WAL reader; the backlog inside the WAL continues growing.

### Question 4 — Two Timestamp Gauges

What does `prometheus_remote_storage_queue_highest_timestamp_seconds` mean?

**Answer:** The high-watermark timestamp of samples **enqueued**, not the timestamp visible to remote queries.

### Question 5 — Highest Sent

What is `prometheus_remote_storage_queue_highest_sent_timestamp_seconds`?

**Answer:** The high-watermark timestamp of samples **successfully sent** by the queue manager's remote HTTP writer; it does not guarantee end-to-end remote query visibility.

### Question 6 — Queue Lag

Given `T_queue=10:25:00` and `T_sent=10:20:30`, what is the queue timestamp lag?

**Answer:** 4 minutes 30 seconds = **270 seconds**.

### Question 7 — Wall Age on an Idle Workload

Both enqueued and sent timestamps stopped at 09:00 and it is now 10:00 because the workload emitted no new samples. Does `time()-T_sent=3600` prove the receiver is down?

**Answer:** No. Queue timestamp lag is 0; rising wall age can simply reflect idle input. Check local appends and source activity.

### Question 8 — Zero Timestamps

A queue just initialized and highest sent is 0. Is alerting on high lag using `time()-0` safe?

**Answer:** No. Uninitialized gauges yield nonsensical ages; guard for non-zero values and verify queue presence/activity.

### Question 9 — Do Retries Mean Sample Loss?

The receiver returned 503 once and accepted the batch on retry. `samples_retried_total` increased—does that mean samples were definitely lost?

**Answer:** No. Everything may have been ingested eventually; use failed/dropped counters, WAL progress, and remote reconciliation to judge loss.

### Question 10 — Failed vs Retried

Which metric typically reflects samples unsent due to **non-recoverable errors**?

**Answer:** `prometheus_remote_storage_samples_failed_total`, per queue manager semantics; examine exact errors and receiver versions.

### Question 11 — Dropped by Reason

`samples_dropped_total{reason=...}` rises after adding `write_relabel_configs` to drop debug metrics. Is this unexpected data loss?

**Answer:** Not necessarily. It can be intentional filtering; inspect `reason` and policy before paging.

### Question 12 — Sample-Age Limit

`queue_config.sample_age_limit: 30m` is configured and the receiver goes down for 45 minutes. Will every sample from that window automatically be sent after recovery?

**Answer:** Unlikely; samples older than the configured limit may be dropped as the queue processes them.

### Question 13 — Default 429 Behavior

In the referenced Prometheus configuration, what is the default for `retry_on_http_429`?

**Answer:** Current documentation specifies **false** under `queue_config`. Verify your exact version; 429s can become non-recoverable failures unless retries are enabled.

### Question 14 — HTTP 401

The receiver returns 401 for all batches. Should you raise `max_shards` to retry harder?

**Answer:** No. Fix authentication/secret/token/tenant. Adding shards only sends more unauthorized requests.

### Question 15 — HTTP 503

The receiver returns 503, sent throughput drops near 0, and pending rises. What should be investigated first?

**Answer:** Receiver health, quorum, CPU, ingress/network, and WAL backpressure—not reflexive sender restarts.

### Question 16 — HTTP 400 Payload

After switching `protobuf_message` to Remote Write 2.0, a v1-only receiver returns 400. Should you enable unlimited retries?

**Answer:** No. Align protocol and backend support; retrying an incompatible payload will not fix the error.

### Question 17 — Desired Shards > Max

`shards_desired=80`, `shards_max=50`. Can you immediately conclude raising `max_shards` is beneficial?

**Answer:** No. Verify receiver headroom, sender RAM/CPU, request latency, and quotas. If the receiver is saturated, more shards can make things worse.

### Question 18 — RAM Capacity

Does raising `capacity` from 10,000 to 100,000 extend WAL replay retention indefinitely?

**Answer:** No. It increases RAM buffering per shard with OOM risk, without changing WAL lifecycle limits.

### Question 19 — Batch Size

Do larger batches always reduce latency to the receiver?

**Answer:** No. They can lower per-sample overhead, yet raise per-request duration, retry payload size, and risk exceeding receiver payload limits.

### Question 20 — Max Samples per Send

Is `max_samples_per_send=2000` a byte limit per request?

**Answer:** No. It is a sample count configured for the queue, not bytes; labels and histograms alter request byte size.

### Question 21 — Retry Backoff

With transient receiver errors, what does raising `max_backoff` do?

**Answer:** Increases the maximum wait between retries, easing receiver pressure while potentially lengthening catch-up time. Balance against WAL/RPO and receiver recovery.

### Question 22 — 15-Day WAL Retention

Local Prometheus TSDB keeps 15 days of data. Will the remote sender automatically resend 15 days after a long outage?

**Answer:** No. The remote WAL reader has limits; once WAL segments are truncated, local blocks are not re-read automatically like a backfill job.

### Question 23 — ~2-Hour Limit

The remote write tuning guide warns of receiver outages exceeding roughly 2 hours. Does a sample **definitely** disappear at exactly 120 minutes?

**Answer:** No. That is a risk boundary stemming from Prometheus server WAL checkpoint/truncation mechanics, not an exact timer or guarantee across all Agent builds and versions.

### Question 24 — Catch-Up Math

Receiver is down for 20 minutes, input is 8,000/s, and recovery throughput is 12,000/s. Ideally, how long does draining the backlog take?

**Answer:** B = 9.6 million samples; excess throughput = 4,000/s; **40 minutes**.

### Question 25 — Insufficient Throughput

Input is 20,000/s, receiver accepts only 16,000/s. How much does the backlog grow after 30 minutes?

**Answer:** (20,000 - 16,000) × 1,800 = **7.2 million samples**.

### Question 26 — Zero Backlog, Missing Remote Queries

Queue timestamp gap ≈ 0, sent rate > 0, yet the remote canary is stale. Where should you suspect an issue?

**Answer:** Receiver ingest/tenant/ring, query frontend/cache, or the canary source metric itself—not solely the sender queue.

### Question 27 — Two Remote Destinations

A Prometheus sends to primary and DR; primary lags 600s while DR is at 0s. Should you run `sum(lag)` as "cluster-wide remote write lag"?

**Answer:** No. Track lag per destination and sender; summing time lags has no useful operational meaning.

### Question 28 — HA Dedup Hiding Failures

The backend elects healthy replica B while A lags 30 minutes on `remote_write`. Why alert on A?

**Answer:** The HA pair has lost redundancy; if B subsequently fails, data loss risk spikes. Complete query results from B do not prove A is healthy.

### Question 29 — External Labels

Prometheus A sets `external_labels.replica=a`. Why might local self-metrics lack `replica=a`?

**Answer:** External labels apply to outbound integrations and are not automatically written into all local TSDB series. Independent monitors need explicit source labels.

### Question 30 — WAL Segment Difference

Does `prometheus_tsdb_wal_segment_current - prometheus_wal_watcher_current_segment` = 10 mean 10 MB or 10,000 samples of backlog?

**Answer:** No. It is a coarse **segment index** delta requiring proper label matching, not an exact byte or sample count.

### Question 31 — Native Histograms

`samples_total` increases steadily. Does that guarantee native histograms and exemplars are also delivered?

**Answer:** No. Those types have separate counters and protocol requirements; verify histogram/exemplar metrics and receiver support.

### Question 32 — High Cardinality

Adding an `order_id` label increases series churn, sender RAM, and queue lag. Is raising `max_shards` a durable fix?

**Answer:** No. Fix instrumentation/label cardinality at the source and optimize scrape/remote filtering against SLOs.

### Question 33 — Missing Sender Monitoring

Sender A dies and all `prometheus_remote_storage_*` series for A disappear. Will an alert checking only `lag > 120s` keep firing?

**Answer:** Possibly not, because the input vector is empty. Pair with `up==0`, expected inventory, or no-data alerts on an independent monitor.

### Question 34 — Canaries

`vector(1)` succeeds on the remote query API. Does that prove the receiver has all samples from Prometheus A?

**Answer:** No. That query reads no time series; use a canary time series flowing through the actual sender, receiver, and tenant.

### Question 35 — Agent Mode

A Prometheus Agent shows remote_write lag. Should you query full local TSDB and evaluate local alerting rules on the Agent as on a server?

**Answer:** No. Agent Mode differs in querying and rules capabilities from Prometheus server; use the remote backend/independent monitor and verify Agent WAL semantics by version.

### Question 36 — Closing an Incident

The receiver just returned HTTP 2xx, yet queue lag is still 30 minutes and the receiver query canary remains old. Has freshness SLO recovered?

**Answer:** Not yet. Wait for backlog drain, verify end-to-end remote queries, and reconcile permanent loss / RPO.

## 18. remote_write Self-Monitoring Acceptance Checklist

### Sources and Data Path

- [ ] Identify exact Prometheus server/Agent version, scrape interval, workload, and remote endpoints.
- [ ] Maintain an architecture diagram: scrape -> TSDB/WAL -> WAL watcher -> shard queues -> remote HTTP -> receiver -> query.
- [ ] Know which data types are sent: float samples, native histograms, exemplars, and metadata if used.
- [ ] Track local append/scrape volume to separate missing input from a stalled sender.
- [ ] Never treat `up=1` as proof of successful `remote_write`.
- [ ] Never treat remote HTTP 2xx as proof that samples are queryable.
- [ ] Run a canary traversing the true sender, tenant, and receiver to verify freshness.
- [ ] Maintain expected inventory for senders/endpoints/clusters; no-data must not silently turn into 0.

### Queue, WAL, and Lag

- [ ] Read `prometheus_remote_storage_samples_pending` accurately as **RAM queues**, not full WAL backlog.
- [ ] Monitor `queue_highest_timestamp_seconds` and `queue_highest_sent_timestamp_seconds` on the same queue.
- [ ] Use queue timestamp gap rather than `time()-highest_sent` alone so idle sources do not look congested.
- [ ] Guard/handle gauges equal to 0 on newly initialized queues.
- [ ] Understand high-watermarks do not prove every historical sample arrived intact.
- [ ] Track enqueue retries when queues fill up.
- [ ] Track WAL watcher segment and TSDB WAL segment with verified labels/versions.
- [ ] Never convert segment differences directly into exact bytes or samples.
- [ ] Recognize pending can plateau while WAL backlog continues growing.
- [ ] Configure early alerts ahead of WAL truncation risk zones.
- [ ] Never assume long local TSDB retention implies automatic remote backfill.

### Success, Retry, Failed, and Dropped

- [ ] Monitor sent rate, retried rate, failed rate, and dropped rate separately.
- [ ] Know retries can succeed without permanent loss.
- [ ] Know failed counters reflect non-recoverable errors per implementation.
- [ ] Break down drops by `reason` and write-relabel policy.
- [ ] Do not page critical for intentional policy drops without baselining reasons.
- [ ] Handle 400, 401/403, 429, 5xx, and timeouts appropriately.
- [ ] Prevent secrets/tokens from leaking into labels, logs, or dashboard URLs.
- [ ] Check histogram/exemplar counters when used, not just float samples.
- [ ] Verify receiver protobuf v1/v2 support before changing message types.
- [ ] Reconcile lost data windows and RPO whenever permanent fails/drops occur.

### Queue Tuning and Capacity

- [ ] Size `queue_config.capacity` and `max_samples_per_send` from benchmarks and RAM budgets.
- [ ] Inspect `shards_desired`, `shards`, and `shards_max` per endpoint.
- [ ] Never increase `max_shards` blindly while the receiver is saturated or quota-limited.
- [ ] Track batch duration, sender CPU, memory, network, and WAL disk.
- [ ] Remember RAM scales with `shards × (capacity + max_samples_per_send)` plus caches.
- [ ] Know `retry_on_http_429` and `sample_age_limit` live under `queue_config` in reference setups.
- [ ] Recognize `sample_age_limit` can discard old samples during prolonged backlogs.
- [ ] Ensure post-recovery headroom (`R_out > R_in`) so backlogs can drain.
- [ ] Use compressed bytes metrics for egress sizing instead of fixed bytes-per-sample guesses.
- [ ] Never use queue capacity to compensate for insufficient steady-state receiver throughput.
- [ ] Avoid reflexive restarts, reloads, or WAL deletion when the receiver is the bottleneck.

### HA, Receiver, Query, and Alerting

- [ ] Keep per-`instance,remote_name,url` panels and alerts so broken HA replicas are never masked.
- [ ] Monitor every remote destination independently, especially primary vs DR.
- [ ] With Mimir HA trackers, understand elected replica and receiver-side dedup semantics.
- [ ] With sharding + HA, verify distinct HA group IDs and labels per shard.
- [ ] In Agent Mode, evaluate rules/queries externally rather than assuming server-style local TSDB.
- [ ] Run an independent monitor scraping `/metrics` on A and B with an alert path independent of the failing remote backend.
- [ ] Alert on queue lag, permanent failures, unexpected drops, and desired shards saturation.
- [ ] Alert on missing senders/queues, `up==0`, expected inventory, and no-data.
- [ ] Alert on stale/missing remote canaries or run independent query probes.
- [ ] Prevent Grafana from zero-filling No data to 0 when source metrics vanish.
- [ ] Verify query canaries prove fresh tenant data, not just `vector(1)`.
- [ ] Assign clear ownership for receiver quotas, ingest/reject metrics, and query frontend/storage health.
- [ ] Test receiver 503, 401, 429, full queues, and stale queries in an authorized lab.
- [ ] Maintain runbooks covering error triage, rollbacks, and incident closure criteria.
- [ ] Keep a backend-supported backfill plan ready if WAL replay limits are exceeded.
- [ ] Confirm recovery via shrinking lag, sufficient drain throughput, remote query freshness, and completeness.
- [ ] Document scrape gaps, transport lag, permanent loss, and SLO impacts in incident reports.

**Summary:** Effective `remote_write` monitoring combines **queue timestamp gap, WAL watcher progress, pending, sent/retried/failed/dropped counters, shards, and receiver query freshness**. `samples_pending` is not the entire backlog, `time() - highest_sent` is not pure lag during idle periods, retries do not equal loss, and HTTP 2xx does not guarantee complete queryability. During receiver incidents, restore ingestion and confirm catch-up before raising memory or shard counts. Above all, in HA setups observe **every sender and every remote endpoint individually**, never letting one healthy replica hide another's failure.

## 19. References

- [Prometheus — Remote write tuning: WAL -> queues, shards, capacity, memory, and replay limits](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Configuration: remote_write, queue_config, retry_on_http_429, sample_age_limit](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Storage: local TSDB, WAL, remote write receiver](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/remote_write_spec/)
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/remote_write_spec_2_0/)
- [Prometheus — Agent Mode and differences from server](https://prometheus.io/docs/prometheus/latest/feature_flags/)
- [Prometheus — PromQL functions: rate, increase, max_over_time, absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — PromQL operators: vector matching, comparisons, and set operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — HTTP API, Runtime Config, and query endpoints](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — promtool check config/rules](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus project source — remote queue manager metrics](https://github.com/prometheus/prometheus/blob/main/storage/remote/queue_manager.go)
- [Prometheus project source — remote write storage metrics and WAL watcher](https://github.com/prometheus/prometheus/blob/main/storage/remote/write.go)
- [Prometheus Mixin — alerts for RemoteWriteBehind and DesiredShards](https://github.com/prometheus/prometheus/blob/main/documentation/prometheus-mixin/alerts.libsonnet)
- [Prometheus — Internal architecture, remote write queue managers](https://github.com/prometheus/prometheus/blob/main/documentation/internal_architecture.md)
- [Grafana Labs — How to troubleshoot remote write issues in Prometheus](https://grafana.com/blog/how-to-troubleshoot-remote-write-issues-in-prometheus/)
- [Grafana Mimir — Configure high-availability deduplication](https://grafana.com/docs/mimir/latest/configure/configure-high-availability-deduplication/)
- [Kubernetes — Secrets and identity for Kubernetes applications](https://kubernetes.io/docs/concepts/configuration/secret/)
