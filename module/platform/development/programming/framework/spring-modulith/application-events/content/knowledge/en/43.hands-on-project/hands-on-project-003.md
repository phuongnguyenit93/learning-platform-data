# Defining an Event Contract

## Project Goal

In Spring Modulith, application events are how one module notifies other modules about something that has happened in the business domain. When events are used only within the same application, publishers and listeners can evolve together inside one codebase. When events are externalized to Kafka, RabbitMQ, or another system, the payload becomes an integration contract that must be designed, versioned, and kept compatible.

This hands-on project builds an **event contract** for the order placement flow. You will identify the producer, consumers, event semantics, payload, metadata, version, compatibility rules, and contract testing strategy. The result is a contract clear enough for other modules or external applications to consume without knowing the internal implementation of the Orders module.

After completing it, you will be able to:

- Distinguish between domain events, application events, and integration events.
- Define the business conditions and transaction boundary of an event.
- Design the name, payload, metadata, and version for an event contract.
- Separate internal models from externally exposed DTOs.
- Define rules for nullability, units, timestamps, identity, and ordering.
- Evaluate backward/forward compatibility and how to evolve a contract.
- Write tests for the producer, serialization, and consumer contracts.

## 1. Problem Context

The system has these main modules:

- `orders`: receives order placement requests and owns order state.
- `inventory`: manages stock and reservations.
- `payments`: manages payment transactions.
- `shipping`: manages fulfillment and delivery.

When an order is successfully created, the Orders module needs to notify interested modules. The project's first event is `OrderPlaced`.

```mermaid
flowchart LR
    C[Place order command] --> O[Orders module]
    O -->|OrderPlaced| I[Inventory module]
    O -->|OrderPlaced| A[Analytics consumer]
    I -->|InventoryReserved / InventoryRejected| O
```

Within this exercise's scope, define the contract for `OrderPlaced`. Subsequent outcome events such as `InventoryReserved` can be designed later while preserving the same ownership and versioning principles.

### Business Outcome the Event Must Express

`OrderPlaced` means: **an order has been validly created and its state change has been committed**. It does not mean that stock has been reserved, payment has succeeded, or the order has been shipped.

Defining this semantics prevents consumers from misinterpreting an order-created event as a signal that the entire workflow has completed.

## 2. Distinguishing Event Types

Related concepts have different purposes:

| Type | Role | Example |
| --- | --- | --- |
| Domain event | Describes a meaningful event within the domain model. | `OrderPlaced` inside the Orders domain. |
| Application event | Mechanism/contract used within the application to notify between components or modules. | Record published via `ApplicationEventPublisher`. |
| Integration event | Stable contract published across application boundaries or to a broker/external system. | `OrderPlacedV1` with public schema and metadata. |
| Command | Requests an owner to perform an action. | `PlaceOrder`, `ReserveInventory`. |

A domain event can be translated into an integration event, though they do not have to be the same class. Separating the two models ensures internal domain changes do not automatically alter the contract with external consumers.

In this project, the Orders module publishes an application/domain event after saving the order. An adapter or publisher boundary transforms the data to be exposed into `OrderPlacedV1`. The integration event contains only the data consumers are permitted to rely on.

## 3. Identifying Producer, Consumers, and Ownership

Before writing the schema, establish a responsibility matrix:

| Role | Component | Responsibility |
| --- | --- | --- |
| Producer owner | `orders` module | Decides when an order is considered placed and owns the contract. |
| Event contract owner | Team owning Orders | Reviews semantics, payload, versions, and deprecation. |
| Internal consumer | `inventory` module | Reads the event to start the stock reservation process. |
| External consumer | Analytics service | Updates order analytics data. |
| Transport owner | Platform/integration layer | Manages broker, routing, serializer, authentication, and delivery. |

The producer owns the meaning of the event. Consumers may request additional data, but should not reinterpret the event or force the producer to put the entire internal aggregate into the payload.

### Questions the Contract Must Answer

- What fact that happened does the event represent?
- Under what conditions does the producer emit the event?
- In which transaction phase is the event published?
- Which fields may consumers rely on?
- Which fields are required and which are optional?
- What point in time does the timestamp represent, and what timezone/format is used?
- How are money, quantities, and units represented?
- How should consumers handle duplicates and out-of-order events?
- Who approves breaking changes, and how long are old versions supported?

If these questions cannot be answered yet, the contract is not clear enough to publish.

## 4. Choosing the Event Name and Defining Semantics

Event names should describe a fact that has happened, typically in the past tense. For example:

- `OrderPlaced`: an order has been created.
- `PaymentCaptured`: a payment has been captured.
- `InventoryReserved`: inventory has been reserved.
- `ShipmentCreated`: a shipment has been created.

Avoid intent-driven names like `PlaceOrder`, `ReserveInventory`, or `CancelOrder` if the message actually requests an action. Those names belong to commands.

### Sample Contract Specification

| Attribute | Definition |
| --- | --- |
| Event name | `OrderPlaced` |
| Business meaning | An order has been validly created and the order-creation transaction has committed. |
| Producer | `orders` module. |
| Trigger | The `PlaceOrder` use case passes validation and persists the aggregate successfully. |
| Does NOT mean | Stock is reserved, payment succeeded, or delivery completed. |
| Cardinality | One event per transition of an order to the `PLACED` state. |
| Primary consumer | `inventory`; additional consumers may subscribe independently. |

### Publishing Conditions

The event is emitted only after the use case produces a valid business transition. Do not publish `OrderPlaced` when validation fails, the order exists only in memory, or the transaction rolls back.

If the producer uses a transaction, the event can be published inside the transaction so Spring Modulith records the publication and listeners run according to their configured phase. For post-commit module listeners or externalization, explicitly document the actual semantics and test both rollback and commit paths.

## 5. Designing the Payload

The payload must be sufficient for consumers to fulfill their responsibilities while avoiding leaking the entire aggregate or unnecessary data.

An initial version can use the following fields:

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `eventId` | UUID | Yes | Unique identifier of the event, used for tracing and idempotency. |
| `orderId` | UUID | Yes | Order identifier. |
| `aggregateVersion` | integer | Yes | Order state version at the time of emission. |
| `occurredAt` | timestamp | Yes | Business timestamp when the order transitioned to `PLACED`. |
| `customerId` | UUID | Yes if consumers are authorized to need it | Customer reference, without personal profile details. |
| `currency` | string | Yes | Currency code of the total amount. |
| `totalAmountMinor` | integer/int64 | Yes | Total amount in the currency's minor units. |
| `items` | array | Yes | Minimal line items required by consumers. |
| `correlationId` | string/UUID | Yes per tracing policy | Links the event to the workflow started by the order request. |
| `causationId` | string/UUID | No on root events | The event/command that directly caused this event, if any. |

`totalAmountMinor` avoids floating-point numbers for money. The contract must clearly define the minor-unit rules for each currency and value bounds. When using 64-bit integers, both schema and clients must support the same value range.

### Illustrative Java Payload

```java
public record OrderLineV1(
        String sku,
        int quantity,
        long unitPriceMinor) {}

public record OrderPlacedV1(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        Instant occurredAt,
        UUID customerId,
        String currency,
        long totalAmountMinor,
        List<OrderLineV1> items,
        String correlationId,
        String causationId) {}
```

This is an integration DTO, not an entity or aggregate. You can change internal domain structures while keeping the V1 DTO stable through a mapper.

### Field Rules

For every field, the contract documentation should specify:

- Whether it is required or optional; if optional, how consumers behave when it is absent.
- Whether `null` is accepted or only omitting the field is allowed.
- Exact format, such as standard UUID representation and ISO-8601 UTC timestamps.
- Units, precision, range, and rounding rules where applicable.
- Whether the field can change after emission or represents an immutable snapshot.
- Data classification and which consumers are authorized to receive it.

Do not treat `null`, an empty string, and an omitted field as three synonymous representations. Pick one convention and keep it consistent across versions.

## 6. Metadata and Envelope

Metadata supports routing, tracing, and versioning without mixing business data with transport details.

An illustrative JSON envelope:

```json
{
  "eventType": "com.example.orders.order-placed",
  "schemaVersion": 1,
  "eventId": "5f7f8c1e-0d91-4c16-9ad2-48d0e7e17c51",
  "occurredAt": "2026-11-25T08:30:00Z",
  "producer": "orders",
  "correlationId": "a9e26c7b-0c0f-4e8e-bf70-90aeb8db57a1",
  "causationId": null,
  "payload": {
    "orderId": "b1b6f69b-72fd-4a14-9d7e-1d40e7a6f33a",
    "aggregateVersion": 1,
    "customerId": "9fce90b2-0c10-42d0-a5a9-6b91ef55cba1",
    "currency": "VND",
    "totalAmountMinor": 125000,
    "items": [
      { "sku": "SKU-100", "quantity": 2, "unitPriceMinor": 62500 }
    ]
  }
}
```

This is a custom illustrative format, not the default envelope of Spring Modulith or Kafka. If broker headers are used to carry event type/version/correlation, document clearly which fields live in headers and which live in the payload. Do not duplicate metadata across multiple places without precedence rules.

### Distinguishing Timestamps

- `occurredAt`: when the business event actually happened.
- `publishedAt`: when the producer/adapter sent the message to the transport, if measuring delivery delay is needed.
- `receivedAt`: when the consumer received the message, typically recorded by the consumer.

Do not use publish time in place of business time if consumers need to order or analyze when events occurred.

## 7. Defining Versions and Compatibility Rules

A contract needs an explicit version starting from V1. Versioning can be represented in the event type, envelope, schema registry subject, or topic; the organization must pick one canonical source of truth.

Example:

```text
eventType: com.example.orders.order-placed
schemaVersion: 1
```

### Typically Compatible Changes

- Adding an optional field with a defined default or missing-field behavior.
- Adding metadata that older consumers can ignore.
- Extending an enum if consumers have a branch handling unknown values.
- Adding a new event type without changing the meaning of existing events.

### Typically Breaking Changes

- Removing or renaming a field that consumers use.
- Changing a field to an incompatible data type.
- Changing the unit or business meaning of a field.
- Changing `occurredAt` from business time to publish time.
- Changing an event from a full snapshot to a delta without versioning.
- Changing routing/topics such that older consumers no longer receive messages.

"Adding a field" is only compatible if serializers/deserializers and consumers genuinely tolerate unknown fields. Schemas with `additionalProperties: false` or strict clients may reject the new payload.

### Versioning Policy

| Change | Approach |
| --- | --- |
| Compatible change | Keep the version if policy permits and update the schema per rules. |
| Breaking change | Create V2 or a new contract; establish a dual-read/migration plan. |
| Retiring V1 | Announce deprecation, measure remaining V1 consumers, and wait out the replay window. |
| Historical replay | Keep parsers/upcasters for every version still within retention or archive. |

Do not delete V1 immediately when the producer stops emitting it. Consumers may still need to re-read old messages after an incident or during a backfill.

## 8. Defining Delivery and Ordering

The contract should state the delivery assumptions consumers must follow:

- Can messages be delivered more than once?
- Should consumers deduplicate by `eventId` or by a specific business key?
- At what scope is ordering guaranteed: entire topic, partition, or aggregate?
- Can events arrive late or out of order?
- How should consumers handle version gaps?
- How are retries, dead-lettering, and replay handled?

Do not make generic "exactly once" claims if only broker-level guarantees exist. Database side effects or external HTTP calls can still be duplicated during crash windows.

Example policy for `OrderPlacedV1`:

| Property | Rule |
| --- | --- |
| Delivery | Consumers must tolerate at-least-once delivery. |
| Idempotency | Use `eventId` to deduplicate; business operations have appropriate unique constraints. |
| Ordering | Events for the same `orderId` are keyed by aggregate ID if the transport supports partitioning. |
| Version | `aggregateVersion` increases monotonically with aggregate changes. |
| Out-of-order | Consumers check version; do not apply deltas when a gap exists. |
| Retry | Transient failures are retried per policy; permanent failures go to quarantine/DLQ. |

This is an illustrative policy. The system must document the exact behavior of the deployed broker/adapter.

## 9. Separating the Domain Model and Integration Contract

Do not directly expose entities or aggregates because they often contain data and relationships suited only to persistence/domain logic. Instead, map them to an integration DTO with a stable structure.

```java
public record OrderPlaced(
        UUID orderId,
        UUID customerId,
        long version,
        Instant placedAt,
        Money total,
        List<OrderItem> items) {}

public final class OrderIntegrationMapper {

    public OrderPlacedV1 toV1(OrderPlaced event, UUID eventId, String correlationId) {
        return new OrderPlacedV1(
                eventId,
                event.orderId(),
                event.version(),
                event.placedAt(),
                event.customerId(),
                event.total().currencyCode(),
                event.total().minorUnits(),
                event.items().stream()
                        .map(item -> new OrderLineV1(
                                item.sku(), item.quantity(), item.unitPrice().minorUnits()))
                        .toList(),
                correlationId,
                null);
    }
}
```

This illustrative example must be adapted to actual domain types. The mapper is where field, unit, and format conversions belong; if information needed for accurate conversion is missing, the mapper should fail or require a new contract rather than inventing arbitrary default values.

### Externalizing Events in Spring Modulith

Spring Modulith supports marking events to be externalized, for example:

```java
@Externalized("orders")
public record OrderPlacedV1(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        Instant occurredAt,
        String currency,
        long totalAmountMinor) {}
```

`@Externalized` expresses the intent to publish the event to an integration transport according to configuration. The actual destination, serializer, headers, authentication, and routing must be configured and tested in the integration layer. The annotation does not replace contract documentation.

If the internal application event differs from the integration DTO, use a publisher/adapter to convert after establishing the transaction boundary. Keep the external contract stable even when internal domain events evolve.

## 10. Organizing Contract Documentation

An event contract should have standardized documentation, versioned alongside source control or a schema registry.

Suggested structure:

```text
contracts/
  orders/
    order-placed/
      v1/
        schema.json
        contract.md
      examples/
        order-placed-v1.json
```

Contract documentation should include:

1. Event name, version, and owner.
2. Business meaning and emission conditions.
3. Producer, known consumers, and usage scope.
4. Payload schema with field descriptions.
5. Metadata, timestamps, identity, and correlation.
6. Delivery, idempotency, ordering, retry, and replay assumptions.
7. Data classification, retention, and security constraints.
8. Compatibility policy, deprecation, and migration history.
9. Valid payload examples and invalid cases.
10. Links to tests proving the contract.

Do not let the README, Java records, JSON Schema, and catalog describe conflicting semantics. Choose one canonical source for the schema and link to it from the rest of the documentation.

## 11. Testing the Event Contract

Contract tests need to cover both producer and consumer. The goal is to catch unintended payload changes before deployment.

### Producer Tests

Verify:

- Valid use cases emit the expected event type/version.
- Payload includes all required fields with accurate semantics.
- Events are emitted only when the transaction commits per policy.
- Transaction rollback never causes consumers to receive an event for a business action that did not happen.
- The mapper does not leak entity fields or unauthorized sensitive data into the contract.

### Serialization Tests

Serialize the DTO into wire format and deserialize it back using the serializer/deserializer used by consumers. Verify that UUIDs, timestamps, enums, monetary values, nullability, and optional fields remain intact.

Example JSON round-trip test (mapper API depends on the library used):

```java
@Test
void serializesOrderPlacedContract() throws Exception {
    OrderPlacedV1 event = sampleOrderPlacedV1();

    String json = objectMapper.writeValueAsString(event);
    OrderPlacedV1 restored = objectMapper.readValue(json, OrderPlacedV1.class);

    assertThat(restored).isEqualTo(event);
}
```

A round-trip test only checks the same model. To prove compatibility, test against previously published payload fixtures and the consumer versions you must support.

### Consumer Contract Tests

Test the consumer with realistic V1 payloads, verifying:

- Deserialization succeeds.
- Required fields are validated.
- Unknown optional fields are handled per policy.
- Older events are upcast/mapped properly if needed.
- Duplicates and out-of-order events do not produce incorrect side effects.
- Invalid events go to the defined failure route.

### Compatibility Tests

If using a Schema Registry, run compatibility checks under the mode chosen by your organization. Even when the registry reports compatible, semantic tests for units, timezones, enums, and business meaning are still necessary.

## 12. Project Implementation Steps

Follow this sequence:

### Step 1 — Choose the Business Event

Pick `OrderPlaced` and write a single sentence describing the event that occurred. Clarify that the event does not represent successful stock reservation, payment, or shipping.

### Step 2 — Identify Owner and Consumers

Record the Orders module as the producer owner. List Inventory and analytics as intended consumers; mark which consumers are verified in implementation/tests.

### Step 3 — Define Trigger and Transaction

Describe the `PlaceOrder` use case, validation, persistence, and when the event is published. Define behavior when the transaction rolls back.

### Step 4 — Design the V1 Payload

Define event ID, order ID, aggregate version, occurredAt, currency, total amount, and items. For each field, document type, required/optional, nullability, format, unit, and sensitivity.

### Step 5 — Design Envelope/Metadata

Decide where to place event type, schema version, producer, correlation ID, and causation ID. Establish a canonical version source and avoid conflicts between headers and payload.

### Step 6 — Define Delivery Assumptions

Document delivery semantics, idempotency key, ordering scope, retries, DLQ, and replay. Do not promise exactly-once unless proven end-to-end.

### Step 7 — Separate the Integration DTO

Create a mapper from the domain/application event to `OrderPlacedV1`. Do not expose entities or aggregates directly.

### Step 8 — Write Contract Fixtures

Store at least one valid payload and several edge-case payloads: missing optional fields, unknown enum values, large monetary amounts, UTC timestamps, and invalid payloads.

### Step 9 — Write Tests

Test producer triggers, commit/rollback, serialization, consumer compatibility, and idempotency. Add broker integration tests when transport behavior needs verification.

### Step 10 — Review and Publish

Review with the producer owner, consumer owners, and platform owner. Finalize version, schema reference, deprecation policy, and change notification process before consumers adopt it.

## 13. Acceptance Checklist

An event contract is ready for review when it meets these items:

- [ ] Event name describes a fact that has occurred.
- [ ] Business meaning and emission conditions are unambiguous.
- [ ] Producer owner and known consumers are documented.
- [ ] Transaction boundary and publish phase are described.
- [ ] Payload does not expose entities or unnecessary data.
- [ ] Every field has type, required/optional, nullability, and semantics.
- [ ] Money, timestamps, timezones, and units have clear rules.
- [ ] Event ID, aggregate version, and correlation metadata are defined.
- [ ] Event type/schema version has a canonical source.
- [ ] Delivery, idempotency, ordering, retry, and replay assumptions are documented.
- [ ] Data classification and security requirements are specified.
- [ ] Payload fixtures and serialization/consumer tests exist.
- [ ] Compatibility/deprecation policy exists for future changes.
- [ ] Producer, consumer, and platform owners have reviewed the contract.

## 14. Mistakes to Avoid

| Mistake | Risk | Remedy |
| --- | --- | --- |
| Using command names for events | Consumers cannot tell if an action happened or is merely requested. | Use past-tense names and describe facts. |
| Exposing entities/aggregates | The contract changes whenever persistence/domain implementation changes. | Use integration DTOs and mappers. |
| Fields without units | Consumers miscalculate money, duration, or quantities. | Specify unit, currency, timezone, and precision. |
| Missing event ID | Hard to deduplicate and trace. | Assign a stable identity to every event. |
| Missing aggregate version | Hard to detect stale events or gaps. | Add sequence/version when ordering matters. |
| Claiming generic "exactly once" | Hides duplicates in crash windows and non-broker side effects. | Document actual delivery semantics and idempotency. |
| Changing semantics without bumping version | Consumers deserialize successfully yet process data wrongly. | Evaluate breaking changes and version accordingly. |
| No consumer inventory | Systems relying on the contract get overlooked. | Record owners and verified consumers. |
| Multiple documents as canonical sources | Schema and descriptions drift apart. | Pick one canonical schema and link from the catalog. |

## 15. Deliverables

After completing the project, the development team should have:

1. A business description for `OrderPlaced`.
2. A producer/consumer and ownership table.
3. Event contract V1 with payload schema and metadata.
4. At least one valid sample JSON payload.
5. Transaction, delivery, idempotency, and ordering rules.
6. A compatibility/versioning/deprecation policy.
7. A mapper from domain/application event to integration DTO.
8. Producer, serialization, and consumer contract tests.
9. Review/approval documentation and a link to the contract source of truth.

An event contract is an agreement between producer and consumer about the meaning, data, and handling of an event. When a contract accurately describes a business fact, has clear ownership, a minimal payload, explicit metadata/versioning, and compatibility tests, Spring Modulith modules can evolve independently while communicating reliably through application events.
