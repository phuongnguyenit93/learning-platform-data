# Calculating Write, Read, Replication, and Recovery Bandwidth

Kafka capacity planning does not stop at summing the payload bytes sent by producers. Each record may be written across multiple brokers according to the replication factor, read by multiple independent consumer groups, retained for the retention period, and replicated again after a broker or replica failure. If you only calculate write ingress bandwidth, the cluster may handle normal ingestion yet run out of network, disk, or recovery time when load spikes or a node returns.

A capacity plan should answer four questions:

1. **Write:** how many bytes/records per second do producers send, and how many copies must brokers write?
2. **Read:** how many consumer groups read the entire stream or part of it?
3. **Replication:** how many bytes must brokers transfer between leaders and followers, both during normal operation and when ISRs need to catch up?
4. **Recovery:** if a replica lags or a broker must rebuild data, how much bandwidth is needed to recover within the target window?

The calculations below are an initial model. Final figures must be calibrated by benchmarking on a real workload, because batch size, compression, key distribution, partition placement, TLS, storage, and traffic bursts all affect the result.

## 1. Standardizing Units and Inputs

Before calculating, standardize notation:

| Quantity | Symbol | Unit |
|---|---|---|
| Input event rate | `R` | records/s |
| Average record size before compression | `S` | bytes/record |
| Logical bandwidth | `B_logical` | bytes/s or MB/s |
| Compression size ratio | `C` | ratio, e.g. 0.5 means 50% remaining |
| Record batch bandwidth stored on log | `B_store` | bytes/s |
| Replication factor | `RF` | replicas |
| Consumer groups reading data | `G` | groups |
| Retention | `T` | seconds |
| Target recovery time | `T_recovery` | seconds |

In this lesson, `1 MB = 1,000,000 bytes`, `1 GB = 1,000 MB`, `1 TB = 1,000 GB`. If tools report MiB/GiB/TiB, convert using base 1024; do not mix decimal and binary units in the same calculation.

Record size must include key, value, headers, and relevant framing/serialization overhead. Using only JSON value size will underestimate reality. For workloads with very small records, protocol and request overhead can account for a significant share even when total payload bytes are low.

## 2. Calculating Producer Logical Write Bandwidth

If a producer sends `R` records per second with an average size of `S` bytes per record:

\[
B_{logical} = R \times S
\]

For example, a producer sends 40,000 records/s, averaging 500 bytes per record:

\[
B_{logical} = 40,000 \times 500 = 20,000,000\ bytes/s = 20\ MB/s
\]

This is logical bandwidth before compression. For multiple topics, calculate each topic or workload separately and sum them:

\[
B_{logical,total} = \sum_{i=1}^{n} R_i \times S_i
\]

Do not rely solely on cluster-wide averages. A single topic with large payloads or high bursts can dictate leader broker capacity even when the overall average remains low.

### From Average Bandwidth to Peak Bandwidth

Systems typically experience peak hours, batch jobs, or event bursts. You can model this as:

\[
B_{peak} = B_{average} \times F_{peak}
\]

`F_peak` is a peak factor taken from an actual traffic profile, not a universal constant. For example, with an average of 20 MB/s and a measured peak factor of 2.5, write peak requires provisioning for 50 MB/s logical. If short bursts occur, measure across 1-second, 1-minute, and 5-minute windows; a daily average will not reflect bursts that fill producer buffers or broker request queues.

## 3. Accounting for Compression Impact

Kafka producers compress record batches before sending. Let `C` be the ratio of compressed bytes to uncompressed bytes:

\[
B_{store} = B_{logical} \times C
\]

For example, 20 MB/s logical with compression ratio `C = 0.5`:

\[
B_{store} = 20 \times 0.5 = 10\ MB/s
\]

In this example, the broker receives and stores approximately 10 MB/s of compressed record batches for one leader copy, excluding protocol overhead and other metadata.

Do not assume every payload compresses by 50%. JSON with repeated fields typically compresses better than already-compressed payloads or high-entropy data. Measure `compression-rate-avg` on the producer with representative data. Metric values may be expressed differently depending on client/exporter; verify units before plugging them into formulas.

Compression reduces network and disk bytes at the cost of CPU on producers, brokers, and consumers. If CPU becomes a bottleneck, increasing compression can lower throughput even though fewer bytes are transmitted. Benchmark `none`, `gzip`, `snappy`, `lz4`, or `zstd` for your workload and client/broker versions.

## 4. Calculating Replication Bandwidth by Replication Factor

With replication factor `RF`, each record batch is stored on one leader and `RF - 1` follower replicas. Ignoring overhead, total bytes written to disk across the cluster is approximately:

\[
B_{disk,cluster} = B_{store} \times RF
\]

The replication payload sent from leaders to followers, counted once per replica copy, is approximately:

\[
B_{replication} = B_{store} \times (RF - 1)
\]

For example, with `B_store = 10 MB/s`, `RF = 3`:

- Leader receives producer batches: about 10 MB/s.
- Two followers receive copies: about 20 MB/s total.
- Total disk writes across three replicas: about 30 MB/s.
- Leader-to-follower replication payload: about 20 MB/s cluster-wide.

From a NIC perspective, total bytes sent by leaders for replication and total bytes received by followers are each around 20 MB/s. If you sum both inbound and outbound across every broker, replication traffic can be double-counted. In a capacity plan, specify clearly whether you are counting one-way payload, bytes sent, or bytes received.

`RF` does not mean every broker writes `RF` copies. Each partition has one leader and followers on other brokers; a broker can act as leader for some partitions and follower for others. Per-broker capacity depends on replica placement and leader distribution.

## 5. Calculating Read Bandwidth by Consumer Group

In a traditional consumer group, consumer members within the same group share partitions. If a group reads the entire topic, total data read by the group is roughly one pass of the stream, not multiplied by member count.

Conversely, independent consumer groups typically read the same stream separately. If `G` groups each read the entire topic:

\[
B_{consumer} \approx B_{store} \times G
\]

For example, four independent consumer groups each reading an entire topic with `B_store = 10 MB/s`:

\[
B_{consumer} \approx 10 \times 4 = 40\ MB/s
\]

If a group only reads a subset of topics/partitions or only receives part of the data by upstream design, calculate according to the actual share instead of multiplying the full stream. Filtering on the consumer side usually does not reduce bytes sent by the broker if filtering occurs after fetching.

A group replaying old offsets, re-running batches, or re-reading data can generate additional read traffic. When calculating peak read, add replay workloads on top of regular consuming groups.

### Read Bandwidth and Broker Egress

Consumer fetch traffic is often the largest read load on a broker. With multiple groups, the same record batch can be transmitted multiple times to different groups. Thus, a low write rate does not guarantee low network egress.

For example, a topic writing 10 MB/s compressed with 6 independent consumer groups reading the entire stream:

\[
B_{consumer} = 10 \times 6 = 60\ MB/s
\]

This is estimated egress payload before protocol/TLS overhead. Benchmark to determine whether compression is preserved on the fetch path, fetch batching levels, and consumer distribution across brokers.

## 6. Separating Client and Inter-Broker Network Load

Cluster network capacity needs at least two streams accounted for:

- **Client traffic:** producers sending data to leaders; consumers fetching data from brokers.
- **Inter-broker traffic:** leaders sending replica data to followers; brokers also exchange metadata/control and other operational traffic.

A high-level one-way model:

\[
B_{network,in} \approx B_{producer} + B_{replication,receive}
\]

\[
B_{network,out} \approx B_{consumer} + B_{replication,send}
\]

Here, `B_replication,receive` and `B_replication,send` are both close to `B_store × (RF-1)` at cluster scale in steady state. They are not two distinct payloads; they are the two ends of the same replication stream.

Using the example of 10 MB/s stored write, RF=3, four full-read groups:

| Item | Estimated payload bandwidth |
|---|---:|
| Producer ingress | 10 MB/s |
| Follower replication receive | 20 MB/s |
| Consumer egress | 40 MB/s |
| Leader replication send | 20 MB/s |

The cluster may need about 30 MB/s total inbound and 60 MB/s outbound, excluding overhead. Do not sum 90 MB/s and assign it to a single interface; distribute it across brokers, NICs, and traffic directions.

TLS, TCP/IP, request headers, acknowledgements, retransmissions, cross-rack routing, and administrative traffic add further overhead. Measure the overhead factor on real infrastructure; do not apply a single fixed percentage across every environment.

### Estimating Disk Read and Disk Write

Disk bandwidth is not identical to network bandwidth. Kafka can serve fetches from the OS page cache, so a broker sending 40 MB/s to consumers does not mean the disk physically reads 40 MB/s.

In steady state, total cluster log writes have a baseline of:

\[
B_{disk,write} \approx RF \times B_{store}
\]

Leaders also read logs to serve consumer fetches and follower replication. If most fetches are served from leaders, pre-cache read demand can be estimated as:

\[
B_{read,demand} \approx B_{consumer} + B_{replication}
\]

If `H_cache` is the fraction of bytes served from page cache, physical disk reads can be roughly estimated as:

\[
B_{disk,read} \approx B_{read,demand} \times (1-H_{cache})
\]

This is an approximate planning model, not an exact measurement formula. `H_cache` must be derived from OS/broker metrics and workload behavior; per-request cache hit rate does not necessarily equal per-byte cache hit rate. If consumer fetches are served from followers via replica selection/rack-aware fetching, read load distributes differently between leaders and followers.

Compaction, index access, log recovery, and replica rebuilds add disk reads/writes beyond the baseline. Kafka log appends are primarily sequential writes, but filesystem, page cache, flushing, compaction, and storage hardware determine actual IOPS and latency. Benchmark sequential throughput, random reads, fsync/flush behavior, and disk latency concurrently on production-grade volumes.

## 7. Calculating Storage Capacity by Retention

For a topic using `cleanup.policy=delete`, steady compressed write rate `B_store`, and retention `T` seconds, capacity for one replica is approximately:

\[
D_{one\ replica} = B_{store} \times T
\]

Total log storage cluster-wide:

\[
D_{cluster} = B_{store} \times T \times RF
\]

For multiple topics with different retentions and replication factors:

\[
D_{cluster} = \sum_{i=1}^{n} B_{store,i} \times T_i \times RF_i
\]

Then apply an auxiliary data factor `F_data` for indexes, segments, actual deletion timing, compaction lag, and size variance:

\[
D_{estimate} = D_{cluster} \times F_{data}
\]

Finally, if you want to use at most a fraction `U` of provisioned disk capacity:

\[
D_{provisioned} = \frac{D_{estimate}}{U}
\]

`F_data` and `U` must be chosen from operational experience and benchmarks. For example, `U=0.7` means planning to use 70% of raw capacity, leaving room for recovery, new log segments, compaction, and load fluctuations. This is a planning assumption, not a mandatory Kafka limit.

### 7-Day Storage Calculation Example

Suppose:

- Logical bandwidth: 20 MB/s.
- Post-compression ratio: `C = 0.5`, so `B_store = 10 MB/s`.
- Retention: 7 days = 604,800 seconds.
- Replication factor: 3.
- Auxiliary data factor: `F_data = 1.2`.
- Target disk utilization: `U = 0.7`.

Single-replica storage:

\[
10\ MB/s \times 604,800s = 6,048,000\ MB = 6.048\ TB
\]

Cluster-wide log storage:

\[
6.048\ TB \times 3 = 18.144\ TB
\]

After auxiliary data factor:

\[
18.144\ TB \times 1.2 = 21.7728\ TB
\]

Raw disk to provision at 70% utilization:

\[
21.7728\ TB / 0.7 \approx 31.104\ TB
\]

With 6 brokers and completely balanced distribution, that averages about 5.184 TB raw disk per broker. In practice, account for replica placement, disk log directories, broker skew, and reserve capacity when losing a node; do not base final decisions on simple average division alone.

## 8. Factors That Alter the Retention Formula

### Compacted Topics

With `cleanup.policy=compact`, old data is retained or removed based on keys and compaction state rather than simply `write rate * retention time`. Storage depends on:

- Number of unique keys and current value sizes.
- Update frequency for the same keys.
- Tombstone ratio and `delete.retention.ms`.
- Compaction lag, uncompacted segments, and cleaner throughput.
- Possible use of `compact,delete`.

For compacted topics, benchmark/observe actual log size over time and reserve temporary space for compaction. Do not use a pure delete-retention formula to accurately size compacted topics.

### `retention.bytes` and Segments

`retention.bytes` can cap storage per partition; it is not a cluster-wide limit. `retention.ms`, `segment.bytes`, `segment.ms`, and cleaner/deletion schedules affect when data is actually removed. The active, unclosed segment is not eligible for immediate deletion even when retention thresholds are crossed.

### Tiered Storage

If using tiered storage, separate the local log tier from remote object storage. Local disks may retain only hot data, while remote storage holds long-term data. The capacity plan must additionally account for:

- Local retention and broker cache/hotset.
- Remote object storage based on retention and the remote platform's replication/erasure policy.
- Network egress/ingress between brokers and remote storage.
- Cost of fetching cold data and recovery time when the remote tier is slow.

Do not multiply Kafka's replication factor onto remote storage again if the remote platform already handles its own replication; understand the durability semantics of each layer.

## 9. Distributing Capacity and Bandwidth Across Brokers

Sufficient total cluster capacity does not mean every individual broker has sufficient capacity. A broker may hold replicas for more partitions, lead hot partitions, and serve more consumer fetches than other nodes.

With `N` brokers, an initial average estimate:

\[
B_{broker,avg} = \frac{B_{cluster,total}}{N}
\]

To calculate worst-case, use a skew factor `K_skew` based on leader/replica placement or measurements:

\[
B_{broker,peak} \approx B_{broker,avg} \times K_{skew}
\]

Do not default to `K_skew = 1`. If a broker holds many hot partition leaders or consumer groups connect disproportionately to certain brokers, network/disk load can become unbalanced.

Evaluate separately:

- Producer ingress on leader brokers.
- Disk writes for leader appends and follower replica appends.
- Replication bytes sent/received.
- Consumer egress by group and partition leader.
- Disk reads/page cache hits and network NIC saturation.
- Partition counts, log segment file counts, and request rates.

Rack awareness distributes replicas across failure domains, which can increase cross-rack traffic. When calculating network capacity, separate intra-rack from inter-rack traffic to identify which switches/uplinks could become bottlenecks.

## 10. Calculating Recovery Bandwidth for Lagging Replicas

Distinguish between **catching up a replica that still has old data** and **rebuilding an empty or data-lost replica**.

### Catch-Up After Temporary Follower Offline

If a follower retains its log and was only offline for `T_offline`, the new data generated during that interval is approximately:

\[
D_{backlog} = B_{partition,store} \times T_{offline}
\]

This is the estimated backlog; add any lag that existed prior to going offline and adjust for compaction/retention if applicable.

When the follower returns, it must receive new ongoing data while draining the old backlog. If the goal is to catch up within `T_recovery`:

\[
B_{fetch,required} \approx B_{ongoing} + \frac{D_{backlog}}{T_{recovery}}
\]

`B_ongoing` is the continuous write rate arriving for that replica. If the follower only fetches at the current write rate, its lag stays constant rather than shrinking.

For example, a partition has a write rate of 10 MB/s, a follower is offline for 30 minutes, and needs to catch up in 10 minutes:

\[
D_{backlog} = 10 \times 1,800 = 18,000\ MB = 18\ GB
\]

\[
B_{fetch,required} = 10 + 18,000/600 = 40\ MB/s
\]

The follower needs to fetch about 40 MB/s during recovery: 10 MB/s to keep up with new data and 30 MB/s to clear the backlog in 10 minutes. This is payload rate before overhead, and you must verify the leader has enough disk read and network egress capacity to serve it.

### Rebuilding Empty Replicas or Replacing a Broker with Lost Disks

If a new replica has no valid local log, the amount to copy can be close to the entire partition data assigned to that replica:

\[
D_{rebuild} = \sum_{p \in assigned\ partitions} D_{partition,p}
\]

To rebuild within `T_recovery` while writes continue:

\[
B_{rebuild,required} \approx \frac{D_{rebuild}}{T_{recovery}} + B_{ongoing}
\]

This is a much larger additional load than catching up a briefly offline follower. Multiple simultaneous replica rebuilds can saturate leader disk reads, broker egress, and target disk writes. Limit concurrency/reassignment throttles and reserve headroom for normal client traffic.

## 11. Calculating Consumer Backlog Drain Capacity

Consumer recovery also requires bandwidth. If a consumer group has a backlog `D_backlog` in records or bytes, sustainable processing throughput is `B_process`, while producers continue writing new data at `B_in`:

\[
T_{drain} = \frac{D_{backlog}}{B_{process} - B_{in}}
\]

The formula is only meaningful when `B_process > B_in`. If consumers only process at or below the ingest rate, backlog cannot shrink while producers keep sending.

`D_backlog`, `B_process`, and `B_in` must use identical units: all in records and records/s, or all in bytes and bytes/s. Do not divide a record backlog by throughput in MB/s.

For example, a 900 GB backlog, consumer processing at 50 MB/s, and producer continuing to write at 20 MB/s:

\[
T_{drain} = \frac{900,000\ MB}{50-20\ MB/s} = 30,000s \approx 8.33h
\]

If producers stop, theoretical drain time is `900,000 / 50 = 18,000s`, about 5 hours. Actual time also depends on partition skew, downstream dependencies, retries, transactions, rebalances, and event size.

Offset lag does not always convert directly to bytes. To calculate recovery bandwidth, use byte lag or estimate event age and record size per partition. Compacted or retention-trimmed topics can have offset gaps; `log end offset - committed offset` is not always the exact count of remaining live records.

## 12. Sizing Partitions and Consumer Concurrency

Partition count affects parallelism, metadata, segment files, replication, and load distribution. Partition count should not be chosen solely from broker count.

An initial estimate:

\[
P_{required} = \max\left(
\left\lceil \frac{R_{peak}}{R_{partition,safe}} \right\rceil,
\left\lceil \frac{B_{peak}}{B_{partition,safe}} \right\rceil,
P_{parallelism}
\right)
\]

Where:

- `R_partition,safe` is the sustainable benchmarked records/s per partition with representative payloads and key distribution.
- `B_partition,safe` is the sustainable MB/s per partition.
- `P_parallelism` is the partition count needed to achieve desired consumer concurrency and leader balance.

This is an initial screening formula, not an exact partition calculator. You must inspect partitions per broker, total replicas, leader balance, hot keys, and consumer group counts.

In traditional consumer groups, the maximum number of active consumers for a topic is capped by the number of assigned partitions. Adding consumers beyond the partition count does not increase parallelism for that group. For workloads needing more workers than partitions, Share Groups can distribute records at the record level, but at the cost of ordering trade-offs; do not treat them as a free way to scale parallelism for streams requiring strict per-key ordering.

## 13. Consolidated Capacity Plan Example

Suppose a system has:

- 40,000 events/s, average size 500 bytes.
- Measured compression factor `C = 0.5`.
- `RF = 3`.
- 7-day retention.
- 4 independent consumer groups reading the entire topic.
- 6 brokers, assuming a relatively balanced initial distribution.

| Item | Formula | Estimated result |
|---|---|---:|
| Logical producer write | 40,000 × 500 B | 20 MB/s |
| Stored/compressed write | 20 × 0.5 | 10 MB/s |
| One-way replication payload | 10 × (3−1) | 20 MB/s |
| Total cluster disk write | 10 × 3 | 30 MB/s |
| Consumer egress | 10 × 4 groups | 40 MB/s |
| Total inbound broker payload | Producer 10 + follower receive 20 | 30 MB/s |
| Total outbound broker payload | Consumer 40 + leader replication send 20 | 60 MB/s |
| 7-day log storage, cluster-wide | 10 MB/s × 604,800 × 3 | 18.144 TB |
| Storage with 1.2 auxiliary factor | 18.144 × 1.2 | 21.773 TB |
| Raw disk at 70% utilization | 21.773 / 0.7 | 31.104 TB |

Divided evenly across 6 brokers, raw disk averages about 5.184 TB/broker. Average inbound/outbound across six brokers is 5 MB/s and 10 MB/s per broker respectively, though this is only a theoretical baseline. Brokers hosting more leaders or replicas of hot partitions can run significantly higher.

This example excludes traffic from Schema Registry, Connect, Streams changelogs, remote storage, replays outside the four groups, compaction, and concurrent recovery. Add those workloads as separate rows in the capacity plan table.

## 14. Provisioning Capacity for Broker Loss

A capacity plan should not assume all nodes are always online. When one broker is lost:

- A portion of replicas become unavailable or under-replicated.
- Partition leaders may fail over to other brokers.
- Producer/consumer traffic redistributes.
- Follower replicas may need to catch up when the broker returns.
- If the broker is replaced, replicas on the new node may need to rebuild from leaders.

With `N` brokers and completely uniform load distribution, losing one broker increases average load per surviving broker by a factor of:

\[
F_{N-1} = \frac{N}{N-1}
\]

For example, with 6 brokers, losing one node increases theoretical average load on the 5 remaining nodes by `6/5 = 1.2`, or 20%. However, if the lost node held hot partition leaders, the increase can be larger. Simulate actual placement rather than relying solely on averages.

If a cluster barely has enough capacity in steady state, it may be unable to tolerate a broker failure while simultaneously recovering replicas. Clearly define N+1 headroom: can the cluster continue serving peak workload with one broker offline, or only maintain availability at reduced load?

## 15. Factors That Slow Down Recovery

| Factor | Impact | Metrics to monitor |
|---|---|---|
| Leader disk read saturation | Cannot read replica data fast enough for follower catch-up | Disk read throughput/latency, page cache |
| Slow target disk writes | Replica receives data but cannot append to log fast enough | Disk write latency/IOPS, filesystem queue |
| Network uplink saturation | Replica fetches and client traffic contend for bandwidth | NIC in/out, TCP retransmits, cross-rack traffic |
| Too many replicas recovering at once | Many leaders transmit data simultaneously, causing bursts | `ReplicationBytesOut/In`, fetcher lag, broker request latency |
| Compression/CPU | Decompression/recompression or TLS increases CPU usage | CPU, GC, compression ratio, request handler idle |
| Partition skew | Hot partitions recover more slowly | Per-partition lag, leader/replica placement |
| Slow downstream consumers | Consumer backlog drain misses target | Processing rate, database/API latency, retries |
| Retention/compaction | Segments deleted/compacted while follower catches up change data to recover | Log start/end offsets, cleaner metrics, replica lag |

Replication throttling can protect client traffic by capping recovery speed, at the cost of longer catch-up times. Leaving recovery unthrottled can finish faster but degrade production latency or throughput. Set recovery objectives and client SLOs together.

## 16. Capacity Planning Process

1. List topics, owners, peak records/s, average/peak record sizes, key distribution, and compression.
2. Record replication factor, `min.insync.replicas`, retention, cleanup policy, and partition count per topic.
3. Calculate logical write, stored write, disk write, replication payload, and consumer egress.
4. Calculate storage by retention; separate delete, compacted, and tiered topics.
5. Map leaders/replicas onto brokers and evaluate skew, rack traffic, and per-node disk/NIC load.
6. Model single-broker loss, offline follower catch-up, replica rebuilds, and consumer backlog drain.
7. Define headroom for peak bursts, recovery, and maintenance; avoid running at 100% of benchmarked capacity.
8. Run benchmarks with representative payloads, compression, RF, consumer groups, and failure scenarios.
9. Reconcile forecasts against actual `BytesIn/Out`, replication bytes, disk I/O, consumer lag, and recovery times.
10. Update the model whenever traffic, retention, group counts, or schemas/payloads change.

## 17. Metrics to Collect for Model Calibration

### Producer and Broker

- Producer `record-send-rate`, `record-size-avg`, `compression-rate-avg`, `request-latency-avg`, retries, and buffer waits.
- Broker `BytesInPerSec`, `BytesOutPerSec`, `MessagesInPerSec`.
- `ReplicationBytesInPerSec`, `ReplicationBytesOutPerSec`.
- Produce/Fetch request rate and request latency per broker.
- Disk read/write throughput, latency, IOPS, page cache, and filesystem usage.
- NIC throughput by direction, interface, and rack.

### Consumer and Recovery

- Consumer `records-consumed-rate`, fetch rate/bytes, records lag, and event age.
- Processing completion rate, downstream latency, and retry count.
- Replica fetcher lag, ISR shrink/expand, under-replicated partitions.
- Recovery duration, replica bytes copied, and catch-up rate.
- Changelog/Streams restore throughput if workloads use stateful Kafka Streams.

Exact JMX metric names vary by Kafka version and exporter. Verify counter/gauge/meter types and units before calculating rates. Do not add `BytesInPerSec` and `ReplicationBytesInPerSec` if an aggregate metric already includes replication traffic; check MBean definitions to avoid double-counting.

## 18. Capacity Validation Checklist

- [ ] Calculate write rate from actual records/s and serialized record size.
- [ ] Measure compression ratio using representative payloads.
- [ ] Calculate replication disk/network based on each topic's RF.
- [ ] Add read traffic for each independent consumer group; do not multiply by members within the same group.
- [ ] Separate client traffic and inter-broker traffic, inbound and outbound.
- [ ] Calculate retention per topic, including RF and cleanup policy.
- [ ] Separate compacted/tiered storage from simple delete-retention formulas.
- [ ] Check disk, NIC, and leader/replica skew per broker.
- [ ] Calculate follower catch-up and full replica rebuild against target recovery time.
- [ ] Calculate consumer drain time while producers continue writing.
- [ ] Simulate single-broker loss and maintenance windows.
- [ ] Keep headroom for bursts, replication recovery, and compaction.
- [ ] Benchmark throughput/latency in steady state and during concurrent recovery.
- [ ] Update the capacity plan with production measurements instead of keeping initial assumptions static.

## References

- [Apache Kafka Design: Replication, log retention, and consumer model](https://kafka.apache.org/documentation/#design)
- [Apache Kafka Broker Configs: Log retention and replication](https://kafka.apache.org/documentation/#brokerconfigs)
- [Apache Kafka Monitoring: BrokerTopicMetrics and replication metrics](https://kafka.apache.org/documentation/#monitoring)
- [Apache Kafka Performance Tools](https://kafka.apache.org/documentation/#basic_ops_performance)

Kafka capacity must simultaneously account for writes, reads, replication, storage, and recovery. Replication factor increases disk writes and inter-broker traffic; each independent consumer group adds read egress; retention determines stored capacity; and recovery requires bandwidth above ongoing write rates to drain backlogs. When the model is calculated per topic, mapped per broker, and validated via benchmarks and failure tests, the cluster will have enough headroom to serve peak traffic and recover from incidents.
