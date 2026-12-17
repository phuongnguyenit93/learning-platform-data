# Testing Write Load, Concurrent Queries, and Resource Limits

> **Chapter:** System Testing  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Designing and executing controlled benchmarks for InfluxDB: measuring write throughput, query latency under concurrent clients, mixed-workload resilience, and system behavior when hitting CPU, RAM, I/O, connection, or concurrency limits. Distinguishes InfluxDB 1.x/2.x using TSM from InfluxDB 3 Core/Enterprise.

## 1. Objectives and Test Boundaries

Load testing answers concrete operational questions:

- How many points per second can the system ingest over a sustained period?
- As writer count increases, does throughput keep scaling or saturate?
- Do dashboard queries maintain target latency while ingest is running?
- How many concurrent queries can run before queueing, timeouts, or errors appear?
- At what load level do CPU, RAM, disk, network, or object storage become the bottleneck?
- When resource limits are below machine capacity, how does InfluxDB queue, apply backpressure, or reject requests?
- After a burst, do compaction/WAL backlogs return to baseline within an acceptable time?

A good benchmark mirrors real workloads and is repeatable. Results are meaningful only when version, edition, storage engine, configuration, hardware, dataset, client concurrency, and test duration are documented.

Never use a single `points/second` number to declare a system fast enough. High throughput accompanied by rising p99 latency, error rates, or ever-growing backlogs still indicates the system may fail SLAs. A system with lower peak throughput yet steady latency, healthy headroom, and rapid recovery may fit production workloads far better.

## 2. Metrics to Measure

### 2.1. Write-Side Metrics

| Metric | How to Measure | Meaning |
| --- | --- | --- |
| Accepted points/s | Valid points acknowledged by server / elapsed time | Actual write throughput |
| Bytes/s | Line protocol bytes sent or accepted / second | Bandwidth and payload cost |
| Write latency p50/p95/p99 | Percentiles from client request send to response receipt | Typical and tail latency |
| Request rate | HTTP write requests / second | Distinguishes many small requests from large batches |
| Error/retry rate | Failed or retried requests / total requests | Stability under rising load |
| WAL/cache/backlog | Data awaiting flush, snapshot, or compaction | Persistence capacity over time |

Count acknowledged points using valid lines in batches with successful responses. Never count timed-out requests as successes merely because the client sent the body. When clients retry, account for duplicate sends and identical timestamps to avoid miscounting.

### 2.2. Query-Side Metrics

- Query throughput: successful queries completed per second.
- Query latency p50/p95/p99: time from query submission until the full response is read.
- Concurrent in-flight queries: queries executing simultaneously.
- Queue wait/admission delay: slot wait time if the server caps concurrency.
- Result rows/bytes: output size; a 10-row query is not comparable to a multi-million-row scan.
- Timeouts, cancellations, rejected queries, and HTTP statuses.

Separate server processing time from client-observed latency. Client latency includes DNS, TCP/TLS, proxies, serialization, network, and reading the full response.

### 2.3. Resource Metrics

| Group | Metrics to Monitor |
| --- | --- |
| CPU | Total CPU, per-core/thread CPU, `iowait`, cgroup throttling |
| Memory | RSS, heap, query memory pool, page cache, swap, OOM |
| Disk | Read/write IOPS, throughput, latency, queue depth, free space, inodes |
| Network | Bytes/s, packets/s, retransmits, connection count, NIC saturation |
| Storage backend | Object-store request latency, errors, throttling, retries, connection pools |
| Engine | WAL size/count, caches, compaction queue/active/failed, snapshots, file count |
| Container/orchestrator | CPU/memory limits, restarts, throttling, `OOMKilled`, pod/node pressure |

Always capture resource usage on both InfluxDB and the load generator. If the client exhausts CPU or network before the server, the benchmark will under-report database capacity.

## 3. Defining the Workload to Simulate

### 3.1. Representative Data Model

Example server-metrics workload:

~~~text
cpu,host=server-001,region=ap-southeast-1 usage_user=12.5,usage_system=4.1 1735689600000000000
memory,host=server-001,region=ap-southeast-1 used_percent=71.2,available_bytes=4294967296i 1735689600000000000
disk,host=server-001,device=sda used_percent=63.4 1735689600000000000
~~~

Dataset design should reflect:

- Host/device/sensor counts matching production.
- Number of measurements/tables and fields per point.
- Emission cadence for each metric type.
- Tag cardinality and tag value distributions.
- Steadily advancing timestamps, plus late arrivals if present in production.
- Average line protocol size and batch distribution.
- Retained time span, hot/cold query ratio, and retention period.

Do not generate random tags on every point in standard workloads. Extreme cardinality is a separate stress scenario; keep it separate so schema/cardinality effects are not confused with baseline write throughput.

### 3.2. Generating Repeatable Data

- Use a fixed random seed for data generators.
- Reuse identical datasets, tag distributions, and query mixes across runs.
- Use unique timestamps when measuring new-point ingestion. Resending identical measurement, tag set, and timestamp may overwrite or merge fields on existing points, preventing physical point counts from growing as intended.
- Isolate benchmarks into dedicated databases/buckets.
- Record expected point counts, submitted lines, successful requests, and read-back records.
- Pre-generate queries or exclude query-generation cost from database timing.

InfluxData's `influxdb-comparisons` is a reference suite for dataset generation, bulk loading, query generation, and query benchmarking. It uses seeds for reproducible data/queries and varies worker parallelism. As a tool with its own development history, pin its version/commit, verify API adapters, and validate outputs before comparing current products.

### 3.3. Cardinality Is a Separate Test Variable

| Profile | Example | Purpose |
| --- | --- | --- |
| Low cardinality | 100 hosts, 3 regions, 5 services | Baseline |
| Expected cardinality | Host, device, and service counts near production | Capacity planning |
| High cardinality | Near-unique tag IDs per sensor/request | Schema risk evaluation |

Hold point count, batch size, and writer concurrency constant when comparing profiles. Changing cardinality, point rate, and writer count together makes it impossible to isolate what caused degradation.

## 4. Essential Test Types

| Test Type | Primary Load | Question to Answer |
| --- | --- | --- |
| Write-only | Writers ingesting line protocol | What is maximum sustained ingest throughput? |
| Read-only | Queries at rising concurrency | How do query latency and throughput scale? |
| Mixed workload | Concurrent writers and readers | Does ingest degrade dashboard latency? |
| Burst | Rapid short-term load spike | How do queues/backpressure react and recover? |
| Soak | Steady load over several hours | Are there memory leaks, growing backlogs, disk bloat, or latency drift? |
| Resource constrained | Capped CPU/RAM/I/O | Does the system degrade gracefully or fail abruptly? |
| Recovery | Stop load and observe | Do WAL/compaction/query queues return to baseline? |

Never substitute a few-second run for a soak test. Warm caches and empty buffers make short runs look artificially stronger than long-term sustained operation.

## 5. Test Matrix and Ramp-Up

### 5.1. Scaling Writer Concurrency

Run sequentially at 1, 2, 4, 8, and 16 writers; if headroom remains, continue doubling. Keep batch size, dataset profile, and run duration fixed across steps.

Watch:

- Does throughput scale roughly linearly with writers?
- Where does throughput flatten?
- Where do p95/p99 write latencies spike?
- Do 429, 413, 5xx, timeouts, or retry storms appear?
- Which hits its ceiling first: CPU, disk I/O, network, or object store?

### 5.2. Scaling Query Concurrency

Run sequentially at 1, 2, 4, 8, 16, and 32 query clients with the same query mix and dataset. Track running queries, queued queries, and rejected queries separately.

Do not equate client count with concurrent queries: one client may send queries sequentially or issue multiple requests in parallel. Benchmark tools must control true concurrency.

### 5.3. Mixed Workloads

Once write-only and read-only baselines are known, test combinations:

- 70% of measured ingest capacity + 30% query workload.
- 50% ingest + 50% queries.
- Forecasted peak ingest alongside steady dashboard queries.

These ratios are illustrative starting points, not universal standards. Replace them with your application's forecasted mix and actual SLOs.

### 5.4. Ramp-Up and Measurement Windows

Reference schedule:

1. Warm up 2–5 minutes to stabilize clients, connection pools, and caches.
2. Step up concurrency gradually, holding each plateau 5–10 minutes.
3. Measure steady state for 10–15 minutes at target load.
4. Repeat each configuration at least three times.
5. Run 1–4+ hour soak tests when evaluating backlogs, retention, or compaction.
6. After stopping load, measure recovery time back to baseline.

These durations are planning guidelines, not InfluxDB limits. Extend windows if workloads have longer flush/compaction cycles or peak-hour windows.

## 6. Environment Setup and Fair Comparisons

Before benchmarking, record:

- Full InfluxDB version, OSS/Core/Enterprise edition, and storage engine.
- CPU, RAM, disk type, filesystem, IOPS/throughput, NIC, and OS.
- Docker/Kubernetes CPU/memory requests/limits, storage class, and node placement.
- Object-store provider, region, bucket, endpoint, quotas, and network path if using remote storage.
- WAL, compaction, query concurrency, memory pool, thread pool, and cache configurations.
- Client host, worker count, SDK version, batch size, retry/backoff, and TLS/proxies.
- Dataset size, point count, cardinality, time span, seed, and retention.

Hold hardware, dataset, storage backend, TLS, compression, query semantics, and client resources constant when comparing configurations. Changing multiple variables simultaneously hides which change drove the difference.

Isolate benchmarks from production. Use dedicated databases/buckets, tokens, hosts, and quotas. Define load caps and stop criteria beforehand; never fill production disks or object stores to find breaking points.

## 7. Benchmark Tools and Selection

### 7.1. InfluxDB 1.x: `inch` and `influxdb-comparisons`

InfluxDB 1.x provides `inch` to exercise performance by varying batch sizes, tag values, and concurrent write streams to see how ingest scales with cardinality and parallelism.

`influxdb-comparisons` supplies data generators, bulk loaders, query generators, and query benchmarkers. For the InfluxDB adapter, install the required binaries per repository docs and inspect `--help` before running:

~~~bash
go install github.com/influxdata/influxdb-comparisons/cmd/bulk_data_gen@latest
go install github.com/influxdata/influxdb-comparisons/cmd/bulk_load_influx@latest
go install github.com/influxdata/influxdb-comparisons/cmd/bulk_query_gen@latest
go install github.com/influxdata/influxdb-comparisons/cmd/query_benchmarker_influxdb@latest
~~~

Example pipeline described in the repository:

~~~bash
bulk_data_gen | bulk_load_influx -urls http://localhost:8086
bulk_query_gen -query-type "1-host-1-hr" \
  | query_benchmarker_influxdb -urls http://localhost:8086
~~~

These commands illustrate wiring generators to loaders/benchmarkers. Verify flags, dataset formats, authentication, and API compatibility for your pinned tool version; never run bulk loads against databases holding data you need to keep.

### 7.2. InfluxDB 2.x

You can use `influxdb-comparisons` where adapters match your server/client, or use client SDKs/Telegraf to generate realistic workloads. InfluxDB 2.x exposes `GET /metrics` in Prometheus exposition format; use it to monitor resources and workloads during runs.

Track Flux query concurrency, queueing, and memory alongside workloads. Do not compare Flux queries against InfluxQL compatibility queries as if they shared the same execution path.

### 7.3. InfluxDB 3 Core and Enterprise

Use load generators targeting `/api/v3/write_lp`, compatible client SDKs, or verified internal tooling. Query SQL via `/api/v3/query_sql`; if workloads use InfluxQL, target its endpoint and state the language explicitly.

Monitor per-thread CPU, memory pools, disk I/O, object-store latency, and query concurrency. InfluxDB 3 enforces dedicated thread and query limits; Enterprise also depends on licensed core counts and node mode settings.

### 7.4. Telegraf in Benchmarks

Telegraf fits when measuring the entire collection pipeline: input plugin → processor/aggregator → output plugin → InfluxDB. However, when measuring the database alone, Telegraf can become a client-side bottleneck. In that case, measure generator throughput and direct HTTP/SDK benchmarks separately, then add end-to-end Telegraf runs.

## 8. Testing Write Throughput via HTTP API

First create a test database/bucket, a least-privilege token, and a line protocol file with unique timestamps. Send batches using `--data-binary` to preserve newlines.

### 8.1. InfluxDB 1.x

~~~bash
curl --request POST \
  "http://localhost:8086/write?db=loadtest&precision=ns" \
  --header "Content-Type: text/plain" \
  --data-binary @batch.lp
~~~

### 8.2. InfluxDB 2.x

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=$INFLUX_ORG&bucket=$INFLUX_BUCKET&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
~~~

### 8.3. InfluxDB 3 Core/Enterprise

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=loadtest&precision=ns" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
~~~

Endpoint, port, database/bucket, and auth must match the version. These commands show a single request; to measure concurrency, load generators must dispatch many batches with fresh timestamps, control worker counts, and record per-request latencies.

InfluxDB 1.x write docs suggest batches of around 5,000–10,000 points. Treat that as a starting point for v1 benchmarks, not a universal optimal batch size. For v2/v3, sweep batch sizes against real payloads and request-size limits.

### 8.4. Batch Size Matrix

| Batch | Purpose |
| ---: | --- |
| 100 points | Small-request overhead |
| 500 points | Small batch |
| 1,000 points | Medium batch |
| 5,000 points | Large batch |
| 10,000 points | Evaluating large-batch efficiency |

Hold total point count and writer concurrency constant across batch comparisons. Larger batches reduce HTTP overhead while increasing per-request memory, per-request latency, and risk of hitting request-size limits.

## 9. Designing Query Workloads

A query benchmark suite should include patterns representative of real dashboards and analytics:

| Query Type | Business Example | Most-Impacted Resources |
| --- | --- | --- |
| Last value | Latest reading of one sensor/host | Index/cache and read latency |
| Narrow time range | 5–15 minutes for one host | Time and tag filtering |
| Dashboard aggregate | Per-minute mean/max across many hosts | Scan, group/aggregate, and CPU |
| Wide time range | 7–30 days by region/service | I/O, memory, and historical files |
| High-cardinality filter | Selecting a few IDs from a large tag set | Index/filter selectivity |
| Large result | Returning many series/rows | Serialization, network, and client memory |
| Concurrent dashboard | Many similar queries running in parallel | Query slots, queues, and cache contention |

Never test solely with one `SELECT *` over the whole database. Mix light, aggregate, and heavy queries in production-like proportions.

### 9.1. Query Examples by Generation

InfluxDB 1.x InfluxQL:

~~~sql
SELECT mean(usage_user)
FROM cpu
WHERE time > now() - 15m
GROUP BY time(1m), host
~~~

InfluxDB 2.x Flux:

~~~flux
from(bucket: "loadtest")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_user")
  |> aggregateWindow(every: 1m, fn: mean)
~~~

InfluxDB 3 SQL:

~~~sql
SELECT host, AVG(usage_user)
FROM cpu
WHERE time >= now() - INTERVAL '15 minutes'
GROUP BY host
~~~

These are simple starter profiles. Adapt tables/measurements, fields, time columns, and grouping semantics to your real schema. Keep time ranges, filters, and result sizes equivalent when comparing versions or configs.

### 9.2. Verifying Result Correctness

A benchmark is valid only if queries return accurate data. Save expected row counts/aggregates for a small subset; sample outputs from each profile and compare across runs. Broken queries caused by mismatched field names, timestamp precisions, or filters can run fast while doing completely different work.

## 10. Concurrency and Resource Limits by Version

Never assume all InfluxDB generations enforce the same limits. Record the effective runtime configuration, not only values written in config files.

### 10.1. InfluxDB 1.x

Under `[coordinator]`:

- `max-concurrent-queries` defaults to `0` (unlimited).
- `query-timeout` defaults to `0s` (no timeout).
- `write-timeout` defaults to `10s`.

Under `[data]`, `max-concurrent-compactions` defaults to `0`, letting the engine use roughly 50% of CPU cores at runtime for full/level compactions. This setting does not govern cache snapshots.

During benchmarks, unbounded query concurrency lets load generators spawn too many queries and exhaust RAM/CPU. Set bounds aligned with SLOs and observe queues/timeouts; never equate `0` with safe.

### 10.2. InfluxDB 2.x

| Option | Meaning | Default |
| --- | --- | --- |
| `query-concurrency` | Maximum Flux queries allowed to execute concurrently | `0` (unlimited) |
| `query-queue-size` | Maximum queued queries before rejecting new requests | `0` (unlimited) |
| `query-memory-bytes` | Memory budget per query | Config dependent |
| `query-max-memory-bytes` | Total query memory limit per controller | Config dependent |
| `query-timeout` | Maximum query execution duration | `0s` (unlimited) |

Options can be set via `influxd` flags, environment variables, or config files. Verify the active settings on your running v2 instance before benchmarking. InfluxDB 2.x also exposes `/metrics` to monitor the query controller and storage workload.

### 10.3. InfluxDB 3 Core

Relevant options:

- `--max-concurrent-queries`: caps concurrent executing queries; excess queries wait for slots.
- `--num-io-threads`: thread pool serving HTTP requests, line protocol parsing, and I/O.
- `--num-datafusion-threads`: thread pool handling queries, aggregations, and snapshots.
- `--exec-mem-pool-size`: memory pool for query/data operations; current default is 20% of RAM.
- `--wal-flush-interval`: affects write latency and throughput; defaults to `1s`.
- `--max-http-request-size`: caps HTTP request size; current default is 10 MB.

Starting in InfluxDB 3.12, `--max-concurrent-queries` has a finite default `max(50, 4 × P)`, where `P` is effective query parallelism. Excess queries are queued instead of always running immediately. Setting an explicit value too low can serialize workloads and trigger startup warnings.

Do not shrink thread counts or memory pools just to make a test pass artificially; mirror the CPU/RAM constraints of your target deployment. Vary one parameter at a time and measure both queries and snapshots/ingest, because DataFusion threads also handle snapshots and Parquet operations.

### 10.4. InfluxDB 3 Enterprise

Enterprise concurrency limits and thread allocations depend on licensed core count, storage engine, and node mode. With the upgraded storage engine, thread defaults differ from the Parquet engine; do not copy Parquet engine thread tuning blindly to an upgraded cluster without testing.

Enterprise provides a runtime API to read/update/reset query concurrency limits at `/api/v3/configure/query_concurrency_limit` via `GET`/`PUT`/`DELETE`. On `PUT`, the value must be a positive integer; `0` is invalid and values below 16 require `force=true`. Use this endpoint only in controlled benchmark environments with properly scoped tokens; record values before and after tests, and issue `DELETE` afterward to reset to startup config if modified.

### 10.5. Distinguishing Configured Limits from Hardware Exhaustion

When hitting a query concurrency cap, queries queue even while CPU sits idle. When CPU/RAM/I/O saturate, latencies climb before concurrency caps trigger. When clients or proxies limit connections, the server may still have spare capacity. Check all of:

1. Configured limits.
2. Active and queued request counts.
3. CPU/RAM/disk/network/object store utilization.
4. Client-side concurrency and connection pools.
5. HTTP responses, retries, and timeouts.

## 11. Observing Resources During Execution

### 11.1. Linux Host

~~~bash
top -H
free -h
iostat -xz 1
vmstat 1
pidstat -dur 1
~~~

Inspect CPU per thread to catch single-thread bottlenecks while other cores sit idle. Use `iostat` to separate high disk throughput from high disk latency. Check swap/OOM and cgroup limits if running inside containers.

### 11.2. Docker and Kubernetes

~~~bash
docker stats influxdb
docker inspect influxdb --format '{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}}'
~~~

~~~bash
kubectl top pod -n telemetry
kubectl top node
kubectl describe pod influxdb-0 -n telemetry
~~~

Record CPU throttling, memory limits, `OOMKilled`, pod restarts, node pressure, and PVC latency. `kubectl top` gives point-in-time snapshots; use Prometheus/container metrics for fine-grained time series.

### 11.3. InfluxDB 1.x

When `_internal` monitoring is enabled, track write points/s and engine stats. Example write-rate query:

~~~sql
SELECT derivative(pointReq, 1s)
FROM "write"
WHERE time > now() - 5m
~~~

Cross-check against client request rates, write latencies, and logs. Do not rely solely on one internal metric if the monitor service is disabled or `_internal` retention is short.

### 11.4. InfluxDB 2.x

`GET /metrics` exposes Prometheus format. Collect snapshots before, during, and after runs; inspect deltas for counters, queues, memory, and storage metrics. When query concurrency or queues are active, record running, waiting, and rejected query counts.

~~~bash
curl -sS http://localhost:8086/metrics > metrics-before.txt
# Run the benchmark workload
curl -sS http://localhost:8086/metrics > metrics-after.txt
~~~

In production benchmarks, have Prometheus scrape continuously instead of taking just two snapshots; the two files above merely illustrate snapshot comparisons.

### 11.5. InfluxDB 3 Core/Enterprise

Monitor:

- Per-thread/process CPU, RSS, query execution memory pool, and swap.
- Write points/s, query latency, and object-store latency if using cloud storage.
- WAL flush/snapshots, file/cache behavior, and backlogs.
- Query concurrency and queue admission per version.

On Enterprise, system tables such as `system.threads` help inspect CPU/threads per node. Use SQL/APIs matching your edition and token permissions; do not assume identical system tables across Core and Enterprise.

## 12. Identifying Saturation Points and Bottlenecks

| Observation | Likely Bottleneck | Verification Step |
| --- | --- | --- |
| Throughput flat, CPU near 100% | CPU parsing, queries, or compaction | Per-thread CPU; reduce one workload component |
| Throughput flat, high disk `await` | Storage I/O | IOPS, latency, queue depth, filesystem |
| Write latency climbs, WAL/backlog grows | Slow flush/snapshot/compaction | WAL metrics/logs and storage path/provider |
| Query p99 spikes, memory pool at limit | Query memory or overly broad queries | Shrink time range/results; inspect query plans and memory |
| CPU idle yet queries wait | Query concurrency cap/queue | Effective config, in-flight queries, queue wait |
| Server idle yet clients time out | Client, proxy, network, or connection pool | Measure per-hop latency and client CPU |
| Cloud object-store latency rises | Provider/network/connection limits | Request latency, 429/5xx, retries, and quotas |
| Errors rise with larger batches | Request-size limit, memory, or timeouts | Payload bytes, HTTP 413, request timeouts |
| Errors rise with more writers | Write queue, rate limit, or storage saturation | Response codes, retries/backoff, WAL flush |

Saturation typically shows up as flat throughput alongside rising latency, errors, and backlogs. You do not need to drive a machine to a crash to find saturation.

## 13. Controlled Resource-Limit Evaluation

Run dedicated sweeps:

1. **CPU limits:** cap CPU at target quota while holding RAM/storage fixed; measure throughput, p99, and throttling.
2. **Memory limits:** set container/VM RAM limits; monitor query memory, page cache, swap, and OOM. Never trigger intentional OOMs in shared environments.
3. **Disk throughput:** use volumes matching production IOPS/throughput; avoid destructive I/O loads on shared hardware.
4. **Network:** apply bandwidth/latency caps in an isolated network namespace or test lab; never alter production QoS.
5. **Object-store quotas/concurrency:** use dedicated test buckets and quotas; monitor throttling/retries.
6. **Query concurrency:** step up toward the cap; measure queue waits and rejected queries.
7. **Write request/batch sizes:** sweep batch sizes or writer counts one run at a time to locate the sweet spot.

Resource limits must be enforced via containers/cgroups, VMs, or controlled test infrastructure. Never run commands that fill filesystems, trigger OOMs, or saturate NICs on hosts serving production.

## 14. Pass Criteria and Stop Guardrails

### 14.1. Define Pass Criteria Upfront

A profile passes only when all hold simultaneously:

- Sustained throughput meets or exceeds projected demand.
- p95/p99 write/query latencies stay within agreed SLOs.
- Error/retry rates stay within acceptable thresholds.
- Zero data loss; query validation and point counts match.
- CPU/RAM/disk/network retain adequate headroom.
- WAL/compaction/object-store backlogs do not grow unbounded and can recover.
- Zero OOMs, crashes, restart loops, or corruption.

No single CPU, RAM, or p99 threshold fits every system. Base SLOs on your application, hardware, retention, data model, and operational goals.

### 14.2. Stop Guardrails

Agree on abort conditions before running, such as:

- Free disk drops below reserve or PVC approaches quota.
- Memory crosses safety thresholds or starts swapping/OOMing.
- Error/timeout rates exceed thresholds over consecutive windows.
- p99 latency breaches SLO for a sustained interval.
- Object store reports throttling/quotas or costs exceed budget.
- InfluxDB restarts, crashes, loses readiness, or WAL/compaction backlogs grow uncontrollably.

When hitting a guardrail, throttle or stop load generators first, watch the system recover, archive logs/metrics, and then investigate. Never restart the database immediately before capturing evidence.

## 15. Preliminary Capacity Calculations

### 15.1. Computing Ingest Rate from Sources

Example:

- 2,000 hosts.
- Each host emits 6 measurements every 10 seconds.
- Each measurement corresponds to one point.

Points per second:

~~~text
points_per_second = hosts × measurements_per_interval / interval_seconds
                  = 2000 × 6 / 10
                  = 1200 points/s
~~~

If each host emits 20 measurements per second, then 2,000 × 20 = 40,000 points/s. That is average load. Factor in peak multipliers, retry bursts, late data, schema/cardinality, and host/device growth.

### 15.2. Estimating Storage Capacity

~~~text
daily_ingested_bytes = accepted_bytes_per_second × 86400
estimated_retained_bytes = daily_ingested_bytes × retention_days
~~~

Do not equate raw line protocol size with final disk usage. Compression, indexing, TSM/Parquet layout, WAL, compaction, and metadata alter storage ratios substantially. Measure disk/object-store growth on a representative dataset after the engine stabilizes and compacts, then use that observed ratio for capacity planning.

### 15.3. Estimating Concurrency

~~~text
in_flight_requests ≈ arrival_rate_per_second × average_response_time_seconds
~~~

For example, 200 requests/s at 0.1 s average response time requires roughly 20 in-flight requests at steady state. This is an approximation; tail latency, queueing, batch sizes, and request mix still require direct measurement.

## 16. Lab: Benchmarking Write Load and Concurrent Queries

This lab uses a dedicated test InfluxDB instance, isolated database/bucket, and synthetic dataset. Never run on production.

### Step 1 — Record Baseline

Document version/edition, engine, CPU/RAM, disk/object store, concurrency configs, and resource limits. Capture initial metrics.

### Step 2 — Generate Dataset

Create line protocol with `cpu`, `memory`, and `disk` measurements; `host` and `region` tags; numeric fields; and unique timestamps. Use a fixed seed and record point count, bytes, and cardinality.

### Step 3 — Run Write-Only

Run one writer with 1,000-point batches through warm-up and measurement windows. Repeat with 2, 4, and 8 writers holding batch size and dataset profile constant. Record throughput, p50/p95/p99, errors, CPU, RAM, and I/O.

### Step 4 — Run Query-Only

Run narrow host/time-range queries, per-minute aggregate queries, and multi-host queries. Step concurrency across 1, 2, 4, 8, and 16; record latency, queueing, and errors.

### Step 5 — Run Mixed Workload

Run writers at a measured steady rate alongside dashboard queries. Compare p95/p99 and throughput against the write-only and read-only baselines.

### Step 6 — Probe Limits

In the test environment, apply a resource limit or query concurrency cap lower than baseline. Re-run the workload and record how the system queues, throttles, times out, or rejects requests.

### Step 7 — Verify Recovery

Stop the load generator, monitor WAL/compaction/query queues and disk/object-store activity. Run data verification queries and record how long backlogs take to return to baseline.

### Step 8 — Repeat and Report

Repeat each profile at least three times. Report configs, datasets, seeds, concurrency, batch sizes, durations, throughput, p50/p95/p99, errors, peak resource usage, backlogs, and bottleneck conclusions.

## 17. Benchmark Report Template

| Field | Details to Record |
| --- | --- |
| Run ID | Unique run identifier |
| InfluxDB version/edition | e.g., OSS 2.x, Core 3.x, Enterprise 3.x |
| Storage engine | TSM, Parquet engine, or upgraded storage engine |
| Hardware | CPU, RAM, disk, network |
| Storage backend | Local filesystem, PVC, S3/GCS/Azure |
| Dataset | Point count, bytes, cardinality, time span, seed |
| Workload | Write-only, read-only, mixed, burst, soak |
| Client | Tool/SDK version, host count, writer/query concurrency |
| Batch size | Points/request and bytes/request |
| Resource limits | CPU, memory, query cap, queue, thread pools |
| Throughput | Points/s, bytes/s, queries/s |
| Latency | p50, p95, p99, and timeouts |
| Errors | HTTP statuses, retries, rejected requests |
| Resource peak | CPU, RSS, I/O, network, object-store latency |
| Recovery | Time for backlogs/queues to return to baseline |
| Conclusion | SLO met/missed, bottleneck, next actions |

## 18. Pre-Publication Checklist

- [ ] Tests ran on authorized isolated environments with no out-of-scope load.
- [ ] Recorded version, edition, engine, hardware, and storage backend.
- [ ] Dataset, seed, point count, cardinality, and time range fixed.
- [ ] Timestamps are unique when measuring new-data ingestion.
- [ ] Batch size and writer concurrency varied one variable at a time.
- [ ] Write-only, read-only, mixed, and recovery measured separately.
- [ ] Query workloads reflect real dashboards and analytics.
- [ ] Captured p50/p95/p99, throughput, error rate, and retry rate.
- [ ] Captured CPU, memory, disk, network, and object-store metrics.
- [ ] Recorded query concurrency, queue, memory, and thread limits per version.
- [ ] Verified data/query correctness.
- [ ] Included warm-up, steady-state windows, repetitions, and soak runs where needed.
- [ ] Pre-agreed guardrails and stop conditions enforced.
- [ ] Did not equate client count with concurrent requests/queries.
- [ ] Did not project production disk sizing from line protocol bytes without measuring compression/indexing.
- [ ] Results document bottlenecks, headroom, SLOs, and reproduction conditions.

## 19. Official References for Verification

1. [InfluxDB 1 OSS — Performance metrics commands](https://docs.influxdata.com/influxdb/v1/administration/monitor/performance-metrics-commands/): points/s, internal monitoring, and metrics endpoints.
2. [InfluxDB 1 OSS — Configuration options](https://docs.influxdata.com/influxdb/v1/administration/config/): query concurrency, timeouts, write timeouts, and compaction limits.
3. [InfluxDB 1 OSS — Write API](https://docs.influxdata.com/influxdb/v1/api/write/): batch writes, precision, and response codes.
4. [InfluxDB 1 OSS — inch tool](https://docs.influxdata.com/influxdb/v1/tools/): testing batch sizes, tag values, and concurrent write streams.
5. [InfluxDB OSS 2.x — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/): query concurrency, queues, and memory limits.
6. [InfluxDB OSS 2.x — Metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/): workload/resource metrics via Prometheus endpoint.
7. [InfluxDB 3 Core — Performance tuning](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/): baseline CPU/RAM/I/O, write/query performance, and resource tuning.
8. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): max concurrent queries, thread pools, memory pools, and request limits.
9. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/): licensed cores, node modes, query concurrency, and thread allocation.
10. [InfluxDB 3 Enterprise — Query concurrency API](https://docs.influxdata.com/influxdb3/enterprise/api/server-information/): read/update/reset runtime query concurrency limit.
11. [InfluxDB Comparisons](https://github.com/influxdata/influxdb-comparisons): data generation, bulk loading, query generation, concurrency, and result validation.

**Key Takeaway:** Benchmarks must faithfully simulate real data and queries, step writer/query concurrency incrementally, and measure throughput alongside p95/p99 latencies and resource saturation. Default limits vary across InfluxDB 1.x, 2.x, and 3.x; always document effective configurations, pinpoint saturation points, enforce safety guardrails, and verify data correctness after tests.
