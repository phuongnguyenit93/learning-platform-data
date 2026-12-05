# Version in the Payload

Events often outlive a single application deployment. A producer may emit an event today, while a consumer reads that event weeks or months later. During that time, the payload structure can change: adding fields, renaming attributes, changing data types, or changing business meaning. If producers and consumers do not agree on how to identify the version, a seemingly small change can break running listeners or make historical data impossible to replay.

A version in the payload tells consumers the structure and data conventions of the event they are receiving. In a Spring Modulith application, this matters both for application events between modules and for integration events externalized to a broker. The event type indicates which event occurred; the schema version indicates which contract the payload must be interpreted under.

This article explains how to design versions in payloads, rules for compatible changes, handling multiple versions in consumers, upcasting old data, phased producer/consumer rollouts, and contract testing so events can be safely read across multiple upgrades.

## 1. Why Does a Payload Need a Version?

Suppose the Order module emits an `OrderPlaced` event with initial data:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderPlaced",
  "orderId": "order-42",
  "total": 125.00
}
~~~

After an upgrade, the producer needs to send `currency` and creation timestamp as well:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "orderId": "order-42",
  "total": 125.00,
  "currency": "VND",
  "occurredAt": "2026-11-25T10:00:00Z"
}
~~~

An old consumer can ignore the new fields if its serializer is configured to be tolerant. However, a new consumer may fail to read an old event if it requires `currency` or `occurredAt`. The problem becomes worse if `total` changes from a decimal number to a string, or if the meaning of `total` shifts from pre-tax total to post-tax total.

Versioning helps consumers select the right interpretation rules and decide whether the payload can be processed directly, transformed, quarantined, or rejected. It also helps operations teams know which contract historical events were created under.

Do not infer the version from deployment dates, Java class names, or the producer application version. A single producer may emit multiple event types and multiple schema versions during a rolling deployment. The version must be attached to the event payload or envelope itself.

## 2. Distinguishing Event Type, Schema Version, and Aggregate Version

These three concepts are frequently confused:

| Field | Question Answered | Example |
|---|---|---|
| eventType | Which business event occurred? | OrderPlaced |
| schemaVersion | Which structural contract does the payload follow? | 1, 2 |
| aggregateVersion | Which state version was the aggregate at when emitting the event? | 17 |

`schemaVersion` changes when the payload contract changes according to the versioning policy. `aggregateVersion` increments with each state change of the aggregate and is typically used to detect out-of-order or missing events. The two values do not substitute for each other.

An envelope may contain:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "occurredAt": "2026-11-25T10:00:00Z",
  "aggregateId": "order-42",
  "aggregateVersion": 17,
  "correlationId": "corr-8f31",
  "causationId": "cmd-778",
  "payload": {
    "orderId": "order-42",
    "total": "125.00",
    "currency": "VND"
  }
}
~~~

The envelope holds shared metadata such as event ID, correlation ID, and version; the payload holds data specific to the event type. The envelope layout must be defined consistently across all producers and consumers.

Even if the event type is already encoded in a topic name, routing key, or header, there should still be a single authoritative convention for identifying the event type. Do not force consumers to guess the event type from multiple inconsistent sources.

## 3. Where Should the Version Be Placed in the Payload?

There are several common approaches:

**Version in the envelope:** `schemaVersion` sits at the top level alongside `eventType` and `eventId`. This is readable and convenient for routers/upcasters because the version can be determined before parsing the detailed payload.

**Version in the individual payload:** each DTO contains a version field. This can fit when payloads are stored and exchanged independently, though it repeats metadata across many events.

**Version in message headers:** the broker message carries a header such as `schema-version`. This is useful for routing or filtering, but headers can be lost when payloads are archived, exported, or replayed through another system. If the version exists only in headers, standalone payload data may no longer be self-describing.

A practical choice is to put the version in the envelope and optionally mirror it in transport headers for broker tooling. If mirrored, enforce that both values always match and specify how consumers handle mismatches.

Java example:

~~~java
public record EventEnvelope<T>(
        UUID eventId,
        String eventType,
        int schemaVersion,
        Instant occurredAt,
        String correlationId,
        String causationId,
        T payload
) {}
~~~

Do not use JPA's `@Version` as a schema version. `@Version` typically serves optimistic locking for entities; `schemaVersion` is the event contract version.

## 4. Choosing a Versioning Strategy

There are multiple ways to represent versions. What matters is choosing a clear convention and applying it consistently.

| Strategy | Example | Best Suited When |
|---|---|---|
| Integer in envelope | schemaVersion: 2 | The system wants a simple version sequence per event type |
| Semantic version | 2.1.0 | You need to distinguish major breaking changes, compatible additions, and metadata fixes |
| Versioned event name | OrderPlacedV2 | Versions have vastly different structures/semantics and need separate routing |
| Schema ID/registry | ID referencing a registered schema | Multiple producers/consumers need centralized schema management |

For JSON payloads in a Spring application, an integer `schemaVersion` per `eventType` is usually easy to operate. If using semantic versioning, clearly define how consumers compare versions and what changes increment major/minor/patch.

Do not use a single global version number across the entire system if each event type evolves independently. `OrderPlaced` can be at version 3 while `PaymentCaptured` remains at version 1. Version is a property of a specific event type contract.

Also, do not increment the version just because the application version changed. Increment it only when the payload contract or semantics require consumers to interpret it under different rules.

## 5. Rules for Compatible Changes

Compatibility has two directions:

- **Backward compatibility:** new consumers can read old payloads.
- **Forward compatibility:** old consumers can read new payloads.

A change can be compatible in one direction but not the other. During rolling deployments, both directions must be considered because producers and consumers may run different versions simultaneously.

### 5.1. Changes That Are Often Compatible

The following changes are generally safer if consumers are designed to be tolerant:

- Adding an optional field.
- Adding metadata that does not alter the meaning of existing fields.
- Adding a new enum value if consumers have an unknown-value branch.
- Adding a field with a clear default for old consumers.

However, adding a field is not automatically compatible. A strict consumer may reject unknown properties; a new consumer may require the new field even though historical events lack it. Verify the actual serializer/deserializer configuration and business rules.

### 5.2. Changes That Are Usually Breaking

The following changes generally require a new version or a controlled migration:

- Removing a field still used by consumers.
- Renaming a field without keeping an alias or legacy mapping.
- Changing a data type, e.g., number to string.
- Changing units, scale, or currency semantics.
- Changing the business meaning of a field even if its name and type stay the same.
- Making an optional field required.
- Changing how null, missing, and empty values are represented.
- Switching timestamps from local time to UTC without updating the contract/documentation.

The fact that a payload still parses does not mean it is business-compatible. For example, keeping `amount` as a decimal while changing it from pre-tax to post-tax can cause consumers to miscalculate without throwing any exception.

## 6. Designing Payloads for Evolution

A good event contract documents data types, meaning, requiredness, and default rules for each field.

Example version 1 DTO:

~~~java
public record OrderPlacedV1(
        UUID orderId,
        BigDecimal total
) {}
~~~

Version 2 adds `currency` and `occurredAt`:

~~~java
public record OrderPlacedV2(
        UUID orderId,
        BigDecimal total,
        String currency,
        Instant occurredAt
) {}
~~~

If a new consumer must read V1 events, it needs explicit transformation rules. Do not arbitrarily assign a default currency if historical data does not guarantee it. If the right value cannot be inferred, the consumer must reject in a controlled way or look up a trustworthy supplementary data source.

Design principles:

- Use field names that clearly express business meaning.
- Choose stable data types independent of internal classes.
- Specify currency, timezone, precision, and units of measurement.
- Distinguish between missing fields, null, and empty strings.
- Mark a field as required only when old producers and historical data can satisfy it.
- Define rules for unknown enum/union values.
- Avoid embedding persistence entities or object graphs in payloads.
- Maintain sample fixtures for every supported version.

For monetary values, send `amount` and `currency` separately, and agree on precision/rounding. For timestamps, prefer timezone-explicit formats such as ISO-8601 UTC. For quantities, state the unit clearly.

## 7. Envelope and JSON Payload Examples

A version 1 event:

~~~json
{
  "eventId": "a9c3a2c4-50c0-4b80-a3e0-2f0b0a9c1010",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-11-25T10:00:00Z",
  "aggregateId": "order-42",
  "aggregateVersion": 1,
  "correlationId": "corr-8f31",
  "payload": {
    "orderId": "order-42",
    "total": 125000
  }
}
~~~

A version 2 event:

~~~json
{
  "eventId": "b7d1d5b4-8e62-4db7-b4c2-5e7a3d0b1002",
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "occurredAt": "2026-11-25T10:00:00Z",
  "aggregateId": "order-42",
  "aggregateVersion": 1,
  "correlationId": "corr-8f31",
  "payload": {
    "orderId": "order-42",
    "total": "1250.00",
    "currency": "VND",
    "pricingBasis": "TAX_INCLUDED"
  }
}
~~~

The example above intentionally illustrates changing the type of `total` and adding `currency`/`pricingBasis`. This is a breaking change, so `schemaVersion` increments. Converting `125000` into the string `"1250.00"` is only valid if the old contract specified `total` in whole units (or minor units) and the new contract specifies a decimal string in the same currency; in practice, document the exact conversion rule rather than inferring from an example.

A consumer can select a decoder based on `eventType` and `schemaVersion`:

~~~java
public OrderPlacedEvent decode(EventEnvelope<JsonNode> envelope) {
    return switch (envelope.schemaVersion()) {
        case 1 -> decodeV1(envelope.payload());
        case 2 -> decodeV2(envelope.payload());
        default -> throw new UnsupportedEventVersionException(
                envelope.eventType(),
                envelope.schemaVersion()
        );
    };
}
~~~

In production, verify `eventType` before dispatching and classify unsupported-version errors to route messages into quarantine/DLQ. Never infinitely retry a payload whose version the consumer does not support.

## 8. Backward Compatibility and Tolerant Readers

Consumers should generally tolerate additive changes that do not affect their logic. With JSON/Jackson, you can configure a DTO to ignore unknown properties if the contract policy permits:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderPlacedPayload(
        UUID orderId,
        BigDecimal total
) {}
~~~

A tolerant reader configuration lets old consumers read payloads with added fields. However, it does not solve missing required fields, data type changes, or semantic changes.

Do not ignore all deserialization errors blindly. If a payload is missing `orderId` or `total` needed by the consumer, the message must be rejected in a controlled manner. Distinguish unknown fields (safe to ignore) from missing required fields (a contract error).

For enums, you can define `UNKNOWN`/`OTHER` or a fallback branch. Still, a fallback is safe only if the consumer knows how to handle the new value without corrupting business state. If an unknown payment status cannot be handled safely, quarantine the message instead of mapping it to a seemingly valid default status.

## 9. Forward Compatibility and Producer/Consumer Rollouts

Forward compatibility allows old consumers to continue reading new payloads. This is useful during rolling deployments when a producer is upgraded ahead of some consumers.

To improve compatibility:

- Consumers ignore unknown fields when those fields do not affect their logic.
- Producers do not immediately delete old fields right after emitting new ones.
- Consumers do not assume an enum only contains known values if the contract allows extension.
- New fields are relied upon for mandatory logic only after all relevant consumers support them.
- Test old consumers against new payloads prior to rollout.

For breaking changes, use a multi-phase rollout:

1. Release consumers capable of reading both old and new versions.
2. Verify that the new consumers run reliably on old-version payloads.
3. Deploy producers to start emitting the new version.
4. Monitor decode rates, contract errors, and DLQs.
5. Wait out the retention/replay window or finish processing old-version events.
6. Remove old decoders only after proving no data remains to be read.

If producers and consumers cannot be upgraded simultaneously, maintain a compatibility window long enough for deployments, backlogs, and replays.

## 10. Upcasting: Converting Old Payloads to a New Internal Model

Upcasting is the process of transforming an event from an older schema version into the new representation used by the current consumer. Instead of forcing every business handler to deal with multiple payload structures, an adapter decodes the old version and maps it to a canonical internal model.

~~~text
Payload V1 ----> Decoder V1 ----+
                               +----> Current OrderPlaced model ----> Handler
Payload V2 ----> Decoder V2 ----+
~~~

Example:

~~~java
OrderPlacedEvent upcastV1(OrderPlacedV1 oldEvent) {
    return new OrderPlacedEvent(
            oldEvent.orderId(),
            oldEvent.total(),
            currencyForLegacyOrder(oldEvent.orderId()),
            oldEvent.occurredAt()
    );
}
~~~

This example is only valid if `currency` and `occurredAt` can be determined reliably. If that data is unavailable, do not fabricate defaults just to make the event parse.

An upcaster should be:

- Deterministic: the same payload/version yields the same result.
- Non-destructive: never overwrites original data.
- Covered by test fixtures for every legacy version.
- Safe to re-run during replay.
- Separated from business decision logic.
- Explicit when throwing errors if safe conversion is impossible.

With multiple sequential versions, you can chain V1 to V2 to V3 or convert each legacy version directly to the current model. Choose the approach that keeps complexity and test coverage manageable. Do not let upcaster chains grow indefinitely without a deprecation policy for old versions.

## 11. Versioning in Spring Modulith

Spring Modulith uses application events for communication between modules in the same application. When modules are built and deployed together, event class changes can be updated synchronously, yet that does not eliminate the need for contract management.

Key principles:

- Place events in an API package that receiving modules are allowed to depend on.
- Do not use JPA entities or implementation classes as payloads.
- If events are persisted, replayed, or externalized, establish a contract interpretable independently of the current code version.
- If multiple modules or consumers deploy independently, manage payload versions explicitly.
- The Event Publication Registry tracks publications to listeners; it is not automatically a schema registry or a long-term event store.

Example of an Order module publishing an internal event and an adapter mapping it to an integration envelope:

~~~java
public record OrderPlaced(
        UUID orderId,
        BigDecimal total,
        long aggregateVersion
) {}

@Component
class OrderIntegrationMapper {

    EventEnvelope<OrderPlacedPayloadV2> toIntegrationEvent(
            OrderPlaced event,
            UUID eventId,
            String correlationId
    ) {
        return new EventEnvelope<>(
                eventId,
                "OrderPlaced",
                2,
                Instant.now(),
                correlationId,
                null,
                new OrderPlacedPayloadV2(
                        event.orderId(),
                        event.total().toPlainString(),
                        "VND"
                )
        );
    }
}
~~~

This illustrates an adapter boundary; it is not mandatory to add `schemaVersion` to every internal application event if modules always upgrade together and payloads are not persisted under long-term contracts. However, integration events sent through a broker require explicit versioning because producers and consumers have independent deployment lifecycles.

When using Spring Modulith externalization, verify the mapping API and serialization behavior of your exact library version. Do not assume the framework automatically upgrades payloads or guarantees compatibility across every schema version.

## 12. Event Versioning and Historical Replay

Replay can read events stored before a new schema was deployed. Consumers need to know the original version and transform them using the same rules applied during live processing.

Checklist items:

- Does the storage source persist `schemaVersion` alongside the payload?
- Is the original event ID preserved during replay?
- Can upcasters read all versions still within the retention window?
- Are consumers idempotent to avoid re-applying side effects?
- Does the replay attach a separate `recoveryRunId` for observability?
- If an event cannot be upcast, is there a quarantine/manual repair workflow?

Do not mutate historical payloads in place just to fit new code. Keeping the original payload supports auditing and allows re-running with a different decoder. Upcasting should happen at read time or within a separately managed migration.

Spring Modulith's Publication Registry serves delivery state tracking for listeners and does not by default retain the entire history of completed events. If long-term replay is required, use an event store, outbox archive, or storage source with suitable retention.

## 13. Schema Registry and Schema Contracts

In systems with multiple producers and consumers, a schema registry can manage registered schemas, IDs/versions, compatibility policies, and change history. Formats such as Avro, Protobuf, or JSON Schema can be used depending on the ecosystem.

A schema registry helps:

- Validate that producers do not emit payloads violating the schema.
- Check compatibility before publishing a new schema.
- Allow consumers to look up schemas by ID/version.
- Store schema history and support multiple consumers.
- Reduce manual copying of DTOs or schemas across repositories.

However, a schema registry does not replace business testing. Two payloads can share the same schema yet have different semantics. Review field meanings, units, invariants, and how consumers handle unknown values.

If the system does not yet need a centralized registry, you can start with versioned schema files in source control, payload fixtures, and contract tests. What matters is that schemas have clear ownership, a change process, and an explicit compatibility policy.

## 14. Testing Payload Versions

Each supported version needs its own fixtures and tests. A test suite should cover:

| Scenario | What to Verify |
|---|---|
| Consumer reads current version | Decodes payload properly and constructs internal model |
| Consumer reads old version | Upcasts to current model according to rules |
| Payload has unknown new field | Tolerant reader ignores it if contract permits |
| Payload misses required field | Rejects explicitly and routes to proper error handling |
| Enum has new value | Safe fallback or quarantine |
| Unsupported schemaVersion | No infinite retries; logs event type/version clearly |
| Field changes type | Old/new version decoders do not confuse them |
| Field changes semantics | New version and conversion logic are tested |
| Replay old event | Preserves eventId and deduplicates properly |
| Producer/consumer rolling deploy | Supported version combinations operate concurrently |
| Envelope header differs from payload version | Detects mismatch and handles explicitly |
| Upcaster run multiple times | Deterministic result without mutating original data |

Decoder test example:

~~~java
@Test
void decodesVersionOnePayload() {
    EventEnvelope<JsonNode> envelope =
            fixtureReader.read("order-placed-v1.json");

    OrderPlacedEvent event = decoder.decode(envelope);

    assertThat(event.orderId()).isEqualTo(UUID.fromString(
            "8c1f7b1b-5b70-4f6a-a5d4-6fca2f5c8d77"
    ));
}
~~~

Beyond decoder unit tests, integration tests through the actual message converter or application adapter are needed to prove headers, envelopes, and serializers preserve the version accurately.

Do not test only payloads produced by the current producer. Consumers must be tested against fixtures of supported older versions, since those are the payloads that will appear in backlogs or replays.

## 15. Observability and Operations by Version

When multiple schema versions exist, metrics and logs must reveal which versions are being emitted and which are being rejected by consumers.

Fields to record:

- eventType.
- schemaVersion.
- eventId.
- aggregateId and aggregateVersion.
- correlationId and causationId.
- producer/service name.
- consumer/listener name.
- decode/upcast outcome.
- error category and retry attempt.

Metrics can track event counts by `eventType`/`schemaVersion`, decode failure rates, upcast counts, DLQ counts, and backlog age per consumer. Do not use `eventId` or `correlationId` as metric labels due to very high cardinality; detailed IDs belong in logs and traces.

When releasing a new version, monitor the percentage of consumers supporting it and the count of remaining legacy-version messages. Retire old decoders only when backlogs, retention, and replay policies prove they are no longer needed.

## 16. Common Pitfalls in Payload Versioning

**Using the application version as the schema version.** One application can emit many event types, each evolving independently. The version must belong to the event type contract.

**Confusing schemaVersion with aggregateVersion.** Schema version describes payload structure; aggregate version describes the change sequence of an aggregate.

**Placing the version only in message headers.** When payloads are archived or replayed, headers can be stripped. Keep the version inside the envelope or durable storage.

**Adding required fields without defaults or migration.** New consumers may fail to read old events. Provide an upcaster or compatibility strategy.

**Changing field meaning while keeping the same version.** The payload parses, yet the consumer computes wrong results. Semantic changes must be managed as contract changes.

**Silently ignoring unknown enum values.** New values can carry important business meaning. Use an intentional fallback or quarantine.

**Testing only the latest version.** Replays and backlogs still contain legacy payloads. Keep fixtures and tests for every supported version.

**Mutating historical payloads in place.** This destroys auditability and reproducibility. Preserve original payloads and upcast at read time or via controlled migrations.

**Infinitely retrying unsupported versions.** Permanent contract errors will not self-heal. Route to quarantine/DLQ and alert.

**Assuming Spring Modulith automatically manages schema evolution.** Application event publication and schema registries are distinct responsibilities. Design versioning into event contracts and adapters.

## 17. Process for Releasing a New Payload Version

When an event contract must change, follow this sequence:

1. Identify the event type, consumers, and currently supported versions.
2. Classify the change as additive or breaking, both structurally and semantically.
3. Update schemas/fixtures and contract documentation.
4. Write decoders/upcasters for old versions if new consumers must read historical data.
5. Deploy consumers capable of reading both old and new versions.
6. Verify new consumers handle old fixtures and new payloads.
7. Deploy the producer emitting the new version according to the rollout plan.
8. Monitor decode errors, upcast rates, DLQs, and backlogs.
9. Deprecate support for the old version only after the retention/replay window expires and evidence shows no producer/consumer still depends on it.
10. Record the compatibility decision and deprecation timestamp.

The version in a payload is part of the event contract and must be managed like an API between modules or services. With Spring Modulith, application events enable modules to communicate across clear boundaries; integration adapters are responsible for packaging the schema version when events leave the process. When versioning, compatibility, upcasting, replay, and contract tests are designed together, producers and consumers can upgrade independently while still reading historical events in a controlled manner.
