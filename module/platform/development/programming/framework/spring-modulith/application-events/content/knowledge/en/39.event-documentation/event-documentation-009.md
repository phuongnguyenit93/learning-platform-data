# Naming Conventions

Event names, Java types, topics, listeners, and metadata are part of the communication contract between modules. A clear name tells readers which business fact occurred, which module owns the event, and what consumers need to react to. A vague name or one tightly coupled to implementation details can make an event hard to reuse, hard to observe, and hard to maintain as the system evolves.

In Spring Modulith, application events are typically represented by Java types and published via `ApplicationEventPublisher`. When an event needs to go out to a broker, the application can use an externalization mechanism such as `@Externalized`. Consistent naming should be applied across internal events, integration contracts, destinations/topics, and listeners, while recognizing that these names have different scopes and lifecycles.

## 1. Event naming principles

A good event name should express a business fact that has occurred. Names should be concise, use terminology shared by domain experts and involved modules, and avoid depending on how the event is stored or transported.

Core principles:

- **Express something that already happened:** use past-tense or fact-describing noun phrases such as `OrderPlaced`, `PaymentCaptured`, `ShipmentDispatched`.
- **Use business language:** choose terms from the domain glossary; avoid technical names like `OrderRowChanged` or `KafkaMessageReceived`.
- **Be specific about meaning:** if `OrderUpdated` could mean several distinct changes, use specific names such as `OrderAddressChanged` or `OrderCancelled`.
- **One event, one fact:** an event describes what happened; consumers decide how to react.
- **Stable over time:** event names do not change just because classes, packages, database tables, or brokers are reorganized.
- **Do not put the receiver's name in the event:** an event describes a fact of the owning module, not a command directed at a specific listener.
- **Consistent singular/plural form:** a single event instance typically represents a single fact; use singular nouns in type names.

Examples:

| Recommended name | Reason |
| --- | --- |
| `OrderPlaced` | Clearly states that an order has been placed. |
| `PaymentCaptured` | Distinguishes captured funds from a payment request. |
| `OrderAddressChanged` | Specifies which business field changed. |
| `ShipmentDispatched` | Expresses that the shipment has been handed over. |
| `SubscriptionCancelled` | Clearly states the business state that occurred. |

Avoid names like `OrderEvent`, `OrderChanged`, `ProcessOrder`, `UpdateOrderMessage`, or `HandlePayment`. They do not state a clear fact, confuse events with commands/handlers, or depend on implementation details.

## 2. Distinguishing commands, events, and queries

Commands, events, and queries serve different purposes and require distinct naming conventions:

| Kind | Meaning | Typical naming pattern | Examples |
| --- | --- | --- | --- |
| Command | Request for the system to perform an action. | Imperative verb. | `PlaceOrder`, `CapturePayment`, `CancelSubscription`. |
| Event | Business fact that has occurred. | Past tense or fact noun. | `OrderPlaced`, `PaymentCaptured`, `SubscriptionCancelled`. |
| Query | Request to read data. | `Get`, `Find`, `Search`, `List`. | `GetOrderDetails`, `FindAvailableInventory`. |
| Handler/listener | Component reacting to a command/event. | Verb describing processing action. | `reserveInventory`, `onOrderPlaced`. |

Example flow:

```text
PlaceOrder (command)
    -> OrderManagement processes it
    -> OrderPlaced (event)
    -> Inventory listener reserves stock
    -> Payment listener creates payment request
```

Do not name an event `PlaceOrder`, because that name describes a request to be executed. `OrderPlaced` is emitted only after order creation succeeds and the appropriate transaction commits by design.

Similarly, `PaymentAuthorizationRequested` can be an event if it describes a request that has been created and published as a fact in the workflow; if it is an instruction that a consumer must execute, it may be a command/message. Document semantics explicitly so readers do not guess from suffixes alone.

## 3. Choosing names from the domain language

Event names should use terms agreed upon in the domain glossary. If business stakeholders call a state "confirmed", do not rename it to "approved" in one module and "accepted" in another when they mean the same thing.

A concise glossary might record:

| Term | Meaning | Suggested event name |
| --- | --- | --- |
| Place order | An order is created and accepted. | `OrderPlaced` |
| Capture payment | The payment provider has confirmed fund capture. | `PaymentCaptured` |
| Decline payment | The provider declined the payment request as a business outcome. | `PaymentDeclined` |
| Dispatch shipment | The parcel has been handed over to the carrier. | `ShipmentDispatched` |
| Cancel order | The order transitioned to a valid cancelled state. | `OrderCancelled` |

Distinguish business outcomes from technical failures. `PaymentDeclined` is a business payment rejection; a connection timeout to the payment provider does not mean the payment was declined. Technical failures can be retried and do not necessarily produce a new domain event.

If a term has multiple meanings, clarify it in the glossary before creating events. Never use event names to paper over inconsistent terminology across modules.

## 4. Java type naming conventions

An event's Java type is typically an immutable class or record using `UpperCamelCase` and a singular noun/fact phrase. Example:

```java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        Instant occurredAt) {
}
```

Practical rules:

- Use `UpperCamelCase` for classes/records, e.g., `OrderPlaced`.
- Omit the `Event` suffix when the domain name already makes it clear it is an event and the package provides context.
- If an `Event` suffix helps distinguish it from another type in the same package, it may be used consistently, e.g., `OrderPlacedEvent`.
- Never use technical suffixes like `KafkaMessage`, `JpaEvent`, or `Dto` for domain events.
- Never name a type after a listener, e.g., `InventoryListenerOrderMessage`.
- Use `lowerCamelCase` for fields and reflect business meaning accurately.
- Prefer records or immutable objects so payloads cannot be mutated after publishing.

Do not stuff entire entity structures or persistence objects into an event merely for convenience. Event contracts should carry the snapshot/metadata consumers need and avoid coupling to JPA mappings.

## 5. Package conventions and event placement

Place each event near the module that owns the fact. In Spring Modulith, package structure expresses module boundaries; events exposed to other modules must reside in the API surface that the module permits according to project conventions.

Example:

```text
com.acme.shop
├── orders
│   ├── OrderManagement.java
│   ├── OrderPlaced.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   └── internal
│       └── InventoryOnOrderPlaced.java
└── notifications
    └── internal
        └── NotificationOnOrderPlaced.java
```

In this example, `orders` owns `OrderPlaced`. The `inventory` and `notifications` modules have their own listeners to react. Never move an event into a consumer's package simply because the consumer needs to import the type; that violates domain ownership.

If a project uses an `events` subpackage, public events can be placed in a package such as `com.acme.shop.orders.events`. Apply this consistently and verify the package is part of the module's public API under Spring Modulith configuration. Avoid creating a global `common.events` package where any module freely drops events without clear ownership.

Package names use lowercase letters, without hyphens or uppercase characters. Package names represent the module/domain, not brokers or deployment environments.

## 6. Internal event names vs. external integration events

Not every application event needs to become an integration contract. An internal event may serve intra-module coordination or an internal reaction; externalized events require more stable schemas and semantics because consumers may live outside the application.

| Type | Scope | Naming requirement |
| --- | --- | --- |
| Internal application event | Within the application or module by design. | May use Java types tied to the owning domain and package. |
| Cross-module event | Listened to by other modules in the same application. | Public type, consistent business terminology, avoids leaking internal details. |
| Integration event | Externalized to a broker/external system. | Stable event type, schema version, and explicit contract metadata. |

If an internal event is later externalized, re-evaluate its payload, wire-level name, versioning, security, and compatibility. Never assume every field of an internal event is suitable for external publication.

## 7. Stable wire-level event type names

Java class names and wire-level event names have different lifecycles. Java classes can be moved across packages or refactored; external consumers should not have to change just because a Java class name changed.

A stable event type can follow the pattern:

```text
<domain>.<fact-name>
```

Examples:

```text
orders.order-placed
payments.payment-captured
inventory.stock-reserved
shipping.shipment-dispatched
```

This convention uses lowercase and kebab-case for the fact name. The event type is a contract identifier, not necessarily a class name or topic name. If using CloudEvents, the `type` field can carry this identifier, while `source`, `id`, `subject`, and `time` carry their respective CloudEvents metadata.

Do not use an FQCN like `com.acme.shop.orders.OrderPlaced` as a public event type if consumers should not depend on Java packages. When packages change, the wire contract would change even though the event's meaning did not.

## 8. Version conventions in names and schemas

The schema version specifies how to interpret the payload. Versions can be represented by a `schemaVersion` field in the envelope or as a suffix on the event type such as `.v1`. Pick one primary convention and avoid duplicating version numbers in multiple places without a clear reason.

Envelope example:

```json
{
  "id": "c8d7f9e0-4f0b-4f44-a5c8-3c8b3e2b1c10",
  "type": "orders.order-placed",
  "schemaVersion": 2,
  "source": "orders",
  "occurredAt": "2026-11-25T10:15:30Z",
  "data": {
    "orderId": "e2a1c5a4-3d62-4d0e-8e65-2a7a2c7a9c10"
  }
}
```

If you put the version in the event type—for example, `orders.order-placed.v2`—follow that convention consistently across all producers/consumers and document version compatibility explicitly. Do not bump the version solely because a Java class was refactored or an internal field absent from the payload was renamed.

Incompatible semantic, type, or structural changes must be evaluated as contract changes. Adding optional fields may be compatible for many consumers, yet serializer behavior and schema compatibility policies must still be verified.

## 9. Topic and destination naming conventions

A topic is a transport resource managed by the broker; it is not synonymous with an event type. One topic can carry multiple event types from the same domain or a single dedicated event stream depending on partitioning, retention, and consumer design.

Example topic names:

```text
orders.events
payments.events
inventory.stock-events
```

Common rules:

- Use lowercase.
- Use dots or hyphens according to a consistent platform convention.
- Avoid spaces, accented characters, or environment names hard-coded in source code.
- Never put Java class names in topic names.
- Do not create a separate topic for every single event type unless topology, throughput, and operations require it.
- Clearly specify whether a topic carries multiple event types or a single event type; document this in the contract.
- Add environment, tenant, or version segments only when deployment architecture truly requires them.

With Kafka, topic names allow alphanumeric characters plus `.`, `_`, and `-`; using lowercase with a single consistent separator improves readability and avoids confusion. Never rename a topic merely because a Java event class was renamed.

In Spring Modulith, `@Externalized` specifies the externalization target for the configured integration mechanism. Example:

```java
import org.springframework.modulith.events.Externalized;

@Externalized("orders.events")
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {
}
```

The target string is a logical target name/identifier according to the active adapter; do not assume every adapter maps this string directly to a Kafka topic name. Document the target-to-topic/queue mapping in integration configuration and avoid inconsistent mappings across environments.

## 10. Listener and handler names

Listener names should communicate the event they receive and the action they perform. Class names can follow `<Action><Domain>On<Event>` or `<Domain>On<Event>` depending on team conventions.

Example:

```java
@Component
class ReserveInventoryOnOrderPlaced {

    @ApplicationModuleListener
    void onOrderPlaced(OrderPlaced event) {
        // Reserve stock for the order.
    }
}
```

Or if the team names classes by module:

```java
@Component
class InventoryEventListener {

    @ApplicationModuleListener
    void reserveFor(OrderPlaced event) {
        // Reserve stock for the order.
    }
}
```

Choose one style and apply it consistently. Method names should be action verbs such as `reserveFor`, `updateProjection`, `sendConfirmation`, or `onOrderPlaced`; avoid generic names like `handle` or `process` without sufficient context.

Do not name a listener after transport technology if it is actually an application event listener—for example, `KafkaOrderPlacedListener` for an internal `@ApplicationModuleListener`. Use Kafka consumer names only for components directly consuming records from Kafka.

## 11. Consumer group and subscription names

With brokers like Kafka, a consumer group represents a set of consumers sharing load for one logical subscription. Replicas of the same application handling the same subscription typically share a group ID; two applications needing independent reads typically use different group IDs.

A clear pattern:

```text
<application-or-module>-<purpose>
```

Examples:

```text
inventory-reservation
order-search-projection
customer-notifications
```

Never append pod IDs, hostnames, or per-startup UUIDs to a group ID when replicas are meant to share load for a single subscription. If the group ID changes on every deployment, the consumer can create a new group and re-read data according to offset reset policies, increasing load or causing duplicate side effects.

If two read models must independently receive all events, assign distinct group IDs. Do not share one group ID simply because they belong to the same module.

## 12. Field and metadata naming conventions

Field names should use `lowerCamelCase` in JSON if that is the contract convention. Broker headers often use lowercase with hyphens for readability, though they should follow the chosen integration standard.

A common metadata set:

| Field/header | Meaning |
| --- | --- |
| `eventId` or CloudEvents `id` | Stable event identifier. |
| `eventType` or CloudEvents `type` | Business fact identifier. |
| `schemaVersion` | Payload schema version. |
| `occurredAt` or CloudEvents `time` | Timestamp when the fact occurred. |
| `aggregateId` / `subject` | Aggregate or entity described by the event. |
| `aggregateVersion` | Aggregate mutation version if ordering is needed. |
| `correlationId` | Links steps within the same business flow. |
| `causationId` | Event/command that directly caused the current event. |
| `traceparent` | Trace context per W3C Trace Context when used. |
| `content-type` | Payload format if transmitted via headers. |

Do not mix variants like `event_id`, `eventId`, and `EventID` for the same metadata within a single contract. When integrating CloudEvents, prefer standard CloudEvents attributes instead of creating duplicate fields with the same meaning under different names.

ID values should not encode sensitive information or mutable business semantics. `eventId` should be an opaque identifier; never use emails, phone numbers, or customer names as event IDs.

## 13. Partition key and routing key conventions

A partition key or routing key determines how events are distributed. Keys should reflect business ordering boundaries and load characteristics.

Examples:

| Event stream | Typically suitable key | Reason |
| --- | --- | --- |
| Order lifecycle | `orderId` | Keeps events for the same order in one partition. |
| Account transactions | `accountId` | Preserves update order per account. |
| Product inventory | `sku` or `warehouseId + sku` | Matches the stock scope requiring sequential updates. |

Name key metadata consistently, such as `aggregateId` or `partitionKey`, without confusing the field name with the key value. Avoid random keys if events for the same aggregate require ordering. At the same time, watch out for hot keys: an aggregate with excessive traffic can overload a single partition.

## 14. Error, retry, and dead-letter naming conventions

Error names should distinguish technical failures from business outcomes. Not every exception is an event, and not every event containing `Failed` needs retrying.

Examples:

- `PaymentDeclined`: business outcome rejecting a payment.
- `PaymentProviderUnavailable`: technical state of a dependency if published as an operational fact.
- `OrderCancellationRequested`: cancellation request, not yet confirming the order is cancelled.
- `OrderCancelled`: the order has been cancelled successfully.

Retry topic / DLT names should tie back to the source stream and clearly indicate their role:

```text
orders.events.retry
orders.events.dlt
```

Or follow existing platform conventions. Avoid naming a topic `orders.failed` if it is ambiguous whether it is a business event, an error topic, or a metric. Documentation must state retention, DLT ownership, and replay procedures.

## 15. Module, API, and documentation names

Module names should be domain nouns, usually lowercase and singular/plural per the agreed domain language: `orders`, `inventory`, `payments`, `shipping`. Do not name modules after frameworks or databases—such as `kafka-module` or `order-postgres`—when the module actually owns order business logic.

Public module APIs should use names that express use cases:

```java
public interface OrderManagement {
    UUID placeOrder(PlaceOrder command);
    void cancelOrder(CancelOrder command);
}
```

Event documentation pages should have titles describing the fact—for example, `OrderPlaced`—rather than a generic title like `Order Event`. Each page should record the owning module, producer, consumers, event type, schema version, key, delivery semantics, retry policy, and payload examples.

## 16. Names to avoid

| Unclear name | Problem | Better name |
| --- | --- | --- |
| `OrderEvent` | Does not state which fact occurred. | `OrderPlaced`, `OrderCancelled`. |
| `OrderUpdated` | Unclear which field or meaning changed. | `OrderAddressChanged`, `OrderStatusChanged`. |
| `ProcessOrder` | Sounds like a command/handler, not a fact. | `OrderPlaced` if the order was created. |
| `OrderMessage` | Does not distinguish event, command, or transport payload. | Specific fact name. |
| `KafkaOrderPlacedEvent` | Couples domain event to broker. | `OrderPlaced`; broker mapping belongs in the adapter. |
| `OrderEntityUpdated` | Leaks persistence details. | Business fact name. |
| `PaymentFailed` | Does not distinguish business decline from technical failure. | `PaymentDeclined` or a specific error name. |
| `CommonEvent` | Has no owning domain. | Event belonging to the module owning the fact. |

## 17. Managing changes to published names

Once an event type, topic, or header is used by consumers, that name becomes part of the contract. Renaming it can prevent consumers from recognizing events even if the payload is unchanged.

When a rename is necessary:

1. Identify every producer, listener, consumer group, topic, and document using the old name.
2. Distinguish internal Java renames from wire-level renames. If only refactoring classes, keep the external event type stable.
3. If the wire contract must change, support both old and new names in parallel during a transition period.
4. Define the mapping and support window for the old name.
5. Track which consumers have migrated and how many messages still use the old name.
6. Retire the old name only after compatibility, retry, and replay windows have elapsed.

Never rename a topic just to match a new Java class name. Changing a destination requires a dedicated plan for data migration, offsets, consumer groups, retry/DLT streams, and rollback.

## 18. Recommended workflow when creating a new event

Before creating an event, developers and module owners can align using this sequence:

1. Write one sentence describing the occurred fact in business language.
2. Check the glossary to reuse existing terminology.
3. Determine whether it is a command, event, or query.
4. Identify the module owning the fact and the event's package location.
5. Choose the Java type name in `UpperCamelCase`.
6. If externalized, choose a stable event type independent of Java FQCN.
7. Define the schema version and required metadata.
8. Select target/topic, partition key, and consumer group based on actual topology.
9. Name the listener after its action and incoming event.
10. Document contract, owner, consumers, retries, and sample payloads.

This workflow keeps names consistent before external consumers take a dependency on the contract.

## Naming convention checklist

- [ ] Event names describe a fact that has occurred in domain terms.
- [ ] Event names are clearly distinguished from commands, queries, and handlers.
- [ ] Java types use `UpperCamelCase`; fields follow the agreed convention.
- [ ] Events reside in the package and module owning the fact.
- [ ] Internal events are distinguished from cross-module/integration contracts.
- [ ] Wire-level event types are stable and independent of Java FQCNs.
- [ ] Schema versions follow one clear representation rule.
- [ ] Topics/destinations are distinguished from event types with documented mappings.
- [ ] Listener names describe the incoming event and the action performed.
- [ ] Consumer groups represent stable logical subscriptions.
- [ ] Headers/metadata have consistent names without duplicating the chosen standard.
- [ ] Partition keys reflect aggregate ordering boundaries.
- [ ] Error, retry, and DLT names avoid ambiguity between business facts and infrastructure.
- [ ] Published name changes include a compatibility window and migration plan.

Good naming conventions turn events into understandable, stable contracts across modules. When names accurately reflect facts, domain ownership, wire types, destinations, and listeners follow distinct yet consistent rules, a Spring Modulith application becomes easier to evolve, observe, and integrate without relying on transient implementation details.
