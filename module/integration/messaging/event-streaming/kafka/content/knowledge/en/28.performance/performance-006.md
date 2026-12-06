# Balancing Partition Count, Client Count, and Concurrency

Kafka performance depends on how data and work are distributed across partitions, brokers, and clients. Increasing partitions can increase parallel read/write capability; adding consumers or threads can leverage additional partitions; adding producers can raise load-generation capacity. However, if these numbers are out of balance, the system wastes resources on connections, buffers, rebalances, and replicas without proportional throughput gains.

Good design starts with the workload and measurements: how many records/bytes per second are needed, what is the target latency, how are keys distributed, how many consumers must run concurrently, and can the cluster still handle load when a broker or instance fails. No fixed rule like "100 partitions per broker" or "one consumer per partition" fits every system.

## 1. Roles of Partitions, Clients, and Concurrency

Three related concepts that do not substitute for one another:

| Component | What Does It Determine? | How Can It Be Scaled? |
|---|---|---|
| Partition | Unit of storage, ordering, and parallel distribution within a topic | Create the topic with more partitions or increase partition count |
| Client | Application process connecting to Kafka | Add producer/consumer instances |
| Concurrency | Number of threads/tasks processing concurrently inside the application | Increase listener concurrency, stream threads, or connector tasks |

~~~mermaid
flowchart TB
    subgraph Producers["Producer clients"]
        P1["Producer 1"]
        P2["Producer 2"]
    end
    P1 --> T["Topic: P partitions"]
    P2 --> T
    subgraph Consumers["Consumer group"]
        C1["Consumer 1"]
        C2["Consumer 2"]
        C3["Consumer 3"]
    end
    T --> C1
    T --> C2
    T --> C3
~~~

Partitions are the primary unit of parallelism for a consumer group. Clients are the processes generating or processing data; concurrency is the number of threads/tasks those processes use. One consumer can read multiple partitions, whereas a single partition within the same consumer group can be assigned to at most one consumer at a time.

## 2. How Partitions Affect Throughput and Ordering

Kafka splits a topic into multiple partitions. Each partition is an append-only log with monotonically increasing offsets. Producers append records to partitions; consumers read partitions in offset order.

Benefits of more partitions:

- Multiple brokers can host leaders of different partitions.
- Producers can write concurrently to multiple partitions.
- A consumer group can spread partitions across multiple consumers.
- Kafka Streams creates more tasks as input partition count grows.
- Total throughput can scale by distributing load.

In trade-off, more partitions increase:

- Metadata, log segments, indexes, and file handles on brokers.
- Replicas requiring fetch/replication service.
- Leader election, reassignment, and recovery work.
- Tasks, state stores, and changelogs to manage in stateful applications.
- Rebalance costs and startup/recovery times in certain workloads.

Kafka guarantees ordering only within a partition. If events for the same order must follow Created -> Paid -> Shipped, use the order ID as the key so they land in the same partition. More partitions enable parallelism across different orders, not global ordering across all orders.

### Keys Determine Distribution

For keyed records, the default partitioner typically hashes the key to select a partition. Therefore:

- Same keys normally route to the same partition.
- Uniformly distributed keys usually generate balanced load.
- A hot key still concentrates onto one partition regardless of total partition count.
- Keyless records may be distributed via sticky partitioning to improve batching; exact behavior depends on partitioner/client version.

Do not pick partition counts solely from total records per second. Measure key distribution, record size, and per-partition load.

## 3. Calculating Partition Count from Target Throughput

A practical way to estimate is benchmarking the sustainable throughput of a single partition under production-like conditions. Let:

- \(T_{target}\): target topic throughput in bytes/s or records/s.
- \(T_{partition}\): measured sustainable throughput of one partition at target latency.
- \(H\): headroom multiplier for peaks, skew, and growth.

Initial estimate:

\[
P_{throughput} =
\left\lceil
\frac{T_{target} \times H}{T_{partition}}
\right\rceil
\]

For example, a topic requires 120 MB/s, one partition sustains 8 MB/s at target p99 latency, and headroom is 1.5:

\[
P_{throughput} =
\left\lceil
\frac{120 \times 1.5}{8}
\right\rceil = 23
\]

This is an experimental starting point, not a final sizing answer. Per-partition throughput varies with record size, compression, `acks`, replication factor, broker disk/network, key skew, producer batching, and consumer fetch patterns.

After computing `P_throughput`, also check:

- How many active partitions do consumers need concurrently?
- Must it sustain peak load when a broker or consumer instance stops?
- Can replicas be distributed across enough brokers/racks?
- Does the partition count push state store/task count or rebalance time over budget?
- Can partitions be increased later without breaking key-ordering requirements?

### Do Not Use a Fixed Partitions-Per-Broker Number

Broker capacity depends on CPU, RAM, disk IOPS, network, record size, replication factor, retention, topic count, traffic, and configuration. Two clusters with the same broker count but different workloads can support vastly different partition counts.

## 4. Replication Factor and Broker Load

If a topic has $P$ partitions and replication factor $RF$, total replicas equal:

\[
R_{total} = P \times RF
\]

With 36 partitions and replication factor 3, the cluster manages 108 replicas. Across 6 balanced brokers, each broker averages about 18 replicas for that topic; in practice, also factor in replicas of other topics and leader placement.

Replication provides broker fault tolerance at the cost of extra disk and network traffic. Leaders accept produce requests and serve reads per configuration; followers fetch data to maintain replicas. Increasing $RF$ increases not only storage usage but also replication traffic and I/O work.

`acks=all` combined with `min.insync.replicas` controls write acknowledgement guarantees. For instance, $RF=3$ and min ISR=2 allows writes to continue when at least two replicas remain in ISR; if ISR drops below the threshold, brokers reject writes to preserve the chosen durability level. This is a durability vs. write-availability trade-off; do not lower min ISR simply to achieve higher benchmark throughput.

### Leader and Replica Distribution

Inspect distribution:

~~~bash
bin/kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --topic orders.events
~~~

Check Leader, Replicas, and Isr for every partition. Also observe:

- Leader partition count per broker.
- Total replicas and disk footprint per broker.
- Bytes in/out and request latency per broker.
- Under-replicated partitions and offline partitions.
- Which broker becomes a network or disk bottleneck.

Even a well-chosen partition count can create imbalance if leader or replica assignments are skewed.

## 5. Consumer Groups: Maximum Concurrency Is Bounded by Partitions

For a topic with $P$ partitions and a consumer group with $C$ consumer instances, the maximum consumers able to receive partitions simultaneously is:

\[
C_{active} = \min(P, C)
\]

For example, a 12-partition topic:

| Consumers in Group | Max Active Consumers | Notes |
|---:|---:|---|
| 3 | 3 | Each consumer receives roughly 4 partitions |
| 6 | 6 | Each consumer receives roughly 2 partitions |
| 12 | 12 | Can reach one consumer per partition |
| 16 | 12 | At least 4 consumers receive no partitions |

Actual assignment depends on the assignor, subscribed topics, and partition assignment. With multiple topics, one consumer can receive partitions across multiple topics.

Adding consumers beyond partition count does not raise the group's read parallelism. It still adds processes, sockets, heartbeats, metrics, and operational overhead.

### Is One Consumer Reading Multiple Partitions a Problem?

Not necessarily. Consumers are designed to read multiple partitions. The right consumer count depends on per-partition throughput, record processing CPU, external service call time, and batch/fetch efficiency. One consumer handling 4 partitions can be more efficient than 4 mostly idle consumers.

If per-record processing is heavy, scaling consumers close to partition count can help. If processing is light and brokers/network are the bottleneck, adding consumers may not raise throughput.

## 6. Sizing Consumers by Throughput and Processing Time

Suppose:

- Topic has $P$ partitions.
- Each partition receives an average of $r_p$ records/s.
- One consumer sustainably processes $r_c$ records/s with real logic.
- Headroom $H$ is required.

Estimated consumers needed:

\[
C_{needed} =
\left\lceil
\frac{P \times r_p \times H}{r_c}
\right\rceil
\]

Then cap by partition count:

\[
C_{effective} = \min(P,\ C_{needed})
\]

For example, 12 partitions, 2,000 records/s per partition, one consumer handles 5,000 records/s, and headroom 1.25:

\[
C_{needed} =
\left\lceil
\frac{12 \times 2{,}000 \times 1.25}{5{,}000}
\right\rceil = 6
\]

Six consumers can handle the average load per this estimate. Re-benchmark with real record sizes, key skew, database latency, commits, and retries. If one partition is many times hotter than the rest, average cluster capacity is insufficient to draw conclusions.

### Concurrency and Asynchronous Processing

Consumers poll records per partition assignment. If the application offloads records to a thread pool for parallel execution, ensure:

- Offsets are never committed past lower-offset records that are still incomplete.
- Updates to the same entity are not reordered if business logic requires ordering.
- Queues are bounded to avoid heap growth and consumer lag when downstream slows.
- Partitions are paused/resumed when queues hit thresholds.
- Shutdown/rebalances wait for or safely cancel in-flight work.

Increasing a thread pool does not increase how many partitions a consumer group can read.

## 7. Producer Client Count and Partition Count

Producers do not join consumer groups. Therefore, there is no rule like "one producer per partition." A single producer instance can send to many partitions and brokers.

What must be balanced:

- Number of producer instances generating concurrent load.
- Number of partitions each producer writes to.
- Connections/requests to brokers.
- Buffer memory and batch accumulators per producer.
- Batch-packing efficiency per partition.
- CPU spent on serialization/compression.

With too many small producers, each sending few records per partition, batches stay underfilled and request counts rise. A smaller number of steady, long-lived, reused producer instances is usually far more efficient than creating new producers per request.

### Batching and Compression

Example Java producer configuration to increase batching:

~~~java
import java.util.Properties;

import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.serialization.ByteArraySerializer;
import org.apache.kafka.common.serialization.StringSerializer;

Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "kafka-1:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    ByteArraySerializer.class.getName());

props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
props.put(ProducerConfig.BATCH_SIZE_CONFIG, 64 * 1024);
props.put(ProducerConfig.LINGER_MS_CONFIG, 5);
props.put(ProducerConfig.COMPRESSION_TYPE_CONFIG, "lz4");
props.put(ProducerConfig.BUFFER_MEMORY_CONFIG, 64L * 1024 * 1024);
~~~

Values `64 KiB`, `5 ms`, and `64 MiB` are experimental starting points, not optimal defaults. `batch.size` is the target batch size per partition; `linger.ms` gives the producer extra time to accumulate records; compression reduces bytes on network and disk at the cost of CPU.

Measure p50/p95/p99 produce latency and throughput before and after changes. Raising linger can boost throughput while increasing send wait latency. Very low-latency workloads require different trade-offs than bulk ingestion workloads.

### Producer Concurrency Does Not Replace Partitions

Adding producers can increase load generation if client CPU or a single producer instance is the bottleneck. Yet multiple producers still funnel into a single partition if all records share the same key. That partition's leader remains the hotspot.

Do not instantiate a producer object per record or HTTP request. Reuse producers, use async sends, and manage lifecycle/close explicitly.

## 8. Spring Kafka: Balancing Listener Concurrency

Spring Kafka allows configuring concurrency on a listener container:

~~~java
@KafkaListener(
    topics = "orders.events",
    groupId = "orders-reporting",
    concurrency = "6"
)
public void onOrder(OrderEvent event) {
    orderService.process(event);
}
~~~

Or configuring concurrency via `application.yml`:

~~~yaml
app:
  kafka:
    listener-concurrency: 6
~~~

`concurrency=6` creates up to six consumer threads/child containers for that listener in the same group. If the topic has 4 partitions, at most four consumers are assigned partitions; the remaining two receive none. If the topic has 12 partitions, the six consumers share the partitions.

Points to verify:

- Concurrency can be tuned per listener, not necessarily equal to CPU cores.
- Multiple `@KafkaListener` instances sharing a group/topic participate together per group semantics.
- Changing consumer or partition counts triggers group rebalances.
- If listeners call slow databases/APIs, measure processing time and connection pools before raising concurrency.
- Do not set concurrency higher than connection pool capacity or downstream limits.

For example, if listener concurrency is 12 while the datasource allows only 5 connections, threads block waiting for connections, raising latency instead of throughput.

## 9. Kafka Streams: Partitions Create Tasks, Stream Threads Run Tasks

Kafka Streams divides a topology into tasks based on source/repartition topic partitions. Stream threads execute assigned tasks. Adding threads does not create tasks beyond the parallelism provided by partitions.

Example:

~~~java
import java.util.Properties;

import org.apache.kafka.streams.StreamsConfig;

Properties props = new Properties();
props.put(StreamsConfig.APPLICATION_ID_CONFIG, "orders-enricher");
props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "kafka-1:9092");
props.put(StreamsConfig.NUM_STREAM_THREADS_CONFIG, 6);
~~~

If a subtopology has 4 tasks and 8 stream threads are configured, some threads have no tasks to run. If there are 12 tasks and 3 stream threads, each thread executes multiple tasks.

To increase parallelism:

1. Check partition count of source topics.
2. Check repartition topics in the topology.
3. Check task count via `Topology.describe()`.
4. Ensure key distribution is sufficiently even.
5. Add stream threads or instances while unallocated tasks remain.

For stateful topologies, adding partitions creates more tasks/state stores and increases changelogs and restore traffic. Measure restore duration and local state size before increasing partitions.

## 10. Kafka Connect: `tasks.max` Is Not a Guaranteed Task Count

Kafka Connect uses connectors to create tasks. `tasks.max` is the upper bound requested by the operator:

~~~json
{
  "name": "orders-sink",
  "config": {
    "connector.class": "com.example.OrdersSinkConnector",
    "topics": "orders.events",
    "tasks.max": "8"
  }
}
~~~

If a sink connector reads a 4-partition topic, normally at most 4 tasks can read those partitions independently in the same consumer group. If a plugin splits a source into only 2 parts, setting `tasks.max=16` still creates only 2 tasks.

Actual task count depends on:

- How the connector plugin splits work.
- Source partition/topic or shard count.
- Connector configuration.
- Number of workers and resources per worker.
- Concurrency limits of the target system.

Distributed mode spreads tasks across workers. Adding workers helps when unassigned tasks exist or current workers lack CPU/RAM/network; adding workers does not create extra tasks.

## 11. Brokers Also Have Concurrency Limits

Partitions and clients only help while brokers retain capacity to serve them. Brokers handle requests through network threads, request handlers, disk I/O, replication, and page cache.

Resources to measure:

- CPU: request handling, compression/decompression, TLS, replication.
- Network: ingress, egress, replication traffic, and connection count.
- Disk: throughput, IOPS, fsync/flush, page cache, and retention cleanup.
- RAM: page cache, network buffers, request buffers, and JVM heap.
- Request queues: queue wait times and saturation levels.
- Partition/leader distribution: whether specific brokers hold more leaders or replicas.

Raising client concurrency when brokers are already saturated increases queues and latency. Before adding clients, determine whether the bottleneck lies in producers, consumers, brokers, network, disk, or downstream.

## 12. Holistic Sizing Model

A sizing process should evaluate simultaneously:

| Step | Question | Output |
|---|---|---|
| Workload | Peak records/s, bytes/s, record size, retention, and latency SLO? | Target load |
| Partitions | How much load does one partition handle within SLO? Is there key skew? | Initial partition count |
| Replication | RF, min ISR, and broker/rack capacity? | Replica count and durability |
| Producer | How many producer instances, batch, linger, compression? | Producer count/config |
| Consumer | How much load can one consumer handle? How many partitions exist? | Consumer count/concurrency |
| Processing | How many actual threads/tasks do Listeners/Streams/Connect run? | Concurrency level |
| Headroom | During peaks or an instance/broker failure, does the system still meet SLO? | Reserve capacity |

Example for topic `orders.events`:

- Peak 60,000 records/s, average record 1 KiB.
- Benchmark shows one partition handles 5,000 records/s at target p99 latency.
- Choose headroom 1.4.
- Each consumer handles 8,000 records/s.
- Minimum 17 partitions needed to meet throughput target per benchmark.

Rough calculation:

\[
P = \left\lceil \frac{60{,}000 \times 1.4}{5{,}000} \right\rceil = 17
\]

With 17 partitions, target load with headroom is roughly 84,000 records/s. Estimated consumers:

\[
C = \left\lceil \frac{84{,}000}{8{,}000} \right\rceil = 11
\]

Select 11 active consumers, while max consumers able to receive partitions is 17. This is an illustrative calculation only; benchmarks must run with real record sizes, compression, replication, key distributions, and processing logic.

With RF=3, 17 partitions mean 51 replicas. Across 3 brokers, that averages about 17 replicas/broker for this topic, though leader balance and load from other topics must be checked.

## 13. Producer and Consumer Benchmarking

Benchmarks must separate producer throughput, consumer throughput, and end-to-end latency. Do not rely on a single records/s number to conclude the cluster has enough capacity.

### Producer Performance Test

Example using Kafka CLI:

~~~bash
bin/kafka-producer-perf-test.sh \
  --topic orders.perf \
  --num-records 10000000 \
  --record-size 1024 \
  --throughput -1 \
  --producer-props \
    bootstrap.servers=kafka-1:9092 \
    acks=all \
    compression.type=lz4 \
    batch.size=65536 \
    linger.ms=5
~~~

This command generates load with 1 KiB records. Run multiple iterations varying batch size, linger, compression, and producer instances. Ensure the topic uses the planned partition count and replication factor.

### Consumer Performance Test

~~~bash
bin/kafka-consumer-perf-test.sh \
  --bootstrap-server kafka-1:9092 \
  --topic orders.perf \
  --messages 10000000 \
  --group orders-perf-readers
~~~

Verify exact options for your installed Kafka version. Consumer perf tests exclude business logic such as database calls, schema validation, or writing to external services; supplement with realistic application benchmarks.

On Windows, use the corresponding `.bat` scripts in the `bin\windows` directory of the Kafka distribution.

### Benchmark Matrix

Vary one dimension at a time:

| Run | Partitions | Producers | Consumers | Goal |
|---|---:|---:|---:|---|
| A | 6 | 1 | 3 | Baseline |
| B | 12 | 1 | 6 | Increase partition/consumer parallelism |
| C | 12 | 2 | 6 | Test producer scaling |
| D | 12 | 2 | 12 | Test consumer scaling |
| E | 24 | 2 | 12 | Test benefit of extra partitions |
| F | 24 | 4 | 24 | Test broker/client limits |

Do not change all variables simultaneously and guess causality. Hold record size, key distribution, replication factor, `acks`, compression, and hardware constant for meaningful comparisons.

## 14. Metrics to Monitor

### Broker

- `BytesInPerSec` and `BytesOutPerSec`.
- `MessagesInPerSec`.
- `RequestHandlerAvgIdlePercent`.
- `NetworkProcessorAvgIdlePercent`.
- Request queue time and request local/remote time.
- `UnderReplicatedPartitions` and `OfflinePartitionsCount`.
- `LeaderCount`, `PartitionCount`, and replica distribution.
- Disk utilization, disk latency, and network saturation.

### Producer

- `record-send-rate`.
- `record-error-rate`.
- `request-latency-avg` and `request-latency-max`.
- `batch-size-avg`.
- `record-queue-time-avg`.
- `buffer-available-bytes`.
- `compression-rate`.

### Consumer

- `records-consumed-rate`.
- `fetch-latency-avg`.
- `records-lag-max` or per-partition lag.
- Commit latency/failure.
- `time-between-poll` and poll idle ratio.
- Processing latency and downstream queue depth.

Exact JMX metric names depend on client/broker versions and metric reporters. Consult the JMX/metrics catalog of the running version to confirm names and scopes; compare by client ID, broker, topic, partition, and task rather than cluster averages alone.

### Consumer Lag

Consumer lag is the gap between log end offset and the offset a consumer group has committed/is processing. Continuously growing lag can result from:

- Low consumer concurrency.
- A hot partition.
- Slow consumer processing or congested downstream systems.
- Frequent rebalances.
- Suboptimal fetch/batch configs.
- Error retries causing repeated record processing.

Inspect:

~~~bash
bin/kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 \
  --describe --group orders-reporting
~~~

Observe lag per partition. One partition lagging far more than others points to key skew or unbalanced consumer assignment.

## 15. Changes Requiring Extra Caution

### Increasing Partition Count

Increasing partition count does not redistribute existing records. With keyed records, the partitioner hashes keys modulo current partition count; after expansion, new records for the same key may land in a different partition than older records. This can break per-entity ordering when consumers process two partitions concurrently.

If key ordering is a strict requirement:

- Plan migration to a new topic with the updated partition count.
- Use a controlled, stable partitioning strategy.
- Implement appropriate cutover/dual-read/dual-write mechanisms.
- Verify downstream state, offsets, and replay.

Do not increase partitions in production merely because CPU has headroom without evaluating key mapping and ordering.

### Increasing Consumer Concurrency

New consumers joining a group trigger rebalances and assignment shifts. During rebalances, some consumers may pause partition consumption. Scaling up/down aggressively on sensitive autoscaling thresholds can cause frequent rebalancing.

Configure cooldowns, scale on sustained lag, and monitor rebalance duration. For workloads requiring steady latency, avoid frequent scaling triggered by brief lag spikes.

### Increasing Producer Count

New producers add connections and buffers. When each producer writes to many partitions, accumulator/buffer memory can rise substantially. Monitor available buffers, request rates, and batch sizes; reuse producers instead of creating short-lived ones.

## 16. Step-by-Step Optimization Process

1. Document SLOs: peak throughput, p95/p99 latency, max lag, and recovery time.
2. Measure baseline with real record sizes, key distribution, replication, and retention.
3. Check leader/replica balance and broker bottlenecks.
4. Calculate initial partition count from benchmarked per-partition throughput.
5. Choose consumer count/concurrency not exceeding needed partition parallelism.
6. Choose just enough producer instances, optimizing batching and compression.
7. Verify concurrency of Spring Kafka, Kafka Streams, and Connect tasks.
8. Run benchmarks varying one variable at a time.
9. Inspect both cluster averages and per-partition/task/client metrics.
10. Test peak load and a broker/consumer failure scenario to confirm headroom.
11. Document configurations, results, trade-offs, and conditions requiring re-benchmarking.

## 17. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Adding consumers does not raise throughput | More consumers than partitions or brokers already saturated | Inspect assignments and broker metrics |
| High lag on one partition | Hot key or skewed distribution | Inspect key histogram; consider salting if semantics allow |
| More producers shrink batch size | Many small producers sending few records per partition | Reuse producers, tune batching |
| Ordering breaks after adding partitions | Keys remap to different partitions | Plan topic migration and keep partitioning strategy consistent |
| Idle threads in Kafka Streams | Fewer tasks than stream threads | Check task count/topology and source partitions |
| Connect tasks do not grow with `tasks.max` | Plugin cannot split source or insufficient partitions | Check connector task configs and source parallelism |
| Consumer lag grows after scaling | Rebalance or insufficient downstream capacity | Inspect rebalance time, connection pools, and processing latency |
| Broker network saturated | Excessive clients/requests or replication traffic | Reduce request overhead, balance replicas/brokers |
| Disk grows sharply after adding partitions/RF | More replicas, segments, and state/changelogs | Recalculate storage, retention, and RF |

## 18. Self-Check Questions

1. Why is a partition the primary unit of parallelism for a consumer group?
2. With a 10-partition topic and a group of 14 consumers, at most how many consumers are assigned partitions?
3. Why does a producer not need a separate instance per partition?
4. How does partition count affect replica count and broker storage?
5. Why is a hot key not solved solely by increasing partition count?
6. How does Kafka Streams distinguish tasks from stream threads?
7. Why does `tasks.max=16` not guarantee Connect runs 16 tasks?
8. How do `batch.size`, `linger.ms`, and compression affect throughput/latency?
9. Why can increasing partition count alter per-key ordering?
10. Which metrics indicate whether consumer lag stems from one hot partition or group-wide under-capacity?

## Conclusion

Balancing Kafka requires sizing partitions, replicas, producer/consumer clients, and application-level concurrency together. Partitions define exploitable parallelism; a consumer group cannot run more active consumers than assigned partitions; Kafka Streams and Connect are further bounded by actual tasks created by topologies/plugins. Producers can write to many partitions from a single instance, while too many small producers can hurt batching and inflate connection/buffer overhead.

Use measured per-partition throughput, key distribution, latency SLOs, replication factor, and headroom to pick initial configurations. Then benchmark one variable at a time, observe per-partition lag/latency, and test failure scenarios. Adding partitions, clients, or threads pays off only when the corresponding bottleneck is confirmed and ordering, durability, and recoverability remain intact.
