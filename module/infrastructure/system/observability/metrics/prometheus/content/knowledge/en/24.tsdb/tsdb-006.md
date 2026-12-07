# Retaining Data by Time or Size and the Limits of Each Policy

A Prometheus instance serving Grafana dashboards, recording rules, and alerting rules is storing too many time series. The operations team wants to keep **30 days** of history for incident analysis, yet the PVC is only **100 GiB**. Someone proposes simply setting 30-day retention; someone else claims an **80 GiB** size limit will guarantee the disk never fills up. Both arguments miss a crucial piece: **time-based retention governs data age, size-based retention governs how much data TSDB blocks may keep**, and **neither policy replaces budgeting for the WAL, head chunks, compaction, snapshots, and cardinality growth**.

This lesson belongs to the **TSDB** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. It links the time-series model with scraping, discovery/relabeling, PromQL, recording/alerting rules, Grafana, and performance operations. After this lesson, you will be able to select retention aligned with query goals and real capacity, forecast costs, configure according to your Prometheus version, explain when a block gets deleted, recognize when retention cannot protect the disk, and write a safe change runbook.

> **Scope:** this lesson covers **Prometheus Server's local TSDB**. Storage policies of remote write/read backends, Thanos/Mimir/Cortex, HA replicas, object storage, snapshots, and backups are separate scopes. Do not apply local TSDB guidance as a promise of retention or deletion behavior elsewhere.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain **time-based** and **size-based** retention, and what happens when both are set.
2. Distinguish sample age from **TSDB block** lifetime, and understand why deletion does not happen down to the exact second.
3. Identify the roles of head, WAL, `chunks_head`, persistent blocks, index, tombstones, and compaction in capacity calculations.
4. Read <code>storage.tsdb.retention.time</code> and <code>storage.tsdb.retention.size</code> in modern versions and the corresponding two CLI flags in older versions.
5. State the default 15-day retention when neither time nor size is configured, and what disabling each limit means.
6. Explain why **size retention is not a hard quota on the whole PVC** even though Prometheus factors head/WAL into persistent block cleanup accounting.
7. Calculate raw capacity from sample ingestion rate, retention duration, and bytes/sample; budget for index, WAL/head, churn, compaction, and snapshots.
8. Diagnose disk-full incidents, shortened historical windows, missing historical samples, and cardinality growth.
9. Know when to lower retention, expand volumes, prune series/labels, adjust scrape intervals, or adopt remote long-term storage.
10. Verify version, effective configuration, blocks, head series, ingestion rate, and disk space via read-only APIs/metrics.
11. Understand impacts on Grafana dashboards, PromQL, recording/alerting rules, and data held in remote storage.
12. Plan rollouts, monitoring, backups/restores, and rollbacks when adjusting retention on live systems.

## 2. What Is Retention in TSDB?

**Retention** is the policy determining **how much historical data is kept** in the local TSDB. Prometheus continuously ingests new samples via scraping/ingestion and organizes older data into blocks; background maintenance then deletes blocks eligible under the retention policy.

Two ways to define limits:

| Policy | Question answered | Deletion condition | What it does NOT guarantee |
|---|---|---|---|
| **Time-based** (<code>retention.time</code>) | How far back must history remain queryable? | Old blocks lying **completely outside** the retention span | Does not guarantee the disk always has free space |
| **Size-based** (<code>retention.size</code>) | Roughly how many bytes is the local TSDB budget? | Drops the **oldest persistent blocks** when exceeding the threshold | Does not guarantee N days of history; not a hard disk quota |
| **Both** | Neither too old nor too large | **Whichever condition hits first** can trigger early removal | No guarantee of achieving both 30 days and 80 GiB simultaneously |
| **Unconfigured** | Uses version default | Typically defaults to **15 days** for local TSDB server | Does not mean data is stored forever |

No single retention configuration fits every workload. A low-series system might keep months of history on the same PVC; if dynamic labels spawn millions of series, the same storage budget might retain only a few days or put pressure on the WAL/head before cleanup can react.

## 3. Retention Is Not a Per-Service Metric Filter

A series consists of a metric name and a labelset:

~~~text
http_requests_total{
  service="checkout",
  environment="prod",
  instance="checkout-pod-a",
  code="200"
}
~~~

Prometheus server retention applies at the **local TSDB** level—there are no per-metric rules such as:

~~~text
Keep metric A for 60 days,
metric B for 7 days,
service checkout for 30 days,
but service billing for 90 days.
~~~

That is **not** how <code>retention.time</code>/<code>retention.size</code> selects data. If different metric groups need distinct retention horizons, consider separating Prometheus instances/tenants architecturally or using a long-term storage backend supporting multi-policy retention. To exclude metrics from **future ingestion**, handle it at the exporter, <code>metric_relabel_configs</code>, or pipeline; tuning retention does not filter specific metric names.

Similarly, <code>relabel_configs</code> in service discovery adjusts target labels before scraping, not per-user 90-day TSDB retention. Prefer bounded, query-useful labels and omit <code>user_id</code>, <code>session_id</code>, tokens, emails, or raw paths containing IDs.

## 4. On-Disk Components to Know

An illustrative TSDB path:

~~~text
data/
├── 01BLOCK_OLDER.../
│   ├── meta.json
│   ├── index
│   └── chunks/
├── 01BLOCK_NEWER.../
│   ├── meta.json
│   ├── index
│   └── chunks/
├── chunks_head/
├── wal/
└── snapshots/                 # appears only when snapshots exist
~~~

Actual block directory names are usually ULIDs, not illustrative strings like <code>01BLOCK_OLDER</code>. The tree may also contain tombstones, checkpoints, and other version-dependent files.

| Component | What it holds | Retention impact |
|---|---|---|
| **Head** | Recent samples being ingested / not yet finalized into persistent blocks | Cannot be purged like an arbitrary historical block |
| **WAL** | Write-ahead log enabling Head recovery after restart | Has minimum and peak sizes; not deleted simply because size cap is reached |
| <code>chunks_head</code> | Memory-mapped Head chunks | Can occupy substantial disk even when no removable blocks exist |
| **Persistent blocks** | Index, chunks, and metadata for written time spans | Primary unit TSDB deletes upon retention expiration |
| **Tombstones** | Sample ranges marked logically deleted | Not equivalent to instant byte reclamation |
| **Snapshots** | Point-in-time backup copies | Needs its own backup/lifecycle policy; do not assume retention cleans them up |

A critical point: **size retention includes the WAL and m-mapped head chunks when calculating its budget, yet it can only delete persistent blocks** to enforce the policy. If those unremovable components already fill most of the disk, lowering <code>retention.size</code> alone cannot resolve the pressure.

## 5. From Samples to TSDB Blocks

Prometheus collects data on a scrape interval, such as every 15 seconds. The Head receives new samples; TSDB then produces initial blocks typically covering **2 hours**, and compaction can merge them into longer blocks.

~~~mermaid
flowchart TD
    A["Exporters / scraping<br/>every 15s (example)"] --> B["TSDB Head + WAL + chunks_head<br/>recent samples"]
    B --> C["Initial block<br/>typically ~2 hours"]
    C --> D["Compaction<br/>longer blocks"]
    D --> E["Local TSDB persistent blocks<br/>index/chunks/meta"]
    E --> F{"Retention maintenance"}
    F -->|"Block age expired"| G["Delete old block"]
    F -->|"Exceeded size budget"| G
    F -->|"Condition not met"| H["Continue keeping"]
    E --> I["PromQL / recording rules / Grafana"]
    B --> I
~~~

Do not picture retention as a cron job deleting individual samples the instant their timestamp crosses <code>now-30d</code>. **Entire blocks must become eligible for whole-block removal**; a block containing even a few unexpired samples stays until the whole block expires.

## 6. Time-Based Retention: Definition and Example

Example **15-day** policy:

~~~text
retention.time = 15d
evaluation now = 2026-12-16 12:00 UTC
cutoff         = 2026-12-01 12:00 UTC
~~~

Given three blocks:

| Block (`minTime` → `maxTime`) | Relative to cutoff | Time-based handling |
|---|---|---|
| 2026-12-01 08:00 → 10:00 | Entirely before cutoff | Eligible for cleanup |
| 2026-12-01 10:00 → 14:00 | Partially before, partially after cutoff | **Not yet** deleted as a whole block |
| 2026-12-02 00:00 → 04:00 | Entirely after cutoff | Kept |

Therefore <code>15d</code> is the **target age horizon for the local TSDB**, not a per-sample cutoff down to the second or a fixed deletion hour. When compaction has produced a long block, portions older than the cutoff may remain queryable for a while.

Prometheus documentation notes that expired block cleanup runs in the background and **can take up to roughly two hours** after blocks become eligible on normal maintenance schedules; blocks must expire **completely** before deletion. When testing config changes, do not expect disk usage to drop the instant you save the file.

## 7. Modern Configuration in <code>prometheus.yml</code>

In current Prometheus versions supporting retention in YAML, configure:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

storage:
  tsdb:
    retention:
      time: 30d
      size: 80GB

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Here:

- <code>time: 30d</code> is the age retention threshold.
- <code>size: 80GB</code> is the size threshold using Prometheus's defined syntax and units; per docs, the <code>GB</code> suffix uses powers of **1024** in size calculation, not decimal gigabytes.
- **Whichever condition triggers first** can delete older blocks; retaining all 30 days is not guaranteed if size is tight.
- <code>scrape_interval</code> and <code>evaluation_interval</code> are independent schedules from retention. A 15s scrape interval does not mean expired samples vanish 15s past cutoff.

**Version compatibility:** older Prometheus versions may **not support** <code>storage.tsdb.retention</code> in YAML, whereas newer ones mark the retention CLI flags deprecated. Before applying changes, check <code>/api/v1/status/buildinfo</code>, docs for your running release, and the matching <code>promtool check config</code>. Never paste new syntax into an older release and force a reload.

### Time Limit Only

~~~yaml
storage:
  tsdb:
    retention:
      time: 30d
      size: 0              # disable size-based limit
~~~

Having no size cap means disk usage can grow until hitting physical storage limits. Use this only when storage capacity is adequately sized and monitored.

### Size Limit Only

~~~yaml
storage:
  tsdb:
    retention:
      time: 0              # per current docs: disable time-based retention
      size: 80GB
~~~

With time disabled and size active, how long data stays depends on ingestion speed. Quiet days last longer; rising cardinality or scrape throughput sharply shortens history. Avoid defaulting to <code>time: 0</code> if your organization requires a compliance age limit.

## 8. Traditional CLI Flags and Precedence Pitfalls

In many older deployments, retention is set via startup flags:

~~~bash
# Illustrative flags for Prometheus SERVER on compatible versions.
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --storage.tsdb.retention.time=30d \
  --storage.tsdb.retention.size=80GB
~~~

In recent Prometheus command-line documentation, <code>--storage.tsdb.retention.time</code> and <code>--storage.tsdb.retention.size</code> are marked **DEPRECATED**, directing users to YAML retention fields. Deployments may still accept the flags, yet they should not be treated as the long-term interface across versions.

When both YAML fields and legacy flags are present, **YAML fields take precedence** per current config docs. This is one reason inspecting <code>ps</code> or a Helm template alone is **insufficient** to determine effective retention: the active value can be overridden across layers.

Deployment principles:

1. Identify the running version first.
2. Use **one authoritative config source** in your management workflow (GitOps/Helm/Operator/systemd).
3. Run <code>promtool check config</code> from a matching version.
4. Verify loaded config/flags via read-only APIs.
5. Never hand-edit flags on a running container expecting Operator/rollout loops not to overwrite them.

### Runtime Reload or Restart?

On versions where <code>storage.tsdb.retention</code> is runtime-reloadable, new settings take effect upon a successful config reload; actual block deletion under the new policy **does not happen synchronously inside the HTTP reload call**. Where **CLI flags** are used, changing flags normally requires a process restart/rollout. Verify version behavior, reload mechanisms, and monitoring; never assume every retention change works via <code>/-/reload</code>.

## 9. The 15-Day Default and Unconfigured Semantics

Per official docs, if **neither time nor size retention** is set, local Prometheus Server typically defaults to **<code>15d</code>**. That does not mean every live deployment uses 15 days: Docker images, Helm charts, Prometheus Operator, CLI flags, or YAML configs may override it.

| Logical config | Effective condition | Meaning |
|---|---|---|
| Neither time nor size | Version default, typically `15d` | Do not assume infinite storage |
| <code>time: 30d</code>, <code>size: 0</code> | Time-based | Disk can fill before 30 days if ingestion spikes |
| <code>time: 0</code>, <code>size: 80GB</code> | Size-based | Retention age varies with data generation rate |
| <code>time: 30d</code>, <code>size: 80GB</code> | **Whichever triggers first** | May retain fewer than 30 days |
| <code>time: 0</code>, <code>size: 0</code> | Disables both limits, if allowed by version | **Disk exhaustion risk**; discouraged for growing TSDBs |

Never set "0" without checking semantics for your **actual version**; in modern docs, <code>time: 0</code> disables time-based retention and <code>size: 0</code> disables size-based retention. Older releases may have syntax differences or distinct implicit defaults.

## 10. Size-Based Retention: Which Limit Does It Enforce?

<code>storage.tsdb.retention.size</code> is a **storage budget for local TSDB retention**, not a "PVC free-space cap". Per storage docs:

1. Size accounting considers **persistent blocks** together with space used by the WAL, checkpoints, and memory-mapped head chunks.
2. When reducing data for size, Prometheus **deletes the oldest persistent blocks**.
3. Data in Head/WAL **cannot be arbitrarily trimmed to satisfy a block cap**, so a heavy ingestion spike can still push disk usage past the target even with no old blocks left to delete.
4. Compaction can temporarily retain **both source and target blocks**, pushing on-disk usage above the retention target briefly.
5. Snapshots or other files on the same filesystem, sidecar logs, container data, and OS filesystem overhead also consume space unmanaged by retention.

**Never interpret <code>size: 80GB</code> as a guarantee that <code>du -sh /prometheus ≤80GB</code> at all times or that disk usage never exceeds 80%.** It is a TSDB maintenance policy, not a replacement for filesystem quotas, disk alerts, ingestion limits, or capacity planning.

### Budget Example When No Removable Blocks Remain

~~~text
Allocated disk:                100 GiB
Configured retention.size:      80 GiB
WAL + chunks_head:              23 GiB  (assumed)
Persistent blocks:              50 GiB  (assumed)
Snapshot/other files:           10 GiB  (assumed)
Filesystem total used:          83 GiB  (before other overhead)
~~~

If an ingestion surge adds 20 GiB to WAL/head, the disk can fill up faster than cleanup can help. Even if retention removes a few old blocks, **WAL/head and snapshots keep occupying disk**. Blindly lowering <code>retention.size</code> cannot act as an instant fix.

## 11. When Both Time and Size Are Set: Which Triggers First?

Suppose retention is:

~~~yaml
storage:
  tsdb:
    retention:
      time: 30d
      size: 80GB
~~~

**Scenario A: Low data growth rate**

~~~text
Estimated compacted local data: 2 GiB/day
30 days × 2 GiB/day ≈ 60 GiB
~~~

If total retention-counted storage stays below the size limit without spikes, the **30-day** limit triggers first. Blocks exceeding 30 days are cleaned up gradually, while 80 GiB never activates.

**Scenario B: High data growth rate**

~~~text
Estimated local data growth: 4 GiB/day
Size budget: 80 GiB
80 / 4 ≈ 20 days (very rough estimate, ignoring WAL/head/index)
~~~

Size can trigger before **30 days**, pruning historical blocks earlier than expected; factoring in WAL/head and compaction overhead, actual history may fall well below 20 days. If an app deploys a high-cardinality label, 4 GiB/day can jump to 12 GiB/day and shrink the historical horizon rapidly.

**Never add** <code>30d + 80GB</code> as independent allowances or assume size cleanup waits until day 30. They are **two concurrent limits**, and data is governed by whichever proves stricter in practice.

| Scenario | Time cap | Size cap | Observation |
|---|---|---|---|
| Low ingest, ample volume | Likely triggers first | Not reached | Horizon stays near 30d, modulo block boundaries |
| Ingestion spikes sharply | Not yet 30d | Triggers early | Dashboards lack full 30d history |
| Huge snapshot on same disk | Time unchanged | Does not clean snapshots | Disk can fill even while retention runs |
| Disproportionate Head/WAL growth | Time not reached | Not enough old blocks to free | Disk risks filling before cleanup helps |

## 12. Why Aren't Samples Deleted Exactly at 30 Days?

Prometheus stores historical samples in **blocks spanning time intervals**. To be removed by time retention, a block must be **completely older than the cutoff**.

~~~mermaid
flowchart LR
    A["Block A<br/>00:00–02:00<br/>entirely before cutoff"] --> D["Eligible for removal"]
    B["Block B<br/>02:00–06:00<br/>cutoff at 03:00"] --> E["Kept because data remains after cutoff"]
    C["Block C<br/>06:00–08:00<br/>entirely after cutoff"] --> F["Kept"]
~~~

Compaction can create blocks longer than the initial 2-hour block. Per storage docs, the maximum compacted block span depends on retention, typically capped at **10% of retention time or 31 days**, whichever is smaller. Consequently, a long block can keep part of an older interval alive until the **entire block** expires.

Beyond block granularity, cleanup runs as **background maintenance**; additional delay occurs until the next cleanup sweep executes. Thus:

- <code>retention.time=30d</code> **does not** guarantee "no sample older than exactly 30 days exists".
- <code>retention.time=30d</code> also **does not** promise history *always* reaches 30 days when a tight size cap also exists.
- Do not rely on TSDB retention alone for **exact per-sample legal compliance deletion**; use dedicated data/backup/remote deletion workflows.
- If a block lingers past the cutoff, check <code>minTime</code>/<code>maxTime</code>, compaction, and cleanup intervals before calling it a bug.

## 13. Compaction and Temporary Space Overhead

Compaction merges source blocks into a new block to reduce storage and query costs.

~~~text
Before compaction:
  Block A = 10 GiB
  Block B = 10 GiB

During compaction:
  Block A + Block B + new Block AB coexist temporarily
  May require >20 GiB instead of 20 GiB, plus WAL/head/index

After compaction/cleanup:
  Once new block is safe and source blocks removed, usage drops
~~~

These GiB numbers are illustrative, not an exact prediction of overhead or compression ratios. Because **source and destination blocks coexist**, on-disk usage can **temporarily exceed** <code>storage.tsdb.retention.size</code> even while Prometheus operates properly.

### Buffer Recommendation

Prometheus docs recommend, when using size retention, setting it to **at most roughly 80–85% of the disk allocated to Prometheus**, leaving a **15–20% buffer** for compaction. This is a **practical recommendation, not a hard quota or universal safety guarantee across all workloads**.

Example on a 100 GiB volume:

~~~text
Allocated volume size: 100 GiB
Suggested size retention: up to ~80–85 GiB
Reserve buffer: 15–20 GiB or more depending on workload
~~~

If WAL/head is large, snapshots exist, churn is high, or other processes share the filesystem, **you may need a larger buffer**. Do not copy 85% blindly across clusters without measuring peak workloads.

## 14. WAL and Head: The Floor of Storage Demand

The WAL protects samples not yet finalized into stable blocks. Per Prometheus docs, the WAL uses segment files and keeps a minimum set required for replay; <code>chunks_head</code> also stores recent head data. Both can balloon under high ingestion throughput or series churn.

Because size retention only removes persistent blocks, there is a **storage floor that deleting historical blocks cannot reduce**: peak <code>wal</code> + checkpoints + <code>chunks_head</code> needed by the active head.

Example:

| Allocation | State |
|---|---|
| 40 GiB PVC | Physical limit |
| Peak WAL + checkpoints + `chunks_head` = 32 GiB | Immediate ingest demand cannot be shrunk by retention |
| Persistent blocks = only 4 GiB | Deleting all old blocks frees at most this much |
| Other disk usage = 5 GiB | Total ~41 GiB, exceeding PVC capacity |

Lowering <code>retention.size</code> from 30 to 10 GiB **does not fix the root cause** here. You must cut ingestion rate/cardinality, expand storage, handle logs/snapshots, or change architecture.

Never directly delete `wal`, `chunks_head`, or ULID block directories on a running Prometheus to "save the disk". Manual tampering risks corruption, data loss, and startup failures; follow a recovery runbook with backups, impact assessment, and version-matched safe steps.

## 15. Percentage-Based Limit: Check Your Version

Current Prometheus configuration docs introduce <code>storage.tsdb.retention.percentage</code> as an **experimental option** alternative to an absolute size:

~~~yaml
# ILLUSTRATIVE ONLY for supporting versions; do not combine with size.
storage:
  tsdb:
    retention:
      time: 30d
      percentage: 80
~~~

Unlike <code>size: 80GB</code>, `percentage` scales against total filesystem size, adjusting automatically if the storage volume resizes. Yet it remains purely a **TSDB retention policy**, providing no hard quota or protection against disk exhaustion from WAL/head, compaction, snapshots, or external workloads.

Because it is experimental, **do not enable it as a production default without checking** version, validation, filesystem-size query conditions, and resize behavior. Per current docs, Prometheus may **fail to start** if percentage mode is enabled and it cannot determine filesystem capacity. Manage that risk during startup and rollouts.

Between `percentage` and `size`, they are **mutually exclusive alternatives** for the size budget—do not mix them based on guesses. Use one in a supporting version and validate with `promtool`.

## 16. Estimating Capacity from Ingestion Rate

Prometheus docs give a baseline estimate for compressed data in persistent blocks:

~~~text
needed_disk_space ≈ retention_seconds × ingested_samples_per_second × bytes_per_sample
~~~

This is an **approximation for compressed samples**, not a total PVC forecast including index, WAL, m-mapped chunks, churn, exemplars, filesystem overhead, temporary blocks, and snapshots. Per storage docs, compressed samples commonly average around **1–2 bytes/sample** in many cases; real workloads vary.

### Hand Calculation Example

Suppose:

~~~text
Ingest rate:       20,000 samples/second
Retention time:    15 days
Bytes/sample:      1.5 B (assumed for rough estimate)
~~~

~~~text
15 days × 86,400 seconds/day = 1,296,000 seconds

Total samples ≈ 20,000 × 1,296,000
              = 25,920,000,000 samples

Compressed size ≈ 25,920,000,000 × 1.5 B
                = 38,880,000,000 bytes
                ≈ 38.9 decimal GB
                ≈ 36.2 GiB
~~~

This **does not mean a 40 GiB volume is enough**. You must add TSDB index, WAL, `chunks_head`, labels, compaction, rate-growth headroom, and OS disk overhead. Doubling scrape frequency or series count roughly doubles samples/second as well.

### Series Count and Scrape Interval

A typical estimate for **regularly scraped float series**:

~~~text
samples_per_second ≈ active_series / scrape_interval_seconds
~~~

Given 500,000 active series scraped every 15 seconds:

~~~text
500,000 / 15 ≈ 33,333 samples/second
~~~

In reality, also include recording rule outputs, native histograms/exemplars measured appropriately, target churn, remote write receivers, and targets with different intervals. Series do not necessarily yield a sample on **every** scrape; failed scrapes, staleness, and missing metrics shift real numbers away from the simple division.

## 17. Monitoring Ingest Rate and Head Cardinality

To verify numbers rather than guessing, query Prometheus self-metrics:

~~~promql
# Total samples appended into head per second.
# Some versions carry a type label (float, histogram...); sum to aggregate.
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

# Number of series currently in head.
prometheus_tsdb_head_series

# Rate of new series creation in head (churn).
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

These are Prometheus self-monitoring metrics; verify exact names/labels from `/metrics` on your **running version** before creating alerts. They reflect ingestion into the TSDB head, not total PVC occupancy or samples retained across all blocks.

Compare against expectations:

- Sudden jump in <code>samples/second</code> → disk pressure and WAL/compaction costs may increase.
- <code>head_series</code> rises while request throughput stays flat → suspect labels/cardinality.
- <code>head_series_created_total</code> rises fast continuously → high churn; inspect pod churn, dynamic IDs, or version/build labels.
- Free disk drops rapidly while ingestion stays steady → check snapshots, compaction, logs, head/WAL, and non-TSDB space.

**Do not scan TSDB directories on disk continuously** just to get these numbers. Use self-metrics, HTTP status APIs, and filesystem metrics to avoid adding I/O on a stressed volume.

## 18. Cardinality Can Exhaust Retention Before Deadline

Consider a classic histogram with many labels:

~~~text
http_server_request_duration_seconds_bucket{
  service, instance, route, method, status, le
}
~~~

Suppose 10 services, 10 instances each, 5 methods, 6 status groups, and 20 bucket boundaries:

~~~text
10 × 10 × 5 × 6 × 20 = 60,000 bucket time series
~~~

Plus `_sum` and `_count`, `region`, `environment`, churn, and other metrics. Adding a `user_id` with millions of values causes series count to explode; merely lowering `retention.time` cannot eliminate the **head/WAL space needed for active series**.

To address this:

1. Remove unbounded ID labels from instrumentation.
2. Use a `route` template instead of raw HTTP paths.
3. Keep only operationally meaningful status/outcome groups.
4. Prune unnecessary bucket cardinality; consider native histograms where supported and verified beneficial.
5. Apply controlled scrape/ingest limits without silently dropping critical SLO metrics.
6. Only afterward choose time/size retention based on the remaining ingest rate.

Shrinking size retention while the source keeps spawning endless series only causes **earlier history loss**. It does not solve why a pod emits millions of new labelsets every hour.

## 19. Do Recording and Alerting Rules Fall Under Retention?

Recording rules create new series:

~~~yaml
groups:
  - name: api-rate
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total[5m])
          )
~~~

Samples of <code>service:http_requests:rate5m</code> are **series written into the same local TSDB**, so they share the exact same time/size retention as directly scraped samples.

However, they **do not fully replace** raw data:

- A precomputed recorded rate locks in a fixed window and evaluation interval.
- Labels like `instance`/`route` dropped by `sum by` cannot be recovered from the recorded series.
- Once raw data expires, recorded series may retain some history depending on existence/metadata, yet they have no mechanism to live longer under a separate retention in the same TSDB.
- Querying a recorded metric saves CPU, yet **does not reduce** local bytes if you retain both raw and recorded series; it adds extra series.

**Alerting rules** evaluate data at evaluation time. Once a PromQL window's raw samples are purged by retention, alerts may lack data; never assume an empty vector means "no errors".

## 20. Retention Is Not Downsampling

Time or size retention controls **which history stays**, not automatically replacing old 15-second raw samples with 5-minute rollups.

Distinction:

| Concept | Effect |
|---|---|
| **Scrape interval** | Frequency of collecting samples from targets |
| **Recording rule** | Appends extra computed series on schedule |
| **Retention** | Deletes old blocks by age/size |
| **Compaction** | Merges TSDB blocks for storage/query efficiency; not business downsampling |
| **Downsampling** in long-term systems | May store rollups at lower resolution, depending on technology |

Keeping 30 days does not mean older days automatically turn from 15-second samples into "one-hour samples" as a default local Prometheus TSDB feature. If you need multi-year dashboards at varying resolutions, design remote long-term storage, contractual rollups/recording series, and independent retention policies.

## 21. Remote Storage and HA Have Independent Retentions

~~~mermaid
flowchart LR
    T["Targets / exporters"] --> P1["Prometheus A<br/>local retention 15d"]
    T --> P2["Prometheus B<br/>local retention 15d"]
    P1 -->|remote write| REM["Long-term backend<br/>independent retention"]
    P2 -->|remote write| REM
    P1 --> S1["Snapshot/backup A"]
    P2 --> S2["Snapshot/backup B"]
    REM --> G["Grafana / query layer"]
    P1 --> G
    P2 --> G
~~~

Changing local retention on Prometheus A:

- Does not automatically change Prometheus B's retention.
- Does not send delete commands to Thanos/Mimir/Cortex or a remote write backend.
- Does not purge object storage or already copied snapshots.
- Does not guarantee Grafana queries Prometheus A; its datasource may be a query proxy/long-term store.
- Does not alter data/tombstone policies on the remote backend.

Sometimes Grafana still shows 90 days of data even when local Prometheus keeps only 15 days, because queries hit the remote backend. Conversely, querying local TSDB alone may show empty history past 15 days even if remote storage kept it. Check the **exact queried datasource** before concluding retention isn't working.

### Snapshots Are a Separate Line Item

The Snapshot API places backups inside `snapshots/` under the data path. Snapshots on the same volume **do not automatically constitute safe long-term retention** and consume extra disk. Move backups to an independent failure domain, test restores, enforce separate backup retention/lifecycle, and never confuse local TSDB retention with backup retention.

## 22. Impact on Grafana and PromQL

Suppose local retention is 15 days:

~~~promql
# Inspect 5xx rate over a 5-minute window at each evaluation timestamp.
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
~~~

If Grafana selects "Last 30 days" yet the datasource holds only 15 days locally, the left half of the chart may be blank. That **does not prove zero 5xx errors occurred before 15 days ago**—it simply means the local TSDB no longer has samples for those timestamps.

When querying near the retention boundary:

- <code>rate(counter[5m])</code> requires enough raw samples in the window; if the leading edge expired, results can shift or vanish.
- <code>histogram_quantile</code> needs bucket/histogram samples; missing history makes quantile queries empty or unrepresentative.
- <code>increase(counter[30d])</code> against 15-day local data **does not** produce a reliable 30-day total merely because the selector asks for `[30d]`.
- Grafana may show `No data`; never coerce it to 0 and declare the service healthy.
- Enabling a new recording rule does not backfill 30 days of history even with 30-day local retention.

**Available data limits what you can prove.** When designing monthly SLO reports, local retention must cover the full evaluation period and data-latency buffer, or reports must query an appropriate long-term store.

## 23. Monitor Real Disk Space, Not Just Retention Thresholds

Even a solid policy requires **early capacity alerting**. With node exporter/volume metrics, build panels for total capacity, available space, and time to exhaustion.

Node Exporter example (illustrative `mountpoint` label; replace with your real path):

~~~promql
# Remaining GiB usable by non-privileged processes on the filesystem.
node_filesystem_avail_bytes{mountpoint="/var/lib/prometheus"} / 1024^3

# Filesystem capacity percentage used.
100 * (
  1 -
  node_filesystem_avail_bytes{mountpoint="/var/lib/prometheus"}
  /
  node_filesystem_size_bytes{mountpoint="/var/lib/prometheus"}
)

# Trend: will disk run out within 24h? Linear forecast only.
predict_linear(
  node_filesystem_avail_bytes{mountpoint="/var/lib/prometheus"}[6h],
  24 * 3600
) < 0
~~~

**Condition:** metrics must measure the actual filesystem backing the TSDB volume. In Kubernetes, host Node Exporter may not expose the PVC mountpoint directly; use kubelet/CSI volume metrics such as `kubelet_volume_stats_available_bytes` and `kubelet_volume_stats_capacity_bytes` if provided, filtered to the exact PVC.

`predict_linear()` on disk usage cannot accurately predict compaction spikes, snapshots, retention sweeps, or cardinality bursts; treat it as an early warning, not a disk-capacity guarantee. With only 20 minutes of samples or sudden traffic swings, forecasts become especially unstable.

### Panels to Monitor Together

| Panel | Indicator | Why it helps |
|---|---|---|
| Disk free and usage | Bytes and % of **TSDB volume** | Real physical capacity |
| Head series | <code>prometheus_tsdb_head_series</code> | Current cardinality |
| Ingest samples/second | <code>sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))</code> | Byte generation rate |
| Series churn | <code>rate(prometheus_tsdb_head_series_created_total[5m])</code> | Dynamic labels/replica churn |
| Retention config | Effective time/size configuration | Active contract |
| Block time spans | Min/max times of loaded blocks | Observed historical horizon |
| Compaction/TSDB logs | Success/failure/duration | Reasons for usage swings |
| Snapshot/backup usage | Bytes in backup directories | Prevents misattributing them to TSDB blocks |

Without visibility into all of these signals, never claim size retention reliably protects the filesystem.

## 24. Read-Only HTTP APIs to Verify Retention

The endpoints below **do not delete data**; adjust URLs to your target management endpoint and credentials. Normal status endpoints do not require `--web.enable-admin-api`.

### Step 1 — Version and Flags Status

~~~bash
# READ-ONLY: check server/version before choosing configuration syntax.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'

# READ-ONLY: inspect actual command-line flags.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
~~~

If retention CLI flags are absent or marked deprecated, read the **effective YAML config** and version-matched documentation. Never infer `retention.time` from a string inside a Helm chart description.

### Step 2 — Currently Loaded Config

~~~bash
# READ-ONLY: effective Prometheus YAML config, without comments.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'

# READ-ONLY: runtime info; may include storageRetention/reloadConfigSuccess.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
~~~

The `storageRetention` field appears in documentation examples for some versions, yet **not every version guarantees the same schema**, especially when both time and size are configured. Cross-check supported fields with flags and server logs.

### Step 3 — Head Cardinality

~~~bash
# READ-ONLY: head series stats, label values, and top metrics.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb'
~~~

The response can include `headStats`, `seriesCountByMetricName`, `labelValueCountByLabelName`, and `seriesCountByLabelValuePair`. These are **TSDB cardinality statistics**, not a full byte report for every block.

### Step 4 — Analyze Loaded TSDB Blocks Over Time

~~~bash
# READ-ONLY: block metadata API; experimental and may vary by version.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb/blocks'
~~~

On versions supporting this endpoint, each block includes `ulid`, `minTime`, `maxTime` (**Unix milliseconds**), series/sample/chunk counts, and compaction level. When checking age, convert millisecond timestamps to UTC; never confuse seconds with milliseconds.

This is an **experimental endpoint** whose schema may change. If the server lacks support, use TSDB inspection tools or Prometheus logs per runbook—never enable the admin API just for this, and never edit block files directly.

### Step 5 — Historical Query Verification

~~~bash
# READ-ONLY: sample query_range on local Prometheus.
# Replace start/end with an interval expected to have ingested data.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-02T00:00:00Z' \
  --data-urlencode 'step=300s'
~~~

Whether results return depends on target presence, scrape success, labels, staleness, and historical retention. **No data alone does not prove retention deleted the block**; check blocks/TSDB logs and a series known to have existed earlier.

## 25. Changing Retention Means Distinguishing "Applied" and "Deleted"

Suppose you lower time retention from 30 days to 7 days:

1. New configuration is validated and loaded into Prometheus (via reload or rollout depending on version).
2. Effective retention setting updates.
3. Background maintenance evaluates which blocks qualify.
4. Once a block lies **completely outside** the 7-day window and the cleanup sweep runs, that block is deleted.
5. Grafana, PromQL, and recording/alerting rules can no longer query those samples.

Per current configuration docs, when runtime-reloadable retention changes, the new policy applies immediately after reload, while block deletion happens at the **next block reload cycle** or compaction; storage docs also note expired block cleanup can lag. Not seeing disk drop in the very first second is normal.

### The Reverse: Raising Retention Does Not Resurrect Deleted Data

If local Prometheus kept 7 days and you raise it to 30 days:

- Samples from days 8–30 already deleted **will not reappear**.
- Going forward from the policy change, Prometheus can retain new blocks longer if storage suffices and size policy does not prune earlier.
- Recovering purged history requires remote storage, backups, or a compatible restore procedure; never assume the WAL can restore everything.

**Lowering retention permanently forfeits historical data over time; raising retention protects only the future.** Obtain dashboard/SLO owner approval and verify backups before tightening retention.

## 26. Safe Configuration Change Workflow

A workflow for production Prometheus:

| Phase | Action | PASS criteria |
|---|---|---|
| **Survey** | Identify Prometheus version, deployment owner, TSDB path/volume/datasource | No confusion across replicas/clusters |
| **Baseline** | Record ingest rate, head series, disk usage, current blocks, affected dashboards | Pre-change metrics captured |
| **Requirements** | Define retention days and size cap aligned with SLOs/troubleshooting | Owner and policy approved |
| **Sizing** | Estimate bytes/sample + index/WAL/head + compaction buffer | Size not set to 100% of volume |
| **Backup** | Snapshot/off-node backup if change could drop history | Restore tested, RPO/RTO clear |
| **Config** | Choose modern YAML or matching flags; edit via GitOps/Helm/Operator | No conflicting dual config sources |
| **Validate** | Run matching version's <code>promtool check config</code> | No syntax or schema errors |
| **Rollout** | Reload config or roll out under change control | Runtime config/flags and logs verified |
| **Observe** | Disk, WAL/head, blocks, query/alert data gaps, compaction failures | SLOs intact, recoverability preserved |
| **Close change** | Document effective time, historical horizon, and exceptions | Evidence recorded, owner signs off |

On versions supporting YAML reload:

~~~bash
# Validation example against a config file.
promtool check config /etc/prometheus/prometheus.yml

# MUTATING CONFIG: only when authorized, --web.enable-lifecycle enabled, and endpoint secured.
# Never invoke in production outside a change/rollout workflow.
curl -fsS -X POST 'http://127.0.0.1:9090/-/reload'
~~~

**Reload** differs from the **TSDB Admin API**. `/-/reload` must be enabled and protected under lifecycle policy; it reloads config and **does not** selectively delete series. Where CLI flags are used instead of YAML, changing flags typically requires a restart/rollout while monitoring WAL replay and readiness.

### Never Edit Inside a Pod Expecting Changes to Persist

In Kubernetes, Prometheus config may be reconciled by Prometheus Operator or Helm. Editing files directly inside a container vanishes on restart. Update the managed source of truth, review diffs/approvals, and roll out via platform automation. Never edit persistent blocks, WAL, or call Admin API delete just to make disk usage drop quickly.

## 27. Case A — Keeping 30 Days When Size Cap Is Never Reached

Suppose retention is `time: 30d`, `size: 80GB`, and steady growth including overhead sits around 50 GiB/30d while WAL/head stay within budget with no spikes.

| Day | State | Conclusion |
|---|---|---|
| Day 1 | First blocks form | Too early to verify 30d retention |
| Day 15 | ~15 days of data | Size limit not reached |
| Day 30 | ~30 days retained, modulo block/cleanup skew | Time retention about to govern |
| Day 31 | Oldest expired blocks gradually removed | Size was not the cause of deletion |

Behavior differs if ingestion drops to 0 for a few days: those days simply lack samples. That is **no ingestion**, not retention selectively deleting a gap.

To verify, check timestamps with real data, block `minTime`/`maxTime`, disk trends, and runtime config—never look at a Last 30d dashboard with a blank left edge and claim it proves retention worked.

## 28. Case B — Size Retention Truncates History Before Time Limit

A system sets `time: 30d`, `size: 80GB`, yet ingests roughly **3.2 GiB/day** for compressed data alone. Thirty days already demands ~96 GiB before other overheads.

~~~text
Size budget: 80 GiB
Assumed raw data growth: 3.2 GiB/day
Estimated max days = 80 / 3.2 = 25 days
~~~

This is **not an exact TSDB outcome**: size accounting includes WAL/head, compaction, index, and churn, and blocks are removed whole, so actual history can be shorter or longer depending on timing.

When users ask for 30-day dashboards, do not try to "fix" it merely by raising `time: 90d`—size still triggers first. Valid options include:

- Expand local volume capacity (under change control).
- Reduce unnecessary ingestion/cardinality.
- Adjust scrape interval if resolution requirements permit.
- Introduce remote long-term storage for longer history.
- Align historical retention commitments with actual budgets and priorities.

Check SLO alignment: alerts evaluating the last 5 minutes may remain unaffected by 25-day local retention, yet 30-day trend reports and older incident postmortems **will lose data**.

## 29. Case C — Disk Full Even With Size Cap Enabled

Example:

~~~text
Filesystem/PVC capacity:            100 GiB
Configured retention.size:          80 GiB
WAL/head surges:                    +15 GiB in 2 hours
Compaction writing new block:       +8 GiB temporarily
Snapshots on same volume:           +10 GiB
~~~

This can exhaust disk even immediately after Prometheus deletes older blocks. Retention policy covers only **persistent TSDB blocks**, never managing snapshots, logs, or unrelated files, and must keep Head/WAL operational.

**Correct priority order:**

1. Verify which filesystem is actually full, exact PVC/mountpoint, and remaining bytes.
2. Protect Prometheus availability; inspect ingest rate, churn, compaction, and WAL.
3. Check whether snapshots/backups/logs occupy space outside TSDB blocks.
4. If possible, expand the volume or add safe capacity before heavy I/O work.
5. Stop unbounded-cardinality metrics at the source; adjust scrape/metric relabeling only after evaluating SLO impact.
6. Evaluate lowering retention **as a data-losing change**, not an instant fix.
7. Monitor progress, confirm server health, and document the impacted historical horizon.

**Never manually delete WAL/head/block directories of a running Prometheus.** Never enable Admin API `delete_series` to wipe widely—it writes tombstones before reclaiming physical space and destroys forensic evidence.

## 30. Lab A — Verifying Retention Without Changing Config

This lab uses **GET APIs only**, suitable for read-authorized inspection.

### Step 1 — Fetch Version

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
~~~

Record version and locate matching storage/config docs. If proxies/TLS/auth exist, adjust the URL and credentials per policy without disabling TLS verification.

### Step 2 — Fetch Config/Flags

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
~~~

Fill out a table:

| Field | Recorded value |
|---|---|
| Prometheus version | Actual version |
| Config source | Modern YAML, legacy CLI flags, Operator/Helm |
| Effective time retention | Verified result |
| Effective size retention | Verified result |
| Data path | Server/container path |
| Local disk/PVC | Capacity and available bytes |
| Queried datasource | Local Prometheus or remote query layer |

### Step 3 — Inspect Head & Blocks

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb'

# Block metadata API may be experimental depending on version.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb/blocks'
~~~

If the `blocks` endpoint is absent, record `UNSUPPORTED` and use available inspection tools; never modify server config just for the lab.

### Step 4 — Query Ingest Rate from Server Metrics

~~~promql
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Verify self-scraping `up{job="prometheus"}` first if metrics are absent. Never conclude `ingest=0` from mismatched labels/metrics.

### Step 5 — Analyze

Write briefly:

1. If only time retention is enabled, what protects the disk when ingestion spikes?
2. If size is set at 90–95% of PVC, is the compaction buffer sufficient?
3. If both time and size are set, at current ingest rates **which is likely to trigger first**?
4. Does the oldest block lie outside the retention horizon? Is it completely expired yet?
5. Do remote backends and dashboard query layers use different retentions?

**PASS** when you have read-only evidence of config/version/series/disk and correctly explain the limits **without altering TSDB data**.

## 31. Lab B — Comparing Three Policies on a Prometheus Sandbox

**Safety boundary:** all config changes in Lab B must run strictly on an **isolated test Prometheus**, using a disposable TSDB path/PVC with no production data and no link to production Alertmanager. Without a sandbox, complete only the sizing math and GET portion of Lab A.

### Step 1 — Confirm Version and Configuration Method

On a Prometheus release supporting runtime-reloadable YAML config, you can test three variants:

~~~yaml
# Variant A — age limit only:
storage:
  tsdb:
    retention:
      time: 7d
      size: 0
~~~

~~~yaml
# Variant B — size limit only:
storage:
  tsdb:
    retention:
      time: 0
      size: 10GB
~~~

~~~yaml
# Variant C — both:
storage:
  tsdb:
    retention:
      time: 7d
      size: 10GB
~~~

**These are three alternative snippets, not three blocks pasted sequentially into one file**; place exactly one `storage:` block into your sandbox's complete Prometheus config. If your lab version lacks YAML field support, use matching CLI flags or upgrade safely; **never inject unsupported YAML fields**.

### Step 2 — Validate Configuration

~~~bash
# Run on your lab host with your real config path.
promtool check config /etc/prometheus/prometheus.yml
~~~

If schema errors occur, consult docs for your Prometheus version. Never "fix" it by deleting all retention settings and claiming the lab passed.

### Step 3 — Apply in Sandbox

Reload or roll out in the sandbox and verify via:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb/blocks'
~~~

You do not need to wait 7 full days to verify each policy. If the sandbox has run only 20 minutes, no 7-day-old block exists to prune; the lab can **only confirm config loading and predict impact**, not verify live deletion.

Testing genuine retention deletion in an advanced exercise requires synthetic historical data and version-supported block-creation/backup workflows, avoiding overlapping backfills onto an active Head/WAL. Never use production TSDBs as fixtures.

### Step 4 — Compare Risks

| Question | A: 7d | B: 10GB | C: 7d + 10GB |
|---|---|---|---|
| Has an age retention target? | Yes | No | Yes |
| Has a size budget? | No | Yes | Yes |
| Guarantees 7 days if ingest spikes? | No, disk may fill | No | No, size may trigger early |
| Guarantees disk stays under 10GB? | No | No, due to head/WAL/compaction | No, same reason |
| When new samples stop arriving? | Old blocks eventually expire by age | Size may never trigger | Time can still trigger |
| Requires capacity monitoring? | Yes | Yes | Yes |

**PASS** when you accurately explain the trade-offs and pick the right config for the goal—**not** by deleting the most blocks.

## 32. Lab C — Sizing Problem Before Committing to 30 Days

A team proposes:

~~~text
Targets:               250
Series/target:         2,000
Scrape interval:       15s
Required retention:    30 days
Storage volume:        100 GiB
Planned size cap:      80 GiB
Assumed compression:   1.5 bytes/sample
~~~

### Step 1 — Calculate Series and Ingestion Rate

~~~text
Active series ≈ 250 × 2,000 = 500,000
Samples/second ≈ 500,000 / 15 = 33,333.33
~~~

### Step 2 — Forecast 30-Day Sample Bytes

~~~text
30 days = 2,592,000 seconds
Samples ≈ 33,333.33 × 2,592,000
        = 86,400,000,000 samples

Sample bytes ≈ 86.4 billion × 1.5
             = 129.6 billion bytes
             ≈ 120.7 GiB
~~~

Even the **compressed sample estimate alone** already exceeds the entire 100 GiB volume **before adding** index/WAL/head/compaction, so a 30-day local retention goal is **infeasible** under current assumptions.

### Step 3 — Evaluate Options

| Option | Expected impact | What to check |
|---|---|---|
| Increase scrape interval 15s → 30s | Halves sample volume for evenly scraped series | Are SLOs/alerts fine with lower resolution and rate windows? |
| Cut active series 500k → 250k | Reduces ingest and head cardinality | Avoid dropping SLO-critical metrics/buckets |
| Expand volume 100 → 250 GiB | Expands local storage budget | Cost, compaction buffer, WAL, snapshots |
| Adopt remote long-term storage | Keeps 30-day history in dedicated backend | Latency, remote retention/HA/backups |
| Set only `time: 30d` | Does not lower ingestion rate | Disk can still fill up, especially with no size cap |
| Raise `size: 120GB` on 100 GiB PVC | Raises a config number on paper | **Does not create** physical capacity |

### Step 4 — Verify the Model

Compare forecasts against real self-metrics (when available): `sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))`, head series, and multi-day disk growth. If workloads peak at month-end, size around peak behavior rather than one quiet morning average.

**Core answer:** 30-day retention is a historical commitment; meeting it requires **matching capacity and controlled ingestion**, not merely typing `30d`.

## 33. Runbook When Retention Falls Short of Expectations

### Scenario: "Set 30d Yet Only 12d Queryable"

1. **Confirm datasource:** is Grafana querying local Prometheus or a query proxy/remote backend?
2. **Check effective config:** `storage.tsdb.retention.time`, `size`, flags, and version.
3. **Check if size cap triggered early:** inspect disk trends and block cleanups.
4. **Check loaded block min/max times:** note the oldest block; if size deleted older data, setting time 30d will not restore it.
5. **Check selectors:** did metric names or labels change over the last 12 days so older queries miss?
6. **Check scrape/discovery:** was the target actually scraped on those earlier days?
7. **Check ingestion/cardinality:** were dynamic labels or histogram buckets added, inflating data volume?
8. **Check backups/remote:** does long-term data live elsewhere? Never infer remote retention from local retention.
9. **Propose fix:** cut series, expand storage, or route long-term queries properly; back with math.
10. **Document data gap:** if data was deleted, report exact scope and reporting/SLO impact.

### Scenario: "Lowered Retention Yet Disk Didn't Drop Immediately"

1. Confirm the new config actually loaded/reloaded, not just merged in Git.
2. Check which blocks are **completely expired**, not partially expired.
3. Inspect background retention/compaction logs and cleanup cadence.
4. Measure bytes across WAL, head, persistent blocks, snapshots, and non-TSDB data on the same volume.
5. Watch ingestion rate while waiting: if write throughput exceeds deleted block bytes, total disk usage can still climb.
6. Never manually delete block dirs/WAL or run indiscriminate Admin API deletes.
7. If nearly out of disk, prioritize capacity stability and curtailing ingestion; escalate to the storage owner.
8. Close the incident only once the filesystem has margin and Prometheus queries/scrapes work normally—not merely because config says `time: 7d`.

## 34. Common Errors and Diagnostics

| Symptom | Common cause | Check |
|---|---|---|
| Prometheus rejects `storage.tsdb.retention` | Older version lacking YAML retention support | `buildinfo`, `promtool check config` |
| CLI says 15d retention while YAML says 30d | Modern YAML fields take precedence | `status/config`, flags, runtime info |
| Grafana shows only 10d despite `time: 30d` | Size cap triggered early or wrong datasource | Disk trend, loaded blocks, datasource |
| Disk full with `size: 80GB` | WAL/head/churn/compaction/snapshots outside cleanup scope | Volume metrics, head series, WAL bytes |
| Block deletion does not happen instantly | Block not fully expired or awaiting background sweep | `minTime`/`maxTime`, TSDB logs |
| Disk rises during compaction | Source and output blocks temporarily coexist | Compaction duration, free disk margin |
| Retention > 0 yet no old data | Metric wasn't scraped back then or labels changed | Targets, queries at old timestamps, labels |
| Raising time retention didn't restore purged data | Retention does not restore history | Backups/remote, timestamp of policy change |
| `rate(...[30d])` sees only 15d locally | Range selector cannot synthesize expired samples | Check datasource and data availability |
| Self-metric head samples surge | Ingest throughput or cardinality jumped | `head_series`, `created_total`, per-metric stats |
| High `head_series` after rollout | Dynamic labels/route IDs/pod churn | `/api/v1/status/tsdb` |
| Snapshots filled the PVC | Backups kept in same failure domain without lifecycle | Snapshot inventory, off-node copy |
| Deleted locally yet still in remote | Each backend maintains independent retention | Remote store/query layer |
| Alert "resolved" after data aged out | Empty vector due to missing samples | Raw/recorded metric coverage, scrape alerts |
| Size/percentage config fails to load | Experimental/incompatible schema | Check config, version, logs |
| NFS PV causes TSDB errors | Filesystem lacks required POSIX guarantees | Storage support matrix, logs/corruption |
| One-off delete API didn't shrink disk | Tombstones don't free space immediately | TSDB maintenance; avoid blind repeated deletes |

### Action Order When Production Disk Nears Full

**Never start with deletion commands.** Priority order: verify real filesystem → protect availability → inspect ingestion/cardinality/WAL/snapshots/compaction → expand capacity or curb sources if needed → evaluate approved retention changes/backups → observe and verify. When critical data is at risk, follow official system recovery guidance rather than random file-deletion tips.

## 35. Self-Assessment Exercises with Answers

**1. What question does time-based retention answer?**

**Answer:** How far back the local TSDB is configured to retain history, deleting **completely expired blocks** rather than individual samples down to the second.

**2. Does size retention `size: 80GB` guarantee a 100 GiB volume never exceeds 80 GiB?**

**Answer:** No. WAL, head chunks, compaction, snapshots, and other files can push disk usage past that mark. Size retention is not a filesystem quota.

**3. Both `time: 30d` and `size: 80GB` are active. If size triggers with only 18 days of data, does it wait until day 30 to delete?**

**Answer:** No. **Whichever condition triggers first** can delete older blocks sooner.

**4. If neither time nor size is configured, what does local Prometheus Server typically default to?**

**Answer:** **15 days** per official docs; still verify the real deployment's version and config.

**5. In current config syntax, what does `retention.time: 0` mean?**

**Answer:** Disables time-based retention in supporting versions; it does not guarantee keeping data forever since size/disk limits still apply.

**6. In current config syntax, what does `retention.size: 0` mean?**

**Answer:** Disables size-based retention; data can still expire by time if time retention is enabled.

**7. Why might a sample older than 30 days still be queryable with 30d time retention?**

**Answer:** The sample sits in a block not yet **fully expired**, or background cleanup hasn't run yet. Retention acts per block, not per sample.

**8. Why can disk usage rise temporarily during compaction?**

**Answer:** **Source blocks and the output block** can coexist until cleanup completes safely.

**9. Up to roughly what percentage of allocated disk does Prometheus recommend setting size retention?**

**Answer:** Around **80–85%** per reference docs, leaving 15–20% for compaction; workloads with large WAL/head may require extra margin.

**10. Why can lowering size retention not immediately shrink WAL/head?**

**Answer:** When enforcing size, Prometheus primarily **deletes older persistent blocks**, whereas WAL/head hold active data required for ingestion and replay.

**11. Roughly how many samples/second do 500,000 active series scraped every 15s generate?**

**Answer:** `500000/15 ≈ 33333` samples/second assuming one successful sample per series per scrape.

**12. At 20,000 samples/s for 15 days and 1.5 bytes/sample, how much raw compressed block space is needed?**

**Answer:** `20,000 × 1,296,000 × 1.5 = 38.88 billion bytes ≈ 36.2 GiB`, excluding index/WAL/churn/compaction.

**13. On a 100 GiB volume, does `size: 120GB` resolve disk pressure?**

**Answer:** No. Setting a retention limit larger than physical capacity does not create disk space.

**14. When changing retention from 7d to 30d, do deleted samples from day 20 return?**

**Answer:** No. You need backups or remote storage holding that data; raising retention only keeps future data longer.

**15. Does 15d local retention delete samples already remote-written to a long-term backend?**

**Answer:** Not automatically. Remote retention and deletion policies are separate.

**16. Local Prometheus A changes retention. Does HA replica B automatically update too?**

**Answer:** Not unless a shared management system rolls the config out to B. Each local TSDB maintains its own effective config.

**17. Does retention automatically downsample 15s samples into 1h samples for older days?**

**Answer:** No. Local TSDB compaction is not business downsampling; long-term storage or recording rules require separate design.

**18. Why does a `user_id` label shorten the historical horizon when size cap is enabled?**

**Answer:** Many label values create massive series counts, inflating head/index/WAL and ingested bytes; the size cap therefore deletes older blocks sooner.

**19. If a "Last 30d" dashboard displays only 15d, can you conclude the service had zero activity during the first 15d?**

**Answer:** No. Local datasource retention may have expired, labels/targets may have changed, or data may live in another source.

**20. Does `increase(counter[30d])` recover 30 days if local storage only holds 15 days?**

**Answer:** No. Range selectors cannot reconstruct expired raw samples; results will miss the earlier range.

**21. Can a recording rule receive a separate 90d retention within the same local TSDB?**

**Answer:** Not via the global time/size retention settings; recorded outputs are ordinary TSDB series with no separate exemption.

**22. Why can snapshots stored inside the data path increase disk-full risk?**

**Answer:** Snapshots consume extra space in the same failure domain with an independent lifecycle; TSDB retention does not automatically prune snapshots like historical blocks.

**23. Which endpoint shows head cardinality statistics without deleting data?**

**Answer:** `GET /api/v1/status/tsdb`, paired with self-metrics and filesystem metrics.

**24. Which endpoint can show min/max times for each loaded block?**

**Answer:** `GET /api/v1/status/tsdb/blocks` on supporting versions; it is experimental and its schema may change.

**25. Why is a passing `promtool check config` insufficient to declare a retention rollout successful?**

**Answer:** Validation checks syntax/schema only; you must verify config loading/reloading/rollout, runtime config readback, metrics, TSDB blocks, and disk behavior.

**26. Should you directly delete WAL/block files on a running Prometheus at 95% disk?**

**Answer:** No. That risks corruption or data loss; follow an official recovery runbook and address capacity/ingestion.

**27. Is `percentage: 80` supported across every Prometheus version?**

**Answer:** No. Current documentation marks it **experimental**; verify version/schema and filesystem-size detection support.

**28. Why does `predict_linear` on free disk not guarantee accuracy across a compaction run?**

**Answer:** Linear trends poorly model step-function jumps from retention cleanup, snapshots, or compaction. Maintain buffers and real-time monitoring.

## 36. Retention Policy Acceptance Checklist

| Area | Question / Output to verify |
|---|---|
| **Goal** | How many days of history are needed for incidents, SLOs, reporting, and audits? |
| **Scope** | Which local TSDB, which replica, which remote backend/datasource? |
| **Version** | Does it support YAML `storage.tsdb.retention` and optional `percentage`? |
| **Config source** | Are there conflicts or precedence issues across YAML/CLI/Operator/Helm? |
| **Time limit** | Target data age, 15d default, disabled when set to 0? |
| **Size limit** | Understood that size counts WAL/head yet deletes only persistent blocks? |
| **Both** | Which limit triggers first under current ingestion? |
| **Units** | Are B, GB/GiB, and durations `d/h/m` interpreted accurately? |
| **Block granularity** | Accounted for full block expiry, compaction, and cleanup delay? |
| **Ingestion** | Measured real sample rate, head series, and churn? |
| **Cost** | Included bytes/sample, index, WAL, `chunks_head`, and snapshots? |
| **Buffer** | Size cap leaves at least ~15–20% per guidance, adjusted for workload? |
| **Cardinality** | Checked for dynamic ID labels, bucket explosions, or duplicate metrics? |
| **Storage** | PV/local filesystem reliable and compatible with TSDB POSIX needs? |
| **Backup** | Data at risk from lowering retention has snapshots/off-node backups? |
| **Version test** | Matching `promtool check config` passed? |
| **Rollout** | Reload vs. flag restart and Operator reconciliation clear? |
| **Readback** | Effective config, oldest blocks, disk, and timestamped queries verified? |
| **Grafana/SLO** | Historical queries/recording/alerting handle No data and retention bounds properly? |
| **Long-term** | Remote write/read, HA, and backups have separate retentions, permissions, and SLAs? |
| **Recovery** | Owner, changelog, rollback, disk incident runbook, and stop conditions defined? |

## 37. Official References

Always read documentation matching the **exact Prometheus version you operate** when configuring or modifying retention:

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB layout, head/WAL, blocks, compaction, time/size retention, triggering precedence, 80–85% buffer, sizing formula, snapshots, and filesystem warnings.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `storage.tsdb.retention` section, precedence over legacy CLI flags, runtime reload, and experimental `percentage` field.
- [Prometheus — Command-line prometheus](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): CLI flags `--storage.tsdb.path`, `--storage.tsdb.retention.time`, and `--storage.tsdb.retention.size`, plus deprecation status by release.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/buildinfo`, `/status/config`, `/status/flags`, `/status/runtimeinfo`, `/status/tsdb`, `/status/tsdb/blocks`.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): config reloading and securing lifecycle endpoints.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range selectors, lookback, staleness when historical data is absent.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `predict_linear`, and limits under missing samples.
- [Prometheus — Naming best practices](https://prometheus.io/docs/practices/naming/): reducing series churn, label design, and cardinality.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): recorded time series also write into TSDB; choosing names, labels, and windows.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): remote write pressure and ingestion/WAL impacts.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): config validation and TSDB inspection tools when needed.

## 38. Conclusion

**Time-based retention** caps the historical age of the local TSDB; **size-based retention** caps block storage budgets by removing the oldest blocks. When both are enabled, **whichever triggers first** can remove data sooner. No mechanism preserves individual samples down to an exact expiration timestamp: Prometheus prunes **completely eligible blocks** on background maintenance and compaction cycles.

Size limits are **not hard quotas over the entire filesystem**: WAL, head chunks, compaction, snapshots, and neighbor workloads can exceed the cap—even when no removable old blocks remain. Sizing must start from **samples/second × duration × bytes/sample** and include cardinality, index, WAL/head, and compaction buffers; Prometheus recommends keeping **roughly 15–20% or more** headroom when configuring size retention. On modern versions, use YAML `storage.tsdb.retention` where supported; on older releases, verify flags and precedence via `buildinfo`/config/runtime.

Before changing production retention, **measure real ingestion and disk usage, check version/config, forecast the historical horizon, back up data at risk of deletion, validate and roll out with approval, and read back from TSDB/Grafana**. If you require 30 days yet the volume is too small, increasing `time: 30d` on paper fixes nothing: you must reduce cardinality/ingest, provision more capacity, or route long-term history to a backend with appropriate retention. Doing so keeps Prometheus serving trustworthy data for PromQL, recording/alerting rules, and incident response.
