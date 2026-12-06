# Record Locks, Processing Timeouts, and Record Redelivery

Kafka Share Groups allow multiple consumers to share the work of processing a topic's records, even when reading from the same partition. The broker grants a **record acquisition lock** for each delivered record. While the lock remains valid, that record is not delivered to another consumer in the same share group. The consumer can confirm processing, return the record for retry, reject an unprocessable record, or renew the lock while work is still incomplete.

Record locks help Kafka reclaim work when a consumer fails or takes too long. However, Share Groups prioritize load sharing and independent per-record processing; they do not preserve strict processing order like traditional consumer groups. Designing properly requires understanding the lock lifecycle, acknowledgements, delivery counts, consumer timeouts, redelivery, in-flight record limits, and dead-letter queues.

**Version note:** Kafka 4.1 introduced Share Groups in preview; Kafka 4.2 moved the feature to production-ready status. The Java examples, group configs, and DLQ sections in this lesson are based on Kafka 4.4. Use compatible brokers/clients and check release notes before applying new properties or APIs to older clusters.

## 1. How Do Share Groups Share Records?

In a standard consumer group, a partition is assigned to at most one consumer in the group at a time. If a topic has 4 partitions, adding a 5th consumer does not parallelize partition processing further; the extra consumer sits idle.

Share Groups use a different model:

- Consumers with the same `group.id` join a share group.
- Multiple consumers in the same group can receive records from the same topic-partition.
- The broker manages per-record delivery state and grants a lock to the consumer receiving each record.
- A locked record is not delivered to another consumer in the same group until it is acknowledged, released, rejected, or the lock expires.
- Different share groups read the same topic independently; one group does not consume records away from another group.

Example of a topic with one partition and three share consumers:

```mermaid
flowchart TD
    T[(orders.events - partition 0)] --> B[Share Group Coordinator / Partition Leader]
    B -->|Record A: lock| C1[Consumer 1]
    B -->|Record B: lock| C2[Consumer 2]
    B -->|Record C: lock| C3[Consumer 3]
    C1 -->|ACCEPT| S[Share Group State]
    C2 -->|RELEASE or lock timeout| S
    C3 -->|ACCEPT| S
    S -->|Record B can be redelivered| C1
```

This is useful for queue-style workloads where each record is an independent job, processing durations vary, and you want to add workers without creating extra partitions merely to divide consumers.

## 2. Difference Between Partition Assignment and Record Acquisition Locks

Share Groups still have mechanisms for membership management and distributing share-partitions to consumers. However, the right to process a specific record is managed by a separate lock.

| Concept | Scope | Purpose |
|---|---|---|
| Share group membership | Consumer and group | Tracks members, heartbeats, and membership changes |
| Share-partition assignment | Topic-partition within a share group | Distributes work among consumers |
| Record acquisition lock | Single record/offset | Prevents another consumer from receiving the same record during processing |
| Delivery count | Single record | Tracks approximate number of times the record has been delivered |
| Acknowledgement state | Single record or batch per partition | Records processing outcomes and share-partition progress |

Do not confuse a record lock with a partition lock. A share-partition can have multiple records acquired concurrently, up to a configured limit. Thus, multiple consumers can concurrently process records belonging to the same partition.

## 3. State Lifecycle of a Record

Conceptually, a record in a share group transitions through these states:

| State | Meaning |
|---|---|
| `Available` | Record is ready to be delivered to a consumer |
| `Acquired` | Record has been delivered to a consumer and holds an acquisition lock |
| `Acknowledged` | Consumer confirmed successful processing |
| `Archived` | Record will no longer be redelivered, e.g., accepted as complete, rejected, or retries exhausted |

Typical processing flow:

```mermaid
stateDiagram-v2
    [*] --> Available
    Available --> Acquired: poll / acquire
    Acquired --> Acknowledged: ACCEPT
    Acquired --> Available: RELEASE / lock expired
    Acquired --> Archived: REJECT
    Acquired --> Archived: delivery limit reached
    Acknowledged --> Archived: share-partition start offset advances
    Available --> Acquired: redelivery
```

Each time a record is acquired, the delivery count increases. If the consumer sends `ACCEPT`, the record is recorded as successful. If the consumer sends `RELEASE` or the lock expires, the record can return to available if it has not reached the delivery limit. If the consumer sends `REJECT`, the record is marked unprocessable and will not be redelivered. When the delivery count limit is reached, the record is also no longer eligible for further deliveries per group policy.

This is a logical state model. Kafka persists share-partition state durably on the broker; applications do not update this state by committing a consumer offset like traditional consumer groups.

## 4. How Does a Record Acquisition Lock Work?

When a consumer calls `poll()`, the broker selects `Available` records from subscribed partitions, transitions them to `Acquired`, and attaches a lock expiration. The consumer receives the records and begins processing.

While the lock remains valid:

- The lock-holding consumer can process the record.
- Other consumers in the same share group will not receive that same record.
- Other records in the same partition can still be delivered to other consumers if room remains within the in-flight limit.
- The consumer can send an acknowledgement to end the delivery attempt or renew to continue processing.

If the consumer dies, loses connection, or fails to acknowledge before the lock expires, the broker automatically releases the record so a subsequent delivery can pick it up. A lock is a work-reclamation mechanism, not proof that business processing completed.

Example with default 30-second lock:

```text
T = 0s     Consumer A receives record offset 120, 30s lock
T = 12s    A is still processing, not yet acknowledged
T = 30s    Lock expires if not renewed/acknowledged
T = 31s+   Record 120 can be delivered to consumer B
```

If A wrote successfully to the database at second 29 and crashed before sending the acknowledgement, B may receive the record again and execute the same side effect. Consumers require idempotency to handle this scenario.

## 5. `ACCEPT`, `RELEASE`, `REJECT`, and `RENEW`

The Kafka Java Share Consumer provides `AcknowledgeType` for applications to report per-record outcomes.

| Acknowledge type | Meaning | What happens to the record next? |
|---|---|---|
| `ACCEPT` | Processing succeeded | Recorded as complete; not redelivered in the group |
| `RELEASE` | Temporary error or yielding the record | Can return to `Available` and be delivered to another consumer/attempt |
| `REJECT` | Unprocessable record, permanent error, or poison data | Not redelivered; transitions to archived or DLQ if configured |
| `RENEW` | Work is still running; need to extend the lock | Extends the acquisition lock so the consumer can keep processing |

Choose the acknowledgement type based on the nature of the error:

- Database temporarily unreachable: `RELEASE` to retry later.
- Downstream API returns 503 or rate limit: consider `RELEASE` combined with application-level backoff.
- Permanently invalid schema or unfixable rule violation: `REJECT` and route to DLQ/investigation.
- Task takes longer than lock duration while making progress: `RENEW` at an appropriate interval.
- Side effects committed successfully: `ACCEPT`.

Do not use `REJECT` for every exception. A transient network glitch, if rejected, loses its chance to retry in the share group.

`RELEASE` does not automatically configure an increasing delay like a retry scheduler. The record can quickly return to available. If an application immediately releases in a tight loop, a poison message can be redelivered repeatedly and waste resources. Use controlled backoff in the application, a delayed retry topic, or a DLQ/correction flow per SLA; do not hold locks just to simulate a delay.

## 6. Explicit Acknowledgement and Implicit Acknowledgement

The share consumer supports two confirmation modes via client config `share.acknowledgement.mode`.

### Implicit Acknowledgement

This is the default mode. The consumer does not call `acknowledge()` for each record. Records returned from `poll()` are considered successfully processed when the application calls the next `poll()` or calls `commitSync()`/`commitAsync()`. If `close()` is called before acknowledging, acquired records are released without being marked successful.

This mode is simple and fits when an entire batch is processed synchronously as a single unit before the next poll. It is dangerous if the application dispatches records to another thread and polls again before work finishes: the next poll can implicitly confirm the previous records prematurely.

### Explicit Acknowledgement

When setting `share.acknowledgement.mode=explicit`, the application must acknowledge every record returned by a `poll()` before calling the next `poll()`. If unacknowledged records remain, the next poll throws `IllegalStateException`.

In explicit mode:

- `acknowledge(record, type)` updates local acknowledgement state inside the consumer.
- `commitSync()` or `commitAsync()` sends pending acknowledgements to Kafka.
- Calling `poll()` after acknowledging all records also commits acknowledgements asynchronously.
- `close()` attempts to commit pending acknowledgements and releases any unacknowledged records.

For variable processing durations or per-record error classification, explicit acknowledgement provides clearer control.

## 7. Java Example: Per-Record Processing with Explicit Acknowledgement

The example below uses the Kafka client 4.4 API. `processOrder()` and the exceptions represent illustrative business code.

```java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.AcknowledgeType;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaShareConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

Properties props = new Properties();
props.put("bootstrap.servers", "localhost:9092");
props.put("group.id", "orders-workers");
props.put("key.deserializer", StringDeserializer.class.getName());
props.put("value.deserializer", StringDeserializer.class.getName());
props.put("share.acknowledgement.mode", "explicit");
props.put("share.acquire.mode", "record_limit");
props.put("max.poll.records", "20");

try (KafkaShareConsumer<String, String> consumer =
             new KafkaShareConsumer<>(props)) {

    consumer.subscribe(List.of("orders.events"));

    while (!Thread.currentThread().isInterrupted()) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofSeconds(1));

        for (ConsumerRecord<String, String> record : records) {
            try {
                processOrder(record.key(), record.value());
                consumer.acknowledge(record, AcknowledgeType.ACCEPT);
            } catch (TemporaryDependencyException ex) {
                consumer.acknowledge(record, AcknowledgeType.RELEASE);
            } catch (InvalidOrderEventException ex) {
                consumer.acknowledge(record, AcknowledgeType.REJECT);
            } catch (Exception ex) {
                // Unclassified error: yield record for bounded retry.
                consumer.acknowledge(record, AcknowledgeType.RELEASE);
            }
        }

        // Send pending acknowledgements to Kafka.
        consumer.commitSync(Duration.ofSeconds(10));
    }
}
```

Notes:

- Every record in the batch must be acknowledged before the next `poll()`.
- `commitSync()` results must be inspected per topic-partition in production applications; the API returns a map of errors per partition.
- If processing succeeds but the acknowledgement commit fails, the record may be redelivered. Side effects must be idempotent.
- Never let an unexpected exception escape the loop without a policy for acquired records.
- Consumers are not thread-safe. If using worker threads, only one thread may call consumer APIs; synchronize acknowledgement submission with the record lifecycle.

## 8. Implicit Acknowledgement: Simple Batch Example

If batches are processed synchronously and polling only resumes after all records succeed, implicit acknowledgement can be concise:

```java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaShareConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

Properties props = new Properties();
props.put("bootstrap.servers", "localhost:9092");
props.put("group.id", "notifications-workers");
props.put("key.deserializer", StringDeserializer.class.getName());
props.put("value.deserializer", StringDeserializer.class.getName());
// share.acknowledgement.mode unset => defaults to implicit.

try (KafkaShareConsumer<String, String> consumer =
             new KafkaShareConsumer<>(props)) {
    consumer.subscribe(List.of("notifications"));

    while (true) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofSeconds(1));

        for (ConsumerRecord<String, String> record : records) {
            sendNotification(record.value());
        }

        // Next poll implicitly acknowledges the previous batch.
    }
}
```

If `sendNotification()` fails mid-batch and code continues to poll, records returned in that batch can be implicitly acknowledged as successful. For batches with per-record failures, use explicit acknowledgement and classify `ACCEPT`/`RELEASE`/`REJECT`.

## 9. Lock Duration and Processing Time

`share.record.lock.duration.ms` is the acquisition lock duration for a record. In Kafka 4.4, the default is 30,000 ms (30 seconds). This is a share group config, not the client's `max.poll.interval.ms`.

Choose lock duration based on actual processing time:

1. Measure p50, p95, p99 processing times and peak times when downstream slows down.
2. Include deserialization, database/API calls, internal retries, and acknowledgement/commit overhead.
3. Choose a lock long enough for most tasks without holding records too long if a consumer dies.
4. For tasks that may exceed the lock, use `RENEW` or break the task down.
5. Track how often records are redelivered due to lock timeouts.

A lock that is too short causes redeliveries while the consumer is still working, potentially creating concurrent duplicate executions. A lock that is too long slows record recovery when a consumer crashes. Do not increase the lock to mask hung processing; enforce timeouts on every dependency and watchdogs in the application.

## 10. Lock Duration Differs from Session Timeout and `max.poll.interval.ms`

These three timeouts solve three different problems:

| Config | Scope | What happens when it expires? |
|---|---|---|
| `share.record.lock.duration.ms` | One acquired record | Record is released so it can be redelivered |
| `share.session.timeout.ms` | Share group member | Broker detects missing consumer heartbeat and updates membership/assignments |
| `max.poll.interval.ms` | Client poll progress | Client proactively leaves the group if it does not poll frequently enough |

A consumer can still be sending heartbeats while processing too slowly. If it fails to call `poll()` within the allowed time, the client may be considered stalled and leave the group. Conversely, the consumer can remain alive while a record lock expires if not acknowledged or renewed. Therefore, heartbeats do not automatically extend record locks.

## 11. Extending Locks with `RENEW`

For tasks longer than the lock duration, the Kafka Share Consumer supports `AcknowledgeType.RENEW`. Explicit acknowledgement must be enabled, and the consumer must keep calling `poll()` periodically while sending `RENEW` for the still-processing record. When renewal succeeds, the record is returned again in the next poll per API semantics so the application can continue tracking it.

Example lifecycle:

```text
T=0s    poll() receives record R, 30s lock
T=10s   R is still running, send RENEW
T=15s   poll() continues, receives renewed record info
T=20s   R is still running, send RENEW again
T=35s   processing finishes, send ACCEPT
T=36s   commit acknowledgement
```

`RENEW` is not a retry. It signals that the consumer still owns the work and needs to keep the lock. Renewing too frequently or for every record can slow down share group progress because records remain in-flight longer.

Pseudo-code example:

```java
props.put("share.acknowledgement.mode", "explicit");
props.put("share.acquire.mode", "record_limit");
props.put("max.poll.records", "1");

// Pseudo-code: manage async work and send RENEW
// at acquisitionLockTimeoutMs() / 2.
int renewalIntervalMs = consumer.acquisitionLockTimeoutMs()
        .orElse(10_000) / 2;

// Each poll cycle:
// - ACCEPT when work completes successfully.
// - REJECT on permanent failure.
// - RENEW when work is still running and needs more time.
```

Renewal is only appropriate when work is genuinely progressing. If a dependency hangs indefinitely, enforce a timeout and eventually `RELEASE`/`REJECT` per policy. If partition leadership changes or connection to the leader drops, the current delivery attempt may end even while the application is renewing.

## 12. Limiting In-Flight Records per Partition

Kafka caps concurrently acquired records per topic-partition within a share group via `share.partition.max.record.locks`. In Kafka 4.4, the default is 2,000 records per share-partition.

When the limit is reached:

- Fetch temporarily stops returning more records from the saturated share-partition.
- As records are acknowledged, released, or expire, the lock count drops and fetching resumes.
- Other partitions in the group can still supply records if they have not hit their own limits.

This limit acts as backpressure. Setting it too low reduces concurrency and throughput; setting it too high increases records held in memory, concurrent jobs, downstream connections, and retry pressure.

Simple estimate:

```text
in-flight capacity per share-partition
    <= share.partition.max.record.locks

approximate work in progress
    = active consumers × records being processed per consumer
```

Actual numbers also depend on partition count, record distribution, batch size, prefetching, acknowledgement speed, and application resource limits.

## 13. `share.acquire.mode`: Batch Optimized vs. Record Limit

The share consumer has two record-fetching modes:

| Mode | Behavior | When to consider |
|---|---|---|
| `batch_optimized` | Optimizes along batch boundaries; can return more records than `max.poll.records` and prefetch ahead | Fast record processing, uniform batches, throughput is priority |
| `record_limit` | Caps records per poll at `max.poll.records`, no prefetch | Need tighter control over record count and lock start time, or long processing |

`batch_optimized` is the default in Kafka 4.4. Because of prefetching, some records may already be acquired/buffered before the application begins processing them. If processing times are long or unpredictable, `record_limit` helps control incoming work volume.

Do not assume `max.poll.records` acts as a strict cap in every mode. Under `batch_optimized`, batch alignment can cause returned counts to exceed this setting.

## 14. Delivery Count and Delivery Attempt Limits

Kafka tracks a delivery count for each record in a share group. The first acquisition has a delivery count of 1; each subsequent acquisition increments the count.

`share.delivery.count.limit` defines the maximum times a record is delivered to a group. In Kafka 4.4, the default is 5 attempts. When a record is released or its lock expires:

- If below the limit, the record can return to `Available` and be redelivered.
- If the limit is reached, the record is archived and no longer delivered.
- If the consumer sends `REJECT`, the record is treated as unprocessable and not redelivered.

The delivery count is maintained on a best-effort basis, not as an exact audit counter. Share group state updates do not have exactly-once semantics for each delivery count increment. Use the count to guard against poison messages, not as legal evidence or an exact execution count in business reports.

The count can be read from `ConsumerRecord.deliveryCount()` in supported Kafka client versions; the API returns `Optional<Short>` since it may be unavailable for records not delivered via a share group.

## 15. Why Are Share Groups At-Least-Once and Potentially Out-of-Order?

Share Groups allow multiple consumers to receive records from one partition concurrently. Suppose:

1. Consumer A receives offsets 100–109 and stalls.
2. Consumer B receives offsets 110–119, finishes processing, and acknowledges them.
3. Consumer A's lock expires.
4. Offsets 100–109 are redelivered to consumer B or another consumer.

Here, offsets 110–119 finished before 100–109 were redelivered. Thus, records returned within a single batch for a share-partition are in ascending offset order, but there is no ordering guarantee across batches. Redeliveries can cause older offsets to appear after newer offsets.

This means:

- Side effects must be idempotent.
- Do not assume offsets increase monotonically across the application's entire processing lifecycle.
- Do not use Share Groups for workflows requiring strict per-key ordering without additional sequencing mechanisms.
- Do not infer that the most recently acknowledged record has the highest offset.

Share Groups provide at-least-once delivery semantics. If a consumer commits a side effect but its acknowledgement is not recorded by the broker, the record can be redelivered. Exactly-once behavior for external databases/APIs requires that target system's own transactions or idempotency.

## 16. Designing Idempotency for Redelivery

Suppose a consumer receives an `OrderPaid` event and updates a database. If the consumer writes to the database successfully and crashes before sending `ACCEPT`, the record can be redelivered. One approach is using `eventId` as an idempotency key:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

Inside the same database transaction:

1. Insert `eventId` into `processed_events`.
2. If the key already exists, treat the event as processed and skip repeating side effects.
3. If the insert succeeds, update business data.
4. Commit the database transaction.
5. Send `ACCEPT` for the Kafka record.

If the application crashes after step 4 but before step 5, redelivery finds `eventId` already present and can acknowledge without repeating the update. Ensure the idempotency marker insert and business update execute within the same database transaction.

For HTTP side effects, use an idempotency key if supported by the target API. Otherwise, use an outbox or reconciliation workflow; a Kafka acknowledgement cannot roll back a completed HTTP request.

## 17. Dead-Letter Queue for Unprocessable Records

In versions prior to share-group DLQs, records that were `REJECTED` or exhausted the delivery limit were archived without automatically creating a business DLQ record. Kafka 4.4 added DLQ support for Share Groups under KIP-1191; this feature requires cluster feature `share.version=2` upgraded across all brokers.

When DLQ is enabled:

- The share group is configured with `errors.deadletterqueue.topic.name`.
- Records that are `REJECTED` or hit the delivery attempt limit are written to the DLQ and then archived.
- DLQ records always carry source metadata such as topic, partition, offset, group, and delivery count in `__dlq.errors.*` headers.
- Original record contents are not copied by default; enable `errors.deadletterqueue.copy.record.enable=true` if original key/value/headers must be preserved.

Key configurations in Kafka 4.4:

| Scope | Config | Default | Meaning |
|---|---|---|---|
| Share group | `errors.deadletterqueue.topic.name` | Empty | DLQ topic name for the group |
| Share group | `errors.deadletterqueue.copy.record.enable` | `false` | Copy original record to DLQ or only write context headers |
| Topic | `errors.deadletterqueue.group.enable` | `false` | Allows a topic to be used as a DLQ |
| Cluster | `errors.deadletterqueue.topic.name.prefix` | `dlq.` | Allowed prefix for DLQ topics |
| Cluster | `errors.deadletterqueue.auto.create.topics.enable` | `false` | Whether to auto-create the DLQ topic |

Example group configuration:

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type groups \
  --entity-name orders-workers \
  --alter \
  --add-config errors.deadletterqueue.topic.name=dlq.orders-workers,errors.deadletterqueue.copy.record.enable=true
```

If auto-create is disabled, the DLQ topic must be created beforehand and configured with `errors.deadletterqueue.group.enable=true`; the topic name must also match the broker-allowed prefix. Check the Kafka 4.4 upgrade/feature version guide before enabling this feature.

Example enabling a topic to serve as a DLQ:

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name dlq.orders-workers \
  --alter \
  --add-config errors.deadletterqueue.group.enable=true
```

Operational notes:

- Copying original payloads can duplicate sensitive data; DLQ ACLs and retention must be strict.
- The broker does not guarantee that DLQ production and share-group state updates occur in a single atomic transaction; in rare cases, the DLQ may contain duplicate records.
- If producing to the DLQ fails, the broker may still archive the record per feature semantics; monitor DLQ error metrics and maintain an investigation runbook.
- A DLQ does not replace procedures for data repair, replay, and business state verification.

## 18. Share Group Configuration in Kafka 4.4

The group-level settings below are reference examples. Actual values are constrained by broker configs and cluster version.

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type groups \
  --entity-name orders-workers \
  --alter \
  --add-config share.record.lock.duration.ms=45000,share.delivery.count.limit=6,share.partition.max.record.locks=1500,share.renew.acknowledge.enable=true
```

Verify configuration:

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type groups \
  --entity-name orders-workers \
  --describe
```

Selected Kafka 4.4 defaults:

| Group config | Default | Scope/meaning |
|---|---:|---|
| `share.record.lock.duration.ms` | 30.000 ms | Record lock duration |
| `share.delivery.count.limit` | 5 | Maximum deliveries |
| `share.partition.max.record.locks` | 2.000 | Maximum in-flight records per share-partition |
| `share.session.timeout.ms` | 45.000 ms | Timeout to detect disconnected consumers |
| `share.heartbeat.interval.ms` | 5.000 ms | Heartbeat interval |
| `share.renew.acknowledge.enable` | `true` | Allows `RENEW` |
| `share.isolation.level` | `read_uncommitted` | How transactional records are read |

Brokers enforce bounds such as `group.share.min.record.lock.duration.ms`, `group.share.max.record.lock.duration.ms`, `group.share.min.delivery.count.limit`, `group.share.max.delivery.count.limit`, and corresponding limits for record lock counts. Group configs must stay within broker-allowed bounds. In older versions, config names/defaults may differ; consult documentation for your exact release instead of copying 4.4 configs to 4.1/4.2/4.3 clusters.

## 19. Handling Transactions When Using Share Groups

Share Groups provide `share.isolation.level` to control reading transactional records:

- `read_uncommitted`: can receive records from both committed and aborted transactions, up to the high watermark.
- `read_committed`: receives only non-transactional records and committed transactional records; progress is bounded by the last stable offset. An open transaction can block the share group from advancing past that region.

The isolation level is a share group configuration, not an individual option per consumer within the same group. Choose `read_committed` if downstream systems must never see records from aborted transactions; monitor long-running open transactions since they can affect latency.

Share Group acknowledgements do not automatically form an exactly-once transaction with an external database. If a consumer reads a record, writes to a database, and then acknowledges, a crash window still exists between the two steps. Idempotency or target-system transaction coordination is still required.

## 20. Monitoring Locks, Redelivery, and Processing Progress

Metrics to monitor:

- Counts of acquired, accepted, released, and rejected records.
- Delivery count distribution by topic/partition or error category.
- Number of expired locks and redelivered records.
- In-flight records relative to `share.partition.max.record.locks`.
- p50/p95/p99 processing times compared to lock duration.
- Consumer heartbeats, session timeouts, `max.poll.interval.ms`, and membership changes.
- Throughput, poll batch sizes, and empty fetches caused by hitting the in-flight limit.
- DLQ record counts and DLQ produce failure rates when DLQ is enabled.

Kafka exposes client metrics via `ShareConsumer.metrics()` and broker metrics for share groups. Exact metric names depend on the Kafka release; use the metric catalog/JMX of your exact version and add application metrics for processing duration, business success/failure, idempotency hits, and external dependency latency.

Do not rely solely on offset-style consumer lag. Share Groups maintain per-record state where records at various offsets may simultaneously be acquired, acknowledged, or archived; also watch in-flight counts, delivery counts, and share-partition progress.

## 21. Common Failure Scenarios

| Symptom | Possible cause | Resolution |
|---|---|---|
| Record processed twice | Consumer finished side effect but crashed before acknowledgement committed | Use idempotency key/transaction at the target system |
| Record redelivered repeatedly | `RELEASE`, lock timeout, consumer crash, or processing exceeding lock | Check p99 processing time, lock duration, heartbeats, and downstream timeouts |
| Record disappears from subsequent deliveries | Consumer sent `REJECT` or record hit delivery count limit | Inspect acknowledgement type/count; enable DLQ or archived-record runbook |
| `poll()` throws `IllegalStateException` | Explicit mode still has unacknowledged records from the previous poll | Acknowledge every record before the next poll |
| Fetch stops returning records from a partition | `share.partition.max.record.locks` reached | Reduce in-flight work, process/ack faster, or tune the limit within capacity |
| Two consumers execute the same business logic nearly concurrently | Lock expired while old consumer continued side effects | Bound timeouts, renew promptly, and enforce idempotency/fencing downstream |
| Older offset appears after newer offset | Redelivery caused an older record to be delivered after a newer one | Do not rely on global ordering; use versions/sequences if required by business logic |
| Consumer sends heartbeats but work makes no progress | Livelock or `poll` not called within allowed interval | Monitor `max.poll.interval.ms`; offload work outside the poll loop with proper bounds |
| `RENEW` fails to keep the record | Renewal not committed/executed, broker leadership changed, or connection lost | Check acknowledgement callbacks, poll cadence, and broker/network |
| DLQ lacks original payload | `errors.deadletterqueue.copy.record.enable=false` | Enable copying if needed and accept storage/security impact; otherwise trace via context headers |
| DLQ has duplicate records | Broker does not write DLQ and share state in one atomic transaction | DLQ consumers must be idempotent by source topic/partition/offset |
| Group config rejected | Value exceeds min/max bounds set by broker | Verify group config and broker bounds for the exact version |

## 22. Design and Operations Checklist

**Workload design:**

- Each record can be processed independently or has explicit idempotency/sequencing.
- Redeliveries and out-of-order completion across batches are acceptable.
- Do not use Share Groups for flows needing strict ordering without a dedicated sequencing layer.
- Identify which side effects require idempotency keys.

**Locks and timeouts:**

- Measure p95/p99 processing time before choosing lock duration.
- Distinguish record lock, session timeout, and `max.poll.interval.ms`.
- Use `RENEW` only for long tasks that are actively making progress.
- Set database/API timeouts and avoid holding locks when dependencies hang.
- Configure in-flight limits based on memory, concurrency, and downstream capacity.

**Acknowledgement and retries:**

- Use explicit mode if per-record decisions are required.
- Ensure all records are acknowledged before the next poll.
- Use `ACCEPT` for success, `RELEASE` for temporary errors, and `REJECT` for permanent errors.
- Monitor delivery counts without treating them as exact counters.
- Establish policies for poison messages and delivery limits.

**DLQ and security:**

- Verify Kafka feature level and version support DLQ for Share Groups.
- Configure DLQ topic name/prefix and topic opt-in.
- Decide whether to copy original payloads or only context headers.
- Configure ACLs, retention, and monitoring for the DLQ.
- DLQ consumers must be idempotent because duplicate records can occur.

**Testing:**

- Consumer crash immediately after receiving a record.
- Consumer crash after side effects but before `ACCEPT`.
- Lock timeout while processing is still running.
- Repeated `RELEASE` up to the delivery count limit.
- `REJECT` of a poison message.
- `RENEW` for jobs longer than lock duration.
- Multiple consumers reading the same partition and observing actual ordering.
- In-flight limit saturation and fetch resumption once locks drop.
- DLQ write success, write failure, and duplicate handling.

## 23. Key Takeaways

Share Groups use record acquisition locks so multiple consumers can share records within a topic-partition. The Kafka 4.4 default lock is 30 seconds; an acquired record is not delivered to another consumer in the group. Consumers confirm via `ACCEPT`, yield for retry via `RELEASE`, discard poison records via `REJECT`, or extend ongoing work via `RENEW`.

Explicit acknowledgement allows per-record decisions but requires acknowledging every polled record before the next poll. Lock duration differs from session timeout and `max.poll.interval.ms`. Delivery count limits prevent poison messages from looping endlessly; delivery count is approximate. Share Groups have at-least-once semantics and do not guarantee ordering across batches, so side effects require idempotency. In Kafka 4.4, DLQs can be configured per KIP-1191 after upgrading feature `share.version=2`; DLQ payloads, ACLs, retention, and duplicates must be managed deliberately.

## References

- [Apache Kafka 4.4 – KafkaShareConsumer Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaShareConsumer.html)
- [Apache Kafka 4.4 – AcknowledgeType Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/AcknowledgeType.html)
- [Apache Kafka 4.4 – Group Configs](https://kafka.apache.org/44/configuration/group-configs/)
- [Apache Kafka 4.4 – Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/)
- [Apache Kafka – KIP-932: Queues for Kafka](https://cwiki.apache.org/confluence/display/KAFKA/KIP-932%3A+Queues+for+Kafka)
- [Apache Kafka – KIP-1191: Dead-letter queues for share groups](https://cwiki.apache.org/confluence/spaces/KAFKA/pages/373885564/KIP-1191%2BDead-letter%2Bqueues%2Bfor%2Bshare%2Bgroups)
- [Apache Kafka 4.4 – Upgrade Guide](https://kafka.apache.org/44/getting-started/upgrade/)
