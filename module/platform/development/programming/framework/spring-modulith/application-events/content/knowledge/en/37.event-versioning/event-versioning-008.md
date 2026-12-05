# Breaking Changes

## Objectives

Application events are the communication contract between publishers and listeners. When a module changes an event's structure or meaning, listeners running an older version may fail to read new payloads or misinterpret the data. This situation is especially critical when events are externalized to Kafka/RabbitMQ, persisted for replay, or consumed independently by multiple applications.

A **breaking change** is a change that prevents at least one previously valid consumer from continuing to process events properly under the old contract. Errors can surface immediately during deserialization, during validation, or later when business logic interprets a value under a new meaning.

After this lesson, you will be able to:

- Identify breaking changes in event structure and semantics.
- Assess impact based on consumers, running versions, and replay requirements.
- Choose an appropriate strategy for versioning event types, schemas, or topics.
- Roll out changes using an expand-migrate-contract strategy.
- Use adapters/upcasters to convert legacy events into the new internal model.
- Test compatibility, dual-read/dual-publish, and deprecation plans for old versions.

## 1. When Does a Change Become a Breaking Change?

A change is breaking when an old consumer can no longer read it or preserve the right business meaning. Not every structural change breaks compatibility; conversely, a change that leaves the schema identical can still break consumers.

### Structural Changes That Often Break Compatibility

| Change | Why It Can Break Consumers |
| --- | --- |
| Removing a field used by consumers | Consumers no longer receive required data. |
| Renaming a field | Consumers looking up the old name find no value. |
| Incompatible data type change | Deserializers or processing code cannot coerce types. |
| Adding a required field without a suitable default | Consumers reading old payloads cannot build a valid object. |
| Changing nested structure | Old field paths and mappings no longer match. |
| Removing/changing enum values | Consumers may fail on new values or no longer recognize old values. |
| Changing timestamp format, currency unit, or precision | Consumers may deserialize cleanly yet miscalculate. |
| Changing event type/topic/routing key | Consumers subscribed to the old address stop receiving new events. |

### Semantic Changes Can Also Be Breaking

For example, `totalAmount` was previously expressed in VND, whereas the new version uses minor units; both can still be `long`, yet consumers will misinterpret it if unaware of the change. Similarly:

- `occurredAt` changes from business occurrence time to message publish time.
- `OrderCancelled` previously meant the order was fully cancelled, and now means only a cancellation request was received.
- Field `customerId` was previously an internal ID and now becomes a partner system ID.
- A full snapshot event is changed to a delta containing only changed fields.
- An event emitted post-commit is changed to one emitted before the transaction completes.

A Schema Registry can accept certain data type changes without knowing the business meaning of fields. Therefore, contract reviews must inspect both structure and semantics.

### Changes That Can Be Compatible

Some changes are often compatible if consumers are designed appropriately:

- Adding an optional field with an explicit default.
- Adding non-required metadata that old consumers can ignore.
- Adding a new event type without altering the old event type.
- Extending an enum when consumers have an unknown-value handling strategy.

However, "adding a field" is not automatically safe. Consumers using JSON Schema with `additionalProperties: false`, strict deserialization settings, or enum switches without a fallback branch can still fail. Verify the actual behavior of serializers, deserializers, and consumers.

## 2. Distinguishing Internal Contracts from Integration Contracts

In Spring Modulith, internal application events let modules communicate across module boundaries. When an event is sent to a broker or external system, it becomes an integration contract with a longer lifecycle and more independent consumers.

Distinguish:

| Contract Type | Scope | How to Manage Changes |
| --- | --- | --- |
| Internal domain/application event | Modules within the same application | Can evolve with the application, but must check all listeners and module boundaries. |
| Integration event | Other applications, brokers, or partners | Explicitly versioned with compatibility policies, deprecation, and support windows. |
| Persistence/event-store representation | Persisted event history | Must preserve ability to read/replay old data or provide migration/upcasting. |

Never use entities, aggregates, or internal classes directly as a long-term integration contract. A domain model change should not force every external consumer to upgrade simultaneously.

For example, the Orders module can emit an internal `OrderPlaced`, and an integration adapter maps it to an `OrderPlacedV1` DTO with its own schema. When the domain model changes, the mapper is responsible for keeping the V1 contract stable or introducing V2 according to plan.

## 3. Impact Assessment Before Making Changes

Before modifying an event contract, know who consumes the event and how long old data persists.

### Build a Consumer Inventory

For each event type, record:

- Publisher and owning module.
- Internal listeners and dependent modules.
- Topics/queues, consumer groups, and external services.
- Deployed consumer versions and deployment timelines.
- Whether consumers read historical events, replays, or backfills.
- SLAs, deadlines, and side effects if an event is missed or misinterpreted.

Do not look only for currently active consumers. A batch job, data warehouse, report, or partner may re-read old data weeks later. Consumers missing from catalogs can still depend on the contract.

### Define Compatibility Scope

Ask these questions:

1. Can new consumers read old events?
2. Can old consumers read new events?
3. Are old events still sitting in broker retention, archives, or an event store?
4. Is there a need to replay full history with new code?
5. Can consumers be deployed before producers?
6. Can V1 and V2 run side by side for a transition period?
7. Could side effects duplicate if two versions are published?

The answers dictate your versioning strategy. Without a consumer inventory or knowledge of event retention durations, treat compatibility scope as unknown and do not retire old contracts prematurely.

## 4. Versioning Strategies

No single versioning approach fits every event. Choose a stable convention and apply it consistently.

### Version in the Event Type

For example:

```text
com.example.orders.order-placed.v1
com.example.orders.order-placed.v2
```

The advantage is that consumers can subscribe or route explicitly by contract version. The drawback is managing multiple event types and parallel mappings during migration.

### Version in the Payload/Envelope

For example:

```json
{
  "eventType": "order-placed",
  "schemaVersion": 2,
  "eventId": "a6f5a62e-63f5-45e9-99e9-c98c1d0bb212",
  "payload": {
    "orderId": "ORD-1001",
    "totalAmountMinor": 125000,
    "currency": "VND"
  }
}
```

Consumers read `schemaVersion` to pick the appropriate DTO/mapper. Ensure the version is always present with a clear fallback rule; do not guess the version from whether a particular field happens to exist.

### Version in a Schema Registry

With Avro, Protobuf, or JSON Schema, a registry usually manages versions per subject. Schema IDs/versions help deserializers locate the exact schema. However, a schema version in the registry does not replace the event type or contract semantic version. Two schema versions can share the same event name while carrying different meanings.

### Version in the Topic

For example, `orders.events.v1` and `orders.events.v2`. Versioned topics establish clear boundaries at the broker, making separate consumer configuration and parallel rollouts straightforward. In return, you must manage extra topics, ACLs, monitoring, retention, and data migration.

Do not create a new versioned topic for every minor change. Topic versioning fits when you need stream isolation, distinct retention, or access controls; schema versioning/field evolution is usually sufficient for compatible changes.

### Choose a Single Authoritative Version Source

If event type, header, payload, and topic all carry versions, define which field is authoritative and how consistency is validated. Avoid situations where a header says V2 while the payload declares V1. One simple, documented, validated rule is far better than multiple out-of-sync version markers.

## 5. Expand-Migrate-Contract Strategy

For breaking changes, the safest path is usually expanding the system so both versions operate concurrently, migrating consumers/producers, and then removing the old version.

### Phase 1 — Expand

- Design the V2 contract and verify compatibility.
- Upgrade consumers to read both V1 and V2.
- Keep publishers emitting V1 while new consumers roll out.
- Add metrics showing which consumers still process V1.

### Phase 2 — Migrate

- Deploy V2 consumers or adapters providing dual support.
- Verify all required consumers can read V2.
- Switch publishers to emit V2, or dual-publish for a controlled window.
- Monitor deserialization errors, DLQs, lag, and business outcomes.

### Phase 3 — Contract

- Stop emitting V1 once no consumers still need it.
- Keep V1 readability for the required replay/retention duration.
- Remove V1 handlers, schemas, and topics only after support windows expire and consumer owners confirm.
- Record the deprecation decision and evidence that consumers have migrated.

```mermaid
flowchart TD
    A[Contract V1 active] --> B[Expand: consumers read V1 + V2]
    B --> C[Deploy compatible consumers]
    C --> D[Migrate: producer emits V2]
    D --> E[Monitor consumers and replays]
    E --> F{Any consumer still needs V1?}
    F -->|Yes| E
    F -->|No| G[Contract: stop V1 and clean up after retention]
```

Do not reverse the deployment order if a new producer could send payloads old consumers cannot read. For changes risking breaking live consumers, prioritize deploying read capability first, then change write capability.

## 6. Example of a Breaking Field Change

Suppose V1 has `totalAmount` as an integer in whole units (VND):

```json
{
  "eventType": "order-placed",
  "schemaVersion": 1,
  "payload": {
    "orderId": "ORD-1001",
    "totalAmount": 125000
  }
}
```

V2 needs to explicitly express both the amount and currency:

```json
{
  "eventType": "order-placed",
  "schemaVersion": 2,
  "payload": {
    "orderId": "ORD-1001",
    "totalAmountMinor": 125000,
    "currency": "VND"
  }
}
```

Renaming `totalAmount` to `totalAmountMinor` and adding `currency` is a breaking change for V1 consumers if they were not prepared beforehand. Never rename fields and assume old consumers will figure it out.

### Consumer Supporting Both Versions

An adapter can convert V1 and V2 into a unified internal command:

```java
sealed interface OrderPlacedPayload
        permits OrderPlacedV1, OrderPlacedV2 {}

record OrderPlacedV1(String orderId, long totalAmount) implements OrderPlacedPayload {}

record OrderPlacedV2(
        String orderId,
        long totalAmountMinor,
        String currency) implements OrderPlacedPayload {}

record PlaceOrderReadModel(
        String orderId,
        long amountMinor,
        String currency) {}
```

Mapper:

```java
PlaceOrderReadModel toReadModel(OrderPlacedPayload payload) {
    return switch (payload) {
        case OrderPlacedV1 v1 -> new PlaceOrderReadModel(
                v1.orderId(), v1.totalAmount(), "VND");
        case OrderPlacedV2 v2 -> new PlaceOrderReadModel(
                v2.orderId(), v2.totalAmountMinor(), v2.currency());
    };
}
```

This example assumes V1 always used VND; without that guarantee, never hardcode `"VND"`. An adapter should convert only when V1 semantics are verified by contract/documentation. After conversion, projection logic processes a single canonical internal model.

## 7. Upcasting and Translation Layers

When a system persists historical events or must replay old messages, modifying old data in place is not always possible. An upcaster converts older representations into newer representations before current logic processes them.

Example:

- V1 has `totalAmount` with documented semantics of VND.
- V2 has `totalAmountMinor` and `currency`.
- The V1 upcaster produces an internal representation equivalent to V2 with currency derived from the V1 contract.

An upcaster must:

- Have explicit input and output versions.
- Perform deterministic conversions, yielding the same result on repeated runs for the same input.
- Cause no business side effects while solely converting schemas.
- Report an error when required data is missing; never fabricate defaults.
- Be tested against sample payloads for every supported version.

### Upcasters Do Not Replace Business Migrations

An upcaster converts data structures so consumers can read them. It should not trigger actions like charging payments, sending notifications, or mutating order states. If historical data is genuinely wrong, use a correction event or an audited migration workflow.

### Translation Layer / Anti-Corruption Layer

For partner events, an adapter can map multiple external versions into a stable application command. This isolates external contract churn from leaking into business modules.

```text
Partner Event V1 ─┐
                  ├─> Version adapter ─> Internal command
Partner Event V2 ─┘
```

Similarly, a publisher can map internal domain/application events to V1 or V2 integration events. Avoid polluting domain models with broker-specific annotations or version fields when an adapter can handle them.

## 8. Dual-Read and Dual-Publish

### Dual-Read

Consumers accept both V1 and V2 during the migration window and map them into a shared internal model. This is useful when producers and consumers cannot deploy simultaneously.

Risks to control:

- Both mappers must produce identical meaning for the same business event.
- Both versions must share consistent idempotency identities.
- Never process the same event twice if the publisher emits both V1 and V2.
- Add metrics distinguishing event counts by version and errors per mapper.

### Dual-Publish

Publishers emit both V1 and V2 so consumers can migrate gradually. This helps when multiple consumers cannot upgrade together, though it produces two messages for a single business change.

If using dual-publish:

- Share a common `eventId`/business event identity or attach a `causationId` linking both representations.
- Consumers must deduplicate by business event, not solely by message ID if the two copies have distinct IDs.
- Set a deadline to stop dual-publishing along with metrics proving V1 consumers have drained.
- Define publish ordering and failure behavior if one version succeeds while the other fails.
- Prevent both versions from triggering the same side effect in the same consumer.

Dual-publish is not the default choice. If you can deploy dual-read consumers first and switch the publisher once, the workflow is usually simpler.

## 9. Breaking Changes with Kafka and Schema Registry

When events flow through Kafka, breaking changes can impact schema subjects, topics, consumer groups, and historical messages.

### Schema Compatibility

A Schema Registry can enforce modes such as BACKWARD, FORWARD, FULL, and TRANSITIVE variants. Exact modes depend on the format and registry implementation. Choose compatibility direction based on deployment order:

- New consumer reading old data: requires backward compatibility.
- Old consumer reading new data: requires forward compatibility.
- Both directions needed: consider full compatibility.
- Compatibility across entire subject history needed: use the appropriate transitive mode.

The registry checks only the schema rules it understands. It does not verify business meaning, topic routing, idempotency, or side effects. Contract tests remain essential.

### V1 and V2 Topics

If using separate topics, such as `orders.events.v1` and `orders.events.v2`, prepare:

- ACLs/permissions for producers and consumers.
- Partition counts, retention, replication, and cleanup policies.
- Separate consumer groups and lag dashboards.
- Backfill/replay procedures and retirement timeline for the old topic.
- Correlation/event ID mapping between the two streams.

If keeping the same topic while changing schemas, consumers must read the exact schema ID/version and handle old/new payloads per serializer contracts. Do not change the subject naming strategy midstream without assessing impact on compatibility history.

## 10. Breaking Changes in Spring Modulith

Spring Modulith helps modules communicate via application events and can externalize events to brokers. When changing a contract, identify which boundaries are affected:

1. Internal events with listeners in the same application.
2. Events consumed by listeners in other modules.
3. Events externalized via integration adapters.
4. Events persisted in publications/outbox/event stores or brokers for replay.

### Keeping Internal Application Events Stable

If a change only serves an external integration contract, create a separate external DTO and map from the application event. When V2 is needed, the adapter can emit integration event V2 without forcing changes on every internal listener.

### Handling Legacy Listeners

If changing an internal application event, locate all listeners across modules and update them under the same migration plan. `ApplicationModules.verify()` can check dependency rules, yet it does not automatically detect semantic incompatibilities in event payloads. Run appropriate compile checks, module tests, and contract tests.

### Event Publication Registry and Event History

The Event Publication Registry tracks publication delivery status to listeners; it is not by default an archive of all completed event history. If an incomplete publication is resubmitted after deploying V2, listeners must still handle legacy payload versions or have matching upcasters.

If full historical event replay is required, maintain a proper event storage source such as broker retention, an archive, or an event store. Determine V1 support duration based on retention and replay requirements, not merely when producers stop emitting V1.

## 11. Deprecation and Retiring Old Versions

Deprecation is the phase of announcing and discouraging usage of an old version before removing it. A clear policy should state:

- The deprecated version and replacement version.
- Deprecation start date and planned end-of-support date.
- Required actions for consumer owners.
- How remaining V1 consumer usage is measured.
- Retention window for keeping old schemas/topics/payloads for replay.
- Process for requesting extensions or handling consumers unable to upgrade.

Do not delete V1 merely because new traffic has dropped to zero. A consumer may still need to replay historical data after an incident or during a backfill. Before contracting, check both live traffic and retention/replay windows.

## 12. Testing Breaking Changes

A breaking change requires testing both technical compatibility and business outcomes.

| Test Type | What to Verify |
| --- | --- |
| Schema compatibility test | New schema complies with registry policy or is intentionally marked breaking. |
| Historical payload test | New consumers read all supported V1 payloads. |
| Consumer contract test | V1/V2 consumers interpret fields, units, enums, and semantics accurately. |
| Upcaster test | Old payloads convert to the new model accurately with no side effects. |
| Dual-read test | The same business event in V1/V2 produces equivalent internal results. |
| Dual-publish test | Two representations do not trigger duplicate side effects. |
| Rollout test | New consumers run ahead of new producers with no unreadable-message gap. |
| Replay test | Old events process after the new deploy while preserving idempotency. |
| Deprecation test/monitor | Metrics detect active V1 consumers and confirm removal criteria. |

### Upcaster Test Example

```java
@Test
void convertsVersionOneAmountUsingDocumentedCurrency() {
    OrderPlacedV1 oldEvent = new OrderPlacedV1("ORD-1001", 125000L);

    PlaceOrderReadModel result = mapper.toReadModel(oldEvent);

    assertThat(result.orderId()).isEqualTo("ORD-1001");
    assertThat(result.amountMinor()).isEqualTo(125000L);
    assertThat(result.currency()).isEqualTo("VND");
}
```

This test is valid only if the V1 contract explicitly specifies VND as the currency unit. If V1 permitted multiple currencies or left the unit undefined, the mapper must not hardcode VND; fetch it from an authoritative source or reject conversion.

### Testing Historical Events and Ordering

Test fixtures should store representative payloads for every released version. Run new consumers against all supported fixtures, including minimal events, events with optional fields, legacy enums, and boundary data. For events carrying an aggregate version, verify replay does not overwrite newer state or apply deltas out of order.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Changing fields/types and deploying producers first | Old consumers cannot read new messages. | Deploy compatible consumers first. |
| Checking schema only, ignoring semantics | Deserialization succeeds yet data is miscalculated. | Review units, timezones, meaning, and business behavior. |
| Using domain classes as integration contracts | Internal changes force external consumers to upgrade. | Separate integration DTOs and mappers. |
| Dual-publishing without shared identity | One business event triggers side effects twice. | Share event identity/causation and deduplicate. |
| Deleting V1 right after stopping publication | Historical data or old publications cannot be replayed. | Wait until retention and replay windows expire. |
| Upcasters modifying business data | Breaks auditability and risks invalid state. | Transform schemas only; use dedicated correction events/workflows. |
| Missing consumer inventory | Overlooking batch jobs, reports, or partners still reading V1. | Catalog consumers and owners before migration. |
| Inconsistent version markers across locations | Consumers pick the wrong mapper. | Pick one authoritative version source and validate other markers. |

## 14. Adoption Workflow

When executing a breaking change for application events:

1. Identify structural and semantic changes; document why the old contract no longer suffices.
2. List publishers, listeners, external consumers, topics/subjects, and historical data needing replay.
3. Choose a versioning strategy: event type, envelope/schema, or topic; establish the authoritative version source.
4. Design V2 and test compatibility against actual consumer/producer deployment order.
5. Build mappers/upcasters from V1 to the new internal model if history must be preserved.
6. Deploy consumers reading V1 and V2 before producers emit V2.
7. Dual-publish only when necessary, with event identity, deduplication, and a clear end date.
8. Monitor traffic/version splits, deserialization errors, DLQs, consumer lag, and business results.
9. Retain V1 throughout retention/replay windows; remove only after consumer owners confirm migration.
10. Archive contract fixtures, migration decisions, deprecation notices, and audit logs for future changes.

Breaking changes must be executed as a controlled transition across producer and consumer versions. With a consumer inventory, explicit versioning, conversion adapters, expand-migrate-contract rollouts, and appropriate historical support windows, Spring Modulith modules can evolve event contracts without disrupting downstream systems consuming events.
