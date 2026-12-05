# Optional Changes

## What Is an Optional Change in an Event Contract?

An event contract is the data structure a producer publishes and consumers use to understand an event. Over time, business requirements may call for additional information—for example, `OrderConfirmed` initially has only `orderId` and `totalAmount`, and later needs `deliveryNote` or `promotionCode`.

A common evolution approach is adding an optional field. Old events remain valid when the new field is absent; new events can carry the extra value when the producer has the data. When designed properly, old consumers continue processing new events and new consumers can still read old events.

Compatibility does not come simply from having the word "optional" in a field name or annotation. It depends on the schema format, serializer/deserializer, validation rules, and how consumers handle missing data.

~~~mermaid
flowchart TD
    E1[Event schema v1] -->|Add optional field| E2[Event schema v2]
    P1[Old producer] -->|No new field| C2[New consumer]
    P2[New producer] -->|Field may be present| C1[Old consumer]
    P2 -->|Field present or absent| C2
    E2 --> V[Compatibility checks]
    V --> R[Safe rollout]
~~~

For example, the new schema adds `deliveryNote`:

~~~json
{
  "eventId": "evt-100",
  "eventType": "OrderConfirmed",
  "schemaVersion": 2,
  "orderId": "order-42",
  "totalAmount": "125000.00",
  "deliveryNote": "Deliver to reception desk"
}
~~~

V1 events without `deliveryNote` must still be handled by v2 consumers. V2 events containing the new field must also be safely readable by v1 consumers under the serializer's unknown-field rules and schema validation.

## Distinguishing Optional Fields, Nullable Fields, and Fields with Defaults

These three concepts are not synonymous:

| Concept | Meaning |
|---|---|
| Optional / absent | The field may be omitted from the payload |
| Nullable | The field may appear with a `null` value |
| Default | The consumer or schema has a substitution rule when the field is not provided |

A field can be optional yet non-nullable: if present, it must carry a valid value. A field can be required yet nullable: the key must be present, and its value may be `null`. A default may be applied by the consumer when a field is absent, though not necessarily when it is explicitly present as `null`.

Examples:

~~~json
{
  "orderId": "order-42"
}
~~~

The `deliveryNote` field is absent.

~~~json
{
  "orderId": "order-42",
  "deliveryNote": null
}
~~~

The `deliveryNote` field is present with a `null` value.

~~~json
{
  "orderId": "order-42",
  "deliveryNote": "Deliver to reception desk"
}
~~~

The field is present with a specific value.

Before adding a field, producers and consumers must agree on the meaning of each case. For instance, an absent `deliveryNote` might mean the customer provided no note; `null` might indicate an undetermined value. If two states have no business distinction, normalize them into a single simple rule.

Never use `null` to represent multiple unrelated meanings such as "unknown", "not applicable", "deleted", and "not loaded". If you need to distinguish those, use a status enum or explicit data structure.

## When Is Adding an Optional Field a Compatible Change?

Adding a field is usually an additive change, yet it is compatible only when both producers and consumers can handle the new schema.

Conditions to verify:

- Old consumers ignore unknown fields instead of rejecting the payload.
- The old consumer's schema validator permits additional properties or has been updated accordingly.
- New consumers accept old events lacking the field.
- The new field is not used to alter the meaning of existing fields.
- Default values when the field is missing have safe business semantics.
- The serializer preserves data types without implicitly coercing values.
- The schema registry or contract validation allows the intended compatibility level.

For example, adding `deliveryNote` solely to display a shipping note can be compatible. However, if a new consumer uses that field to decide whether an order may be confirmed, old events lacking the field may lack sufficient information. In that case, the change alters business behavior even though the schema only added a single field.

A change deemed structurally compatible is not automatically semantically compatible. Always inspect how consumers actually use the data.

## Design Rules for Optional Fields

A new field should serve a clear purpose without changing the meaning of already published data.

Do:

- Choose a name that accurately describes business meaning.
- Use a stable data type consistent with the existing schema.
- Define explicitly whether the field may be absent, `null`, or both.
- Specify how consumers handle missing fields.
- Leave the meaning of existing fields unchanged.
- Avoid using a new field to silently replace an old field.
- Evaluate sensitivity and access permissions if the field introduces new data.
- Document when the field was added and which schema version applies.

Avoid:

- Adding a required field and deploying producers before all consumers are ready.
- Using different defaults across different consumers.
- Using empty values like `""` to stand in for absent without a rule.
- Changing the data type of an existing field in the same change.
- Reusing a deleted field name for a new meaning.
- Placing data meant for a single consumer into a shared event if it exposes unnecessary data to other consumers.

## Defining JSON Schema for Optional Fields

In JSON Schema, any property not listed in `required` is optional. To allow `null`, declare the corresponding type.

Example where `deliveryNote` is optional, and if present must be a string:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string"
    },
    "deliveryNote": {
      "type": "string",
      "maxLength": 500
    }
  },
  "required": ["orderId"],
  "additionalProperties": true
}
~~~

If the field can be either `string` or `null`:

~~~json
{
  "type": ["string", "null"],
  "maxLength": 500
}
~~~

In modern JSON Schema, `default` is an annotation describing a default value; validators do not necessarily inject that value into payloads. Consumers must apply the default themselves if required by the contract.

Do not confuse `additionalProperties: true` with consumers understanding the new field. It only permits unlisted fields to appear in the object. Consumers still must decide whether to read, persist, or ignore that field.

If a schema specifies `additionalProperties: false`, adding a new field can cause old validators to reject new events. Verify the unknown-field policy before rolling out the producer.

## Representing Optional Fields in Java

With Java records, an optional field can be represented as a nullable reference type combined with clear contract conventions:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    BigDecimal totalAmount,
    String deliveryNote
) {}
~~~

When deserializing old events lacking `deliveryNote`, the serializer must be configured appropriately to yield `null` or the specified default. Verify the exact behavior of Jackson, JSON-B, or whichever serializer is in use.

Do not assume `Optional<String>` is always the best choice for every event DTO. Serialization/deserialization support for `Optional` depends on library modules and configuration; `Optional` in payloads can also produce unexpected JSON representations. If using `Optional`, confirm the JSON contract and run round-trip tests.

If you need to distinguish absent from explicit `null`, a plain nullable type is insufficient. You can use a presence wrapper, `JsonNode`/`JsonNullable`, or an explicit stateful structure. Pick one consistent representation across all producers and consumers.

Example of an accessor applying a default in the consumer layer:

~~~java
public String effectiveDeliveryNote(OrderConfirmed event) {
    return event.deliveryNote() == null
        ? "No delivery note"
        : event.deliveryNote();
}
~~~

The default in this example is a consumer display rule. Never mutate and write the default string back into the original event, as doing so alters the data published by the producer.

## Where Should Defaults Be Defined?

A default can be applied at several layers:

| Layer | Responsibility |
|---|---|
| Producer | Emit a normalized value when the business domain has an actual default |
| Schema | Document the default or read rule depending on the schema format |
| Deserializer | Convert missing data into a configured value |
| Consumer | Apply a fallback for a specific use case |
| Domain model | Decide business values according to the owning module's rules |

Avoid letting each consumer pick a different business default. If a default affects business state, it should belong to the module owning the data or be defined in the event contract.

For example, missing `deliveryNote` may simply mean "no note", and the consumer renders a friendly string. By contrast, missing `currency` in a `PaymentCaptured` event should not automatically default to VND if the producer can emit multiple currencies. A wrong default can cause financial discrepancies.

If defaults change over time, determine whether the default applies at the time the producer creates the event or when the consumer reads it. For historical events, applying a new default in the consumer can alter the interpretation of past data.

## Schema Evolution with Avro, Protobuf, and JSON

Each schema format has distinct compatibility rules. Never take JSON rules and apply them unchanged to Avro or Protobuf.

| Format | Notes When Adding Optional Fields |
|---|---|
| JSON / JSON Schema | Non-required properties may be omitted; the consumer's unknown-field policy governs whether new fields are accepted |
| Avro | When a new reader schema reads data written with an old writer schema, new fields need defaults so the reader can populate fields missing from old data |
| Protocol Buffers | Add new fields with unused field numbers; preserve existing field numbers/types and never reuse deleted numbers |
| CloudEvents envelope | Extension attributes must follow naming rules and unknown-attribute ignoring behavior under the chosen profile |

In Avro, defaults take effect during schema resolution. That does not mean producers automatically write that field into every new record.

In Protobuf, new fields can usually be added compatibly by assigning new field numbers and following wire compatibility rules. When removing fields, reserve both the field number and name to prevent reuse from misinterpreting old data.

In JSON, a consumer using a strict schema may reject new properties. Test the actual serializer/deserializer rather than merely reading the schema file.

## New Consumers Must Read Old Events

New consumers are often deployed after events already reside in brokers, retry queues, or archives. Therefore, they may receive events created under older schemas for days or months.

When adding optional fields, new consumers must:
- Handle events missing the field.
- Apply the documented fallback.
- Never assume the new `schemaVersion` is always present.
- Retain the ability to deserialize events from retries/DLQs.
- Handle `null` and absent with the right semantics.
- Avoid corrupting data when writing projections or archives.

Consumer example:

~~~java
public void on(OrderConfirmed event) {
    String note = event.deliveryNote();

    if (note == null) {
        note = "No delivery note";
    }

    shipmentService.prepare(
        event.orderId(),
        note
    );
}
~~~

This is only an illustrative fallback. If an absent `deliveryNote` means something different from "no note", use an explicit state instead of conflating them.

## New Producers Must Stay Compatible with Old Consumers

A new producer may begin sending an optional field before some old consumers are upgraded. There are two strategies:

1. Old consumers ignore unknown fields and keep processing.
2. Deploy consumers supporting the new schema first, then let producers emit the field.

The first strategy is safe only if old consumers' serializers/deserializers and validators genuinely allow unknown fields. Never infer this merely because consumers use JSON.

With strict schemas or generated models, upgrade consumers first. During the transition phase, producers can emit the field only after confirming consumers are ready, or use versioned topics/contracts if simultaneous deployment is impossible.

Do not let producers send new fields that alter mandatory logic in old consumers. If an old consumer needs the field to process accurately, the change is no longer an optional additive change for that consumer.

## Safe Rollout Sequence

A common deployment sequence:

~~~mermaid
flowchart TD
    A[Publish schema v2 as compatible] --> B[Deploy consumers tolerant of absent field]
    B --> C[Verify old and new events are accepted]
    C --> D[Deploy producer capable of emitting optional field]
    D --> E[Enable field emission gradually]
    E --> F[Observe deserialize and business errors]
    F --> G[Retain old-field fallback for replay window]
~~~

Concrete steps:

1. Update the event contract and schema registry per the selected compatibility mode.
2. Upgrade consumers to accept old events and understand the new field when present.
3. Test with both v1 and v2 payloads.
4. Deploy consumers first if old consumers reject unknown fields.
5. Deploy producers capable of emitting the field, optionally disabled initially.
6. Enable field emission via configuration or controlled rollout.
7. Monitor deserialization errors, validation failures, retries, and business behavior.
8. Retain fallbacks long enough to cover backlogs, retries, and replays of old events.

Do not delete legacy-event handling code right after the new producer rolls out. Broker retention, DLQs, archives, and replay workflows can reintroduce old events long afterward.

## Optional Changes Without Semantic Changes

A new field can cause consumers to interpret an event differently even while staying structurally compatible.

For example, `priority` is added to optimize processing order. If old consumers ignore the field and process FIFO while new consumers prioritize `HIGH` first, the system can exhibit differing behaviors across the two consumer groups during rollout.

Verify:
- Does the new field only provide supplementary information or does it alter business decisions?
- Can consumers unaware of the field continue safely?
- Does the missing-field default produce outcomes equivalent to legacy behavior?
- Could two consumer versions running side by side produce diverging outcomes?
- Does the field affect authorization, financials, or irreversible state transitions?

If the new field changes business rules, a new event type or an explicit workflow migration may be needed rather than just adding an optional field.

## When Should You Introduce a New Event Version?

Not every change warrants incrementing the event type version. Additive optional fields can keep the same event type if the contract and schema registry support compatibility.

Consider a new version when:
- Changing the meaning of an existing field.
- Making an incompatible data type change.
- Changing units of measurement or currency semantics.
- Splitting/merging fields such that old consumers can no longer interpret them accurately.
- Changing required/optional rules in a way that invalidates old payloads.
- Changing business behavior that consumers must distinguish.

You can use `schemaVersion` in the envelope to identify the schema version. However, `schemaVersion` does not replace a schema registry or contract documentation. Consumers still need conversion and compatibility rules.

Avoid creating a new version for every minor field addition if the schema format supports compatible evolution. Too many event types/versions increase operational overhead and consumer branching complexity.

## Never Delete or Reuse Fields Arbitrarily

Removing a field can break old consumers still reading it. Reusing a field name for a new meaning is even more dangerous because old consumers still parse it yet interpret it incorrectly.

When a field is no longer needed:
1. Stop producers from emitting new values while keeping the field in the schema.
2. Migrate consumers off depending on the field.
3. Monitor usage and confirm no consumers still need the field.
4. Wait out retention/replay windows or handle historical events per policy.
5. Remove the field only in a change with an appropriate version/compatibility plan.
6. With Protobuf, reserve the removed field number and name.

Do not reuse `deliveryNote` for `deliveryInstructionsCode` if the meaning and data type have changed. Create a new field or a new contract version instead.

## Validation and Protecting Optional Data

Optional fields still require validation when present:

- String length limits.
- Format and value-range checks.
- Enum membership against supported values.
- Tenant/ownership checks if the field references external data.
- Overall payload size limits.
- Unicode character handling and normalization per contract.
- Never trust a field merely because an internal producer emitted it.

Consumers must decide how to handle invalid values: reject, quarantine, dead-letter, or ignore the field if permitted by the contract. Never silently coerce an invalid value to a default if doing so masks producer bugs.

If a new field contains personal information or secrets, re-evaluate access permissions for every consumer receiving the event. Adding a field to a shared event can unintentionally expand the scope of shared data.

## Compatibility Testing for Optional Changes

Every schema change should have tests in both compatibility directions:

| Producer | Consumer | What to Verify |
|---|---|---|
| v1, without field | v2 | New consumer applies the right fallback |
| v2, field absent | v2 | No validation errors occur |
| v2, field null | v2 | Handled per published null semantics |
| v2, field populated | v2 | Value is deserialized and used properly |
| v2, field populated | v1 | Old consumer ignores unknown field or is upgraded beforehand |
| v1 event from archive/DLQ | current consumer | Replay still processes cleanly |
| v2 payload with wrong type | current consumer | Validation rejects explicitly |
| v2 field too long | current consumer | Bounds are enforced |
| schema registry compatibility | new producer | Schema registration is accepted under policy |

Tests should use realistic sample payloads stored alongside the contract, rather than solely constructing Java objects and serializing them with the same model version. Fixed v1 payloads detect when new consumers can no longer read old data.

Supplement with producer-consumer contract tests, pipeline schema compatibility checks, and integration tests using real serializers. When using Avro/Protobuf, test old writer schemas against new reader schemas using the actual serialization library.

## Post-Rollout Observability

After enabling a new field, monitor:

- Ratio of events with and without the new field.
- Deserialization/validation errors by schema version.
- Consumer fallback rate due to absent fields.
- Unusual spikes in retries and dead-letters.
- Business outcome differences across consumer versions.
- Number of old events remaining in backlogs or archives.
- Which consumers still rely on the old contract if telemetry is available.

Do not use event IDs or order IDs as metric labels. Use bounded-cardinality metric labels such as schema version, event type, producer version, and consumer version; event IDs belong in logs and traces.

If the new field is rolled out behind a feature flag, log rollout state and change timestamps to correlate with any emerging errors.

## Integration with Spring Modulith

Spring Modulith organizes event contracts between modules via application events and externalization mechanisms. When altering an event class, consider both internal listeners and adapters publishing events to brokers.

An event record can be extended:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    BigDecimal totalAmount,
    String deliveryNote
) {}
~~~

When adding a component to a record, event creation code, constructor calls, test fixtures, serializers, and listeners may all require updates. If events are stored in the Event Publication Registry or an outbox, verify how the serializer reads surviving old payloads.

Items to verify:
- Do internal listeners accept missing values?
- Does `@ApplicationModuleListener` properly handle events deserialized from persistence?
- Does the externalization adapter preserve `schemaVersion` and optional fields per the contract?
- Remember that the Event Publication Registry only tracks publications; it does not solve schema evolution by itself.
- Can retries/resubmissions process events created by older application versions?
- Is the module API inadvertently broken when the event class is a shared type?

If event classes are shared directly between modules, maintain boundaries via published contracts and prevent consumers from depending on producer-internal details.

## Workflow for Adding an Optional Field

When adding a field to an event, follow this sequence:

1. Define the business meaning of absent, `null`, and concrete values.
2. Choose the data type and validation rules.
3. Check the schema format and unknown-field policy of old consumers.
4. Define defaults at the responsible layer.
5. Update schemas/contracts and run compatibility checks.
6. Upgrade consumers to read both old and new events.
7. Test old payloads, absent fields, nulls, and populated fields.
8. Deploy producers capable of emitting the new field.
9. Enable the field through a controlled rollout.
10. Monitor fallbacks, deserialization errors, retries, and DLQs.
11. Preserve readability of old events throughout the retention/replay window.
12. Remove or replace old fields only under a separate migration plan.

Optional changes let event contracts evolve additively without forcing every producer and consumer to upgrade simultaneously. When the semantics of absent/null/default are well-defined, new consumers read old events, old consumers tolerate new fields, and rollouts are tested bidirectionally, systems can evolve schemas far more safely.

## References

- Spring Modulith Reference — Application Events: https://docs.spring.io/spring-modulith/reference/events.html
- Apache Avro Specification — Schema Resolution: https://avro.apache.org/docs/current/specification/
- Protocol Buffers — Updating a Message Type: https://protobuf.dev/programming-guides/proto3/#updating
- JSON Schema — Annotations and Properties: https://json-schema.org/understanding-json-schema/reference/annotations
- RFC 8785 — JSON Canonicalization Scheme: https://www.rfc-editor.org/rfc/rfc8785
