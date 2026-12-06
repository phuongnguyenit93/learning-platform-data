# Impact of Disk, Page Cache, RAM, CPU, and Network

Kafka performance depends on the entire record path: producers build batches and send over the network, leader brokers receive and append to logs, follower replicas copy data, and consumers fetch and process records. A cluster with fast CPUs can still stall on disk latency; fast SSDs cannot save a cluster when the network saturates or brokers lack RAM for page cache.

Five resources typically dominate performance:

- **Disk:** append rate, flushing, segment reads, and compaction.
- **Page cache and RAM:** keeping hot segments in memory, reducing disk reads.
- **CPU:** serialization, compression, TLS, request processing, replication, garbage collection, and log compaction.
- **Network:** producer ingress, replication traffic, consumer egress, latency, and packet loss.
- **Partition/task parallelism:** determines load spread, file/log counts, and metadata overhead.

No single hardware layout is optimal for every workload. Pinpoint bottlenecks with metrics, trace request paths, and adjust one factor at a time under control.

## 1. Tracing the Path of a Record

Suppose a producer sends a batch to a topic with replication factor 3:

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant L as Leader broker
    participant F1 as Follower 1
    participant F2 as Follower 2
    participant C as Consumer

    P->>L: Produce batch over network
    L->>L: Append to log / page cache
    F1->>L: Fetch replica
    L-->>F1: Replication records
    F2->>L: Fetch replica
    L-->>F2: Replication records
    F1-->>L: Replica advances to high watermark
    F2-->>L: Replica advances to high watermark
    L-->>P: Produce response per acks
    C->>L: Fetch records
    L-->>C: Return batch to consumer
~~~

A produce request can wait in several places:

1. Producer serializes records, forms batches, and optionally compresses data.
2. Network transmits the request to the partition leader broker.
3. Broker handles the request and appends records to the partition log.
4. Followers fetch data from the leader and update replicas.
5. Broker returns response per acknowledgement configuration.
6. Consumer fetches data, deserializes, and processes records.

When latency climbs, determine whether time is spent in the producer, network, broker request queue, disk, replication, or consumer. Looking at aggregate CPU or total throughput alone cannot isolate the cause.

### 1.1. `acks=all` Does Not Mean Every Record Is fsynced to Physical Disk

With `acks=all`, the leader waits for current ISR replicas to meet acknowledgement criteria before returning success. This strengthens durability under the replication protocol.

However, Kafka acknowledgements do not by default imply every replica called `fsync` per record and persisted data directly onto physical platters/NAND. Kafka normally relies on the filesystem page cache and background flushing. Actual durability also depends on replication factor, ISR, broker failure model, filesystem, and storage.

`min.insync.replicas` paired with `acks=all` enforces the minimum ISR size accepted for produce requests. If ISR drops below this threshold, requests fail rather than writing with lower durability than required.

## 2. Disk: Kafka Appends Logs Sequentially

Kafka stores each partition as a log split into segments. Producers append records to the end of the log; this sequential write model generally suits modern SSDs/NVMe drives and filesystems.

Key disk operations:

- Appending records to log segments.
- Reading records when consumer fetches miss the page cache.
- Flushing data from page cache to storage.
- Log compaction reading and rewriting segments.
- Deleting expired retention segments.
- Replica recovery or state stores generating extra read/write activity.

### 2.1. Why Disk Latency Matters

When the working set fits in the page cache, brokers serve most fetches without hitting physical storage. When hot data ages out of cache, consumer fetches must wait for disk reads.

Slow or erratic disk latency can cause:

- Slower produce request handling when appends or flushes stall.
- Higher consumer fetch latency when reading segments from storage.
- Log cleaner I/O contention against serving traffic.
- Slower replica catch-up when followers read/write heavy data.
- Growing request queues as requests hold handler threads longer.

Do not inspect only the vendor's peak sequential throughput rating. Production Kafka requires consistent latency, IOPS, throughput, and stability during compaction, retention cleanup, recovery, and mixed workloads.

### 2.2. SSD, NVMe, and HDD

| Storage Type | Characteristics | When to Consider |
|---|---|---|
| HDD | Low cost/GB, poorer random I/O and latency | Latency-insensitive workloads prioritizing sequential throughput and capacity |
| SATA SSD | Better latency and random I/O than HDD | Medium clusters, general workloads |
| NVMe SSD | High IOPS, low latency, strong throughput | High-throughput/low-latency workloads, many partitions and concurrent consumer fetches |
| Network block storage | Easy platform management and scaling | Verify real latency, burst quotas, IOPS, and throughput limits |

Choose storage by benchmarking on the target workload. A volume advertised with high throughput can still bottleneck on IOPS, queue depth, burst credits, or VM network limits.

### 2.3. Separating Data Directories and Avoiding I/O Contention

If a broker has multiple volumes, spreading partition logs across multiple data directories can increase aggregate I/O capacity and space. Partitions must be balanced across them; multiple mount points on the same physical device do not add real IOPS.

Check:

- Whether volumes truly reside on independent devices/controllers.
- Whether storage caps throughput/IOPS per instance or per volume.
- Whether log cleaner contends with produce/fetch on the same device.
- Whether nearly full disks raise latency or hinder compaction/replica recovery.
- Whether enough free space exists for segment rollover, reassignment, and recovery.

Do not place Kafka data, OS logs, other databases, and heavy I/O workloads on the same volume if contention makes latency unpredictable.

### 2.4. Flushing and Durability

Kafka uses the page cache for efficient log writes. Brokers typically rely on OS flush policies and Kafka flush settings rather than calling `fsync` per record.

Settings like `log.flush.interval.messages` and `log.flush.interval.ms` can influence flush behavior at the broker/topic level depending on version and config. Do not lower them arbitrarily trying to boost durability: overly frequent flushing can severely degrade throughput without replacing replication and backups.

For most clusters, prioritize proper replication/ISR configs, stable storage, and monitoring flush/disk latency. Modify flush policies only when a specific durability requirement demands it and the impact has been measured.

## 3. Page Cache: Kafka's Critical Memory Buffer

Kafka leverages the operating system's filesystem page cache. When brokers append data, writes typically flow through the page cache before flushing to storage. When consumers read recently written data, records may still reside in RAM and be served rapidly.

~~~mermaid
flowchart TD
    P["Produce request"] --> K["Kafka broker"]
    K --> PC["OS page cache"]
    PC --> D["Disk / SSD"]
    C["Consumer fetch"] --> PC
    PC -->|Cache hit| C
    PC -->|Cache miss| D
    D --> PC
~~~

Page cache helps most when workloads exhibit temporal locality: consumers read recent data or repeatedly access a subset of segments.

### 3.1. Cache Hits and Cache Misses

- **Cache hit:** requested data is in the page cache; disk does not serve a physical read.
- **Cache miss:** data is no longer cached; the OS must read from storage.
- **Cache churn:** a large working set or competing workloads force constant page cache eviction.

When consumers read old data, scan history, or many topics have large working sets, page cache hit ratios drop. Disk read throughput and latency then become much more critical.

### 3.2. Why Not Give All RAM to the JVM Heap?

Broker RAM serves multiple purposes:

- JVM heap: objects, metadata, request state, and application runtime.
- JVM non-heap/native memory: code cache, thread stacks, direct buffers, and native libraries.
- OS page cache: caches recently accessed log segments and indexes.
- Kernel/network buffers: socket buffers, filesystem metadata, and kernel memory.
- Other processes: monitoring agents, exporters, or co-located services.

Sizing the heap too large leaves less RAM for the OS page cache. Brokers may collect garbage slightly less often, yet consumer fetches hit disk far more frequently.

Conversely, sizing the heap too small raises GC pressure, allocation failures, or OOM errors. Balance heap against page cache, native memory, and real usage.

### 3.3. Monitoring Page Cache

Observe:

- OS available RAM and cache/buffers.
- Major/minor page faults of the broker process.
- Disk read IOPS and read latency.
- Consumer fetch latency.
- Cache hit ratio if provided by platform/storage agents.
- Memory pressure and reclaim activity.

Common Linux commands:

~~~bash
free -h
vmstat 1
sar -B 1
iostat -xz 1
~~~

Field names and cache accounting can vary across kernels and tools. Do not treat all RAM reported by the OS as used as a memory leak; page cache can be reclaimed when processes need memory.

## 4. RAM and JVM Heap

Kafka brokers run on the JVM, so RAM affects heap, GC, and OS caching together.

### 4.1. What Lives on the Heap?

Heap may hold:

- Request/response objects.
- Topic/partition metadata and management objects.
- In-flight record batches.
- Temporary buffers and objects.
- Connection/request state.
- Broker and controller management structures.

Heap size depends on partition count, connections, request concurrency, batch sizes, Kafka version, and load. Never apply one fixed heap size to every cluster.

### 4.2. Oversized Heaps and GC

Larger heaps can ease allocation pressure in some workloads, yet can also lengthen GC cycles or pauses if collectors/flags are unsuitable. A stop-the-world pause stalls request processing, delays heartbeats, and causes client timeouts/retries.

Monitor:

- Heap used after GC and growth trends.
- Allocation rate.
- GC pause duration and frequency.
- Old generation occupancy.
- Direct/native memory.
- Thread count and thread stacks.
- OOM events or container memory limits.

If heap keeps rising after full GC, investigate object retention/leaks or metadata growth. If heap is low while host RAM is scarce, native memory or page cache may dominate; inspect both process and OS layers.

### 4.3. Container Memory Limits

In Kubernetes/containers, memory limits must cover both heap and native/off-heap memory. Setting JVM heap close to the memory limit can get the container OOMKilled before heap hits max.

Leave headroom for:

- Direct byte buffers.
- Thread stacks.
- Metaspace and code cache.
- Native libraries.
- OS/container accounting.
- Monitoring agents.

Use a container-aware JVM and inspect actual memory limits. Never size based solely on `-Xmx`.

## 5. CPU: Serialization, Compression, TLS, and Request Processing

Broker and client CPU handles multiple tasks:

- Serialization/deserialization.
- Compression/decompression.
- Checksums and record batch validation.
- TLS encryption/decryption and SASL authentication.
- Produce/fetch request handling.
- Replication fetches and network processing.
- Log compaction and index maintenance.
- Garbage collection.
- Metrics, tracing, and background tasks.

CPU saturation can build request queues even when disk and network still have spare capacity.

### 5.1. Compression Trades CPU for Network/Disk

Producers can compress record batches before sending. Compressed batches are usually stored compressed by brokers and decompressed by consumers when read. The gain is fewer network bytes and storage bytes; the cost is producer/consumer CPU and some broker processing.

| Codec | General Characteristics | When to Consider |
|---|---|---|
| `none` | No compression CPU cost, larger payloads | Already-compressed payloads or severely CPU-constrained hosts |
| `lz4` | Fast compress/decompress, moderate ratio | High throughput, speed-oriented workloads |
| `snappy` | Fast compression, moderate space savings | Workloads needing a simple, balanced codec |
| `zstd` | Strong compression possible, tunable levels | Wanting network/storage savings with suitable CPU headroom |
| `gzip` | Strong compression possible, usually higher CPU | When compression ratio outweighs CPU/latency |

No codec is best for every payload. JSON with repeated field names compresses well; already-compressed images/video shrink very little.

Measure simultaneously:

- Producer CPU and compression rate.
- `BytesInPerSec` and `BytesOutPerSec`.
- Disk write throughput.
- Consumer CPU and fetch/decompression latency.
- End-to-end p95/p99 latency.

### 5.2. TLS Also Consumes CPU

TLS adds handshake, encryption, and record decryption cost. On long-lived connections, handshake cost amortizes across many requests; when clients constantly open/close connections, CPU cost spikes.

Ways to reduce waste:

- Use proper connection pooling/lifecycles; never create clients per message.
- Use efficient supported certificates and cipher suites.
- Avoid unnecessary legacy TLS configurations.
- Measure CPU before and after enabling TLS on equivalent workloads.
- Monitor handshake rate, connection churn, and request rate.

Never disable TLS to fix high CPU when security requires it. Identify whether CPU is consumed by handshakes, bulk encryption, or other processing.

### 5.3. Broker CPU and Background Work

Log compaction, reassignment, replica catch-up, and request handling compete for CPU. Running heavy compaction concurrently with produce/fetch peaks can elevate latency.

Monitor CPU per process and per core, not just host-wide average percentage. Individual threads or network processors can saturate while total CPU stays low.

On Linux:

~~~bash
top -H -p <broker-pid>
pidstat -u -r -d -p <broker-pid> 1
mpstat -P ALL 1
~~~

If one core stays saturated, inspect hot threads, request types, partition/leader skew, and interrupt distribution before simply adding cores.

## 6. Network: Ingress, Replication, and Consumer Egress

Because Kafka is distributed, the network affects both throughput and latency.

Each record can cross several paths:

1. Producer sends records to the leader.
2. Leader replicates data to followers via replication fetches.
3. Consumers fetch records from brokers.
4. Kafka Connect, MirrorMaker, or other clusters may copy records further.

With replication factor 3, a record typically travels from leader to two followers in addition to producer-to-leader ingress. Consumer egress and mirroring add further traffic.

### 6.1. Estimating Network Traffic

Suppose post-compression ingress is 100 MB/s, replication factor is 3, and one consumer group reads the entire stream. Rough cluster-wide estimate:

- Producer to leader: ~100 MB/s.
- Leader to followers: ~200 MB/s replication traffic.
- Brokers to consumer group: ~100 MB/s egress.

Totaling ~400 MB/s logical traffic before protocol overhead, retries, imbalance, and actual routing. This is not a per-NIC bandwidth formula: traffic distributes according to leader placement, follower placement, rack/AZ topology, and consumer assignments.

Multiple independent consumer groups reading the full topic scale egress proportionally to group count. Consumers reading subsets generate less traffic.

### 6.2. Bandwidth vs. Latency

- **Bandwidth:** volume of data transferable per second.
- **Latency/RTT:** round-trip time for a packet between two endpoints.
- **Packet loss/retransmissions:** lengthen request completion and lower effective throughput.
- **Jitter:** fluctuating latency can inflate p99 even when averages stay fine.
- **Connection count:** excessive connections raise socket, thread, buffer, and TLS handshake overhead.

Producing with `acks=all` can be sensitive to RTT between leaders and followers, especially across racks/AZs. Cross-zone replication improves fault tolerance while increasing latency and network costs.

### 6.3. Monitoring the Network

Indicators to watch:

- NIC bytes/s and packets/s.
- NIC utilization relative to line rate.
- Dropped packets, errors, and retransmissions.
- TCP retransmissions/RTT.
- Broker `BytesIn`/`BytesOut`.
- `ReplicationBytesIn`/`ReplicationBytesOut`.
- Request queues and network processor idle.
- Consumer fetch rate and lag.
- Inter-rack/inter-AZ traffic.

On Linux:

~~~bash
sar -n DEV 1
sar -n TCP,ETCP 1
ss -ti
ethtool -S <interface>
~~~

If broker `BytesOut` is high while consumer throughput is low, inspect consumer assignments, network egress, deserialization, and downstream processing. Do not blindly upgrade NIC bandwidth if the actual bottleneck is the consumer database.

## 7. How Partitions Affect Resource Usage

Partitions are Kafka's fundamental unit of parallelism. More partitions allow distributing leaders and consumer tasks, yet increase metadata, file handles, segments, replicas, and background work.

| Adding Partitions Can Help | Adding Partitions Can Also Cause |
|---|---|
| Increase consumer parallelism | More files and segments |
| Spread leaders across more brokers | Higher metadata and memory overhead |
| Boost parallel processing capacity | More replication streams |
| Isolate load by key/partition | More complex rebalances and topic management |
| Raise total throughput when resources allow | Hot partitions can still bottleneck |

If one partition takes most traffic due to key skew, adding partitions globally may not solve it. Inspect per-partition record/byte distribution and key distribution.

### 7.1. Leader Skew

If many partition leaders concentrate on one broker, that broker receives most produce traffic and serves more replication/fetch requests. Its CPU, network, and disk can saturate before other brokers.

Check:

- Leader partition count per broker.
- `BytesIn`/`BytesOut` by broker.
- Request rate and request latency.
- Disk throughput and utilization.
- Under-replicated partitions.
- Hot keys or traffic skew across partitions.

Balancing leader and replica assignments can even out utilization. Note that reassignment generates extra network/disk traffic; execute in batches and watch ISR during the run.

## 8. Resource Interactions

One bottleneck can cascade pressure onto other resources:

~~~mermaid
flowchart TD
    D["Disk latency rises"] --> Q["Requests process slower"]
    Q --> L["Request queue grows"]
    L --> T["Produce/fetch latency rises"]
    T --> R["Client timeouts and retries"]
    R --> N["Network/CPU load increases"]
    N --> Q
    M["Low RAM, shrinking page cache"] --> D
    C["CPU saturation"] --> Q
    W["Network packet loss or high RTT"] --> R
~~~

Examples:

- Low RAM shrinks page cache, raising disk reads and fetch latency.
- Saturated CPU slows compression, growing request queues.
- Network packet loss slows replication, shrinking ISR and raising produce latency.
- Slow consumers build lag; if consumers retry or rescan heavily, broker egress rises.
- Heavy disk compaction grows disk queues and slows produce/fetch.

Always measure multiple layers concurrently and compare by broker and partition.

## 9. Producer Batching and Compression

Producer batching lowers request count and amortizes network overhead.

Common settings:

~~~properties
batch.size=65536
linger.ms=5
compression.type=lz4
buffer.memory=67108864
acks=all
~~~

These are illustrative test values, not production presets.

| Setting | Primary Effect | Trade-off |
|---|---|---|
| `batch.size` | Target batch size per partition | Larger batches can boost compression, yet need more buffer and waiting |
| `linger.ms` | Wait time for more records to form a batch | Raising can lift throughput but increases latency |
| `compression.type` | Batch compression codec | Saves network/disk bytes while consuming CPU |
| `buffer.memory` | Total producer buffer pool | Too small blocks when brokers lag; too large raises memory footprint |
| `acks` | Acknowledgement rule | `all` strengthens durability but depends on ISR and replication latency |

Batching efficiency depends on how many partitions the producer writes to. Spreading sparse records across many partitions leaves batches underfilled.

Measure actual batch sizes, records per request, producer buffer availability, and record queue time before raising batch/linger.

## 10. Consumer Fetching and Downstream Processing

Consumers fetch in batches to amortize request overhead. Several configs govern data accumulation:

~~~properties
fetch.min.bytes=65536
fetch.max.wait.ms=50
max.partition.fetch.bytes=1048576
max.poll.records=500
~~~

These values are examples only.

- `fetch.min.bytes`: broker can wait until enough bytes accumulate before replying.
- `fetch.max.wait.ms`: limits how long the broker waits to meet `fetch.min.bytes`.
- `max.partition.fetch.bytes`: caps fetched data per partition in a request.
- `max.poll.records`: caps records returned per `poll()`; not a response byte limit.

Larger fetch batches can lift throughput at the cost of accumulation latency, memory footprint, and per-poll processing duration. If a downstream DB is slow, raising fetch size only buffers more records in consumer memory without raising end-to-end throughput.

Measure consumer lag, fetch latency, records consumed, processing time, poll interval, and offset commit duration.

## 11. Broker Threads and Request Queues

Brokers use network processors to receive/send requests and request handlers to process requests like produce/fetch. When thread pools or queues saturate, latency rises even if host-wide disk/CPU is under 100%.

Settings to know:

| Config | Role |
|---|---|
| `num.network.threads` | Threads handling network requests |
| `num.io.threads` | Threads executing requests and associated I/O work |
| `queued.max.requests` | Maximum requests queued waiting |
| `socket.send.buffer.bytes` | Socket send buffer |
| `socket.receive.buffer.bytes` | Socket receive buffer |

Do not tune these values by intuition. More threads add context switching, memory usage, and contention. Before tuning, check request queue time, request handler idle, network processor idle, per-core CPU, and request mix.

## 12. Estimating Cluster Capacity

### 12.1. Estimating Storage

An initial estimate:

~~~text
Raw storage ≈
  post-compression ingress bytes/second
  × retention seconds
  × replication factor
  × safety factor
~~~

Example:

- Post-compression ingress: 20 MB/s.
- Retention: 3 days = 259,200 seconds.
- Replication factor: 3.
- Excluding overhead and headroom.

Approximate payload storage:

~~~text
20 MB/s × 259,200 s × 3
= 15,552,000 MB
≈ 15.6 TB (decimal)
~~~

Add indexes, segment overhead, internal topics, compaction headroom, reassignment/recovery space, and unusable full-disk margin. For compacted topics, actual disk usage depends on key cardinality and churn rather than retention time alone.

### 12.2. Estimating Network

Start from post-compression ingress, then add replication traffic, consumer egress, and mirror/Connect traffic. Allocate per broker by leader/replica placement instead of looking solely at cluster totals.

### 12.3. Headroom

Never size a cluster so every broker runs near 100% CPU, disk, or NIC. Reserve headroom for:

- Traffic bursts.
- Broker restarts or failures.
- Partition reassignments.
- Replica catch-up.
- Log compaction and retention cleanup.
- Consumer replays.
- Rolling upgrades.

The cluster must still meet latency/throughput goals when a broker or rack/AZ fails according to the chosen failure model.

## 13. Metrics to Monitor

Combine Kafka JMX metrics with OS and client metrics.

| Layer | Metrics / Signals | What to Look For |
|---|---|---|
| Broker traffic | `BytesInPerSec`, `BytesOutPerSec` | Ingress/egress and broker skew |
| Replication | `ReplicationBytesInPerSec`, `ReplicationBytesOutPerSec` | Replica traffic |
| ISR | `UnderReplicatedPartitions`, `IsrShrinksPerSec` | Slow followers or lost replicas |
| Request | `RequestQueueTimeMs`, `LocalTimeMs`, `RemoteTimeMs`, `TotalTimeMs` | Request wait and processing time |
| Thread pools | `RequestHandlerAvgIdlePercent` | Request handler saturation |
| Network | `NetworkProcessorAvgIdlePercent` | Network processor saturation |
| Disk | Read/write latency, IOPS, throughput, queue depth, utilization | Storage bottlenecks |
| Memory | Heap after GC, GC pauses, available RAM, page cache | Heap/GC vs. page-cache pressure |
| CPU | Per-core CPU, run queue, iowait, steal | CPU saturation or host contention |
| Producer | `RecordErrorRate`, `RequestLatency`, `BufferPoolWaitTime` | Slow brokers or exhausted producer buffers |
| Consumer | `FetchLatency`, records consumed, lag, processing time | Slow fetches or slow downstream |

Certain JMX metric names and labels change across Kafka versions. Verify against your release's metric catalog; never hardcode dashboards from another version's metric names without verification.

## 14. Bottleneck Diagnosis Workflow

Follow in order:

1. Define the workload: ingress/egress, record size, partition count, replication factor, retention, consumer group count, and latency targets.
2. Compare brokers: leader distribution, `BytesIn`/`Out`, CPU, disk, and NIC.
3. Inspect request latency: queue time, local time, remote time, and response send time.
4. Inspect disk: await/latency, utilization, queue depth, read/write throughput, and log flushes.
5. Inspect RAM: heap after GC, native memory, available RAM, and page cache.
6. Inspect CPU: per-core usage, compression, TLS, GC, compaction, and thread saturation.
7. Inspect network: bandwidth, RTT, retransmissions, packet drops, and replication paths.
8. Inspect clients: producer batching/buffers, consumer fetch/processing, and retries.
9. Change one config or resource at a time; re-run the same workload and compare p50/p95/p99.
10. Keep changes only when they improve targets without reducing durability or adding other risks.

### 14.1. Linux OS Tools

~~~bash
# CPU and threads
top -H -p <broker-pid>
pidstat -u -r -d -p <broker-pid> 1
mpstat -P ALL 1

# Memory and page faults
free -h
vmstat 1
sar -B 1

# Disk
iostat -xz 1

# Network
sar -n DEV 1
sar -n TCP,ETCP 1
ss -ti
~~~

On Windows, use Performance Monitor to watch CPU, Available Memory, Disk sec/Read, Disk sec/Write, Disk Queue Length, Bytes Total/sec, and NIC throughput. Select counters matching the exact disk drives and network interfaces hosting Kafka data.

## 15. Symptoms and Investigation Paths

| Symptom | Possible Cause | Evidence to Check |
|---|---|---|
| Produce latency rises, high disk await | Slow storage or long I/O queue | `iostat`, disk latency, broker request local time |
| Slow consumer fetch, low page cache | Large working set, heavy cache misses | Available RAM, page faults, disk reads |
| High CPU yet low disk/network | Compression, TLS, serialization, or GC | Per-core CPU, profiler, GC logs |
| Network NIC near line rate | Excessive ingress/replication/consumer egress | `BytesIn`/`Out`, replication metrics, NIC drops |
| Rising under-replicated partitions | Follower slowed by disk, CPU, or network | ISR, replication lag, follower disk/network |
| One broker hotter than the rest | Leader/partition skew or hot keys | Leader count, bytes/partition, request rate |
| High `RequestQueueTimeMs` | Under-provisioned request handlers or upstream bursts | Handler idle, CPU, request mix |
| Low `NetworkProcessorAvgIdlePercent` | Saturated network threads or connection churn | Network processor metrics, connection count |
| Rising GC pauses and consumer lag | Heap pressure or allocation churn | GC logs, heap after GC, allocation rate |
| Added partitions without throughput gain | Bottleneck is disk/network/CPU or key skew | Partition traffic, resource metrics, consumer parallelism |
| Raising batches worsens latency | Excess linger/batch wait or buffer pressure | Batch size, queue time, p95/p99, buffer wait |
| Rebalance/recovery slows the cluster | Replica reassignment and catch-up contend for resources | Replication traffic, disk queue, ISR changes |

## 16. Lab: Measuring Individual Resource Impact

Run a controlled benchmark:

1. Create a test topic with fixed partition count and replication factor.
2. Run a producer generating fixed-size payloads and uniformly distributed keys.
3. Record throughput, p50/p95/p99 produce latency, and CPU.
4. Test `compression.type=none`, `lz4`, and `zstd` on identical data.
5. Step through `batch.size` and `linger.ms` variations.
6. Run a consumer reading fresh data immediately to observe page-cache hits.
7. Run a consumer reading data older than the working set to trigger disk reads.
8. Increase consumer group count to observe network egress.
9. Test different replication factors in a test environment to observe replication traffic.
10. Repeat after changing one resource or config while holding all other factors constant.

Record:

| Run | Codec | Batch/linger | Producer MB/s | Produce p99 | Consumer MB/s | CPU | Disk await | NIC |
|---|---|---|---:|---:|---:|---:|---:|---:|
| A | none | baseline | | | | | | |
| B | lz4 | baseline | | | | | | |
| C | zstd | baseline | | | | | | |
| D | lz4 | larger batch | | | | | | |

Do not compare benchmarks with different record sizes, key distributions, replication, `acks`, retention, consumer counts, or cache states without documenting them. A warm page-cache run can differ drastically from reading cold data.

## 17. Hardware and Performance Optimization Checklist

- [ ] Mapped the data path producer → leader → replicas → consumer.
- [ ] Distinguished acknowledgements from physical `fsync`.
- [ ] Disks deliver sufficient IOPS, throughput, and stable latency.
- [ ] Kafka data directories do not contend with other heavy I/O workloads.
- [ ] Sufficient RAM allocated across JVM, native memory, and OS page cache.
- [ ] Heap sized from real GC/metadata needs rather than occupying nearly all RAM.
- [ ] Monitoring page faults, cache pressure, and disk read latency.
- [ ] Measured CPU cost of serialization, compression, TLS, and GC.
- [ ] Selected codec based on payload and CPU/network/storage trade-offs.
- [ ] Network handles producer, replication, consumer, and mirror traffic.
- [ ] Monitoring RTT, retransmissions, packet drops, and NIC utilization.
- [ ] Partitions/leaders distributed fairly without prolonged hot partitions.
- [ ] Producer batching and consumer fetching tuned to latency/throughput targets.
- [ ] Broker thread pools and request queues adjusted only with proof of saturation.
- [ ] Storage sizing includes retention, replication factor, and headroom.
- [ ] Cluster retains capacity during broker/rack failures and reassignments.
- [ ] Dashboards align Kafka JMX, OS metrics, and client metrics on one timeline.
- [ ] Benchmarks change one factor at a time and track p50/p95/p99.
- [ ] Never trade durability or security solely to improve a single metric.

Kafka performance is the result of storage, page cache, RAM, CPU, network, and partition placement working together. Sequential disks and page cache let Kafka serve logs efficiently; RAM must cover both the JVM and OS; CPU pays for compression, encryption, and request handling; network carries ingress, replication, and consumer egress. Measure each layer under identical workloads, isolate the genuine bottleneck, and adjust in a controlled way while keeping headroom for replication, recovery, and traffic bursts.
