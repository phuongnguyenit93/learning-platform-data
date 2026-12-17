# Designing Repeatable Benchmarks and Verifying Correctness Before Comparing Speed

> **Chapter:** Performance Optimization. **Scope:** designing InfluxDB measurements repeatable across runs and versions; generating deterministic datasets and queries; controlling environments; verifying data completeness and accuracy; and only then measuring throughput, latency, and resources. Content distinguishes InfluxDB 1.x/2.x using TSM from InfluxDB 3 Core using WAL, Parquet, and DataFusion.

A benchmark is only valid when two runs genuinely perform the exact same work and return equivalent results. If run A writes fewer points than run B, queries cover different time ranges, schemas differ in tag order, one run executes with a warm cache while the other runs cold, or an engine silently rejects part of a batch, points/s and query latencies cannot be compared fairly.

The proper workflow enforces two gates:

1. **Correctness gate:** confirm identical inputs, full data acceptance, accurate timestamps/schemas/point identities, and query outputs matching an independent oracle.
2. **Performance gate:** only after correctness passes do you measure write throughput, query latency, concurrency, CPU/RAM/I/O, and stability across multiple runs.

Never make maximum speed the sole goal. A configuration that writes faster by dropping points, altering timestamp precision, or returning wrong aggregates is not an acceptable performance improvement.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Build a benchmark plan repeatable across runs.
2. Generate deterministic datasets and queries using seeds, generator versions, and manifests.
3. Document server, client, schema, storage, and network settings to control environmental variables.
4. Distinguish write-only, query-only, and mixed-workload benchmarks.
5. Verify input line counts, accepted line counts, rejected line counts, and read-back data.
6. Validate timestamp precision, timezones, types, tag sets, duplicate points, and time-window boundaries.
7. Compare InfluxQL, Flux, and SQL results against an independent oracle.
8. Define appropriate tolerances for floating-point calculations.
9. Control warm-ups, cold caches, warm caches, compaction, and test ordering.
10. Measure throughput, p50/p95/p99, error rates, and resource usage.
11. Distinguish write acknowledgment/durability semantics across write modes.
12. Use TSBS within its intended scope and know when a custom mixed-load harness is required.
13. Repeat measurements, quantify variance, and report result limitations.
14. Declare a change faster only when correctness and test conditions match.

## 2. Principles of a Repeatable Benchmark

### 2.1 Fixing the Question to Answer

Before executing, write a specific measurement question. Examples:

- With the defined telemetry schema, can the server ingest 20,000 points/s for 30 minutes while keeping write p99 under 500 ms?
- With 10 million points and per-site dashboard queries over 24 hours, does p95 stay under 1 second?
- Does changing batch size from 1,000 to 5,000 lines raise throughput while preserving point counts and durability?
- Does the new build improve query latency over the exact same dataset and cache state?

Avoid vague questions like "which server is faster." Every benchmark must define workload, pass criteria, and acceptable limits.

### 2.2 Change Only One Primary Variable per Measurement

During A/B comparisons, hold constant:

- Dataset, seed, write order, and point count.
- Measurement/table, field types, tag set, and timestamp precision.
- Query text, time range, output format, and iteration count.
- CPU/RAM, disk/object store, filesystem, and network.
- InfluxDB configuration, durability mode, authentication, and TLS.
- Client SDK/Telegraf version, batch size, flush interval, and writer count.
- Cache state, warm-up, and background jobs.

To measure the impact of batch size, change only batch size. Never change compression, client version, and thread counts simultaneously; otherwise, isolating what drove the difference becomes impossible.

### 2.3 Distinguishing Repeatable Benchmarks from Production-Like Benchmarks

- **Microbenchmark:** measures a tiny operation under tight control, e.g., writing a fixed batch.
- **Component benchmark:** measures one subsystem such as ingest, queries, or storage.
- **Workload benchmark:** simulates the application's operational mix.
- **Production-like benchmark:** mirrors production schemas, data distributions, concurrency, and job schedules.

Microbenchmarks isolate root causes. Production-like benchmarks forecast operations. Never extrapolate full system capacity from a microbenchmark.
## 3. Generating Deterministic Datasets

### 3.1 Seeds and Generator Versions

Use a pseudo-random generator with a fixed seed. The same generator version and seed must produce identical data, identical record order, and identical query parameters.

The manifest should record:

| Attribute | Example |
|---|---|
| Generator | `telemetry-gen` |
| Generator version/commit | `1.4.2`, commit hash |
| PRNG seed | `20261207` |
| Dataset ID | `sensor-7d-v3` |
| Start time | `2026-12-01T00:00:00Z` |
| Duration | 7 days |
| Sample interval | 10 seconds |
| Device count | 1,000 |
| Expected points | 60,480,000 |
| Timestamp precision | nanosecond |
| Schema version | `env-v2` |
| Late/out-of-order ratio | 0% or fixed ratio |
| File checksum | SHA-256 of each input file |

Do not record only the seed. Changes to generator algorithms can produce different datasets from the same seed. Pin both version/commit and configuration.

### 3.2 Sample Manifest

```yaml
benchmark:
  id: sensor-7d-v3
  generator: telemetry-gen
  generator_version: 1.4.2
  generator_commit: 7a31d2c
  seed: 20261207

dataset:
  start: "2026-12-01T00:00:00Z"
  duration: 7d
  interval: 10s
  devices: 1000
  expected_points: 60480000
  timestamp_precision: ns
  schema_version: env-v2
  late_data_ratio: 0
  out_of_order_ratio: 0

schema:
  measurement: env_sensor
  tags: [site, device_id, firmware]
  fields:
    temperature_c: float
    humidity_pct: float
    battery_mv: integer
```

The manifest serves as the single input to the generator, loader, verifier, and query runner. If any stage uses a mismatched config, the benchmark must abort instead of logging misleading results.

### 3.3 Producing Production-Like Data

The dataset should reflect:

- Number of measurements/tables and fields.
- Tag cardinality and value distributions.
- Point share per measurement.
- Average and percentile Line Protocol line sizes.
- Sampling cadence and timestamp distributions.
- Duplicate, late, and out-of-order ratios if present in real workloads.
- Null/missing field rates or devices going silent.
- Realistic value ranges and distribution skew.

Completely uniform synthetic data can make queries artificially easier than production. For example, if 70% of production points come from one large site while 30% scatter across small sites, benchmarks should model that skew.

### 3.4 Creating a Fixed Query Suite

The query suite must be generated beforehand or stored alongside the benchmark manifest. Each query needs:

- Query ID and version.
- Query language and server compatibility.
- Time range parameters.
- Tag filters and fields/columns.
- Aggregation/window settings.
- Output format.
- Expected row count and checksum/oracle.

Avoid arbitrary `now()` calls when two runs must scan the exact same slice of data. Use fixed UTC start/stop bounds or fixed offsets relative to the dataset.

## 4. Controlling the Environment Before Measuring

### 4.1 Recording Hardware and Storage

Document:

- CPU model, core count, thread count, clock speed, and NUMA topology.
- RAM capacity, speed, swap, and container limits.
- Disk type, filesystem, mount options, IOPS, and latency.
- Object storage service type, region, endpoint, and network path if used.
- Network bandwidth, RTT, packet loss, and TLS termination.
- OS/kernel, container runtime, and cgroup limits.

Never compare two engines on differently spec'd machines and attribute differences to the engines. If differing infrastructure is unavoidable, label the comparison full-stack and avoid isolating database performance claims.

### 4.2 Pinning Versions and Configuration

Record exact values for:

- InfluxDB product, edition, version, and build.
- Telegraf/client SDK version.
- Grafana version if benchmarking dashboard queries.
- Query language and API endpoint.
- Batch size, flush interval, compression, and timestamp precision.
- Thread pools, memory pools, caches, and concurrency limits.
- Retention, shard settings, or generation/file settings per engine.
- Write durability options and retry policies.

Never write "InfluxDB 3" generically. Core, Enterprise, Cloud, and Clustered differ in capabilities, limits, and storage topologies.

### 4.3 Resetting State Between Runs

Every trial must start from a known data state. Options:

- Create a fresh database/bucket per trial.
- Restore an identical verified snapshot/backup.
- Recreate the dataset from seed and manifest.
- Use a fresh instance or isolated storage namespace when measuring cold starts.

Do not merely delete data and verify row counts. On TSM, shard/cache/compaction state may remain altered; on InfluxDB 3, Parquet files, WAL, snapshots, and file cache may differ. Document the reset procedure and storage state.

### 4.4 Controlling Background Activity

Disable or pin schedules for tasks outside the measured workload: backups, exports, retention deletion, downsampling, unscheduled compaction, antivirus scans, OS updates, and sibling host jobs.

If compaction or persistence is integral to normal production operation, do not disable it completely. Instead, run a soak test long enough to capture that activity and clearly state which phase is measured.
## 5. Correctness Gate Before Measuring Speed

### 5.1 Verifying Inputs

Before writing, compute and save:

- Line Protocol line count.
- Expected point count per measurement/table.
- Expected unique tag set count.
- Field count and types.
- Min/max timestamps.
- Record count per time window.
- Input file checksums after canonicalization.

Canonicalization must explicitly define tag key sorting, measurement/tag/field escaping, and timestamp formatting. Never modify data content merely to force checksums to match.

### 5.2 Checking Write Responses

Never treat HTTP 2xx as sole proof that every point was persisted. Inspect responses per API and product:

- InfluxDB 3 Core returns `204 No Content` when the entire batch is ingested.
- InfluxDB 3 Core can return `400 Bad Request` when part or all of the lines are rejected; the response body lists rejection error details up to a capped error count.
- For other APIs/versions, verify partial-write semantics and endpoint-specific responses.

Count accepted/rejected lines from client logs and responses. Save response statuses, error bodies, retry counts, and batch IDs. When clients auto-retry, distinguish successful retries from duplicated/replayed inputs.

### 5.3 Verifying Read-Back Point Counts

After writes finish, query back by measurement/table and time window. Compare:

- Total observed points/rows against the manifest.
- Counts per site/device/measurement.
- Min/max timestamps.
- Present tag values and fields.
- Counts per time bucket.
- Number of series/tables containing data.

Never rely on a single global count. A matching total count can mask missing points on one device offset by extra points on another.

### 5.4 Checking Duplicate Points

In TSM 1.x/2.x, point identity is based on measurement, tag set, and timestamp; rewriting the same identity merges field sets, with duplicate field values typically taking the newest write. Thus, input line count need not match unique point identities post-merge.

In InfluxDB 3, identity is based on table, tag set, and timestamp. If duplicate writes set different values for the same field key, do not rely on write order to dictate the winning value. Benchmarks must specify duplicate policies clearly and avoid unintended duplicate conflicts.

Track event IDs in manifests or audit streams to catch duplicates. You do not have to turn event IDs into tags on every point, as that can spike cardinality.

### 5.5 Checking Timestamps and Time Boundaries

Verify:

- Does timestamp round-tripping preserve the selected precision?
- Is event time ever mistaken for ingest time?
- Are all timestamps normalized to UTC?
- Do query intervals enforce identical start/end semantics?
- Are samples sitting right on window boundaries counted exactly once?
- Are out-of-range timestamps or clock-skewed points accepted unexpectedly?

Adopt the half-open interval convention `[start, stop)`: `start` inclusive, `stop` exclusive. When comparing InfluxQL, Flux, and SQL, verify each language applies identical rules. Never let boundary samples get double-counted across adjacent windows.

### 5.6 Verifying Schemas and Data Types

Check field types across measurements/tables and databases. For example, `battery_mv` must remain integer throughout the dataset; a single line sent as a string can be rejected or trigger type conflicts depending on engine/API.

Also inspect:

- Missing fields.
- Null/empty fields.
- Booleans/strings/numerics.
- Integer overflow or float rounding.
- Improperly escaped tags or tags converted into fields.
- Field name/casing drift.

Never benchmark while ignoring rejected points, as rejections shrink the actual volume processed.
## 6. Independent Oracle to Verify Query Results

### 6.1 What Is an Oracle?

An oracle is the expected result computed independently of the benchmarked query. It can come from the generator, a standalone verification script, or stored expected-results files.

For instance, a dataset has 1,000 sensors sending one point every 10 seconds for one hour. The oracle can record:

- 360 samples/device.
- 360,000 total samples.
- Min/max timestamps per device.
- Per-minute temperature count and mean.
- Counts by site and firmware.
- Unique event ID count.

Never use the benchmarked query itself to self-validate correctness. If the query fails identically across runs, comparisons can still look artificially consistent.

### 6.2 Exact Comparisons vs. Tolerances

| Result type | Comparison method |
|---|---|
| Counts, tags, device IDs, strings, booleans | Exact equality |
| Integer timestamps/precision | Exact at agreed precision |
| Min/max over identical inputs | Exact or tolerance per numeric type and engine |
| Floating-point sum/mean/percentiles | Defined absolute/relative tolerance |
| Row order | Compare order only if query includes `ORDER BY` |
| Empty/null buckets | Compare explicit fill/null/omission semantics |

Floating-point aggregations can accumulate in differing orders under parallel execution, introducing tiny differences. Define acceptable error tolerance:

`|actual - expected| <= absolute_tol + relative_tol * |expected|`

Never widen tolerance merely to force a buggy query to pass validation. Choose tolerances grounded in sensor accuracy, data types, aggregation algorithms, and business requirements.

### 6.3 Multi-Dimensional Result Verification

For each query case, check:

1. Returned row count.
2. List of group keys.
3. Timestamp of each bucket.
4. Count per bucket.
5. Min/max/mean or target aggregate.
6. Null/empty behavior.
7. Output types and precision.
8. Checksum over canonicalized outputs.

Checksums only help when canonicalization fixes sort order and numeric formatting. Without `ORDER BY`, two valid results may arrive in different row orders.
## 7. Comparing Equivalent Queries Across InfluxQL, Flux, and SQL

### 7.1 Defining a Single Problem

Suppose we must compute per-minute mean temperature and sample count by `site` over `[2026-12-01T00:00:00Z, 2026-12-01T01:00:00Z)`.

Shared rules:

- Measurement/table: `env_sensor`.
- Field/column: `temperature_c`.
- Tag: `site`.
- Time window: 1 minute.
- Start inclusive, stop exclusive.
- Do not fill empty buckets unless the test explicitly demands gap filling.
- Compare queries only on identical datasets and identical semantics.

### 7.2 InfluxQL

```sql
SELECT
  mean("temperature_c") AS "mean_temperature_c",
  count("temperature_c") AS "sample_count"
FROM "env_sensor"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time < '2026-12-01T01:00:00Z'
GROUP BY time(1m), "site"
fill(none)
```

In InfluxQL, verify timezone/offset and `fill()`, as fill choices change bucket and output row counts. Never compare a `fill(0)` query against one omitting empty buckets.

### 7.3 Flux

```flux
from(bucket: "telemetry")
  |> range(
      start: 2026-12-01T00:00:00Z,
      stop: 2026-12-01T01:00:00Z
  )
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> group(columns: ["site"])
  |> aggregateWindow(
      every: 1m,
      fn: mean,
      createEmpty: false
  )
```

Flux `range` is start-inclusive and stop-exclusive. The snippet above computes `mean`; if `sample_count` is also required, run a companion count aggregate or build a pipeline producing both while verifying group/window alignment. Never pit a mean-only query against a query computing both mean and count with different semantics and treat them as equivalent.

### 7.4 SQL for InfluxDB 3

```sql
SELECT
  date_bin(INTERVAL '1 minute', time) AS window_start,
  site,
  AVG(temperature_c) AS mean_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-01 00:00:00'
  AND time < TIMESTAMP '2026-12-01 01:00:00'
GROUP BY date_bin(INTERVAL '1 minute', time), site
ORDER BY window_start, site;
```

Verify default timezones and endpoint/client timestamp parsing. If SQL queries rely on Grafana macros, freeze the time range and inspect the rendered query after macro substitution; when benchmarking engines directly, avoid letting dashboard ranges drift across runs.

### 7.5 Compare Results First, Speed Second

Mandatory order:

1. Run each query once against the verified dataset.
2. Compare row count, group keys, bucket timestamps, counts, and aggregates against the oracle.
3. Refine queries until semantics match.
4. Save final query text and output checksums.
5. Re-run the correctness suite after every engine/schema change.
6. Only once passing, run latency/throughput benchmarks.

Never compare speeds of two queries differing in fill policy, time boundaries, precision, timezone, or output columns.

## 8. Designing Write Benchmarks

### 8.1 Keeping Inputs Identical

Every trial uses the exact same Line Protocol file/stream, ordering, batch boundaries, and writer count. When benchmarking batch size itself, batch boundaries change while total records, ordering, and payloads stay identical.

Document clearly:

- Total input lines.
- Accepted/rejected lines.
- Number of batches.
- Average/max bytes per batch.
- Client retry count.
- Write response latency.
- Time to queryability.
- Post-write data counts.

### 8.2 Durability Modes Must Match

InfluxDB 3 Core defaults to waiting for WAL flush before responding; write responses indicate data is ingested and queryable. `no_sync=true` can respond earlier at higher risk of data loss if the process crashes before WAL persistence.

Never benchmark one option with `no_sync=true` against another with default durability and present it as a fair write comparison. When studying durability trade-offs, create separate profiles and document exact semantics.

### 8.3 Partial Writes and Rejected Data

In InfluxDB 3 Core, `204 No Content` indicates the entire batch was ingested. `400 Bad Request` can indicate partial or full line rejection; the response body provides errors for rejected lines.

The harness must flag failed batches, parse error bodies, and tally accepted points. Never count a batch as fully successful merely because part of it ingested. Keep `accept_partial` consistent across trials.

### 8.4 Measuring Time to Queryability

Define endpoints explicitly:

- **Acknowledgment latency:** from sending request to receiving response.
- **Queryability latency:** from sending request until points appear in queries.
- **Durability latency:** time until data achieves the persistence/durability level configured and documented by the product.

Never collapse all three into one ambiguous "write latency." On InfluxDB 3 Core, default sync and `no_sync` carry different semantics; document exactly which instant is measured.
## 9. Designing Query Benchmarks

### 9.1 Storing the Query Suite

Assign each query a stable ID, e.g.:

| ID | Query class | Time range | Output |
|---|---|---|---|
| Q01 | Last value | 5 minutes | One value/device |
| Q02 | Aggregate by site | 1 hour | Per-minute mean/count |
| Q03 | Drill-down | 24 hours | Raw samples for one device |
| Q04 | Fleet overview | 7 days | Max/mean by site |
| Q05 | Metadata | Fixed | List of sites/firmware |

Store query text, parameters, expected output row counts, checksums, and correctness tolerances alongside the benchmark ID.

### 9.2 Fixing Query Result Sizes

A query returning 10 rows cannot be compared purely on latency against one returning 1 million rows. Record response bytes/rows and separate queries by class. When comparing two engines, identical queries must return identical row counts, columns, and precision.

### 9.3 Cache Strategies

Build at least two profiles:

- **Cold-cache:** dataset or working set is not yet cached; document exactly how cold state is established.
- **Warm-cache:** repeat the same queries until cache state stabilizes; measure after warm-up.

Do not assume restarting a service wipes all caches: OS page cache, object-store caches, or proxy caches may persist. Record cache-control procedures and confirm via metrics if available.

### 9.4 Query Plans and Optimization

When query plans differ across versions, save plans to explain discrepancies. Use the profiler for Flux, `EXPLAIN ANALYZE VERBOSE` for InfluxDB 3 SQL, and slow-query logs/query management for InfluxQL 1.x if enabled.

When measuring throughput, disable heavy profilers/debug logging during main trials unless measuring profiler overhead itself.

## 10. Warm-Ups, Repetitions, and Trial Ordering

### 10.1 Phases of a Trial

1. **Reset:** create a clean namespace/dataset or restore a verified snapshot.
2. **Load:** ingest the dataset according to profile.
3. **Correctness:** verify responses, counts, timestamps, and query oracle.
4. **Warm-up:** run brief queries/writes to warm connections/caches if required by profile.
5. **Ramp-up:** step up concurrency incrementally.
6. **Steady state:** hold load long enough for metrics to stabilize.
7. **Peak/soak:** execute bursts and sustained loads.
8. **Recovery:** drop load and measure queue/backlog drain and latency recovery.
9. **Export results:** save raw logs, manifest, metrics, and configurations.

Correctness must pass before capturing performance numbers used for comparison.

### 10.2 Repetitions and Interleaving Order

Run at least 3–5 trials per configuration under controlled conditions; run more if variance is high. Do not run all A trials followed by all B trials if the environment drifts over time. Alternate or randomize order, e.g., A-B-B-A or seed-based randomization.

Record background CPU, storage latency, and network during every trial. If a trial suffers an interfering backup or maintenance job, mark it invalid using pre-defined criteria rather than discarding unfavorable runs post-hoc.

### 10.3 Reporting Variance

Report median and p95/p99 for latency; report median throughput and spread across trials. Confidence intervals or bootstrapping help when trial counts allow and distributions are non-normal.

If throughput A = 100k points/s and B = 102k points/s with ±5% trial variance, evidence is insufficient to claim B is faster. Report both effect size and uncertainty.

### 10.4 Avoiding Coordinated Omission

Closed-loop load generators that wait for the previous request to finish before sending the next throttle offered load whenever the server slows down. This makes tail latency appear lower than reality under fixed-schedule arrivals.

Pick a load model matching the use case:

- Scheduled sensor writes: open-loop following sample emission schedules.
- User dashboards: may be closed-loop per session/refresh.
- API backends: simulate realistic arrival distributions and bursts.
- Alert evaluations: run on fixed periodic schedules.

Report offered load and achieved load together. If the generator cannot sustain the target rate, the trial does not represent the target load.
## 11. Benchmark Tools and Usage Scope

### 11.1 TSBS

Time Series Benchmark Suite (TSBS) is a Go toolkit for generating datasets and benchmarking writes/reads across time-series databases, including InfluxDB. Datasets and queries are generated deterministically via PRNG seeds; sharing seeds feeds identical inputs and queries across engines.

TSBS works well for baselines and comparisons across suite-defined workloads. However, current README notes indicate TSBS does not yet run concurrent inserts and queries. If mixed workloads are the goal, build a custom harness or use another tool capable of scheduling concurrent writes and queries.

Before running TSBS against InfluxDB 3 or a specific product, verify adapter/API compatibility for that exact version. Never assume a legacy InfluxDB adapter seamlessly handles every InfluxDB 3 endpoint.

### 11.2 Custom Harness

A minimal harness should include:

- Deterministic dataset generator using a pinned seed.
- Manifest and checksums.
- Loader tracking batch IDs, retry policies, and accepted/rejected accounting.
- Query runner logging query IDs, start/stop times, and outputs.
- Correctness verifier checking against an oracle.
- Load scheduler controlling arrival rate/concurrency.
- Metrics exporter recording p50/p95/p99, throughput, errors, and resources.
- Consolidated report linking versions/configs/environment.

Decouple loader, verifier, and benchmark runner so a measurement bug cannot alter validation data.

### 11.3 Client-Side vs. Server-Side Measurement

Clients measure end-to-end time including network, queues, server processing, and response transfer. Server metrics isolate CPU, I/O, memory, and queues. Use both to pinpoint bottlenecks.

Do not run the load generator on the same host as the database when measuring server capacity, unless production co-locates them. If co-located, record generator CPU/RAM so client bottlenecks are not mistaken for database bottlenecks.
## 12. Correctness Differences Across InfluxDB Generations

### 12.1 InfluxDB 1.x and 2.x: TSM

TSM stores points by measurement, tag set, and timestamp. Writing duplicate points with identical identity merges field sets; duplicate field values generally take the latest write per TSM duplicate-point rules.

Thus, verifiers must distinguish:

- Input line count.
- Unique point identity count.
- Post-merge field value count.
- Intentional duplicates in the dataset.

If benchmarks intentionally send duplicates, the oracle must model post-merge results rather than demanding the database preserve raw input line counts.

### 12.2 InfluxDB 3 Core

InfluxDB 3 Core accepts writes via WAL into the query path and Parquet persistence. Duplicate point identity still uses table, tag set, and timestamp; if two writes assign different values to the same field key, there is no guarantee the last write wins by send order.

Therefore, benchmark datasets should avoid unintended conflicting duplicates. If testing duplicate semantics, isolate them in dedicated test cases and verify against exact product documentation.

### 12.3 Partial Writes and Type Conflicts

InfluxDB 3 Core can reject points due to schema/type conflicts while ingesting valid lines from the same batch when partial writes are enabled. Correctness verifiers must count accepted/rejected points separately and inspect error responses.

Never compare throughput of an engine that rejected 2% of data against one that ingested 100% without reporting rejection rates. Compute throughput strictly over valid accepted points.

### 12.4 Timestamp Precision

InfluxDB 3 Core supports auto-detecting timestamp magnitude on certain write APIs; v1/v2 compatibility endpoints require explicit precision per API. For repeatable benchmarks, always specify precision explicitly and verify timestamp round-tripping even when auto-detection is supported.

Never mix nanoseconds with milliseconds or seconds without conversion. Magnitude errors yield empty query ranges or misplace points in time.

## 13. End-to-End Repeatable Benchmark Example

Suppose we benchmark a sensor workload:

- 1,000 devices.
- Each device emits one point every 10 seconds.
- 7-day dataset duration.
- 60,480,000 expected points.
- Fields: `temperature_c`, `humidity_pct`, `battery_mv`.
- Tags: `site`, `device_id`, `firmware`.
- UTC nanosecond timestamps.
- Fixed seed `20261207`.

### 13.1 Dataset Generation Phase

1. Lock generator version and seed.
2. Generate Line Protocol from the manifest.
3. Canonicalize tag ordering and timestamp formatting.
4. Compute SHA-256 checksums for every file.
5. Compute expected counts by measurement, site, device, and time window.
6. Save the query suite and expected aggregates.

### 13.2 Write Phase

- Create a dedicated database/bucket per trial.
- Pin InfluxDB build and client version.
- Ingest in identical input order with identical timestamp precision.
- Keep batch/durability profiles matched across A/B.
- Log status codes and error bodies for every batch.
- Record accepted/rejected points and write latencies.

### 13.3 Correctness Phase

Query back:

- Total count.
- Counts by device/site.
- Min/max timestamps.
- Per-minute counts.
- Min/max/mean temperature per window.
- Field types and missing/null behavior.

Compare against the independent oracle. If counts or aggregates fail, mark the trial failed and exclude its latencies from comparisons.

### 13.4 Performance Phase

Once correctness passes:

- Warm up queries and connections.
- Execute 3–5 trials.
- Measure write throughput and p50/p95/p99.
- Run query suite at concurrency 1, 4, 8, 16.
- Run mixed workload following defined ingest and query schedules.
- Run soak test.
- Record CPU, RAM, disk, network, queues, and caches.
- Measure post-peak recovery duration.

### 13.5 Sample Results Table

| Metric | Trial A | Trial B | Notes |
|---|---|---|---|
| Accepted points | 60,480,000 | 60,480,000 | Must match |
| Rejected points | 0 | 0 | If different, correctness fails |
| Write throughput | 18,200 points/s | 20,100 points/s | Compare only when accepted counts match |
| Write p95 | 180 ms | 165 ms | Same batch/durability profile |
| Query p95 | 820 ms | 760 ms | Same query suite and output |
| Query p99 | 2.4 s | 2.1 s | Same concurrency |
| Correctness | PASS | PASS | Oracle verified |
| CPU peak | 72% | 78% | Same host class |
| Memory peak | 11 GB | 12 GB | Same memory limit |

Numbers in the table illustrate reporting format only, not real benchmarks or InfluxDB performance guarantees.

## 14. Trial Disqualification Criteria

Define criteria before running. For example, exclude a trial from primary comparisons if:

- Dataset checksums mismatch the manifest.
- Server/client version or config deviates from plan.
- Accepted point count falls short of expected count.
- Correctness oracle fails.
- Load generator fails to sustain target offered load.
- Unplanned backups, antivirus scans, or background jobs interfere.
- Load generator CPU/network saturates.
- Unexpected server restart, OOM, or abnormal compaction backlog occurs.
- Cache state violates the defined cold/warm profile.
- Missing logs/metrics prevent verification.

Never discard a trial merely because results look slow or contradict a hypothesis. Retain raw results alongside disqualification reasons for auditing.

## 15. Reporting Results

A benchmark report should include:

1. Question and hypothesis.
2. InfluxDB product/version/build.
3. Hardware, storage, network, and OS.
4. Client/generator version, seed, and manifest checksum.
5. Schema, cardinality, timestamp precision, and dataset size.
6. Query suite, query language, and expected output.
7. Write durability/partial-write settings.
8. Batch size, writer count, and arrival model.
9. Query concurrency, time range, and cache profile.
10. Correctness results: accepted/rejected, counts, timestamps, aggregates, and tolerances.
11. Throughput, p50/p95/p99, error rate, and freshness.
12. CPU/RAM/disk/network/queue/cache metrics.
13. Trial count, median, spread, and confidence intervals if applicable.
14. Invalid trials and reasons.
15. Applicability limits of findings and next experiments.

Conclusions must state explicitly which configuration was faster, by how much, on which workload, whether correctness passed, and what scope the results cover. Never claim "engine X is faster" from a single query or single trial.

## 16. Correctness and Benchmark Checklist

- [ ] Benchmark question and pass/fail criteria written clearly.
- [ ] Generator version, commit, and seed pinned.
- [ ] Dataset manifest and checksums archived.
- [ ] Schema, cardinality, field types, and timestamp precision match.
- [ ] Query suite and parameters fixed.
- [ ] Hardware, storage, network, and software versions recorded.
- [ ] Cache profiles and reset procedures defined.
- [ ] Background jobs controlled or intentionally modeled.
- [ ] Input line counts and expected point identities calculated.
- [ ] Write responses, accepted/rejected counts, and retries logged.
- [ ] Total counts and counts per device/site/time window verified.
- [ ] Timestamps, timezones, precision, and boundaries checked.
- [ ] Field types, missing/null handling, and duplicate semantics checked.
- [ ] Aggregate queries match independent oracle within defined tolerances.
- [ ] InfluxQL/Flux/SQL share identical semantics before comparing speed.
- [ ] Durability modes and partial-write policies match across trials.
- [ ] Warm-up, ramp-up, steady-state, soak, and recovery defined.
- [ ] Cold-cache and warm-cache reported separately.
- [ ] Offered load and achieved load recorded together.
- [ ] At least 3–5 trials executed or alternate trial count justified.
- [ ] A/B run order alternated or randomized.
- [ ] Medians, p95/p99, and spread reported.
- [ ] Invalid trials retained with disqualification reasons.
- [ ] Speed compared only after correctness gate PASSES.

## 17. Conclusion

Trustworthy InfluxDB benchmarking starts with inputs and correctness, not a stopwatch. Pin generators, seeds, manifests, schemas, query suites, and environments; verify accepted point counts, timestamps, field types, duplicate policies, time boundaries, and aggregate outputs against an independent oracle. Only when outputs are verified correct should you measure throughput, latency percentiles, concurrency, and resource usage.

TSM 1.x/2.x and InfluxDB 3 Core differ in duplicate-point handling, write acknowledgment, partial writes, and timestamp precision. Hold these semantics fixed across comparisons. Use TSBS for workloads it supports, and supplement with a custom harness when mixed writes/queries are needed. Repeat multiple trials, alternate A/B order, report cache state and variance, and treat a change as faster only when it executes the exact same work, produces accurate results, and satisfies chosen durability/SLOs.

### Official Documentation and Tools

- [Time Series Benchmark Suite (TSBS)](https://github.com/timescale/tsbs).
- [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).
- [InfluxDB 3 Core — Troubleshoot rejected writes](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/).
- [InfluxDB 3 Core — Write Line Protocol API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).
- [InfluxDB 3 Core — Write data and timestamp precision](https://docs.influxdata.com/influxdb3/core/write-data/).
- [InfluxDB 3 Core — Durability and ingest internals](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/).
- [InfluxDB 3 Core — SQL query basics](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/).
- [InfluxDB OSS 2.x — Duplicate points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB OSS 2.x — Storage engine internals](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/).
- [InfluxDB OSS 2.x — Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/).
- [InfluxDB OSS 1.x — Line Protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
