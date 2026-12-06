# Calculating Storage Capacity by Retention, Replication, and Compression Ratio

Kafka capacity planning begins with the amount of data actually written to the log and how long that data must be retained. From there, you factor in the impact of compression, replication count, partition distribution, indexes/segments, and required headroom.

A calculation that simply multiplies payload size by retention days usually misses critical factors. Payloads are serialized into records, producers may compress in batches, brokers store multiple replicas, retention is enforced at the segment level, and storage usage across brokers is not always balanced. This lesson builds a calculation model from individual topics and then aggregates it into cluster capacity and per-broker disk capacity.

## 1. Capacity Planning Objectives

After this lesson, learners will be able to:

- Estimate incoming data rate from records/second and serialized record size.
- Measure and apply a compression ratio based on real workloads.
- Calculate storage from `retention.ms`, `retention.bytes`, partition count, and replication factor.
- Distinguish between the size of one logical log copy and total replica storage across the cluster.
- Estimate disk capacity per broker, including headroom and broker failure tolerance.
- Evaluate the impact of segments, log compaction, tiered storage, network, and throughput.
- Validate forecasts using JMX metrics, log directories, and test run results.

Storage calculations do not replace capacity testing. After forecasting capacity, run load tests with record sizes, codecs, batches, partitions, retention, and replication close to production.

## 2. Quantities to Collect

Before calculating, build a per-topic inventory. Each topic can have different traffic, retention, compression, and replication.

| Quantity | Symbol | Unit | Meaning |
|---|---|---|---|
| Record rate | lambda | record/s | Number of records generated per second |
| Serialized record size | S | byte/record | Key, value, headers, and related framing |
| Uncompressed data ingress | R | byte/s | lambda times S |
| Compression ratio | C | dimensionless | Compressed bytes / uncompressed bytes |
| Compressed data rate | D | byte/s | R times C |
| Time-based retention | T | seconds | Log retention duration |
| Partition count | P | partitions | Number of partitions in the topic |
| Size-based retention | B | byte/partition | Maximum log size per partition |
| Replication factor | RF | replicas | Number of replicas per partition |
| Broker count | N | brokers | Number of brokers storing replicas |
| Overhead factor | H | dimensionless | Indexes, segments, metadata, and measured overhead |
| Growth factor | G | dimensionless | Expected traffic growth and cleanup lag |
| Distribution skew factor | K | dimensionless | Allowance for partition/broker skew |
| Target disk utilization | U | ratio | Maximum planned disk ratio used for projected data |

**Compression ratio convention in this lesson:** C = compressed_bytes / uncompressed_bytes. For example, C = 0.40 means compressed data is 40% of its original size, equivalent to a 60% reduction. This definition avoids confusion with a 2.5:1 compression ratio notation.

### 2.1. Measuring Record Size Correctly

Do not use JSON character count alone or business object size as record size. You must count post-serializer data, including:

- Serialized key.
- Serialized value.
- Record headers.
- Schema/envelope metadata if present.
- Record/batch framing and related overhead.

If record sizes vary unevenly, take a traffic-weighted average and also check p95/p99. A few very large records can alter batch size, memory, and network usage even if they barely change the average size.

### 2.2. Using Average and Peak Traffic Appropriately

- Use average traffic over the retention window to calculate multi-day log storage.
- Use peak or p95/p99 throughput to verify network, disk I/O, CPU, and burst-handling capacity.
- Use forecasted growth rate to estimate future demand.

Do not multiply a few-second peak across all retention days if the peak is not sustained. Doing so can vastly overestimate storage. Conversely, using only a monthly average can miss peak days or seasonal spikes.

## 3. Calculating Data Ingress Rate

For a single topic:

~~~text
R = lambda * S
~~~

Where:

- lambda: records generated per second.
- S: serialized record size in bytes.
- R: uncompressed byte rate.

For example, with 8,000 records/second and an average record size of 2,000 bytes:

~~~text
R = 8,000 * 2,000
  = 16,000,000 byte/s
  = 16 MB/s
~~~

Use consistent units. In this lesson, MB, GB, and TB are decimal units: 1 MB = 1,000,000 bytes; 1 TB = 1,000,000,000,000 bytes. If operational tools display MiB/GiB/TiB, convert units before comparing against disk sizes.

For multiple topics, calculate each topic separately and sum the rates:

~~~text
R_cluster = R_topic_1 + R_topic_2 + ... + R_topic_n
~~~

Do not add consumer groups to the storage write rate. Consumer groups increase the amount of data brokers must serve over the network, but they do not create additional persisted log copies in Kafka.

## 4. Measuring Compression Ratio

### 4.1. Formula

~~~text
C = compressed_bytes / uncompressed_bytes

D = R * C
~~~

Example:

~~~text
R = 16 MB/s
C = 0.40

D = 16 * 0.40
  = 6.4 MB/s
~~~

Kafka stores record batches. Producers compress batches rather than compressing each record independently, so compression efficiency depends on batch size, `linger.ms`, repetitive data, and payload entropy.

### 4.2. Codecs

| Codec | Practical characteristics to evaluate |
|---|---|
| none | No compression; lower CPU but requires more network and disk |
| gzip | Can compress well, but typically consumes more CPU |
| snappy | Fast compression/decompression; ratio depends on data |
| lz4 | Often well-suited for high-throughput, low-latency workloads |
| zstd | Can achieve strong compression ratios; CPU depends on compression level |

No single compression ratio applies to every topic. JSON with repeated fields compresses differently from images, binary files, encrypted payloads, or random data.

Take samples from production/staging using the same serializer, key/value, headers, batch size, codec, compression level, and planned producer settings. Record:

- Uncompressed bytes.
- Compressed bytes.
- Compression ratio.
- Producer and broker CPU.
- Produce latency.
- Network throughput.
- Actual log size after writing.

You can use the producer's `compression-rate-avg` metric to track trends, but when building a capacity model, reconcile it against actual batch sizes and log sizes on disk. Do not assume a single client metric always equals the exact on-disk byte ratio of a topic.

### 4.3. Producer and Broker Configuration

Producer example:

~~~properties
compression.type=zstd
linger.ms=20
batch.size=65536
~~~

`batch.size` is in bytes. `linger.ms` adds wait time to accumulate records into a batch; this can improve compression but also affects latency. Benchmark changes to each parameter using a real workload.

At the topic level, `compression.type=producer` preserves the codec used by the producer. If the topic is configured with a different codec, the broker may have to decompress and recompress batches according to the requested codec. Account for both CPU and network impacts of recompression if used.

Example topic preserving producer codec:

~~~properties
compression.type=producer
~~~

Different producer and topic compression settings do not guarantee the broker stores the exact bytes sent by the producer. Verify broker/topic configuration and measure log size after writing.

## 5. Calculating Single-Log Capacity by Retention

### 5.1. Time-Based Retention

If a topic uses `cleanup.policy=delete` and retains data for T seconds:

~~~text
L_time = D * T
~~~

Using the example above with 7-day retention:

~~~text
T = 7 * 24 * 60 * 60
  = 604,800 seconds

L_time = 6.4 MB/s * 604,800 s
       = 3,870,720 MB
       = 3,870.72 GB
       = 3.87072 TB
~~~

This is the approximate capacity of one logical log before multiplying by the replication factor and adding overhead.

### 5.2. Size-Based Retention

`retention.bytes` is a per-partition limit. If a topic has P partitions and a limit of B bytes per partition:

~~~text
L_size = P * B
~~~

For example, a topic with 48 partitions and `retention.bytes=100 GB` per partition:

~~~text
L_size = 48 * 100 GB
       = 4,800 GB
       = 4.8 TB
~~~

This is the total size limit for one logical log of the topic, assuming relatively even traffic distribution and timely cleanup.

If you only set `retention.bytes` on a topic, do not mistake it for a topic-wide limit. Multiply by the partition count to estimate the topic limit.

### 5.3. When Both `retention.ms` and `retention.bytes` Are Configured

With `cleanup.policy=delete`, Kafka deletes old segments when either the time limit or size limit is reached. You can estimate retained capacity by whichever limit is hit first:

~~~text
L_logical ~= min(D * T, P * B)
~~~

This formula assumes traffic is nearly evenly distributed across partitions. For partition j with compressed data rate D_j and limit B_j, the more detailed formula is:

~~~text
L_logical ~= sum(j = 1..P, min(D_j * T, B_j))
~~~

When D_j = D/P and B_j = B for all partitions, the detailed formula simplifies to `min(D*T, P*B)`.

If either limit is `-1`, treat that limit as disabled.

Example:

- Compressed rate: 6.4 MB/s.
- Retention time: 7 days.
- Partitions: 48.
- `retention.bytes`: 100 GB/partition.

We have:

~~~text
L_time = 3.87072 TB
L_size = 4.8 TB

L_logical ~= min(3.87072, 4.8)
          = 3.87072 TB
~~~

In this example, time-based retention is reached before the size limit.

If `retention.bytes=50 GB`:

~~~text
L_size = 48 * 50 GB = 2.4 TB

L_logical ~= min(3.87072, 2.4)
          = 2.4 TB
~~~

In that case, the size limit causes older data to be deleted before 7 days. If business requirements mandate full 7-day replay, do not set a size limit lower than the actual data volume generated over 7 days.

### 5.4. Record Distribution Across Partitions

The formula `D * T / P` assumes traffic is evenly divided. In reality, skew can occur due to:

- Keys with differing popularity.
- Certain keys generating more events.
- Producers omitting keys or using an unsuitable partitioner.
- One partition receiving a heavier workload due to data partitioning design.

If one partition receives twice the average traffic, it can hit `retention.bytes` earlier. Inspect bytes in and log size per partition. The skew factor in the broker sizing section accounts for this imbalance.

Retention must also cover potential consumer downtime, incident detection/resolution time, and replay/backfill duration. If retention is shorter than outage plus recovery time, consumers may lose the ability to re-read required data.

## 6. Distinguishing Logical Log and Replica Capacity

The replication factor is the number of copies of each partition, including leader and followers. If a topic has logical log size L_logical and replication factor RF:

~~~text
L_physical_cluster = L_logical * RF
~~~

Example:

~~~text
L_logical = 3.87072 TB
RF = 3

L_physical_cluster = 3.87072 * 3
                   = 11.61216 TB
~~~

Thus:

- One logical log copy: about 3.87 TB.
- Total replicas across the cluster: about 11.61 TB.

A replication factor of 3 does not mean a topic has 3x logical data when consumers read it. It means Kafka stores three replicas to increase fault tolerance and availability.

`min.insync.replicas` and producer `acks` govern write acknowledgement conditions and the ability to continue writing when replicas fail; they do not create additional physical copies beyond the replication factor. Use RF to calculate copy count, then check `min.insync.replicas` separately for durability/availability.

### 6.1. Replica Distribution Across Brokers

Suppose a cluster has 6 brokers and a topic has 48 partitions with replication factor 3:

~~~text
Total partition replicas = 48 * 3 = 144

Average replicas per broker = 144 / 6 = 24
~~~

If evenly distributed:

~~~text
Average capacity per broker
= 11.61216 TB / 6
= 1.93536 TB
~~~

This is only the baseline log capacity. It does not yet include indexes, segments, metadata, growth, and headroom.

### 6.2. Rack Awareness

If rack fault tolerance is required, configure broker racks and distribute replicas across independent racks. RF=3 across three brokers in the same rack does not protect data against a full-rack failure.

The capacity model must verify:

- Number of brokers per rack.
- Number of replicas for each partition per rack.
- Remaining disk capacity after losing a broker or rack.
- Ability to place replicas when the cluster is in a degraded state.

Do not simply divide total capacity by broker count and conclude every broker has enough disk. Replica placement and leader load can be uneven.

## 7. From Log Size to Required Disk Provisioning

Log size calculated from retention is the baseline data. Actual disks need additional space for indexes, segments, metadata, growth, and unallocated margin because disks should not be filled to 100%.

### 7.1. Provisioning Margin Factors

| Factor | Example | Used for |
|---|---:|---|
| Overhead H | 1.10 | Indexes, segments, metadata, and observed overhead |
| Growth G | 1.25 | 25% traffic growth during planning horizon and cleanup lag |
| Skew K | 1.15 | Uneven partition/leader/replica distribution |
| Target utilization U | 0.70 | Use at most 70% of provisioned disk for projected data |

The values above are illustrative assumptions. Replace them with measurements from an actual cluster. Topics with many small partitions and small segments can have higher index/segment overhead ratios than topics with fewer large partitions. If D is already the traffic forecast for the target planning year/period, set G=1 to avoid double-counting growth.

### 7.2. Per-Broker Disk Capacity Formula

With N homogeneous brokers:

~~~text
Base_per_broker = L_physical_cluster / N

Required_disk_per_broker
  = Base_per_broker * H * G * K / U
~~~

In the example:

~~~text
Base_per_broker = 11.61216 / 6
                = 1.93536 TB

Required_disk_per_broker
  = 1.93536 * 1.10 * 1.25 * 1.15 / 0.70
  ~= 4.37 TB
~~~

Under these assumptions, each broker needs roughly 4.37 TB of physical disk to stay at or below 70% target utilization under normal conditions.

If 5 TB drives are chosen per broker, 70% utilization equals 3.5 TB, which exceeds the data multiplied by overhead, growth, and skew (about 3.06 TB). A 5 TB drive satisfies normal sizing in this example.

### 7.3. Allowance for Losing One Broker

If the cluster must still have enough space to rebuild replicas after losing one broker, calculate capacity across the remaining brokers:

~~~text
Base_after_one_broker_loss
  = L_physical_cluster / (N - 1)

Required_disk_survivor
  = Base_after_one_broker_loss * H * G * K / U
~~~

With 6 brokers:

~~~text
Base_after_one_broker_loss
  = 11.61216 / 5
  = 2.322432 TB

Required_disk_survivor
  = 2.322432 * 1.10 * 1.25 * 1.15 / 0.70
  ~= 5.25 TB
~~~

If full replica restoration is required while one broker is down, each surviving broker needs about 5.25 TB of physical disk under the chosen assumptions. This is higher than normal sizing.

You could choose 6 TB disks per broker in this example to provide headroom for a single-broker loss. However, you must verify rack placement, throughput limits, and whether replicas can be placed across the remaining brokers.

The N-1 condition is only feasible if enough independent brokers/racks remain to place each partition's replicas; the number of remaining brokers must be at least RF, and rack placement must permit valid replica distribution.

Not every system needs to rebuild all replicas immediately during broker downtime. Document the recovery objective explicitly: whether the cluster only needs to keep serving during a broker loss, or must restore full replication factor before the maintenance window ends.

### 7.4. Brokers with Different Disk Sizes

If brokers have different disk sizes or replica placements, do not use average division. Calculate per broker:

~~~text
Required_disk_broker_i
  = (replica_bytes_broker_i
     * H_i
     * G_i
     * K_i) / U_i
~~~

Then inspect the broker with the highest requirement and test broker/rack loss scenarios. A cluster with large total disk capacity can still fill up a single broker if leader/replica placement is skewed.

## 8. Worked Example: The `orders` Topic

Suppose an e-commerce system has an `orders` topic with these parameters:

| Parameter | Value |
|---|---:|
| Average record rate | 8,000 record/s |
| Serialized record size | 2,000 bytes |
| Compression ratio | 0.40 |
| Retention | 7 days |
| Partitions | 48 |
| Replication factor | 3 |
| Brokers | 6 |
| Overhead factor | 1.10 |
| Growth factor | 1.25 |
| Skew factor | 1.15 |
| Target disk utilization | 70% |

### 8.1. Data Rate

~~~text
R = 8,000 * 2,000
  = 16 MB/s

D = 16 * 0.40
  = 6.4 MB/s
~~~

### 8.2. Single-Log Capacity Over 7 Days

~~~text
T = 604,800 seconds

L_logical = 6.4 * 604,800
          = 3,870,720 MB
          = 3.87072 TB
~~~

### 8.3. Average Capacity Per Partition

~~~text
L_partition = 3.87072 TB / 48
            = 0.08064 TB
            = 80.64 GB
~~~

Each partition holds roughly 80.64 GB for a single replica assuming evenly distributed traffic.

### 8.4. Cluster-Wide Capacity After Replication

~~~text
L_physical_cluster = 3.87072 * 3
                   = 11.61216 TB
~~~

### 8.5. Average Capacity Per Broker

~~~text
Base_per_broker = 11.61216 / 6
                = 1.93536 TB
~~~

### 8.6. Required Disk Provisioning

~~~text
Required_disk_per_broker
  = 1.93536 * 1.10 * 1.25 * 1.15 / 0.70
  ~= 4.37 TB
~~~

If it must tolerate one broker loss and still rebuild replicas:

~~~text
Required_disk_after_one_loss
  = 11.61216 / 5 * 1.10 * 1.25 * 1.15 / 0.70
  ~= 5.25 TB per surviving broker
~~~

This result covers only the `orders` topic. If the cluster also has payment, audit, retry, DLQ, Kafka Connect internal topics, and Kafka Streams changelog/repartition topics, calculate them separately and add them to the cluster total.

## 9. Multi-Topic Model

In production, each topic needs its own calculation row.

| Topic | Uncompressed rate | Compression ratio | Retention | Partitions | RF |
|---|---:|---:|---:|---:|---:|
| orders | 16 MB/s | 0.40 | 7 days | 48 | 3 |
| payments | 4 MB/s | 0.50 | 14 days | 24 | 3 |
| audit-events | 2 MB/s | 0.60 | 30 days | 24 | 2 |
| orders-dlq | 0.1 MB/s | 0.50 | 14 days | 12 | 2 |

For each topic:

1. Calculate compressed rate D_i = R_i * C_i.
2. Calculate logical log capacity from retention time and size cap.
3. Multiply by the topic's replication factor.
4. Sum across topics for cluster-wide replica capacity.
5. Add internal topics and required overhead.
6. Distribute replicas onto brokers according to actual rack/partition assignment.

General formula for topics using delete retention:

~~~text
L_i = min(D_i * T_i, P_i * B_i)

L_cluster = sum(L_i * RF_i)
~~~

If `retention.bytes=-1`, omit the size cap from `min`. If `retention.ms=-1`, omit the time limit. If a topic uses compaction, do not apply the time-retention formula like a delete topic; see the log compaction section.

### 9.1. Spreadsheet Model

You can create the following columns:

| Column | Content | Formula |
|---|---|---|
| A | Topic | Input |
| B | Records/s | Input |
| C | Serialized bytes/record | Input |
| D | Raw MB/s | B*C/1000000 |
| E | Compression factor | Input |
| F | Compressed MB/s | D*E |
| G | Retention seconds | Input |
| H | Partition count | Input |
| I | Retention bytes/partition | Input or -1 |
| J | Logical TB | MIN(F*G, H*I/1000000)/1000000 if both limits are enabled; I is bytes/partition |
| K | Replication factor | Input |
| L | Cluster physical TB | J*K |

In the spreadsheet formula, `F*G` is in MB while `I` is in bytes/partition; therefore `H*I` must be converted to MB before taking `MIN`. When `retention.ms` or `retention.bytes` is unlimited, handle it separately instead of passing `-1` directly into `MIN`.

### 9.2. Internal Topics to Include

A real application cluster typically also includes:

- `__consumer_offsets`.
- Kafka Streams changelog topics.
- Kafka Streams repartition topics.
- Kafka Connect config, offset, and status topics.
- Retry topics and dead-letter topics.
- Topics for audit or replay.

Streams changelog and repartition topics can have heavy traffic depending on the topology. Do not estimate them as an arbitrary percentage of input topics; measure or estimate per processor/store and retention policy.

## 10. Retention, Segments, and Cleanup in Practice

### 10.1. `retention.ms`

Time limit for retaining logs under the delete policy. Example for 7 days:

~~~properties
cleanup.policy=delete
retention.ms=604800000
retention.bytes=-1
~~~

The value `604800000` is 7 days in milliseconds.

`retention.ms` is not a guarantee that a record will be deleted at the exact instant it expires. Kafka deletes by segment, so actual retention time and storage can exceed the theoretical threshold for a period.

### 10.2. `retention.bytes`

Per-partition log size limit:

~~~properties
retention.bytes=107374182400
~~~

The value above equals 100 GiB per partition. For a 48-partition topic, the theoretical total limit is 4,800 GiB for one logical log copy given suitable traffic and distribution.

### 10.3. Segment Size and Segment Time

Kafka manages logs in segments. Common configurations:

~~~properties
segment.bytes=1073741824
segment.ms=604800000
~~~

`segment.bytes` caps segment size; `segment.ms` forces log rolling by time. Retention and cleanup operate at the file/segment level, so:

- Large segments reduce file count but make retention granularity coarser.
- Small segments make cleanup more responsive but increase file and index counts.
- Many partitions with small segments increase file/index overhead.
- The active segment is not deleted like a closed segment.

Do not reduce `segment.bytes` solely to try to shrink storage. Consider file count, indexes, filesystem limits, and operational manageability.

### 10.4. `cleanup.policy=compact`

Log compaction retains the latest value per key instead of deleting data purely by age. Consequently, the size of a compacted topic depends on:

- Number of surviving keys.
- Size of the latest value per key.
- Key update rate.
- Proportion of segments eligible for compaction.
- Cleaner throughput and compaction lag.
- Tombstones and `delete.retention.ms`.

A compacted topic can have high write traffic yet stable storage if the number of unique keys is small. Conversely, if unique keys keep growing, state storage grows as well.

Do not use `ingress bytes/s * retention days` as the sole forecast for a compacted topic. Estimate the working set from the number of keys and current value sizes, plus uncompacted log tail and tombstones.

### 10.5. `compact,delete`

A topic can combine both policies:

~~~properties
cleanup.policy=compact,delete
~~~

Compaction retains the latest state per key; delete removes segments based on retention time/size. Both behaviors must be understood when determining replay window and required storage.

### 10.6. Tiered Storage

If remote/tiered storage is enabled, separate:

- Local log capacity on brokers.
- Remote object storage capacity.
- Local retention (`local.retention.ms`, `local.retention.bytes`).
- Overall topic retention (`retention.ms`, `retention.bytes`).
- Remote read, write, request, and network costs.

Local disk can be smaller than total retention if older segments are offloaded to remote storage. However, remote storage still requires capacity, lifecycle policies, access cost accounting, and recovery testing. Do not treat local disk capacity as the total data footprint stored by the system.

In Kafka 4.4, tiered storage requires a configured `RemoteStorageManager` implementation; Kafka does not bundle a production-ready object store implementation out of the box. The 4.4 documentation also notes that tiered storage does not yet support compacted topics, so verify version limitations before choosing topic policies.

## 11. Impact of Replication on Network and Disk Throughput

Replication does not only increase disk space. Every new record written to the leader must be transmitted to follower replicas.

With compressed data rate D and replication factor RF, estimated cluster-wide replication traffic is:

~~~text
Replication traffic ~= D * (RF - 1)
~~~

This is an estimate of copy traffic for a balanced data stream, not a substitute for measuring `ReplicationBytesInPerSec`/`ReplicationBytesOutPerSec` on each broker.

Example:

~~~text
D = 6.4 MB/s
RF = 3

Replication traffic ~= 6.4 * (3 - 1)
                    = 12.8 MB/s
~~~

In addition to replication traffic, there are:

- Producer clients sending data to leaders.
- Consumer groups fetching data.
- Multiple consumer groups potentially reading the same topic.
- Replica reassignment and recovery traffic.
- Inter-broker control/metadata traffic.
- TLS overhead and request/response overhead.

### 11.1. Estimating Network Egress

If G consumer groups each read the entire topic at roughly the write rate:

~~~text
Client fetch traffic ~= D * G
Replication egress ~= D * (RF - 1)

Approximate broker egress
  ~= Client fetch traffic + Replication egress
~~~

This is only a cluster-wide estimate. Individual brokers can experience different loads depending on leader placement, consumer fetch locality, and replica assignment.

Do not multiply D by RF and call the entire sum network egress. `RF - 1` represents the additional follower copies per record; client fetch traffic is a separate component.

### 11.2. Disk Write Throughput

Total bytes written across all replicas is approximately:

~~~text
Cluster disk write throughput ~= D * RF
~~~

Actual distribution depends on leader/follower placement, replication, log append, index updates, flushing, and the filesystem. When benchmarking, monitor disk write latency, IOPS, and throughput on every broker.

### 11.3. Replica Rebuild and Reassignment

When a broker is lost or partitions are reassigned, network/disk I/O can spike during recovery. Capacity planning should include headroom for:

- Replica catch-up.
- Partition reassignment.
- Broker rolling restarts.
- Consumer replay.
- Backfills and batch ingestion.

Do not run large reassignments concurrently with peak traffic if the cluster lacks disk/network headroom.

## 12. Impact of Partition Count

Partition count affects both throughput and storage.

Increasing partitions can help:

- Increase producer/consumer parallelism.
- Spread leaders and replicas across more brokers.
- Increase concurrent processing capacity.

However, increasing partitions also increases:

- Number of log directories and segments.
- Indexes and file handles.
- Metadata and controller overhead.
- Leader election and reassignment work.
- Startup, recovery, and rebalance times.
- Number of tasks/state stores in Kafka Streams.

If a topic has total logical log size L and P partitions, the average size per partition is:

~~~text
L_partition = L / P
~~~

This is an average. A hot key can make one partition much larger.

Choose partition count based on target throughput, required consumer concurrency, key distribution, and operational limits. Do not increase partitions solely to increase retention or reduce disk utilization.

## 13. Validating with Kafka Metrics

Capacity models must be compared against real measurements.

### 13.1. Broker Metrics

Monitor:

| Metric/MBean | Used for |
|---|---|
| BytesInPerSec | Bytes received by broker from clients |
| BytesOutPerSec | Bytes sent by broker to clients |
| ReplicationBytesInPerSec | Bytes received by broker from other replicas |
| ReplicationBytesOutPerSec | Bytes sent by broker to other replicas |
| kafka.log:type=Log,name=Size | Partition log size on disk |
| RetentionSizeInPercent | Utilization relative to `retention.bytes` |
| NumLogSegments | Number of segments in a partition |
| LogStartOffset | Earliest offset remaining in the log |
| UnderReplicatedPartitions | Partitions below full ISR |
| OfflinePartitionsCount | Offline partitions |

`RetentionSizeInPercent` can exceed 100% if cleanup is delayed. For topics using tiered storage, this local metric may not reflect total remote storage.

### 13.2. Producer Metrics

Monitor:

- `record-send-rate`.
- `record-size-avg`.
- `compression-rate-avg`.
- `request-latency-avg/max`.
- `record-error-rate`.
- `record-retry-rate`.
- `buffer-available-bytes`.

These metrics verify whether producers are sending at the forecasted throughput, whether batches are large enough for compression, and whether brokers are keeping up.

### 13.3. Measuring Actual Log Size

You can use Kafka CLI tools to inspect partition replicas and log directories.

Describe topic and replicas:

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --topic orders
~~~

View topic configuration:

~~~bash
bin/kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --entity-type topics \
  --entity-name orders \
  --describe
~~~

Inspect broker log directories:

~~~bash
bin/kafka-log-dirs.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --broker-list 1,2,3
~~~

Run commands with the appropriate bootstrap address, ACL permissions, and Kafka version. When the cluster uses TLS/SASL, pass the corresponding client properties.

### 13.4. Comparing Forecast vs. Reality

After a period of stable operation, record:

- Ingress bytes/s per topic.
- Compression ratio.
- Hourly/daily disk growth.
- Log size per partition.
- Total replica bytes per broker.
- Disk utilization.
- Retention cleanup delay.
- Replication bytes and reassignment traffic.

Calculate error:

~~~text
Sizing error (%) =
  (Measured storage - Predicted storage)
  / Predicted storage * 100
~~~

If the error is large, re-examine serialized record size, codec, batching, retention, partition skew, internal topics, and replica placement. Do not simply add disk using a generic multiplier without understanding the root cause of the discrepancy.

## 14. Capacity Alerts

Alerts should reflect disk-fill trends and potential space exhaustion before retention cleanup or broker recovery runs into trouble.

| Alert | Reference condition | Meaning |
|---|---|---|
| BrokerDiskUsageHigh | Disk usage exceeds operational threshold | Broker is running low on headroom |
| BrokerDiskGrowthFast | Abnormally fast disk growth | Traffic surge or retention cleanup falling behind |
| TopicRetentionNearLimit | Partition approaching `retention.bytes` | Topic may delete data earlier than intended |
| PartitionSizeSkew | Largest partition deviates widely from median | Uneven key/traffic distribution |
| RetentionCleanupDelayed | `RetentionSizeInPercent` persistently above 100% | Cleanup lagging or segments ineligible for deletion |
| ReplicationRecoveryRisk | Disk headroom insufficient for replica recovery | Broker failure could prevent full RF restoration |
| RemoteStorageGrowth | Remote object bytes growing rapidly | Remote storage cost or quota may exceed forecast |

Thresholds such as 70%, 80%, or 90% should be chosen based on disk growth rate, incident response time, disk provisioning lead time, and recovery plans. A broker growing 1% per day warrants a different response from one growing 10% per hour.

### 14.1. Estimating Time-to-Full

If a disk has `FreeBytes` remaining and grows at an average of `GrowthBytesPerSecond`:

~~~text
Time_to_full = FreeBytes / GrowthBytesPerSecond
~~~

Example:

~~~text
FreeBytes = 600 GB
GrowthBytesPerDay = 120 GB

Time_to_full = 600 / 120
             = 5 days
~~~

Use the growth rate over a recent window and check longer-term trends. If retention cleanup is about to free segments, a linear projection may be pessimistic; if traffic is accelerating, it may be optimistic. Alert on both time-to-full and current utilization.

## 15. Storage Capacity Planning Process

A repeatable process for each topic:

1. **Classify topic:** `delete`, `compact`, or `compact,delete`; determine whether data needs replay.
2. **Measure ingress:** records/s and serialized bytes/record during normal days, peaks, and seasonal events.
3. **Measure compression:** benchmark codecs, batching, and producer/broker settings.
4. **Choose retention:** determine replay window, consumer SLA, and `retention.bytes` if needed.
5. **Calculate logical log:** compute storage for one copy by retention time/size.
6. **Calculate replication:** multiply by RF and verify rack placement.
7. **Add overhead:** indexes, segments, metadata, internal topics, and miscellaneous growth.
8. **Provision for growth:** apply traffic forecast, retention cleanup lag, and skew.
9. **Select disks:** size per broker and for broker/rack loss scenarios.
10. **Verify throughput:** network, disk I/O, compression/decompression CPU, and consumer fetch.
11. **Benchmark:** run load tests with production-like configuration.
12. **Track variance:** compare actual disk growth against forecast and tune factors.

## 16. Lab: Calculating Storage Capacity for the `orders` Topic

### Objective

Create a sizing worksheet for the `orders` topic, varying retention, compression, and replication factor to observe their impact on cluster storage.

### Step 1: Collect Sample Data

Use a simulated workload or anonymized data. Measure record rate and serialized record size. Record average, p95, and peak traffic.

### Step 2: Measure Compression

Test with `none`, `lz4`, and `zstd`. Keep data, serializer, keys, headers, and batch settings identical. Compare compression ratio, CPU, and latency.

### Step 3: Build the Worksheet

Enter:

- Record rate.
- Serialized bytes/record.
- Compression factor.
- Retention days.
- Partition count.
- Replication factor.
- Broker count.
- Overhead/growth/skew factors.
- Target disk utilization.

Calculate R, D, L_logical, L_physical_cluster, and required disk per broker.

### Step 4: Vary Retention

Compare 1 day, 7 days, and 30 days. Observe how storage scales linearly when traffic and compression remain constant.

### Step 5: Vary Replication

Compare RF=1, RF=2, and RF=3. Record total cluster disk and estimated replication traffic.

### Step 6: Vary Compression

Test C=1.0, C=0.6, C=0.4, and C=0.25. These are hypothetical values to observe formula behavior; use measured numbers for actual sizing.

### Step 7: Test `retention.bytes`

Set a per-partition limit and compare `P * retention.bytes` against `D * T`. Determine which limit is reached first.

### Step 8: Simulate Broker Loss

Recalculate average storage when surviving brokers drop from 6 to 5. Determine whether disk headroom is sufficient to rebuild replicas.

### Step 9: Reconcile with Kafka

Create the topic in a lab cluster and produce records with the chosen compression setting. Monitor log directory size and broker metrics while running.

### Step 10: Write Findings

Document:

- Forecasted logical bytes.
- Total physical bytes per RF.
- Disk provisioning needed per broker.
- Error between forecast and actual measurement.
- Suitable codec balancing throughput and CPU.
- Retention behavior and partition skew.
- Broker failure scenarios tested.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using payload size only | Misses key, headers, serializer, and record overhead | Measure actual serialized records |
| Using a default compression ratio | Inaccurate disk forecast | Benchmark with real data and batching |
| Forgetting to multiply by replication factor | Insufficient disk for follower replicas | Calculate total replica bytes |
| Confusing `retention.bytes` as a topic-wide cap | Underestimates storage with many partitions | Multiply by partition count |
| Using time retention for compacted topics | Over- or under-forecasts storage | Estimate working set by key count and compaction |
| Dividing storage evenly across brokers | Ignores partition/leader skew | Inspect per-broker log size and apply skew factor |
| Not provisioning for broker failure | Insufficient space to rebuild replicas | Size for N-1 or rack-loss scenarios |
| Sizing storage only | Brokers can still saturate network or disk I/O | Calculate throughput and replication traffic |
| Ignoring segments/indexes | Actual disk exceeds raw log data | Measure overhead and retention cleanup |
| Omitting internal topics | Insufficient capacity for Streams/Connect | Inventory all topics |
| Using short peaks across full retention | Over-provisions storage | Use retention-window average; use peak for throughput |
| Using only an average | Misses seasonality and bursts | Use forecasts, p95/p99, and growth factor |
| Ignoring tiered storage | Confuses local disk with total data footprint | Size local and remote tiers separately |
| Never re-measuring post-deployment | Model quickly becomes stale | Periodically compare forecast with disk growth |

## 18. Production Checklist

- [ ] Complete inventory of topics and internal topics.
- [ ] Recorded records/s and serialized bytes/record.
- [ ] Measured average, peak, and seasonal traffic.
- [ ] Benchmarked compression on representative data.
- [ ] Defined `compression.type` on producers and topics.
- [ ] Chosen `retention.ms` based on replay needs.
- [ ] Chosen `retention.bytes` per partition if size capping is needed.
- [ ] Defined `cleanup.policy` per topic.
- [ ] Calculated logical capacity per topic.
- [ ] Multiplied by replication factor for physical bytes.
- [ ] Verified rack awareness and replica placement.
- [ ] Added index, segment, and internal topic overhead.
- [ ] Provisioned for growth, skew, and retention cleanup lag.
- [ ] Calculated per-broker capacity and N-1 failure scenario.
- [ ] Kept disk utilization below operational target.
- [ ] Verified replication network and client fetch throughput.
- [ ] Verified disk IOPS, latency, and write throughput.
- [ ] Monitored log size and retention size percent.
- [ ] Monitored disk growth and time-to-full.
- [ ] Sized local/remote capacity separately if using tiered storage.
- [ ] Benchmarked before onboarding production workloads onto the cluster.
- [ ] Reconciled sizing forecasts with periodic measurements.

## 19. References

- [Apache Kafka 4.4 – Topic Configs](https://kafka.apache.org/44/configuration/topic-configs/)
- [Apache Kafka 4.4 – Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/)
- [Apache Kafka 4.4 – Monitoring](https://kafka.apache.org/44/operations/monitoring/)
- [Apache Kafka 4.4 – Log Compaction](https://kafka.apache.org/44/design/design/#compaction)
- [Apache Kafka 4.4 – Tiered Storage](https://kafka.apache.org/44/operations/tiered-storage/)

Kafka capacity planning combines data volume, retention duration, compression, replication, and replica distribution. Calculating per topic avoids applying a single generic factor across heterogeneous workloads; validating with log sizes, broker metrics, and benchmarks ensures the model reflects the actual running cluster.
