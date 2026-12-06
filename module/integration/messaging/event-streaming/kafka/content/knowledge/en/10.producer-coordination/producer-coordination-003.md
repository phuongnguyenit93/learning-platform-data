# `compression.type` and CPU, network, and storage costs

## Why compress records before sending to Kafka?

A topic can receive tens or hundreds of MB of data per second. If every record is transmitted and stored in its raw form, the producer needs more bandwidth, the broker writes more bytes to the log, and followers have to replicate more data. Compression reduces the bytes transmitted over the network and stored on disk, in exchange for CPU used by producers and consumers to compress and decompress.

Kafka supports multiple codecs through the `compression.type` configuration, including `none`, `gzip`, `snappy`, `lz4`, and `zstd`. There is no single best codec for all workloads. A high-compression codec can save storage and network bandwidth but increase CPU or latency; a very fast codec can use less CPU but leave more bytes.

The goal of choosing compression is to balance three resource groups:

- **CPU:** compression on the producer, decompression on the consumer, and potentially recompression on the broker if configuration requires it.
- **Network:** reducing bytes from producer to leader, between leader and followers, and from broker to consumer.
- **Storage:** reducing log size on each replica, thereby extending retention or lowering disk costs.

In the KAFKA module, understanding this relationship is essential for coordinating producers with Java/Spring Kafka, increasing throughput while keeping latency, consumer lag, and cluster cost within limits.

## 1. Kafka compresses data at the record batch level

### 1.1 Compress by batch, not individual records

The producer serializes key and value into bytes, selects the partition, and then groups records for the same partition into a record batch. The codec is applied to the batch before the producer sends the request. Therefore, multiple records with repetitive content in the same batch typically compress more effectively than compressing small records independently.

For example, many JSON events sharing the same field names like `orderId`, `eventType`, and `createdAt` often have repeated byte sequences. When records are in the same batch, the codec can exploit that repetition. A small batch with only a few records may not achieve as good a compression ratio as a full batch.

```mermaid
flowchart TD
    A[Application creates record] --> B[Serializer produces bytes]
    B --> C[Partitioner selects partition]
    C --> D[Record accumulator groups batch]
    D --> E[Compression codec compresses batch]
    E --> F[Producer sends compressed batch]
    F --> G[Broker leader appends to log]
    G --> H[Consumer fetches and decompresses batch]
```

Batch-level compression is why `batch.size` and `linger.ms` can affect the compression ratio. If a producer sends records too sparsely or has too many partitions with little data per partition, batches may not fill up and compression effectiveness drops.

### 1.2 How do batch size and linger affect compression?

`batch.size` sets the target batch size for each partition. `linger.ms` lets the producer wait a short period to accumulate more records into a batch before sending. These two settings can improve batching and compression, but increase wait time or required memory.

| Configuration | When increasing value | Potential benefits | Potential costs |
|---|---|---|---|
| `batch.size` | Batches can become larger | More effective compression, fewer requests | Uses more buffer; batches may not fill if traffic is low |
| `linger.ms` | Producer waits longer to accumulate a batch | Fuller batches, reduced request overhead | Increases send wait latency, especially at low load |
| `compression.type` | Selects compression codec | Fewer bytes on network and disk | Increases CPU and processing time |

Do not increase `batch.size` or `linger.ms` solely to achieve a high compression ratio. Check p95/p99 produce latency, request count, actual batch size, and throughput. For systems requiring fast responses, a smaller linger value may be more suitable even if the compression ratio is slightly lower.

## 2. Codecs supported by Kafka

The Kafka producer supports the following common values for `compression.type`:

| Codec | Typical characteristics | When to try | Trade-offs to measure |
|---|---|---|---|
| `none` | No compression, lowest CPU | Already-compressed payloads, small data, or CPU is the bottleneck | Higher network and storage usage |
| `gzip` | Usually good compression ratio | Network/storage is expensive, payloads have high repetition | Compression/decompression CPU and latency can be high |
| `snappy` | Prioritizes speed, moderate compression | Workloads needing fast compression with relatively low CPU | May save fewer bytes than gzip or zstd |
| `lz4` | Fast decompression, high throughput, usually low CPU | High-volume, latency-sensitive streams | Compression ratio depends on payload and may be lower than strong codecs |
| `zstd` | Good balance of compression ratio and speed across many workloads | Need to reduce network/storage while maintaining performance | CPU and compression ratio depend on compression level |

These are relative tendencies, not a fixed ranking. Actual results depend on CPU, library version, batch size, payload entropy, compression level, and concurrent load. Benchmark with real data before choosing a codec for production.

### 2.1 `none`

`none` skips the compression step. The producer saves CPU and can reduce per-batch processing latency. In return, the producer sends more bytes, the broker stores more data, and followers replicate more bytes.

This codec can make sense when payloads are already internally compressed, such as JPEG images, video, ZIP files, or encrypted data. Compressing high-entropy payloads further rarely saves significant space and can even make a batch larger due to format overhead.

### 2.2 `gzip`

`gzip` typically yields good compression ratios on text data with many repeated strings. It can significantly reduce the size of JSON logs or structured events, though compression and decompression CPU cost is usually higher than speed-oriented codecs.

Try gzip when network or storage is the primary constraint and CPU still has headroom. Measure both producer latency and consumer CPU since decompression cost shows up on the read side.

### 2.3 `snappy`

`snappy` aims for fast compression/decompression with moderate compression. It is worth trying when you need to reduce network and storage somewhat without excessive CPU cost.

If payloads are already very small or have little repetition, the benefit may be negligible. Compare against `lz4` and `zstd` using equivalent batch sizes and workloads.

### 2.4 `lz4`

`lz4` is often well suited for high-throughput, low-latency streams because its decompression speed is very good. It usually reduces network and disk usage without consuming too much CPU compared to heavy compression codecs.

With a consumer group having many instances, cumulative decompression cost can still be substantial. Measure CPU on consumers while reading at production rates, especially when each record also needs deserialization, validation, and database updates.

### 2.5 `zstd`

`zstd` offers multiple compression levels and often strikes a good balance between compression ratio and speed. Higher compression levels can reduce bytes further but increase CPU and latency. Specific compression level configuration depends on the Kafka client and library version; check the properties supported by your running version rather than copying a value from another environment.

Zstd is a strong candidate to benchmark when you need substantial network/storage savings while still wanting high throughput. Compare at least a default level and a higher compression level to see whether the extra byte savings justify the additional CPU.

## 3. Where is compression cost distributed in the cluster?

### 3.1 Producer bears the compression cost

The producer performs serialization, batching, and compression before sending. Therefore, producer application CPU increases when a codec is enabled. If the producer runs inside the same service handling business logic, CPU used for compression can compete with request-handling threads, GC, and domain logic.

If the producer sends to many partitions, each partition has its own accumulator/batch. Many partitions with low traffic can create many small batches, reducing compression efficiency and increasing request overhead. This is another reason to look at both partition count and batching when measuring compression.

### 3.2 Producer-to-broker network and replication

The producer sends compressed batches to the partition leader, so client-to-broker bandwidth can drop in bytes. Followers fetch data from the leader and typically replicate the compressed record batch as-is, so replication traffic can also decrease when the batch retains its codec.

This is especially valuable in multi-broker or multi-rack/AZ clusters, where replication traffic accounts for a large share of internal network usage. However, if the broker has to decompress and recompress due to codec configuration or message format conversion, the broker incurs extra CPU and the forwarded data size may change.

### 3.3 Broker stores compressed logs

Kafka stores record batches in log segments. With a configuration that preserves the producer's codec, compressed batches can be stored directly in the log. Disk usage drops according to the actual compression ratio, which can extend retention or reduce disk provisioning costs.

The broker still needs to store indexes, metadata, and log access structures. Thus, total disk usage does not shrink by the exact same percentage as the payload. When sizing storage, add overhead and headroom for active segments, compaction, replica recovery, and traffic spikes.

### 3.4 Consumer must decompress

The consumer fetches batches from the broker and decompresses them before the application receives records for processing. Network egress from the broker may be lower, but consumer CPU rises. If consumers are CPU-bound, lag can increase even though the broker is sending fewer bytes.

When multiple consumer groups read the same topic, each group still receives and decompresses its own stream of data. Compression saves network per fetch stream, but does not eliminate deserialization, validation, and business processing costs.

```mermaid
flowchart LR
    P[Producer\nSerialize + Compress] -->|Compressed batch| L[Partition Leader\nAppend log]
    L -->|Compressed batch| F1[Follower 1]
    L -->|Compressed batch| F2[Follower 2]
    L -->|Compressed batch| C[Consumer\nFetch + Decompress]
```

## 4. Configuring `compression.type` on producer and topic

### 4.1 Configuring on the producer

The producer's `compression.type` determines which codec is used when compressing record batches. Common values are `none`, `gzip`, `snappy`, `lz4`, or `zstd`.

Java producer configuration example:

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.COMPRESSION_TYPE_CONFIG, "zstd");
props.put(ProducerConfig.BATCH_SIZE_CONFIG, 32 * 1024);
props.put(ProducerConfig.LINGER_MS_CONFIG, 5);

KafkaProducer<String, String> producer = new KafkaProducer<>(props);
```

In this example, the producer uses zstd and waits up to a short window to accumulate batches. The `batch.size` and `linger.ms` values are only illustrative starting points; measure against actual throughput and latency.

### 4.2 Configuring in Spring Boot

Spring Boot can configure the producer using the `compression-type` property:

```yaml
spring:
  kafka:
    producer:
      compression-type: lz4
      batch-size: 32768
      properties:
        linger.ms: 5
        enable.idempotence: true
```

If you need to pass the Kafka client property directly, you can use `spring.kafka.producer.properties.compression.type`. Do not declare conflicting values in two places; verify the final configuration received by the Kafka producer.

### 4.3 Topic can preserve or override the codec

The topic config `compression.type` controls how the broker handles a record batch's codec. Common values include:

- `producer`: preserve whatever codec the producer used.
- `uncompressed`: broker writes uncompressed data.
- `gzip`, `snappy`, `lz4`, `zstd`: instruct the broker to use the specified codec for the topic's data.

Example setting a topic to preserve the producer's codec:

```bash
kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type topics --entity-name orders \
  --alter --add-config compression.type=producer
```

If the topic requires a codec different from the one the producer uses, the broker may have to decompress and recompress the batch to satisfy the topic configuration. This consumes CPU on the broker. If the goal is to let the producer choose the codec and keep the compressed batch as-is, use `compression.type=producer` at the topic level.

Configuration names and scopes can vary by Kafka version. Check actual topic configurations using the describe/configs command and the documentation for your running broker version.

## 5. Calculating compression ratio and storage savings

To compare codecs, define the compression ratio:

\[
CompressionRatio = \frac{CompressedBytes}{UncompressedBytes}
\]

For example, a ratio of 0.35 means the compressed batch is about 35% of its original size. The proportion of bytes saved is:

\[
SpaceSaved = 1 - CompressionRatio
\]

With a ratio of 0.35, the savings are approximately 65%. If the ratio is greater than 1, the compressed batch is larger than the original data; the codec is adding overhead rather than saving space.

### 5.1 Retention storage example

Suppose a topic receives an average of 50 MB/s of uncompressed data, has a 7-day retention, an observed compression ratio of 0.35, and a replication factor of 3.

Uncompressed data size for one replica over 7 days:

\[
50 \times 604800 = 30,240,000\ MB \approx 30.24\ TB
\]

After compression, one replica needs about:

\[
30.24 \times 0.35 = 10.584\ TB
\]

With replication factor 3, total log storage across all replicas is approximately:

\[
10.584 \times 3 = 31.752\ TB
\]

Compared to roughly 90.72 TB uncompressed, this example saves nearly 59 TB before overhead. When provisioning disk, still add indexes, segments, compaction, operational headroom, and reserve capacity for reassignments or broker recovery.

### 5.2 Network example

If producers generate 50 MB/s of raw data and the measured ratio is 0.35, the producer-to-leader stream can drop to around 17.5 MB/s of compressed payload. With RF=3, the leader also serves two followers; if batches retain their codec, total replication payload traffic can be roughly 35 MB/s across both follower streams, excluding protocol overhead.

If three consumer groups all read the entire topic, each group creates a separate fetch stream. Compression reduces bytes per stream, though total network egress still depends on the number of groups, read rates, and whether consumers read concurrently.

### 5.3 Compression ratio is not constant

Do not use a compression ratio measured from a few sample records to calculate annual storage. The ratio varies by event type, batch size, key/value serializer, repeated fields, and over time. Measure per topic and across different load phases if payloads change significantly.

## 6. Payload type determines compression efficiency

| Payload | Typical compressibility | Suggestion |
|---|---|---|
| JSON with repeated field names | Fairly good | Try lz4, zstd, and gzip |
| Text logs with many repeated patterns | Good | Benchmark zstd/gzip if storage matters |
| Avro/Protobuf with schemas and numeric data | Depends on structure and batch | Compare lz4 with zstd; do not assume binary is always hard to compress |
| UUIDs or random ID strings | Low to moderate | Measure with real data; avoid expecting high ratios |
| JPEG images, video, ZIP, or already-compressed payloads | Usually low | Try `none` or a very fast codec |
| Encrypted payloads | Usually very low | Compress before encrypting at the application layer if possible; avoid recompressing ciphertext |

Compression is effective when a batch has redundancy: repeated character sequences, repeated field names, patterned values, or similar structure. Random data, ciphertext, and already-compressed payloads typically leave few patterns for the codec to exploit.

## 7. Balancing CPU, network, and storage

### 7.1 When network is the bottleneck

If the producer or broker frequently hits network limits, choosing a codec with a better compression ratio can increase the number of records transmitted within the same bandwidth. However, ensure producers and consumers still have CPU to compress/decompress. If CPU is already saturated, a heavy codec can reduce throughput.

### 7.2 When storage is the bottleneck

If retention is long and disk is a major cost, a codec with a good compression ratio can reduce space across all replicas. With RF=3, each byte saved on one replica can produce more than three times the total savings across the cluster. Account for overhead and the actual compression ratio after batches are stored.

### 7.3 When CPU is the bottleneck

If producers or consumers already have high CPU usage, try `lz4`, `snappy`, or `none` depending on the data and available network/storage headroom. Also check whether compression increases GC, thread contention, or batch-processing time.

### 7.4 When latency is a critical requirement

Heavy compression codecs can increase the time before a request is sent and the time consumers spend decompressing. Large batching or long linger also increases wait time. Measure end-to-end p95/p99, not just average throughput.

| Primary scenario | Codec to try first | What to monitor |
|---|---|---|
| CPU-constrained, low latency | `lz4`, `snappy`, or `none` | Producer/consumer CPU, p99 latency |
| Network-constrained | `zstd`, `gzip`, `lz4` | Bytes in/out, CPU, request latency |
| Storage and retention are priority | `zstd`, `gzip` | Compression ratio, disk growth, CPU |
| Already-compressed/encrypted payloads | `none` or `lz4` to test | Ratio may be near 1 or greater than 1 |
| Need a balanced choice | `lz4` and `zstd` | CPU per MB saved, throughput, and p99 |

This is a suggested testing order, not a default production configuration. Decisions should be based on benchmarks.

## 8. Benchmarking codecs fairly

To compare `gzip`, `snappy`, `lz4`, and `zstd`, hold other variables constant:

1. Use the same payload set representative of production data, including medium and large records.
2. Keep partition count, key distribution, producer concurrency, and consumer groups identical.
3. Keep the same `batch.size`, `linger.ms`, serializers, appropriate compression level, and replication factor.
4. Run a warm-up before collecting metrics, then measure long enough to observe steady load.
5. Record throughput in records/sec and MB/sec, p95/p99 produce latency, producer/broker/consumer CPU, and network.
6. Measure actual log storage after retention/segments stabilize, not just temporary file sizes.
7. Check consumer lag, replication lag, and ISR throughout the test.
8. Repeat each codec under equivalent conditions; avoid running competing benchmarks on the same cluster.

A result table can follow this structure:

| Codec | Compression ratio | Producer CPU | Broker CPU | Consumer CPU | Network MB/s | Disk growth | p99 latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| none | 1.00 | ... | ... | ... | ... | ... | ... |
| gzip | ... | ... | ... | ... | ... | ... | ... |
| snappy | ... | ... | ... | ... | ... | ... | ... |
| lz4 | ... | ... | ... | ... | ... | ... | ... |
| zstd | ... | ... | ... | ... | ... | ... | ... |

Choose the codec based on business objectives. If zstd saves an extra 10% disk but drives producer CPU high enough that p99 breaches the SLA, it may not be the right choice. If lz4 uses low CPU while network stays below limits and storage meets retention, it may be the better option.

## 9. Metrics to monitor

### 9.1 Producer

Monitor `compression-rate-avg` and `compression-rate-max` if provided by your Kafka client version, along with `batch-size-avg`, `record-send-rate`, `request-size-avg`, `record-retry-rate`, and `bufferpool-wait-time`. Correlate the compression ratio with producer CPU, throughput, and p95/p99 latency.

### 9.2 Broker

Monitor bytes in/out, network utilization, disk write throughput, disk utilization, request handler idle, CPU, and replication traffic. If a topic forces the broker to recompress batches, watch broker CPU and produce latency to quantify the codec conversion cost.

### 9.3 Consumer

Monitor CPU, fetch rate, bytes consumed, deserialize time, processing time, and consumer lag. If network bytes drop while consumer CPU and lag rise, decompression or business processing may have become the bottleneck.

Exact metric names and how they are exposed may vary by Kafka/client version. Check the metrics available in JMX or client metrics of your running environment, then build dashboards against your workload baseline.

## 10. Common mistakes when enabling compression

| Mistake | Consequence | Fix |
|---|---|---|
| Choosing gzip solely for high ratio | Producer/consumer CPU spikes and latency breaches SLA | Benchmark lz4, snappy, and zstd as well |
| Compressing already-compressed or encrypted payloads | Almost no byte reduction; batches can even grow larger | Use `none` or a fast codec; compress before encrypting if you control the payload |
| Batches too small | Low compression ratio and high request overhead | Tune `batch.size` and `linger.ms` within the latency budget |
| Too many partitions with sparse traffic | Per-partition batches do not fill | Evaluate partition count and traffic distribution |
| Measuring only producer CPU | Misses decompression cost on consumers | Measure producer, broker, and consumer |
| Topic forces a different codec from producer | Broker may have to recompress, raising CPU | Use `compression.type=producer` if you want to preserve the producer codec |
| Using ratio from small sample data | Misestimates storage/retention | Benchmark representative payloads and batches |
| Raising compression level without measuring latency | Saves few extra bytes while CPU spikes | Compare compression levels by CPU cost per byte saved |

## 11. Process for choosing a codec for production

1. Identify whether the current bottleneck is CPU, network, disk, or latency.
2. Sample real payloads per topic and measure compression ratio at the expected batch size.
3. Benchmark `none`, `lz4`, `snappy`, and `zstd`; include `gzip` if storage/network is the priority.
4. Select a codec that meets throughput and p99 latency while leaving CPU headroom.
5. Check topic `compression.type` to see whether the broker preserves or converts the codec.
6. Roll out per producer/topic, monitoring CPU, bytes in/out, disk growth, ISR, and consumer lag.
7. Compare post-rollout metrics with baseline and roll back if SLA or stability degrades.

If multiple different producers write to the same topic, align on a codec strategy. A topic with `compression.type=producer` allows each producer to send its own codec, but codec diversity requires consumers to support all codecs and makes cost comparisons harder. A unified codec policy makes operations more predictable.

## Conclusion

`compression.type` determines the codec that compresses record batches on the producer. Compression reduces bytes transmitted over the network and stored on disk, but increases compression CPU on the producer, decompression CPU on the consumer, and potentially broker CPU if the broker has to convert codecs. Effectiveness depends on the data, batch size, linger, compression level, and replication topology.

When choosing a codec for KAFKA, benchmark with production-like payloads and configurations while measuring CPU, network, disk, throughput, p99 latency, and consumer lag simultaneously. Use `lz4` or `snappy` when speed is the priority, test `zstd` or `gzip` when greater byte savings are needed, and keep `none` for already-compressed data or when CPU cost outweighs the benefit. The final decision should be based on total resource cost across producer, broker, and consumer, not a single compression ratio in isolation.
