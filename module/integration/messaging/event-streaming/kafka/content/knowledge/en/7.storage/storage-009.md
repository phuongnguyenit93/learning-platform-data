# Combining cleanup.policy=compact,delete and Its Trade-Offs

Kafka supports two primary ways to clean up topic data: deleting segments that exceed retention limits (`delete`) and compacting logs by key (`compact`). When configured with `cleanup.policy=compact,delete`, the broker applies both mechanisms: the log cleaner removes older versions of the same key, while the retention mechanism can delete segments that exceed age or size limits.

The combined configuration suits streams that need both the latest state per key and a bound on retention duration or storage size. For example, a `customer-state` topic can retain each customer's latest profile version over a chosen operational window. However, this is not a permanent key-value table: `delete` can still remove an entire segment containing the latest version if that segment exceeds retention. Designers must weigh replay duration, storage capacity, tombstones, and consumer recovery before choosing this policy.

This lesson explains how the two mechanisms interact in KAFKA, how to configure them via Kafka CLI and Java/Spring Kafka, how to handle delete records (tombstones), and how to choose policies for different data categories. Learners will know exactly what data can remain, what can be removed, and what limits to check when consumers re-read the log.

## 1. Kafka's Two Cleanup Mechanisms

A Kafka topic stores records as a log divided into segments within each partition. The cleanup policy determines how the broker can remove old data.

| Policy | How it works | Common use cases |
|---|---|---|
| `delete` | Deletes segments when data exceeds time or size limits | Event logs, application logs, telemetry with a retention period |
| `compact` | Keeps the latest version per key and removes older versions when the log cleaner runs | Topics representing current state by key |
| `compact,delete` | Both compacts by key and deletes segments by retention | State topics with a retention duration or size limit |

`delete` and `compact` operate at the log level of each partition. A topic with multiple partitions has separate logs and cleanup processes per partition. Compaction does not build a single table across the whole topic, nor does it sort records across partitions.

Example `customer-state` topic receiving profile updates:

| Offset | Key | Value |
|---:|---|---|
| 0 | `CUS-01` | `{"name":"An","tier":"basic"}` |
| 1 | `CUS-02` | `{"name":"Binh","tier":"basic"}` |
| 2 | `CUS-01` | `{"name":"An","tier":"gold"}` |
| 3 | `CUS-03` | `{"name":"Chi","tier":"silver"}` |
| 4 | `CUS-02` | `{"name":"Binh","tier":"gold"}` |

Once compaction completes on eligible segments, the older records for `CUS-01` and `CUS-02` can be removed; the latest record for each key remains. Offsets are not renumbered: removing records does not change the offsets of other records, and consumers may see offset gaps.

## 2. How Log Compaction Works

Kafka uses the key to identify records representing the same entity. Within a partition, a record with a higher offset and the same key supersedes older values as the current state. The log cleaner runs in the background, reads eligible segments, and produces compacted segments by discarding obsolete older versions.

```mermaid
flowchart TB
    A[Partition log before compaction] --> B[Log cleaner scans eligible segments]
    B --> C{Newer key exists in log?}
    C -- Yes --> D[Discard older version]
    C -- No --> E[Keep current version]
    D --> F[Compacted segment]
    E --> F
```

Compaction is asynchronous. When a producer writes a new version, the old record does not disappear immediately. Consumers may read multiple versions of the same key before the cleaner finishes processing. Applications consuming a compacted topic should process records as state updates: each new record overwrites the previous state for that key.

Compaction has several important characteristics:

- Keys are compared within each partition. Records with the same key must be routed to the same partition so compaction can recognize them as versions of the same entity.
- A `null` key has no identity for compaction to group versions; do not rely on compaction to clean up keyless records.
- The cleaner only processes eligible segments. The active segment generally is not compacted until it is closed/rolled.
- Offsets are preserved, so compacted logs can contain offset gaps.
- Compaction does not guarantee a single record per key at all times. Before the cleaner finishes, consumers can still read both old and new versions.

If an application needs to preserve the order of changes for a customer, use `customerId` as the record key. Then customer changes are typically written to the same partition and compaction can retain the latest version of that key. If the same customer is sent to multiple partitions due to key/partitioner changes or explicit partition targeting, compaction cannot merge records across those partitions.

## 3. How Delete Retention Works

With `delete`, Kafka deletes segments that exceed retention limits. The two main configurations are:

| Configuration | Meaning |
|---|---|
| `retention.ms` | Duration to retain logs before segments become eligible for deletion |
| `retention.bytes` | Log size limit per partition; when exceeded, older segments can be deleted |

Retention operates per segment, not as an exact per-record TTL clock. A segment must roll before it can be deleted; thus actual deletion timing can lag behind the configured retention mark. `segment.bytes` and `segment.ms` influence segment size and roll timing, and therefore affect retention granularity.

`retention.bytes` applies per partition, not as a single total cap for the entire topic. For topics with many partitions, actual total size can exceed the configured value times one partition. To bound total cluster storage, account for partition count, replication factor, and replica sizes across brokers.

For example, `retention.ms=604800000` equals seven days. For a topic with `retention.bytes=1073741824`, each partition has a size retention limit of roughly 1 GiB. When exceeded, Kafka can delete older segments to bring the log back within bounds.

## 4. Combining `compact` and `delete`: What Gets Kept?

When `cleanup.policy=compact,delete`, the log cleaner still removes older versions per key, while retention retains the right to delete segments that are too old or exceed the size limit. These two mechanisms complement each other but introduce an important trade-off: the latest record of a key can also be deleted when the segment containing it exceeds `retention.ms` or `retention.bytes`.

Example:

1. Day 1: `CUS-01` is created and written into segment A.
2. Day 2: The profile is updated; the new version is written into segment B.
3. The log cleaner compacts segment A and removes the old version once the newer version is recognized.
4. Once segment B ages out or the log exceeds the size limit, the `delete` policy can delete segment B.
5. At that point, the topic holds no version of `CUS-01`, even though it was previously the latest value.

```mermaid
flowchart LR
    A[Segment A<br/>CUS-01 = basic] --> C[Compaction]
    B[Segment B<br/>CUS-01 = gold] --> C
    C --> D[Retain gold version]
    D --> E{Segment B exceeds retention?}
    E -- No --> F[Keep gold]
    E -- Yes --> G[Delete removes segment B]
    G --> H[Key CUS-01 no longer present]
```

Consequently, `compact,delete` fits cases where the latest state only needs to exist within a time window or storage budget. If the business requirement is to preserve the latest state of every key indefinitely, evaluate `compact` without `delete`, or use a snapshot store/database built for that retention requirement.

When both time-based and size-based retention are set, a segment can be deleted when either applicable limit triggers deletion. Do not rely on a long `retention.ms` to guarantee data survival if `retention.bytes` is too low relative to data generation rates.

## 5. Tombstones: Representing Key Deletion

In a compacted topic, a producer represents deleting an entity with a record that has a key and a `null` value. This record is called a *tombstone*. A tombstone tells the log cleaner that the corresponding key has been deleted; during compaction, older values of the key can be removed along with the tombstone after tombstone retention expires.

Example history of `CUS-01`:

| Offset | Key | Value | Meaning |
|---:|---|---|---|
| 10 | `CUS-01` | `{"tier":"gold"}` | Current profile |
| 15 | `CUS-01` | `{"tier":"platinum"}` | Updated profile |
| 21 | `CUS-01` | `null` | Deleted profile |

A tombstone does not immediately erase all data on the broker. It is a marker in the log. Consumers reading from the start of the topic need to observe the tombstone to remove the key from their own state stores. Once the tombstone has persisted long enough and the cleaner runs, Kafka can remove both the tombstone and older values of the key from the compacted log.

`delete.retention.ms` controls how long tombstones are retained so consumers have time to read and recognize deletions. If a consumer recovers from an offset old enough that the tombstone has already been removed, it may miss that delete marker. Therefore, ensure maximum consumer offline time plus state bootstrap duration does not exceed the tombstone limit, or have an alternative snapshot/rebuild workflow.

Tombstones only apply to keyed records. A record with a `null` value and a `null` key cannot represent deleting a specific entity in a compacted topic.

## 6. Configuring `cleanup.policy=compact,delete`

Example creating topic `customer-state` with six partitions, replication factor three, combined cleanup, and seven-day retention:

```bash
kafka-topics.sh \
  --bootstrap-server kafka-1:9092 \
  --create \
  --topic customer-state \
  --partitions 6 \
  --replication-factor 3 \
  --config cleanup.policy=compact,delete \
  --config retention.ms=604800000 \
  --config retention.bytes=-1 \
  --config delete.retention.ms=86400000 \
  --config min.compaction.lag.ms=60000
```

In this example, data has a seven-day time retention, no per-partition size limit, tombstones retained per a one-day configuration, and new records must exist for at least one minute before becoming eligible for compaction. These values are learning examples; adjust according to write rates, consumer recovery times, and cluster capacity. On clusters with fewer than three brokers, reduce replication factor so it does not exceed the broker count.

Inspect topic configuration:

```bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --entity-type topics \
  --entity-name customer-state \
  --describe
```

Modify configuration of an existing topic:

```bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --entity-type topics \
  --entity-name customer-state \
  --alter \
  --add-config 'cleanup.policy=compact\,delete,retention.ms=604800000,delete.retention.ms=86400000'
```

When running CLI commands, check the syntax for your Kafka version and verify the result with `--describe`. Changing the cleanup policy affects stored data; switching from `delete` to `compact` cannot restore records already purged by retention earlier.

## 7. Topic Configuration in Java and Spring Kafka

Topics can be declared using Spring Kafka's `TopicBuilder`. The example below creates `customer-state` with the combined cleanup policy:

```java
package com.example.kafkalab.config;

import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.common.config.TopicConfig;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration
public class CustomerStateTopicConfig {

    @Bean
    public NewTopic customerStateTopic() {
        return TopicBuilder.name("customer-state")
                .partitions(6)
                .replicas(3)
                .config(TopicConfig.CLEANUP_POLICY_CONFIG, "compact,delete")
                .config(TopicConfig.RETENTION_MS_CONFIG, "604800000")
                .config(TopicConfig.DELETE_RETENTION_MS_CONFIG, "86400000")
                .config(TopicConfig.MIN_COMPACTION_LAG_MS_CONFIG, "60000")
                .build();
    }
}
```

Spring Kafka uses Kafka Admin to create the topic on application startup if it does not yet exist. If the topic already exists, the `NewTopic` bean does not automatically replace all existing settings. Use administrative tools to inspect and update topic configurations per operational procedures.

The example config using six partitions and three replicas requires a cluster with at least three brokers. In a single-broker lab, lower `replicas(3)` to `replicas(1)`; replication factor cannot exceed the number of brokers available to hold replicas.

Example event representing customer state:

```java
package com.example.kafkalab.event;

import java.time.Instant;

public record CustomerState(
        String customerId,
        String tier,
        Instant updatedAt
) {
}
```

The producer uses `customerId` as the key so all versions for the same customer go to the same partition:

```java
package com.example.kafkalab.producer;

import com.example.kafkalab.event.CustomerState;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;

@Service
public class CustomerStatePublisher {
    private final KafkaTemplate<String, CustomerState> kafkaTemplate;

    public CustomerStatePublisher(
            KafkaTemplate<String, CustomerState> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<?> publish(CustomerState state) {
        return kafkaTemplate.send("customer-state", state.customerId(), state);
    }

    public CompletableFuture<?> delete(String customerId) {
        var tombstone = new org.apache.kafka.clients.producer.ProducerRecord<
                String, CustomerState>("customer-state", customerId, null);
        return kafkaTemplate.send(tombstone);
    }
}
```

The consumer must treat a `null` value as deleting the corresponding state:

```java
package com.example.kafkalab.consumer;

import com.example.kafkalab.event.CustomerState;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class CustomerStateListener {

    @KafkaListener(topics = "customer-state", groupId = "customer-state-view")
    public void onMessage(ConsumerRecord<String, CustomerState> record) {
        String customerId = record.key();
        CustomerState state = record.value();

        if (state == null) {
            // Delete customerId from the consumer's state store/database.
            return;
        }

        // Upsert the latest state of customerId.
    }
}
```

The examples above focus on key/value and tombstone semantics. Production applications need appropriate JSON serializer/deserializer settings, must ensure the consumer can deserialize tombstone records (`null` value), and should apply state updates idempotently. If the consumer writes to an external database, consider transactions or inbox/outbox patterns to keep offsets synchronized with business side effects.

## 8. Compaction Parameters to Understand

| Parameter | Scope | Meaning |
|---|---|---|
| `cleanup.policy` | Topic | Choose `delete`, `compact`, or combined |
| `min.compaction.lag.ms` | Topic | Minimum time a record must remain before it can be compacted |
| `max.compaction.lag.ms` | Topic | Maximum time an uncompacted record stays ineligible before becoming eligible; check alongside cleaner behavior and version |
| `min.cleanable.dirty.ratio` | Topic | Ratio of uncompacted log to total considered log required for the cleaner to select the log for compaction |
| `delete.retention.ms` | Topic | Duration to retain tombstones so consumers have an opportunity to observe deletions |
| `segment.bytes` | Topic | Segment size before rolling by size |
| `segment.ms` | Topic | Maximum time before rolling a segment by age |
| `log.cleaner.threads` | Broker | Number of cleaner threads handling compaction on the broker |
| `log.cleaner.dedupe.buffer.size` | Broker | Memory used by the cleaner for key deduplication |

`min.compaction.lag.ms` is useful when preserving a brief change history before the cleaner removes older versions. `min.cleanable.dirty.ratio` influences when the cleaner selects logs to process: a low ratio can make the cleaner run more frequently, consuming I/O; a high ratio saves resources, but allows old data to remain longer.

`log.cleaner.*` settings are broker configurations, not per-topic settings. If the cleaner is disabled, lacks threads, or lacks dedupe memory, compaction may lag or fail to progress as expected. Monitor cleaner backlog, I/O, and disk throughput when operating high-traffic compacted topics.

## 9. Trade-Offs in Storage, Replay, and Recovery

Combining `compact,delete` provides leaner state by key and bounded storage, but requires balancing requirements:

| Requirement | Benefit of compact | Risk/trade-off when adding delete |
|---|---|---|
| Keep latest state | Removes older versions of the same key | Segment containing the latest value can also be deleted by retention |
| Replay to build state | Consumers can read compacted log to reconstruct state within retained data | Data older than the retention window is no longer available to rebuild |
| Save disk space | Eliminates superseded versions | Time/size segment deletion removes both history and old state |
| Handle key deletion | Tombstones signal key removal | Expired tombstones can cause overly slow consumers to miss deletions |
| History auditing | Some recent versions may remain before cleaner runs | Unsuitable when full long-term history of all changes is required |

If both current state and full history are needed, separate storage purposes: one `compact` or `compact,delete` topic to publish state, and one append-only topic with suitable retention—or a dedicated store—for auditing. Do not use a `compact,delete` topic as a legal audit history when cleanup can remove older versions.

When planning replay duration, account for consumer offline time, startup time, catch-up read speed, and `delete.retention.ms`. If a consumer must rebuild state from scratch after an incident, retention must be long enough to retain all required data; with compacted topics, consumers must still handle tombstones and potentially duplicate key appearances.

## 10. Choosing a Policy by Data Type

| Data type | Typically suitable policy | Reason |
|---|---|---|
| Event log needing 14-day replay | `delete` | Preserves every event within the time window |
| Latest configuration state by service ID, kept long-term | `compact` | Preserves latest value per key, even if keys receive infrequent updates |
| Session or cache state with a 7-day maximum lifecycle | `compact,delete` | Keeps latest version within the required window, then allows old data deletion |
| Audit trail needing every version | `delete` with tailored retention or dedicated storage | Compaction can discard intermediate history |
| Keyless metrics/telemetry | `delete` | Compaction yields no meaningful benefit for keyless records |

Before choosing `compact,delete`, answer three questions: how long the application needs to keep the latest state, what is the maximum duration consumers can be offline, and whether state must be rebuilt from scratch after database loss. Those answers govern retention, tombstone retention, disk capacity, and whether external snapshots outside Kafka are required.

## 11. Troubleshooting Common Issues

| Symptom | Possible cause | How to check |
|---|---|---|
| Topic still has multiple versions of the same key | Cleaner has not run, segment is still active, or dirty ratio has not reached threshold | Check segment rolling, cleaner metrics, and `min.cleanable.dirty.ratio` |
| Keys disappear after some time | Segment containing latest version exceeded delete retention | Check `retention.ms`, `retention.bytes`, and segment age |
| Recovering consumer misses tombstones | Consumer started reading after tombstones expired past `delete.retention.ms` | Compare offline time against tombstone retention; rebuild state from an appropriate snapshot |
| Disk space does not drop immediately after compaction | Cleaner runs in background and eligible segments have not been processed yet | Monitor cleaner backlog, active segments, and disk usage over time |
| Consumer observes jumped offsets | Compaction or deletion removed records, yet offsets are not renumbered | Treat offsets as log positions; do not assume contiguity |
| Compaction fails to merge the same entity | Different keys or same key written to multiple partitions | Check producer keys, partitioner, and partition count |
| Cleaner consumes high I/O | Too much dirty log, low dirty ratio, or resource scarcity | Monitor I/O, cleaner threads, and dedupe buffer; tune based on measurements |
| `compact,delete` topic holds less data than expected | `retention.bytes` applies per partition or write rate ages out segments early | Calculate capacity per partition, replication factor, and actual throughput |

Basic inspection steps:

1. Use `kafka-configs.sh --describe` to confirm the topic's cleanup policy and retention.
2. Use `kafka-topics.sh --describe` to inspect partitions, replicas, and leaders.
3. Check `retention.ms`, `retention.bytes`, `delete.retention.ms`, `segment.ms`, `segment.bytes`, and compaction parameters.
4. Check cleaner metrics/logs on brokers hosting partition replicas.
5. Check producer keys and partitions; confirm consumers handle tombstones.
6. Compare consumer lag and offline duration against the retention window before replaying.

## 12. Hands-On Verification of `compact,delete`

In a lab cluster, you can create a single-partition topic for easy observation. With replication factor one, the following command works on a single-node lab broker:

```bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic customer-state-lab \
  --partitions 1 \
  --replication-factor 1 \
  --config cleanup.policy=compact,delete \
  --config retention.ms=86400000 \
  --config delete.retention.ms=60000 \
  --config segment.ms=60000 \
  --config min.cleanable.dirty.ratio=0.1
```

Send multiple records with the same key, then send a tombstone:

```bash
kafka-console-producer.sh \
  --bootstrap-server localhost:9092 \
  --topic customer-state-lab \
  --property parse.key=true \
  --property key.separator=:
```

Enter these lines, each as one record:

```text
CUS-01:{"tier":"basic"}
CUS-02:{"tier":"basic"}
CUS-01:{"tier":"gold"}
```

Console producer in this example sends keyed value versions. An empty-value line should not be assumed to represent a tombstone: an empty value and a `null` value are two distinct cases. To reliably produce a tombstone, use a Java producer and pass `null` as the value:

```java
Properties properties = new Properties();
properties.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
properties.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
properties.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());

try (KafkaProducer<String, String> producer = new KafkaProducer<>(properties)) {
    ProducerRecord<String, String> tombstone =
            new ProducerRecord<>("customer-state-lab", "CUS-01", null);
    producer.send(tombstone).get();
}
```

The snippet above requires imports for `KafkaProducer`, `ProducerConfig`, `ProducerRecord`, `StringSerializer`, and `Properties` from the Kafka Java client/JDK. After sending the tombstone, the consumer will receive a record with key `CUS-01` and value `null`.

Read the log from the beginning:

```bash
kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic customer-state-lab \
  --from-beginning \
  --property print.key=true \
  --property print.value=true \
  --property print.offset=true
```

Right after sending, you may still see multiple versions of `CUS-01` and the tombstone because compaction runs in the background. Wait for the cleaner to process eligible segments and read again to observe the compacted log. In a low-traffic lab, the active segment may not have rolled yet and compaction may not have run; generate additional data or wait for `segment.ms` to qualify. Do not run commands to delete data manually to force the outcome, as that defeats the purpose of the exercise.

Verify topic config after testing:

```bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name customer-state-lab \
  --describe
```

Record your observations: how many versions per key existed before compaction, which records remain after compaction, how long tombstones are retained, whether offsets remain contiguous, and how data changes when retention is shortened. This practice clarifies the difference between key-based cleanup and time/size-based segment deletion.

## 13. Key Takeaways

| Concept | Role |
|---|---|
| `delete` | Deletes segments based on time/size retention |
| `compact` | Retains latest version per key within each partition |
| `compact,delete` | Combines key-based compaction with retention-based segment deletion |
| Tombstone | Record with a key and `null` value representing key deletion |
| `delete.retention.ms` | Duration tombstones are retained so consumers can observe deletions |
| `min.compaction.lag.ms` | Minimum time records remain before becoming eligible for compaction |
| `retention.ms` | Time-based segment retention window |
| `retention.bytes` | Size limit per partition |

`compact,delete` lets a topic both retain the latest state per key and cap log age or size. In exchange, the latest state can also be deleted once a segment exceeds retention, and consumers may miss tombstones if they recover too late. Design retention, tombstones, and snapshot/replay workflows around your actual recovery windows and business storage requirements.
