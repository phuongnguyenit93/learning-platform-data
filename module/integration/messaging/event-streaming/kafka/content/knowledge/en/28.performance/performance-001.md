# Defining Throughput, Latency, and Resource Limit Targets

## Objectives

Kafka optimization begins with defining how many events the system must serve, over what duration, and at what latency. A cluster with high average throughput may still fail requirements if p99 latency spikes during peak hours, consumer lag does not decrease after a burst, or brokers run out of disk/network headroom.

This lesson establishes how to set performance targets, describe workloads, estimate resources, measure baselines, run benchmarks, and identify bottlenecks before changing configurations. Examples use Kafka 4.4 as a reference point; check the configuration reference for the exact broker/client version running in your environment because defaults and dynamic update capabilities may change.

After this lesson, you can:

- Distinguish throughput, latency, lag, saturation, and headroom.
- Translate business requirements into measurable SLIs/SLOs.
- Describe a workload using record size, key distribution, partitions, replication, and processing cost.
- Estimate required storage, network, CPU, and parallelism levels.
- Set up repeatable producer/consumer benchmarks.
- Tune producer batching, compression, buffering, and acknowledgements.
- Tune consumer fetch, poll, and concurrency.
- Read broker metrics to identify CPU, disk, network, request queue, and replication bottlenecks.
- Select data-driven changes and verify their impact on latency, durability, and cost.

## 1. Three Performance Targets

### 1.1. Throughput

Throughput is the amount of work a system processes per unit of time. For Kafka, measure at least:

- Records per second (records/s): number of records written by producers or processed by consumers per second.
- Bytes per second (MiB/s or GiB/s): actual data volume rate.
- Throughput per topic, partition, broker, and across the entire cluster.
- Throughput of each consumer group and each downstream application.

Records/s and bytes/s complement each other. 100,000 records/s with 100-byte records creates a very different network load than 100,000 records/s with 20 KiB records. Always record the record size and how bytes are counted (before or after compression).

Distinguish between:

- **Sustained throughput:** the rate maintained long enough for disk, page cache, replication, and consumers to all reach steady state.
- **Burst throughput:** the rate over a short interval during a traffic spike.
- **Catch-up throughput:** the rate a consumer must achieve to drain a backlog after a dependency recovers.

A 30-second benchmark may measure burst capacity, but it does not necessarily reflect sustained capability over several hours.

### 1.2. Latency

Latency is the time from a start point to an end point. Define the two measurement boundaries clearly:

| Latency Type | Start and End Points | Used to Evaluate |
|---|---|---|
| Producer send latency | Application calls send until callback/future completes | Producer, broker acknowledgement, and network |
| Broker request latency | Broker receives request until response is sent | Queue, request processing, replication, and response |
| Consumer fetch latency | Client sends fetch until data is received | Fetch wait, batching, and broker response |
| Processing latency | Consumer receives record until business handler completes | CPU, downstream database/API, and application code |
| End-to-end latency | Event is created at source until target side effect completes | The entire event pipeline |

Do not use producer callback latency as a substitute for end-to-end latency. A producer may receive an ACK very quickly while consumers are lagging by several minutes.

Latency typically has a skewed distribution. Track percentiles:

- **p50:** the experience of the record in the middle of the distribution.
- **p95:** 95% of records have latency not exceeding this threshold.
- **p99:** reflects tail latency and significantly slow cases.
- **p99.9:** useful for sensitive workloads, but requires sufficient samples and a good histogram.

An average can hide a group of very slow requests. When setting SLOs, p95/p99 and error rate are commonly used instead of relying on the mean alone.

### 1.3. Resource Limits and Headroom

A resource limit is the practical limit of CPU, RAM, disk, network, file descriptors, thread pools, or external dependencies. **Saturation** occurs when a resource approaches or hits its limit, causing queues to grow and latency to swell.

**Headroom** is the remaining reserve capacity when load increases or a node fails. Do not design a cluster to run continuously near 100% CPU, network, or disk throughput; when leaders move, replicas recover, or consumers catch up, load can spike suddenly.

Resources to monitor:

| Resource | Signs of Approaching Saturation | Consequences |
|---|---|---|
| CPU | Sustained high CPU usage, growing run queue, throttling | Compression, TLS, request handlers, and applications slow down |
| Heap/GC | Long GC pauses, high allocation rate, heap pressure | Request latency rises, process may lose liveness |
| RAM/page cache | Page cache shrinks, memory pressure, swap | Log reads must wait on disk, latency increases |
| Disk | IOPS/throughput hits ceiling, await/queue depth rises | Produce, fetch, and replica recovery slow down |
| Network | NIC near line rate, retransmits/drops, socket queue | Broker responses and replication are delayed |
| Threads | Request queue grows, idle percent drops | Requests wait before being processed |
| Dependency | Database/API pool exhausted, timeouts rise | Consumer processing slows and lag grows |

## 2. Translating Business Requirements into SLIs/SLOs

Do not start with "Kafka needs to be fast." Define the workload and desired service levels.

Example for an order-ingestion system:

| Requirement | Measurable SLI | Example SLO |
|---|---|---|
| Receive events steadily | Producer accepted records/s | Sustain 20,000 records/s during peak hours |
| Fast response | Producer send latency p99 | p99 under 100 ms under standard workload |
| Consumer keeps up | End-to-end latency p99 | p99 from event creation to inventory update under 2 seconds |
| No prolonged backlog accumulation | Consumer lag over time | Lag does not grow continuously when load is within the committed profile |
| Recover after burst | Backlog drain time | Drain a 5-minute backlog within 10 minutes after a burst |
| Fault tolerance | Error rate and availability | Zero loss of acknowledged events per durability policy |

The numbers above are illustrative examples of how to write SLOs, not benchmarks or default Kafka guarantees. Every system must be measured against real infrastructure, payloads, and business requirements.

### 2.1. Defining SLO Boundaries

An SLO must answer:

1. Is it measured per topic, cluster, or the entire pipeline?
2. Does it measure records sent by the producer, acknowledged by the broker, or the final side effect?
3. Does it include retry time and dependency wait time?
4. Is load measured at average, peak, or burst?
5. Does the SLO apply when one broker is down or only when the cluster is healthy?
6. Does it exclude maintenance, replay, or backfill?

Without defined boundaries, two teams may report two different latencies while calling both "Kafka latency."

### 2.2. Defining the Workload Profile

Record at least:

- Average, p95, and maximum record size.
- Records/s and bytes/s during normal hours, peak, and burst.
- Number of topics, partitions/topic, and replication factor.
- Key distribution: uniform, skewed, hot keys, or many null keys.
- Synchronous/asynchronous producer ratio.
- `acks`, idempotence, transactions, and compression.
- Number of consumer groups, members, and processing cost per record.
- Retention, compaction, replay, and catch-up rate.
- Whether TLS/SASL, quotas, schema serialization, and interceptors are enabled.
- Error rate, retries, large records, and downstream calls.

The workload profile is the input condition for benchmarks. A benchmark using 1 KiB records, uniform keys, and no consumers does not represent production if production uses 20 KiB records, hot keys, three consumer groups, and TLS.

## 3. Estimating Resources Before Benchmarking

Estimation does not replace benchmarking, but it helps catch infeasible configurations and identify limits to measure.

### 3.1. Data Volume

If:

- $R$ is the number of records per second.
- $S$ is the average payload size in bytes.

Then raw payload traffic is approximately:

\[
Ingress_{raw} = R \times S
\]

For example, 20,000 records/s with an average record size of 2 KiB:

\[
20.000 \times 2.048 = 40.960.000\ bytes/s
\]

Equivalent to about 39.1 MiB/s of raw payload before overhead and compression.

Actual figures also depend on record headers, keys, batch framing, protocol overhead, compression ratio, and record size distribution.

### 3.2. Estimating Storage

With:

- $I$ as ingress bytes/s using a consistent calculation method.
- $T$ as retention in seconds.
- $RF$ as the replication factor.

Logical data capacity needed across the entire cluster can be roughly estimated as:

\[
Storage \approx I \times T \times RF
\]

For example, 40 MiB/s, 3-day retention, and replication factor 3:

\[
40 \times 86.400 \times 3 = 10.368.000\ MiB
\]

Equivalent to about 9.89 TiB of logical data multiplied by replication across the cluster. This calculation excludes indexes, segments, metadata, filesystem overhead, compaction, retention overlap, unclean shutdowns, replica movement, and operational headroom.

If $I$ is raw payload, the formula estimates uncompressed capacity. Benchmark compression on realistic batches to estimate bytes stored on disk rather than applying one assumed compression ratio to all topics. For compacted topics, capacity also depends on live key count, tombstone retention, and log cleaner speed.

### 3.3. Estimating Network

The network must serve multiple streams:

- Producers sending records to leaders.
- Leaders replicating records to follower replicas.
- Consumers fetching data from brokers.
- Brokers/controllers exchanging metadata and coordination.
- Replica reassignment, recovery, and catch-up.

Replication factor 3 does not mean every broker sends three copies to every node. However, when a leader receives data, follower replicas must fetch that data; total inter-broker traffic grows with replica count and leader/follower placement.

A second or third consumer group reading the same topic generates additional egress traffic. When sizing the network, include replication traffic, consumer traffic, cross-rack/cross-zone transfers, and background traffic; inspect per NIC and per rack rather than looking only at total cluster bandwidth.

### 3.4. Partitions and Parallelism

Partitions are a critical unit of parallelism in Kafka. A traditional consumer group cannot have multiple active consumers processing the same partition at the same time.

Initial partition count can be estimated as:

\[
P \geq \left\lceil\max\left(
\frac{RequiredThroughput}{MeasuredThroughputPerPartition},
RequiredConsumerParallelism
\right)\right\rceil
\]

Where `MeasuredThroughputPerPartition` must come from a benchmark with record size, replication, `acks`, compression, and consumer behavior similar to production. The formula rounds $P$ up to the next integer; this is only a starting point for load testing, not an automatic optimal partition count.

This is only an initial estimate. Too many partitions increase metadata, file handles, leader/replica management, recovery time, and rebalance cost. Too few partitions limit parallelism and can create hot partitions if key distribution is skewed.

Check key distribution:

- Which keys account for a large share of records?
- Are there hot customers/orders/devices?
- Do partitions distribute bytes and records evenly?
- Are there null keys causing the producer to use sticky partitioning; do batches distribute evenly enough over time?
- Can keys be changed or workloads split across topics?

Do not increase partitions just to "increase throughput" when the actual bottleneck is a hot key or a downstream database.

## 4. Establishing a Baseline and Repeatable Benchmarks

A useful benchmark must be repeatable and allow before/after comparison.

### 4.1. Preparing the Environment

Before measuring:

1. Use a cluster with brokers, disks, network, and replication close to production.
2. Create a dedicated benchmark topic; do not overwrite business data.
3. Fix partition count, replication factor, min ISR, and retention.
4. Record Kafka, JVM, OS, filesystem, and client versions.
5. Record producer/consumer configs and record schemas.
6. Synchronize clocks across machines if measuring end-to-end latency.
7. Verify the cluster is healthy, ISR is complete, and there are no unplanned rebalances/reassignments.
8. Run a warm-up before collecting measurements.

If benchmarking on a single broker with replication factor 1, do not extrapolate the performance or durability of a multi-broker production cluster with RF=3.

### 4.2. Running the Producer Performance Test

Kafka ships `kafka-producer-perf-test.sh` to measure write speed with fixed-size records. Since Kafka 4.2, performance test tools have more consistent options; the example below uses `--bootstrap-server` and `--command-config` per the Kafka 4.4 CLI:

~~~bash
bin/kafka-producer-perf-test.sh \
  --bootstrap-server broker-1:9092 \
  --topic perf-events \
  --num-records 1000000 \
  --record-size 1024 \
  --throughput -1 \
  --command-config producer-perf.properties
~~~

Contents of `producer-perf.properties`:

~~~properties
acks=all
enable.idempotence=true
compression.type=lz4
batch.size=65536
linger.ms=5
~~~

This example runs without rate limiting on the test tool side (`throughput=-1`) to find the rate the producer can achieve under the chosen conditions. Verify script syntax and options for the exact Kafka version installed.

Run multiple rounds under the same conditions:

- Baseline with appropriate default settings.
- Change one variable such as compression or linger.
- Compare records/s, MiB/s, average record size, request latency, and broker resources.
- Repeat to avoid drawing conclusions from a single lucky run.

A perf test using a fixed record size does not replace benchmarking with a production payload distribution. This tool is useful for measuring aggregate throughput and latency reported by the tool; if per-record p95/p99 is needed, collect a histogram from the application/client or separate tracing because a benchmark tool's average/max does not replace a percentile histogram.

Kafka 4.4 also supports producer performance test options to control key distribution such as `record-key-range`, `key-distribution` (`range` or `random`), and `random-seed`. Use them to generate repeatable key workloads or simulate skewed key distributions; do not benchmark only with uniformly distributed keys if production has hot keys.

### 4.3. Running the Consumer Performance Test

Example of measuring read speed:

~~~bash
bin/kafka-consumer-perf-test.sh \
  --bootstrap-server broker-1:9092 \
  --topic perf-events \
  --num-records 1000000 \
  --command-config consumer-perf.properties
~~~

Contents of `consumer-perf.properties`:

~~~properties
group.id=perf-consumer
~~~

In Kafka 4.4, `--messages` was deprecated to standardize on `--num-records`. The consumer perf test helps measure fetch/deserialize capability on a simple workload. It does not include business handler costs, databases, API calls, commit policies, or downstream serialization. To know whether a consumer application can keep up with production, run an end-to-end benchmark with the real handler or a closely simulated workload.

### 4.4. End-to-End Benchmark

With a real application:

1. Generate events with an event ID and source timestamp.
2. Producer writes events with production settings.
3. Consumer processes and records the completion timestamp.
4. Calculate end-to-end latency from source timestamp to side effect.
5. Collect p50, p95, p99, throughput, error rate, and consumer lag.
6. Run steady load, peak load, and burst.
7. Test during a broker restart or consumer rebalance if the SLO must withstand those scenarios.

Clocks between source machines and consumer machines must be synchronized; if clock skew is larger than the latency being measured, end-to-end results are unreliable. You can measure duration with a monotonic clock within the same process for each hop, then propagate trace context to correlate spans.

### 4.5. Test Matrix

| Run | Change | What to Observe |
|---|---|---|
| A | Baseline config | Throughput, p99, CPU, disk, network |
| B | Increase `batch.size` | Batch fullness, request rate, memory, p99 |
| C | Increase `linger.ms` | Batch size, request rate, producer latency |
| D | Change compression codec | CPU, wire/disk bytes, throughput |
| E | Adjust `fetch.min.bytes` | Consumer throughput and fetch latency |
| F | Increase partitions/consumers | Parallelism, skew, broker overhead |
| G | Increase replication factor or enable `acks=all` | Durability, replication latency, network |
| H | Increase processing cost | Consumer lag and catch-up rate |

Change only one variable or one directly related group of variables at a time. If you simultaneously increase batch, partitions, threads, buffers, and disk, you will not know which change produced the result.

## 5. Reading the Throughput-Latency Curve

As load increases from low to high, throughput typically scales nearly linearly at first. At a certain point, throughput begins growing slowly while latency rises rapidly. This is the saturation knee region.

~~~mermaid
flowchart LR
    A[Low load] --> B[Linear region]
    B --> C[Saturation knee]
    C --> D[Queue growth]
    D --> E[Latency spike / timeout]
~~~

The operational goal is to choose a target load below the saturation knee with enough headroom for bursts, failover, and catch-up. Do not choose the highest point a benchmark can reach for a few seconds if p99 latency has already spiked or error rates have started appearing.

A benchmark result should present at least:

| Metric | Baseline | Candidate | Target |
|---|---:|---:|---|
| Producer records/s | Measured | Measured | Meets workload |
| Producer p99 | Measured | Measured | Within SLO |
| Consumer records/s | Measured | Measured | Higher than ingress during catch-up |
| End-to-end p99 | Measured | Measured | Within SLO |
| Broker CPU | Measured | Measured | Headroom remaining |
| Disk latency/queue | Measured | Measured | Not saturated |
| Network throughput | Measured | Measured | Below NIC limit |
| Error/throttle rate | Measured | Measured | No abnormal increase |

Do not compare throughput when durability conditions differ. For example, `acks=1` and `acks=all` are not equivalent configurations in terms of guarantees.

## 6. Optimizing the Producer

Efficient producers typically group multiple records into batches, compress per batch, and send multiple requests in parallel within safe limits.

### 6.1. Batching: batch.size and linger.ms

- `batch.size` is the per-partition batch size limit. Larger batches can reduce request count and improve compression efficiency, but use more buffer memory.
- `linger.ms` is how long the producer waits for more records to accumulate into a batch if the batch is not yet full.
- Batches are created per partition; many concurrently active partitions require many batch buffers.

In Kafka 4.4, `linger.ms` defaults to 5 ms; the default changed from 0 to 5 ms in Kafka 4.0 because larger batches often improve efficiency with comparable or lower latency across many workloads. Do not treat this number as an SLO; measure against your application's event rate and partition count.

Example test configuration:

~~~properties
batch.size=65536
linger.ms=5
buffer.memory=67108864
~~~

If the producer sends sparse records, increasing linger can raise latency while batches remain small. If the producer has heavy traffic across many partitions, larger batches can reduce request rate. Monitor `batch-size-avg`, `records-per-request-avg`, and request rate to confirm.

### 6.2. Compression

The Kafka producer compresses the entire batch. Common codecs:

| Codec | Characteristics |
|---|---|
| none | No compression CPU cost, higher network and disk usage |
| gzip | Often good compression ratio, higher CPU cost |
| snappy | Focused on compression/decompression speed |
| lz4 | Typically low latency and good throughput |
| zstd | Can achieve high compression ratio, depending on level and CPU |

Compression is more effective when a batch contains many similar records. Compare:

- Producer and broker CPU.
- Bytes/s on the network.
- Disk write rate and storage footprint.
- Actual compression ratio.
- Producer/consumer latency.

Choose a codec based on total cost, not compression ratio alone. If the producer is already CPU-bound, a heavy codec can reduce throughput even though network bytes decrease.

### 6.3. Acknowledgement and Idempotence

Example durability-first configuration:

~~~properties
acks=all
enable.idempotence=true
max.in.flight.requests.per.connection=5
compression.type=lz4
~~~

`acks=all` requires the leader to wait for in-sync replicas according to Kafka semantics. Combine with `min.insync.replicas` at the topic/broker level to define the minimum number of replicas that must be present before a write is accepted.

An idempotent producer helps prevent duplicates caused by retries within the same producer session. It does not eliminate duplicates caused by the application re-sending the same business event in a new producer session or by business-layer retries. Use event IDs/idempotency downstream if business logic requires it.

Modern Kafka producers enable idempotence by default if there are no conflicting configurations. When explicitly enabled, important constraints include `acks=all`, `retries` greater than 0, and `max.in.flight.requests.per.connection` not exceeding 5.

Do not lower `acks` or disable idempotence solely to increase benchmark throughput if durability/ordering is a production requirement.

### 6.4. Buffers and Backpressure

`buffer.memory` is the buffer budget for records waiting to be sent. This is not a hard cap on total producer memory; compression and in-flight requests can use additional memory.

When the producer sends faster than brokers can accept, the buffer fills up. `send()` can block for up to `max.block.ms` and then throw an exception. This is intentional backpressure and should not be masked by increasing the buffer indefinitely.

Monitor:

- `buffer-available-bytes`.
- `bufferpool-wait-time`.
- `buffer-exhausted-rate` and `buffer-exhausted-total`.
- `waiting-threads`.
- Request latency and retry rate.

If the buffer runs dry, investigate why brokers/network are slow or why the producer is overloaded before increasing memory. Increasing the buffer only delays the time until the application experiences backpressure.

### 6.5. Asynchronous Sending

Avoid calling `get()` immediately after every `send()` unless per-record synchronization is required. That turns the producer sequential and reduces batching/in-flight concurrency.

Example:

~~~java
ProducerRecord<String, String> record =
        new ProducerRecord<>("orders.v1", orderId, payload);

producer.send(record, (metadata, exception) -> {
    if (exception != null) {
        metrics.recordSendFailure();
        logger.error("Kafka send failed for event {}", eventId, exception);
    } else {
        metrics.recordSendSuccess(metadata.topic(), metadata.partition());
    }
});
~~~

Callbacks must be short and must not perform slow database/API calls. If a callback needs heavy work, offload it to a bounded executor with backpressure management.

## 7. Optimizing the Consumer

Consumers fetch in batches and can retrieve data from multiple partitions in a single request. Fetch tuning must balance throughput, latency, memory, and processing time before the next poll.

### 7.1. fetch.min.bytes and fetch.max.wait.ms

- `fetch.min.bytes`: minimum bytes the broker should return; if not yet met, the broker can wait for more data.
- `fetch.max.wait.ms`: maximum time the broker waits to reach `fetch.min.bytes` before returning a response.

Defaults `fetch.min.bytes=1` and `fetch.max.wait.ms=500` favor returning data early when records are available, though the server can wait up to the fetch wait duration if `fetch.min.bytes` is not yet satisfied. `fetch.max.wait.ms` applies to local log fetches; remote fetches have a separate wait configuration. Increasing `fetch.min.bytes` can raise throughput under heavy traffic but increases latency when traffic is sparse.

Example batch-oriented workload:

~~~properties
fetch.min.bytes=65536
fetch.max.wait.ms=50
~~~

This is an experimental starting point, not a universal configuration for all consumers. If a consumer requires near-real-time events, increasing fetch wait can worsen end-to-end p99.

### 7.2. Fetch Size Limits

- `max.partition.fetch.bytes`: maximum data the broker returns per partition in a fetch.
- `fetch.max.bytes`: total data limit for a single fetch request.
- `max.poll.records`: maximum number of records returned in a single `poll()` call.

In Kafka 4.4, default `max.partition.fetch.bytes` is 1 MiB, `fetch.max.bytes` is 50 MiB, and `max.poll.records` is 500. Fetch limits are not absolute hard caps if the first batch must be returned so the consumer can make progress.

`max.poll.records` only limits the number of records returned in one poll; it does not change underlying fetch behavior. The consumer may already have cached records from a previous fetch request and return them gradually across multiple poll calls.

If a record batch exceeds the per-partition fetch limit, check broker/topic `message.max.bytes` or `max.message.bytes` as well as consumer memory capacity. Do not raise limits arbitrarily because a large record batch can spike peak memory.

### 7.3. Poll, Processing, and Commit

The consumer must call `poll()` regularly. If business processing in a batch takes too long, the consumer can exceed `max.poll.interval.ms`, be considered no longer making progress, and trigger a rebalance.

Mitigation approaches:

- Reduce `max.poll.records` to bound the work per batch.
- Optimize business handlers and downstream pools.
- Use `pause`/`resume` when needed to control congested partitions.
- Increase `max.poll.interval.ms` only after understanding p99 processing time and recovery impact.
- If processing in parallel, preserve per-partition offset commit order; never commit past incomplete records.

Do not call `commitSync()` after every record unless that guarantee is required; committing too frequently creates extra requests and latency. Conversely, committing too infrequently increases the number of records that may have to be reprocessed after a crash. Choose commit interval/batching according to consumer durability and idempotency.

### 7.4. Consumer Concurrency and Partitions

In a traditional consumer group, the number of concurrently active consumers is bounded by the number of assigned partitions. If a topic has 8 partitions and 20 consumer members run, some members will remain idle.

Increasing partition count can raise parallelism, but evaluate:

- Key ordering and partition mapping.
- Metadata, file handles, and replica overhead.
- Rebalance duration.
- Broker processing capacity.
- Hot keys and downstream contention.

If consumer lag grows on only one partition, adding consumers will not solve the hot partition. Inspect key distribution, record processing time, and downstream contention.

## 8. Optimizing Brokers and Infrastructure

### 8.1. Disk and Page Cache

Kafka relies heavily on the filesystem page cache to serve log reads. RAM reserved for page cache can be just as important as JVM heap.

Checkpoints:

- Disk latency, throughput, IOPS, and queue depth.
- Are there noisy neighbors or volume throttling?
- Are log data files placed on fast, consistent volumes?
- Is there enough capacity for retention, replica recovery, and reassignment?
- Is swap or memory pressure shrinking the page cache?
- Is synchronous flushing happening too frequently due to configuration or workload?

Do not set `log.flush.interval.ms` very low just to try to increase durability without understanding fsync cost. Kafka relies on replication and OS page cache; durability must be designed with proper replication, `acks`, ISR, storage, and failure models. Flushing does not replace replication.

### 8.2. CPU, Network, and Thread Pools

Brokers have thread pools for network requests and I/O processing. In Kafka 4.4, common configs include:

- `num.network.threads`: threads receiving requests from the network and sending responses; each listener (except the controller listener) has its own pool.
- `num.io.threads`: threads processing requests, which may include disk I/O.
- `num.replica.fetchers`: number of fetcher threads used for replication.

Defaults are not sizing recommendations for all clusters. Adding threads can improve parallelism when a pool is genuinely the bottleneck, but it also increases context switching, memory usage, and CPU contention. Monitor request queues and idle percentages before tuning.

Kafka allows dynamic updates to certain thread pool configs within version-specific limits. Read the Update Mode column in the broker config reference; do not assume every setting is dynamic or takes effect immediately.

### 8.3. Replication and Durability

Replication increases durability but consumes network, disk, and CPU. When producers use `acks=all`, latency can depend on follower replication and ISR health.

Monitor:

- Under-replicated partitions.
- Under-min-ISR partitions.
- ISR shrink/expand.
- Replica fetch lag.
- Produce request remote time.
- Leader distribution across brokers.

Do not lower the replication factor or `min.insync.replicas` solely to improve benchmarks. If brokers are slow due to replica fetchers or the inter-broker network, address the actual bottleneck.

### 8.4. Compression at Broker and Topic Level

Topic-level `compression.type=producer` preserves the codec chosen by the producer; the broker can be configured to recompress according to the topic codec. Recompression increases broker CPU and can impact throughput. Change it only when there is a clear storage or compatibility reason.

Measure compression ratio and CPU across producer, broker, and consumer. The best codec depends on payload, batch size, hardware, and compression ratio.

### 8.5. Quotas and Noisy Neighbors

Quotas by user/client-id can cap producer/consumer bandwidth or request rate. Quotas protect the cluster from a single client consuming all resources, though they can introduce throttle time.

Monitor `throttle-time` and `byte-rate` by principal/client-id. If only one service is slow, check quotas before scaling cluster-wide resources.

## 9. Reading Metrics to Find Bottlenecks

Do not optimize by guesswork. Correlate client, broker, OS, and dependency metrics over the same time window.

### 9.1. Producer Metrics

| Metric | Meaning | Signs to Investigate |
|---|---|---|
| `record-send-rate` | Record send rate | Lower than workload while the app is still generating events |
| `request-latency-avg` / `request-latency-max` | Producer request duration | Rises alongside broker/network saturation |
| `batch-size-avg` | Average batch size | Too small relative to `batch.size` under heavy traffic |
| `records-per-request-avg` | Records per request | Low values may cause high request overhead |
| `compression-rate-avg` | Ratio of compressed batch size to uncompressed size | Lower values generally indicate smaller compressed batches |
| `buffer-available-bytes` | Remaining free buffer | Drops continuously when brokers cannot keep up |
| `bufferpool-wait-time` | Buffer wait time | Rising values mean the producer is experiencing backpressure |
| `buffer-exhausted-rate` | Rate of buffer exhaustion | Rising values are a serious warning sign |
| `waiting-threads` | Number of application threads waiting for buffer | Rises when the buffer pool is congested |
| `record-error-rate` / retry rate | Errors and retries | May stem from brokers, network, timeouts, or quotas |

### 9.2. Consumer Metrics

| Metric | Meaning | Signs to Investigate |
|---|---|---|
| `records-consumed-rate` | Record consumption rate | Lower than producer ingress |
| `bytes-consumed-rate` | Byte consumption rate | Compare against network and fetch batches |
| `fetch-latency-avg` / `max` | Fetch request latency | High values may be due to brokers or fetch wait |
| `fetch-size-avg` | Average fetch size | Too small under heavy traffic |
| `records-lag-avg` / `records-lag-max` | Average/maximum lag per partition | Track trends and detect hot partitions |
| `commit-latency-avg` | Offset commit duration | Rises when coordinator/network is slow |
| `poll-idle-ratio-avg` | Fraction of time consumer is idle between polls | Low values may indicate the app is busy processing |

JMX metric names may vary across client versions and exporters. Consult the metric catalog for the running version and inspect actual MBeans.

### 9.3. Broker Request Metrics

Broker request latency can be broken down into:

- `RequestQueueTimeMs`: time a request waits in the queue.
- `LocalTimeMs`: time the broker spends processing the request locally on the node.
- `RemoteTimeMs`: time waiting on remote/followers in certain requests such as produce with `acks=all`.
- `ResponseSendTimeMs`: time spent sending the response back to the client.
- `TotalTimeMs`: total request duration.

Common patterns:

| Pattern | Likely Areas to Check |
|---|---|
| QueueTime rises, LocalTime low | Request handler/network pool or burst queue |
| LocalTime rises, CPU high | Serialization, compression, request processing, or CPU contention |
| RemoteTime rises with produce `acks=all` | Follower lag, inter-broker network, or follower disk |
| ResponseSendTime rises | Network egress, socket buffers, or slow-reading clients |
| Fetch latency rises with disk await | Disk read/page cache pressure |
| Throttle time rises | Quotas are being enforced |

### 9.4. Broker Idle Metrics

Two key metrics:

- `NetworkProcessorAvgIdlePercent`: fraction of time network processors are idle.
- `RequestHandlerAvgIdlePercent`: fraction of time request handler threads are idle.

If idle percent stays low while queues and latency rise, the corresponding pool may be saturating. Do not apply one fixed threshold to every cluster; compare against baselines and other metrics.

### 9.5. OS and JVM Metrics

Observe:

- CPU user/system, run queue, CPU throttling.
- Disk read/write latency, utilization, queue depth, and throughput.
- Network bytes, packet drops, retransmits, connection count.
- Heap used/committed, allocation rate, GC pauses, and safepoints.
- Page cache, swap, major page faults, and memory pressure.
- File descriptors and socket backlog.

If broker metrics look normal while end-to-end latency rises, check application thread pools, serialization, downstream databases/APIs, and cross-zone networking.

## 10. Diagnosing by Symptom

### 10.1. Low Producer Throughput, Low CPU

Check:

1. Are `linger.ms` and `batch.size` making requests too small?
2. Is the producer calling synchronous `get()` after every send?
3. Are there too many low-traffic partitions preventing batches from filling?
4. Are network latency or quotas limiting throughput?
5. Is the producer experiencing buffer waits or retries?
6. Are brokers showing rising queue/remote time?

### 10.2. Low Producer Throughput, High CPU

Check compression codec/level, serializers, interceptors, TLS, garbage collection, and record transformations. Test another codec on the same workload and compare CPU against network/disk savings.

### 10.3. Continuously Growing Consumer Lag

Calculate:

\[
LagGrowthRate = ProduceRate - ConsumeRate
\]

If the producer sustains 30,000 records/s while consumers process only 24,000 records/s, the backlog grows by roughly 6,000 records per second under simple conditions.

Check hot partitions, processing time, downstream pools, commit behavior, rebalances, and quotas. Adding consumers only helps if partitions/tasks remain available to distribute and downstream systems still have capacity.

### 10.4. p99 Latency Rises While Throughput Stays Flat

This is typically a sign of queueing or tail latency in one component:

- Broker request queue or disk latency increasing.
- A hot partition/leader.
- GC pauses or CPU throttling.
- A downstream dependency with high tail latency.
- Retries/backoff creating a latency tail.
- Quota throttling.

Break down end-to-end traces across producer, broker, fetch, processing, and downstream to locate the rising stage.

### 10.5. Performance Drops After Increasing Partitions

Check:

- Metadata and leader count increased.
- File descriptors and replica count increased.
- Rebalance or replica reassignment is in progress.
- Uneven key distribution.
- Consumer concurrency exceeds database/API capacity.
- Smaller per-partition volume makes producer batches harder to fill.

Adding partitions does not always increase throughput.

## 11. Capacity Planning for Bursts and Catch-Up

### 11.1. Backlog During Bursts

If ingress rate exceeds consumer processing rate, backlog grows:

\[
Backlog(t) = (IngressRate - ConsumeRate) \times t
\]

For example, the producer ingests 25,000 records/s for 10 minutes while the consumer processes 20,000 records/s:

\[
(25.000 - 20.000) \times 600 = 3.000.000\ records
\]

After the burst, if the producer returns to 15,000 records/s and the consumer can process 25,000 records/s, the backlog drain rate is 10,000 records/s. Time to clear the backlog:

\[
3.000.000 / 10.000 = 300\ seconds
\]

That is roughly 5 minutes, assuming no other limits and a stable processing rate.

### 11.2. Consumer Catch-Up

Consumers need higher capacity than ingress during the drain phase:

\[
CatchUpRate = ConsumeRate - IngressRate
\]

If catch-up rate is zero or negative, the backlog will not shrink. If the downstream workload does not allow increasing concurrency, adjust the recovery SLO or rate-limit bursts at the producer.

### 11.3. Node Failure and Headroom

Capacity planning must test the cluster when one broker is lost:

- Are leader partitions redistributed?
- Is network capacity sufficient for replicas to catch up?
- Is disk space sufficient for replicas and retention?
- Do consumers rebalance simultaneously?
- Is the controller quorum healthy?
- Do remaining brokers have enough CPU/network to absorb the traffic?

Do not benchmark the cluster only when all nodes are healthy if the SLO requires surviving a broker failure.

## 12. Controlled Optimization Process

Follow this order:

1. **Define SLOs:** throughput, latency percentiles, error rate, backlog, and recovery time.
2. **Capture the workload:** record size, key distribution, partitions, replication, `acks`, compression, consumer groups.
3. **Measure baseline:** client, broker, OS, disk, network, and dependencies.
4. **Identify the bottleneck:** CPU, disk, network, threads, partition skew, or downstream.
5. **Choose one change:** change only one variable or one directly related group of variables.
6. **Re-run the same benchmark:** keep data shape and duration identical.
7. **Compare trade-offs:** throughput, p99, errors, durability, resources, and cost.
8. **Production canary:** roll out to a small scope and observe before broad deployment.
9. **Rollback:** keep stop thresholds and previous configurations ready.
10. **Document results:** versions, config diffs, workload, timestamps, and metrics.

### 12.1. Quick Decision Table

| Confirmed Bottleneck | Experiment to Try | Risks to Monitor |
|---|---|---|
| Small batches, high request rate | Increase linger/batch or improve async send | Producer p99 and buffer memory |
| High network bandwidth | Try compression and inspect consumer egress | Compression CPU, consumer CPU |
| Producer buffer exhausted | Find broker/network bottleneck, then size buffer | Memory and backpressure duration |
| Small consumer fetch batches | Adjust `fetch.min.bytes`/wait and fetch limits | End-to-end latency and memory |
| Slow consumer processing | Optimize handler, bounded concurrency, partition capacity | Ordering, database pool, rebalances |
| Growing broker request queue | Check network threads, client bursts, and connection patterns | Context switching, thread contention |
| Growing broker `LocalTime` | Check CPU, disk, compression, and request workload | CPU/IO saturation |
| Growing `RemoteTime`/replica lag | Check follower disk/network and replica fetchers | ISR shrink and durability |
| One hot partition | Check key skew and partitioner strategy | Ordering and key migration |
| Quota throttling | Tune quotas according to capacity and fairness | Noisy neighbors, tenant isolation |

Do not apply this table as an automatic formula. Every change must be verified against the specific workload and version.

## 13. Common Optimization Mistakes

- Measuring only records/s: ignoring payload size and byte throughput.
- Looking only at average latency: missing p99/p99.9 spikes.
- Benchmarking on a single broker: failing to represent production replication and failover.
- Making batches too large: increasing memory usage and latency under sparse traffic.
- Expanding buffers indefinitely: delaying backpressure instead of fixing the bottleneck.
- Disabling compression: potentially making network/disk the bottleneck.
- Lowering `acks` or replication: trading durability for throughput without assessing risk.
- Continuously increasing partitions: increasing overhead and possibly failing to solve hot keys.
- Scaling consumer members beyond partition count: creating idle members without adding useful parallelism.
- Increasing `max.poll.interval` to hide slow handlers: delaying detection of stalled consumers.
- Changing multiple configs simultaneously: unable to tell which variable caused the outcome.
- Running short benchmarks: missing page cache effects, GC, compaction, retention, and long-term backlogs.
- Not recording configs/versions: unable to reproduce or roll back results.

## 14. Practice Exercises and Self-Check

### Practice A — Define an SLO

1. Pick a workload such as order events or telemetry.
2. Record records/s, bytes/s, p50/p95 record size, peak, and burst.
3. Set producer p99 and end-to-end p99.
4. Define maximum consumer lag and backlog drain time.
5. Document the durability policy: replication factor, min ISR, `acks`, and idempotence.
6. Write a workload profile so another team can reproduce the benchmark.

### Practice B — Producer Benchmark

1. Create a `perf-events` topic with the planned partition count and replication factor.
2. Run `kafka-producer-perf-test.sh` with a fixed record size.
3. Record baseline records/s, MiB/s, and broker resources.
4. Experiment with changing `batch.size` and `linger.ms`.
5. Test `lz4` and `zstd` on the same workload.
6. Compare p99, CPU, network, and disk.
7. Keep the configuration with trade-offs matching the SLO rather than picking the highest throughput.

### Practice C — Consumer Benchmark

1. Populate sufficient data on the benchmark topic.
2. Run `kafka-consumer-perf-test.sh` and measure bytes/s and records/s.
3. Run a consumer application with a simulated business handler.
4. Experiment with `fetch.min.bytes` and `fetch.max.wait.ms`.
5. Experiment with `max.poll.records` and number of consumer members.
6. Observe per-partition lag and backlog drain time.
7. Introduce a hot key to observe the impact of partition skew.

### Practice D — Find the Bottleneck

1. Collect producer, consumer, broker JMX, and OS metrics over the same period.
2. Ramp load gradually from low to peak.
3. Observe when throughput stops growing while p99 begins climbing.
4. Correlate `RequestQueueTimeMs`, `LocalTimeMs`, `RemoteTimeMs`, and `ResponseSendTimeMs`.
5. Inspect CPU, disk latency, network, and quotas.
6. Formulate one bottleneck hypothesis and one verification change.
7. Re-run the benchmark and record before/after results.

### Self-Check Questions

1. How does records/s throughput differ from bytes/s?
2. Why can p99 be poor even when average latency remains low?
3. How does a producer ACK SLO differ from an end-to-end SLO?
4. What attributes should a workload profile contain?
5. What variables are in the rough storage estimation formula and what overheads are omitted?
6. Why does replication factor increase network and storage costs?
7. How do you estimate an initial partition count?
8. Why is a hot key not solved merely by increasing consumer count?
9. How do `batch.size` and `linger.ms` affect throughput/latency?
10. Why is a high compression ratio not necessarily the best choice?
11. What do `acks=all` and idempotence protect against?
12. Does `max.poll.records` change underlying fetch behavior?
13. What does continuously growing consumer lag indicate?
14. Which bottlenecks do `RequestQueueTimeMs` and `RemoteTimeMs` help distinguish?
15. Why must benchmarks run long enough and maintain a production-like workload?
16. What is the saturation knee and where should the operating point be chosen?

## Conclusion

Kafka performance must be managed through measurable SLOs and workload profiles. Throughput shows how much data is processed, latency percentiles reflect user experience and tail behavior, and resource metrics show whether the cluster has headroom or is saturating. Estimate storage/network/partitions first, measure a baseline with repeatable benchmarks, then tune producer batching/compression, consumer fetch/poll, and broker resources according to confirmed bottlenecks. All optimizations must preserve durability, ordering, and recovery requirements; the fastest configuration in a short test is not necessarily the right configuration for production.

## References

- [Apache Kafka 4.4 — Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/)
- [Apache Kafka 4.4 — Consumer and Share Consumer Configs](https://kafka.apache.org/44/configuration/consumer-configs/)
- [Apache Kafka 4.4 — Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/)
- [Apache Kafka 4.4 — Monitoring](https://kafka.apache.org/44/operations/monitoring/)
- [Apache Kafka 4.4 — Hardware and OS](https://kafka.apache.org/44/operations/hardware-and-os/)
- [Apache Kafka 4.4 — Basic Kafka Operations](https://kafka.apache.org/44/operations/basic-kafka-operations/)
- [Apache Kafka 4.4 — Upgrade Guide](https://kafka.apache.org/44/getting-started/upgrade/)
