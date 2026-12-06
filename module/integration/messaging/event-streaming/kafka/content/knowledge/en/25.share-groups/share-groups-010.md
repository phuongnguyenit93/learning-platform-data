# Choosing Share Groups vs. Consumer Groups by Business Requirements

## Choosing a Consumption Model by How Work Is Processed

Kafka has two primary consumption group models:

- **Consumer group** divides partitions among consumer members. Within the same group, each partition is assigned to at most one consumer at a time.
- **Share group** allows multiple consumers to share records from the same partition concurrently. The broker grants a record to a consumer using a time-bounded acquisition lock; the consumer acknowledges each record after processing.

Both models allow multiple instances to work concurrently on a topic, but serve two different goals. Consumer groups fit event streams needing order preserved within a partition, key-based processing, and offset-based progress tracking. Share groups fit work queues of independent records that can be processed in parallel and acknowledged/retried per record.

Do not choose a share group merely to increase the number of consumers. If business logic depends on event order, sequential per-aggregate state, or offset-based replay, consumer groups are usually the better choice. If each record is an independent work item with varying processing times and needs distribution to available workers, share groups have a clear advantage.

## 1. Consumer Group: Dividing Partitions Among Consumers

### 1.1 How Distribution Works

Consumer groups are Kafka's traditional consumption model. Consumers with the same `group.id` join a group; the group coordinator and partition assignor allocate partitions among members.

Suppose topic `orders` has 6 partitions and the group has 3 consumers:

```mermaid
flowchart TB
    T[orders topic: 6 partitions] --> G[Consumer group: order-projection]
    G --> C1[Consumer 1: P0, P1]
    G --> C2[Consumer 2: P2, P3]
    G --> C3[Consumer 3: P4, P5]
```

Each partition belongs to only one consumer member in the group at a time. One consumer can own multiple partitions; if consumers outnumber partitions, some consumers will have no partitions to process.

With 6 partitions, at most 6 consumers can simultaneously read the topic in the same group under the one-consumer-per-partition model. Scaling consumers past this level adds no useful parallelism for the topic.

### 1.2 Per-Partition Ordering

Kafka stores records in offset order within each partition. Because one consumer member owns a partition and reads in offset order, the application can process events sequentially within the partition to preserve ordering.

Suppose the producer uses `orderId` as the key:

```text
P2:
offset 100: OrderPlaced(order-42)
offset 101: AddressChanged(order-42)
offset 102: OrderPaid(order-42)
```

All three events for `order-42` are written to the same partition, and the consumer can process them in offset order. Kafka does not guarantee global order across different partitions.

This ordering also depends on how the application processes records. If a listener receives records, pushes them to a thread pool, and commits offsets when later tasks finish before earlier ones, the application can break ordering itself or commit past unfinished records. To preserve ordering, process sequentially within a partition or manage completion/offsets carefully.

### 1.3 Offsets and Replay

Consumer groups persist consumption progress per partition in `__consumer_offsets`. Applications can commit automatically or manually and can seek/reset offsets to replay data when needed.

Example:

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-projection");
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());

try (KafkaConsumer<String, String> consumer =
             new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("orders"));

    while (true) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> record : records) {
            processOrderEvent(record);
        }

        consumer.commitSync();
    }
}
```

This illustrates a consumer group with sequential processing and post-batch commits. Production requires exception handling, shutdown handling, rebalance callbacks, and ensuring side effects succeed before committing offsets.

### 1.4 When Is a Consumer Group Appropriate?

- Processing events in order within each partition.
- Maintaining state by key or aggregate.
- Using Kafka Streams, Kafka Connect, or offset-based pipelines.
- Needing offset-based replay and read-position control.
- Each partition having a relatively steady sequential processing stream.
- Leveraging scalability by increasing partitions and matching consumers.

## 2. Share Group: Sharing Records Among Workers

### 2.1 How Distribution Works

A share group is another group type in Kafka. Multiple share consumers in the same group consume records from subscribed topics concurrently. A single partition can be processed by multiple consumers in the share group; consumers can outnumber partitions.

Consumers within the same share group share work: a single record is delivered to one member at a time. If two independent systems both need to receive every record, create two separate group IDs. Each share group or consumer group is an independent logical subscriber; a share group does not broadcast to every worker inside the same group.

Suppose topic `image-jobs` has only 2 partitions but 5 workers:

```mermaid
flowchart TB
    T[image-jobs topic: 2 partitions] --> G[Share group: image-workers]
    G --> C1[Worker 1]
    G --> C2[Worker 2]
    G --> C3[Worker 3]
    G --> C4[Worker 4]
    G --> C5[Worker 5]
    C1 -. records from P0/P1 .- T
    C2 -. records from P0/P1 .- T
    C3 -. records from P0/P1 .- T
    C4 -. records from P0/P1 .- T
    C5 -. records from P0/P1 .- T
```

Workers do not exclusively own a partition. The broker hands an available record to one member and holds a time-bounded acquisition lock. While a record is locked by one consumer, it is not handed to another consumer in the same share group.

The goal is to distribute work by record rather than forcing active worker counts to be capped by partition counts.

### 2.2 Record Acquisition Lock

When `KafkaShareConsumer.poll()` receives a record, the broker marks the record as `Acquired` for that consumer and starts an acquisition lock timeout. Under Kafka 4.2 default settings, the lock is typically 30 seconds; it can be adjusted via group config `share.record.lock.duration.ms` within broker-allowed bounds.

The consumer can:

- `ACCEPT`: processing succeeded; the record is confirmed.
- `RELEASE`: processing did not succeed yet, but can be retried; the record returns to available if it has not hit the delivery attempt limit.
- `REJECT`: the record cannot be processed; it is not automatically redelivered like a temporary error.
- `RENEW`: extends the acquisition lock while still processing; available since Kafka 4.2.

If the consumer crashes or fails to confirm before the lock expires, the record can return to available and be delivered to another worker. This allows work to continue even when a worker fails.

### 2.3 Record Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Available
    Available --> Acquired: Share consumer receives record
    Acquired --> Acknowledged: ACCEPT
    Acquired --> Available: RELEASE or lock expired
    Acquired --> Archived: REJECT or delivery attempts exhausted
    Acknowledged --> [*]
    Archived --> [*]
```

`Archived` means the record is no longer automatically redelivered within the share group under delivery attempt policies. Do not equate this state with a DLT topic. If failed records must be stored for investigation/replay, the application needs appropriate storage and recovery workflows.

### 2.4 Delivery Attempts and Poison Records

The broker counts how many times a record is acquired to keep a failing record from consuming workers endlessly. Broker config `group.share.delivery.count.limit` defaults to 5 in Kafka 4.2, within broker-bounded ranges.

Each time a record is re-acquired, its delivery count increments. Upon reaching the limit, the record can transition to `Archived` instead of continuing delivery.

Delivery count is a poison-message safeguard, not an exact auditing counter. Delivery state is stored durably via the share state mechanism, though updates do not provide exactly-once delivery-count accuracy in every situation. Never use delivery count for billing, business decisions, or as a substitute for event ID deduplication.

### 2.5 Share Groups Still Receive Data in Batches

Share groups confirm per record, yet the API is optimized for batch fetching and processing. A single `poll()` can return records from multiple subscribed partitions. Consumers can confirm records individually using explicit acknowledgement or confirm an entire batch as successful using implicit acknowledgement.

This is a key point: share groups allow splitting processing rights per record, which does not mean every RPC fetches only a single record.

## 3. Comparing Consumer Groups and Share Groups

| Criterion | Consumer group | Share group |
|---|---|---|
| Distribution unit | Partition | Record |
| Partition ownership | One member at a time | Multiple members can share a partition concurrently |
| Consumers vs. partitions | Active consumers capped by partitions | Can have more consumers than partitions |
| Progress | Offset per partition | Per-record state and acknowledgement |
| Confirmation | Commit offset | `ACCEPT`, `RELEASE`, `REJECT`, `RENEW` |
| Ordering | Read order within partition; app must keep processing sequential | No guarantee of record delivery order across batches/workers |
| Retries | Typically retry in consumer or retry topics/DLT | Release or lock timeout allows record redelivery |
| Poison records | Handled via error handlers/DLT and offset policies | Delivery attempt limit, reject/archive |
| Replay | Seek/reset offsets and re-read partition | Manages share-partition start offset; does not use `seek`/`position` like `KafkaConsumer` |
| Java API | `KafkaConsumer` | `KafkaShareConsumer` |
| Workload | Ordered event streams, stateful processing | Independent tasks, worker pools, per-record processing |
| Kafka Streams/Connect | Standard consumption model | Cannot switch merely by changing group config |

## 4. Choosing a Model by Business Requirements

### 4.1 Choose a Consumer Group When Ordering Matters

Consider an order lifecycle system:

```text
OrderPlaced -> PaymentAuthorized -> OrderPacked -> OrderShipped
```

Events with the same `orderId` must be processed in exact order to update the state machine. The producer uses `orderId` as the key to route events to the same partition. Consumer groups ensure a single consumer member processes that partition in offset order.

With a share group, `OrderShipped` could be picked up by one worker before `PaymentAuthorized` finishes on another worker. Retried records can also be redelivered after higher-offset records. The application would have to build sequence gates or state coordination to fix this, losing the simplicity of share groups.

Choose consumer groups for:

- Order lifecycles, account ledgers, and aggregate states.
- Event sourcing or projections needing sequential per-key event application.
- Stream processing requiring local partition-bound state.
- Consumers needing exact offset-based seek/replay.
- Kafka Streams and Kafka Connect pipelines.

### 4.2 Choose a Share Group When Each Record Is an Independent Job

Consider an image processing system:

- Each record contains an `imageId` and an image URL.
- Workers download the image, resize it, and store the output.
- Work for image A does not depend on the outcome of image B.
- Processing times vary per image.
- If a worker fails on an image, that image can be handed to another worker.

A share group fits because idle workers can pull the next available record from a partition with pending work, even when workers outnumber partitions.

Similar use cases:

- Sending independent emails or notifications.
- Document processing, OCR, thumbnails, and media transcoding.
- Generating reports per independent request.
- Running enrichment tasks with no order dependencies across records.
- Calling external APIs where each message is an isolated job.

### 4.3 Quick Decision Table

| Question | If Yes | Recommendation |
|---|---|---|
| Must events with the same key be processed sequentially? | Yes | Consumer group |
| Can records be processed independently and finish in any order? | Yes | Share group |
| Need more workers than partitions? | Yes | Share group |
| Need per-partition offset commit/replay? | Yes | Consumer group |
| Should a failing record avoid blocking later records? | Yes | Share group |
| Need stateful per-partition processing? | Yes | Consumer group |
| Want per-record retries via `RELEASE`/lock timeout? | Yes | Share group |
| Need Kafka Streams or Kafka Connect? | Yes | Consumer group |

If answers conflict, identify the most critical business invariant. Ordering, idempotency, and replay usually outweigh simply adding more workers.

## 5. Ordering: The Biggest Trade-Off of Share Groups

### 5.1 Consumer Groups Preserve Partition Order

With a consumer group, records in a partition are read in ascending offset order. If the consumer processes sequentially, per-partition business order is preserved:

```text
offset 100 -> process 100 -> commit
offset 101 -> process 101 -> commit
offset 102 -> process 102 -> commit
```

One partition might process slower than others, but events in the same partition are not processed concurrently by multiple consumer members.

### 5.2 Share Groups Prioritize Sharing Over Ordering

Suppose a topic has only one partition:

```text
Consumer A receives offsets 100-109
Consumer B receives offsets 110-119
Consumer B processes and ACCEPTS 110-119
Consumer A crashes before confirming 100-109
```

When the lock expires, offsets 100-109 return to available and are redelivered. Another worker can process them after 110-119 have already finished.

Thus, offsets delivered to a share group do not necessarily increase monotonically across polls or workers. Records within the same batch of a share-partition are returned in ascending offset order, yet there is no offset order guarantee across batches.

### 5.3 When Can Ordering Still Be Handled in the Application?

If a workload needs partial ordering, include `aggregateId` and `sequence` in the payload, and then:

- Allow processing only the next sequence for that aggregate.
- Store sequence checkpoints in the database.
- Place early-arriving events into a bounded buffer.
- Avoid applying side effects if preceding events are still missing.

However, this requires state coordination, retries, and gap handling. If ordering is a core requirement across all events sharing a key, consumer groups are usually simpler and more suitable.

## 6. Acknowledgements and Retries in Java ShareConsumer

### 6.1 Using KafkaShareConsumer

Share groups have their own API `KafkaShareConsumer`; never take a `KafkaConsumer` and simply change `group.id` or add a property expecting to turn a consumer group into a share group.

`KafkaShareConsumer` is not thread-safe. Only one thread at a time may invoke consumer methods; `wakeup()` is the exception and can be called from another thread. If parallel processing is needed, keep polling/acknowledgements/commits on the consumer thread and offload processing to a worker pool with clear result, lock, and timeout management.

Explicit acknowledgement example with Kafka 4.2:

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "image-workers");
props.put("share.acknowledgement.mode", "explicit");

try (KafkaShareConsumer<String, String> consumer =
             new KafkaShareConsumer<>(
                     props,
                     new StringDeserializer(),
                     new StringDeserializer())) {

    consumer.subscribe(List.of("image-jobs"));

    while (true) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(1000));

        for (ConsumerRecord<String, String> record : records) {
            try {
                processImageJob(record);
                consumer.acknowledge(record, AcknowledgeType.ACCEPT);
            } catch (TemporaryProcessingException exception) {
                consumer.acknowledge(record, AcknowledgeType.RELEASE);
            } catch (InvalidImageException exception) {
                consumer.acknowledge(record, AcknowledgeType.REJECT);
            }
        }

        consumer.commitSync();
    }
}
```

This is a skeleton example. In a real application, classify exceptions clearly; never treat every `Exception` as a permanent failure. If a temporary error is recoverable, `RELEASE` allows redelivery. If a payload is unprocessable due to a contract violation, `REJECT` stops infinite retries.

With explicit acknowledgement, every record returned in a `poll()` must be confirmed before calling the next `poll()`. Acknowledgements are sent to the broker upon calling `commitSync()`, `commitAsync()`, or on the next `poll()` per API semantics.

### 6.2 Implicit Acknowledgement

If `share.acknowledgement.mode` is omitted, the default is `implicit`. In this mode, the application does not call `acknowledge()`:

- Process the batch successfully.
- Call `commitSync()` or `commitAsync()` to confirm the batch's records.
- Or call the next `poll()` to confirm the previous batch per implicit semantics.

Implicit acknowledgement fits when the entire batch succeeds or fails together. If per-record error classification is needed, explicit acknowledgement is better.

Do not mix `implicit` mode with `acknowledge(record, type)` calls. The API rejects improper usage.

### 6.3 ACCEPT, RELEASE, and REJECT

| Acknowledge type | Meaning | Expected behavior |
|---|---|---|
| `ACCEPT` | Processing succeeded | Record is confirmed |
| `RELEASE` | Temporary error, can retry | Record returns to `Available` if below delivery limit |
| `REJECT` | Record cannot be processed | Record is not automatically redelivered as a temporary error |
| `RENEW` | Still processing | Extends the acquisition lock |

Do not use `RELEASE` for permanent data errors because the record will keep returning until it hits the delivery limit. Do not use `REJECT` for transient network glitches if you want another worker to retry.

### 6.4 Handling Long Processing Times with RENEW

If a job frequently runs longer than the acquisition lock, `AcknowledgeType.RENEW` can be used with explicit acknowledgement to extend the lock while processing. This mechanism is available starting in Kafka 4.2.

The consumer must still call `poll()` regularly and send `RENEW` in the loop per API guidelines. If the worker stops polling or loses broker connectivity, the current delivery attempt can end and the record is redelivered.

Example acknowledgement call while a record is still being processed:

§§§java
consumer.acknowledge(record, AcknowledgeType.RENEW);
§§§

This is only one step inside a renewal loop; the application must continue polling on schedule, monitor acknowledgement callbacks/commit results, and eventually call `ACCEPT` or `RELEASE`/`REJECT` when the task finishes.

Do not renew infinitely. Renewing keeps other workers from processing the record, so if a job hangs or a worker stops making progress, it can reduce share group throughput. Set deadlines, business timeouts, and task cancellation mechanisms.

### 6.5 Lock Timeout Is Not a Transaction Timeout

An acquisition lock only controls record ownership within the share group. It does not roll back side effects already written to databases or external systems.

Example:

1. Worker calls a payment API and the API succeeds.
2. Worker crashes before sending `ACCEPT` for the record.
3. Lock expires, record is redelivered.
4. A new worker calls the payment API again.

Consumers need idempotency keys or downstream API deduplication. Share groups do not guarantee exactly-once side effects outside Kafka.

## 7. Delivery Guarantees, Duplicates, and Idempotency

### 7.1 Share Groups Have At-Least-Once Delivery Semantics

A record can be redelivered when:

- The consumer crashes before the acknowledgement is committed.
- The acquisition lock expires.
- The consumer calls `RELEASE`.
- A broker/connection error occurs during confirmation.

Therefore, the same event can arrive multiple times. Design idempotent consumers.

### 7.2 Using Event IDs to Deduplicate

If the payload contains an `eventId`, the consumer can store processed event IDs in the database in the same transaction as side effects:

```sql
CREATE TABLE processed_jobs (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

If the event ID already exists, the consumer skips repeating side effects yet still sends `ACCEPT` for the redelivered record. Both marker and side effects must commit in the same database transaction to avoid a "marked done but unfinished" state.

### 7.3 Delivery Count Does Not Replace Deduplication

Delivery count limits poison records, but is neither an event ID nor an exact business counter. Use `eventId` to identify logical records; use delivery count to observe approximate broker acquisitions and control retries.

### 7.4 Distinguishing Temporary Retries from Permanent Errors

| Error type | Example | Action |
|---|---|---|
| Temporary | Downstream API timeout, database unavailable | `RELEASE` or let lock expire per retry policy |
| Permanent | Schema mismatch, missing required field, invalid value | `REJECT` and save details for investigation |
| Long running | Prolonged video transcoding job | Bounded `RENEW` with deadline |
| Unknown outcome | API received request but client timed out | Look up via idempotency key before retrying |

Once a record is archived, monitoring and recovery processes are required. Do not assume Kafka automatically creates a DLT topic for every rejected record.

## 8. Replay and Consumption Starting Points

### 8.1 Consumer Group

Consumer groups use per-partition offsets. Applications can:

- Use `auto.offset.reset` when no committed offset exists.
- Use `seek()` to adjust the read position of a consumer owning a partition.
- Reset offsets using admin tools when the group is inactive.
- Replay by timestamp or offset per operational procedures.

### 8.2 Share Group

Share groups manage share-partition start offsets and acquired/acknowledged record states. They do not share the same `position()`/`seek()` model as `KafkaConsumer`.

In Kafka 4.2, group config `share.auto.offset.reset` supports:

- `latest`: start from the end of the log; this is the default.
- `earliest`: start from the beginning of retained log data.
- `by_duration:<duration>`: start from a duration back from the current time, in ISO-8601 format.

Resetting/altering share-group offsets requires using admin APIs built for share groups while the group is in an appropriate state. Do not run `kafka-consumer-groups --reset-offsets` as if a share group were a traditional consumer group; confirm the tool/API supports the right group type.

### 8.3 Replay Can Still Create Duplicates

Resetting the share-partition start offset or replaying from earliest can cause previously processed events to reappear. Consumers still need `eventId` deduplication and idempotent side effects.

If auditing or per-job replay is required, store event IDs, business status, and processing results in the business system. Do not rely on share group state as a complete audit log.

## 9. Kafka 4.x: Support Status and Compatibility

Share Groups were implemented under KIP-932 with these milestones:

| Kafka version | Status |
|---|---|
| Kafka 4.0 | Early access, experimentation only; do not use in production |
| Kafka 4.1 | Preview, for evaluation and testing; not recommended for production |
| Kafka 4.2 | Production-ready (GA) |

For production environments, use brokers/clients supporting stable Share Groups, at minimum Kafka 4.2. If using the 4.2 line, deploy the latest supported patch release; Kafka 4.2.1 fixed a critical deadlock bug in the 4.2.0 Share Group processing path. Brokers and clients must support compatible Share Group protocols; if a client calls an API absent on the broker, `UnsupportedVersionException` may be thrown.

The Java client uses the dedicated `KafkaShareConsumer` class in `org.apache.kafka.clients.consumer`. Never change `group.id` on a `KafkaConsumer` and expect share group semantics. The separate API design prevents accidentally switching a sequential consumer to a record-distribution model that can reorder work.

If using Spring for Apache Kafka, verify which framework version supports Share Consumers before designing the integration. Spring Kafka 4.0 added share consumer support; older versions may require managing `KafkaShareConsumer` manually or upgrading the framework. Do not assume changing `group.id` on `@KafkaListener` suffices.

## 10. Configuring and Operating Share Groups

### 10.1 Group IDs Must Be Chosen Separately

Consumer groups and share groups share the same group ID namespace in a cluster. A group ID already created as a consumer group cannot be reused to create a share group, and vice versa.

Adopt a naming convention indicating group type and workload, for example:

```text
cg-order-projection
cg-payment-ledger
sg-image-workers
sg-email-dispatch
```

Never share a group ID between two group types. If an application accidentally creates the wrong group type on first connection, admin operations for the other group type can fail.

### 10.2 Internal State Topic

Share groups use the internal topic `__share_group_state` to persist share-partition state durably. This topic is created when the cluster begins using share groups.

By default, the state topic uses replication factor 3 and requires at least 3 brokers. If a cluster has fewer than 3 brokers, Kafka 4.2 documentation requires setting both `share.coordinator.state.topic.replication.factor` and `share.coordinator.state.topic.min.isr` to 1 before starting to use share groups. This is a durability trade-off; apply it only after assessing broker-loss risk with a proper plan, never lower replication/min ISR in production merely to make the topic creatable.

Monitor replication, ISR, disk usage, and coordinator errors on `__share_group_state`. Never delete this topic to reset a share group; it holds delivery state needed to recover after broker/worker restarts.

### 10.3 Lock Duration and Acquired Record Limits

Settings to understand:

| Configuration | Role |
|---|---|
| `share.record.lock.duration.ms` | Duration a record is held by a consumer |
| `share.auto.offset.reset` | Starting point when share-partition has no state yet |
| `share.acknowledgement.mode` | Selects `implicit` or `explicit` acknowledgement |
| `share.isolation.level` | Selects how transactional records are read |
| `group.share.delivery.count.limit` | Delivery attempt limit for a record |
| `group.share.partition.max.record.locks` | Limit of acquired records per share-partition |

Actual bounds are enforced by the broker. Do not set lock duration overly long to mask hung workers; doing so delays redelivery and lowers resilience.

### 10.4 ACLs

Share groups use the `GROUP` resource type just like consumer groups. Typically:

- `READ` on the group to consume/acknowledge.
- `DESCRIBE` on the group to read group information.
- `READ` on subscribed topics.

Verify authorizers, principals, and ACLs on both groups and topics. Grant least privilege to workers; avoid superusers for job-processing services unless necessary.

## 11. Performance and Scalability

### 11.1 Consumer Groups Scale by Partition

If a topic has 12 partitions, a group can have at most 12 active consumer members owning partitions. To scale parallelism past this cap, consider increasing partition count while evaluating key distribution, ordering, and broker overhead.

### 11.2 Share Groups Scale by Worker and Available Records

Share groups can have more consumers than partitions because multiple workers share records from one partition. This helps when:

- Partitions are few while independent jobs are many.
- Processing time varies per record.
- Workers are frequently added/removed with load.
- You want a failing record not to block subsequent records.

Still, throughput does not scale linearly with workers. Brokers must manage acquisition locks, acknowledgements, and share state. Each partition also caps acquired records; if reached, new fetches may temporarily return no additional records from that partition.

### 11.3 Batching and Fetch Modes

Share consumers optimize to return batches aligned with record batches written to Kafka. This reduces overhead, though returned records can exceed `max.poll.records` in `batch-optimized` mode.

If strict caps on record counts or processing durations are needed, inspect `share.acquire.mode` for your client/broker version. `record-limit` mode controls record counts better at the cost of reduced batching/prefetch efficiency.

Never blindly increase `max.poll.records` while ignoring acquisition locks. Large batches can push processing past the lock duration, causing records to be redelivered while workers are still active.

### 11.4 Ordering Costs and Hot Keys

Share groups trade away the one-consumer-per-partition constraint to improve sharing. If business logic still requires key sequencing, build application-level ordering or revert to consumer groups.

If a single record represents a huge job occupying a worker for a long time, consider `RENEW`, splitting the job, or moving long execution to a worker system with its own leases. Never hold acquisition locks longer than needed.

## 12. Monitoring and Troubleshooting

### 12.1 Consumer Groups Should Monitor

- Consumer lag per partition.
- Partition assignments and active consumer count.
- Rebalance count/duration.
- Commit latency and commit failures.
- Processing latency, throughput, and retry/DLT rates.
- CPU, heap, GC, and downstream saturation.

### 12.2 Share Groups Should Monitor

- Counts of `Available`, `Acquired`, `Acknowledged`, and `Archived` records if exposed by metrics/version.
- Delivery attempts and redelivery rate.
- Acquisition lock timeouts and acknowledgement errors.
- p95/p99 processing time relative to lock duration.
- Acquired records per partition and lock limits.
- Share group lag/throughput.
- Health of `__share_group_state`, coordinator load, and replication.
- Participating worker count, heartbeat/session timeouts, and poll errors.

### 12.3 Common Scenarios

| Symptom | Possible cause | Resolution |
|---|---|---|
| Record appears multiple times | Lock expired, worker crashed, or `RELEASE` | Check processing time, lock duration, and idempotency |
| Record transitions to `Archived` | `REJECT` or exceeded delivery attempt limit | Inspect payload, exception, and replay procedure |
| Worker receives no more records | Record lock limit reached or no `Available` records left | Check acquired records and lock timeouts |
| ACK fails with `InvalidRecordStateException` | Lock expired or record no longer in `Acquired` state for member | Check processing duration and renewal |
| Ordering reversed | Multiple workers processing same partition plus redelivery | Verify whether ordering is needed; switch to consumer group if so |
| Share group fails to initialize | Incompatible broker/client or state topic creation failed | Check versions, replication factor, min ISR, and coordinator |
| Group ID reports wrong type | ID already created as the other consumer/share group type | Use a new group ID following naming conventions |

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using share groups for key-ordered events | Later events can finish before earlier ones | Use consumer groups or sequence gates |
| Thinking share groups broadcast | Expecting workers in one group to each receive every record | Understand it is work sharing; use separate group IDs per independent subscriber |
| Using `KafkaConsumer` for share groups | Offset/assignment API does not match share semantics | Use `KafkaShareConsumer` |
| Sharing the same group ID between consumer and share groups | Group type conflict | Create distinct group IDs with naming conventions |
| Using `RELEASE` for permanent errors | Poison records redelivered repeatedly | `REJECT` and use an investigation flow |
| Using `REJECT` for temporary errors | Records lose automatic retries | `RELEASE` if retryable |
| Not handling duplicates | Side effects execute multiple times | Event IDs and idempotent consumers |
| Lock duration too short | Records redelivered while worker is still processing | Measure p99, tune lock, or use `RENEW` |
| Lock duration too long | Slow redelivery when a worker dies | Choose lock aligned with SLAs and timeouts |
| Calling next poll with unfinished explicit ACKs | `IllegalStateException` | Acknowledge every record in the batch before next poll |
| Treating delivery count as strictly exact | Wrong retry/audit decisions | Use delivery count solely as a poison-message safeguard |
| Deleting `__share_group_state` to reset | Loss of share group state | Use share-group offset admin APIs per procedure |
| Enabling share groups on Kafka 4.0/4.1 production | Running early-access/preview non-GA features | Use Kafka 4.2+ for production |

## 14. Selection and Implementation Process

1. Determine whether each record is an event in an ordered stream or an independent job.
2. Document business invariants: per-partition/key ordering, idempotency, retries, and replay.
3. If sequential per-partition or per-aggregate order is needed, choose consumer groups.
4. If records are independent, worker pools exceed partitions, and per-record acks are needed, consider share groups.
5. Select Kafka version: Share Groups are production-ready from Kafka 4.2 onward.
6. Create new group IDs matching the group type; never reuse a group ID belonging to the other type.
7. Check broker configs and `__share_group_state` replication/min ISR before using share groups.
8. Grant ACLs for the group and topics.
9. For share groups, pick implicit/explicit ACK, lock duration, delivery limit, and `RELEASE`/`REJECT`/`RENEW` handling.
10. Design event IDs and idempotent side effects.
11. Test worker crashes, lock expiry, duplicate delivery, poison records, and broker restarts.
12. Monitor lag, processing time, redeliveries, archived records, and state topics.

## 15. Production Checklist

- Model chosen based on ordering and unit of work.
- Consumer groups used for ordered streams; share groups used for independent records.
- Do not confuse work sharing within one group with fan-out across multiple groups.
- Kafka brokers/clients run a stable Share Groups version.
- Distinct group IDs with no conflicts between consumer/share groups.
- `KafkaShareConsumer` used instead of `KafkaConsumer` when share group behavior is needed.
- Explicit/implicit acknowledgement configured consistently.
- Side effects complete before `ACCEPT` and use idempotency keys.
- `RELEASE`/`REJECT` classified by temporary vs. permanent errors.
- Lock duration fits p99 processing time; `RENEW` used only when needed.
- Delivery limits and `Archived` records have monitoring/investigation workflows.
- `__share_group_state` has proper replication and min ISR.
- Group/topic ACLs follow least privilege.
- Dashboards track lag, lock timeouts, redeliveries, ack errors, and archived counts.
- Tested worker crashes, broker failover, duplicates, and replays prior to production.

## Conclusion

Consumer groups distribute partitions exclusively among members, fitting event streams requiring in-partition ordering, stateful processing, and offset-based replay. Share groups distribute records across multiple workers sharing partitions, fitting independent jobs needing parallel processing and per-record acknowledgement/retry.

Share groups trade away some ordering for more flexible work sharing. Records can be redelivered after lock timeouts, delivery carries at-least-once semantics, and offset order is not guaranteed to increase monotonically across batches. Therefore, use event IDs, idempotent side effects, and clear `ACCEPT`/`RELEASE`/`REJECT` classification. If business logic requires per-key or per-aggregate order, choose consumer groups; if you need a worker pool for independent tasks, share groups are a strong choice on clusters running Kafka 4.2 or newer.

## References

- Apache Kafka KIP-932 — Queues for Kafka: https://cwiki.apache.org/confluence/display/KAFKA/KIP-932%3A+Queues+for+Kafka
- Apache Kafka 4.2 Upgrade Guide: https://kafka.apache.org/42/getting-started/upgrade/
- KafkaShareConsumer Java API 4.2: https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/KafkaShareConsumer.html
- AcknowledgeType Java API 4.2: https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/AcknowledgeType.html
- Apache Kafka 4.2 Group Configs: https://kafka.apache.org/42/configuration/group-configs/
- Spring for Apache Kafka — Share Consumer support: https://spring.io/blog/2025/10/14/introducing-spring-kafka-share-consumer/
