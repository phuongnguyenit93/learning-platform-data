# Measuring Load, Finding Bottlenecks, and Comparing Before and After Optimization

## Objectives and Scope

Optimizing InfluxDB must start with a measurable question: under the exact same workload, how many writes and queries can the system serve, at what latency, which resource is saturating, and does a configuration change improve outcomes?

This practice uses InfluxDB 3 Enterprise as the deployment target. We build a representative sensor workload, measure a baseline, inspect server and object-storage metrics, locate bottlenecks, change one variable at a time, replay the exact workload, and compare results.

Topics include designing reproducible workloads; measuring write throughput, query latency, error rates, and resource utilization; separating write, query, and mixed loads; reading system tables and query telemetry; identifying CPU, memory, disk/object storage, WAL, compaction, cache, and query bottlenecks; tuning by storage engine; comparing before/after results; and defining rollback criteria.

The goal is not achieving the highest single benchmark number once. The goal is understanding how well the system handles realistic workloads, identifying current limits, and proving a change works with repeatable numbers.

## 1. Principles of a Valid Measurement

### 1.1. Measure Under Identical Conditions

A comparison is valid only when before and after conditions are essentially identical:

- Same InfluxDB version, edition, and storage engine.
- Same node count, CPU, RAM, disk, network, and license.
- Same object store, region, bucket/container, and network path.
- Same database, retention, schema, tag cardinality, and data volume.
- Same write workload, batch size, writer count, and concurrency.
- Same query set, parameters, time ranges, response format, and concurrency.
- Same cache state: compare warm-cache with warm-cache, cold-cache with cold-cache.
- Same warm-up duration, steady-state duration, and metric collection timing.

If you change schema, batch size, cache, and node count together, you cannot tell which factor produced the outcome. Change one primary variable per experiment.

### 1.2. Separate Throughput and Latency

Throughput tells you how much work the system completes per unit of time. Latency tells you how long a single request waits. Neither metric replaces the other.

Increasing batch size can boost points/second while elevating per-request latency. A system with strong throughput but excessive p99 latency can still stall interactive applications or dashboards.

### 1.3. Measure Both Outcomes and Resources

Measuring points/second alone never tells you how much headroom remains. Every run must record simultaneously:

- Outcomes: write throughput, query latency, query throughput, errors, timeouts.
- CPU: host-wide, per-core, and per-thread usage.
- Memory: RSS/heap, query execution memory, caches, swapping, and OOM events.
- Storage/network: disk latency, IOPS, IO wait, object-store latency, request throttling, and network throughput.
- Storage engine: WAL backlog, snapshots, Gen0 files, compaction lag, and cache hit/miss where applicable.

### 1.4. Do Not Mix Benchmarks with Durability Compromises

In InfluxDB 3, write options can alter when the server acknowledges a request relative to WAL persistence completion. For instance, `no_sync=true` or Telegraf `sync=false` lowers write latency while weakening durability guarantees at acknowledgement time.

If production workloads require acknowledgement after WAL persistence completes, benchmarks must retain the corresponding synchronous mode. To measure raw ingest limits without persistence waiting, run it as a separate profile and document that condition explicitly. Never compare a synchronous baseline against a post-tuning run using `no_sync=true` and claim the new config is faster under the same durability contract.

## 2. Identifying Version and Storage Engine Before Measuring

### 2.1. Distinguishing the Two Storage Engines

InfluxDB 3 Enterprise has two branches to distinguish when consulting tuning documentation:

| Cluster State | Engine | Interpretation |
|---|---|---|
| New cluster from 3.11 onward | Upgraded storage engine | Default for new clusters; data flows through WAL, snapshots, and Gen0 prior to compaction |
| Cluster started at 3.10 or earlier without running storage engine upgrade | Parquet engine | Uses legacy Parquet flush/persist and compaction architecture |
| Older cluster that completed upgrade | Upgraded storage engine | Consult upgraded engine docs; verify transition state if hybrid data remains |

Never infer the engine solely from binary version numbers. An older cluster can upgrade binaries to a newer release while remaining on the Parquet engine if the storage engine upgrade has not been executed.

### 2.2. Recording an Environment Manifest

Before baselining, save a manifest covering:

| Category | Details to Record |
|---|---|
| Software | InfluxDB version/build, edition, Telegraf version, SDK/client version |
| Engine | Parquet or upgraded; hybrid query state if mid-upgrade |
| Cluster | Counts of ingest/query/compact nodes, node modes, licensed cores |
| Compute | CPU model/cores, RAM, container limits, CPU/memory requests |
| Storage | Object-store provider, region, bucket/container, storage class, request limits |
| Network | Load generator location, latency to server and object store |
| Data | Database, tables, retention, row count, tag/field schema, time span |
| Workload | Batch size, writer concurrency, write rate, query mix, query concurrency |
| Durability | `no_sync`, WAL flush settings, and acknowledgement semantics |
| Cache | File cache size/recency, LVC/DVC/file indexes if used |

Keep the manifest alongside the benchmark report. If any environment setting changes between runs, document it explicitly as an experimental variable.

### 2.3. Thread Defaults from 3.11+

On the upgraded storage engine, both the IO runtime and DataFusion runtime default to the licensed core count. Setting thread counts above the licensed core count is capped and triggers a startup warning.

Examples allocating `num-io-threads` and `num-datafusion-threads` by ingest/query ratio in Parquet engine docs must not be applied mechanically to the upgraded engine. If a 3.11+ cluster carried over legacy thread values from a Parquet config, they can inadvertently throttle throughput. Verify effective configuration before tuning.

## 3. Selecting Metrics and Formulas

### 3.1. Write Throughput

Measure points accepted by the server over the measurement window:

```text
write throughput = accepted points / elapsed seconds
```

The standard unit is points/second. Also record bytes/second when comparing, because two batches with identical point counts but different payload sizes impose vastly different loads.

Never count failed requests as written points. For partial writes, count only actually accepted lines or use strictly valid batches for baseline throughput benchmarks.

### 3.2. Request Latency

Measure elapsed time from when the load generator starts sending a request until acknowledgement arrives:

- p50: half of requests complete at or below this value.
- p95: 95% of requests complete no slower than this value.
- p99: 99% of requests complete no slower than this value.
- max: slowest request in the measurement window.

Always report p95/p99 alongside averages. Averages can mask severe tail latency caused by object storage, compaction, queuing, or GC.

### 3.3. Query Latency and Query Throughput

For each query template, measure p50/p95/p99, queries completed per second, rows returned, bytes returned, and error/timeout rates. Group by query type rather than blending every query into one number:

- Last-value / single-series lookup.
- Time-range scan with selective tag predicates.
- Time-window aggregation.
- Multi-tag group-by.
- Broad historical scan.
- Dashboard queries running concurrently with write traffic.

Queries with different durations cannot be compared directly if time ranges, row counts, column counts, or output formats differ.

### 3.4. Error Rate

```text
error rate (%) = failed requests / total requests * 100
```

Track separately: HTTP 4xx due to request/schema/auth; HTTP 429 due to resource exhaustion or concurrency limits; HTTP 5xx and 503; client timeouts, connection resets, and retry exhaustion; partial writes or rejected lines.

A configuration that increases throughput while raising errors or dropping data is not a valid improvement.

### 3.5. Before and After Improvement

```text
throughput improvement (%) =
  (after - before) / before * 100

latency change (%) =
  (after - before) / before * 100
```

For throughput, positive values mean improvement. For latency, negative values indicate latency reduction. For example, throughput increasing from 40,000 to 50,000 points/s is a +25% gain; p95 query latency dropping from 400 ms to 300 ms is a -25% latency reduction.

Never use a single composite score that hides trade-offs. Reports must present throughput, p95/p99, error rates, and resource usage side by side.

## 4. Designing a Representative Workload

### 4.1. Data Must Resemble the Real Application

A reference sensor workload uses table `sensor_readings`:

| Column Kind | Name | Example |
|---|---|---|
| Tag | `site` | `plant-a` |
| Tag | `device_id` | `device-0042` |
| Tag | `sensor_type` | `temperature` |
| Field | `temperature_c` | `26.4` |
| Field | `humidity_pct` | `61.2` |
| Field | `rpm` | `1200i` |
| Timestamp | `time` | Unix nanoseconds |

This schema exercises per-device lookups, site filters, time-window aggregations, and mixed queries.

Do not benchmark with a single tag set if production has thousands of devices. Conversely, do not generate unbounded random tag values if production has only a few hundred distinct tags. Cardinality, tag column counts, field types, and null ratios must mirror the target workload.

### 4.2. Query Templates

**Latest lookup for a single device**

```sql
SELECT time, temperature_c
FROM sensor_readings
WHERE site = 'plant-a'
  AND device_id = 'device-0042'
ORDER BY time DESC
LIMIT 1;
```

**Selective time-range read**

```sql
SELECT time, temperature_c, humidity_pct
FROM sensor_readings
WHERE site = 'plant-a'
  AND device_id = 'device-0042'
  AND time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 1000;
```

**Aggregation by site**

```sql
SELECT
    site,
    AVG(temperature_c) AS avg_temperature,
    MAX(temperature_c) AS max_temperature,
    COUNT(*) AS samples
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY site;
```

**Broad historical scan**

```sql
SELECT
    sensor_type,
    MIN(temperature_c) AS min_temperature,
    MAX(temperature_c) AS max_temperature,
    AVG(temperature_c) AS avg_temperature
FROM sensor_readings
WHERE time >= now() - INTERVAL '30 days'
GROUP BY sensor_type;
```

Keep these queries identical between baseline and after runs. To test optimized queries, run a separate experiment—for example, adding tag predicates, narrowing column projections, or tuning caches.

### 4.3. Mixed Workload Ratios

An example mixed profile:

| Component | Sample Request Share |
|---|---:|
| Write batches | 60% |
| Single-device lookups | 20% |
| Time-range reads | 10% |
| Aggregations | 8% |
| Historical scans | 2% |

These are illustrative ratios only. Derive real ratios from applications, gateway logs, or production traffic captures where available. Read-heavy dashboards require a very different mix than write-heavy IoT ingest systems.

### 4.4. Load Profiles

Design at least five profiles:

| Profile | Purpose | Example |
|---|---|---|
| Smoke | Verify write/query paths and data | 1 writer, light queries |
| Ramp | Locate saturation inflection point | Stepwise concurrency increases |
| Steady state | Measure sustained performance | Hold target load 15–30 minutes |
| Burst | Test spike resilience | Double write rate briefly |
| Soak | Detect accumulating backlogs | Hold production-like load 1–4 hours |

These durations are test-environment examples. Run long enough for WAL, snapshots, and compaction to exhibit steady behavior; a 30-second test may reflect only initial buffering.

## 5. Collecting Realistic Host Load with Telegraf

Telegraf helps generate and ship realistic metrics workloads. InfluxDB 3 Enterprise supports the `influxdb_v3` output plugin starting in Telegraf 1.38, writing via the native `/api/v3/write_lp` HTTP endpoint.

Example configuration collecting CPU, memory, disk, disk I/O, and network:

```toml
[agent]
  interval = "10s"
  round_interval = true
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  flush_interval = "5s"
  flush_jitter = "1s"

[[inputs.cpu]]
  percpu = true
  totalcpu = true
  collect_cpu_time = false
  report_active = true

[[inputs.mem]]

[[inputs.disk]]
  ignore_fs = ["tmpfs", "devtmpfs", "overlay"]

[[inputs.diskio]]

[[inputs.net]]

[[outputs.influxdb_v3]]
  urls = ["http://influxdb3.example.internal:8181"]
  token = "TOKEN_FROM_SECRET_STORE"
  database = "benchmark_observability"
  sync = true
```

Store tokens in a secret store or environment per deployment practices; never commit tokens to config files. `sync=true` keeps acknowledgements waiting until WAL persistence finishes. If testing `sync=false`, document it as a distinct profile since latency and durability contracts have changed.

To scrape Prometheus metrics via Telegraf:

```toml
[[inputs.prometheus]]
  urls = ["http://service-under-test:9100/metrics"]
  metric_version = 1
```

For InfluxDB 3 Enterprise, set `metric_version = 1` on Prometheus inputs so each metric name becomes its own table. Metric version 2 can collapse many metric names into fields of one wide, sparse table, altering storage and query behavior.

Telegraf uses input plugins to collect metrics and output plugins to write to InfluxDB. If using Telegraf older than 1.38 or existing v1/v2 configs, `influxdb_v2` or `influxdb` outputs can use compatibility APIs; record the exact endpoint in your benchmark manifest.

## 6. Building a Reproducible Write Workload

### 6.1. Load Generator Rules

A clean load generator must:

- Emit consistent schemas and tag cardinalities.
- Generate explicit, unique timestamps per point.
- Split writes into fixed-size batches.
- Control concurrent writer count.
- Record per-request latency and status code.
- Compute points/s from accepted points, not attempted points.
- Stop or flag failed batches; never silently discard responses.

Run the load generator on a separate machine or monitor its CPU closely. If the generator saturates before InfluxDB does, results reflect client limits rather than database capacity.

### 6.2. Python Example Sending Batches via Native v3 API

The example below writes 200 batches of 1,000 points each using 8 concurrent writers. These parameters are test defaults; replace them with production-like profiles before drawing conclusions.

```python
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests

BASE_URL = "http://localhost:8181"
TOKEN = "DATABASE_TOKEN"
DATABASE = "benchmark"
BATCHES = 200
BATCH_SIZE = 1000
CONCURRENCY = 8

BASE_NS = time.time_ns() - BATCHES * BATCH_SIZE * 1_000_000
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "text/plain",
}

def send_batch(batch_id):
    first = batch_id * BATCH_SIZE
    lines = []

    for offset in range(BATCH_SIZE):
        seq = first + offset
        device = seq % 1000
        timestamp = BASE_NS + seq * 1_000_000
        temperature = 20.0 + (seq % 100) / 10
        rpm = 1000 + (seq % 500)
        lines.append(
            "sensor_readings,"
            f"site=plant-a,device_id=device-{device:04d},"
            "sensor_type=temperature "
            f"temperature_c={temperature:.1f},rpm={rpm}i "
            f"{timestamp}"
        )

    payload = "\n".join(lines) + "\n"
    started = time.perf_counter()
    response = requests.post(
        f"{BASE_URL}/api/v3/write_lp",
        params={"db": DATABASE, "precision": "nanosecond"},
        headers=HEADERS,
        data=payload.encode("utf-8"),
        timeout=30,
    )
    elapsed = time.perf_counter() - started
    return {
        "batch_id": batch_id,
        "points": BATCH_SIZE,
        "elapsed": elapsed,
        "status": response.status_code,
        "body": response.text,
    }

started = time.perf_counter()
results = []
with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool:
    futures = [
        pool.submit(send_batch, batch_id)
        for batch_id in range(BATCHES)
    ]
    for future in as_completed(futures):
        results.append(future.result())

total_elapsed = time.perf_counter() - started
successful = [r for r in results if r["status"] == 204]
failed = [r for r in results if r["status"] != 204]
accepted_points = sum(r["points"] for r in successful)
throughput = accepted_points / total_elapsed
latencies = sorted(r["elapsed"] for r in successful)

def percentile(values, fraction):
    if not values:
        return None
    index = int((len(values) - 1) * fraction)
    return values[index]

print("accepted_points:", accepted_points)
print("failed_batches:", len(failed))
print("elapsed_seconds:", round(total_elapsed, 3))
print("points_per_second:", round(throughput, 1))
print("request_p50_ms:", round(percentile(latencies, 0.50) * 1000, 2))
print("request_p95_ms:", round(percentile(latencies, 0.95) * 1000, 2))
print("request_p99_ms:", round(percentile(latencies, 0.99) * 1000, 2))

for result in failed[:10]:
    print("failed_batch:", result["batch_id"],
          result["status"], result["body"][:500])
```

This harness illustrates valid batching rather than a full benchmark suite. For production testing, add warm-up, multiple runs, query mixes, error classification, payload byte tracking, retry policies, and report persistence. Never auto-retry 400/401/403/413/422 errors.

### 6.3. Preventing Benchmark Data Self-Collisions

Assign each run a dedicated `run_id` or `benchmark_id` tag if schema permits, or use an isolated database. When using fixed timestamps, ensure each batch occupies a distinct timestamp range. This prevents duplicate collisions across runs, lets you query one run cleanly, compare row counts/time ranges, and clean up test data afterward.

## 7. Baseline Execution Workflow

### 7.1. Pre-Run System Checks

1. Verify every node is healthy and ready.
2. Confirm object storage shows no unusual errors or throttling.
3. Verify databases/tables exist and tokens hold proper permissions.
4. Confirm time synchronization across load generator, InfluxDB, and monitoring.
5. Confirm no backups, large imports, manual compactions, or unrelated background workloads are active.
6. Record the manifest, server config, and Telegraf config.
7. Run a small write/query smoke test to verify connectivity.

### 7.2. Warm-Up and Steady State

Warm-up lets connections, caches, WAL, and query paths settle into an observable state. Never include warm-up in steady-state measurements.

Example schedule:

| Phase | Sample Duration | Action |
|---|---:|---|
| Smoke | 1–2 minutes | Send light load, verify data |
| Warm-up | 5 minutes | Ramp load gradually, discard metrics |
| Ramp | 10 minutes | Increase concurrency stepwise |
| Steady state | 20 minutes | Hold target load |
| Burst | 2 minutes | Apply target peak load |
| Cool-down | 5 minutes | Drop load, watch backlog drain |

For soak tests, extend steady state long enough to reveal WAL/compaction backlogs and memory growth. Log exact start/end timestamps of each phase.

### 7.3. Separating Warm-Cache and Cold-Cache

First-time queries may read data from object storage; repeated queries can benefit from the file cache or specialized caches. Never mix initial cold queries and warm-cache queries into the same percentile calculation.

Run two distinct profiles:

- Cold/first-touch: query uncached time ranges or follow a standardized cache-reset procedure.
- Warm/repeated: repeat identical queries and datasets after warming caches.

Never clear caches or restart servers between baseline and after runs merely to make numbers look better. If cache-cold runs are required, apply the exact same procedure to both runs.

## 8. Collecting Server and InfluxDB Metrics

### 8.1. Operating System Metrics

On Linux, use standard tools:

```bash
# Per-thread CPU
top -H -p $(pgrep influxdb3)

# Overall CPU/memory
htop
free -h

# Disk latency, utilization, and IO wait
iostat -x 1

# Network interface counters
ip -s link
```

In containers/Kubernetes, also capture CPU throttling, memory working set, OOM kills, pod restarts, network drops, and storage volume latency. Tight CPU limits can induce throttling even when physical host CPU looks idle.

### 8.2. Query Telemetry

InfluxDB 3 Enterprise provides a query telemetry endpoint:

```bash
curl --request GET "http://localhost:8181/api/v3/query_sql_telemetry" \
  --header "Authorization: Bearer AUTH_TOKEN"
```

Responses include fields like `query_id`, `execution_time_us`, `chunks`, `cache_stats`, and `file_stats`. Use telemetry to see which stage consumed query time and whether queries read excessive files/data. Correlate `query_id` with application logs and benchmark timestamps.

### 8.3. Querying Recent Queries

Enterprise records query metadata in `system.queries`. Query via SQL API or CLI:

```sql
SELECT
    id,
    issue_time,
    query_type,
    plan_duration,
    execute_duration,
    end2end_duration,
    max_memory,
    success,
    cancelled
FROM system.queries
ORDER BY issue_time DESC
LIMIT 20;
```

Duration fields distinguish planning time, permit/wait time, and execution time. This operational data is useful though recent/ephemeral; export benchmark reports externally if long-term history is needed.

### 8.4. Monitoring Thread Utilization

Enterprise exposes `system.threads`. Example finding high-CPU threads:

```sql
SELECT *
FROM system.threads
WHERE cpu_usage > 90
ORDER BY cpu_usage DESC;
```

If a few threads saturate while many cores remain idle, inspect thread pools and node roles. Never raise thread counts blindly; verify storage engine, licensed cores, and effective configuration first.

### 8.5. WAL and Gen0 on the Upgraded Storage Engine

Clusters running the upgraded storage engine from 3.11+ expose system tables:

```sql
SELECT
    node_id,
    COUNT(*) AS wal_files,
    SUM(size_bytes) AS wal_bytes,
    SUM(row_count) AS wal_rows
FROM system.pt_ingest_wal
WHERE is_merged = false
GROUP BY node_id;
```

To inspect Gen0 files:

```sql
SELECT
    node_id,
    generation,
    COUNT(*) AS file_count,
    SUM(size_bytes) AS total_bytes,
    SUM(row_count) AS total_rows
FROM system.pt_ingest_files
GROUP BY node_id, generation
ORDER BY node_id, generation;
```

These tables apply only to the upgraded storage engine. Starting in 3.12.1, after a node restart `system.pt_ingest_files` lists files from the node's latest snapshot manifest plus snapshots created since startup; it does not list files from older manifests. Account for this visibility scope when comparing pre- and post-restart metrics.

### 8.6. Monitoring Compaction

Upgraded storage engine system tables expose compaction lag and pending jobs:

```sql
SELECT *
FROM system.pt_compaction_ingest_nodes;

SELECT *
FROM system.pt_compaction_active_jobs;

SELECT *
FROM system.pt_compaction_deferred_snapshots;
```

Non-zero `deferred_snapshot_count` shows snapshots awaiting compaction and accumulating. A continuously growing deferred snapshot list signals compaction failures or insufficient capacity rather than a harmless transient backlog.

### 8.7. Scraping Prometheus Metrics

In Enterprise deployments, `/metrics` exposes metrics for Prometheus-compatible scrapers. Scrape each node individually so one saturated ingest, query, or compact node is not hidden in aggregates.

Key metric groups depend on engine and release:

- CPU, memory, HTTP requests, and request duration.
- WAL flush/snapshot and file cache.
- Compaction progress, Gen0 backlog, and worker state.
- Query node replication lag.
- Object-store request/error/latency metrics if provided by the provider or exporter.

Metric names can change across releases; pin dashboards and alert rules to your deployed version.

## 9. Observational Thresholds for the Upgraded Storage Engine

InfluxDB 3 Enterprise performance tuning docs list these directional thresholds for the upgraded storage engine:

| Metric | Reference Healthy Zone | Reference Warning Zone | Investigation Focus |
|---|---:|---:|---|
| File cache hit rate | Above 80% | Below 60% | Working set, cache size, recency |
| Rows read / rows returned | Below 100:1 | Above 1000:1 | Predicates, time range, projection |
| WAL file count | Below 50 | Above 100 | WAL flush concurrency, object storage |
| Gen0 file count | Below 100 | Above 200 | Compaction budget, write rate, snapshot size |

These are documentation reference guidelines, not SLOs or hard limits. Evaluate trends and duration in the warning zone rather than reacting to a single instantaneous sample.

For instance, WAL count spiking during a short burst and draining during cool-down may be fine. WAL count climbing steadily through steady state and failing to drain under reduced load indicates flushing/merging cannot keep up with ingest or object storage is slow.

Do not apply these WAL/Gen0 thresholds to the Parquet engine. For the Parquet engine, track Parquet files, compaction, caches, and system metrics specific to that engine.

## 10. Diagnosing Bottlenecks by Symptom

| Measured Symptom | Likely Bottleneck | How to Verify |
|---|---|---|
| High node-wide CPU, flat throughput | CPU compute/parsing saturated | Per-core/thread CPU, query execution, line protocol parsing |
| A few cores at 100%, others idle | Thread pool or node role skew | `system.threads`, effective thread settings, storage engine |
| Rising write latency, accumulating WAL files | WAL flush or object storage | `system.pt_ingest_wal`, flush concurrency, object-store latency |
| Gen0 files growing continuously | Compaction lagging behind ingest | `system.pt_ingest_files`, compaction tables, input budget |
| High query p95, low cache hit rate | Cache working set mismatch | `cache_stats`, file stats, query time ranges |
| Very high rows read/returned ratio | Query scanning excessive data | Tag/time predicates, selected columns, query template |
| Query OOM or swapping | Query memory pool/cache contention | `max_memory`, RSS, execution pool, cache budgets |
| High disk IO wait | Local disk or volume bottleneck | `iostat`, storage latency, volume throughput |
| High object-store latency | Network, provider throttling, or connection pools | Request latency/errors, network path, provider metrics |
| Query nodes serve stale data | WAL replication lag | Replication settings, replica queue, object-store access |
| High load generator CPU | Load generator is the bottleneck | Generator CPU/network, scale out load generators |
| Low throughput with low CPU | Client, network, tiny batches, or low concurrency | Batch size, connection reuse, RTT, writer count |

One bottleneck can cascade into another. For instance, slow compaction inflates Gen0 counts, forcing queries to open more files and driving up query latency. Trace the causal chain rather than merely raising query memory to mask a compaction backlog.

## 11. Diagnosing Write Bottlenecks

### 11.1. Batch Size and Writer Count

Tiny batches inflate HTTP overhead, request parsing, and round trips. Oversized batches raise per-request memory, latency, and costly retry risk.

Sweep a batch-size matrix—such as 100, 500, 1,000, and 5,000 points/request—while keeping payload shape and concurrency constant. Find the sweet spot where throughput rises while p95 and error rates stay inside SLOs.

Vary writer count independently of batch size. If increasing writer concurrency stops improving throughput while latency spikes sharply, the server or network is saturated.

### 11.2. Telegraf Flush and Buffer Settings

In Telegraf, `metric_batch_size`, `metric_buffer_limit`, `flush_interval`, and `flush_jitter` shape batch sizes and send cadence. Larger batches can boost throughput, at the cost of agent memory and flush wait times.

Never change Telegraf batch sizes and InfluxDB WAL flush intervals together. Test one change at a time to isolate impacts on request latency, WAL pressure, and points/second.

### 11.3. WAL Flush and Persistence

On InfluxDB 3 Enterprise, `wal-flush-interval` defaults to `1s`. Flushing more frequently can cut persistence wait times at higher I/O overhead. Flushing less frequently produces larger files and fewer writes, while holding data longer in buffers before flushing.

On the upgraded storage engine, related options include:

| Option | Role | Reference Default |
|---|---|---|
| `wal-flush-interval` | WAL flush cadence | `1s` |
| `wal-flush-concurrency` | Concurrent flush workers | `max(io_threads - 2, 2)` |
| `wal-buffer-size` | Buffer threshold triggering size-based flush | `15MB` |

Only increase flush concurrency when flush backlogs are proven and the IO runtime has spare capacity. If object storage is throttling, raising concurrency can worsen contention.

### 11.4. Checking Acknowledgement Mode

Telegraf `influxdb_v3` defaults to `sync=true`. Setting `sync=false` acknowledges writes before WAL persistence completes, reducing latency at higher risk of data loss if a node crashes before persistence finishes.

Benchmark both modes as separate profiles. Never switch to `sync=false` solely to hit latency targets when the application requires durable acknowledgements.

## 12. Diagnosing Query Bottlenecks

### 12.1. Narrowing Time Ranges and Projections

Queries should filter time and tags selectively while projecting only required columns:

```sql
SELECT time, temperature_c
FROM sensor_readings
WHERE site = 'plant-a'
  AND device_id = 'device-0042'
  AND time >= now() - INTERVAL '1 hour';
```

Compare against a 30-day query with no device filter and `SELECT *`. The delta reveals wide-scan cost and the value of selective predicates.

### 12.2. Inspecting Rows Read vs. Rows Returned

If a query returns 100 rows after reading hundreds of thousands of rows, predicates lack selectivity or the query scans too many files. Inspect `file_stats`/`chunk_stats` and rows read in query telemetry.

On the upgraded storage engine, a rows read/returned ratio above 1000:1 is a warning indicator in tuning guides. Treat it as an investigation signal rather than absolute proof a query is wrong.

### 12.3. Matching Caches to Query Patterns

Not every query benefits from the same cache:

- File cache retains frequently accessed data files.
- Last Value Cache (LVC) accelerates latest-value lookups for configured fields/series.
- Distinct Values Cache (DVC) accelerates distinct tag/column value lookups.
- File indexes can speed up certain single-series queries.

Before enabling caches, profile actual query patterns and working sets. A cache that boosts hit rates while starving query execution RAM can slow large aggregations.

### 12.4. Query Concurrency and Memory

Raising query concurrency can increase queries/second while increasing memory pressure and tail latency. Step through concurrency levels while tracking query p50/p95/p99, queued/running queries, query memory and OOMs, DataFusion CPU, rows read, and error/429/timeout rates.

If p95 climbs sharply past a concurrency threshold, capping concurrency or scaling query nodes beats blindly expanding memory pools.

## 13. Diagnosing Compaction and Object Storage

### 13.1. Identifying Compaction Backlogs

On the upgraded storage engine, monitor Gen0 file counts, snapshot counts, compaction lag, and deferred snapshots. If Gen0 counts rise steadily during steady state, the compactor is falling behind incoming data.

Common causes:

- `compactor-input-size-budget` too low relative to write volume.
- Oversized snapshots producing huge Gen0 files.
- Object storage latency or throttling.
- Compact nodes starved of CPU, RAM, or network.
- Sustained ingest rates exceeding long-term compaction capacity.

Never rely on a single point-in-time file count. Inspect slopes across multiple windows and verify whether backlogs drain during cool-down.

### 13.2. Checking Object Storage

In diskless architectures, object storage sits directly on write, query, and compaction paths. Rising object-store latency degrades throughput and query latency even while InfluxDB CPU stays underutilized.

Record GET/PUT/LIST request latencies; provider errors, retries, and throttling; network RTT and throughput; connection pool saturation; region and storage class.

Keep the same object store/region across baseline and after runs. Never compare a local filesystem object store against S3 and attribute the difference to a single server flag.

### 13.3. When to Scale Compact Nodes

In multi-node Enterprise deployments with persistent compaction backlogs, evaluate dedicated compact nodes or distributed compaction according to engine/release capabilities. On the Parquet engine, compactor rules differ from the upgraded engine; never enable multiple compact writers arbitrarily.

Distributed compaction is a beta feature of the upgraded storage engine in Enterprise 3.12. Before adopting it in production benchmarks, verify exact release support, dispatch targets, worker connectivity, and failure modes; do not treat it as the default choice for every cluster.

## 14. Tuning by Storage Engine and Release

### 14.1. Parquet Engine

Clusters still running the Parquet engine follow separate thread-pool behavior and tuning guidance. IO threads handle HTTP and line protocol ingestion; DataFusion threads execute queries and certain snapshot/compaction tasks.

Performance tuning docs note the Parquet engine often ships with low default IO threads; workloads with many concurrent writers may need evaluating `num-io-threads`. Query-heavy workloads may allocate more DataFusion threads.

Modify thread settings only after inspecting per-thread CPU and confirming nodes are not constrained by licensing, container CPU limits, or object storage.

### 14.2. Upgraded Storage Engine from 3.11+

New clusters from 3.11+ default to the upgraded storage engine. Both IO and DataFusion runtimes default to the licensed core count. Never copy Parquet engine recipes like 2 IO threads / 28 DataFusion threads onto this engine.

Monitor engine-specific options:

- WAL: `wal-flush-interval`, `wal-flush-concurrency`, `wal-buffer-size`.
- Snapshot: `snapshot-size`, `snapshot-duration`.
- Gen0: per-file row and byte limits.
- File cache: `file-cache-size`, `file-cache-recency`.
- Compactor: `compactor-input-size-budget`, concurrency, and dispatch.
- Query replica: replication interval, fetch concurrency, queue, and replica buffer.

Legacy `pt-` prefixed options have been removed from the current upgraded engine; old `pt-*` flags cause startup errors. Check `influxdb3 serve --help-all` and your release's storage engine configuration reference before editing service units or Helm values.

### 14.3. File Cache in 3.12.3+

On the upgraded storage engine, configuration docs note `file-cache-size` defaults from 3.12.3 range roughly 30–60% depending on node RAM, up from the earlier 20% default. Because defaults evolve across releases, never cite a specific cache size as an InfluxDB 3 universal default without pinning the version.

When benchmarking upgrades, record effective cache budgets. If baseline and after runs inherit different defaults, separate version effects from manual tuning effects.

### 14.4. Memory Pool

`exec-mem-pool-size` governs memory reserved for query execution. Expanding the pool helps large queries while leaving less RAM for the OS, file cache, replica buffers, and background tasks.

Adjust the memory pool in small increments while watching RSS, swapping, OOMs, cache hit rates, and query max memory. Never set extreme shares like 90% simply because an isolated query benchmark runs faster; run mixed workloads and soak tests to verify long-term memory stability.

## 15. Comparing Before and After Optimization

### 15.1. Replaying the Exact Workload

After making a change:

1. Record the config diff and rationale.
2. Restart/reload using supported procedures.
3. Confirm node readiness, storage engine, and effective configuration.
4. Run the smoke test.
5. Run warm-up for the identical duration.
6. Replay the exact ramp/steady/burst profiles from baseline.
7. Collect identical metrics, query templates, and durations.
8. Run at least three trials if environment permits; compare medians and variance.
9. Run a soak test to expose backlogs or memory growth.

If results swing wildly across trials, evidence is insufficient to draw conclusions. Track down noise sources such as background compaction, cache state, network jitter, or load generator saturation.

### 15.2. Comparison Report Table

| Metric | Baseline | After Optimization | Change | Meets Target? |
|---|---:|---:|---:|---|
| Write points/s | 40,000 | 50,000 | +25% | Yes |
| Write p95 | 80 ms | 72 ms | -10% | Meets SLO |
| Query p95 | 400 ms | 300 ms | -25% | Yes |
| Query p99 | 900 ms | 650 ms | -27.8% | Yes |
| Error rate | 0.20% | 0.05% | Lower | Yes |
| CPU peak | 92% | 88% | -4 pct pts | Yes |
| Memory peak | 70% | 76% | +6 pct pts | Monitor |
| WAL backlog | Growing | Stable | Improved | Yes |

Table figures are illustrative examples only, not actual benchmark outputs or performance guarantees for InfluxDB.

### 15.3. Trade-Off Analysis

Examples:

- Throughput rises 25%, yet p99 write latency rises 40%: suitable for batch ingestion, unsuitable for latency-sensitive apps.
- Query p95 drops 30%, yet peak memory nears limits: requires soak testing and concurrency checks.
- WAL count drops, yet write p95 rises: more frequent flushes may be adding I/O overhead.
- Cache hit rate rises, yet queries OOM: cache is starving the execution memory pool.

Accept changes only when critical SLOs hold simultaneously and resources maintain healthy headroom.

### 15.4. Rollback Criteria

Roll back or abort an experiment if error rates or rejected writes rise; signs of data loss or unexpected acknowledgement changes appear; p95/p99 breaches SLOs; OOMs, swapping, restarts, or throttling increase; WAL/Gen0/compaction backlogs grow continuously in steady state; query replica lag exceeds limits; throughput gains require disproportionate resource costs; or improvements fail to reproduce across repeated runs.

Retain pre-change configs and document recovery steps. For storage engine upgrades or catalog/version migrations, follow dedicated upgrade/rollback runbooks rather than assuming reverting a single flag suffices.

## 16. Comprehensive Practice Exercise

### Scenario

A factory operates 2,000 sensors, each emitting 1 point per second. Dashboards display latest readings and 1-minute average charts. After adding sensors, write p95 climbed and dashboards intermittently slowed down.

### Step 1 — Calculate Target Load

```text
2,000 sensors * 1 point/second = 2,000 points/second
```

If each point carries 3 fields and 3 tags, measure real payload sizes to estimate bytes/second. Never treat points/s as representing full cost if schemas or line lengths vary.

### Step 2 — Build the Workload

- Create table `sensor_readings` with tags `site`, `device_id`, `sensor_type`.
- Include fields `temperature_c`, `humidity_pct`, `rpm`.
- Generate explicit, monotonically advancing timestamps without cross-batch collisions.
- Use 2,000 points/s as the initial target load.
- Step up to 2,500 and 3,000 points/s to identify saturation.
- Execute latest-value lookups and time-window aggregations concurrently with writes.

### Step 3 — Measure Baseline

Capture write throughput, p50/p95/p99, error rate, per-core CPU, memory, disk/object-store latency, query p95, query memory, and WAL/compaction metrics if on the upgraded engine.

Run steady state for at least 20 minutes after warm-up. Record cache state and the config manifest.

### Step 4 — Locate the Bottleneck

Suppose observations show CPU is unsaturated; write p95 scales up with writer count; WAL file count rises alongside high object-store PUT latency; and query p95 degrades due to Gen0/compaction backlogs.

Preliminary finding: persistence/merge paths or object storage are likely bottlenecks; there is insufficient evidence to blindly add CPU or query threads.

### Step 5 — Test One Change

Inspect object-store latency and WAL flush metrics first. Then test a single hypothesis-driven change, such as adjusting WAL flush concurrency or buffers per engine/version docs. Do not simultaneously change batch sizes, caches, and compactor budgets.

Replay the exact workload. If WAL backlog drops while write p95 worsens, evaluate the trade-off and test another value in a new experiment.

### Step 6 — Optimize Queries Independently

Audit dashboard queries: are time ranges bounded; are `site`/`device_id` filters selective; is `SELECT *` used when only 2 fields are needed; what do rows read/returned and file stats show; would repeated queries benefit from LVC, DVC, or file indexes?

Run query template or cache adjustments as separate experiments and measure both warm and cold queries.

### Step 7 — Verify Post-Optimization

Replay the mixed workload and run a soak test. Declare success only when write and query p95/p99 meet SLOs; throughput meets target load with headroom; error rates do not rise; memory remains bounded; WAL/Gen0/compaction backlogs stay stable or drain after cool-down; query nodes do not serve stale data; and results repeat across multiple trials.

## 17. Common Benchmarking Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Measuring only average latency | Masks tail latency spikes | Report p50/p95/p99 |
| Omitting storage engine info | Applies wrong tuning guidance | Identify engine before baselining |
| Comparing cold-cache to warm-cache | Misinterprets cache impact | Separate the two profiles |
| Running for only seconds | Misses WAL/compaction backlogs | Run steady-state and soak profiles |
| Saturating the load generator | Underestimates server capacity | Monitor generator resources |
| Changing multiple parameters at once | Cannot isolate causal effects | Change one variable at a time |
| Using overly trivial schemas | Fails to represent real workloads | Match production tag/field cardinality and payloads |
| Enabling `sync=false` after tuning | Invalid durability comparison | Keep acknowledgement profiles separate |
| Testing writes without queries | Misses mixed-load contention | Run read/write mixed profiles |
| Ignoring errors/side effects | Throughput counts rejected writes | Track accepted points and verify with queries |
| Applying Parquet thread recipes to upgraded engine | Caps runtimes or sets invalid options | Read config reference for exact engine/release |
| Reacting to a single WAL/Gen0 snapshot | Overreacts to transient bursts | Measure trends across multiple windows |

## 18. Production-Like Benchmark Checklist

- [ ] Identified InfluxDB version, edition, and storage engine.
- [ ] Recorded node roles, licensed cores, CPU/RAM, and container limits.
- [ ] Recorded object store, region, storage class, and network path.
- [ ] Matched representative schema, retention, tag cardinality, and data volume.
- [ ] Defined write rate, batch size, writer concurrency, and payload bytes.
- [ ] Selected representative query templates and query mix.
- [ ] Separated cold-cache and warm-cache runs.
- [ ] Agreed on acknowledgement/durability mode.
- [ ] Executed smoke, warm-up, ramp, steady-state, burst, and soak runs.
- [ ] Measured points/s, bytes/s, p50/p95/p99, and error rates.
- [ ] Collected per-core/thread CPU, memory, disk IO, and network metrics.
- [ ] Inspected query telemetry and `system.queries`.
- [ ] Inspected WAL/Gen0/compaction tables if on upgraded engine.
- [ ] Monitored object-store latency and throttling.
- [ ] Verified load generator is not the bottleneck.
- [ ] Changed one primary variable per experiment.
- [ ] Repeated the identical workload at least three times when feasible.
- [ ] Compared throughput, latency, errors, and resource usage together.
- [ ] Documented config diff, conclusions, and rollback plan.

## 19. Official References for Verification

1. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/) — baseline metrics, thread/memory/cache tuning, bottleneck symptoms, and validation.
2. [InfluxDB 3 Enterprise — Storage engine configuration reference](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/) — WAL, snapshot, Gen0, file cache, replication, and compactor options for the upgraded engine.
3. [InfluxDB 3 Enterprise — Query system data](https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/) — `system.queries`, storage-engine tables, compaction state, and query telemetry.
4. [InfluxDB 3 Enterprise — Configure Telegraf](https://docs.influxdata.com/influxdb3/enterprise/write-data/use-telegraf/configure/) — Telegraf 1.38+, `influxdb_v3` output, and Prometheus metric version.
5. [InfluxDB 3 Enterprise — Configure specialized cluster nodes](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/) — allocating ingest/query/compact workloads by node role and storage engine.
6. [InfluxDB 3 Enterprise — Query data](https://docs.influxdata.com/influxdb3/enterprise/api/query-data/) — HTTP query API and query telemetry.
7. [InfluxDB 3 Enterprise — Data durability](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/) — write buffer, WAL, query availability, persistence, and acknowledgement trade-offs.
8. [InfluxDB 3 Enterprise — Schema design recommendations](https://docs.influxdata.com/influxdb3/enterprise/write-data/best-practices/schema-design/) — schema width, tag sets, and impact on ingest/query.
9. [InfluxDB 3 Enterprise — Manage Last Value Cache](https://docs.influxdata.com/influxdb3/enterprise/admin/last-value-cache/) — optimizing last-value queries per series.
10. [InfluxDB 3 Enterprise — Manage file indexes](https://docs.influxdata.com/influxdb3/enterprise/admin/file-indexes/) — indexing strategies for per-series queries.

**Takeaway:** Measure baseline before tuning; keep workload, schema, cache state, and durability contracts constant; locate bottlenecks via CPU, memory, IO, query telemetry, and storage-engine state; change one variable at a time; rerun and compare throughput, p95/p99, error rates, and headroom together. Tuning succeeds only when gains are reproducible without weakening data durability or shifting backlogs elsewhere.
