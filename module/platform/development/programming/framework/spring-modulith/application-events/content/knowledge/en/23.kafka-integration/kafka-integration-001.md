# Events and Kafka Topics

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help modules communicate through event contracts. When an event needs to be delivered to another application, Apache Kafka can serve as the transport platform. To integrate properly, you need to understand the relationship between business events, Kafka records, topics, partitions, and consumer groups. These concepts are related, though not synonymous.

Spring Modulith helps organize events at module boundaries and mark those that need to be externalized. Kafka provides distributed storage and a mechanism for distributing records to consumers. The application needs to connect the two parts with appropriate integration, while deciding on topic naming, key selection, payload serialization, delivery acknowledgment, and failure recovery.

## 1. Distinguishing Application Events, Kafka Records, and Topics

An **application event** describes something that occurred in the application's business domain, such as a confirmed order or a reserved inventory item. Events are typically represented by a Java class or record.

A **Kafka record** is the unit of data sent by a producer to Kafka. A record consists of a topic, partition, offset, key, value, timestamp, and headers. The value typically holds the serialized payload of the application event.

A **topic** is a named stream of records in Kafka. A topic is divided into one or more partitions for storage and parallel processing. Consumers read records from partitions by offset.

You can visualize the flow as follows:

~~~text
Business logic in module
        |
        v
Application event
        |
        v
Spring Modulith externalization
        |
        v
Logical target
        |
        v
Kafka integration / producer
        |
        v
Kafka topic
        |
        +---- partition 0
        +---- partition 1
        +---- partition 2
                 |
                 v
          Consumer group
                 |
                 v
     Event-consuming application
~~~

For example, when inventory successfully reserves stock, the Inventory module publishes a **StockReserved** event. That event can be consumed by an internal listener to update a projection, while also being externalized so the shipping system can read it and update the order status.

One event can produce multiple publications to different listeners. A Kafka topic can also hold multiple records of the same type or multiple event types if the contract and consumers are designed to distinguish them. Therefore, you should not treat the Java class name, event name, and topic name as the same concept.

## 2. Marking Events for Externalization in Spring Modulith

An event can be annotated with **@Externalized** to indicate that it needs to be forwarded outside the application:

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("inventory.stock-reserved.v1")
public record StockReserved(
    UUID eventId,
    UUID reservationId,
    String warehouseId,
    int quantity,
    Instant occurredAt
) {}
~~~

The string in **@Externalized** is the logical target of the externalization. The integration can map that target to a Kafka topic, or use it directly as the topic name if the active configuration specifies doing so. You should not assume every version or every integration automatically maps targets to physical topics using the same rule.

Keeping the logical target in the event contract decouples the domain from cluster names, brokers, or deployment environments. For example, the target **inventory.stock-reserved.v1** can be mapped to different topics across local, staging, and production environments via integration configuration.

The same event can still be handled by internal listeners:

~~~java
@Component
class StockReservationProjection {

    @ApplicationModuleListener
    void on(StockReserved event) {
        // Update projection within the application.
    }
}
~~~

Internal listeners and externalization serve two different boundaries. When pausing outbound Kafka publishing, you should not accidentally disable the producer or unrelated internal listeners.

To use Kafka, the application can choose a Kafka integration supported by Spring Modulith or build a custom adapter using Spring Kafka. Dependencies, auto-configuration, and bean declarations must match the versions of Spring Modulith and Spring Kafka in use. Check the documentation for your exact version before choosing specific configuration class names or APIs; the **@Externalized** annotation itself does not configure brokers, serializers, topics, or credentials.

## 3. Choosing Topic Boundaries and Names

Topics should represent the data streams that consumers need to subscribe to. Topic names typically include the domain, event type, and contract version:

~~~text
inventory.stock-reserved.v1
billing.payment-captured.v1
shipping.shipment-dispatched.v1
~~~

A good naming convention should:

- Include the owning domain so it is clear who is responsible for the contract.
- Use a meaningful, stable event name or business stream name.
- Include a version when making incompatible contract changes.
- Avoid embedding environment names, hostnames, or cluster names in the event type.
- Avoid overly generic names like **events** or **messages** that force consumers to guess the payload.

There are two common organizational approaches:

| Organizational Approach | Characteristics | When Appropriate |
|---|---|---|
| One topic per event type or business stream | Clear contract and access permissions, easy consumer configuration | Events have different schemas, retention, or ownership |
| One topic for multiple event types in the same domain | Fewer topics, groups related streams | An envelope contains event type/version and consumers can route safely |

If multiple event types share a topic, the payload needs fields identifying the event type and version. Consumers must handle unknown events according to a clear policy, such as logging and skipping, routing to quarantine, or stopping the consumer depending on severity. Do not deserialize every record into a single class based on the assumption that all payloads share the same structure.

Do not create a new topic per instance or per tenant without a clear operational requirement. A large number of topics increases the overhead of managing partitions, ACLs, retention, monitoring, and schema upgrades.

## 4. Partitions, Keys, and Record Ordering

A topic is divided into partitions. Each partition is an ordered log of its own records. Kafka guarantees read ordering within a single partition; Kafka does not guarantee global ordering across partitions of the same topic.

Producers typically send records with the same key to the same partition according to the active partitioner. Therefore, the key is a critical decision when events need to preserve ordering for a business entity.

For example, if you need to preserve ordering for events of the same reservation, you can use **reservationId** as the key:

~~~java
String key = event.reservationId().toString();

kafkaTemplate.send(
    "inventory.stock-reserved.v1",
    key,
    event
);
~~~

This is an example using Spring Kafka to send a record; the topic name here is the physical topic configured for the application. If ordering is needed per order rather than per reservation, use **orderId**. Choose the key based on the aggregate or entity that consumers must process in order.

| Key | Consequence |
|---|---|
| **orderId** | Events for the same order typically go to the same partition |
| **reservationId** | Events for the same reservation typically go to the same partition |
| **eventId** | Each event is typically more dispersed; does not preserve per-aggregate ordering |
| No key | Records can be distributed according to producer strategy; no business-level ordering guarantee |

High-cardinality keys generally help distribute load. If all records use a single fixed key, they will pile onto one partition and create a hot partition. Conversely, choosing a random key when per-aggregate ordering is required can scatter related events across different partitions.

When increasing the partition count, the mapping from keys to partitions can change. If the system relies on key-based ordering over the long term, increasing partitions must be treated as an operational change affecting ordering and planned accordingly.

## 5. Sending Events from the Producer

The producer converts an event into a Kafka record and sends it to a topic. With Spring Kafka, **KafkaTemplate** is a common API for sending messages. Illustrative adapter example:

~~~java
@Component
class StockReservedKafkaPublisher {

    private final KafkaTemplate<String, StockReserved> kafkaTemplate;

    StockReservedKafkaPublisher(
            KafkaTemplate<String, StockReserved> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    CompletableFuture<SendResult<String, StockReserved>> publish(
            StockReserved event) {

        String topic = "inventory.stock-reserved.v1";
        String key = event.reservationId().toString();

        return kafkaTemplate.send(topic, key, event);
    }
}
~~~

This example uses the Spring Kafka 3.x API, where the send operation returns a **CompletableFuture**. Serializers for the value and key must be configured so the Kafka producer can convert the object and key into bytes. If you use a different Spring Kafka version, the return type and configuration may differ.

The send call may return before the broker acknowledges that the record has been written. If the application needs to treat a publication as complete only after Kafka acknowledges it, the adapter must track the asynchronous result and propagate send errors along the appropriate handling path. Do not treat enqueuing a record into the producer's internal buffer as proof that the broker successfully received it.

In applications using externalization managed by Spring Modulith, the integration layer is responsible for connecting the logical target to the producer and determining when a publication is considered complete. If you write a custom adapter, ensure the Kafka send outcome is reflected in the listener's execution result or the corresponding publication mechanism. Do not mark a listener as successful as soon as the send call is initiated if a send failure can still occur afterward.

## 6. Producer Configuration and Send Durability

The producer has several settings that directly affect reliability:

| Setting | Role |
|---|---|
| **bootstrap.servers** | List of brokers for the producer to establish initial connections |
| **key.serializer** | Converts the key into bytes |
| **value.serializer** | Converts the payload into bytes |
| **acks** | Acknowledgment level the producer requires from brokers |
| **enable.idempotence** | Reduces duplicates caused by producer retries within the semantics Kafka supports |
| **retries** | Number of times the producer retries on retriable errors |
| **delivery.timeout.ms** | Upper bound on total time spent waiting for send and retries |
| **linger.ms** and **batch.size** | Controls batching and throughput |

An illustrative configuration for a producer prioritizing durability:

~~~yaml
spring:
  kafka:
    producer:
      acks: all
      properties:
        enable.idempotence: true
        delivery.timeout.ms: 120000
~~~

This is only a property example for Spring Boot/Spring Kafka; verify the bindings and appropriate values for your version. **acks=all** requires acknowledgment from all replicas currently in the ISR according to broker configuration. To achieve durability, pair it with an appropriate replication factor and **min.insync.replicas** on the topic/broker. Without proper replica configuration, acks=all alone does not guarantee the desired durability level.

Producer idempotence helps control duplicates arising from producer retries under Kafka's mechanism. It does not replace consumer-side idempotency, does not guarantee that a database side effect occurs only once, and does not make the entire business workflow exactly-once.

## 7. Consumer Groups and How Multiple Applications Read a Topic

Consumers read records from a topic by partition and track offsets to know which position has been processed. Consumers sharing the same **group.id** belong to one consumer group. Kafka distributes a topic's partitions among the consumers within the same group.

~~~text
Topic: inventory.stock-reserved.v1
  partition 0 ----> consumer A
  partition 1 ----> consumer B
  partition 2 ----> consumer C

Consumer group: inventory-projection
~~~

Within the same consumer group, a partition is assigned to only one consumer at a time. If there are more consumers than partitions, some consumers will remain idle without partitions to read. If there are fewer consumers than partitions, a single consumer may receive multiple partitions.

Two different consumer groups read the same topic independently:

~~~text
Kafka topic: inventory.stock-reserved.v1
        |
        +---- group: order-service
        |
        +---- group: analytics-service
        |
        +---- group: audit-service
~~~

Each group maintains its own offsets. Consequently, a single record can be processed independently by multiple applications. Do not share a group ID if the goal is for each application to receive all events. Share a group ID when instances belong to the same logical application and need to share load.

A Spring Kafka consumer can be declared as follows:

~~~java
@Component
class StockReservedConsumer {

    @KafkaListener(
        topics = "inventory.stock-reserved.v1",
        groupId = "order-service"
    )
    void on(StockReserved event) {
        // Handle event for order-service.
    }
}
~~~

This example assumes the consumer is configured with a JSON deserializer and the corresponding payload type. With multiple event types in the same topic, the consumer needs an explicit type mapping or envelope mechanism rather than forcing every payload into one class.

## 8. Offsets, Acknowledgments, and Delivery Semantics

A Kafka consumer tracks offsets to know the next record to read. The timing of offset commits determines whether a record can be re-read after a failure.

If you commit the offset before persisting business results, the process might crash after the commit but before writing to the database. The record will not be re-read on the next run, causing the side effect to be lost. If you write to the database before committing the offset, the record may be re-read and the side effect may repeat.

Therefore, a consumer must clearly design the boundary between business processing and offset commit:

1. Receive the record and identify the event ID.
2. Check whether the event has already been processed.
3. Record the event together with business state changes within an appropriate transaction.
4. Acknowledge/commit the offset only after the work is completed according to the chosen policy.

In many systems, consumers accept **at-least-once delivery** and use idempotency to handle duplicates safely. Kafka supports transactions and exactly-once modes for suitable Kafka-to-Kafka pipelines, but it does not automatically create an atomic transaction across Kafka and an external database or API.

An inbox table can use the event ID to prevent duplicate processing:

~~~sql
CREATE TABLE consumed_events (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Write to the inbox table and update business data in the same database transaction. If the insert encounters an existing key, the consumer can conclude the event was already processed and exit safely. Each logical consumer needs its own namespace so it does not block independent consumers.

## 9. Event Publication Registry and Kafka Delivery

The Spring Modulith Event Publication Registry tracks the delivery of application events to listeners. When the registry is configured with suitable persistence, the application can query and recover incomplete publications after failures or restarts.

When an externalization listener sends an event to Kafka, you must agree on the condition for marking a publication complete. For an adapter awaiting broker acknowledgment, the publication should only be considered complete after the send is confirmed under the chosen semantics. If sending fails, the error must propagate out to the listener so the publication remains incomplete and can be retried.

There is an important failure window: the broker may have already written the record, but the application stops before the registry records listener completion. Upon recovery, the same publication may be resent. Consumers must therefore still handle duplicates using an event ID or idempotency key. The registry helps the producer recover publications; inbox/idempotency protects business side effects on the consumer. The two mechanisms complement each other.

Do not confuse the Event Publication Registry with Kafka consumer offsets. The registry tracks publications on the producer/listener application side; offsets track a consumer group's read position in Kafka. They belong to two different boundaries and can progress independently.

## 10. Retries, Dead-Letter Topics, and Replay

There are two places where retries can occur:

- **Producer/externalization retry:** the application has not yet succeeded in sending the record or has not received acknowledgment from Kafka.
- **Consumer retry:** the application received the record but failed to process the payload or business logic.

Producer retries typically handle connection failures, temporary broker unavailability, or timeouts. For prolonged failures, use backoff, retry limits, and monitoring of incomplete publications. Do not retry too aggressively when the cluster is overloaded.

Consumer retries handle deserialization errors, dependency failures, or business exceptions. A common strategy is to route records that remain unprocessable after a set number of attempts to a **dead-letter topic (DLT)**. The DLT should preserve the original payload along with the key, important headers, source topic/partition/offset, failure timestamp, and concise error details.

~~~text
Main topic
    |
    v
Consumer
    |
    +---- processed successfully ----> commit offset
    |
    +---- transient error -----------> retry according to policy
    |
    +---- retries exhausted ---------> dead-letter topic
                                          |
                                          v
                                    Investigate / replay
~~~

Do not send every error straight to the DLT immediately. Transient errors can be retried; invalid data errors may require quarantine and intervention. If key-based ordering is a business requirement, retrying one record for a long time while continuing to process subsequent records can alter observed ordering. Choose blocking retries, retry topics, or a DLT based on ordering requirements and consumer processing capabilities.

Replaying from a DLT requires a controlled process. Keep the original event ID, record the reason for replay, and rely on consumer idempotency. Do not edit payloads directly in the DLT without an audit trail; if data correction is needed, create a new business event or a replay record with clear auditing.

## 11. Schemas, Serialization, and Versioning

Kafka stores bytes in record values. Producers and consumers must agree on how to interpret those bytes. Common choices include:

| Format | Characteristics |
|---|---|
| JSON | Human-readable and convenient to integrate; requires conventions for types, versions, date/time, and decimals |
| Avro | Explicit schema with a widely adopted schema registry ecosystem |
| Protobuf | Schema-defined messages supporting field evolution under its own rules |
| JSON Schema | Describes JSON structure and can be used to validate payloads |

If using JSON, define how **Instant**, **BigDecimal**, enums, nulls, and optional fields are represented. Do not let producers emit locale-dependent timestamps or represent currency as doubles without a contract. If using a schema registry, manage compatibility modes and schema registration workflows before producers emit new payloads.

A backward-compatible change can usually add optional fields with appropriate defaults. Changing field types, field meanings, time units, or currency scale can break existing consumers. For incompatible changes, version the event contract or topic, deploy new consumers first, and transition producers according to plan.

## 12. Topic Lifecycle, Retention, and Compaction

A topic is more than a name for sending messages. Topic configuration determines how long data is retained and how brokers manage the log:

- **Partitions:** maximum parallelism for a consumer group and load distribution.
- **Replication factor:** number of copies of each partition.
- **min.insync.replicas:** minimum number of replicas that must be available for certain acknowledgment levels.
- **Retention:** time or size limit for keeping data before Kafka deletes it under policy.
- **Cleanup policy:** delete based on retention or compact by key.

With the **delete** cleanup policy, old records are removed according to retention time/size. With **compact**, Kafka retains the latest value per key via compaction; compaction is not equivalent to storing full event history. Choose the policy based on data purpose. Event histories needing replay may require sufficiently long retention; topics used as state changelogs may suit compaction.

Do not increase retention without considering broker disk capacity, event production rate, and consumer replay capability. When a consumer is down longer than the retention period, it may no longer be able to read all old data. Recovery SLAs must account for actual topic retention.

## 13. Security and Observability

Producers and consumers should be granted least-privilege permissions per topic and consumer group. In production environments, configure TLS, authentication, and ACLs according to your Kafka cluster's mechanisms. Never log or embed credentials or secrets in source code, event payloads, or logs.

You should monitor the following metrics:

| Metric | What to Detect |
|---|---|
| Producer send failures | Failures sending to brokers |
| Producer request latency | Slow broker responses |
| Record send rate | Event throughput per topic |
| Consumer lag | Consumer falling behind new records |
| Rebalance count | Consumer group frequently changing partition assignments |
| Incomplete publications | Application-side events not yet completely externalized |
| DLT rate | Number of records requiring intervention |
| Oldest unprocessed record | Age of pending work |

Logs should include the event ID, logical target, topic, key, partition, offset, consumer group, and correlation ID when available. Do not log full sensitive payloads. For a replay or migration batch, include a change ID to query all related logs.

## 14. Testing the Event Path to Kafka

An integration test suite should verify the path from the event to the consumer, not just test a single message-sending method:

1. Publish an application event and verify it is externalized to the selected target.
2. Verify the target maps to the correct physical topic.
3. Inspect the key, payload, timestamp, and headers of the Kafka record.
4. Verify the consumer group receives the record and deserializes it to the expected type.
5. Send two events with the same aggregate key and verify ordering within the same partition as designed.
6. Simulate a producer failure to verify incomplete publications can be recovered.
7. Simulate a consumer finishing processing without committing the offset to verify duplicates are handled idempotently.
8. Test retries and the DLT with malformed payloads or temporarily unavailable dependencies.
9. Verify independent consumer groups can read the same topic without splitting records between each other.
10. Verify retention, replay, and access permissions in a production-like environment.

You can use an embedded test broker or Testcontainers for integration testing. In unit tests, mocking the transport only verifies mapping logic; it does not prove serializers, ACLs, partition assignment, or broker acknowledgments behave as intended.

## 15. Decisions to Finalize Before Production

Before sending events to Kafka, answer the following:

- Which events are externalized, and which module owns each contract?
- Where are logical targets mapped to physical topics?
- Does a topic hold a single event type or multiple event types?
- Which key preserves ordering per aggregate?
- What traffic volume and SLA determine partition count, replication factor, and retention?
- What acknowledgment level does the producer wait for, and how are timeouts handled?
- Which consumer groups need to receive every record independently?
- When do consumers commit offsets, and where is idempotency stored?
- Do retries, DLTs, and replays have an owner and a runbook?
- Are serializers, schema compatibility, ACLs, TLS, and dashboards ready?

When you clearly distinguish application events, logical targets, Kafka topics, and consumer groups, the application can externalize events while preserving module boundaries. Combining aggregate-based keys, versioned contracts, send acknowledgments, publication tracking, consumer idempotency, and monitoring makes the Kafka event pipeline scalable and resilient to failures.
