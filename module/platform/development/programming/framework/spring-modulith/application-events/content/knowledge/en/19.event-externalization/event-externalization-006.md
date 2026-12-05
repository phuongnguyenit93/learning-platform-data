# Externalization and Boundaries

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events allow modules to communicate without directly depending on another module's implementation. When an event needs to be sent to a message broker, another application, or an external system, you perform *event externalization*. This is the step that moves an event across the application boundary.

Externalization directly relates to two kinds of boundaries. Module boundaries define which parts of the domain model may be shared inside the Spring Modulith application. System boundaries define which data and behaviors are published to external consumers. Good design keeps both boundaries crisp: the domain-owning module decides what happened, while the integration contract describes what other systems are allowed to know.

## 1. What is externalization?

An application event often starts as an internal message within the same application. For example, the Order module emits **OrderConfirmed** after an order is confirmed. The Inventory module can listen to reserve stock; the Notification module can listen to send a notification. These modules communicate via an event contract instead of calling each other's services or repositories directly.

When a partner, another application, or an independent service also needs to know the order was confirmed, the event must cross the process boundary. Externalization turns the internal event into a message sent over an integration channel such as Kafka, AMQP, or another messaging adapter.

Externalization is not simply sending a Java object outward. It is a decision to publish part of the business information as a contract that independent consumers can rely on. This contract must be stable, meaningful to consumers, and independent of internal implementation structure inside the publishing module.

The flow can be pictured as follows:

~~~mermaid
flowchart LR
    A["Order module"] --> B["Application event"]
    B --> C["Externalization boundary"]
    C --> D["Messaging adapter"]
    D --> E["Broker / transport"]
    E --> F["External consumer"]
    F --> G["Consumer model / ACL"]
~~~

The Order module retains ownership of order confirmation rules. The externalization adapter is responsible for converting the selected contract into a transport message. External consumers receive the message and map it into their own models.

## 2. Distinguishing domain events, application events, and integration events

These three concepts may describe the same occurrence yet serve different scopes.

| Event type | Scope | Purpose |
|---|---|---|
| Domain event | Inside the business model | Expresses an event meaningful to the domain model |
| Internal application event | Between components or modules in the application | Triggers processing within the same application |
| Integration event | Across application or organizational boundaries | Publishes a stable contract for independent consumers |

A domain event may contain data types, value objects, or details meaningful only within its owning module. Those details are usually unsuitable as public payloads. Integration events should be designed separately based on information exchange needs.

For instance, **OrderAggregateConfirmed** might be an internal domain event holding references to the aggregate or details serving Order's rules. **OrderConfirmedIntegrationEvent** might only hold the order ID, confirmation timestamp, total amount, currency, and contract version. Consumers do not need to know how the aggregate is stored or which repository the Order module uses.

Not every application event should be externalized. Only publish events meaningful outside the application that have consumers genuinely needing them. If an event merely updates an internal cache or coordinates a module's private step, pushing it onto a broker leaks implementation details and creates extra contracts to maintain.

## 3. Design boundaries before choosing a transport

Before configuring Kafka, AMQP, or another broker, clearly define the publishing boundary.

**The publishing module owns business semantics.** The Order module decides what constitutes a confirmed order and when that event occurs. Consumers must not call back into Order's internal repositories to interpret the event.

**The integration contract owns public data shape.** Payloads should be immutable DTOs containing stable data types without dragging along persistence object graphs. Avoid sending JPA entities, Hibernate proxies, repositories, services, or internal module classes.

**The consumer owns its ingestion model.** Consumers can map integration events into their own models via an inbound adapter or anti-corruption layer (ACL). Consumers should not be forced to reuse entities or internal classes from the publishing module.

**Transport is an integration detail.** Topics, exchanges, queues, routing keys, serializers, and credentials belong to adapter or infrastructure configuration. Never let consumers depend on Java class names or internal package names of the publishing module.

Module boundaries and system boundaries are related but not identical. An event may be valid to share between two modules within the same application yet unsuitable to publish to partners. Conversely, an integration event must be designed around an external contract even when produced by an internal module.

## 4. Creating stable integration events

An integration event should express an event that occurred, typically using past-tense names such as **OrderConfirmed**, **PaymentCaptured**, or **ShipmentDispatched**. Avoid imperative names like **ConfirmOrder**, because commands demand an action from a receiver whereas events notify that an outcome has occurred.

Example of an order confirmation contract:

~~~java
public record OrderConfirmedIntegrationEvent(
    UUID eventId,
    UUID orderId,
    Instant occurredAt,
    int schemaVersion,
    BigDecimal total,
    String currency
) {}
~~~

Each field serves a clear purpose:

- **eventId** uniquely identifies one event emission, supporting deduplication and idempotency.
- **orderId** identifies the related business aggregate.
- **occurredAt** represents when the business event occurred in UTC.
- **schemaVersion** lets consumers identify the payload version.
- **total** and **currency** convey data consumers need without forcing them to query the Order module.

Depending on the workflow, you can add **correlationId**, **causationId**, **tenantId**, or trace identifiers. Only add fields when there is a clear integration need. Do not dump the entire aggregate into an event merely because it happens to be in memory.

The event identifier must remain stable across retries. Do not generate a new `eventId` on each resend of the same event. If an event originates from a business change, generate the ID when creating the event and store it alongside the publication so every redelivery uses the same identifier.

## 5. Externalizing events with Spring Modulith

Spring Modulith provides the **@Externalized** annotation to mark an application event for externalization. This annotation describes the externalization target; the adapter configured in the application maps that target to a specific delivery mechanism.

Example:

~~~java
import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderConfirmedIntegrationEvent(
    UUID eventId,
    UUID orderId,
    Instant occurredAt,
    int schemaVersion,
    BigDecimal total,
    String currency
) {}
~~~

The value **"orders"** is the externalization target identifier in this example. Adapter configuration decides which topic, exchange, or messaging destination it corresponds to. Do not assume this name automatically creates a topic or queue on the broker; infrastructure and adapters must be configured accordingly.

The Order module publishes the event inside the transaction performing the business change:

~~~java
@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirmOrder(UUID orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.confirm();
        orders.save(order);

        events.publishEvent(new OrderConfirmedIntegrationEvent(
            UUID.randomUUID(),
            order.getId(),
            clock.instant(),
            1,
            order.total(),
            order.currency()
        ));
    }
}
~~~

This is an illustrative example at the application service layer. In real systems, the integration event may be created by mapping from a domain event or from a use-case result. What matters is that creating the event and recording the publication participate in the exact transaction boundary designed by the application.

For externalization to work, the application requires dependencies and configuration matching the Spring Modulith version, publication persistence mechanism, and messaging adapter in use. **@Externalized** identifies the event to publish; the annotation by itself does not replace the broker, serializer, schema, credentials, or connection configuration. Check your chosen adapter's documentation to configure those components accurately for your version.

## 6. Maintaining boundaries via adapters and anti-corruption layers

An outbound adapter translates integration events into the format and transport of the external system. The adapter may handle selecting destinations, serializing payloads, attaching headers, setting partition keys, and sending messages.

On the receiving side, the consumer should have an inbound adapter to validate the envelope, check the version, deduplicate, and pass data to internal use cases. If the consumer's model differs from the producer's model, an ACL performs translation and shields the consumer's domain model from the producer's concepts or rules.

~~~mermaid
flowchart TB
    subgraph Producer["Producer application"]
        A["Order domain"] --> B["Integration event DTO"]
        B --> C["Externalization adapter"]
    end
    C --> D["Broker"]
    subgraph Consumer["Consumer application"]
        D --> E["Inbound adapter"]
        E --> F["Schema validation / deduplication"]
        F --> G["Anti-corruption layer"]
        G --> H["Consumer use case"]
    end
~~~

This structure establishes two clear contracts: the event contract the producer commits to publishing, and the internal model the consumer manages independently. Consumers can change their storage or module layout without requiring producer changes, as long as the integration contract stays compatible.

Avoid sharing a single Java library containing the producer's entire model across all consumers. That creates compile-time coupling and leaks internal changes across systems. If a shared schema is needed, manage the schema as a versioned contract with compatibility rules independent of the publishing module's implementation.

## 7. Versioning and compatibility

An integration event can outlive the application version that emitted it. Brokers can retain messages, consumers can deploy behind producers, and multiple consumer versions may run concurrently during an upgrade window. Schema changes therefore need a compatibility strategy.

Helpful principles:

- Prefer adding optional fields with sensible defaults when older consumers can ignore unknown fields.
- Never change the meaning of an existing field while keeping its name and type intact.
- Do not change field types or delete fields still used by consumers without a migration plan.
- Use schema versions when structural or semantic changes must be recognized by consumers.
- Maintain a transition window so producers and consumers can deploy on independent schedules.
- Consider creating a new event contract for incompatible changes instead of silently mutating the old contract.

For example, if shipping details are added to **OrderConfirmedIntegrationEvent**, older consumers can ignore the new field if the schema and serializer permit it. However, changing **total** from pre-tax total to post-tax total is a semantic change and must be communicated explicitly.

Do not rely on Java class names as public schema identifiers. Use stable event types and explicit versions in metadata or a schema registry if your system uses one. Package renames or class refactoring should never force external consumers to change.

## 8. Reliability, transactions, and duplicate delivery

The producer's database transaction cannot span the broker transaction and every consumer system. After the business transaction commits, message delivery can fail due to broker unavailability, network disruption, or application shutdown. That is why publication tracking and recovery are needed.

The Spring Modulith Event Publication Registry can track publications to externalize and their completion state. To recover after a process stops, the registry must be configured with an appropriate durable persistence mechanism. Saving publications must participate in the transaction alongside business changes so there is no gap between committing data and recording the event to send.

High-level flow:

1. Use case updates business state inside a transaction.
2. Application event is emitted and the publication to externalize is recorded.
3. Transaction commits.
4. Externalization adapter sends the message to the transport.
5. Once the adapter confirms delivery per its mechanism, the publication is marked complete.
6. If sending fails, incomplete publications can be considered for retry according to recovery policy.

A completed publication only reflects the status of the externalization step according to the adapter. It does not prove the consumer finished its business processing. If the producer needs confirmation that the consumer succeeded, use a dedicated acknowledgement event, callback, or reconciliation process.

A message may be resent when the system is uncertain whether the previous send succeeded. Therefore, consumers must be idempotent. Use **eventId** as a deduplication key; persist the processed marker in the same transaction as the consumer's business change. If the consumer calls external APIs, pass the same idempotency key across attempts when the API supports it.

~~~sql
CREATE TABLE consumed_event (
    event_id UUID PRIMARY KEY,
    consumed_at TIMESTAMP NOT NULL
);
~~~

This table illustrates an inbox/deduplication store on the consumer side. When handling a message, the consumer inserts **eventId** into the table and updates business data within the same transaction. If the `eventId` already exists, the consumer detects that the message has already been processed and exits without repeating side effects. Exact conflict handling depends on the database engine.

Never promise end-to-end exactly-once semantics solely because a publication registry or broker delivery guarantee exists. Real-world reliability comes from durable publications, controlled retries, idempotent consumers, and reconciliation capabilities.

## 9. Ordering, partitioning, and correlation

Not every integration event requires global ordering. If consumers need to process changes for the same order sequentially, identify an ordering key—typically **orderId**—and configure partition or routing keys supported by the broker.

Ordering is bounded by the scope the transport supports. Events belonging to two different aggregates can be processed in parallel. Retries or multiple consumers can also alter completion order. Consumers should therefore verify aggregate version or sequence numbers if business rules forbid applying an older event after a newer one.

**correlationId** links multiple events in the same workflow; **causationId** indicates which event or command triggered the current event. Combining these fields with trace context helps follow a business transaction across multiple applications.

If an event carries only the latest state of an aggregate, consumers can design projection updates to discard stale versions. If an event represents an unskippable action such as recording a payment, consumers must store and process each event by its unique identifier.

## 10. Security and data publishing authorization

Externalization extends data outside the process that owns it. Before publishing, determine which consumers are permitted to receive the data and for what purpose.

- Only send fields needed for consumer use cases.
- Never send passwords, tokens, secrets, credentials, or unnecessary sensitive data.
- Define personal data handling, retention periods, and deletion requirements per organizational policy.
- Use TLS and appropriate authentication for broker connections.
- Restrict publish/subscribe permissions per topic, exchange, or destination.
- Never place secrets inside routing keys, headers, or logs.
- Verify tenant or data scope when the application serves multiple customers.
- Establish credential rotation and access revocation procedures.

An integration event is data published under a contract. Once emitted externally, the producer cannot assume every consumer will delete its copy immediately when the producer modifies or deletes internal data. Review payloads and retention policies carefully before emitting events.

## 11. Observability and incident handling

Monitor both externalization status and consumer-side consumption status. Producers should track incomplete publication counts, oldest publication age, retry counts, send success rate, send duration, and errors by destination. Consumers should monitor lag, failed message counts, duplicate processing counts, processing duration, and dead-letter message counts if the broker supports them.

Structured logs should include **eventId**, event type, schema version, aggregate ID, destination, correlation ID, and error code. Avoid logging full payloads if payloads contain sensitive data. Traces should connect producer business operations to sends and consumer receipts.

When a publication gets stuck, operational runbooks should help determine:

1. Did the business transaction commit?
2. Was the publication persisted in the durable registry?
3. Can the adapter connect to the broker and serialize the payload?
4. Did the broker receive the message?
5. Did the consumer receive and process the message?
6. Does the fault lie in the producer, transport, or consumer?

Only retry after identifying the root cause and verifying safe conditions. Retries with backoff, jitter, and limits reduce pressure on troubled brokers or services. Publications exceeding limits should raise alerts and move to controlled handling. Never delete incomplete publications merely to clear a dashboard without confirming business state and delivery feasibility.

## 12. Testing boundaries and integration contracts

Testing externalization must verify the public contract and cross-boundary behavior. Unit tests for domain logic do not prove events serialize properly or that consumers can parse payloads.

Test categories to consider:

1. **Domain/application tests:** verify the use case only emits the integration event when business conditions succeed.
2. **Rollback tests:** when a transaction rolls back, no committed publication remains for changes that never happened.
3. **Externalization tests:** verify the event is marked externalized and mapped to the expected destination.
4. **Serialization tests:** verify payload, headers, event type, and schema version match the contract.
5. **Compatibility tests:** verify current consumers read the event version emitted by the producer.
6. **Failure/retry tests:** when the broker is temporarily unavailable, publications remain recoverable once service resumes.
7. **Duplicate tests:** sending the same `eventId` multiple times produces no duplicate consumer side effects.
8. **Security tests:** verify the producer only sends to authorized destinations and payloads omit forbidden fields.
9. **End-to-end tests:** verify the flow from producer use case to consumer inbound adapter in an integration environment.

Consumer-driven contract tests help producers know which fields and semantics consumers rely on. However, contract tests do not replace testing broker recovery or publication registry transaction behavior.

## 13. Common design mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Externalizing every application event | Leaks internal details and increases coupling | Only publish events with integration meaning |
| Sending JPA entities directly | Payloads tied to persistence and hard to version | Use dedicated integration DTOs |
| Consumer using producer's internal classes | Module changes ripple to other systems | Consumers map via inbound adapter/ACL |
| Changing schema without notice | Old consumers fail or misinterpret data | Versioning and compatibility checks |
| Assuming single delivery | Side effects repeat on retry | Use `eventId` and idempotent consumers |
| Treating completed publication as consumer completed | Loses visibility into downstream progress | Use acknowledgements or separate reconciliation |
| Lacking durable publication storage | Loses recovery after restarts | Configure appropriate registry persistence |
| Putting sensitive data in payloads | Expands data exposure surface | Data minimization and authorization |

## 14. Externalization design workflow

When moving an event across system boundaries, follow this sequence:

1. Identify consumers and decide which business facts they need to know.
2. Determine whether the event belongs to internal domain, internal application, or an integration contract.
3. Design an integration DTO independent of internal entities and packages.
4. Finalize event type, `eventId`, schema version, timestamp, and correlation metadata.
5. Mark events for externalization with **@Externalized** and configure adapters for corresponding destinations.
6. Configure a durable publication registry, transactions, and transport connections.
7. Design inbound adapters, ACLs, deduplication, and error handling on the consumer side.
8. Define versioning, security, retention, retries, and operational procedures.
9. Test contracts, serialization, rollbacks, duplicate deliveries, and failure recovery.

Externalization in Spring Modulith is the way to carry application events across the application boundary with an intentional contract. When the publishing module retains business ownership, integration events expose only necessary data, adapters isolate transport, and consumers protect their own models, systems can integrate externally while preserving module boundaries and independent evolvability.
