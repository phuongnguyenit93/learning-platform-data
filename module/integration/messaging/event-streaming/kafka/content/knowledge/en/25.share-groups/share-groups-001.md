# Queues for Kafka and the Need for Per-Record Work Distribution

Traditional Kafka uses consumer groups to distribute partitions among consumers. This approach fits stream processing that needs ordering within each partition, but the number of consumers that can work in parallel within a group is limited by the number of partitions being assigned. For queue-like workloads, where each record is an independent job and multiple workers can pull work from the same partition, that model sometimes forces the system to increase partitions solely to increase the number of workers.

Kafka Share Groups (KIP-932, also known as Queues for Kafka) add another group type to address this need. Multiple share consumers in the same group can read records from the same partition concurrently; the broker assigns individual records to a consumer using a time-bounded acquisition lock. When the consumer finishes processing, it acknowledges the record; on a temporary failure, it releases the record so another worker can retry; if the data cannot be processed, it rejects it. Kafka tracks the delivery count to limit delivery attempts and prevent infinite poison message loops.

Share Groups are production-ready starting in Apache Kafka 4.2. Kafka 4.1 only provided a preview and Kafka 4.0 was early access. The lab in this lesson uses Java `KafkaShareConsumer` with `kafka-clients` 4.2.2. Share Groups are suitable for independent per-record work; traditional consumer groups remain a better fit when per-partition ordering is required.

## 1. Why Are Share Groups Needed?

Suppose the topic `image.jobs` has 3 partitions and the system has 12 image-processing workers. With a traditional consumer group, each partition is assigned to at most one member in the group at a time. Even with 12 workers, at most 3 workers have a partition to read from; the remaining workers receive no work from that group.

With a share group, multiple members can be assigned to the same share-partition. The broker hands out different records within the partition to different members. As a result, all 12 workers can process jobs concurrently from 3 partitions without needing to create 12 partitions just to achieve that worker count.

| Need | Consumer group | Share group |
|---|---|---|
| One partition read concurrently by multiple consumers in the same group | No; a partition is exclusively assigned to one member at a time | Yes; multiple members can share a partition |
| More consumers than partitions | Excess members may not be assigned any partition | Can have more members than partitions |
| Progress tracking | Committed offset per partition | Per-record delivery/acknowledgement state |
| Processing confirmation | Commit offset | Acknowledge record with ACCEPT, RELEASE, REJECT, or RENEW |
| Ordering | Record order within a partition is preserved when processed sequentially per partition | Completion order is not guaranteed across batches and redeliveries |
| Purpose | Stream reading, per-partition processing | Distributing a work queue across multiple workers |

A Share Group does not broadcast a single record to all members. Each record is delivered to one consumer at a time within the same share group. If multiple independent applications need to receive all the data, create separate groups; each group will consume the topic independently.

## 2. The Record-Sharing Model

A share group has a group ID and a set of participating consumers. Consumers subscribe to topics using `KafkaShareConsumer.subscribe()`. The group coordinator manages membership and share-partition assignment; the share-partition leader hands out records and handles acknowledgements; the share coordinator persists share-partition state durably.

Overall flow:

~~~mermaid
flowchart TD
    A[Topic: image.jobs] --> B[Partition 0]
    A --> C[Partition 1]
    A --> D[Partition 2]
    B --> E[Share Group: image-workers]
    C --> E
    D --> E
    E --> F[Worker 1]
    E --> G[Worker 2]
    E --> H[Worker 3]
    E --> I[Worker 4]
    F --> J[ACK / RELEASE / REJECT]
    G --> J
    H --> J
    I --> J
    J --> K[Share-partition state]
~~~

Each consumer in the same group can be assigned the same partition as another consumer. Assignment means a member can fetch records from that partition; assignment does not mean the member exclusively owns the partition.

Example:

| Partition | Workers receiving records |
|---|---|
| image.jobs-0 | Worker A, Worker B, Worker C |
| image.jobs-1 | Worker A, Worker D |
| image.jobs-2 | Worker B, Worker C, Worker D |

The broker delivers individual records to a worker with capacity to process them. Two workers do not simultaneously hold a valid acquisition lock for the same record within the same share group.

## 3. How Does a Share Group Differ from a Consumer Group?

A consumer group tracks a committed offset for each topic-partition. The consumer processes records sequentially within the partition and commits the next offset to read. A failing record can hold the partition at that position until retry or recovery finishes.

A share group tracks the state of each record within the share-partition. When a record is fetched, the broker marks the record as acquired for a consumer and sets a lock duration. The consumer acknowledges the processing outcome. Other records in the same partition can still be delivered to other members while that record is acquired.

| Characteristic | Consumer group | Share group |
|---|---|---|
| Distribution unit | Partition | Record, fetched in batches for efficiency |
| Progress unit | Offset commit | Record state and share-partition start offset |
| Redelivery mechanism | Uncommitted offsets are re-read after restart/rebalance | Lock expiration or RELEASE makes the record available for redelivery |
| Poison record | Usually requires an application-level error handler/retry/DLT | Has a delivery count limit; REJECT or reaching the limit archives it |
| Distribution | One member owns a partition at a time | Multiple members can share a partition concurrently |
| Ordering | Suitable for sequential per-partition processing | No strict ordering across batches/deliveries |

A Share Group does not delete records from the Kafka topic after processing. Kafka still retains data according to the topic's retention and compaction policies; the acknowledged/archived state only controls whether the share group continues delivering that record.

## 4. Record States in a Share-Partition

Kafka manages four basic states:

| State | Meaning |
|---|---|
| Available | The record can be delivered to a consumer |
| Acquired | The record is currently delivered to a consumer and holds an acquisition lock |
| Acknowledged | The consumer has confirmed successful processing |
| Archived | The record is no longer eligible for delivery to share consumers |

State flow:

~~~mermaid
stateDiagram-v2
    [*] --> Available
    Available --> Acquired: poll receives record
    Acquired --> Acknowledged: ACCEPT
    Acquired --> Available: RELEASE or lock timeout
    Acquired --> Archived: REJECT or delivery limit reached
    Acknowledged --> Archived: share start offset advances past record
~~~

Each time a record is acquired, its delivery count increments. The first delivery is typically 1. If the consumer sends RELEASE or the lock expires before reaching the delivery count limit, the record returns to Available and can be delivered to another worker. When the delivery limit is reached, the record is no longer redelivered and transitions to Archived.

The delivery count is stored in the share-partition state, but it is not an exact auditing counter. State updates do not have exactly-once semantics; use it to prevent infinite poison message loops, not as the sole proof of business execution count.

## 5. Acquisition Locks and Worker Failure Handling

When a consumer calls `poll(Duration)`, the broker returns Available records and places an acquisition lock on them for the receiving consumer. While the lock remains valid, other consumers in the same share group will not receive those records.

If the worker processes successfully and sends ACCEPT, the record is confirmed. If the worker crashes, loses connection, or fails to acknowledge before the lock expires, the record can be redelivered. If an error is detected early, the consumer can proactively send RELEASE so the record returns to the queue sooner.

Kafka 4.2 includes notable broker defaults:

| Broker property | Kafka 4.2 default | Meaning |
|---|---:|---|
| group.share.record.lock.duration.ms | 30.000 ms | Acquisition lock duration |
| group.share.min.record.lock.duration.ms | 15.000 ms | Minimum duration allowed by the broker |
| group.share.max.record.lock.duration.ms | 60.000 ms | Maximum duration allowed by the broker |
| group.share.delivery.count.limit | 5 | Maximum delivery attempts before archiving |
| group.share.partition.max.record.locks | 2.000 | Maximum record locks per share-partition |
| group.share.max.size | 200 | Maximum members in a share group |

Values may vary by version and cluster configuration. Administrators can set the dynamic group config `share.record.lock.duration.ms` for a group within the broker-allowed bounds. Do not set the lock too short if processing time fluctuates; a lock that is too long forces failed records to wait longer before redelivery.

For processing that takes longer than the lock duration, the RENEW acknowledgement can be used to extend the lock while work is still running. RENEW is only available with explicit acknowledgement; the consumer must still call `poll` periodically and monitor the renewal result.

## 6. Acknowledgement Types: ACCEPT, RELEASE, REJECT, and RENEW

The Share Consumer API has four acknowledgement types:

| Type | Meaning | When to use |
|---|---|---|
| ACCEPT | Record processed successfully | Business side effects are complete |
| RELEASE | Processing did not succeed, record can be redelivered | Timeout, dependency temporarily unavailable |
| REJECT | Record cannot be processed and must not be redelivered | Permanently malformed payload or unrecoverable business error |
| RENEW | Work is still in progress; extend the acquisition lock | Job takes longer than lock duration |

REJECT does not automatically send the record to a Dead Letter Topic. If you want to store failed records for investigation, the application must publish the record to a DLT/quarantine topic before sending REJECT. If publishing to the DLT succeeds but the acknowledgement fails, the record may be redelivered and the DLT may receive duplicates; use a stable `eventId` so the DLT consumer is idempotent.

When RELEASE or a lock timeout causes a record to be redelivered, the delivery count increases. When the delivery count hits the limit, the record is archived. If you need to retain poison message payloads, proactively route them to a DLT before the record reaches the limit or when the application detects a permanent error.

## 7. Ordering and Consequences of Per-Record Work Distribution

Share Groups prioritize flexible work distribution over processing order. Within a single poll batch, records for a partition are returned in ascending offset order; however, across batches there is no guarantee of completion order. Redelivery makes ordering even more prone to change.

For example, suppose a partition has records at offsets 100 through 109:

1. Worker A receives 100–109 and then crashes.
2. Worker B receives 110–119 and processes them successfully.
3. Worker A's lock expires; 100–109 return to Available.
4. Worker C receives 100–109 again with an incremented delivery count.
5. The system has completed 110–119 before completing 100–109.

Therefore, Share Groups are not suitable if the business logic requires all events for an order/account to be applied in exact order. If ordering is a strict requirement, use a consumer group with an appropriate key/partition or design per-aggregate serialization at the business layer.

If ordering is not critical overall but you want to avoid applying an older event over newer state, include a sequence/version in the payload and check it before updating the database. Use an idempotency key to avoid applying side effects twice.

## 8. When Should You Use a Share Group?

A Share Group is suitable when each record represents a relatively independent task:

- Thumbnail generation, image resizing, OCR, or file parsing.
- Sending emails, SMS, or push notifications.
- Invoking webhooks or syncing data to external APIs.
- Running enrichment, validation, or classification tasks per event.
- Work queues where the number of workers scales with load and per-partition ordering is not needed.

Do not choose a Share Group solely because you want more consumers. Consider the following:

| Business requirement | Choice |
|---|---|
| Need to process all events in order within a partition | Consumer group |
| Each record is independent, multiple workers pull work together | Share group |
| Need to broadcast all events to multiple applications | Multiple independent groups |
| Need to process events by key/aggregate and preserve sequence | Consumer group with an appropriate partition key |
| Have poison records and need per-record retry/reject | Share group or consumer group with error handling, depending on ordering requirements |

A Share Group still relies on topic partitions to store and distribute data. Having multiple members share a partition does not eliminate the need to choose an appropriate partition count for throughput, broker load, keying, and replication.

## 9. Kafka Versions and Java Dependencies

Share Groups rolled out along the following roadmap:

| Kafka version | Status |
|---|---|
| 4.0 | Early access, for evaluation/experimentation only |
| 4.1 | Preview, not recommended for production |
| 4.2 and later | KIP-932 production-ready |

Add Kafka client 4.2.2 in Maven:

~~~xml
<dependency>
    <groupId>org.apache.kafka</groupId>
    <artifactId>kafka-clients</artifactId>
    <version>4.2.2</version>
</dependency>
~~~

The lab examples use Java records, so JDK 17 or higher should be used. Both client and broker must use versions supporting the Share Consumer API; if the client invokes an API the broker does not yet support, an `UnsupportedVersionException` may be thrown. Check the compatibility matrix and release notes before upgrading.

The Share Consumer API has its own `ShareConsumer` interface and `KafkaShareConsumer` implementation. Do not simply replace `KafkaConsumer` with `KafkaShareConsumer` while keeping all old offset-commit logic; the progress and acknowledgement models are different.

## 10. Broker Configuration and the Internal State Topic

Share Groups use the internal topic `__share_group_state` to store share-partition state. Kafka automatically creates this topic when the cluster begins using Share Groups.

Kafka 4.2 has the following defaults:

~~~properties
share.coordinator.state.topic.replication.factor=3
share.coordinator.state.topic.min.isr=2
share.coordinator.state.topic.num.partitions=50
~~~

For clusters with fewer than three brokers, you must set an appropriate replication factor and min ISR before starting to use Share Groups, for example for a single-broker lab:

~~~properties
share.coordinator.state.topic.replication.factor=1
share.coordinator.state.topic.min.isr=1
~~~

This configuration is specifically for a single-broker lab. Production environments should maintain a replication factor and min ISR suited for durability; do not lower these settings merely to avoid errors creating the internal topic. The partition count of `__share_group_state` should not be changed after deployment.

Several other broker settings can be tuned according to workload:

~~~properties
group.share.record.lock.duration.ms=30000
group.share.delivery.count.limit=5
group.share.partition.max.record.locks=2000
group.share.max.size=200
~~~

These values are Kafka 4.2 defaults, not optimal settings for every system. Adjustments to lock duration, delivery limit, or record lock counts should be based on processing latency, concurrency, and coordinator load.

## 11. Configuring Java KafkaShareConsumer

A share consumer requires bootstrap servers, `group.id`, deserializers, and an acknowledgement mode. Example using explicit acknowledgement so the application decides the outcome for each record:

~~~java
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.KafkaShareConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

import java.util.Properties;

Properties properties = new Properties();
properties.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
properties.put(ConsumerConfig.GROUP_ID_CONFIG, "image-workers");
properties.put(ConsumerConfig.CLIENT_ID_CONFIG, "image-worker-01");
properties.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
properties.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
properties.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, "10");
properties.put("share.acknowledgement.mode", "explicit");
properties.put("share.acquire.mode", "record_limit");

KafkaShareConsumer<String, String> consumer =
        new KafkaShareConsumer<>(properties);
~~~

`share.acknowledgement.mode` has two options:

- `implicit`: the next poll automatically acknowledges the records returned by the previous poll; `commitSync`/`commitAsync` also commit pending acknowledgements.
- `explicit`: the application must acknowledge each record before the next poll; calling `poll` while unacknowledged records remain throws `IllegalStateException`.

For applications that classify errors per record, `explicit` is usually easier to control. Do not use `enable.auto.commit` or `auto.commit.interval.ms` as in traditional consumer groups; Share Groups do not support auto-commit offsets.

`share.acquire.mode` has two options:

- `batch_optimized` (default): optimizes along batch boundaries; the number of returned records may exceed `max.poll.records`, and the client may prefetch.
- `record_limit`: each poll returns at most `max.poll.records` and does not prefetch; better suited when processing times are long or when strict control over the number of acquired records is needed.

## 12. Example of Per-Record Processing with Explicit Acknowledgement

The following example simulates an image job processing worker. Temporary errors trigger RELEASE for retry; permanent data errors write to the DLT and then REJECT; successful processing triggers ACCEPT.

~~~java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaShareConsumer;
import org.apache.kafka.clients.consumer.AcknowledgeType;
import org.apache.kafka.common.errors.WakeupException;

import java.time.Duration;
import java.util.List;
import java.util.Properties;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ImageShareWorker {
    private final AtomicBoolean closed = new AtomicBoolean(false);
    private final KafkaShareConsumer<String, String> consumer;

    public ImageShareWorker(Properties properties) {
        this.consumer = new KafkaShareConsumer<>(properties);
    }

    public void run() {
        try {
            consumer.subscribe(List.of("image.jobs"));

            while (!closed.get()) {
                ConsumerRecords<String, String> records =
                        consumer.poll(Duration.ofSeconds(1));

                for (ConsumerRecord<String, String> record : records) {
                    try {
                        processImageJob(record.value());
                        consumer.acknowledge(record, AcknowledgeType.ACCEPT);
                    } catch (TemporaryDependencyException exception) {
                        logRetry(record, exception);
                        consumer.acknowledge(record, AcknowledgeType.RELEASE);
                    } catch (InvalidJobException exception) {
                        try {
                            publishToDlt(record, exception);
                            consumer.acknowledge(record, AcknowledgeType.REJECT);
                        } catch (Exception dltFailure) {
                            logDltFailure(record, dltFailure);
                            consumer.acknowledge(record, AcknowledgeType.RELEASE);
                        }
                    }
                }

                var commitErrors = consumer.commitSync();
                commitErrors.forEach((partition, error) -> {
                    if (error.isPresent()) {
                        System.err.printf(
                                "ack commit failed for %s: %s%n",
                                partition, error.get().getMessage());
                    }
                });
            }
        } catch (WakeupException exception) {
            if (!closed.get()) {
                throw exception;
            }
        } finally {
            consumer.close(Duration.ofSeconds(10));
        }
    }

    public void shutdown() {
        closed.set(true);
        consumer.wakeup();
    }

    private void processImageJob(String payload) {
        // Validate and process one image job.
    }

    private void publishToDlt(
            ConsumerRecord<String, String> record,
            Exception exception) {
        // Publish original key/value plus source metadata and error details.
        // Wait for producer send result before returning.
    }

    private void logRetry(
            ConsumerRecord<String, String> record,
            Exception exception) {
        // Record event ID, topic, partition, offset and delivery count.
    }

    private void logDltFailure(
            ConsumerRecord<String, String> record,
            Exception exception) {
        // Alert; the record is released for another attempt.
    }

    private static final class TemporaryDependencyException extends RuntimeException {
    }

    private static final class InvalidJobException extends RuntimeException {
    }
}
~~~

In explicit mode, `acknowledge()` updates the consumer's local state; `commitSync()` actually sends the acknowledgement state to Kafka. The return value of `commitSync` is a map of results per topic-partition. If a partition has a commit error, the corresponding records may be redelivered; the application must log/alert on errors and keep business processing idempotent.

This is an illustrative processing skeleton; the application must supply implementations for image processing, the DLT producer, and logging. Every record received in explicit mode must have an acknowledgement type before the next poll. If sending to the DLT fails, RELEASE for retry instead of REJECT, which would forfeit redelivery.

In practice, publishing to the DLT and calling REJECT do not form an atomic transaction between the producer and share acknowledgement. If the DLT publish succeeds but the acknowledgement commit fails, the record can be redelivered and the DLT may receive a duplicate. The DLT consumer should deduplicate using `eventId` or a source key composed of topic, partition, and offset.

## 13. Implicit Acknowledgement and Error Handling Risks

Implicit mode reduces API calls:

~~~java
while (true) {
    ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofSeconds(1));
    for (ConsumerRecord<String, String> record : records) {
        process(record);
    }
    // Next poll implicitly acknowledges the previous batch.
}
~~~

In implicit mode, the next poll marks the records from the previous poll as successfully processed and sends acknowledgements asynchronously. Therefore, if `process(record)` catches an exception and the application continues polling, the failed record may be implicitly acknowledged as successful.

Only use implicit mode when the application can process the entire batch successfully or has explicit failure handling before the next poll. If you need per-record ACCEPT/RELEASE/REJECT decisions, use explicit mode.

## 14. Lock Timeout and RENEW for Long-Running Jobs

The default acquisition lock is 30 seconds in Kafka 4.2. If a job may take longer, there are two options:

1. Administrators can adjust the dynamic group config `share.record.lock.duration.ms` within broker-allowed bounds if processing time is relatively stable.
2. Use explicit acknowledgement and send RENEW periodically while the work is still running.

RENEW extends the lock so the record is not handed to another worker while the current worker is still processing it. The consumer must continue calling `poll` periodically and acknowledge RENEW for the in-progress record. Once processing finishes, send ACCEPT; on temporary failure, send RELEASE; when unprocessable, send REJECT.

Do not hold locks longer than necessary. If a worker hangs and keeps renewing without making progress, it can stall delivery progress. Combine business timeouts, heartbeat/poll intervals, and monitoring of actual processing duration.

`KafkaShareConsumer` is not thread-safe. Each instance should be owned by a single thread; do not call `poll`, `acknowledge`, `commit`, or `close` concurrently from multiple threads. `wakeup()` is the exception and can be called from another thread to interrupt `poll` during shutdown. The consumer must call `poll` regularly to maintain liveness; if `max.poll.interval.ms` is exceeded, the client may proactively leave the share group. For long-running work, design a clear poll/renew mechanism instead of blocking the consumer thread indefinitely.

## 15. Delivery Count and Poison Messages

Kafka Share Groups increment the delivery count each time a record is acquired. By default, Kafka 4.2 allows up to 5 delivery attempts. When a record hits the delivery count limit and that delivery attempt fails or the lock expires, the record transitions to Archived and is not redelivered.

You can inspect a record's delivery count via `ConsumerRecord.deliveryCount()`:

~~~java
short attempts = record.deliveryCount().orElse((short) -1);
System.out.printf(
        "topic=%s partition=%d offset=%d deliveryCount=%d%n",
        record.topic(), record.partition(), record.offset(), attempts);
~~~

The delivery count may not be strictly exact because delivery state is not updated with exactly-once guarantees. Use it to identify records showing signs of looping, not as an audit log.

Important point: automatic archiving does not mean automatic DLT routing. If you need to preserve poison messages:

1. Inspect the error and confirm it cannot be retried.
2. Publish the payload, key, `eventId`, source topic/partition/offset, and exception to the DLT.
3. Wait for producer confirmation of successful delivery.
4. Acknowledge REJECT so the share group does not redeliver the record.
5. If DLT publishing fails, RELEASE so the record has another chance to be processed.

When the delivery count is approaching the limit, you can proactively route to the DLT before the broker archives it automatically. However, because the delivery count is not a strictly exact counter, the DLT pipeline must still be idempotent.

## 16. Share-Partition Start Offset and Lag

A Share Group does not use committed offsets like a traditional consumer group. It manages:

- SPSO (Share-Partition Start Offset): the first offset for which the share group still needs to track delivery state.
- SPEO (Share-Partition End Offset): the trailing boundary of the record range that the share group has brought under management.
- State and delivery count of each record within the tracked range.

When a record is acknowledged and SPSO advances past that record, the record transitions logically to Archived. An archived record is no longer eligible for delivery to share consumers, though the underlying record remains in the Kafka log until handled by retention/compaction.

The share group describe command displays `START-OFFSET` and `LAG`. `START-OFFSET` is the earliest offset of records currently being evaluated for delivery; some subsequent records may have already finished processing. Therefore, share-group lag should not be interpreted simply as subtracting committed offset from LEO as with a consumer group.

## 17. Managing Share Groups via CLI

List all group types:

~~~bash
kafka-groups.sh --bootstrap-server localhost:9092 --list
~~~

List share groups:

~~~bash
kafka-share-groups.sh --bootstrap-server localhost:9092 --list
~~~

View start offset and lag:

~~~bash
kafka-share-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group image-workers
~~~

View members and partition assignments:

~~~bash
kafka-share-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group image-workers \
  --members
~~~

View group state:

~~~bash
kafka-share-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group image-workers \
  --state
~~~

Reset the share-group start offset to earliest:

~~~bash
kafka-share-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets \
  --group image-workers \
  --topic image.jobs \
  --to-earliest \
  --dry-run
~~~

After verifying the dry-run output, execute with `--execute`. Resetting share-group offsets can only be performed when the group has no active members; this operation discards current in-flight state and delivery counts. Only reset once you clearly understand the impact of replaying or skipping jobs.

Delete a share group:

~~~bash
kafka-share-groups.sh \
  --bootstrap-server localhost:9092 \
  --delete \
  --group image-workers
~~~

Only a group with no active members can be deleted. Reset and delete commands are administrative operations affecting pending work; do not run them on production groups without a plan.

## 18. ACLs and Security

Share Groups use the `GROUP` resource type just like consumer groups:

- `DESCRIBE` on `GROUP` to read share group information.
- `READ` on `GROUP` to perform consumption/acknowledgement operations.
- `READ`/`DESCRIBE` on the corresponding `TOPIC` to read records and metadata.
- The application principal needs appropriate permissions on the DLT topic if publishing failed records.

When the Admin client describes a share group, it requires `DESCRIBE` on the topics used by that group. Internal RPCs between brokers and the share coordinator are authorized under cluster action; these are internal broker permissions, not permissions that client applications need to grant themselves.

With `SASL_SSL`, configure `security.protocol`, `sasl.mechanism`, JAAS, and truststore according to the cluster. Secrets must be retrieved from a secret manager or environment, never written into source code or logs. The DLT requires retention policies, ACLs, and sensitive-payload controls just like the main topic.

## 19. Client and Broker Configuration Limits

Some traditional consumer settings do not apply to share consumers:

| Configuration | With Share Groups |
|---|---|
| enable.auto.commit / auto.commit.interval.ms | Auto-commit offsets are not supported |
| group.instance.id | Static membership in the traditional consumer group style is not supported |
| partition.assignment.strategy | Client-side partition assignors are not used; assignment is coordinated by the broker |
| auto.offset.reset | Use the group config `share.auto.offset.reset` |
| isolation.level | Use the group config `share.isolation.level` |
| share.acknowledgement.mode | Choose `implicit` or `explicit` |
| share.acquire.mode | Choose `batch_optimized` or `record_limit` |
| max.poll.records | Limits each poll when using `record_limit`; `batch_optimized` may return more |

`share.auto.offset.reset` defaults to `latest`; `share.isolation.level` defaults to `read_uncommitted`. Group configs such as `share.auto.offset.reset`, `share.isolation.level`, and `share.record.lock.duration.ms` are group-scoped. Members in the same group should not independently choose different policies because they share delivery state.

## 20. Monitoring and Operations

Monitor at the group, record, and coordinator levels:

| Metric to monitor | Why it matters |
|---|---|
| Active member count | Verify the worker pool has enough members |
| Share group state | Detect unstable groups or coordinator issues |
| Start offset and lag | Observe backlog per share-partition |
| Acquired record count | Know how much work currently holds locks |
| ACCEPT/RELEASE/REJECT | Distinguish successes, retries, and poison messages |
| Delivery count distribution | Detect records being redelivered repeatedly |
| Lock timeouts | Find dead workers, overly slow processing, or too-short lock durations |
| DLT publish and DLT backlog | Track quarantined jobs |
| Share coordinator state-topic health | Ensure delivery state is persisted durably |
| Poll interval and processing latency | Detect slow workers or workers failing to call poll in time |

Log `eventId`, topic, partition, offset, `deliveryCount`, worker ID, acknowledgement type, and processing duration. Use `eventId` to correlate traces across producer, worker, DLT, and destination systems.

## 21. Lab: Distributing Work Across Multiple Workers on One Partition

Objective: demonstrate that multiple share consumers in the same group can concurrently process records from a single partition, with each record acknowledged individually.

### Step 1: Create the lab topic

~~~bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic image.jobs \
  --partitions 1 \
  --replication-factor 1
~~~

For a single-broker lab, configure the share coordinator state topic replication factor and min ISR to 1 before using a share group. In production, use a replication factor appropriate for the cluster.

### Step 2: Start three workers

Launch three workers with the same `group.id` of `image-workers`, but different `client.id` values. Each worker subscribes to `image.jobs`. By default, a share group initializes its start offset at `latest`; therefore, have the workers join the group before sending the lab records, or configure `share.auto.offset.reset=earliest` on the group beforehand.

### Step 3: Send jobs

Send at least 20 JSON records, each containing `eventId` and `imageUrl`. Use a single partition to clearly observe the workers sharing one partition.

~~~json
{"eventId":"img-001","imageUrl":"https://example.test/001.jpg"}
{"eventId":"img-002","imageUrl":"https://example.test/002.jpg"}
{"eventId":"img-003","imageUrl":"https://example.test/003.jpg"}
~~~

These URLs are sample data only; the lab worker can simulate processing based on `eventId`. Ensure each instance has its own `KafkaShareConsumer` and never share consumer objects across threads.

### Step 4: Process and acknowledge

Set `share.acknowledgement.mode=explicit` and `share.acquire.mode=record_limit`. When `poll` receives records:

- Success: ACCEPT.
- Temporary error: RELEASE.
- Permanently invalid payload: publish to DLT, then REJECT.
- Long job: RENEW periodically, then ACCEPT/RELEASE.

Observe the logs to verify that workers receive records from the same partition, with offsets interleaved across workers.

### Step 5: Test worker crash

Have one worker receive records and then terminate its process before acknowledging. After the acquisition lock expires, confirm the records can be redelivered to a surviving worker with an incremented delivery count.

### Step 6: Test poison message

Send a record with an invalid schema or bad data. Try calling RELEASE until it reaches the delivery count limit and observe that the record is no longer delivered. Then rerun with logic that proactively publishes to the DLT and sends REJECT to verify the application controls quarantine.

### Step 7: Compare with a consumer group

Run the same topic again using a traditional consumer group with three partitions and three consumers. Compare exclusive partition assignment against multiple share consumers sharing a single partition; record ordering, retry behavior, and the number of workers actually doing work.

## 22. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| KafkaShareConsumer receives UnsupportedVersionException | Broker does not yet support the corresponding API/version | Upgrade broker to a version supporting Share Groups and check feature version |
| Failed to create __share_group_state | Cluster has fewer brokers than the required replication factor | Set appropriate state topic replication factor/min ISR before first use |
| Poll returns no records | Group is at `latest`, topic has no new records, or records are acquired | Check `share.auto.offset.reset`, active locks, and group state |
| Records are redelivered | Worker crashed, RELEASE was sent, or acquisition lock expired | Check processing latency, exceptions, and lock duration |
| Record disappears from subsequent deliveries | REJECT was sent or delivery count limit was reached | Check `deliveryCount` and DLT flow |
| Subsequent poll throws IllegalStateException | Explicit mode still has unacknowledged records | Acknowledge every record in the batch before the next poll |
| Workers process out of order | Share Groups do not guarantee ordering across batches | Use a consumer group if strict ordering is needed, or add a sequence guard |
| DLT has duplicates | DLT publish succeeded but ack commit failed | Deduplicate using `eventId` or source topic/partition/offset |
| Group has no members | Workers are not running, not polling, or have connection errors | Check client logs, heartbeat, session timeout, and network |
| Lag looks different from consumer group lag | Share Groups use per-record state and start offset | Use `kafka-share-groups.sh --describe` and interpret START-OFFSET/LAG properly |

## 23. Completion Criteria

- Explain why Share Groups are needed alongside consumer groups.
- Distinguish exclusive partition assignment from partition sharing.
- Describe Available, Acquired, Acknowledged, and Archived.
- Configure `KafkaShareConsumer` and `group.id`.
- Distinguish implicit and explicit acknowledgement.
- Use ACCEPT, RELEASE, REJECT, and RENEW properly.
- Explain acquisition locks, delivery count limits, and poison messages.
- Handle DLT idempotency when publishing and acknowledging are not atomic.
- Recognize ordering limitations and select the appropriate group model.
- Administer groups using `kafka-share-groups.sh` and understand start offset/lag.
- Configure internal state topic replication appropriate for the cluster.

## 24. Key Takeaways

| Concept | Role |
|---|---|
| Share Group | Group of workers sharing record consumption |
| KafkaShareConsumer | Java client for the Share Consumer API |
| Share-partition | Shared reading state of a topic-partition within a share group |
| Acquisition lock | Time-bounded delivery lock on a record |
| ACCEPT | Confirm successful processing |
| RELEASE | Return a record to be eligible for delivery again |
| REJECT | Reject a record, do not redeliver |
| RENEW | Extend the lock while work is still running |
| Delivery count | Number of times a record has been acquired, used to guard against poison messages |
| SPSO | Share-partition start offset |
| __share_group_state | Internal topic storing share-partition state |
| kafka-share-groups.sh | Share group administration tool |

Share Groups add a queue model to Kafka through partition sharing and per-record acknowledgements. This model allows scaling workers independently of partition count, at the cost of not preserving processing order like traditional consumer groups. Choose the right workload, set appropriate locks and delivery limits, use explicit acknowledgement when error classification is needed, and build DLT/idempotency mechanisms to handle poison messages safely.

## 25. References

- Apache Kafka 4.2 – [Share Consumer API](https://kafka.apache.org/42/apis/)
- Apache Kafka 4.2 – [KafkaShareConsumer Javadoc](https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/KafkaShareConsumer.html)
- Apache Kafka 4.2 – [AcknowledgeType Javadoc](https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/AcknowledgeType.html)
- Apache Kafka 4.2 – [Consumer Configs](https://kafka.apache.org/42/configuration/consumer-configs/)
- Apache Kafka 4.2 – [Group Configs](https://kafka.apache.org/42/configuration/group-configs/)
- Apache Kafka 4.2 – [Basic Kafka Operations: Managing Share Groups](https://kafka.apache.org/42/operations/basic-kafka-operations/)
- Apache Kafka – [KIP-932: Queues for Kafka](https://cwiki.apache.org/confluence/display/KAFKA/KIP-932%3A+Queues+for+Kafka)
