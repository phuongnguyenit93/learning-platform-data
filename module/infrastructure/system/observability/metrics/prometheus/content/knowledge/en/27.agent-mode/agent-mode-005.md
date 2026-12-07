# WAL Buffering, Temporary Retention Duration, and Limits During Prolonged Disconnects

## Lesson Objectives

A remote Kubernetes cluster uses **Prometheus Agent mode** to scrape metrics and forward them via `remote_write` to a central observability backend. From 09:00 to 10:15, connectivity to the central site drops. When the network recovers, will all samples collected during the outage be completely backfilled? What if the link stays down until the next day? Is raising `retention.max-time` to `24h` enough to guarantee zero data loss?

The answer depends on the **local WAL, the remote-write reader's position in the log, truncation cycles, min/max retention times, backend ingestion capacity, and real disk space**. Agent mode is not a queryable historical store: it uses a WAL specialized for ingest/remote write and **has bounded temporary storage**, so there is no guarantee that "whenever the network comes back, everything will always be backfilled."

This lesson sits in the **Agent Mode** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, continuing from scraping, discovery, relabeling, PromQL, recording/alerting rules, TSDB, Grafana, and performance/cardinality management. The focus is knowing **how long disconnects can be tolerated**, **when the WAL is forcibly cleaned**, **how to measure risk early**, and **designing appropriate delivery/HA/backup paths**.

After studying, you can:

1. Distinguish Agent mode from Prometheus server mode: Agent still scrapes, discovers, and sends remote write, without providing local PromQL/recording rules/alerting.
2. Trace sample flow through Agent WAL, remote-write reader, shard queues, HTTP retries, and receiver.
3. Explain `--storage.agent.path`, `--storage.agent.wal-compression`, `--storage.agent.retention.min-time`, and `--storage.agent.retention.max-time`.
4. Understand why **min/max time are WAL cleanup rules**, not guarantees of RPO or guaranteed survivable outage duration.
5. Distinguish backlog stored in **disk WAL** from queues **in RAM**; know when queues fill and the remote reader stops advancing.
6. Estimate WAL size, post-outage catch-up time, and limits when the receiver cannot ingest fast enough.
7. Distinguish transient retryable errors from non-retryable errors (credentials, schema, invalid samples, limits), avoiding the assumption that all HTTP errors stay safely buffered.
8. Monitor latest successful timestamps, samples pending, retries, failures, drops, WAL storage, and free disk space.
9. Design **external** Agent monitoring because Agent cannot evaluate alerting rules itself; handle cases where the monitoring path itself drops.
10. Practice simulating short/long outages, verifying before/after data, determining real RPO/RTO, and preparing runbooks.

> **Version note:** At the time of writing, the [Prometheus Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/) page still contains a historical phrasing describing a "two-hour buffer," whereas the [current CLI reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/) publishes defaults `--storage.agent.retention.min-time=5m` and `--storage.agent.retention.max-time=4h`. These **are not two interchangeable SLAs**. Verify the **running binary/deployment**, effective configuration, truncation cycle, and practical tests; avoid assuming four guaranteed hours with zero sample loss. Figures in examples are **illustrative assumptions**, not production measurements.

## 1. What Is Agent Mode Responsible For?

### 1.1. Architecture: Collect Near Source, Store History Remotely

```mermaid
flowchart LR
  A["Targets /metrics"] --> B["Prometheus Agent mode"]
  B --> C["Agent WAL on local disk"]
  C --> D["Remote-write reader"]
  D --> E["Per-destination shard queues / retry"]
  E --> F["Remote write HTTP endpoint"]
  F --> G["Backend TSDB / global query"]
  G --> H["Grafana + external recording/alerting"]
```

The Agent still applies familiar collection mechanisms:

- Pull `/metrics` per `scrape_interval`, timeout, labels, and target discovery.
- `relabel_configs` before scraping and `metric_relabel_configs` before WAL append.
- `global.external_labels` and `remote_write[].write_relabel_configs` for the remote path.
- Ship samples to one or more protocol-compatible remote-write receivers.

The big shift: **Agent WAL-only storage** holds data temporarily for sending; it does not build full TSDB blocks with query indexes like server mode.

### 1.2. Agent Is Not a Prometheus Server Used Directly by Grafana

| Capability | Server mode | Agent mode |
|---|---|---|
| Scrape + service discovery | Yes | Yes |
| Target relabel and metric relabel | Yes | Yes |
| Local data store | Full TSDB Head/WAL/blocks | Agent WAL for forwarding |
| Local PromQL/`/api/v1/query` | Yes | **Unsupported** |
| Local recording rules | Yes | **No** |
| Local alerting rules | Yes | **No** |
| Remote write | Can be enabled | **Primary goal** |
| Retention for historical queries | TSDB time/size retention | **No local queryable history** |
| Data at central backend | Yes if remote write configured | Yes if sent and accepted by receiver |

Therefore, a Grafana dashboard wanting Agent-collected metrics must query the **central backend** (or a compatible query system), never call the PromQL API on the Agent.

### 1.3. Two Types of Data Loss to Distinguish

1. **Scrape failure:** the exporter is down or unreachable from the Agent; **no new samples** exist to forward for exporter metrics (though `up=0` may exist).
2. **Remote write failure:** the Agent scrapes cleanly and appends samples to the Agent WAL, yet **fails to deliver them to the receiver**. The WAL can hold them temporarily for retries.

The second case is the subject of this lesson. The WAL cannot "recover" measurements **that were never scraped**, nor can it store scraped samples forever during long receiver disconnects.

### 1.4. A Data Flow Without "Local Self-Rescue Alerts"

If the central backend evaluates alerts and the remote link breaks, the backend may **receive no new data** to evaluate thresholds. A high-CPU alert may return an empty vector rather than reporting CPU recovered. You need **pipeline monitoring alerts** for freshness/absence/remote write lag, ideally with signals independent of the failing network path.

## 2. Running Agent Mode Correctly

### 2.1. Using the `--agent` Flag on Current Prometheus

```bash
# Lab run pattern, not a command already executed on the learner's machine.
prometheus \
  --agent \
  --config.file=/etc/prometheus/agent.yml \
  --storage.agent.path=/var/lib/prometheus-agent \
  --web.listen-address=:9095
```

- `--agent` enables collection/forwarding mode.
- `--storage.agent.path` is the **Agent WAL** directory, not `--storage.tsdb.path` used in server mode.
- `--web.listen-address=:9095` is **explicitly set** to avoid confusion with server mode's port; do not assume every version always listens on 9095 when omitted.
- The Agent still exposes `/metrics` and compatible targets/config/status info, while query endpoints do not operate as in server mode.
- Very old Prometheus releases may use a feature flag; **check `prometheus --help` on your exact binary** instead of copying flags blindly across versions.

### 2.2. Illustrative Scrape and `remote_write` Configuration

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: edge-a
    replica: agent-0

scrape_configs:
  - job_name: node
    static_configs:
      - targets:
          - node-1.internal:9100

remote_write:
  - name: central
    url: https://metrics.example.invalid/api/v1/write
    queue_config:
      min_shards: 1
      max_shards: 10
      capacity: 10000
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 100ms
      max_backoff: 5s
```

`metrics.example.invalid` is a URL **never to be used for real telemetry**. Queue parameters are **lab configuration for illustration**, not universal optimal settings; in production consider receiver limits, CPU/RAM, ingestion rate, request latency, and version defaults.

For real environments:

- Configure TLS, authentication, secrets management, and tenant headers/authorization per receiver.
- Confirm sender/receiver remote-write protocol compatibility, including native histograms if used.
- Check `write_relabel_configs` if forwarding only a subset of metrics; filters cannot fix metrics that failed to scrape.
- With multiple remote destinations, each destination has an **independent queue and delivery progress**.

### 2.3. Distinguishing Two Types of Retention Config

| Parameter | Mode | How to interpret |
|---|---|---|
| `--storage.tsdb.retention.time` / `storage.tsdb.retention.time` | Server | Age of queryable persistent TSDB blocks. |
| `--storage.tsdb.retention.size` / `storage.tsdb.retention.size` | Server | Size-based eviction policy for persistent blocks. |
| `--storage.agent.retention.min-time` | **Agent** | Minimum buffer kept when deciding WAL cutoff on each truncation. |
| `--storage.agent.retention.max-time` | **Agent** | Maximum age used to force cutoff when WAL truncates, even if remote falls behind. |
| `--storage.agent.path` | **Agent** | Directory storing the Agent's dedicated WAL. |

Setting server mode's `retention.time=30d` **does not turn the Agent into a 30-day historical server**. Setting `max-time=24h` on the Agent **does not create a 24-hour queryable TSDB** either; it only adjusts how long the WAL is permitted to buffer temporarily.

## 3. What Does the Agent WAL Contain and How Does It Work?

### 3.1. WAL Is Not Just an In-Memory Queue

```mermaid
flowchart TD
  A["Valid scrape"] --> B["Appender: writes samples + series refs"]
  B --> C["Agent WAL on persistent disk"]
  C --> D["Remote WAL reader decodes series/labels"]
  D --> E{"Queue can accept?"}
  E -->|Yes| F["Batch, compress, HTTP send"]
  E -->|Queue full| G["Reader waits, WAL keeps appending"]
  F -->|Success| H["Send progress updated"]
  F -->|Retryable error| I["Backoff and retry"]
  I --> F
  H --> J["Periodic truncation by min/max and watermark"]
  G --> J
  J --> K["Old segments/checkpoints processed/cleaned"]
```

**WAL** (write-ahead log) writes data sequentially to disk, allowing the Agent to replay after restarts and the remote writer to forward in order. The remote queue is a **RAM buffer for sending batches**, not storage for multi-hour outages. When the queue fills, the reader can pause pulling from the WAL; the WAL keeps appending as scrapes run until policy or disk imposes limits.

### 3.2. Records and Series Identity

WAL records can contain:

- Mappings from series references to label sets.
- Float samples with timestamps.
- Native/float histograms, exemplars, and metadata depending on version/protocol.
- Metadata supporting restart and progress replay.

Therefore, WAL size is not simply `n_samples × 8 bytes`. Timestamps, labels/series references, framing, compression, metadata, churn, and WAL segment overhead all affect real size.

### 3.3. WAL Segments and Checkpoints

The Agent WAL is split into multiple segments on disk. During truncation, the Agent can create **checkpoints** holding metadata needed for replay and discard samples older than the cutoff, then clean up superseded old segments. Processing happens by **segments/checkpoints**, not by deleting individual samples at an exact second.

Never set up a cron job running `rm -rf /var/lib/prometheus-agent/wal` to fix disk full: the WAL holds potentially unsent samples, and deleting it arbitrarily destroys the buffer and breaks replay.

### 3.4. "Sent Successfully" Does Not Mean Bytes Vanish Instantly

Introductory Agent docs sometimes describe deleting data once remote write succeeds. Operationally, understand:

1. Success lets the queue watermark/progress **advance**.
2. A **scheduled** truncation picks a cutoff, creates checkpoints, and cleans eligible segments.
3. On-disk WAL usage may stay flat for a while or rise/drop in steps.

Thus `df -h` need not drop immediately after pending reaches 0. Measure WAL usage across multiple truncation cycles; do not treat "disk didn't shrink after 10 seconds" as corruption.

### 3.5. Does Persistent Disk Matter?

Yes. If the Agent WAL sits on an ephemeral container filesystem lost on Pod reschedule, restarts/recreations wipe unsent backlog. A suitable PVC/block filesystem or durable volume lowers risk, though **it never turns the WAL into a long-term backup**.

Both Agent and server TSDB rely on safe persistence, yet never share `--storage.agent.path` between **two Agent writers**. Each Agent replica needs its own WAL directory; pointing two agents to a single RWX PVC does not create HA.

## 4. Two WAL Retention Bounds: `min-time` and `max-time`

### 4.1. Flags to Know

According to current Prometheus CLI docs, published defaults are:

| Agent flag | Default in checked CLI | Meaning |
|---|---|---|
| `--storage.agent.path` | `data-agent/` | Directory storing Agent WAL. |
| `--storage.agent.wal-compression` | `true` | Compress Agent WAL using version-supported mechanism. |
| `--storage.agent.retention.min-time` | **5m** | Keep a minimum recent data buffer when computing truncation cutoff. |
| `--storage.agent.retention.max-time` | **4h** | Maximum age bound considered during truncation, even if remote stalled. |
| `--storage.agent.no-lockfile` | `false` | Default lockfile protects single writer per path. |

These values **may change in future releases**; one Agent doc section still mentions a "two-hour buffer." Whenever they differ, treat `prometheus --version`, `prometheus --help`, and the **effective command line** of your deployment as authoritative for that environment. Never assert one universal default across all versions.

### 4.2. What Does `min-time` Actually Say?

`min-time=5m` **does not** mean "the Agent only keeps 5 minutes of samples." It is a bound used when **computing the cutoff** of a truncation run: keeping a small buffer behind what remote write has already sent and avoiding deleting samples too close to present time.

A wrong interpretation is:

```text
If remote goes down, WAL immediately deletes everything after 5 minutes.
```

This is **false**. When remote stalls, truncation considers the sent watermark and the `max-time` bound; unsent samples can remain buffered much longer than `min-time`, subject to policy and disk space.

### 4.3. What Does `max-time` Actually Say?

`max-time=4h` is an **age threshold cap** when the Agent selects a truncation cutoff. It ensures that when the remote-write reader is stuck, the Agent still **cleans up old WAL** instead of accumulating endlessly until the disk fills.

It **is not**:

- A guarantee that any outage under 4 hours will backfill 100% of samples.
- "Keep exactly 4 hours of WAL and delete each sample in real time."
- A disk quota: the WAL can fill the volume well before reaching 4 hours.
- A guarantee the receiver accepts 4-hour-old samples.
- A way to create a 4-hour local PromQL query history.

Actual safe window also depends on **truncation cadence, retries, backlog, rate limits, receiver timestamp acceptance, `sample_age_limit`, and restart/volume loss risks**.

### 4.4. Why Do Two Docs Say 2h and 4h?

The Agent intro page carries a sentence describing a "two-hour buffer," echoing traditional server-mode remote write descriptions. Meanwhile, the current CLI page lists **4h max-time**, and the Agent source describes a default **truncation frequency** of around two hours.

These are three distinct concepts:

1. "Roughly two hours" in the intro page is a **historical guide/limit description**, not a replacement for release-specific parameters.
2. `max-time=4h` is an **age limit parameter** on the Agent WAL in newer CLIs.
3. **Truncation runs periodically** (roughly every two hours in current source code), so actual cleanup does not necessarily coincide with the exact minute a sample hits `max-time`.

**Correct operational practice:** never base an RPO guarantee on any one of these three figures in isolation; measure via outage tests on your real version, volume, and receiver.

### 4.5. Conceptual Cutoff Selection Model

In current Agent implementations, truncation logic can be approximated conceptually as:

```text
Inputs:
  now               = current time
  lowest_sent       = lowest successful send watermark to consider
  min_time          = retention.min-time
  max_time          = retention.max-time

candidate = max(lowest_sent - min_time, now - max_time)
cutoff    = min(candidate, now - min_time)
          (clamped at 0 with option checks)

Truncate eligible records/segments older than cutoff.
```

**This is an explanatory model**, not an immutable API contract. It shows:

- When remote runs smoothly, the Agent can prune up to the **sent watermark**, preserving a `min-time` cushion.
- When remote stalls, `now - max_time` pushes the cutoff forward, allowing overly old unsent data to be dropped.
- Data too close to present within `min-time` is never deleted.
- Truncation is a **periodic pass over WAL/checkpoints**, not continuous sample-by-sample deletion.

### 4.6. With Multiple Remote-Write Endpoints

An Agent can send to two receivers. In remote-write WAL implementations, calculating the truncation point accounts for **send progress across destinations** using appropriate watermarks.

For example, receiver A is healthy while B loses connectivity: you cannot conclude "A received everything, so the WAL can be deleted safely for B." Still, `max-time` caps infinite retention if B remains broken indefinitely.

**Test on your running version:** how watermarks behave and how adding/removing a `remote_write` entry affects retained data. If B must receive every single sample, size an RPO specifically for B; if B is secondary, do not let B stall overall operations unmonitored.

### 4.7. Example Agent Config Extending the Retention Window

```bash
# Lab example: DOES NOT guarantee surviving an 8-hour outage with zero data loss.
prometheus \
  --agent \
  --config.file=/etc/prometheus/agent.yml \
  --storage.agent.path=/var/lib/prometheus-agent \
  --storage.agent.retention.min-time=5m \
  --storage.agent.retention.max-time=8h \
  --web.listen-address=:9095
```

When raising `max-time`, simultaneously:

- Provision **persistent disk** sized for ingest rate, WAL metadata, and checkpoints.
- Ensure no `sample_age_limit` or receiver policy rejects samples older than you wish to retain.
- Size **catch-up send capacity** after network recovery.
- Monitor disk saturation risk and WAL recovery permissions across restarts.
- Test end-to-end recovery with a receiver able to query those older samples.

Never set a large number and consider the problem solved.

## 5. What Happens During Short vs. Prolonged Disconnects?

### 5.1. 20-Minute Outage Timeline

```text
08:00       Network and receiver healthy, Agent sends steadily.
09:00       Connectivity to receiver drops.
09:00–09:20 Agent keeps scraping, appends samples to WAL.
09:20       Receiver returns, queue resumes retrying/sending.
09:30       Assuming sufficient send throughput, backlog drains.
09:35       Verify remote queries cover samples during the outage window.
```

If all conditions hold—WAL kept the data, disk sufficed, errors were retryable, receiver accepted older timestamps, and catch-up throughput sufficed—data can be **retransmitted after a short outage**. Still, cross-check **each timestamp range** at the receiver, not merely whether queue pending returned to 0.

### 5.2. Prolonged Outage Exceeding Buffer Limits

Suppose effective `max-time` is 4 hours and the receiver is isolated from 09:00 to 17:00.

```text
09:00–13:00    First samples age while Agent continues scraping.
~13:00 onward  Oldest samples exceed max-time age threshold.
Periodic truncation passes: may drop old samples even though unsent.
17:00          Network recovers, Agent holds a recent portion of WAL.
After 17:00    Only validly retained data can be backfilled.
```

There is no "exact minute mark" where sample loss can be guaranteed to occur because truncation runs in batches based on time/watermarks. **However, you must never promise full 8-hour recovery** using only an Agent WAL with 4h max-time.

### 5.3. Outage Phases by Layer

| Phase | Scrape | WAL | Queue | Remote query |
|---|---|---|---|---|
| Normal | Continues | Writes and prunes periodically | Sends steadily | Fresh data present |
| Network down a few minutes | May continue | Grows steadily | Retries/pending rise | No new samples |
| Prolonged network outage | May continue if disk/CPU remain | Data ages; truncation begins per `max-time` | Blocked reader/backlog | Prolonged gap |
| Disk fills prematurely | Ingestion can fail | Cannot append | May not advance | Data loss even on short outage |
| Network returns, fast receiver | Yes | WAL ingests while reader backfills | Backlog shrinks | Old data arrives delayed |
| Network returns, still-slow receiver | Yes | Backlog lingers, risks aging out | Pending keeps rising | Gap may continue |
| Old WAL already truncated | Yes | Old samples gone | Cannot resend lost portion | History stays missing |

### 5.4. Gaps Cannot "Self-Heal" Simply Because the Network Returns

Once samples have been checkpointed/truncated with no other copy stored, the Agent **cannot replay** them. The receiver keeps timestamps of samples it already received and resumes receiving new ones, leaving the middle **blank**.

Additional mechanisms if continuous history is mandatory:

- **Independent** HA Agents sending both replicas with backend deduplication.
- A **guaranteed-persistence spool/queue** or separate pipeline designed for long RPO.
- Receiver/storage supporting backfill from **a source still holding data** (if one exists and the method is supported).
- Monitoring and fast MTTR on network drops before reaching buffer limits.

Never market "WAL = backup." The WAL is a collector's technical buffer.

### 5.5. Restarts and Pod Reschedules During an Outage

Suppose the WAL still holds unsent samples:

- Agent restart **on the same persistent volume** can replay WAL and resume sending per supported mechanics.
- Pod deleted and recreated with `emptyDir` or ephemeral filesystem: WAL is lost, backlog cannot recover.
- Two writers opening `storage.agent.path` simultaneously is a risk independent of network outages; never disable the lockfile.
- WAL corruption, filesystem I/O errors, disk full, or unclean failover can all lose samples.

Thus RPO must factor in **collector/volume failure**, not just network outage duration.

## 6. Estimating WAL Disk Size and Survivable Outage Window

### 6.1. Formula for Estimating Buffered Sample Count

Let:

```text
r = ingest rate in samples/s into Agent WAL
T = duration needing unsent data retained, in seconds
S = effective WAL bytes/sample measured in practice
M = metadata, series churn, segments, checkpoints, filesystem overhead

Disk_required ≈ r × T × S + M
```

**S is not the 1–2 bytes/sample of compressed Prometheus TSDB blocks**. Agent WAL has a different format and retention lifecycle; sample types, series refs, labels, histograms, compression, and churn vary bytes/sample widely. Measure **real WAL size across multiple windows** to estimate S instead of promising 1–2 B from persistent TSDB blocks.

### 6.2. Example: 20,000 samples/s Buffered for Four Hours

Suppose (illustrative only):

```text
r = 20,000 samples/s
T = 4h = 14,400s
S = 30 effective WAL bytes/sample (assumed after measurement)

Samples pending ≈ 20,000 × 14,400 = 288,000,000
WAL bytes       ≈ 288,000,000 × 30 = 8,640,000,000 B
                ≈ 8.64 GB decimal ≈ 8.05 GiB
```

**8.05 GiB is NOT a sufficient volume allocation!** Add headroom for:

- Temporary WAL segmentation/checkpoint duplication during truncation.
- Label and series churn spikes.
- Metadata, histograms, exemplars if used.
- Filesystem metadata, logs, and any co-located files on the mountpoint.
- Higher `S` values as workloads evolve.
- Actual catch-up time extending beyond the outage duration.

Deploying on a 10 GiB PVC based strictly on that figure risks running out of space before the network returns.

### 6.3. Impact of Scrape Interval and Cardinality

Suppose there are 300,000 active series, each emitting one sample every 15s:

```text
300,000 series / 15s = ~20,000 samples/s
```

Real measurements can differ because:

- Different targets use different scrape intervals.
- Metrics appear conditionally; some series churn rapidly.
- `metric_relabel_configs` drops samples **before Agent WAL append**.
- Remote `write_relabel_configs` drops samples **after Agent WAL**, without shrinking WAL appends.
- Native histograms have different sizes from float samples.
- Exporters adding high-cardinality labels like `request_id` or `pod_uid` inflate series reference/metadata records.

Hence `sum(scrape_samples_post_metric_relabeling) / scrape_interval` is only an approximation depending on labels/targets; measure appended samples on the Agent itself when available and compare against remote samples-in rates.

### 6.4. Does WAL Compression Help?

`--storage.agent.wal-compression=true` is the default in the inspected modern CLI. Compression can lower on-disk bytes at the cost of CPU, with efficiency depending on data shape.

Example:

```bash
prometheus \
  --agent \
  --storage.agent.path=/var/lib/prometheus-agent \
  --storage.agent.wal-compression=true \
  --config.file=/etc/prometheus/agent.yml
```

Do not assume compression guarantees the WAL stays ≤ a fixed fraction of raw data. Measure write bandwidth, CPU, disk bytes, and WAL replay speed on the actual version.

### 6.5. Extra Disk Needed When Raising `max-time`

At the same ingest rate and bytes/sample, raising `max-time` from 4h to 8h can nearly **double the outage-related data working set** during prolonged receiver downtime. Yet raising `max-time` **neither improves receiver catch-up capacity nor makes the receiver accept older timestamps**.

**Three separate budgets**:

| Budget | What to measure | If insufficient |
|---|---|---|
| **WAL disk** | Samples/s, bytes/sample, retention horizon, checkpoint overhead | Disk full, append errors, backlog loss. |
| **Remote send throughput** | Sustained successful samples/s while draining backlog | Backlog never shrinks, old samples age out. |
| **Remote receiver acceptance** | Accepted time window, rate limits, auth, quotas, series labels | Samples rejected even with WAL intact and network restored. |

### 6.6. Calculating Backlog Catch-Up Time

Suppose:

```text
r_in   = 10,000 samples/s (Agent keeps scraping)
T_down = 90m = 5,400s
B      = r_in × T_down = 54,000,000 unsent samples
r_out  = 25,000 samples/s (receiver ingests successfully after network returns)
Net drain capacity = r_out - r_in = 15,000 samples/s

T_catchup ≈ B / (r_out - r_in)
          = 54,000,000 / 15,000
          = 3,600s = 1h
```

Conditions:

- `r_out` is **actual successful throughput**, not theoretical `max_samples_per_send × max_shards`.
- `r_out > r_in`; if `r_out ≤ r_in`, backlog **cannot shrink** sustainably.
- No abnormal drops/retries or source rate spikes.
- Samples remain present and the backend accepts their timestamps.

Total time from outage start to full backlog clearance in this example is ~2.5h; even this does not guarantee zero sample loss—check version retention/truncation and disk health.

### 6.7. When the Receiver Is Only Slightly Faster Than the Source

Keep `B = 54 million samples`, but the receiver only sustains 12,000/s:

```text
Net drain = 12,000 - 10,000 = 2,000 samples/s
T_catchup ≈ 54,000,000 / 2,000 = 27,000s ≈ 7.5h
```

An initial 90-minute backlog can take over seven hours to drain. **During that drain, unsent samples keep aging**, so an Agent with 4h `max-time` risks pruning unsent samples or hitting multiple truncation cycles before catching up.

Capacity planning must therefore verify **outage duration + drain speed**, not merely "WAL holds 4h so a 90m outage is safe."

### 6.8. Quick Scenario Table

| `r_in` | `T_down` | Backlog `B` | Recovery `r_out` | Theoretical drain |
|---:|---:|---:|---:|---:|
| 5,000/s | 30m | 9 million | 15,000/s | 15 minutes |
| 10,000/s | 90m | 54 million | 25,000/s | 60 minutes |
| 10,000/s | 90m | 54 million | 12,000/s | 450 minutes (7.5h) |
| 10,000/s | 90m | 54 million | 10,000/s | Cannot drain backlog |
| 10,000/s | 90m | 54 million | 8,000/s | Backlog keeps growing |

These figures **exclude retry delays and truncation/drops**, so use them for **planning**, not as proof of zero data loss.

## 7. Remote-Write Shards and RAM Queues: Do Not Turn Queues into Disk WAL

### 7.1. What Is the Queue?

Each remote-write destination has a queue manager with multiple **shards**. Each shard holds a RAM buffer and sends HTTP batches. Processing rate depends on shard count, batch size, latencies, receiver quotas, and per-series sample ordering constraints.

```text
Agent WAL
    │
    ▼
WAL reader
    │
    ├── shard 0: [RAM queue] → batches → receiver
    ├── shard 1: [RAM queue] → batches → receiver
    ├── shard 2: [RAM queue] → batches → receiver
    └── ... per load and max_shards
```

When queues fill, the reader **cannot keep pulling** all samples from the WAL; unsent samples remain in the WAL until bounded by retention or disk.

### 7.2. Key Parameters

| `queue_config` | Impact | Watch out for |
|---|---|---|
| `min_shards` | Minimum shard count | Too high adds needless overhead. |
| `max_shards` | Parallelism ceiling | Raising can push receiver past quota, inflate RAM, and trigger retry storms. |
| `capacity` | RAM samples per shard before reader blocks | Not multi-hour outage storage. |
| `max_samples_per_send` | Max samples in one batch request | Larger batches raise throughput but increase latency/memory or risk rejection. |
| `batch_send_deadline` | Wait ceiling to flush partial batches | Balances batch efficiency vs. delay. |
| `min_backoff` / `max_backoff` | Exponential retry backoff bounds | Cannot fix bad credentials or permanent receiver rejections. |
| `retry_on_http_429` | Retry HTTP 429 when config supports it | Experimental per current docs, default false; does not bypass rate limits/backoff. |
| `sample_age_limit` | **Drops aged samples** right in queue when set | Can lose data **before Agent WAL `max-time`**. |

### 7.3. `sample_age_limit` Is an Independent Source of Sample Loss

Per Prometheus configuration documentation:

```yaml
remote_write:
  - name: central
    url: https://metrics.example.invalid/api/v1/write
    queue_config:
      sample_age_limit: 1h
```

This is an **anti-example if you need to backfill a 90-minute outage**. Even if the Agent WAL retains older samples, the queue **refuses to send samples older than 1 hour** per policy. The default is `0s` (no queue-level age cutoff) in the documented version.

**Conclusion:** when debugging "WAL was large enough yet remote still missed data," check **both Agent WAL retention and queue `sample_age_limit`**; receiver retention/too-old rejections can also apply.

### 7.4. HTTP Status Codes and Retryability

- HTTP 5xx/network errors are typically retryable per remote writer policy, though check code paths/versions.
- HTTP **429 rate limits** are not necessarily retried if `retry_on_http_429=false` (default in checked docs).
- HTTP **401/403** from invalid auth: adding shards fixes nothing; fix credentials/permissions.
- HTTP **400** due to label formats, too-old samples, or out-of-order: typically non-retryable.
- Receivers may return partial acceptance/validation details under protocol v1/v2: check metrics/logs and actual acceptance behavior.

Never conclude "every HTTP error stays in the WAL so it will send eventually." Some failures are **dropped or never retried**, and even retryable errors are bounded by disk/time/delivery windows.

### 7.5. When Should You Increase Shards?

Only consider raising `max_shards` when:

1. The receiver has capacity to handle more parallel requests.
2. Queue backlog grows due to low sender throughput, not a completely down network.
3. Sender CPU/RAM and network have headroom.
4. Telemetry tracks desired vs. current shards and request latency.
5. No rising 429/503 errors from an overloaded receiver.

If the receiver enforces a 10,000 samples/s quota while the source produces 15,000/s, adding parallelism only triggers **more 429s**, without raising net throughput above quota.

### 7.6. Estimating Queue RAM and Configuration Ceilings

An intuition check:

```text
max_shards=50
capacity=10,000
max_samples_per_send=2,000
50 × (10,000 + 2,000) = 600,000 sample slots across queues+batches
```

This **is not a RAM byte measurement**, because a slot holds more than one float; memory also contains series label caches, objects, metadata, and Go runtime overhead. Still, it shows shards and capacity **multiply together** and can consume substantial RAM.

During prolonged outages, **persistent WAL** is the primary buffer; never use multi-million-sample RAM queues to replace WAL.

## 8. Persistent Volumes, Disk Limits, and Preserving WAL Across Restarts

### 8.1. Why Does the Agent Need Persistent Storage?

Having no TSDB blocks does not mean the Agent needs no disk. The Agent appends samples to the WAL and uses it to recover from crashes and hold backlog during outages. For low-RPO data, the WAL directory must survive container/Pod replacement under your chosen topology.

Example:

```text
VM/Node A
  /var/lib/prometheus-agent/ → suitable local filesystem, single Agent writer

Container
  /data-agent/               → persistent volume

Kubernetes
  Pod agent-0                → dedicated PVC for agent-0
  Pod agent-1                → dedicated PVC for agent-1
```

If `--storage.agent.path` sits on `emptyDir`, the WAL may survive container **restarts within the same Pod** depending on lifecycle, yet deleting/recreating the Pod wipes `emptyDir`. If using only the container writable layer, recreating the container loses the WAL. Never treat such setups as durable spooling.

### 8.2. Local Filesystem and the Single-Writer Model

The WAL write path requires proper filesystem semantics, disk I/O, and enforcing **one writer per directory**. Never use NFS/EFS or unsupported shared filesystems for local WAL expecting database consistency/throughput. If using a network-attached **block volume** formatted with ext4/XFS and mounted single-writer, verify driver/durability/fencing.

For HA, never point two Agents to a shared RWX PVC and disable `--storage.agent.no-lockfile`. That is neither load balancing nor replication.

### 8.3. Monitor the Real Filesystem, Not Just Retention Flags

```bash
# Read-only inspection commands on an authorized lab/host.
findmnt -T /var/lib/prometheus-agent
df -h /var/lib/prometheus-agent
df -i /var/lib/prometheus-agent
du -sh /var/lib/prometheus-agent
```

In containers, `/var/lib/prometheus-agent` inside the container maps to an underlying host/volume mountpoint. Measure the actual backing filesystem and free space at the managed layer.

Specifically watch **free bytes and free inodes**, not merely PVC quota. WAL/checkpoints can create many files and temporarily consume extra space during cleanup cycles.

### 8.4. Disk Full Causes Problems Before Reaching `max-time`

When the disk fills:

- WAL appends can fail, losing newly ingested data or causing operational errors.
- The Agent can crash/become unready; scraping breaks.
- The remote queue cannot ship samples that were never successfully persisted.
- Restarting onto the same full volume solves nothing.
- Truncation may require I/O/temporary space and will not instantly heal every scenario.

**Never increase `max-time` when the volume is nearly full.** Expand storage first, intentionally trim source cardinality, and diagnose why backlog is climbing.

### 8.5. Changing `max-time` Does Not Recreate Deleted Samples

Suppose the Agent truncated samples older than 4 hours during an outage. Afterward you raise `max-time=24h`; lost data does not resurrect.

The new policy applies only to data **still present** and future samples. Backfilling requires an independent historical source (Server TSDB, another backend, logs, and a supported backfill path).

### 8.6. Volume Snapshots Do Not Replace a Backfill Pipeline

A filesystem snapshot of an Agent WAL can help in technical recovery if taken consistently and replay-tested, yet:

- WAL is not a storage/query format for multi-day historical demands.
- A snapshot captures **queue/WAL state at one instant**, not guaranteed coverage of all sent or unsent samples elsewhere.
- Restoring an old WAL snapshot onto a live Agent risks duplicate/out-of-order errors or incorrect replay; never do this directly in production.
- If the remote receiver rejects old samples, backing up the WAL still won't enable backfill.

Always define RPO and receiver-side restore procedures rather than equating WAL copies with historical metric backups.

## 9. Monitoring Agent Health and Remote-Write Backlog

### 9.1. Rule: Agent Does Not Compute PromQL Itself

PromQL examples in this section **do not run on the Agent's query API**. They must be evaluated by:

1. An independent monitoring Prometheus server scraping the Agent's `/metrics`.
2. A PromQL-capable remote backend receiving **Agent self-monitoring metrics**.
3. A rule evaluator compatible with those series.

If you choose only (2) and the `remote_write` link breaks, the very metrics reporting "Agent cannot send" get **stuck inside the WAL**. Hence **out-of-band** monitoring in another edge/region or an external probe off the data path is critical.

### 9.2. Self-Scrape Does Not Mean Alerting Exists

You can add a self-scrape job:

```yaml
scrape_configs:
  - job_name: agent-self
    static_configs:
      - targets:
          - localhost:9095
```

When the Agent scrapes its own `/metrics`, self-metrics become samples entering the Agent WAL for `remote_write`. However:

- The Agent still **runs no alerting rules**.
- When the remote link drops, self-metrics stop updating at the backend.
- Ensure `--web.listen-address=:9095` matches the example config; in real environments the port may vary.
- A remote dashboard showing "no new samples" cannot tell whether the Agent died or the network died; you need reachability probes/independent observation.

### 9.3. Key Metrics to Look For on Agent `/metrics`

Common remote-write metrics in recent Prometheus versions:

```promql
# Samples waiting in queue shards.
prometheus_remote_storage_samples_pending

# Samples successfully sent remotely, per destination.
rate(prometheus_remote_storage_samples_total[5m])

# Samples failed (non-recoverable), retried (recoverable), dropped.
rate(prometheus_remote_storage_samples_failed_total[5m])
rate(prometheus_remote_storage_samples_retried_total[5m])
rate(prometheus_remote_storage_samples_dropped_total[5m])

# Latest sample timestamp enqueued and latest sent timestamp:
prometheus_remote_storage_queue_highest_timestamp_seconds
prometheus_remote_storage_queue_highest_sent_timestamp_seconds

# Active shards used and desired shard count.
prometheus_remote_storage_shards
prometheus_remote_storage_shards_desired

# Bytes sent after compression.
rate(prometheus_remote_storage_bytes_total[5m])
```

**Warning on metric names and labels:** Names/labels can differ across versions; some versions expose `retried_samples_total` or organize remote metrics differently. Read the actual `/metrics` of your running binary and check labels like `remote_name` and `url` (if present) rather than copying queries unverified.

### 9.4. Delay Computed from Last Successfully Sent Timestamp

```promql
time()
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds{
  remote_name="central"
}
```

A result of `600` means the last sent sample has a timestamp roughly **600 seconds** behind evaluation time, provided the metric is meaningful and >0.

**Misleading edge cases:**

- At startup, the timestamp may be `0` before any send → `time()-0` yields a massive number; guard with >0 and compare with pending/uptime.
- If filters only keep a metric emitted every few hours, a high send age can be **normal**.
- This tracks **sample timestamp**, not necessarily network ACK wall-clock time.
- If monitoring queries only the remote backend, this metric's data may go **stale** during a link outage.

### 9.5. Gap Between Latest Enqueued and Latest Sent Timestamps

```promql
prometheus_remote_storage_queue_highest_timestamp_seconds{
  remote_name="central"
}
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds{
  remote_name="central"
}
```

When both metrics exist and >0, a large growing delta indicates **the queue is falling behind incoming data**. It does not necessarily equal exact "seconds about to be lost," since queue backlog depends on ordering, shard assignment, metric filtering, and watermarks.

### 9.6. Reading Each Metric in Proper Units

| Metric | Type | Unit | Valid conclusion |
|---|---|---|---|
| `...samples_pending` | Gauge | Samples | How many samples are pending in queue shards. |
| `...samples_total` | Counter | Samples | Cumulative successful sends; take `rate` for samples/s. |
| `...samples_failed_total` | Counter | Samples | Non-retryable failed samples; investigate data loss. |
| `...samples_retried_total` | Counter | Samples | Retries occurring; check duration and trend. |
| `...samples_dropped_total` | Counter | Samples | Dropped by reason; intentional relabel or data loss. |
| `...queue_highest_sent_timestamp_seconds` | Gauge | Unix seconds | Timestamp of latest sent sample (not a duration). |
| `...shards_desired` | Gauge | Count | Parallelism desired by queue manager. |
| `...bytes_total` | Counter | Bytes | Wire bytes sent; take rate for bytes/s. |

If a monitor predicts WAL expiry based **solely on `samples_pending`**, it misses samples still sitting in the WAL not yet read into the RAM queue. Combine **timestamp lag, WAL/disk usage, and queue state**.

### 9.7. Checking Agent Scrape Health

`up{job="node"}` is generated by Prometheus while scraping targets. If the Agent still scrapes nodes while the central link is down, `up=1` samples sit in the WAL without reaching the remote yet.

An edge Prometheus observer can scrape Agent `/metrics` to verify the **Agent process is up**; that still does not confirm all targets scraped cleanly or remote accepted them.

Complete failure detection requires at least three layers:

- **Scrape success:** target health / scrape metrics.
- **Agent storage health:** writable WAL path, free disk/inodes, zero errors.
- **Remote delivery health:** pending, lag, failed/dropped/retried, receiver query freshness.

### 9.8. Monitoring Disk via Host Metrics

Example Node Exporter on a **host** with the Agent volume mounted at `/var/lib/prometheus-agent`:

```promql
node_filesystem_avail_bytes{mountpoint="/var/lib/prometheus-agent"}
/
node_filesystem_size_bytes{mountpoint="/var/lib/prometheus-agent"}
```

This only holds if the **real `mountpoint` label** matches that path. On Kubernetes, a volume mounted at `/var/lib/prometheus-agent` inside a Pod has a different host mountpoint; check kubelet/PVC metrics or map the real path rather than running an empty query and assuming disk is fine.

An Agent does not necessarily expose a fixed WAL-bytes metric across every version. When no explicit volume metric exists, use Node Exporter/kubelet and log monitoring; evidence-based measurement beats **inventing metric names**.

### 9.9. Minimum Dashboard Table

| Panel | Query/data source | What to watch |
|---|---|---|
| Last successfully sent sample age | `time()-...queue_highest_sent_timestamp_seconds` | How far behind is delivery? |
| Queue input-to-output lag | Latest enqueued − latest sent | Is lag growing continuously? |
| Samples pending | `prometheus_remote_storage_samples_pending` | Is receiver slow/blocked? |
| Failed / retried / dropped by reason | Counter rates | Non-retryable errors, retries, intentional drops? |
| Agent WAL filesystem free | Node/PVC metrics | Will disk fill before `max-time`? |
| Agent process/target health | Observer scrapes `/metrics`, target state | Still scraping cleanly? |
| Receiver accepted sample rate | Remote backend metrics/queries | How much is receiver actually ingesting? |
| Remote last-series freshness | PromQL from remote backend | Any gaps in critical series? |

In production, place alerts on a **system able to observe the Agent even when the remote link breaks**. If an independent path is impossible, at minimum use a dead-man's switch/blackbox observation and document detection limits explicitly.

## 10. Designing Early Alerts Before Data Loss Occurs

### 10.1. Alerts Must Have a Real Place to Evaluate

Never place alerting rules inside the Agent expecting the Agent to evaluate them. The rules below belong on a **Prometheus server or backend rule evaluator** receiving self-monitoring metrics over a working path.

Example:

```yaml
groups:
  - name: agent-remote-write-health
    interval: 1m
    rules:
      - alert: AgentRemoteWriteQueueBacklog
        expr: |
          prometheus_remote_storage_samples_pending{
            remote_name="central"
          } > 100000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Agent remote-write queue has a prolonged backlog"
          description: "Check sample lag, failed/retried, and WAL disk; threshold is illustrative."

      - alert: AgentRemoteWriteFailedSamples
        expr: |
          increase(
            prometheus_remote_storage_samples_failed_total{
              remote_name="central"
            }[10m]
          ) > 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Remote-write encountered non-retryable failed samples"
          description: "Check receiver rejection/auth/schema/too-old samples."
```

Thresholds like 100,000 samples and 10 minutes **are illustrative only**. For an Agent ingesting 500,000 samples/s, 100,000 pending may be normal; for one ingesting 100/s, it is alarming. Prefer alerting on **timestamp lag, backlog rate of change, and time remaining until retention limits**.

### 10.2. Alerting on Last Sent Sample Age

```yaml
- alert: AgentRemoteWriteNoRecentSamples
  expr: |
    (
      time()
      -
      prometheus_remote_storage_queue_highest_sent_timestamp_seconds{
        remote_name="central"
      }
    ) > 600
    and
    prometheus_remote_storage_queue_highest_sent_timestamp_seconds{
      remote_name="central"
    } > 0
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Over 10 minutes since last sent sample"
```

This rule **requires context**: do not use verbatim if an Agent only forwards sparse metrics or scheduled bursts. The `>0` condition avoids false alarms at initial timestamp 0, yet if **zero samples have been sent since startup**, this rule stays silent. Add an **expected-activity** check or separate bootstrap alert for that case.

A strong design compares latest sent against **latest enqueued** when sample flow is expected, paired with probes on the Agent/remote endpoint to pinpoint which side failed.

### 10.3. Low Disk Alert

```yaml
- alert: AgentWALFilesystemLow
  expr: |
    (
      node_filesystem_avail_bytes{
        mountpoint="/var/lib/prometheus-agent"
      }
      /
      node_filesystem_size_bytes{
        mountpoint="/var/lib/prometheus-agent"
      }
    ) < 0.15
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "Agent WAL filesystem has under 15% available space"
```

This rule is accurate **only when the mountpoint is verified**. Add absolute byte thresholds and usage forecasting rather than treating 15% of 1 TiB like 15% of 10 GiB. Even when the Agent is down, the observer should still read Node/PVC filesystem metrics.

### 10.4. "No Data" Must Also Be Monitored

A rule such as:

```promql
rate(prometheus_remote_storage_samples_total[5m]) == 0
```

produces no output when **all sender metrics go stale**, so the alert may never fire. There is no vector element with value `0`. Use an **expected inventory** of Agent processes/targets at the observer to catch missing series, and verify **the alerting pipeline itself** (alert receivers, silences, dead-man's switch).

### 10.5. Ideally Maintain at Least Two Signal Channels

```text
Agent -- remote_write --> Central backend --> Remote lag alerts
   │
   └--- out-of-band probe/scrape ---> Edge/independent monitor
                                   → Alerts: Agent unreachable / no disk
```

With only the first path, a network break blinds Central to both **application telemetry** and **self-monitoring telemetry**. An edge probe, independent management connection, or partition-resilient Alertmanager mitigates silent failures.

## 11. Runbook A: Brief Remote Endpoint Disconnect

### 11.1. Failure Classification

Identify via three observation groups:

- **Agent scrapes still run:** local self-metrics/logs and target status stay valid.
- **Remote sends fail:** retries climb, highest-sent timestamp stalls, queue grows.
- **Disk remains sufficient:** WAL keeps buffering samples without append failures.

Never treat `up{job="agent"} == 1` at the receiver as proof the link is healthy, as that sample may be a **stale historical value** from before the link dropped.

### 11.2. Safe Response Steps

1. Confirm when the outage started, which endpoint/tenant is impacted, and whether other remote destinations still work.
2. Inspect Agent process/health and scrape targets over an **active observation path**.
3. Inspect remote-write queue pending, latest sent timestamp, retries, failed, and dropped.
4. Check remaining WAL disk bytes/inodes and growth rate.
5. Check DNS, routing, TLS handshakes, proxies, egress ACLs, and endpoint availability.
6. On HTTP 429/503, coordinate receiver capacity/rate limits instead of merely raising shards.
7. Avoid repeatedly restarting the Agent; restarts do not fix the network and complicate replay/truncation.
8. Once network returns, monitor **drain throughput** and confirm the receiver receives missing timestamps.
9. Document actual RPO and when queue backlog returned to normal.

### 11.3. When Not to Change Retention Immediately

If the outage is expected to last minutes, plenty of disk remains, and effective `max-time` covers recovery, raising retention impulsively adds little value. Prioritize **ensuring queue recovery and sufficient remote throughput**.

Config edits during receiver downtime should have a clear goal, compatibility checks, and rollback. Config reloads/restarts at sensitive moments can prolong recovery.

## 12. Runbook B: Prolonged Disconnect or Very Slow Receiver Recovery

### 12.1. Estimating the Deadline Before Data Loss Risk

During multi-hour outages:

1. Identify `max-time` and truncation cadence **for the running binary**, not from generic "Agent has 2/4 hours" lore.
2. Determine the timestamp of the **oldest unsent sample** if metrics/checkpoint info permit; track latest-sent and recognize limits.
3. Measure WAL disk usage, free space, and growth rate.
4. Estimate accumulated backlog `B` and net drain capacity upon receiver recovery.
5. Check `sample_age_limit`, receiver too-old rejections, and destination retention/quotas.

Two practical deadlines:

```text
Deadline A: disk full or crash → cannot append new samples.
Deadline B: age-retention cutoff → old samples get truncated.

Loss occurs whichever of A or B hits first; other limits like
sample_age_limit or receiver rejections may also apply.
```

### 12.2. Actions You Can Take

- Prioritize restoring network connectivity and receiver ingestion.
- If safe to grow disk, **expand the persistent volume before it fills**.
- If the receiver is recovering yet too slow, coordinate increasing receiver capacity appropriately or sender shards when backed by evidence.
- Where policies allow, trim **unnecessary new ingestion** at the source to slow backlog growth; evaluate lost visibility per metric.
- Consider raising `retention.max-time` on supported versions **before old samples are pruned**, alongside adding disk and accepting WAL/replay risk; never promise 100% preservation.
- If approaching an unrecoverable limit, communicate **potential remote data loss** early and record gap timestamps.

### 12.3. Actions to Avoid

- Never `rm -rf` WAL/checkpoints to "free disk temporarily."
- Never mount two Agents onto one WAL dir to create a "backup."
- Never raise `max_shards` endlessly while the receiver returns 429s.
- Never simultaneously alter remote protocol, credentials, filters, shard settings, and Agent version mid-outage.
- Never assume `sample_age_limit=1h` fits an 8-hour outage backfill goal.
- Never report "zero data loss" merely because the Agent process is Running.

### 12.4. If Samples Were Already Truncated

Once the WAL no longer holds needed samples, actions like:

```text
restart Agent
increase max-time
increase queue capacity
reconnect network
```

**cannot recover** lost samples. Backfilling requires another source that retained them plus a receiver supporting historical timestamp ingestion cleanly; otherwise accept the gap and update SLO/data-completeness records.

### 12.5. Assessing Data Loss Window After Recovery

On the remote backend, inspect:

- `count_over_time(up{job="node"}[...])`: raw sample count per target/time range.
- `present_over_time(metric[...])`: at least one raw sample in the window?
- `absent_over_time(metric[...])`: completely missing across a window?
- Expected targets/metrics inventory so **completely vanished series** are not overlooked.
- Sample counts before, during, and after the outage; compare against **expected scrape interval** accounting for scrape failures/staleness.

Never use `up==0` on the remote backend as an accurate proxy for "receiver lost data"; during a remote outage, `up` itself may simply be **absent** at those timestamps.

## 13. Runbook C: Agent WAL Disk Full, Restart Loops, or Corrupt WAL

### 13.1. Symptoms

Logs may show:

```text
no space left on device
cannot write WAL/checkpoint
failed to truncate WAL
WAL replay error
failed append
permission denied on agent storage directory
```

These are **illustrative error patterns**, not mandatory verbatim log lines for any single version.

### 13.2. Diagnostic Path

1. Verify actual `--storage.agent.path`, file ownership, and volume mount; ensure it did not fall back to container root.
2. Check `df -h`, `df -i`, and I/O errors via host monitoring tools.
3. Record remote outage state, pending backlog, last sent timestamp, and retention settings.
4. Check whether the Agent is CrashLooping or still replaying WAL after restart.
5. Confirm only **one Agent writer** holds the directory open (lockfile).
6. If feasible, expand the volume and fix backend/ingest bottlenecks to drain backlog.
7. Never wipe WAL casually; if recovery requires destructive action, obtain RPO loss approval and preserve a copy for analysis.
8. Upon restart, verify Agent health, remote queue, receiver queries, and sample-loss timestamps.

### 13.3. When to Avoid Restarting

A running Agent during a remote outage may still append to WAL properly. Repeatedly restarting simply because backlog is rising:

- Fixes neither receiver DNS/auth/TLS.
- Adds CPU/disk I/O during WAL replay.
- Briefly interrupts scraping.
- With ephemeral volumes, wipes the entire WAL.

Restart only with a clear objective (config/bug fix, approved recovery) after checking storage state.

### 13.4. Do Not Break the Lockfile

If a new Agent reports the data directory is locked, never enable `--storage.agent.no-lockfile` so two writers share the WAL. Investigate the old process, bind mount/PVC mapping, and failover fencing. Avoid turning a data-protection guard into corruption.

### 13.5. Distinguishing Disk Full from Retention Pruning

- **Disk full:** the Agent fails to append or start properly.
- **Retention truncation:** the Agent **keeps scraping normally** while aged unsent samples are pruned.

Zero disk-full warnings **does not prove** zero samples were lost to retention. Conversely, a large `max-time` **does not prove** the WAL cannot fill the disk.

## 14. Kubernetes and Docker: Preserving WAL Across Pod/Container Lifecycles

### 14.1. High-Risk Data Loss Scenario

```text
Pod edge-agent-0:
   Agent WAL → emptyDir (no PVC)

09:00 remote down, WAL begins growing.
09:30 rolling update, old Pod deleted.
09:31 new Pod created with fresh emptyDir.
09:31 old WAL gone, even though outage was only 30 minutes.
```

Here backlog is lost due to **volume lifecycle**, not `max-time`. Raising retention to 24h does nothing if the WAL directory gets wiped on every deploy.

### 14.2. Kubernetes Pod with Dedicated PVC

An illustrative manifest (incomplete for production deployment):

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: edge-prometheus-agent
spec:
  serviceName: edge-prometheus-agent-headless
  replicas: 1
  selector:
    matchLabels:
      app: edge-prometheus-agent
  template:
    metadata:
      labels:
        app: edge-prometheus-agent
    spec:
      containers:
        - name: agent
          image: prom/prometheus:v3.11.0
          args:
            - "--agent"
            - "--config.file=/etc/prometheus/agent.yml"
            - "--storage.agent.path=/agent-wal"
            - "--storage.agent.retention.min-time=5m"
            - "--storage.agent.retention.max-time=8h"
            - "--web.listen-address=:9095"
          ports:
            - name: metrics
              containerPort: 9095
          volumeMounts:
            - name: config
              mountPath: /etc/prometheus
              readOnly: true
            - name: agent-wal
              mountPath: /agent-wal
      volumes:
        - name: config
          configMap:
            name: edge-agent-config
  volumeClaimTemplates:
    - metadata:
        name: agent-wal
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-block
        resources:
          requests:
            storage: 30Gi
```

This is a **structural example**, assuming ConfigMap, Headless Service, security policies, suitable block StorageClass, scrape/secret permissions, required selectors, CPU/RAM resources, and pod placement strategy exist. **Never assume a 30Gi PVC suffices for an 8h outage**: calculate `samples/s × bytes/sample + overhead`.

Replace the example image tag with an approved, tested release; never copy hardcoded tags as "latest production."

### 14.3. One Agent Writer per WAL Directory

`ReadWriteOnce` (RWO) mounts read-write on one node and **does not necessarily block two Pods on the same node** from mounting one PVC. `ReadWriteOncePod` (RWOP) enforces stricter single-Pod binding when supported by the CSI. Still, neither **replaces** the rule of **one writer per WAL directory**.

For two HA replicas:

```text
agent-0 → PVC agent-wal-agent-0 → WAL A
agent-1 → PVC agent-wal-agent-1 → WAL B
```

Never:

```text
agent-0 ┐
        ├─> shared RWX PVC → same WAL path
agent-1 ┘
```

Successfully mounting an RWX PVC does not turn Agent WAL into a clustered database.

### 14.4. DaemonSet vs. StatefulSet

- **DaemonSet** fits one collector per node, yet `hostPath`/node-local data is tied to a specific node. If a node is replaced, old WAL on that node does not follow the Pod to another node. Plan downtime/RPO accordingly.
- **StatefulSet + `volumeClaimTemplates`** provides stable ordinal identity/PVCs, suiting certain Agent sharding/HA designs. Still requires scheduling/fencing and volume capacity management.
- **Deployment + `emptyDir`** is simple, yet Pod recreation wipes pending WAL; acceptable only if RPO explicitly permits it.

No controller automatically turns Agent into a durable multi-region collector. Choose based on target topology, retention needs, and volume recovery capabilities.

### 14.5. When a Pod Restarts During Remote Downtime

Checks:

1. Is `--storage.agent.path` still backed by the same persistent volume after restart?
2. Did the Agent replay WAL cleanly with zero corruption logs?
3. Are two writers running concurrently on the same path?
4. Do queue metrics advance after recovery?
5. Do remote queries show samples from before and after the restart?

A "Running" Pod is necessary, not sufficient, to conclude backlog was handled.

### 14.6. Docker Compose Persisting WAL via Named Volume

Example Agent:

```yaml
services:
  edge-agent:
    image: prom/prometheus:v3.11.0
    command:
      - "--agent"
      - "--config.file=/etc/prometheus/agent.yml"
      - "--storage.agent.path=/agent-wal"
      - "--storage.agent.retention.max-time=8h"
      - "--web.listen-address=:9095"
    ports:
      - "9095:9095"
    volumes:
      - "./agent.yml:/etc/prometheus/agent.yml:ro"
      - "agent-wal-data:/agent-wal"
    restart: unless-stopped

volumes:
  agent-wal-data: {}
```

Verify the named volume driver is not an unsupported network filesystem and no other container writes to the same mount. On a single Docker host, host failure remains a single failure domain; named volumes are not backups.

## 15. HA Agents, Multiple Remote Destinations, and Dedup

### 15.1. Two Agents on Two Nodes Scraping Together

```mermaid
flowchart LR
  T["Edge targets"] --> A["Agent A: WAL A"]
  T --> B["Agent B: WAL B"]
  A -->|remote_write| C["Central backend"]
  B -->|remote_write| C
  C --> D["Query/ingestion HA dedup"]
```

HA Agents reduce data-loss risk if one process/node/WAL fails, yet **both** remain exposed if sharing one network link or a bad configuration.

### 15.2. External Labels to Distinguish Replicas

```yaml
# Agent A
global:
  external_labels:
    cluster: edge-a
    replica: agent-a

# Agent B uses its own config:
# global.external_labels.replica: agent-b
```

Adding `replica` informs the receiver/query layer that two parallel streams exist. **Never strip `replica` via `labeldrop` assuming that deduplicates.**

If the receiver keeps both streams and a query runs:

```promql
sum(rate(http_requests_total[5m]))
```

across both replicas, traffic can be **double-counted**. HA deduplication is required at the receiver or global query tier; solutions may require matching `cluster/replica` label pairs.

### 15.3. Two Remote Endpoints and Shared Retention Bounds

Agent configured with:

```yaml
remote_write:
  - name: central_primary
    url: https://primary.example.invalid/api/v1/write
  - name: central_secondary
    url: https://secondary.example.invalid/api/v1/write
```

One endpoint healthy, one endpoint down:

- The sender maintains **independent queue managers and retries** per endpoint.
- The WAL is one local source read for remote destinations, not an independent long-term backup per receiver.
- Retention/cleanup progress accounts for watermarks and `max-time`; a long-down endpoint can still lose its own samples.
- If send policies differ via `write_relabel_configs`, expected sample counts and lag differ between endpoints.

Never look at primary success and assume secondary received everything.

### 15.4. One Endpoint Is Not Automatically a Failover for the Other

Declaring two `remote_write` entries typically means **sending to both in parallel**, not automatically "send to B only when A fails." Active/passive failover must be engineered explicitly at the endpoint/router/receiver/agent-config layer while accounting for reload effects on backlog.

### 15.5. Never Drop Uniqueness-Preserving Labels

`write_relabel_configs` offers `labeldrop`, `labelkeep`, and `replace`. If they strip `cluster`, `replica`, `instance`, or tenant at send time, two distinct time series collapse into one identity and trigger receiver duplicate/out-of-order rejections. **Dropping labels is not aggregation.** To compute rollups, evaluate them at a **capable backend/query/recording-rules layer** since the Agent cannot evaluate recording rules.

### 15.6. Agent Can Cut Costs vs. Server, Yet Is Not Free

Agent eliminates local queries/indexing and recording/alerting, often using fewer resources than a server. Still, it must:

- Scrape targets and run relabeling.
- Write WAL, compress/replay, maintain series metadata.
- Use queues/shards, RAM, and CPU to encode/compress requests.
- Consume network and remote ingestion quotas.
- Require persistent disk for receiver outages.

Never treat Agent mode as an excuse to skip measuring CPU/memory/cardinality/storage.

## 16. RPO, RTO, and Delivery Pipeline SLOs

### 16.1. RPO and RTO Differ

- **RPO (Recovery Point Objective):** maximum historical data loss tolerated during an incident, e.g., at most 5 minutes of samples.
- **RTO (Recovery Time Objective):** time required to restore observability service to acceptable usability, e.g., dashboards showing fresh data within 10 minutes.
- **Delivery delay SLO:** maximum normal-operation time from edge metric scrape until queryable centrally.
- **Data completeness SLO:** percentage of **expected** raw samples arriving remotely after a settle window, e.g., ≥99.9% after 30 minutes.

Agent `max-time=4h` does not imply RPO=0 for outages ≤4h, nor does it establish RTO.

### 16.2. Building a Realistic Budget

Suppose:

```text
Requirement:   survive 2-hour network outage, max RPO 5 minutes
Ingest:        10,000 samples/s
Receiver:      accepts 25,000 samples/s on recovery
Agent WAL:     planned max-time >2h, sufficient disk
Queue:         no sample_age_limit cutting samples after 1h
Monitoring:    independent observer at the edge
```

Budget covers:

1. **WAL storage sufficient for outage and recovery** matching real data shape.
2. **Headroom in receiver send throughput**, avoiding 429/quotas.
3. **Receiver accepts old sample timestamps** post-outage.
4. **Retry policy** classifies errors accurately.
5. **Volume survives** Pod restarts or node failures.
6. **Verified** via outage/restore testing, not just config review.

If any link fails, RPO can still exceed 5 minutes even with `max-time` set very high.

### 16.3. How Does Losing 4 Hours of Data Affect SLOs?

A remote SLO query might calculate:

```promql
sum(increase(http_requests_total{status=~"5.."}[30d]))
/
sum(increase(http_requests_total[30d]))
```

If samples are missing due to a remote outage, extrapolation/`rate` may skip or miscalculate across missing intervals, skewing the **SLO**. Never assume zero request errors during blind windows.

SLO policies must define **missing-data treatment**: never equate missing with "healthy"; annotate telemetry blackout windows, exclude them or handle per SRE policy.

### 16.4. Measuring Completeness Under Appropriate Conditions

A lab approximation:

```text
Expected samples ≈ stable series count × expected scrape count
Received samples = count_over_time on receiver for those series
Completeness ≈ received / expected
```

Conditions:

- Must know the **expected** series set from an independent source, not merely count surviving remote series.
- Conditional/sparse metrics do not emit one sample per scrape.
- Target changes, relabeling, autoscaling, or scrape failures must be factored in.
- HA duplicates must be deduplicated prior to computing completeness.
- Native histogram samples and exemplars follow different semantics from float Counters.

This is an **investigative method**, not a universal query.

### 16.5. Operational Handover Standards

Document clearly:

| Decision | What to document |
|---|---|
| Outage target | Maximum disconnect duration actually tested, not merely `max-time`. |
| WAL volume | Capacity, free bytes/inodes thresholds, peak growth rate. |
| Retry/queue | Receiver quotas, request rates, max shards, backoff, sample-age policy. |
| HA | Replica placement, separate WAL paths, dedup, shared failure domains. |
| Monitoring | Independent observer, alert evaluation site, routing, dead-man's switch. |
| RPO/RTO | Observed sample loss and recovery lag in tests. |
| Backfill | Presence/absence of alternate history store, authorization to ingest historical data. |
| Security | TLS/auth, credential rotation, tenant scope, least privilege. |

## 17. Hands-On Lab: Agent Shipping to a Test Prometheus Receiver

> **Run only in a lab you administer.** Never shut down a real receiver, alter production network rules/iptables, use production tenants/credentials, or delete WAL to "test data loss." Commands assume a compatible Prometheus binary running as two processes/test hosts; adjust paths/ports to your environment.

### 17.1. Lab Diagram

```text
                     same lab machine, two separate processes

 Agent Prometheus (:9095)  ──remote_write──>  Server receiver (:9090)
       │                                         │
       ├─ scrapes http://127.0.0.1:9095/metrics  └─ normal query/API/UI
       │
       └─ Agent WAL path: /tmp/prom-agent-lab

 Receiver Server TSDB path: /tmp/prom-receiver-lab
```

Reminder: Agent and receiver use **two different data directories**. Inside containers, `127.0.0.1` is private to each container; use the receiver's DNS/service name instead.

### 17.2. Receiver Server Mode Config

File `/tmp/prom-receiver.yml`:

```yaml
global:
  scrape_interval: 15s
scrape_configs: []
```

Start a **Prometheus server** with the remote-write receiver enabled in the lab:

```bash
prometheus \
  --config.file=/tmp/prom-receiver.yml \
  --storage.tsdb.path=/tmp/prom-receiver-lab \
  --web.listen-address=:9090 \
  --web.enable-remote-write-receiver
```

**Security:** the receiver flag opens an HTTP remote-write ingestion endpoint. Bind strictly to lab interfaces or enforce network controls; never expose an unhardened test Prometheus to the Internet. Prometheus's built-in remote-write receiver suits **testing/integration**; do not assume it provides the scale, HA, durability, or quotas of a dedicated remote metrics platform.

### 17.3. Agent Mode Config

File `/tmp/prom-agent.yml`:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: lab-edge
    replica: agent-0

scrape_configs:
  - job_name: edge-agent
    static_configs:
      - targets:
          - localhost:9095

remote_write:
  - name: lab_receiver
    url: http://127.0.0.1:9090/api/v1/write
    queue_config:
      capacity: 10000
      max_samples_per_send: 2000
      min_shards: 1
      max_shards: 5
      sample_age_limit: 0s
```

Start the Agent:

```bash
prometheus \
  --agent \
  --config.file=/tmp/prom-agent.yml \
  --storage.agent.path=/tmp/prom-agent-lab \
  --storage.agent.retention.min-time=5m \
  --storage.agent.retention.max-time=4h \
  --web.listen-address=:9095
```

Both lab directories must have proper ownership and **no other process using them**. If the binary reports invalid flags, inspect `prometheus --version`/`--help` instead of bypassing locks with `--storage.agent.no-lockfile`.

### 17.4. Baseline Healthy Check

```bash
# Agent has /metrics and target scrapes, but no local PromQL.
curl -fsS http://127.0.0.1:9095/metrics
curl -fsS http://127.0.0.1:9095/api/v1/targets

# Query on the receiver SERVER, not the Agent.
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="edge-agent"}'
```

On the receiver, verify labels `cluster="lab-edge"` and `replica="agent-0"` on remote-written series (provided no local label collision exists). If the query returns empty, check receiver URL, TLS/auth, exporter self-scrape, logs, and queue before simulating an outage.

### 17.5. Inducing a Brief Outage and Observing

In the lab, **stop only the receiver process** cleanly while keeping the Agent running and scraping. Example timeline:

```text
t0         Receiver stopped, Agent begins retrying.
t0+5m      Query Agent /metrics locally, recording
           samples_pending/retries/latest_sent metrics.
t0+10m     Measure WAL size and free disk (do not delete).
t0+15m     Restart receiver using the same data dir.
t0+20m     Watch backlog drain and remote queries gain older timestamps.
```

You do not need `kill -9` or volume deletion to test an outage; a controlled stop of the lab receiver suffices to simulate an unreachable endpoint. Depending on process management, the TCP port may refuse immediately or time out.

### 17.6. Comparing Data by Timestamp

On the receiver, run a range query over the same series:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="edge-agent"}' \
  --data-urlencode 'start=2026-12-01T09:00:00Z' \
  --data-urlencode 'end=2026-12-01T09:30:00Z' \
  --data-urlencode 'step=15s'
```

**Timestamps are illustrative only**: substitute your real lab run timestamps. Querying outside the test window naturally yields no series. When comparing against scrape interval, remember `query_range` `step` evaluates PromQL at grid points rather than counting raw ingested scrape samples directly; use `count_over_time`, `timestamp`, and receiver timestamp inspection when needed.

### 17.7. Observing the Effect of `sample_age_limit`

In an isolated lab, set:

```yaml
queue_config:
  sample_age_limit: 1m
```

Then safely create an outage **longer than one minute**. Once connectivity returns, samples older than 1 minute may **not be sent** even though they remain in the WAL. This illustrates a **queue limit** separate from Agent WAL retention.

Afterward, restore `sample_age_limit: 0s` or your policy value. Never carry a `1m` setting into an environment needing strong RPO.

### 17.8. Verifying Backfill Capability

Record:

```text
T_outage:
  t0 → t_restore
Samples expected:
  r_in × T_outage (estimated from scrapes)
Samples successfully received:
  measured on receiver, matching exact labels/target.
T_drain:
  from t_restore until lag/pending returns to normal.
Missing window:
  timestamps expected yet never/not yet received at receiver.
```

Completion is not the Agent process running, but the **receiver holding accurate data/timestamps**, backlog drained, and zero non-retryable errors.

### 17.9. Testing Long Outages More Safely via Time Modeling

You do not need to disconnect a real machine for 8 hours. Model timelines around `max-time`/truncation and throughput; if running automated integration tests, construct a shorter test window **only after verifying flag safety and resource cost**.

Actual deletion time does not match outage time one-to-one; in models, distinguish **eligible for truncation** from **actually truncated**.

### 17.10. Checking Data Across an Agent Restart

In the lab:

1. Build a moderate backlog, saving logs and WAL metrics/disk state.
2. Stop the Agent cleanly while preserving its persistent WAL directory.
3. Restart **one Agent** on the exact same WAL path; confirm no stale writer remains.
4. Check replay logs/errors.
5. Restore the receiver if stopped and verify remote received timestamps.
6. Compare against a lab run switching to a different temporary directory (without deleting real data) to see how changing paths forfeits old WAL replay.

Distinguish **process restart with durable WAL** from **container/Pod recreation losing an ephemeral volume**; they are different failure modes.

## 18. Quick Symptom-Based Diagnostic Table

| Symptom | Possible cause | Next verification |
|---|---|---|
| Central lacks fresh samples while Agent scrapes | Remote link down, receiver rejecting, or queue backlog | Self-metrics/out-of-band probe, failed/retried, timestamp lag. |
| Pending rises and won't drop after network returns | `r_out ≤ r_in`, receiver throttled, max shards too low, errors | Measure send rate, incoming rate, 429/5xx, CPU. |
| WAL disk grows while queue pending stays small | WAL reader blocked/lagging ahead of RAM queue; unpruned checkpoints | Latest enqueued/sent, logs, WAL segments, disk usage. |
| WAL does not shrink right when pending hits 0 | Periodic truncation; segments/checkpoints | Wait/observe across cycles; never delete files manually. |
| Tail of outage still missing after link recovers | Samples truncated, `sample_age_limit`, too-old rejection | `max-time`, truncation logs, dropped/failed by reason, receiver query. |
| 30m outage test already lost data | Ephemeral volume lost, disk full, non-retry error, `sampleAge` policy | WAL path, Pod lifecycle, disk space, HTTP status codes. |
| HTTP 429 errors yet queue doesn't retry | `retry_on_http_429` defaults to false in current docs | Confirm config, receiver quota, error counters. |
| Sustained 401/403 errors | Expired credentials/tenant denied | Auth config, receiver logs, secret rotation; don't just raise shards. |
| Receiver reports out-of-order | HA labels dropped, duplicate timestamps on restart/backfill, clock skew | `replica`/`instance` labels, sent batches, time sync. |
| Agent Running yet remote has no data | WAL/queue/path/billing/quota issue | Check scrapes, WAL appends, receiver acceptance. |
| Agent RestartLoop with no space left on device | WAL/filesystem full or out of inodes | Mountpoint, `df -h`/`df -i`, logs, capacity. |
| Raised `max-time` yet old data never returns | Old samples already gone or rejected by backend | Timestamp gap, receiver logs, rollback history. |
| `/api/v1/query` on Agent errors | Agent does not support local PromQL | Query backend server or remote query layer. |
| Alerting rule inside Agent never runs | Agent runs no rule evaluator | Move rules to server/remote backend. |
| HA Agents report double request rates | Backend/query not deduplicating replicas | `cluster/replica` external labels, global query dedup. |
| Remote has data from A, missing B | B's filter/network/queue differs or B not running | Per-remote/replica metrics, query label scope. |
| Central observer silent during WAN outage | Self-metrics share the broken WAN link | Out-of-band probe/edge monitor and dead-man's switch. |
| Disk small despite large `max-time` | Buffer bounded by volume and ingest, not flag alone | Capacity formula + measured WAL bytes/sample. |
| High CPU after raising shards | Higher compression/queues/retries, receiver throttled | CPU/memory profiles, desired vs. active shards. |
| Sparse metrics make last-sent age look huge | No eligible samples for long spans | Expected cadence, filters, compare latest enqueued. |

### 18.1. Separating Three Causes of "Remote No Data"

```mermaid
flowchart TD
  A["Remote missing series"] --> B{"Can Agent still scrape target?"}
  B -->|No| C["Scrape/discovery/metric relabel error"]
  B -->|Yes| D{"WAL append succeeds, disk OK?"}
  D -->|No| E["Disk/permissions/Agent WAL failure"]
  D -->|Yes| F{"Remote writer sending cleanly?"}
  F -->|No| G["Queue/backoff/network/auth/receiver"]
  F -->|Yes| H["Write filter/labels/tenant/query/timestamp mismatch"]
```

**Only after confirming Agent scraping and WAL appends succeed** should you prioritize diagnosing remote write. Without raw samples, even a healthy queue cannot ship what was never collected.

## 19. Twenty Practice Exercises with Solutions

**General assumptions:** numbers are illustrative. The Agent runs a version whose WAL min/max retention flags match current CLI docs unless noted otherwise. Throughout all exercises, "backfilled" is only considered achieved when the **receiver accepted and can query samples at the required timestamps**.

### 19.1. Exercise 1 — Does the Agent Query Locally?

An engineer opens `http://edge-agent:9095/api/v1/query?query=up` and concludes "the Agent is broken because PromQL returned no data."

**Question:** is that conclusion right?

**Solution:** **no**. Agent mode intentionally provides no local PromQL/recording/alerting like server mode. It still exposes `/metrics`, targets/config status, and ships data to a remote backend. Query the **server/remote TSDB** for forwarded metrics; use an independent observer for Agent health.

### 19.2. Exercise 2 — 15-Minute Network Outage and WAL

An Agent scrapes 10,000 samples/s; remote goes down for 15 minutes and recovers. How many pending samples are generated during the outage, assuming error-free scraping and no filtering?

**Solution:**

```text
15 min × 60 = 900 s
Backlog ≈ 10,000 × 900 = 9,000,000 samples
```

This counts samples only, not WAL disk size. You cannot promise all are backfilled without checking WAL disk/queues/receiver, though that is the workload volume to drain.

### 19.3. Exercise 3 — What Does `min-time` 5 Minutes Mean?

An Agent has:

```text
--storage.agent.retention.min-time=5m
--storage.agent.retention.max-time=4h
```

**Question:** does a six-minute remote outage cause the Agent to delete all samples right at minute five?

**Solution:** **no**. `min-time` helps bound the cutoff during truncation, not serve as "the maximum lifetime of all samples." The WAL can retain data longer based on watermarks/`max-time` and cleanup cadence; actual duration remains bounded by disk and errors.

### 19.4. Exercise 4 — Does 4-Hour `max-time` Guarantee Zero Data Loss Under 4 Hours?

Receiver is down three hours; Agent `max-time=4h`, yet a small PVC fills up in hour two.

**Solution:** **not guaranteed**, because disk full can break appends before the timeout arrives. `max-time` is a truncation rule, not provisioned disk capacity. Size disks based on ingest, WAL compression, metadata, checkpoints, and headroom.

### 19.5. Exercise 5 — Eight-Hour Outage with Four-Hour `max-time`

Receiver is down 09:00 to 17:00 while Agent keeps scraping, `max-time` 4h. Once network recovers, are all 09:00–17:00 samples guaranteed to backfill?

**Solution:** **no**. Truncation under `max-time` can drop unsent aged samples, especially across checkpoint cycles; disk limits can also intervene. Full 8-hour backfill is not guaranteed. Better RPO requires changing architecture/retention+capacity/recovery and testing.

### 19.6. Exercise 6 — Why Do Docs Say Two Hours and CLI Say Four Hours?

The Agent Mode page describes a two-hour buffer; current CLI lists `max-time=4h`. Which figure belongs in architecture docs?

**Solution:** **do not adopt either number alone as an SLA**. Check `prometheus --version` and active flags, account for version WAL truncation cycles, disk/queue/receiver limits, and run outage tests. Note that overview docs contain historical phrasing differing from current flag defaults.

### 19.7. Exercise 7 — Estimating Assumed Minimum WAL Size

An Agent ingests 20,000 samples/s and needs to hold 4 hours; effective WAL footprint measured at ~30 bytes/sample (including partial overhead). Estimate bytes?

**Solution:**

```text
20,000 × (4 × 3,600) × 30
= 8,640,000,000 bytes
≈ 8.64 GB decimal ≈ 8.05 GiB
```

This omits peak checkpoint/series churn and safety margins; never provision a PVC of exactly 8.05 GiB.

### 19.8. Exercise 8 — Series Count and Scrape Interval

An Agent scrapes 150,000 steady series every 15s. Estimate samples/s?

**Solution:** roughly `150000 / 15 = 10,000 samples/s`. This assumes one sample/series/scrape; real values vary with histograms, sparse metrics, scrape failures, and mixed intervals.

### 19.9. Exercise 9 — Backlog Drain Capacity

After an outage, backlog is 54 million samples, Agent ingests 10,000/s; receiver sustains 25,000/s successful ingestion. How long to catch up, ignoring retries?

**Solution:**

```text
Net drain = 25,000 - 10,000 = 15,000/s
T = 54,000,000 / 15,000 = 3,600s = 1h
```

One hour is only **theoretical drain time**. Samples may already be truncated or rejected by the receiver, so still query remote timestamps.

### 19.10. Exercise 10 — Receiver Not Faster Than Source

Agent ingests 12,000/s while receiver accepts only 10,000/s for hours post-outage. Will the queue drain to 0 itself?

**Solution:** not in this model. Backlog grows by ~**2,000 samples/s** while ingest continues. Without increasing successful send throughput or legitimately reducing ingest, data risks hitting retention/disk limits. Raising shard count will not bypass receiver quotas.

### 19.11. Exercise 11 — `sample_age_limit=1h` During a 90-Minute Outage

Agent WAL `max-time=8h`, yet:

```yaml
queue_config:
  sample_age_limit: 1h
```

Receiver drops for 90 minutes and recovers. Can all 90 minutes of samples be delivered?

**Solution:** usually **no**, because queue policy **drops samples older than 1 hour** without sending, even though WAL still holds them. Inspect receiver timestamps and dropped metrics. `max-time` and `sample_age_limit` are independent limits.

### 19.12. Exercise 12 — HTTP 429

A receiver returns 429 Too Many Requests; Agent queue backlog rises. Per current configuration docs, what is the default of `retry_on_http_429` and what should be checked?

**Solution:** the published default is **false** (experimental feature). Never assume 429s retry automatically. Check config/version and failed/dropped samples, coordinate receiver quotas/rate limits; if enabling retries, keep appropriate backoff and disk/retention bounds.

### 19.13. Exercise 13 — 401 from Expired Credentials

Agent scrapes succeed while the receiver returns HTTP 401 for hours. Should you raise `max_shards` to recover?

**Solution:** **no**. 401 is typically an authentication error; parallelism cannot fix bad credentials. Rotate/restore the secret, verify tenant scope, check log/retry semantics, and check whether the receiver accepts historical timestamps once auth is fixed.

### 19.14. Exercise 14 — Using `emptyDir`, Rollout Mid-Outage

Agent Pod uses `emptyDir`, remote is down 20 minutes, then the Pod is recreated. Can you guarantee the old WAL survives?

**Solution:** **no**. `emptyDir` is tied to Pod lifecycle; the new Pod usually lacks the old Pod's backlog. If recovery across Pod recreation is needed, use properly designed persistent storage with one WAL path per writer.

### 19.15. Exercise 15 — Two Agents Sharing One WAL PVC

For HA, an operator scales replicas to 2 with both Pods mounting the same RWX PVC and enabling `--storage.agent.no-lockfile`.

**Solution:** **do not do this**. Agent WAL is not a multi-writer database; two writers risk corruption. Each replica needs an independent WAL directory/PVC; HA requires proper dedup at the remote backend/query layer.

### 19.16. Exercise 16 — HA Double Counting

Two Agents scrape the same `http_requests_total` at 100 requests/s; backend receives from both replicas. Total query returns ~200 requests/s. Did traffic double?

**Solution:** not necessarily. Likely **double counting** from two undeduplicated HA streams; requires `cluster/replica` external labels and receiver/query-tier dedup. Never strip `replica` via `labeldrop` to force-merge them.

### 19.17. Exercise 17 — Queue Pending 0 Yet Remote Missing Data

An Agent shows `samples_pending=0` post-outage; backend still misses 45 minutes of old data. Is that contradictory?

**Solution:** no. Zero pending in the queue **does not prove all scraped samples were received**. Some could have been truncated from WAL, dropped by `sample_age_limit`, filtered out, failed on non-retryable HTTP errors, or lost with a volume. Inspect remote timestamps, dropped/failed reasons, and config history.

### 19.18. Exercise 18 — Highest-Sent Age When Nothing Has Sent Yet

`prometheus_remote_storage_queue_highest_sent_timestamp_seconds=0` right after startup. `time()-metric` outputs a huge number. Is the queue lagging by decades?

**Solution:** no. Zero is the uninitialized "not sent yet" value. Check whether the sender has eligible samples, inspect highest enqueued, recent successes/failures, startup time, and have a separate bootstrap alert if data is expected immediately.

### 19.19. Exercise 19 — Agent Does Not Self-Alert During Network Outage

An Agent self-scrapes `/metrics` and remote-writes them centrally. During a WAN outage, central gets no new Agent metrics. Why can't you rely solely on a central "remote write retries rising" alert?

**Solution:** because the samples containing retry metrics are themselves stuck in the WAL. The central rule evaluator receives no new values. You need out-of-band monitoring or at least an expected heartbeat/dead-man alert detecting missing data with proper absence semantics.

### 19.20. Exercise 20 — Raising `max-time` After Samples Were Already Pruned

An 8h outage on an Agent with 4h `max-time` triggered WAL truncation. Later you change `max-time` to 24h and restart. Will samples from early in the outage reappear?

**Solution:** **no**. Truncated data is not reconstructed by config changes. Backfilling requires an alternate source holding old samples and a receiver supporting historical timestamp ingestion; otherwise report the gap per RPO and adjust SLO/data-quality records.

## 20. Operational Checklist for WAL Buffering and Outage Recovery

### 20.1. Agent Mode Architecture Checks

- [ ] Confirmed binary runs with `--agent` and effective version/flags.
- [ ] Distinguished Agent mode from server mode: no local queries, recording rules, or alerting.
- [ ] Agent still scrapes targets with accurate jobs/labels/timeouts; external systems can query metrics on the receiver.
- [ ] Valid `remote_write` endpoint with protected TLS/auth/tenant credentials.
- [ ] No `write_relabel_configs` policy accidentally dropping mandatory data.
- [ ] Not using server `storage.tsdb.retention.time` to assume Agent WAL retention.
- [ ] Verified real Agent `--storage.agent.path` and file ownership.
- [ ] Each Agent writer owns **one WAL directory**; never shared via RWX with other writers.
- [ ] Not using `--storage.agent.no-lockfile` to bypass lock errors on Pod failover.
- [ ] If self-scraping, port/target matches real `--web.listen-address`.

### 20.2. Retention and WAL Storage

- [ ] Verified default `retention.min-time/max-time` for the exact CLI version; not treating 2h intro docs as an SLA.
- [ ] Understood **min-time** keeps a cutoff cushion rather than deleting all samples after 5 minutes.
- [ ] Understood **max-time** caps age at truncation, **without guaranteeing** zero loss for matching outages.
- [ ] Accounted for **truncation/checkpoint cycles** instead of assuming hourly sample-by-sample deletion.
- [ ] Checked `queue_config.sample_age_limit` does not cut samples earlier than target RPO.
- [ ] Confirmed receiver permits ingesting aged sample timestamps post-outage.
- [ ] WAL placed on suitable persistent filesystem/block volume if survival across restarts/Pod recreations is required.
- [ ] Monitoring free disk/inodes at the **real mountpoint**, not just reading the `max-time` flag.
- [ ] Estimated samples/s, real WAL bytes/sample, checkpoint peaks, cardinality churn, and headroom.
- [ ] Tested WAL compression, CPU/IOPS, and replay speed on the real binary.
- [ ] Never deleting WAL/checkpoints/lockfiles as default disk-full runbook action.
- [ ] Raising `max-time` paired with disk expansion and sender/receiver throughput sizing.

### 20.3. Queues and Backfill Duration

- [ ] Measured `r_in`, successful `r_out`, and backlog upon receiver recovery.
- [ ] Know `T_catchup ≈ B/(r_out-r_in)` only holds when `r_out > r_in`.
- [ ] Measuring both `samples_pending` and **timestamp lag**, not a single metric alone.
- [ ] Checking `samples_failed_total`, `samples_retried_total`, `samples_dropped_total` per real version labels.
- [ ] Distinguished intentional filter drops from too-old/non-retryable error losses.
- [ ] Checked HTTP 429 retry policy, 401/403 authentication, and receiver quotas.
- [ ] Not raising `max_shards` solely to hammer a rate-limiting receiver.
- [ ] Have a mitigation plan when `r_out ≤ r_in` persists instead of waiting for backlog to self-clear.
- [ ] With multiple destinations, monitoring queue/lag/acceptance for **each endpoint**.
- [ ] Know RAM queues and disk WAL serve separate roles; RAM capacity is not disk buffering.
- [ ] Verified remote write protocol compatibility if using native histograms/exemplars/metadata.

### 20.4. HA, Alerts, and Recovery Readiness

- [ ] Two HA Agents have separate WAL dirs/volumes spread across target failure domains.
- [ ] `cluster`/`replica` labels and HA dedup configured at receiver/query tier.
- [ ] Not treating two Agents sharing one WAN link as HA against WAN failure.
- [ ] Have an **independent** observer/monitor or dead-man logic catching lost self-metrics.
- [ ] Alerts evaluated on a **server/remote rule engine**, not the Agent.
- [ ] "No recent samples" alert handles `timestamp=0` and sparse metrics.
- [ ] Dashboards use unit seconds for age and monitor metric presence rather than equating `up=0` with remote missing data.
- [ ] Have a runbook separating scrape failures, WAL failures, remote queue failures, and receiver/query failures.
- [ ] Tested Pod restarts/rollouts mid-outage under real storage lifecycles.
- [ ] Defined RPO/RTO and communication procedures for remote data gaps if loss occurs.
- [ ] If backfill is needed, identified a source **actually holding old data** plus an official backend ingestion process.
- [ ] Have post-recovery validation steps: full sample timestamps, drained queue, receiver accepted, zero double counting.

### 20.5. Details to Record in Runbooks and Change Requests

| Item | Concrete details to record |
|---|---|
| Agent binary | Version, image digest, startup flags, and config path |
| Agent storage | WAL PVC/host mount, size, access mode, owner, and filesystem |
| Retention | min/max-time, WAL truncation behavior per version |
| Ingest | Active series, samples/s, WAL bytes/sample, incident peak |
| Queue | Receiver names/URLs, max shards, batch size, retry/age policies |
| Receiver | Auth/tenant, rate limits, timestamp acceptance window |
| Monitoring | Independent observer, PromQL alerts, dead-man's switch, on-call |
| RPO/RTO | Tested outage duration, minutes lost, catch-up duration |
| Failure domains | Region/WAN, Node/PVC, HA replicas, and dedup |
| Recovery | Who edits configs, who scales receiver, rollback/backfill triggers |

## 21. Summary and References

### 21.1. Five Rules to Remember

**1. WAL is only a bounded buffer.** The Agent holds samples temporarily for `remote_write` without providing a full TSDB or local query history. Disk WAL absorbs short outages, never infinite storage.

**2. Retention min/max is truncation logic, not an SLA.** The Agent intro page cites two hours historically; current CLIs default to min=5m, max=4h, yet disk/queues/truncation/receiver still dictate whether data is lost. Always verify the running version.

**3. Two numbers govern recovery: capacity and throughput.** WAL needs enough bytes for backlog; receiver needs `r_out > r_in` to drain it. Otherwise even a short outage stretches until samples expire.

**4. Not every error is retryable.** `sample_age_limit` can intentionally discard old samples; auth errors, HTTP 429s, and receiver too-old rejections must be fixed rather than expecting WAL to deliver everything magically.

**5. The Agent does not monitor itself via alerts.** Use independent monitors, evaluate alerts on server mode/central backends, isolate HA WAL directories, and document explicit RPO/RTO runbooks. A Running process or `pending=0` never proves historical delivery completed.

### 21.2. A Single Mental Diagram

```text
Exporter /metrics
      │ scrape succeeds
      ▼
Prometheus Agent (no local PromQL/rules)
      │ append
      ▼
Agent WAL on persistent disk
      │ bounded by free space, min/max-time truncation
      ├── (within limits, samples intact) ────────┐
      │                                           ▼
      └── (truncated) → cannot backfill      Remote WAL reader
                                                  │
                                                  ▼
                                           Shard RAM queue
                                                  │
                                  sample_age_limit / HTTP retry
                                                  │
                                                  ▼
                                           Remote receiver
                                                  │
                             success only once accepted/queryable
                                                  ▼
                                        Global query / Alerts
```

When WAN is down:

```text
Growing WAL backlog → rising sample age → approaching disk/max-time/sample-age limit
                    → losing ability to backfill older samples
```

When WAN recovers:

```text
WAL intact + receiver accepting + r_out > r_in
   → backlog can drain
   → must still query to verify timestamps/data completeness.
```

### 21.3. Official Documentation

- [Prometheus — Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): Agent still scrapes/discovers without local queries or recording/alerting rules; describes Agent WAL and buffer limits in the overview.
- [Prometheus — Command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--agent`, `--storage.agent.path`, `--storage.agent.wal-compression`, `--storage.agent.retention.min-time` (5m), `max-time` (4h), and `--storage.agent.no-lockfile`. Verify parameters on your exact binary.
- [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `remote_write`, `queue_config`, `capacity`, `max_shards`, `max_samples_per_send`, `retry_on_http_429`, and `sample_age_limit`, along with scraping/relabeling.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL reader, shards, queue capacity, memory usage, retries, backlog, and data loss during extended outages.
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): API, protobuf/snappy, and remote-write receiver semantics.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): newer format, native histograms/metadata, and receiver requirements.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range queries and timestamps **on server/remote backends**, not Agent local PromQL.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): server-mode TSDB architecture, WAL, filesystem warnings, and local storage bounds—not to be confused with Agent WAL-only retention.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): cardinality, labels, and avoiding WAL/remote queue inflation from volatile labels.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVCs, RWO/RWOP, persistence, volume access constraints, and WAL ownership.
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): `volumeClaimTemplates`, Pod identity, per-replica PVCs, keeping WAL across Pod replacements.
- [Prometheus source — Agent WAL implementation](https://github.com/prometheus/prometheus/blob/main/tsdb/agent/db.go): reference code for cutoff/watermark/truncation and revision-specific defaults; does not replace release/version docs.

**Conclusion:** To operate Agent reliably through outages, design and test **all four links**: Agent still scrapes → WAL intact and writable → sender/receiver have enough throughput to catch up → old data is accepted and queryable remotely. Missing any link means even a huge `max-time` cannot guarantee RPO.
