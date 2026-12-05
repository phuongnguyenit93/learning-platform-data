# Choosing External Events

Not every application event should be sent outside the application. In Spring Modulith, internal events help modules coordinate without calling each other's implementations directly. When an event is externalized over Kafka, RabbitMQ, or another transport, it becomes an integration contract with consumers that can be deployed, operated, and upgraded independently. The decision to externalize therefore affects coupling, security, compatibility, reliability, and long-term operational cost.

Choosing external events is the decision of determining which business occurrences have value to other systems, who is permitted to receive them, what data is published, where they are routed, and how the contract is maintained. An event suitable for externalization usually describes a business fact that has happened and carries stable meaning for external consumers. Events that only serve an internal implementation step, or contain entities or temporary data, should usually stay inside the application context.

In the `SPRING_MODULITH_APPLICATION_EVENTS` module, you should maintain the boundary between internal application events and integration events. Spring Modulith provides mechanisms to mark and externalize selected events; the producer still needs to design clear contracts, mappings, routing, and security policies.

## Objectives

After this lesson, you will be able to:

- Distinguish internal application events from externalized integration events.
- Evaluate events based on business value, consumers, stability, and data exposure risk.
- Select appropriate events and exclude events that only serve internal implementation.
- Use `@Externalized` to mark events to be sent externally.
- Design integration DTOs, event types, schema versions, and routing targets.
- Decide which data is published and which data stays inside the module.
- Combine externalization with transactions, the Event Publication Registry, and transport adapters.
- Test contracts, routing, access control, and failure behavior when sending.

## 1. Internal application events vs. integration events

An application event is a message published within the application context. Modules in the same application can listen to events to react to business changes. Internal events often reflect the domain model or coordination needs within a specific application; producer and consumers can be built, tested, and deployed together.

An integration event is a contract published across application boundaries. Consumers can be another service, a data platform, a reporting system, or a partner. Once externalized, an event may be stored in a broker, replayed days later, and consumed by a different software version. The contract needs to be more stable than internal implementation.

| Criterion | Internal application event | External integration event |
|---|---|---|
| Scope | Modules within the same application context | Another process, system, or organization |
| Consumers | Controlled by the application | Independent deployment lifecycle |
| Contract | Can be refactored with the application if updated together | Requires stricter versioning and compatibility policies |
| Payload | May carry data for internal coordination | Publishes only data consumers are permitted and actually need |
| Transport | Spring application event mechanism | Broker or transport adapter |
| Failure handling | Listeners and Event Publication Registry | Adds broker acknowledgements, retries, DLQ, and consumer recovery |

An internal event can be translated into an integration event, but you should not serialize internal objects as-is and send them out by default. Translating at the externalization boundary protects the domain model and produces a contract tailored for consumers.

## 2. Start from consumers and business needs

Before marking an event for externalization, identify who needs to know about the occurrence and what they will do with it. If there is no concrete consumer or clear business purpose, the event generally does not need to be published yet.

For each intended consumer, answer:

- Which consumer needs the event, and which team owns it?
- What business fact does the consumer need to react to?
- Can the consumer fetch additional data via an API, or does it need the data inside the event?
- What level of data freshness and latency does the consumer require?
- Does the consumer need every transition or only the final state?
- Does the event contain data the consumer is not authorized to view?
- How long must the contract be supported, and is replay involved?

For example, when an order is confirmed, the warehouse module needs to reserve stock; the analytics system needs to record the confirmed order count; and the notification service needs to send an email. These may be three valid consumers, yet they do not necessarily all need the same payload. The warehouse consumer needs order ID, SKU, and quantity; analytics may only need tenant, channel, and total value; the notification service may retrieve display details from an API or a dedicated notification contract.

Do not externalize an event just because "there might be a consumer in the future." Every published contract adds compatibility, security, monitoring, and support responsibilities. Publish when there is a sufficiently clear need or an approved integration strategy.

## 3. Criteria for selecting suitable events

An event is generally suitable for externalization when it meets most of the following criteria:

1. **Business meaning:** describes a fact that has happened, such as `OrderConfirmed` or `PaymentCaptured`.
2. **Identified consumers:** there is a system or team responsible for using it.
3. **Stable contract:** the payload can be maintained across releases without depending on internal classes.
4. **Independently processable:** consumers have sufficient identifiers and context to react or look up supplementary data.
5. **Authorized to publish:** data in the payload is permitted to leave the application boundary.
6. **Failure policy:** clear handling for retries, deduplication, unsupported schemas, and consumer monitoring.
7. **Value outweighs cost:** the benefits of decoupling or integration outweigh the operational cost of the contract and transport.

An event is generally unsuitable when it merely reflects an internal step such as `OrderEntityLoaded`, `RepositorySaveRequested`, or `RecalculateTemporaryCache`. Those names describe implementation rather than business facts; external consumers would become tied to how the current module works internally.

## 4. Use events to describe facts, not internal requests

Integration events should use past tense or names expressing an outcome that has already happened. `OrderConfirmed` describes an order that has been confirmed. `ConfirmOrder` is a command asking a party to perform an action. These two message types have different semantics and responsibilities.

| Message | Semantics | Should it be externalized as an event? |
|---|---|---|
| `OrderConfirmed` | An order has been confirmed | Possibly, if consumers need to know |
| `PaymentCaptured` | A payment has been captured | Possibly, if contract and data are permitted to be published |
| `ConfirmOrder` | Request to confirm an order | This is a command; needs an endpoint/command contract and a processing owner |
| `LoadOrderEntity` | Request to fetch an implementation detail | Not suitable as an integration event |
| `OrderRepositorySaved` | A persistence save step occurred | Usually an internal detail |
| `OrderStatusChanged` | Status has changed | Possibly, if previous/new states and version are clearly defined |

Do not use broadcast events as a way to send a command without knowing who will execute it. If you need a mandatory outcome from a specific system, an API or a command message with explicit response/correlation may be more appropriate. Events fit when the producer publishes a fact without needing to know exactly which consumers will react.

## 5. Choose the right level of event granularity

An overly broad event can force consumers to infer too much or call back to the producer to find out what happened. An overly granular event leaks implementation details and creates many small contracts that are hard to manage.

For example, `OrderUpdated` does not tell you which change matters. Consumers may have to load the entire order to compare. A clearer event such as `OrderAddressChanged` or `OrderConfirmed` helps consumers understand the business behavior directly.

Conversely, do not create an event for every persistence operation such as `OrderLineRowInserted`, `OrderTableUpdated`, or `OrderIndexRefreshed`. Those details can change when the database schema or storage strategy is refactored.

Choose granularity according to the questions consumers need to answer:

- What business fact occurred?
- Which aggregate or entity was affected?
- What data do consumers need to process accurately?
- Does the event need to reflect a specific transition or just the latest state?
- If two internal operations are merged in the future, will the event contract still hold?

## 6. Distinguish internal events and externalized events in code

Spring Modulith allows marking events to externalize with `@Externalized`. Events without this annotation can continue to be used internally without becoming external messages by default.

Example of an internal event:

```java
public record OrderValidationCompleted(
    String orderId,
    boolean valid
) {}
```

An integration event selected for publication:

```java
import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderConfirmed(
    String eventId,
    String orderId,
    String customerReference,
    int totalAmountMinor,
    String currency
) {}
```

The value `"orders"` is the externalization target/route used by the adapter according to transport configuration. The exact meaning of the target depends on the adapter and broker configuration in the application; do not assume this string is always a topic, exchange, or queue name across every transport.

Only add `@Externalized` after the event has been reviewed as an integration contract. The annotation does not by itself solve access control, schema compatibility, idempotency, or successful consumer processing. Those responsibilities still need to be designed separately.

## 7. Do not externalize domain entities directly

Domain entities and aggregates often contain internal state, relationships, methods, and persistence details not intended for external consumers. Serializing entities directly can accidentally expose sensitive data, create bloated payloads, and break the contract every time the domain model is refactored.

Create an integration DTO containing only the data consumers need:

```java
public record OrderConfirmedV1(
    String eventId,
    String orderId,
    String customerReference,
    int totalAmountMinor,
    String currency,
    int schemaVersion
) {}
```

Mapping at the integration boundary:

```java
OrderConfirmedV1 toIntegrationEvent(Order order) {
    return new OrderConfirmedV1(
        order.eventId().toString(),
        order.id().toString(),
        order.customerReference(),
        order.totalAmountMinor(),
        order.currency().getCurrencyCode(),
        1
    );
}
```

This is an application-defined mapping example. In a real system, the integration DTO may be created directly as the event contract or mapped from a domain event via externalization configuration/adapters matching your Spring Modulith version. What matters is that consumers receive only an intentional contract, not the aggregate's full object graph.

## 8. Choose which data to publish

The payload should contain enough data for consumers to identify the event and execute their action, without turning into a full replica of the aggregate. A lean payload typically includes:

- A stable event ID for deduplication and tracing.
- An aggregate ID or business key.
- Event type and schema version.
- The business occurrence timestamp.
- Attributes required for consumer behavior.
- Tenant or partition key if permitted and needed for routing.
- Correlation/causation IDs if flow tracking is needed.

Avoid putting into the payload:

- Passwords, access tokens, secrets, or credentials.
- Internal entities, lazy relations, and unnecessary persistence details.
- Full customer profiles if consumers only need a customer ID.
- Sensitive personal data without a clear purpose.
- Fields consumers can safely look up via an authorized API.
- Debug information or stack traces.

For example, a `PaymentCaptured` event may need `paymentId`, `orderId`, `amountMinor`, `currency`, `capturedAt`, and `eventId`. It generally does not need the full card number, payment token, or payment gateway credentials.

## 9. Choose targets and routing

Externalized events must be sent to the right destination. A target can represent a logical channel or route mapped by the adapter to a broker destination. Name targets after the event domain or consumer group; avoid naming them after implementation class names or specific hostnames.

Examples:

| Event contract | Illustrative logical target | Intended consumers |
|---|---|---|
| `OrderConfirmed` | `orders` | Inventory, analytics, notification |
| `PaymentCaptured` | `payments` | Ledger, order status, analytics |
| `CustomerAddressChanged` | `customers` | Delivery planning, search index |

A single target with multiple consumers can fit when all need the same contract and access permissions. If consumers require different payloads or have different security policies, split contracts or routes to limit exposed data.

Do not let consumers infer meaning from a routing key if the event type in the payload says something else. Consumers should verify event type, schema version, and target per the contract. For brokers supporting topic/partition keys, pick a key that preserves per-aggregate ordering when required by the business; do not use a single constant key that funnels every event into one partition.

## 10. Select events based on changeability and contract lifecycle

An integration event may outlive the producer version that created it. Messages can remain in brokers, DLQs, archives, or be replayed months later. Therefore, evaluate:

- Are the event name and meaning stable when the domain model changes?
- Which fields are required and which are optional?
- How will older consumers handle new fields or enum values?
- Is a new schema version or event type needed when semantics change?
- Who owns the contract and can approve breaking changes?
- How long do retention and replay windows require supporting older schemas?

Adding optional fields is usually less risky than removing or renaming fields, but it is only safe if old consumers ignore unknown fields and old logic remains correct. Changing a field's unit or meaning is a breaking change even if the data type stays the same. If `amount` changes from dollars to cents while remaining a `long`, consumers may misprocess it without a deserialization error.

When changing a contract, use expand-contract: new consumers read both old and new forms; the producer emits compatible data during the transition period; only drop old fields after the consumer inventory and backlog have been verified.

## 11. Which events should not be externalized?

Certain categories of events should remain internal:

| Event or data | Reason not to publish directly |
|---|---|
| Events for temporary internal orchestration | External consumers become coupled to flow implementation |
| Persistence events such as `EntitySaved` | Ties the contract to storage implementation |
| Events containing full entities or aggregates | Large payloads, leaks implementation, and risks data exposure |
| Detailed debug/telemetry events | Not a business contract; use logging/metrics/tracing |
| Events containing secrets or tokens | Not permitted to be published over a broker |
| High-frequency events with no clear consumer | Increases load and operational cost unnecessarily |
| Events used solely to invoke a specific service as a command | Use a command/API with a clearer target and response |

Not all shared data needs to use events. If a consumer needs to query the latest state on demand, a query API may fit better. If you need to send a mandatory command to a specific service, a command contract may be clearer. If you only need technical visibility, metrics and tracing are usually better suited than integration events.

## 12. Combining with transactions and the Event Publication Registry

If a producer modifies data in a transaction and then publishes an event, you must ensure the event is externalized only after the business transaction commits. For listeners using `@ApplicationModuleListener`, Spring Modulith supports asynchronous, transaction-bound post-commit semantics. For externalization, the Event Publication Registry can track publications to the externalizer so the application knows which publications are complete or still incomplete.

High-level flow:

```mermaid
flowchart TD
    A[Business module opens transaction] --> B[Save domain changes]
    B --> C[Publish application event]
    C --> D[Transaction commits]
    D --> E[Externalization selects marked event]
    E --> F[Map to integration DTO]
    F --> G[Broker adapter sends message]
    G --> H[Publication marked complete per adapter semantics]
```

The registry helps track publications and recover when the externalizer fails, but it does not by itself guarantee that external consumers have completed business processing. If the broker received the message while the producer missed the acknowledgement, the message may be redelivered; consumers need idempotency. If atomic database writes and message emission consistency are required, evaluate a transactional outbox aligned with your architecture and adapter.

Do not externalize an event before commit just to reduce latency. If the transaction rolls back after the message is already sent out, consumers may react to a fact that was never committed.

## 13. Choosing one event vs. multiple events for the same business process

One business action can produce multiple distinct facts. For example, completing an order can lead to `OrderConfirmed`, followed by warehouse confirmation `InventoryReserved`, and payment recording `PaymentCaptured`. These are separate events because they happen at different times and belong to different owning modules.

Do not collapse all states into a single `OrderProcessUpdated` event if consumers need to distinguish who completed which step. Conversely, do not emit multiple events that differ only in internal details meaningless to consumers.

Consider:

- Do the facts happen independently and can they fail separately?
- Which module owns each fact?
- Do consumers need to know individual transitions or only the aggregate state?
- Can an event be replayed without causing ordering confusion?
- Are correlation/causation IDs needed to connect workflow steps?

Events emitted by the module owning the data should reflect facts that module has the authority to confirm. The orders module should not emit `InventoryReserved` if the inventory module is the authority confirming the reservation.

## 14. Externalization configuration and adapters

`@Externalized` is an explicit way to mark selected events. Depending on the version and needs, the application can additionally configure mapping, routing, and event selection at the externalization boundary. The transport adapter is responsible for translating integration events to the broker or target system API.

A separation-of-concerns design typically includes:

1. Domain/application module publishes the application event.
2. Integration mapping converts the event to a public DTO.
3. Externalization configuration selects the event and logical target.
4. Serializer formats the payload according to schema/version.
5. Transport adapter sends the message and reports the outcome per its contract.
6. Event Publication Registry tracks publications to the externalizer if configured.

Do not put broker logic inside aggregates or domain services. Domain modules should not know about Kafka topics, RabbitMQ exchanges, or connection credentials. Those details belong to adapters and deployment configuration.

When using built-in Spring Modulith adapters, verify the exact module and version compatibility with Spring Modulith core. When using a custom adapter, keep the message-sending contract and error reporting clear; send failures must be propagated according to semantics so publications are not falsely marked complete.

## 15. Security and publishing authorization

Externalization moves data outside process boundaries. An event should only be selected if the producer is authorized to publish the payload fields to the intended destination.

Before externalizing, verify:

- Do the consumer and broker destination have appropriate access permissions?
- Does the payload contain personal data, secrets, or sensitive information?
- Can raw data be replaced by a reference ID?
- Does the payload require encryption or message integrity protection?
- How are producer identity and consumer identity authenticated?
- Is there auditing on event type, target, and consumers?
- Is there an appropriate deletion/retention policy for published data?

TLS/mTLS protects the transport channel; broker ACLs restrict publish/consume permissions; signatures or MACs can protect end-to-end integrity; consumer-side authorization decides whether the publisher is allowed to emit that event type. None of these mechanisms replaces the others.

## 16. Testing externalization decisions

Tests should prove that the right events are selected, payloads are accurate, and unsuitable events are not sent externally.

| Scenario | What to verify |
|---|---|
| Event marked with `@Externalized` | Externalizer selects the event and routes it to the expected target |
| Unmarked internal event | Not sent externally unintentionally |
| Event with payload mapping | DTO contains only approved contract fields |
| Domain entity has sensitive fields | Those fields do not appear in the integration payload |
| Event emitted in a rolled-back transaction | Not externalized as a committed change |
| Temporary broker failure | Publication is tracked and recoverable per policy |
| Broker receives message but acknowledgement is lost | Consumer idempotency prevents duplicate side effects |
| New event version | Older consumers handle it according to compatibility policy |
| Target/routing changed | Only consumers authorized for the new route can access it |
| Event with no valid consumer | No unnecessary externalization is created |

Unit tests can verify mappers and event-selection policies. Module tests verify that producers publish the right application events. Adapter integration tests verify targets, serialization, and acknowledgements. Real broker tests or Testcontainers are necessary when routing, bindings, partitions, or broker semantics are within the scope to verify.

## 17. Monitoring selected events and actual consumers

After externalizing, you need to know which events are emitted, which routes are used, and whether consumers are actually processing them. Monitor:

- Event counts by event type, schema version, and target.
- Incomplete externalization publication counts.
- Send success rate, retries, and delivery latency.
- Broker lag, queue depth, DLQ, and redeliveries.
- Consumer versions and processing rates by event type.
- Deserialization errors, schema incompatibilities, and authorization failures.
- Event payload sizes and fields excluded from contracts if mapping auditing is present.

Logs should include event ID, event type, schema version, target, producer identity, correlation ID, and publication outcome. Do not log full payloads if they contain sensitive data. Use low-cardinality metric labels such as event type, target, and outcome; keep event IDs in logs/traces.

Periodically review the consumer inventory. If no consumers remain for an event contract, consider retiring externalization after checking replay, archival, and commitments to legacy consumers. Retiring an event is also a contract change that requires notice and planning.

## 18. Decision checklist

Before adding `@Externalized` or configuring an event to be sent externally, verify:

- [ ] There is a concrete consumer and a clear owner.
- [ ] The event describes a stable business fact.
- [ ] The event is not merely a persistence or internal orchestration detail.
- [ ] The payload is an integration DTO, not a directly serialized aggregate.
- [ ] Every field has a clear purpose and publishing authorization.
- [ ] Event ID, event type, and schema version follow stable rules.
- [ ] Logical target and routing are defined.
- [ ] Consumers have compatibility, idempotency, and retry policies.
- [ ] Externalization aligns with transaction commit and registry semantics.
- [ ] Selection, mapping, routing, and failure scenarios are tested.
- [ ] Metrics, logs, ownership, and contract deprecation procedures exist.

## 19. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Externalizing every application event | External contracts become tied to internal implementation | Select only events with clear consumers and business value |
| Sending domain entities directly | Leaks data and couples to internal models | Map to integration DTOs |
| Using events to send mandatory commands | Unclear who owns execution and response | Use commands/APIs when a specific target is required |
| Overly large payloads | Increases security risk, size, and compatibility issues | Send only the minimum required data |
| Targets reflecting class names | Refactoring classes breaks routing contracts | Use stable logical targets |
| Unversioned contracts | Older consumers may fail or misinterpret | Add schema versions and compatibility tests |
| Confusing registry completion with consumer completion | False conclusions about end-to-end processing | Track acknowledgements and consumer state separately |
| Failing to check side effects on retries | Consumers may execute duplicate business logic | Use event IDs and durable idempotency |
| No owner for the event | No one is responsible for changing or retiring contracts | Assign a producer owner and maintain a consumer inventory |

## 20. External event selection workflow

```mermaid
flowchart TD
    A[Module publishes application event] --> B{Concrete external consumer?}
    B -->|No| C[Keep event internal]
    B -->|Yes| D{Event describes a stable business fact?}
    D -->|No| E[Redesign into an integration contract]
    D -->|Yes| F[Select fields and verify publishing authorization]
    E --> F
    F --> G[Define event type, version, and target]
    G --> H[Mark @Externalized or configure selection]
    H --> I[Mapping, serialization, and transport adapter]
    I --> J[Test contract, routing, and failures]
    J --> K[Monitor consumers and contract lifecycle]
```

Only externalize an event when there is a concrete integration need, the event describes a stable business fact, and the payload can be safely published. Use `@Externalized` or selection configuration at the integration boundary, map to a DTO independent of the domain model, choose clear logical targets, and manage schemas as long-term contracts. The Event Publication Registry helps track publications to the externalizer; consumers still need idempotency, compatibility, and observability to complete the end-to-end flow.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Event Externalization](https://docs.spring.io/spring-modulith/reference/events.html#_event_externalization)
- [Spring Modulith — `Externalized` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/Externalized.html)
