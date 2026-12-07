# Planning CPU, RAM, IOPS, Network, and Sharding Thresholds

## 1. Operational Problem: How Much Capacity to Add, and When to Split Load?

A Prometheus cluster collects metrics from hundreds of applications. The infrastructure team plans to double target count, extend retention from 15 days to 30 days, add alerting rules, and open Grafana dashboards to more teams. Before scaling, they need concrete answers:

- Does the current host have enough **CPU** to scrape, ingest, compact, evaluate rules, and serve PromQL simultaneously?
- How much will **RAM** grow as time series count or series churn rises?
- Does the **disk** have enough write bandwidth, IOPS, low latency, and free space for WAL, chunks, compaction, and retention?
- Can the **network** sustain `/metrics` payloads, remote write, and Grafana query responses?
- At what point should we **optimize within one Prometheus**, and when should we **shard targets**, **isolate query workloads**, or adopt **remote/long-term storage**?
- How do we expand capacity while preserving SLI completeness, alerting accuracy, and recovery reliability?

**There is no single maximum CPU, RAM, or active series number that fits every Prometheus deployment.** One million series made of steady Gauges with light querying behave very differently from one million series coming from multi-bucket classic histograms with churning labels scanned by hundreds of panels per minute. Capacity planning is a cycle of **measuring, modeling, load-testing, reserving headroom, and re-verifying post-change**—not picking machine sizes by target count alone.

This lesson belongs to the **Performance** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module. Its scope links scrape/discovery/relabeling, time-series labels, PromQL, recording/alerting rules, and TSDB to Grafana, cardinality, and reliable operations.

**After this lesson, you will be able to:**

1. Design an input measurement sheet covering all load types: scrape, ingestion, rule evaluation, query, and remote write.
2. Forecast **samples/s**, **active series**, **series churn**, network ingress/egress, and retention storage.
3. Read and interpret CPU core-seconds/s, RSS, heap, disk throughput, IOPS, I/O latency, and network traffic.
4. Distinguish hard system limits from internal warning thresholds and discussion-starter heuristics.
5. Build baseline, growth, peak, failure/failover, and compaction scenarios.
6. Optimize labels, cadences, queries, and rules before scaling hardware or splitting workloads.
7. Recognize when to shard by targets, isolate query workloads, add remote storage, or deploy HA.
8. Run a bounded-scale Docker Compose lab to collect measurements and build a decision table.
9. Write a runbook and checklist before changing production capacity.

## 2. Resource Map: One Prometheus Serves Multiple Concurrent Workloads

~~~mermaid
flowchart LR
    SD["Discovery / targets"] --> SCR["Scrape HTTP & parse"]
    EXP["Exporters /metrics"] -->|"Ingress network"| SCR
    SCR --> ING["Appender / ingestion"]
    ING --> HEAD["Head series + chunks"]
    ING --> WAL["WAL writes"]
    HEAD --> BLK["Block compaction + retention"]
    WAL --> DISK[("Local disk / IOPS / throughput")]
    BLK --> DISK
    HEAD --> QUERY["PromQL engine"]
    BLK --> QUERY
    QUERY --> RULE["Recording & alerting rules"]
    QUERY --> API["Query API"]
    RULE -->|"Recorded samples"| ING
    RULE -->|"Firing alerts"| AM["Alertmanager"]
    API -->|"Query response / egress"| GF["Grafana / clients"]
    ING --> REM["Remote-write queue / network"]
    REM --> BACK["Remote backend"]
~~~

This diagram is a conceptual model; it does not depict exact syscall order, flush/fsync timing, or how specific Prometheus versions read WAL for remote write. All components share CPU, RAM, I/O, and network; one heavy workload can stall another.

| Workload | CPU | RAM | Disk / IOPS | Network |
| --- | --- | --- | --- | --- |
| **Scrape + parse** | Parse exposition, label processing, relabeling | Temporary buffers, target state | Little directly; hands samples to ingestion | HTTP ingress, TLS/connection overhead |
| **TSDB ingestion** | Series lookup, encoding, WAL/chunks | Head index, active chunks, mmap working set | WAL writes, chunks, metadata | Downstream remote write if configured |
| **Compaction / retention** | Compress/merge/index blocks | Temporary working set | Block reads+writes, peak I/O, disk headroom | Usually low for local TSDB |
| **Recording/alert rules** | PromQL evaluation | Query working set, state, output | Chunk reads; recording rules also write samples | Alert traffic to Alertmanager |
| **Interactive queries** | PromQL scans, aggregation, joins | Vector/matrix working set | Chunk/index reads, page cache | JSON/protobuf responses to API/Grafana |
| **Remote write** | Serialize/compress/send | Queues/shards/buffers | May touch WAL/queue persistence | Egress to backend and retries |

### 2.1. Why Evaluate Workloads Together?

Suppose a 1-month query burns heavy CPU right when block compaction runs while rules evaluate every 15 seconds. Each task alone finishes cleanly on an idle server; together they can cause:

- Queries extending or hitting timeouts.
- Rule group durations exceeding evaluation intervals, causing missed iterations.
- CPU throttling or memory pressure raising scrape durations.
- Higher disk read/write latency slowing ingestion and compaction.
- Remote-write queues backing up when network/backends lag.

Therefore capacity planning must account for **peak hours and overlapping workloads**, not daily averages.

### 2.2. Distinguishing Four Types of "Threshold"

| Threshold type | Meaning | Example |
| --- | --- | --- |
| **System hard limit** | Enforced config/resource ceiling | Container memory limit, `--query.max-samples`, filesystem size |
| **Measured saturation point** | Load where SLOs/scrapes/rules start degrading | Query p95 misses target once active series reaches benchmarked level |
| **Internal warning threshold** | Alert trigger ahead of saturation | Sustained high CPU with thin remaining headroom |
| **Load-splitting trigger** | Point where scale-up/tuning no longer covers growth/failure headroom | Forecast exceeds validated capacity within one quarter even after tuning |

Never treat a heuristic like "above 1 million series you must shard" as law. Measure **series types, churn, query load, rules, disk, and SLOs** in your specific environment.

## 3. Gathering Input Telemetry Before Sizing Machines

### 3.1. Baseline Measurements Required

Across at least one full cycle covering **weekdays, peak hours, and release/compaction events** (e.g., 7–14 days if weekly patterns exist), collect:

| Category | Signals to measure | Why |
| --- | --- | --- |
| Targets | Expected total targets, `up`, target churn | Discovery can drop targets even when average `up` looks good |
| Scrape | `scrape_interval`, timeout, duration, bytes/scrape | HTTP/parse demand and network ingress |
| Sample rate | Actual samples/s appended to Head | Write demand for WAL/chunks |
| Cardinality | Active Head series, series created/removed | RAM/index and startup replay speed |
| Histograms | Buckets and label combinations | Classic histograms multiply series counts |
| Rule workload | Group counts, intervals, durations, errors/misses | Background CPU/latency load |
| Query workload | QPS, active queries, time range, step, p95/p99 duration | Peak CPU/RAM/I/O and dashboard SLA |
| CPU | Core-seconds/s, quota, throttling | Headroom for concurrent workloads |
| Memory | RSS, Go heap, cgroup/container memory, OOM events | Working set and peak RAM |
| Storage | Block bytes, WAL/head chunks, free space, IOPS/latency | Retention, compaction, and recovery |
| Network | Inbound scrape, outbound remote write, query responses | Bandwidth, retransmissions, backlog |
| Availability | Restart/replay time, disk full, remote lag, scrape gaps | Recovery resilience, not just steady-state speed |

Never treat an idle-hour snapshot as a baseline. Capture **p50/p95/p99 or contextual peaks**, trends, and post-release shifts rather than relying on an isolated measurement glitch.

### 3.2. Four Minimum Scenarios

1. **Baseline:** current targets, intervals, dashboards, rules, and normal traffic.
2. **Growth:** planned target/series expansion (e.g., +30% over six months).
3. **Peak/incident:** many viewers opening long-range dashboards, increased alerting, more exporter/route metrics during outages.
4. **Failure/failover:** one shard/backend/network path fails; remaining components absorb load, remote write retries, and restore/replay must meet RTO.

Without growth headroom, a setup that "works today" can break on the very next deploy that bumps metric cardinality.

### 3.3. Separate Business Needs from Measurement Mechanics

A goal like "30-day dashboards must load under 3 seconds" differs from "scrape every 15 seconds without losing alerts." Never switch all scrapes to 1 minute just to speed up 30-day queries if doing so blinds short-window alerts.

Document explicitly:

- **Critical signals:** error ratio, availability, latency, saturation, burn rate, database/storage health.
- **Observation windows:** 1m/5m/1h/7d/30d per SLO and metric type.
- **Max detection latency:** time from fault onset to scrape, rule evaluation, and notification.
- **Data retention:** short-term debugging and long-term reporting may belong on separate storage tiers.
- **Query consumers:** Grafana dashboard refreshes, API clients, automation, rule evaluators.

A sound capacity plan meets **observability quality** at sensible cost; "saving 30% CPU" is pointless if you lose 50% of critical samples.

## 4. Ingestion Modeling: Samples/s, Active Series, and Churn

### 4.1. Estimating Samples/Second per Job

Let:

- \(N_j\): actively scraped targets in job \(j\).
- \(M_j\): average samples ingested per target per scrape after filtering.
- \(S_j\): scrape interval of job \(j\) in seconds.
- \(R_\mathrm{rule}\): recorded samples/second from recording rules.

Under steady successful scrapes and stable target counts:

\[
R_\mathrm{ingest}\approx\sum_j\frac{N_jM_j}{S_j}+R_\mathrm{rule}+R_\mathrm{internal}.
\]

\(R_\mathrm{internal}\) captures self-scrape and other internal metrics not listed in jobs. This is an **estimate**; real numbers vary with failed scrapes, staleness, scrape limits, target churn, timestamps, and rejected samples.

Example:

| Job | Targets | Samples/target/scrape | Interval | Projected samples/s |
| --- | ---: | ---: | ---: | ---: |
| `api` | 200 | 2,000 | 15s | 26,667 |
| `node` | 100 | 800 | 30s | 2,667 |
| `database` | 40 | 4,000 | 30s | 5,333 |
| **Total (three jobs)** | **340** | — | — | **~34,667** |

Rounded from \(200\times2000/15+100\times800/30+40\times4000/30=34{,}666.7\) samples/s. This is a **projection**, not a benchmark result.

### 4.2. Active Series Do Not Equal Sample Rate

Two workloads:

~~~text
Workload A:  50,000 series × every 5s  ≈ 10,000 samples/s
Workload B: 300,000 series × every 30s ≈ 10,000 samples/s
~~~

Identical sample rates, yet B carries six times as many series identities—driving Head index, labels/postings, memory, WAL metadata, and startup replay. Never size RAM from samples/s alone.

### 4.3. Churn Adds Overhead Beyond Existing Samples

~~~text
http_requests_total{request_id="a10..."} 1
http_requests_total{request_id="b20..."} 1
http_requests_total{request_id="c30..."} 1
~~~

If `request_id` changes on every request, new series spawn continuously even at flat traffic/s. New series require labels/index and WAL records, while vanished series linger in the Head before cleanup.

Better design:

~~~text
http_requests_total{route="/api/orders/{id}",method="GET",status_class="2xx"} 420980
~~~

with bounded labels and clear metric names/units. Use tracing/logging for request ID lookup; never put user IDs, emails, access tokens, raw URLs, session IDs, or order IDs into labels.

### 4.4. Histograms Multiply Series Counts

A classic histogram has \(B\) configured finite bucket boundaries plus `+Inf`, `_sum`, and `_count`—**roughly \(B+3\) float series per label set**. With 12 finite buckets and 500 active label combinations:

\[
500\times(12+3)=7{,}500\ \text{series}.
\]

Adding 20 `route` values and 5 `status` values multiplies total combinations rapidly. Native histograms carry different encoding/cardinality trade-offs; do not apply this classic bucket multiplier to all sample types.

**Never drop SLO-critical buckets** (e.g., `≤300ms`, `≤500ms`, or needed for p95/p99) blindly just to cut cardinality.

### 4.5. Cross-Checking Real Self-Metrics

~~~promql
# Head series (series in the recent operational window of local TSDB).
prometheus_tsdb_head_series

# Actual sample append rate, if exposed in this version.
rate(prometheus_tsdb_head_samples_appended_total[5m])

# New series creation rate.
rate(prometheus_tsdb_head_series_created_total[5m])

# Samples from the most recent scrape (not samples/second).
scrape_samples_scraped

# Samples from the most recent scrape after metric relabeling.
scrape_samples_post_metric_relabeling
~~~

Self-metric names/labels can vary across versions; verify `/metrics` on your running Prometheus before building alerts. **Never fill empty vectors with zero** and assume healthy ingestion.

`sum(scrape_samples_post_metric_relabeling)` sums samples from **latest scrapes**, not true ingest rate when jobs use mixed intervals. Use `head_samples_appended_total` for real write throughput and reconcile against job-level estimates.

## 5. CPU Planning: Measuring Used Cores, Headroom, and Burst Concurrency

### 5.1. What Is Core-Seconds/s?

Prometheus commonly exposes Counter `process_cpu_seconds_total`. Its rate shows CPU core-seconds consumed per wall-clock second:

~~~promql
rate(process_cpu_seconds_total{job="prometheus"}[5m])
~~~

Returning `3.5` means the process uses an average equivalent to **3.5 CPU cores** over that window, not 3.5% of host CPU. Against an 8-core quota:

\[
\text{quota ratio}=\frac{3.5}{8}=43.75\%.
\]

Quotas, cpusets, scheduler noise, co-located workloads, and CPU throttling mean "8 vCPU allocated" does not always behave like 8 dedicated physical cores. Never inspect host CPU alone when Prometheus runs inside a CPU-capped container.

### 5.2. Measure per Instance Without Mixing Replicas

~~~promql
rate(process_cpu_seconds_total{job="prometheus"}[5m])

# Across multiple replicas, preserve instance or replica labels.
sum by (instance) (
  rate(process_cpu_seconds_total{job="prometheus"}[5m])
)
~~~

`sum by(instance)` works when `instance` is unique. Across clusters sharing instance names, add `cluster`/`prometheus` per your label contract; never sum two servers' CPU into one server's footprint.

### 5.3. Measurement-Backed CPU Forecast Model

Let:

- \(C_0\): CPU cores measured at baseline under a known load profile.
- \(R_0\): baseline ingestion samples/s.
- \(R_1\): projected ingestion samples/s.
- \(C_\mathrm{ingest}\): CPU attributed to ingestion (when isolated by benchmark).
- \(C_\mathrm{query}\), \(C_\mathrm{rules}\), \(C_\mathrm{compact}\): demands from other workloads.

A rough model:

\[
C_\mathrm{planned}\approx
C_\mathrm{ingest}(R_1)+
C_\mathrm{query,peak}+
C_\mathrm{rules,peak}+
C_\mathrm{compact,peak}+
C_\mathrm{overhead}.
\]

**Never multiply \(C_0\times R_1/R_0\) across the board** when baseline includes differing queries, compaction, or series churn. Linear scaling applies only to the **measured isolated ingestion share** within reasonable bounds; near saturation, latency and CPU degrade non-linearly.

Example from representative benchmarking:

~~~text
Ingestion + scrape at planned peak:   3.0 cores
Peak-hour rules:                      1.0 cores
Typical query workload:               1.5 cores
Concurrent compaction/overhead:       1.0 cores
------------------------------------------------
Estimated concurrent demand:          6.5 cores
~~~

These are **hypothetical values**. Under an 8-core quota, additive headroom is only 1.5 cores—requiring burst/partial-failure tests and throttling checks. An 8-core machine may be **risky** even if the daily average is only 3 cores.

### 5.4. Suggested CPU Operational Thresholds

Depending on SLOs and benchmark experience, an internal policy might start with:

- **Observe:** CPU ≥60% of quota sustained across peaks; investigate load sources.
- **Plan:** CPU ≥70–75% of quota at peak p95 or trending past headroom; plan optimization/capacity expansion.
- **Escalate:** CPU throttling, missed rule iterations, scrape timeouts, or degraded query SLOs even before average CPU crosses thresholds; act immediately.

**These are illustrative policy markers, not rigid Prometheus standards.** A server at 40% CPU can still bottleneck on disk I/O; a server at 85% peak CPU in isolated tests may pass if SLOs and failover headroom hold.

### 5.5. Queries Can Consume All Spare CPU

A 30-panel dashboard opened by 10 concurrent users refreshing every 10 seconds generates:

\[
\text{Nominal QPS}\approx\frac{30\times10}{10}=30\ \text{queries/s}
\]

if each panel issues a query without caching/batching. With long `query_range` spans, each query scans thousands of series and burns substantial CPU/memory. Never assume "stable target count means CPU won't spike" when client/dashboard usage grows.

Prometheus exposes flags bounding query concurrency, timeout, and max samples; tune them to your version and benchmarks. **Raising `--query.max-concurrency` arbitrarily creates zero extra CPU**—it simply intensifies contention between queries and rules.

## 6. RAM Planning: Head Series, Working Set, Go Heap, and OOM

### 6.1. Main Memory Components

A Prometheus server holds:

- **Head series metadata:** metric names, labels, postings/indexes, references, active state.
- **Active chunks:** recent samples, codecs, and Head structures.
- **Mapped chunks / page cache:** disk data mapped/cached by the OS; RSS/cgroup accounting differs from Go heap.
- **Query engine working set:** vectors, range samples, aggregations, joins, histograms, serialized responses.
- **Rule evaluation working set** and output series.
- **Scrape buffers** and remote-write queues, compression, and network buffers.
- **Go runtime/GC overhead**.

Hence you cannot estimate total RAM as `samples × 8 bytes`. Series require metadata/index structures; histogram samples and high-cardinality labels carry distinct costs.

### 6.2. Head Series and RAM: Measure Local Empirical Factors

On a specific version and test workload, adding \(100{,}000\) active series while holding other workloads relatively flat might raise process RSS by \(250\) MiB. A *local empirical factor*:

\[
b_\mathrm{effective}\approx
\frac{250\times1024^2}{100{,}000}
\approx2{,}621\ \text{bytes/series}.
\]

**This is not a Prometheus constant.** That observed delta mixes chunk activity, Go heap, label lengths, query caches, GC, mmap, and measurement artifacts. Never multiply `2,621 B/series` across every production cluster without benchmarks and safety margins.

### 6.3. Go Heap Differs from RSS and Cgroup Memory

~~~promql
# Prometheus process RSS (bytes).
process_resident_memory_bytes{job="prometheus"}

# Go heap allocation, on versions exposing this self-metric.
go_memstats_heap_alloc_bytes{job="prometheus"}

# Head series count.
prometheus_tsdb_head_series
~~~

`RSS` does not equal `Go heap`. Container memory usage may also include page cache and other kernel accounting depending on cgroup/OS, and container memory limits can trigger OOM even while the host has free RAM.

Read together: process RSS, container usage/working set/limit, OOM/restarts, and Head series. When RSS rises while `head_series` stays flat, inspect query traffic, mmap/page cache, scrape sizes, Go GC, and compaction instead of blaming cardinality.

### 6.4. Peak Queries Can Push RAM Up Non-Linearly

A `query_range`:

~~~promql
sum by (service, route, status) (
  rate(http_requests_total{environment="prod"}[1h])
)
~~~

across millions of series and many evaluation steps holds huge vectors/data simultaneously. Multiple concurrent viewers running similar queries can push peak RAM well past Head-only estimates.

Tuning `step`, time ranges, selector scopes, recording rules, or query limits cuts that load. **Never just keep adding RAM while letting dashboards expand points and series unchecked.**

### 6.5. Budgeting Memory Headroom for Failure Modes

A realistic plan budgets RAM for:

- Planned Head cardinality growth.
- Deployment overlaps where **old label series + new label series** coexist in Head before older series age out.
- Peak Grafana queries and rule evaluations.
- Go GC/mmap/page cache and buffer bursts.
- Startup WAL replay, which can exhibit a different memory profile than steady runtime.

**Illustrative internal policy** (tailor via benchmarks):

| Level | Signal | Action |
| --- | --- | --- |
| Monitor | RSS/working set approaching 60% of memory limit with rising Head series | Audit labels/churn, query concurrency |
| Plan | Peak p95 memory >70–75% of limit or forecast crossing cap next cycle | Benchmark scale-up/sharding, optimize label schema |
| Urgent | `OOMKilled`, abnormal GC pauses/latency, dropped rules/scrapes | Throttle heavy workloads, recover, investigate |

Never rely solely on an RSS ratio, as sudden query bursts or cgroup page-cache accounting can trigger abrupt OOMs.

## 7. IOPS and Disk Throughput: How WAL, Chunks, and Compaction Differ

### 7.1. Distinguishing Bytes/s, IOPS, and Latency

Three metrics:

- **Throughput:** bytes read/written per second, e.g., 80 MiB/s.
- **IOPS:** read/write operations per second; 10,000 IOPS says nothing about each I/O's size.
- **Latency:** duration of one I/O operation, e.g., 2 ms mean or 20 ms p99.

Example: 5,000 random writes/s of 4 KiB each:

\[
5{,}000\times4\mathrm{\ KiB/s}
=20{,}000\mathrm{\ KiB/s}
\approx19.5\mathrm{\ MiB/s}.
\]

A sequential 150 MiB/s stream using large writes can have **lower IOPS** yet far higher throughput. A disk rated for "100,000 IOPS" does not guarantee steady 150 MiB/s compaction if throughput caps, tail latency, burst-credit exhaustion, or neighbor contention exist.

### 7.2. Primary Prometheus I/O Patterns

| Activity | Characteristics | Why it matters |
| --- | --- | --- |
| **WAL append** | Near-sequential record writes, flushed/fsynced per TSDB mechanics | Durable write latency; pressured by high sample rates |
| **Head chunks** | Writing/mmapping recent chunks | Disk/page cache footprint, read faults |
| **Block creation** | Reading Head chunks, writing new chunks/index/meta | Burst writes and combined read/write throughput |
| **Block compaction** | Reading multiple blocks, writing larger compacted block | Needs free disk headroom and periodic I/O capacity |
| **Queries** | Reading index/chunks per labels/time range | Random reads/page cache, tail latency |
| **Retention** | Deleting expired blocks per policy | Reclaims disk by block lifecycle, not sample-by-sample |

**Never treat the WAL like text logs to prune.** Deleting `wal/` or `chunks_head/` on a live Prometheus risks data loss, broken crash recovery, or startup failures.

### 7.3. Measuring IOPS and Throughput on Real Devices

With **node exporter** on the host backing the TSDB disk, common metrics:

~~~promql
# Reads per second on the actual block device.
rate(node_disk_reads_completed_total{device="nvme0n1"}[5m])

# Writes per second.
rate(node_disk_writes_completed_total{device="nvme0n1"}[5m])

# Approximate total completed IOPS.
rate(node_disk_reads_completed_total{device="nvme0n1"}[5m])
+
rate(node_disk_writes_completed_total{device="nvme0n1"}[5m])

# Bytes written per second.
rate(node_disk_written_bytes_total{device="nvme0n1"}[5m])

# Bytes read per second.
rate(node_disk_read_bytes_total{device="nvme0n1"}[5m])
~~~

`nvme0n1` is an **example device**; verify where the Prometheus volume actually lives. Docker/Kubernetes volumes often traverse multi-layer filesystems or network block storage. Map mount path → actual device/provider metrics, and note host disk metrics cover **the whole device** if shared with other workloads.

### 7.4. Average I/O Latency Differs from p99

When node exporter provides cumulative write completion time:

~~~promql
rate(node_disk_write_time_seconds_total{device="nvme0n1"}[5m])
/
rate(node_disk_writes_completed_total{device="nvme0n1"}[5m])
~~~

gives approximate **average seconds/write**, provided counters and windows align. Convert to milliseconds:

~~~promql
1000 *
rate(node_disk_write_time_seconds_total{device="nvme0n1"}[5m])
/
rate(node_disk_writes_completed_total{device="nvme0n1"}[5m])
~~~

**Never call this p99 write latency.** Cumulative time/count counters yield only averages; p95/p99 I/O latency requires storage-backend histograms or dedicated profiling tools. At near-zero write rates, zero denominators produce `NaN`/`Inf` or absent series.

### 7.5. Disk Busy Does Not Capture All Bottlenecks

~~~promql
rate(node_disk_io_time_seconds_total{device="nvme0n1"}[5m])
~~~

reports fraction of time the device had active I/O per kernel/exporter semantics—**not CPU%**, and not max IOPS saturation on multi-queue SSD/NVMe or network volumes. Severe tail latency can occur even well below 100% busy due to network storage or provider throttling quotas.

### 7.6. Disk Headroom for Compaction and Recovery

During compaction, a newly built block temporarily **coexists** with source blocks before old ones are removed. WAL, mmapped Head chunks, checkpoints, and index files also occupy space. Setting `retention.size=499GB` on a 500 GiB disk is **dangerous** even while steady-state blocks fit.

**Suggested starting policy:** reserve ~15–30% of volume space for WAL/Head/compaction swings and near-term growth, refining from **measured peak disk usage, block sizes, write rate, and RTO**. This is a **suggested buffer**, not a Prometheus guarantee; write-heavy or high-churn systems may need more.

### 7.7. When Are IOPS "Enough"?

Do not judge by fixed numbers like 3,000 or 30,000 IOPS. Capacity is sufficient when at **planned peak**:

- WAL appends incur no abnormal errors or latency spikes.
- Scrapes and TSDB never drop samples due to I/O stalls.
- Compaction completes cleanly to maintain block lifecycles without growing backlog.
- Query p95/p99 and rule evaluations meet SLOs.
- Free disk headroom covers upcoming compaction cycles.
- Restart/replay and restore meet recovery time objectives.

If IOPS climbs with zero SLO degradation or saturation forecast, sharding isn't needed yet; if storage p99 read latency hurts queries even at low CPU, **adding CPU alone will not fix it**.

## 8. Network Planning: Scrape Ingress, Query Egress, and Remote Write

### 8.1. Estimating Scrape Ingress Bandwidth

Let `B_j` be average response payload bytes per scrape from one target in job `j`:

\[
R_\mathrm{scrape\_net}\approx
\sum_j\frac{N_jB_j}{S_j}\quad\text{bytes/s}.
\]

Example: 600 targets returning ~160 KiB each every 15 seconds:

\[
\frac{600\times160\mathrm{\ KiB}}{15}
=6{,}400\mathrm{\ KiB/s}
\approx6.25\mathrm{\ MiB/s}.
\]

Converted to link bitrate:

\[
6.25\mathrm{\ MiB/s}\times8
\approx52.4\mathrm{\ Mbit/s}.
\]

This is **raw payload rate**, excluding HTTP/TCP/TLS framing, retransmissions, connection overhead, and concurrent scrapes. Compression and OpenMetrics/protobuf formats alter actual wire bytes. Measure using network metrics/captures.

### 8.2. Never Compute Network Bandwidth as `samples/s × 8 bytes`

Text exposition repeats metric names, labels, and float text on every line; one wire sample takes **far more** than 8 bytes. OpenMetrics, protobuf, and HTTP gzip compression behave differently too.

**Compressed TSDB series on disk are nowhere near the same size as `/metrics` HTTP payloads.** Never use "2 bytes/sample on disk" to size scrape bandwidth.

Where Prometheus exposes `scrape_body_size_bytes` or equivalent, verify version/semantics and use it as a reference. Absence of that metric does not mean zero network traffic; also inspect host/interface/ingress proxy metrics.

### 8.3. Remote Write Adds Egress and Buffer Pressure

With remote write enabled, account for:

- Shipped sample rate, number of receiver backends, and replicas/shards.
- Serialization/compression CPU, HTTP/TLS, batching, and retries.
- Network egress caps and cross-zone/cross-region transfer costs.
- Whether receivers tolerate peak ingest without rate-limiting or transient errors.
- Queue pending sizes, RAM buffers, and catch-up bandwidth after network outages.

There is no fixed compression ratio guaranteeing "each remote-write sample costs X bytes." Measure actual bytes/s, queue metrics, and catch-up behavior during failover tests.

### 8.4. Query Responses Also Consume Egress

A 24h `query_range` returning 1,000 series × 1,000 points = **1 million output points**. Even compressed, JSON serialization, network egress, and Grafana/browser memory add up. Many concurrent viewers can saturate network/query CPU even at flat ingestion rates.

Choose `step`/Max data points appropriately; avoid requesting 1-second output resolution when scraping every 30s on a few-hundred-pixel panel. Still, avoid steps so coarse they hide short incidents—use zoom and runbooks intentionally.

### 8.5. Reading Network Metrics

With node exporter:

~~~promql
# Bytes received per second on a specific host interface.
rate(node_network_receive_bytes_total{device="eth0"}[5m])

# Bytes transmitted per second.
rate(node_network_transmit_bytes_total{device="eth0"}[5m])

# Receive error rate; verify device and driver details.
rate(node_network_receive_errs_total{device="eth0"}[5m])
~~~

`eth0` is illustrative; containerized Prometheus traffic traverses veth/bridge/CNI interfaces while host NICs carry other workloads. **Host traffic does not equal Prometheus traffic** on shared nodes. In Kubernetes, check cAdvisor/CNI/service-mesh/proxy or cloud flow metrics too.

### 8.6. Planning for Network Drops or Slow Receivers

If a remote backend stops accepting writes for 15 minutes, Prometheus keeps scraping and serving local queries while the remote queue/backlog and shipping lag grow. Upon recovery, **backlog replay traffic can exceed normal steady-state rates**, and queue retention/buffer capacity dictates whether remote data is dropped.

Never try to "fix" remote write lag by deleting the WAL. Check network health, receiver health, queue/shard settings, version, and backlog depth; set recovery deadlines and capacity headroom on both ends.

## 9. Disk Capacity by Retention: Never Confuse Block Bytes with Total Disk Usage

### 9.1. Compressed Sample Storage Formula

Let:

- \(R\): actual long-term average ingested samples/second.
- \(D\): required local retention days.
- \(b\): **measured** average bytes/sample for compressed block samples.

Sample-only payload estimate:

\[
B_\mathrm{samples}\approx R\times86{,}400\times D\times b.
\]

Example: \(R=60{,}000\) samples/s, \(D=15\) days:

\[
\text{total samples}\approx
60{,}000\times86{,}400\times15
=77.76\text{ billion}.
\]

Using an **illustrative unmeasured** factor \(b=1.5\text{–}3\) bytes/sample:

\[
B_\mathrm{samples}\approx116.64\text{–}233.28\ \mathrm{GB}
\quad(\text{decimal units}).
\]

**This is not total volume required.** It excludes labels/index/symbols, tombstones, WAL/head chunks, blocks mid-compaction, filesystem overhead, recording outputs, and workload variance.

### 9.2. Overall Volume Planning Formula

A practical planning model:

\[
B_\mathrm{volume}\gtrsim
B_\mathrm{blocks,\ measured/forecast}
+B_\mathrm{WAL/head,\ peak}
+B_\mathrm{compaction,\ peak}
+B_\mathrm{operational\ buffer}.
\]

**Never** apply a blind "x% overhead" rule of thumb. Measure `du` or provider volume metrics on **actual directories** in a representative environment across compaction cycles and restarts.

### 9.3. Retention Flags and Meaning

~~~text
--storage.tsdb.path=/prometheus
--storage.tsdb.retention.time=15d
--storage.tsdb.retention.size=300GB
~~~

Flags are **examples**, not universal recommendations. `retention.time` governs history by age; `retention.size` caps storage according to your TSDB version's accounting scope, **not as an absolute hard filesystem quota covering WAL, Head, and compaction peaks**.

Setting `retention.size` right at the physical volume limit risks filling the disk before deletion runs. Shrinking retention also **deletes historical blocks** needed for SLOs/reports—back up and notify consumers before reducing retention.

### 9.4. Calculating Disk Runway

If a volume has 80 GiB free and net usage grows ~8 GiB/day:

\[
\text{runway}\approx80/8=10\ \text{days}.
\]

Because TSDB compaction and retention create a **sawtooth** disk curve, short-term averages can mislead. Measure trends over more than one compaction cycle, factoring in short-term WAL bursts and failover/recovery headroom.

If runway is 3 days while storage expansion approvals take 7 days, the system is **already unsafe** even though the disk isn't full yet.

### 9.5. Mandatory Storage Tests Before Production

1. Scrape and ingest planned peak, measuring WAL bytes/s and Head chunk growth.
2. Observe at least one full compaction cycle under realistic load, not just a few minutes.
3. Run historical `query_range` queries to test random reads and page cache.
4. Test WAL restart/replay on a clone or representative instance and record RTO.
5. Test controlled storage pressure in a **lab**—never intentionally fill production volumes.
6. Verify backup/restore and retention behavior for your version.

## 10. End-to-End Capacity Calculation Example

Suppose the infrastructure team measured/projected:

| Parameter | Baseline | Planned peak after growth |
| --- | ---: | ---: |
| Targets | 400 | 600 |
| Samples/target/scrape | 1,500 | 1,500 |
| Scrape interval | 15s | 15s |
| Nominal active series | 600,000 | 900,000 |
| Preliminary sample ingestion | 40,000/s | 60,000/s |
| Raw scrape payload/target | 160 KiB | 160 KiB |
| Query activity | 10 QPS | 25 QPS |
| Rules | 100 | 150 |
| Local retention | 15 days | 15 days |

**Assumptions:** targets expose distinct metric label sets, one sample per series/scrape, minimal filtering, steady traffic, and no abnormal series churn. Real scale must be verified via `head_series` and `samples_appended`.

### 10.1. Ingestion and Long-Term Sample Counts

~~~text
Baseline samples/s = 400 × 1500 / 15 = 40,000
Peak samples/s     = 600 × 1500 / 15 = 60,000
Peak samples/day   = 60,000 × 86,400 = 5,184,000,000
15-day samples     = 5.184 billion × 15 = 77.76 billion
~~~

These figures **exclude recorded samples and self-metrics**. If rules produce 10,000 samples every 30s, add roughly \(10{,}000/30\approx333\) samples/s.

### 10.2. Inbound Network

~~~text
Baseline: 400 × 160 KiB / 15s = 4,266.7 KiB/s ≈ 4.17 MiB/s
Peak:     600 × 160 KiB / 15s = 6,400 KiB/s ≈ 6.25 MiB/s
Peak raw payload bandwidth ≈ 52.4 Mbit/s
~~~

Measure actual wire bytes post HTTP encoding and add margin for TLS, retries, remote write, and API traffic. A 100 Mbit/s link handles the raw payload under ideal conditions yet lacks margin for concurrent traffic or bursts. Never size a NIC solely from theoretical `52.4 Mbit/s`.

### 10.3. Compressed Sample Data Size

Using 1.5–3 bytes/sample strictly for initial exploration gives 15-day sample chunks around 116.64–233.28 GB as in Section 9.1. Real sizing must measure **block bytes + series index**, peak WAL/head chunks, and compaction disk headroom before picking volume sizes.

Suppose a test run measures:

~~~text
15-day compressed blocks + index: 260 GB
Peak WAL/chunks_head:              35 GB
Peak compaction overlap:           45 GB
Operations + forecast buffer:     100 GB
----------------------------------------
Measured volume requirement:      440 GB
~~~

These numbers are **hypothetical solely to illustrate addition**, not a Prometheus benchmark; never generalize "60,000 samples/s always needs 440 GB."

### 10.4. CPU and RAM Cannot Be Picked from Sample Formulas Alone

Even knowing 60,000 samples/s and 900,000 active series, you cannot blindly choose between **8 vCPU + 16 GiB RAM** and **16 vCPU + 64 GiB**. You must:

- Benchmark ingestion with realistic metric schemas, labels, churn, and histograms.
- Measure peak CPU during overlapping rules, queries, and compaction.
- Measure RSS/cgroup memory under large `query_range` loads.
- Measure WAL/disk latency and container/VM resource limits.
- Measure restart/replay RTO and failover query p95.

**Standard engineering answer:** "Test two candidate specs on representative data; pick the one meeting SLOs at planned peak with measured headroom"—never invent machine specs directly from samples/s.

### 10.5. Preliminary Decision Matrix

| Test | Pass criteria | If failed |
| --- | --- | --- |
| Planned ingestion + peak queries | Stable `up`/coverage, query p95 meets target | Cut query waste or isolate query from scrape path |
| Peak series/churn | RSS below limit, no OOM/GC thrashing | Fix labels, add RAM, or shard targets |
| Compaction during query hours | I/O latency and free disk keep headroom | Faster SSD/volume, isolate load, or adjust retention |
| Rule evaluation under peak | Missed iterations within SLO, duration margin remains | Optimize rules, isolate queries/shards |
| Remote backend outage/recovery | Backlog drains within RTO with zero committed loss | Tune receiver/queue/network and redundancy |
| Restart/replay at full size | Completes within target RTO | Cut Head/churn, upgrade storage/CPU, or shard |

Never declare "PASS" just because the host didn't crash in a 1-minute test; evaluate **latency, completeness, recovery, and trends**.

## 11. Action Thresholds: Early Warnings Before Splitting Load

### 11.1. Thresholds Are Operational Policies, Not Official Ceilings

A starting policy table (calibrate against real load):

| Signal | Investigate level (example) | Plan / intervene level | Immediate action required |
| --- | --- | --- | --- |
| **CPU** | ≥60% quota across sustained peaks | ≥70–75% quota at peak p95 or growth forecast breaches headroom | Throttling causing lost scrape/rule/query SLOs |
| **RAM** | RSS/working set >60% limit and trending up | ≥70–75% memory limit at peak p95 | `OOMKilled`, crash loops, or memory pressure breaking queries/rules |
| **Head series/churn** | Exceeds explained baseline | Forecast crosses benchmarked memory/replay limit before next cycle | Cardinality explosion and imminent OOM |
| **Free disk** | Below defined buffer, e.g. 30% | Runway shorter than storage expansion lead time + safety margin | Disk full/read-only, TSDB append/compaction errors |
| **I/O** | Latency/queue depth climbing during compaction | Storage SLO p95/p99 breached, growing compaction backlog | WAL/TSDB write errors, lost query/rule data |
| **Network** | High sustained ingress/egress at peak | Projected link/quota saturation or unrecoverable remote-write backlog | Lost scrapes/remote write or retry storms |
| **Rules** | Group duration regularly >70% interval | Missed iterations or failures appearing | Critical alerts no longer evaluating on schedule |
| **Queries** | Query p95 exceeds warning budget | Sustained query SLO breach during growth/peak | Query limits/timeouts blinding incident response |
| **Replay/restore** | Actual RTO rising with Head/WAL | Forecast RTO breaches commitment | Unable to restore availability inside SLA |

Percentages like 60/70/75/30% are **illustrative internal guardrails**, not guaranteed Prometheus limits. One workload might require sharding before 50% CPU if storage tail latency causes missed alerts; another may safely run higher peak CPU with strong isolation and headroom.

### 11.2. Thresholds Based on Runway Rather Than Static "% Used"

Example:

~~~text
Current peak CPU:                6 cores
Available quota:                 10 cores
Quarterly peak CPU growth:       +1.5 cores
Upgrade/sharding lead time:      2 quarters
Demand after lead time:          9 cores (before buffer)
~~~

CPU is only at 60% quota today, yet two quarters out it hits ~90%, leaving zero margin for compaction, incident queries, or failover. **Start planning now rather than waiting for 95% CPU.**

Same for disk: 20% free is fine when net growth is zero, yet dangerous when growing 10% per day with a one-week volume provisioning workflow.

### 11.3. Duration Hold (`for`) and Alert Delay

Do not page on-call because CPU touched 71% on a single 15s scrape. Use tiers:

- **Short burn:** urgent saturation, actual errors, restarts, timeouts.
- **Sustained pressure:** e.g., 15–30 minutes over threshold paired with worsening Head series/rule duration.
- **Long forecast:** daily/weekly/quarterly capacity reviews without paging on-call.

Monitoring-platform alerts should reflect blast radius: missed critical alerts demand faster response than a 3-month CPU growth projection.

### 11.4. Reference Alerting PromQL

Adjust expressions below to match **actual labels, schema, and version**:

~~~promql
# Alert when a rule group nears its full interval.
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
> 0.7

# Detect missed iterations over 10 minutes.
increase(prometheus_rule_group_iterations_missed_total[10m]) > 0

# Scrape jobs with discovery-managed targets that are DOWN.
sum by (job) (up == bool 0) > 0

# Head series exceeding a hypothetical capacity-plan limit for one instance.
prometheus_tsdb_head_series > 800000
~~~

`800000` is a **hypothetical mark derived from benchmarks/plans**, not a "Prometheus 800k series cap." Monitoring CPU/RAM/disk against quotas requires environment quota/cgroup/node data; `process_cpu_seconds_total` and `process_resident_memory_bytes` do not inherently know container/host limits.

### 11.5. When to Route Alerts via Alertmanager?

Prometheus alerting rules evaluate conditions and `for`; Alertmanager handles routing, silences, grouping, deduplication, and **notifications**. A "disk full in 14 days" alert belongs in a ticket/capacity review; "TSDB WAL write failed and critical alerts missed" demands high-urgency incident routing.

Never route every capacity signal to the same paging channel and create alert fatigue. Yet **overly broad silences** can hide "observability is broken"; maintain a dead-man's switch or independent monitor in case Prometheus stops evaluating itself.

## 12. Deciding Between Scaling Up, Sharding Targets, Isolating Queries, or Remote Storage

### 12.1. Priority Order Before Splitting Load

1. **Measure the true source:** is CPU from scraping or queries? RAM from active series or query working set? Disk from retention or WAL/compaction? Network from scrapes or remote write?
2. **Eliminate waste at the source:** unused metrics, high-cardinality ID labels, unneeded classic histogram buckets.
3. **Tune cadence selectively:** raise scrape intervals on low-sensitivity jobs while updating rate windows and checking alert latency.
4. **Optimize PromQL/recording rules:** scope filters, avoid broad regexes, semantically sound pre-aggregation, tame aggressive refreshes and fine `query_range` steps.
5. **Scale up with verification:** CPU/RAM/SSD/volumes/network targeting the remaining bottleneck, with recovery tests.
6. **Split workloads purposefully:** when scale-up can no longer cover growth/failure headroom, isolation/SLOs, or operational cost.

You don't always have to follow all six steps strictly in sequence; during an active OOM, stabilize safely first. Long-term architectural decisions, however, should rest on data from these steps.

### 12.2. When to Scale Up a Single Prometheus

Appropriate when:

- Active series and samples/s are stable and bounded.
- Measured bottlenecks are CPU/RAM/disk, solvable cost-effectively with a bigger host.
- Query/rule SLOs retain headroom even alongside peak ingestion.
- Restart/replay duration and failure blast radius remain acceptable.

Scaling up is usually simpler than sharding early on, yet does not solve **overly long recovery times on a massive TSDB** or single-process blast radius across all targets.

### 12.3. When to Shard by Targets

Sharding splits distinct target subsets across multiple Prometheus instances, each owning **its own TSDB, WAL, Head, and disk**:

~~~mermaid
flowchart TB
    SD["Service discovery targets"] --> H["Partition by target identity / load"]
    H --> SH0["Shard 0: target group A / own TSDB"]
    H --> SH1["Shard 1: target group B / own TSDB"]
    H --> SH2["Shard 2: target group C / own TSDB"]
    SH0 --> Q["Federation / query layer / remote backend"]
    SH1 --> Q
    SH2 --> Q
    Q --> GF["Grafana / SLOs / aggregate queries"]
~~~

Sharding helps when **scrape + ingestion + active series** is the bottleneck and vertical scaling lacks headroom. It shrinks targets/series/WAL **per instance**, without reducing total system-wide samples; it also adds operational complexity across rules, service discovery, and cross-shard query aggregation.

**Prerequisite:** know exactly which shard owns which target to prevent **gaps** and **unintended duplicate scrapes outside HA**. Balance shards by **samples/s, series, and churn**, not target count alone—one 200,000-series database exporter outweighs hundreds of tiny exporters.

### 12.4. `hashmod` Example for Target Partitioning

Suppose **two independent Prometheus instances** receive the same discovered targets; each keeps half by hashing `__address__`. On **shard 0**:

~~~yaml
scrape_configs:
  - job_name: app-http
    static_configs:
      - targets: ["api-a:8000", "api-b:8000", "api-c:8000", "api-d:8000"]
    relabel_configs:
      - source_labels: [__address__]
        modulus: 2
        target_label: __tmp_hash
        action: hashmod
      - source_labels: [__tmp_hash]
        regex: "0"
        action: keep
~~~

**Shard 1** uses the same discovery and `hashmod`, changing `regex: "1"` on `keep`. `__tmp_hash` is a temporary relabeling label not stored on final metrics.

**Warning:** this illustrates partitioning mechanics, not a complete HA/sharding setup. `__address__` changes whenever Pod IPs rotate; stable ownership may require hashing a stable ID label set. `hashmod` also does not guarantee **even load balance** when target sizes vary or target count is small. Inspect actual balance via `scrape_samples_scraped` and Head series on each shard.

### 12.5. Sharding Differs from HA Replication

| Model | Scraped dataset | Goal |
| --- | --- | --- |
| **Shards 0, 1, 2** | Each shard owns **different targets** | Split scrape/Head/TSDB load |
| **HA replicas A, B of one shard** | Same target set (scraped twice into separate TSDBs) | Availability and single-instance fault tolerance |
| **Remote storage / query layer** | Receives data from multiple shards/replicas | Long-term storage / global queries, optional dedup |

Adding an HA replica does not cut per-replica ingestion/Head load: it doubles scraping and storage work for the protected shard. Conversely, losing Shard 0 drops data for those targets unless it has **its own HA replica**.

### 12.6. Cluster-Wide Rules After Sharding

Previously, one standalone Prometheus could compute:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

After sharding, each shard sees **only part of the targets**. Local output is no longer the cluster total.

Choose appropriately:

- **Local rules:** per-target/per-shard rules not needing global data.
- **Global rules:** evaluated in a query/aggregation tier seeing all shards, or pre-aggregating numerators/denominators merged properly upstream.
- **Alert ownership:** prevent service-wide alerts from running on partial populations per shard or double-paging across HA replicas.

For error-ratio SLIs, sum **numerators and denominators** across the full scope rather than averaging per-shard error ratios across uneven traffic.

### 12.7. When to Isolate Query Workloads

If ingestion is healthy and Head/RAM stay well within limits while 30-day dashboards/queries cause CPU/RAM/I/O contention, sharding targets **may not be the right first move**. Instead:

- Bound refresh intervals, time ranges, steps, and query concurrency.
- Use recording rules/pre-aggregation for repeated queries.
- Offload historical dashboards to a query tier/backend supporting independent scaling, caching, or controlled downsampling.
- Separate write paths and read/query paths using appropriate storage backends.

Do not assume standalone local Prometheus includes full query frontend caching like distributed backends; query isolation depends on your chosen platform.

### 12.8. When to Adopt Remote / Long-Term Storage

Consider it when:

- Local retention must stay short for disk/headroom while reports need 90 days to 1 year.
- Global queries must aggregate across many shards/clusters.
- Heavy historical queries must be isolated from Prometheus scraping/alerting paths.
- Storage/quotas must scale retention independently.

Remote write **does not reduce series creation or Head load on the Prometheus sender**. It adds queue/network CPU/RAM and needs backpressure handling. Local retention can shrink safely only once data lands reliably in the remote store and consumers migrate cleanly.

### 12.9. Bottleneck-to-Solution Selection Table

| Observed bottleneck | Priority direction | What NOT to assume blindly |
| --- | --- | --- |
| High scrape/parse CPU | Trim metrics at exporter, selective cadence shifts, scale CPU/shards | Just cutting retention |
| High Head RAM from cardinality/churn | Fix label schema; scale RAM or shard targets post-benchmark | Just raising query timeout |
| WAL/compaction disk throughput | Faster SSD/IOPS/disk headroom, drop excess ingest, shard TSDB | Deleting live WAL |
| 30d queries delaying rules | Optimize queries/recordings, isolate query tier | Adding a scrape replica |
| Remote-write lag from backend | Check receiver, network, queue tuning, backpressure | Deleting WAL or blindly adding CPU |
| Insufficient local disk for retention | Capacity/budget review, planned retention cut, remote storage | Turning off SLO-critical monitoring |
| Single-instance downtime unacceptable | HA replicas with dedup, recovery runbooks | Unreplicated sharding claimed as HA |
| Growth exceeds vertical scale cost/RTO | Target sharding + query aggregation + proper HA | Fixed universal "max series/instance" rule |

## 13. Benchmarks and Approval Criteria for Splitting Load

### 13.1. Minimal Benchmark Matrix

To decide between keeping one instance or splitting into two shards, test in a **representative environment without overloading production**:

| Scenario | Input | Signals to observe |
| --- | --- | --- |
| Baseline 1× | Current targets/series/queries | CPU, RAM, WAL, query/rule SLOs |
| Growth 1.3× | Planned target or series growth | Ability to absorb growth |
| Peak 1.5× | Elevated ingest + many open dashboards | Query tail latency, rule misses, disk backlog |
| Churn burst | Controlled label/instance rollout turnover | Head series/created rate, replay/RSS |
| Compaction overlap | Read/write load during compaction | Free disk/IOPS/throughput and query SLOs |
| Remote outage | Throttled/down receiver in lab/canary | Queue growth, recovery lag, network |
| Restart at peak size | WAL replay on representative data copy | Startup time, RSS, recovery RTO |
| HA/failover | Stopping one replica in test | Scrape/alerting continuity, dedup |

Not every organization requires a 1.5× test; pick factors matching your forecast and safety margins. This lesson provides **design framing** without claiming live execution here.

### 13.2. Criteria for "Keeping One Instance"

Staying on a single instance remains sound when:

- At planned peak, queries, scrapes, and rules all meet SLOs without sustained unchecked pressure.
- CPU/RAM hold headroom for compaction and incident queries.
- Disk IOPS/throughput/latency and capacity cover backups, restores, and growth.
- WAL replay and RTO stay within SLA, backed by HA/backups.
- Vertical scaling cost and failure blast radius remain acceptable.

Never shard solely because you passed a "blog-post series threshold" while production benchmarks remain green.

### 13.3. Criteria for "Starting to Shard"

Once labels, queries, and cadences are optimized, consider sharding when **one or more** hold:

1. Forecast active series/samples/s push CPU/RAM beyond verified vertical limits.
2. Single-instance WAL replay/RTO breaks SLA even though runtime RAM suffices.
3. Ingestion and query/rule workloads require isolation to protect critical alerting.
4. Disk I/O, retention, or compaction on one volume cannot meet peaks within budget.
5. Blast radius of one Prometheus process failing is too broad for the organization.
6. Long-term cost/growth improves with partitioned tiers.

**Note:** item 3 often points to **query isolation** rather than target sharding; item 5 requires **HA**, which sharding alone does not provide. Match the tool to the bottleneck rather than calling every "add another machine" move sharding.

### 13.4. Criteria for "Load Split Succeeded"

Verify post-migration:

- Total expected targets intact; catch any targets disappearing from discovery.
- Each shard/replica owns the intended targets with full sample coverage.
- Cross-shard PromQL sums numerators/denominators properly without double-counting HA replicas.
- Rule evaluations and Alertmanager notifications are neither duplicated nor missed.
- Head series, samples/s, RAM/CPU/IOPS match capacity plans.
- Query p95/p99 meet SLOs on both recent and historical data.
- Recovery/failover tested per runbook; credentials, networking, and storage secured.

A migration "succeeds" only when **data and alerting reliability are preserved or improved**.

## 14. Docker Compose Lab: Measuring Resources Safely Without Dangerous Load

### 14.1. Purpose and Bounds

This lab simulates a small workload—**not a production benchmark**:

- Two Python exporters expose identical Gauge series counts while Prometheus scrapes them at **two different cadences**.
- Prometheus self-scrapes for CPU, RAM, Head, and rule evaluation metrics.
- Two recording rule groups at different intervals illustrate evaluation schedules and cost.
- `docker stats` gives **container-level** CPU%, memory, network I/O, and block I/O estimates.
- An inspector container **mounts the TSDB volume read-only** to observe WAL/blocks.
- `SERIES_COUNT` stays bounded at **≤1,000 per exporter**, with no request flooding or disk-filling stress tests.

The educational goal is observing **which quantities change when adjusting scrape cadence, cardinality, rule frequency, and query step**. The lab does not spawn hundreds of thousands of series, saturate SSD IOPS/latency, or prove any VM spec suffices for production.

Create **four files** (`app.py`, `prometheus.yml`, `rules.yml`, and `compose.yaml`) in an **isolated lab directory**. Only this Markdown lesson is written here; the commands below are hands-on instructions for you to run.

### 14.2. Synthetic Metrics and Expected Values

Every 5 seconds:

| Exporter | HTTP 200 events | HTTP 500 events | Total events/tick | Theoretical RPS |
| --- | ---: | ---: | ---: | ---: |
| fast | 35 | 1 | 36 | 7.2 |
| slow | 50 | 2 | 52 | 10.4 |
| **Total** | **85** | **3** | **88** | **17.6** |

Expected error fraction:

\[
\frac{3}{88}\approx3.409\%.
\]

Each exporter exposes **120 Gauge series** by default:

- Fast job (10s scrape): ~\(120\times60/10=720\) Gauge samples/minute.
- Slow job (30s scrape): ~\(120\times60/30=240\) Gauge samples/minute.
- Fast generates roughly **3×** as many scraped Gauge samples/minute even though **both exporters update Gauges every 5s**.

These are schedule-based estimates; actual scrape timestamps, startup delays, and retries introduce variance. Python and Prometheus self-metrics, Counters, and recording rules make total TSDB append rate higher than the 120 Gauge series alone.

### 14.3. File `app.py` — Bounded-Cardinality Exporter

~~~python
import os
import time
from prometheus_client import Counter, Gauge, start_http_server

PROFILE = os.getenv("PROFILE", "fast")
SERIES_COUNT = int(os.getenv("SERIES_COUNT", "120"))

if PROFILE not in ("fast", "slow"):
    raise ValueError("PROFILE must be fast or slow")
if not 1 <= SERIES_COUNT <= 1000:
    raise ValueError("Lab SERIES_COUNT must be 1..1000")

EVENTS = {
    "fast": {"200": 35, "500": 1},
    "slow": {"200": 50, "500": 2},
}

requests = Counter(
    "demo_requests",
    "Synthetic request count, not real HTTP traffic.",
    ["status"],
)
depth = Gauge(
    "demo_queue_depth",
    "Bounded queue gauge per synthetic shard.",
    ["shard"],
)
ticks = Gauge("demo_tick_number", "Synthetic exporter ticks.")

# Initialize a bounded set of series; never use request_id.
shards = [
    depth.labels(shard=f"s{i:04d}")
    for i in range(SERIES_COUNT)
]
good = requests.labels(status="200")
bad = requests.labels(status="500")

start_http_server(8000, addr="0.0.0.0")
count = 0
while True:
    count += 1
    good.inc(EVENTS[PROFILE]["200"])
    bad.inc(EVENTS[PROFILE]["500"])
    for index, gauge in enumerate(shards):
        gauge.set((index + count) % 19)
    ticks.set(count)
    time.sleep(5)
~~~

The Python client exposes Counter `demo_requests` as `demo_requests_total` and Gauge `demo_queue_depth` under its declared name. If client versions alter naming behavior, inspect `/metrics` directly. All `shard` labels stay fixed (`s0000`…), never using customer or session IDs.

### 14.4. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-fast
    scrape_interval: 10s
    scrape_timeout: 8s
    static_configs:
      - targets: ["exporter-fast:8000"]
        labels:
          service: capacity-lab
          environment: lab

  - job_name: demo-slow
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ["exporter-slow:8000"]
        labels:
          service: capacity-lab
          environment: lab
~~~

Both jobs use different scrape cadences with shared `service`/`environment` labels. Each target carries a distinct `instance` hostname, preventing samples from colliding into the same series.

### 14.5. File `rules.yml` — Two Recording Rule Groups

~~~yaml
groups:
  - name: traffic-15s
    interval: 15s
    rules:
      - record: job:demo_requests:rate2m
        expr: |
          sum by (job) (
            rate(demo_requests_total{
              job=~"demo-fast|demo-slow"
            }[2m])
          )

  - name: queue-60s
    interval: 1m
    rules:
      - record: job:demo_queue_depth:sum
        expr: |
          sum by (job) (
            demo_queue_depth{
              job=~"demo-fast|demo-slow"
            }
          )
~~~

Rule group `traffic-15s` evaluates 4×/minute; `queue-60s` evaluates 1×/minute. **Do not compare absolute CPU of the two groups solely by evaluation count**, as their expressions differ in complexity. Notice that rule cadence is independent of scrape cadence, and recording rules both query and emit new recorded samples.

### 14.6. File `compose.yaml`

~~~yaml
services:
  exporter-fast:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: fast
      SERIES_COUNT: "120"
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  exporter-slow:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: slow
      SERIES_COUNT: "120"
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=2d
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules.yml:/etc/prometheus/rules.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - exporter-fast
      - exporter-slow

  inspector:
    image: busybox:1.36
    command: ["true"]
    volumes:
      - prometheus-data:/data:ro

volumes:
  prometheus-data:
~~~

**For local lab use only:** Prometheus binds solely to `127.0.0.1`, and exporters publish no host ports. `inspector` mounts the volume **read-only** to avoid altering WAL or chunks. Using `latest` and `pip install` at boot keeps the lab concise; production requires pinned images/packages, auth/network controls, and dedicated capacity sizing.

### 14.7. Starting the Lab and Validating Configs

In the directory holding the four files:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=40 exporter-fast
docker compose logs --tail=40 exporter-slow
docker compose logs --tail=40 prometheus

docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml

docker compose exec prometheus \
  promtool check rules /etc/prometheus/rules.yml
~~~

Open:

~~~text
Prometheus: http://127.0.0.1:9090/
Targets:    http://127.0.0.1:9090/targets
Rules:      http://127.0.0.1:9090/rules
~~~

Both exporters should become `UP`. During initial `pip install`, a target may briefly read `DOWN`; check logs and `/targets` before comparing metrics rather than mistaking startup lag for insufficient capacity.

### 14.8. Step A — Measure Series, Samples, and Scrape Duration

~~~promql
up{job=~"demo-fast|demo-slow"}

scrape_duration_seconds{job=~"demo-fast|demo-slow"}

scrape_samples_scraped{job=~"demo-fast|demo-slow"}

scrape_samples_post_metric_relabeling{
  job=~"demo-fast|demo-slow"
}

prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Expected:

- `fast` and `slow` show **similar samples/scrape** since both expose 120 Gauges and Python runtime metrics.
- `fast` is scraped more times per minute than `slow`, producing **more samples/minute**.
- Total `head_series` is **above 240** due to Python/process metrics, Prometheus self-scraping, and recorded series.
- Appended samples/s spans all sources, **not equaling** \(720/60+240/60=16\) Gauge samples/s.

### 14.9. Step B — Measure Prometheus Container CPU and RAM

Run Docker stats:

~~~bash
docker stats --no-stream
~~~

Locate the `prometheus` row: `CPU%`, `MEM USAGE/LIMIT`, `NET I/O`, `BLOCK I/O`. **These are snapshots/counters per Docker semantics**, not a quantitative benchmark from a single reading.

Meanwhile in Prometheus:

~~~promql
rate(process_cpu_seconds_total{job="prometheus"}[5m])

process_resident_memory_bytes{job="prometheus"}

go_memstats_heap_alloc_bytes{job="prometheus"}

prometheus_tsdb_head_series
~~~

Compare snapshots before and after changes; Go GC and mmap make RSS move non-linearly over 120 series.

### 14.10. Step C — Inspect WAL/Head Volume Read-Only

~~~bash
docker compose run --rm inspector sh -c \
  'ls -la /data; ls -la /data/wal; if [ -d /data/chunks_head ]; then ls -la /data/chunks_head; fi'

docker compose run --rm inspector sh -c \
  'du -sh /data; du -sh /data/wal; if [ -d /data/chunks_head ]; then du -sh /data/chunks_head; fi'
~~~

These inspect only **filenames and sizes**. On a short lab run, persistent ULID block directories may not exist yet—completely normal. WAL segments may pre-allocate space per engine mechanics, so `du` across two consecutive snapshots does not reveal true ingest rate.

**Never alter or delete `/data/wal`, `/data/chunks_head`, block files, or lock files.** In production, never grant observers writable mounts to live TSDB volumes.

### 14.11. Step D — Check Recording Groups

~~~promql
job:demo_requests:rate2m

job:demo_queue_depth:sum

prometheus_rule_group_last_duration_seconds

prometheus_rule_group_interval_seconds

rate(prometheus_rule_group_iterations_missed_total[5m])
~~~

Expected RPS:

~~~text
demo-fast ≈ 7.2 requests/s
demo-slow ≈ 10.4 requests/s
~~~

Once enough samples accrue, `rate()` values may vary slightly from tick/scrape jitter and extrapolation. `queue-60s` writes no recorded samples between 1-minute evaluations; shrinking a dashboard `step` to 1s **does not synthesize recorded data in between**.

### 14.12. Step E — Safely Varying Query `step`

In Prometheus Graph, query:

~~~promql
sum by (job) (
  rate(demo_requests_total{
    job=~"demo-fast|demo-slow"
  }[2m])
)
~~~

In Grafana (if attached), open **Query Inspector** to read `start`, `end`, `step`, and returned points. Or issue **two single API requests**:

~~~bash
# Bash on Linux/macOS/WSL: two queries only, no stress loops.
END="$(date -u +%s)"
START="$((END - 600))"

curl --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (rate(demo_requests_total{job=~"demo-fast|demo-slow"}[2m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=5s'

curl --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (rate(demo_requests_total{job=~"demo-fast|demo-slow"}[2m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=60s'
~~~

Once 10 full minutes are populated, per series:

~~~text
600s / 5s + 1   = 121 query evaluation timestamps
600s / 60s + 1  = 11 query evaluation timestamps
~~~

Point counts can be lower if any timestamp lacks matching series. Changing `step` alters **query workload and output resolution**, leaving the 10s/30s scrape cadences and stored samples untouched. Do not assume CPU drops exactly 11× due to engine overhead, caching, and chunk reuse.

### 14.13. Step F — Bounded Series Increase

In the **lab `compose.yaml`**, change `SERIES_COUNT: "120"` to `"480"` on **exporter-fast**, leaving `exporter-slow` at 120. Recreate just that service:

~~~bash
docker compose up -d --force-recreate exporter-fast
~~~

Verify:

~~~promql
scrape_samples_scraped{job="demo-fast"}

prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])

rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

`fast` adds **360 Gauge series** scraped every 10s, increasing sample throughput by roughly:

\[
360/10=36\ \text{samples/s}.
\]

This covers only the 360 new Gauges; Counter/process/self-metrics and restart activity add variance. **Head series does not necessarily drop immediately** after lowering `SERIES_COUNT` back to 120 because older series stay across Head/TSDB lifecycles.

To restore baseline, change `fast`'s `SERIES_COUNT` back to `120` and recreate. Never test with unbounded labels in a lab, as it can OOM your machine.

### 14.14. Step G — Estimating Network from Docker Stats

Run `docker stats --no-stream` at two well-spaced timestamps, record container **NET I/O**, and divide delta bytes by elapsed seconds. With equal payload sizes, `exporter-fast` drives more Prometheus inbound traffic due to faster scraping.

However:

- `NET I/O` totals container counters per Docker accounting, **not isolated per-job instantaneous rates**.
- Figures include Ethernet/TCP/HTTP framing, self-scraping, and metadata—not exact bytes/sample.
- Production network sizing needs interface, proxy, CNI, or cloud network quota telemetry.
- This lab disables remote write; **never infer** remote-backend egress or capacity from these numbers.

### 14.15. Step H — Observing Compaction and Free Space

With only a few hundred series and a short runtime, persistent blocks may not compact yet. Check logs and available TSDB metrics:

~~~promql
prometheus_tsdb_head_chunks

prometheus_tsdb_head_series

prometheus_tsdb_compactions_failed_total
~~~

`prometheus_tsdb_compactions_failed_total` exists only on versions exposing it; not every setup includes it. Measuring **IOPS and p99 disk latency** requires node exporter / storage-backend telemetry on an appropriate volume—never treat cumulative `docker stats BLOCK I/O` as p99 latency.

### 14.16. Lab Cleanup

~~~bash
docker compose down
~~~

By default, named volume `prometheus-data` **is preserved**; data persists up to retention or the next lab session. Before deleting any volume, confirm it holds **strictly disposable lab data**—never apply volume deletions to a production TSDB.

## 15. Recording Lab Results and Using Them in Capacity Plans

### 15.1. Observation Table for Your Measurements

| Run | Fast interval | Slow interval | Fast series | Samples appended/s | Head series | CPU cores | RSS MiB | Query points | WAL size |
| --- | --- | --- | ---: | --- | --- | --- | --- | ---: | --- |
| Baseline | 10s | 30s | 120 | Measure | Measure | Measure | Measure | 121/11 by step | Measure |
| After raising fast cardinality | 10s | 30s | 480 | Measure | Measure | Measure | Measure | Keep step | Measure |
| After restore | 10s | 30s | 120 | Measure | Measure | Measure | Measure | Keep step | Measure |

Only **query points (121/11)** and theoretical workload values are known upfront. Live CPU/RAM/WAL depend on host hardware, versions, Go GC, uptime, and lab duration.

### 15.2. Valid Conclusions

- At equal series count, **shorter scrape cadences raise samples/second** when targets emit similar payloads.
- Adding series increases **append throughput, Head metadata, and disk/network work**, yet CPU/RAM scaling is non-linear.
- Rule evaluation intervals control **calculation/write cadence of recorded metrics**, leaving scrape schedules unchanged.
- `query_range` `step` controls **evaluation counts and response size**, creating zero new raw TSDB samples.
- WAL/head chunks/blocks serve ingestion and recovery; evaluate compaction and retention over windows longer than a few minutes.

### 15.3. Invalid Conclusions

- "Prometheus used 150 MiB on my laptop, so 1 million series also only needs 150 MiB."
- "IOPS equals `BLOCK I/O` divided by seconds from one `docker stats` run" without knowing units, time spans, or devices.
- "CPU is low, so disk must be fine."
- "Head series is under 1 million, so we never need to shard."
- "With remote write on, Prometheus no longer needs RAM or local disk."
- "Adding 2 HA replicas halves each replica's scrape work."
- "Setting Grafana `step=5s` collects raw metrics every 5s."

Lab results teach **causal relationships and measurement technique**. Production capacity planning requires benchmarking on **representative environments, schemas, traffic, retention, rules, and queries**.

## 16. Runbook: Investigating CPU/RAM/IOPS/Network Saturation

### 16.1. Symptom-Based Diagnostic Table

| Symptom | Likely bottleneck | Evidence to verify | Priority fix |
| --- | --- | --- | --- |
| CPU spikes when 30d dashboard opens | Query engine / `query_range` | Active queries, Inspector step/range, duration | Narrow scope, raise step safely, slow refresh |
| CPU climbs after adding metrics | Scrape/parse/ingestion | Samples/scrape, append rate, Head series | Drop unused metric families/labels at source |
| Periodic CPU spikes every few hours | Compaction | TSDB logs, disk reads/writes, Head/block state | I/O/CPU capacity & series cleanup; never delete WAL |
| CPU throttled while host is idle | Container CPU quota | Cgroup throttling, process CPU vs. limit | Fix quotas, size limits accurately |
| RSS climbs with few new samples | Churn, query working set, GC/mmap | Head series created, active queries, Go heap | Separate memory source, fix labels or query limits |
| OOM during a 1-day query | Oversized query result/working set | Query limits, logs, matched series, RAM | Cut query cardinality/range/concurrency |
| Prometheus restarts slowly | WAL replay / Head metadata, disk latency | Startup logs, active series/churn, I/O | Fix cardinality, upgrade disk throughput, shard if needed |
| Disk full despite retention | WAL/head/compaction overhead | Read-only disk tree inspection, free space, logs | Expand volume / recover safely |
| Slow WAL writes with low CPU | Disk latency/throughput | I/O latency, volume throttling, storage quota | Upgrade storage tier, trim excess ingestion |
| High IOPS, low throughput | Many small/random I/Os | Completed reads/writes/s, average latency | Check query/chunk cache and storage profile |
| High throughput, low IOPS | Sequential block compaction | Bytes/s, compaction logs, timings | Provision bandwidth and disk headroom |
| Remote-write pending climbs | Network/receiver/queue | Receiver errors, queue metrics, egress | Restore backend/network, tune retries |
| Network saturates when Grafana opens | Query egress | Query points/response size, network egress | Trim response series/step, use query tier |
| Many `up=0` targets after scaling | Scrape/network/timeouts | Targets UI, scrape duration, network, discovery | Restore coverage, not just CPU |
| Rule missed iterations | Heavy rules or CPU/query/I/O contention | Duration/interval, missed counters, active queries | Optimize heavy queries/rules, isolate loads |
| One shard runs hot | Skewed target weights | Samples/s, Head series, query load per shard | Rebalance by samples/series, not target count |
| Cluster-wide query reads lower post-sharding | Missing shard or dropped targets | Expected inventory, query aggregation, remote lag | Fix fan-out/ownership and SLI numerator/denominator |
| 2 HA replicas send duplicate alerts | Labels/dedup/Alertmanager topology | External labels, alert identities, routes | Fix dedup / alert relabeling per design |
| Network cost climbs after HA | Two scrapers remote-write identical data | Per-replica scrape/remote egress | Budget replication and downstream dedup |

### 16.2. 12-Step Ordered Runbook

1. **Confirm impact:** lost metrics, late alerts, query timeouts, disk full, remote lag, or just high CPU? Record timestamps and instances.
2. **Check coverage:** expected targets, `up`, scrape duration, target discovery, pre/post-metric-relabel samples.
3. **Measure ingestion:** Head series, samples appended/s, created-series rate, histogram/label growth.
4. **Measure CPU:** `rate(process_cpu_seconds_total)` per instance, cgroup quota/throttling, host CPU contention.
5. **Measure memory:** RSS, Go heap, memory limits, OOM/restarts, query activity, Head series/churn.
6. **Measure disk:** free space/runway, IOPS/read-write throughput, latency, WAL/`chunks_head`/compaction logs; inspect files read-only.
7. **Measure network:** scrape ingress, query responses, remote-write queues/retries, network errors, receiver headroom.
8. **Measure rules:** `/rules`, group durations/intervals, missed iterations/failures, recording output coverage.
9. **Measure queries:** `/api/v1/query_range`, active queries, Grafana Inspector, panel refresh, step, scope, output series.
10. **Build causal timeline:** e.g., did a query surge happen **before** rule misses, or did disk latency precede scrape timeouts?
11. **Test one controlled edit:** slow one dashboard's refresh or fix one metric family/shard in canary, comparing before/after.
12. **Recover and learn:** roll back if SLIs/alerts vanish; update thresholds, runbooks, forecasts, and owners.

If you encounter WAL corruption, never manually delete WAL or blocks. Preserve whatever data is recoverable, read logs and version notes, and follow official TSDB recovery procedures. A hasty "quick cleanup" turns a performance outage into permanent data loss.

### 16.3. Writing a Testable Hypothesis

**Hypothesis:** the 30-day Grafana dashboard is the primary cause of rising rule misses.

Verify in a safe/canary environment:

1. Capture a 15–30 minute baseline recording query QPS, rule group duration, CPU, and Head append rate.
2. Slow refresh or cap time range/step on **that single identified dashboard**.
3. Re-measure those metrics over an equivalent traffic window.
4. If query QPS/CPU and rule misses drop while ingestion stays unchanged, the hypothesis is supported.
5. If rule misses still spike alongside compaction/WAL I/O, investigate disk contention or heavy rules separately.

Never alter scrape interval and memory limits in the same experiment and guess which change helped.

### 16.4. Emergency Mitigation vs. Long-Term Capacity Changes

During an active outage where Prometheus cannot ingest:

- **Emergency:** protect critical alerts, stabilize volume/network, throttle expensive ad-hoc queries cleanly, and rely on backup monitoring.
- **Post-recovery:** analyze why growth beat forecasts, fix label schemas, re-plan storage/shards, and update SLOs.

Never treat emergency band-aids (like pausing dashboard traffic) as a substitute for capacity planning while Head series grows out of control.

## 17. Trade-Offs in Reliability, Security, and Cost

### 17.1. RTO/RPO Are Capacity Constraints

**RTO** (Recovery Time Objective) is acceptable monitoring downtime; **RPO** (Recovery Point Objective) is acceptable data loss depending on architecture/backups.

A TSDB fast enough while running yet needing **40 minutes to replay its WAL** violates a 10-minute RTO. Adding RAM won't help if disk throughput or millions of series labels bottleneck replay. You may need lower cardinality, faster SSD/CPU, snapshot/backup strategies, HA replicas, or sharding.

HA and remote storage **do not automatically guarantee zero data loss**. Test failovers, queue backlogs, remote receivers, and query deduplication against your exact architecture.

### 17.2. Endpoint and Data Security Affect Sizing

- Scrape mTLS/auth and network isolation add CPU/latency yet remain mandatory where infrastructure requires them.
- Never expose Prometheus admin APIs, Alertmanager silence endpoints, or Grafana credentials publicly.
- Never embed PII/secrets into metric labels: they persist for days across TSDB, WAL, remote storage, and query results.
- Remote write credentials require secret managers, rotation, and tightly scoped network egress.
- Query APIs should enforce auth, rate limits, or reverse proxies in multi-tenant setups so one client cannot OOM the platform with arbitrary queries.
- When using `pprof` to profile CPU/I/O, treat profiling endpoints as sensitive and restrict access per governance policy.

### 17.3. Cost Structure Breakdown

| Category | Direct cost | Hidden / indirect cost |
| --- | --- | --- |
| CPU | vCPU/core quota | Query/rule execution lag, throttling, on-call toil |
| RAM | GB memory | OOMs, long replays, query working set |
| SSD/IOPS | Capacity + volume tier | Compaction overlap, snapshots, IOPS burst exhaustion |
| Network | Ingress/egress bandwidth | Cross-zone remote write, retries, TLS/proxy overhead |
| HA | Doubled scrape/TSDB across replicas | Dedup, routing, failover testing |
| Sharding | Additional Prometheus nodes/volumes | Target ownership, global alerting/query aggregation, on-call complexity |
| Long-term storage | Backend ingest + object storage + queries | Retention, downsampling, cross-cluster queries, billing surprises |
| Recording rules | Extra samples written per interval | Rule maintenance, history gaps, label/unit confusion |

**Cloud/VM/volume pricing varies by provider and region**, so this lesson avoids inventing fake dollar figures without real inputs. For real budgeting, combine contract/cloud billing rates with benchmarked forecasts and run `+30%/+50%` traffic sensitivity checks.

### 17.4. Never Cut Cost by Dropping Essential Signals

Suppose a classic histogram uses bucket `le="0.3"` for a request-based latency SLI ≤300ms. Dropping that bucket makes calculating ≤300ms accurately impossible. To trim cardinality, drop unused labels or unconsumed metric families first, **keeping SLO threshold buckets**.

Likewise, when sharding and computing error ratios, sum **total errors** and **total requests** across the full population. Averaging shard error ratios across unequal traffic yields wrong numbers.

## 18. Self-Check Questions and Exercises

1. Why is there no single series threshold forcing every Prometheus to shard?
2. Name at least five workloads/consumers sharing Prometheus CPU, RAM, and I/O.
3. Distinguish internal warning thresholds from hard container or TSDB limits.
4. Why must capacity planning measure peak loads, compaction, and incident queries together?
5. Name the four load scenarios required in a capacity review.
6. With 900 targets scraped every 15s, what is the average scrapes/second?
7. With 200 targets × 2,000 samples/target / 15s, estimate samples/second.
8. Why isn't `scrape_samples_scraped` automatically "samples/second"?
9. If metric relabeling drops 80% of series, does network/parse cost drop by 80% too?
10. Why must active series and samples/second be measured separately?
11. Two workloads share 10,000 samples/s yet have 50,000 vs. 300,000 series; how do their memory profiles differ?
12. How does series churn affect WAL, replay, and Head?
13. Roughly how many series does a classic histogram with 12 finite buckets and 500 label combinations create?
14. Why is dropping a bucket required by an SLO a risky optimization?
15. What does `rate(process_cpu_seconds_total[5m]) = 3.5` mean?
16. If container quota is 8 cores and the process uses 3.5 cores, what is the quota utilization?
17. Why shouldn't you scale total baseline CPU by the samples/s ratio for sizing?
18. Does 40% average CPU prove sharding isn't needed?
19. Distinguish RSS from Go heap; why do page cache and mmap matter?
20. Explain why Prometheus RAM does not equal `samples × 8 bytes`.
21. If Head series rises alongside created series/s while sample rate stays flat, what do you suspect?
22. Why can a large `query_range` trigger OOM even when Head series stays unchanged?
23. Compare IOPS, throughput, and latency; can you have low IOPS with high throughput?
24. 5,000 writes/s × 4 KiB/write equals how many MiB/s?
25. How do WAL, chunks, and compaction generate different I/O patterns?
26. Why isn't `rate(node_disk_write_time_seconds_total)/rate(node_disk_writes_completed_total)` p99 latency?
27. Why doesn't a 50% disk-busy metric guarantee healthy I/O tail latency?
28. Why does compaction need free space even when `retention.size` is configured?
29. With 600 targets × 160 KiB/scrape / 15s, what is raw payload ingress bandwidth in MiB/s?
30. Why can't `samples/s × 8 bytes` accurately estimate scrape bandwidth?
31. Does remote write reduce Head series or sample creation on the sender?
32. What happens to network and queues when a remote backend recovers from an outage?
33. A `query_range` returning 1,000 series × 1,000 points pressures which resources?
34. With 60,000 samples/s and 15-day retention, how many historical samples accumulate?
35. Assuming 1.5–3 bytes/sample compressed, how many decimal GB are 15-day sample chunks in question 34?
36. Why isn't the result in question 35 the total disk volume you should buy?
37. With 80 GiB free disk and 8 GiB/day net growth, what is the rough runway?
38. Why can't runway calculated from a single compaction day be trusted blindly?
39. Peak CPU is 6/10 cores, growing 1.5 cores/quarter; after two quarters, how much headroom remains before buffer?
40. Name three signals requiring immediate action even if average CPU is under 60%.
41. When is scaling up CPU/RAM on a single Prometheus appropriate?
42. When should you shard by targets, and why does balancing purely by target count skew load?
43. What does `hashmod` in target relabeling solve?
44. How do a shard and an HA replica differ?
45. Why doesn't adding an HA replica halve the original replica's ingestion load?
46. What must happen to cluster-wide SLI alerts after splitting data across three shards?
47. When ingestion is healthy yet 30-day dashboards slow down rules, prioritize target sharding or query isolation?
48. What retention problem does remote/long-term storage solve, and what costs does it add?
49. In the lab, fast and slow both have 120 Gauge series at 10s/30s cadences: how many Gauge samples/min from each?
50. In the lab, what are theoretical total RPS and error ratio?
51. Raising fast `SERIES_COUNT` from 120 to 480 adds roughly how many Gauge samples/s?
52. How many inclusive timestamps do 10-minute queries with `step=5s` and `step=60s` produce?
53. Why can't you size production hosts from `docker stats` on a few-hundred-series lab?
54. Name three dangerous actions to avoid during disk-full or WAL-corruption incidents.
55. Draft a pre-approval checklist for migrating one Prometheus into two HA shards.

**Answer Key:**

- (1) Label schemas, churn, queries, rules, storage, and SLOs vary. (2) Scrape/parse, Head ingest, WAL/chunks, compaction, rule evaluation, query API, remote write. (3) Policy warning levels vs. enforced quotas/hard limits.
- (4) They compete for CPU/RAM/I/O simultaneously. (5) Baseline, growth, peak/incident, and failure/failover. (6) `900/15=60` scrapes/s.
- (7) `200×2000/15≈26,667` samples/s. (8) It is a Gauge of the latest scrape. (9) No, payload is still generated, transferred, and parsed.
- (10) Memory/index scale with series, throughput scales with samples. (11) The 300k-series workload needs far more Head/index metadata despite equal throughput.
- (12) Continuously spawns new series identities, inflating WAL metadata, Head pressure, and replay. (13) `500×(12+3)=7,500` series.
- (14) Breaks SLI computation at the threshold. (15) Process uses ~3.5 CPU cores on average. (16) `3.5/8=43.75%`.
- (17) CPU also serves queries, rules, and compaction, and scaling can be non-linear. (18) No, disk/RAM/queries/peaks/failover can still saturate.
- (19) RSS is resident process memory while heap is Go-managed memory; mmap, cache, and cgroup accounting differ. (20) Series metadata, index, chunks, working set, and GC exceed raw float sizes.
- (21) Cardinality/churn from new labels. (22) Query buffers many vectors/matrices in RAM. (23) Yes: large sequential reads/writes.
- (24) `5000×4/1024≈19.53 MiB/s`. (25) WAL appends, chunk reads/writes, compaction block reads+writes. (26) It computes average latency.
- (27) NVMe/network storage has queues, quotas, and tail latency independent of busy%. (28) New blocks temporarily coexist with old blocks, alongside Head/WAL needs.
- (29) `600×160/15/1024=6.25 MiB/s`. (30) Wire text repeats metric names and labels plus framing/compression. (31) No.
- (32) Catch-up backlogs/retries raise egress above steady state. (33) Serialization CPU, RAM, network, browser, query I/O.
- (34) `60,000×86,400×15=77.76 billion samples`. (35) `116.64–233.28 GB` (decimal). (36) Excludes index, WAL, Head mmap chunks, compaction, free buffer.
- (37) `80/8=10 days`. (38) Disk usage follows a sawtooth curve across compaction and retention cycles. (39) Demand ≈ 9 cores, leaving 1 core before buffer.
- (40) OOMs, WAL write failures/disk full, missed critical alert evaluations / scrape outages. (41) Bounded workload where benchmarks verify bigger hosts still meet RTO/headroom.
- (42) When Head/ingest outgrows one node; targets differ widely in series/sample counts. (43) Deterministic hash/modulus target partitioning.
- (44) Shards scrape disjoint subsets; HA replicas scrape identical subsets into separate TSDBs. (45) Replication duplicates rather than splitting load.
- (46) Aggregate raw numerators/denominators globally and deduplicate HA replicas. (47) Isolate/tune queries first rather than target sharding by default.
- (48) Extends history and aggregates across shards while adding queue/network/backend cost. (49) Fast 720, slow 240 Gauge samples/min.
- (50) Total `(36+52)/5=17.6 RPS`, error ratio `3/88≈3.409%`. (51) `(480−120)/10=36` samples/s.
- (52) `600/5+1=121` and `600/60+1=11` timestamps. (53) Different series, churn, IOPS, queries, rules, compaction, and peaks.
- (54) Never delete/edit WAL, `chunks_head`, blocks, or locks on a live TSDB. (55) Expected target inventory, load balance, rule ownership, cross-shard SLIs, HA dedup, query tier, recovery, budget, and rollback.

## 19. Capacity Planning and Load-Splitting Checklist

### 19.1. Before Sizing

- [ ] Defined SLOs: scrape coverage, alert timeliness, query latency, retention, and RTO/RPO.
- [ ] Built target inventory and metric family consumer map rather than trusting live `up` alone.
- [ ] Measured baseline/peak/growth/failover using identical time ranges and units.
- [ ] Separated samples/s, active Head series, created series/s, and churn.
- [ ] Checked classic histogram buckets and labels for unexpected cardinality growth.
- [ ] Cataloged query/API clients, Grafana refreshes, steps, Max data points, and recording rules.
- [ ] Recorded exact Prometheus version, feature flags, and scrape/TSDB/query limits.

### 19.2. CPU and Memory

- [ ] Measured CPU in cores used and compared against **actual quotas/limits**, never calling `rate(process_cpu_seconds_total)` CPU%.
- [ ] Captured ingest-only CPU baseline alongside peak CPU when queries/rules/compaction overlap.
- [ ] Monitored CPU throttling, query timeouts, and missed rule iterations.
- [ ] Tracked process RSS, Go heap, container/cgroup usage, and OOM/restarts.
- [ ] Budgeted headroom for deployment label-overlap and WAL replay.
- [ ] Treated memory/series ratios as **local empirical measurements**, not universal constants.

### 19.3. IOPS, Disk, and Network

- [ ] Mapped exact volumes → hosts/devices/backends to avoid reading metrics from the wrong disk.
- [ ] Measured IOPS, bytes/s, and I/O latency without calling average latency p99.
- [ ] Reserved disk headroom for WAL, Head chunks, compaction overlap, and short-term growth.
- [ ] Reviewed time/size retention against long-term SLO obligations.
- [ ] Measured raw scrape bytes/s, network interface errors, and query response egress.
- [ ] For remote write, tracked pending queues, retries, receiver rate limits, and catch-up.
- [ ] Maintained approved backup/snapshot/restore procedures; never deleted live WAL/blocks for space.

### 19.4. Deciding Between Scaling Up and Splitting Load

- [ ] Tested baseline/growth/peak/replay on representative datasets and rules.
- [ ] Already trimmed dynamic labels, unused metric families, query scopes, and dashboard refreshes.
- [ ] Benchmarked vertical scaling, noting cost, RTO, and blast-radius limits.
- [ ] If sharding, verified stable ownership and balanced load by **samples/s and active series**.
- [ ] Designed global query aggregation without breaking request-based SLIs/ratios.
- [ ] Designed HA and sharding separately rather than substituting one for the other.
- [ ] Validated alert labels, routing, and deduplication across the new topology.
- [ ] Tested remote backend/retention end-to-end without assuming the sender has zero local burden.
- [ ] Prepared canary migration and rollback for targets, rules, dashboards, remote write, and Alertmanager.

### 19.5. Post-Migration or Post-Upgrade

- [ ] Re-measured Head series, append rate, CPU/RAM, IOPS, free disk, and network per shard.
- [ ] Verified complete expected targets with zero gaps or unintended duplicates outside HA.
- [ ] Confirmed peak query p95/p99 and rule evaluations meet SLOs.
- [ ] Tested stopping one shard/replica without breaching availability commitments.
- [ ] Verified WAL replay/restore speed on a safe copy.
- [ ] Published capacity report with owner, alert thresholds, and next review date.

## 20. Official References and Conclusion

Self-monitoring metrics, query limits, storage mechanics, and remote write behavior can vary across **Prometheus, node exporter, cAdvisor, and backend versions**. Always verify against your live system before treating formulas or alerts as standards:

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — local TSDB, WAL, block compaction, retention, and snapshots.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — scrape intervals, target/metric relabeling, limits.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/) — bounded label design and metric units.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/) — metric types, label design, cardinality bounds.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — query vectors, range selectors, evaluation step.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, histogram functions.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — aggregation, label matching, `topk`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `query`, `query_range`, query limits/errors/warnings.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — group intervals, recorded samples, evaluation health.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — alert evaluation, `for`, labels, annotations.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — queue capacity, shards, memory/network, backlog.
- [Prometheus — Server flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/) — query concurrency, sample limits, retention flags.
- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/) — multi-Prometheus aggregation/federation patterns.
- [Prometheus — node_exporter](https://github.com/prometheus/node_exporter) — disk, filesystem, network, and host metrics.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — datasource setup and query editor.
- [Grafana — Query Inspector](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/inspect-query/) — interpolated queries, steps, durations, responses.

**Conclusion:** Prometheus capacity planning is never just "how much RAM for N targets." Measure **samples/s + active series + series churn**, track **CPU cores, RSS/cgroup memory, disk IOPS/throughput/latency, and network ingress/egress**, and evaluate them during **overlapping rule/query/compaction peaks**. Use retention and growth forecasts to compute disk runway, benchmark RTO/replay, and set internal thresholds around **measured SLOs and headroom**. When headroom runs out even after optimization, **shard by targets to split ingestion**, **isolate query workloads when queries bottleneck**, **adopt remote/long-term storage for history**, and **add HA separately for availability**. Every change must preserve data integrity, alerting, and recoverability—never sacrifice monitoring reliability just to make a CPU graph look prettier.
