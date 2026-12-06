# Monitoring, Administering, and Testing Share Groups

## Lesson Objectives

Kafka Share Groups allow a group of consumers to share the work of reading records. Unlike traditional consumer groups, where each partition is assigned to one consumer member at a time, multiple share consumers in the same share group can read from the same partition concurrently. The broker uses per-record acquisition locks so a record being processed is not simultaneously handed to another consumer while the lock remains valid.

This model suits workloads that need per-record work distribution, parallel record processing within the same partition, and more flexible processing order. It requires different monitoring, processing confirmation, retry, and administration approaches compared to the committed offsets of ordinary consumer groups.

This lesson covers monitoring share group members, states, and progress; administering via the Kafka CLI; configuring acquisition locks, delivery limits, and dead-letter queues; writing consumers with `KafkaShareConsumer`; and testing contention, redelivery, timeouts, and processing failures.

After this lesson, you will be able to:

- Distinguish share groups from consumer groups.
- Explain record acquisition locks and the `ACCEPT`, `RELEASE`, `REJECT`, `RENEW` lifecycle.
- Choose between implicit and explicit acknowledgement appropriately.
- Understand delivery counts, lock durations, polling, and liveness.
- Monitor share groups using the CLI, metrics, and broker state.
- Safely reset share group offsets, delete topic offsets, and delete groups.
- Configure retries and dead-letter queues per supported feature level.
- Write Java consumers with `KafkaShareConsumer`.
- Test multiple consumers sharing the same partition and redelivery scenarios.
- Recognize limitations regarding ordering, idempotency, transactional records, and version compatibility.

## 1. What Problem Do Share Groups Solve?

With traditional consumer groups, Kafka distributes partitions among members. If a topic has four partitions and the group has eight consumers, at most four consumers can be assigned partitions; the remaining consumers have no partitions to read. A single partition cannot be shared by two members of the same group simultaneously.

Share groups change the unit of work distribution from partition to record. Multiple consumers in the same group can concurrently receive records from one partition, provided each record is not already acquired by another consumer.

~~~mermaid
flowchart TB
    subgraph CG["Traditional consumer group"]
        T1["orders-0"] --> C1["Consumer A"]
        T2["orders-1"] --> C2["Consumer B"]
        T3["orders-2"] --> C2
    end
    subgraph SG["Share group"]
        P["orders-0"] --> R1["Consumer A"]
        P --> R2["Consumer B"]
        P --> R3["Consumer C"]
        R1 -. "Record 0, 3" .-> P
        R2 -. "Record 1" .-> P
        R3 -. "Record 2, 4" .-> P
    end
~~~

In a share group, consumers act as a pool working together on the subscribed topic set. A record is handed to only one consumer at a time while its acquisition lock remains active. When a record is `ACCEPTED`, `RELEASED`, `REJECTED`, or its lock expires, the broker updates state and decides whether the record can be redelivered.

### 1.1. Comparing Consumer Groups and Share Groups

| Criterion | Consumer group | Share group |
|---|---|---|
| Distribution unit | Partition | Record |
| How many members in the same group can a partition serve? | One member at a time | Multiple members can share concurrently |
| Mechanism holding processing rights | Partition assignment | Time-bounded record acquisition lock |
| Processing confirmation | Commit offset | Acknowledge each record's state |
| Retrying a single record | Usually relies on offsets, seek, or retry topics | `RELEASE` or let the lock expire |
| Discarding permanently failing records | DLQ/retry framework or skip by offset | `REJECT`; native share-group DLQ can be configured |
| Ordering | Read order within the partition; easier to preserve processing order when sequential | Completion order across multiple consumers on the same partition is not guaranteed |
| Best suited for | Event processing requiring partition ownership and ordering | Work queues, task processing, and record-level parallelism |

Share groups and consumer groups can read the same topic independently. They do not share consumption state with each other.

### 1.2. A Share Group Is Not a Separate Queue

Records remain stored in the Kafka topic and keep their original partitions and offsets. The share group stores separate delivery/acquisition state for the group rather than creating a new physical queue.

A single topic can be read independently by multiple share groups. Each group maintains its own processing state; `ACCEPT` in group A does not cause group B to skip that record.

## 2. Versions and Feature Levels

Share Groups are a feature evolved across multiple Kafka versions. The Kafka 4.0 Java API marked the share consumer as an evolving/early-access API. Kafka 4.1 released share groups in preview, disabled by default. Kafka 4.4 documentation describes `KafkaShareConsumer` as a public API and provides share group administration tools, metrics, and DLQs.

Do not rely solely on the client JAR version to conclude the cluster supports all APIs. A client can connect to a broker supporting share groups yet receive `UnsupportedVersionException` if invoking an API unsupported by the broker's version or feature level.

Check cluster feature levels:

~~~bash
kafka-features.sh --bootstrap-server localhost:9092 describe
~~~

Locate the `share.version` feature in the output. The required feature level depends on the functionality you want to use; for example, native share-group DLQs in Kafka 4.4 documentation require `share.version` at least 2.

Before enabling or upgrading a feature level:

- Verify current broker versions and feature levels.
- Read the release notes and upgrade guide for the exact Kafka version.
- Confirm all brokers/controllers are compatible.
- Plan rollback/upgrades per cluster administration procedures.
- Test in staging with the exact client version to be deployed.

Do not run feature-level upgrade commands in production just to test a lesson example.

## 3. Record Acquisition Locks and Delivery Lifecycle

When a share consumer calls `poll`, the broker returns records matching its subscription. Each record is acquired for one consumer with a time-bounded lock. While the lock remains valid, that record is not delivered to another consumer in the same share group.

~~~mermaid
stateDiagram-v2
    [*] --> Available
    Available --> Acquired: Consumer poll
    Acquired --> Accepted: ACCEPT
    Acquired --> Available: RELEASE
    Acquired --> Rejected: REJECT
    Acquired --> Acquired: RENEW
    Acquired --> Available: Lock expires
    Accepted --> [*]
    Rejected --> [*]
~~~

States:

- **Available**: the record can be delivered to a share consumer.
- **Acquired**: a consumer currently holds the lock to process the record.
- **Accepted**: the consumer confirmed successful processing.
- **Released**: the consumer returned the record so the group can try redelivering it.
- **Rejected**: the consumer confirmed the record cannot be processed and needs no redelivery.
- **Renewed**: the consumer extended the lock while still processing the record.

### 3.1. Lock Duration

In Kafka 4.4 configuration, the default acquisition lock duration is 30 seconds. Groups can configure `share.record.lock.duration.ms` within broker-allowed bounds.

If the consumer fails to acknowledge a record, the lock expires automatically and the record can be redelivered. This lets the system keep making progress if a process crashes or stops processing the record.

A lock timeout does not prove the old consumer has stopped. If the old consumer is still running but processing too slowly, another consumer may receive the record again after the lock expires. Two executions can overlap, so side effects must be idempotent.

### 3.2. Limit on Acquired Records

The broker limits how many records can be acquired per topic-partition in a share group. Kafka 4.4 documentation lists broker config `group.share.partition.max.record.locks`, defaulting to 2000 in published configurations.

When the limit is reached, fetches may temporarily stop returning records from that partition until the acquired record count drops. This protects the coordinator and bounds pending unconfirmed work.

### 3.3. Delivery Count

The share group tracks how many times a record is delivered. Kafka 4.4 has broker config `group.share.delivery.count.limit`, defaulting to 5 attempts; the maximum selectable by group configs also depends on `group.share.max.delivery.count.limit`.

As a record is repeatedly redelivered, its delivery count increases. Monitor records with high delivery counts to spot poison messages or failing consumers. Do not assume a record can be retried infinitely.

## 4. Acknowledgements: ACCEPT, RELEASE, REJECT, and RENEW

Share consumers use per-record acknowledgements:

| Acknowledge type | Meaning | When to use |
|---|---|---|
| `ACCEPT` | Confirms processing succeeded | Business operation completed |
| `RELEASE` | Releases record for possible redelivery | Temporary error, failing dependency |
| `REJECT` | Rejects record, requests no redelivery | Permanently invalid payload or contract violation |
| `RENEW` | Extends the acquisition lock | Processing takes longer than lock duration |

Error classification is a business decision. Do not `REJECT` every exception; database timeouts or temporarily unavailable services typically require `RELEASE` to retry. Records with invalid schemas or permanent rule violations may require `REJECT` and DLQ/audit handling.

### 4.1. Implicit Acknowledgement

`share.acknowledgement.mode` defaults to `implicit`. In this mode, the consumer does not call `acknowledge()`:

- Calling the next `poll()` implicitly acknowledges records returned by the previous poll and sends state to Kafka asynchronously.
- Calling `commitSync()` or `commitAsync()` implicitly confirms returned records as successful.
- Calling `close()` attempts to release acquired records that have not yet been confirmed.

Implicit mode fits simple processing where the entire batch is considered successful once the processing loop finishes. If one record fails yet the consumer polls again, implicit acknowledgement can mistakenly confirm that failed record.

### 4.2. Explicit Acknowledgement

Set:

~~~properties
share.acknowledgement.mode=explicit
~~~

In this mode, the application must acknowledge every returned record before the next poll. If unacknowledged records remain, the next poll can throw `IllegalStateException`.

`acknowledge(record, type)` only updates acknowledgement state locally in the consumer. State is sent to Kafka when calling `commitSync()`, `commitAsync()`, or on the next `poll()` after all records have been acknowledged.

Kafka applies acknowledgements for records in a batch atomically per topic-partition. Therefore, when handling errors in a batch, clearly determine each record's state before committing; do not treat each `acknowledge` call as an independent request immediately persisted by the broker.

For business processing that can fail on individual records, explicit mode is usually easier to control.

### 4.3. Explicit Acknowledgement Example

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.AcknowledgeType;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaShareConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

public class ImageShareWorker {

    public static void main(String[] args) {
        Properties props = new Properties();
        props.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        props.put(ConsumerConfig.GROUP_ID_CONFIG, "image-resize-workers");
        props.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        props.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        props.put("share.acknowledgement.mode", "explicit");
        props.put("share.acquire.mode", "record_limit");
        props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 50);
        props.put(ConsumerConfig.CLIENT_ID_CONFIG, "image-worker-1");

        try (KafkaShareConsumer<String, String> consumer =
                 new KafkaShareConsumer<>(props)) {

            consumer.subscribe(List.of("images"));

            while (!Thread.currentThread().isInterrupted()) {
                ConsumerRecords<String, String> records =
                    consumer.poll(Duration.ofMillis(1000));

                for (ConsumerRecord<String, String> record : records) {
                    try {
                        resizeImage(record.value());
                        consumer.acknowledge(
                            record,
                            AcknowledgeType.ACCEPT
                        );
                    } catch (TemporaryProcessingException ex) {
                        consumer.acknowledge(
                            record,
                            AcknowledgeType.RELEASE
                        );
                    } catch (InvalidImageException ex) {
                        consumer.acknowledge(
                            record,
                            AcknowledgeType.REJECT
                        );
                    } catch (Exception ex) {
                        System.err.printf(
                            "Unexpected processing error topic=%s partition=%d offset=%d: %s%n",
                            record.topic(),
                            record.partition(),
                            record.offset(),
                            ex.getMessage()
                        );
                        consumer.acknowledge(
                            record,
                            AcknowledgeType.RELEASE
                        );
                    }
                }

                consumer.commitSync();
            }
        }
    }

    private static void resizeImage(String payload) {
        // Invoke application image processing.
    }
}
~~~

`TransientProcessingException` and `InvalidImageException` are illustrative application exceptions. In practice, classify errors clearly; unexpected exceptions should not automatically `REJECT` if they might be temporary infrastructure failures.

### 4.4. Why Is commitSync Still Necessary?

In explicit mode, calling `acknowledge` does not mean the broker has persisted the state. If the application terminates before committing acknowledgements, the broker may redeliver the records when locks expire or another consumer takes over.

Committing acknowledgements after processing lets the broker update delivery state. If committing fails, the application needs logs, metrics, and appropriate retry handling; never treat a business operation as confirmed in Kafka without commit confirmation.

When closing a consumer in explicit mode, the client attempts to commit pending acknowledgements and releases unacknowledged records. Therefore, shutdown needs adequate time to close the consumer; if the process is killed abruptly, locks expire according to broker policy.

### 4.5. RENEW for Long Processing

If processing time may exceed `share.record.lock.duration.ms`, explicit acknowledgement supports `AcknowledgeType.RENEW`.

The consumer must continue calling `poll()` to maintain membership and send `RENEW` in the loop while the record is still incomplete. Successfully renewed records may reappear in the next poll results. `RENEW` is not a substitute for managing unbounded timeouts; it lengthens how long records are held and can affect delivery progress for other records.

Only use `RENEW` for tasks genuinely needing long durations. If processing can be split, consider breaking it into smaller steps to avoid holding records too long.

## 5. Polling, Batching, and Liveness

Share consumers must continue calling `poll()` to maintain membership and receive records. A consumer failing to poll longer than `max.poll.interval.ms` may leave the share group. Session timeouts and heartbeats detect inactive consumers.

The consumer automatically joins the group on the first `poll` after `subscribe`. The coordinator triggers a rebalance when members join/leave the group, a member is detected as failed, topic partition counts change, or topics are created/deleted. When a member fails, partitions are redistributed to surviving members; unconfirmed records can be redelivered once acquisition locks end.

Two important configurations:

| Config | Role |
|---|---|
| `share.acknowledgement.mode` | Selects `implicit` or `explicit` ack |
| `share.acquire.mode` | Selects whether the broker acquires records by batch or capped by record count |

`share.acquire.mode` has two values:

- `batch_optimized` (default): optimizes along batch boundaries; returned records can exceed `max.poll.records`, and the client can prefetch.
- `record_limit`: records per poll never exceed `max.poll.records`, no prefetch; suitable when tighter control over record count and acquisition lock start timing is needed.

When processing latency fluctuates, `record_limit` makes the number of held records and per-batch processing time more predictable, at the cost of potentially lower throughput.

### 5.1. Decoupling Polling from Business Processing

Do not block the consumer thread so long that the poll interval exceeds its limit. If offloading records to an executor:

- Must acknowledge each record after the worker finishes.
- Keep polling for heartbeat/liveness.
- Use `RENEW` if locks need extension and the API/version supports it.
- Bound the queue so you do not acquire more records than processing capacity.
- Ensure shutdown waits for running work or lets locks expire cleanly.
- Use idempotency because records can be redelivered after timeouts.

Never acknowledge `ACCEPT` immediately upon submitting a task to an executor. That confirms success before business work actually completes.

### 5.2. Thread Safety

`KafkaShareConsumer` is not thread-safe. Only one thread should invoke consumer APIs such as `poll`, `acknowledge`, `commit`, and `subscribe`. To request shutdown from another thread, `wakeup()` can interrupt a waiting call; do not share a consumer across multiple worker threads invoking its APIs concurrently.

## 6. Ordering and Concurrency

Share groups prioritize per-record work distribution, and therefore do not preserve the same level of ordering as consumer groups processing sequentially per partition.

Kafka returns records within a single `ConsumerRecords` for a topic-partition in ascending offset order. However, two different share consumers can receive records from that partition and process them concurrently. A higher-offset record can finish before a lower-offset record.

Example:

~~~text
Partition 0:
offset 10 -> Consumer A -> takes 8 seconds
offset 11 -> Consumer B -> takes 1 second
offset 11 may finish before offset 10
~~~

If business logic requires per-aggregate ordering:

- Use a traditional consumer group if partition-level ordering is a strict requirement.
- Or add a business sequence/version and verify order at the consumer.
- Never let two records for the same aggregate cause irreversible side effects when processed concurrently.
- Use idempotency keys and optimistic concurrency in the database.

Share groups fit when records are independent or the business tolerates out-of-order processing. They are not a free concurrency boost for every topic.

## 7. Monitoring Share Groups via Kafka CLI

Kafka provides a dedicated tool `kafka-share-groups.sh`. `kafka-groups.sh` can list all group types, and the share group tool inspects details.

### 7.1. List All Groups

~~~bash
kafka-groups.sh --bootstrap-server localhost:9092 --list
~~~

Output can display group IDs and group types, such as `Consumer` or `Share`.

### 7.2. List Share Groups

~~~bash
kafka-share-groups.sh --bootstrap-server localhost:9092 --list
~~~

Use this command to verify share groups existing in the cluster.

### 7.3. View Start Offset and Lag

~~~bash
kafka-share-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group image-resize-workers
~~~

Example output:

~~~text
GROUP                 TOPIC   PARTITION  START-OFFSET  LAG
image-resize-workers  images  0          120           35
image-resize-workers  images  1          98            12
~~~

A share group's `START-OFFSET` is the lowest offset among in-flight records being evaluated for delivery to share consumers. Some records at offsets higher than start offset may already be finished. Therefore, do not interpret start offset as a sequential committed offset from a traditional consumer group.

`LAG` must be read alongside the in-flight record count, delivery counts, and consumer health. If a record holds a lock for a long time, start offset can stall even though subsequent records have finished processing.

### 7.4. View Active Members

~~~bash
kafka-share-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group image-resize-workers \
  --members
~~~

Output shows consumer ID, host, client ID, partition count, and assignments. Multiple members can show the same partition in their assignments because they share that partition.

### 7.5. View Group State

~~~bash
kafka-share-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group image-resize-workers \
  --state
~~~

Group state and member count help spot groups with zero members, fluctuating membership, or coordinator issues. When using admin commands to view share group offsets, the principal needs `DESCRIBE` permission on the group and the topics it uses.

### 7.6. ACLs for Share Consumers and Administrators

Share consumers need `READ` permission on the group and subscribed topics. `SHARE_FETCH` and `SHARE_ACK` operations are authorized against both the `Group` resource and `Topic` resource. Admins need `DESCRIBE` on the group/topics to view state and offsets.

Example granting `READ` permission to an application principal:

~~~bash
kafka-acls.sh --bootstrap-server localhost:9092 \
  --add --allow-principal User:image-worker \
  --operation Read --group image-resize-workers

kafka-acls.sh --bootstrap-server localhost:9092 \
  --add --allow-principal User:image-worker \
  --operation Read --topic images
~~~

Example granting `DESCRIBE` permission to an operator principal to inspect the group and topic:

~~~bash
kafka-acls.sh --bootstrap-server localhost:9092 \
  --add --allow-principal User:kafka-operator \
  --operation Describe --group image-resize-workers

kafka-acls.sh --bootstrap-server localhost:9092 \
  --add --allow-principal User:kafka-operator \
  --operation Describe --topic images
~~~

Grant permissions only on necessary resources. Resetting/deleting offsets and deleting groups require additional permissions matching those administrative operations; check the cluster's actual authorizer and ACLs.

## 8. Resetting, Deleting Offsets, and Deleting Share Groups

These are administrative operations that can cause records to be redelivered or skipped. Stop or coordinate consumers per a change plan before running them.

### 8.1. Dry-Run Reset Offsets

`--dry-run` shows the new offsets without applying them:

~~~bash
kafka-share-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets \
  --group image-resize-workers \
  --topic images \
  --to-earliest \
  --dry-run
~~~

### 8.2. Execute Reset

Run only after reviewing the dry-run output:

~~~bash
kafka-share-groups.sh \
  --bootstrap-server localhost:9092 \
  --reset-offsets \
  --group image-resize-workers \
  --topic images \
  --to-earliest \
  --execute
~~~

Supported reset options include `to-earliest`, `to-latest`, `to-datetime`, `to-offset`, `to-current`, and `from-file` depending on version. Resetting can cause older records to be redelivered or previously pending records to be skipped.

### 8.3. Delete Offsets for a Topic in a Group

~~~bash
kafka-share-groups.sh \
  --bootstrap-server localhost:9092 \
  --delete-offsets \
  --group image-resize-workers \
  --topic images
~~~

Deleting topic offsets alters the group's consumption state for that topic. Perform only when you understand how the group will resume reading afterward.

### 8.4. Delete a Share Group

~~~bash
kafka-share-groups.sh \
  --bootstrap-server localhost:9092 \
  --delete \
  --group image-resize-workers
~~~

Only a share group with no active members can be deleted. Deleting a group is an administrative operation affecting the group's delivery state; do not use it as a routine way to resolve lag.

## 9. Configuring Share Groups

View group configuration with:

~~~bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type groups \
  --entity-name image-resize-workers \
  --describe
~~~

Selected group configs in Kafka 4.4:

| Config | Meaning |
|---|---|
| `share.record.lock.duration.ms` | Acquisition lock duration |
| `share.delivery.count.limit` | Maximum record deliveries |
| `share.partition.max.record.locks` | Maximum acquired records per partition |
| `share.heartbeat.interval.ms` | Heartbeat interval |
| `share.session.timeout.ms` | Timeout to detect disconnected consumers |
| `share.isolation.level` | How transactional records are read |
| `share.renew.acknowledge.enable` | Enables `RENEW` acknowledgements |

Defaults and min/max values can vary by broker version and dynamic configs. Brokers enforce min/max limits on group configs; do not assume every value can be set arbitrarily.

### 9.1. Tuning Lock Duration

Short locks let failed records redeliver quickly when a consumer dies, but can cause false redeliveries if normal processing runs longer than expected. Long locks reduce spurious redeliveries but slow recovery when a consumer actually dies.

Choose duration based on p95/p99 processing times and failure detection times. If work has highly variable durations, use `RENEW` where appropriate instead of setting a very long lock for every record.

### 9.2. Delivery Count Limit

The delivery count limit protects the group from a poison record being redelivered forever. Setting it too low can push transient errors out of retry prematurely; setting it too high increases the cost and time spent on poison messages.

Combine delivery limits with exception classification, `RELEASE`, `REJECT`, DLQ, and replay procedures.

## 10. Dead-Letter Queue for Share Groups

Kafka 4.4 supports configuring a native share-group DLQ when `share.version` reaches at least level 2. Verify the feature and related configs on the running broker.

### 10.1. Assigning a DLQ Topic to a Group

~~~bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --alter \
  --add-config "errors.deadletterqueue.topic.name=dlq.images" \
  --entity-type groups \
  --entity-name image-resize-workers
~~~

By default, brokers do not auto-create DLQ topics. To allow auto-creating DLQ topics, enable the broker config:

~~~bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --alter \
  --add-config "errors.deadletterqueue.auto.create.topics.enable=true" \
  --entity-type brokers \
  --entity-default
~~~

If creating the DLQ topic manually, enable the matching topic config:

~~~bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --alter \
  --add-config "errors.deadletterqueue.group.enable=true" \
  --entity-type topics \
  --entity-name dlq.images
~~~

### 10.2. DLQ Contents

By default, records written to the DLQ contain only source metadata such as topic, partition, and offset. To copy the source record's key/value, enable:

~~~bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --alter \
  --add-config "errors.deadletterqueue.copy.record.enable=true" \
  --entity-type groups \
  --entity-name image-resize-workers
~~~

DLQs may contain sensitive data. Configure appropriate ACLs, retention, encryption, and access procedures. Do not enable payload copying if DLQ operators are not authorized to read the original data.

### 10.3. DLQ Handling Workflow

An operational workflow should include:

1. Alert when DLQ rate rises or new records arrive.
2. Record source topic, partition, offset, and delivery metadata.
3. Classify the error as data, contract, dependency, or bug.
4. Fix the root cause and verify in staging.
5. Decide whether to replay records using a controlled tool or mark them resolved per business policy.
6. Monitor duplicates and side effects after replay.

A DLQ does not replace idempotency. Replayed records can cause duplicate side effects if consumers do not check event IDs. Combine delivery count limits with DLQs so records exceeding delivery attempts move to an investigation flow; verify exact behavior on your running `share.version` and broker release.

## 11. Transactional Records and Isolation Level

Share groups use the group-level config `share.isolation.level` to decide how transactional records are read. This applies to the entire share group, not individual consumer members.

- `read_uncommitted`: can read transactional records including aborted transactions; read bound is the high watermark.
- `read_committed`: delivers only non-transactional records and committed transactional records; read bound is the last stable offset. Open transactions can block progress.

Do not confuse share-group acknowledgements with producer Kafka transactions. Acknowledging a record does not automatically create a distributed transaction between Kafka and a database.

If a consumer performs database side effects:

- Write the event ID to an inbox/processed table in the same DB transaction as the business update.
- Commit the DB transaction before acknowledging `ACCEPT`.
- If DB commit succeeds but acknowledgement commit fails, the record may be redelivered; the inbox prevents duplicate side effects.
- If DB rolls back, `RELEASE` so the record can be retried.

## 12. Monitoring Metrics and Alerting

Kafka 4.4 exposes dedicated share group metrics on brokers and clients. Specific MBean and metric names depend on version; check the exporter in use.

### 12.1. Broker Metrics

| Metric | Meaning | Signals to investigate |
|---|---|---|
| `TotalShareFetchRequestsPerSec` | Share fetch request rate | Abnormal drop in fetch rate |
| `FailedShareFetchRequestsPerSec` | Failed fetch requests | Steady increase |
| `TotalShareAcknowledgementRequestsPerSec` | Acknowledgement request rate | Abnormally low relative to processing |
| `FailedShareAcknowledgementRequestsPerSec` | Failed acknowledgement requests | Rising or spiking |
| `RecordAcknowledgementsPerSec` | Rate by `ACCEPT`/`RELEASE`/`REJECT`/`RENEW` | Sudden spike in `RELEASE`/`REJECT` |
| `share-group-rebalance-rate` | Rebalance rate | Group membership churning |
| `share-group-rebalance-count` | Total rebalances | Rapid abnormal increase |
| `partition-load-time-max` | Max time to load share-group state partition | Slow coordinator state loading |
| `partition-load-time-avg` | Average load time | Upward trend |

### 12.2. Client Metrics

| Metric | Meaning | Signals to investigate |
|---|---|---|
| `last-poll-seconds-ago` | Seconds since last poll | Approaching `max.poll.interval` |
| `time-between-poll-avg` | Average time between polls | Exceeds budget |
| `time-between-poll-max` | Maximum time between polls | Spikes |
| `poll-idle-ratio-avg` | Fraction of poll time spent waiting for records | Too high may indicate low work or abnormal assignments/traffic |
| `heartbeat-response-time-max` | Max heartbeat response time | Rising due to network/coordinator issues |

### 12.3. Practical Alerts

- Failed share fetch or acknowledgement rate exceeding threshold.
- Sudden spikes in `RELEASE`/`REJECT`.
- High `RENEW` rate and processing time exceeding SLO.
- Share group having zero members while backlog remains.
- Lag or in-flight record age exceeding SLO.
- Continuous rebalancing.
- Client failing to poll within a duration close to `max.poll.interval.ms`.
- New records in DLQ or rising DLQ rate.
- Increasing share coordinator load times.

Interpret metrics alongside CLI output and application logs. Start offset/lag alone cannot indicate all records are complete because records can finish out of order.

## 13. Share Coordinator and the Internal State Topic

The broker maintains share group state in an internal share-group state topic, typically named `__share_group_state`. This topic is managed by Kafka; never manually create, delete, or alter its partition count.

Key broker configs in Kafka 4.4:

| Broker config | Role |
|---|---|
| `share.coordinator.state.topic.replication.factor` | Replication factor of the share-group state topic |
| `share.coordinator.state.topic.min.isr` | min ISR of the state topic |
| `share.coordinator.state.topic.num.partitions` | Partition count of the state topic; keep stable after deployment |
| `share.coordinator.write.timeout.ms` | Coordinator state write timeout |
| `share.coordinator.threads` | Number of share coordinator threads |

In published Kafka 4.4 configurations, the state topic defaults to replication factor 3 and min ISR 2. The cluster must have enough brokers to satisfy the replication factor before the share group state topic can be created.

Never edit `__share_group_state` like a business topic. If the state topic is unavailable, investigate coordinators, brokers, ISR, disk, and controllers rather than intervening directly in topic contents.

## 14. Testing Share Groups

Testing share groups requires a broker supporting the corresponding feature level. Unit tests can verify error-classification and acknowledgement logic via mocks, but only integration tests against a Kafka broker verify record acquisition locks, coordinator state, redelivery, and CLI behavior.

### 14.1. Unit Testing Processing Logic

Decouple business processing from the Kafka consumer loop:

~~~java
public AcknowledgeType process(ImageJob job) {
    try {
        imageService.resize(job);
        return AcknowledgeType.ACCEPT;
    } catch (TransientProcessingException ex) {
        return AcknowledgeType.RELEASE;
    } catch (InvalidImageException ex) {
        return AcknowledgeType.REJECT;
    }
}
~~~

Unit tests verify:

- Valid jobs return `ACCEPT`.
- Temporary dependency failures return `RELEASE`.
- Invalid payloads return `REJECT`.
- Unclassified exceptions are not silently treated as successes.

Kafka 4.4 provides `MockShareConsumer` for testing code using `ShareConsumer` without a broker. This mock is not thread-safe and does not fully simulate coordinators, acquisition locks, rebalances, or feature levels; use it to test client-side logic, while testing broker semantics with integration tests.

### 14.2. Integration Test with Two Consumers

Setup:

1. Create a topic with one partition.
2. Start two `KafkaShareConsumer` instances with the same `group.id`.
3. Subscribe both to the same topic.
4. Publish a batch of records.
5. Observe both consumers concurrently receiving records from that partition.
6. Acknowledge every record and commit.

Verify:

- A locked record is not simultaneously handed to another member while the lock remains valid.
- Multiple records within the same partition can be divided among consumers.
- Do not assume records complete in offset order across the group.
- Another share group can still read the same topic independently.

### 14.3. Testing RELEASE and Redelivery

1. Consumer A receives a record and calls `RELEASE`.
2. Commit the acknowledgement.
3. Consumer B or A polls again.
4. Verify the record can be redelivered.
5. Verify the delivery count increments.
6. Acknowledge `ACCEPT` on the successful attempt.

Tests should use bounded timeouts and await actual state rather than fixed `Thread.sleep` calls.

### 14.4. Testing Lock Expiration

1. Configure a short lock duration in the test environment.
2. Consumer A acquires a record without acknowledging it.
3. Wait for the lock to expire.
4. Consumer B polls and receives the record again.
5. Verify the application remains idempotent even if Consumer A's execution might still be running.

Never use short lock configurations in production just to make testing easier.

### 14.5. Testing RENEW

1. Enable explicit acknowledgement.
2. Consumer receives a record with processing time longer than the default lock.
3. Poll regularly and send `RENEW` periodically.
4. Verify the record is not redelivered while renewal succeeds.
5. Stop renewing to verify lock expiration and redelivery.

### 14.6. Testing REJECT and DLQ

1. Send an invalid record.
2. Acknowledge `REJECT`.
3. Verify the record is not redelivered per reject semantics.
4. Enable appropriate `share.version` and configure DLQ.
5. Send a record triggering DLQ routing per config.
6. Verify source metadata and payload copy policy.

### 14.7. Testing Consumer Failures

- Kill a consumer after acquiring but before `ACK`.
- Interrupt the network during acknowledgement commit.
- Restart a broker/share coordinator in the test environment.
- Verify the member is detected as disconnected.
- Verify locks expire and records are redelivered.
- Verify duplicates do not cause repeated side effects.

## 15. Troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| `UnsupportedVersionException` | Broker or feature level does not yet support the API | Check broker version and `share.version` |
| Two consumers do not share one partition | Not using `KafkaShareConsumer` or mismatched `group.id` | Check client class, group ID, and CLI `--members` |
| Records redelivered repeatedly | Consumer not acknowledging, `RELEASE`, or lock expired | Check lock duration, processing time, and delivery count |
| Consumer B receives record while A is still processing | A's lock expired or A lost connection | Check `RENEW`, poll interval, and idempotency |
| Poll returns fewer records than expected | Partition lock limit reached or small backlog | Check `share.partition.max.record.locks` and in-flight records |
| Explicit mode throws `IllegalStateException` | Unacknowledged records remained before next poll | Track every record in batch and ensure full acks |
| High `RELEASE` rate | Dependency failures or unstable business processing | Check downstream latency/errors |
| High `REJECT` rate | Invalid payloads or wrong exception mapping | Check schemas, validation, and exception classification |
| DLQ has no records | Insufficient feature level or missing group/topic configs | Check `share.version`, group configs, and topic configs |
| CLI cannot describe group | Missing `DESCRIBE` ACL or group/topic does not exist | Check principal, topic subscription, and group ID |
| Share coordinator state loads slowly | Internal state topic or broker issues | Check ISR, disk, controller, and coordinator metrics |
| Lag stalls while later records are processed | Start offset is earliest in-flight, not sequential committed offset | Combine `--describe`, member state, and application metrics |

## 16. Production Deployment Checklist

- Broker and client versions support share groups.
- `share.version` verified and upgraded per cluster procedures.
- Share group chosen only when record-level parallelism fits business logic.
- Explicit acknowledgement chosen if per-record success, retry, and reject classification is needed.
- Every record in a poll batch is acknowledged before the next poll in explicit mode.
- Poll loop meets `max.poll.interval.ms`.
- Lock duration matches p95/p99 processing times.
- `RENEW` used for long processing while monitoring impact on delivery progress.
- Side effects are idempotent because lock expiry and retries can cause duplicates.
- Ordering requirements clearly evaluated; full-partition ordering not assumed.
- Delivery count limits, `RELEASE`/`REJECT`, and DLQ have clear policies.
- DLQ has ACLs, retention, encryption, and replay procedures.
- Share group CLI used to inspect members/state/start offset/lag.
- Broker/client metrics exported with alerts.
- `__share_group_state` has proper replication/min ISR and is not edited manually.
- Integration tests cover redelivery, lock expiration, renew, reject, DLQ, and restarts.

## 17. Practice Exercises

### Exercise 1: Observe a Share Group

1. Create topic `image-jobs` with one partition.
2. Run two share consumers with the same group ID.
3. Use `kafka-share-groups.sh --describe --members` to view assignments.
4. Confirm both members can share the partition concurrently.
5. Use `--state` to inspect member count and coordinator.

### Exercise 2: Explicit Acknowledgement

1. Configure `share.acknowledgement.mode=explicit`.
2. Send valid records, temporary errors, and invalid payloads.
3. Use `ACCEPT`, `RELEASE`, and `REJECT` accordingly.
4. Commit acknowledgements.
5. Observe which records are redelivered.

### Exercise 3: Lock Expiration and RENEW

1. Configure an appropriate lock duration in the test environment.
2. Hold a record longer than the lock duration.
3. Observe redelivery when not renewing.
4. Try `RENEW` and regular polling.
5. Compare delivery counts and processing durations.

### Exercise 4: Offset Administration

1. Run `--describe` to inspect start offset and lag.
2. Run `reset --dry-run`.
3. Review the output.
4. Run `reset --execute` in the lab group.
5. Delete offsets for a topic and observe the group.

### Exercise 5: DLQ and Metrics

1. Check `share.version`.
2. Configure a DLQ topic for the group.
3. Send failing records and observe delivery attempts.
4. Check DLQ metadata and payload-copy policy.
5. Collect broker metrics and client metrics.

## 18. Self-Check Questions

1. How does a share group differ from a consumer group in distribution unit?
2. Why can multiple share consumers read from one partition concurrently?
3. What does an acquisition lock prevent and what does it not guarantee?
4. How do `ACCEPT`, `RELEASE`, and `REJECT` differ?
5. Why must explicit acknowledgement handle all records before the next poll?
6. When should `RENEW` be used?
7. How does `share.acquire.mode=record_limit` differ from `batch_optimized`?
8. Why do share groups not guarantee completion order across consumers?
9. Is a share group's `START-OFFSET` the same as a consumer group's committed offset?
10. What permissions does an admin need to describe share groups and topics?
11. When can a share group be deleted?
12. Which feature level is required for native share-group DLQs in Kafka 4.4?
13. Why do consumers still need idempotency even when records hold acquisition locks?
14. What is `__share_group_state` used for and why must it not be edited manually?
15. Which metrics help detect acknowledgement failures and share group rebalances?

## References

- [Apache Kafka 4.4 – KafkaShareConsumer Java API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaShareConsumer.html)
- [Apache Kafka 4.4 – MockShareConsumer Java API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/MockShareConsumer.html)
- [Apache Kafka 4.4 – Basic Kafka Operations, Managing Share Groups and DLQ](https://kafka.apache.org/44/operations/basic-kafka-operations/)
- [Apache Kafka 4.4 – Consumer and Share Consumer Configs](https://kafka.apache.org/44/configuration/consumer-configs/)
- [Apache Kafka 4.4 – Group Configs](https://kafka.apache.org/44/configuration/group-configs/)
- [Apache Kafka 4.4 – Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/)
- [Apache Kafka 4.4 – Monitoring, Share Group Metrics](https://kafka.apache.org/44/operations/monitoring/)
- [Apache Kafka 4.4 – Authorization and ACLs](https://kafka.apache.org/44/security/authorization-and-acls/)

Share groups are the right choice for per-record work-sharing problems. Properly monitoring members, start offsets, in-flight locks, acknowledgements, and delivery counts helps distinguish true backlogs from records currently being processed; testing lock expiry, `RELEASE`, `RENEW`, and duplicates ensures the application recovers safely when consumers or brokers encounter failures.
