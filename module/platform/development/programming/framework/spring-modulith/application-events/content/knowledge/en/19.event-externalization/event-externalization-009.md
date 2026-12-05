# Identifying External Consumers

Event externalization moves application events from a Spring Modulith application to another system, typically via a message broker. To route properly, clearly identify **which system needs to receive the event, which communication destination it subscribes to, and how it will handle the data contract**.

Spring Modulith helps mark events for externalization and attach a target identifier to them. This target serves as routing information for the integration adapter to forward the event externally. It is not a list of active consumers and does not automatically discover subscribed applications. Actual consumers are determined through topic, exchange, queue, subscription, consumer group, and access control configurations on the messaging infrastructure.

## 1. Distinguishing consumers, destinations, and subscriptions

Three concepts are often conflated despite serving distinct roles:

| Concept | Answers the question | Example |
|---|---|---|
| External consumer | Which application or system uses the data? | billing-service, analytics-service |
| Destination | Where is the event sent? | Kafka topic orders.order-paid, AMQP exchange orders.events |
| Subscription | With what configuration does the consumer receive messages? | Kafka consumer group billing-service; queue billing.order-paid bound to exchange |
| Event contract | In what structure must the consumer parse the payload? | OrderPaid with eventId, orderId, occurredAt, total |

One destination can serve multiple consumers. For instance, both billing-service and analytics-service need to know an order was paid. The producer can emit a single event to a shared destination; each consumer registers an independent subscription to receive a copy per broker semantics.

Consumer names do not have to match destination names. Naming topics after individual consumers from the outset forces the producer to know the list of receiving applications and change whenever a new consumer arrives. Destinations organized by event or business contract group keep producers loosely coupled. Only create a dedicated destination for a single consumer when clear reasons apply, such as differing data, differing access rights, differing retention requirements, or separate operational policies.

## 2. Identifying who truly needs to receive an event

Before configuring externalization, start from business requirements. An event should only be sent outside when another system needs to react to that event or use that data for a defined purpose.

Catalog consumers by answering these questions:

- **Application name:** which system will receive and process the event?
- **Owner:** which team is responsible for operating the consumer and handling errors?
- **Purpose:** does the consumer use the event to update data, trigger a workflow, or run analytics?
- **Data scope:** does the consumer need the entire payload or only a subset of fields?
- **Latency:** must processing occur within seconds, minutes, or in batches?
- **Criticality:** if the consumer stops running, which business workflows are impacted?
- **Security:** is the consumer authorized to receive each of those fields?
- **Replayability:** can the consumer reprocess the same event without creating duplicate side effects?

For example, with OrderPaid, there may be two independent consumers:

| Consumer | Purpose | Required data | Delivery setup |
|---|---|---|---|
| billing-service | Record payment transaction | Order ID, amount, timestamp, transaction ID | Dedicated subscription |
| analytics-service | Update revenue metrics | Order ID, amount, timestamp, currency | Dedicated subscription |

If analytics-service stops, billing-service must continue receiving events. Two consumers should not share a single competing-consumers queue when each system needs to receive every event. With Kafka, the two consumers need distinct group IDs so each group receives an independent stream of records. With RabbitMQ, each consumer needs its own queue bound to the appropriate exchange and routing key.

The consumer inventory should be documented in an integration contract document or catalog managed by the platform team. That record should include owner, environment, destination, subscription, access permissions, and a contact process for changes. Annotations on the producer do not replace that catalog.

## 3. Setting a target identifier for events in Spring Modulith

Spring Modulith uses the **@Externalized** annotation to mark events to be sent outward. The annotation's value is the target identifier used by the externalization integration for routing. How the target maps to a concrete topic, exchange, or destination depends on the transport adapter and application configuration.

For example, an order payment event:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("orders.order-paid")
public record OrderPaid(
    UUID eventId,
    UUID orderId,
    BigDecimal total,
    String currency,
    Instant occurredAt,
    int schemaVersion
) {}
~~~

orders.order-paid is a target identifier chosen around the business contract. It describes the type of message exported externally rather than tying tightly to the name of a specific consumer. If analytics, reconciliation, or notification systems later need the event, those systems can register appropriate subscriptions without the producer adding a separate send call per application.

The publisher continues emitting the application event in its business flow:

~~~java
@Component
class OrderPaymentService {

    private final ApplicationEventPublisher events;

    OrderPaymentService(ApplicationEventPublisher events) {
        this.events = events;
    }

    void confirmPayment(Order order, Payment payment) {
        // Update order status and record payment
        // within the current business transaction.

        events.publishEvent(new OrderPaid(
            UUID.randomUUID(),
            order.getId(),
            payment.amount(),
            payment.currency(),
            Instant.now(),
            1
        ));
    }
}
~~~

Events annotated with @Externalized are recognized by Spring Modulith for externalization once the application configures the matching integration. The producer does not call each consumer's API directly. Publishing the event and forwarding it to the broker are two steps that can be tracked and recovered according to the publication mechanism configured by the application.

Do not embed hostnames, login credentials, connection addresses, or running instance names in target identifiers. Those values belong in environment and broker configuration. Targets should remain stable across environments; deployment configuration maps targets to the corresponding messaging resources.

## 4. Mapping targets to broker consumption mechanisms

The target identifier connects an in-app event to an external destination. When selecting a transport, clarify how a target maps to messaging resources.

### Kafka

With Kafka, a target can map to a topic such as orders.order-paid. Each independent receiving application should have its own consumer group:

~~~text
Target identifier: orders.order-paid
Kafka topic:       orders.order-paid

Consumer:
  billing-service
  group.id = billing-service

Consumer:
  analytics-service
  group.id = analytics-service
~~~

Instances of the same application typically share a group ID to split partition processing. Independent applications that each need the complete event stream should use distinct group IDs. If two applications share the same group ID, Kafka distributes records across instances in that group; each application might receive only a subset of records instead of the full stream.

Example consumer using Spring Kafka in a receiving application:

~~~java
@KafkaListener(
    topics = "orders.order-paid",
    groupId = "billing-service"
)
void on(OrderPaidPayload event) {
    billingService.recordPayment(event);
}
~~~

This is a consumer-side example. Payload deserialization, serializer configuration, topic names, and authentication mechanisms must align with the externalization adapter and Kafka setup deployed. Consumers can be written in Spring, another framework, or another language, provided they adhere to the event contract.

### RabbitMQ or AMQP

With AMQP, distinguish exchanges, routing keys, and queues:

- Exchanges receive messages sent by producers.
- Routing keys help exchanges route messages.
- Queues hold messages for a subscription.
- Consumers read messages from that queue.

One way to organize fan-out is using a shared exchange for order events, a routing key describing the event type, and a separate queue per application:

~~~text
Exchange: orders.events
Routing key: order.paid

Queue: billing.order-paid
  binding: orders.events + order.paid

Queue: analytics.order-paid
  binding: orders.events + order.paid
~~~

When an event is published with routing key order.paid, both properly bound queues can receive a copy. Multiple instances of billing-service reading the same queue share processing of messages in that queue. analytics-service reads its own queue, so it does not compete for messages with billing.

The exchange, routing key, and queue names in the example are design conventions. A specific adapter may require different declaration or target-mapping rules; verify the configuration of the integration in use rather than assuming the target always equals the exchange or queue name.

### Choosing a delivery model

| Requirement | Commonly suitable model |
|---|---|
| Multiple independent applications must each receive every event | One shared destination with an independent subscription per application |
| Multiple instances of the same application share load | Same consumer group or same queue |
| Consumers have different data permissions | Destinations, payloads, or subscriptions separated by authorization |
| Consumers require different processing cadences or retention periods | Separate subscriptions or messaging resources |
| Consumer only needs a subset of events | Filtering or bindings by event type/routing key, depending on the broker |

Choose the model based on distribution semantics before choosing resource names. If fan-out is required, verify that broker configuration actually creates independent copies for each consumer.

## 5. Designing event contracts for consumers

An external consumer may be deployed independently and evolve on its own release schedule. Therefore, the payload must be a stable contract readable without depending on the producer's internal classes or persistence model.

An event contract should include:

- **Event ID:** unique identifier that stays stable during replays.
- **Event type:** business-meaningful event type name.
- **Occurred at:** timestamp when the event occurred under an agreed time standard.
- **Schema version:** payload structure version or organizational versioning mechanism.
- **Business identifiers:** IDs needed for consumers to correlate data.
- **Minimal payload:** strictly the fields consumers are authorized and genuinely need to use.

For instance, OrderPaid carries the order ID, amount, currency, timestamp, and event ID. Do not send entire JPA entities, lazy relations, internal database details, or full customer profiles simply because the producer has those objects handy.

Name events after business occurrences that happened, such as OrderPaid, OrderCancelled, or ShipmentDispatched. Avoid names tied to technical details like OrderRowUpdated or PaymentTableChanged. Event names and meanings must remain stable so consumers understand them even when the producer refactors modules or databases.

When extending schemas, prioritize backward-compatible changes: add ignorable fields, preserve meanings of existing fields, and avoid arbitrary data type changes. If a breaking change is needed, publish a new version or event type, establish a migration window, and verify which consumers are ready. A schema registry or contract documentation can help enforce compatibility between producers and consumers.

Never use schema versions to mask a change in meaning. If a total field previously meant pre-tax total and now becomes post-tax total, older consumers may continue reading the data while misprocessing business logic. All semantic changes must be announced explicitly.

## 6. Handling multiple consumers and consumer list changes

When onboarding a new consumer, the typical workflow is:

1. Identify the business purpose and owner of the consumer.
2. Confirm the existing event contract already contains required data and is permitted to be shared.
3. Choose an appropriate destination and subscription model.
4. Grant read permissions on the destination, configure the consumer group or queue, and set broker-side retry and dead-letter policies.
5. Deploy the consumer in a test environment and verify against realistic payloads.
6. Monitor lag, processing errors, success rate, and replay behavior before going live.

If a consumer needs sensitive data or a structure different from existing public events, consider creating a dedicated event contract or projection. Do not add sensitive fields to a shared payload merely to accommodate one new consumer.

When retiring a consumer, schedule when to stop the subscription, drain remaining messages, archive reconciliation data, and revoke access permissions. Removing a consumer from documentation does not automatically remove queues, consumer groups, or credentials in the broker. Those resources must be managed through the corresponding infrastructure workflow.

If a consumer is renamed or split into multiple applications, keep the destination stable when the event contract is unchanged. Adjust subscriptions and permissions on the infrastructure side. This avoids forcing the producer to re-release merely because consumer topology changed.

## 7. Reliable event delivery and guarantee boundaries

Spring Modulith's Event Publication Registry tracks publications to framework-managed listeners. When externalization is properly configured, publications associated with forwarding events externally can be durably persisted and considered for resubmission when incomplete. This helps the application recover when broker delivery fails or the process stops mid-flight.

Distinguish these confirmation milestones:

1. Producer's business transaction commits.
2. Spring Modulith records the publication to externalize.
3. Integration sends the message to the broker and receives a result per the adapter's acknowledgement mechanism.
4. Broker stores or routes the message per configuration.
5. External consumer receives the message.
6. Consumer executes business logic and acknowledges the message per broker mechanics.

A publication marked complete on the producer side does not prove the consumer finished business processing. It only reflects the completion level observable by the externalization listener and transport adapter. To track through to final processing, the consumer needs its own logs, metrics, processing status, or appropriate acknowledgements.

Messaging systems can deliver duplicates during certain retry or recovery scenarios. Consumers should implement idempotency based on event ID or a business key. If the same event is received again, the consumer must detect it and avoid creating duplicate payments, invoices, or side effects.

For example, a consumer records processed event IDs in the same transaction as its data update:

~~~text
BEGIN TRANSACTION

If eventId already exists in processed_events:
    finish processing as a duplicate delivery
Otherwise:
    apply business changes
    insert eventId into processed_events

COMMIT
ACK message
~~~

The processing marker and business state change must share a consistent boundary. If the consumer calls external services, use an idempotency key on the target service or a separate reconciliation workflow. Never mark a message successful before ensuring required work has completed according to consumer policy.

## 8. Security and access governance

Identifying consumers also means identifying who is permitted to read data. Each application should have its own identity in the broker, granted least-privilege permissions on required destinations. Never share credentials across multiple consumers, as that complicates revocation, auditing, and incident analysis.

Before externalizing an event, classify the data:

- Which fields are essential business data?
- Which fields contain personal information or secrets?
- Which consumers have a business justification to receive each field?
- How long is data retained in the broker and receiving systems?
- Might logs inadvertently print the full payload?

Consider creating an event projection containing only approved fields instead of sending raw internal objects. For sensitive data, evaluate encryption, per-destination authorization, retention policies, and access auditing. Never put tokens, passwords, credentials, authentication details, or sensitive payment data into events.

## 9. Per-consumer observability

A single destination may serve multiple consumers with varying throughput and stability. Therefore, dashboards and alerts should distinguish the destination from individual subscriptions or consumer groups.

Metrics to monitor include:

- Count of externalized events and send success rate.
- Count of incomplete publications and age of the oldest publication on the producer side.
- Kafka consumer lag or queue depth on the broker side.
- Processing success, retry, and dead-letter rates per consumer.
- Duration from event occurrence to consumer business completion.
- Count of events rejected due to schema incompatibility or invalid data.

Logs should include event ID, event type, target identifier, destination, consumer/group or queue, correlation ID, and processing timestamp. Producers and consumers should propagate correlation IDs end-to-end to trace a transaction from event emission to consumer completion.

Alerts should align with business impact. A lagging billing consumer may need tighter alert thresholds than a batch analytics consumer. When a consumer fails continuously, pinpoint whether the fault lies in the producer, broker, subscription configuration, or consumer processing logic before performing bulk replays.

## 10. Common mistakes when identifying consumers

**Using consumer names as default targets.** This forces the producer to know every receiving application. Choose targets around event contracts or business destinations when multiple consumers need the same event.

**Assuming @Externalized discovers consumers automatically.** The annotation marks the event and provides a target identifier for externalization. Which applications subscribe to the destination is determined by broker and consumer-side configuration.

**Sharing one consumer group across independent applications.** Applications end up splitting records rather than each receiving the full stream. Use distinct group IDs when fan-out is needed on Kafka.

**Sharing one queue for consumers that all need every event.** Consumers reading the same queue compete for messages. Create separate queues with appropriate bindings for each independent subscription in AMQP fan-out topologies.

**Renaming destinations simply because a consumer was renamed.** Consumer identity and event contracts are distinct concepts. Keep targets stable when contracts do not change and update subscriptions on the infrastructure side.

**Sending payloads with internal entities or redundant data.** This couples consumers to database structure and increases exposure risk. Publish immutable DTOs with minimal fields.

**Treating producer publication completion as consumer completion.** The producer's registry does not track business completion inside receiving applications. Consumers need their own confirmation, retries, idempotency, and observability.

**Failing to prepare for duplicate deliveries or schema evolution.** Retries and replays can cause duplicate deliveries; producers may release new contract versions. Design idempotency and compatibility policies from the start.

## 11. Pre-launch verification checklist for consumers

Before putting a new consumer into production, verify the following items:

| Item | What to confirm |
|---|---|
| Consumer identity | Clear application name, owner, and environment |
| Business need | Specific justification to receive the event |
| Event contract | Defined event type, event ID, timestamp, schema, and field meanings |
| Target | Stable target identifier chosen and adapter mapping understood |
| Destination | Topic/exchange/queue exists and is properly configured |
| Subscription | Consumer group or queue enforces the right delivery semantics |
| Security | Dedicated identity and least-privilege permissions |
| Reliability | Retries, dead-lettering, idempotency, and replay procedures in place |
| Observability | Metrics, logs, alerts, and correlation IDs configured |
| Lifecycle | Owner, upgrade process, retirement process, and access revocation defined |

If a consumer lacks an owner or a defined way to handle duplicate deliveries, do not consider the integration production-ready.

## Conclusion

In Spring Modulith, @Externalized marks events to be forwarded externally and supplies a target identifier to the integration. Identifying external consumers requires pairing event contracts with broker destination and subscription configurations. Consumer identity, targets, topics, exchanges, queues, and consumer groups each have distinct responsibilities; understanding each concept accurately enables proper fan-out, load sharing, and access control.

When consumers are identified by business need, have clear owners, rely on stable data contracts, and follow explicit operational procedures, producers can publish events without directly depending on individual receivers. New consumers can subscribe independently while module boundaries and event stream resilience are preserved.
