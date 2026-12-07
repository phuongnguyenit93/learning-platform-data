# Tuning Shard Count, Batch Size, and Queue Capacity

## 1. Scenario: Prometheus Scrapes Normally, Yet Data in Remote Storage Lags by 20 Minutes

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus scrapes metrics, organizes labels and time series, stores them in TSDB, runs PromQL and recording/alerting rules, and can **`remote_write`** data to another storage system for centralized querying or long-term retention. A system can still return `up=1` and Grafana querying **local Prometheus** works fine, while dashboards using the **remote backend** show delayed or missing data.

The remote-write outbound path has its own queueing and concurrency controls. Key decisions include:

- **`min_shards` / `max_shards`**: minimum and maximum concurrent sending workers.
- **`max_samples_per_send`**: maximum samples in a single HTTP request/batch.
- **`capacity`**: buffered samples **per shard** before WAL reading blocks.
- **`batch_send_deadline`**: when to send even if a batch is not yet full.
- **`min_backoff` / `max_backoff`**, `remote_timeout`, and `retry_on_http_429`: how to wait and handle errors when the receiver is slow or failing.

This is a **data-flow control system**. Maxing out every knob is not optimal: too many shards overload the receiver, huge batches exceed request limits, huge capacity consumes RAM and slows resharding, and overly low backoff triggers retry storms.

### Learning Objectives

1. Explain the data path WAL → queue shards → HTTP remote write receiver.
2. Distinguish **ingest rate**, **send throughput**, **pending**, **WAL lag**, and **data accepted by remote**.
3. Calculate an initial shard count from throughput, request latency, and a safety margin.
4. Choose batch size based on throughput, payload bytes, and receiver limits, not sample count alone.
5. Choose `capacity` around the recommended **3–10× batch size** without confusing it with WAL disk retention.
6. Read self-metrics to detect backlogs, retries, drops, non-recoverable failures, and saturation.
7. Tune one variable at a time with benchmarks, rollback, security, and data SLOs.
8. Understand WAL/lag limits, Remote Write 1.0/2.0 specifics, and native histograms by version.

## 2. Remote Write Architecture: Local Ingest Does Not Mean Remote Received

```mermaid
flowchart LR
    A["Application / Exporter"] --> B["Prometheus scrape<br/>metric relabeling"]
    B --> C["Local TSDB + WAL"]
    C --> D["WAL watcher / reader"]
    D --> E["Series cache + write relabeling"]
    E --> F["Per-destination queue manager"]
    F --> S1["Shard 1<br/>buffer + batch"]
    F --> S2["Shard 2<br/>buffer + batch"]
    F --> SN["Shard N<br/>buffer + batch"]
    S1 --> H["HTTP Remote Write"]
    S2 --> H
    SN --> H
    H --> R["Receiver / remote backend"]
    R --> Q["Long-term storage / query"]
```

This is a **logical diagram**. Handling of series metadata, native histograms, exemplars, and how WAL records flow through the watcher can differ by Prometheus version.

### Three States to Distinguish

| Signal | Shows | Does Not Prove |
| --- | --- | --- |
| Local ingest succeeded | Prometheus appended samples to TSDB/WAL | Receiver received them |
| Local `/api/v1/query` returns series | Local query engine found samples | Data exists in remote backend |
| Remote send succeeded | Sender got a protocol acceptance response | Data is immediately queryable on every frontend/replica |

**Do not use `up{job="api"}=1` on local Prometheus as the sole healthcheck for remote write.** Monitor queue lag and verify **remote query/read-after-write** per backend SLOs.

## 3. Each Remote Write Destination Has Its Own Queue Manager

A single Prometheus can configure multiple destinations:

```yaml
remote_write:
  - name: metrics-primary
    url: https://rw-primary.example.invalid/api/v1/push
  - name: metrics-disaster-recovery
    url: https://rw-dr.example.invalid/api/v1/push
```

These URLs are **documentation placeholders only**; replace them with approved, authenticated endpoints. Each destination has its own queue/shards, metrics, and network/receiver behavior.

### Implications

- One destination can be healthy while another is slow or failing.
- Total RAM can grow with the **number of remote write destinations**, not just shards of one queue.
- A change to `metrics-primary` does not automatically tune `metrics-disaster-recovery`.
- When comparing metrics, keep `remote_name`/`url` or version-specific labels to distinguish destinations. Never `sum` all destinations and hide a failing side.
- When using two remote backends for HA/DR, define **separate data objectives and failure responses**.

**Remote write is not a two-system transactional sync mechanism.** One destination may acknowledge a batch before another.

## 4. Queues Live in RAM; the WAL Is the Durable Layer

Per Prometheus docs, each destination reads records from the **WAL**, places samples into **in-memory queues** owned by shards, and sends them as HTTP requests. When a shard queue fills up, reading from the WAL into the shards can block, causing outbound delivery to fall behind ingest.

```text
WAL on disk (durability, bounded by retention/truncation)
   -> in-memory queue per shard (capacity)
      -> HTTP batch (max_samples_per_send)
         -> remote receiver
```

**Three concepts that must not be conflated:**

1. `capacity` counts **sample slots per shard** in **RAM**.
2. `max_samples_per_send` counts samples **per HTTP batch**.
3. The WAL stores data/records on **disk**, with its own checkpoint/truncation cycle.

Increasing `capacity` **does not extend WAL retention**, nor does it create an **infinitely durable queue**. If the receiver stays down too long, unsent data can be lost when the WAL truncates.

### Prolonged-Outage Data Loss Warning

Prometheus's remote write tuning docs warn that when a receiver is unavailable for **longer than about 2 hours**, the WAL may be truncated and unsent samples lost from the remote write path. This is an **operational risk requiring proactive monitoring**, not an SLA guaranteeing “loss occurs at exactly 2h00” across every version or Agent mode. Never raise batches/shards to solve a multi-hour receiver outage.

## 5. `queue_config` Parameters Verified Against Current Docs

| Field | Current Prometheus Default | Meaning |
| --- | ---: | --- |
| `min_shards` | `1` | Minimum shards; also initial count on queue startup |
| `max_shards` | `50` | Ceiling on concurrent request sending |
| `capacity` | `10000` | Sample slots **per shard** in RAM |
| `max_samples_per_send` | `2000` | Maximum samples in one batch |
| `batch_send_deadline` | `5s` | Max wait to send an unfilled batch, excluding subsequent retries |
| `min_backoff` | `30ms` | Initial retry delay for retryable errors |
| `max_backoff` | `5s` | Cap on exponential retry delay |
| `retry_on_http_429` | `false` | Retry when receiver returns HTTP 429? |
| `sample_age_limit` | `0s` | `0s` disables age-based sample dropping by this setting |

Plus one parameter at the `remote_write` level (not inside `queue_config`):

```yaml
remote_timeout: 30s
```

This is the default timeout for a remote write HTTP request per current docs. **Do not move `remote_timeout` inside `queue_config`**: that violates the YAML schema.

**Version note:** Before applying, check the [configuration reference for your exact Prometheus version](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) and run `promtool check config`. Supported fields and defaults can change.

## 6. Starting Example YAML: Intentionally Keeping Defaults

```yaml
# Illustrative prometheus.yml excerpt, NOT a complete deployment.
remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    remote_timeout: 30s
    # Example auth via mounted secret file:
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    queue_config:
      min_shards: 1
      max_shards: 50
      capacity: 10000
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
      retry_on_http_429: false
      sample_age_limit: 0s
```

**This is an illustrative configuration**, without real endpoints/tokens, and does not assume every remote backend uses the same protocol or URL path. Changes require approval and checking secret file permissions.

### Why Does This Example Intentionally Keep Defaults?

- Prometheus defaults work well for most receivers.
- Tuning makes sense only with **evidence** of pending/lag, errors, throttling, or memory pressure.
- Without measuring workload, raising `max_shards` to 500 can cause receiver overload, retry storms, and Prometheus OOM.

**Good decision order:** measure → identify bottleneck → form hypothesis → change **one** parameter or correlated pair → re-measure.

## 7. `min_shards` and `max_shards`: Concurrency, Not Target Count

Prometheus estimates required shards from ingest rate, pending backlog, and batch send duration. It **autoscales** between `min_shards` and `max_shards`.

- `min_shards`: floor; raising it can reduce warm-up lag when you know the receiver requires high concurrency.
- `max_shards`: ceiling; raising it helps only if backend and network **still have headroom** for more concurrent requests.
- Active shard count fluctuates in between and should not be assumed constant at `max_shards`.

### An Incorrect Rule of Thumb

```text
500 scrape targets => must set max_shards=500  # WRONG
```

Shards are workers sending **HTTP batches** to **one remote destination**, not workers scraping targets. Target count, series count, and label cardinality affect input throughput, not directly the optimal concurrency.

### What Can Raising Shards Too High Cause?

1. Higher HTTP request concurrency at the receiver, stressing CPU and rate limits.
2. Higher queue and buffer RAM inside Prometheus.
3. Higher connection/concurrency pressure on load balancers, TLS proxies, and network.
4. More `429`/`503` errors when the receiver runs out of capacity.
5. Longer/more complex resharding and risk of queues filling.

**Rule:** if `shards` hits `max_shards` while lag rises **and the receiver has headroom**, consider stepping up the cap. If `429`/`5xx` rise, **do not raise** the cap blindly.

## 8. Approximate Formula to Estimate Shard Demand

Suppose in a benchmark:

- `R`: outbound samples/second (**after write relabeling**) to one destination.
- `B`: average samples **per successful request**.
- `L`: time one request/batch occupies a sender shard (seconds), including actual network/backend time.
- `F`: safety margin, e.g., `1.2–1.5` chosen by the team for bursts/latency variance.

Approximate throughput per shard with full batches:

\[
\mu_{\mathrm{shard}}\approx \frac{B}{L}\quad\mathrm{samples/s}.
\]

Initial **rough estimate** of minimum shards needed:

\[
S_{\mathrm{needed}}\approx
\left\lceil \frac{R}{B/L}\times F\right\rceil.
\]

**This is not Prometheus's internal autoscaler formula.** It ignores partial batches, resharding, retries, rate limits, histograms, per-series ordering, and queue scheduling.

### Example

```text
R        = 60,000 samples/s
B        = 2,000 samples/request
L        = 0.20s/request
F        = 1.5
mu/shard = 2,000 / 0.20 = 10,000 samples/s
S        = ceil(60,000 / 10,000 × 1.5) = 9 shards
```

To leave room for bursts if the receiver permits, `max_shards` should be at least **above expected active shards**. Never conclude exact values like 9 or 50 without measuring CPU/RAM/receiver concurrency.

## 9. Check Receiver Limits Before Increasing Shards

The sender is only half the pipeline. The receiver may enforce limits on:

| Receiver Limit | Symptom | Priority Adjustment |
| --- | --- | --- |
| Max concurrent requests | `429`, growing queue length, latency rising with shards | Cap shards, request more capacity, backoff |
| Per-tenant ingest samples/s | `429` or tenant throttling | Check quota, cut cardinality, raise quota via process |
| Max payload bytes/request | `413 Payload Too Large` | Lower `max_samples_per_send` or label/histogram payload |
| Request timeouts | `504`/`503`/network timeouts | Investigate backend/network, pick balanced batch/shards |
| Per-series ordering/out-of-order rules | Non-retryable errors | Fix timestamps, HA/replica labels, compatibility |
| Backend disk/compaction pressure | 5xx and rising ingest latency | Scale/optimize receiver instead of raising shards |

### A Simple Throughput Ceiling

If the receiver accepts at most `R_backend=40,000 samples/s` while the sender continuously ingests `R=60,000 samples/s`:

\[
\Delta R = R-R_{\mathrm{backend}}=20000\ \mathrm{samples/s}
\]

the backlog grows by **roughly 20,000 samples every second**, even if `max_shards` is raised to 200. Large `capacity` only **delays** blocking; it **never solves** chronic under-capacity.

**What to do right:** expand backend quotas/scale, drop non-essential telemetry before remote write, or change sharding/tenancy design while defining acceptable data-loss behavior.

## 10. `max_samples_per_send`: Batch Size by Samples

`max_samples_per_send` limits how many samples pack into one outbound request. Raising batch size can:

- Cut HTTP requests/second and header/TLS/protobuf overhead.
- Improve throughput when the receiver handles larger batches efficiently.
- Increase payload size, RAM buffers, encode/decode time, and tail latency.
- Trigger `413` or timeouts if receivers/proxies enforce body limits.

### Conceptual Comparison

With `R=60,000 samples/s` assuming **every batch is full**:

| Batch Size | Estimated Requests/s Across Destination | Tradeoff |
| --- | ---: | --- |
| 500 | 120 | Many requests, small payloads |
| 1,000 | 60 | Middle ground |
| 2,000 | 30 | Reference default |
| 4,000 | 15 | Fewer requests, larger payloads |
| 8,000 | 7.5 | Even larger payloads; requires receiver benchmarking |

This assumes **full batches and zero retries**. In reality, partial batches, retries, exemplars/histograms, and receiver limits push requests/s higher.

### Size Batches by Payload Bytes Too

`2,000 float samples` with short labels are far lighter than `2,000 native histogram samples` carrying many buckets/metadata. A “2,000 samples” setting **does not fix HTTP body size**. Measure actual bytes/request and verify reverse proxy `client_max_body_size`/backend request limits.

## 11. `batch_send_deadline`: Latency at Low Throughput

A shard sends when a batch fills or when the deadline expires, even if **fewer than `max_samples_per_send`** accumulated.

For example, a shard receiving only 100 samples/s:

```text
max_samples_per_send = 2000
batch_send_deadline  = 5s

After 5 seconds (~500 samples collected), the shard can flush a partial batch.
```

If the deadline is set to 30s to cut requests, a batch might still hit 2,000 samples at 20s and flush before 30s. **The deadline is a max wait to flush partial batches, not a fixed “send once every 30s” timer.**

### Tradeoffs

| Adjustment | Potential Benefit | Risk |
| --- | --- | --- |
| `5s → 1s` | Remote samples may arrive sooner at low load | More partial requests and overhead |
| `5s → 10s` | Fuller batches, fewer requests | Remote queries may lag more |
| Raise `max_samples_per_send` while keeping deadline 5s | Does not yield bigger batches at low load | Little benefit and higher memory footprint |

**Total delay** also includes scrape interval, WAL reader, queue backlog, network, retries, receiver ingestion, and query visibility. Never report “end-to-end freshness ≤ `batch_send_deadline`.”

## 12. `capacity`: Sample Slots per Shard

`capacity=10000` means **each shard** holds up to ~10,000 waiting samples in its in-memory queue (besides batches being prepared/sent). Across `S` shards:

\[
Q_{\mathrm{slots}}\approx S\times capacity.
\]

Example `S=16`, `capacity=10000`:

```text
16 × 10,000 = 160,000 buffered sample slots
```

A rough division at `R=60,000 samples/s`:

\[
\mathrm{buffer\ time}\approx160000/60000\approx2.67s.
\]

**Do not interpret 2.67 seconds as “guaranteed to survive a 2.67s disconnect.”** Data distributes unevenly across shards, and batches plus WAL reader have their own behavior; when one shard fills, **the entire WAL read across shards** can block. The WAL on disk holds the remaining unsent backlog.

### Capacity-to-Batch Ratio Guideline

Prometheus recommends `capacity` around **3–10× `max_samples_per_send`**. With a 2,000 batch:

```text
3 × 2,000 = 6,000
5 × 2,000 = 10,000   # default
10× 2,000 = 20,000
```

This rule is a **guideline**, not hard validation. Raising capacity far past 10× rarely helps and can delay resharding.

## 13. Raising Capacity Does Not Fix Extended Receiver Downtime

Suppose a receiver goes down for 5 minutes at `60,000 samples/s`:

\[
60000\times300=18\,000\,000\ \mathrm{unsent\ samples}.
\]

With `16×10000=160000` slots, RAM queues hold only a **tiny fraction** of incoming samples. Unread records stay in the WAL while still retained. **You cannot raise `capacity` from 10,000 to a million and call it a 5-minute durable buffer**: memory balloons and WAL truncation risk remains.

### Calculating Catch-Up Time After Receiver Recovers

If sender/backend can ship `R_send=90,000 samples/s` while ingest stays `R_in=60,000 samples/s`:

\[
R_{\mathrm{net\ drain}}=90000-60000=30000\ \mathrm{samples/s}.
\]

To drain an 18-million-sample backlog (ignoring other constraints):

\[
t_{\mathrm{catchup}}\approx18000000/30000=600s=10\ \mathrm{minutes}.
\]

If `R_send≤R_in`, the backlog **cannot shrink sustainably**, no matter how many shards the sender has. Adding shards helps only if backend and network still have headroom.

## 14. Remote Write Memory: More Than Just Queue Elements

Prometheus keeps a series ID → labels mapping for series appearing in the WAL to construct requests, along with queues/batches and other runtime structures.

The remote write tuning docs note many deployments observe roughly a **25% RAM increase** when enabling remote write, though **that is not a guarantee** because it depends on series count/churn and topology.

A qualitative model:

\[
M_{\mathrm{remote}}\propto
M_{\mathrm{series\ cache}}+
S\times(capacity+maxSamplesPerSend)\times b_{\mathrm{inmem}}+
M_{\mathrm{overhead}}.
\]

Here `b_inmem` is in-memory bytes/sample, **not** the 1–2 B/sample compressed size of TSDB blocks. It includes object/queue representations, label references, and implementation-specific runtime overhead.

### Total Slot Examples

| Max Shards | Capacity | Batch | Relative Slots ≈ `S×(capacity+batch)` |
| ---: | ---: | ---: | ---: |
| 8 | 10,000 | 2,000 | 96,000 |
| 16 | 10,000 | 2,000 | 192,000 |
| 32 | 10,000 | 2,000 | 384,000 |
| 32 | 20,000 | 4,000 | 768,000 |

These are **reference slot counts, not exact byte footprints**. Never multiply “192,000 slots × 2 TSDB bytes” to estimate RAM; label/cache costs can be much larger.

**Safe tuning:** when raising batch/capacity, review `max_shards` alongside them in capacity planning, and monitor `process_resident_memory_bytes`/container memory/OOMs and series churn.

## 15. Resharding Is Not Free: Avoid Churn-Inducing Configs

Prometheus automatically scales shards with throughput and backlog. Resharding can require **draining active queues and rebuilding shard distributions**, impacting memory and latency.

If `capacity` is too high:

- Many buffered samples must drain before resharding completes.
- A slow backend prolongs draining.
- Raising shard count does not instantly deliver expected throughput.

If `max_shards` is too high:

- Short backlog bursts can spin up many HTTP workers, spiking load on the receiver.
- The system can oscillate between scaling up and throttling.

If `min_shards` is too high:

- Holds extra goroutines/requests/queues even at low traffic.
- Subjects the receiver to unnecessary concurrency right after Prometheus restarts.

**Start from defaults as a baseline; raise `min_shards` only when startup lag is proven and receiver capacity suffices.**

## 16. Backoff and Retries: Tune Properly to Avoid Request Storms

Fields:

```yaml
queue_config:
  min_backoff: 30ms
  max_backoff: 5s
```

When encountering errors considered **retryable** by sender/protocol, Prometheus applies exponential backoff between attempts up to the `max_backoff` ceiling.

Illustrative progression:

```text
30ms -> 60ms -> 120ms -> 240ms -> 480ms
-> 960ms -> 1.92s -> 3.84s -> capped ~5s
```

Actual intervals may vary with jitter/version and sender logic; this is a **behavioral illustration**, not an exact retry trace.

### Choosing Backoff by Incident Type

| Incident | What to Check | Appropriate Tuning |
| --- | --- | --- |
| Transient packet loss/timeout | Short errors, retries succeed | Defaults usually suffice |
| `503` backend overload | Backend CPU/IO/rate limits | Longer backoff, lower concurrency |
| `429` tenant quota | Quota/throttles, `Retry-After` if returned | Enable 429 retry only when policy is understood |
| `400` invalid sample | Labels/timestamps/protocol | **Do not** treat raising backoff as a fix |
| `401`/`403` auth | Token/permissions/expiry | Fix auth, do not loop requests forever |
| `413` payload too large | Request body size | Reduce batch size or histogram/labels |

**Retries do not heal the receiver.** An overloaded backend can be pushed deeper into failure if many senders retry aggressively.

## 17. `retry_on_http_429` Is Not a Flag That Fixes Quota Issues

Per current configuration docs, `retry_on_http_429` defaults to **false** and is marked subject to change across versions. When enabled:

```yaml
queue_config:
  retry_on_http_429: true
```

The sender can retry when the receiver rejects with HTTP **429 Too Many Requests**. Yet if sustained quota sits below ingest rate, the backlog will **never catch up**; data risks exceeding WAL lifetime or `sample_age_limit`.

### Decision Process

1. Verify whether 429 reflects a **recoverable temporary burst quota** or a hard sustained cap.
2. Check `remote_name`, tenant, and receiver-specific error details.
3. Measure `R_in` against provisioned backend throughput.
4. Clarify receiver idempotency/retry guarantees and backoff expectations.
5. If appropriate, test 429 retries carefully on staging/canary.
6. Monitor pending/lag, retries, failed/dropped, and RAM pressure.

**Never enable 429 retries and assume data loss is solved.** When ingest > quota persistently, cut source volume or raise capacity/quotas.

## 18. `sample_age_limit`: Avoiding Stale Sends Risks Intentional Data Loss

Default:

```yaml
queue_config:
  sample_age_limit: 0s
```

`0s` means the sender **does not intentionally discard samples due to age** via this setting.

If set to:

```yaml
queue_config:
  sample_age_limit: 30m
```

samples older than 30 minutes at evaluation time can be **dropped** instead of sent. This occasionally suits workloads valuing freshness over backfill, but it is **not a free “remote write speedup”**: it explicitly trades away **data completeness**.

### When Should It Not Be Used?

- SLOs, auditing, or historical analytics demand full ingest.
- Remote backends frequently lose connectivity for > 30 minutes.
- No alerts exist on dropped samples and no documented data-loss policy is approved.

**A short queue and low `samples_pending` can result from data being dropped**, not a healthy receiver. Always check dropped/failed counters.

## 19. Three-Tier Sizing Overview Formula

To plan from workload to configuration:

```text
Tier 1 — Source:
  R_local_ingest       = accepted samples/s into TSDB
  R_remote_destination = samples/s after write_relabel_configs

Tier 2 — Network/Receiver:
  B_effective          = samples per successful batch
  L_effective          = seconds per batch when receiver is healthy
  S_required           ≈ ceil(R_remote × L_effective / B_effective × F)

Tier 3 — Buffer:
  capacity_per_shard  ≈ 3–10 × max_samples_per_send
  RAM_slots_budget    ≈ max_shards × (capacity + max_samples_per_send)
  WAL_backlog         depends on outage duration/throughput and WAL truncation
```

**This cannot be boiled down to “queue size = 2 hours of samples”.** The WAL is not a RAM queue, and receivers can enforce batch byte limits or tenant quotas poorly predicted by sample counts alone.

## 20. Tune by Symptom, Not Gut Feeling

| Measured Symptom | Priority Hypothesis | Appropriate Adjustment |
| --- | --- | --- |
| `samples_pending` rising, shards at max, receiver idle | Sender lacks parallelism | Raise `max_shards` incrementally |
| Pending rising and receiver `429`/100% CPU | Receiver throttling | Cut shards/send rate, scale/raise receiver quota |
| High requests/s, tiny batches, steady latency | High batching overhead | Raise `max_samples_per_send` or suitable deadline |
| `413` from receiver | Oversized payload | Lower `max_samples_per_send` |
| Many partial batches at low load, non-realtime data | Deadline too short | Raise `batch_send_deadline` |
| Remote data arrives late at low load without queue backlog | Deadline/receiver visibility | Consider lowering deadline |
| Queue fills briefly during multi-second spikes then catches up | Insufficient burst buffer | Raise `capacity` within RAM budget |
| Queue perpetually full, send < ingest for hours | Chronic throughput deficit | Capacity alone fails; fix receiver |
| OOM after raising shards/batch/capacity | Exceeded memory budget | Lower shards/capacity, check series cache/churn |
| Retries rising on 5xx | Receiver overloaded/failing | Backoff, lower concurrency, fix backend |
| Non-retryable failed/dropped rising | Input/auth/protocol/age limit | Fix root cause; never add shards blindly |

**Never tweak 5 parameters in one deployment** and lose track of which helped or hurt. Benchmark via canary/steps with rollback ready.

## 21. Core Self-Metrics of the Remote Write Queue

Prometheus exposes metrics under the `prometheus_remote_storage_*` namespace; exact names/labels vary by version and destination count. **Inspect `/metrics` directly on your running Prometheus before putting queries into dashboards**.

| Metric | Type | Operational Question |
| --- | --- | --- |
| `prometheus_remote_storage_samples_pending` | Gauge | How many float samples sit in shard queues awaiting send? |
| `prometheus_remote_storage_samples_total` | Counter | How many float samples have been sent from the queue? |
| `prometheus_remote_storage_samples_retried_total` | Counter | Which samples had to retry due to recoverable errors? |
| `prometheus_remote_storage_samples_failed_total` | Counter | Which samples hit non-recoverable send errors? |
| `prometheus_remote_storage_samples_dropped_total` | Counter with `reason` | Were samples dropped due to relabel, age, or other causes? |
| `prometheus_remote_storage_enqueue_retries_total` | Counter | How often did enqueue fail because a shard queue was full? |
| `prometheus_remote_storage_shards` | Gauge | How many shards are currently running? |
| `prometheus_remote_storage_shards_desired` | Gauge | How many shards does the autoscaler want? |
| `prometheus_remote_storage_shards_max` | Gauge | What is the configured shard ceiling? |
| `prometheus_remote_storage_shard_capacity` | Gauge | What per-shard capacity is in use? |
| `prometheus_remote_storage_max_samples_per_send` | Gauge | What max batch size is configured? |
| `prometheus_remote_storage_sent_batch_duration_seconds` | Histogram | How long does each batch send take? |
| `prometheus_remote_storage_queue_highest_timestamp_seconds` | Gauge | Latest timestamp enqueued for destination? |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Gauge | Latest timestamp reported sent successfully by sender? |
| `prometheus_remote_storage_bytes_total` | Counter | Remote send bytes transferred, as measured by implementation? |

For native histograms/exemplars, also check `prometheus_remote_storage_histograms_pending`, `histograms_total`, `histograms_failed_total`, `histograms_retried_total`, and exemplar equivalents if supported by your version. **Never rely solely on float `samples_pending` to conclude a native histogram queue has zero backlog.**

### Destination Labels

Metrics typically carry `remote_name` and `url` labels. An illustrative single-destination query:

```promql
prometheus_remote_storage_samples_pending{
  remote_name="metrics-central"
}
```

If `remote_name` is missing, do not invent a label; open `/metrics` to inspect real names and labels. Multiple Prometheus instances can share `remote_name`, so panels/alerts also need sender-identifying labels (`job/instance/cluster`).

## 22. PromQL to Monitor Pending, Send Rate, and Retries

```promql
# Samples waiting in RAM queues per destination.
prometheus_remote_storage_samples_pending

# Successful samples/s sent from queue, per destination.
rate(prometheus_remote_storage_samples_total[5m])

# Retryable errors; counters require increase/rate.
increase(prometheus_remote_storage_samples_retried_total[15m])

# Non-recoverable errors.
increase(prometheus_remote_storage_samples_failed_total[15m])

# Dropped samples, broken down by reason.
sum by (remote_name, reason) (
  increase(prometheus_remote_storage_samples_dropped_total[15m])
)

# Queue enqueue blocked because full.
increase(prometheus_remote_storage_enqueue_retries_total[15m])
```

### Do Not Sum All Destinations When Hunting a Broken Endpoint

```promql
# Can mask 1 broken destination when another ships normally:
sum(rate(prometheus_remote_storage_samples_total[5m]))

# Usually more helpful to distinguish each destination:
sum by (remote_name, url) (
  rate(prometheus_remote_storage_samples_total[5m])
)
```

**Implementation metric naming note:** `samples_total` counts sent float samples; native histograms and exemplars have separate counters in supporting versions. Total remote traffic does not always equal `rate(samples_total)` alone, especially for histogram-heavy workloads.

## 23. Reading Actual, Desired, and Max Shards to Spot Ceilings

```promql
# Active sending workers.
prometheus_remote_storage_shards

# Workers desired by autoscaler.
prometheus_remote_storage_shards_desired

# Configured ceiling.
prometheus_remote_storage_shards_max

# Slots per queue shard.
prometheus_remote_storage_shard_capacity
```

### Example A: Sender Concurrency-Bound

```text
shards         = 16
shards_desired = 30
shards_max     = 16
samples_pending rising
receiver CPU 40%, zero 429/5xx
```

This is a **signal** to test raising `max_shards` in canary, since the autoscaler wants more and the receiver has capacity. Still verify network/payload bytes/latency and avoid assuming 40% CPU automatically means 60% ingest headroom.

### Example B: Receiver Overloaded

```text
shards         = 50
shards_desired = 80 (desired can exceed max)
shards_max     = 50
HTTP 429s rising
receiver throttling/quota saturated
```

Do not raise max to 100 just to “satisfy desired”. Fix quotas/backend, cut non-essential traffic, and tune backoff/throttling. **Desired is a sender-side estimate, not a promise the receiver can handle that many shards.**

### What If Desired Is Low Yet the Queue Still Spikes?

The autoscaler lags behind sudden bursts based on its measurement window; brief bursts can appear before shard count climbs. `capacity` absorbs small spikes, though inspect spike duration and frequency rather than immediately raising `min_shards`.

## 24. Measure Backlog Age, Not Just `samples_pending`

Two key gauges:

```promql
prometheus_remote_storage_queue_highest_timestamp_seconds
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

**Meaning:**

- `queue_highest_timestamp_seconds`: newest timestamp enqueued into the queue.
- `queue_highest_sent_timestamp_seconds`: newest timestamp successfully sent by the queue.

Difference **within what the queue has read**:

```promql
prometheus_remote_storage_queue_highest_timestamp_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

The result is **seconds of sample timestamp difference**, not wall-clock seconds an HTTP request waited in a queue.

### Also Check Age Relative to Wall Clock

```promql
# For continuously scraped workloads, check how old the latest sent sample is.
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds

# Check whether WAL reader/enqueue has reached recent samples.
time() - prometheus_remote_storage_queue_highest_timestamp_seconds
```

**Three important measurement caveats:**

1. Gauges may be **0 before any samples exist**; `time()-0` produces a huge number meaningless as lag. Evaluate only after the destination is active.
2. If a full shard **blocks the WAL reader**, `queue_highest_timestamp` can also **freeze**. The difference between the two queue timestamps can stay tiny even while new data piles up in the WAL. Always watch age vs `time()` and input rate too.
3. If metric sources rarely emit samples or carry delayed/skewed timestamps, `time()-highest_sent` is not pure network lag. Know your workload's cadence and timestamp semantics.

### Why Not Blindly Use the Legacy Metric?

Some versions expose `prometheus_remote_storage_highest_timestamp_in_seconds`, but modern Prometheus code marks it **deprecated**; prefer the `queue_highest_*` gauges and verify your server version.

## 25. Distinguish `pending`, `WAL backlog`, and `receiver visibility`

Suppose:

```text
R_in       = 60k samples/s
R_sent     = 40k samples/s
queue      = near full
WAL reader = blocked by one full shard
receiver   = accepting requests yet ingested data not immediately queryable
```

We have at least three layers of latency:

| Latency | Location | Symptoms |
| --- | --- | --- |
| **WAL → queue** | Reader has not pushed new records into shards | Enqueued timestamp lags local source |
| **Queue → receiver ACK** | Shards holding batches/retries | Pending high, sent timestamp old, retries |
| **Receiver ACK → query visibility** | Backend processing/indexing/caching/replication | Sender sent yet remote queries lag |

**Never assume remote ACK = sample is immediately queryable everywhere.** Backends may have write-to-query visibility lag and replication delay; verify with synthetic end-to-end probes or remote queries per SLO.

### “Low Pending” Alone Is Not Enough

Low pending can mean:

- The receiver genuinely keeps up fast.
- The WAL reader is blocked/errored and not enqueueing new data.
- `sample_age_limit` dropped too many samples.
- `write_relabel_configs` dropped almost all source samples.
- The metric belongs to a **different destination** than the dashboard expects.

Always combine **multiple signals**, never judge from one gauge.

## 26. Computing Request Duration from Histograms

With `prometheus_remote_storage_sent_batch_duration_seconds`:

```promql
# Average send/batch duration over 5 minutes, per destination.
rate(prometheus_remote_storage_sent_batch_duration_seconds_sum[5m])
/
rate(prometheus_remote_storage_sent_batch_duration_seconds_count[5m])
```

If the histogram exports classic `_bucket`s, check p95:

```promql
histogram_quantile(
  0.95,
  sum by (remote_name, le) (
    rate(prometheus_remote_storage_sent_batch_duration_seconds_bucket[5m])
  )
)
```

**Do not call a 200ms batch p95 the “p95 end-to-end sample delivery.”** This measures the **send call** only, excluding batch wait, WAL backlog, backoff, and receiver query visibility.

### When Duration Rises After Increasing Batch Size

A larger batch can cut requests/s while raising duration. Measure:

\[
\mathrm{effective\ throughput}\approx
\frac{\mathrm{samples\ successfully\ sent}}{\mathrm{second}}
\]

and compare against `R_in`, rather than optimizing requests/s or p95 request duration in isolation.

## 27. Checking Batch Payload and Network Cost

```promql
# Compressed bytes/s sent per self-metric.
rate(prometheus_remote_storage_bytes_total[5m])

# Average bytes per sent float sample;
# do not use as a hard estimate for histogram-heavy workloads.
rate(prometheus_remote_storage_bytes_total[5m])
/
rate(prometheus_remote_storage_samples_total[5m])
```

### Factors Changing Bytes/Sample

- Label lengths and unique label value counts.
- Series churn (metadata cache, repeated labels).
- Sample type: float vs native histogram.
- Remote Write 1.0/2.0 protobuf encoding, metadata/exemplars.
- Compression and batch packing efficiency.

**In RW2.0**, bytes metrics can include metadata in requests; dividing bytes/samples can inflate dramatically on histogram/exemplar-heavy workloads. Do not use it as exact per-datapoint storage size at the receiver for memory/retention sizing.

### Benchmarks Must Account for Request Byte Limits

If a gateway enforces a 1 MiB per-request limit, an 8,000-histogram-sample batch may exceed it even if 8,000 float samples pass. Measure actual body sizes at receiver/proxy if tooling allows, without logging credentials/tokens.

## 28. Comparing Local Append Rate and Remote Send Rate Carefully

Local accepted sample rate:

```promql
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))
```

Remote float sample send rate, per destination:

```promql
sum by (remote_name) (
  rate(prometheus_remote_storage_samples_total[5m])
)
```

**Do not assume they must match** because:

1. `write_relabel_configs` may drop samples prior to remote send.
2. Native histograms/exemplars have separate counters.
3. The remote queue may have a backlog, be draining history, or be retrying.
4. Recording rules create derived samples appended to TSDB that may also be remote-written.
5. One Prometheus may have **multiple destinations**, each with different filters.
6. Local input and output may be measured on different scrape cadences.

**Measure expected rate per destination** after filters and contracts, then compare with actual send/lag rather than using total TSDB head appends as an absolute threshold for every remote queue.

## 29. `write_relabel_configs` Cuts Outbound, Not Local TSDB

Example shipping a metric subset:

```yaml
remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'go_.*|process_.*'
        action: drop
    queue_config:
      max_shards: 16
      capacity: 10000
      max_samples_per_send: 2000
```

**Example only**; do not copy this filter into production blindly as it can drop metrics dashboards/SLOs actually rely on.

Relative order:

```text
Exporters -> scrape -> metric_relabel_configs
  -> local TSDB/WAL append
     -> remote_write external labels + write_relabel_configs
        -> remote queue + receiver
```

### Two Distinct Relabel Types

| Filter | Where It Runs? | Impact on Local TSDB |
| --- | --- | --- |
| `metric_relabel_configs` | Before ingesting sample into TSDB | Can reduce local samples/series |
| `write_relabel_configs` | Before remote send | **Does not reduce** already-ingested local data |

**Do not fix local TSDB OOM by dropping only at remote write.** Remote write cardinality drops, yet local head/index/WAL still ingest all those series.

### Do Not Use `write_relabel_configs` to Hide SLO Incidents

When cutting outbound samples, document in the inventory that the remote backend **no longer holds** the dropped metrics. A remote dashboard showing “No data” while local still has samples is a policy outcome, not necessarily a broken queue.

## 30. Remote Write 1.0, 2.0, and Sample Types Affect Tuning

Remote Write has multiple protocol versions, and `queue_config` cannot make a legacy receiver understand a newer format.

In current Prometheus versions:

```yaml
remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    # Current default: prometheus.WriteRequest (Remote Write 1.0).
    protobuf_message: prometheus.WriteRequest
```

If the **receiver confirms RW2.0 support**:

```yaml
remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    protobuf_message: io.prometheus.write.v2.Request
```

These are **two mutually exclusive alternatives**, not two entries to configure for the same destination unless you intend to duplicate data.

### Key Differences to Note

| Property | RW1.0 Payload | RW2.0 Payload |
| --- | --- | --- |
| Protobuf message | `prometheus.WriteRequest` | `io.prometheus.write.v2.Request` |
| Metadata/native histograms | Dependent on sender options/compatibility | Designed to carry metadata/exemplars/histograms directly |
| Compatibility | Broad across legacy receivers | Requires receiver support for exact message/spec |
| HTTP content negotiation | Per 1.x protocol | Specifies protobuf message in Content-Type |
| Tuning impact | Queue/batch/shards still need measurement | Encoding/payload bytes differ; re-benchmark |

**Do not confuse Remote Write 2.0 with remote read, Prometheus HTTP API `/api/v1/query`, or Prometheus Agent mode.** They are distinct concepts.

### Note on Specification Status

At the time of writing, the Remote Write 2.0 spec is published as **experimental/RC** in parts of the documentation. Verify **exact sender/receiver versions** before enabling in critical systems; never assume full protocol interoperability merely because the config option exists.

## 31. Native Histograms and Exemplars Are Not “Just Normal Float Samples”

A native histogram sample carries bucket/count/sum structure and metadata different from a float sample. Even from a single time series, payloads can be far larger and are tracked by dedicated counters:

```promql
prometheus_remote_storage_histograms_pending

rate(prometheus_remote_storage_histograms_total[5m])

increase(prometheus_remote_storage_histograms_failed_total[15m])

increase(prometheus_remote_storage_histograms_retried_total[15m])
```

**Remember:**

- `send_native_histograms` and native histogram scraping differ in behavior/defaults by version and protobuf message.
- With `io.prometheus.write.v2.Request`, `send_native_histograms` is documented as a no-op because the protocol natively transports them.
- Receivers/gateways may enforce **byte** limits or histogram schema limits; a 2,000-sample batch does not have the same footprint as float-only batches.
- Do not treat `prometheus_remote_storage_samples_pending=0` as “zero pending” if a histogram queue remains backed up.

### When Migrating RW1.0 → RW2.0

Re-benchmark **bytes/s, request duration, sample/histogram counters, receiver accept/reject behavior, and freshness**, because different message encodings alter the optimal batch/shard balance.

## 32. Which HTTP Errors Retry vs Need Fixing?

| HTTP / Result | Common Cause | Action |
| --- | --- | --- |
| 2xx + valid protocol response | Transport request succeeded | Keep watching lag/remote query visibility |
| `429 Too Many Requests` | Quotas/throttling | Check `retry_on_http_429`, backoff, quota, concurrency |
| `500–504` | Backend/proxy error or overload | Retry/backoff as appropriate, diagnose receiver |
| `400 Bad Request` | Bad labels/timestamps/remote-write encoding | Fix metrics/protocol, do not raise shards |
| `401 Unauthorized` | Bad/expired token | Fix auth and permissions |
| `403 Forbidden` | Tenant/ingest permission denied | Fix policy, do not bypass auth |
| `413 Payload Too Large` | Batch body too big | Lower batch or payload; check limits |
| `415 Unsupported Media Type` | Receiver does not understand protobuf/content type | Check RW1/RW2 protocol |
| TLS/network timeout | Network/CA/routing, unresponsive receiver | Check trust/network, bounded retries |

**Never write “all 5xx always retry forever” as an absolute guarantee.** Sender/version, receiver retry semantics, `remote_timeout`, and operational policy govern attempts; waiting too long hits WAL or age limits.

### RW2.0 Adds Written-Count Confirmation Semantics

In Remote Write 2.0, response headers such as `X-Prometheus-Remote-Write-*-Written` confirm how many float/histogram/exemplar samples were actually written. A receiver failing to return compliant headers/protocol can trigger sender errors or subtle incompatibilities.

**Crucial point:** Never build a mock receiver returning `HTTP 200` without persisting samples and assume the sender guarantees persistence. Test protocol conformance and backend query results in a lab.

## 33. Validate Config Files and Secure Endpoints Before Tuning

Example Prometheus remote write configuration with TLS and authorization:

```yaml
remote_write:
  - name: metrics-central
    url: https://remote-write.example.invalid/api/v1/push
    remote_timeout: 30s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    queue_config:
      min_shards: 2
      max_shards: 16
      capacity: 12000
      max_samples_per_send: 3000
      batch_send_deadline: 5s
      min_backoff: 100ms
      max_backoff: 10s
      retry_on_http_429: true
```

**This config is a hypothetical benchmark option, not a blanket recommendation.** Here capacity/batch is 4× (within guidelines), yet production use requires verifying backend quotas/concurrency, tokens, memory, and retry behavior.

### Never Disable TLS Validation for “Speed”

Avoid `insecure_skip_verify: true` or `curl -k` in production. Use valid CAs/trust stores, configure `server_name`, and protect credential file permissions. If a reverse proxy requires tenant/auth headers, configure per provider spec; never expose secrets in URLs, metric labels, or Grafana screenshots.

### Validate Before Deploy

```bash
promtool check config ./prometheus.yml
```

Then deploy through authorized GitOps/Operator/change-management workflows. Prometheus can reload config via SIGHUP or `POST /-/reload` when HTTP lifecycle is enabled; **none of the commands in this lesson are meant to be run blindly on production**.

**Avoid repeatedly reloading to “fix queue lag.”** It can force queues to recreate/drain and introduce brief disruptions.

## 34. Calculation Lab A: Finding Initial Shards

**Environment:** uses synthetic figures; **no remote receiver required**.

Given:

```text
Samples after write_relabel   R = 48,000 samples/s
Full request size             B = 2,000 samples
Successful send duration      L = 0.25s/request
Safety margin                 F = 1.5
Receiver max concurrency         16 requests
```

### Compute Throughput per Shard

\[
\mu=2000/0.25=8000\ \mathrm{samples/s/shard}.
\]

### Compute Shard Demand

\[
S=\left\lceil(48000/8000)\times1.5\right\rceil=9.
\]

**Answer:** test around **9 active shards** per this preliminary model. You can keep `max_shards` above 9 but below the receiver's 16-request cap to leave autoscaler headroom; finalize via benchmarks.

### What If Latency Doubles to 0.50s?

```text
mu/shard = 2,000 / 0.50 = 4,000 samples/s
S        = ceil(48,000 / 4,000 × 1.5) = 18
```

If the receiver allows only 16 concurrent requests, `18 > 16`: do not force 18 shards; optimize backend/batching or cut source load instead. **Raising concurrency can raise latency further**, a feedback loop not captured by static division.

## 35. Calculation Lab B: Choosing Batch Size and Capacity

**Assumption:** destination ingests `48,000 samples/s`; receiver accepts up to 5,000 float samples/batch in this scenario.

### Option 1 — Keep Defaults

```yaml
queue_config:
  max_shards: 16
  max_samples_per_send: 2000
  capacity: 10000
  batch_send_deadline: 5s
```

At 16 active shards:

```text
Max RAM queue slots (excluding batches) = 16×10,000 = 160,000
Reference RAM slots incl. batches       = 16×(10,000+2,000) = 192,000
Full batches needed/s                   = 48,000/2,000 = 24
```

### Option 2 — Batch 4,000 and Capacity 20,000

```yaml
queue_config:
  max_shards: 16
  max_samples_per_send: 4000
  capacity: 20000
  batch_send_deadline: 5s
```

With full batches:

```text
Full batches needed/s         = 48,000/4,000 = 12
Capacity/batch ratio          = 20,000/4,000 = 5×
RAM slots incl. batch         = 16×(20,000+4,000) = 384,000
RAM slots delta vs option 1   = +192,000 slots
```

### Question

**Should you immediately pick Option 2?**

**Answer:** Not without evidence. It cuts requests/s but **doubles** slot footprint, body bytes may exceed receiver limits for histograms, and request duration may climb. Choose it only if benchmarks prove throughput/freshness improve while memory/latency/throttling stay within SLOs.

## 36. Calculation Lab C: How Long Can Capacity Absorb a Burst?

Suppose:

```text
Current active shards = 12
capacity              = 10,000 per shard
Ingest rate           = 36,000 samples/s
Receiver pause        = 20s
```

Total slots:

\[
Q=12\times10000=120000\ \mathrm{samples}.
\]

Incoming samples over 20s:

\[
N=36000\times20=720000\ \mathrm{samples}.
\]

**Conclusion:** RAM queues cannot hold 720,000 samples. Once full, the WAL watcher blocks and remaining records wait in the WAL. **Do not interpret this as 600,000 samples immediately lost**; data loss occurs only if unsent records age out/drop via retention/WAL/age limits or other errors.

### Bonus Question

If the recovered receiver sustains 54,000/s while ingest remains 36,000/s:

\[
R_{\mathrm{drain}}=54000-36000=18000/s.
\]

A 720,000-sample backlog needs ~**40s** to drain under this simple model (ignoring overhead), not 20s. If send capacity were only 30,000/s, the backlog **keeps growing**.

## 37. Read-Only PromQL Lab: Verifying a Healthy Sender

**Prerequisite:** a lab Prometheus with a remote write destination and read access. If no server/receiver is available, work through the fixtures and formulas in earlier sections; **never create extra files outside assigned deliverables** during authoring exercises.

### Step 1 — Verify Queue Metrics Exist

```promql
prometheus_remote_storage_shards
prometheus_remote_storage_shards_max
prometheus_remote_storage_samples_pending
```

If queries return empty, verify `remote_write` config, self-scraping, and version. **Never replace empty with 0.**

### Step 2 — Inspect Sends and Errors

```promql
rate(prometheus_remote_storage_samples_total[5m])
increase(prometheus_remote_storage_samples_retried_total[15m])
increase(prometheus_remote_storage_samples_failed_total[15m])
increase(prometheus_remote_storage_samples_dropped_total[15m])
```

### Step 3 — Inspect Lag

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
time() - prometheus_remote_storage_queue_highest_timestamp_seconds
```

Interpret only when gauges are non-zero and sources emit regularly.

### Step 4 — Inspect Receiver

Check ingest rate, `429`/`5xx`, latency, errors, quotas, and memory/CPU on the **separate backend**; the sender cannot prove the receiver indexed/queried data.

### Step 5 — Record Baseline

```text
Destination: ...
Sender/receiver versions: ...
R_in after write relabel: ... samples/s
R_sent: ... samples/s
Current / desired / max shards: ... / ... / ...
Pending: ... samples
Enqueue retries: ... / 15m
Non-recoverable failed: ... / 15m
Dropped by reason: ...
Lag age (queue/enqueued/sent): ... seconds
Receiver HTTP 429/5xx: ...
CPU/memory/egress cost: ...
```

**Never alter configuration without a baseline.** Never size peak-hour `max_shards` from one quiet off-peak minute.

## 38. Controlled Measurement-Loop Tuning Workflow

Changing remote write settings can affect **long-term data durability, reporting SLAs, and receiver costs**. Proper workflow:

```mermaid
flowchart TD
    A["Measure sender + receiver baseline"] --> B["Identify bottleneck"]
    B --> C{"Primary issue?"}
    C -->|"Sender concurrency"| D["Test max_shards"]
    C -->|"HTTP batch overhead"| E["Test max_samples_per_send"]
    C -->|"Small bursts fill queue"| F["Test capacity"]
    C -->|"Backend throttle / error"| G["Fix backend/quota, retry/backoff"]
    D --> H["Staging/canary and compare before/after"]
    E --> H
    F --> H
    G --> H
    H --> I{"Meets SLO and memory limits?"}
    I -->|Yes| J["Gradual rollout + monitoring"]
    I -->|No| K["Rollback + investigate further"]
```

### Step 1 — State Measurable Goals

Illustrative internal SLOs:

```text
Remote freshness p95 < 30s when receiver is healthy
Zero non-recoverable failed/dropped outside policy
Pending backlog returns to baseline after 5m burst
Receiver HTTP 429 and 5xx do not climb
Sender avoids OOM; CPU/memory within budget
```

These thresholds are **not Prometheus defaults**; agree on them with business and backend owners.

### Step 2 — Change Only One Related Parameter Group

For instance, test `max_samples_per_send: 2000 → 3000`. Given the capacity/batch guideline, keeping `capacity=10000` (~3.33×) can be reasonable; **do not simultaneously raise `max_shards` to 200** when evaluating batch size alone.

### Step 3 — Compare Under Matching Load

Observe at least one normal and peak window across variations:

- Actual traffic samples/s.
- HTTP batch send latency and bytes/s.
- Actual/desired/max shards.
- Pending, lag age, WAL enqueue progress.
- Receiver 429/5xx, CPU/memory, and query visibility.
- Sender RAM/CPU and local scrape/query health.

### Step 4 — Decide with Data

Keep the change only if **throughput/freshness improved** without pushing failures, cost, or data-loss risk over budget. Otherwise, **roll back config** from the same source of truth and confirm counters/lag return to baseline.

## 39. Runbook A — Pending Rising While Receiver Has Headroom

**Symptoms:**

```text
samples_pending rising for several minutes
shards_desired > shards_max
shards == shards_max
receiver CPU and quota have headroom
429/5xx low, batch send latency normal
```

### Action Plan

1. Verify exact remote destination and `remote_name` label.
2. Check `R_in` after write relabel and `R_sent`; watch backlog trend.
3. Confirm receiver can accept more concurrent sends, including proxy connection limits.
4. Estimate `S_needed≈ceil(R×L/B×F)` from live numbers.
5. Raise `max_shards` **incrementally**; never jump straight to an extreme value.
6. Keep capacity/batch ratio sensible and monitor RAM.
7. Watch shards scale up, `R_sent` climb, and pending/lag **drop steadily**.
8. If receiver begins returning 429/5xx, roll back and address backend capacity instead of pushing higher.

### When Is It Not Missing Shards?

If shards stay low without `desired` climbing and pending spikes only briefly, the autoscaler may just be catching up and buffers suffice. If send latency doubles after raising shards, the receiver is saturating; re-measure per-shard throughput.

## 40. Runbook B — Sender Continuously Receives HTTP 429

**Symptom:** retry counters rising, receiver returns 429 from tenant quota or concurrency limits.

### Procedure

1. Inspect specific receiver responses, service/tenant, quota, and any `Retry-After` header.
2. Measure actual ingested samples/s against provisioned quota.
3. For brief bursts where receiver can catch up, evaluate `retry_on_http_429` with backoff matching receiver contract.
4. If sustained limits sit below `R_in`, trim non-critical samples or request capacity/quota increases.
5. Check whether `max_shards` drives excessive concurrent requests triggering 429s.
6. If `sample_age_limit` is active, monitor dropped samples as the backlog ages.
7. Monitor WAL reader lag/time since sent, not just pending.
8. Never mask the alarm merely by changing `min_backoff` from 30ms to 1s.

**Remember:** 429 retry is for transient backoffs, not a license to exceed quotas.

## 41. Runbook C — Receiver Down for 90 Minutes

Suppose a remote destination stops accepting requests for 90 minutes while local Prometheus scrapes normally.

### Risks

- Remote write queues fill and the WAL reader blocks.
- Backlog accumulates in the WAL.
- When the receiver recovers, it needs **catch-up capacity** above ongoing ingest.
- If the outage exceeds remaining WAL retention, unsent samples risk loss.

### Prioritized Actions

1. Confirm **receiver/network/auth outage** via logs/HTTP status.
2. Prevent multiple senders from slamming the recovering receiver with synchronized retry storms.
3. Keep local Prometheus and WAL healthy: disk free, CPU, memory, replay/compaction.
4. Ensure the receiver can handle catch-up backlog on recovery; prepare quotas or scaling.
5. Check whether `sample_age_limit` is actively dropping data.
6. Verify remote send rate > ongoing ingest rate post-recovery; estimate catch-up time.
7. Audit **remote data coverage** across the outage; log an incident/data-loss event for any gaps.
8. Never delete WAL/chunks/head via shell to “reset the queue.”

### Illustrative Calculation

```text
R_in = 20,000 samples/s
Outage = 90m = 5,400s
Backlog ≈ 108,000,000 samples

Recovered backend ingests 50,000 samples/s
Net drain = 50,000 - 20,000 = 30,000 samples/s
Catch-up ≈ 108,000,000 / 30,000 = 3,600s = 60 minutes
```

**One-hour catch-up assumes zero further errors**, not a Prometheus-guaranteed deadline. Remote backends may drop old samples due to retention/accepted-timestamp windows or buckle under backfill load.

## 42. Runbook D — Raising Shards/Batches Causes Prometheus OOM

**Context:** after rolling out `max_shards: 50→200`, `capacity: 10000→50000`, `max_samples_per_send: 2000→8000`, Prometheus RSS spikes sharply.

### Comparing Theoretical Slots

Before:

\[
50\times(10000+2000)=600000\ \mathrm{slots}.
\]

After:

\[
200\times(50000+8000)=11\,600\,000\ \mathrm{slots}.
\]

Potential slot growth factor:

\[
11600000/600000\approx19.33\times.
\]

**This does not mean real RAM rises exactly 19.33×**, since active shards might stay below max, series caches are separate, and object sizes vary. Still, it flags a **very risky config change**.

### Investigation

1. Check RSS memory, GC, container limits/OOMKilled.
2. Compare active shards vs configured max.
3. Check queue pending/capacity, series churn, and metadata cache.
4. Verify whether receiver throughput actually rose proportionally.
5. Roll back via authorized pipeline, avoiding rapid restart loops.
6. Break tuning into smaller steps: restore capacity/batch near defaults, test `max_shards` incrementally.

**If local Prometheus OOMs repeatedly, scraping, querying, and alerting all suffer**—never optimize remote write by breaking core Prometheus availability.

## 43. Runbook E — Low Pending Yet Remote Data Is Missing

Situation:

```text
prometheus_remote_storage_samples_pending ≈ 0
Grafana using remote backend shows gaps
Local Prometheus still has source metrics
```

**Never conclude “remote write is completely healthy.”** Check in order:

1. Confirm the exact remote destination, tenant, and time window.
2. Check if `write_relabel_configs` intentionally filtered out metrics/labels.
3. Inspect `samples_dropped_total{reason=...}` and `sample_age_limit`.
4. Inspect `samples_failed_total` (non-retryable) and invalid label/timestamp logs.
5. Check whether `queue_highest_timestamp`/`queue_highest_sent_timestamp` stalled; the WAL reader may have stopped advancing.
6. Check receiver ACKs/partial ingestion, index visibility, and compaction timing.
7. With RW2.0, check spec-compliant receiver response headers and compatibility.
8. Check remote query dedup/HA replica labels, retention, and tenant ACLs.
9. If the outage was long, assess whether WAL truncated before data could send.
10. Document data gaps and impact on SLOs/alerts; never backfill from local TSDB using incompatible tools.

### Why Is It Easy to Be Misled?

Rising `samples_total` means only that the sender sent samples per its counter; backend queries can still return partial data due to another tenant, shorter retention, or write-accepted-not-yet-query-visible delay. Conversely, querying today's metric on the receiver does not prove **yesterday had no gap**.

## 44. Reference Alerting Rules for Remote Write

These alerts are **templates requiring label and threshold tuning**, not files to copy verbatim into production. Ideally monitor remote write from an **external system**, because if the sender Prometheus goes down itself, its self-metrics/rules stop too.

```yaml
groups:
  - name: remote-write-health
    interval: 1m
    rules:
      - alert: RemoteWriteQueueHasBacklog
        expr: |
          prometheus_remote_storage_samples_pending > 50000
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Remote write queue backlog: {{ $labels.remote_name }}"
          description: |
            Pending samples have remained high.
            Check shards, receiver 429/5xx, and WAL lag.

      - alert: RemoteWriteNonRecoverableFailures
        expr: |
          increase(prometheus_remote_storage_samples_failed_total[10m]) > 0
        for: 1m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Remote write has failed samples"

      - alert: RemoteWriteEnqueueBlocked
        expr: |
          increase(prometheus_remote_storage_enqueue_retries_total[10m]) > 0
        for: 2m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Remote write queue frequently full"

      - alert: RemoteWriteSentTimestampOld
        expr: |
          (
            time() -
            prometheus_remote_storage_queue_highest_sent_timestamp_seconds
          ) > 120
          and
          prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Remote write last sent sample older than 2 minutes"
```

### Limitations of These Templates

- Pending `50000` is not a universal threshold; it depends on `capacity×shards` and expected bursts.
- `sent_timestamp_old>120s` is **unsuitable** if metrics are legitimately sparse or source timestamps already lag.
- Templates omit `samples_dropped_total` and native histograms; add per workload.
- Self-monitoring rules on the same Prometheus fail when that server dies; add external monitors.
- With multiple senders/destinations, retain enough labels to route to the right owner rather than aggregating all queues blindly.

## 45. Grafana Dashboard: Minimum Panels

| Panel | PromQL / Source | Purpose |
| --- | --- | --- |
| Samples pending | `prometheus_remote_storage_samples_pending` | Queue RAM pressure |
| Active/desired/max shards | `shards` / `shards_desired` / `shards_max` | Spot autoscaling hitting ceiling |
| Send throughput | `rate(samples_total[5m])` | Outbound float sample rate |
| Retryable errors | `rate(samples_retried_total[5m])` | HTTP path stability |
| Non-recoverable errors | `increase(samples_failed_total[15m])` | Sample loss from send failures |
| Dropped by reason | `sum by(reason)(rate(samples_dropped_total[5m]))` | Distinguish policy vs error drops |
| Enqueue retries | `rate(enqueue_retries_total[5m])` | Signal of full shard queues |
| Queue lag | `time() - queue_highest_sent_timestamp_seconds` | Freshness, with source context |
| Batch p50/p95 duration | `sent_batch_duration_seconds` | Backend/network latency |
| Sender RAM/CPU | Process/container metrics | OOM, GC, CPU overhead |
| Receiver 429/5xx/quota | Backend ingress/ingest metrics | Pinpoint receiver limits |
| Remote query age/coverage | Synthetic query via remote backend | End-to-end SLO |

### Inspect Across Time Windows

Check **1h** for bursts, **24h** for scheduled jobs, and **7d** to compare deployments/quota changes. Annotate config changes to separate genuine optimizations from natural traffic dips.

**Never rely solely on a dashboard querying the remote backend to alert when that remote backend goes down.** An independent monitor should watch sender/receiver and alert outside the broken dependency.

## 46. Scenario Exercises with Answers

### Exercise 1 — Do Shards Match Target Count?

**Prompt:** Prometheus has 300 scrape targets. Must `max_shards=300` be set?

**Answer:** No. Shards are workers shipping batches to each remote destination; size them by samples/s, batch latency, receiver quota, and memory.

### Exercise 2 — Defaults

**Prompt:** What are the defaults for `min_shards`, `max_shards`, and `max_samples_per_send` in current docs?

**Answer:** `1`, `50`, and `2000`; always check your actual version at deployment.

### Exercise 3 — Capacity/Batch Factor

**Prompt:** Batch=3,000 samples, wanting capacity inside the 3–10× guideline. What is the range?

**Answer:** **9,000–30,000** slots per shard. This is a guideline, not a mandate to pick 10×.

### Exercise 4 — Per-Shard Throughput

**Prompt:** Batch 2,000 samples, duration 0.25s.

**Answer:** `2000/0.25=8000 samples/s/shard` assuming full batches and zero retries.

### Exercise 5 — Calculating Shards

**Prompt:** Input 48,000/s, per-shard 8,000/s, margin 1.5.

**Answer:** `ceil(48000/8000×1.5)=9` reference shards, subject to backend concurrency.

### Exercise 6 — Receiver Handles Only 40,000/s

**Prompt:** Sender produces 60,000/s. Will setting a very high `max_shards` solve it?

**Answer:** No; net backlog grows by ~**20,000/s** if the receiver cap is a hard limit. Add receiver capacity or trim source/filtered outbound volume.

### Exercise 7 — Raising Batch Size

**Prompt:** At 60,000 samples/s, raising batch 2,000→4,000 does what to full-batch requests/s?

**Answer:** Drops from ~**30** to **15 requests/s** assuming zero retries and full batches; does not prove throughput/latency improved without measuring.

### Exercise 8 — Deadline at Low Traffic

**Prompt:** 100 samples/s, max batch 2,000, deadline 5s. When does it send?

**Answer:** Can flush a partial batch of ~**500 samples** at the 5s deadline instead of waiting for 2,000.

### Exercise 9 — 30s Deadline Yet Batch Fills in 20s

**Answer:** The shard can ship when the batch fills at **20s**, without waiting the full 30s.

### Exercise 10 — Capacity Across 12 Shards

**Prompt:** `capacity=10000`, active shards=12.

**Answer:** Roughly **120,000 RAM queue slots**, excluding batches and series cache.

### Exercise 11 — 20-Second Outage

**Prompt:** Input 36,000/s, 20s outage, queues only hold 120,000 slots.

**Answer:** 720,000 samples arrive; RAM queues cannot hold them all. The WAL buffers the backlog within retention/truncation limits; **this does not mean 600,000 samples are immediately lost**.

### Exercise 12 — Catch-Up

**Prompt:** Backlog 720,000, recovered sender ships 54,000/s while ingest is 36,000/s.

**Answer:** Net drain 18,000/s; takes ~**40s** under the simplified model.

### Exercise 13 — Is `samples_pending=0` Always Good?

**Answer:** No. Records might not be getting read, could be filtered/dropped, the source might have stopped emitting, or metrics are for a different destination. Check sent/enqueued timestamps, drops/errors, and remote queries.

### Exercise 14 — Desired Shards Exceeds Max

**Prompt:** `desired=80`, `max=50`, receiver constantly returns 429. Should you set `max=100`?

**Answer:** Not blindly. 429 indicates throttling; address quotas/concurrency/backoff/backend capacity first.

### Exercise 15 — Loss from `sample_age_limit`

**Prompt:** Set `sample_age_limit=30m` and receiver goes down for 2h.

**Answer:** Aged samples can be **dropped**, creating gaps even while WAL still holds records. This setting trades completeness for freshness.

### Exercise 16 — Default 429 Retry

**Answer:** `retry_on_http_429=false` per current config docs; change only once backend retry semantics, quotas, and data-loss policy are clear.

### Exercise 17 — HTTP 413

**Prompt:** Sender raises batch size and receiver returns `413 Payload Too Large`.

**Answer:** Lower `max_samples_per_send` or payload bytes/histogram complexity, and verify proxy/body limits. Adding shards does not fix oversized request bodies.

### Exercise 18 — Which Stage Is Slowest?

**Prompt:** Sender ships 100,000/s, receiver ACKs quickly, yet remote queries lag by 2 minutes.

**Answer:** Likely bottlenecked at **receiver query visibility/indexing/replication**, not necessarily sender queues. Monitor remote end-to-end.

### Exercise 19 — Memory Slots After Tuning

**Prompt:** Max shards=200, capacity=50,000, batch=8,000.

**Answer:** `200×(50000+8000)=11,600,000` theoretical slots; real memory bytes depend on representation/cache and active shards.

### Exercise 20 — Remote Write 2.0

**Prompt:** Receiver only understands RW1 payloads, yet sender switches to `protobuf_message=io.prometheus.write.v2.Request`.

**Answer:** Risks content-type/protobuf errors and lost outbound data. Verify compatibility and run end-to-end tests before rollout; never assume receiver support merely because the sender exposes the option.

### Exercise 21 — Write Relabeling

**Prompt:** Dropped 80% of metrics with `write_relabel_configs`. Does local TSDB disk shrink 80%?

**Answer:** No. Write relabeling runs **after local ingest**; it cuts outbound remote samples, not local disk usage.

### Exercise 22 — Float Sample Counters vs Native Histograms

**Prompt:** `samples_pending=0` while `histograms_pending=5000`.

**Answer:** The remote queue **still holds pending histogram data**. Read all relevant sample-type metrics and receiver schemas.

### Exercise 23 — Data Loss After Long Outage

**Prompt:** Receiver stays down past WAL retention and old samples stop shipping.

**Answer:** Remote data loss from WAL truncation; **`queue_config` does not create infinite durable replay**. Fix the outage, audit gaps, and execute incident response.

### Exercise 24 — Alerts Need an External Observer

**Prompt:** A rule on the Prometheus itself alerts on remote queue lag. When that Prometheus crashes, does the rule still fire?

**Answer:** No. Monitor from an HA peer/external Prometheus or independent receiver monitoring to detect sender loss.

## 47. Shards, Batch, and Queue Configuration Acceptance Checklist

1. Identified **Prometheus version**, server/agent mode, and compatible remote-write protocol?
2. Inventoried each `remote_write.name`/`url`/tenant and owner?
3. Verified receiver supports RW1.0 or RW2.0 exact protobuf message?
4. If using RW2.0, tested headers/ACKs and remote query visibility?
5. Defined metric contract for floats, native histograms, exemplars, and metadata?
6. Measured `R_in` **after write relabeling** for each destination?
7. Measured `R_sent`/`samples_total` and which sample types are counted?
8. Measured p50/p95 batch duration and request payload bytes?
9. Checked receiver max concurrent HTTP requests/quotas?
10. Used `S≈ceil(R×L/B×F)` purely as a **sizing baseline**, not an exact autoscaler?
11. Read `shards`, `shards_desired`, and `shards_max` together?
12. Avoided raising max shards while receiver is overloaded with `429`/`5xx`?
13. Checked RAM budget when increasing `max_shards` and destination count?
14. Verified `max_samples_per_send` fits receiver sample and byte limits?
15. Compared requests/s before/after batch changes under equivalent workload?
16. Confirmed `batch_send_deadline` fits low-traffic freshness needs?
17. Understood deadline governs partial-batch flushing, **not end-to-end freshness SLA**?
18. Sized `capacity` **per shard**, not as total queue capacity?
19. Kept capacity/batch ratio in **3–10×** guideline or benchmarked justification?
20. Computed `max_shards×(capacity+batch)` as a memory exposure indicator?
21. Accounted for series ID/label cache and cardinality churn instead of using 1–2 B/sample TSDB math?
22. Recognized WAL reader can block **when one shard queue fills**?
23. Distinguished RAM queue buffers from backlog still inside the WAL?
24. Understood WAL truncation can drop data after prolonged outages?
25. Set `sample_age_limit` aligned with data-loss policy, avoiding silent drops?
26. Evaluated `retry_on_http_429` against receiver quotas and idempotency?
27. Configured `min_backoff`/`max_backoff` to avoid retry storms?
28. Placed `remote_timeout` at `remote_write` level, not inside `queue_config`?
29. Alerted on `samples_failed_total`, `samples_dropped_total`, and enqueue retries?
30. Monitored both `queue_highest_timestamp` and `queue_highest_sent_timestamp`?
31. Avoided treating `time()-0` as lag before any samples send?
32. Distinguished WAL reader lag, queue send lag, and receiver query visibility lag?
33. Verified remote queries end-to-end with exact tenant/labels?
34. Checked for historical data gaps, not just “latest sample exists”?
35. Built dashboards showing local samples/s and remote sent separately, accounting for write relabel?
36. Confirmed `write_relabel_configs` does not drop needed SLO/alert metrics?
37. Confirmed write relabeling does not shrink local TSDB/head/WAL?
38. Logged/audited queue config changes without printing bearer tokens?
39. Validated TLS/CA cleanly without insecure skip-verify in production?
40. Ran `promtool check config` prior to rollout?
41. Tested in staging/canary changing one correlated parameter group at a time?
42. Compared before/after under matching peak/normal traffic and destination counts?
43. Prepared rollback plan if receiver 429s, memory pressure, or queue lag worsen?
44. Defined policy to scale receiver/quotas if sustained throughput falls short?
45. Verified Prometheus local scrapes, TSDB, and recording/alerting rules **were not degraded** by tuning?
46. Enabled external monitoring in case the sender Prometheus itself goes down?
47. Documented owner, data freshness SLO, loss allowance, runbook, and post-check?

## 48. Summary: Never Tune Each Knob in Isolation

Remote write is an **asynchronous** outbound path: Prometheus writes local TSDB/WAL, then the queue manager distributes samples across shards, packs batches, and HTTP-POSTs to a receiver. Therefore, **healthy local scrapes do not prove remote storage received complete data**.

Effective tuning comes from **measured workloads**:

- **Shards** control **concurrency**; raise when sender truly lacks parallelism and receiver has capacity.
- **Batch size** controls **samples/request**; raise when network/request overhead is high and receiver handles larger payloads.
- **Capacity** controls **RAM queue slots per shard**; start near **3–10× batch size**, never mistaking it for WAL retention.
- **Batch deadline** trades **partial-batch latency** against request overhead.
- **Retry/backoff/429 policy** mitigates transient faults; it cannot overcome a receiver quota persistently below ingest rate.
- **WAL and age policy** govern backlog recovery, but **do not retain forever** across prolonged receiver outages.

A tuning change succeeds only when it improves **throughput/freshness and data completeness** without introducing **`429`/`5xx`, OOM, WAL lag, or data loss**. Benchmark both sender **and receiver**, uphold security, keep rollback ready, and verify data is **queryable at the backend** afterward.

### Official Documentation and Verification Sources

- [Prometheus — Remote write tuning: shards, capacity, batches, WAL, memory, and backoff](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Configuration reference: remote_write and queue_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/)
- [Prometheus — Remote Write 2.0 specification (check RC/experimental status)](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/)
- [Prometheus — Native histograms and compatibility](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus — Storage: WAL, head block, compaction, and retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Agent mode: differences from server mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)
- [Prometheus — Configuration management and relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config)
- [Prometheus — Remote queue manager self-metrics, source code](https://github.com/prometheus/prometheus/blob/main/storage/remote/queue_manager.go)
- [Prometheus — HTTP API for read-only checks](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — promtool check config](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — Security model and TLS authentication](https://prometheus.io/docs/operating/security/)
