# Why Events Need Versioning

An event is a data contract between the publishing module and the listening consumers. As an application evolves, payloads often change: adding fields, changing data types, changing business semantics, or splitting one event into multiple specialized events. If producers and consumers are not deployed at the same time, the two sides may read and write different structures. Versioning helps identify the contract version, choose how to interpret the payload, and evolve events in a controlled manner.

In Spring Modulith, application events enable modules to communicate through explicit contracts, while `@ApplicationModuleListener` and the Event Publication Registry support post-commit delivery. When events are stored in the publication registry, externalized via a broker, retried, or replayed, old payloads can still exist after the producer code has changed. Therefore, versioning should be designed when publishing events, rather than waiting until consumers fail to deserialize them.

## 1. Why Do Events Need Versioning?

An event can outlive the code version that created it. A consumer may be deployed later than the producer; a publication may remain in the registry waiting for retry; a broker may retain messages according to its retention policy; a DLQ may be replayed days later. If the schema changes without a compatibility strategy, the following situations can easily occur:

- A new consumer cannot read old payloads because a required field or data type has changed.
- An old consumer does not understand a new field or a new enum value.
- A field keeps the same name but changes meaning, causing the consumer to still deserialize it but process the business logic incorrectly.
- Retrying an old publication after a deploy causes a deserialization error before the listener is even invoked.
- Replaying historical messages produces different results because new code interprets the payload under new assumptions.
- Two producer versions publish the same event without agreeing on format or semantics.

Versioning helps consumers know which contract a payload belongs to and choose the appropriate way to read it. It also helps development teams establish rules for compatible changes, data transformations, and deprecating old versions.

A version does not automatically make an event compatible. A `version: 2` field does not solve the problem if a consumer lacks the code to read version 2. The value of versioning lies in the schema evolution process, compatibility testing, and accompanying rollout plan.

Not every internal application event needs an explicit version field. If all modules are always built and deployed together, events exist only in memory, and there are no independent consumers, versioning every payload may introduce unnecessary overhead. Versioning becomes important when a contract is used by independently deployed consumers, payloads are persisted durably, events are externalized, or messages can be retried/replayed across multiple application versions.

## 2. Distinguishing Identifiers and Versions

A single `version` field should not be overloaded for multiple purposes. Event ID, aggregate version, and schema version represent different concepts.

| Field | Question Answered | Example |
| --- | --- | --- |
| `eventId` | Which event occurrence is this? | A unique UUID, preserved across retries/redeliveries. |
| `eventType` | Which business type does this event belong to? | `OrderConfirmed`. |
| `schemaVersion` | Which contract structure does the payload follow? | `1`, `2`. |
| `aggregateVersion` | Which state version was the source aggregate at when emitting the event? | `17`, `18`. |
| `occurredAt` | When did the event occur? | UTC timestamp. |
| `correlationId` | Which processing flow does the event belong to? | Request/workflow ID. |
| `causationId` | Which command/event caused this event? | ID of the message that triggered the event. |

`schemaVersion` changes when the structure or interpretation of the contract changes. `aggregateVersion` changes with the aggregate state and typically increments when the aggregate is updated. An aggregate can emit multiple events with the same schema version but different aggregate versions. Conversely, the schema version can increase even when the aggregate has not changed.

`eventId` must remain stable across retries and redeliveries. Do not generate a new event ID merely because a payload is transformed to a new schema during replay; if a new business event is created, assign a new ID and link `causationId` to the original event.

## 3. Placing Version in the Event Contract

An event can carry its version directly in the payload:

```java
public record OrderConfirmedV1(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        BigDecimal totalAmount,
        Instant occurredAt
) {
    public int schemaVersion() {
        return 1;
    }
}
```

Or the version can live in an envelope wrapping the payload:

```java
public record EventEnvelope<T>(
        UUID eventId,
        String eventType,
        int schemaVersion,
        long aggregateVersion,
        Instant occurredAt,
        String correlationId,
        String causationId,
        T payload
) {}
```

An envelope provides a consistent location for shared metadata, while the payload contains only data specific to the event type. With brokers, some metadata may be placed in message headers; it must be clearly agreed whether the version lives in the header or the payload, ensuring the serializer, adapter, and consumer all follow the same convention.

Avoid duplicating the version in multiple places without defining which field is authoritative. If the header says version 2 while the payload says version 1, how should the consumer handle it? The rule should be defined in the contract and backed by tests that detect mismatches.

## 4. When Should You Increment the Schema Version?

Not every code change requires incrementing the version. A version represents a contract change, not an application version or build number.

| Change | Usually Compatible? | Recommended Approach |
| --- | --- | --- |
| Adding an optional field with a sensible default | Usually compatible with old consumers if the serializer/consumer ignores unknown fields. | Can keep the version if clearly specified by the contract. |
| Adding a required field without a default | May break old consumers or old data. | Increment the version or roll out a transition phase with a default. |
| Removing a field still used by consumers | Breaking change. | Increment the version, migrate consumers, then remove the field. |
| Renaming a field | Usually breaking for consumers relying on the old name. | Add the new field, support both in parallel, then drop the old field. |
| Changing a data type | Can break deserialization and semantics. | Use a new version or an explicitly compatible representation. |
| Adding an enum value | May break consumers using strict enums. | Consumers must have an unknown-value policy or use a new version. |
| Changing business meaning while keeping structure | Semantically breaking even if deserialization succeeds. | Create a new event type/version and document the difference. |
| Renaming a Java class while keeping wire payload unchanged | May have no impact if the wire event type is independent of the class name. | Check the serializer/type mapping before renaming. |

The decision to increment a version should be based on the contract published to consumers. Do not increment the version just for adding an internal field that does not appear in the payload; likewise, do not keep the same version when business semantics have changed significantly.

## 5. Backward Compatibility and Forward Compatibility

Compatibility should be evaluated along both deployment and replay directions:

- **Backward compatibility:** a new consumer can read payloads emitted by an old producer.
- **Forward compatibility:** an old consumer can continue reading payloads emitted by a new producer, typically by ignoring unknown fields or having rules to handle new values.
- **Full compatibility:** both old consumers with new producers and new consumers with old producers work within the defined contract scope.

Example of adding an optional `deliveryNote` field:

```json
{
  "eventId": "e2d7f91d-5e5d-4b7c-8a30-45a7a12c10ef",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "payload": {
    "orderId": "7f7f2d8b-b0cc-4b22-a9bb-23d75e38f09a",
    "totalAmount": 125.00,
    "deliveryNote": null
  }
}
```

If old consumers ignore unknown fields and new consumers accept missing fields, the change can be two-way compatible. However, this depends on the serializer, schema format, and validation policy; never assume every consumer is tolerant.

For enums, consumers should have a strategy for handling unknown values. For example, a new value should not crash the entire listener if the message can be routed to an `UNSUPPORTED_VALUE` state and trigger an alert. However, an unknown value must never be silently mapped to an incorrect business state.

## 6. Structural Versioning and Semantic Versioning

A payload can keep the exact same JSON shape while changing its meaning. For example, `totalAmount` previously meant the total after discount, and was later changed to the total before discount. Consumers still read a decimal number, yet compute the wrong result.

A change in semantics must be treated as a contract change. Options include:

- creating a new event type such as `OrderConfirmedV2`;
- incrementing `schemaVersion` and clearly documenting the new interpretation;
- adding a new field whose name reflects the new meaning while keeping the old field during the transition phase;
- transforming into a canonical internal model before consumer processing.

Never change the meaning of an existing field without changing the version or announcing a migration. A good contract specifies not only data types, but also units, timezones, currencies, nullability, semantics, and business rules.

## 7. Version Naming Strategies

There are two common strategies:

| Strategy | Example | Pros | Trade-offs |
| --- | --- | --- | --- |
| Version in metadata | `eventType=OrderConfirmed`, `schemaVersion=2` | Keeps event type stable; version is explicit metadata. | Consumers must dispatch by both type and version. |
| Version in event type | `OrderConfirmedV2` | Easy to distinguish breaking contracts in code and routing. | Creates multiple types; requires lifecycle and mapping management. |

Both approaches can be combined, but conflicting versions must be avoided. For internal application events, Java records/classes can be versioned as separate types. For externalized messages, the wire event type and schema version should be independent of Java class names so package/class refactoring does not inadvertently alter the contract.

Event names should describe the business event that occurred. A version suffix is contract information; it should not replace the business name or turn an event into a command.

## 8. Consumer Dispatch by Version

Consumers need to choose how to deserialize and process events based on event type/schema version. Do not deserialize every payload into the latest class and assume old fields are always populated.

Simple dispatcher example:

```java
public OrderConfirmed toCanonical(EventEnvelope<JsonNode> envelope) {
    return switch (envelope.schemaVersion()) {
        case 1 -> v1Mapper.toCanonical(envelope.payload());
        case 2 -> v2Mapper.toCanonical(envelope.payload());
        default -> throw new UnsupportedEventVersionException(
                envelope.eventType(), envelope.schemaVersion()
        );
    };
}
```

`OrderConfirmed` here is the internal canonical model used by business handlers. Mappers convert each wire schema into the same model so business logic does not need version conditionals scattered everywhere.

When encountering an unsupported version, the consumer needs a clear decision: reject and send to DLQ/quarantine, wait for a new consumer deployment, or use a verified compatibility adapter. Never silently drop an important event or interpret a payload using the nearest version.

## 9. Upcasting and Transforming Old Events

Upcasting is the transformation of older payload versions into a newer model at read time, typically through a testable chain of conversion functions. For example, V1 stores `customerName`, whereas V2 uses `customerReference`:

```java
public OrderConfirmedV2 upcast(OrderConfirmedV1 oldEvent) {
    return new OrderConfirmedV2(
            oldEvent.eventId(),
            oldEvent.orderId(),
            customerLookup.referenceForLegacyName(oldEvent.customerName()),
            oldEvent.totalAmount(),
            oldEvent.occurredAt(),
            2
    );
}
```

This is an illustrative example; mapping a name to a customer reference is only valid if there is a uniquely deterministic data source. Never guess IDs from insufficient data.

An upcaster should have the following properties:

- Explicit input and output versions.
- Does not mutate the original message if the system needs to preserve historical evidence.
- Repeatable on the same payload, producing the same result.
- Tested against legacy data, missing fields, and edge cases.
- Clear policy when transformation is not possible, such as quarantining and requiring manual intervention.
- Can be chained as `V1 -> V2 -> V3` or mapped directly to a canonical model.

Not every application needs an event store or an upcaster framework. If the publication registry only stores short-lived delivery state, compatible serializers within the retry window may be sufficient. If a broker retains messages for a long time or the system supports historical replay, a strategy for reading old schemas becomes much more important.

## 10. Non-Simultaneous Producer and Consumer Rollouts

Producers and consumers are often deployed independently. A safe rollout must ensure consumers can read both old and new payloads during the transition period.

A typical deployment sequence:

1. **Expand the consumer first:** deploy consumers capable of reading both V1 and V2, while still processing V1 as before.
2. **Expand the contract:** add the new field or V2 schema in a compatible way without removing old fields yet.
3. **Switch the producer:** start emitting V2 or emit in parallel according to a defined migration plan.
4. **Observe:** monitor V1/V2 ratios, deserialization errors, DLQ counts, and processing outcomes.
5. **Fully switch consumers:** confirm that all required consumers are reading V2.
6. **Contract the schema:** stop emitting V1 after the retry/replay window and legacy consumers have been addressed.
7. **Remove legacy code:** delete V1 mappers/schemas only when no V1 messages remain to be read and a rollback plan is in place.

This is commonly known as expand-and-contract. During the expand phase, producers and consumers accept both old and new structures. During the contract phase, the old version is removed after verifying there are no remaining dependencies.

Do not dual-publish two event types for the same action if consumers lack clear idempotency or deduplication rules; doing so can trigger duplicate side effects. If both V1 and V2 must be emitted, define them as two representations of the same event, keep the same event ID/correlation, and ensure consumers do not process both as two independent business events.

## 11. Versioning with Spring Modulith

Spring Modulith organizes application events between modules within the same application. Event contracts should reside in an API package published for consumers; receiving modules should not depend on internal packages of the source module.

For internal events, you can use separate records per schema version or a versioned envelope. For example:

```java
public record OrderConfirmedV2(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        UUID customerReference,
        BigDecimal totalAmount,
        String currency,
        Instant occurredAt
) {}
```

If Java classes are used as internal contracts, changing package or class names can affect serializers or persistence adapters if they store type metadata. Inspect how events are serialized in your actual configuration and maintain the ability to read old publications for as long as they might still be retried.

`@ApplicationModuleListener` receives events according to the types registered with Spring. When migrating from `OrderConfirmedV1` to `OrderConfirmedV2`, you may need listeners for both types during the transition period or an adapter translating V1 into a canonical model. Do not assume a listener accepting the new class will automatically receive old records with a different structure.

The Event Publication Registry tracks publications to transactional listeners and may persist event data via a persistence adapter. The registry is not a long-term event store, yet incomplete publications can survive across deployments. Therefore, new code must be able to read old events still within the retry window or have a safe handling/quarantine procedure before removing legacy classes or serializers.

## 12. Versioning When Externalizing via a Broker

When events are externalized, the wire format becomes a contract between separate processes or organizations. Do not let Java class names, packages, or internal persistence details dictate the external schema.

A message envelope might look like:

```json
{
  "eventId": "f4c2a9f4-0d4f-47b1-8a0f-7d3f0d0a1234",
  "eventType": "OrderConfirmed",
  "schemaVersion": 2,
  "aggregateVersion": 18,
  "occurredAt": "2026-11-25T08:30:00Z",
  "correlationId": "workflow-9a2",
  "payload": {
    "orderId": "2a7a3d42-17d4-4f52-93b8-0a4a0a0f1234",
    "customerReference": "cust-ref-91",
    "totalAmount": 125.00,
    "currency": "VND"
  }
}
```

External consumers need to know which schema registry or contract repository is the source of truth, which compatibility rules are selected, how unsupported versions are handled, and how long old schemas are retained. If using Avro, Protobuf, or JSON Schema, apply the corresponding compatibility mode of the tool; do not infer compatibility merely because a new field looks optional.

With Kafka or RabbitMQ, the broker typically stores message bytes and metadata; it does not automatically transform schemas for consumers. Serializers/deserializers, schema registries, and consumer adapters are responsible for reading the right version. Spring Modulith externalization adapters should be tested against the actual wire contract.

## 13. Retention, Retry, and Replay

Old versions must be supported at least for as long as a message can re-enter the system:

- Incomplete publications in the Event Publication Registry.
- Retry queues or delayed retries.
- Broker topic retention.
- Dead-letter queues.
- Backups/exports or message archives.
- Manual replay procedures or projection rebuilds.

Before removing a V1 mapper, confirm that no V1 messages remain in any of the places above or that a tested transformation path exists. If a DLQ retains messages for 30 days, a consumer might receive V1 again 30 days later even if the producer has long been emitting only V2.

When replaying, preserve the original `eventId` and `schemaVersion` of the payload if re-emitting the same event. If converting payloads to a canonical representation, log/trace both the source version and target version; never silently alter original message history.

The Event Publication Registry should not be used as the complete historical source to replay all events. It tracks publication status; replay capability should rely on broker retention, an event store, or a purpose-built snapshot/history source.

## 14. Schema Registry and Contract Tests

With multiple producers/consumers, a schema registry or contract repository helps publish versioned schemas and verify compatibility before deployment. A workflow can include:

1. The producer proposes a new schema.
2. Tooling checks the new schema against registered versions according to the compatibility mode.
3. Consumer contract tests verify it can deserialize and interpret the payload.
4. Producer tests verify the actual payload matches the published schema.
5. CI rejects breaking changes if no migration/new version is provided.

Contract tests should verify both structure and semantics. For example, `totalAmount` needs to specify currency, scale, rounding, and whether taxes/discounts are included. A schema valid for type `number` can still be wrong in business terms if producer and consumer assume different units.

## 15. Testing Event Evolution

A versioning test suite should include:

1. New consumer reading surviving V1 payloads.
2. New consumer reading V2 payloads.
3. Old consumer handling new payloads according to the forward compatibility policy if the system commits to it.
4. Missing optional fields receiving the right defaults.
5. Unknown enum values being handled intentionally without corrupting business state.
6. Unsupported versions being quarantined/sent to DLQ and triggering alerts.
7. V1-to-canonical-model upcaster producing consistent results.
8. Same event ID across retries/replays not creating duplicate side effects.
9. V1 and V2 producers operating concurrently during rollout without causing consumers to process twice.
10. Old publications in the registry still being deserialized or handled according to a defined recovery process.
11. Serializers and externalization adapters producing wire payloads matching the right schema version.
12. Contract tests detecting semantic changes even when JSON shape is unchanged.

Store representative sample payloads for each version in test fixtures or contract test resources of the project. Fixtures should be approved data containing no real personal information or secrets.

## 16. Observing Versions in Production

Metrics and logs help detect which versions consumers are receiving and how long old versions remain in circulation.

Low-cardinality metrics to use:

- message count by `event_type` and `schema_version`;
- deserialization error count by version;
- events quarantined due to unsupported version;
- processing latency by version;
- incomplete publication count for the corresponding event type/version if the registry/API provides sufficient metadata.

Do not put `event_id`, aggregate ID, or customer ID into metric labels. These identifiers belong in controlled logs/traces for investigating a specific message.

Logs should record event type, schema version, event ID, aggregate version, consumer name, and correlation ID. When converting V1 to a canonical model, log both source version and target model version. Do not log full payloads if they contain sensitive data.

A useful dashboard shows the V1/V2 ratio over time, which consumers still receive V1, deserialization errors, and the number of V1 messages remaining in retry/DLQ. This data helps determine when it is safe to remove legacy code.

## 17. Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Using app version as event schema version | Consumers do not know which structure the payload actually follows. | Version contracts independently of releases/builds. |
| Merging schema version and aggregate version | Consumers confuse data changes with structural changes. | Use two separate fields and define them clearly. |
| Changing field meaning without incrementing version | Deserialization succeeds but logic is wrong. | Treat semantics as part of the contract. |
| Deleting a field right after the producer stops emitting it | Old consumers or replayed messages cannot read it. | Use expand-and-contract and wait out the retention/retry window. |
| Assuming consumers ignore unknown fields | Strict consumers may fail deserialization. | Run contract tests against actual serializers/consumers. |
| Not handling new enum values | Listener crashes upon encountering an unknown value. | Define an explicit unknown-value policy. |
| Generating a new event ID on retry | Inbox/idempotency fails to recognize the same event. | Preserve event ID across retries/redeliveries. |
| Using the registry as an event store | Cannot replay full history with accurate semantics. | Use a dedicated history/event store source. |
| Refactoring Java classes causing wire type changes | Consumers or old publications fail to deserialize. | Decouple wire contracts from class names and test serialization. |

## 18. Checklist Before Changing an Event Schema

- [ ] Identified whether the change is structural or semantic.
- [ ] `schemaVersion` is distinguished from `eventId` and `aggregateVersion`.
- [ ] Contract describes fields, types, nullability, units, and business meaning.
- [ ] Evaluated backward/forward compatibility with all relevant consumers.
- [ ] Rules exist for new fields, removed fields, and unknown enum values.
- [ ] Consumers can dispatch by version or upcast to a canonical model.
- [ ] Producer/consumer rollout follows expand-and-contract.
- [ ] No dual-publishing causing duplicate side effects.
- [ ] Retry, registry, broker retention, and DLQ can still handle old versions.
- [ ] Externalized wire format does not inadvertently depend on Java class/package names.
- [ ] Contract tests and payload fixtures exist for each version.
- [ ] Metrics/logs exist to track which versions are still in use before removal.

Events need versioning because data contracts persist across deployments, retries, and replays, while producers and consumers do not necessarily change at the same time. In Spring Modulith, explicit versioning helps modules keep event contracts stable when listeners and publications are processed asynchronously; with externalization, it also serves as a commitment between independent processes. By distinguishing schema version from event ID and aggregate version, applying compatibility intentionally, rolling out via expand-and-contract, and preserving the ability to read old messages throughout the retry/retention window, events can evolve without disrupting inter-module communication.
