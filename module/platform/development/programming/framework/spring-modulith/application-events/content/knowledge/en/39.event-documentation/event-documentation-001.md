# Event Catalog for Spring Modulith Applications

When an application has multiple modules publishing and receiving application events, event names and payloads can easily become implicit contracts. A module changing a data field, a new listener being added, or an event being externalized to a broker can affect many consumers without the publisher knowing. An **event catalog** is a structured directory that describes published events, their business meaning, owning module, schema, delivery mechanism, consumers, and contract lifecycle.

In `SPRING_MODULITH_APPLICATION_EVENTS`, a catalog helps development teams understand which module publishes an event, which modules listen to it, whether the event is processed after commit or forwarded to a broker, and how to retry or observe incomplete publications. The catalog serves as contract documentation and a lookup reference for people, architecture reviews, and change processes. It complements code, schema registries, and the Event Publication Registry; it does not replace those runtime mechanisms.

## 1. Why an event catalog is needed

In a small system, developers can search for `publishEvent()` and `@EventListener` to trace flows. As the number of modules and consumers grows, this approach struggles to quickly answer questions such as:

- Which events are approved contracts for cross-module use?
- Which module is responsible for the meaning and schema of an event?
- Which consumers depend on that event?
- Is the event processed synchronously, after commit, or asynchronously?
- Is the event externalized to Kafka, RabbitMQ, or another system?
- Which fields are required, which can be omitted, and what is the current schema version?
- When an event changes, can existing consumers still read it?
- If a listener fails, is the publication retried, isolated, or in need of manual intervention?
- Who needs to be notified before an event is deprecated or retired?

An event catalog brings this information together in one structured place. As a result, development teams can assess impact before making changes, onboard new consumers, and investigate incidents without having to infer the entire contract from the implementation.

## 2. Distinguishing an event catalog from other documentation types

An event catalog relates to several artifacts, but each serves a distinct purpose:

| Artifact | Question answered | Role |
| --- | --- | --- |
| Event catalog | What events exist in the system, who owns them, and who uses them? | Consolidated directory and contract lookup |
| Event schema | What is the structure and data type of an event's payload? | Machine-readable contract or detailed payload description |
| AsyncAPI/API documentation | How do producers, channels, messages, and protocols connect? | Asynchronous integration interface description |
| Source code | With what implementation is the event created and handled? | Publisher, listener, and adapter implementation |
| Event Publication Registry | Has publication to a listener completed or is it still incomplete? | Runtime event delivery tracking and recovery support |
| Event store | What event history is stored and can it be replayed? | Historical data source if the system implements event sourcing or separate event storage |

A catalog is not a copy of the entire source code. It records the information needed to use and manage the contract. Schemas can live in a separate repository and be linked from the catalog; code remains where behavior is executed.

In particular, the Event Publication Registry is neither an event catalog nor, by default, an event store. The registry tracks publications per configured listener; the catalog describes contracts at the design level; an event store persists business history if the application implements that mechanism.

## 3. Which types of events belong in the catalog

Not every object passed through an internal method needs to become a catalog entry. Prioritize events that are meaningful at module boundaries or integration boundaries.

| Event type | Example | Should it be cataloged? |
| --- | --- | --- |
| Domain event published by a module | `OrderCompleted`, `PaymentAuthorized` | Yes, if other modules are allowed to depend on this contract |
| Externalized integration event | `CustomerProfileChanged` sent to a broker | Yes, destination and schema must always be described |
| Internal event used only for implementation | `RecalculateTemporaryTotal` | Usually does not need to be in a public catalog |
| Technical/observability event | `ProjectionRebuilt`, `ConsumerLagDetected` | Can be cataloged if consumers or operational processes depend on it |
| Test/fixture event | `FakeOrderCompleted` | Do not include in the production catalog |

An internal event may still need documentation if it forms a stable contract between modules. Conversely, a class with an `Event` suffix used only within a single class or package does not automatically become a public event contract.

## 4. Information structure of a catalog entry

An entry should be concise enough for quick lookup yet detailed enough for consumers to understand how to use it. Useful metadata groups include:

| Group | Suggested fields | Purpose |
| --- | --- | --- |
| Identity | Event name, event type, stable ID | Identify the contract |
| Ownership | Owning module, owner team/contact | Identify where changes happen and whom to ask when issues arise |
| Meaning | Business purpose, trigger, semantic guarantees | Explain what the event represents |
| Schema | Schema version, schema reference, required/optional fields | Read and evolve the payload |
| Producer | Publisher module, transaction boundary, publish condition | Know when the event is emitted |
| Delivery | Internal/external, channel, exchange/topic, routing key | Know where the event is delivered |
| Consumers | Consumer module/service, purpose, criticality | Assess blast radius |
| Ordering | Aggregate/partition key, sequence/version | Understand guaranteed ordering |
| Reliability | Delivery semantics, retry, idempotency, DLQ | Know how to handle duplicates and failures |
| Security | Data classification, PII, authorization | Control data and access permissions |
| Lifecycle | Status, introduced/deprecated dates, replacement | Manage changes and retirement |
| Operations | Metrics, dashboard, runbook, SLO | Support operations |

Not every event requires every field. Fields that do not apply should be explicitly marked `not applicable` or omitted according to catalog conventions; avoid leaving them blank, which leaves readers unsure whether the information is undetermined or truly unnecessary.

## 5. Event naming rules

An event name should describe something that has already happened, usually in the past tense or completed state:

- `OrderPlaced`
- `OrderCompleted`
- `PaymentAuthorized`
- `InventoryReserved`
- `ShipmentDispatched`
- `CustomerProfileChanged`

Names like `PlaceOrder`, `ReserveInventory`, or `SendPayment` typically represent commands or requests to perform an action. Events should describe an outcome or fact that has occurred. Distinguishing commands from events prevents consumers from mistaking a request for a result that has definitely succeeded.

Names should be stable and independent of implementation. Avoid putting private class names, internal package names, or database table names into the contract if they carry no business meaning. For externalized events, routing keys should reflect the event type or bounded context—for example, `order.completed`—rather than user names, emails, or entity IDs.

## 6. Example catalog entry for an event

Suppose the `orders` module emits `OrderCompleted` when an order transitions to the completed state. The `billing` module creates an invoice, the `analytics` module updates metrics, and the `notifications` module sends a notification.

An entry can be represented as follows:

```yaml
id: orders.order-completed
name: OrderCompleted
eventType: com.example.orders.OrderCompleted
menuVersion: 1
status: active

ownership:
  module: orders
  team: commerce-platform

meaning:
  summary: The order has been completed according to the business rules of the orders module.
  trigger: The order completion transaction has committed successfully.
  guarantees:
    - Emitted only after the order status is committed.
    - orderId identifies the aggregate that produced the event.

schema:
  version: 1
  format: Java record / JSON
  required:
    - eventId
    - orderId
    - completedAt
  optional:
    - customerReference
  compatibility: backward-compatible additions only

producer:
  module: orders
  transactionPhase: AFTER_COMMIT

delivery:
  kind: externalized
  exchange: orders.events
  routingKey: order.completed

consumers:
  - name: billing
    purpose: Create an invoice for the completed order.
    criticality: high
  - name: analytics
    purpose: Update the analytics read model.
    criticality: medium
  - name: notifications
    purpose: Schedule an order completion notification.
    criticality: medium

reliability:
  delivery: at-least-once
  idempotencyKey: eventId per consumer
  ordering: per order aggregate

security:
  classification: internal
  personalData: customerReference is pseudonymous

lifecycle:
  introduced: 1.0
  deprecated: false

operations:
  dashboard: Order event delivery
  runbook: OrderCompleted publication recovery
```

This is an illustrative format defined by organizational convention, not a default Spring Modulith schema. Field names, catalog storage, and validation should be standardized across the project. Do not document `delivery: at-least-once` or `AFTER_COMMIT` unless the actual implementation and configuration guarantee those semantics.

## 7. Describing the publisher and emission conditions

The catalog should specify which module publishes the event and which business conditions cause it to appear. This helps consumers understand what the event means and avoid depending on incidental implementation timing.

Example publisher:

```java
@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events
    ) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void complete(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.complete();

        events.publishEvent(new OrderCompleted(
                UUID.randomUUID(),
                order.getId(),
                Instant.now()
        ));
    }
}
```

In this example, the publisher calls `publishEvent()` inside a transaction. If the event is handled by a transaction-bound listener after commit, the catalog should describe the corresponding phase. Do not look solely at where `publishEvent()` is called and assume listeners always run after commit; semantics also depend on the listener type and configuration.

Cases where the event is not emitted should be clearly documented. For instance, if the order completion transaction rolls back, an `AFTER_COMMIT` listener should not perform side effects. If the publisher emits an event for an intermediate state, the catalog must clearly distinguish it from `OrderCompleted`.

## 8. Describing consumers and processing responsibilities

Each consumer should be documented with its purpose and data ownership responsibilities. Do not just list listener class names; module or service names are generally more stable than implementation names.

Example:

| Consumer | Purpose | Owned data updated | Criticality |
| --- | --- | --- | --- |
| `billing` | Create invoice | Invoice record | High |
| `analytics` | Update reports | Analytics projection | Medium |
| `notifications` | Send notification | Notification request/outbox | Medium |

The catalog should clearly state whether a consumer processes the event synchronously or asynchronously, whether it uses its own transaction, and how it can be retried. If a consumer calls an external system, specify the idempotency key or business operation key to prevent duplicate side effects.

Consumers should not read the producer's internal database directly. If additional data is needed, the catalog should point to a public API or another contract published by the data-owning module.

## 9. Distinguishing internal events and externalized events

Spring Modulith supports internal events through the Spring application event mechanism. Events annotated with `@Externalized` can be forwarded to an externalization adapter such as AMQP or Kafka depending on application dependencies and configuration.

Example:

```java
@Externalized("orders.events::order.completed")
public record OrderCompleted(
        UUID eventId,
        UUID orderId,
        Instant completedAt
) {}
```

With AMQP integration, the target in the externalization configuration can specify the exchange, and the part after `::` specifies the routing key according to the adapter. With Kafka, destination and key mapping depend on the corresponding adapter and configuration. The catalog must record the actual channel for each adapter; do not assume one syntax applies to every broker.

| Attribute | Internal event | Externalized event |
| --- | --- | --- |
| Scope | Listeners within the application context | Broker or external system |
| Contract | May use internal Java types if not published externally | Should have a stable, implementation-independent schema/contract |
| Serialization | Does not necessarily serialize over a broker | Requires a serializer/message converter and compatible schema |
| Consumer | Module listeners in the application | Internal consumers via adapter or independent applications |
| Catalog | Record publishing/listening modules and transaction semantics | Add destination, routing/key, schema, security, and retention |

An event can be handled both by internal listeners and be externalized. In that case, the catalog should describe each delivery path separately because retries, state, and operators may differ.

## 10. Schema and versioning rules

The catalog needs to indicate the current schema version and where the detailed schema is stored. Avoid embedding entire long schemas in every entry if the project already has a schema registry or a dedicated schema directory; use links or versioned identifiers instead.

Example payload:

```java
public record OrderCompletedV1(
        UUID eventId,
        UUID orderId,
        Instant completedAt
) {}
```

When adding an optional field:

```java
public record OrderCompletedV2(
        UUID eventId,
        UUID orderId,
        Instant completedAt,
        String customerReference
) {}
```

Adding a field is safe only if the serializer, schema policy, and older consumers can handle the new payload. A new required field, a type change, or a change in meaning can be a breaking change. The catalog should document:

- Current schema version.
- Initial version that introduced the event.
- Required/optional fields and nullability rules.
- Chosen compatibility rules.
- Consumers still using older schemas.
- Deprecation plan and end-of-support date, if any.

Do not use the producer application version as the schema version. A single application release can emit multiple different event schemas.

## 11. Ordering, duplicates, and delivery semantics

Consumers need to know whether an event can be delivered more than once and at what scope ordering is guaranteed. The catalog should describe verified guarantees:

- The event has a stable `eventId` to identify a specific emission.
- The event includes an aggregate ID and version/sequence if per-aggregate ordering is needed.
- Delivery may be at-most-once, at-least-once, or other semantics depending on actual configuration.
- Consumers must be idempotent under redelivery/retry.
- Retry policy, dead-letter/quarantine handling, and poison event procedures.
- Retention period and replay capability if supported by the source.

Do not claim end-to-end exactly-once semantics just because a broker or registry has an acknowledgment mechanism. Databases, brokers, and external side effects typically do not share a single transaction. If a consumer commits data and crashes before acknowledgment, the event may be redelivered; idempotency is still required.

## 12. Transaction phase and Event Publication Registry

The catalog should clearly state which transaction phase triggers a listener. For example, `AFTER_COMMIT` means the listener processes only after the source transaction commits successfully as configured. If the listener needs to write data, it generally needs its own transaction.

The Event Publication Registry tracks publications to transactional listeners and supports observing and recovering incomplete publications through supported APIs. The catalog can link events to dashboards or runbooks that use the registry to:

- Monitor the count of incomplete publications per listener.
- Inspect the age of the oldest publication.
- Investigate exceptions and causes of listener failures.
- Resubmit publications after resolving the root cause.

The catalog should not record current runtime state as a fixed value in the contract. `active` or `deprecated` describes the event lifecycle; `COMPLETED` or `INCOMPLETE` publication is the runtime state of an individual delivery attempt.

## 13. Data classification and security

Each entry should clearly indicate whether the event contains personal or sensitive data. The catalog helps consumers know which fields they are allowed to use and for what permitted purposes.

Information to record includes:

- Data classification: public, internal, confidential, or the organization's classification scheme.
- Fields containing PII or pseudonymous identifiers.
- Which consumers are authorized to read it.
- Whether tokenization, masking, or field encryption is required.
- Publish/consume permissions and broker ACL policies.
- Retention of the publication registry, queues, DLQs, logs, and backups.
- Links to personal data handling guidelines, if available.

Do not put real emails, phone numbers, access tokens, or production payloads into the catalog. The catalog describes data classifications and protection rules, not a store for production data.

## 14. Ownership and change responsibilities

Every event needs one owning module for its business meaning and schema. Consumers can propose changes, but the event owner is responsible for evaluating and publishing the contract.

Ownership should cover:

- The module owning the event.
- The responsible team or internal contact channel.
- The person/team reviewing schema changes.
- Consumer teams that must be notified before breaking changes.
- Where schemas, documentation, and runbooks live.
- How transitions are handled when an owner or team changes.

Do not leave an event with multiple equal owners and no final decision-maker. For cross-module events, the publishing module typically owns the meaning and schema; consumers own their processing logic and target data.

## 15. Event lifecycle in the catalog

An event contract typically transitions through the following states:

```text
Proposed -> Active -> Deprecated -> Retired
                  \-> Replaced by a new event
```

| State | Meaning | Governance requirement |
| --- | --- | --- |
| Proposed | Under design/review | Not yet considered a production contract |
| Active | Approved for publishing and consumption | Schema, owner, and consumers are published |
| Deprecated | Discouraged for new consumers; transitioning out | Replacement, deadline, and migration plan exist |
| Retired | No longer emitted or supported | Consumers migrated; historical data policy in place |

Deprecation does not mean deleting the event immediately. Active consumers, backlogs, replay windows, and historical payloads must be checked before ending support. If there is a replacement event, the catalog should link the old entry to the new entry and describe the mapping.

## 16. Organizing the catalog for easy lookup

A catalog can be organized by owning module, domain, or event type. For Spring Modulith applications, grouping by module usually helps developers locate the right owner faster.

Example index:

| Owning module | Event | Primary consumers | Channel |
| --- | --- | --- | --- |
| `orders` | `OrderPlaced` | `inventory`, `notifications` | Internal + `orders.events` |
| `orders` | `OrderCompleted` | `billing`, `analytics`, `shipping` | `orders.events` |
| `payments` | `PaymentAuthorized` | `orders`, `analytics` | Internal + `payments.events` |
| `inventory` | `InventoryReserved` | `orders`, `shipping` | Internal |

An event may have multiple channels or multiple consumers. The catalog should avoid duplicating conflicting entries for the same contract. A canonical entry with links from consumer modules can be used instead.

For a large number of events, it should be possible to filter by owner, domain, consumer, event type, schema version, lifecycle status, and data classification. Searching by event name is only part of the picture; searching by consumer helps assess the blast radius of a change.

## 17. Checking catalog completeness

The catalog needs to be maintained alongside code and schemas. Automated checks can be added to detect events that are externalized without a catalog entry, consumers removed while still marked active in the catalog, or schema versions in code that do not match the documentation.

An entry review checklist:

- [ ] Event name and event type are stable and carry business meaning.
- [ ] Module owner and responsible team are identified.
- [ ] Trigger and publish conditions are clearly described.
- [ ] Required/optional fields and schema version are documented.
- [ ] Transaction phase and sync/async semantics are verified.
- [ ] Internal/external delivery and destination are accurately described.
- [ ] Consumers and their usage purposes are listed.
- [ ] Ordering, duplicates, idempotency, and retry behavior are stated.
- [ ] Data classification, PII, and authorization are evaluated.
- [ ] Retention, DLQ, dashboards, and runbooks are linked where needed.
- [ ] Lifecycle status and replacement/deprecation plan are up to date.

Do not turn the catalog into an overly heavy mandatory form for every tiny internal event. Apply detail proportional to public exposure, consumer count, and business risk.

## 18. Integrating the catalog into the development workflow

To keep the catalog from becoming outdated documentation, embed updates into the event change workflow:

1. When adding a new event, create the entry before or alongside the code change.
2. When changing a schema, update the version and evaluate existing consumers.
3. When adding a consumer, update the consumer list and its purpose.
4. When externalizing an event, add the channel, destination, routing/key, and security details.
5. When changing the transaction phase or retry policy, update delivery semantics.
6. When deprecating an event, document the replacement, deadline, and migration plan.
7. In pull requests, review code, schema, and catalog together.
8. During releases, verify that the catalog reflects the event version being deployed.

Contract tests or schema compatibility checks can be run in CI to validate schemas. Custom scripts or build checks can detect externalized events that lack catalog entries. Such checks should rely on public APIs and actual project conventions rather than parsing source code with simple regexes and treating the result as complete.

## 19. Example of an event change affecting consumers

Suppose `OrderCompleted` version 1 has only `eventId`, `orderId`, and `completedAt`. The team wants to add `customerReference` so the analytics consumer can correlate data.

Before releasing the new version, the owner should:

1. Confirm the new field is genuinely needed and contains no direct personal data.
2. Mark it optional if older consumers must continue reading payloads.
3. Verify the serializer and schema compatibility policy.
4. List existing consumers and check whether they ignore unknown fields.
5. Update the schema version/catalog entry and fixtures.
6. Deploy producers/consumers in a compatible order.
7. Monitor deserialization errors and incomplete publications after rollout.

If a change alters the meaning of `completedAt`—for example, from the business completion time to the system recording time—merely bumping a version number is not enough. The new semantics must be clearly defined, possibly by adding a separate field or introducing a new event type.

## 20. Observability and runbooks in the catalog

The catalog should help operators navigate from an event to runtime signals. For critical events, link:

- Publication registry dashboards and publication age metrics.
- Listener/consumer metrics, queue depth, and consumer lag.
- Log/trace queries by event type or correlation ID.
- Runbooks for handling incomplete publications, broker outages, or poison events.
- Resubmit instructions and safety preconditions before retrying.
- Event processing SLOs and business impact levels.

Do not put specific event IDs or customer data into static entries. The catalog links to dashboards and runbooks; individual execution identifiers are looked up in observability systems according to access permissions.

Runbooks should explicitly state not to delete incomplete publications just to clean up dashboards and not to mark them completed via direct database edits if side effects have not been confirmed. Retries must account for idempotency and external system state.

## 21. Common mistakes when building an event catalog

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Listing only event names | Unknown owner, consumers, and meaning | Document purpose, producer, consumers, and lifecycle |
| Treating every class with `Event` in its name as a public contract | Catalog fills with implementation details and noise | Catalog only boundary-crossing events or those with dependent consumers |
| Using producer app version as schema version | Unable to determine payload format | Version each event contract individually |
| Omitting consumers | Cannot assess blast radius | List modules/services and their usage purposes |
| Omitting transaction phase | Consumers misunderstand when data is committed | Describe publish conditions and listener phase |
| Treating Event Publication Registry as an event store | Flawed historical replay design | Document the actual replay source |
| Claiming exactly-once without proof | Consumers skip idempotency and misprocess duplicates | Describe actual semantics and retry windows |
| Putting PII or production payloads into the catalog | Documentation becomes a store of sensitive data | Record only classifications and protection rules |
| Not updating the catalog with code | Documentation quickly goes stale | Review the catalog alongside schema/code changes |
| Deprecating without auditing consumers | Active consumers break | Maintain an inventory, replacement, and migration window |

## 22. Process for creating and maintaining an event catalog

When adding or modifying an application event, follow this order:

1. Determine whether the event is a contract at a module or integration boundary.
2. Identify the module owning the business meaning and schema.
3. Describe the event name, trigger, payload, and schema version.
4. Record the publisher, transaction phase, and internal/external delivery.
5. List consumers, their purposes, and the data each consumer updates.
6. Document ordering, duplicates, idempotency, retry, and dead-letter policies.
7. Assess data classification, PII, authorization, and retention.
8. Attach dashboards, metrics, and runbooks for critical flows.
9. Update lifecycle status and replacement when deprecating.
10. Review the catalog alongside code/schemas and verify compatibility before release.

An event catalog creates a shared view of event contracts across the application. When every event has a clear owner, meaning, schema, consumers, delivery semantics, and lifecycle, development teams can scale publishers/listeners, add consumers, and evolve payloads in a controlled way. The catalog also helps operations trace publications, retries, and the impact of an event while preserving Spring Modulith's module boundaries.
