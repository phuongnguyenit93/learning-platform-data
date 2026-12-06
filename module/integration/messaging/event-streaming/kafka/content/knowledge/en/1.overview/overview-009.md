# Practical Roadmap from a Single Record to a Multi-Service System

Apache Kafka is an event streaming platform used to record, store, and distribute events among components within a system. Kafka fits when a business action needs to be observed by multiple services, when traffic grows over time, or when receivers need to process independently of senders.

We will start from a single record and progressively add producers, consumers, partitions, consumer groups, fault tolerance, and downstream processing services. Along the way, concepts such as topic, offset, replication, KRaft, retries, ordering, transactions, Kafka Connect, and Kafka Streams will be tied to a concrete scenario rather than appearing merely as a glossary list.

## 1. Starting from a Business Event

Suppose an online store has an order creation API. After a customer places an order, the system needs to:

- save the order;
- ask the payment service to authorize the transaction;
- ask the inventory service to reserve stock;
- send a notification to the customer;
- update sales reports.

If the API calls every service sequentially, response latency depends on the slowest service. One failing service can also fail the entire order-creation flow, even when saving the order already succeeded. Whenever a new service is added, the API's code must know about and call yet another destination.

With event-driven architecture, the order service emits an `OrderCreated` event after the order is created. Interested services subscribe to receive the event and process it at their own pace. The order service does not need to know how many consumers are reading that event.

```mermaid
flowchart LR
    A[Order API] --> B[(Order DB)]
    A --> C[OrderCreated event]
    C --> K[(Kafka topic)]
    K --> P[Payment service]
    K --> I[Inventory service]
    K --> N[Notification service]
    K --> R[Reporting service]
```

Kafka acts as the distributed event log in the middle. Producers write records into Kafka; consumers read records according to their offsets. Kafka retains records for a configured duration or storage limit, so consumers can re-read data when recovering or building a new consumer.

An event should describe what happened, such as `OrderCreated`, `PaymentAuthorized`, or `StockReserved`. Event names typically use the past tense to express that the event is a fact that has occurred. Events differ from commands: `ReserveStock` requests a service to perform an action, whereas `StockReserved` announces that the action has completed.

## 2. Data Model and Core Components of Kafka

A Kafka record consists of a key, value, timestamp, and optional headers. The key is commonly used to determine the partition; the value contains the event payload. Headers can carry information such as correlation ID, event type, or schema version.

| Component | Role | Practical Intuition |
|---|---|---|
| Broker | A Kafka server that stores and serves data | A cluster typically has multiple brokers to spread load and tolerate faults |
| Topic | A stream of records sharing a purpose or data type | For example, `orders.events` |
| Partition | An ordered log slice inside a topic | Enables parallel writes and reads |
| Offset | Position of a record within a partition | Consumers use offsets to resume from where they left off |
| Producer | Application writing records to a topic | For example, Order Service emitting `OrderCreated` |
| Consumer | Application reading and processing records | For example, Payment Service receiving new orders |
| Consumer group | Group of consumers coordinating to read a topic | Each partition is assigned to at most one consumer in the same group at a time |
| Replication | Maintaining partition copies across multiple brokers | Keeps partitions available when a broker fails |

### Topic, Partition, and Offset

A topic is the logical name of a data stream. Physical data is split into partitions. Each partition is an append-only log: new records are appended to the end of the log and receive an incrementing offset within that partition.

An offset is meaningful only within a single partition. A record at offset `12` in partition 0 has no ordering relationship with a record at offset `12` in partition 1. Kafka guarantees reading order within a partition, yet provides no global order across all partitions of a topic.

When a producer sends a record with a key, the partitioner usually selects a partition based on the key. Consequently, events with the same `orderId` can go to the same partition and be read in write order. This is the foundation for preserving the order of changes for the same order.

### Consumer Groups and Committed Offsets

Consumer groups allow multiple instances of the same application to share reading a topic. Kafka distributes partitions among consumers in the group. If a topic has six partitions, a group can run at most six consumers reading in parallel on that topic; excess consumers will not be assigned partitions.

Each group manages its own offsets. Thus, Payment Service and Reporting Service can read `orders.events` together with independent progress. When a consumer commits an offset, Kafka records the position from which the group can resume after a consumer restart. Committing too early can lose processing; committing too late can cause records to be reprocessed.

### Replication and KRaft

Each partition has one leader replica and may have follower replicas on other brokers. Producers and consumers normally interact with the leader; followers replicate data from the leader. If the leader fails, an eligible replica can be elected as the new leader.

The replication factor is the number of replicas per partition. For example, a replication factor of 3 means Kafka maintains three copies across three different brokers. `min.insync.replicas` specifies the minimum number of synchronized replicas required to accept writes when a producer uses `acks=all`. This configuration balances write availability under failure against data safety.

Modern Kafka versions use KRaft to manage cluster metadata and elect controllers via a controller quorum. KRaft replaces the earlier ZooKeeper-dependent architecture. In test environments, brokers can co-host the controller role; in large production clusters, separating the roles makes resource and failure management clearer.

## 3. Designing the Event Contract Before Writing Code

Producers and consumers may be deployed, released, and upgraded at different times. Therefore, the event payload is a contract between services. A good contract should include:

- `eventId`: unique identifier for detecting duplicate processing;
- `eventType` and schema version: specify the structure and meaning of the event;
- `occurredAt`: business occurrence timestamp, typically in UTC;
- a business key such as `orderId`: used as the record key when ordering must be preserved;
- `correlationId` or `traceId`: links logs and traces across services;
- payload containing the data consumers need to process, avoiding forcing consumers to call back to the producer just for basic fields.

Illustrative payload example:

```json
{
  "eventId": "evt-7f21",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-20T10:15:30Z",
  "orderId": "ord-1042",
  "correlationId": "req-a812",
  "total": 1250000,
  "currency": "VND"
}
```

Avoid putting passwords, access tokens, or unnecessary personal data into events. When evolving schemas, prefer backward-compatible changes so older consumers can still read new events—for example, adding optional fields with default values. In larger systems, use a Schema Registry with Avro, Protobuf, or JSON Schema to govern schemas, verify compatibility, and prevent each service from interpreting payloads differently.

## 4. First Step: Sending and Receiving a Record with Spring Kafka

Start with an `orders.events` topic, one producer, and one consumer. Locally, you can run Kafka in KRaft mode using Docker or a suitable Kafka distribution. With a single test broker, the topic's replication factor must be 1; only increase it to 3 when the cluster has at least three brokers.

Define the event as a Java record:

```java
package com.example.orders.events;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderCreated(
    String eventId,
    String orderId,
    Instant occurredAt,
    BigDecimal total
) {}
```

The producer uses `KafkaTemplate` to send the event. `orderId` is passed as the key so events for the same order are routed consistently:

```java
@Service
public class OrderEventPublisher {
    private static final String TOPIC = "orders.events";

    private final KafkaTemplate<String, OrderCreated> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderCreated> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(OrderCreated event) {
        kafkaTemplate.send(TOPIC, event.orderId(), event);
    }
}
```

The consumer receives events via `@KafkaListener`:

```java
@Component
public class PaymentEventListener {
    private final PaymentService paymentService;

    public PaymentEventListener(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @KafkaListener(
        topics = "orders.events",
        groupId = "payment-service"
    )
    public void onOrderCreated(OrderCreated event) {
        paymentService.authorizeIfNotProcessed(event);
    }
}
```

The method name `authorizeIfNotProcessed` emphasizes an important requirement: the consumer must handle repeated processing safely. For example, Payment Service stores `eventId` in an inbox table with a unique constraint inside the same transaction as the payment state change. If the same event is redelivered, the duplicate insert is detected and the business operation is not executed a second time.

A minimal Spring Boot configuration can start like this; the package name in `trusted.packages` must match the application's event package:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
      acks: all
      properties:
        enable.idempotence: true
    consumer:
      group-id: payment-service
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      auto-offset-reset: earliest
      properties:
        spring.json.trusted.packages: com.example.orders.events
```

`auto-offset-reset: earliest` only takes effect when the group has no valid offset yet; it does not force the consumer to re-read from the beginning on every startup. In production environments, manage serializers/deserializers, schemas, and access permissions consistently across producers and consumers.

After testing, verify that the producer can send records and the consumer receives the right payload and key, then stop the consumer, send more records, and restart it to observe how the group resumes reading. Try changing `groupId`: the new group will have independent progress and, if it has no offset yet, starting read behavior depends on `auto.offset.reset`.

## 5. Scaling Throughput with Partitions and Consumer Groups

When a single consumer cannot keep up with traffic, increasing consumer instances only helps if the topic has enough partitions. For example, the `orders.events` topic has six partitions and Payment Service runs three instances in the same group. Kafka can assign two partitions to each instance. When scaled to six instances, each instance can receive one partition. If scaled to eight instances, two instances will have no assigned partitions.

Choose partition counts based on target throughput, consumer processing capacity, expected instance count, and ordering requirements. Increasing partitions after a topic already holds data can alter how keys map to partitions for new records; therefore, if ordering per key is a strict requirement, plan partition counts up front.

Some practical guidelines:

- Use a business-meaningful key, such as `orderId`, rather than a random key when ordering per order is needed.
- Avoid giving all records the same key, as a single partition will become a bottleneck.
- Choose enough partitions for expected parallelism, but avoid creating excessive partitions unnecessarily because each partition consumes memory, file descriptors, and management overhead.
- Monitor consumer lag per group and per partition to detect lagging consumers.

Consumer lag is the gap between the latest record position written to a partition and the offset committed by a group. Continuously growing lag can indicate processing speed slower than write rate, repeated consumer errors, or unbalanced partition assignment. Zero lag does not automatically prove business logic succeeded properly; combine it with error metrics and application processing states.

## 6. Error Handling, Retries, and Dead-Letter Topics

In distributed systems, consumers can encounter transient errors such as payment service timeouts, database connection errors, or external API rate limits. There are also unrecoverable errors such as malformed schema payloads or invalid business data. Classify errors to decide how to handle them.

A common strategy includes:

1. Attempt to process the record.
2. For transient errors, retry with bounded attempts and increasing backoff to avoid piling load onto an impaired service.
3. Once retries are exhausted, forward the record along with error metadata to a dead-letter topic (DLT/DLQ) for investigation and controlled reprocessing.
4. For permanent data errors, record the reason and route straight to error handling, avoiding infinite retries.

Do not retry all errors the same way. Immediate synchronous retries can create hot loops. Retries with backoff or retry topics let the consumer keep processing other records, yet they can alter processing order. If the business requires strict ordering per `orderId`, you must design a way to pause or serialize processing for that key and assess the impact of retry topics.

Committing offsets after business completion avoids skipping records if the consumer crashes mid-flight, yet it can cause records to be redelivered if the application crashes after writing to the database and before committing the offset. Therefore, consumers should be idempotent. A common pattern is an inbox table: insert `eventId` with a unique constraint and update business data in the same database transaction. An offset commit and a database transaction do not automatically become a single atomic transaction simply by residing in the same Java method.

A DLT requires owners or a monitoring process. Each failed record should preserve the original payload, source topic/partition/offset, exception, error timestamp, and attempt count. When replaying, determine whether the record was partially processed and ensure the business operation can safely run again.

## 7. Ordering and Transactions: Understanding Guarantee Boundaries

Kafka guarantees order within a single partition. If `OrderCreated`, `PaymentAuthorized`, and `OrderShipped` for the same `orderId` are written to the same partition, a consumer reading that partition will see the records in write order. Kafka does not guarantee global order across partitions.

Even when records are written in the right order, an application can still process them out of order if it uses asynchronous worker threads, retries that divert records to another stream, or multiple services emitting independent events. Hence, ordering is a property that must be designed end-to-end across keys, partitions, and consumer logic.

Producer idempotence lets Kafka eliminate certain duplicate writes caused by producer retries within the producer mechanism's scope. Producer transactions allow writing multiple records to Kafka atomically; consumers can set `isolation.level=read_committed` to read only records from committed transactions. Kafka Streams can also use transactions to coordinate reading, processing, and writing results within Kafka.

However, a Kafka transaction does not automatically encompass a relational database write or an HTTP call. If an application writes an order to a database and sends `OrderCreated`, two failure scenarios can arise: the database commits but the Kafka send fails, or Kafka receives the event while the database transaction rolls back.

To solve dual-writes, you can use a Transactional Outbox. Within the same database transaction, the application writes the order and an outbox row. A relay process or Debezium reads the outbox rows and emits events to Kafka. As a result, business data and event emission intent commit together in the database; consumers still require idempotency because the relay may re-emit during recovery.

## 8. From One Topic to Multiple Services

Once a producer and consumer are stable, expand the event stream to additional services. Each service uses its own consumer group when it needs to receive the entire stream independently:

```mermaid
flowchart TD
    O[Order Service] -->|write order + outbox| DB[(Order Database)]
    DB -->|CDC / relay| KC[Kafka Connect]
    KC --> T[(orders.events)]
    T --> PG[Payment group]
    T --> IG[Inventory group]
    T --> NG[Notification group]
    PG --> PT[(payments.events)]
    IG --> IT[(inventory.events)]
    PT --> S[Shipping Service]
    IT --> S
```

In this example, Payment, Inventory, and Notification read the same topic with different group IDs. Each group has its own offsets, so a slow Notification service does not prevent Payment from advancing. Upon successful payment, Payment Service can emit `PaymentAuthorized`; Inventory Service emits `StockReserved`. Shipping Service consumes the necessary events to decide when to issue a shipping command.

There are two common coordination approaches. With choreography, each service reacts to events and emits subsequent events; this reduces direct coupling, yet business flows can become hard to observe when there are many branches. With orchestration, a coordinator tracks workflow state and sends commands to services; this clarifies progress, yet introduces another coordinating component to operate. Choose based on workflow complexity, control requirements, and traceability.

When a service needs data from multiple events, clearly define join keys, time windows, handling of late-arriving events, and state recovery. Do not assume two related events will arrive simultaneously or always in the desired order.

## 9. System Integration with Kafka Connect and Stream Processing with Kafka Streams

Kafka Connect is a data integration framework following the source connector and sink connector model. Source connectors bring data from external systems into Kafka, such as database CDC. Sink connectors push data from Kafka to Elasticsearch, object storage, or target databases. Connectors can run in distributed mode to spread tasks and manage configuration centrally.

Connect fits moving data between systems that already have supported connectors. It does not replace microservice business logic. You must configure converters, schemas, retries, dead-letter queues, access permissions, and connector/task monitoring.

Kafka Streams is a Java library for building applications that continuously process data from Kafka. Applications can filter, transform, group, aggregate over time windows, join streams/tables, and write results to other topics. State stores hold state supporting aggregations or joins; changelog topics support state recovery.

For example, Reporting Service can use Kafka Streams to count orders per store within each time interval and write results to `sales.summary`. Dashboards read this aggregated topic instead of scanning every event on each page load. When deploying, consider state store size, retention, late-event handling windows, matching partition counts across joined topics, and state recovery capability.

## 10. Cluster Operations, Monitoring, and Recovery

A Kafka cluster needs monitoring across brokers, topics, consumers, and applications. Signals to track include:

| Scope | Signals to Track | Signs Requiring Investigation |
|---|---|---|
| Broker | CPU, heap, GC, network, disk, request latency | Overloaded broker, prolonged GC, or disk nearly full |
| Partition | Leader, replicas, ISR, under-replicated partitions | Replica drops out of ISR or partition lacks replicas |
| Producer | Error rate, retries, request latency, throughput | Slow sends, timeouts, or sharp increase in retries |
| Consumer | Lag, processing rate, rebalances, handler errors | Steadily growing lag or frequent group rebalances |
| Connect / Streams | Task state, processing errors, latency, state size | Dead tasks, abnormal state growth, or late data |

A durability configuration often considered for multi-broker production clusters is replication factor 3, `min.insync.replicas` of 2, and producers using `acks=all` with idempotence. This is a starting point, not a universal preset for every system: verify broker count, topology, traffic, RPO/RTO requirements, and write availability when a replica fails.

Retention governs how long or up to what size limit Kafka retains records. Retention does not depend on whether consumers have read them; a consumer lagging behind the retention period may no longer have data left to read. Calculate storage based on throughput, retention duration, average record size, compression ratio, and replication factor, while leaving headroom for growth and recovery.

When a broker fails, inspect controller state, leader elections, ISR, and disk capacity before taking recovery actions. Avoid deleting logs or forcing an out-of-sync replica to become leader without understanding data loss risks. Replication provides broker fault tolerance, yet it does not replace backups, disaster recovery plans, or backing up configurations and schemas. For cross-region requirements, design cross-cluster replication, control latency, and clarify behavior when two regions lose connectivity.

Secure the cluster with TLS in transit, client authentication, and least-privilege ACLs. Separate permissions to create topics, write to topics, and read from topics; do not grant broad permissions to every service. Manage credentials outside source code and rotate them per operational procedures.

## 11. Suggested Practice Roadmap

Proceed stage by stage so every concept connects to an observable outcome:

| Stage | Hands-On Exercise | Result to Verify |
|---|---|---|
| 1. One record | Run local Kafka in KRaft mode, create a single-partition topic, produce and consume records via CLI | Observe key, value, partition, and offset |
| 2. Java/Spring | Create `OrderCreated`, send with `KafkaTemplate`, receive with `@KafkaListener` | Producer and consumer exchange structured events |
| 3. Multiple partitions | Create a multi-partition topic, send events by `orderId`, run multiple consumers in the same group | Same key routes to a consistent partition; consumers share load |
| 4. Offsets and recovery | Stop a consumer mid-stream, restart it, try a new group ID | Understand offset commits, replays, and independent group progress |
| 5. Errors and retries | Simulate transient and data errors, configure bounded retries and DLT | Failed records are classified, cause metadata stored, and replay flow works |
| 6. Idempotency | Send duplicate `eventId` values, record inbox entries with a unique constraint | Business logic applies only once even when records are redelivered |
| 7. Outbox | Save order and outbox in the same transaction, relay to Kafka | No lost event intent when the app crashes between steps |
| 8. Integration and streams | Ingest data with Connect, aggregate with Kafka Streams | Data is integrated and transformed into an output topic |
| 9. Operations | Run a multi-broker cluster, observe lag and ISR, test stopping one broker | Understand replicas, leader election, metrics, and recovery limits |

At each stage, record configurations, topic creation commands, how offsets are inspected, and how errors are reproduced. A good hands-on exercise should verify both normal flows and behavior when a component stops unexpectedly.

## 12. Common Design Mistakes

- **Using one group ID for all services:** services will split records among themselves instead of each receiving the full stream. Every independent application needs its own group.
- **Omitting keys:** records for the same entity can land on different partitions, breaking per-entity ordering guarantees.
- **Assuming Kafka eliminates all duplicates:** producer idempotence does not replace consumer and database idempotency.
- **Committing offsets before business completion:** consumers may skip records if an error happens after committing.
- **Infinite or tight-loop retries:** a failing record can block progress or amplify load on an already failing system.
- **Increasing partitions without considering keys:** key distribution can shift, affecting the ordering of new records.
- **Treating Kafka transactions as cross-system transactions:** databases, HTTP calls, and Kafka do not automatically commit or roll back together.
- **Monitoring only brokers:** consumer lag, business errors, DLTs, and connector tasks also need metrics and alerts.
- **Treating replication as backup:** deletions or logic bugs can replicate to replicas; proper backup and recovery strategies are still needed.

When scaling from a single record to a multi-service system, the key is keeping event contracts, partition keys, consumer progress, and duplicate handling clear. Kafka provides a distributed log, scalability via partitions, and durability via replication; applications must still design idempotency, retries, transactions, and operational observability to form a reliable business workflow.
