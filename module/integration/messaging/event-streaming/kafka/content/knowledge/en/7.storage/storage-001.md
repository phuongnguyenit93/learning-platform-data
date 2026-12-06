# Log Segment Structure, Offset Index, and Time Index

Kafka stores data for each partition as a log divided into multiple segments on disk. When a producer sends records, the broker appends the data to the active segment. Closed segments can be retained according to retention policies or processed by the log cleaner if the topic enables compaction.

To find a record by offset or timestamp, Kafka does not have to sequentially read the entire log from the beginning. Each segment has indexes that support fast lookup: the offset index maps logical offsets to byte positions in the log file, while the time index helps find the offset corresponding to a point in time. After locating an approximate position, the broker reads and inspects the record batches in the log to determine the exact result.

Understanding this structure explains why Kafka can perform sequential writes with high throughput, why indexes are sparse, why retention deletes by segment, and why a consumer's offset differs from a byte position on disk.

## 1. From Topic and Partition to Log on Disk

A topic is the name of the data stream that producers write to. Each topic is divided into one or more partitions. Each partition is an independent log, with its own offset ordering, and is maintained by a broker holding a leader or follower replica.

On the broker, partition data is stored in the directories configured under **log.dirs**. A partition directory is typically named in the format:

~~~text
<topic>-<partition>
~~~

For example, partition 0 of the `orders` topic might be stored at:

~~~text
/data/kafka/orders-0/
~~~

A partition log is not necessarily a single large file. It is split into multiple log segments. Each segment contains a contiguous range of records in append order and has accompanying index files.

~~~text
log.dirs/
└── orders-0/
    ├── 00000000000000000000.log
    ├── 00000000000000000000.index
    ├── 00000000000000000000.timeindex
    ├── 00000000000000000000.txnindex
    ├── 00000000000000125000.log
    ├── 00000000000000125000.index
    ├── 00000000000000125000.timeindex
    └── 00000000000000125000.txnindex
~~~

The numbers in the filenames are the base offset of the segment, zero-padded to a fixed width. For example, a segment starting at offset 125000 has filenames starting with `00000000000000125000`.

A partition typically has multiple closed segments and one active segment. The newest segment receives subsequent appended records. When a segment rolls, it becomes a closed segment and a new segment begins.

## 2. Lifecycle of a Log Segment

### 2.1. Active segment and closed segment

The **active segment** is the segment currently receiving new records. The broker appends record batches sequentially to the end of this segment's `.log` file. The corresponding indexes are updated as needed.

When a segment meets a roll condition, the broker closes the current segment and creates a new one. Conditions typically relate to:

- Segment size reaching **segment.bytes**.
- Segment age reaching **segment.ms**.
- Certain other internal conditions that require the segment to be rolled.

Common topic configurations used to control segment lifecycle:

| Configuration | Meaning |
|---|---|
| segment.bytes | Target maximum size of a segment before rolling |
| segment.ms | Maximum time before a segment is rolled by age |
| segment.jitter.ms | Random jitter range for roll time to avoid many partitions rolling simultaneously |
| retention.ms | Data retention duration under the delete policy |
| retention.bytes | Log size limit per partition before deleting old segments |
| cleanup.policy | Data cleanup policy: delete, compact, or combined |

Broker default values can be overridden by topic-level configurations. You should check the effective configuration of a topic instead of assuming all topics use the same values.

### 2.2. Rolling a segment does not delete data

Rolling only transitions the current segment to the closed state and starts the next segment. Old records remain on disk.

Example:

~~~text
Before roll:
  00000000000000000000.log  <- active

After roll:
  00000000000000000000.log  <- closed
  00000000000000125000.log  <- active
~~~

A closed segment may be deleted by retention or compacted by the log cleaner depending on the cleanup policy. Therefore, the appearance of a new segment file does not mean records in the old segment have been deleted.

### 2.3. A segment consists of multiple files

Common files sharing the same base offset:

| File | Role |
|---|---|
| .log | Contains record batches and the actual segment data |
| .index | Offset index, supporting mapping offsets to byte positions in .log |
| .timeindex | Time index, supporting finding offsets by timestamp |
| .txnindex | Stores information about aborted transactions related to the segment to support read_committed processing |

Not every segment at every moment has all auxiliary files in the same state. Some files are created, expanded, or recovered during broker operation. Detailed structure may vary across Kafka versions.

## 3. What does a .log file contain?

A `.log` file contains record batches appended in order. In modern Kafka versions, records are typically grouped into batches to reduce network, I/O, and CPU overhead. A batch can contain multiple records and metadata such as:

- Base offset and offset deltas of records in the batch.
- Timestamp and timestamp type.
- Producer ID, epoch, and sequence when the batch is written by an idempotent or transactional producer.
- Compression codec if the batch is compressed.
- Control flag or transaction information when applicable.
- Key, value, and headers of each record.

Kafka writes data in an append-only fashion at the end of the log. This model supports efficient sequential writes and leverages the operating system's page cache.

An offset is the logical position of a record in a partition, not the byte offset of the file. A record with offset 125010 does not mean the record is located at byte 125010 in the `.log` file. The byte position is looked up through the offset index.

### Offsets are not necessarily contiguous in the data seen by consumers

Offsets increase along the partition log, but consumers should not assume that every offset number corresponds to an application record that they receive.

Offset gaps can occur due to:

- Log compaction removing older records while preserving the offsets of remaining records.
- Aborted transactions; consumers using `read_committed` do not receive records belonging to aborted transactions.
- Control batches or internal Kafka mechanisms occupying offsets in the log.
- Retention advancing the log start offset and removing old segments.

Therefore, an offset is a logical coordinate within a partition. It is not a contiguous sequence number of the messages that a specific consumer has processed.

## 4. Offset Index: Mapping Offsets to Byte Positions

The offset index resides in the `.index` file. It helps the broker quickly locate the approximate position of an offset in the `.log` file.

An offset index entry basically contains:

- Relative offset: offset relative to the segment's base offset.
- Physical position: byte position in the `.log` file where the corresponding batch/record starts.

Illustrative example:

~~~text
Segment base offset = 125000

offset index:
  relativeOffset  -> physicalPosition
  0               -> 0
  128             -> 8192
  256             -> 16384
  384             -> 24576
~~~

If the broker needs to read offset 125270, it does not need to find an exact entry for 125270. It finds the nearest entry with a relative offset no greater than 270, then starts reading from the corresponding physical position and scans forward through the record batches until it finds the required offset.

### 4.1. Why is the offset index sparse?

Kafka does not write an index entry for every record. The index is sparse, meaning it only writes an entry after a certain amount of data.

The broker uses the **log.index.interval.bytes** setting to control the byte append interval between adding entries to the offset index. Consequently:

- The index is much smaller than the log file.
- Lookup requires two stages: finding the nearest entry in the index, then scanning the remaining portion of the log.
- Increasing index density can reduce the amount of data that must be scanned, but causes the index to occupy more storage.
- Decreasing index density saves space, but can increase the amount of data that must be read when looking up an offset.

This is a trade-off between storage space and lookup cost. The index does not need to contain every offset for lookup to remain efficient.

### 4.2. Record lookup process by offset

~~~mermaid
flowchart TD
    A["Consumer requests offset N"] --> B["Broker identifies the segment containing N"]
    B --> C["Look up the segment's offset index"]
    C --> D["Find the entry with the nearest relative offset <= N"]
    D --> E["Get the physical byte position"]
    E --> F["Read .log from that position"]
    F --> G["Scan record batches and check offset"]
    G --> H["Return matching data to consumer"]
~~~

The actual process also considers log start offset, log end offset, transaction visibility, replica state, and other fetch conditions. The diagram illustrates the basic lookup path.

### 4.3. Base offset and relative offset

Each segment has its own base offset. The offset index stores relative offsets to reduce the size of the stored values.

Example:

- The segment starts at offset 125000.
- The target record has offset 125270.
- The corresponding relative offset is 270.

When searching, the broker combines the segment's base offset with the relative offset in the index to determine the logical offset, then uses the physical position to read the log file.

## 5. Time Index: Finding Offsets by Timestamp

The offset index answers the question: "Where is offset N in the log file?"

The time index answers a different question: "Starting from timestamp T, which offset should reading begin at?"

The time index resides in the `.timeindex` file. Its entries store timestamp information and the corresponding offset. Like the offset index, the time index is sparse and helps the broker locate a suitable log region before scanning actual records.

Illustrative example:

~~~text
time index:
  timestamp (ms)     -> offset
  1730000000000      -> 125000
  1730000060000      -> 125180
  1730000120000      -> 125360
  1730000180000      -> 125540
~~~

When a client requests an offset lookup by timestamp, the broker uses segment metadata and the time index to find a candidate position, then inspects records in the log to return the appropriate offset according to API semantics.

### 5.1. Where does a record's timestamp come from?

Kafka supports two common ways of interpreting timestamps:

- **CreateTime:** timestamp provided by the producer when creating the record.
- **LogAppendTime:** broker assigns the timestamp when appending the record to the log.

The **message.timestamp.type** configuration determines which timestamp type is used on the broker/topic side depending on version and environment configuration.

With CreateTime, the timestamp can reflect when the business event occurred, but depends on the producer's clock and supplied data. With LogAppendTime, the timestamp reflects when the broker wrote the record, which is more convenient when observing ingestion time at Kafka.

The time index supports searching by timestamp; it does not turn a partition into a database arbitrarily queryable by time, nor does it establish a global ordering across partitions.

### 5.2. Example of finding offsets with KafkaConsumer

The Java Kafka Consumer provides **offsetsForTimes** to look up the first offset matching a requested timestamp per partition:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;

import org.apache.kafka.clients.consumer.Consumer;
import org.apache.kafka.clients.consumer.OffsetAndTimestamp;
import org.apache.kafka.common.TopicPartition;

public class TimestampSeekExample {
    public static void seekToTime(
            Consumer<String, String> consumer) {
        TopicPartition partition =
            new TopicPartition("orders", 0);

        long timestamp = Instant
            .parse("2026-01-15T10:00:00Z")
            .toEpochMilli();

        consumer.assign(List.of(partition));

        Map<TopicPartition, OffsetAndTimestamp> result =
            consumer.offsetsForTimes(
                Map.of(partition, timestamp)
            );

        OffsetAndTimestamp match = result.get(partition);
        if (match != null) {
            consumer.seek(partition, match.offset());
        }
    }
}
~~~

If no offset with a matching timestamp is found, the returned value for the partition can be `null`. The application needs to handle this case, for example by keeping the current position, seeking to the end, or reporting no data according to business policy.

**offsetsForTimes** is a convenience API for lookup; the broker performs the search based on timestamps and logs/indexes. The API does not require the application to read `.timeindex` files directly.

## 6. How Does the Broker Find Records?

When a consumer fetches from a partition at offset N, the broker must identify the segment containing N.

An overview:

1. The broker checks the log start offset and log end offset to determine the range of currently available data.
2. The broker identifies the segment with a base offset matching N.
3. The broker uses the segment's offset index to find the nearest physical position.
4. The broker reads the `.log` file from that position.
5. The broker scans record batches, skips past records before N, and applies visibility conditions if any.
6. The broker returns matching records within the limits of the fetch request.

For timestamp-based queries, the broker uses the time index to find a candidate offset, then proceeds to read the log to verify.

The two indexes support two different types of lookups:

| Component | Input | Supported Result | File |
|---|---|---|---|
| Offset index | Logical offset | Approximate byte position in segment | .index |
| Time index | Timestamp | Corresponding candidate offset | .timeindex |
| Log segment | Byte position/offset | Actual record batches | .log |
| Transaction index | Aborted transaction info | Helps skip data regions belonging to aborted transactions when reading read_committed | .txnindex |

Indexes only help with fast lookup. Actual record data still resides in the `.log` file.

## 7. Segment Rolling, Retention, and Compaction

Segments are a crucial unit in the data lifecycle. Kafka generally performs data cleanup by segment rather than arbitrarily trimming individual records in the middle of a log file.

### 7.1. Time-based or size-based retention

If a topic uses **cleanup.policy=delete**, Kafka can delete old segments when they exceed **retention.ms** or **retention.bytes**.

Example:

~~~text
orders-0/
  segment 0: offset 0 - 124999       <- old, eligible for deletion
  segment 1: offset 125000 - 249999  <- retained
  segment 2: offset 250000 - ...     <- active
~~~

When old segments are deleted, the log start offset may advance. A consumer holding a committed offset lower than the log start offset may encounter `OffsetOutOfRangeException` or need to apply `auto.offset.reset` depending on configuration.

**retention.bytes** applies per partition log, not as a total limit for the entire topic. Total topic storage also depends on the partition count and replication factor.

### 7.2. Log compaction

If a topic uses **cleanup.policy=compact**, Kafka retains the latest state per key through a background compaction process. The log cleaner processes closed segments and can produce compacted segments. The active segment currently receiving writes is not treated as a completed segment for the cleaner to compact immediately.

For example, the same key appears multiple times:

~~~text
offset 10: key=customer-42, value=ACTIVE
offset 25: key=customer-42, value=SUSPENDED
offset 41: key=customer-42, value=ACTIVE
~~~

After compaction runs, Kafka can keep the latest record for the key in the compacted portion of the log. Because cleanup runs in the background, older records may still exist for some period of time.

A tombstone (non-null key, null value) marks the deletion of a key's state in a compacted topic. Tombstones are retained for a configured duration before they can be removed in a subsequent compaction pass.

### 7.3. Combining compact and delete

A topic can be configured with **cleanup.policy=compact,delete**. In that case:

- Compaction removes older versions per key.
- Retention can delete old segments based on time or size.
- Tombstones still follow the tombstone retention duration.

You need to clearly understand the data retention objective before choosing a cleanup policy. An event history that needs to keep every event for a period of time can use `delete`. A topic storing the latest state per key typically uses `compact`. A topic can combine both mechanisms if the data requirements fit.

## 8. Consumer Committed Offset Differs from Offset Index

This is a common point of confusion when learning about storage.

**Offset index** is an auxiliary file of a partition log on the broker. It helps the broker map logical offsets to byte positions in segment files.

**Committed offset** is the progress that a consumer group has confirmed. Kafka stores consumer group progress in the internal topic **__consumer_offsets**.

The two types of offsets serve different purposes:

| Criterion | Offset index | Consumer committed offset |
|---|---|---|
| Where is it located? | `.index` file in the partition log directory | Internal topic `__consumer_offsets` |
| Who does it belong to? | A segment of a partition | A consumer group and topic partition |
| What is it used for? | Finding record positions on disk | Tracking committed read progress |
| Is it record data? | No, it is an index file | Internal metadata stored by Kafka |
| Who uses it? | Broker when looking up logs | Consumer group coordinator and consumers |

The committed offset typically represents the next position the group will read after recovery. Applications need to manage commit timing appropriately alongside business processing to avoid losing records or duplicate processing.

You should not look for committed offsets in the `.index` files of a data topic. These two mechanisms relate to each other when a consumer resumes reading, but they are stored and managed separately.

## 9. How Are Indexes Created, Expanded, and Recovered?

The offset index and time index are updated by the broker during appends. Because indexes are sparse, they are significantly smaller than the log data.

Some relevant broker configurations:

| Configuration | Impact |
|---|---|
| log.dirs | Root directories used to store partition logs |
| log.index.interval.bytes | Byte append interval between offset index entries |
| log.index.size.max.bytes | Maximum size limit of the offset index |
| log.segment.bytes | Default segment size on the broker |
| log.roll.ms | Default segment roll time on the broker |
| log.retention.ms | Default time-based retention |
| log.retention.bytes | Default size-based retention |

Default broker configuration names may have corresponding topic configurations such as **segment.bytes**, **segment.ms**, **retention.ms**, and **retention.bytes**. Distinguish broker defaults from topic overrides when reading effective configurations.

If the broker detects missing or inconsistent indexes during startup/recovery, Kafka can scan the log to rebuild the indexes. This process consumes I/O and time depending on data size.

Do not manually delete or modify `.index` or `.timeindex` files while the broker is running to troubleshoot errors. Read the broker logs and use recovery procedures appropriate for the Kafka version, replica state, and data copies.

## 10. Observing and Inspecting Log Segments

### 10.1. Checking log directories on the broker

You can use **log.dirs** in the broker configuration to identify storage directories. Each partition directory contains its corresponding segments and indexes.

Example structure:

~~~text
/data/kafka/
  orders-0/
  orders-1/
  payments-0/
  payments-1/
~~~

Do not infer the entire cluster health from a single directory. Cross-check replica assignments, leaders, ISR, and log directory health.

### 10.2. Viewing broker log directories

The **kafka-log-dirs.sh** tool helps inspect log directory information and replicas stored on a broker:

~~~bash
kafka-log-dirs.sh \
  --bootstrap-server broker-1:9092 \
  --describe \
  --broker-list 1
~~~

The output can help check replica sizes and storage directories. Depending on the Kafka version, output format and parameters may differ.

### 10.3. Reading segment contents with kafka-dump-log

For segment files on a broker, the **kafka-dump-log.sh** tool can help analyze record batches and log data:

~~~bash
kafka-dump-log.sh \
  --files /data/kafka/orders-0/00000000000000000000.log \
  --print-data-log
~~~

This is an operation to inspect files on the broker's filesystem. Make sure to use the right path, read permissions, and a tool version compatible with the data. Do not edit segment files manually.

### 10.4. Metrics to monitor

| Metric or symptom | Meaning to investigate |
|---|---|
| Rapidly increasing disk usage | High write rate, retention not yet cleaning up, or unsuitable segment rolling |
| Many small segments | Segments rolling too frequently or low traffic, increasing metadata/file overhead |
| Log directory nearly full | Need to inspect retention, replica size, and partition distribution |
| Increasing fetch latency | Disk, page cache, broker load, or network may be the bottleneck |
| Consumer OffsetOutOfRange | Group offset has fallen below log start or exceeded the available range |
| Prolonged log recovery | Broker has to scan many logs/indexes or storage has issues |
| Increasing compaction lag | Cleaner cannot keep up with write rate or cleaner resources are constrained |

A larger index does not necessarily make the system faster. Monitor scanned data volume, cache hits, disk latency, and request latency when tuning the index interval.

## 11. End-to-End Example: Locating an Order by Offset and Time

Suppose the `orders` topic has partition 0 and contains multiple segments. A consumer needs to read orders starting from offset 250100.

The broker will:

1. Identify the segment with a base offset matching 250100.
2. Look up the `.index` file to find the entry with the nearest relative offset not exceeding the target offset.
3. Obtain the physical position in `.log`.
4. Scan record batches up to offset 250100 and return data according to fetch conditions.

If the application wants to read from 10:00 on 2026-01-15, it can call **offsetsForTimes** for partition 0. The broker looks up `.timeindex` to find a candidate offset with a matching timestamp, then scans the log to determine the offset to return.

The two queries are different:

- Lookup by offset locates a position according to the partition's log order.
- Lookup by timestamp finds a starting point based on record timestamps.

If data is sent with `CreateTime` and producer clocks are out of sync, timestamps might not accurately reflect business ordering. If broker ingestion time is needed, consider `LogAppendTime` and understand the impact of timestamp configuration.

## 12. Common Misconceptions

- **"An offset is a byte position in a file."** An offset is a logical coordinate of a record in a partition; the offset index maps it to a byte position.
- **"Every record has an entry in the offset index."** The offset index is sparse, storing lookup points only at data intervals.
- **"The time index stores all records by time."** The time index only stores timestamp-offset entries to locate candidate positions; records remain in `.log`.
- **"Rolling a segment means deleting the old segment."** Rolling only closes the current segment and opens a new one.
- **"Retention deletes individual records at their exact expiration time."** With the `delete` cleanup policy, Kafka generally deletes entire segments when they become eligible.
- **"Compaction happens immediately when a producer sends a new record."** The log cleaner runs in the background, primarily on closed segments.
- **"Consumer committed offsets are stored in `.index`."** Committed offsets are stored in `__consumer_offsets`; `.index` belongs to the data partition log.
- **"Non-contiguous offsets mean data loss."** Compaction, transactions, and control batches can create offset gaps without meaning the broker lost data.
- **"You can manually edit indexes or segments while the broker is running."** Direct manipulation can corrupt data; use appropriate tools and recovery procedures.

## 13. Conclusion

Kafka organizes partition data into log segments to enable sequential writes and manage retention and compaction in chunks. The `.log` file contains record batches; `.index` helps map logical offsets to byte positions; `.timeindex` helps find offsets by timestamp; `.txnindex` supports handling aborted transactions in appropriate read paths.

The offset index and time index are sparse lookup structures that do not replace record data. The broker finds a matching entry in the index and then scans the log to determine the exact result. Segment rolling creates boundaries for retention and compaction, while consumer committed offsets are stored separately in `__consumer_offsets`.

When operating Kafka, monitor segment counts, log directory usage, retention, compaction lag, indexes, and disk latency. Understanding the relationship between logs, segments, and indexes helps quickly diagnose data reading issues, out-of-range offsets, rapid storage growth, and broker recovery processes.
