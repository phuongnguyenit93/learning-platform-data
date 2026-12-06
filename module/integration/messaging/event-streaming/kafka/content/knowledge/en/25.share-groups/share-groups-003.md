# Version Requirements, Configuration, and Client Support

## Lesson Objectives

Share Groups (Queues for Kafka, KIP-932) add a per-record consumption model alongside traditional consumer groups. Multiple consumers in the same share group can receive records from a single partition concurrently; the broker locks records during processing and stores acknowledgement state for each record. This approach fits queue-like workloads where independent tasks need to be distributed across a worker pool and global processing order is not a strict requirement.

However, share groups require support from the broker, feature level, and client API. A standard `KafkaConsumer` does not automatically become a share consumer simply by changing `group.id` or `group.protocol`. Applications must use the dedicated share consumer API or a framework that integrates it.

After this lesson, you will be able to:

- Distinguish share groups from consumer groups by partition assignment, record locking, acknowledgement, and ordering.
- Identify the preview and production-ready version milestones of Apache Kafka Share Groups.
- Check `share.version` and broker prerequisites before deployment.
- Understand the internal topic `__share_group_state` and its replication/min ISR settings.
- Configure brokers, share groups, and share consumers at the proper scopes.
- Use `KafkaShareConsumer` in Java with implicit or explicit acknowledgement.
- Choose `ACCEPT`, `RELEASE`, `REJECT`, or `RENEW` based on processing outcomes.
- Recognize version-specific limitations across Kafka clients, librdkafka, and Spring Kafka.
- Integrate Share Consumers with `ShareKafkaListenerContainerFactory` in Spring Kafka.
- Operate, observe, and troubleshoot share groups using Kafka tools.

## 1. What Problem Do Share Groups Solve?

In a traditional consumer group, Kafka distributes partitions among consumer members. At any given time, a partition is read by at most one member in the group. This preserves record order within the partition and suits event streams requiring sequential processing by key/partition.

Some workloads behave more like work queues:

- Each record is an independent task.
- Workers have varying processing times.
- Some records finish quickly, while others call APIs or run long tasks.
- When a worker fails, the task must be handed off to another worker.
- Processing out of partition append order is acceptable.
- You want to scale up workers without adding partitions solely to divide consumers.

Share Groups allow multiple share consumers in the same group to consume records from a single partition concurrently. The broker grants processing rights (acquires) per record instead of giving one consumer exclusive ownership of an entire partition. After processing, the consumer acknowledges the result so the broker updates the record's state.

```text
Topic: image-jobs
Partition 0: [J1] [J2] [J3] [J4] [J5] [J6]
                 |    |    |    |    |    |
                 +----+----+----+----+----+
                              |
                       Share Group
                              |
                  +-----------+-----------+
                  |           |           |
                  v           v           v
               Worker A    Worker B    Worker C
                 J1          J2          J3
                  |           |           |
                  +---- acknowledge -----+
```

The diagram illustrates the concept only. The broker may deliver multiple records to a member in batches; acquired records remain locked to that member while the lock is active.

## 2. How Does a Share Group Differ from a Consumer Group?

| Criterion | Traditional consumer group | Share group |
|---|---|---|
| Distribution unit | Partition | Acquired record within a partition |
| Partition distribution | One member owns a partition at a time | Multiple members can receive records from the same partition |
| Progress tracking | Offset commit per partition | Per-record acknowledgement state; group tracks start offset/record state |
| Concurrent processing | Consumers in the same group process different partitions | Multiple consumers can process different records from the same partition |
| Ordering | Order within a partition is preserved if processed sequentially | Processing completion order across members is not guaranteed |
| Retry | Typically relies on offsets, seek, retry topics, or application logic | Records can be RELEASED or redelivered upon lock expiration |
| Permanent failure | Application typically uses a DLT or skips via offset policy | REJECT record; can use built-in DLQ when supported by feature level |
| Scaling consumers | Useful parallelism is capped by partition count | Can have more members than partitions, subject to broker/lock limits |
| Best suited for | Event streams, key-ordered processing, sequential work | Queue-like workloads, independent tasks, per-record processing |

Both group types can consume the same topic independently. One topic can serve a consumer group building an ordered projection and a share group handling background tasks that do not require ordering.

### 2.1. Share Groups Do Not Eliminate Partitions

Records are still stored in topic partitions. Partitions still determine log storage, replication, throughput limits, and data distribution across brokers. Share groups only change how the broker distributes record processing rights to consumer members.

Share groups do not give a single partition infinite throughput. The broker still enforces a limit on acquired records per share-partition; if the limit is hit, subsequent polls may temporarily receive no more records for that partition.

### 2.2. Share Groups Do Not Guarantee Business Ordering

Suppose a partition contains records `A1`, `A2`, `A3`. Worker A might receive `A1`, and Worker B receives `A2`; if Worker B finishes first, `A2`'s side effects may occur before `A1`.

The client still receives records within a single poll result in ascending offset order per partition, but when multiple members process concurrently, completion order is not guaranteed. If business rules require `Created` to complete before `Paid`, use a traditional consumer group or a per-aggregate serialization mechanism.

## 3. Apache Kafka Version Requirements

Share Groups appeared in earlier client/broker artifacts before being declared production-ready. Do not take the mere presence of `KafkaShareConsumer` in a JAR as proof that a cluster is ready for production.

| Apache Kafka version | Share Groups status | Recommendation |
|---|---|---|
| Kafka 3.9 and related early-access API builds | API still evolving / early access | Experimentation only; do not use as a production foundation |
| Kafka 4.0 | Early API present in some artifacts, not a production-ready milestone | Do not treat as a production version for Share Groups |
| Kafka 4.1 | KIP-932 preview; disabled by default, requires feature `share.version=1` | Use for experimentation and compatibility evaluation |
| Kafka 4.2 | KIP-932 declared production-ready | Ready for production deployment after verifying patch level and cluster config |
| Kafka 4.3 | Continues Share Groups support | Use feature/version and client matching the cluster |
| Kafka 4.4 | Supports Share Groups; `share.version=2` adds DLQ for share groups | DLQ can be used if feature level and group/topic configs are enabled |

Kafka 4.2.1 contains an important bug fix in the Share Group processing path from Kafka 4.2.0. When choosing Kafka 4.2, use a patch release containing those fixes rather than staying on 4.2.0.

### 3.1. Checking the Cluster Feature Level

Do not just check the broker version string. Check the finalized feature level on the cluster:

```bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 describe
```

Look for the `share.version` feature in the output. On Kafka 4.1, release documentation states that the preview requires upgrading the feature to level 1. On Kafka 4.4, feature level 2 is a prerequisite for using the built-in share group DLQ.

Before changing a feature level:

- Verify broker versions and feature support across the entire cluster.
- Read the upgrade guide for the exact version.
- Determine whether a rolling upgrade is required.
- Verify compatibility with currently running clients.
- Have a rollback/downgrade plan within feature metadata constraints.

Do not upgrade a feature level just to test a command in production. A feature level is cluster-wide state, not a configuration property for a single consumer.

### 3.2. Newer Client Connecting to an Older Broker

Java `KafkaShareConsumer` can connect to brokers supporting share groups. If it invokes an API unsupported by the current broker version, the client may receive an `UnsupportedVersionException`.

Therefore, check both sides:

1. Does the broker support Share Groups and the corresponding feature level?
2. Does the client library provide a compatible share consumer API and protocol version?
3. Does the framework properly integrate the share consumer API?
4. Do group/broker configs enable and allow that feature?

## 4. The Internal State Topic of a Share Group

The share coordinator needs to persist share group state and record processing state. Kafka uses the internal topic `__share_group_state`, created automatically when the cluster begins using share groups.

In Kafka 4.2/4.4, important default settings include:

| Broker property | Reference default | Role |
|---|---:|---|
| `share.coordinator.state.topic.replication.factor` | 3 | Replication factor of the internal state topic |
| `share.coordinator.state.topic.min.isr` | 2 | Minimum replicas required to acknowledge writes |
| `share.coordinator.state.topic.num.partitions` | 50 | Partition count of the state topic; should not be changed after deployment |

### 4.1. Clusters with Fewer Than Three Brokers

In clusters with only one or two brokers, the default replication factor of 3 prevents the internal topic from being created with enough replicas. To try Share Groups on a small cluster, configure the following before using a share group for the first time:

```properties
share.coordinator.state.topic.replication.factor=1
share.coordinator.state.topic.min.isr=1
```

This configuration is suitable for labs or intentionally small clusters. Production should have enough brokers and replication/min ISR aligned with availability requirements; lowering RF/min ISR reduces fault tolerance.

### 4.2. Do Not Delete the Internal Topic

Do not delete `__share_group_state` to reset a group or resolve consumer errors. This topic holds state managed by the share coordinator. Deleting it can cause loss of share group progress/record state.

Use `kafka-share-groups.sh` and supported admin APIs to inspect or reset share groups. Do not modify internal records with application producers or consumers.

## 5. Broker and Share Group Configuration

Share Groups have configuration at multiple levels:

- **Broker configuration:** cluster-wide limits, such as maximum delivery count, maximum record lock duration, and member limits.
- **Share group configuration:** policies for a specific group, such as lock duration, delivery count limit, isolation level, and auto offset reset.
- **Client configuration:** polling behavior, acknowledgement mode, acquire mode, deserializers, and security.

Do not confuse property names across levels. For example, `group.share.record.lock.duration.ms` is the broker-side bound/default; `share.record.lock.duration.ms` is the group-level config.

### 5.1. Key Broker Configurations

The values below are referenced from Kafka 4.4; check the broker config reference for your exact version before making changes:

| Broker property | Kafka 4.4 default | Meaning |
|---|---:|---|
| `group.share.record.lock.duration.ms` | 30000 ms | Default record lock duration |
| `group.share.delivery.count.limit` | 5 | Default maximum delivery attempts |
| `group.share.partition.max.record.locks` | 2000 | Limit of acquired records per share-partition |
| `group.share.session.timeout.ms` | 45000 ms | Share group session timeout |
| `group.share.heartbeat.interval.ms` | 5000 ms | Heartbeat interval |
| `group.share.max.size` | 200 | Default maximum members in a share group |

Brokers also enforce min/max constraints for group-level configs. Do not set group values outside broker-allowed bounds.

### 5.2. Share Group Configurations

Commonly used group settings:

| Group property | Kafka 4.4 default | Impact |
|---|---:|---|
| `share.record.lock.duration.ms` | 30000 ms | Time a consumer holds processing rights on a record |
| `share.delivery.count.limit` | 5 | Maximum record deliveries before archiving / routing to DLQ if configured |
| `share.partition.max.record.locks` | 2000 | Concurrent acquired records per group partition |
| `share.session.timeout.ms` | 45000 ms | Time to detect an inactive member |
| `share.heartbeat.interval.ms` | 5000 ms | Heartbeat interval |
| `share.renew.acknowledge.enable` | `true` | Allows members to extend record locks using RENEW |
| `share.auto.offset.reset` | `latest` | Starting position when the group has no valid start offset |
| `share.isolation.level` | `read_uncommitted` | How transactional records are read |

Example updating a group configuration:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type groups --entity-name order-workers \
  --alter --add-config share.record.lock.duration.ms=60000
```

Read back the configuration:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type groups --entity-name order-workers --describe
```

This is a dynamic group config. Some broker-level configurations are read-only and require a broker restart; do not confuse updating a group config with changing broker bounds.

### 5.3. Lock Duration and Delivery Count

`share.record.lock.duration.ms` determines how long an acquired record is withheld from other consumers. If processing takes longer than the lock duration, the record can return to available and be redelivered while the old worker is still running.

Choose a lock duration based on actual processing times, high percentiles, and external system call times. For tasks with widely varying durations, use `RENEW` where supported by the client/broker or split work into shorter steps.

`share.delivery.count.limit` caps how many times a record is delivered. A low value reduces poison message loops but may archive transient failures prematurely. A high value increases retry chances but raises load and handling time for failing records.

### 5.4. `share.auto.offset.reset` Differs from `auto.offset.reset`

Share groups have their own `share.auto.offset.reset` config. Values supported in Kafka 4.4 include:

- `earliest`: start from the earliest existing offset.
- `latest`: start from the current end of the log.
- `by_duration:<ISO-8601 duration>`: start from a duration counting back from the current time.

For example, `by_duration:PT2H` specifies two hours ago. Verify the duration format and supported behavior for your broker/client version.

Do not assume a consumer group's `auto.offset.reset=earliest` applies to a share group. When initializing a new group, the reset choice determines whether existing backlog is processed or only new records are received.

## 6. Client-Side Share Consumer Configuration

A share consumer requires at least bootstrap servers, a group ID, and appropriate deserializers. The Java API uses `KafkaShareConsumer`, not the standard `KafkaConsumer`.

Java configuration example:

```java
Properties props = new Properties();
props.setProperty("bootstrap.servers", "kafka-1:9092,kafka-2:9092");
props.setProperty("group.id", "order-workers");
props.setProperty("key.deserializer",
    StringDeserializer.class.getName());
props.setProperty("value.deserializer",
    StringDeserializer.class.getName());

// Choose explicit acknowledgement to decide per record.
props.setProperty("share.acknowledgement.mode", "explicit");

// Limit records per poll according to max.poll.records.
props.setProperty("share.acquire.mode", "record_limit");
props.setProperty("max.poll.records", "20");
```

`security.protocol`, SASL, and SSL properties can be configured just like standard Kafka clients. Topic read permissions and group usage permissions must be granted according to the cluster's ACLs/authorizer.

### 6.1. `share.acknowledgement.mode`

| Value | Meaning |
|---|---|
| `implicit` | Client automatically acknowledges records from the previous poll on the next poll or commit; this is the Java share consumer default |
| `explicit` | Application must acknowledge every record via `acknowledge()` before the next poll |

In explicit mode, calling `poll()` again while records from the previous poll remain unacknowledged may throw `IllegalStateException`. This prevents the application from accidentally confirming unprocessed records as successful.

### 6.2. `share.acquire.mode`

| Value | Meaning |
|---|---|
| `batch_optimized` | Optimizes along batch boundaries; returned record count may exceed `max.poll.records` and the client may prefetch |
| `record_limit` | Returned records per poll do not exceed `max.poll.records`; stricter control over record count and acquisition timing |

`batch_optimized` generally yields better throughput. `record_limit` fits cases needing bounded memory or batch processing time. Do not assume `max.poll.records` is always a hard limit if using `batch_optimized`.

### 6.3. Poll Liveness and Record Locks Are Two Different Timeouts

- `max.poll.interval.ms` controls the interval between `poll()` calls for the client to maintain liveness.
- `share.record.lock.duration.ms` controls how long a record remains acquired before it can be redelivered.
- `share.session.timeout.ms` detects a member losing heartbeats.

Increasing lock duration does not automatically fix a consumer that stops calling `poll` for too long. Conversely, polling regularly does not keep a record locked if processing exceeds the lock duration.

## 7. Java API: `KafkaShareConsumer`

### 7.1. Share Consumer Is a Separate API

In the Kafka Java client, the primary class is:

```java
org.apache.kafka.clients.consumer.KafkaShareConsumer<K, V>
```

This class implements `ShareConsumer<K, V>`. It has its own `subscribe()`, `poll()`, acknowledge, and commit lifecycle. Do not change `group.protocol` on `KafkaConsumer` to a share value to try to replace this API.

### 7.2. Explicit Acknowledgement Example

```java
Properties props = new Properties();
props.put("bootstrap.servers", "localhost:9092");
props.put("group.id", "image-workers");
props.put("key.deserializer", StringDeserializer.class.getName());
props.put("value.deserializer", StringDeserializer.class.getName());
props.put("share.acknowledgement.mode", "explicit");

try (KafkaShareConsumer<String, String> consumer =
         new KafkaShareConsumer<>(props)) {

    consumer.subscribe(List.of("image-jobs"));

    while (!Thread.currentThread().isInterrupted()) {
        ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofSeconds(1));

        for (ConsumerRecord<String, String> record : records) {
            try {
                processImage(record.value());
                consumer.acknowledge(record, AcknowledgeType.ACCEPT);
            } catch (TemporaryStorageException ex) {
                // Transient error: allow another worker to retry.
                consumer.acknowledge(record, AcknowledgeType.RELEASE);
            } catch (InvalidJobException ex) {
                // Unprocessable data: do not redeliver this record.
                consumer.acknowledge(record, AcknowledgeType.REJECT);
            }
        }

        // Send pending acknowledgements to the broker.
        consumer.commitSync();
    }
}
```

This snippet requires importing the relevant Kafka client classes and application-specific exception handling. `try-with-resources` ensures the consumer closes when exiting the loop. In explicit mode, every record returned by `poll` must receive an acknowledgement decision before the next poll.

### 7.3. Meanings of the Acknowledgement Types

| AcknowledgeType | Meaning | When to use |
|---|---|---|
| `ACCEPT` | Confirm the record was processed successfully | Side effects are complete and success can be recorded |
| `RELEASE` | Return the record to a state eligible for redelivery | Transient errors such as timeouts or unavailable dependencies |
| `REJECT` | Reject the record; do not redeliver through normal delivery flow | Permanently invalid payload or non-retryable business error |
| `RENEW` | Extend the acquisition lock because the record is still being processed | Task taking longer than lock duration |

`RENEW` is not a final outcome. Once processing completes, the application still needs a terminal decision such as `ACCEPT`, `RELEASE`, or `REJECT`. The renew API is only available when supported by both client and broker versions; check version support before use.

### 7.4. Acknowledge Does Not Mean Committed

In explicit mode, `acknowledge(record, type)` updates acknowledgement state locally in the client. This state is sent to Kafka when calling `commitSync()`, `commitAsync()`, or on the next `poll()` according to client semantics.

`commitSync()` waits for commit results and may throw an exception on failure. `commitAsync()` does not wait; if the process crashes before the commit completes, records may be redelivered.

In the Java API, `commitSync()` returns a map of results per topic-partition, with `Optional<KafkaException>` per entry. Check the errors in the map and handle exceptions thrown by the call; never ignore commit results in production code.

Therefore, if business processing succeeded but the acknowledgement was not committed, the record may reappear. Handlers must be idempotent or use a deduplication key.

### 7.5. What Are the Risks of Implicit Acknowledgement?

In implicit mode, the next `poll()` call can implicitly acknowledge all records returned by the previous poll as processed successfully. If code calls `poll` again while a record in the batch has not finished processing or encountered an error, the application may mistakenly confirm the wrong record.

For workloads with per-record retries, explicit acknowledgement is usually easier to control. Only use implicit mode when the application genuinely finishes processing the entire batch successfully before polling again.

## 8. Record Locks, Redelivery, and Poison Messages

### 8.1. Record Lifecycle

A record in a share group goes through these high-level states:

```text
Available
   |
   | Broker delivers record to a share consumer
   v
Acquired (locked)
   |
   +---- ACCEPT ----> Acknowledged
   |
   +---- RELEASE ---> Available (eligible for redelivery)
   |
   +---- REJECT ----> Archived / not redelivered
   |
   +---- Lock expired -> Available (eligible for redelivery)
```

An acquired record is not concurrently delivered to another consumer while the lock remains valid. If a consumer dies or fails to acknowledge, the lock expires and the broker can redeliver the record.

### 8.2. Why Can Duplicate Processing Occur?

Worker A might write results to the database and then crash before committing `ACCEPT`. After the lock expires, Worker B receives the record again and executes the side effects a second time.

Share Groups do not automatically create an atomic transaction between acknowledgements and databases/HTTP services. Use:

- Unique event/job IDs.
- Idempotency keys at the target API.
- Inbox tables with a unique constraint.
- Upserts or conditional updates by state/version.
- Database transactions wrapping deduplication and business updates.

### 8.3. Lock Duration and Long-Running Tasks

If processing time can exceed the default 30 seconds, consider:

1. Measuring p95/p99 processing time.
2. Setting `share.record.lock.duration.ms` large enough for normal workloads.
3. Using `RENEW` when supported by the API/version and the application is actively processing.
4. Splitting long jobs into smaller steps with checkpoints/idempotency.
5. Alerting when lock timeouts/redeliveries increase.

Do not set an excessively large lock duration to hide hung workers. Long locks delay record redelivery after a crash.

### 8.4. Delivery Count Limit

The broker counts how many times a record has been delivered. Once it exceeds the delivery count limit, the record is no longer delivered normally. The Kafka 4.4 default is 5 attempts, with broker limits configurable within supported bounds.

A sound policy distinguishes:

- **Transient failure:** `RELEASE` to retry.
- **Permanent failure:** `REJECT` to stop retrying.
- **Processing still active:** `RENEW` if more time is needed.
- **Delivery count exhausted:** investigate/archive or route to a DLQ if the feature is enabled.

Do not `RELEASE` every exception indefinitely. Unbounded retries hold backlogs and consume resources.

## 9. Transactional Records and Isolation Level

Share groups have the group-level setting `share.isolation.level`:

- `read_uncommitted`: receives transactional records whether committed or aborted; this is the Kafka 4.4 reference default.
- `read_committed`: receives only committed transactional records and non-transactional records.

The isolation level applies to the entire share group, not individual consumer members. With `read_committed`, progress is bounded by the Last Stable Offset; an open transaction can block the share group from reading past that position.

Do not confuse `share.isolation.level` with `isolation.level` from traditional consumer groups. Check the exact group config name and ensure the whole group uses the desired semantics.

## 10. Dead Letter Queue for Share Groups

### 10.1. Version Requirements

In Kafka 4.4, Share Groups support DLQs when the `share.version` feature reaches level 2. This feature adds a handling path for records that are `REJECTED` or exceed the delivery count limit.

Check the feature:

```bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 describe
```

Locate `share.version` and confirm the appropriate finalized level. Upgrading feature levels must follow the Kafka cluster upgrade procedure.

### 10.2. Assigning a DLQ Topic to a Group

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --alter --add-config errors.deadletterqueue.topic.name=dlq.image-jobs \
  --entity-type groups --entity-name image-workers
```

Automatic DLQ topic creation is disabled by default. If broker auto-create is disabled, create the topic beforehand and enable the topic config for share group DLQ:

```bash
bin/kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --create --topic dlq.image-jobs \
  --partitions 6 --replication-factor 3

bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --alter --add-config errors.deadletterqueue.group.enable=true \
  --entity-type topics --entity-name dlq.image-jobs
```

The DLQ topic name must begin with the cluster-configured DLQ prefix (default `dlq.`). If auto-create is enabled, the cluster can attach the required topic config automatically.

### 10.3. DLQ Contents

By default, DLQ records may only contain source metadata such as group, topic, partition, offset, and delivery count. To copy the original record's key/value, enable the group config:

```bash
bin/kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --alter --add-config errors.deadletterqueue.copy.record.enable=true \
  --entity-type groups --entity-name image-workers
```

A DLQ does not replace error classification. DLQ consumers need a process for investigation, data repair, and controlled replay. Protect the DLQ with appropriate ACLs and retention because payloads may contain sensitive data.

## 11. Client and Framework Support

Not all Kafka clients support Share Groups at the same time. A library supporting traditional consumer groups does not necessarily have a share consumer API.

| Client/framework | Status per current documentation | Integration approach |
|---|---|---|
| Apache Kafka Java client | `KafkaShareConsumer`/`ShareConsumer` is a dedicated API; production-ready when paired with brokers supporting Share Groups (Kafka 4.2+) | Use `KafkaShareConsumer` directly |
| Spring Kafka 4.0 | Introduces Share Consumer support | Use dedicated share consumer factory/container; verify broker compatibility |
| Spring Kafka 4.1 | Share Consumer elevated to production support alongside Apache Kafka 4.2 | Use `ShareConsumerFactory`, `ShareKafkaListenerContainerFactory`, and `@KafkaListener` |
| librdkafka 2.15 | Share consumer in preview; public C API; no C++ wrapper in current documentation | Experiment only within release limitations |
| Confluent Kafka Python 2.15 | Has `ShareConsumer` and `DeserializingShareConsumer` in preview, based on librdkafka 2.15 | Experiment only; do not use in production while the API is preview |
| librdkafka-based language wrappers | Depends on whether the wrapper has exposed the share API | Verify exact version and wrapper API surface |
| Vendor/other clients | Cannot be inferred from Kafka protocol or consumer group support | Verify release notes and test actual broker/client behavior |

librdkafka's share consumer is a single-threaded handle and is not thread-safe; do not call it concurrently from multiple threads on the same handle. Each thread should own its own handle or serialize all operations on one handle. Preview APIs may change before reaching GA.

With Spring Boot, check dependency management for the exact Boot/Spring Framework line before upgrading Spring Kafka to 4.1. Do not force a standalone Spring Kafka version into an older app without verifying the compatibility matrix; align Spring Kafka, Spring Framework, Boot, and Kafka client versions.

### 11.1. Java: Do Not Substitute `KafkaConsumer`

Traditional `KafkaConsumer` performs partition assignment and offset management. Share groups use `KafkaShareConsumer`/`ShareConsumer` with record acknowledgement. Do not set `group.protocol=share` on a regular consumer; `group.protocol` on traditional consumers has its own protocol values and is not a switch to share groups.

### 11.2. Spring Kafka: Separate Factory/Container Required

Spring Kafka 4.1 provides:

- `ShareConsumerFactory` and `DefaultShareConsumerFactory`.
- `ShareKafkaMessageListenerContainer`.
- `ShareKafkaListenerContainerFactory`.
- `ShareAcknowledgment` and modes `EXPLICIT`, `MANUAL`, `IMPLICIT`.
- `ShareConsumerRecordRecoverer` to decide `ACCEPT`, `RELEASE`, or `REJECT` when a listener fails.

Do not use `ConcurrentKafkaListenerContainerFactory` from standard consumer groups to run a share consumer. `@KafkaListener` must point to `ShareKafkaListenerContainerFactory`.

### 11.3. Known Limitations in Spring Kafka

Per Spring Kafka 4.1 documentation:

- Manual partition assignment via `TopicPartitionOffset` is not supported.
- Topic pattern subscriptions are not supported.
- Manual offset management like traditional consumer groups is not supported.
- Batch listeners are not supported for Spring share containers. Java `KafkaShareConsumer.poll()` still returns `ConsumerRecords` in batches, but acknowledgements are managed per record.
- Share containers use dedicated acknowledgements/recoverers; do not use `CommonErrorHandler` as with partition-based consumers.
- Message converters may not yet be supported in share consumer containers; check patch version documentation before designing.

If an application depends on any of these features, inspect framework limitations or use the Java `ShareConsumer` API directly.

## 12. Spring Kafka 4.1 Integration

### 12.1. Creating ShareConsumerFactory

```java
@Configuration
public class ShareConsumerConfiguration {

    @Bean
    ShareConsumerFactory<String, String> shareConsumerFactory() {
        Map<String, Object> props = new HashMap<>();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092");
        props.put(ConsumerConfig.GROUP_ID_CONFIG,
            "order-workers");
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class);
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class);

        return new DefaultShareConsumerFactory<>(props);
    }
}
```

`group.id` identifies the share group. All consumer instances sharing the workload must use the same group ID and matching subscription.

### 12.2. Creating ShareKafkaListenerContainerFactory

```java
@Bean
ShareKafkaListenerContainerFactory<String, String>
shareKafkaListenerContainerFactory(
        ShareConsumerFactory<String, String> shareConsumerFactory) {

    ShareKafkaListenerContainerFactory<String, String> factory =
        new ShareKafkaListenerContainerFactory<>(shareConsumerFactory);

    factory.getContainerProperties().setShareAckMode(
        ContainerProperties.ShareAckMode.MANUAL);

    factory.getContainerProperties().setShareAcknowledgmentTimeout(
        Duration.ofSeconds(45));

    return factory;
}
```

`MANUAL` lets the listener decide whether to acknowledge, release, or reject each record. The timeout helps detect records where acknowledgement was forgotten; it does not fix hung processing logic by itself.

### 12.3. Listener with Manual Acknowledgement

```java
@Component
public class OrderShareListener {

    @KafkaListener(
        topics = "orders",
        groupId = "order-workers",
        containerFactory = "shareKafkaListenerContainerFactory",
        concurrency = "8"
    )
    public void listen(
            ConsumerRecord<String, String> record,
            ShareAcknowledgment acknowledgment) {

        try {
            processOrder(record.value());
            acknowledgment.acknowledge();
        } catch (TemporaryDependencyException ex) {
            acknowledgment.release();
        } catch (InvalidOrderException ex) {
            acknowledgment.reject();
        }
    }
}
```

In `MANUAL` mode, every record must receive a terminal acknowledgement (`acknowledge`, `release`, or `reject`). `renew()` can be called multiple times before finishing if processing takes long and lock renewal is supported. Failing to acknowledge a record may block the thread's next poll.

### 12.4. Spring Share Container Concurrency

`concurrency=8` creates eight share consumer members within the same container. If three application instances run, each with concurrency 8, the total number of members in the same group may be 24.

Unlike traditional consumer groups, concurrency does not exclusively assign partitions per thread. The broker distributes records via the share group and record locks. Scaling concurrency requires monitoring the broker coordinator, record lock counts, downstream capacity, and actual processing rates.

### 12.5. Dedicated Error Handling

Share containers do not use consumer group `CommonErrorHandler`. You can configure `ShareConsumerRecordRecoverer` so transient errors `RELEASE` and permanent errors `REJECT`:

```java
factory.setShareConsumerRecordRecoverer((record, exception) -> {
    if (exception instanceof TemporaryDependencyException) {
        return AcknowledgeType.RELEASE;
    }
    return AcknowledgeType.REJECT;
});
```

Spring Kafka 4.1's default recoverer logs the error and `REJECT`s the record; you can select the default `RELEASE` recoverer or a custom recoverer as shown to retry transient errors. This snippet illustrates policy; verify the exact recoverer signature and generic types for your Spring Kafka version. Broker delivery counts still cap redeliveries to prevent infinite poison message loops.

## 13. Pre-Deployment Client and Broker Checks

Run the following checklist in staging:

1. Confirm the broker version is at a milestone supporting production Share Groups.
2. Verify `share.version` has been finalized at the required level.
3. Verify `__share_group_state` is created with the proper replication/min ISR.
4. Confirm the cluster has enough brokers for the state topic's replication factor.
5. Verify client artifacts contain the corresponding `KafkaShareConsumer` or `ShareConsumerFactory`.
6. Confirm client/framework versions are compatible with the broker version.
7. Verify `group.id`, deserializers, security, and ACLs.
8. Verify share group lock duration, delivery count, and record lock limits.
9. Verify `share.auto.offset.reset` to avoid unintentionally skipping backlogs.
10. Verify acknowledgement mode and handling for every exception branch.
11. Check poll interval, processing time, and lock renewal.
12. Verify DLQ feature level if using the built-in DLQ.
13. Test worker crashes, lock expiry, `RELEASE`/`REJECT`, and duplicates.
14. Confirm ordering aligns with business semantics.

## 14. Operating Share Groups via CLI

### 14.1. Listing Share Groups

```bash
bin/kafka-share-groups.sh --bootstrap-server kafka-1:9092 --list
```

### 14.2. Viewing Start Offset and Lag

```bash
bin/kafka-share-groups.sh --bootstrap-server kafka-1:9092 \
  --describe --group order-workers
```

`START-OFFSET` is the earliest offset of records still pending processing in the group. Some records after the start offset may already be finished; do not interpret it as a simple committed offset from a traditional consumer group.

### 14.3. Viewing Group Members and State

```bash
bin/kafka-share-groups.sh --bootstrap-server kafka-1:9092 \
  --describe --group order-workers --members

bin/kafka-share-groups.sh --bootstrap-server kafka-1:9092 \
  --describe --group order-workers --state
```

When describing a group, the Admin client requires `DESCRIBE` permission on the topics used by that group. Grant appropriate permissions to operator principals.

### 14.4. Resetting Share Group Offsets

Always run a dry-run first:

```bash
bin/kafka-share-groups.sh --bootstrap-server kafka-1:9092 \
  --reset-offsets --group order-workers --topic orders \
  --to-earliest --dry-run
```

Stop group members and confirm the group is no longer processing records before executing. After verifying the replay scope:

```bash
bin/kafka-share-groups.sh --bootstrap-server kafka-1:9092 \
  --reset-offsets --group order-workers --topic orders \
  --to-earliest --execute
```

Resetting can cause records to be redelivered. Consumers require idempotency, and downstream systems must tolerate replays.

### 14.5. Deleting a Share Group

Only a share group with no active members can be deleted. Do not delete a group merely to resolve a single failing record; first use acknowledgements, delivery policies, DLQ, or offset resets per the runbook.

## 15. Monitoring and Troubleshooting

Monitor at a minimum:

- Active member count in the share group.
- Share group state and assignments.
- Start offset and lag per topic-partition.
- Acquired/in-flight record counts if provided by metrics/version.
- Delivery count, `RELEASE`, `REJECT`, and redelivery rates.
- Lock expirations and redelivered records.
- Acknowledgement commit errors and `commitSync` exceptions.
- Consumer poll interval and processing latency.
- DLQ throughput, DLQ errors, and backlog if DLQ is enabled.
- Internal topic `__share_group_state` replication and ISR health.

## 16. Common Pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| `UnsupportedVersionException` | Broker version or `share.version` feature level does not support the API | Upgrade broker, verify feature level and client compatibility |
| Cannot create `__share_group_state` | Cluster has fewer brokers than default RF=3 | Add brokers or adjust state topic RF/min ISR for small labs before first use |
| `IllegalStateException` on `poll()` | Explicit mode still has unacknowledged records from the previous poll | Acknowledge every record with `ACCEPT`/`RELEASE`/`REJECT`/`RENEW` before the next poll |
| Multiple workers processing the same record near-simultaneously | Lock expired while old worker was still running | Measure processing latency, tune lock duration, use `RENEW`, ensure idempotency |
| Records lost after `REJECT` | No DLQ configured or `share.version` < 2 | Route to application DLQ before `REJECT`, or upgrade and enable built-in DLQ |
| `KafkaShareConsumer` throws concurrency error | Multiple threads calling a single consumer instance | Ensure one thread owns the consumer instance; use `wakeup()` for shutdown |
| Business events applied out of order | Multiple workers concurrently processing the same partition | Switch to a consumer group or add aggregate serialization |
| `Spring` listener fails to receive `ShareAcknowledgment` | `ShareAckMode` is not `MANUAL` | Set `ShareAckMode.MANUAL` on `ShareKafkaListenerContainerFactory` |
| Group stays empty or backlog untouched | `share.auto.offset.reset=latest` when records were produced beforehand | Set `earliest` or reset group offsets before starting consumption |

## 17. Practice Exercises

### Lab 1: Basic Share Group with Java Client

1. Prepare a Kafka 4.2+ cluster (adjust `__share_group_state` RF=1, min ISR=1 if using a single broker).
2. Create topic `lab.share.jobs` with 2 partitions.
3. Run 4 `KafkaShareConsumer` instances with the same `group.id` and `share.acknowledgement.mode=explicit`.
4. Produce 50 records and observe all 4 workers receiving records from both partitions.
5. Inspect `kafka-share-groups.sh --describe --members` and `--state`.

### Lab 2: Explicit Acknowledgement and Crash Recovery

1. Configure `share.record.lock.duration.ms=15000` on the group.
2. Simulate a transient failure on every 5th record and send `RELEASE`; verify redelivery to another worker.
3. Send a malformed record, log it, and send `REJECT`; verify it is not redelivered.
4. Kill one worker immediately after polling records without committing acknowledgements; wait 15 seconds and verify surviving workers reprocess those records.

### Lab 3: Built-in DLQ (Kafka 4.4+)

1. Verify `share.version=2` on the cluster.
2. Create `dlq.lab-jobs` with `errors.deadletterqueue.group.enable=true`.
3. Configure `errors.deadletterqueue.topic.name=dlq.lab-jobs` and `errors.deadletterqueue.copy.record.enable=true` on the group.
4. Trigger `REJECT` and exceed `share.delivery.count.limit`, then inspect the metadata headers and payload in the DLQ topic.

## 18. Security and ACLs

Share groups require proper authorization:

- `READ` on the subscribed `Topic`.
- `READ` on the `Group` resource to join, fetch, and acknowledge.
- `DESCRIBE` on both `Group` and `Topic` for administrative monitoring tools.
- `WRITE` on any application-managed DLQ topic if used.

Follow the principle of least privilege. Separate service principals per workload and protect credentials via secret stores. Secure DLQ topics with strict ACLs and encryption/retention rules.

## 19. Production Readiness Summary

- Broker is at Kafka 4.2+ and `share.version` is finalized appropriately.
- Internal topic `__share_group_state` has proper RF and min ISR for production durability.
- Client uses `KafkaShareConsumer` (not `KafkaConsumer` with `group.protocol`).
- Acknowledgement mode is explicit; every record gets a terminal acknowledgement.
- `RENEW` is available for long tasks where supported by client/broker.
- Handlers are idempotent or use deduplication for redeliveries.
- `share.isolation.level` matches upstream transactional producers.
- DLQ is used only when feature levels and group/topic configs are met.
- Spring Kafka uses the proper share factory/container types if integrating with Spring.
- Monitoring covers group state, lag, delivery counts, lock expiry, ack failures, and DLQ.
- Tested worker crashes, lock expiry, `RELEASE`, `REJECT`, duplicates, and ordering.
- Runbooks exist for offset reset, replay, and poison message handling.

## 20. Self-Check Questions

1. How does a Share Group differ from a consumer group in its unit of work distribution?
2. Why can multiple share consumers process records from the same partition concurrently?
3. How do Kafka 4.1 and Kafka 4.2 differ in Share Groups support status?
4. What is `share.version` used for, and which tool checks it?
5. What state does `__share_group_state` store, and why does it need replication?
6. Why might a one- or two-broker cluster fail to create the internal state topic by default?
7. How does `share.record.lock.duration.ms` differ from `share.session.timeout.ms`?
8. How do `ACCEPT`, `RELEASE`, `REJECT`, and `RENEW` differ?
9. Why is explicit acknowledgement usually better suited for per-record processing?
10. How does `share.acquire.mode=record_limit` differ from `batch_optimized`?
11. Why do share groups not guarantee processing completion order?
12. Why must side effects be idempotent even though the broker holds record locks?
13. How does `share.auto.offset.reset` differ from `auto.offset.reset`?
14. Why is `KafkaShareConsumer` a separate API rather than a mode of `KafkaConsumer`?
15. Which factory and container does Spring Kafka require to use a share consumer?
16. Why is `CommonErrorHandler` not the error-handling abstraction for share containers?
17. What are the prerequisites for using the built-in DLQ in Kafka 4.4?
18. Which metrics help detect records being redelivered or locks expiring?

## 21. References

- Apache Kafka 4.4 — [KafkaShareConsumer Java API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaShareConsumer.html)
- Apache Kafka 4.4 — [Consumer and Share Consumer Configs](https://kafka.apache.org/44/configuration/consumer-configs/)
- Apache Kafka 4.4 — [Group Configs](https://kafka.apache.org/44/configuration/group-configs/)
- Apache Kafka 4.4 — [Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/)
- Apache Kafka — [Upgrading to Kafka 4.2 and Share Groups production readiness](https://kafka.apache.org/42/getting-started/upgrade/)
- Apache Kafka 4.4 — [Managing Share Groups and configuring DLQ](https://kafka.apache.org/44/operations/basic-kafka-operations/)
- Spring Kafka — [Kafka Queues (Share Consumer)](https://docs.spring.io/spring-kafka/reference/kafka/kafka-queues.html)
- Spring Kafka — [What's New in 4.1](https://docs.spring.io/spring-kafka/reference/whats-new.html)
- librdkafka — [Share consumer support and limitations](https://github.com/confluentinc/librdkafka/blob/master/INTRODUCTION.md)
- Confluent Kafka Python — [Share Consumer preview in 2.15](https://github.com/confluentinc/confluent-kafka-python/blob/master/CHANGELOG.md)

## Conclusion

Share Groups add queue-style record distribution to Kafka: multiple consumers in the same group can receive records from a single partition, the broker manages record locks, and applications confirm outcomes via `ACCEPT`, `RELEASE`, `REJECT`, or `RENEW`. For reliable operation, verify the broker feature level, internal state topic, broker/group/client configurations, and framework API support. Kafka 4.2 is the production-ready milestone; Spring Kafka 4.1 supports production share consumers alongside Kafka 4.2. Share Groups fit independent tasks needing per-record retry, but do not replace consumer groups when business logic requires per-partition ordering. Idempotency, lock tuning, delivery limits, monitoring, and DLQs are essential parts of a production deployment.
