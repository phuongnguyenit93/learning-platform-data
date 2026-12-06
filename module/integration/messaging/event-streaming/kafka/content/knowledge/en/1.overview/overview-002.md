# How Events, Messages, and Event Streams Differ

When building an event streaming system with **Apache Kafka**, the three terms *event*, *message*, and *event stream* often appear side by side. Kafka documentation sometimes uses "event", "message", and "record" almost interchangeably. However, when designing a system, distinguishing their meanings helps determine the right data to emit, how to package it, how to organize topics, and how consumers handle ordering.

You can remember the three concepts through three questions:

- **Event:** What happened in the business domain?
- **Message:** What data is being sent or stored to communicate that?
- **Event stream:** Which events occur over a time sequence and are processed as a continuous flow?

An event can be packaged inside a Kafka message; multiple messages form a stream. They are related, but they are not the same concept.

## 1. An Event Is Something That Happened

An **event** is an occurrence or state change that has happened and carries business meaning. It describes a past fact, such as:

- **OrderPlaced:** a customer placed an order.
- **PaymentAuthorized:** a payment was authorized.
- **InventoryReserved:** inventory items were reserved.
- **OrderShipped:** the order was handed over to the shipping carrier.

An event typically has the following characteristics:

1. **Carries business meaning.** The name and data of the event indicate what the system just recorded, rather than merely describing a technical operation.
2. **Expresses what happened.** Event names typically use the past tense, such as OrderPlaced, UserRegistered, InvoiceIssued.
3. **Has an occurrence time.** The business occurrence timestamp (occurredAt) is useful for auditing, analytics, and time-based processing.
4. **Has data explaining the occurrence.** For example, an order-placed event contains the order ID, customer ID, total amount, and associated line items.
5. **Is treated as semantically immutable.** Once an event has been published, you should not silently edit it into a different fact. If the business state changes or needs correction, the system typically emits an adjustment or compensating event.

For example, when a customer places order ORD-1042, the order service emits the OrderPlaced event. This event is not a request to "create an order"; it is a notification that placing the order has completed.

### Events Differ from Commands

Events and commands often appear in the same system, yet they express two different intents.

| Concept | Meaning | Example |
|---|---|---|
| Command | Requests a component to perform an action | PlaceOrder, CancelOrder, ShipOrder |
| Event | Records an action or change that has occurred | OrderPlaced, OrderCancelled, OrderShipped |

A command can be rejected or fail; therefore, sending a command must not be treated as proof that the event occurred. Emit OrderPlaced only after the service has accepted and recorded the order according to business rules.

## 2. A Message Is the Unit of Data Being Transmitted

A **message** is the unit of data sent from one component to another or stored in a messaging system. A message answers the question "what data is in transit?". It can contain an event, but not every message is an event.

For example, a message may carry:

- A business event such as OrderPlaced.
- A command such as ShipOrder.
- A request or response between two services.
- A technical signal such as a heartbeat or coordination metadata.

In Apache Kafka, the unit written by a producer to a topic is more accurately called a **record**. In everyday conversation, developers also commonly call it a message or event. A Kafka record has the following main data components:

- **Key:** an optional key, commonly used to identify the related entity and determine which partition the record goes into.
- **Value:** the main payload; Kafka stores the value as bytes after the producer serializes the data.
- **Headers:** additional key-value pairs, such as content type, correlation ID, or tracing information.
- **Timestamp:** the timestamp of the record according to the topic/producer timestamp configuration.

When a record is written to Kafka, the broker also determines its storage location: **topic, partition, and offset**. Topic, partition, and offset are location metadata for the record in the log; they are not synonymous with the business fields inside the value.

For example, an order-placed event can be represented by the following JSON value:

~~~json
{
  "eventId": "evt-7f31",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-11-20T10:15:30Z",
  "aggregateId": "ORD-1042",
  "data": {
    "customerId": "CUS-018",
    "totalAmount": 1250000,
    "currency": "VND"
  }
}
~~~

The producer can send this record with key ORD-1042, the JSON above as the value, and a trace-id header for cross-service tracking. After Kafka writes the record, a consumer might observe information like:

~~~text
topic:     orders.events
partition: 2
offset:    481
key:       ORD-1042
value:     {"eventId":"evt-7f31","eventType":"OrderPlaced", ...}
headers:   trace-id=trace-92ab
~~~

The partition and offset values in the example are illustrative only. The broker assigns offsets within the scope of each partition. An offset identifies a record's position within a partition—not the order ID, not the business occurrence time, and not a global sequence number for the entire topic.

Point to remember: **an event describes the meaning; a message/record is the vehicle that transports and stores that meaning.** Kafka does not inherently understand what OrderPlaced means. The broker handles records, keys, values, headers, timestamps, and log positions; the application is responsible for interpreting the business content.

## 3. An Event Stream Is a Sequence of Events Over Time

An **event stream** is a sequence of events generated over time that can be processed continuously. A stream can keep producing as the system runs; therefore, consumers generally do not know its endpoint in advance.

For example, the lifecycle of an order can produce the sequence:

~~~text
OrderPlaced
    -> PaymentAuthorized
    -> InventoryReserved
    -> OrderPacked
    -> OrderShipped
~~~

Each element is a separate event. When published as records, those records form a data stream that other services can read to update state, send notifications, or analyze operations.

An event stream is not necessarily a single file or a single object. It is a logical view of a data sequence. In Kafka, a stream is typically organized and stored using one or more topics. A topic can have multiple partitions; therefore, you must understand ordering boundaries when speaking of a "sequence."

### Three Concepts in One Example

Suppose a customer places order ORD-1042:

1. **Event:** OrderPlaced — the business fact that the order was created.
2. **Message/record:** the Kafka record with key ORD-1042, value containing OrderPlaced data, along with headers and timestamp.
3. **Event stream:** the sequence of records reflecting changes to the order, such as OrderPlaced, PaymentAuthorized, and then OrderShipped.

~~~mermaid
flowchart LR
    E["Business Event<br/>OrderPlaced"] --> R["Kafka record<br/>key + value + headers"]
    R --> T["Topic: orders.events"]
    T --> P0["Partition 0"]
    T --> P1["Partition 1"]
    T --> P2["Partition 2"]
    P0 --> C1["Consumer group<br/>fulfillment"]
    P1 --> C1
    P2 --> C1
    P0 --> C2["Consumer group<br/>analytics"]
    P1 --> C2
    P2 --> C2
~~~

The diagram shows the same stream being used by multiple consumer groups for different purposes. Each group manages its own reading progress; the analytics group reading a record does not remove it from Kafka or prevent the order fulfillment group from reading that record.

## 4. How Does Kafka Organize an Event Stream?

To map the three concepts above onto Kafka, distinguish the following components.

### Producer Creates and Sends Records

A producer is an application or component that creates records and sends them to Kafka. In an event-driven system, a producer typically emits a record carrying a business event after the corresponding change has been recorded.

For example, Order Service records a successful order and then sends OrderPlaced to the orders.events topic. The producer can choose the order ID as the key so that events for the same order are generally routed to the same partition.

### Topic Names a Group of Records

A topic is a logical name for organizing a group of records that share the same purpose or subject, for example:

- orders.events
- payments.events
- inventory.events

Topics help producers and consumers agree on where to write and read data. A topic does not automatically guarantee that every record inside has the same event type; content conventions and schemas still need to be managed by the application.

### Partition Is an Ordered Log

A topic is divided into one or more partitions. Each partition is an append-only log of records. Within a single partition, Kafka maintains write order and assigns offsets to records.

If a producer sends events with the same key, the default partitioner typically routes them to the same partition. This is a common way to preserve processing order per entity, such as all events for ORD-1042.

Ordering is guaranteed only within a single partition. When a topic has multiple partitions, there is no global order guaranteed by Kafka across all partitions. Consumers can read partitions in parallel, so you cannot infer that an event in partition 0 always occurred before an event in partition 1 merely by comparing offsets.

If the business requires ordering for an order, choose an appropriate key such as orderId and ensure related events are written to the same topic/partition using the same routing rules. When changing the partition count or partitioner, re-evaluate key distribution and ordering assumptions.

### Offset Indicates Read Position

An offset is a record's position within a partition. Consumers use read or committed offsets to resume from the appropriate position after a restart.

An offset is not:

- A system-wide unique identifier for a business event.
- An exact timestamp of when the event occurred.
- A shared counter across all partitions in a topic.

Therefore, applications should still include eventId and a business timestamp such as occurredAt when identifying events, preventing duplicate processing, or performing time-based analysis.

### Consumer Groups Allow Multiple Applications to Read Independently

Consumers read records from topics. Consumers sharing the same group.id form a consumer group. Within a group, partitions are distributed among member consumers for parallel processing; at any given time, a partition is assigned to at most one consumer in the same group.

Different groups can read the same topic independently. For example:

- The fulfillment group reads orders.events to prepare shipments.
- The notification group reads the same topic to send emails or notifications to customers.
- The analytics group reads the same topic to aggregate metrics.

Each group maintains its own reading progress for each partition. This allows multiple applications to react to the same event without calling each other directly.

### Retention Enables Re-reading Data

Kafka stores records according to the topic's retention policy or broker configuration, such as by time or size. Records are not automatically deleted simply because a consumer has read them. Consequently, another consumer group can read the same data, and a group can re-read data as long as records remain in the log and the reading position is reset appropriately.

For topics using log compaction, Kafka can retain the latest value per key instead of keeping every historical version. Therefore, choose storage policies based on the data's purpose; do not assume every topic preserves full history indefinitely.

## 5. Why Does Distinguishing the Three Concepts Matter?

Properly distinguishing them helps solve common design issues:

| Design Question | Concept to Focus On | What Needs to Be Decided |
|---|---|---|
| What does the service need to announce? | Event | Event name, business meaning, timestamp, and payload data |
| How is the data packaged? | Message/record | Key, value, headers, serialization, and schema |
| How is the data grouped and read continuously? | Event stream | Topic, partition, key, consumer group, and retention |
| How to keep order for an order? | Stream and partition | Choose key by orderId, verify partitioning rules |
| How to avoid processing an event twice? | Event and consumer | Use eventId, idempotent processing, and proper offset management |
| How to let a new service read old data? | Stream and retention | Retention policy and starting read position of the consumer group |

Some practical principles:

- **Name events after facts that happened.** PaymentCaptured clearly states that payment was recorded; CapturePayment is a request to perform an action.
- **Use a stable event ID.** When a consumer encounters the same event again due to retries, restarts, or delivery semantics, eventId helps identify it and prevent applying business side effects multiple times.
- **Design versioned schemas.** Producers and consumers may be deployed at different times. Clear schemas and compatibility rules help avoid breaking older consumers when adding fields.
- **Choose keys based on ordering and load distribution needs.** Entity-based keys group related events into the same partition, but an overly hot key can create an unbalanced partition.
- **Do not use offset as a business identifier.** An offset is meaningful only within a partition; eventId, orderId, or business codes are what belong in reconciliation and data linking.
- **Design consumers to handle redelivery.** A consumer may re-read a record after an error or when committed progress does not accurately reflect already executed side effects. Data writes should have idempotency or appropriate transaction coordination mechanisms.

## 6. Common Misconceptions

**"Every message is an event."** Incorrect. A message only refers to the unit of transmission. A message can carry a command, request, response, or technical signal. Call it an event only when its content actually records something that happened.

**"A Kafka topic is a totally ordered stream."** Incorrect when a topic has multiple partitions. Kafka preserves order within each partition; across partitions there is no guaranteed global order.

**"Once a consumer finishes reading, Kafka deletes the message."** Incorrect regarding how Kafka stores logs. Records are kept according to retention or compaction policies, independent of how far a consumer group has read.

**"Offset tells when the event happened."** Incorrect. Offset is the position in a partition. To know the business occurrence time, store occurredAt; to know the record's position in Kafka, use partition and offset.

**"Having an event stream means you have implemented event sourcing."** Not necessarily. Event streaming is a way to publish, store, and process streams of records. Event sourcing is a way of designing business state where the history of events serves as the source of data to reconstruct state. A system using Kafka to transmit events does not automatically become an event sourcing system; that depends on the storage model, completeness of history, and state recovery rules.

## 7. Check Your Understanding

1. What is OrderPlaced? — It is an event, because it records that an order has been placed.
2. What is the JSON containing OrderPlaced sent to Kafka by the producer? — It is the value of a Kafka record; that record is the unit of message being transmitted.
3. What is the continuously read sequence OrderPlaced, PaymentAuthorized, OrderShipped? — It is an event stream.
4. What is ShipOrder? — It is a command, because it requests performing a shipping action.
5. Do two consumer groups reading the same topic share offset progress? — No. Each group manages its own progress.
6. If two events have the same key in the same partition, does Kafka preserve their write order? — Yes, within that partition. This cannot be generalized into global order across multiple partitions.

When designing a Kafka stream, start from the business meaning of the event, determine what data and metadata the record needs to carry, and only then choose the topic, key, partition, and consumer group. Going from meaning to transport and then to stream organization makes the system easier to scale, easier to observe, and easier to reprocess when needed.
