# Backward Compatibility

*Evolving event contracts without breaking producers, consumers, and historical data*

In a Spring Modulith system, an application event can be handled by multiple internal listeners or externalized to a broker for independent processes to consume. Producers and consumers are frequently deployed at different times; messages stored in a broker or event store can also be re-read days later. Therefore, changes to event structure must account for running consumers, older producer versions, and historical messages.

**Backward compatibility** is the ability of a newer consumer version to continue reading and understanding messages produced under an older contract. In distributed deployments, you must also verify the opposite direction: whether older consumers can read new messages emitted by newer producers. Do not rely solely on the labels "backward" or "forward" in a schema registry tool, as naming conventions can be defined from writer/reader perspectives. Explicitly state which producer and consumer versions must interoperate.

## 1. Why Must Event Contracts Be Compatible?

An event can outlive the application version that created it. A consumer may be running an older version while the producer has already upgraded. Brokers may retain messages per retention policies; publications or events may be resubmitted after an incident; a new projection may replay history to rebuild a read model.

If a producer renames a field, changes a data type, or alters the meaning of a value without a plan, old consumers may fail deserialization or misinterpret business logic. If a new consumer can only read the new schema, replaying old messages may fail even while the live event stream works.

An event contract change must answer:

- Can a new producer emit messages that old consumers still read safely?
- Can a new consumer read messages produced by old producers?
- Are messages currently sitting in the broker, archive, or event store still readable?
- Do internal listeners and external consumers interpret field meanings identically?
- Does replay or resubmission preserve the meaning of previously emitted events?

## 2. Distinguishing the Two Compatibility Directions

To avoid terminology confusion, use an explicit version matrix:

| Producer | Consumer | Question |
|---|---|---|
| Old | New | Can the new consumer read old messages? This is critical for replay and consumer-first deployments |
| New | Old | Can the old consumer read new messages? This is critical when producers deploy first or rollouts overlap |
| New | New | Do both new versions agree on schema and semantics? |
| Old | Old | Does the existing flow continue working during the rollout phase? |

A change may be compatible in one direction but not the other. For instance, adding an optional field generally allows a new consumer to read old messages if the consumer has a suitable default. Whether old consumers can read new messages depends on the serializer: some JSON readers ignore unknown fields, whereas some formats or strict configurations reject them.

When planning a rollout, write down the supported version matrix instead of merely stating "schema compatible".

## 3. Designing Stable Event Contracts from the Start

Events should be business contracts independent of entities and storage structures. For example:

```java
public record OrderCompletedV1(
    UUID eventId,
    UUID orderId,
    Instant completedAt,
    long totalAmountMinor
) {}
```

Design principles:

- Use field names that describe business meaning, not database column names or volatile internal variable names.
- Use data types with stable semantics: UUIDs for identifiers, timestamps with explicit timezone/offset, integer minor units for money if chosen by the contract.
- Include a stable event ID for deduplication and tracing.
- Clearly specify units, currency, timezone, nullability, and semantics for every field.
- Publish only data that consumers need and are authorized to receive.
- Avoid serializing JPA entities, lazy relations, or module-internal objects.

Compatibility is not just succeeding at deserialization. Consumers must interpret the meaning correctly. Changing `totalAmountMinor` from "pre-tax total" to "post-tax total" while keeping the same field name is a semantically incompatible change even though the schema does not change.

## 4. Adding New Fields in a Compatible Way

Adding a field is usually manageable if the new field can be absent in old messages and old consumers can ignore unknown fields.

Old version message:

```json
{
  "eventType": "orders.completed",
  "schemaVersion": 1,
  "eventId": "6d947d20-5b1c-45c6-a6d6-87c7c96d9f12",
  "orderId": "7b0e0d16-37b1-4b77-9a4d-bc7c7a8d8a01",
  "totalAmountMinor": 12500
}
```

New version adds `currency`:

```json
{
  "eventType": "orders.completed",
  "schemaVersion": 2,
  "eventId": "6d947d20-5b1c-45c6-a6d6-87c7c96d9f12",
  "orderId": "7b0e0d16-37b1-4b77-9a4d-bc7c7a8d8a01",
  "totalAmountMinor": 12500,
  "currency": "VND"
}
```

For a new consumer to read old messages, the consumer needs a rule when `currency` is absent. A default may be used only when its meaning is guaranteed by the contract—for example, if the system previously supported only one currency. If it cannot be safely inferred, the consumer must mark the data as undetermined or require a new version.

For old consumers to read new messages, confirm whether their serializer/deserializer ignores unknown fields. Never assume every JSON mapper or schema format shares the same behavior. Verify strict unknown-property settings, generated schemas, and real contract tests.

## 5. Optional Fields, Nulls, and Defaults

The three states—"field absent", "field has value `null`", and "field has a default value"—can carry different meanings. The contract must specify clearly:

- May the field be omitted?
- If present as `null`, should consumers interpret it as unknown, not yet set, or value cleared?
- Are defaults written into the payload by the producer or inferred by the consumer at read time?
- Does the default preserve the true meaning of old messages?

Do not use arbitrary defaults just to make deserialization succeed. For instance, if an absent `currency` does not necessarily mean `VND`, defaulting to `VND` can corrupt historical data.

With Java records, consider constructors/factories or a mapping layer to normalize legacy data into the current internal model. Do not rely on a `defaultValue` annotation if the serialization library does not actually apply that value when the field is absent.

## 6. Never Rename or Delete Fields Immediately

Renaming a field is effectively seen as deleting the old field and adding a new one. Old consumers can fail to read payloads if the old name disappears. A safe workflow:

1. Add the new field while keeping the old field.
2. Producers write both fields during the transition period, or an adapter translates to the schema suited for each consumer.
3. Upgrade consumers to read the new field with a fallback to the old field.
4. Monitor to ensure no consumers still depend on the old field.
5. Stop emitting the old field once all consumers are compatible.
6. Remove support for the old field from readers only after relevant replay and retention windows expire.

While both fields coexist, specify which field is authoritative and how to handle conflicting values. Avoid letting different consumers pick different fields.

## 7. Changing Data Types and Semantics

Changing data types can break both parsers and business logic. Some examples:

| Change | Risk | Approach |
|---|---|---|
| `int` to `long` | Old consumers may overflow or reject | Add a new field or version the schema; check data bounds |
| Integer to string | Consumers expecting a number may fail | Retain old field during transition or emit a new version |
| Local timestamp to UTC instant | Alters time interpretation | Define timezone/offset and convert explicitly |
| Changing currency units | Value may parse yet corrupt business logic | Rename the field and document currency/minor units |
| Changing status meaning | Consumers may execute the wrong branch | Emit a new event/version or a new semantic field |

In particular, semantic changes are often more dangerous than structural changes. A consumer can deserialize successfully yet update the read model incorrectly. Every change in meaning must be treated as a potentially incompatible contract change.

## 8. Enums and Future Values

When adding an enum value such as `OrderStatus.ON_HOLD`, old consumers may fail if the deserializer requires the value to exist in a Java enum. If the contract may expand, consider using string codes and mapping with an explicit unknown branch.

Example:

```java
enum KnownOrderStatus {
    OPEN, COMPLETED, CANCELLED, UNKNOWN
}

KnownOrderStatus mapStatus(String value) {
    try {
        return KnownOrderStatus.valueOf(value);
    } catch (IllegalArgumentException ex) {
        return KnownOrderStatus.UNKNOWN;
    }
}
```

The `UNKNOWN` branch is safe only when the consumer can handle an unrecognized status without producing wrong side effects. For events requiring mandatory action, never silently ignore new values; reject cleanly, alert, and route the message to a compatibility/investigation flow.

## 9. Versioning Envelopes and Event Types

Version can live inside the payload or in metadata/envelopes. Envelope example:

```json
{
  "eventType": "orders.completed",
  "schemaVersion": 2,
  "eventId": "6d947d20-5b1c-45c6-a6d6-87c7c96d9f12",
  "occurredAt": "2026-11-25T10:15:30Z",
  "payload": {
    "orderId": "7b0e0d16-37b1-4b77-9a4d-bc7c7a8d8a01",
    "totalAmountMinor": 12500,
    "currency": "VND"
  }
}
```

An envelope separates transport and tracing metadata from the business payload. Place `schemaVersion` in a consistent location, define how to interpret missing version fields, and avoid letting broker headers be the sole carrier of version if messages might be archived or routed through header-stripping systems.

You do not need to increment the version for every compatible additive field. Still, an explicit version helps consumers choose mappers or upcasters when structure changes. If using versioned event types like `orders.completed.v2`, treat it as a new contract and define the support lifetime for the old type.

## 10. Tolerant Readers and Controlled Validation

Consumers should tolerate differences that do not change semantics, such as unrelated new fields. Yet "tolerant reader" does not mean accepting arbitrary payloads.

- Ignore unknown fields when permitted by the contract and irrelevant to business logic.
- Define clear defaults for optional fields.
- Validate required fields, data types, numeric bounds, and domain rules.
- Reject unsupported event types or schema versions.
- Log errors with event ID and version for investigation.
- Never turn malformed payloads into empty objects or default states that could cause wrong side effects.

Validation should separate two layers: structural/schema validation and business validation. A schema-valid payload can still contain a negative amount or invalid status; conversely, a new schema may be valid yet not understood by an older consumer.

## 11. Upcasters and Legacy Schema Transformation Layers

When a current consumer must read old messages, an upcaster or mapper can transform historical schemas into the current internal model. An upcaster does not modify the original event; it produces a compatible representation at read time.

Conceptual example:

```java
OrderCompleted mapV1ToCurrent(OrderCompletedV1 oldEvent) {
    return new OrderCompleted(
        oldEvent.eventId(),
        oldEvent.orderId(),
        oldEvent.completedAt(),
        oldEvent.totalAmountMinor(),
        "VND"
    );
}
```

The default `"VND"` in the example is valid only if the v1 contract truly guaranteed all orders used VND. Otherwise, the upcaster must retrieve the value from a trustworthy historical source or retain an undetermined currency state; never guess.

Across multiple versions, organize a tested conversion chain: v1 to v2, v2 to the current model. Maintain fixtures of legacy messages and verify mapping outputs. Avoid scattering conversion logic across numerous listeners; a shared adapter/upcaster layer ensures all consumers interpret history consistently.

## 12. Schema Registry and Compatibility Rules

If using Avro, Protobuf, or JSON Schema with a schema registry, configure a compatibility mode aligned with your deployment and replay strategy. Registries typically offer backward, forward, full, or transitive compatibility modes; mode names and details vary by product.

Before enabling a rule, clarify:

- Is the registry comparing the new schema against the latest version only or against all registered versions?
- Does the rule verify new readers reading old writers, old readers reading new writers, or both?
- Do new fields have valid defaults?
- Are enums with new values allowed?
- Do consumers actually use the registry schema ID/version when deserializing?
- Are there historical messages outside the scope checked by the registry?

A schema registry checks structural compatibility per configured rules; it does not prove business semantics are correct or that all consumers automatically upgrade. Contract tests with actual producers/consumers and historical fixtures are still essential.

## 13. Producer and Consumer Deployment Strategy

For compatible changes, deploying in sequence avoids a window where both sides misunderstand each other:

1. **Prepare consumers:** deploy new readers capable of reading both the old and new schemas while still handling old messages properly.
2. **Verify consumers:** monitor running versions and contract test results.
3. **Upgrade producers:** start emitting the new field or schema once all mandatory consumers support it.
4. **Observe:** watch deserialization errors, unknown field/type counts, retries, and dead-letters.
5. **Retire legacy support:** only after legacy consumers, legacy messages, and replay deadlines have been cleared.

For incompatible changes, emit a new event type or schema version and maintain consumers for both versions during the transition window. Controlled dual-publishing or conversion adapters can be used, but an event ID and deduplication rules are mandatory so the two streams do not produce duplicate side effects.

Rollbacks must also be planned. If a new producer has already emitted a new schema, rolling the producer application back to an older version does not erase new messages already in the broker. Rolled-back old consumers must still be able to read them, or compatible consumers must be kept independent.

## 14. Replay, Retention, and Event Publication Registry

Backward compatibility is especially vital during replay. A new consumer may have to read events from broker retention, archives, or event stores created by multiple producer versions. Before retiring an old schema, identify where old messages still live and for how long.

Spring Modulith's Event Publication Registry tracks publications that need delivery to transactional listeners or externalization targets. The registry helps identify incomplete publications and resubmit them through the application mechanism. It is not automatically an unbounded historical event store and does not replace a schema archive. If old publications still exist, new listeners must still be able to read the corresponding payloads or have a conversion layer.

When upgrading event classes, never alter the meaning of events emitted in the past. An event is a fact at the moment it occurred; if business rules require an adjustment, emit a compensating event or correction event instead of silently rewriting history.

## 15. Testing Backward Compatibility

Testing should cover both version directions and historical data:

1. **New consumer reading old payloads:** use v1 fixtures and verify mapping to the current model.
2. **Old consumer reading new payloads:** verify new fields are ignored or handled within the old reader's capabilities.
3. **Optional fields:** test absent, null, and default cases with explicit semantics.
4. **New enums:** verify unknown values do not trigger unexpected errors or wrong side effects.
5. **Type changes:** verify numeric bounds, timestamps, currencies, and formats.
6. **Schema versions:** verify missing version, old version, current version, and unsupported version.
7. **Polymorphic types:** verify legacy/new type discriminators and subtype allow-lists.
8. **Replay:** read historical fixtures or archived messages using the new consumer.
9. **Producer/consumer rollout:** test the supported version matrix during overlapping deployments.
10. **Publication retries:** resubmitted old publications preserve event IDs and are processed idempotently by new listeners.

Store payload fixtures as files or test resources with clear versioned names, such as `order-completed-v1.json`. Do not merely serialize and deserialize using the same class version in a single test; such a test can pass even when producer and consumer are incompatible with each other.

## 16. Changes That Commonly Break Compatibility

| Change | Risk | Recommended Approach |
|---|---|---|
| Removing a field still in use | Old consumers lack data | Deprecate, dual-field, and use a transition period |
| Renaming a field | Old readers cannot find the field | Add new field, keep alias/old field during support window |
| Adding a required field without default | New consumers cannot read old messages | Allow absent or upcast with explicit rules |
| Changing a data type | Deserialization error or overflow/misinterpretation | New field/version and explicit conversion |
| Adding an enum value | Old consumers may reject it | Unknown-value policy or new event version |
| Changing field meaning | Deserializes cleanly yet breaks business logic | Define a new contract; do not reuse old semantics |
| Dropping an old event type | Replay or old publications fail | Keep old reader until retention/replay window ends |

## 17. Key Takeaways

- Explicitly specify both new consumers reading old messages and old consumers reading new messages; the two directions can differ.
- Adding optional fields is usually easier to keep compatible than deleting, renaming, or changing field types.
- Distinguish absent, null, and default; use defaults only when semantics are guaranteed.
- Changing business meaning is a contract change even if the JSON schema stays unchanged.
- Use event/schema versioning, tolerant readers with validation, and upcasters when reading history.
- Deploy compatible consumers before producers emit new schemas; retain old readers throughout the replay window.
- A schema registry assists rule-based structural checks; it does not replace contract tests and semantic verification.
- The Event Publication Registry tracks publications, not an unbounded historical event store.

When event contracts evolve according to an explicit producer/consumer matrix, consumers employ controlled defaults and upcasters, and rollouts preserve compatibility during transition phases, Spring Modulith modules can upgrade independently without breaking persisted messages or undeployed consumers. This is the foundation for event versioning to maintain reliability across application releases.
