# Record Batches, Data Compression, and Integrity Checks

Kafka does not store each message as a separate file. Producers group multiple records belonging to the same partition into a **record batch**, optionally compress the batch, and send it to the partition leader broker. The leader appends the batch to the log segment; followers copy the data through replication. During storage and transmission, Kafka uses checksums to detect certain types of unintended data corruption.

Understanding record batches explains why Kafka achieves high throughput, why batch-level compression is generally more efficient than compressing individual records, and how brokers detect corrupted data. This lesson belongs to the **Storage** chapter of the **KAFKA** module, where learners build event streaming systems with topics, partitions, producers, consumer groups, replication, and KRaft. The content focuses on record/batch formats, compression, and integrity-checking layers.

After this lesson, you will be able to:

- Distinguish between a record, a record batch, and a log segment.
- Identify key metadata fields in a RecordBatch.
- Explain how producers compress batches and how brokers store the codec.
- Choose a codec based on throughput, latency, CPU, and storage size.
- Distinguish Kafka's CRC from cryptographic authentication and backups.
- Inspect compression configurations, read log segment information, and diagnose checksum errors.

## 1. From Record to Log Segment

### 1.1. A record is the logical unit of data

A Kafka record represents an event or piece of data that a producer wants to store in a topic. A record typically has the following components:

| Component | Meaning |
|---|---|
| Key | Optional key used by the partitioner to route the record and group events for the same entity into one partition |
| Value | Event payload, such as JSON, Avro, Protobuf, or binary data |
| Timestamp | Point in time attached to the record according to timestamp type and producer/broker configuration |
| Headers | Additional key-value pairs such as trace ID, correlation ID, or schema version |
| Offset | Position of the record in the partition, assigned by the broker upon appending to the log |

A producer can create a record using the Java API:

```java
ProducerRecord<String, String> record = new ProducerRecord<>(
    "orders",
    "order-9001",
    "{\"eventType\":\"OrderCreated\",\"orderId\":\"order-9001\"}"
);
```

This record has topic `orders`, key `order-9001`, and a JSON string value. Serializers convert the key/value into bytes before the producer packages the data in Kafka's wire format.

### 1.2. A record batch groups multiple records

Producers do not need to issue a separate network request for every record. The Kafka client groups records destined for the same partition into a **record batch**. A batch is an important unit for:

- Sending data efficiently over the network with fewer requests.
- Compressing multiple records together to leverage repetition across payloads.
- Writing to the log sequentially and managing offsets of multiple records in one data region.
- Applying producer metadata such as producer ID, epoch, and sequence when using idempotence or transactions.

```mermaid
flowchart LR
    A[Record 0] --> B[Producer accumulator]
    C[Record 1] --> B
    D[Record 2] --> B
    E[Record 3] --> B
    B --> F[Record batch]
    F --> G[Compress batch]
    G --> H[ProduceRequest]
    H --> I[Partition leader]
```

A batch only groups records for the same partition. If a producer sends data to multiple partitions, the client maintains separate batches for each partition and sends them to the respective leader brokers.

### 1.3. A log segment is the storage unit on the broker

Each partition is stored as a log. The log is divided into **segments** so the broker can manage file sizes, rolling, retention, and indexes. The current segment receives new batches; when a size or time roll condition is met, the broker closes that segment and creates a new one.

A data directory may contain files corresponding to a partition, for example:

```text
orders-0/
  00000000000000000000.log
  00000000000000000000.index
  00000000000000000000.timeindex
  00000000000000001234.log
  00000000000000001234.index
  00000000000000001234.timeindex
```

Segment filenames typically begin with the segment's base offset. The `.log` file contains record batches; indexes help the broker locate data by offset or timestamp more efficiently instead of scanning the entire file. Depending on configuration and topic type, other index files may also exist, such as a transaction index.

```mermaid
flowchart TD
    T[Topic orders] --> P[Partition 0]
    P --> S1[Closed segment]
    P --> S2[Active segment]
    S1 --> L1[.log + offset/time indexes]
    S2 --> L2[.log + offset/time indexes]
    S1 --> R[Retention / cleanup policy]
```

A record batch is a data structure inside the log; a log segment is a file storing many sequential batches. These two concepts are related, but cannot be used interchangeably.

## 2. RecordBatch Structure

### 2.1. Batch metadata fields

In the modern RecordBatch format commonly used today (magic byte 2), a batch has a header describing the data region and the records inside. Key fields include:

| Field | Role |
|---|---|
| `baseOffset` | First offset of the batch in the partition |
| `batchLength` | Length of the batch in bytes following the offset and length prefix |
| `partitionLeaderEpoch` | Leader epoch attached to the batch to help manage leader history |
| `magic` | Record batch format version; value 2 uses the modern RecordBatch format |
| `crc` | CRC32C checksum protecting the batch contents specified by the format |
| `attributes` | Metadata bits such as compression codec, timestamp type, transactional/control flags |
| `lastOffsetDelta` | Offset delta of the last record relative to the base offset |
| `baseTimestamp` / `maxTimestamp` | First and maximum timestamps in the batch according to the format |
| `producerId`, `producerEpoch`, `baseSequence` | Metadata supporting idempotent producers and transactions |
| `records` | Sequence of encoded records in the batch |

The CRC32C of RecordBatch v2 is computed over the portion of the batch starting from `attributes` to the end of the batch, covering metadata and records within the scope defined by the format. Fields preceding the CRC region—such as base offset, batch length, leader epoch, and magic—are not included in that checksum range. Exact byte layout details should be cross-checked against the protocol documentation for the Kafka release in use.

### 2.2. Contents inside a record

Each record in a batch can carry length, attributes, timestamp delta, offset delta, key, value, and headers. Using deltas reduces size because records in the same batch typically have close timestamps and offsets.

Illustrative example of a batch with base offset 100:

```text
RecordBatch
  baseOffset = 100
  lastOffsetDelta = 2
  records:
    Record 0: offsetDelta=0 -> offset 100, key=order-1
    Record 1: offsetDelta=1 -> offset 101, key=order-2
    Record 2: offsetDelta=2 -> offset 102, key=order-3
```

A record's offset is derived from `baseOffset + offsetDelta`. This is the offset within the partition, not a global order across the topic.

### 2.3. Batches also carry metadata for idempotence and transactions

Producer ID, producer epoch, and sequence number help the broker identify batches sent by a producer, detect certain duplicate retries, and maintain the producer's write order. For transactions, attribute bits and control batches indicate whether records belong to a transactional flow or carry control markers.

These fields do not mean every batch participates in a transaction. For a normal producer without idempotence/transactions enabled, some fields may carry default values or sentinel values according to the protocol format.

## 3. Compression Happens at the Batch Level

### 3.1. Why is batch-level compression effective?

Events in the same topic often share repetitive structure: JSON field names, event names, schema markers, key prefixes, or identical status strings. If each record is compressed independently, the codec cannot exploit repetition across records. By grouping multiple records and compressing the entire batch, the codec can find repeating patterns and achieve better size reduction.

For example, a batch of 500 JSON events sharing the same schema often repeats strings like `eventType`, `orderId`, and `createdAt`. Compressing the whole batch takes advantage of this repetition better than compressing each JSON payload separately. Actual reduction depends on payload, codec, batch size, and whether the data has high or low entropy.

Compression can reduce:

- Bytes transmitted over the network between producer and broker.
- Log storage volume needed on the broker.
- Data volume followers must fetch during replication.
- Read/write I/O for the same logical amount of data, in certain workloads.

In return, producers, brokers, or consumers may consume additional CPU for compression/decompression. Thus, compression is a resource trade-off decision rather than something that always lowers total cost.

### 3.2. Producers compress batches before sending

The producer accumulates records, builds a batch, and compresses it according to `compression.type`. The codec is recorded in the RecordBatch attributes. The producer sends the compressed batch to the leader broker.

```mermaid
sequenceDiagram
    participant A as Application
    participant P as Kafka Producer
    participant L as Partition Leader
    participant C as Consumer
    A->>P: send(record)
    P->>P: Serialize key/value
    P->>P: Accumulate records by partition
    P->>P: Build and compress batch
    P->>L: ProduceRequest (compressed batch)
    L->>L: Validate and append batch
    L-->>P: ProduceResponse
    L-->>C: Fetch compressed batch
    C->>C: Decompress and deserialize
```

The broker can preserve the codec chosen by the producer when the topic/broker configuration sets compression type to `producer`. If the broker/topic configuration requires a different codec, the broker may decompress and recompress the batch using the configured codec. Recompression consumes CPU and can increase latency; understand that `compression.type` on the producer and `compression.type` on the topic/broker are two configuration points along the same path.

The consumer receives batches over the Kafka protocol and decompresses them before returning records to the application. Applications typically work with key/value objects after serializers/deserializers have done their work, without needing to decompress each record manually.

## 4. Commonly Used Compression Codecs

Kafka supports multiple codecs; exact support depends on broker/client versions and deployment configuration.

| Codec | General characteristics | When to test |
|---|---|---|
| `none` / `uncompressed` | No compression; low compression CPU but transmits and stores more bytes | Payloads already compressed, small data, or when low latency and CPU constraints take priority |
| `gzip` | Often good compression ratio, but uses more CPU than lighter options | Long-term data retention needing smaller storage size and able to tolerate higher CPU/latency |
| `snappy` | Focuses on compression/decompression speed, typically moderate compression ratio | High-throughput workloads needing a fast codec |
| `lz4` | Fast compression/decompression, often a good balance between CPU and size | Event streams requiring high throughput and low latency |
| `zstd` | Can achieve high compression ratios with multiple compression levels | Need a flexible balance between storage size and CPU; benchmark per level and workload |

There is no single best codec for every system. JSON payloads with many repeated fields may compress well; JPEG images, videos, ZIP files, or already-compressed payloads usually shrink little. A meaningful benchmark must use production-like data and measure producer/broker/consumer CPU, network throughput, disk usage, and p95/p99 latency.

## 5. Configuring Compression and Batching

### 5.1. Producer configuration

Example Java producer configuration:

```properties
bootstrap.servers=localhost:9092
key.serializer=org.apache.kafka.common.serialization.StringSerializer
value.serializer=org.apache.kafka.common.serialization.StringSerializer

compression.type=lz4
batch.size=65536
linger.ms=10
buffer.memory=67108864
acks=all
enable.idempotence=true
```

In this example:

- `compression.type=lz4` selects the batch compression codec on the producer.
- `batch.size=65536` sets a target batch size of 64 KiB per partition accumulator; a batch may be sent before becoming full.
- `linger.ms=10` gives the producer up to an additional wait window to accumulate more records, subject to send conditions and delivery limits.
- `buffer.memory` is the total producer buffer memory allocated for records waiting to be sent.
- `acks=all` and `enable.idempotence=true` illustrate producer reliability settings; these are not compression settings, but they affect the write path.

Increasing `linger.ms` or `batch.size` can produce larger batches and better compression efficiency, though records may wait longer. If the producer sends few records or has very strict low-latency requirements, batches often do not fill up and compression gains may be small.

### 5.2. Topic/broker compression configuration

A topic can specify the codec the broker uses to store batches. The value `producer` preserves the codec chosen by the producer; specific codec values may cause the broker to convert batches to that codec. Verify the effective configuration before benchmarking.

View topic configuration:

```bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name orders \
  --describe
```

Modify topic configuration (only perform in environments where changes are permitted):

```bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name orders \
  --alter \
  --add-config compression.type=producer
```

In production, changing the storage codec can affect broker CPU and the size of new segments. Measure before and after the change, and determine how to handle older data already stored with another codec. Do not change configurations on a heavily loaded cluster without a rollout plan.

### 5.3. Record size and batch limits

Size limits should be evaluated together:

- `max.request.size` on the producer limits the size of outgoing requests.
- `message.max.bytes` on the broker sets the record batch limit accepted by the broker per broker configuration.
- `max.message.bytes` on a topic can override the batch limit for that topic.
- `fetch.max.bytes` and `max.partition.fetch.bytes` affect how much data a consumer fetches.

Configuration names and enforcement may vary across versions. A smaller compressed batch does not mean every limit is measured on the compressed payload; consult the protocol/config documentation for your release. If you have large records, check serialized size, batch size, and limits on every side rather than increasing just one parameter.

## 6. Integrity Checking with CRC

### 6.1. CRC detects unintended data errors

A modern RecordBatch has a CRC32C field. When a batch is created, the checksum is calculated over the byte range defined by the format. When the batch is read or validated, the checksum can be recomputed to detect unintended modifications caused by transmission errors, memory errors, or storage corruption.

If bytes change, the checksum typically no longer matches and Kafka can raise a corruption error rather than silently passing a bad payload to the application. This is especially important when the broker reads segments from disk or processes batches during replication.

### 6.2. CRC is not a cryptographic hash

CRC is designed to detect accidental errors, not to defend against an active attacker. Someone can modify data and recompute the CRC. Therefore, CRC must not be used as a digital signature, MAC, or sender authentication mechanism.

Protection layers solve different problems:

| Mechanism | Purpose | Does not replace |
|---|---|---|
| Record batch CRC32C | Detect unintended byte corruption inside a batch | TLS, digital signatures, or access control |
| TLS | Encrypt and protect network connection integrity; can authenticate peers via certificates | Business correctness checks or backups |
| SASL/ACL | Authenticate clients and control Kafka access permissions | Detecting all forms of on-disk data corruption |
| Replication | Maintain partition copies across multiple brokers | Independent backups or protection against accidental deletion/valid bad writes |
| Application checksum/signature | Verify payload at application boundaries under a dedicated contract | Kafka's replication and log management mechanisms |
| Backup/restore | Recover data after severe failures or erroneous deletions/updates | Immediate corruption detection on individual batches |

If the business requires verifying payloads across multiple systems, an event ID and application-level checksum/hash can be included in the data contract. In that case, producers and consumers must agree on the exact byte sequence being hashed, payload canonicalization rules, and algorithm version.

### 6.3. Where can corruption arise?

Some error sources to consider:

- Storage devices, controllers, or filesystems returning incorrect data.
- RAM or hardware errors altering bytes during processing.
- Process termination mid-write, leaving an incomplete tail at the end of a file.
- Network or software bugs during batch transmission/decoding.
- Inconsistent manual copying of log files while a broker is actively writing.

Kafka has log validation and recovery mechanisms based on segment state, but cannot guarantee protection against all hardware or operational errors. Monitoring broker logs, disk health, filesystems, and replication remains necessary.

## 7. Log Recovery, Segments, and Data Inspection

### 7.1. Broker segment management

The broker writes batches to the active segment. When the segment rolls, it becomes a closed segment and its corresponding indexes are maintained. Retention or compaction can delete/rewrite segments according to topic policy. Consequently, partition directory size depends not only on record count, but also on compression, replication factor, retention, compaction, and write rate.

When a broker restarts, Kafka validates and recovers logs using checkpoint metadata and segment state. Indexes can be verified or rebuilt if needed. If a segment contains corrupted data, log recovery may detect the issue; specific handling depends on where the error occurs and the Kafka version. Do not manually edit `.log` files with an editor or arbitrarily delete segments without a recovery procedure.

### 7.2. Checking log directory location and disk usage

Administrative tools can be used to inspect log directories on brokers:

```bash
kafka-log-dirs.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --broker-list 1
```

Replace the broker ID according to the actual cluster. This command provides log directory and partition replica details on the broker; it helps verify storage distribution, disk usage, and replica state.

### 7.3. Reading log structure with kafka-dump-log

Kafka provides `kafka-dump-log.sh` to inspect record batch information in segment files. Example:

```bash
kafka-dump-log.sh \
  --files /var/lib/kafka/data/orders-0/00000000000000000000.log \
  --deep-iteration \
  --print-data-log
```

The file path is an example only; use the actual log directory on the broker and a tool version compatible with the data. The tool can display offsets, batch metadata, codecs, and records to assist investigation. Run in read-only mode and avoid touching segment files of a running broker directly unless you understand the impact.

## 8. Diagnosing Compression and Integrity Issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| Producer CPU increases after enabling compression | CPU-intensive codec or compression level; small batches causing high overhead | Benchmark another codec, reasonably increase batching, or lower compression level if supported |
| Broker CPU increases even though producer already compresses | Topic/broker sets a codec different from `producer`, forcing the broker to decompress and recompress | Check effective `compression.type` on topic/broker and align codecs |
| Little disk space saved | Payloads already compressed or high entropy; batches too small | Inspect actual data, batch size, linger, and per-topic compression ratio |
| Producer latency increases after raising `linger.ms` | Records wait longer to fill batches | Measure p95/p99 and adjust linger according to SLO |
| `RecordTooLargeException` | Record/batch exceeds client, broker, or topic limits | Check serialized size and size limits on all sides |
| Checksum / invalid record batch error | Corrupted batch, malformed data, or compatibility/log-reading issue | Collect broker logs, identify partition/segment/offset, check disk, and use appropriate dump tools |
| Replicas drop out of ISR as throughput increases | Broker/follower cannot keep up due to CPU, disk, or network | Check replication lag, disk I/O, network, request queue, and compression load |
| Consumer fails to decompress | Unsupported codec / missing dependency or corrupted batch data | Verify client version, codec, and error logs; inspect the batch with appropriate tools |

Do not assume every decompression error is corruption. Distinguish unsupported codecs, incompatible broker/client configurations, oversized records, and invalid checksums using specific exceptions along with broker/client logs.

## 9. Practicing Codec Benchmarking

To select a codec, prepare a dataset representative of production, including small/large payloads, realistic key distribution, and record proportions across topics. Run the same record count, partition count, and replication configuration for each codec.

Record at least:

| Metric | Meaning |
|---|---|
| Input bytes | Total payload bytes before compression |
| Stored bytes | Actual segment storage added during the measurement window |
| Compression ratio | `stored bytes / input bytes`; lower means greater space savings |
| Producer CPU | Compression and processing cost on the producer |
| Broker CPU | Cost to receive, validate, potentially transcode, and serve replication |
| Consumer CPU | Decompression and deserialization cost |
| Network throughput | Bytes transmitted over producer-broker and broker-broker links |
| p95/p99 latency | Write latency from the producer's perspective |
| Under-replicated partitions | Impact of load on followers' ability to keep up |

Perform a warm-up, run long enough to generate multiple segments, and do not compare two runs under differing background loads. If the broker already holds older data using another codec, simply measuring directory size immediately after changing config may not reflect the new codec; isolate a test topic or measure only segments created during the benchmark window.

## 10. Operational Checklist

- [ ] Identified actual payload sizes and distribution.
- [ ] Verified that producers batch records per partition.
- [ ] Selected codec based on CPU, disk, network, and latency benchmarks.
- [ ] Cross-checked producer `compression.type` with topic/broker configuration.
- [ ] Verified record/batch size limits on producer, broker, and consumer.
- [ ] Monitored log segment size, retention, and compaction.
- [ ] Understood that CRC32C detects corruption but is not a cryptographic security mechanism.
- [ ] Set up monitoring for broker logs, filesystems, disk health, and ISR.
- [ ] Established procedures for investigating faulty segments and recovering data.
- [ ] Defined backup/restore independently from replication.

## 11. Self-Check Questions

1. How do a record, a record batch, and a log segment differ?
2. Why does Kafka compress at the batch level instead of compressing each record independently?
3. How do `batch.size` and `linger.ms` affect compression ratio and latency?
4. Which codecs might fit when low CPU is prioritized, and which should be tested when reducing storage size is prioritized?
5. What does `compression.type=producer` on a topic/broker mean?
6. Which data region does RecordBatch's CRC32C protect, and what are its limitations?
7. Why does CRC not replace TLS or digital signatures?
8. Replication can protect against a failed broker, but why does it not replace backups?
9. When encountering an invalid record batch error, which layers should be checked before concluding the log file is corrupted?
10. Which metrics should be measured to choose a suitable codec for production?

## 12. References

- Apache Kafka protocol — Message/Record formats: <https://kafka.apache.org/protocol> — record batch structure, metadata, and checksums.
- Apache Kafka documentation — Producer Configs: <https://kafka.apache.org/documentation/#producerconfigs> — `compression.type`, `batch.size`, `linger.ms`, and producer settings.
- Apache Kafka documentation — Topic Configs: <https://kafka.apache.org/documentation/#topicconfigs> — `compression.type`, size limits, and log policies.
- Apache Kafka operations: <https://kafka.apache.org/documentation/#operations> — managing log directories, segments, retention, and operational tools.

Record batch formats, codecs, and configurations may change across Kafka releases. During implementation, consult the protocol/config documentation for your exact broker and Java client release, and benchmark on production-like data before finalizing settings.
