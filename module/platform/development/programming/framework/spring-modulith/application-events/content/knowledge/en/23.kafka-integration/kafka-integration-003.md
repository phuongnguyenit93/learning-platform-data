# Kafka Consumer Groups

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help Spring Modulith modules communicate through business events, reducing direct coupling and protecting module boundaries. When events are externalized to Kafka, the consumer group determines how multiple instances of an application read a topic together and share work. Understanding groups, partitions, and offsets properly helps you deploy consumers that are scalable, resilient to failures, and preserve business consistency.

A consumer group represents a group of consumers cooperating to read data from a topic. Within the same group, Kafka distributes partitions across active consumers; each partition is assigned to at most one consumer in that group at any given time. Another group can read the same topic independently of the first group. Therefore, the group ID both identifies a logical subscriber and determines how Kafka manages that subscriber's offsets.

## 1. What Is a Consumer Group?

Kafka stores messages in topics, and each topic is split into one or more partitions. Consumers read records from partitions. When multiple consumers belong to the same group, Kafka coordinates partition assignment so instances share the workload.

For example, the topic orders.events has three partitions. Three instances of the Inventory service join the group inventory-service. Kafka can assign one partition to each instance. When a fourth instance is added, the new instance may not receive any partition because there are more consumers than partitions.

| Component | Role |
| --- | --- |
| Topic | Stream of records written to Kafka by producers. |
| Partition | Unit of storage and ordered record distribution within a topic. |
| Consumer | Process that reads records from one or more partitions. |
| Consumer group | Group of consumers sharing topic reading and offset tracking. |
| Group ID | Stable identifier for a logical subscriber. |
| Offset | Position of a record within a partition that a group has read or committed. |

A consumer group is not a separate queue containing copies of messages. Groups read the same topic log while maintaining independent progress. A record in a topic can be processed separately by the Inventory group, Analytics group, and Notification group.

## 2. Same Group vs. Different Groups

The distinction between sharing a group and using separate groups determines whether events are load-balanced or processed independently by multiple applications.

| Configuration | Outcome |
| --- | --- |
| Multiple consumers with the same group ID | Share partitions and workload of the same subscriber. |
| Each application has its own group ID | Each application reads the entire record stream at its own pace. |
| Multiple instances with the same group ID | Scale up the processing capacity of a single application. |
| Multiple groups reading one topic | Each group receives an independent stream of records, suited for different business purposes. |

For example, Inventory and Analytics both need to receive OrderConfirmed. Inventory has three instances, all using the group ID inventory-service. Analytics uses the group ID analytics-projection. Kafka splits partitions within the Inventory group; the Analytics group still receives all records from the topic with its own offsets.

~~~mermaid
flowchart TD
    T[Topic orders.events]
    T --> P0[Partition 0]
    T --> P1[Partition 1]
    T --> P2[Partition 2]
    subgraph G1[Group inventory-service]
        I1[Inventory instance 1]
        I2[Inventory instance 2]
        I3[Inventory instance 3]
    end
    subgraph G2[Group analytics-projection]
        A1[Analytics consumer]
    end
    P0 --> I1
    P1 --> I2
    P2 --> I3
    P0 --> A1
    P1 --> A1
    P2 --> A1
~~~

If you accidentally assign different group IDs to each Inventory instance, each instance becomes an independent subscriber and all of them can read the entire topic. The result is duplicate business processing. Conversely, if Inventory and Analytics share the same group ID, the two applications will split the partitions between them and each will miss part of the records. Choose the group ID based on the logical subscriber, not on hostnames or pod IDs.

## 3. Relationship Between Partitions and Consumer Count

Kafka assigns partitions to consumers within each group. Within one group, a partition belongs to at most one consumer at any point in time. One consumer can receive multiple partitions if there are fewer consumers than partitions.

Suppose a topic has six partitions:

| Consumers in Group | Typical Situation |
| --- | --- |
| 1 | One consumer reads all six partitions. |
| 2 | Each consumer can read three partitions. |
| 3 | Each consumer can read two partitions. |
| 6 | Each consumer can read one partition. |
| 8 | Two consumers may be left without any partition assigned. |

This is an illustrative example; the exact assignment depends on the partition assignor, active consumers, and group state. Increasing the number of consumers beyond the partition count does not increase parallel reading concurrency for the group. To increase parallelism, consider the partition count, consumer processing capacity, and business ordering.

Partition count also affects ordering. Kafka guarantees record ordering within a partition, not global ordering across partitions. If events for the same aggregate must be processed in order, producers typically use the aggregate ID as the message key so records with the same key land in the same partition. Consumers must still handle ordering carefully during retries or asynchronous processing.

## 4. Group ID and Offsets

An offset is a record's position within a partition. Kafka stores committed offsets per consumer group and partition pair. Because each group has its own offsets, subscribers can read the same topic at different paces.

For example, the Inventory group may have committed up to offset 120 on partition 0, while the Analytics group has only committed up to offset 95. This does not alter data in the topic; each group continues from its own saved progress.

An offset commit indicates the progress a consumer group has acknowledged to Kafka. If a consumer executes a database side effect and crashes before committing the offset, the record can be redelivered after the consumer restarts or the partition is reassigned. Therefore, event handling needs to be idempotent.

### auto.offset.reset

The auto.offset.reset property defines behavior when a group has no valid committed offset for a partition, such as a brand-new group or when old offsets have fallen outside retention. Common values:

- earliest: start from the earliest record still available in the partition.
- latest: start from new records written after the consumer joins.
- none: throw an error if no valid offset is found.

This setting does not automatically reset valid committed offsets for an active group. To replay previously read data, you need a controlled offset-reset procedure or a new group ID according to operational policy. Before replaying, evaluate the impact of duplicate processing on downstream systems.

## 5. Configuring Consumer Groups with Spring Kafka

In Spring Boot, the group ID can be configured in consumer properties:

~~~yaml
spring:
  kafka:
    consumer:
      group-id: inventory-service
      auto-offset-reset: earliest
      enable-auto-commit: false
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
~~~

The example above uses a JSON deserializer for illustration; real configurations must specify payload types, trusted packages, or type mappings according to the Spring Kafka version and the application's security policy. Do not broaden trusted packages arbitrarily when consumers receive data from external systems.

A listener can declare a group ID directly:

~~~java
@Component
class InventoryKafkaListener {

    @KafkaListener(
        topics = "orders.events",
        groupId = "inventory-service"
    )
    void on(OrderConfirmedPayload event) {
        // Handle event in the Inventory module.
    }
}
~~~

When groupId is declared in the annotation, that value is used for that listener and can override the default group ID in consumer properties. Keep configuration consistent in one place when possible so listeners within the same application do not accidentally join different groups.

A group ID name should remain stable across deployments and be identical across instances of the same subscriber. When you change the group ID, Kafka treats it as a new group with separate offsets. This can cause the consumer to re-read many records or read only new records depending on auto.offset.reset and existing offset metadata.

## 6. Listener Container Concurrency

Spring Kafka allows configuring concurrency on the listener container. Concurrency creates multiple consumer instances within the same application; Kafka remains responsible for assigning partitions to each consumer in the group.

~~~java
@KafkaListener(
    topics = "orders.events",
    groupId = "inventory-service",
    concurrency = "3"
)
void on(OrderConfirmedPayload event) {
    // Process a single record.
}
~~~

If a topic has three partitions and concurrency is set to three, the container can run up to three consumers reading in parallel. If the topic only has two partitions, the third consumer may remain idle without a partition assignment. Coordinate concurrency with partition count, CPU, database connection pools, and handler execution time.

Concurrency does not automatically make business logic thread-safe. Consumers can run concurrently and update different aggregates—or even the same resource if key/partitioning is misaligned. Protect invariants using transactions, optimistic/pessimistic locking, or appropriate synchronization mechanisms.

## 7. Rebalances and Group Membership Changes

The Kafka group coordinator monitors consumer group members. When a new consumer joins, an existing consumer leaves, heartbeats are missed, or partitions change, Kafka can trigger a **rebalance** to redistribute partitions.

During a rebalance, some consumers may temporarily pause receiving records. After the new assignment completes, consumers resume reading from committed offsets or positions determined by configuration. If a handler takes a long time and the offset has not yet been committed, the record may be reprocessed after the rebalance.

Common causes include:

- Scaling deployments up or down in instance count.
- Pods restarting, terminating, or losing network connectivity.
- A consumer failing to send heartbeats in time due to slow processing or blocked threads.
- Changing the topic's partition count.
- Timeout or poll settings misaligned with processing duration.

To reduce unnecessary rebalances, keep batch processing times within appropriate bounds, tune poll/heartbeat/session timeouts for your Kafka client version, close consumers cleanly on shutdown, and avoid holding listener threads in long blocking operations. Do not raise timeouts indefinitely to mask a hung handler.

## 8. Offset Commits and Acknowledgments

A consumer should only commit an offset after processing the record to the level of guarantee the business requires. If you commit before side effects complete, a subsequent error can cause the record to be skipped when the consumer restarts. If side effects complete but the offset is not committed, the record can be redelivered.

Spring Kafka provides acknowledgment modes through the listener container. With auto-commit disabled, the container can manage commits via the ack mode; the application can also use manual acknowledgment when explicit control over confirmation timing is genuinely required.

~~~java
@KafkaListener(
    topics = "orders.events",
    groupId = "inventory-service"
)
void on(
        OrderConfirmedPayload event,
        Acknowledgment acknowledgment) {

    inventoryService.reserve(event.orderId());
    acknowledgment.acknowledge();
}
~~~

The example above only illustrates acknowledging after the service succeeds. To use the Acknowledgment parameter, configure the container with the corresponding manual acknowledgment mode. If the service throws an exception, do not call acknowledge; Spring Kafka's error handler will apply the configured retry/recovery policy.

Committing an offset tracks consumer group progress, not a module's database transaction. Kafka transactions can coordinate consume-transform-produce and offset commits in certain architectures, but relational database side effects are not automatically part of the same Kafka transaction. For database side effects, use idempotency/inbox patterns or an appropriate integration design.

## 9. At-Least-Once Delivery and Idempotency

In many common consumer configurations, applications target at-least-once delivery: a record can be redelivered if processing succeeded but the offset was not committed. This avoids losing records from premature commits while requiring handlers to tolerate duplicates.

For example, Inventory receives OrderConfirmed and creates a reservation. If the reservation is created but the consumer crashes before committing the offset, Kafka can redeliver the event. If the handler creates a new reservation every time, stock will be reserved twice.

Measures to prevent duplicate processing:

- Carry a stable eventId in the payload or metadata.
- Store processed eventIds in an inbox/deduplication table with a unique constraint.
- Update the inbox record and business data within the same database transaction.
- Use a business key such as orderId and operation type when an action is allowed to happen only once.
- For external APIs, pass an idempotency key if the provider supports it.

Do not use an offset alone as a system-wide idempotency key, because an offset is only meaningful within one partition of a single topic and group. When an event is replayed through another topic or transformed, the offset may differ while the underlying business event remains the same.

## 10. Retries, Error Handlers, and Dead-Letter Topics

Failures when processing a record can be transient, such as database timeouts, or business errors, such as invalid data. Retry policies must distinguish error types, cap retry attempts, and define handling when processing cannot proceed.

In Spring Kafka, error handlers and backoff/recovery mechanisms can be configured on the listener container factory. Depending on configuration, records can be retried in the consumer, routed to a dead-letter topic, or handled by a recoverer. Dead-letter topics should preserve source metadata such as topic, partition, offset, exception, and failure timestamp to aid investigation.

Do not retry a poison record or schema-invalid payload indefinitely, as it can stall partition progress. When moving records to a dead-letter topic, define who is responsible for analyzing, fixing data, and replaying; replays must preserve the original eventId so idempotency continues to work.

One caveat is that in-place retries can affect processing order within a partition. If a failing record blocks the partition from advancing, subsequent records are delayed. If the error handler skips or diverts the failing record, business ordering can change. Choose a strategy based on domain ordering requirements.

## 11. Consumer Groups and Spring Modulith

Spring Modulith application events and Kafka consumer groups address two different communication scopes:

| Mechanism | Scope | Progress Tracking |
| --- | --- | --- |
| Spring application event | Listeners within the application's application context. | Internal dispatch; transactional listeners can be tracked by the Event Publication Registry. |
| Kafka consumer group | Consumers reading topics and partitions on Kafka. | Offsets committed per group and partition. |

Spring Modulith's Event Publication Registry tracks publications to internal transactional listeners; the registry does not replace the Kafka group coordinator and does not store Kafka offsets. Kafka groups manage partition assignment and topic read progress; they do not automatically manage business state across application modules.

If an application receives a Kafka message and then publishes an internal Spring application event, clearly define the boundary between the two mechanisms. The Kafka consumer can commit the offset after ingestion has been durably stored; internal listeners can then be tracked separately by the publication registry. Do not assume that committing the Kafka offset and completing all internal listeners form a single atomic transaction.

A common design is for the Kafka listener to validate the message, persist an inbox record or ingested state within a transaction, and then publish an internal application event once the data is recorded. If you need to guarantee no internal event is lost between database commit and publishing, use a transactional publication/outbox mechanism rather than relying solely on method-call order.

## 12. Testing Consumer Groups

Unit tests for handlers verify business logic and idempotency. Integration tests against real Kafka or an appropriate test container verify group IDs, partition assignment, offsets, rebalances, and retries.

Cases worth testing:

| Scenario | What to Verify |
| --- | --- |
| Two consumers in the same group | Partitions are divided across consumers; one partition is never simultaneously assigned to two consumers in the group. |
| Two different groups | Both groups read the full record stream with independent offsets. |
| New consumer joins | A rebalance occurs and uncommitted records may be redelivered. |
| Consumer restarts | Consumer resumes from committed offsets. |
| New group ID | Group tracks independent progress and starts according to auto.offset.reset. |
| Error handling | Records are retried or routed to a DLT per policy. |
| Duplicate delivery | Handler produces no duplicate side effects. |
| Keys and ordering | Records with the same key are processed according to business ordering requirements. |
| Multiple partitions | Concurrency and assignment align with partition count. |

Avoid writing tests that rely on fixed sleep durations to assume a rebalance or consumption has finished. Use consumer assignment callbacks, latches, conditions, or offset assertions with reasonable timeouts for more stable tests.

## 13. Observing and Operating Consumer Groups

Monitoring consumer groups requires watching membership state, partition assignments, and processing latency. Useful signals include:

- Whether the consumer group is stable or continuously rebalancing.
- Member count and number of partitions assigned per member.
- Consumer lag per partition and whether the trend is rising or falling.
- Record processing duration and exception rates by event type.
- Retry counts, records routed to dead-letter topics, and age of the oldest pending record.
- Most recent committed offset and last commit timestamp.

Consumer lag is the difference between the latest record position and the offset the group has committed or is processing, depending on the monitoring tool. Continuously growing lag can indicate producers outpacing consumers, slow handlers, stalled partitions, or overly frequent consumer group rebalances.

Logs should include group ID, topic, partition, offset, eventId, and correlationId. These fields help link Kafka listener failures to business events and internal processing steps. Do not log full payloads if they contain sensitive data.

When investigating a consumer that is not receiving records, check whether the group ID is correct, whether the topic has records and on which partitions, whether the consumer has assigned partitions, where current offsets sit, how auto.offset.reset applies, whether deserialization or authorization errors exist, and whether the listener is stuck retrying a failing record.

## 14. Consumer Group Design Checklist

- Each logical subscriber has a stable, distinct group ID.
- Instances of the same subscriber share the same group ID.
- Applications needing independent consumption use different group IDs.
- Partition count and concurrency are chosen based on load, ordering, and processing capacity.
- Message keys support partition distribution and per-aggregate ordering where required.
- Offsets are confirmed only after processing meets the chosen safety level.
- Handlers are idempotent with durable deduplication.
- Retries distinguish transient errors from unrecoverable ones; a DLT and replay process exist.
- Timeout, poll, and shutdown settings are tuned to reduce unnecessary rebalances.
- Consumer groups are monitored via lag, assignments, rebalances, and error rates.
- The boundary between Kafka offsets and the Spring Modulith Event Publication Registry is designed and observed separately.
- Integration tests cover multiple groups, multiple consumers, restarts, retries, and duplicate deliveries.

Consumer groups are the mechanism that lets multiple instances process a Kafka stream in a controlled manner. When group IDs accurately reflect logical subscribers, partitions match concurrency, offsets commit at the right time, and handlers are idempotent, applications can scale consumers while staying resilient. Combining lag monitoring, rebalance tracking, and dead-letter workflows ensures Kafka communication reliably supports event-driven architecture across modules.
