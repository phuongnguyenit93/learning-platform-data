# Producer Catalog

## Objectives

In a Spring Modulith application, multiple modules may emit application events to announce that a business change has occurred. As the number of events and listeners grows, finding answers to questions like "which module emits this event?", "when is the event emitted?", "what data is sent to the broker?", or "who is responsible when the contract changes?" becomes difficult if the information is scattered across source code.

A **producer catalog** is a centralized document describing the modules and components that emit events, the event contracts they produce, emission conditions, consumption scope, and operational responsibilities. The catalog helps developers, reviewers, and operators discover event flows, assess the impact of contract changes, and find the right owner during an incident.

After this lesson, you will be able to:

- Distinguish between producer, event type, listener, and broker destination.
- Design the information fields required in a producer catalog.
- Document internal producers and producers that externalize events via a broker.
- Describe triggers, transaction boundaries, payloads, versions, and ownership.
- Organize the catalog for easy search, review, and synchronization with source code.
- Use the catalog in contract changes, testing, and event operations.

## 1. What is a producer?

A producer is the component that creates and emits an event. In Spring Modulith, a producer is typically an application service, domain service, or component inside a module that calls `ApplicationEventPublisher` after a business change is accepted.

Example:

```java
@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID place(PlaceOrder command) {
        Order order = Order.place(command);
        orders.save(order);
        events.publishEvent(OrderPlaced.from(order));
        return order.getId();
    }
}
```

In this example, the Orders module is the producer of `OrderPlaced`. `ApplicationEventPublisher` is the publishing mechanism; it is not the business producer. Producers should be documented by the module and use case that decided to emit the event.

### Producer is not synonymous with event type

A single producer can emit multiple event types. Conversely, the same event type can be emitted from multiple use cases or components if the contract allows it. The catalog should explicitly record the producer-event relationship rather than merely listing class names.

| Concept | Meaning |
| --- | --- |
| Producer | The module/component that creates and emits the event. |
| Event type | The name and contract describing what happened. |
| Listener/consumer | The component that receives and handles the event. |
| Destination | The topic, queue, exchange, or endpoint receiving an externalized event. |
| Event Publication Registry | The mechanism tracking publications to listeners managed by Spring Modulith. |

The producer catalog focuses on the emission source. A listener catalog or event flow map can link to the same event to describe the receiving side and the complete processing flow.

## 2. Why a producer catalog is needed

When an event is used by multiple modules, changes at the producer can affect many consumers. Without knowing the list of producers and contracts, development teams struggle to determine the blast radius and can easily miss consumers.

The catalog helps with:

- **Discovery:** finding the module emitting an event, the use case, and related event types.
- **Contract management:** identifying schemas/versions, fields, semantics, and compatibility policies.
- **Impact analysis:** knowing which modules or systems may be affected when the producer changes.
- **Reviews:** checking whether an event fires at the right business moment, carries the necessary data, and avoids exposing unnecessary information.
- **Operations:** finding the owner, correlation metadata, destination, and dashboard when an event is delayed or fails.
- **Onboarding:** helping new developers understand how modules publish business changes.
- **Governance:** supporting deprecation, versioning, security, and the process for publishing new events.

The catalog does not replace source code, schema registries, API documentation, or telemetry. It is a structured index that links those artifacts into a searchable view.

## 3. Information needed in a producer entry

A catalog entry should contain enough information for readers to identify the emission source, emission timing, and how consumers should use the event.

| Information group | Suggested fields | Purpose |
| --- | --- | --- |
| Identity | `producerId`, `module`, `component`, `useCase` | Uniquely identify the producer and ownership location. |
| Event | `eventType`, `eventVersion`, `description` | Identify the event and its business meaning. |
| Trigger | `trigger`, `preconditions`, `businessOutcome` | Explain what causes the event to be emitted. |
| Transaction | `transactionBoundary`, `publishPhase` | Clarify which transaction emits the event and in which phase listeners handle it. |
| Payload | `schema`, `fields`, `sensitivity` | Describe structure, meaning, and data classification. |
| Delivery | `deliveryMode`, `publicationMechanism`, `idempotencyKey` | Describe how the event is delivered and deduplicated. |
| Routing | `destination`, `key`, `headers` | Describe the topic/queue and metadata when externalized. |
| Ownership | `ownerTeam`, `contact`, `sourceLocation` | Identify who is responsible and where to find the implementation. |
| Consumer | `knownConsumers`, `compatibilityPolicy` | Link the producer with known receiving parties. |
| Operations | `observability`, `retryPolicy`, `retention` | Support monitoring and incident investigation. |
| Lifecycle | `status`, `introducedIn`, `deprecatedSince` | Track release status and contract lifecycle. |

Not every event requires every field. For simple internal events, destination or retention can be omitted. For integration events going through a broker and consumed by multiple systems, more detail is needed on schema, version, routing, security, and lifecycle.

## 4. Describing triggers and business meaning

An event name should describe something that has happened, typically in the past tense such as `OrderPlaced`, `PaymentCaptured`, or `InventoryReserved`. The trigger in the catalog explains the exact business condition that causes the producer to emit the event.

Good description example:

> The Orders module emits `OrderPlaced` after an order is created and the order-persistence transaction commits successfully. The event is emitted only when order line items and customer details have passed business validation.

Unclear description:

> Emitted when there is an order.

The trigger should answer:

- Which use case or action creates the event?
- Which business conditions must hold true?
- Does the event represent a request, a decision, or a completed outcome?
- Is the event emitted once per aggregate transition?
- Are there cases where the event is re-emitted or emitted from a backfill job?

Distinguish `PaymentRequested` from `PaymentCaptured`: the former describes a request being sent, whereas the latter describes a payment that has been confirmed. If the catalog does not clarify semantics, consumers may mistake a pending request for a successful outcome.

## 5. Describing transaction boundaries and emission timing

Publish timing affects both the meaning and reliability of an event. The catalog should specify:

- Does the producer run inside a transaction?
- Is the event published before or after data changes commit?
- Do listeners process synchronously or asynchronously?
- Do listeners use `@ApplicationModuleListener` or `@TransactionalEventListener`?
- Are publications tracked by the Event Publication Registry?
- Is there externalization via a broker or outbox?

Example:

| Attribute | Illustrative value |
| --- | --- |
| `transactionBoundary` | Order creation transaction of the Orders module. |
| `publishPhase` | Application event published inside the transaction; module listeners process after commit. |
| `listenerMode` | `@ApplicationModuleListener`, asynchronous. |
| `publicationTracking` | Event Publication Registry tracks publications to managed listeners. |

Do not write "the event is guaranteed to be delivered exactly once" simply because the producer uses a transaction. Events can be reprocessed after a crash window or resubmission. Describe actual semantics and consumer idempotency requirements instead.

### Distinguishing internal and externalized events

Internal application events are published within the Spring application context. If an event is externalized, an adapter forwards it to a transport such as Kafka or RabbitMQ. The catalog needs to show both the internal event type and the corresponding integration contract/destination.

Example:

```java
@Externalized("orders")
public record OrderPlacedIntegrationEvent(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {}
```

`@Externalized` marks an event for externalization according to the active Spring Modulith/integration configuration. It does not by itself describe the full broker, serializer, or security configuration; those details belong in the routing/transport section.

## 6. Describing event contracts and payloads

The catalog should link to the canonical schema or contract documentation. If the schema lives in source control or a Schema Registry, record the reference/version instead of duplicating copies that can drift out of sync.

Example event contract:

```java
public record OrderPlacedV1(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        long totalAmountMinor,
        String currency,
        Instant occurredAt,
        long aggregateVersion) {}
```

Key fields should have their semantics explained:

| Field | Meaning | Rule |
| --- | --- | --- |
| `eventId` | Identifier for a single business event emission. | Stable across retries of the same event; used for deduplication. |
| `orderId` | Aggregate ID of the order. | Never reused for another order. |
| `customerId` | Customer reference. | Consumers should not infer customer data outside the contract. |
| `totalAmountMinor` | Total amount in the minor unit of the currency. | Do not use floating point; interpret alongside `currency`. |
| `currency` | Currency code. | Follows the code rules published in the contract. |
| `occurredAt` | Timestamp when the business event occurred. | UTC/Instant; distinct from publish time. |
| `aggregateVersion` | Aggregate state version at emission time. | Used to detect stale events or gaps if semantics require it. |

Beyond names and types, the catalog should describe required/optional fields, defaults, units of measurement, timezones, enums, and nullability rules. In particular, do not leave a field named `amount` without specifying the currency unit, or a field named `timestamp` without specifying what point in time is being measured.

### Data classification

Explicitly state whether the payload contains personal data, financial data, secrets, or sensitive internal information. For each category, document permitted usage, minimization requirements, access permissions, encryption, and appropriate retention.

Do not put real payloads or personal data into the catalog. Use synthetic examples and link to access-controlled schemas.

## 7. Describing routing and transport

For externalized events, the catalog should document:

- Broker/transport: Kafka, RabbitMQ, HTTP, or another mechanism.
- Topic, exchange, queue, or logical destination.
- Key/partition strategy or routing key.
- Serializer and schema format.
- Headers such as event type, schema version, and correlation ID, if used.
- Authentication/authorization and TLS policies by referencing platform documentation.
- Relevant retry, dead-letter, and retention policies.

Example:

| Attribute | Illustrative value |
| --- | --- |
| `transport` | Kafka. |
| `destination` | `orders.events`. |
| `key` | `orderId` so events for the same aggregate follow the chosen partition strategy. |
| `serialization` | Avro with schemas managed in the Schema Registry. |
| `headers` | `eventId`, `eventType`, `correlationId`. |
| `deliverySemantics` | At-least-once; consumers require idempotency. |

Do not record destinations solely by guessing from annotation names. Take values from actual integration configuration and distinguish logical destinations from the final topic/queue names produced after applying a naming strategy.

## 8. Ownership and source code location

Every producer needs an owner responsible for business meaning and contract changes. The owner is typically the team/module that owns the data or use case creating the event.

The catalog should include:

- Owning module and responsible team.
- Verified contact channel or internal documentation link.
- Package/class emitting the event.
- Use case/application service triggering the event.
- Contract file/schema or location where the event is defined.
- Person/group approving breaking changes if a governance policy exists.

Source locations help developers find the implementation, but the catalog should not depend on line numbers because lines change frequently. Use package, class, method, or source-control links pinned to a revision when needed.

Do not assign owners by guessing individual names. If no team has been identified yet, record `owner: TBD` and include completing it in the catalog workflow.

## 9. Linking producers to consumers

A producer catalog is much more valuable when linked to a list of consumers. For each event, record:

- Internal listeners by module and component.
- Known consumer groups or external services.
- Purpose for which the consumer uses the event.
- Contract versions supported by the consumer.
- Policies for handling duplicates, out-of-order delivery, and retries.
- Criticality/SLO if the event is delayed.

Do not treat a consumer list as exhaustive without checking broker ACLs, subscriptions, deployment inventories, and external consumers. Verification levels such as `verified`, `declared`, or `unknown` can be marked so readers understand the limits of the data.

Example:

| Consumer | Scope | Purpose | Verification status |
| --- | --- | --- | --- |
| `inventory` module | Internal | Reserve stock after order creation. | Verified in module tests. |
| `order-analytics` service | Kafka | Update order reports. | Declared by owner. |
| Data warehouse | Batch/stream | Aggregate historical data. | Retention and replay need verification. |

The consumer list should link to a consumer catalog or event flow map if the system maintains those artifacts, avoiding duplicate details in multiple places.

## 10. Producer catalog structure

The catalog can be stored as Markdown, schema-validated YAML/JSON, or documentation generated from source metadata. For small projects, Markdown tables are readable enough. For large volumes requiring automation, a schema-backed structure helps validate completeness and generate dashboards.

### Example YAML catalog entry

```yaml
producerId: orders.place-order
module: orders
component: OrderApplicationService
useCase: PlaceOrder
ownerTeam: commerce-orders
event:
  type: com.example.orders.order-placed
  version: 1
  description: The order has been created and committed.
  schemaRef: contracts/order-placed-v1.avsc
trigger:
  condition: The PlaceOrder command is valid and the aggregate is saved successfully.
  businessOutcome: Order transitions to the PLACED state.
publication:
  mechanism: ApplicationEventPublisher
  transactionBoundary: OrderApplicationService.place
  phase: within-transaction
  tracking: Spring Modulith Event Publication Registry
externalization:
  enabled: true
  transport: kafka
  destination: orders.events
  key: orderId
  deliverySemantics: at-least-once
dataClassification:
  containsPersonalData: false
  containsFinancialData: true
consumers:
  - module: inventory
    purpose: Reserve requested items.
    verification: verified
lifecycle:
  status: active
  introducedIn: 1.0
```

This is an illustrative example. Fields like `phase`, `deliverySemantics`, or `containsPersonalData` should be defined in the organization's catalog schema; avoid inventing multiple spellings for the same concept.

### Example Markdown table

| Producer | Event | Trigger | Transaction | Destination | Owner |
| --- | --- | --- | --- | --- | --- |
| `orders.OrderApplicationService.place` | `OrderPlaced.v1` | Order created successfully. | Inside order creation transaction; internal listeners handle after commit. | `orders.events` | `commerce-orders` |
| `payments.PaymentApplicationService.capture` | `PaymentCaptured.v1` | Payment gateway confirms capture. | After capture result is recorded. | `payments.events` | `commerce-payments` |

## 11. Process for creating and updating the catalog

The catalog must stay in sync with source code. A practical workflow:

1. When adding a new event, the producer owner creates or updates the catalog entry in the same pull request.
2. Reviewers check the trigger, semantics, transaction, payload, and consumer impact.
3. If externalized, add destination, schema reference, security, and delivery semantics.
4. Link tests proving the producer emits the event properly under commit/rollback conditions.
5. When changing a contract, update version, compatibility, deprecation, and migration plan.
6. When removing a producer/event, record the retired status and historical data cleanup conditions.
7. Periodically reconcile the catalog against source code and consumer inventories.

### Automating completeness checks

Static analysis, annotation metadata, or conventions can be used to detect classes using `ApplicationEventPublisher`, events annotated with `@Externalized`, and corresponding listeners. However, scanning source code cannot fully infer business triggers, owners, sensitivity, or semantics. Those fields still require owner confirmation.

CI can check that:

- Every public integration event has a catalog entry.
- The event type/version in the catalog matches the schema reference.
- Each producer has an owner and source location.
- Externalized events declare a destination/transport.
- Schema changes include compatibility checks or migration notes.
- Retired events have no active consumers according to verified inventories.

Do not automatically mark a catalog as complete just because a scanner found every `publishEvent` call. Events may be emitted through wrappers, helpers, or domain services; scanners can also confuse internal events with integration events.

## 12. Using the catalog when changing an event contract

Before changing an event, consult the catalog to identify:

1. The producer owner and emitting use case.
2. Known internal and external consumers.
3. Schema version and compatibility policy.
4. How long events remain in broker retention or archives.
5. Whether consumers perform replays or backfills.
6. What sensitive data the event contains.
7. Who must review the change and the deprecation timeline.

If a change is breaking, update the catalog following expand-migrate-contract: publish the new version, support both versions in consumers in parallel, switch the publisher, monitor traffic on the old version, and then retire it. The catalog should reflect the actual state of the rollout, not just the final target state.

## 13. Using the catalog in operations and incident investigation

When an event fails to reach a consumer, the catalog helps trace the path:

- Identify the producer and use case that generated the event.
- Verify trigger conditions and transaction commit.
- Check the event type, version, schema, and destination.
- Identify the externalization adapter and broker owner.
- Find the consumer owner, retry/DLQ policy, and dashboard.
- Use `eventId`, `correlationId`, and aggregate IDs in logs/traces to trace a specific emission.

The catalog does not hold real-time runtime state. It should link to dashboards, log queries, or runbooks rather than duplicating metrics that can go stale.

Commonly relevant metrics include:

- Number of events published by event type/producer.
- Incomplete publication count and oldest incomplete publication age.
- Messages acknowledged by the broker, consumer lag, and DLQ counts.
- Listener failure, retry, and duplicate rates.
- End-to-end latency from business event to consumer completion.

Do not use event IDs or aggregate IDs as high-cardinality metric labels. The catalog should guide operators on how to locate those identifiers in access-controlled logs and traces.

## 14. Catalog security and governance

A catalog can reveal system architecture, topic names, module relationships, and the types of data exchanged. Therefore, document classification and access control should match its sensitivity level.

- Never store production payloads, credentials, tokens, or private keys.
- Never publish personal data in examples.
- Record data classifications and reference encryption/retention policies.
- Share internal destinations only with teams that need them.
- Audit changes to owners, schema references, consumers, and lifecycles.
- Keep change history so you can determine which contract was active when a message was emitted.

The catalog also needs an owner governing its overall structure: field names, status enums, version formats, and deprecation rules. Each producer owner is responsible for the content of their own events; a platform/architecture team can maintain the shared schema and review process.

## 15. Common documentation mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Listing only event names | Unknown who emits, when, and why. | Document module, component, use case, and trigger. |
| Calling `ApplicationEventPublisher` the producer | Confuses the technical mechanism with the business owner. | Record the module/component that decides to emit the event. |
| Omitting transaction boundaries | Consumers misunderstand whether the event is committed or just a request. | Document phase and transaction semantics. |
| Recording only the topic without schema/version | Consumers do not know which payload contract is emitted. | Link the schema and event version. |
| Recording unverified consumers as fact | Impact analysis is incomplete or wrong. | Mark verification level and require owner confirmation. |
| Copying real payloads into the catalog | Risk of exposing sensitive data. | Use schemas and synthetic examples. |
| Not updating the catalog with code | Documentation quickly becomes stale. | Include the catalog in code reviews and CI. |
| Letting a scanner infer semantics automatically | Triggers/owners are recorded inaccurately. | Require producer owners to confirm business metadata. |
| Using the catalog as a runtime dashboard | Status information becomes outdated. | Link to active telemetry and runbooks. |

## 16. Adoption workflow

When building a producer catalog for Spring Modulith:

1. List modules and use cases that publish application events.
2. Associate each event with a producer owner, event type, and business description.
3. Document triggers, preconditions, transaction boundaries, and publish phases.
4. Link schemas/versions and document fields, units, timezones, and sensitivity.
5. Distinguish internal events from externalized events; record transport, destination, key, and headers where applicable.
6. List known consumers and mark their verification status.
7. Document delivery semantics, idempotency, retries, retention, and observability within applicable scope.
8. Update the catalog in the same pull request when adding, modifying, or retiring an event.
9. Validate the catalog against source code/schemas in CI while having owners confirm semantics.
10. Use the catalog in contract reviews, migrations, onboarding, and incident response.

A producer catalog turns events scattered across source code into contracts with clear owners and context. When the catalog accurately records emission sources, triggers, transactions, payloads, destinations, and consumers, Spring Modulith modules can evolve more independently while preserving discoverability, impact analysis, and operational visibility for application-event communication.
