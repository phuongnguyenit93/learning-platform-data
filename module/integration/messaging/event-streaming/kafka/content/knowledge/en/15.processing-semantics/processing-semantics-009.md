# Trade-offs Between Latency, Durability, Availability, and Cost

## Objectives

There is no single Kafka configuration optimal for every workload. Increasing replication, waiting for more replicas to acknowledge, and setting longer retention protect data but increase network traffic, storage, and sometimes latency. Reducing acknowledgments or allowing out-of-sync leader elections can keep a system running during certain incidents, but increases the risk of losing records. Batching and compression improve throughput, yet can increase wait time or CPU usage.

This lesson provides a framework to evaluate four often-conflicting goals: latency, durability, availability, and cost. You will use producer, topic, broker, and KRaft settings to design profiles around SLOs rather than picking parameters in isolation.

After this lesson, you will be able to:

- Distinguish latency, durability, availability, and cost in a Kafka pipeline.
- Explain the impact of `acks`, replication factor, ISR, and `min.insync.replicas`.
- Evaluate the trade-offs between clean/unclean leader election and continued write availability.
- Choose `batch.size`, `linger.ms`, compression, and retention based on workload.
- Separate the KRaft controller quorum from data partition ISRs.
- Design profiles for critical data, standard events, and loss-tolerant telemetry.
- Build benchmarks and SLOs to validate real-world configurations.

## 1. Four goals to balance

| Goal | Question to answer | Typical metrics monitored |
|---|---|---|
| Latency | How long does a record take from producer send to acknowledgment and consumer processing? | Produce latency p50/p95/p99, request latency, queue time, event-to-process delay |
| Durability | When a broker, disk, or network fails, does acknowledged data survive? | RF, ISR, under-replicated partitions, min ISR, producer errors, recovery time |
| Availability | Can producers/consumers continue reading and writing when a node or failure domain fails? | Partition availability, offline partitions, ISR size, controller quorum health, error rate |
| Cost | How much storage, network, CPU, memory, and operational effort are needed to meet SLOs? | Disk usage, network bytes, CPU, broker count, partition count, retention footprint |

These goals are not completely independent. For example, `acks=all` increases write durability but can cause producer errors when the ISR is insufficient. Increasing replication factor adds copies but increases storage and replication traffic. Increasing `linger.ms` can improve batching and throughput while adding wait time during low traffic.

```mermaid
flowchart TD
    SLO[SLOs and data criticality]
    SLO --> L[Latency]
    SLO --> D[Durability]
    SLO --> A[Availability]
    SLO --> C[Cost]
    L --> P[Producer batching, compression, acks]
    D --> R[Replication factor, ISR, min.insync.replicas]
    A --> F[Failure domains, leader election, KRaft quorum]
    C --> O[Storage, network, CPU, partitions, retention]
    P --> V[Benchmark and observe]
    R --> V
    F --> V
    O --> V
```

Before picking settings, determine which record types can tolerate loss, reprocessing, or delay. A good configuration meets those requirements at an acceptable cost.

## 2. Latency: delay from producer to consumer

Latency is not solely broker write time. The total time an event spends traversing the system can include:

1. Serialization, partitioning, and producer buffer wait time.
2. Batch accumulation wait time (`linger.ms`).
3. Network transit time from producer to broker.
4. Leader append time and waiting for replica acknowledgments.
5. Consumer fetch, business processing, and offset commit time.

Therefore, when discussing "Kafka latency", specify whether you are measuring produce request latency, broker acknowledgment time, or end-to-end event latency.

### 2.1. `acks` and acknowledgment time

`acks` determines what acknowledgment level the producer waits for from the broker:

| Value | Behavior | Trade-off |
|---|---|---|
| `acks=0` | Producer does not wait for broker acknowledgment | Low producer-side latency, but unknown whether broker received the record; high data-loss risk |
| `acks=1` | Leader confirms after appending to its local log | Usually faster than `all`, but leader may fail before followers replicate the record |
| `acks=all` (`-1`) | Leader waits for all replicas currently in ISR to confirm | Increases durability; confirmation time depends on the slowest replica in ISR and network |

`acks=all` does not mean waiting for every assigned replica regardless of state. It waits for all replicas currently in the ISR. `min.insync.replicas` specifies the minimum ISR count required to accept writes with `acks=all`; these two settings must be designed together.

For example: a partition has RF=3, ISR consists of brokers 1, 2, 3. With `acks=all`, the producer waits for all three ISRs to confirm. If broker 3 drops out of ISR leaving brokers 1 and 2, the producer waits only for those two current replicas, provided that count satisfies `min.insync.replicas`.

With `acks=1`, the producer may receive an acknowledgment from the leader before followers finish replicating. However, the record is not necessarily visible to consumers immediately: Kafka only exposes records to consumers after replication across the current ISR meets min ISR conditions. If the leader fails before followers receive the record, producer success still cannot prevent data loss on failover. `acks=0` is weaker still because the producer does not wait for any broker acknowledgment.

### 2.2. Batching and latency

Settings that commonly affect producer wait times:

| Setting | Impact when increased |
|---|---|
| `linger.ms` | Allows larger batches and lowers request rates; increases wait time for partial batches |
| `batch.size` | Permits larger batches; requires sufficient buffering and per-partition traffic to utilize |
| `compression.type` | Reduces transmitted/stored bytes; can increase CPU and compression/decompression time |
| `buffer.memory` | Absorbs bursts better; does not speed up brokers and increases memory footprint |

Under high traffic, batches usually fill before linger expires. Under low traffic, `linger.ms` can contribute noticeably to latency. Never increase `linger.ms` solely to get bigger batches; measure p99 latency and `batch-size-avg` together.

### 2.3. `acks=all` and tail latency

With `acks=all`, acknowledgment time is affected by the slowest replica in the ISR. A single broker with slow disks, congested cross-zone networking, or overloaded CPU can spike p95/p99 produce latency even when the leader is healthy.

Do not arbitrarily remove slow replicas from the ISR just to lower latency. Doing so reduces the number of copies protecting data and can violate `min.insync.replicas`. Investigate disk I/O, network, throttling, and broker load first.

## 3. Durability: protecting acknowledged records

Durability depends on replica count, sync state, acknowledgment policy, and how leaders are elected after failures.

### 3.1. Replication factor

Replication factor (RF) is the number of replicas assigned to each partition:

| RF | Copies | Notes |
|---:|---:|---|
| 1 | 1 | No standby replicas; broker failure can make partition unavailable or lose data if storage is lost |
| 2 | 2 | One extra copy, but fault tolerance depends on which broker fails and min ISR |
| 3 | 3 | Standard production setting; can survive one broker failure if replicas are well distributed and ISR remains sufficient |
| 5 | 5 | Increases copies and tolerance for multiple failures in some topologies, while heavily raising storage/network and acknowledgment fan-out |

RF=3 does not guarantee three copies stay in sync automatically. A replica can lag and drop out of the ISR. Durability of acknowledged records also depends on producer `acks`, the ISR at write time, and leader election settings.

### 3.2. `min.insync.replicas`

`min.insync.replicas` (min ISR) is the minimum number of in-sync replicas required for a broker to accept a produce request with `acks=all`.

Typical configuration for critical topics:

```text
replication.factor = 3
min.insync.replicas = 2
producer acks = all
```

Behavior:

- ISR has 3 replicas: writes succeed; leader waits for all 3 replicas currently in ISR.
- One replica fails, 2 remain in ISR: writes still succeed; leader waits for both replicas in ISR.
- Only 1 remains in ISR: broker rejects `acks=all` writes because min ISR is unmet.

This choice prioritizes durability: the system halts writes when only one replica remains rather than accepting writes onto a single copy. Once a replica recovers and ISR reaches at least 2, producers can resume writing.

`min.insync.replicas` is not the voter count of the KRaft controller quorum. It is a write policy for data partitions; the controller quorum is a separate metadata consensus mechanism.

### 3.3. Clean and unclean leader election

When a leader fails, Kafka must elect a new replica as leader:

- Clean leader election selects a replica from the ISR. That replica has kept up with the log under ISR criteria and is safer for committed data.
- Unclean leader election permits electing a replica outside the ISR if no ISR remains available. The partition may recover faster, yet the new leader may lack previously acknowledged records.

In Kafka 4.1, `unclean.leader.election.enable` defaults to `false`. For durability-first systems, keep this setting disabled to avoid electing out-of-sync replicas as leaders. If enabling unclean election, explicitly accept the risk of data loss.

Versions supporting Eligible Leader Replicas (ELR) may consider a dedicated eligible replica set according to version rules before falling back to unclean election. ELR does not imply all non-ISR replicas are safe leaders; when operating clusters with ELR, monitor ELR status and follow version-specific documentation.

Do not confuse "partition has no leader" with "Kafka is broken". When no ISR is available and unclean election is disabled, partitions may remain temporarily unavailable to protect data. This is a deliberate trade-off between availability and consistency/durability.

### 3.4. Idempotent producers and transactions

`enable.idempotence=true` lets brokers identify retries from the same producer using producer IDs and sequence numbers, avoiding retry duplicates within the producer session's guarantee scope.

Idempotence does not create transactions across external databases or APIs outside Kafka. When atomic consume-transform-produce within Kafka is required, use a transactional producer, `transactional.id`, `sendOffsetsToTransaction()`, and downstream consumers with `isolation.level=read_committed`.

If outcomes reside in databases or external services, use idempotency keys, inbox/outbox, or appropriate target-system transactions. Never treat `acks=all` as an end-to-end exactly-once guarantee for the entire application.

### 3.5. Acknowledgment is not per-record fsync

Brokers append records to logs using the OS page cache; Kafka does not call `fsync` to physical storage per record before every acknowledgment by default. `acks=all` confirms under replication/ISR semantics rather than promising every replica flushed each record to physical platters/flash. Real-world durability still depends on replication, failure domains, OS, filesystem, storage controller write caches, and hardware quality. Do not enable synchronous per-message flushing merely to replace replication; thoroughly benchmark throughput and latency if changing broker flush policies.

## 4. Availability: continuing service during failures

Availability spans multiple layers: broker data plane, partition leaders, controller quorum, consumer groups, and external dependencies.

### 4.1. Broker and partition availability

Higher RF provides more replicas eligible to become leaders after failures. However, to continue writing with `acks=all`, the ISR must retain at least `min.insync.replicas`. An RF=3/min ISR=2 setup usually continues accepting writes after losing one replica, yet stops writing if only one in-sync replica remains.

When designing, answer two separate questions:

- How many replicas are needed to retain data?
- How many replicas are acceptable for continuing writes when part of the cluster fails?

Setting a low min ISR increases write availability but lowers protection. Setting a high min ISR raises safety requirements but can reduce write availability during broker maintenance or outages.

### 4.2. Rack awareness and failure domains

If all three replicas sit on the same rack or in the same availability zone, an outage in that failure domain can take down all three replicas despite RF=3.

Assign distinct `broker.rack` values per rack/AZ and use rack-aware replica assignment to spread replicas across failure domains:

```properties
# On broker in AZ A
broker.rack=az-a

# On broker in AZ B
broker.rack=az-b

# On broker in AZ C
broker.rack=az-c
```

With three AZs and RF=3, the goal is one replica per AZ for each partition if the cluster has sufficient brokers and rack-aware assignment is applied. Verify actual replica assignments; setting `broker.rack` alone does not automatically rebalance existing topics or guarantee placement if the topology lacks capacity.

Cross-AZ replication improves zone fault tolerance while increasing network latency and data transfer costs. Measure cross-zone latency and calculate network costs when deploying brokers across multiple AZs.

### 4.3. KRaft controller quorum is a separate layer

The KRaft controller quorum manages metadata and elects the controller leader. With three controller voters, a majority of two voters is needed to maintain quorum. Spread controllers across distinct failure domains.

Data partition ISR and KRaft controller quorum solve two separate concerns:

| Mechanism | Protects | When too few members remain |
|---|---|---|
| Partition ISR | Data replicas for each partition | `acks=all` writes may be rejected below min ISR; partitions may lose available leaders |
| KRaft controller quorum | Metadata log and cluster coordination | Cannot commit quorum-required metadata changes or elect a new controller leader |

Losing controller quorum does not mean all brokers immediately stop serving all data requests; brokers can continue some data-plane operations using existing metadata. Still, the cluster cannot manage metadata updates or perform normal leadership recovery until quorum is restored. Thus, the controller quorum remains critical to overall availability.

### 4.4. Consumer availability

Consumer groups require active members and stable assignments. Adding consumers scales concurrency only up to the subscribed partition count. If a consumer restarts repeatedly or exceeds `max.poll.interval.ms`, group rebalances occur and throughput can drop.

To improve consumer availability:

- Run multiple instances across different failure domains.
- Keep `group.id` stable and configure graceful shutdown.
- Choose suitable assignors/rebalance protocols to minimize pauses when membership changes.
- Disable auto commit when processing asynchronously or needing tight offset control.
- Design idempotent consumers so reprocessing after restarts is safe.

## 5. Cost: storage, network, CPU, and operations

### 5.1. Storage by replication factor and retention

Simple estimate:

`Approximate storage = ingress bytes/second × retention seconds × replication factor`

For example, a topic averaging 10 MB/s ingress, 7-day retention, and RF=3:

```text
10 MB/s × 86,400 s/day × 7 days × 3
= 18,144,000 MB
≈ 18.1 TB (decimal units)
```

This estimates raw record capacity across replicas, excluding index/segment overhead, filesystem overhead, compression, traffic spikes, headroom, and backups. Compression can reduce actual disk usage depending on payloads.

Increasing retention from 7 to 14 days nearly doubles storage if ingress and compression ratios remain constant. Increasing RF from 3 to 5 increases replica storage by roughly 5/3x.

### 5.2. Network replication

Producers send one record to the leader; the leader replicates it to followers. With RF=3, each record is stored on three replicas, requiring the cluster to transfer data for two follower copies (ignoring protocol overhead, batching, and compression).

Cross-rack/AZ replication generates network traffic and potential data transfer fees. Size network capacity for peak ingress, replication factor, compression ratio, fetch traffic, consumer traffic, and recovery/reassignment bursts when brokers return.

### 5.3. CPU and compression

Compression reduces network and disk bytes, while requiring producers/brokers/consumers to spend CPU compressing/decompressing. `lz4` or `snappy` generally favor speed; `zstd` or `gzip` can achieve higher compression ratios depending on data and CPU budgets.

Never pick an algorithm by name alone. Benchmark with realistic payloads and measure CPU, network bytes, disk usage, compression ratio, and p99 latency.

### 5.4. Partitions and operational cost

Each partition adds logs, indexes, metadata, files/segments, and replication/leader management work. Too many partitions can increase:

- Memory and metadata managed by brokers/controllers.
- File descriptors, log segments, and recovery overhead.
- Replica fetch streams and request volume.
- Consumer group rebalance times and state recovery effort.
- Monitoring, ACL, quota, and lifecycle management overhead.

Do not create partitions merely "to have more consumers". Calculate target throughput, message sizes, per-partition processing capacity, and broker limits before choosing partition counts.

### 5.5. Retention and compaction

Retention is simultaneously a replay capability decision and a cost decision:

- Longer retention enables replays/backfills and incident investigations at higher storage cost.
- Shorter retention saves storage but risks losing replay ability during prolonged consumer outages.
- Compaction retains the latest value per key, fitting changelogs/state; it does not preserve full event history like append-only retention.
- Tiered storage (when deployed and supported by your version) can lower long-term storage cost, though re-read costs, latency, and remote storage operations must be factored in.

Do not set retention based solely on disk space. Evaluate audit, replay, legal, sensitive-data rules, and maximum tolerable downstream outage durations.

## 6. Configuration trade-off matrix

| Decision | Increases protection/throughput | Increases cost or risk |
|---|---|---|
| RF from 1 to 3 | More copies, higher broker resilience | Storage and replication network scale roughly with RF |
| `min.insync.replicas` from 1 to 2 | Prevents `acks=all` writes when only 1 ISR remains | Write availability drops if ISR falls below 2 |
| `acks=1` to `acks=all` | Producer waits for more replicas | Higher tail latency and replica/network dependency |
| Disabling unclean leader election | Prevents electing out-of-sync replicas as leaders | Partitions may become unavailable when no ISR remains |
| Increasing `linger.ms` | Larger batches, lower request rate, potentially higher throughput | Increases queueing latency for partial batches |
| Increasing `batch.size` | Can improve compression ratio and throughput | Increases per-active-partition buffer/memory usage |
| Enabling compression | Lowers network and disk bytes | Increases compression/decompression CPU |
| Increasing retention | Extends replay/audit window | Increases storage and backup footprint |
| Multi-AZ replica placement | Better zone fault tolerance | Higher cross-AZ latency and network cost |
| Increasing partition count | Higher parallelism potential | Higher metadata, file, replication, and rebalance overhead |

## 7. Reference profiles

The profiles below are starting points for benchmarking, not rigid standards. Final configurations must reflect SLOs, failure models, traffic, and Kafka version.

### 7.1. Critical data: orders, payments, ledgers

Prioritizes durability and recoverability:

```properties
# Producer
acks=all
enable.idempotence=true
compression.type=zstd
linger.ms=5

# Topic creation option (not a topic config)
replication.factor=3
# Topic config
min.insync.replicas=2

# Broker
unclean.leader.election.enable=false
```

In this profile, `replication.factor=3` is a topic-creation option, not a producer property or alterable topic config. `min.insync.replicas` is a topic/broker config; `unclean.leader.election.enable` is managed at the broker/topic scope supported by your Kafka version.

Additional design notes:

- Spread replicas across three racks/AZs if topology permits.
- Use a transactional producer when atomic consume-transform-produce inside Kafka is needed.
- For databases, use inbox/outbox or idempotency keys to handle duplicates.
- Set retention per replay/audit needs with appropriate backups.
- Alert on ISR below min ISR, offline partitions, or prolonged under-replicated partitions.

Consequence: when ISR drops to one replica, `acks=all` writes are rejected. This is intentional to avoid acknowledging records on a single copy.

### 7.2. Standard events: notifications, workflows, integrations

Prioritizes balanced latency, durability, and cost:

```properties
# Producer
acks=all
enable.idempotence=true
compression.type=lz4
linger.ms=5

# Topic creation option (not a topic config)
replication.factor=3
# Topic config
min.insync.replicas=2

# Broker
unclean.leader.election.enable=false
```

This profile resembles the critical-data profile in durability; differences mainly lie in retention, schemas, downstream idempotency, and latency SLAs. Benchmark `lz4` against `zstd` or adjust `linger.ms` if throughput/latency demands differ.

### 7.3. Partially loss-tolerant telemetry

For non-critical metrics or telemetry, throughput and cost can be prioritized:

```properties
# Producer: this choice accepts weaker guarantees
acks=1
compression.type=lz4
linger.ms=10

# Topic: example still keeps replicas for broker recovery
replication.factor=2
```

`replication.factor` is a topic-creation parameter, not a producer property. `min.insync.replicas` is checked only when producers use `acks=all`; it adds no protection for an `acks=1` profile. `acks=1` does not wait for followers; records can be lost if the leader fails before replication. Choose this only when sources can re-emit, data can be regenerated, or partial loss is acceptable. If telemetry is the sole input for safety, billing, or audit decisions, do not use this profile.

### 7.4. Low-latency flows

Prioritizes minimizing wait time:

```properties
acks=1
linger.ms=0
compression.type=none
```

This profile trims waiting/compression overhead at the expense of durability compared to `acks=all`. If data still requires protection, keep `acks=all` and proper RF/min ISR, then optimize networking, broker placement, batching, and compression via benchmarks. Never trade away durability for a few milliseconds if the business cannot afford data loss.

## 8. Configuring and verifying via Kafka CLI

Creating a sample production topic with RF=3 and min ISR=2:

```bash
bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic commerce.orders.events.v1 \
  --partitions 12 \
  --replication-factor 3 \
  --config min.insync.replicas=2 \
  --config retention.ms=604800000
```

This command requires a cluster with enough brokers to place three replicas per partition. `unclean.leader.election.enable` is a broker/topic setting depending on version and should align with cluster policy; inspect effective configurations rather than assuming local file settings apply cluster-wide.

Inspecting replica assignments and ISR:

```bash
bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe --topic commerce.orders.events.v1
```

Inspecting topic configs:

```bash
bin/kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name commerce.orders.events.v1 \
  --describe
```

Inspect broker configs via deployment manifests or configuration tools, especially:

```properties
unclean.leader.election.enable=false
broker.rack=az-a
```

`broker.rack` must differ per failure domain on each broker. Verify actual assignments distribute replicas as required.

## 9. SLOs and benchmarks before finalizing settings

Do not measure average throughput alone. For each profile, define:

| Area | Example SLO / criteria to establish |
|---|---|
| Latency | p95/p99 produce acknowledgment and event-to-consumer processing |
| Durability | Broker/AZ failure tolerance; whether loss of acknowledged records is acceptable |
| Availability | Target tolerable downtime for partitions/producers/consumers |
| Capacity | Peak records/s, MB/s, record sizes, and burst durations |
| Recovery | Follower catch-up time and broker/partition recovery duration |
| Cost | Monthly storage, cross-zone network, brokers/CPU, and operations |

Benchmark procedure:

1. Use payloads, key distributions, and partition counts close to real workloads.
2. Establish baselines for producer throughput, p50/p95/p99, consumer lag, and broker CPU/network/disk.
3. Vary one parameter at a time: `acks`, RF/min ISR, `linger.ms`, `batch.size`, compression, and retention.
4. Simulate broker loss or follower lag in a test environment; observe producer errors and ISR.
5. Simulate losing a failure domain if the environment allows; verify rack awareness and controller quorum.
6. Measure replica catch-up time after the broker returns.
7. Calculate storage and network costs at peak traffic, not merely average.
8. Sign off configurations with data owners against SLOs; archive benchmark results for post-upgrade comparisons.

### 9.1. Key metrics

| Metric | What it evaluates |
|---|---|
| Producer `request-latency-avg/max` | Request latency to brokers |
| Producer `record-queue-time-avg/max` | Time records wait in producer queues |
| Producer `batch-size-avg` and `records-per-request-avg` | Batching efficiency |
| Producer `compression-rate-avg` | Compression effectiveness |
| Broker `UnderReplicatedPartitions` | Partitions lacking full in-sync replicas |
| Broker `UnderMinIsrPartitionCount` | Partitions with ISR below min ISR |
| Broker `IsrShrinksPerSec` / `IsrExpandsPerSec` | Rate of ISR membership changes |
| Broker `OfflinePartitionsCount` | Partitions lacking an available leader |
| Consumer `records-lag-max` | Maximum consumer lag across partitions |
| KRaft quorum status/replication lag | Health of controller metadata quorum |

Metric names and MBeans can vary by Kafka version; verify against monitoring docs for your deployed version. Alert on sustained thresholds and SLOs rather than transient single spikes.

## 10. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| RF=3 means every record always has three synced copies | Replicas can lag and leave ISR; check ISR at write time |
| `acks=all` always waits for every assigned replica | It waits for replicas currently in ISR; min ISR sets the minimum write threshold |
| `min.insync.replicas=2` forces producers to wait for two replicas | Producers still need `acks=all`; min ISR is the broker acceptance threshold |
| `acks=1` means records are safely stored cluster-wide | Only the leader confirmed; records can be lost if the leader fails before replication |
| `acks=all` equals exactly-once | It strengthens write durability; idempotence/transactions handle duplicates and atomicity in their scopes |
| Increasing RF always increases availability | RF adds copies, yet ISR/leader availability is still required; high min ISR can reject writes on failures |
| Enabling unclean leader election increases durability | It favors availability and risks losing records absent on the elected replica |
| Three controller voters equal three topic ISRs | Controller quorum protects metadata; ISR protects partition logs |
| Increasing linger always boosts throughput for free | It can increase latency, especially under low traffic or few records per partition |
| Compression always makes systems faster | Compression trims network/disk bytes while consuming CPU and potentially adding latency |
| Zero lag means zero backlog | Consumers might commit early while internal worker queues still hold unfinished work |

## 11. Labs and self-check

### Lab A — Comparing `acks` and min ISR

Run on a lab cluster with at least three brokers:

1. Create topic `tradeoff-lab` with one partition, RF=3, and `min.insync.replicas=2`.
2. Send records using `acks=all`, `enable.idempotence=true`; confirm success while ISR has three replicas.
3. Stop one follower per lab procedures and wait until ISR shrinks to two replicas.
4. Keep sending records; observe the producer still succeeds with two ISRs.
5. In an isolated test environment, shrink ISR below two; observe produce errors with `acks=all`.
6. Restore the broker, wait for ISR to return to three, and confirm writes resume.
7. Repeat with `acks=1` to compare acknowledgment conditions; do not use critical data.

### Lab B — Measuring batching, compression, and latency

1. Send the same payload set with `linger.ms=0`, `5`, and `20`.
2. Keep partition count and key distribution constant.
3. Compare `batch-size-avg`, `records-per-request-avg`, throughput, and p99 latency.
4. Repeat with `compression.type=none`, `lz4`, and `zstd`.
5. Record CPU, network bytes, disk bytes, and compression ratios.
6. Select the configuration meeting latency SLOs and target capacity.

### Lab C — Estimating cost

1. Assume 5 MB/s ingress, 14-day retention, and RF=3.
2. Compute raw storage needed across replicas.
3. Add headroom for indexes, segments, traffic peaks, and recovery.
4. Estimate replication traffic and cross-AZ transfers.
5. Compare RF=2 vs. RF=3 and 7/14/30-day retention.
6. Write recommendations for data owners stating clearly what data may be lost or must be replayed.

### Self-check questions

1. Which stages contribute to end-to-end latency beyond broker log append?
2. How do `acks=1` and `acks=all` differ in durability?
3. Why must `acks=all` be paired with `min.insync.replicas`?
4. With RF=3/min ISR=2, how does an `acks=all` producer behave when ISR drops to one replica?
5. What does unclean leader election trade off?
6. How does rack awareness help during an availability zone outage?
7. How does the KRaft controller quorum differ from partition ISRs?
8. Why does increasing RF raise both storage and network traffic?
9. How do `linger.ms` and compression impact throughput, latency, and CPU?
10. Why is zero lag insufficient proof of zero processing backlog?
11. Which metrics should be benchmarked before locking in a production profile?

## Conclusion

Kafka has no single configuration that simultaneously maximizes latency, durability, availability, and cost efficiency. Start from acceptable data loss, tolerable outage durations, and latency SLOs. Combine `acks`, RF, ISR, and min ISR to define durability; distribute replicas and controllers across failure domains for availability; tune batching/compression to balance latency and throughput; and size storage/network/CPU around retention and realistic load. Finally, benchmark both normal and failure scenarios to verify that your chosen trade-offs actually satisfy requirements.

## References

- [Apache Kafka 4.1 — Design: Replication, ISR and durability](https://kafka.apache.org/41/design/design/#replication)
- [Apache Kafka 4.1 — Producer configuration](https://kafka.apache.org/41/generated/producer_config.html)
- [Apache Kafka 4.1 — Broker configuration](https://kafka.apache.org/41/configuration/broker-configs/)
- [Apache Kafka 4.1 — Topic-level configuration](https://kafka.apache.org/41/configuration/topic-configs/)
- [Apache Kafka 4.1 — Monitoring](https://kafka.apache.org/41/operations/monitoring/)
- [Apache Kafka 4.1 — KRaft operations](https://kafka.apache.org/41/operations/kraft/)
