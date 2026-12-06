# Designing Benchmarks with Background Load, Warmup, and Record-Size Distribution

## Objectives

A Kafka benchmark is only meaningful when the workload closely matches how the system runs in production. A test that only sends fixed-size records into an idle cluster can report very high throughput, yet fail to reflect the system when consumers are reading, replication is active, page cache is not yet stabilized, or multiple tenants share brokers.

This lesson guides how to design controlled benchmarks covering three commonly overlooked factors:

- **Background load:** simulates traffic that already exists before the workload under test begins.
- **Warmup:** gives clients, brokers, JVM, connections, caches, and state time to reach steady state before taking measurements.
- **Record-size distribution:** uses multiple sizes and compressibility levels instead of a single fixed payload.

After this lesson, you can:

- Define benchmark questions, SLOs, and variables to control.
- Separate warmup, ramp-up, measurement, and cooldown phases.
- Generate repeatable and measurable background load.
- Design a record-size distribution reflecting real data.
- Choose producer/consumer settings and topology suited to each experiment.
- Measure records/s, MiB/s, latency percentiles, consumer lag, and broker resource usage.
- Compare results across runs without interference from cache, compaction, or other traffic.
- Write benchmark reports with clear configurations, data, conditions, and limitations.

## 1. A Benchmark Must Answer a Specific Question

A benchmark is not a contest to find the largest single throughput number. Before running, clearly write down the question to answer and which measurements will prove the answer.

Examples of good questions:

- How many MiB/s can a 3-broker cluster with replication factor 3 and `acks=all` sustain when p99 produce latency must stay under 50 ms?
- Can a consumer group with 12 partitions keep up with 40,000 records/s when p95 payload size is 16 KiB?
- By what percentage does `lz4` compression reduce network egress and how much CPU does it add compared to `none`?
- When background traffic consumes 40% of the ingress budget, how much throughput and p99 latency remain for a new tenant?
- Does increasing producer instances from 2 to 4 raise throughput, or have brokers already saturated disk/network?

Example of an underspecified question: "How many messages can Kafka handle?" The result depends on record size, compression, partition count, replication, acknowledgement, producer batching, consumer fetch, background workload, and latency requirements.

### 1.1. Identifying Benchmark Type

| Benchmark Type | What Is Measured? | Primary Outcomes |
|---|---|---|
| Producer throughput | Sending records from producer to broker | Records/s, MiB/s, produce latency, throttle time |
| Consumer throughput | Reading records from broker | Records/s, MiB/s, fetch latency, lag drain rate |
| End-to-end | From event creation until consumer finishes processing | End-to-end latency, completed throughput, errors/duplicates |
| Saturation | Increasing load until a resource becomes the bottleneck | Capacity knee, max stable throughput, p99 degradation |
| Scalability | Varying brokers/clients/partitions/concurrency | Scaling efficiency when adding resources |
| Resilience under load | Measuring during broker/replica/client failures | Recovery time, throughput dip, lag recovery |

Do not merge different benchmark types into one conclusion. High producer throughput does not prove consumers can keep up; fast consumer fetch does not prove low end-to-end latency.

### 1.2. Writing Hypotheses and Pass Criteria

Example:

```text
Question: With RF=3, acks=all, and the defined record-size distribution,
can the cluster sustain 25,000 records/s when background load occupies 30%
of the producer ingress budget?

Pass criteria:
- Completed throughput >= 25,000 records/s during the measurement window.
- Producer p99 latency < 60 ms.
- Consumer lag does not grow continuously during steady state.
- Zero lost records; duplicates remain within policy and are measured.
- No prolonged under-replicated partitions.
- CPU, disk, and network do not exceed agreed operational thresholds.
```

Criteria must be defined before running. Changing thresholds after seeing results to declare a pass invalidates comparison.

## 2. Defining the Workload Before Configuring the Benchmark

Kafka stores records in partition logs. The cost of a workload depends not only on record count, but also on byte volume, partition count, key distribution, batch size, replication, and how consumers process records.

Describe the workload at minimum with:

- Topic count and partition count.
- Replication factor, `min.insync.replicas`, and `acks`.
- Average record rate, peak rate, and peak duration.
- p50/p95/p99 record sizes and ratio of large records.
- Key cardinality, key skew, and ratio of keyless records.
- Payload compressibility and serializer/converter.
- Number of producers, consumer groups, consumer instances, and concurrency.
- Retention, cleanup policy, and consumer isolation level.
- Downstream processing level: deserialize, validate, DB write, HTTP call, or state update.

If production has multiple event types, group them by business stream and benchmark separately before running mixed workloads. A 500-byte small-event topic and a 100 KiB large-payload topic can have completely different bottlenecks.

### 2.1. Distinguishing records/s and bytes/s

Two workloads both at 10,000 records/s with 500-byte vs. 20 KiB average records produce vastly different data volumes.

\[
\text{MiB/s} = \frac{\text{records/s} \times \text{average record bytes}}{1024^2}
\]

Example:

| Workload | Records/s | Average Record | Approximate Payload Rate |
|---|---:|---:|---:|
| A | 10,000 | 500 B | 4.77 MiB/s |
| B | 10,000 | 20 KiB | 195.31 MiB/s |

This is the payload rate before accounting for protocol overhead, headers, compression, and replication. When reporting, record both records/s and MiB/s; specify clearly whether byte rate is measured as payload, compressed requests, or broker network bytes.

### 2.2. Distinguishing Payload Bytes, Wire Bytes, and Disk Bytes

- **Payload bytes:** size of value/key before producer batching/compression.
- **Wire bytes:** actual bytes transmitted over the network, including protocol overhead and compression effects.
- **Log bytes:** bytes appended by the broker to the log, depending on batching/compression and record format.
- **Replicated bytes:** amount of data transferred to follower replicas.

Do not multiply payload rate by the replication factor to claim exact disk/network traffic. Compression, batch grouping, headers, protocol framing, fetch behavior, and the replication path alter actual figures. Use broker/client metrics to measure each layer.

## 3. Designing Record-Size Distribution

Benchmarks using only a single fixed `record-size` easily lead to wrong conclusions. In production, records typically have a size distribution: many small events, some medium events, and a small fraction of large payloads.

### 3.1. Why Does Record Size Matter?

Record size affects:

- How many records fit inside a producer batch.
- Compression ratio and CPU spent compressing/decompressing.
- Bytes transmitted over the network and written to disk.
- Consumer fetch size, memory pressure, and per-poll processing time.
- Request count if batches are split.
- Tail latency when a batch contains large records.
- Risk of hitting `max.request.size`, `message.max.bytes`, `replica.fetch.max.bytes`, or `max.partition.fetch.bytes`.

A producer sending 10,000 1 KiB records can pack many records into each batch. A producer sending 10,000 256 KiB records generates far more bytes, batches may hold only a few records, and requests/messages may hit size limits. Two results cannot be compared by records/s alone.

### 3.2. Building a Distribution from Real Data

If production telemetry is available, pull a record size histogram from producers or observability pipelines. Buckets like these can be used:

| Bucket | Size Range | Example Share |
|---|---:|---:|
| XS | 0.1–0.5 KiB | 20% |
| S | 0.5–2 KiB | 45% |
| M | 2–8 KiB | 25% |
| L | 8–64 KiB | 8% |
| XL | 64–256 KiB | 2% |

This is only an illustrative distribution, not a Kafka default or a recommendation for every application. Replace the shares with real measurements and retain the large tail if it occurs in production.

If real payloads cannot be used due to PII or secrets, generate synthetic payloads with the same byte distribution, equivalent JSON/Avro/Protobuf structure, and similar entropy to real data. Payloads composed purely of repeated characters can compress unrealistically well and cause benchmarks to overestimate network/disk capacity.

### 3.3. Size Is Not Enough; Simulate Compressibility

Two 8 KiB records can have very different compression ratios:

- JSON with repeated field names usually compresses well.
- Random strings, UUIDs, or already-compressed data may compress poorly.
- Structured binary payloads may compress well or poorly depending on encoding.
- Headers and keys can also alter batch compression.

Create at least two payload profiles:

1. **Compressible:** repetitive structure resembling real JSON events.
2. **Low-compressibility:** diverse byte patterns close to encrypted/compressed payloads.

Record the seed and payload generation method so every run is reproducible. Do not reuse an identical payload for every record if production has varying keys, IDs, and fields that alter compression ratio.

### 3.4. Keeping the Distribution Stable Across Runs

A custom producer should choose buckets according to the defined probabilities and generate payloads with a fixed seed or a seed recorded in the report. Example pseudocode:

```java
int chooseSize(Random random) {
    double p = random.nextDouble();
    if (p < 0.20) return randomSize(random, 100, 512);
    if (p < 0.65) return randomSize(random, 513, 2048);
    if (p < 0.90) return randomSize(random, 2049, 8192);
    if (p < 0.98) return randomSize(random, 8193, 65536);
    return randomSize(random, 65537, 262144);
}
```

This pseudocode only illustrates size selection; a custom producer must generate values matching the byte size after serialization, not Java character length. With UTF-8, character count can differ from byte count. Measure `serializedKeySize`/`serializedValueSize` or the actual byte array to verify the distribution.

## 4. Key Distribution and Partition Skew

Keys determine partition routing via the partitioner. If a benchmark uses only random keys, load may distribute more evenly than in production. If production has a few very large tenants or aggregates, key skew can overload one partition leader while other brokers sit idle.

Test at least three profiles:

| Profile | Key Generation Method | Goal |
|---|---|---|
| Uniform | Pick randomly from a large key set | Measure relatively even distribution case |
| Realistic skew | Use tenant/aggregate histogram from production | Simulate realistic hotspots |
| Hot key | One key accounts for a high share, e.g., 10–30% | Test partition hotspots and ordering constraints |

Do not use random keys if production requires ordering by `orderId` or `customerId`. Do not use a single key if the goal is to measure distributed throughput, unless that is the specific workload being tested.

Record partition count, partitioner, key cardinality, null-key ratio, and per-partition record distribution. After running, inspect bytes/records per partition to detect skew.

## 5. Background Load: Benchmarking on a Busy Cluster

Background load is traffic maintained independently of the primary workload. It simulates producers/consumers already running on the cluster when a new workload starts or when a batch job increases load.

Do not generate uncontrolled random background load and then use the results to compare configurations. Background load must have a documented profile, target rate, record-size distribution, key distribution, topics, and consumer behavior.

### 5.1. Components of Background Load

A production cluster typically runs concurrently:

- Real-time producers writing to multiple topics.
- Real-time consumer groups reading and committing offsets.
- Analytics consumers reading historical data.
- Kafka Connect source/sink tasks.
- Kafka Streams applications writing changelog/repartition topics.
- Replication traffic between leaders/followers.
- Compaction, retention deletion, and log segment rolling.
- Metadata/control-plane requests and health checks.

You do not necessarily need to enable every component in every benchmark. Choose those directly affecting the question being answered. For example, a producer capacity benchmark should include follower replication and consumer fetches similar to production; a consumer capacity benchmark needs steady producer traffic to maintain input.

### 5.2. Background Load Levels

Background load can be defined as a percentage of the throughput budget measured in the cluster baseline:

| Scenario | Target Background Load | Question |
|---|---:|---|
| Idle baseline | 0% (no other application workloads) | Ideal ceiling on an idle cluster |
| Low background | 20% | Impact during low off-peak traffic |
| Medium background | 40% | Can the new workload withstand normal operating hours? |
| High background | 60% | How much headroom remains before peak hours? |
| Near saturation | 75–85% | Where do latency and throughput break down? |

Percentages are illustrative test levels. Calculate them on the same unit and the same resource (producer ingress, consumer egress, or request-processing capacity). Do not add producer MiB/s and consumer MiB/s and call the sum a percentage of a single capacity.

### 5.3. Background Load Must Run Independently

Separate client IDs, topics, and metrics of the background workload from the primary test workload. Example:

```text
Benchmark producer:  bench-main-producer
Background producer: bench-background-producer
Benchmark consumer: bench-main-consumer
Background consumer: bench-background-consumer
```

If both workloads share a client ID, reading per-client throttle/latency becomes difficult to separate. If sharing a topic, document partition/key distribution clearly and prevent test consumers from accidentally reading background producer data.

### 5.4. Fixing the Background Load Profile

The background generator should run at a fixed target rate (records/s or bytes/s) with the same record distribution and key skew across every run. If the background producer runs unlimited, total load fluctuates with broker performance; when comparing two configurations, the background workload is no longer identical.

Record:

- Target and actual records/s, MiB/s.
- Record-size distribution and compression.
- Topic/partition count and replication factor.
- Producer settings and consumer settings.
- Consumer lag/processing rate of the background group.
- Broker CPU, disk, network, and request handler utilization.

If the background workload fails to hit its target rate due to quotas or broker saturation, mark the run as failing the background load condition. Do not treat the result as if the target background load was steadily maintained.

## 6. Warmup: Do Not Measure Immediately After Startup

Warmup is the phase of running workload before the measurement window begins. Its purpose is to allow components to reach a state representative of steady state.

Factors that can fluctuate sharply during the first few minutes:

- JVM JIT compilation and class loading.
- DNS lookup, TCP connections, TLS handshakes, and metadata discovery.
- Producer metadata cache, accumulator/batch formation, and compression initialization.
- Broker page cache, filesystem cache, and log segment access.
- Consumer assignment, fetch sessions, and local processing caches.
- Kafka Streams RocksDB/state store opening, block cache, and compaction.
- Database/downstream service connection pools.
- Replica catch-up and consumer group rebalances after scaling clients.

If measured right after startup, benchmarks can report abnormally high latency or low throughput due to startup overhead. Conversely, if measured only after caches are warm while production frequently cold-starts, results also fail to reflect reality. Explicitly record whether you are measuring cold-start, warm steady-state, or recovery.

### 6.1. Splitting a Run into Phases

A run can be divided into:

```mermaid
flowchart LR
    A[Environment check] --> B[Warmup]
    B --> C[Ramp-up]
    C --> D[Measurement window]
    D --> E[Cooldown / drain]
    E --> F[Correctness and report]
```

| Phase | Purpose | Included in Primary Results? |
|---|---|---|
| Environment check | Verify brokers/clients/topics/configs and metrics | No |
| Warmup | Warm up JVM, connections, caches, and pipeline | No, unless benchmarking cold-start |
| Ramp-up | Increase load in a controlled way to target | Usually no |
| Measurement | Measure while workload and resources are stable | Yes |
| Cooldown/drain | Stop producer, wait for consumers to finish backlog | No, but used to verify lag/correctness |
| Report | Aggregate metrics, errors, and run conditions | Includes metadata and results |

### 6.2. Stability-Based Warmup Criteria

There is no fixed warmup duration suitable for every cluster. You can start testing with 5–10 minutes for simple workloads, but move to measurement only when signals have stabilized:

- Producer throughput is near target, no longer rising steadily from batch/cache startup.
- Producer p95/p99 latency is no longer trending sharply downward.
- Broker CPU, disk I/O, and network have reached a relative plateau.
- Consumer group has completed assignment and lag is not growing abnormally.
- Background load has reached target rate.
- No ongoing rebalances or startup restore bursts (unless that is what is being measured).

If the workload includes stateful Kafka Streams, warmup may take longer due to state restoration. If the goal is measuring cold-start/recovery, do not exclude warmup from results; separately measure the time until the service meets its SLO.

### 6.3. Warmup Must Not Be Recorded in the Measurement Window

Create explicit time markers when measurement begins. Do not mix warmup samples into the primary latency histogram. If using Prometheus/Grafana, add labels or annotations `phase=warmup`, `phase=measure` or record start/end timestamps to filter data accurately.

Do not reset broker page cache between runs unless cold-cache benchmarking is the specific objective. If comparing cold vs. warm cache, run two separate scenarios and explicitly document cache operations. Dropping OS caches on production or shared clusters can have severe impact; perform this only in controlled test environments.

## 7. Ramp-Up and Measurement Window

Ramp-up avoids creating a sudden spike much larger than how real workloads increase load. It also helps locate the capacity knee: the point where throughput stops scaling proportionally as offered load rises, while latency and queues start climbing rapidly.

Example ramp-up:

| Time | Offered Load |
|---|---:|
| 0–2 min | 10% target |
| 2–4 min | 25% target |
| 4–6 min | 50% target |
| 6–8 min | 75% target |
| 8–10 min | 100% target |

This is an illustrative profile. For burst or cold-start benchmarks, ramp-up may not fit; in that case clearly state the objective is measuring spike response.

### 7.1. Choosing Measurement Duration

The measurement window must be long enough to prevent a few random batches from skewing results. Initial tests can measure 5–15 minutes after warmup; workloads with compaction, segment rolling, or stateful processing may need longer to observe operational cycles.

Do not choose a window so short that it misses:

- Broker log segment rolling.
- Consumer lag accumulation and draining.
- Compaction/retention background I/O.
- JVM GC cycles or RocksDB compaction.
- Replication catch-up and ISR changes.
- Effects of periodic batch/jobs.

### 7.2. Repetition and Run Order

Run each scenario multiple times (e.g., at least 3 times) and report the median along with min/max or quantile range across runs. When comparing configuration A/B, alternate run order or randomize order to avoid one configuration always running on a warmer cluster.

If the cluster is shared, schedule runs within test windows and record unexpected traffic. If background traffic falls out of control, mark the run as contaminated rather than selectively discarding metrics.

## 8. Designing the Test Matrix

Do not change multiple variables at the same time. Start from a baseline and change one variable group to isolate cause.

### 8.1. Background Load and Record-Size Matrix

Example basic matrix:

| Run | Background Load | Record Distribution | Compression | Objective |
|---|---:|---|---|---|
| B0 | 0% | Fixed 1 KiB | none | Technical baseline |
| B1 | 0% | Realistic mixed | lz4 | Impact of distribution/compression |
| B2 | 20% | Realistic mixed | lz4 | Low background load |
| B3 | 40% | Realistic mixed | lz4 | Medium background load |
| B4 | 60% | Realistic mixed | lz4 | High background load |
| B5 | 40% | Realistic mixed, low-compressibility | lz4 | Impact of entropy |
| B6 | 40% | Realistic mixed | zstd | CPU/network trade-off |

`B0` is a baseline to understand the idle cluster, not a production figure. When comparing B2–B6, keep brokers, partitions, producer concurrency, consumer workload, and duration constant.

### 8.2. Producer/Consumer Matrix

| Variable | Values to Test | Notes |
|---|---|---|
| Producer count | 1, 2, 4, 8 | Find where raising concurrency stops raising throughput |
| `batch.size` | 16, 32, 64, 128 KiB | Account for memory per producer and batch fill ratio |
| `linger.ms` | 0, 5, 10, 20 ms | Latency/throughput trade-off |
| Compression | none, lz4, zstd, snappy | Use identical payload distribution |
| `acks` | 1, all | Record durability/ISR policy clearly |
| Partition count | 3, 6, 12, 24 | Check leader distribution and parallelism |
| Consumer concurrency | 1, 3, 6, 12 | Do not exceed partition count in traditional consumer groups if all members should be active |

Do not run the entire Cartesian product if the scenario count is too large. Choose each test round based on the question, then expand around notable result regions.

### 8.3. Holding Other Factors Constant

Within a comparison, keep constant:

- Kafka broker/client versions.
- Broker count, hardware, JVM, and OS.
- Topic configs, partition count, replication factor.
- Producer/consumer serialization and security protocol.
- Payload distribution, key distribution, and seed.
- Background workload and measurement duration.
- Retention/cleanup policy, quotas, and network path.

If a factor must be changed to prevent errors (e.g., increasing `max.request.size` for large records), record it as a separate scenario; do not merge results with the baseline without explanation.

## 9. Topics, Partitions, and Replication for Benchmarks

### 9.1. Partition Count

Partition count affects parallelism, leader placement, file handles, metadata, and load distribution. Too few partitions can prevent producers/consumers from utilizing client concurrency. Too many partitions increase metadata overhead, open files, recovery, and rebalances.

Choose a partition count close to production before benchmarking capacity. If performing partition sizing, run a separate matrix and track per-partition throughput/skew.

### 9.2. Replication Factor and Acknowledgement

A benchmark with `replication.factor=1` and `acks=1` may deliver high throughput, yet fail to represent a production cluster with RF=3 and `acks=all`.

Document clearly:

- Replication factor.
- `min.insync.replicas`.
- Producer `acks`.
- `enable.idempotence`.
- ISR count and under-replicated partitions during the measurement window.
- Whether any broker/follower slowed down or restarted.

If production requires durability, the primary benchmark must use an equivalent durability policy. An RF=1 benchmark may be run to measure the technical ceiling, but it must be labeled separately.

### 9.3. Topic Cleanup Policy and Residual Data

Benchmark topics typically use `cleanup.policy=delete` with retention long enough for the test. If production uses compacted topics, run a separate scenario because compaction changes disk I/O and remaining data. Avoid retention short enough that records are deleted before consumers finish or before correctness checks complete.

Create a separate topic per run or include a run ID in key/value to distinguish data. Deleting topics immediately after measuring can create additional controller/broker load; post-benchmark cleanup should happen outside the measurement window.

## 10. Producer Benchmark

Producer benchmarks must measure both offered load (the rate the application attempts to send) and achieved throughput (the rate brokers actually accept). If a producer runs unlimited, throughput may reflect only the maximum limit under those conditions rather than latency at a defined target rate.

### 10.1. Producer Configuration

Example baseline configuration:

```properties
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092
client.id=bench-main-producer
acks=all
enable.idempotence=true
compression.type=lz4
batch.size=65536
linger.ms=5
buffer.memory=67108864
max.in.flight.requests.per.connection=5
delivery.timeout.ms=120000
request.timeout.ms=30000
```

This is an illustrative starting point, not a universally optimal configuration. If changing `batch.size` or `linger.ms`, keep distribution and offered load constant to compare. With idempotence enabled, verify `acks`, retry, and in-flight request constraints for your Kafka client version.

### 10.2. Built-in Producer Performance Tool

`kafka-producer-perf-test.sh` is useful for fixed-record-size baselines:

```bash
bin/kafka-producer-perf-test.sh \
  --topic bench-producer-fixed \
  --num-records 5000000 \
  --record-size 1024 \
  --throughput 20000 \
  --producer-props \
    bootstrap.servers=localhost:9092 \
    acks=all \
    compression.type=lz4 \
    batch.size=65536 \
    linger.ms=5
```

This tool is suitable for fixed-size records and basic offered rates. It does not automatically generate multi-size histogram distributions, key skew, or production-like compressibility. To measure realistic mixed payloads, use a custom producer/harness with seeds and log actual distributions.

### 10.3. What Must a Custom Producer Measure?

- Offered records/s and bytes/s.
- Successful send callbacks and failed sends.
- Produce latency p50/p95/p99/p99.9.
- Throttle time.
- Batch size/records per request if metrics are available.
- Buffer pool wait/available bytes and record queue time.
- Retry/error rate.
- Actual serialized record-size histogram.

Producer latency must define measurement boundaries: from calling `send()` to callback is application-observed send completion, which includes accumulator/buffer wait, network, and broker response. It does not necessarily equal the time consumers finish processing.

## 11. Consumer Benchmark

Consumer benchmarks must clarify whether they are measuring fetch throughput or business processing throughput. A consumer reading records and discarding payloads can be very fast; a consumer deserializing, validating, writing to a database, or calling services has much lower throughput.

### 11.1. Consumer Configuration

Example:

```properties
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092
group.id=bench-main-consumer
client.id=bench-main-consumer-01
enable.auto.commit=false
auto.offset.reset=earliest
max.poll.records=500
fetch.min.bytes=1
fetch.max.wait.ms=100
max.partition.fetch.bytes=1048576
isolation.level=read_committed
```

Keep `isolation.level` aligned with production. If production uses transactional producers and `read_committed`, benchmarking consumers with `read_uncommitted` may read aborted records and yield different results.

### 11.2. Built-in Consumer Performance Tool

```bash
bin/kafka-consumer-perf-test.sh \
  --bootstrap-server localhost:9092 \
  --topic bench-producer-fixed \
  --messages 5000000 \
  --group bench-consumer-perf
```

Check `--help` for your exact Kafka distribution because output/statistics options can vary by version. The consumer performance tool is suitable for measuring basic fetch/consume speed; it does not simulate DB writes, HTTP calls, or business processing.

### 11.3. Consumer Lag and Drain Test

Run the producer for a fixed duration and then stop the producer. Measure how long it takes the consumer to drain the backlog. Record:

- Initial lag when the producer stops.
- Consumer records/s and MiB/s.
- Lag reduction over time.
- Time until lag reaches 0 or the target threshold.
- Whether rebalances, retries, or processing errors occur during drain.

A consumer with high average throughput whose lag does not decrease may still be receiving data, experiencing partition skew, or hitting a single partition hotspot. Observe per-partition lag, not just total group lag.

## 12. End-to-End Latency and Correctness

End-to-end benchmarks measure from the moment an event is created until business processing completes. To measure accurately, events need timestamps or tracing context; clocks across producers, brokers, and consumers must be sufficiently synchronized.

Example event envelope:

```json
{
  "eventId": "evt-000001",
  "occurredAt": "2026-11-20T10:00:00.000Z",
  "benchmarkRunId": "run-20261120-a",
  "payload": {
    "orderId": "ORD-1001",
    "status": "CREATED"
  }
}
```

Record when the consumer completes the side effect and compute latency on the same clock/time basis. Do not interchange broker append timestamps and business `occurredAt` if their measurement goals differ.

### 12.1. Use Histograms, Not Just Averages

Report at minimum:

- p50: typical experience.
- p95: tail latency exceeded by 5% of records.
- p99: tail latency exceeded by 1% of records.
- p99.9 if volume is large enough for the percentile to be meaningful.
- Max latency to spot outliers, but do not use max as the sole metric.

An average can look good even when a small fraction of records is severely delayed. Do not calculate p99 by averaging the p99 of individual clients/instances; merge compatible histograms/sketches or compute from sufficiently representative raw samples.

### 12.2. Verifying Correctness

A high-throughput benchmark that loses records or creates duplicates is not a success. Use event IDs/sequences to reconcile:

- Events generated.
- Events acknowledged by brokers.
- Events received by consumers.
- Events whose business processing succeeded.
- Duplicate count.
- Failed/retried/DLT count.
- Missing IDs and sequence gaps.

If producer and consumer run concurrently in the measurement window, wait for consumers to drain before concluding completeness. When using transactions, check committed/aborted records and `read_committed` semantics.

## 13. Brokers and Systems to Observe

Benchmarks must collect metrics from producers, consumers, brokers, and hosts. If you only take perf tool output, you know throughput but struggle to identify where the bottleneck lies.

| Layer | Metrics to Observe | Used to Detect |
|---|---|---|
| Producer | `record-send-rate`, `byte-rate`, request latency, throttle, buffer wait, retries | Producer bottlenecks, quotas, or buffer pressure |
| Consumer | `records-consumed-rate`, `bytes-consumed-rate`, fetch latency, lag, commit latency | Fetch bottlenecks, slow processing, growing lag |
| Broker request | request handler idle, request queue time, request local/total time | Request processing saturation |
| Broker network | bytes in/out, network processor idle, connection count | Network saturation or client connection storms |
| Broker storage | disk utilization, IOPS, await, log flush, page cache | Disk bottlenecks or cache misses |
| Replication | under-replicated partitions, ISR shrink, follower lag | Replication falling behind |
| JVM | heap, GC pauses, allocation rate, thread count | GC or CPU pressure |
| OS | CPU, memory, disk, network, context switches | Host resource contention |
| Downstream | DB latency/pool wait, HTTP latency/errors, queue depth | Consumer processing bottlenecks outside Kafka |

### 13.1. Important Broker Metrics

MBean/metric names depend on version, but typical metric groups needed include:

- Request handler idle percent.
- Network processor idle percent.
- Request queue time and local/total time by request type.
- Bytes in/out and request rate.
- Under-replicated partitions, ISR shrink/expand.
- Replica fetcher lag and replication bytes in/out.
- Log flush latency and disk I/O.
- Active controller/quorum health if the benchmark involves control-plane changes.

Align timestamps for metric scrapes and the measurement window for comparison. Do not take a single CPU snapshot at the end of a run and conclude there was no CPU saturation throughout the run.

### 13.2. Checking Broker Distribution

Check leader distribution before running. If one broker holds most partition leaders, total throughput can be capped by that broker even when the overall cluster has spare resources.

Record records/bytes per partition and per broker. If one partition has a key hotspot, increasing producer count will not resolve the leader partition bottleneck. Examine key distribution, partitioner, and aggregate design.

## 14. Background Activities That Can Distort Results

Several broker activities run concurrently with benchmarks:

- Log segment rolling and retention deletion.
- Log compaction.
- Replica fetch/catch-up.
- Partition reassignment.
- Leader election.
- Broker restarts and page-cache cold starts.
- Controller metadata changes.
- Background backups/snapshots or host maintenance.

You do not necessarily have to disable these activities if production also experiences them. Instead, decide whether the benchmark is measuring normal steady-state or a specific operational scenario. Record background activities and exclude runs from comparison if conditions are not equivalent.

If you want to benchmark compaction, reassignment, or broker failure, that is a separate scenario with its own goals and criteria; do not mix it into baseline throughput.

## 15. Example Complete Benchmark Plan

Suppose we need to evaluate a 3-broker cluster for an order event pipeline.

### 15.1. Environment

```text
Kafka version: record actual version
Broker: 3
Replication factor: 3
min.insync.replicas: 2
Producer acks: all
Idempotence: enabled
Topic: orders.bench
Partitions: 12
Cleanup policy: delete
Compression: lz4
Consumer isolation: read_committed
```

Do not treat sample values as mandatory configurations. Record actual hardware, JVM, disk type, network, broker configs, client versions, TLS/SASL, and quotas for the cluster.

### 15.2. Workload

```text
Main producer target: 20,000 records/s
Background producer target: 8,000 records/s
Main consumer: 6 instances, dedicated group
Background consumer: 3 instances, dedicated group
Record distribution: 20% XS, 45% S, 25% M, 8% L, 2% XL
Key distribution: realistic tenant/aggregate skew
Payload profile: compressible JSON-like
Warmup: until metrics stabilize
Measurement: 10 minutes
Cooldown: drain consumer lag to 0
Repeat: at least 3 times
```

### 15.3. Run Sequence

1. Verify broker health, ISR, disk, network, topics, and quotas.
2. Create a dedicated benchmark topic; verify partition leader distribution.
3. Start background producer/consumer and wait until target is reached.
4. Start main producer/consumer.
5. Warmup until throughput/latency/resource metrics stabilize.
6. Ramp-up main producer according to the defined profile.
7. Mark measurement start and measure for the full 10 minutes.
8. Stop main producer; keep consumer running to drain.
9. Verify correctness and record final lag.
10. Stop background load; save metrics and logs.
11. Repeat with the same configuration; move to the next scenario after the cluster returns to baseline state.

### 15.4. Results Report

| Metric | Result to Fill In |
|---|---|
| Main producer records/s | Measured |
| Main producer MiB/s | Measured |
| Producer p50/p95/p99 | Measured |
| Background achieved rate | Measured |
| Consumer records/s and MiB/s | Measured |
| Consumer lag max/avg per partition | Measured |
| End-to-end p50/p95/p99 | Measured |
| Broker CPU/network/disk peak | Measured |
| Request handler/network processor idle | Measured |
| Under-replicated partitions/ISR events | Measured |
| Duplicate/missing/error count | Measured |
| Drain time | Measured |

Do not put assumed figures into reports. Save raw output, metrics exports, config snapshots, and run IDs so others can reproduce the run.

## 16. Tools and Harnesses

### 16.1. Kafka Performance Tools

- `kafka-producer-perf-test.sh`: producer baseline with fixed record size.
- `kafka-consumer-perf-test.sh`: baseline consumer/fetch throughput.
- `kafka-topics.sh`: inspect topics, partitions, and configs.
- `kafka-consumer-groups.sh`: inspect group lag, members, and offsets.
- JMX/Prometheus/Grafana: collect broker/client/host metrics.

Perf tools are useful for quick baselines, but they do not replace custom harnesses when payload distributions, key skew, application processing, or end-to-end tracing are needed.

### 16.2. Custom Java Producer

A custom producer should:

- Generate record sizes following the target histogram.
- Generate keys following uniform/skew/hot-key profiles.
- Use production-like serializers.
- Rate-limit offered load by records/s or bytes/s.
- Attach event IDs and benchmark run IDs.
- Measure send callback latency using a histogram.
- Record errors/retries/throttling and actual payload bytes.
- Use a fixed seed to reproduce distributions.

### 16.3. Custom Consumer

A custom consumer should perform the same deserialization and business work as production. If the benchmark measures fetch only, explicitly document that the handler discards payloads. If measuring end-to-end, record creation timestamps and side-effect completion timestamps, verify duplicates, and check commit policies.

Do not reuse the same consumer group across multiple scenarios if old committed offsets change the starting position. Use a dedicated group ID per run or reset offsets via a dry-run procedure in test environments.

## 17. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix |
|---|---|---|
| Measuring only on an idle cluster | Fails to reflect resource contention | Include a fixed background load scenario |
| Measuring right after startup | JIT, connections, and caches are unstable | Separate warmup from measurement |
| Using only 1 KiB records | Misses large-record tail effects | Use size histograms and payload entropy |
| Payloads of all repeated bytes | Unrealistically high compression ratio | Use compressible and low-compressibility profiles |
| Reporting only records/s | Hides byte volume differences | Report MiB/s and record size distribution too |
| Reporting only average latency | Tail latency is hidden | Report p50/p95/p99/p99.9 |
| Running producer unlimited | Latency at target rate is unknown | Have separate offered-rate and saturation scenarios |
| Disabling replication for production benchmarks | Throughput does not represent durability policy | Use production RF/acks/min ISR |
| Increasing partitions and producers together | Cannot isolate which factor caused improvement | Change one variable group at a time |
| Not checking key skew | One partition can hotspot | Measure per-partition rates and realistic key distributions |
| Not waiting for consumer drain | Misses final records or leaves residual lag | Drain and verify completeness after the run |
| Mixing warmup into histograms | Startup latencies distort steady-state results | Use phase markers and separate measurement windows |
| Background generator running unlimited | Background load shifts with tested config | Set an independent target rate and verify achieved rate |
| Comparing runs with different broker/ISR states | Non-equivalent conditions | Snapshot environment and mark contaminated runs |

## 18. Pre-Benchmark Checklist

- [ ] Benchmark question and pass criteria are clearly written.
- [ ] Identified whether it is a producer, consumer, end-to-end, or saturation benchmark.
- [ ] Recorded Kafka version, broker count, hardware, and client versions.
- [ ] Recorded topic, partitions, RF, min ISR, `acks`, and cleanup policy.
- [ ] Record-size distribution is taken from telemetry or clearly defined.
- [ ] Payload compressibility and serializer match production or differences are justified.
- [ ] Key distribution, cardinality, skew, and partitioner are documented.
- [ ] Background load has an independent target rate, client ID, topic, and profile.
- [ ] Warmup, ramp-up, measurement, and cooldown have separate timestamps.
- [ ] Measurement collects samples only within the defined phase.
- [ ] Producer/consumer settings are snapshotted.
- [ ] Producer, consumer, broker, and host metrics are collected.
- [ ] Latency histograms and per-partition lag are captured.
- [ ] Event IDs, duplicates, missing records, and sequence gaps are checked.
- [ ] Multiple repetitions are run and median/range recorded.
- [ ] Contaminated runs or missed background targets are clearly flagged.
- [ ] Raw output, dashboard exports, and config snapshots are saved by run ID.

## 19. Self-Check Questions

1. Why does a benchmark need a question and pass criteria before running?
2. How does records/s differ from MiB/s?
3. How do payload bytes, wire bytes, and disk bytes differ?
4. Why is record-size distribution more important than a single fixed record size in realistic workloads?
5. How does compressibility affect benchmarks?
6. How can key skew overload a broker/partition?
7. Which parameters should fix the background load?
8. Why should a background producer not run unlimited during A/B comparisons?
9. Which components must stabilize during warmup?
10. When must warmup be included in results rather than excluded?
11. How does ramp-up help find the capacity knee?
12. Why separate producer fetch throughput from business processing throughput?
13. Which metrics help locate broker bottlenecks?
14. Why drain consumers and verify correctness after measurement?
15. What metadata must be recorded so a benchmark is reproducible?

## References

- [Apache Kafka — Performance](https://kafka.apache.org/documentation/#performance): principles of throughput, batching, compression, and performance testing.
- [Apache Kafka — Producer Configs](https://kafka.apache.org/documentation/#producerconfigs): batch size, linger, compression, buffer, and request settings.
- [Apache Kafka — Consumer Configs](https://kafka.apache.org/documentation/#consumerconfigs): fetch size, poll records, isolation, and consumer behavior.
- [Apache Kafka — Monitoring](https://kafka.apache.org/documentation/#monitoring): broker/client metrics and JMX.
- [Apache Kafka — Basic Operations](https://kafka.apache.org/documentation/#basic_ops): topics, partitions, consumer groups, and CLI tools.

> Reliable benchmarks must keep workloads and measurement conditions repeatable. Background load simulates resource competition, warmup separates startup from steady state, and record-size/key distributions help results reflect production data more closely.
