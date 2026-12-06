# What Kafka Is and the Event-Streaming Integration Problem

Kafka is a distributed event streaming platform that enables multiple systems to exchange events at high throughput, retain them for a configurable period, and allow multiple applications to read them independently. In the **KAFKA** module, learners will progress from the concepts of topic, partition, offset, producer, and consumer group to replication and KRaft; then implement event streams with Java/Spring Kafka, handle retries, ordering, and transactions, integrate Kafka Connect/Streams, and finally monitor, optimize, and recover clusters.

This lesson lays the foundation for the entire module: why systems need an event-based integration approach, which part of the problem Kafka solves, and how a basic event flow operates.

## Learning Objectives

After this lesson, you can:

- Explain the difference between synchronous integration via API calls and asynchronous integration via events.
- Describe Kafka as a distributed event log.
- Identify the roles of producer, broker, topic, partition, record, offset, consumer, and consumer group.
- Explain why multiple consumer groups can read the same topic independently.
- Point out the limitations regarding ordering, replayability, latency, and consistency when designing event streams.
- Sketch a Kafka integration flow for a Java/Spring system.

## 1. The System Integration Problem

Consider an e-commerce system composed of multiple services:

- **Order Service** receives and manages orders.
- **Payment Service** processes payments.
- **Inventory Service** reserves and deducts inventory.
- **Shipping Service** creates shipping requests.
- **Notification Service** sends emails or notifications to customers.
- **Analytics Service** aggregates data for reporting.

When a customer places an order, the services must coordinate to complete the workflow. The question is not only how to send data from one service to another, but also how they coordinate when one service is slow, temporarily down, or when a new consumer needs to be added.

### Integration via Synchronous Calls

A familiar implementation is for Order Service to call the APIs of the remaining services directly. For example, after creating an order, it calls Payment Service, Inventory Service, and Notification Service in sequence.

This approach works well when the caller needs an immediate result to respond to the user. However, as the number of integrations grows, several problems emerge:

1. **Temporal coupling:** the receiving service must be up and able to respond at the moment the sending service calls it.
2. **Error propagation:** a slow or failing service can prolong processing time or break the entire business flow.
3. **Structural coupling:** the sender must know the address, API, and invocation details of each receiver. When a new consumer is added, the sender often has to change.
4. **Difficulty handling multiple receivers:** the sender must manage fan-out, timeouts, retries, and success/failure states for each call.
5. **Difficulty replaying data:** if a consumer goes down and misses a change, the system needs a separate mechanism to resynchronize.

Synchronous calls are not the wrong choice. They are still necessary for operations requiring immediate feedback, such as querying the current price or validating a request. The problem arises when synchronous calls are used for every integration relationship, including work that can be completed later.

### Integration via Events

Instead of asking another service to perform an action immediately, Order Service can publish an event describing what happened:

> OrderCreated: a new order has been created.

Payment Service, Inventory Service, Shipping Service, and Notification Service subscribe to the events they care about. Each service processes at its own pace and operational state.

This approach is called **event-driven architecture**. An event is information about something that has happened in the business domain. Event names typically use the past tense, such as `OrderCreated`, `PaymentAuthorized`, `InventoryReserved`, or `ShipmentDispatched`.

It is important to distinguish:

| Concept | Meaning | Example |
|---|---|---|
| Command | A request for a component to perform an action | `ReserveInventory` |
| Event | A notification that something has happened | `InventoryReserved` |
| Query | A request to read data | `GetOrderStatus` |

A command can be rejected because business conditions are not met. An event is a recorded fact; consumers should not arbitrarily reinterpret it as a new request. An event may cause a consumer to take a subsequent action, but the event itself still describes what happened.

### Basic Event Flow

1. A business action occurs in the source service, such as a customer creating an order.
2. The source service constructs an event containing the data needed for consumers to process.
3. The producer sends the event to Kafka.
4. Kafka stores the record in a partition of a topic.
5. Consumers belonging to different consumer groups read the record and process it independently.
6. Each consumer group saves its reading progress so it can resume from the appropriate position after a restart.

Kafka acts as an intermediary that retains and distributes the record stream. The producer does not need to know how many consumers are reading the topic, and consumers do not need to call the source service directly.

## 2. What Is Apache Kafka?

**Apache Kafka** is a distributed event streaming platform capable of receiving, storing, and distributing streams of records across multiple applications. You can think of Kafka as an append-only log: producers append records to the end of a partition, while consumers read records by offset.

Kafka is commonly used as an intermediary layer for:

- Asynchronous integration between microservices.
- Collecting logs, telemetry, and operational data.
- Synchronizing data changes from source systems (change data capture).
- Building data pipelines and near-real-time stream processing.
- Distributing a single event to multiple independent applications.
- Retaining events so consumers can re-read them when recovery or state rebuilding is needed.

Kafka does not define the application's business rules itself. Applications must still decide which events to emit, what data to carry, how consumers process them, and how errors are recovered.

### Core Components

| Component | Role |
|---|---|
| Cluster | A Kafka cluster consisting of multiple coordinating brokers. |
| Broker | A Kafka server that receives requests, stores partitions, and serves producers/consumers. |
| Topic | A logical name used to categorize a stream of records, such as `orders.events`. |
| Partition | A subdivided log segment within a topic; records are appended sequentially within each partition. |
| Record | A message stored in Kafka, typically consisting of a key, value, timestamp, and headers. |
| Offset | The position of a record within a partition, increasing in the write order of that partition. |
| Producer | An application that sends records to a topic. |
| Consumer | An application that reads records from a topic. |
| Consumer group | A group of consumers that share reading partitions and jointly manage the group's reading progress. |

A topic can have one or more partitions. Partitioning allows Kafka to distribute storage and processing load across multiple brokers, while enabling consumers to process in parallel.

For example, the topic `orders.events` has three partitions:

- Partition 0: offset 0, 1, 2, 3, ...
- Partition 1: offset 0, 1, 2, 3, ...
- Partition 2: offset 0, 1, 2, 3, ...

An offset is meaningful only within the scope of a single partition. There is no single offset representing a global order across the entire topic.

### Key and Ordering

A producer can send a record with a key, such as `orderId`. Kafka uses the key and the partitioner to determine the target partition. With consistent partitioning, events for the same order typically go to the same partition.

Kafka guarantees reading order within a single partition in the order records were written to that partition. Kafka does not guarantee global ordering across multiple partitions.

For example, with events for order `ORD-1001`:

1. `OrderCreated`
2. `PaymentAuthorized`
3. `ShipmentRequested`

If all three events use `orderId=ORD-1001` as the key and are written to the same partition, a consumer can read them in the order they were written. If the events are scattered across multiple partitions, the application cannot rely on Kafka to infer a global order among them.

Therefore, choosing the key is an important design decision. The key should reflect the entity for which the application needs to preserve order, such as `orderId`, `accountId`, or `customerId`. An overly common key can concentrate most of the load onto a single partition, creating an imbalance (hot partition).

### Consumer Groups and Multi-Stream Processing

Suppose the topic `orders.events` is of interest to three systems:

- Inventory Service needs to reserve inventory.
- Notification Service needs to send notifications.
- Analytics Service needs to update metrics.

Each system uses its own consumer group. All three groups can read the same record, but each group tracks its offsets independently. Inventory Service reading an event does not make the event disappear from Notification Service's reading progress.

Within a consumer group, partitions are assigned to consumers to share the load. A partition can be assigned to only one consumer in the same group at any given time. Therefore:

- If a topic has 6 partitions, a group can have at most 6 consumers actively reading those partitions at one time.
- If a group has 8 consumers while the topic has only 6 partitions, at least 2 consumers will not be assigned any partition.
- If a group has only 2 consumers, each consumer can receive multiple partitions.

When consumers join or leave a group, Kafka may reassign partitions (rebalance). Applications need to handle consumer restarts and rebalances properly to avoid duplicate processing or holding resources for too long.

### Offsets and Re-readability

Consumers maintain offsets to record the processed position or the position from which to resume reading. Offsets are managed per consumer group. When a consumer stops and restarts, it can resume from the committed offset according to its configuration.

Committing an offset does not mean Kafka deletes the record. Records are retained according to the topic's retention policy, typically based on time or size. As a result, a consumer group can re-read data as long as the records are still retained.

Kafka also supports log compaction for topics that need to retain the latest value per key. Compaction fits certain streams representing current state, but it differs from standard retention and should not be assumed to preserve the complete history intact forever.

## 3. How Does Kafka Solve the Integration Problem?

A reference architecture for the order creation workflow:

```mermaid
flowchart LR
    O[Order Service] -->|OrderCreated| K[(Kafka: orders.events)]
    K --> I[Inventory Service]
    K --> P[Payment Service]
    K --> N[Notification Service]
    K --> A[Analytics Service]
```

Order Service publishes an event. Kafka stores the event in the topic. Each consumer group reads it and performs its own responsibility. When Fraud Detection Service needs to be added, the development team can create a new consumer group to read the relevant events without adding direct calls into Order Service.

This yields several benefits:

**Reduced direct coupling:** the producer only needs to know the agreed topic and event structure. It does not need to know the network addresses or availability of individual consumers.

**Decoupled processing time:** consumers can process after the event is recorded. If a consumer goes down temporarily, records can still be retained for processing when the consumer comes back online, as long as the retention policy has not been exceeded.

**One event, multiple uses:** multiple consumer groups can read the same event stream and produce different outcomes.

**Replayable:** a consumer group can adjust its offsets to re-read retained data. This is useful when fixing processing bugs or rebuilding a read model.

**Load scaling:** a topic is split into partitions and a consumer group can distribute reading across multiple consumers. Actual parallelism depends on the partition count, key distribution, and consumer processing capacity.

Kafka reduces coupling between systems, but it does not eliminate all coupling. Producers and consumers must still agree on topic names, schemas, business semantics, version compatibility rules, and error handling.

## 4. Designing a Long-Lived Event

A good event needs to clearly express a business occurrence, have an identifier for tracing, and have a structure stable enough for multiple consumers.

Example JSON payload of an `OrderCreated` event:

```json
{
  "eventId": "evt-7f8c2a",
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "occurredAt": "2026-11-20T10:15:30Z",
  "producer": "order-service",
  "traceId": "trace-91ab",
  "data": {
    "orderId": "ORD-1001",
    "customerId": "CUS-204",
    "currency": "VND",
    "totalAmount": 1250000,
    "items": [
      {
        "productId": "SKU-01",
        "quantity": 2
      }
    ]
  }
}
```

The fields typically have the following meanings:

- `eventId`: unique identifier of the event, useful for detecting and deduplicating repeated processing.
- `eventType`: event type for consumers to route or select processing logic.
- `eventVersion`: version of the schema or event contract.
- `occurredAt`: timestamp when the business event occurred; does not necessarily match the time Kafka received the record.
- `producer`: the service emitting the event.
- `traceId`: links logs and traces across multiple services.
- `data`: the business payload needed by consumers.

Some design principles:

1. **Use names that represent what happened.** `OrderCreated` is clearer than a generic name like `OrderMessage`.
2. **Include only necessary data.** Avoid sending entire entities or sensitive data if consumers do not need them.
3. **Choose keys intentionally.** Pick the key based on the entity requiring ordering or load distribution.
4. **Manage schema changes.** Adding optional fields is usually more compatible than changing the type or meaning of existing fields. Have a versioning policy and compatibility checks.
5. **Do not depend on JSON field order.** Consumers should deserialize by field name and schema contract.
6. **Keep events semantically immutable.** Once an event has been published and consumed, do not alter its historical meaning.

An event is an integration contract between the producer and consumers. A seemingly small change in payload can affect many different teams, so schemas must be managed and changes communicated intentionally.

## 5. How Does Kafka Differ from a Traditional Message Queue?

Kafka is often compared with a message queue. Both allow applications to exchange messages without calling each other directly, but their storage and consumption models differ.

| Aspect | Traditional Queue | Kafka |
|---|---|---|
| Common model | A message is delivered to a consumer; after acknowledgement, the message can be removed from the queue | Records are written to a partition log and retained according to retention/compaction |
| Multiple groups receiving the same data | Usually requires fan-out configuration or multiple queues | Consumer groups with independent offsets read the same topic |
| Reading progress | Usually tied to message/acknowledgement state | Represented by offsets per partition and group |
| Replay | Depends on broker and configuration; usually not the default goal | A core capability while records remain within retention |
| Ordering | Depends on the queue, consumer count, and broker dispatch | Guaranteed within the scope of a single partition |
| Best suited for | Work distribution, commands, per-task processing | Event streaming, fan-out, retaining and processing data streams |

This is a general overview; modern message brokers can support more models. Kafka can also be used for work distribution, but you must clearly understand partitions, consumer groups, offsets, and retry policies to avoid mechanically applying the queue model.

## 6. Limitations to Understand Before Adopting

Kafka is useful when you have event streams that need retention and multiple consumers that need independent processing. However, event-driven architecture brings challenges that applications must solve.

### Asynchronous Processing Leads to Eventual Consistency

After Order Service publishes `OrderCreated`, Inventory Service may not process it immediately. For a short period, the order exists while inventory status or notifications have not yet been updated.

This is **eventual consistency**: components may observe different states for a period of time and converge once events are processed successfully. The UI and business logic must reflect intermediate states such as `PENDING`, `PROCESSING`, or `CONFIRMED`, rather than assuming all updates happen instantaneously.

### Consumers May Process an Event Multiple Times

A common scenario:

1. The consumer reads an event.
2. The consumer writes data to the database successfully.
3. The consumer fails before the offset is committed.
4. After restarting, the consumer re-reads that event.

Therefore, consumers need to be **idempotent**: processing the same event multiple times still produces no duplicate business side effects. A common approach is storing processed `eventId` values in the database with a unique constraint on this field. Recording the processed marker and updating business data must be inside the same database transaction so the two operations do not diverge.

You should not assume Kafka automatically guarantees an application processes an event exactly once in all situations. Distinguish between:

- **At-most-once:** events may be lost, but no duplicate processing occurs under the chosen mechanism.
- **At-least-once:** prioritizes not losing events, though consumers may receive duplicates and must handle them safely.
- **Exactly-once:** Kafka provides mechanisms for transactions and exactly-once processing within properly configured Kafka operations. When updating systems outside Kafka such as databases or HTTP APIs, separate coordination design is still required.

### Do Not Accidentally Sacrifice Ordering

If events of an order must be processed in order, they need the same key to be routed to the same partition. However, asynchronous retries using a separate retry topic can cause a later event to be processed before an earlier one. When ordering is a business requirement, choose an appropriate retry and partitioning strategy, and define how late-arriving events are handled.

### Database Writes and Kafka Sends Can Diverge

Suppose Order Service writes an order to the database and then sends `OrderCreated` to Kafka. If the database commit succeeds but sending to Kafka fails, the order exists while consumers never receive the event. If sending the event succeeds and then the database rolls back, consumers may process an order that was never saved.

This is the **dual write** problem. A common solution is the **transactional outbox**:

1. Within the same database transaction, the service writes the business data and a record to an outbox table.
2. A relay process or CDC reads the outbox record and publishes the event to Kafka.
3. The outbox record is marked or managed according to the chosen mechanism after publishing.

This ties saving business changes with recording the intent to emit an event in a single database transaction. Consumers should still be idempotent because the relay may resend upon failure.

### An Error and Observability Strategy Is Required

In production environments, a record can fail due to invalid data, external dependency failures, or transient errors. Consumers must distinguish between retryable errors and errors that cannot be resolved by retrying. Retries with backoff and a dead-letter topic (DLT/DLQ) can be used to isolate failed records, along with cause metadata and controlled replay capability.

Key metrics include consumer lag, throughput, error rate, processing duration, retry count, dead-letter topic record count, and broker/partition health. If you only monitor brokers without monitoring consumer lag, the system may continue receiving events normally while downstream applications fall further and further behind.

## 7. Java/Spring Kafka Integration Example

Suppose Order Service needs to publish an event when an order is created. A minimal DTO might look like this:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record OrderCreatedEvent(
    String eventId,
    String orderId,
    BigDecimal totalAmount,
    Instant occurredAt,
    List<OrderItem> items
) {
    public record OrderItem(String productId, int quantity) {}
}
```

The producer uses `KafkaTemplate` to send the event to the `orders.events` topic. Choose `orderId` as the key so events for the same order are consistently routed to a single partition:

```java
import lombok.RequiredArgsConstructor;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
@RequiredArgsConstructor
public class OrderEventPublisher {
    private static final String TOPIC = "orders.events";

    private final KafkaTemplate<String, OrderCreatedEvent> kafkaTemplate;

    public void publish(OrderCreatedEvent event) {
        kafkaTemplate.send(TOPIC, event.orderId(), event);
    }
}
```

Inventory Service can register a listener in a separate consumer group:

```java
import lombok.RequiredArgsConstructor;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
@RequiredArgsConstructor
public class InventoryEventListener {
    private final InventoryApplicationService inventoryService;

    @KafkaListener(
        topics = "orders.events",
        groupId = "inventory-service"
    )
    public void onOrderCreated(OrderCreatedEvent event) {
        inventoryService.reserveOnce(
            event.eventId(),
            event.orderId(),
            event.items()
        );
    }
}
```

In the example, `reserveOnce` represents business logic with duplicate control. It needs to record the processed `eventId` with a unique constraint and update inventory within the same database transaction. This is crucial for keeping the consumer safe when an event is redelivered.

To run the example, the application needs bootstrap servers configured, serializer/deserializer compatible with the event type, appropriate trusted packages, and the corresponding topic. Exact configuration depends on the Spring Kafka version and environment deployment. In production, you must observe asynchronous send results, configure acknowledgements/offset commits, retries, timeouts, and connection security. Simply declaring `KafkaTemplate` or `@KafkaListener` is not enough to build a reliable processing pipeline.

## 8. When Should You Use Kafka?

Kafka is usually appropriate when:

- One event needs to be consumed independently by multiple systems.
- Producers and consumers need to be decoupled in operational availability and time.
- Data volume is large or grows over time, requiring load distribution via partitions.
- Consumers need to re-read data to recover or rebuild results.
- The system needs event collection, CDC, analytics, or near-real-time data processing.
- Service teams want to integrate via event contracts rather than creating many direct calls.

Kafka may not be necessary when:

- There is only a simple request/response operation and the caller needs the result immediately.
- Traffic is small and there is no need to retain or replay events.
- A simple database transaction fully meets the requirement.
- The operations team does not yet have the capacity to manage brokers, partitions, schemas, security, and monitoring while a lighter solution suffices.

Choosing Kafka should stem from requirements around data flow, fault tolerance, fan-out, replay, and scale. You should not introduce Kafka simply because the system uses microservices.

## 9. Thought Process When Designing an Event Stream

Before creating topics or writing code, answer these questions in order:

1. **Which business event occurred?** Write a clear name and definition, e.g., `OrderCreated`.
2. **Who is the authoritative producer emitting the event?** Avoid having multiple services emit the same event with inconsistent meanings.
3. **Which consumers need the data?** Each independent application typically gets its own consumer group.
4. **Which key is needed to preserve order?** Choose by business entity while also evaluating hot partition risk.
5. **How will the schema evolve?** Define versioning, compatibility rules, and how producers/consumers are deployed during upgrades.
6. **What if a consumer receives an event twice?** Design idempotency before implementing.
7. **What if a consumer goes down?** Choose a sufficiently long retention period and monitor consumer lag.
8. **What if processing fails?** Classify retryable vs. non-retryable errors, configure backoff, and set up a dead-letter topic.
9. **How to keep business data and events consistent?** Consider transactional outbox or another appropriate mechanism.
10. **How do we know the stream is healthy?** Set up metrics, logs, traces, and alerts for producers, brokers, and consumers alike.

## 10. Conclusion

Kafka provides a distributed event streaming layer for systems to publish and consume events through topics. Producers write records, brokers store records in partitions, and consumer groups read by independent offsets. Thanks to the retained log model, multiple applications can use the same data stream, process asynchronously, and replay data when needed.

Kafka does not solve business correctness on its own. Applications still must design event schemas, partition keys, idempotency, retries, ordering, transactions, and system observability. These topics will be explored in depth in subsequent parts of the KAFKA module, from Java/Spring Kafka to replication, KRaft, Kafka Connect/Streams, and cluster operations.

## Key Terms to Remember

| Term | Remember |
|---|---|
| Event streaming | Continuously collecting, retaining, and processing streams of events. |
| Producer | Component that writes records to Kafka. |
| Consumer | Component that reads and processes records. |
| Topic | Logical stream containing records of the same kind or purpose. |
| Partition | Sub-log of a topic; unit of load distribution and ordering guarantee. |
| Offset | Position of a record within a partition. |
| Consumer group | Group of consumers sharing partition reads and managing shared progress. |
| Consumer lag | Gap between the latest position in a partition and the reading progress of a consumer group. |
| Idempotency | Re-processing the same event without creating duplicate business side effects. |
| Eventual consistency | Components may temporarily have different states and converge after events finish processing. |
| Transactional outbox | Writing business changes and event emission intent in the same database transaction. |

## Self-Check Questions

1. Why can a synchronous API call increase coupling between services?
2. How does the event `OrderCreated` differ from the command `CreateOrder`?
3. Why can a topic be read by multiple consumer groups at the same time?
4. Is an offset scoped to the entire topic or only to a single partition?
5. Within what scope does Kafka guarantee ordering?
6. Why do consumers need to be idempotent even though Kafka has an offset commit mechanism?
7. What is the dual write problem, and which part of it does transactional outbox help solve?
8. When should Kafka be used instead of direct API calls?
