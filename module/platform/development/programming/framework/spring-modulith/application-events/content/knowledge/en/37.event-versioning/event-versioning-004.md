# Legacy Consumers

In a system using Spring Modulith, a producer module can be deployed before a consumer module. When events are externalized via Kafka, RabbitMQ, or another transport, a new producer may emit messages while one or more consumers are still running an older version. Messages can sit in a broker for hours, a consumer may be paused for maintenance, or another team may deploy on its own schedule. Therefore, event contract changes must account for legacy consumers still reading new messages.

A legacy consumer (old consumer) is a consumer version that has not yet been updated to understand new changes in an event contract. A seemingly minor change on the producer side, such as renaming a field, adding an enum value, or changing currency units, can cause a legacy consumer to fail parsing or silently process business logic incorrectly. The goal of event versioning is to allow producers and consumers to deploy independently while maintaining a compatible contract during the transition period.

Within the scope of `SPRING_MODULITH_APPLICATION_EVENTS`, internal events between modules must be separated from integration events sent across deployment boundaries. Internal application events can be refactored alongside the application if all modules are built and deployed together; integration events must be treated as public contracts with versions, compatibility rules, and a deprecation plan for legacy consumers.

## Objectives

After this article, you will be able to:

- Identify risks when a new producer sends events to a legacy consumer.
- Distinguish backward compatibility, forward compatibility, and full compatibility.
- Design additive changes so legacy consumers continue processing.
- Handle new fields, renamed fields, new enums, and semantic changes.
- Use stable integration DTOs and version/schema metadata.
- Apply expand-contract to upgrade producers and consumers in phases.
- Test new payloads against legacy consumers and manage backlogs during transitions.
- Distinguish schema compatibility from Spring Modulith's Event Publication Registry.

## 1. Why Are Legacy Consumers a Problem?

Suppose a producer emits an `OrderConfirmed` event to a warehouse consumer. The initial version has the payload:

```json
{
  "eventId": "evt-1001",
  "orderId": "ord-42",
  "sku": "SKU-42",
  "quantity": 2
}
```

In a subsequent release, the producer adds the target warehouse:

```json
{
  "eventId": "evt-1001",
  "orderId": "ord-42",
  "sku": "SKU-42",
  "quantity": 2,
  "warehouseCode": "HCM-01"
}
```

A legacy consumer can keep processing if its parser ignores unknown fields and its business logic does not require that field. However, if the producer renames `quantity` to `requestedQuantity`, the legacy consumer may fail to read the quantity. If the producer changes the meaning of `quantity` from "number of items" to "number of cartons", the legacy consumer may parse it successfully yet create an incorrect reservation.

Risks do not come solely from parsing failures. A legacy consumer may:

- Fail deserialization because a required field was removed or changed type.
- Fail to understand a new enum value and reject the message.
- Apply an incorrect default value when a new field is absent in an old payload.
- Misinterpret units, rounding rules, or altered business meanings.
- Fail to verify the schema version or not support a new event type.
- Reprocess an old message after being upgraded and produce a different outcome than before.

Because messages can reside in a broker or be retried after a producer deployment, compatibility must be evaluated for both new and old payloads as well as the consumer versions actually running.

## 2. Distinguishing Compatibility Types

Compatibility terms describe schema readability between producers and consumers across different points in time. Align on perspective before choosing a policy.

| Compatibility Type | Common Meaning | Typical Scenario |
|---|---|---|
| Backward compatibility | New consumers can read messages produced under the old schema | Consumers are upgraded before producers |
| Forward compatibility | Legacy consumers can read messages produced under the new schema | Producers are upgraded before consumers |
| Full compatibility | New and old schemas can read each other's messages per format rules | Either side deploys in flexible order |

For the legacy consumer scenario, the central question is forward compatibility: can a new producer emit a new payload that legacy consumers still understand and process accurately? The answer depends on the serialization format, parser configuration, and consumer business logic.

JSON does not define a complete compatibility policy on its own. One parser may ignore unknown fields, while another may reject them. Avro, Protobuf, and schema-backed formats provide stricter compatibility rules, yet still require configuration and verification under the system's schema evolution policy. Do not infer compatibility merely from a payload being JSON or from a simple deserialization test passing.

## 3. Safety Principles When Producers Change Events

While legacy consumers still exist, prefer changes that do not alter how legacy consumers interpret the payload.

Changes that are generally safer:

- Adding an optional field with a sensible default in new consumers.
- Adding metadata that does not change the meaning of existing fields.
- Extending descriptive details or trace metadata that legacy consumers can ignore.
- Creating a new event type for new business behavior while keeping the old event for legacy consumers during transition.

Changes that risk breaking legacy consumers:

- Deleting or renaming a field currently used by consumers.
- Changing the data type, format, or unit of a field.
- Changing business meaning while keeping the same field name.
- Adding an enum value for which legacy consumers have no handling branch.
- Turning a nullable field into a required one that old producers do not send.
- Changing nested object structures or numeric/date-time representations.

Key rule: an additive change is safe only if legacy consumers truly ignore new fields and do not rely on a closed schema. At the same time, new fields must not alter how existing fields are interpreted. If legacy parsers or contracts reject unknown fields, test explicitly or introduce a new event version instead of assuming consumers will ignore them.

## 4. Adding New Fields Without Breaking Legacy Consumers

Suppose the old event only has `orderId` and `quantity`. The producer wants to add `warehouseCode` to support warehouse routing. The safe change is usually to keep existing fields untouched, add the new field as optional, and define clear behavior when consumers do not yet know that field.

```java
import java.util.UUID;

public record OrderConfirmedV2(
    UUID eventId,
    UUID orderId,
    String sku,
    int quantity,
    String warehouseCode
) {}
```

When using JSON with Jackson, consumers can allow ignoring unknown fields:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.util.UUID;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderConfirmedV1(
    UUID eventId,
    UUID orderId,
    String sku,
    int quantity
) {}
```

The `@JsonIgnoreProperties(ignoreUnknown = true)` annotation illustrates a tolerant reader policy for Jackson. Verify your application's actual `ObjectMapper` configuration; global settings or custom deserializers can alter behavior. Ignore unknown fields only when doing so is business-safe. If the new field carries information essential for correct processing, ignoring it does not provide true compatibility.

If new consumers also need to handle old messages lacking `warehouseCode`, use a nullable type or a meaningful default value:

```java
String effectiveWarehouse = event.warehouseCode() != null
    ? event.warehouseCode()
    : warehousePolicy.defaultFor(event.orderId());
```

Do not pick an arbitrary default like `"DEFAULT"` or the first warehouse if that choice could misallocate inventory. Defaults must be defined by business rules, traceable, and have explicit behavior when no value can be resolved.

## 5. Renaming or Changing Field Types via Expand-Contract

Renaming a field breaks legacy consumers if they still read the old name. Instead of changing it immediately, use the expand-contract workflow:

1. **Expand:** the producer starts emitting both the old field and the new field with the same meaning.
2. Upgrade consumers to read the new field while still accepting the old field during the transition period.
3. Monitor legacy consumers and confirm no instances still depend on the old field.
4. **Contract:** stop emitting the old field after all consumers have migrated and old backlogs have been processed or covered by a compatibility strategy.

Example payload during the transition phase:

```json
{
  "eventId": "evt-1001",
  "orderId": "ord-42",
  "quantity": 2,
  "requestedQuantity": 2
}
```

New consumers can prefer `requestedQuantity` while falling back to `quantity` when messages arrive from old producers. New producers retain both fields for as long as needed. Before removing the old field, obtain evidence from telemetry or consumer inventories that no supported consumer still needs it.

Do not emit both fields concurrently if they could hold differing values without a precedence rule. That creates ambiguity and may cause two consumers to interpret the same message differently. When changing types or units, name the new field to explicitly indicate the unit, e.g., `amountMinorUnits` instead of `amount`, and specify currency/scale.

## 6. New Enums and Unknown Values

Legacy consumers often assume an enum has a fixed set of values. A new producer adds `PARTIALLY_FULFILLED`, while a legacy consumer only knows `CONFIRMED` and `CANCELLED`. With some serializers, an unknown enum value causes a deserialization error; with string representations, the code may parse yet miss a matching switch branch.

When designing extensible event contracts:

- Consider representing open statuses as strings with an explicit unknown-value branch.
- Never apply a dangerous business default for an unknown value.
- If a legacy consumer cannot safely handle a new status, use a new event type/version or route to upgraded consumers.
- Add test fixtures containing future enum values to verify legacy consumer behavior.

Example of explicit enum handling:

```java
switch (event.fulfillmentStatus()) {
    case "CONFIRMED" -> confirm(event);
    case "CANCELLED" -> cancel(event);
    default -> recordUnsupportedStatus(event);
}
```

`recordUnsupportedStatus` must not silently mark the business operation as successful. Depending on the event type, the consumer can quarantine the message, raise an alert, reject in a controlled way, or hold it for processing after an upgrade. For financial or inventory events, ignoring an unknown status can corrupt data.

## 7. Keeping Integration Events Stable via DTOs

Do not externalize entities, aggregates, or module-internal classes directly. When a producer refactors its domain structure, internal classes may change, whereas external consumers still require a stable contract.

Separate the domain model from integration DTOs:

```java
public record OrderConfirmedV1(
    String eventId,
    String orderId,
    String sku,
    int quantity
) {}

public record OrderConfirmedV2(
    String eventId,
    String orderId,
    String sku,
    int quantity,
    String warehouseCode,
    int schemaVersion
) {}
```

Mapping from domain events to integration DTOs sits at the externalization boundary:

```java
OrderConfirmedV2 toIntegrationEvent(OrderConfirmed event) {
    return new OrderConfirmedV2(
        event.eventId().toString(),
        event.orderId().toString(),
        event.sku(),
        event.quantity(),
        event.warehouseCode().orElse(null),
        2
    );
}
```

This is an illustrative mapping example; actual externalization should use the mapping mechanism and targets corresponding to your Spring Modulith version. The core idea is keeping integration DTOs stable and versionable independently of internal classes. Legacy consumers should never depend on the producer's packages, Java class names, or entities.

## 8. Managing Schema Version and Event Type

An envelope can carry `eventType`, `schemaVersion`, `eventId`, `occurredAt`, and `payload`. `schemaVersion` helps consumers select the right decoder or upcaster; `eventType` describes the business event. Do not rely solely on Java class names as the schema contract if class names can change during refactoring.

Envelope example:

```json
{
  "eventType": "orders.order-confirmed",
  "schemaVersion": 2,
  "eventId": "evt-1001",
  "occurredAt": "2026-11-25T10:15:30Z",
  "payload": {
    "orderId": "ord-42",
    "sku": "SKU-42",
    "quantity": 2,
    "warehouseCode": "HCM-01"
  }
}
```

Consumers can support multiple schema versions via dedicated decoders:

```java
OrderConfirmed toCurrentModel(ExternalEvent envelope) {
    return switch (envelope.schemaVersion()) {
        case 1 -> mapV1(envelope.payload());
        case 2 -> mapV2(envelope.payload());
        default -> throw new UnsupportedEventSchemaException(
            envelope.eventType(), envelope.schemaVersion()
        );
    };
}
```

Do not assume a legacy consumer can read a new `schemaVersion` simply because the version is placed in an envelope. A legacy consumer may ignore metadata yet still fail on the payload. Versioning is useful only when paired with compatibility rules and corresponding decoders.

If using a schema registry for Avro, Protobuf, or JSON Schema, enable the compatibility rule matching your deployment order. A schema registry can reject policy-breaking schemas before a producer emits messages, but it cannot automatically upgrade consumers or guarantee consumer business logic interprets the data properly.

## 9. Using Upcasters or Adapters to Support Old Payloads

When new consumers must read old messages already sitting in a broker or archive, old-version payloads can be converted to the current model before business processing. This conversion component is commonly called an upcaster or compatibility adapter.

```java
CurrentOrderConfirmed upcast(ExternalEvent event) {
    return switch (event.schemaVersion()) {
        case 1 -> {
            var v1 = decodeV1(event.payload());
            yield new CurrentOrderConfirmed(
                v1.orderId(),
                v1.sku(),
                v1.quantity(),
                defaultWarehouseFor(v1.orderId())
            );
        }
        case 2 -> decodeV2(event.payload()).toCurrentModel();
        default -> throw new UnsupportedEventSchemaException(
            event.eventType(), event.schemaVersion()
        );
    };
}
```

An upcaster should populate defaults only if they can be accurately derived from business rules. If `warehouseCode` cannot be inferred from an old message, look up an authoritative data source or route the message for manual handling. Never fabricate fake data merely to make deserialization succeed.

Upcasters need test fixtures for each supported schema version. When changing mappings, keep legacy payload fixtures to catch regressions. If payloads can be replayed months later, support for old schemas must align with the system's retention and replay policies.

## 10. Deploying Producers and Consumers in a Safe Order

A common upgrade workflow is expand-contract:

```mermaid
flowchart TD
    A[Inventory current consumers and schemas] --> B[Expand contract: add optional fields/new decoders]
    B --> C[Deploy new consumers, still reading old payloads]
    C --> D[Deploy new producers, emitting compatible payloads]
    D --> E[Monitor consumer versions and deserialization errors]
    E --> F{Legacy consumers or old backlog remaining?}
    F -->|Yes| G[Keep old fields and compatible decoders]
    G --> E
    F -->|No| H[Contract: retire old fields/schemas as planned]
    H --> I[Monitor and retain fixtures for replay]
```

Deployment order depends on the change. For additive changes, you can usually deploy new consumers first, followed by new producers. For changes requiring producers to emit new data before new consumers can function, you may need a phase where producers emit both formats or an adapter performs translation. Always determine which versions can communicate with which before deploying.

A rollout checklist:

1. List all consumers of the event, including replay jobs, batch consumers, and partner applications.
2. Identify the versions/schemas each consumer supports.
3. Classify the change as additive or breaking by both parser rules and business semantics.
4. Add new decoder/field support in consumers before producers depend on it.
5. Deploy consumers and observe parse errors, lag, and DLQs.
6. Deploy producers under the compatible contract.
7. Wait until old-schema backlogs are drained or covered by an upcast path.
8. Remove old fields or schemas only after confirming no consumers still need them.

Do not treat a successful deployment timestamp as proof that every consumer has upgraded. Use inventory or telemetry keyed by consumer identity/version to know which consumers are still running an old release.

## 11. Legacy Consumers Under Backlogs and Replay

A broker may hold messages emitted by producers days earlier. New consumers can encounter old payloads after upgrading; conversely, legacy consumers can encounter new payloads if a producer deployed first. Thus, compatibility must consider both directions in time.

Scenarios to account for:

- A legacy consumer running while a new producer emits messages.
- A new consumer reading a backlog created by an old producer.
- A consumer restarting and re-reading partially processed messages.
- A DLQ being redriven after the schema has changed.
- A batch replay reading archived data across multiple schema versions.
- Two consumer groups with different upgrade schedules reading the same event type.

Retain old schema decoders long enough to cover retention, retry, and replay windows. If you delete the v1 decoder right after the primary consumer upgrades, a v1 message redriven from the DLQ weeks later may become unprocessable.

During replay, ensure idempotency by event ID or business key. A new consumer might re-read messages already processed by a legacy consumer; never let replay cause duplicate financial or business effects. If the new consumer alters how old messages are interpreted, decide whether replay is allowed to recompute different outcomes or must treat persisted data as the source of truth.

## 12. Event Versioning in Spring Modulith

Within a single Modulith application, internal application events can be consumed across modules via Java types. When modules are built and deployed together, type changes are caught at compile time and updated synchronously. However, once an event is externalized, the payload becomes a contract between processes or organizations with independent deployment lifecycles.

Spring Modulith supports selecting and mapping events for externalization. Use integration DTOs and boundary mapping here to keep event contracts stable. The Event Publication Registry tracks publications for externalizers/listeners and supports recovering incomplete publications; the registry is not a schema registry and does not automatically convert v1 payloads to v2.

When an event is externalized to a broker:

1. The producer publishes an internal application event.
2. Externalization configuration selects the event and maps it to an integration payload.
3. The adapter serializes and sends the message to the target.
4. External consumers read the envelope, determine event type/schema version, and decode the payload.
5. Legacy consumers must safely ignore compatible extensions or reject messages cleanly if the schema/semantics are unsupported.

Do not let external consumers depend directly on the producer's internal Java classes. If sharing a contract library, publish versioned artifacts and verify compatibility; however, sharing a library does not replace schema and rollout management since consumers can still deploy at different times.

## 13. Compatibility Testing with Legacy Consumers

Compatibility testing must use actual payloads for each schema version and the corresponding consumer decoders. A test that serializes a new DTO and deserializes it with the same new DTO does not prove that a legacy consumer can read the new message.

| Scenario | What to Verify |
|---|---|
| New producer adds optional field | Legacy consumer parses and ignores the field if policy permits |
| New producer removes old field | Legacy consumer test catches failure or confirms field is unused |
| Field renamed via expand-contract | Legacy consumer reads old field; new consumer reads both during transition |
| Enum value added | Legacy consumer follows explicit unknown-value behavior without misprocessing |
| Type or unit changed | Compatibility tests catch the breaking change |
| New consumer reads old payload | Decoder/upcaster produces the correct current model |
| Replay from DLQ | Old payload is still decoded and processed idempotently |
| Unsupported schema version | Message is quarantined or handled through controlled error handling |
| Producer and consumer deployed at skewed versions | Contract tests verify supported version pairs |

Store golden fixtures for v1, v2, and any versions still within the replay window. Run legacy consumers against payloads produced by new producers; run new consumers against legacy payloads. If using a schema registry, verify new schemas are rejected when violating compatibility rules.

Contract tests can run in separate producer and consumer pipelines. Producers verify emitted payloads match the published schema; consumers verify all supported fixtures. This reduces the risk of discovering breaking changes only after one team has deployed to production.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Renaming a field in a single deploy | Legacy consumers cannot find the data | Use expand-contract, emitting both old and new names during transition |
| Adding a required field without default | Legacy consumers or old payloads fail deserialization | Use optional fields and safe fallback rules |
| Adding enum without an unknown branch | Legacy consumers fail or process invalid state | Handle unknown values explicitly or use a new event version |
| Keeping field name while changing units/semantics | Parses successfully but business logic fails | Introduce a new field with explicit unit naming and schema version |
| Assuming JSON always ignores unknown fields | Strict parsers may reject the payload | Test against the legacy consumer's exact serializer/configuration |
| Deleting old decoders right after upgrading new consumers | Replays/old backlogs cannot be processed | Retain decoders throughout retention and replay windows |
| Using Event Publication Registry as a schema registry | Publications are tracked yet payloads remain incompatible | Manage schemas/DTOs separately and run contract tests |
| Not inventorying consumers | Overlooking legacy or infrequently running consumers | Track consumer identity/version and consumption history |
| Not being idempotent during replay | Old messages produce duplicate effects | Deduplicate by event ID within appropriate transactions |

## 15. Workflow for Supporting Legacy Consumers

```mermaid
flowchart TD
    A[Propose event change] --> B[List consumers and schema versions]
    B --> C{Is change breaking?}
    C -->|No| D[Test new payload with legacy consumers]
    C -->|Yes| E[Design new version or expand-contract]
    E --> F[Upgrade consumers to read old and new]
    F --> D
    D --> G{Contract tests PASS?}
    G -->|No| H[Adjust payload/adapter/consumer]
    H --> D
    G -->|Yes| I[Deploy producer per rollout plan]
    I --> J[Monitor versions, lag, parse errors, and DLQ]
    J --> K{Legacy consumers or old backlog remaining?}
    K -->|Yes| L[Keep compatibility and old decoders]
    L --> J
    K -->|No| M[Contract as planned and retain replay support]
```

Supporting legacy consumers is part of event contract design, not cleanup work after a producer has already deployed. Prefer additive changes, keep field meanings stable, version integration DTOs when needed, and roll out via expand-contract. Test both legacy consumers with new payloads and new consumers with old payloads, monitor backlogs, and retire old schema support only after confirming no consumer or replay message still requires it.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Confluent — Schema Evolution and Compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html)
- [Protocol Buffers — Updating A Message Type](https://protobuf.dev/programming-guides/proto3/#updating)
- [Apache Avro — Schema Resolution](https://avro.apache.org/docs/current/specification/#schema-resolution)
