# Designing Event Flows Around Business Domain Boundaries

An easily operable Kafka system starts from how the business divides responsibilities, not from creating a large number of topics. Every event needs to answer three questions: **what business fact just happened, which domain owns that fact, and which domains need to know?** When these boundaries are clear, producers can publish stable contracts, consumers evolve independently, and event flows remain understandable as the system scales.

This lesson focuses on designing event flows for an event-streaming system using Apache Kafka. The examples use Java and Spring Kafka; the principles of domain boundaries, event contracts, partitioning, reliability, and observability also apply to other event-driven platforms.

After this lesson, learners can:

- Identify the business domain that owns an event and the domains that consume that event.
- Distinguish between a domain event, an integration event, and a command.
- Design topics, event keys, and partitions based on business needs.
- Build event contracts that can evolve without breaking consumers.
- Combine outbox, idempotency, retry, and consumer groups for reliable event processing.
- Recognize when to use Kafka Connect, Kafka Streams, or a workflow orchestration service.

## 1. Start from Business Boundaries

Consider a retail system with business capabilities: ordering, payments, inventory management, and shipping. Each capability has its own rules, data, and language:

| Business Domain | Primary Responsibility | Examples of Domain Facts That Can Be Published |
|---|---|---|
| Orders | Receive orders, validate items, manage order status | **OrderPlaced**, **OrderCancelled** |
| Payments | Collect payments, issue refunds, manage transaction outcomes | **PaymentAuthorized**, **PaymentDeclined**, **RefundCompleted** |
| Inventory | Reserve stock, fulfill stock, adjust inventory | **StockReserved**, **StockReservationFailed**, **StockReleased** |
| Shipping | Create shipments, track deliveries | **ShipmentCreated**, **ShipmentDelivered** |

A domain must own the data and rules that determine its state. For example, Payments decides whether a payment is approved or declined; Orders should not infer that outcome by reading Payments' transaction table directly.

Kafka helps domains exchange events without making synchronous calls between services. However, Kafka does not create good boundaries on its own. If Orders and Payments write to the same database or depend on the internal structure of a service, moving data through Kafka only changes the transport mechanism without removing coupling.

A clear domain boundary has the following characteristics:

1. It has a single owner responsible for the meaning and correctness of the data.
2. It has a consistent business language. For example, "order placed" has a specific meaning distinct from "order record created."
3. It publishes the facts that other domains need to know, rather than exposing its entire internal structure.
4. It can change its internal implementation without forcing every consumer to change.

## 2. Distinguish Command, Domain Event, and Integration Event

These three concepts often appear in the same flow, yet carry different meanings.

| Concept | Meaning | Example |
|---|---|---|
| Command | Requests a component to perform an action; may succeed or fail | **PlaceOrder**, **AuthorizePayment** |
| Domain event | A fact that occurred inside a domain, meaningful to that domain model | **OrderValidated**, **PaymentCaptured** |
| Integration event | An event contract published by one domain for use by other domains or external systems | **OrderPlaced**, **PaymentAuthorized** |

A command usually expresses intent in the imperative mood. An event describes what has already happened in the past tense. Consumers should not interpret an event as a request to perform an action on the producer's behalf. For example, **PaymentAuthorized** announces that payment authorization has been confirmed; it does not ask consumers to charge the payment again.

A domain event may exist only inside a single service's process. When a fact needs to be shared across domain boundaries, the service translates it into an integration event with a public contract. This translation can strip internal data, rename fields to fit a shared language, or consolidate multiple implementation details into one stable business fact.

**Event names should describe business facts**, typically in the past tense:

- Good: **OrderPlaced**, **PaymentAuthorized**, **StockReserved**.
- Unclear: **OrderUpdated**, **PaymentChanged**, **InventoryData**.

A name like **OrderUpdated** does not tell consumers what changed or what that change means. If a consumer has to query the entire order record just to guess the cause, the event contract may be too generic.

Avoid publishing every database table change directly as a business event. **orders_row_updated** is a technical storage signal; **OrderPlaced** is a business fact another domain can use to start the fulfillment workflow. Both types of data can be useful, but they serve different purposes and have different levels of stability.

## 3. Model Flows Around the Business Lifecycle

Before choosing topics, describe an end-to-end business scenario. For a new order, the design team needs to determine:

- What conditions make an order considered placed?
- Which domain has the authority to emit the event confirming that?
- Which domains need to react, and what minimum data do they need?
- If a step fails or times out, does the workflow continue, retry, or compensate?
- Which event represents the final outcome that the customer or other systems need to observe?

An illustrative flow:

~~~mermaid
flowchart LR
    A["Orders<br/>Confirm order"] -->|OrderPlaced| K[("Kafka")]
    K --> B["Payments<br/>Authorize payment"]
    B -->|PaymentAuthorized| K
    B -->|PaymentDeclined| K
    K --> C["Inventory<br/>Reserve stock"]
    C -->|StockReserved| K
    C -->|StockReservationFailed| K
    K --> D["Orders<br/>Update status"]
    K --> E["Shipping<br/>Prepare shipment"]
~~~

The diagram shows messages that can be published through Kafka; it does not imply every step must run simultaneously or without workflow control. In a real implementation, **OrderPlaced** is emitted only after Orders validates the order according to its rules. Payments and Inventory each decide how to process it and then publish outcomes they own.

If a workflow has multiple steps, timeouts, error branches, and compensating actions, consider using a **Saga**. There are two common ways to organize it:

- **Choreography:** each domain reacts to events and publishes the next event. This fits short workflows with few branches and relatively independent steps.
- **Orchestration:** a process manager or saga coordinator tracks workflow state, sends commands, and decides the next step. This is easier to follow when there are timeouts, multiple branches, or compensating actions.

For example, if payment is declined after Inventory reserved stock, the workflow can send **ReleaseStockReservation** or an equivalent command. The **StockReleased** event confirms that the release took place. Never emit a speculative event like **StockReleased** simply upon sending the request; an event must reflect the actual outcome.

Also avoid turning every minor change into a cross-domain event chain. Keep internal rules inside the owning domain. Publish events only when a consumer genuinely needs to know or when the event forms a valuable part of the business contract.

## 4. Design the Event Contract

An integration event needs sufficient metadata for identification, tracing, and safe processing. An envelope typically includes:

| Field | Purpose |
|---|---|
| **eventId** | Unique identifier for one event emission; used to prevent duplicate processing |
| **eventType** | Event type, for example **OrderPlaced** |
| **eventVersion** | Contract or payload version |
| **occurredAt** | Timestamp when the event occurred in the source domain |
| **producer** | Service or domain emitting the event |
| **aggregateId** | Identifier of the related business entity, often used as the Kafka key |
| **correlationId** | Links steps belonging to the same workflow |
| **causationId** | Identifies the message or event that led to the current event |
| **payload** | Business data selected for publication |

Abbreviated JSON payload example:

~~~json
{
  "eventId": "evt-7f31a9",
  "eventType": "OrderPlaced",
  "eventVersion": 1,
  "occurredAt": "2026-11-20T09:15:30Z",
  "producer": "orders-service",
  "aggregateId": "order-10482",
  "correlationId": "checkout-8831",
  "causationId": "cmd-place-order-8831",
  "payload": {
    "orderId": "order-10482",
    "totalAmount": "1250000.00",
    "currency": "VND",
    "items": [
      {
        "sku": "SKU-RED-01",
        "quantity": 2
      }
    ]
  }
}
~~~

The identifiers in this example are illustrative. Production data must follow your system's identifier conventions. For monetary values, transmit both the amount and the currency code; choose an appropriate decimal representation to avoid binary floating-point precision drift.

A contract should publish enough for consumers to fulfill their responsibilities without turning into a replica of the entire source database. For instance, Shipping may need **orderId**, the confirmed shipping address, and the line items to deliver. It does not necessarily need passwords, internal notes, or Orders' operational audit history.

### 4.1. Schema Management and Compatible Changes

When multiple producers and consumers exist, the schema is part of the API. You can use JSON Schema, Avro, or Protocol Buffers; in multi-team systems, a Schema Registry helps manage versions and enforce compatibility checks before deployment.

Useful schema evolution practices:

- Add new fields in a way older consumers can ignore; set defaults or clearly define behavior when a field is missing.
- Never change the meaning of an existing field.
- Never reuse an old field name for a different concept.
- Consumers should handle unknown enum values to avoid failing when producers introduce new states.
- Do not remove or change the type of a field currently used by consumers without a migration plan.
- Check schema compatibility in build and deployment pipelines.

You can use **eventVersion** or schema versions to identify payload structure. Not every change requires creating a new topic. Compatible changes can usually evolve within the same contract. Breaking changes require a migration plan: create a new event type or contract version, run both in parallel during a transition period if needed, update consumers, and only then retire the old contract.

Versioning in a topic name and schema versioning are two distinct decisions. For example, **sales.order-events.v1** can represent a version-managed topic contract; **eventVersion: 2** can represent the payload version of an event type. Choose a consistent convention and document it clearly in the domain documentation.

## 5. Design Topics and Partitions Around Usage Needs

A topic is Kafka's unit of storage and operation. Name topics after the owning domain or a business stream with a clear lifecycle, for example:

- **sales.order-events.v1**
- **payments.payment-events.v1**
- **inventory.stock-events.v1**
- **shipping.shipment-events.v1**

Avoid creating a separate topic for every minor event if they share the same owner, retention policy, and consumer groups. Conversely, a single global topic holding every event across every domain obscures ownership, access policies, and data handling rules. Decisions to split topics should be driven by differences in ownership, load, security, retention, compaction, and consumer access patterns.

### 5.1. Choosing the Message Key

Kafka writes records into partitions. Within the same topic, records with the same key are typically routed to the same partition according to the active partitioner. Kafka guarantees ordering within a partition; Kafka does not guarantee global ordering across multiple partitions.

Therefore, if changes to an order must be processed in order, use **orderId** as the key for events in the order lifecycle:

~~~text
key   = order-10482
value = OrderPlaced(...)
~~~

If you use **customerId** as the key, all orders from a single customer can land in the same partition. That can be helpful if consumers need per-customer ordering, but it can create hot spots when a single customer generates high event volume. Choose the key based on **the entity whose business ordering must be preserved**, not simply the easiest field to obtain.

Key points to keep in mind:

- Ordering is preserved only within a single partition and according to the order records were written to that partition.
- Events sharing a key must use the same partitioning rule.
- Increasing the partition count can change which partition is selected for a key under the default hash-based partitioner; if long-term per-key ordering is critical, plan partition increases carefully.
- Do not rely on application-side timestamps to replace Kafka ordering. Machine clocks can drift and events can arrive late.
- If a consumer processes records from the same partition concurrently, the consumer itself must preserve processing order when the business requires it.

### 5.2. Choosing Retention and Compaction

Retention determines how long Kafka keeps records based on time or size policies. It directly affects replay capability, consumer recovery, and storage cost. Choose the retention period based on acceptable outage duration, audit requirements, and data reconstruction needs.

Log compaction retains the latest record per key after compaction runs, making it suitable for topics representing latest state or changelogs. It does not replace retention for every business event stream: if you need the full history of each order placement, payment, or shipment, configure a retention policy aligned with that history.

Replication factor, **min.insync.replicas**, **acks**, and broker configuration determine durability when brokers fail. These values should be chosen together with the system's availability and data loss tolerance requirements; increasing replication also increases storage cost and network traffic.

## 6. Ensuring Reliable Processing: Outbox, Idempotency, and Retry

A business-valid event flow can still fail when an application crashes between two operations. A common case is a service both updating a database and sending an event to Kafka:

1. The order is successfully written to the database.
2. The application crashes before sending **OrderPlaced**.
3. The database has the order, but consumers never receive the event.

The reverse can also occur if the event is sent first and the database transaction rolls back. A Kafka producer transaction does not automatically create an atomic transaction spanning a relational database and Kafka.

### 6.1. Transactional Outbox

The outbox pattern closes the gap between writing business data and recording the event to publish. Within the same database transaction, the service writes the business state and inserts a record into an outbox table. A relay process or CDC connector reads the outbox and publishes the record to Kafka.

~~~text
BEGIN DATABASE TRANSACTION
  UPDATE orders ...
  INSERT INTO outbox(event_id, aggregate_id, event_type, payload, created_at)
COMMIT

Outbox relay / CDC
  -> publish record to Kafka
  -> mark or checkpoint published record
~~~

If the transaction rolls back, neither the order update nor the outbox record exists. If the relay resends after an error or lost acknowledgement, consumers can still receive duplicates; therefore, outbox must be paired with idempotency. The relay needs clear checkpointing, retry, and failed-record handling strategies.

Kafka Connect with a CDC connector can turn outbox table changes into Kafka records. Configure the connector and record format appropriately while keeping the integration event contract at the application layer or in an intentional transformation step. Do not force business consumers to depend directly on every internal column of the orders table.

### 6.2. Idempotent Consumers

Kafka is commonly designed so that consumers can receive a record again when processing succeeded before the offset was committed, or when the application restarts. Handlers should therefore be safe when processing the same event multiple times.

A common approach uses **eventId** as a unique key in an inbox or processed-events table:

1. The consumer receives the event.
2. Within a database transaction, attempt to insert **eventId** into the inbox with a unique constraint.
3. If **eventId** already exists, treat it as a duplicate and finish safely.
4. If it is a new event, update the business data and commit in the same transaction.
5. Acknowledge the offset only after processing completes according to the listener container configuration.

Writing to the inbox and updating business state must occur in the same database transaction. If the inbox write succeeds while the business update fails in a separate transaction, the consumer could skip the event on redelivery even though the business work never happened.

Idempotency must also extend to external side effects. For example, if a consumer calls a payment gateway or shipping API, use a provider-supported idempotency key or persist request state to avoid sending the same operation multiple times.

### 6.3. Retry, Dead-Letter Topics, and Ordering

Retries fit errors that are likely transient, such as an overloaded dependency. Distinguish transient errors from data or contract errors that cannot resolve themselves:

- Transient errors: retry with backoff and a maximum attempt limit.
- Unprocessable data errors: route to a dead-letter topic (DLT/DLQ) after logging and attaching necessary metadata.
- Schema or version errors: fix compatibility or deploy a matching consumer; infinite retries will not fix the root cause.

Delayed retry topics keep a partition from blocking too long, but can change processing order. For instance, **OrderPlaced** moves to a retry topic while **OrderCancelled** proceeds on the main topic; the consumer may observe the cancellation before placement. If per-aggregate ordering is mandatory, design key-aware retries and workflows so subsequent events for the same aggregate do not overtake a failing event. Options include pausing the partition, holding pending state per aggregate, or using an order-preserving retry mechanism.

A DLQ must have a team or process responsible for handling it. Sending events to a DLQ without alerts, inspection tooling, and a replay procedure merely moves failures somewhere harder to see. When replaying, preserve the original **eventId** or supply dedicated replay metadata to avoid accidentally executing business logic twice.

### 6.4. Understanding Exactly-Once Correctly

Kafka supports idempotent producers and transactions to reduce producer-retry duplicates, as well as consume-process-produce workflows with exactly-once semantics when properly configured—such as in Kafka Streams or a Kafka transaction spanning Kafka reads and writes.

This does not mean every side effect outside Kafka executes strictly once. A database write, HTTP call, or external provider request still requires its own transaction boundary, outbox/inbox, or idempotency. Clearly define the scope of any exactly-once guarantee before using that term in system requirements.

## 7. Organize Consumer Groups by Service

A consumer group represents a set of consumers sharing the load of reading a topic. Within a group, each partition is assigned to at most one consumer in that group at any given time. If there are more consumers than partitions, some consumers will receive no partitions to process.

Independent services needing the same data should use separate groups:

| Consumer | Consumer Group | Purpose |
|---|---|---|
| Fulfillment | **fulfillment-service** | Start delivery processing after an order is placed |
| Analytics | **analytics-order-projection** | Update analytical models |
| Notification | **notification-service** | Send relevant notifications |
| Risk | **risk-evaluation-service** | Evaluate risk signals |

Instances of the same service share a **group.id** to divide partitions. If Analytics and Fulfillment share a group, they split records between them instead of each service receiving the full event stream. This is a frequent configuration mistake when designing consumer groups.

Partition count should account for desired parallelism, throughput, message size, and per-key ordering. More partitions are not always better: they increase management overhead, can affect rebalance duration, and complicate preserving key ordering when configuration changes.

## 8. Applying This with Java and Spring Kafka

An integration event DTO can be represented as a Java record. The following example illustrates a compact contract for **OrderPlaced**:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record OrderPlacedV1(
    String eventId,
    Instant occurredAt,
    String orderId,
    BigDecimal totalAmount,
    String currency,
    List<OrderLine> items,
    String correlationId
) {
    public record OrderLine(String sku, int quantity) {}
}
~~~

The producer sends **orderId** as the key so events for the same order go to the same partition:

~~~java
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private static final String TOPIC = "sales.order-events.v1";

    private final KafkaTemplate<String, OrderPlacedV1> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderPlacedV1> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(OrderPlacedV1 event) {
        kafkaTemplate.send(TOPIC, event.orderId(), event);
    }
}
~~~

This snippet illustrates topic and key selection; in real applications, publishing should be triggered from an outbox relay when you need database updates and event publication to stay consistent. Configure matching serializers and deserializers on producer and consumer. For contracts shared across teams, consider formal schema formats and a Schema Registry rather than letting each service infer JSON independently.

Illustrative producer configuration in Spring Boot:

~~~yaml
spring:
  kafka:
    producer:
      acks: all
      properties:
        enable.idempotence: true
~~~

**acks: all** requires acknowledgement from in-sync replicas according to broker configuration; it must be paired with an appropriate replication factor and **min.insync.replicas**. **enable.idempotence** helps the producer handle retries more safely within Kafka's guarantees. This setting does not replace an outbox.

The Fulfillment service consumer can use a listener like this:

~~~java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPlacedListener {
    private final FulfillmentHandler handler;

    public OrderPlacedListener(FulfillmentHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(
        topics = "sales.order-events.v1",
        groupId = "fulfillment-service"
    )
    public void onOrderPlaced(OrderPlacedV1 event) {
        handler.handleIdempotently(event);
    }
}
~~~

**handleIdempotently** is where the inbox check or equivalent deduplication mechanism lives. With a listener container that commits automatically after successful listener execution, let exceptions propagate when processing does not complete so the error handler performs configured retries or DLQ routing. If using manual acknowledgment, acknowledge only after the business transaction commits. Verify **AckMode**, error handler, retry policy, and transaction manager in your specific application setup; never assume adding **@KafkaListener** alone gives once-only processing.

## 9. When to Use Kafka Connect and Kafka Streams?

Kafka Connect fits moving data between Kafka and external systems via connectors—such as database CDC, syncing to a data warehouse, or integrating a storage system. Connect reduces custom integration code, though a connector does not determine business meaning on its own. If CDC captures **orders** table changes, decide whether consumers need raw change data or an integration event like **OrderPlaced**. When a business contract is needed, introduce an explicit transformation step and schema governance.

Kafka Streams fits stream record processing: filtering, transforming, stream/table joins, key-based aggregations, and building projections. For instance, a projection can aggregate placed orders per day or populate a query read model. When joining or aggregating, understand keys, partitioning, state stores, and event time. Do not let a stream processor quietly usurp business rules owned by another domain.

Choose tools by responsibility:

- Connect: integrating and moving data between Kafka and external systems.
- Streams: transforming, joining, and aggregating streaming data.
- Domain services: enforcing business rules and emitting domain-owned integration events.
- Process manager/Saga: tracking multi-step cross-domain workflows with branching outcomes.

## 10. Observing and Governing Event Flows

An event flow is only operable when the team knows who owns it, how it is performing, and how errors are handled.

For each topic, document:

- Responsible domain and team.
- Meaning of each event type and its corresponding schema.
- Producers, active consumer groups, and their purposes.
- Key, partition strategy, retention, replication, and access policies.
- Procedures for retry, DLQ, replay, and schema changes.

Metrics to monitor include:

- Consumer lag per group and partition.
- Read/write rates, throughput, and record sizes.
- Elapsed time from **occurredAt** until consumer completion.
- Error rates, retries, DLQ records, and rebalance counts.
- Broker health, replicas, ISR, and disk utilization.

Include **eventId**, **correlationId**, **causationId**, and trace context in logs or traces to connect processing steps across services. Avoid logging sensitive payloads unless necessary and covered by proper safeguards. For personal data, minimize published fields, define retention limits, and restrict topic read permissions with ACLs.

Consumer lag alerts should be grounded in acceptable business delay rather than one fixed threshold for all topics. A dashboard update topic might tolerate several minutes of lag; a payment confirmation topic may require a much tighter threshold. Every stream needs clear SLOs and an accountable owner.

## 11. Capstone Example: Designing an Order Placement Flow

Suppose the requirement is that when a customer places an order, the system must authorize payment, reserve inventory, and initiate shipping. An initial design might look like this:

| Component | Decision |
|---|---|
| Owner of **OrderPlaced** | Orders |
| Published topic | **sales.order-events.v1** |
| Key | **orderId** |
| Consumer groups | One independent group per service |
| Owner of **PaymentAuthorized** | Payments |
| Owner of **StockReserved** | Inventory |
| Event persistence | Orders writes to outbox in the same transaction that creates the order |
| Duplicate protection | Consumers store **eventId** in an inbox with a unique constraint |
| Multi-step workflow | Saga tracks outcomes, timeouts, and compensating actions |
| Monitoring | Correlation ID, consumer lag, retries, and DLQ |

Processing sequence:

1. Orders validates inputs and ordering rules. In a single transaction, Orders saves the order in a pending state and inserts **OrderPlaced** into the outbox.
2. The outbox relay publishes the event to **sales.order-events.v1** with key **orderId**.
3. Payments consumes the event in its own group, handles it idempotently, and executes payment processing. Payments publishes **PaymentAuthorized** or **PaymentDeclined**.
4. The Saga receives the payment outcome. If authorized, the workflow asks Inventory to reserve stock. If declined, it transitions the order to the appropriate status and ends or runs required compensation.
5. Inventory publishes **StockReserved** or **StockReservationFailed**. The Saga and Orders handle the outcome per agreed rules.
6. When conditions are met, Shipping receives the required information and creates a shipment. Shipping publishes shipping lifecycle events.
7. Analytics or Notification consumers read the same stream in their own consumer groups without affecting record delivery to Fulfillment or Shipping.

This design lets each domain evolve its internal storage and logic as long as published contracts remain intact. It also makes edge cases explicit: redelivered events, mid-processing consumer crashes, failed payments, expired stock reservations, and steps taking longer than expected.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using one topic for all event types across all domains | Hard to define ownership, ACLs, and retention | Split by domain or stream with distinct operational policies |
| Creating a topic per tiny event | Increases governance and configuration overhead | Group events sharing domain, lifecycle, and policies |
| Publishing table names or CRUD events as business contracts | Consumers couple to database structure | Translate into integration events with clear semantics |
| Using **customerId** as key when per-order order is required | Events of an order may not process in expected order | Choose the key matching the aggregate needing ordering |
| Sharing one **group.id** across all consumers | Services split records and miss required data | Use a separate group per independent application |
| Assuming Kafka guarantees global ordering | Incorrect results when a topic has multiple partitions | Design ordering within key/partition boundaries |
| Committing offsets before saving results | Processing can be lost on application crash | Commit only after durable processing succeeds |
| Infinite retries or no DLQ | Partitions can block and failures become hard to investigate | Classify errors, bound retries, and monitor DLQs |
| Believing exactly-once covers databases and HTTP | External side effects can still duplicate or diverge | Use outbox/inbox and idempotency at external boundaries |
| Changing schemas without checking consumers | Old consumers can break | Run compatibility checks and follow rollout plans |

## 13. Pre-Production Event Flow Checklist

Before creating topics and deploying producers/consumers, verify:

- [ ] The owning domain and business meaning of each event are defined.
- [ ] Events describe facts that happened, not commands or vague CRUD notices.
- [ ] Payloads contain only data consumers need and do not expose unnecessary internals.
- [ ] Appropriate **eventId**, event type/version, occurrence timestamp, and correlation metadata are present.
- [ ] Schemas have compatibility rules and a version release process.
- [ ] Topics have clear owners, keys, partitions, retention, replication, and ACLs.
- [ ] Keys reflect ordering scope; Kafka's ordering boundaries are understood.
- [ ] Producers have a reliable delivery strategy; outbox is used when database synchronization is required.
- [ ] Consumers are idempotent and acknowledge offsets only after durable processing.
- [ ] Retry, DLQ, replay, and poison-message handling are defined.
- [ ] Each application needing the full stream has an independent consumer group.
- [ ] Logging/tracing, lag alerts, on-call ownership, and recovery procedures are in place.

## 14. Self-Check Exercises

**Exercise 1:** An Inventory service emits **ProductRowUpdated** whenever stock quantity changes. Orders needs to know when stock can be reserved. Propose a better integration event, identify the owning domain, and list the minimal fields to publish.

**Hint:** Start from the business fact Orders needs to know, such as **StockReserved** or **StockReservationFailed**. Inventory can still use CDC for technical purposes, but cross-domain contracts should express business outcomes.

**Exercise 2:** A topic has 12 partitions. Both Fulfillment and Analytics need to receive every **OrderPlaced**. Choose the number of consumer groups and explain how instances share the workload.

**Hint:** Use one group for Fulfillment and one group for Analytics. Within each group, instances divide the partitions; between the two groups, each receives the stream independently.

**Exercise 3:** A consumer updated its database but crashed before committing its offset. Upon restart, the event is redelivered. Describe how to avoid creating two shipments.

**Hint:** Use **eventId** or a business idempotency key with a unique constraint inside the same transaction as the business update. If shipment creation calls an external system, enforce an idempotency key or reconciliation mechanism at that boundary.

Good event flow design ensures each domain publishes the facts it owns, consumers depend only on necessary contracts, and Kafka handles distribution, retention, and partition-based scaling. When business boundaries, schemas, keys, consumer groups, and recovery strategies are decided together, an event-streaming system becomes far easier to evolve and operate.
