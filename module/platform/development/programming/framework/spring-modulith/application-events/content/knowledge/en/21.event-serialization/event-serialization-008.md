# Schema evolution

An application event is a data contract between the publishing module and receiving modules. When business requirements change, event structures often change too: adding fields, renaming properties, changing data types, or splitting one event into multiple smaller events. These changes can prevent old consumers from reading new payloads, or prevent publications persisted by a previous version from being deserialized after an application upgrade.

Schema evolution is the practice of managing those changes over time so producers and consumers can be deployed independently, stored messages remain readable, and business semantics do not shift unexpectedly. With Spring Modulith, you must consider both application events stored in the Event Publication Registry and events externalized to a broker. The two paths may use different serializers and data lifecycles, yet both require a clear compatibility strategy.

## 1. Why do event schemas need to evolve?

Suppose the `orders` module emits `OrderPlaced` with the fields `orderId`, `occurredAt`, and `totalAmount`. The inventory module only needs `orderId`; the analytics module also uses the timestamp and order amount. Over time, business requirements call for storing the sales channel, currency code, or discount details.

If you modify the event structure directly without considering consumers, a new release can break modules or services still running an older version. The issue also surfaces when events are persisted durably: a publication emitted by an earlier version may be reprocessed after the application has upgraded. The new consumer must understand old payloads for as long as those payloads remain in existence.

Schema evolution helps answer these questions:

- Can a new producer emit events that old consumers can still read?
- Can a new consumer read events emitted by an old producer?
- Can the structure change while preserving business semantics?
- How long do old publications or messages still need to be retried, replayed, or audited?
- When an incompatible change is unavoidable, what is the migration path and when is support for the old version retired?

A structurally compatible schema can still be semantically incompatible. For example, the `totalAmount` field stays a decimal number yet shifts meaning from pre-tax total to post-tax total. Old consumers may deserialize successfully yet compute wrong results. Therefore, an event contract must document data types, semantics, units of measurement, nullability rules, and business invariants.

## 2. Decoupling event contracts from the domain model

The domain model is designed to protect rules and behavior inside a module. The event contract is designed so receiving modules or systems understand an event that occurred. The two models are related, yet do not necessarily share the same structure or rate of change.

Do not emit a JPA entity or managed aggregate directly as an integration payload. Entities can contain lazy relationships, internal fields, uncommitted state, or structures that change alongside database migrations. External consumers must not depend on those details.

Define an explicit, immutable event DTO containing only the necessary data:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        Instant occurredAt,
        BigDecimal totalAmount) {
}
```

The source module can map the aggregate to the event DTO at publication time:

```java
@Transactional
public void placeOrder(OrderRequest request) {
    Order order = orders.save(Order.create(request));

    events.publishEvent(new OrderPlaced(
            order.getId(),
            clock.instant(),
            order.totalAmount()));
}
```

The code snippet illustrates the data boundary: the event holds the minimal snapshot consumers need. Types such as `Order`, `OrderRepository`, `OrderRequest`, and `clock` belong to the application's business implementation.

When an event serves only internal listeners, the DTO can reflect coordination needs between modules within the same application. When an event is externalized, it becomes an integration contract with external systems and requires stricter stability management: event name, schema, version, access permissions, retention, and change notification processes.

## 3. Schema versions and event envelopes

Do not infer the contract version solely from the application version or Java class version. An application may be upgraded many times without the event contract changing; conversely, a contract can change while the application stays on the same release version.

For events exchanged over a broker or stored as enveloped payloads, metadata can be represented like this:

```json
{
  "eventId": "5c3e9b0d-6a74-4d3d-9a63-8f3c8a3e2f10",
  "eventType": "orders.order-placed",
  "schemaVersion": 2,
  "occurredAt": "2026-11-25T10:15:30Z",
  "producer": "orders",
  "correlationId": "f1b7d5d0-6e4f-4f7a-a8b5-4f3e1d3a0b22",
  "data": {
    "orderId": "e2a1c5a4-3d62-4d0e-8e65-2a7a2c7a9c10",
    "totalAmount": 149.90,
    "salesChannel": "WEB"
  }
}
```

This envelope is an application-defined contract pattern, not a structure automatically generated by Spring Modulith. `eventId` identifies the logical publication; `eventType` identifies the event kind; `schemaVersion` indicates the payload structural version; `occurredAt` is the business occurrence timestamp; `correlationId` links steps within a processing flow.

Keep concepts distinct:

| Concept | Question answered |
| --- | --- |
| Application version | Which software version is running? |
| Event type | Which kind of business event is this? |
| Schema version | Which contract structure does the payload follow? |
| Event ID | Which logical emission is this, and how is it deduplicated? |
| Correlation ID | Which overall business flow or request does the event belong to? |

If the system uses a broker schema registry, subjects and versions are managed under that registry's rules. If only storing application events in an internal database, the application may need version metadata or a matching payload recognition mechanism in the serializer/upcaster. Do not assume that adding a `schemaVersion` field to a DTO automatically makes every serializer or the Event Publication Registry handle migrations for you.

## 4. Compatibility levels

When producers and consumers are deployed at different times, the new schema must remain compatible with old data or old consumers depending on deployment order. Three common concepts are backward, forward, and full compatibility.

| Compatibility type | Meaning | Common scenario |
| --- | --- | --- |
| Backward | Consumers using the new schema can read data written under the old schema. | Upgrading consumers first while old producers are still emitting events. |
| Forward | Consumers using the old schema can read data written under the new schema. | Upgrading producers first while old consumers are still running. |
| Full | Satisfies both backward and forward compatibility. | Rolling deployments or multiple producers/consumers running mismatched versions during transition. |

These definitions describe the relationship between writer schema and reader schema. Compatibility validation details depend on the format and tooling. JSON Schema, Avro, and Protobuf follow different rules; a change accepted in one format may be unsafe in another.

For example, with JSON: a new consumer can accept old payloads missing `salesChannel` by assigning a sensible default value. Old consumers can usually ignore new fields if parser settings and schema validation permit unknown properties. If old consumers reject unknown fields or require an exact fixed set of fields, adding a field can break compatibility.

Do not pick a compatibility mode by name alone. Verify reading directions, validation rules, default values, nullability, enums, and business semantics. Run contract tests against real payloads of all supported versions.

## 5. Common changes and risk levels

### Adding an optional field

This is typically a low-risk change if old consumers ignore unknown fields and new consumers handle payloads without that field. Clarify the meaning when the field is absent.

Example new schema adding `salesChannel`:

```json
{
  "orderId": "e2a1c5a4-3d62-4d0e-8e65-2a7a2c7a9c10",
  "occurredAt": "2026-11-25T10:15:30Z",
  "totalAmount": 149.90,
  "salesChannel": "WEB"
}
```

The new consumer must be able to read old payloads lacking `salesChannel`. The field can be modeled as optional or assigned `UNKNOWN` when absent, provided `UNKNOWN` is valid in business terms. Do not fall back to a guessed default like `WEB` without supporting evidence.

### Removing a field

Removing a field can break old consumers still reading that field. Before removing it, stop using the field across all supported consumers, measure usage if telemetry is available, and wait out the required retention/replay window. Only then remove the field from the producer and schema.

### Renaming a field

Renaming is usually equivalent to removing the old field and adding a new one. With JSON, old consumers will not understand the new name automatically. You can run a transition phase emitting both fields, have consumers read both names, and retire the old field once all consumers have upgraded. Avro provides reader aliases supporting some renames; Protobuf preserves field numbers across source-level renames, though you must still check impacts on generated code and consumer languages.

### Changing a data type

Changing `totalAmount` from number to string, or from integer to decimal with new rounding rules, can break parsers and alter meaning. Add a new field with a clear name and unit, migrate consumers gradually, and only then retire the old field. If changing units, document scale and currency; never change types without conversion rules.

### Adding an enum value

Old consumers may not recognize a new enum value. With JSON, a parser may reject values outside the declared enum. Consider representing enums in a way that tolerates unknown values, provides an `UNKNOWN` branch, or applies controlled fallback handling. Never automatically map an unknown value to a high-impact business state such as `CANCELLED`.

### Changing semantics

Changing field semantics is often more dangerous than structural changes. If `totalAmount` changes from pre-tax to post-tax, create a new contract or a new field with a name expressing the exact meaning. Do not reuse an old field name with a different meaning just to avoid schema changes.

## 6. Example: evolving OrderPlaced from v1 to v2

The initial version has only order ID, timestamp, and total amount:

```json
{
  "eventType": "orders.order-placed",
  "schemaVersion": 1,
  "data": {
    "orderId": "e2a1c5a4-3d62-4d0e-8e65-2a7a2c7a9c10",
    "occurredAt": "2026-11-25T10:15:30Z",
    "totalAmount": 149.90
  }
}
```

Version 2 adds the sales channel. The new field may be absent in v1 payloads:

```json
{
  "eventType": "orders.order-placed",
  "schemaVersion": 2,
  "data": {
    "orderId": "e2a1c5a4-3d62-4d0e-8e65-2a7a2c7a9c10",
    "occurredAt": "2026-11-25T10:15:30Z",
    "totalAmount": 149.90,
    "salesChannel": "WEB"
  }
}
```

The v2 consumer should explicitly define how to handle receiving v1. For instance, if the sales channel is unknown, the consumer might use `UNKNOWN` for classification reporting; if business logic strictly requires knowing the channel to calculate taxes, it must reject or route to manual handling rather than guessing.

A transformation layer can normalize old payloads into the new internal structure before deserialization:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

class OrderPlacedUpcaster {

    ObjectNode toCurrentSchema(JsonNode payload) {
        ObjectNode current = payload.deepCopy();
        JsonNode version = current.get("schemaVersion");

        if (version != null && version.asInt() == 1) {
            ObjectNode data = (ObjectNode) current.get("data");
            if (!data.has("salesChannel")) {
                data.put("salesChannel", "UNKNOWN");
            }
            current.put("schemaVersion", 2);
        }

        return current;
    }
}
```

This is an illustrative example of a simple JSON upcast step. Production code must check for null/wrongly typed payloads, reject unsupported versions, avoid mutating persisted original payloads, chain versions explicitly, and test missing or malformed inputs. The `UNKNOWN` value is only appropriate if business rules allow it.

## 7. Upcasting and transforming old payloads

Upcasting transforms a payload from an old schema to the current representation when reading. It is useful when an application needs to retain readability of historical messages without forcing every consumer to carry logic for all old versions.

A transformation chain can look like this:

```mermaid
flowchart LR
    V1[Payload v1] --> U12[Upcaster v1 to v2]
    V2[Payload v2] --> U23[Upcaster v2 to v3]
    U12 --> V2N[Normalized v2]
    V2N --> U23
    U23 --> V3[Current schema v3]
    V3 --> C[Current consumer model]
```

Each upcaster should perform a small, independently testable, and deterministic transformation: the same input payload must always yield the same output payload. Avoid calling external services or querying time-varying data inside an upcast step, because during replay the outcome could differ from the initial run.

Two common organizational styles exist:

- **Upcast on read:** keep the original payload intact and transform on the read path. This preserves original data, fitting cases requiring auditing or multiple consumers with distinct needs.
- **Stored data migration:** convert old payloads into the new format in a controlled batch. This can simplify consumers, yet requires backups, record count verification, rollback capability, and an audit trail of the transformation.

With the Event Publication Registry, incomplete publications can remain after deploying a new application version. Ensure the serializer or transformation layer can still read previously stored payloads. Never delete old publications simply because an event class was renamed or a package was refactored.

## 8. Compatible rollouts using the expand-contract strategy

A safe rollout approach expands reading capability first, then changes emitted data, and finally removes old structures.

```mermaid
flowchart TD
    A[1. Expand consumer: read both v1 and v2] --> B[2. Expand producer: emit v2 or both fields]
    B --> C[3. Observe old consumers and v1 payloads]
    C --> D{Any consumer still needs v1?}
    D -->|Yes| C
    D -->|No| E[4. Stop emitting old structure]
    E --> F[5. Retention/replay window ends]
    F --> G[6. Remove v1 reader code and old upcasters]
```

Typical sequence:

1. **Expand consumer:** deploy consumers that understand both old and new payloads. For new fields, define defaults/fallbacks and test them.
2. **Expand producer:** begin emitting the new schema or emitting both old and new fields during the transition period.
3. **Observe:** monitor consumer versions, deserialization errors, ratio of old payloads, and incomplete publication counts.
4. **Contract producer:** stop emitting the old field or event once old consumers have been retired.
5. **Retain compatibility:** preserve the ability to read old payloads at least as long as messages, publications, backups, and replays still need them.
6. **Contract consumer:** remove old compatibility code only when no readable data remains and operational evidence confirms it.

If producer and consumer belong to different teams or systems, publish schema support deadlines, deprecation schedules, and compatibility verification steps. A breaking change requires a new version/event type or an agreed transition period.

## 9. Renaming classes, packages, and event types

In Java applications, renaming a class or package can affect stored payloads if the serializer stores Java type information or relies on class names to reconstruct objects. This is especially important for pending publications in the Event Publication Registry: an event published by an earlier version might only be deserialized when a listener retries after a deployment.

Principles:

- Keep old event classes and packages for as long as old publications need to be read, if the serializer depends on type names.
- If renaming is required, provide a compatible mapping/serializer or a tested payload migration workflow.
- Maintain constructors, fields, or custom deserialization logic matching stored payloads, depending on the serializer in use.
- Decouple external event contracts from internal Java class names; public event types should be stable identifiers managed by the application.
- Never use Java class names as long-term integration contracts when multiple independent systems consume the events.

Java serialization, Jackson JSON, and broker serializers follow different compatibility rules. `serialVersionUID` only applies to Java native serialization; it does not solve rename/type compatibility for every serializer. Before modifying an event class, identify the actual serializer configured for the publication registry and externalization.

## 10. Schema Registry and data formats

When events are externalized over Kafka or another broker, an organization may use a schema registry to manage schemas and validate compatibility before producers emit data. Common formats:

| Format | Characteristics | Evolution notes |
| --- | --- | --- |
| JSON / JSON Schema | Human-readable, convenient for HTTP and multi-language integration. | Explicitly specify required, optional, additional properties, formats, and default behavior. |
| Avro | Schema decoupled from payload, supports writer/reader schema resolution. | Field defaults and aliases play a crucial role when reading old data. |
| Protocol Buffers | Compact encoding, schema with stable field numbers. | Never reuse deleted field numbers; use `reserved` for old numbers/names. |

Protobuf example:

```proto
syntax = "proto3";

message OrderPlaced {
  string order_id = 1;
  string occurred_at = 2;
  double total_amount = 3;
  string sales_channel = 4;
}
```

When removing a field, preserve its used number and name in a `reserved` declaration:

```proto
message OrderPlaced {
  reserved 3;
  reserved "total_amount";

  string order_id = 1;
  string occurred_at = 2;
  string sales_channel = 4;
}
```

Never reassign a previously published field number to a new meaning. Old consumers may still encounter payloads carrying that field number and misinterpret the data. Across all formats, a schema registry is a tool for checking contracts; it does not replace event design, business testing, or versioning policies.

A Kafka Schema Registry (if used) is a separate component of broker architecture. Spring Modulith's Event Publication Registry tracks application event delivery to transactional listeners. The two registries serve distinct purposes; do not confuse persisting internal publication state with managing schemas of externalized messages.

## 11. Schema evolution for internal application events

Internal events are typically stored or processed within the lifecycle of the same application, yet they can still cross deployment boundaries. When using a persistent Event Publication Registry, publications are recorded for recovery if a listener has not completed. After an application upgrade, old payloads may be read by the new serializer or listener.

To protect readability:

- Keep event DTOs stable when possible; prefer adding optional fields with clear default rules.
- Avoid changing types or reusing field names with different meanings.
- Define the maximum duration a publication can stay pending and retention/cleanup policies.
- Test deserializing payloads generated by previous versions.
- When renaming packages or classes, test against real stored payloads or representative fixtures.
- Remove old compatibility code only after the retry/replay window expires and you verify no readable payloads remain.

If the application does not have a persistent registry or does not retain event payloads across deployments, some historical risks may be lower. Nevertheless, inter-module contracts still need compatibility during rolling deployments, when multiple instances of the same application run different versions simultaneously.

## 12. Managing deprecated events

An old schema should not be removed merely because producers stopped emitting it. Messages can remain in broker retention, DLTs, backups, archives, or publication databases. An end-of-life policy for event contracts is needed.

A retirement process may include:

1. Announce the deprecated event type/schema version and target sunset date.
2. Identify dependent producers, consumers, consumer groups, topics, and stored data.
3. Migrate consumers to the new schema, monitoring metrics and logs to confirm zero legacy traffic.
4. Drain DLTs, pending publications, and data requiring replay.
5. Ensure backups or archives remain restorable if retention obligations exist.
6. Remove old parsers/upcasters after the agreed grace period expires.

If an old event cannot be read, route it to a controlled investigation or dead-letter flow and preserve the original payload. Never silently drop messages or mark publications completed just to clear a backlog.

## 13. Testing schema compatibility

Schema testing must run at multiple levels:

- **Schema validation:** sample payloads conform to the published schema, including required, optional, enum, and format rules.
- **Backward compatibility:** new consumers read payloads from old producers.
- **Forward compatibility:** old consumers handle new payloads within the chosen guarantee level.
- **Upcasters:** each old version transforms accurately and deterministically into the current model.
- **Semantic compatibility:** values, units, nullability, and business rules are not misinterpreted.
- **Stored publications:** persisted event payloads from prior versions can be deserialized and listeners can complete.
- **Rolling deployment:** producers and consumers on different versions operate together cleanly during transition.
- **Unknown versions:** consumers reject or route to manual handling observably when encountering unsupported schema versions.

Store JSON fixtures for each version in the contract test suite. On every event change, run current consumers against all supported fixtures. With Avro or Protobuf, add automated compatibility checks to the build pipeline or schema release workflow.

Do not merely test that a payload deserializes successfully. Verify that the listener produces the right business state, especially for monetary fields, order statuses, timestamps, and enum values.

## 14. Observing and operating schema versions

To troubleshoot compatibility issues, logs and metrics should expose event type and schema version. You can monitor:

- Event counts by `eventType` and `schemaVersion`.
- Deserialization or validation error rates by producer/consumer version.
- Payloads requiring upcasting and upcaster errors.
- Age of pending publications and retry counts.
- Messages routed to DLT due to unsupported schemas.
- Consumer groups or modules still reading old versions.

When logging events, prefer metadata and correlation IDs. Payloads may contain customer information, transaction values, or internal data. Enforce access controls, mask sensitive fields, and set appropriate log retention.

A dashboard showing only new event counts is not enough to conclude an old schema has vanished. Monitor backlogs, retries, DLTs, and replay flows as well. Dropping support is only safe once those data sources are drained or explicit readability commitments are met.

## 15. Common mistakes

- Modifying event DTOs alongside domain models without checking dependent consumers.
- Renaming or changing field types directly in a single release without a transition phase.
- Using semantically wrong default values just to make deserialization pass.
- Assuming JSON parsers always ignore unknown fields or always accept missing fields.
- Renaming Java classes/packages without checking serializers and old publications.
- Deleting upcasters right after producers stop emitting old schemas while brokers or registries still hold old payloads.
- Confusing application version, event type, and schema version as one concept.
- Treating a broker's schema registry and Spring Modulith's Event Publication Registry as the same component.
- Checking structural compatibility while overlooking changes in business semantics.

## Design and release checklist

- [ ] Event contract is an explicit, immutable DTO decoupled from persistence entities.
- [ ] Event type and schema version follow stable conventions.
- [ ] Every field documents its meaning, type, unit, nullability, and default rule.
- [ ] Schema changes have been evaluated for backward/forward compatibility per format in use.
- [ ] New consumers can read old payloads throughout the support window.
- [ ] New producers do not break old consumers during rolling deployments.
- [ ] Upcasters or migrations are tested and preserve original payloads when needed for auditing.
- [ ] Event Publication Registry's serializer can read publications created by prior versions.
- [ ] Broker Schema Registry (if present) is configured with the right compatibility mode.
- [ ] Telemetry covers schema versions, deserialization errors, upcasts, retries, and DLTs.
- [ ] Retention and end-of-life policies are in place before removing support for old schemas.

Schema evolution is part of reliable inter-module communication. When event contracts are managed independently from internal code, consumers can read multiple versions, and old payloads stay compatible for as long as needed, a Spring Modulith application can evolve its business logic without disrupting event delivery and processing.
