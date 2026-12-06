# Pub/Sub, Group Processing, and Data Replayability

Apache Kafka supports the publish/subscribe (pub/sub) model: producers publish events to a topic, while interested applications subscribe to read that event stream. The key point is that Kafka organizes data into a partitioned log retained according to a retention policy. Each consumer group maintains its own reading progress, so multiple application groups can receive the same event stream and process it independently.

It is important to distinguish two ways consumer groups are used. Consumers sharing the same group ID divide partitions among themselves to scale processing for a single application. Consumers belonging to different group IDs act as independent subscribers; each group can read the entire topic stream at its own pace. This mechanism provides fan-out across systems and data replayability without requiring producers to resend events.

This lesson situates those mechanisms in the context of building event streaming systems with Apache Kafka, where Java and Spring Kafka are commonly used to emit, consume, process, and rebuild data from events.

## Learning Objectives

After this lesson, learners can:

- Explain pub/sub and how Kafka retains event streams within topics.
- Distinguish multiple consumers in the same group from multiple independent groups.
- Choose an appropriate group ID to share load or create a new subscriber.
- Explain offset, committed offset, consumer lag, and retention.
- Re-read data from the beginning or from a specific point within retained data.
- Plan safe replays, limit side effects, and protect running consumers.

## 1. How Does Pub/Sub Work in Kafka?

Pub/sub is a communication model in which the publisher does not need to know the specific receivers. Producers publish events to a topic; subscriber applications subscribe to the topic and read the events they care about. The producer does not need to call each consuming application directly.

In Kafka, brokers receive records from producers and append them to the topic's partitions. Consumers actively fetch data from brokers and manage their read positions via offsets. Thus, Kafka combines the pub/sub model with a distributed log that can be retained and re-read.

For example, an order service emits events into the `orders.events` topic. The billing service needs those events to update charge workflows; the analytics system needs them to aggregate revenue; the search service needs them to update indexes. All three applications care about the same event stream, yet they can process at different speeds and times.

~~~mermaid
flowchart LR
    P["Order Service<br/>Producer"] --> T["orders.events<br/>Kafka topic"]
    T --> B["Consumer group<br/>billing-service"]
    T --> A["Consumer group<br/>analytics-service"]
    T --> S["Consumer group<br/>search-indexer"]
    B --> B1["Billing consumers<br/>share partitions"]
    A --> A1["Analytics consumers<br/>independent progress"]
    S --> S1["Indexer consumers<br/>independent progress"]
~~~

A topic is a shared data stream. Each consumer group maintains its own read position, so one group reaching the end of the topic does not make data disappear for another group. Kafka does not delete a record immediately after a consumer finishes reading it; brokers retain data according to the topic's retention and cleanup policies.

This is a major difference from how a simple queue is conceptualized: a message being removed from a shared queue after being processed. In Kafka, multiple groups can read the same record independently for as long as the record remains in the log.

## 2. Same Group Shares Load, Different Groups Receive Independent Streams

A consumer group is a collection of consumers coordinating to read a topic. The group ID identifies the logical identity of a subscriber and serves as the key for Kafka to store reading progress.

### Consumers in the Same Group

Suppose a topic has three partitions and the billing application runs two instances with the same group ID, `billing-service`. Kafka assigns partitions to the group's members. One instance might receive partitions 0 and 1, while the other receives partition 2. The two instances share the workload of a single subscriber.

Within a consumer group, each partition is assigned to at most one consumer at a time. Therefore:

- Consumers within a group do not all receive every copy of a record.
- The total number of partitions limits how many consumers can actively process partitions in parallel within the group.
- If there are more consumers than partitions, some consumers will not be assigned any partition.
- When members join, leave, or fail, Kafka may perform a rebalance to reassign partitions.

For example, a topic has six partitions and a group has three consumers. If the assignment distributes evenly, each consumer receives about two partitions. If the group scales up to six consumers, each consumer can receive one partition. If it increases to eight consumers, at least two consumers will have no partitions to process in that assignment state.

Partition count, assignor algorithm, and group state determine actual assignments. Do not assume partitions are always distributed with absolute equality in every configuration.

### Different Groups

If the analytics service uses group ID `analytics-service`, it is an independent subscriber. This group has its own reading progress and can read all partitions of the topic, even if the billing group has already read them.

Similarly, `search-indexer` can read the same topic to update indexes. If the analytics system pauses for several hours, the billing group continues processing at its own pace. When the analytics system resumes, it continues from its committed offset if the corresponding data still remains in the log.

| Organization | What Happens | Appropriate Purpose |
|---|---|---|
| Multiple consumers with the same group ID | Share partitions and split the work of one subscriber | Scaling a single service horizontally |
| One consumer per distinct group ID | Each group has independent progress and reads the entire stream | Fan-out to multiple applications or processing purposes |
| Multiple instances of the same application with different group IDs | Each instance becomes a separate subscriber | Use only when every instance truly needs to receive every event |

A common configuration mistake is creating a different group ID for each replica of the same service. Instead of sharing load, each replica becomes an independent subscriber and can process every event. That increases broker load and can duplicate side effects in target systems.

For a service that needs horizontal scaling, replicas typically share a single stable group ID. For two applications that need to receive the same stream, each application uses its own group ID.

## 3. Group ID Is the Subscriber's Identity

The group ID ties reading progress to a specific consumption purpose. Choosing a group ID is therefore an architectural decision, not merely naming a configuration value.

Some practical rules:

- Use a stable group ID across replicas of the same service.
- Use different group IDs for applications with independent processing purposes.
- Separate development, testing, and production environments so they do not accidentally share progress.
- Do not generate a random group ID on every startup if you want to resume from committed offsets.
- Choose names that reflect the role, such as `billing-service`, `analytics-service`, `search-indexer`.

A new group ID is treated by Kafka as a new subscriber. If that group has no committed offset yet, where it starts reading depends on the `auto.offset.reset` setting. This is a useful mechanism for building a new consumer or rebuilding a read model, but it can also cause an application to re-read unexpectedly large amounts of data if a group ID is changed by mistake.

In multi-environment deployments, you can name them such as `billing-service-prod` and `billing-service-staging`. Naming conventions must be consistent across replicas within the same environment.

## 4. Offsets and Each Group's Reading Progress

Each record in a partition has an offset. The offset is the record's position within that partition log; it is not a topic-wide global sequence number and cannot be used to compare order between two different partitions.

A consumer group maintains separate committed offsets per topic-partition. Kafka stores this information in the internal `__consumer_offsets` topic. As a result, when a consumer restarts or the group rebalances, the new member can resume from the position the group committed.

The committed offset typically represents the next position to read. If the application successfully processed the record at offset 41 and committed offset 42, the next read starts at offset 42.

Example with a two-partition topic:

| Group | Partition 0 | Partition 1 |
|---|---:|---:|
| `billing-service` | committed offset 120 | committed offset 98 |
| `analytics-service` | committed offset 75 | committed offset 95 |
| `search-indexer` | committed offset 118 | committed offset 60 |

The table only illustrates that each group has its own progress. You cannot conclude that a group with a higher offset on partition 0 has processed more events across the entire topic, because each partition has its own write rate and history.

### Offset Commits and Record Processing

When you commit affects the possibility of losing or duplicating processing:

- If you commit before completing side effects, the application may crash after the commit and skip that record upon restart.
- If you complete side effects and then commit, the application may crash between the two steps; the record is re-read and side effects may repeat.
- Therefore, at-least-once processing typically requires idempotent operations or a deduplication mechanism in the target system.

For example, a consumer updates a database and then commits the offset. If the process stops after the database commit but before Kafka receives the offset commit, the record may be reprocessed. The application should have a unique event ID, an inbox/deduplication table, or business constraints so repeated processing does not produce additional side effects.

Kafka transactions can coordinate reading and writing between Kafka topics under appropriate configuration. If side effects occur in external systems such as a database, payment service, or API, consistency must be designed with those systems; merely enabling Kafka transactions does not automatically make an entire multi-system operation a single atomic transaction.

## 5. Retention Determines How Long Data Can Be Re-read

Kafka retains records according to topic policy, regardless of whether all consumer groups have read the records or not. For topics using time- or size-based deletion policies, brokers may delete old segments once retention conditions are met.

Two common settings:

| Setting | Meaning |
|---|---|
| `retention.ms` | Data retention duration under the retention policy |
| `retention.bytes` | Storage size threshold applied per partition per topic configuration |

For example, a topic with a seven-day retention allows subscribers to re-read data within that retention period, provided records have not been deleted earlier due to size limits. This is not a guarantee that every record always persists for a full seven days in all scenarios if a size limit is also active.

A consumer slower than the write rate can accumulate lag. If lag exceeds the retention window and old records have already been deleted, the group can no longer re-read that portion of data from Kafka. Therefore, retention must be chosen based on maximum expected outage duration, data generation rate, storage capacity, and replay needs.

### Delete and Compaction

Two common cleanup types serve different goals:

- `cleanup.policy=delete`: deletes old segments based on retention time/size. This is the common choice for event logs that need to keep history for a time window.
- `cleanup.policy=compact`: keeps the latest state per key by removing older records for the same key during compaction.

A compacted topic is not a complete archive of every event ever emitted. If you need to reconstruct the full transaction history, you cannot assume a compacted topic still contains every event. Tombstones can also be removed after the configured tombstone retention period.

Some topics may combine `compact,delete`, in which case both mechanisms affect what data remains readable. Before designing a replay, understand the topic's cleanup policy rather than looking solely at committed offsets.

## 6. Re-reading Data from the Beginning or from a Specific Point

Replay is the act of a consumer re-reading records that already exist in Kafka. There are two common ways to start a replay.

### Using a New Group ID

Create a new group ID for replay or data reconstruction purposes. If the group has no committed offset yet and `auto.offset.reset=earliest`, the consumer starts from the earliest offset still present in each partition.

This approach is usually safer for rebuilding read models because the existing production group continues to keep its own progress. You can run the new consumer to populate a new table or index, reconcile the results, and then switch the reading application to the rebuilt data.

Example reading a topic with Kafka CLI:

~~~bash
kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic orders.events \
  --group billing-replay-2026-11 \
  --from-beginning \
  --property print.key=true \
  --property print.partition=true \
  --property print.offset=true
~~~

For a group ID without offsets, `--from-beginning` asks to start from the earliest retained data. If the group ID already has valid committed offsets, the consumer resumes from those offsets; this flag does not automatically overwrite committed progress.

### Resetting Offsets of an Existing Group

You can reset the offsets of an existing group to re-read data. This operation affects that subscriber's progress. You must stop consumers in the group before resetting so they do not continue processing while offsets are being changed.

First, inspect the group's status:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group billing-service
~~~

Dry-run a plan to reset to the beginning of the topic:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group billing-service \
  --topic orders.events \
  --reset-offsets \
  --to-earliest \
  --dry-run
~~~

If the output matches the desired replay scope, execute by replacing `--dry-run` with `--execute`:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group billing-service \
  --topic orders.events \
  --reset-offsets \
  --to-earliest \
  --execute
~~~

Syntax and reset options may vary slightly by Kafka CLI version. Check `--help` on the installed version before operating. After resetting, restart the consumer group and monitor offsets, lag, processing errors, and side effects in target systems.

### auto.offset.reset Is Not an Offset Reset Command

The `auto.offset.reset` setting typically has these values:

| Value | Behavior When the Group Has No Valid Offset |
|---|---|
| `earliest` | Starts from the earliest readable offset |
| `latest` | Starts from the current end of the log and receives new records |
| `none` | Throws an error if no valid offset is found |

This setting is used only when there is no valid committed offset, such as a new group or an offset that has fallen outside the range of the remaining log. It does not automatically reset a group that already has valid committed offsets back to the beginning of the topic.

When old offsets have been deleted due to retention, a consumer may fall back to the reset policy to continue. Monitor this situation because automatically switching to earliest or latest may cause the application to re-read data or skip over expired data.

## 7. Spring Kafka Example: Multiple Subscribers Reading One Topic

Suppose the order service emits events into `orders.events`. Both the billing service and the analytics service need to receive these events.

Billing subscriber:

~~~java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderListener {

    @KafkaListener(
            topics = "orders.events",
            groupId = "billing-service"
    )
    public void handle(OrderEvent event) {
        // Validate state and process billing business logic.
        billingService.process(event);
    }
}
~~~

Analytics subscriber:

~~~java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class AnalyticsOrderListener {

    @KafkaListener(
            topics = "orders.events",
            groupId = "analytics-service"
    )
    public void handle(OrderEvent event) {
        // Update analytics metrics from the same event stream.
        analyticsService.record(event);
    }
}
~~~

The two listeners use different group IDs so their reading progress is independent. Each replica of the billing service must use the same group ID `billing-service`; replicas of the analytics service use `analytics-service`.

Basic consumer configuration for the billing service can be placed in `application.yml`:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: billing-service
      auto-offset-reset: earliest
      enable-auto-commit: false
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
~~~

The example only illustrates the main properties. With JSON deserialization, the application also needs to configure type mappings or trusted packages matching the data contract and Spring Kafka version in use. Spring Kafka manages commits via the listener container when auto-commit is disabled; choose the acknowledgement mode and exception handling strategy suitable for business requirements.

If you need to run an analytics rebuild, you can deploy a consumer with its own group ID, such as `analytics-rebuild-2026-11`, pointing to a new target datastore. Once complete and verified, the application can switch to the rebuilt datastore. Do not change a production group ID just to test a replay, because a new group ID may start re-reading the entire retention window.

## 8. Safe Replay and Controlling Side Effects

Replay helps recover read models, build indexes, audit data, or migrate schemas. However, re-reading records means consumer logic runs again. If that logic triggers side effects, replay can cause duplicate actions.

For example, a billing consumer receives `PaymentRequested` and calls a payment gateway. If you replay the entire topic with a new group and call the payment gateway again for each record, customers could be charged again. Kafka does not know that the side effect already occurred in an external system.

A controlled replay workflow should include:

1. **Define the purpose.** Is the replay to build a read model, fix data, test, or re-execute business logic? Each purpose requires a different side-effect policy.
2. **Choose the group ID.** Use a new group when running independently to preserve production progress; reset an existing group only when you understand the impact on that subscriber.
3. **Select the data scope.** Specify topics, partitions, offsets, or timestamps and verify that the data is still within retention.
4. **Select the target store.** Prefer building into a separate table, index, or environment and reconciling before switching over.
5. **Protect against side effects.** Use event IDs, idempotency keys, inbox/deduplication tables, or read-only modes to prevent repeated actions.
6. **Throttle the load.** Replay can generate heavy read load on brokers and heavy write load on target systems. Rate-limit consumption and monitor lag on active groups.
7. **Reconcile and finish.** Verify record counts, errors, business states, and data discrepancies before finalizing.

A unique event ID helps recognize the same event across multiple emissions or replays. The target system can store processed IDs and skip duplicate runs. However, deduplication storage must cover a window matching the replay window; if markers are purged too early, a late replay can still repeat side effects.

If replaying to build a read model, you can clear or recreate the target store and reload from Kafka. If replaying to repair production data, have a reconciliation plan, scope limits, and a recovery mechanism. Do not use replay as a substitute for controlled data migrations.

## 9. Monitoring Groups and Detecting Lagging Subscribers

An independent subscriber can lag behind other groups. This does not stop the remaining groups from reading, but if lag persists beyond retention, the slow subscriber can lose the ability to re-read older records.

Use the following command to inspect group progress:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group analytics-service
~~~

Useful columns include:

| Field | Meaning |
|---|---|
| CURRENT-OFFSET | Committed offset of the group |
| LOG-END-OFFSET | Current end position of the partition |
| LAG | Difference between log end offset and committed offset as calculated by the tool |
| CONSUMER-ID | Consumer member holding the assignment |
| PARTITION | Partition described by the row |

Lag is an indicator of unconsumed data measured by offset. It does not directly represent business time latency. If you need to know how long an event took from emission to processing, track business timestamps, record timestamps, and consumer processing timestamps.

When lag grows, examine producer throughput, partition count, consumer capacity, per-record processing time, rebalances, downstream errors, and resource limits. Do not just increase the consumer count: if partitions do not increase or a single partition is hot, adding consumers may not improve throughput.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Every consumer receives every record within the same group | Consumers in the same group share partitions; only different groups read the stream independently |
| Kafka deletes records after a consumer reads them | Records are retained per retention/cleanup policy, not per whether a group has read them |
| Changing the group ID just renames the application | A new group ID has independent progress and may start re-reading data per auto.offset.reset |
| `--from-beginning` always rewinds the group to the start of the topic | It only starts from earliest when the group has no valid offset; it does not overwrite existing committed offsets |
| auto.offset.reset always resets the group on startup | It applies only when no valid offset exists |
| Adding consumers always increases processing capacity | Partition count and assignment limit parallelism within a group |
| A compacted topic stores the full event history | Compaction retains the latest state per key, without guaranteeing all versions are kept |
| Replay is always safe because Kafka does not send duplicates | Replay intentionally re-reads records; external side effects may be executed repeatedly |

## 11. Practical Scenario: Adding an Analytics Subscriber Without Impacting Billing

A system has the `orders.events` topic with three partitions. The billing service runs two replicas in the `billing-service` group. The data team wants to add a subscriber to build revenue reports from historical data.

This can be rolled out in sequence:

1. Create the analytics consumer with a separate group ID, such as `analytics-rebuild`.
2. Configure it to start from earliest to read the data still retained in the topic.
3. Write results to a new reporting schema or table, without calling billing APIs again.
4. Monitor partitions, offsets, and lag of the analytics group while the billing group continues operating normally.
5. Reconcile order counts, total revenue, and cancellations/refunds against a verification data source.
6. Once the data meets requirements, switch reports to the new table and decide whether the analytics group will continue consuming new data using that same group ID or conclude the rebuild run.

In this scenario, a separate group ID gives the analytics subscriber independent progress. Kafka does not need the producer to resend events, and the billing service does not have to reset offsets or pause processing.

If retention no longer covers the full history needed for the rebuild, Kafka cannot supply the records that were already deleted. In that case, you must combine another storage source or a pre-designed snapshot/backfill process.

## 12. Pub/Sub and Replay Design Checklist

- [ ] Each subscriber application has its own group ID when independent progress is required.
- [ ] Replicas of the same application share a group ID to divide partitions.
- [ ] Group IDs remain stable across restarts and are separated by environment.
- [ ] Retention is sized sufficiently for outages and replay needs.
- [ ] Delete vs. compact topics are distinguished and historical limits of compacted topics are understood.
- [ ] Committed offsets and the scope of auto.offset.reset are understood.
- [ ] A dry-run preview and execution procedure exists for resetting offsets.
- [ ] Consumers process idempotently or use deduplication when records may be re-read.
- [ ] Replays have a dedicated target store, rate limits, and result reconciliation.
- [ ] Lag is monitored per group and per partition.

## Conclusion

Pub/sub in Kafka enables one topic to serve multiple independent subscribers. Consumers in the same group divide partitions to scale an application; different groups have separate offsets and can read the same stream at their own pace. Replayability comes from Kafka retaining logs according to retention, combined with consumer group offset and replay mechanisms. To use this safely, choose group IDs for the right purpose, understand retention limits, manage offset commits, and protect against side effects when reprocessing data.
