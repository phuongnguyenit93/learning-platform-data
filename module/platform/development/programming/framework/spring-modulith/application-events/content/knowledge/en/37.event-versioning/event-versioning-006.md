# Forward Compatibility

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, events serve as the communication contract between producers and consumers. When a producer alters an event's structure, consumers running an older version can still receive new messages. **Forward compatibility** describes the ability of an older consumer or reader to continue reading and processing data produced under a newer schema.

This capability is especially critical when modules are deployed independently, events are externalized through a broker, or messages are persisted for retry and replay. A producer may emit new events while some consumers have not yet been upgraded. If old consumers cannot tolerate a new field, a new enum value, or a new event type, an apparently additive schema change can disrupt the entire processing flow.

Forward compatibility is not merely succeeding at deserialization. Old consumers must understand enough business meaning to continue processing safely. A parser that ignores unknown fields yet applies wrong rules upon encountering new values can still corrupt data. Thus, you must verify readability, handling of unknown values, and event semantics.

## 1. Determining the Right Compatibility Direction

Backward and forward compatibility are typically defined in terms of reader and writer directions:

- **Backward compatibility:** a new reader can read data created by an old writer.
- **Forward compatibility:** an old reader can read data created by a new writer.
- **Full compatibility:** both old and new readers can read data created by writers of the other version, within the chosen policy scope.

For events, forward compatibility means an old-version consumer can still process events emitted by a new-version producer. For example, producer v2 adds a `deliveryNote` field to `OrderConfirmed`; consumer v1 must still read and process that event if the new field does not affect the behavior consumer v1 is responsible for.

| Writer | Reader | Compatibility Question |
|---|---|---|
| Old producer | New consumer | Can the new consumer read historical events? |
| New producer | Old consumer | Can the old consumer read and process new events? |
| New producer | New consumer | Do both versions understand the same contract? |
| Replayed historical event | Current consumer | Can the current consumer read previously persisted data? |

In an event-driven system, both directions matter. New consumers typically must read old events because brokers, registries, or archives may replay historical data. Old consumers must tolerate new events during rollouts when multiple versions run concurrently.

## 2. Distinguishing Syntactic and Semantic Compatibility

Syntactic compatibility is the ability to parse or deserialize a message. Semantic compatibility is the ability to understand and process the message without violating business rules.

For example, a new producer adds a `priority` field with value `EXPRESS`. An old consumer ignores the new field and deserializes successfully. Yet if the old consumer defaults all orders to `STANDARD`, it may continue running without executing the required behavior for `EXPRESS` orders. The message is syntactically compatible but semantically incompatible for that consumer.

Before changing an event, identify:

- Which consumers read the event and which fields each consumer actually uses.
- Whether new fields change business decisions made by old consumers.
- Whether default values preserve legacy semantics.
- Whether consumers can safely ignore the new information.
- Whether unrecognized cases must be rejected, quarantined, or routed to manual review.

Do not judge compatibility solely by whether JSON deserialization throws no exception. Test old consumer behavior against new payloads and verify business outcomes.

## 3. Starting from a Stable Event Contract

Integration events should have an explicit contract independent of internal implementation. Never use JPA entities, object graphs, or Java class names directly as a long-term contract across modules or systems.

An envelope might contain:

~~~json
{
  "eventId": "d7b3f5a2-9c21-4a8d-a1c4-52f4e1e30001",
  "eventType": "orders.order-confirmed",
  "schemaVersion": 2,
  "occurredAt": "2026-11-25T10:30:00Z",
  "orderId": "ORD-10025",
  "total": 450000,
  "currency": "VND",
  "deliveryNote": "Deliver to reception desk"
}
~~~

Identifier and version fields help consumers distinguish event types, contract versions, and specific occurrences. Producers can add fields according to published compatibility rules.

A good contract defines:

- A stable event type name and business meaning.
- Required, optional, and nullable fields along with units of measurement.
- Representations for timestamps, currencies, and identifiers.
- Rules for unknown fields or enum values.
- Versioning rules and support duration for older versions.
- The owner responsible for contract changes.
- Impacted consumers and use cases.

Do not rename event types or fields merely to reflect class refactorings. Internal packages and classes may change; the published event contract must stay stable around business semantics.

## 4. Adding Optional Fields in a Forward-Compatible Way

Adding a field is usually the easiest change to keep forward-compatible if old consumers ignore unknown fields and the new field does not alter how existing data is interpreted.

For example, producer v1 emits:

~~~json
{
  "eventType": "orders.order-confirmed",
  "schemaVersion": 1,
  "orderId": "ORD-10025",
  "total": 450000
}
~~~

Producer v2 adds an optional field:

~~~json
{
  "eventType": "orders.order-confirmed",
  "schemaVersion": 2,
  "orderId": "ORD-10025",
  "total": 450000,
  "deliveryNote": "Deliver to reception desk"
}
~~~

Consumer v1 can keep reading if its parser is configured to ignore unknown fields and its logic does not require `deliveryNote`. Consumer v2 can use the new field when present.

When adding fields:

- Keep the names and types of existing fields unchanged.
- Do not make the new field mandatory for old consumers.
- Choose default values with clear semantics.
- Define handling when the field is missing or null.
- Bound length and size if the field contains free-form content.
- Test old consumers with payloads containing the new field.

Do not assume every serializer ignores unknown fields. Jackson can be configured to fail on unknown properties; other schema decoders have their own rules. Verify the actual serializer behavior in every consumer.

## 5. Never Changing the Meaning of Existing Fields

A dangerous change is keeping the same field name while changing its semantics. Old consumers still parse it yet interpret it wrongly.

Examples:

- Previously `total` was the amount in VND; later the producer sends the amount in minor units.
- Previously `occurredAt` was a UTC timestamp; later local time without an offset is sent.
- Previously `quantity` was confirmed quantity; later it changes to requested quantity.
- Previously `status=PAID` meant captured; later it is used for authorized status.
- Previously `discount` was a positive value; later negative numbers represent deductions.

These are not additive changes. They alter contract meaning and can break old consumers without throwing any deserialization error.

If semantics must change, create a new field or a new event type/version whose name expresses the right meaning. Retain the old field during the transition period, publish conversion rules, and stop emitting the old field only when no consumer needs it.

## 6. Default Values, Nulls, and Missing Fields

Optional fields must distinguish three states: field absent, field present as null, and field present with a value. Not every serializer or domain model handles all three identically.

For instance, a missing `deliveryNote` may mean no note was provided. `null` may indicate a value was cleared. An empty string may mean the user intentionally submitted blank content. If a consumer collapses these cases into one, it may lose business information.

When adding a field:

- Specify whether the field may be omitted.
- Specify whether `null` is valid.
- Choose defaults during deserialization or mapping into the domain model.
- Do not use defaults that assume a business event occurred if the producer did not send that data.
- For update/patch events, distinguish "unchanged" from "value cleared".
- Preserve legacy behavior when the new field is absent in historical events.

If the new field is mandatory for a consumer to make a safe decision, that change is not forward-compatible with old consumers. Upgrade consumers or publish a new event/command with an explicit contract.

## 7. Enums and Unknown Values

Adding an enum value can break old consumers. For instance, a new producer emits `paymentStatus=PARTIALLY_REFUNDED` while old consumers only know `CAPTURED`, `DECLINED`, and `REFUNDED`.

Some parsers throw an exception upon encountering an unrecognized enum value. Some runtimes retain an unknown numeric value, leaving application code unsure how to react. Forward compatibility requires explicit rules for new values.

Options:

- Use string codes in the integration contract with an `UNKNOWN`/`UNSUPPORTED` branch.
- Preserve the raw value for logging or storage during investigation.
- Ignore new values only when doing so is genuinely safe.
- Quarantine the event or route to manual review if the new value affects invariants.
- Never default an unknown value to a success state.
- Test old consumers with previously unseen enum values.

Do not use Java enum ordinals as a contract. Enum declaration order can change, and ordinals carry no stable meaning across versions. Use explicitly published string or numeric codes.

## 8. New Event Types and Old Consumers

Adding a new event type differs from adding a field to an existing event type. Old consumers might not subscribe to the new event type, or might receive the message without having a corresponding handler.

Define how the transport and adapter handle unknown event types:

- Not subscribed to the new event type: old consumers never receive that message.
- Received via a wildcard/shared topic: the deserializer or router might reject it.
- Using a generic envelope: consumers can record and skip out-of-scope events.
- Mandatory event type that must be processed: old consumers must be upgraded before producers emit it.

Never blindly ignore an unknown event type if it represents a change necessary to preserve invariants. For consumers building non-critical projections, controlled skipping with metrics may be acceptable. For consumers handling payments, authorizations, or inventory changes, reject or quarantine to avoid losing business effects.

## 9. Forward Compatibility in Jackson and JSON

With JSON, old consumers can typically read new payloads if the parser ignores unknown properties. However, behavior depends on configuration and DTOs.

Configuration or annotations can control unknown-property handling at an appropriate scope. Do not alter application-wide configuration just to make one event compatible if that hides contract errors in other APIs.

An integration DTO can hold optional fields with clear defaults:

~~~java
public record OrderConfirmedV2(
    String eventId,
    String orderId,
    long total,
    String currency,
    String deliveryNote
) {}
~~~

If consumer v1 uses a DTO without `deliveryNote`, verify that the consumer's `ObjectMapper` ignores unknown properties. If `fail-on-unknown-properties` is enabled, the consumer will throw an error when deserializing v2 payloads.

Do not share a single arbitrarily mutated internal DTO across multiple differing contracts. Use an adapter to convert external event schemas into dedicated command/domain models. This lets consumers control how new fields are handled without letting transport schemas leak throughout the domain.

## 10. Forward Compatibility with Avro and Protobuf

Schema-based formats have their own compatibility rules. Do not infer rules from JSON and apply them verbatim.

**Avro** uses a writer schema and a reader schema to resolve data. Under a forward compatibility policy, an old reader must be able to read data written under a new schema. Adding a new field generally requires a suitable default so an old reader can resolve when the writer schema includes a field the reader does not declare; confirm this against schema resolution rules and the tooling in use.

**Protocol Buffers** allows old parsers to skip unknown field numbers. When deleting fields, never reuse previously used field numbers or names; reserve them in the schema to prevent old data from being misinterpreted as the new field. New enum values must also be handled intentionally in old consumer code.

With a Schema Registry, `FORWARD` mode typically verifies that old schemas can read data written by new schemas per format rules. Confirm the policy configured for the specific subject and how the registry checks versions. A schema passing compatibility checks does not prove consumer business logic handles the new values properly.

## 11. Expand-and-Contract Evolution

A safe rollout typically splits changes into an expand phase and a contract phase.

For example, when replacing `customerName` with `customerReference`:

1. **Expand schema:** add optional `customerReference` while keeping `customerName`.
2. **Upgrade consumers:** new consumers read both `customerName` and `customerReference`, preferring the reference when present.
3. **Upgrade producers:** start emitting both fields during the transition period.
4. **Observe:** confirm all consumers read `customerReference` and no longer depend on the old field.
5. **Drop dependency on old field:** update consumers so they no longer require `customerName`.
6. **Contract schema:** stop emitting and later remove `customerName` according to versioning, replay, and retention policies.

This sequence allows multiple producer and consumer versions to coexist. Do not remove the old field immediately after new producers start emitting the new field; old consumers or historical events may still need it.

If the old field contains sensitive data requiring deletion, align the migration with retention/deletion policies. Do not retain personal data indefinitely solely for compatibility; use references, transitional mappings, or a compliant new event version.

## 12. Rollout Planning with Multiple Consumer Versions

In rolling deployments or across independent services, producers and consumers may not upgrade simultaneously. Before a producer emits a new schema, know which consumers are running and what they can read.

A typical rollout plan:

~~~mermaid
flowchart TD
    A["Old consumers running"] --> B["Upgrade consumers to accept old and new schemas"]
    B --> C["Confirm new consumers are ready"]
    C --> D["Producer emits new schema per contract"]
    D --> E["Monitor deserialization errors and business processing"]
    E --> F["Deprecate old field once no consumer depends on it"]
    F --> G["Remove old field per replay horizon"]
~~~

If old consumers cannot ignore new fields, deploy compatible consumers before producers. If producers cannot carry both old and new schemas simultaneously, consider a new event type/version and subscription-based routing to avoid sending unreadable messages to old consumers.

Do not rely on deployment completion timestamps to conclude all consumers have upgraded. Unrestarted instances, paused consumer groups, or partner systems on separate schedules may still exist. Use consumer version telemetry, contract tests, and operational verification before contracting the schema.

## 13. Event Version and Schema Version

Event version can indicate the semantic version of an event; schema version describes the payload structure. The two concepts may coincide, though they do not have to.

For example, adding an optional field without changing semantics may only increment the schema version. Changing the meaning of `OrderConfirmed` or how payment statuses are interpreted may call for a new event version or a new event type.

Useful metadata fields:

- `eventType`: stable business event type.
- `schemaVersion`: payload structure version.
- `eventId`: occurrence identifier.
- `occurredAt`: business occurrence timestamp.
- `producerName`/`producerVersion`: producer source and version for investigation.
- `correlationId`/`causationId`: process and causal linking.

Do not increment the version on every application release if the contract has not changed. Nor should you keep the version fixed when semantics have changed. Versions must help consumers choose how to interpret payloads, not merely reflect build numbers.

## 14. Upcasting Old Events for New Consumers

New consumers may need to read historical events with older schemas. **Upcasting** transforms old payloads into the new representation before current logic processes them.

For example, v1 events only have `total` and `currency`, whereas the new internal model adds `taxAmount`. An upcaster can build the new representation with a default `taxAmount` only if legacy semantics allow deriving that value. If it cannot be safely derived, preserve an unknown state or use a dedicated handling branch.

Principles:

- Upcast along an explicit version chain, e.g., v1 → v2 → v3.
- Do not mutate original payloads in the event store or archive.
- Upcasters must be deterministic and repeatable.
- Test against real historical data or representative fixtures.
- Do not invent default values that alter business meaning.
- Record input version and post-conversion representation version.

Upcasting typically serves backward compatibility for new readers consuming old events. It complements forward compatibility rather than replacing an old consumer's ability to tolerate new payloads.

## 15. Replay and Historical Events

Events may be replayed months later to rebuild projections or recover consumers. Consequently, a schema change must consider both new events and historical data.

Current consumers may have to read:

- Old events stored in a broker or event store.
- New events emitted by current producers.
- Upcasted events.
- Events replayed from archives.
- Events from another producer running an older version.

Retain fixtures of supported schema versions and test new consumers against them. If old consumers can still be started in a replay environment, verify they do not receive event types or payloads beyond their capabilities.

When retiring an old schema, confirm when replays are no longer valid, historical data has been migrated, or consumers have upcasters. Do not delete a schema version from a registry just because producers stopped emitting it; consumers and archives may still need that schema to deserialize old data.

## 16. Contract Testing for Forward Compatibility

Contract tests must test the right direction: payloads created by new producers are read and processed accurately by old consumers.

A test matrix should cover:

| Producer Fixture | Consumer Implementation | What to Verify |
|---|---|---|
| Schema v1 | Consumer v1 | Existing behavior unchanged |
| Schema v2 with new field | Consumer v1 | Deserializes and processes safely |
| Schema v2 with new enum | Consumer v1 | Fallback, reject, or quarantine per policy |
| New event type | Consumer v1 | Controlled ignore or explicit rejection |
| Historical schema v1 | Consumer v2 | Backward compatibility/upcasting |
| Schema v2 | Consumer v2 | New behavior per contract |

Tests must validate both parsing and business results. If consumer v1 ignores `deliveryNote`, verify existing behaviors remain intact. If encountering a new enum value, verify the consumer does not accidentally treat it as a success state.

Store payload fixtures per schema version and run them in CI whenever contracts change. With Avro/Protobuf and a Schema Registry, add registry policy compatibility checks. With JSON, test the consumer's actual `ObjectMapper`/converter.

## 17. Testing Old Consumers Against New Payloads

An illustrative JSON test can deserialize a v2 payload using consumer v1's mapper configuration:

~~~java
@Test
void oldConsumerReadsPayloadWithAdditionalField() throws Exception {
    String payload = """
        {
          "eventType": "orders.order-confirmed",
          "schemaVersion": 2,
          "orderId": "ORD-10025",
          "total": 450000,
          "currency": "VND",
          "deliveryNote": "Deliver to reception desk"
        }
        """;

    OrderConfirmedV1 event =
        objectMapper.readValue(payload, OrderConfirmedV1.class);

    assertThat(event.orderId()).isEqualTo("ORD-10025");
    assertThat(event.total()).isEqualTo(450000);
}
~~~

This test only proves deserialization and mapping of old fields. Add tests that invoke consumer v1's handler and verify business outcomes do not change unexpectedly.

For new enums or event types, create dedicated fixtures. Do not test only added fields, since enum/type changes often break switch branches, routers, or handler registries.

## 18. Handling Incompatible Consumers

If an old consumer cannot read a new event, define a handling policy instead of letting messages retry infinitely.

Options:

- **Retry:** use only for transient errors, never for deterministic contract incompatibility.
- **Quarantine/DLQ:** retain the message with metadata for investigation and replay after the consumer is upgraded.
- **Version-specific routing:** deliver new-version events only to consumers that support them.
- **Compatibility adapter:** translate the new schema back to the old contract if semantics can be preserved.
- **Manual review:** use when safe automatic interpretation is impossible.

Do not convert a new event into an old event by arbitrarily dropping fields or rewriting enums. An adapter must know exactly which fields may be omitted, which values map cleanly, and which cases must be rejected.

When a message is quarantined, record `eventId`, `eventType`, `schemaVersion`, producer, timestamp, deserialization error, and consumer version. Avoid retaining sensitive payloads beyond retention policies. Establish a replay procedure once a compatible consumer is deployed.

## 19. Forward Compatibility in Spring Modulith

Within a single Spring Modulith application, modules are typically compiled and deployed in the same artifact. Event class changes catch compile-time consumer mismatches early. However, forward compatibility is still required in several scenarios:

- Events are externalized through a broker to independently deployed services.
- Application events or publications are durably persisted and processed after an application upgrade.
- Producers and consumers run multiple versions during a rolling deployment.
- Events are replayed from a broker, archive, or dead-letter queue.
- Other modules consume integration events according to a public contract.

Use public event DTOs and adapters between internal domain events and integration events. Internal events can reflect in-application domain details; integration events need stable, versioned contracts with data minimization.

With **@ApplicationModuleListener**, verify listeners at module boundaries and their transaction semantics. With event externalization, verify serializers, message converters, destinations, and consumer versions. Never assume a successful compile proves persisted payloads or broker messages are compatible with a new application version.

The Event Publication Registry can retain incomplete publications for recovery. When upgrading the application, verify that stored events can still be deserialized and handled by new listeners. If legacy representations are no longer compatible, apply upcasting or a controlled migration before resubmitting.

## 20. Observability and Version Lifecycle Governance

Forward compatibility must be observable in production. Record event type, schema version, producer version, consumer version, deserialization outcomes, and processing outcomes.

Useful metrics:

- Event count by `eventType` and `schemaVersion`.
- Deserialization failure rate by consumer version.
- Events quarantined or dead-lettered due to schema incompatibility.
- Consumer instances still running legacy versions.
- Rate of events processed via fallback/unknown enum paths.
- Incomplete publication count and publication age.
- Time from when a producer starts emitting a new version until all consumers confirm support.

Do not use `eventId`, `orderId`, or `customerId` as metric tags due to high cardinality. Keep those identifiers in controlled logs and traces. Avoid logging full payloads if they contain sensitive data.

A compatibility dashboard should answer: which producers emit which schema versions, which consumers support them, which consumers still error, and how many historical events remain to be processed. Contract the schema only after proving legacy consumers are no longer active and the replay horizon has passed.

## 21. Changes That Commonly Break Forward Compatibility

Treat the following changes as breaking or requiring thorough analysis:

- Removing a field still read by old consumers.
- Renaming a field or changing its data type.
- Changing units or semantics without changing the contract.
- Adding a required field that prevents new consumers from reading old events.
- Adding an enum value for which old consumers have no fallback.
- Adding an event type to shared routing where old consumers lack a handler.
- Changing event type or discriminator values.
- Changing how dates/times, decimals, or nulls are serialized.
- Increasing payload size beyond broker/consumer limits.
- Changing encryption or compression that old consumers do not understand.

Not every change requires a new event type. An optional field with independent semantics can often be added to the existing contract. Yet when old consumers cannot process safely or meaning changes, introduce a new version or a conversion adapter.

## 22. Workflow for Forward-Compatible Event Changes

When adding to or modifying an event contract, follow this order:

1. List producers, consumers, running versions, and event history needing replay.
2. Identify the fields, enums, or semantics that will change.
3. Classify the change as additive, optional, or breaking.
4. Verify whether old consumers safely ignore new fields and handle unknown values.
5. Add contract tests running new payloads through old consumers.
6. Run schema registry compatibility checks if using a schema-based format.
7. Deploy consumers capable of reading both old and new schemas.
8. Confirm consumers are ready before producers emit new data.
9. Deploy producers and monitor deserialization failures, DLQs, fallback counts, and consumer lag.
10. Keep legacy fields/events throughout the transition period.
11. Test historical event replay and upcasting if needed.
12. Remove old contracts only when consumers, archives, registries, and replay policies no longer depend on them.

Forward compatibility keeps old consumers working when producers emit events under newer schemas. To achieve it, keep existing semantics stable, add optional fields with explicit defaults, handle unknown values intentionally, and test new payloads against old consumers. Combining expand-contract rollouts, contract testing, version metadata, upcasting, and observability lets Spring Modulith application events evolve over time without disrupting modules or services running older versions.
