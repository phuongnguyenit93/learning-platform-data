# Page Cache, Sequential Writes, and Efficient Data Transfer

Kafka achieves high throughput by organizing data as append-only logs, leveraging the operating system's page cache, grouping records into batches, and minimizing byte copies during data transfer. Therefore, Kafka performance does not depend solely on disk speed. RAM available for the page cache, batch size, compression level, network, replication, and how consumers read data all affect the outcome.

This lesson focuses on the data path from producer to broker and then to consumer. By understanding each stage, operators can distinguish between a cold cache, stalled disk writeback, undersized batches, overloaded compression CPU, or a network bottleneck.

## 1. Data Path Overview

Each Kafka partition is an ordered log. Producers send records to the broker acting as the partition leader. The broker appends records to the active segment; followers fetch data from the leader and append it to their own replica logs. Consumers fetch records by offset. Data is not deleted simply because one consumer has read it; segments are retained according to retention or compaction policies.

```mermaid
flowchart LR
    P["Producer"] -->|"Record batches"| L["Partition leader"]
    L -->|"Sequential append"| C1["Filesystem / OS page cache"]
    C1 -->|"Write-back"| D1["Storage device"]
    L -->|"Replication fetch"| F["Follower broker"]
    F --> C2["Follower page cache"]
    C2 --> D2["Follower storage"]
    C1 -->|"Fetch / sendfile when applicable"| N["Network"]
    N --> U["Consumer"]
```

Three mechanisms need to be distinguished here:

- **Page cache** keeps file data pages in OS-managed memory, enabling hot reads without accessing storage devices.
- **Sequential append** writes records sequentially to the end of the log segment, allowing the OS to coalesce small operations into larger I/O and leverage read-ahead/write-behind.
- **Batching and optimized data transfer** reduce the number of requests, system calls, and bytes copied back and forth between user space and kernel space.

Kafka uses the filesystem as its storage foundation. Log files on disk use the same record batch format understood by producers and consumers, allowing brokers to transfer log chunks without reconstructing each message in a different format. [Apache Kafka Design — Persistence and Efficiency](https://kafka.apache.org/44/design/design/).

## 2. What Is the Page Cache?

The page cache is an operating system memory region used to cache file contents. When a process reads a file, the kernel can serve data from RAM if the corresponding pages are still cached. When a process writes to a file via buffered I/O, data is written to the page cache first; newly written pages are typically marked dirty and flushed to the storage device by the OS according to its write-back policy.

The page cache is distinct from the Kafka broker's Java heap:

| Component | Managed by | Purpose |
| --- | --- | --- |
| Java heap | JVM | Objects, metadata, and data structures needed in memory by the Java process. |
| Direct/native memory | JVM and native libraries | I/O buffers, networking, and off-heap memory regions. |
| OS page cache | Operating system | Caches log/index file contents for fast reads and coalesces writes. |

Kafka relies heavily on the page cache instead of holding all messages as objects on the Java heap. This avoids storing duplicate copies of the same data in both the heap and page cache, reduces garbage collection pressure, and lets the OS automatically manage caching according to available free RAM. The page cache can also remain warm across a broker process restart as long as the host has not rebooted and the kernel retains those pages. [Kafka Design: Don't fear the filesystem](https://kafka.apache.org/44/design/design/).

### 2.1. Reading data from the page cache

When a consumer fetches a log region:

1. The broker locates the segment and data position using the offset/index.
2. The kernel checks whether the required file pages are present in the page cache.
3. On a cache hit, data is served from RAM.
4. On a cache miss, the OS reads the blocks from storage into the page cache before serving the request.

Consumers typically read in ascending offset order. This sequential read pattern enables the OS to predict upcoming blocks and perform read-ahead—pre-fetching a larger amount of data into cache for subsequent fetches. If consumers stay near the tail of the log where writes just happened, the data is usually still warm in the page cache.

Consumers re-reading old data, reading across many scattered partitions, or scanning datasets much larger than the cache can generate many cache misses. In that case, speed is constrained by the read latency and throughput of storage. A cluster may handle real-time reads smoothly yet slow down significantly when multiple consumers replay distant history simultaneously.

### 2.2. Writing data to the page cache

The broker appends records to the log file. At the OS level, buffered writes typically update the page cache and mark pages as dirty. The kernel coalesces many small writes into larger physical writes, and background writeback flushes the data to the storage device.

```text
Broker appends to log segment
          |
          v
     OS page cache
     (dirty pages)
          |
          | background writeback
          v
    SSD / NVMe / HDD
```

As a result, the application does not need to wait for an individual physical write per record. The OS can merge adjacent pages, schedule I/O, and take advantage of the device's sequential write capabilities.

**The page cache is not durable storage.** Dirty data not yet flushed to disk can be lost during power loss or hardware failure. Caching accelerates I/O; Kafka's replication and durability policies are a key part of protecting data.

## 3. Why Are Sequential Writes Efficient?

Disks—especially HDDs—have much higher random seek latency than sequential access. Writing contiguous blocks reduces head movement on HDDs and takes advantage of I/O queues, controller caches, and the high write bandwidth of SSDs/NVMe.

Kafka organizes each partition into log segments. The broker primarily appends records to the end of the active segment rather than seeking to random positions to update individual records. When a segment reaches a size or time threshold, Kafka rolls over to a new segment. Indexes allow locating offsets and timestamps without scanning the entire log.

```text
orders-0/
  00000000000000000000.log       old segment
  00000000000000000000.index
  00000000000000000000.timeindex
  00000000000000100000.log       active segment
  00000000000000100000.index
  00000000000000100000.timeindex
```

This diagram illustrates segment/index filenames under Kafka's log layout. A partition can have many segments. Retention and log cleaning operate at the segment level, so data deletion does not necessarily occur at the exact millisecond a record expires.

In Kafka 4.4, `log.segment.bytes` defaults to 1 GiB. The topic config `segment.bytes` controls segment size; larger segments reduce file count, but retention and cleaning have coarser granularity because they operate per file. `segment.ms` can roll a segment based on time even before the byte limit is reached. [Kafka 4.4 Topic Configs](https://kafka.apache.org/44/configuration/topic-configs/).

### 3.1. Read-ahead and write-behind

Read-ahead is an OS mechanism that pre-reads adjacent blocks based on sequential access patterns. Write-behind buffers small writes in cache and flushes them to storage in large batches. Both mechanisms align well with how Kafka reads and appends logs.

Efficiency degrades if the workload causes excessive random access, continuously evicts cached pages, or if the storage device cannot keep pace with dirty page generation. When writeback falls behind, write processes can be throttled or blocked, increasing Produce latency.

### 3.2. Segments and retention

Kafka does not delete individual records by retention time on every write. With `cleanup.policy=delete`, the broker removes old segments once time or size retention conditions are met. With `cleanup.policy=compact`, the log cleaner retains the latest value per key according to compaction rules; segment management still affects when data is processed.

| Configuration | Meaning | Operational notes |
| --- | --- | --- |
| `log.dirs` | Directories storing broker log data. | Use appropriate storage and monitor space on each mount. |
| `log.segment.bytes` | Maximum size of a log segment. | Larger segments reduce file count, but make retention/cleaning less granular. |
| `log.roll.ms` / `segment.ms` | Time-based segment rolling. | Prevents segments from staying open too long under low traffic. |
| `log.retention.ms` / `retention.ms` | Log retention duration under delete policy. | Must be long enough for lagging consumers to catch up or replay. |
| `log.retention.bytes` / `retention.bytes` | Log size limit. | `retention.bytes` applies per partition; multiply by partition count to estimate topic size. |

Retention is not an instantaneous hard cap across the entire topic. Active segments and cleanup schedules can cause actual disk usage to exceed the threshold temporarily. Leave headroom for replication, segments/indexes, compaction, and ingest bursts during cleanup.

## 4. Producer Batching Turns Scattered Writes into Sequential Writes

If a producer sent each small record in a separate request, the system would handle many requests, frequent context switches, and significant network overhead. The Kafka producer groups records by partition into record batches. A single request can carry multiple batches, each corresponding to a partition with pending data.

Producers use two key settings:

- `batch.size`: default batch size limit per partition. Small batches can cause the producer to send many requests; overly large batches can hold excessive memory buffers.
- `linger.ms`: maximum time the producer waits for more records to fill a batch before sending. Once a batch reaches `batch.size`, the producer sends immediately.

In Kafka 4.4, `batch.size` defaults to 16 KiB and `linger.ms` defaults to 5 ms. The default for `linger.ms` changed from 0 to 5 ms starting in Kafka 4.0. These are version-specific parameters; check the configuration of the actual client in use. [Kafka 4.4 Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/).

Example Java producer configuration:

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());

// Illustrative values to start benchmarking, not a universal optimal configuration.
props.put(ProducerConfig.BATCH_SIZE_CONFIG, 65536);
props.put(ProducerConfig.LINGER_MS_CONFIG, 5);
props.put(ProducerConfig.COMPRESSION_TYPE_CONFIG, "zstd");
props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
```

Batching is most effective when the producer sends enough records to the same partition within a short window. If key distribution is heavily skewed, one partition may receive many batches while others remain sparse; if the per-partition record rate is too low, batches may not fill up and the producer will send when `linger.ms` expires.

Do not raise `batch.size` or `linger.ms` by guesswork. Measure throughput, p95/p99 producer latency, average batch size, request rate, memory buffers, and CPU. The goal is to reduce overhead while still meeting latency SLAs.

## 5. Compressing Batches to Save Disk and Network

Kafka supports compression at the record batch level. When many similar records sit in one batch, repeated fields such as JSON keys, status strings, or metadata can be compressed more effectively than compressing each message independently.

General flow:

1. The producer groups records by partition.
2. The producer compresses the batch using the chosen codec.
3. The broker receives the batch and validates it; the broker may decompress to validate contents.
4. The batch is stored in the log in compressed form.
5. The consumer receives the batch and the client decompresses it for record processing.

Kafka supports `gzip`, `snappy`, `lz4`, and `zstd`; `none` disables compression. With the topic config `compression.type=producer`, the broker preserves the codec used by the producer. Kafka Design describes batches being compressed, validated at the broker, and then stored and delivered to consumers in compressed form. [Kafka Design: End-to-end Batch Compression](https://kafka.apache.org/44/design/design/).

| Codec | Typical characteristics | When to consider |
| --- | --- | --- |
| `lz4` | Fast decompression, typically low CPU cost. | Need to reduce network/disk overhead with low latency. |
| `zstd` | Good compression ratio, configurable compression level. | Want bandwidth/storage savings and have spare CPU. |
| `snappy` | Good speed, moderate compression ratio. | Systems already standardized on Snappy or needing a balanced option. |
| `gzip` | Good compression ratio, but typically more CPU-intensive. | Bandwidth or storage is the bottleneck and CPU has headroom. |

These are relative trends; actual results depend on payload, batch size, CPU, codec implementation, and network. JSON with many repeated fields compresses better than already-compressed payloads or high-entropy binary data.

Example topic config so the broker keeps the producer's chosen codec:

```properties
compression.type=producer
```

Or force a topic to use a specific codec per system policy:

```properties
compression.type=zstd
```

When a broker enforces a different codec from the producer's, the broker may have to decompress and recompress. This increases CPU usage and can change data-path costs. Align codecs between producers and topics if the goal is to avoid unnecessary transcoding.

## 6. Efficient Data Transfer with sendfile and Zero-Copy

When a consumer reads data stored on a broker, a conventional transfer path might involve:

1. The kernel reads the file into the page cache.
2. The application copies data from kernel space to a user-space buffer.
3. The application copies data from user space into a socket buffer.
4. The kernel transfers data to the network card buffer.

This path creates extra copies and system calls. On Unix/Linux operating systems, Kafka can use `sendfile` to transfer data from the page cache to the socket via an optimized kernel path, eliminating copies through user space. This is commonly referred to as zero-copy; the term describes removing intermediate copies, not that data bypasses every hardware buffer entirely.

```mermaid
flowchart TD
    A["Log segment on storage"] --> B["OS page cache"]
    B --> C["sendfile: kernel transfers to socket"]
    C --> D["NIC / network"]
    D --> E["Consumer"]
```

Combining the page cache with `sendfile` is beneficial when multiple consumers read the same log region: data can be cached once in the kernel and served across multiple reads. If consumers closely follow the log head, recently written data is typically still in cache so the broker can serve it without reading storage for each fetch.

**Important limitation:** the Kafka 4.4 design documentation explicitly notes that `sendfile` is not used when SSL/TLS is enabled, because TLS processing occurs in user space and Kafka does not use `SSL_sendfile` in this path. Do not disable TLS just to enable `sendfile`; connection security is a separate requirement, and performance should be benchmarked with the actual security configuration enabled. [Kafka Design: sendfile](https://kafka.apache.org/44/design/design/).

## 7. Replication, Flush, and Data Durability

The page cache enables fast writes, but caching alone does not guarantee data has reached physical media. Kafka generally relies on replication across brokers to protect partitions rather than forcing every record to be synchronously fsynced immediately on a single broker.

Distinguish three concepts:

- **Append:** the broker has added the record to the log and updated write state via the OS I/O path.
- **Replication acknowledgement:** replicas in the ISR have received/appended the data according to producer and cluster conditions.
- **Flush/fsync:** instructs the OS to push cached data down to the storage device according to filesystem and device semantics.

`acks=all` does not mean fsyncing every record on every replica. It requires all replicas currently in the ISR to acknowledge the write. `min.insync.replicas` sets the minimum ISR threshold for writes with `acks=all` to be accepted. For example, with replication factor 3 and `min.insync.replicas=2`: when the ISR has at least two replicas, writes can succeed if every replica in the ISR acknowledges; if the ISR drops below two, the producer receives an error rather than accepting writes with lower replication redundancy.

Create a topic with replication factor 3 and set minimum ISR threshold to 2:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic orders --partitions 12 --replication-factor 3 \
  --config min.insync.replicas=2
```

Producer using `acks=all` and idempotence enabled:

```java
props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
```

Kafka 4.4 describes `min.insync.replicas` as the minimum number of replicas in the ISR, including the leader, required for writes with `acks=all` to succeed. This is a common combination to increase durability while still tolerating one replica being temporarily unavailable. [Kafka 4.4 Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/).

### 7.1. Why not fsync after every record?

Forcing fsync too frequently can increase latency and prevent the OS from freely coalescing and scheduling writes. Kafka writes data to the filesystem immediately, but by default does not force application-level fsync after each message. Kafka's Hardware and OS documentation recommends keeping default flush settings for most cases and relying on replication and OS writeback; policy-based fsync should only be enabled when specific durability requirements demand it and performance impact has been measured.

This does not mean flushing is unimportant. You must understand power loss risks, storage controller caches, power protection, replica placement, and the possibility of simultaneous multi-replica loss. Replication protects against single-node failure better than fsyncing on a single disk, but it is not a backup against every failure mode.

Related broker configs include `log.flush.interval.messages` and `log.flush.interval.ms`. Do not lower these values to tiny numbers merely for a false sense of safety. Match data requirements, test failure scenarios, and benchmark on the actual filesystem/hardware. [Kafka 4.4 Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/) and [Kafka Hardware and OS](https://kafka.apache.org/44/operations/hardware-and-os/).

## 8. Broker Storage Layout

Brokers store log data in directories declared via `log.dirs`. Multiple directories can be configured to spread partitions across multiple disks or mount points. Kafka assigns partitions to data directories; a single partition resides entirely within one directory rather than striping one partition's contents across all directories. Therefore, partition distribution and per-partition throughput affect load balance across disks.

Example configuration:

```properties
log.dirs=/data/kafka-1,/data/kafka-2,/data/kafka-3
```

Operational recommendations:

- Use local disks with stable throughput and suitable latency; choose SSD/NVMe or HDD based on workload and benchmarks rather than just drive labels.
- If multiple disks are available, distribute log data across multiple data directories and monitor per-disk load.
- Avoid sharing the device holding Kafka logs with application logs, databases, or other heavy I/O workloads if they cause latency contention.
- Leave free capacity for retention, compaction, replica recovery, segment rolling, and traffic spikes.
- Monitor each filesystem individually rather than only total host disk space.

Kafka 4.4 documentation recommends using multiple drives for good throughput and avoiding sharing drives holding Kafka data with application logs or other filesystem activity. It also notes that when multiple data directories are configured, partitions are assigned round-robin and each partition lives in a single directory; skewed load across partitions can lead to skewed load across disks. [Kafka Hardware and OS](https://kafka.apache.org/44/operations/hardware-and-os/).

### 8.1. Capacity estimation

Let `R` be total cluster ingest before replication (MiB/s), retention be `T` seconds, and replication factor be `RF`. Initial raw cluster log storage can be estimated as:

\[
Storage_{cluster} \approx R \times T \times RF
\]

Example: 20 MiB/s ingest, 24-hour retention, and replication factor 3:

\[
20 \times 86{,}400 \times 3 = 5{,}184{,}000\ MiB \approx 4.95\ TiB
\]

This is a rough estimate. Actual usage also depends on compression ratio, record/index overhead, compaction, byte-based retention, partition distribution, segments not yet eligible for deletion, and headroom for replica reassignment. If `R` is measured pre-compression, stored usage post-compression may be lower; if replication factor increases, total replica storage grows accordingly.

### 8.2. Partition count and filesystem cost

Each partition has log segments and accompanying indexes. Too many partitions increase file count, file descriptors, index mappings, log cleaner work, metadata, and recovery overhead. Splitting into more partitions can increase parallelism, but is not free for the page cache and filesystem.

Choose partition count based on target throughput, consumer parallelism, broker count, data size, and management overhead. Monitor file descriptors, open segments, partitions per broker, and OS memory-map limits as you scale.

## 9. Observing Page Cache and I/O

Do not conclude a broker lacks RAM simply because the OS reports little `free` memory. On Linux, RAM not allocated to applications is routinely used for caching. Check available memory, page cache, dirty/writeback pages, swap, and I/O latency together.

Useful observation commands:

```bash
# Overview of RAM, cache, and available memory
free -h

# Detailed cache/dirty/writeback fields
grep -E 'MemAvailable|Cached|Buffers|Dirty|Writeback' /proc/meminfo

# Throughput, IOPS, await, and utilization per device
iostat -xz 1

# CPU, run queue, swap, and iowait over time
vmstat 1

# Capacity and usage percentage per mount
df -h
```

Interpret signals in context:

| Signal | What to investigate |
| --- | --- |
| Sustained low `MemAvailable`, rising swap | Broker or other processes may be causing memory pressure; page cache may shrink. |
| Continuously growing `Dirty` / `Writeback` | Storage may not keep up with write rate or writeback is bottlenecked. |
| High `await` and sustained high `%util` | Device is experiencing high latency/queueing; check workload and storage tier. |
| Low disk throughput but high producer latency | Bottleneck may be CPU, request queue, replication, network, or locks; not always disk. |
| Sharp jump in disk reads during consumer replay | Cache misses or distant history reads may be driving physical reads. |
| Rising consumer lag alongside high broker fetch latency | Check cache hit rate, disk read latency, network, and consumer processing speed. |
| Under-replicated partitions or replica lag | Check inter-broker network, disk write latency, and follower capacity. |

At the Kafka layer, monitor BytesIn/BytesOut, Produce/Fetch request rates and latencies, request queue time, local/remote time, replication lag, under-replicated partitions, log flush time, and consumer lag. Combine broker JMX/metrics with OS metrics to pinpoint bottlenecks rather than tuning a single metric in isolation.

## 10. Common Scenarios

### Low producer throughput

Check whether batches are large enough, whether the producer is sending many small requests, whether partition keys are evenly distributed, and whether CPU is bottlenecked by serializers/compression. Try adjusting `batch.size`, `linger.ms`, or codec incrementally while keeping other conditions constant for comparison.

### Periodic spikes in producer latency

Inspect dirty pages/writeback, disk `await`, broker request queues, and replica fetch lag. If storage falls behind, the kernel may throttle write processes. If disks are idle, check network, CPU, GC, and broker thread pools.

### Consumers read real-time fast but replay slowly

Recent data may be hot in the page cache; replaying distant history can cause cache misses and random access across many partitions. Check read throughput, disk latency, partition assignment, fetch size, and concurrent consumers. Replay can also contend for I/O with active producers.

### Disk busy even though message rate has not increased

Check log cleaner activity on compacted topics, retention cleanup, replica recovery/reassignment, consumer replay, and other workloads sharing the device. High disk utilization is not necessarily driven by producer appends.

### Network is the bottleneck

Measure BytesIn/BytesOut, NIC throughput, retransmissions, and network latency. Larger batches and compression can reduce request counts and transmitted bytes. If TLS is enabled, account for encryption overhead and the fact that Kafka does not use `sendfile` on SSL/TLS paths per design docs.

## 11. Controlled Benchmarking Procedure

1. Record broker count, partition count, replication factor, retention, disk type, filesystem, and network.
2. Select a production-representative payload, including similar record sizes and data repetition levels.
3. Measure a baseline with default batching/compression; record throughput, p95/p99 latency, CPU, memory, disk, and network.
4. Change one factor at a time: batch size, linger, codec, partition count, or consumer count.
5. Run long enough to observe warm page cache, steady-state writeback, segment rolling, and replication.
6. Test both real-time consumers and replay consumers to observe differences between cache hits and cache misses.
7. Test durability with realistic replication/ISR settings; do not lower `acks` or replication solely to achieve higher benchmark numbers.
8. Repeat benchmarks with TLS and authentication enabled matching the target environment.

Benchmarks are only valuable when test conditions approximate real workloads. A run lasting only a few seconds may mostly measure the page cache without reflecting sustained storage speed once caches warm or writeback starts exerting backpressure.

## 12. Misconceptions to Avoid

| Misconception | Reality |
| --- | --- |
| Kafka holds all messages in the Java heap. | Kafka relies heavily on the filesystem and OS page cache; the heap primarily serves processes and control structures. |
| Writing to the page cache means data is durably stored. | The page cache is an OS cache; dirty pages must be written back to storage. |
| Kafka always physically reads from disk on every consumer fetch. | Cache hits can serve data from RAM; `sendfile` can transfer data from page cache to socket. |
| Zero-copy means no copying occurs anywhere. | `sendfile` eliminates intermediate copies through user space; transfers to the NIC and kernel/device limits still exist. |
| Increasing `batch.size` always makes the system faster. | Overly large batches can increase memory usage and latency; measure batch fullness and workload. |
| Enabling compression always lowers CPU and latency. | Compression saves bytes but consumes CPU; the codec and payload determine the net result. |
| `acks=all` means fsync on every replica. | `acks=all` is acknowledgment under ISR replication semantics; it does not require fsync after every record. |
| Adding more `log.dirs` always balances load perfectly. | Kafka assigns partitions per directory; hot partitions can still load one disk more heavily. |

## 13. Key Takeaways

- Kafka uses append-only logs per partition to create sequential write patterns and minimize random access.
- The OS page cache serves hot data from RAM and coalesces small writes into larger I/O; the Java heap does not need to hold all messages.
- Producer batching and batch compression reduce request overhead, network traffic, and log storage; balance these against CPU, memory, and latency.
- `sendfile` can transfer data from the page cache to a socket without copying through user space; Kafka does not use this path when SSL/TLS is enabled.
- Page cache does not replace durability. Replication, `acks`, ISR, and `min.insync.replicas` govern write acceptance; fsync carries its own cost.
- Multiple data directories, partition count, segment size, and retention all affect I/O balance and filesystem overhead.
- Diagnose performance using both Kafka and OS metrics together; benchmarks must run long enough to reflect caching, writeback, replication, and replay.

## References

- [Apache Kafka 4.4 Design](https://kafka.apache.org/44/design/design/) — filesystem, page cache, sequential I/O, sendfile, and batch compression.
- [Apache Kafka 4.4 Hardware and OS](https://kafka.apache.org/44/operations/hardware-and-os/) — disks, filesystems, page cache, flushing, and data directory layout.
- [Apache Kafka 4.4 Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/) — `batch.size`, `linger.ms`, `compression.type`, and producer buffers.
- [Apache Kafka 4.4 Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/) — `log.dirs`, flush policy, segments, and `min.insync.replicas`.
- [Apache Kafka 4.4 Topic Configs](https://kafka.apache.org/44/configuration/topic-configs/) — retention, segment size, compression, and cleanup policy.
