# Multiple Consumer Groups Processing the Same Event Source

A system often has multiple business domains that need to react to the same event. When an order is created, the billing service needs to record receivables, the analytics service needs to update metrics, and the notification service needs to send an email or message to the customer. These domains need to read from the same event source, yet their processing progress, speed, and deployment schedules are independent of one another.

Kafka solves this pattern through **multiple consumer groups subscribing to the same topic**. Each group maintains its own offsets and receives the full stream of records from the topic. Within a group, consumers share partitions to scale processing capacity. As a result, a single topic can serve multiple independent applications without creating a separate topic copy for each application.

This hands-on lab builds an `order-events` stream with three consumer groups: `billing-service`, `analytics-service`, and `notification-service`. You will create the topic, run consumers using Kafka CLI, publish events, scale the number of consumers in a group, observe offsets and lag, and then implement the same pattern using Spring Kafka.

## Objectives and Expected Outcomes

After completing this lab, you will be able to:

- Explain why multiple consumer groups can independently read the same topic.
- Distinguish between broadcasting across groups and load balancing among consumers within the same group.
- Create stable group IDs for each business application and scale the number of instances of an application.
- Observe offsets, lag, and member state per consumer group.
- Verify behavior when a group slows down, stops, or needs to replay data.
- Write Spring Kafka listeners with distinct group IDs and process records idempotently.

The expected outcome is that when a producer sends an event to `order-events`, all three groups receive that event. If you increase the number of consumers in `billing-service`, the consumers within the billing group divide the partitions among themselves, while `analytics-service` and `notification-service` continue receiving the event stream independently.

## 1. Model to Build

Suppose an e-commerce system emits an `OrderCreated` event. The `order-events` topic has three partitions and is written to by a producer. Three applications subscribe to the same topic using different group IDs:

| Consumer group | Responsibility | Independent progress |
|---|---|---|
| `billing-service` | Create receivables, verify payment, or advance the order to the billing step. | Billing group's offset. |
| `analytics-service` | Update order counts, revenue, and daily metrics. | Analytics group's offset. |
| `notification-service` | Send email, SMS, or in-app notifications. | Notification group's offset. |

```mermaid
flowchart LR
    P[Order service / Producer] --> T[(Topic: order-events\n3 partitions)]
    T --> B[Group: billing-service]
    T --> A[Group: analytics-service]
    T --> N[Group: notification-service]
    B --> B1[Billing consumer 1]
    B --> B2[Billing consumer 2]
    A --> A1[Analytics consumer]
    N --> N1[Notification consumer]
```

The topic is the shared event source. Kafka tracks the read position separately per consumer group and partition pair. Therefore, a record in the topic can be read once by each group according to that group's progress. Inside `billing-service`, the two consumers belong to the same group, so they divide the partitions between them. Both do not receive every record as two independent groups would.

Fan-out here does not mean Kafka creates an additional physical copy of the topic for each group. The groups read the same partition logs; independence comes from each group's read position and membership state. Under the at-least-once model, a group may still receive a record again if processing completes but the offset is not committed before a failure occurs.

### 1.1. Distinguishing Fan-Out and Load Balancing

| Subscription pattern | Behavior | When to use |
|---|---|---|
| Multiple applications using different group IDs | Each group reads the full topic stream at its own offset. This is fan-out at the consumer group layer. | Multiple independent business domains reacting to the same event. |
| Multiple instances sharing the same group ID | Instances divide the partitions among themselves; each partition at any given time is assigned to one consumer in the group. | Scaling processing capacity for the same business domain. |
| Each instance using its own group ID | Each instance becomes an independent group and reads the entire stream on its own. | Only when each instance truly needs an independent copy of the stream, not for scaling a typical service. |

The group ID naming rule is critical: replicas of the same service must share the same group ID; services with different business responsibilities must use different group IDs. If a random group ID is generated for each replica, every replica will receive all events and may execute the same business action multiple times.

### 1.2. Independent Offsets and Lag

Kafka stores committed offsets per consumer group and partition. If `billing-service` has committed the next offset as `120` in partition 0, that does not change the offset of `analytics-service` or `notification-service`. One group can be caught up to the end of the log while another group lags by many records.

The committed offset represents the next position to read. If the record at offset `119` has been processed successfully, the group commits `120`. Lag is typically calculated as log end offset minus committed offset; exact interpretation of the figures depends on group state and the inspection tool. Each group has its own lag on each partition.

## 2. Environment Setup and Topic Creation

This lab assumes a Kafka broker is running and reachable at `localhost:9092`. The commands below use `.sh` script names on Linux/macOS or inside containers. On Windows, substitute the corresponding `.bat` scripts in the `bin\windows` directory of your Kafka installation.

Create a topic with three partitions. For a local single-broker cluster, the replication factor must be `1`:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic order-events \
  --partitions 3 --replication-factor 1
```

Inspect the topic structure:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic order-events
```

The output should indicate that the topic has three partitions. In a multi-broker cluster, choose a replication factor suited to the broker count and data durability requirements; never set a replication factor higher than the number of available brokers.

If the topic already exists, there is no need to recreate it. Verify the correct cluster bootstrap server and partition configuration before proceeding. Avoid deleting topics containing data in shared environments just to rerun the lab.

## 3. Run Three Consumer Groups via Kafka CLI

Open three separate terminals. Each terminal runs a consumer on the same topic with a different group ID. Start the consumers before sending data to easily observe the new stream.

**Terminal 1 — billing:**

```bash
kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic order-events --group billing-service \
  --from-beginning \
  --property print.key=true \
  --property print.partition=true \
  --property print.offset=true
```

**Terminal 2 — analytics:**

```bash
kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic order-events --group analytics-service \
  --from-beginning \
  --property print.key=true \
  --property print.partition=true \
  --property print.offset=true
```

**Terminal 3 — notification:**

```bash
kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic order-events --group notification-service \
  --from-beginning \
  --property print.key=true \
  --property print.partition=true \
  --property print.offset=true
```

`--from-beginning` applies when the group has no valid committed offset yet. If the group already has an offset, the consumer resumes from its committed position; this flag does not automatically reset an existing group's offset.

Each command creates or joins a different group. The terminals may display the same records, yet each group maintains independent progress. Reading by the billing terminal does not cause the analytics or notification terminal to skip records.

## 4. Publish Events to the Topic

Open a fourth terminal and start the console producer in keyed mode. The first `:` separates the key and value; the JSON portion after the separator is kept as the value:

```bash
kafka-console-producer.sh --bootstrap-server localhost:9092 \
  --topic order-events \
  --property parse.key=true \
  --property key.separator=:
```

Enter the following events one per line:

```text
order-1001:{"eventId":"evt-001","type":"OrderCreated","orderId":"order-1001","amount":125000,"currency":"VND"}
order-1002:{"eventId":"evt-002","type":"OrderCreated","orderId":"order-1002","amount":250000,"currency":"VND"}
order-1003:{"eventId":"evt-003","type":"OrderCreated","orderId":"order-1003","amount":99000,"currency":"VND"}
order-1001:{"eventId":"evt-004","type":"OrderPaid","orderId":"order-1001","amount":125000,"currency":"VND"}
```

Observe all three terminals. Each group should display all four events, even though the interleaved order across partitions may differ. The same key `order-1001` is deterministically mapped by the default partitioner to the same partition as long as the partitioner configuration and partition count remain unchanged. Therefore, events for the same order can preserve ordering within that partition.

If a terminal does not receive data, verify the group ID, topic, bootstrap server, and consumer state before concluding that the producer failed to send. One group being stopped does not prevent the remaining groups from reading the topic; however, all groups still share broker resources and are subject to retention.

## 5. Scale Up Consumers Within the Same Group

Currently `billing-service` has one consumer. Open a fifth terminal and run an additional consumer with the **same** group ID:

```bash
kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic order-events --group billing-service \
  --property print.key=true \
  --property print.partition=true \
  --property print.offset=true
```

Kafka performs a rebalance in the `billing-service` group to distribute partitions between the two members. Depending on startup timing and assignment strategy, each consumer may receive one or more partitions. Since the topic has three partitions, the group can have at most three consumers simultaneously assigned at least one partition; if there are more than three consumers, some consumers will receive no partitions and will not consume records until the assignment changes.

Send additional events with different keys. Observe the two terminals belonging to `billing-service`: records are split by partition, and any specific record is processed by the member currently owning its partition. The `analytics-service` and `notification-service` groups continue receiving new events at their own pace.

What to confirm:

- Both billing consumers can receive records, but not every consumer receives every record.
- Every event is still read by the analytics group and the notification group.
- Adding a consumer to `billing-service` only changes the assignment within the billing group; it does not turn the other groups into members of this group.
- Increasing the number of consumers beyond the partition count does not increase useful parallelism for that topic within the group.

## 6. Inspect Groups, Offsets, and Lag

List the groups known to the broker:

```bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 --list
```

Inspect offsets and lag for the billing group:

```bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group billing-service
```

Repeat for `analytics-service` and `notification-service`. The output typically includes columns such as `TOPIC`, `PARTITION`, `CURRENT-OFFSET`, `LOG-END-OFFSET`, `LAG`, `CONSUMER-ID`, `HOST`, and `CLIENT-ID`. Exact column names or formatting may vary by Kafka version.

Compare the results:

1. The same topic and partitions appear across all three groups.
2. Each group has its own `CURRENT-OFFSET`.
3. Once all three groups finish processing, each group's lag can drop to `0`.
4. If you stop the analytics consumer while continuing to publish data, lag for `analytics-service` increases while the other two groups continue making progress.
5. When restarting the analytics consumer with the exact same group ID, it resumes from the group's committed offset provided the offset is still valid and the data remains within retention.

You can inspect members of the billing group using the following command on CLI versions that support the `--members` option:

```bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group billing-service --members --verbose
```

Do not compare offsets across groups as though they must always be equal. Each application has its own processing speed, duration, and commit policy. What matters is monitoring each group's lag against that group's own business requirements.

## 7. Experiment with a Slow Group and Replaying Data

### 7.1. Stopping One Group

Keep the producer running and stop the `analytics-service` terminal with `Ctrl+C`. Continue sending more events. Then run the describe command for all three groups.

The expected result is that lag for `analytics-service` increases while the billing and notification consumer groups continue processing. Restart the analytics consumer with its previous group ID. It will resume from its committed offset rather than re-reading the entire topic, provided the offset still exists.

This independence applies to progress and partition assignment. Groups still share the cluster, network, disk, quotas, topic retention, and broker capacity. A group that consumes too slowly can lose the ability to read old data if records expire under retention before the group catches up.

### 7.2. Creating a New Group to Read History

To test a new application receiving the historical data still retained in the log, start a consumer with a new group ID:

```bash
kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic order-events --group audit-replay-lab \
  --from-beginning \
  --property print.key=true \
  --property print.partition=true \
  --property print.offset=true
```

Because `audit-replay-lab` has no committed offset yet, the consumer starts from the beginning of the retained log. This is how you test fan-out for a new subscriber. It does not alter the offsets of the original three groups.

### 7.3. Resetting the Offset of an Existing Group

If you need to reprocess data in `analytics-service`, you can reset its offset to the start of the log. First, stop **all** consumers belonging to that group. Run a dry run first:

```bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group analytics-service --topic order-events \
  --reset-offsets --to-earliest --dry-run
```

Only execute once the dry-run output shows the right topic, partitions, and group:

```bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group analytics-service --topic order-events \
  --reset-offsets --to-earliest --execute
```

Restart the `analytics-service` consumer to re-read. Resetting offsets modifies the progress of this group alone; it can cause business logic to execute again. Only perform this in a lab environment or when you have a plan to handle duplicates. Do not reset an active group and do not run a reset command on a production group without evaluating side effects.

## 8. Implementing Multiple Groups with Spring Kafka

In a Spring Boot application, you can define multiple `@KafkaListener` methods subscribed to `order-events` using different `groupId` values. Each listener container participates in an independent consumer group.

Minimal configuration example for string payloads:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      auto-offset-reset: earliest
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
```

Do not set a single global group ID in the shared configuration if listeners in the application need to belong to different groups; specify `groupId` on each listener as shown below. If the application has only one logical subscriber, you can set `spring.kafka.consumer.group-id` as the default.

```java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventSubscribers {

    @KafkaListener(
        topics = "order-events",
        groupId = "billing-service",
        concurrency = "2"
    )
    public void updateBilling(ConsumerRecord<String, String> record) {
        System.out.printf(
            "billing partition=%d offset=%d key=%s value=%s%n",
            record.partition(), record.offset(), record.key(), record.value());
        // Invoke billing logic and persist result idempotently.
    }

    @KafkaListener(
        topics = "order-events",
        groupId = "analytics-service"
    )
    public void updateAnalytics(ConsumerRecord<String, String> record) {
        System.out.printf(
            "analytics partition=%d offset=%d key=%s%n",
            record.partition(), record.offset(), record.key());
        // Update analytics metrics.
    }

    @KafkaListener(
        topics = "order-events",
        groupId = "notification-service"
    )
    public void sendNotification(ConsumerRecord<String, String> record) {
        System.out.printf(
            "notification partition=%d offset=%d key=%s%n",
            record.partition(), record.offset(), record.key());
        // Send notification or create a notification job.
    }
}
```

`concurrency = "2"` instructs the billing listener to create two consumers within the `billing-service` group. The remaining two listeners each create one consumer by default. In real-world deployments, each business domain is usually placed in its own service or module for independent deployment, permissions, and scaling; combining them in one class here is solely to demonstrate `groupId` declarations.

If running multiple replicas of the billing application, all replicas must use the same `billing-service` group ID. Kafka will then distribute the group's partitions across the replicas and concurrent consumers. Do not append a pod ID or UUID suffix to the group ID per replica unless your goal is to create an independent subscriber for each instance.

### 8.1. Publishing Events with KafkaTemplate

The producer only needs to send once to the topic. Kafka delivers the same record to each consumer group subscribed to that topic:

```java
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(String orderId, String eventJson) {
        kafkaTemplate.send("order-events", orderId, eventJson);
    }
}
```

Using `orderId` as the key routes events for the same order to the same partition under the default partitioner. The producer does not need to send three copies for the three groups. If you need to check for send errors, inspect the future/callback returned by `send()` according to the Spring Kafka API version you are using and log publish failures appropriately.

### 8.2. Offset Commits and Idempotent Processing

The listeners above are illustrative examples for receiving records. In production applications, you must clearly define when a business operation is considered successfully processed and configure acknowledgment/commit accordingly. If a consumer completes a side effect but crashes before the offset is committed, Kafka may redeliver the record. Therefore, each subscriber must design its own idempotency mechanism.

For example, `billing-service` stores the applied `eventId` in an inbox table or ledger table with a unique constraint. When `evt-001` arrives again, the service checks whether the event has already been applied before creating a new entry. `analytics-service` can use an upsert or update aggregates keyed by event ID; `notification-service` can store a notification job with a unique key. Each group has different side effects and therefore needs deduplication tailored to its domain.

Multiple consumer groups do not automatically provide exactly-once guarantees for side effects in databases, email, or external systems. Kafka offsets and target system transactions must be coordinated according to the specific design; never assume each group will process a record only once.

## 9. Ordering, Partitions, and Throughput

Record ordering is guaranteed within a single partition. With `orderId` as the key, the producer typically places events for the same order in the same partition, allowing each group to observe those events in order within that partition. Different groups can process the same partition on different consumers, and each group follows the partition's log order when processing sequentially.

If a listener hands work off to a thread pool for asynchronous processing, the completion order of side effects may differ from the record arrival order. When business logic requires strict per-order ordering, serialize processing by key or use an order-preserving dispatching mechanism. Never assume Kafka preserves ordering for tasks that the application splits across multiple threads.

The number of partitions caps the maximum useful parallelism of a single consumer group for that topic. For example, a topic with three partitions allows a group to use at most three active consumers concurrently to read those partitions. Each group is assigned independently, so three groups can each have up to three active consumers without sharing offsets with one another. Increasing partitions affects key distribution and requires careful consideration when ordering is required.

## 10. Test Matrix and Expected Results

| Test | Action | Expected observation |
|---|---|---|
| Basic fan-out | Send an event while all three groups are running. | Every group reads the event. |
| Load balancing | Add a second consumer to `billing-service`. | Partitions are divided among billing group members; other groups still read everything. |
| Group independence | Stop `analytics-service`, continue publishing. | Analytics lag grows; the other two groups continue progressing. |
| Resume | Restart `analytics-service` with the old group ID. | Resumes from committed offset if the offset and data are still valid. |
| New subscriber | Start `audit-replay-lab` with `--from-beginning`. | The new group reads retained history; existing groups' offsets do not change. |
| Intentional replay | Stop analytics group and reset offsets to earliest. | Only the analytics group re-reads the data. |
| Scaling past partitions | Increase consumers in one group above three. | Some consumers are not assigned any partition and process no records. |
| Idempotency | Cause an event to be redelivered after side effect completion but before commit. | The subscriber does not produce duplicate business side effects. |

In each test, record the group ID, topic, partition, offset, consumer ID, and lag. Compare results across groups rather than watching only a single consumer terminal.

## 11. Common Pitfalls

| Symptom or misconfiguration | Cause | Resolution |
|---|---|---|
| Only one application receives events. | Applications accidentally share the same group ID and are splitting partitions. | Use distinct group IDs for independent business subscribers. |
| Every replica processes all events. | Each replica uses its own or a randomly generated group ID. | Use one stable group ID across all replicas of the same service. |
| A new consumer does not read history. | The group already has committed offsets or `auto.offset.reset` is `latest`. | Check committed offsets; use a new group or perform a controlled offset reset if replay is needed. |
| A slow group loses old data. | Records expired under retention before the group caught up. | Monitor lag, adjust processing capacity, and tune retention to match retention needs. |
| Adding consumers does not increase throughput. | Consumer count already equals or exceeds partition count, or the bottleneck is in business logic/downstream systems. | Evaluate partition count and processing latency before scaling further. |
| A group processes the same event multiple times. | Retries, crash before commit, or commit policy resulting in at-least-once delivery. | Design idempotency and review commit timing. |
| Group ID does not appear in list output. | The group has not committed offsets yet, is inactive, or the broker lacks displayable group metadata. | Start the consumer, verify the subscription, and check again after group activity. |
| Consumer fails to join the expected group. | Wrong bootstrap server, group ID config, or authentication/ACL errors. | Check cluster settings, client config, topic read permissions, and group permissions. |

## 12. Extended Exercises

1. Add a `fraud-detection` group to detect anomalous transactions. Verify that this group reads all events without changing the offsets of the three existing groups.
2. Increase the topic to six partitions in a separate lab environment. Run three consumers in `billing-service`, then observe assignment and lag.
3. Stop `notification-service` for a period of time, continue publishing, and then restart it. Evaluate whether the current retention is sufficient for the group to catch up.
4. Intentionally make `billing-service` process an `eventId` twice. Add an inbox table or unique constraint so the side effect is applied only once.
5. Change the group ID of a subscriber in a lab environment and observe the new group's behavior with `auto.offset.reset=earliest` versus `latest`.
6. Test different keys and identical keys, recording partitions to explain how keys impact ordering and load distribution.

## 13. Completion Checklist

- [ ] Topic `order-events` has three partitions and is properly described.
- [ ] Three consumer groups have distinct group IDs and subscribe to the same topic.
- [ ] An event sent by the producer is read by all three groups.
- [ ] Two consumers in `billing-service` divide the partitions between them.
- [ ] Confirmed that stopping one group does not alter other groups' offsets.
- [ ] Observed independent committed offsets and lag for each group.
- [ ] Tested creating a new group to read history and understand retention limits.
- [ ] Understood the requirement to stop a group before resetting its offsets.
- [ ] Spring Kafka listeners specify the appropriate group ID per subscriber.
- [ ] Side effects of each subscriber have an appropriate idempotency mechanism.
- [ ] Identified keyed ordering requirements and partition-level parallelism limits.

## 14. Self-Check Questions

1. Why can three different consumer groups read the same record in `order-events`?
2. If two instances of `billing-service` use two different group IDs, what happens?
3. Does the offset of `analytics-service` change when `billing-service` commits? Explain.
4. If a topic has three partitions, what happens when a group has five consumers?
5. Is a group stopped for two hours guaranteed to re-read all records upon restart? What factor determines this?
6. Why is `--from-beginning` not equivalent to resetting offsets for a group that already has committed offsets?
7. What needs to be done to prevent duplicate side effects when a consumer receives an event again?
8. When should you create a new group ID versus keeping the existing group ID?

## Conclusion

Multiple consumer groups allow independent business domains to consume the same Kafka event source. Each group tracks its own offsets and lag, while consumers within the same group divide partitions to scale processing. Proper design of group IDs, keys, commit policies, retention, and idempotency enables a system to both fan out events to multiple subscribers and scale each subscriber independently according to its needs.
