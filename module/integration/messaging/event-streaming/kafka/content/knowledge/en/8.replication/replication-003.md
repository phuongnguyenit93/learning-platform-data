# Follower fetch mechanism and replication lag

## Lesson objectives

Kafka replicates a partition's data from the leader to follower replicas. Followers actively send fetch requests to the leader to retrieve new records, append them to their local logs, and update replication progress. Understanding the follower fetch flow explains ISR, high watermark, replica lag, and why a producer using `acks=all` sometimes has to wait longer or gets rejected.

After this lesson, you will be able to:

- Describe the lifecycle of a fetch request from a follower to the partition leader.
- Distinguish log end offset (LEO), high watermark (HW), and replica lag.
- Explain how a follower catches up with the leader and the conditions for maintaining ISR.
- Identify the impact of slow followers on `acks=all`, `min.insync.replicas`, and write availability.
- Understand replication fetch parameters and considerations for tuning them.
- Observe replica state using CLI, broker metrics, and logs.
- Isolate lag causes due to network, disk, CPU, configuration, or unbalanced load.

## 1. Leader and follower model of a partition

Each partition has one leader replica and can have multiple follower replicas. Producers send records to the partition leader; followers do not accept direct writes from producers, instead copying records from the leader.

For example, topic `orders` with a replication factor of 3:

```text
Topic: orders, Partition: 0

Broker 1                 Broker 2                 Broker 3
LEADER                   FOLLOWER                 FOLLOWER
LEO = 120                LEO = 118                LEO = 120
   |                         ^                        ^
   |------ records ----------|------------------------|
             follower fetch
```

LEO is the next position to be written in the log. For instance, `LEO=120` means the offsets already appended in the log lie before position 120; it does not mean a record at offset 120 already exists. In the diagram, the follower on Broker 2 is lagging behind the leader by two offsets.

Replicas of the same partition store the same sequence of records and the same logical offsets. Placing replicas across multiple brokers allows the partition to keep operating when a broker fails, depending on ISR state and leader election policy.

## 2. How does follower fetch work?

### 2.1. Followers actively pull data

Kafka uses a follower-pull model: follower replicas send fetch requests to the broker hosting the leader. The leader returns records starting from the offset requested by the follower. The follower appends received records to its local log and continues fetching as needed.

Basic flow:

```text
Producer                 Leader replica              Follower replica
   |                           |                            |
   |---- Produce records ----->|                            |
   |                           | append to local log         |
   |                           |                            |
   |                           |<---- Fetch(offset=LEO) -----|
   |                           |                            |
   |                           |----- records + HW --------->|
   |                           |                            | append records
   |                           |                            | advance local LEO
   |                           |<---- next Fetch ------------|
```

The follower fetcher runs on the broker and manages pulling data for partitions whose replicas reside on that broker. This is an internal broker-to-broker replication stream; it is separate from fetches by consumer applications.

### 2.2. Fetch offset indicates how far the follower has data

A follower typically requests data starting at its local log end offset. If the follower has `LEO=118`, the next fetch request asks for data starting at offset 118. The leader returns the missing records from that position if available.

After the follower receives and appends records, its LEO advances. On the next fetch, the follower sends the new offset so the leader knows the progress the follower has achieved.

Example:

```text
Time A:
  Leader LEO   = 125
  Follower LEO = 120
  Follower fetches from offset 120

Leader returns records at offsets 120..124

Time B after append:
  Leader LEO   = 125
  Follower LEO = 125
  Follower has caught up with the log at that point
```

This is a simplified example assuming no new records are appended while the follower processes the response. Under real load, the leader can keep receiving records, so the follower must fetch repeatedly to keep up.

### 2.3. Fetch requests can wait for data

Followers do not have to send a request for every single record. A fetch request can ask for a minimum amount of data and wait up to a maximum duration. This reduces small requests and batches data efficiently.

Related broker parameters:

| Configuration | Role |
|---|---|
| `replica.fetch.min.bytes` | Minimum bytes the follower wants to receive before the leader responds, if possible |
| `replica.fetch.wait.max.ms` | Maximum time a fetch request can wait for data |
| `replica.fetch.max.bytes` | Target byte limit for fetched data per partition |
| `replica.fetch.response.max.bytes` | Total size limit for a replication fetch response |
| `num.replica.fetchers` | Number of fetcher threads used to replicate data on each broker |
| `replica.fetch.backoff.ms` | Wait time before retrying after certain fetch errors |

Default values can vary across Kafka versions. Byte limits are generally batch targets/limits rather than always being a hard ceiling for a valid record batch; Kafka has rules to handle cases where the first batch exceeds the limit. Check the documentation for your exact version before tuning.

### 2.4. Fetcher threads do not equal partition count

A single broker can hold follower replicas for many partitions. Replica fetcher threads share the work of pulling data from multiple leader brokers. Increasing `num.replica.fetchers` can increase parallel fetching for some workloads, but it also increases thread count, connections, buffer memory, and CPU load.

If the bottleneck is disk writes or network bandwidth, adding fetcher threads will not necessarily improve lag; it may even worsen contention. Before increasing threads, determine whether fetchers are genuinely limited by parallelism or by another resource.

## 3. LEO, high watermark, and replica lag

### 3.1. Log end offset (LEO)

LEO (Log End Offset) is the next offset a replica will append to its log. If a replica has appended records with offsets 0 through 99, its LEO is typically 100.

Each replica has its own LEO:

- Leader LEO reflects the end of the log appended on the leader.
- Follower LEO reflects the end of the log appended on the follower.
- A follower LEO lower than the leader LEO shows the follower has not yet received all of the leader's latest data.

### 3.2. High watermark (HW)

High watermark is the commit boundary of the partition. Under common offset interpretation, records with offsets smaller than HW have been confirmed according to Kafka's replication rules; HW represents the next offset after the committed record range.

Example:

```text
Leader LEO   = 105
Follower A   = 105
Follower B   = 103
High watermark = 103

Offsets < 103: past the high watermark
Offsets 103..104: not yet confirmed by every replica in the ISR
```

In the simplified model, the leader computes commit progress from the LEOs of replicas currently in the ISR. When a follower lags, HW may not advance even though the leader has appended new records. Only when followers in the ISR confirm progress can HW advance.

Do not confuse HW with LEO: LEO states how far one replica's log has appended; HW states which boundary of the partition is committed via replication. Consumers in normal read mode do not read past HW; with transactions, `read_committed` also has the Last Stable Offset (LSO) boundary, which can be lower than HW while transactions remain open.

### 3.3. Offset-based replica lag

A simple view of replica lag is the difference between leader LEO and follower LEO:

\[
Lag_{offset} = LEO_{leader} - LEO_{follower}
\]

For example, if leader LEO = 50,000 and follower LEO = 49,700, the follower is lagging by roughly 300 offsets at the time of observation.

This is a log-position difference, not latency in milliseconds. If producers emit few records, 300 offsets could span a long duration; if producers emit tens of thousands of records per second, 300 offsets could represent only a very brief interval.

An offset gap does not always equal the exact number of missing business records either, because the log can contain offset gaps from control records, transactions, or other log management mechanisms. Treat it as a positional distance indicator and combine it with fetch progress, ISR, and time-based metrics.

Some monitoring systems also measure the time since the last successful fetch, how long a follower's LEO has failed to advance, or lag by record timestamp. Those quantities differ and should not all be lumped together as "lag" without specifying how they are calculated.

### 3.4. ISR and conditions for a follower to stay in sync

ISR (In-Sync Replicas) is the set of replicas Kafka considers to be keeping up with the leader under the system's criteria. The ISR can include the leader and qualified followers.

A follower can briefly have a lower LEO than the leader while remaining in the ISR as long as it keeps fetching and catching up per Kafka's rules. Conversely, a follower that stops fetching for too long or fails to make adequate progress can be removed from the ISR. `replica.lag.time.max.ms` is an important broker configuration governing how long a follower may lag before being considered out of sync.

Do not think of ISR as the set of replicas having identical LEOs at every millisecond. It is the set of replicas eligible to participate in replication guarantees at that moment. Rejoining the ISR typically requires the follower to catch up with the leader according to Kafka's rules.

## 4. How does follower lag affect producers?

### 4.1. Producers with `acks=all`

When a producer uses `acks=all`, the leader acknowledges a write only after the record is replicated as required by the current ISR set. If a follower in the ISR is slow, the leader may have to wait for that follower to fetch and append the record before acknowledging.

Example with RF=3 and all three replicas in the ISR:

```text
Leader LEO:      201
Follower A LEO:  201
Follower B LEO:  198

Producer sends new record
       |
       v
Leader appends record
       |
       v
Wait for follower B to catch up to required progress
       |
       v
Eligible to ACK per acks=all
```

Follower lag can increase produce latency. If the follower recovers quickly, the latency spike is temporary. If the follower is frequently slow, the producer may hit `delivery.timeout.ms` or receive timeout errors depending on the scenario.

### 4.2. `min.insync.replicas`

`min.insync.replicas` sets the minimum number of in-sync replicas required for a broker to accept writes when the producer uses `acks=all`. For example, with RF=3 and `min.insync.replicas=2`:

- ISR has 3 replicas: writes can be accepted and acknowledged per the ISR.
- ISR has 2 replicas: writes can still be accepted.
- ISR drops to 1 replica: writes with `acks=all` are rejected for not meeting min ISR.

This creates an intentional choice: when replication is insufficient, the system can reject writes to protect durability rather than continuing with fewer copies than the business allows.

`acks=all` does not mean waiting for every replica ever declared in the replication factor in all cases. It applies to the current ISR, while `min.insync.replicas` enforces the lowest threshold the broker accepts for writes.

### 4.3. Follower removed from ISR

If a follower is removed from the ISR because it lags too long, that follower no longer participates in current acknowledgement conditions. This can allow the leader to keep accepting writes if the ISR still meets `min.insync.replicas`, though the number of synchronized copies and redundancy are reduced.

Once the follower catches up and is added back to the ISR, redundancy is restored. Monitor ISR shrink/expand events; if the ISR repeatedly shrinks and expands, the cluster may have network, disk, or load problems.

## 5. Key replication fetch configurations

### 5.1. `replica.fetch.min.bytes` and `replica.fetch.wait.max.ms`

These two parameters work together to balance request volume against wait time for data:

- Increasing `replica.fetch.min.bytes` can produce larger batches and fewer small requests, though followers may wait longer during low traffic.
- Increasing `replica.fetch.wait.max.ms` lets the leader wait longer to accumulate data, though it can increase replication latency under light workloads.

Do not raise both merely to save CPU. Measure request rate, response size, replication lag, and produce latency before adjusting.

### 5.2. `replica.fetch.max.bytes` and `replica.fetch.response.max.bytes`

These settings control the size of replicated data fetched. If limits are too low relative to batch sizes and data rates, followers may need more fetch round trips to catch up. If set too high, fetch responses can put pressure on memory and the network.

When changing limits, verify compatibility with message/batch sizes, broker `message.max.bytes`, topic `max.message.bytes`, and producer limits. A valid record batch larger than the target fetch limit can still be returned in certain cases so followers do not get permanently stuck; do not use that as an excuse to ignore aligning message limits.

### 5.3. `num.replica.fetchers`

`num.replica.fetchers` controls the number of replica fetcher threads on a broker. Increasing this value can help when a single thread cannot keep up with many high-throughput partitions and spare CPU/network capacity exists.

However, each fetcher adds concurrency and can increase:

- Concurrent connections or requests to leader brokers.
- CPU load from decoding, processing, and appending batches.
- Disk I/O and page cache pressure.
- Lock contention inside the broker.

Adjust incrementally, measure before and after, and monitor both leader and follower brokers. If a leader is already overloaded serving follower fetch requests, adding fetchers on followers can make matters worse.

### 5.4. `replica.lag.time.max.ms`

This is the time threshold related to when the leader considers a follower still in sync enough to stay in the ISR. A value that is too low can kick followers out of the ISR during brief network or disk slowdowns. A value that is too high can keep a lagging follower in the ISR longer, increasing write acknowledgement latency or masking prolonged faults.

Do not use this parameter to hide disk or network issues. First determine why the follower is not fetching or appending fast enough; only then evaluate the timeout threshold against normal latency and fault-tolerance goals.

## 6. Causes of slow follower fetches

### 6.1. Inter-broker network

Followers must receive data from the leader over the network. Common causes include:

- Insufficient bandwidth across racks/availability zones.
- Packet loss, retransmissions, or network congestion.
- Unstable firewalls, NAT, or routing.
- Leader concentration placing many replicas on one follower broker, bottlenecking a single network link.
- TLS or network processing CPU overhead on resource-constrained brokers.

Inspect network throughput, packet retransmissions, latency, socket errors, and per-broker traffic distribution. Do not only test client connectivity from applications to the bootstrap listener; replication uses broker-to-broker connections and requires healthy inter-broker networking.

### 6.2. Follower disk I/O

Followers receive data and still must append it to their local logs. If disk latency is high, volumes are full, IOPS are throttled, or the filesystem has issues, follower LEO may advance slowly even while network fetches work.

Inspect:

- Disk utilization, await/latency, and queue depth.
- Available free space and log growth rate.
- Page cache pressure and flush activity.
- Distribution of partition replicas across disks/volumes.
- Ongoing compaction, retention cleanup, or recovery tasks.

### 6.3. Overloaded leader

The leader must handle produce requests, append logs, serve consumer fetches, and serve follower fetches. A broker hosting many partition leaders or heavy follower fetches can saturate CPU, network, or disk.

If the leader is overloaded, both producers and followers can slow down. Check leader distribution, request handler idle percent, network processor idle percent, request queues, disk latency, and throughput per broker.

### 6.4. CPU, GC, and thread contention

Long JVM pauses, CPU saturation, or insufficient request-handling threads can prevent a follower from sending fetches on time or processing responses promptly. Check GC pauses, CPU, thread counts, request queues, and broker logs during the exact window when lag rises.

### 6.5. Unbalanced replica distribution

If many hot partitions have their leaders concentrated on one broker, that broker must serve heavy produce and follower-fetch traffic. If follower replicas of many partitions pile onto a single broker, that follower broker can become a disk/network bottleneck.

Inspect both leader distribution and replica distribution, not just total partition count per broker. Reassignment can help rebalance, though it must be planned carefully because moving replicas generates extra replication traffic and I/O.

## 7. Observing replication state

### 7.1. Checking leader, replicas, and ISR via CLI

```bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic orders
```

The output shows partition leader, replica list, and ISR. Example:

```text
Topic: orders  Partition: 0  Leader: 1  Replicas: 1,2,3  Isr: 1,2,3
Topic: orders  Partition: 1  Leader: 2  Replicas: 2,3,1  Isr: 2,3
```

Partition 1 has three assigned replicas, yet the ISR currently contains only two. That indicates one replica is out of ISR; identify which broker it is and why it was removed.

### 7.2. Distinguishing consumer lag from replica lag

Consumer lag measures the distance between the position a consumer group has processed/committed and the partition's log end offset. Replica lag measures follower replica progress relative to the leader. These two metrics answer different questions:

| Lag type | Compares | Components involved |
|---|---|---|
| Consumer lag | Consumer group offset vs. log end offset | Consumer application and broker |
| Replica lag | Follower LEO vs. leader LEO | Leader broker and follower replication fetcher |

A consumer can lag heavily even when all replicas are in sync. Conversely, consumers can keep up while a follower replica is falling behind. Using `kafka-consumer-groups.sh` to observe consumer group lag does not replace checking ISR and replica metrics.

### 7.3. Monitoring broker metrics

Useful metrics include:

- `UnderReplicatedPartitions`: number of partitions with replicas not keeping up per Kafka criteria.
- `UnderMinIsrPartitionCount`: number of partitions whose ISR is below `min.insync.replicas` (if provided by the version and metric exporter).
- `IsrShrinksPerSec` and `IsrExpandsPerSec`: rates of ISR shrinking and expanding.
- Produce request latency and request queue time.
- Bytes in/out, network processor idle percent, and request handler idle percent.
- Disk latency, disk utilization, and free space.
- Replica fetch request rate, response size, and fetch errors if exposed by the broker/exporter.

Exact MBean names, metric labels, and export mechanisms depend on the Kafka version and monitoring system. Verify actual names in your JMX/exporter setup before writing alerts.

### 7.4. Reading broker logs

When ISR changes or follower fetches fail, broker logs usually contain details on partition, replica ID, leader epoch, and cause. Correlating leader and follower logs over the same timeframe helps distinguish connection errors, disk errors, and elections/reassignments.

Do not look at a single `Replica not available` line and assume the broker is dead. Check timestamps, broker status, before/after ISR, fetcher errors, and connectivity between the two nodes.

## 8. Workflow for troubleshooting follower lag

When a partition has a slow replica or repeated ISR shrinks, investigate in sequence:

1. **Determine scope:** which partitions are affected, which follower broker, when lag started, and whether multiple partitions are impacted together.
2. **Check ISR:** use `kafka-topics --describe` to identify which replicas are out of ISR and the current leader.
3. **Check leader/follower brokers:** compare CPU, GC, request queues, network throughput, disk latency, and free space.
4. **Check broker-to-broker network:** verify controller/broker listeners, routing, packet loss, firewalls, and TLS if enabled.
5. **Check fetchers:** review fetch errors, request rate, response size, fetcher count, and LEO progress if metrics are available.
6. **Check load distribution:** identify hot leaders or replicas concentrated on one broker.
7. **Tune deliberately:** change fetcher concurrency or fetch byte/wait settings only after identifying the bottleneck.
8. **Verify recovery:** ISR stabilizes, `UnderReplicatedPartitions` drops, produce latency returns to normal, and disk/network are no longer saturated.

Do not simultaneously increase `num.replica.fetchers`, `replica.fetch.max.bytes`, `replica.fetch.wait.max.ms`, and `replica.lag.time.max.ms`. Changing multiple variables at once makes it hard to know which factor actually improved or worsened the situation.

## 9. Scenario example

Assume topic `payments` has RF=3, `min.insync.replicas=2`, and the producer uses `acks=all`. Partition 4 has:

```text
Leader: Broker 1, LEO=8,000
Follower Broker 2, LEO=8,000
Follower Broker 3, LEO=7,600
ISR: [1, 2, 3]
```

Producer latency rises as Broker 3 fetches slowly. Investigation shows Broker 3 has high disk latency and slow follower fetcher appends.

Reasoning steps:

- Broker 3 is still in the ISR in the initial state, so its progress can affect HW advancement and `acks=all` acknowledgements.
- When Broker 3 is removed from the ISR, the ISR has Broker 1 and 2. With `min.insync.replicas=2`, writes can continue if other conditions are met, though the cluster now has only two synchronized replicas.
- If Broker 2 also leaves the ISR, only the leader remains in the ISR. Writes with `acks=all` are rejected because min ISR of 2 is not met.
- Once Broker 3's disk recovers, the replica must fetch/catch up and be added back to the ISR per Kafka rules.

This scenario shows that `min.insync.replicas` acts as a durability guardrail, while follower fetch speed affects how long the ISR stays intact and how long write acknowledgement takes.

## 10. Replication fetch operational checklist

Before and after tuning replication, check:

- Leader and follower brokers have stable bidirectional network connectivity.
- Follower fetchers have enough CPU and threads to handle assigned partitions.
- Follower disks have sufficient IOPS, throughput, and free capacity.
- Leaders are not overloaded by simultaneous produce, consumer fetch, and replica fetch traffic.
- `replica.fetch.min.bytes`, `replica.fetch.wait.max.ms`, and byte limits match batch sizes and data rates.
- `num.replica.fetchers` is tuned based on metrics rather than guesswork.
- `replica.lag.time.max.ms` allows enough tolerance for normal latency without hiding prolonged faults.
- RF, ISR, and `min.insync.replicas` align with durability goals.
- Alerts exist for `UnderReplicatedPartitions`, ISR shrinks, produce latency, and disk/network saturation.
- Dashboards and runbooks clearly separate replica lag from consumer lag.

## 11. Self-check questions

1. Why does Kafka use follower pull instead of having the leader actively push every record to every follower?
2. Which offset does a follower send in its next fetch request after successfully appending records?
3. How does LEO differ from high watermark?
4. Why does offset-based replica lag not equate to time-based lag?
5. Can a follower have a lower LEO than the leader yet still remain in the ISR?
6. How does `replica.lag.time.max.ms` affect when a follower is removed from the ISR?
7. Why can a slow follower increase latency for an `acks=all` producer?
8. With RF=3 and min ISR=2, what happens as ISR drops from three to two and then to one?
9. In what cases can increasing `num.replica.fetchers` improve throughput, and what side effects can it cause?
10. How should consumer lag and replica lag be measured and handled differently?

## Conclusion

Follower fetch is the mechanism by which follower brokers actively pull records from the partition leader, append them to local logs, and report progress via fetch offsets. LEO reflects each replica's append position; high watermark reflects the replication-committed record boundary; replica lag is the progress gap between follower and leader. Slow follower fetches can shrink the ISR, stall HW advancement, and cause `acks=all` producers to see higher latency or rejected writes when ISR drops below `min.insync.replicas`. Observing fetchers, ISR, network, disk, and broker load together helps pinpoint the true root cause before changing configurations.
