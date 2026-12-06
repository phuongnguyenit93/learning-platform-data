# From Traditional Queues to a Distributed Event Log

In a software system, components often need to exchange work and data without necessarily calling each other directly. One service may create an order, another checks inventory, the next processes payment, while an analytics system needs data to update reports. If all components make synchronous calls over HTTP, they easily become tightly coupled in uptime, processing speed, and deployment structure.

Message queues emerged to decouple senders from receivers and enable asynchronous work processing. This model solves many problems well, yet when a system needs multiple application groups to read the same event stream, re-read historical data, scale throughput, and retain history for a period of time, the perspective on messages begins to change. Rather than viewing a message as a job waiting to be popped off a queue, we can view it as a record appended to a distributed event log.

Apache Kafka is built around this distributed log model. Kafka still supports asynchronous communication and can be used for queue-like processing flows, but its storage, progress tracking, and data distribution create distinct capabilities: multiple consumer groups can independently read the same topic, consumers can rewind to older offsets to replay events, and data is partitioned to spread load across multiple brokers.

This lesson belongs to the **Overview** section of the **KAFKA** module, focusing on the shift from traditional queues to a distributed event log. After this lesson, you can explain why systems need an event streaming model, distinguish a queue from a log, describe how Kafka organizes and distributes events, and recognize the trade-offs when choosing an architecture.

## 1. The Asynchronous Communication Problem

### 1.1. Direct Calls Create Temporal Coupling

Suppose the Order service receives a purchase request and calls the Inventory, Payment, and Shipping services sequentially. If all calls are synchronous, the Order service must wait for each service to respond. When the Inventory service is slow or down, the order creation request may be delayed or fail even though the Order service itself is healthy.

Common issues include:

- **Uptime dependency (temporal coupling):** the receiver must be available right when the sender calls.
- **Interface coupling:** the sender must know the receiver's endpoint, protocol, and sometimes internal structure.
- **Difficulty absorbing traffic spikes:** when request volume surges rapidly, downstream services can be overloaded simultaneously.
- **Difficulty adding new consumers:** every new service may require modifying the data-producing service or adding direct calls.

Asynchronous communication places an intermediary between the producer and the processor. The sender hands the message to the intermediary and proceeds according to application policy; the receiver processes it when able. The intermediary holds data as needed and helps absorb speed differences between the two sides.

### 1.2. Queues Decouple Senders from Receivers

With the queue model, a producer sends a message into a queue. A consumer receives the message, processes it, and sends an acknowledgement (ACK) upon completion. If the consumer fails before acknowledging, the broker can redeliver the message according to system policy.

```mermaid
flowchart LR
    P[Producer] --> Q[(Message Queue)]
    Q --> D{Dispatch}
    D -->|This message| C1[Consumer A]
    D -->|Another message| C2[Consumer B]
```

In the competing consumers model, multiple consumers compete to pull messages from a single queue. A message is typically delivered to one consumer at a time; after processing and acknowledgement, the message is considered complete and no longer waits in the queue. This fits work distribution problems: sending emails, generating invoices, processing images, running background tasks, or executing commands.

Queues create a useful boundary. Producers only need to know the queue name and message contract. Consumers can scale instances up or down to adjust processing capacity without the producer needing to know about each instance.

## 2. How Do Traditional Queues Work?

### 2.1. Message Lifecycle

A typical queue processing flow consists of these steps:

1. The producer creates a message and sends it to the queue.
2. The broker receives the message, stores it according to the configured durability policy, and marks it ready for delivery.
3. A consumer pulls or receives the message from the broker.
4. The consumer executes business logic.
5. The consumer sends an ACK upon successful processing.
6. The broker removes the message from the redelivery pool. Without an ACK, the message may be redelivered after a timeout or according to a retry policy.

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Queue Broker
    participant C as Consumer
    P->>B: Publish message
    B-->>P: Confirm publish
    B->>C: Deliver message
    C->>C: Process
    C->>B: ACK
    B->>B: Mark message complete
```

Exact details depend on the product and configuration. Some brokers use a push mechanism, some support consumer pull; some persist messages durably to disk, and some allow configuring different acknowledgement levels. But the common idea is that a message sits in the queue waiting to be processed and acknowledged as complete.

### 2.2. ACK, Redelivery, and Dead-Letter Queues

An ACK tells the broker that the consumer has processed the message. If the consumer crashes after receiving the message but before sending the ACK, the broker can redeliver it. This protects messages against certain process failures, but also introduces the possibility of duplicate processing: the consumer may have performed external side effects before failing prior to the ACK.

Therefore, consumers must be designed to handle repeated processing safely (idempotently) when business logic can be redelivered. For example, instead of adding money to an account each time a message arrives, the system should use a unique transaction ID and ensure a transaction is recorded only once.

Repeatedly failing messages can be moved to a dead-letter queue (DLQ) for investigation rather than blocking the entire stream. A DLQ should preserve the original payload, failure reason, attempt count, and timestamp; operations teams need a process for fixing data or performing controlled replays.

### 2.3. Queues Fit Work Distribution Very Well

Consider an email-sending system. A business service puts email requests into a queue. A pool of workers consumes the messages, sends emails, and sends ACKs. When workload increases, more workers can be added. Each request generally only needs one worker to complete it, so the competing consumers model fits naturally.

Queues can also support priorities, delays, retries, limits on in-flight messages, and routing mechanisms. These are useful capabilities for task processing. You should not conclude that traditional queues are weak or obsolete: for tasks requiring dispatching a job to one worker, a queue is often simpler and more direct than a streaming platform.

## 3. When One Message Needs Multiple Consumers

### 3.1. From Competing Consumers to Publish/Subscribe

An e-commerce system may generate an `OrderCreated` event. Multiple components need to react to the same event:

- Inventory reserves stock.
- Payment creates a charge request.
- Shipping prepares the delivery workflow.
- Analytics updates business metrics.
- Fraud detection evaluates anomalous behavior.

If all consumers pull messages from a single competing queue, a message may reach only one consumer in that group. This fails the requirement that every subsystem receive the event.

The publish/subscribe (pub/sub) model solves this by publishing messages to a topic and distributing them to multiple subscriptions. Each subscription tracks its own progress. Depending on the system, the broker may copy messages for each subscription or store a shared copy while maintaining separate cursors.

```mermaid
flowchart LR
    P[Order Service] --> T((Topic: OrderCreated))
    T --> S1[Inventory Subscription]
    T --> S2[Payment Subscription]
    T --> S3[Shipping Subscription]
    T --> S4[Analytics Subscription]
```

Pub/sub decouples the producer from the number of consumers. When adding a new subscription, the producer typically does not need to know or change. This is an important step from task processing toward broadcasting events to multiple business domains.

### 3.2. Pub/Sub Still Needs a Way to Store and Track Data

When a subscription goes down temporarily, the broker must decide how long to retain messages. When a new subscription appears, it may only receive messages from the time of registration, or it may need prior history. When a consumer fails mid-stream, the system must know how far it has processed.

If you only think in terms of "deliver then delete once everyone receives it," managing multiple consumers with differing progress becomes complex. Another approach is to store events as an ordered log and let each consumer track its own read position. This is the central idea of a distributed event log.

## 4. What Is an Event Log?

### 4.1. Messages Become Records in a Data Stream

A log is a sequence of records appended sequentially. Rather than treating a message as a job waiting to be popped off a queue, the system treats each event as a record written to the log. A record is generally not deleted simply because one consumer has read it. It is retained according to a storage policy, such as for a time period or until a size limit is reached.

Each record has a position in the log. Consumers save their processed position and can resume from that position upon restart. Multiple consumers can read the same log at different positions without affecting each other's progress.

```mermaid
flowchart LR
    P[Producer] --> L[(Append-only event log)]
    L --> C1[Consumer group A]
    L --> C2[Consumer group B]
    L --> C3[Consumer group C]
    C1 --> O1[Offset A]
    C2 --> O2[Offset B]
    C3 --> O3[Offset C]
```

The "append-only" characteristic describes how new data is added to the end of the log. In practice, the system can still delete expired segments or compact the log by key; append-only does not mean data is stored forever or never modified on storage media.

### 4.2. Consumers Track Their Own Read Positions

Suppose a log has records at positions 0, 1, 2, 3, 4. Consumer A has processed up to position 3, while consumer B has only processed up to position 1. When A reads further, B is not forced to jump to position 4. Each consumer maintains its own progress.

This unlocks three important capabilities:

- **Independent reading:** multiple applications read the same event stream without consuming each other's data.
- **Re-reading (replay):** a consumer can seek back to an earlier position to rebuild state or rerun a computation, provided the data is still retained.
- **Catching up:** a paused consumer can resume from its committed position and process data generated while it was offline.

Re-reading data is very useful when deploying a new consumer, fixing processing logic bugs, rebuilding search indexes, or recalculating reports. However, replaying can repeat business side effects. Consumers need idempotency or data isolation mechanisms during replay to avoid sending duplicate emails, double-charging, or creating duplicate orders.

### 4.3. Retention Decouples Data Lifecycle from Consumer Lifecycle

In traditional queues, an ACK is usually part of completing a message and removing it from the pending set. In an event log, whether a consumer has read a record usually does not determine whether the data remains stored. The broker keeps records according to the retention policy.

Retention can be configured by time or size. For example, a topic may keep data for seven days or up to a specific size limit. A consumer slower than the retention window may lose the opportunity to read deleted records; therefore, retention must be designed based on expected downtime, recovery speed, and replay needs.

Kafka also supports log compaction. For a compacted topic, the broker retains the latest value per key during compaction, along with tombstones according to the rules of that mechanism. Compaction suits topics representing the latest state by key, but it is not equivalent to storing the entire history of all changes.

## 5. Kafka Implements the Distributed Event Log

### 5.1. Topic, Partition, Record, and Offset

Kafka organizes event streams by **topic**. A topic is the logical name of a data stream, such as `orders`, `payments`, or `inventory-events`. To distribute load and increase parallel processing, a topic is divided into one or more **partitions**.

Each partition is an ordered log of its own. Producers write records to partitions; Kafka assigns each record an **offset** representing its position within that partition. Offsets increase in the order records are appended to the partition and are used by consumers to determine where to read.

A Kafka record typically consists of:

- **Key:** an optional key used to route the record to a partition and keep records with the same key in the same partition under the corresponding partitioner.
- **Value:** the event payload, which can be JSON, Avro, Protobuf, strings, or binary data.
- **Timestamp:** the timestamp attached to the record according to producer/broker configuration.
- **Headers:** additional key-value pairs such as correlation ID, trace ID, or schema version information.
- **Offset:** the record's position within a partition; the offset is assigned by the broker when the record is written.

For example, the topic `orders` has three partitions:

```text
Topic: orders

Partition 0:  offset 0 -> order-101
              offset 1 -> order-104
              offset 2 -> order-107

Partition 1:  offset 0 -> order-102
              offset 1 -> order-105

Partition 2:  offset 0 -> order-103
              offset 1 -> order-106
```

An offset is meaningful only within a single partition. `orders-0 offset 2` cannot be compared as a global sequence number with `orders-1 offset 1`. Kafka does not provide a single total order for all records in a multi-partition topic.

### 5.2. Ordering Is Guaranteed Within a Partition

Kafka guarantees log reading order within each partition. If an application needs events of the same order to always be processed in order, the producer typically sets `orderId` as the key so records for the same order are routed to the same partition.

Example:

```java
ProducerRecord<String, String> event = new ProducerRecord<>(
    "orders",
    orderId,       // key: events of the same order go to the same partition
    eventJson      // value: event content
);
```

This is an important design principle: choose the key according to the business unit that needs ordering preserved. Without a key or with an inappropriate key, related events can end up across multiple partitions and consumers cannot infer a reliable global order.

Increasing the partition count can increase parallelism, but it also affects key distribution, the number of consumers that can run concurrently, and ordering assumptions. Increasing partitions should not be treated as a capacity change that has zero impact on the data contract.

### 5.3. Producers Write Events to Topics

A producer is an application that sends records to Kafka. The producer selects the topic and can provide a key. The partitioner determines the target partition; the partition's leader broker receives the record. Depending on configuration, the producer can wait for broker acknowledgement before considering the send successful.

One producer can emit events for many consumer groups without knowing the consumer list. This reduces coupling between the event-emitting service and the services using those events.

When designing a producer, determine:

- What the event represents and at what point in the business lifecycle it is emitted.
- Which key is needed to preserve order per entity.
- How payloads and schemas are managed and version-compatible.
- How send acknowledgements, retries, idempotence, and error handling are configured.
- Whether a transactional outbox is needed to ensure database changes and event emission do not diverge.

### 5.4. Consumers and Consumer Groups

Consumers read records from one or more partitions. In Kafka, multiple consumers can join a **consumer group**. A topic's partitions are assigned to consumers within the same group; at any given time, each partition in a group is typically processed by only one consumer in that group. If a group has fewer consumers than partitions, one consumer can receive multiple partitions. If there are more consumers than partitions, some consumers will not be assigned any partition.

Consumer groups enable parallel scaling. When adding consumers to a group, Kafka may redistribute partitions (rebalance). Rebalances can pause consumption during coordination and must be accounted for when designing processing times, offset commits, and local state handling.

An important distinction is that two different consumer groups read the same topic independently. For example:

```mermaid
flowchart TB
    T[(Topic: orders)]
    T --> P0[Partition 0]
    T --> P1[Partition 1]
    T --> P2[Partition 2]
    P0 --> G1[Group inventory]
    P1 --> G1
    P2 --> G1
    P0 --> G2[Group analytics]
    P1 --> G2
    P2 --> G2
    P0 --> G3[Group fraud-check]
    P1 --> G3
    P2 --> G3
```

In practice, each group has consumer instances receiving partitions according to its own assignment. The diagram only illustrates that each group can follow the same data stream with independent progress; it does not mean a single consumer reads all partitions simultaneously.

### 5.5. Offsets Are the Progress of a Consumer Group

Consumers typically commit offsets to record the position from which they can resume after a restart. Committing too early, before finishing record processing, can lead to missed processing if the consumer crashes. Committing after processing can cause records to be reprocessed if the process fails before the commit.

Therefore, offsets are tightly tied to delivery semantics:

- **At-most-once:** commit before or at the time of processing in a way that avoids duplicates, at the risk of losing processing if a failure occurs after the commit.
- **At-least-once:** process first and then commit; duplicate processing can occur if a failure happens before the commit.
- **Exactly-once:** requires coordinating transaction/idempotence mechanisms within supported boundaries. You cannot infer that every side effect to a database, email, or external API automatically becomes exactly-once simply because Kafka is used.

For critical business logic, combine appropriate offset commits with idempotent consumers, unique keys, inbox tables, or transactions at the target system. Guarantee boundaries must be clearly defined at each data boundary.

### 5.6. Brokers, Replication, and Fault Tolerance

Kafka runs across multiple brokers. Partitions can be configured with multiple replicas placed on different brokers. One replica is elected leader to handle read/write requests according to the partition mechanism; follower replicas replicate data from the leader.

The set of replicas keeping up with the leader is called **in-sync replicas (ISR)**. Producer `acks`, `min.insync.replicas`, and replication factor configurations affect acknowledgement levels and fault tolerance. For example, `acks=all` requires waiting for replicas in the ISR to acknowledge according to the protocol, while `min.insync.replicas` sets the minimum number of replicas for the broker to accept writes under the corresponding conditions. These settings must be understood and tested together; merely increasing the replication factor does not automatically guarantee every write has the desired durability.

Replication allows the system to keep operating when a broker fails within replica limits and leader election policies. It does not replace backups, disaster recovery plans, ISR monitoring, or data-loss handling procedures. Cluster design also needs to distribute replicas across racks/zones when infrastructure supports it.

Modern Kafka uses **KRaft** to manage cluster metadata via a controller quorum, replacing the ZooKeeper-dependent architecture of older releases. KRaft is part of the cluster metadata management and coordination architecture; it does not replace partition replication for topic data.

## 6. Comparing Traditional Queues and Kafka Logs

Both models can serve asynchronous communication, yet their data and progress management differ:

| Aspect | Typical Traditional Queue | Kafka Distributed Log |
|---|---|---|
| Primary unit | Message waiting to be delivered/processed | Record appended to a partition log |
| After processing | ACK usually marks the message complete and removes it from the pending set | Consumer commits offset; record remains retained per retention/compaction |
| Multiple consumers | Competing consumers split work; pub/sub may use separate subscriptions | Consumer groups share partitions; independent groups read the same topic |
| Progress tracking | Broker delivery/ACK state | Offset per partition and consumer group |
| Re-reading data | Usually requires separate storage, DLQ, or replay mechanisms | Can seek to an older offset while the record remains within retention |
| Ordering | Depends on the queue, consumer count, and broker mechanism | Ordered within a single partition; no global order across multiple partitions |
| Scaling | Usually scales workers and brokers under the queue model | Partitions topics and distributes partitions across brokers/consumers |
| Best suited for | Dispatching one job to a worker, task queues, background commands | Event streaming, multiple consuming applications, storing history and reprocessing |

This is a comparison of typical models, not a rigid definition for every product. Many message brokers support both queues and pub/sub, durable storage, replay, or partitioning. When evaluating technology, compare the exact features, limits, and configurations of the specific product.

## 7. End-to-End Example: Order Event Flow

### 7.1. If Using a Work Queue

Suppose the Order service sends a `ProcessOrder` message into a queue. A worker pool takes the message and executes the entire workflow. This works well if each order only needs one worker to process it once as an encapsulated workflow.

However, if Inventory, Payment, Shipping, and Analytics need to process independently, you must create separate queues or route to multiple subscriptions. When adding a new consumer, you must ensure events are routed to that subscription. Replaying history to build reports also requires a separate storage mechanism if messages have already been ACKed and removed from the queue.

### 7.2. If Publishing Events to Kafka

The Order service emits `OrderCreated` to the `orders` topic. Independent groups read the same topic:

```mermaid
flowchart LR
    O[Order Service] --> K[(Kafka topic: orders)]
    K --> I[Inventory group]
    K --> P[Payment group]
    K --> S[Shipping group]
    K --> A[Analytics group]
    K --> F[Fraud group]
```

Each group has its own offset. If Analytics stops for two hours, the other groups continue reading. When Analytics comes back online, it can resume from its committed offset if the needed records are still within retention. A new group can read from the latest offset or from the beginning within retained data, depending on the offset initialization policy.

Suppose an order has events `OrderCreated`, `OrderPaid`, `OrderPacked`, `OrderShipped`. If all use `orderId` as the key, they are routed to the same partition and consumers can read them in the log order of that partition. However, event order is still determined by when producers write; if multiple independent services emit events, you must clearly design the authoritative emitters, valid state transitions, and rules for handling late-arriving events.

### 7.3. An Event Log Does Not Solve All Business Logic Automatically

Kafka transmits and stores events; it does not automatically guarantee that every consumer executes business logic correctly. The Inventory consumer still needs to handle concurrent stock updates. The Payment consumer still needs idempotency with the payment gateway. The Shipping consumer still needs retry rules and out-of-order event handling. The Analytics system still needs schema and data quality management.

Kafka provides the foundation for systems to exchange events at scale, while business correctness depends on producer, consumer, schema, key, transaction, and operational design across the entire system.

## 8. Is Kafka Event Sourcing?

The two concepts often appear together, yet they are not synonymous.

- **Event streaming** is the continuous emission, storage, processing, and transmission of event streams between systems.
- **Event sourcing** is an application design approach in which business state is built from the sequence of recorded events; current state can be reconstructed by replaying events.

Kafka can serve as the transport or partial event stream storage infrastructure for an event-sourced system. However, having events in a topic does not automatically make an application event-sourced. An application can use Kafka to emit integration notifications while a relational database remains the system of record.

When using Kafka as a data source for a processing flow, clearly determine:

- Whether the event is a business fact that happened or merely a technical notification.
- Who is responsible for emitting the event and ensuring nothing is missed during database writes.
- Whether the data requires long-term retention, business immutability, or regulatory archival.
- Whether snapshots or state reconstruction mechanisms are needed.
- How older schemas are kept compatible with newer consumers.

In particular, writing to a database and sending to Kafka as two independent commands can cause dual-write errors: the database commits while publish fails, or publish succeeds while the database transaction rolls back. Transactional outbox is a common pattern: write business changes and an outbox record within the same database transaction, then a process converts outbox entries into Kafka events. This pattern reduces the risk of state divergence between the two systems.

## 9. Choosing a Queue or Kafka in Practice

Not every system needs event streaming. Choose based on data requirements and how consumers operate.

### A Queue Is Usually Suitable When

- Each message represents a job that needs to be completed by one worker.
- Per-message ACK, redelivery, delays, priorities, or task-processing routing mechanisms are needed.
- Multiple applications do not need to re-read the same event history over a long period.
- You want to operate a simpler intermediary for moderate workloads.

### Kafka Is Usually Suitable When

- An event needs to be consumed by multiple independent systems.
- Data needs to be retained for a period so consumers can read at their own pace.
- Replaying data is needed to recover state, build new consumers, or recalculate results.
- High throughput is needed by splitting topics into partitions and distributing across a broker cluster.
- Integrating multiple data sources and sinks via Kafka Connect, or processing streams with Kafka Streams or other stream processing platforms, is needed.
- Observing consumer progress via offsets, lag, and partition status is needed.

### Both Can Be Used Together

A system can use Kafka to distribute domain events to multiple systems, and then each consumer can push specific jobs into its own queue for workers to process with retry, priority, or delay policies. For example, the `orders` topic emits order events; the notification consumer pushes email-sending requests into an `email-jobs` queue.

A hybrid architecture increases the number of components to operate. Use it only when the benefits of separating event streams and job management are sufficiently clear. Avoid adding another broker simply because a technology is popular.

## 10. What Needs to Be Designed When Migrating from a Queue to Kafka

Migrating from a queue to Kafka is not just swapping producer/consumer libraries. You must review processing contracts and assumptions the legacy system relied on.

1. **Clarify message semantics:** was the old message a command requesting work or an event describing what happened? Do not turn a command into an event just by renaming the topic.
2. **Choose topics and keys:** group by event type, define keys to preserve order per business entity, and estimate partition counts.
3. **Design schemas:** agree on event names, event ID, entity ID, timestamp, version, correlation ID, and payload. Establish rules for adding/removing fields and verifying compatibility.
4. **Design consumer groups:** each logical application needing independent progress should have its own group. Instances of the same application typically share a group to divide partitions.
5. **Choose retention:** data must be retained long enough for downtime, recovery, and replay. Account for generated volume and growth rate.
6. **Define delivery semantics:** choose when to commit offsets, how to handle duplicates, retries, and DLQs. Do not assume a queue ACK is directly equivalent to an offset commit.
7. **Ensure ordering:** choose appropriate keys and define behavior during retries, rebalances, or late-arriving events.
8. **Ensure reliable event emission:** if business data resides in a database, evaluate transactional outbox or CDC mechanisms to avoid dual-writes.
9. **Plan observability:** monitor producer errors, request latency, consumer lag, rebalances, partition skew, ISR, and disk usage.
10. **Cut over in a controlled manner:** run in parallel or with a shadow consumer, compare results, choose a cutover point, define rollback procedures, and avoid triggering the same business side effect twice.

A common mistake is keeping the legacy queue while independently publishing to Kafka and assuming both always hold the same data. If the process stops between the two operations, one side may receive the message while the other does not. Use an outbox, CDC, or a synchronization process capable of detecting and reconciling discrepancies.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Kafka is just a high-speed traditional queue | Kafka is a distributed log; consumer groups can distribute load like a queue, but records are kept per retention instead of being deleted immediately after one consumer ACKs |
| A record can only be read by one application | Multiple independent consumer groups can read the same topic |
| Offset is a topic-wide sequence number | Offsets belong to each partition; a multi-partition topic has no single global order |
| Adding consumers always increases throughput | Consumers in the same group only parallelize up to the number of assigned partitions; excess consumers may remain idle |
| Kafka guarantees exactly-once for all business logic | Exactly-once has specific scope and conditions; side effects on external systems still require idempotency or transaction coordination |
| Long retention means data is stored forever | Retention depends on time/size and data can be deleted; replication also does not replace backups |
| Kafka replaces all message queues | Queues remain well-suited for task dispatch, delays, priorities, and ACK-based workflows |
| Using Kafka means the application is event-sourced | Event streaming and event sourcing are two different concepts |

## 12. Mental Model Summary

The progression can be viewed across three models:

```mermaid
flowchart TD
    A[Point-to-point / Queue] -->|One message delivered to a worker| B[Publish / Subscribe]
    B -->|Multiple subscriptions need independent progress| C[Distributed Event Log]
    C -->|Partitions, offsets, replication, retention| D[Event Streaming Platform]
```

- **Queue:** focuses on delivering a job to a consumer and acknowledging completion.
- **Pub/sub:** focuses on broadcasting a message to multiple independent subscriptions.
- **Distributed event log:** stores events in order within partitions, allowing consumers to track their own offsets, re-read, and process at their own pace.
- **Kafka:** implements the distributed log across a broker cluster, with producers, consumer groups, partitions, replication, retention, and an integration ecosystem.

When designing a system, start with the business question: is the data a job to be handed off once, or an event that multiple systems need to observe and process independently? The answer helps decide whether to use a queue, pub/sub, Kafka, or a combination of models.

## 13. Self-Check Questions

1. In a traditional queue, what does an ACK mean and why do consumers still need idempotent processing?
2. Why can multiple consumer groups read the same Kafka topic without consuming each other's data?
3. Is an offset scoped to a single partition or the entire topic? How does this affect ordering?
4. When a consumer is down longer than the retention period, what can happen to the data it has not yet read?
5. Why can adding consumers to a group not achieve parallelism beyond the number of assigned partitions?
6. How do Kafka replication, retention, and backups solve different problems?
7. In an order creation flow, why should you consider using `orderId` as the key?
8. How does event streaming differ from event sourcing?
9. When migrating from a queue to Kafka, why should ACK, offset commits, retries, and DLQs be revisited?
10. In which scenarios is a dedicated work queue still a more reasonable choice than Kafka?

## 14. References

- Apache Kafka documentation: <https://kafka.apache.org/documentation/> — architecture, topics, partitions, producers, consumers, and broker configuration.
- Apache Kafka design: <https://kafka.apache.org/documentation/#design> — Kafka's design decisions, log, replication, and consumers.
- Apache Kafka protocol: <https://kafka.apache.org/protocol> — request/response protocol and API between clients and brokers.
- Apache Kafka operations: <https://kafka.apache.org/documentation/#operations> — operations, monitoring, and cluster management.

When implementing, cross-reference documentation with the Kafka release in use. Defaults, APIs, and operational procedures can change across versions; this overview explains the architectural model and does not replace configuration guides for a specific release.
