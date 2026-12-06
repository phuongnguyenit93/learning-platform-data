# Offsets Only Have Meaning Within Each Partition

In the **KAFKA** module, you build event streaming systems with Apache Kafka—from topics, partitions, offsets, producers, and consumer groups to replication, KRaft, Java/Spring Kafka, retries, ordering, transactions, Kafka Connect/Streams, and cluster operations. This lesson focuses on a foundational principle: **an offset is a record's position within a specific partition, not a shared sequence number across the entire topic**.

Understanding the exact scope of an offset helps you read data accurately, track consumer group progress, calculate consumer lag, and design ordered processing. If you mistake offsets across partitions for a global timeline, an application can draw wrong conclusions about event ordering or processing state.

## 1. Learning Objectives

After this lesson, you will be able to:

- Define an offset and determine the scope of an offset.
- Explain why two partitions can both contain records carrying the same offset number.
- Distinguish record ordering within a single partition from ordering across multiple partitions.
- Understand the relationship among topics, partitions, offsets, and consumer groups.
- Explain why a committed offset typically represents the next position a consumer will read.
- Distinguish an offset from record count, business ID, and timestamp.
- Observe offsets using Kafka CLI and the Java Kafka Consumer API.
- Recognize how retention, log compaction, and transactions affect visible offsets.

## 2. What Is an Offset?

Kafka stores records in each partition as an append-only log. When a record is written to a partition, Kafka assigns it an **offset** to identify its position in that log.

An offset has the following characteristics:

- It is an integer that increases with write position within a single partition.
- It is defined independently per partition.
- It is used by consumers to locate records and save read progress.
- It does not represent a global order across partitions.
- It is neither a business event ID nor the count of processed records.

Imagine a topic named **orders.events** with two partitions. Each partition is an independent log:

~~~text
Topic: orders.events

Partition 0:
Offset 0 -> OrderCreated(ORD-1001)
Offset 1 -> PaymentAuthorized(ORD-1001)
Offset 2 -> OrderCreated(ORD-1002)

Partition 1:
Offset 0 -> OrderCreated(ORD-2001)
Offset 1 -> OrderCancelled(ORD-2001)
Offset 2 -> PaymentAuthorized(ORD-2001)
~~~

Offset 0 appears in both partition 0 and partition 1. These two records are not the same record. They live in two different logs and have their own position in each log.

Therefore, saying a record has offset 2 is not enough to identify its location. You must know which topic and which partition it belongs to. A position can be represented by the tuple:

**(topic, partition, offset)**

For example:

- (orders.events, 0, 2)
- (orders.events, 1, 2)

These are two distinct locations even though both offsets equal 2.

## 3. Why Does Each Partition Have Its Own Offsets?

Kafka splits a topic into partitions to distribute data and processing load across multiple brokers. Each partition has its own log, leader, and write progress. Producers can send records to different partitions, while consumers can read each partition independently or in parallel.

If Kafka used a single shared offset counter for the entire topic, parallel writes across multiple partitions would require a central ordering coordinator. That would conflict with the distributed and scalable design goals of the partition model. Instead, Kafka manages record positions independently within each partition.

The diagram below illustrates two separate logs:

~~~mermaid
flowchart TB
    T[Topic: orders.events]
    T --> P0[Partition 0]
    T --> P1[Partition 1]
    P0 --> A0[Offset 0]
    P0 --> A1[Offset 1]
    P0 --> A2[Offset 2]
    P1 --> B0[Offset 0]
    P1 --> B1[Offset 1]
    P1 --> B2[Offset 2]
~~~

In the diagram:

- Partition 0 has its own sequence: 0 → 1 → 2.
- Partition 1 also has its own sequence: 0 → 1 → 2.
- There is no basis to conclude whether the record in partition 0, offset 2 occurred before or after the record in partition 1, offset 1 based solely on the offset numbers.

A producer can send records to partitions according to keys or a partitioner. Partitions accept records independently, so offsets within partitions cannot be used to sort every record in the topic.

## 4. What Does an Offset Tell You and What Does It Not?

### 4.1. An Offset Indicates Position in a Log

When a consumer receives a record, record metadata can provide the topic, partition, offset, key, value, timestamp, and headers.

Example record metadata:

| Field | Value |
|---|---|
| Topic | orders.events |
| Partition | 1 |
| Offset | 42 |
| Key | ORD-2001 |
| Value | PaymentAuthorized |
| Timestamp | 2026-11-20T10:15:30Z |

The position of the record is **(orders.events, 1, 42)**. If an application needs to trace or ask a consumer to re-read this position, it must keep the full topic, partition, and offset.

### 4.2. An Offset Is Not a Global Sequence Number

You cannot compare two offsets from two different partitions to conclude which record was written first across the whole topic.

| Record | Partition | Offset |
|---|---:|---:|
| A: OrderCreated | 0 | 15 |
| B: PaymentAuthorized | 1 | 8 |
| C: ShipmentRequested | 0 | 16 |
| D: OrderCancelled | 1 | 15 |

We can conclude A was written before C in partition 0, and B was written before D in partition 1. However, we cannot conclude A occurred before B just because 15 is greater than 8. The two offsets belong to two independent logs.

### 4.3. An Offset Is Not a Record Count

Offsets generally increase with write position, but an offset should not be treated as the number of records currently stored or the number of records a consumer has processed.

Several reasons why observed offsets can be non-contiguous:

- Retention deletes old segments. The log start offset can advance, while the offsets of remaining records are not renumbered from 0.
- Log compaction retains certain records by key and can remove older records, creating gaps between readable offsets.
- Aborted transactions or control records can cause certain positions not to appear as normal data records to consumers.
- A consumer configured to read only committed transactions may skip records belonging to aborted transactions.

Thus, if you see offset 10 followed by offset 13, you cannot conclude with certainty that two records were lost. Inspect log state, isolation level, retention, and compaction before diagnosing data loss.

### 4.4. An Offset Is Not a Timestamp

An offset represents a position in the log, whereas a timestamp represents a time attached to the record according to Kafka's timestamp configuration.

Two records in two partitions with close or identical timestamps still do not establish a reliable global order. Producer clocks can skew, records can arrive late, and timestamps may represent creation time or broker append time depending on configuration.

If business logic needs to know when an event occurred, include the business timestamp in the event payload or use timestamps according to an agreed contract. Do not infer wall-clock time from offsets.

## 5. Within What Scope Is Ordering Guaranteed?

Kafka guarantees record ordering within a single partition in the order they were written to that partition. A consumer reads a partition in offset order. When a topic has multiple partitions, each partition preserves its own order, but Kafka does not automatically provide a total order across all records in the topic.

For example, an order has three events:

1. OrderCreated
2. PaymentAuthorized
3. ShipmentRequested

If all three records use the same key **orderId=ORD-1001** and the partitioner routes them to the same partition, a consumer can read them in write order within that partition.

If events for the same order are sent to different partitions, consumers cannot use offsets to determine the order between them. The application must adopt an appropriate design strategy if business ordering is mandatory.

### Choosing Keys to Preserve Per-Entity Ordering

For order event streams, the key is typically `orderId`. For account streams, the key may be `accountId`. The producer uses the key so the partitioner determines the target partition.

~~~text
Key = ORD-1001
  -> Partition 0
  -> OrderCreated
  -> PaymentAuthorized
  -> ShipmentRequested

Key = ORD-2001
  -> Partition 1
  -> OrderCreated
  -> PaymentAuthorized
  -> OrderCancelled
~~~

When using the default partitioner and consistent partition configuration, records with the same key are typically placed in the same partition. This helps preserve ordering per entity.

However, keep in mind:

- Keys do not guarantee ordering between different keys.
- Increasing the partition count can change key-to-partition mapping for new records; do not assume the entire history of a key stays in the same partition after changing the partition count.
- A key with very high volume can create a hot partition, causing load imbalance.
- Retrying via another topic or asynchronous processing can alter business processing order even though the original partition order is preserved.

Therefore, choose keys according to the business boundary requiring order and also evaluate load distribution.

## 6. Consumer Group Offsets

Consumer groups use offsets to record the group's reading progress. Progress is tracked per **consumer group and partition** pair.

For example, topic **orders.events** has two partitions and consumer group **inventory-service**:

| Consumer group | Partition | Committed offset |
|---|---:|---:|
| inventory-service | 0 | 120 |
| inventory-service | 1 | 87 |

These two numbers represent independent progress. The consumer group has committed up to position 120 in partition 0 and position 87 in partition 1. You cannot sum them into a total offset or use a single value to represent the whole topic.

Another consumer group, such as **analytics-service**, can have its own progress:

| Consumer group | Partition | Committed offset |
|---|---:|---:|
| analytics-service | 0 | 95 |
| analytics-service | 1 | 87 |

The fact that `inventory-service` has read further in partition 0 does not affect the progress of `analytics-service`. Each group can process the same topic at its own pace.

### 6.1. What Does a Committed Offset Mean?

In the Kafka Consumer API, the read position is the offset of the next record the consumer will receive. When committing an offset, a consumer typically saves the next position to read after a restart.

Suppose a consumer has processed the record at offset 41 and wants to continue from the next record. The offset to commit is typically **42**.

~~~text
Partition 0:
Offset 40 -> processed
Offset 41 -> processed
Offset 42 -> next position to read

Committed offset = 42
~~~

Therefore, when looking at the **CURRENT-OFFSET** column in consumer group describe output, do not assume it is the offset of the last processed record. Usually it represents the next position to read. How and when commits happen depends on auto-commit configuration or the application's manual commit logic.

If you commit before finishing record processing, the application can skip records on restart. If processing finishes without committing and an error occurs, records can be read again. This is why offset commits must be coordinated with consumer idempotency.

### 6.2. Where Are Offsets Stored?

Kafka stores committed offsets for consumer groups in the internal **__consumer_offsets** topic. Applications do not need to write offsets to a global variable themselves. Kafka manages this metadata per group and partition, and enables consumers to resume from committed progress upon restart or rebalance.

Storing offsets does not delete records from the business topic. Records remain subject to the retention or log compaction policy of the data topic.

## 7. Log Start Offset and Log End Offset

Beyond individual record offsets, when inspecting a partition you will encounter two concepts:

- **Log start offset:** The earliest position still readable in the log.
- **Log end offset:** The next position where a new record will be written to the log, according to Kafka's standard end-offset representation.

Example:

~~~text
Partition 0:
Log start offset = 100
Readable record offsets: 100, 101, 102, 103, 104
Log end offset = 105
~~~

The log end offset is the next position, not the offset of the last record. In the example, the last record has offset 104, while the end offset is 105.

When retention deletes old segments, the log start offset can advance:

~~~text
Before retention:
Start = 0
Records: 0, 1, 2, 3, 4, 5
End = 6

After retention:
Start = 3
Readable records: 3, 4, 5
End = 6
~~~

Remaining records keep their original offsets. Kafka does not renumber from 0 just because older records were deleted.

With log compaction, certain older records for a key can be removed while other offsets remain. Therefore, log start/end offsets and actually readable records are distinct concepts.

## 8. Observing Offsets with Kafka CLI

You can view consumer group progress and offset status using Kafka's command-line tools.

### 8.1. Inspecting a Consumer Group

On Linux or macOS:

~~~bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group inventory-service
~~~

On Windows PowerShell:

~~~powershell
.\bin\windows\kafka-consumer-groups.bat --bootstrap-server localhost:9092 --describe --group inventory-service
~~~

The output typically includes columns such as:

| Column | Meaning |
|---|---|
| GROUP | Consumer group name. |
| TOPIC | Topic being read by the group. |
| PARTITION | Corresponding partition. |
| CURRENT-OFFSET | Committed position of the group; usually the next offset to read. |
| LOG-END-OFFSET | End position of the log in end-offset notation. |
| LAG | Difference between end offset and committed progress, as calculated by the tool. |
| CONSUMER-ID | Identifier of the consumer assigned the partition. |
| HOST | Host running the consumer. |
| CLIENT-ID | Client ID of the consumer. |

If the group has not committed offsets yet or has no active consumers, some columns may show blank values or dashes. This does not necessarily mean the topic has no data.

### 8.2. Reading the Output and Understanding Consumer Lag

Example output:

~~~text
GROUP              TOPIC         PARTITION  CURRENT-OFFSET  LOG-END-OFFSET  LAG
inventory-service  orders.events 0          120             135             15
inventory-service  orders.events 1          87              92              5
~~~

This can be interpreted as:

- Group `inventory-service` tracks independent progress on each partition.
- Partition 0 has a gap of 15 offsets between the end offset and committed offset.
- Partition 1 has a gap of 5 offsets.
- This is lag measured in offsets, which is not always equal to the exact count of data records waiting to be processed, especially with compaction, transactions, or offset gaps.

Consumer lag is a useful signal for monitoring whether consumers keep up with the data stream. However, also examine producer rate, consumer throughput, processing duration, partition state, and how the tool computes lag. Continuously growing lag can indicate consumers are processing slower than data is being written.

### 8.3. Checking Offsets per Partition

Some Kafka distributions provide the **kafka-get-offsets** command to inspect start and end offsets of partitions. Script names can vary by distribution. On installations that include this tool, for example:

Linux or macOS:

~~~bash
bin/kafka-get-offsets.sh --bootstrap-server localhost:9092 --topic orders.events --time -2
~~~

~~~bash
bin/kafka-get-offsets.sh --bootstrap-server localhost:9092 --topic orders.events --time -1
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-get-offsets.bat --bootstrap-server localhost:9092 --topic orders.events --time -2
~~~

~~~powershell
.\bin\windows\kafka-get-offsets.bat --bootstrap-server localhost:9092 --topic orders.events --time -1
~~~

In this tool, the special time value **-2** generally requests the earliest offset, while **-1** requests the latest offset. Check the options of your installed Kafka version if the script or flags differ. If your distribution lacks this script, you can use consumer group describe commands or the Kafka Admin API to observe progress and offsets.

## 9. Reading Offsets in the Java Kafka Consumer

The Java Kafka Consumer API exposes metadata for each record. The **partition()** method returns the partition containing the record, and **offset()** returns the record's position within that partition.

Example:

~~~java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;

import java.time.Duration;
import java.util.List;

public class OffsetInspector {
    public static void consume(KafkaConsumer<String, String> consumer) {
        consumer.subscribe(List.of("orders.events"));

        while (true) {
            ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(500));

            for (ConsumerRecord<String, String> record : records) {
                System.out.printf(
                    "topic=%s partition=%d offset=%d key=%s value=%s%n",
                    record.topic(),
                    record.partition(),
                    record.offset(),
                    record.key(),
                    record.value()
                );
            }
        }
    }
}
~~~

In the example, each record is printed with its topic, partition, and offset. Do not store only the offset if you need to identify a record's position; store the topic and partition as well.

This snippet demonstrates reading metadata and is not a complete application. A production consumer must initialize `Properties`, configure bootstrap servers, deserializers, group ID, handle shutdown, and manage exceptions. If using manual commits, clearly determine when processing succeeds and what next offset to commit.

### 9.1. Manual Offset Commits

When using the manual commit API, the consumer can commit after processing records. Conceptual example:

~~~java
consumer.commitSync();
~~~

This commits the current positions the consumer has read for its assigned partitions. In a real application, if processing in batches or asynchronously, ensure you do not commit past records that have not finished processing.

If committing for a specific record via the explicit offset commit API, the committed offset needs to be **record.offset() + 1** to indicate the next position to read. This is a common source of confusion when first learning Kafka.

~~~java
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;

TopicPartition partition =
    new TopicPartition(record.topic(), record.partition());

consumer.commitSync(
    java.util.Map.of(
        partition,
        new OffsetAndMetadata(record.offset() + 1)
    )
);
~~~

The snippet illustrates committing the next position after a processed record. If multiple records are processed concurrently within the same partition, you must track completed records in order to avoid committing past safe progress.

## 10. Offsets and Operational Scenarios

### 10.1. Consumer Restart

When a consumer restarts with the same group ID, Kafka uses the committed offset for each partition to determine where to resume. If no valid offset exists yet, starting behavior depends on the **auto.offset.reset** configuration, commonly **earliest** or **latest**.

- **earliest:** Start from the earliest readable offset.
- **latest:** Start from the end of the log, reading only records written afterward.
- **none:** Throw an error if no valid committed offset exists.

The reset configuration does not mean the consumer always rewinds the log. It is only used when the group has no valid offset yet or the committed offset is no longer available.

### 10.2. Committed Offset Falls Outside Retained Data

If a consumer is down longer than the retention period, its committed offset may be smaller than the current log start offset. In that case, Kafka cannot provide the deleted records. The consumer must handle this via the reset policy or an application-chosen recovery process.

This shows that retention must be designed based on the maximum tolerable outage duration and consumer replay requirements.

### 10.3. Rebalance and Multiple Consumers in a Group

When a consumer joins or leaves a group, Kafka may reassign partitions. Each partition is assigned to one consumer in the group at a time according to the active assignment strategy.

Offsets remain tracked per group and partition, so the new consumer can continue from the committed offset of the assigned partition. The application must properly stop work, commit, and release resources when a partition is revoked.

### 10.4. Retries and Duplicate Processing

If a consumer processes record offset 50 in a database successfully but fails before committing offset 51, after restarting it may read record offset 50 again. Thus, offsets alone do not guarantee a business operation occurs only once.

Consumers must be idempotent or have deduplication mechanisms based on eventId/business key. If processing multiple records concurrently, manage offset commits per partition and never commit past fully completed records.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Offset 10 in partition 0 always occurs before offset 8 in partition 1. | Offsets across two partitions cannot be compared to infer global order. |
| Offset is the total record count of the topic. | An offset is a position in a single partition's log; gaps may exist and log start offset can be greater than 0. |
| Committing offset 42 means record offset 42 has finished processing. | Typically committed offset 42 is the next position to read; the last processed record may be offset 41. |
| When retention deletes records, remaining offsets are renumbered from 0. | Remaining records keep their offsets; the log start offset advances. |
| Two consumer groups share a single offset. | Each group manages its own progress independently per partition. |
| Timestamps and offsets are interchangeable. | Timestamp indicates time; offset indicates position in the log. |
| Consumer lag always equals the exact number of unprocessed records. | Lag is an offset difference; compaction, transactions, and offset gaps can affect interpretation. |

## 12. Hands-On Exercise

Create a topic **offset-lab** with two partitions. Use the console producer to send multiple records, including records carrying different keys. Start a new consumer group and enable printing partition and offset.

Linux or macOS:

~~~bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --topic offset-lab --partitions 2 --replication-factor 1
~~~

~~~bash
bin/kafka-console-producer.sh --bootstrap-server localhost:9092 --topic offset-lab --property parse.key=true --property key.separator=:
~~~

Sample input:

~~~text
ORD-1001:OrderCreated
ORD-2001:OrderCreated
ORD-1001:PaymentAuthorized
ORD-3001:OrderCreated
ORD-2001:PaymentAuthorized
~~~

Start a new consumer group to inspect metadata:

~~~bash
bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic offset-lab --group offset-lab-reader --from-beginning --property print.key=true --property print.partition=true --property print.offset=true
~~~

On Windows PowerShell, replace the **.sh** scripts with the corresponding files in **.\bin\windows**.

Record your results and answer:

1. Which partitions does the topic have?
2. How do offsets start and increment in each partition?
3. Does any offset number appear in both partitions? If so, are those two records the same record?
4. Were records with the same key routed to the same partition in this run?
5. Why cannot all records in the topic be sorted using offsets alone?
6. If the group's committed offset is 5, from which position will the consumer typically resume reading?
7. If retention advances the log start offset to 10, can a consumer with committed offset 4 still re-read the old records?
8. What is consumer lag, and why should lag not always be treated as the exact count of pending records?

## 13. Conclusion

An offset is the coordinate of a record within a partition. To identify a location, you need the topic, partition, and offset; the offset alone is insufficient. Each partition has its own offset sequence, so two partitions can both have records at offset 0, 1, or 100 without establishing a global order.

Consumer groups also manage offsets independently per partition. The committed offset is typically the next position to read, while records remain stored according to retention or log compaction. In operations, distinguish log start offset, log end offset, committed offset, and consumer lag to accurately understand processing progress.

Mastering this principle provides the foundation for learning about consumer groups, rebalances, ordering, retries, idempotency, and event stream processing with Java/Spring Kafka in the KAFKA module.

## Key Terms to Remember

| Term | Meaning |
|---|---|
| Offset | Position of a record within a partition. |
| Partition | A sub-log of a topic with its own ordering and offsets. |
| Committed offset | Saved position of a consumer group for a partition; typically the next position to read. |
| Log start offset | Earliest readable offset in the log. |
| Log end offset | Next position where a new record will be written to the log. |
| Consumer lag | Difference between log end offset and consumer group progress per partition. |
| Retention | Policy for retaining data based on time or size. |
| Log compaction | Mechanism that retains data by key and can remove older records. |
| Rebalance | Process of reassigning partitions among consumers in a group. |
