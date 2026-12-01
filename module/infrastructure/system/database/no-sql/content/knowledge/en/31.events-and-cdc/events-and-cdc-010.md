# Schema Evolution in Events and Reading Legacy Data

## 1. An event stored a year ago can bring down a new application

Suppose an order management system uses NoSQL to store current state and an event stream to serve search, reporting, and read applications. In the first year, the service emits:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "eventId": "evt-100",
  "orderId": "O42",
  "customerId": "U9",
  "total": 125000
}
```

In the following year, the application adds currency, renames the price field, and restructures the information into an object:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "eventId": "evt-100",
  "orderId": "O42",
  "customerId": "U9",
  "totalMinor": 125000,
  "currency": "VND"
}
```

A v2 consumer can read the new event, and every test with new events passes. However, when the data team **rebuilds reports from the old event log**, v1 events still carry the `total` field. If the v2 deserializer requires `totalMinor` without a compatibility path, it can:

- Throw an exception and stall the entire consumer partition.
- Silently default `totalMinor=0`, producing incorrect revenue reports.
- Skip the event, creating gaps in historical data.
- Misread units (dong vs. xu, cents, or minor units).
- Route messages to a dead-letter queue with no replay procedure.
- Produce an application state that cannot be reconstructed after resetting a read model.

**The issue is not whether Java can parse JSON.** The issue is that throughout a distributed system's lifecycle, producers, consumers, messages, and long-lived stored data may use **multiple data contracts simultaneously**.

This lesson belongs to the **Events and CDC** chapter in the **Database No SQL** module. The goal is to master how to evolve schemas while still being able to read **legacy events, legacy CDC records, and historical data**, without silently altering business semantics.

> **Core principle:** An event that has been accepted and persisted long-term is part of the public interface over time. When upgrading a schema, design for **new writers**, **old readers**, **new readers**, and **historical replay** — not just the latest JSON sample.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **event schema**, **database record schema**, **CDC envelope**, **wire format**, and **business semantics**.
2. Explain backward, forward, full, and transitive compatibility.
3. Design rules for adding, removing, renaming, and changing field types that can be rolled out safely.
4. Evaluate differences across JSON Schema, Avro, and Protocol Buffers.
5. Understand the role of a schema registry, schema IDs, subjects, and validation on producers/consumers.
6. Write a Java consumer with a **versioned decoder/upcaster** to read v1, v2, and newer events.
7. Distinguish serialization schema changes from **business meaning** changes.
8. Handle unknown fields, null/missing/default values, enums, monetary amounts, timestamps, and precision.
9. Build a rolling upgrade process when producers and consumers do not upgrade versions at the same time.
10. Preserve compatibility during backfill, replay, projection rebuilds, or backup restores.
11. Evaluate CDC record schemas, before/after images, delete events, and tombstones.
12. Implement contract tests, compatibility gates, shadow consumers, and migration metrics.
13. Know when a new event type is needed instead of forcing edits onto an old event.
14. Recognize constraints around retention, privacy deletion, and permissions for reading historical data.

## 2. Four kinds of “schema” commonly conflated

In a NoSQL system with event integration, at least four structures can differ.

| Kind | Function | Example |
|---|---|---|
| **Source record schema** | How a document/item/row is stored in the database | `orders` has `totalMinor`, `status`, `revision` |
| **Domain event schema** | Business event semantic contract | `OrderPlaced`, `PaymentCaptured` |
| **CDC record schema** | How the connector describes a DB change | `before`, `after`, `op`, `source`, `ts_ms` |
| **Projection/read model schema** | How a consumer stores transformed data | `orders_by_customer`, search index, daily reports |

A change to the source record **does not necessarily** require changing the domain event. Conversely, a change in event semantics can happen even if the database stores the exact same fields.

### 2.1. Source schema changes while the event contract stays stable

For example, the repository changes from:

```json
{ "total": 125000 }
```

to:

```json
{ "money": { "minor": 125000, "currency": "VND" } }
```

If the service continues emitting `OrderPlaced` under the published event contract, consumers do not need to know that document layout inside NoSQL changed.

This is the benefit of **not coupling consumers directly to the database storage model** unnecessarily.

### 2.2. CDC is not a domain event

A CDC connector may emit:

```json
{
  "op": "u",
  "before": { "status": "PENDING" },
  "after": { "status": "CONFIRMED" },
  "source": { "collection": "orders" }
}
```

Whereas the corresponding domain event may be:

```json
{
  "eventType": "OrderConfirmed",
  "orderId": "O42",
  "confirmationId": "C100"
}
```

A single transaction may modify multiple documents yet represent one business intent. Therefore, **one CDC record is not automatically equivalent to one domain event**, and changing the CDC envelope/connector config is also distinct from changing the business-event schema.

### 2.3. Projection schemas also have their own versions

Search index v2 may change field `price` to `priceMinor` while events stay stable. Schema migration on the consumer target must be managed independently: backfill, reindex, compatibility, rollback, and read routing.

### 2.4. Schema version is not aggregate revision

```json
{
  "schemaVersion": 3,
  "aggregateVersion": 71,
  "eventId": "evt-100"
}
```

- `schemaVersion=3`: shape/contract of the message.
- `aggregateVersion=71`: sequence order of state transitions for an aggregate in the source model.
- `eventId`: event identity, used for deduplication/tracing.
- `sourceOffset`: position in the log/partition; may not be comparable across partitions.

**Do not increment `schemaVersion` just because an order is modified for the 72nd time.** And do not use `aggregateVersion` to select a JSON decoder.

## 3. Why is schema evolution unavoidable?

Common reasons include:

- Adding new fields: currency, shipping fee, source channel.
- Splitting a field: `fullName` into `givenName` and `familyName`.
- Renaming: `total` to `totalMinor`.
- Changing types: floating-point number to decimal/string integer.
- Adding enum values: `PAID`, `REFUNDED`, `PARTIALLY_REFUNDED`.
- Merging or splitting event types according to the domain.
- Moving from single-item to multi-item representation.
- Changing how timestamps are stored: ISO string to epoch milliseconds.
- Removing PII from the event stream for policy compliance.
- Changing keys/partitioning to increase throughput.
- Changing the CDC engine connector/version.
- Adding nullable fields or nested objects.
- Removing deprecated fields.
- Standardizing units for quantity, price, or distance.
- Adding information so a new projector can compute metrics more accurately.

### 3.1. Data lifespan differs from deployment lifespan

An application version may only run for two weeks. An event log or backup may be retained for many years. If a consumer only understands the current schema, **every projection rebuild turns into a historical migration problem**.

### 3.2. Consumers do not upgrade simultaneously

Suppose a system has:

```text
Order service v3
Search consumer v2
Report consumer v1
Notification consumer v3
Offline batch reader v1
```

A producer cannot assume every consumer understands new fields on deployment day.

### 3.3. “Currently running” does not mean “capable of reading history”

A v3 consumer reading only recent events at the tail of the stream may run smoothly for months. When recovering from the beginning of the log or running a migration, it may encounter v1 events that were never tested.

**Replay compatibility** must be measured separately from **live compatibility**.

## 4. Writer schema and reader schema

The two sides may view the same message under different contracts:

- **Writer schema:** the schema used when encoding the message.
- **Reader schema:** the schema the consumer wants to work with after decoding.

With formats that support schema resolution such as Avro, there are specific rules to map the writer schema to the reader schema. With free-form JSON, the application must normalize it itself or use a validator/deserializer with equivalent logic.

### 4.1. Example: old writer, new reader

Writer v1 emits:

```json
{ "orderId": "O42", "total": 125000 }
```

Reader v2 wants:

```json
{ "orderId": "O42", "totalMinor": 125000, "currency": "VND" }
```

You cannot infer automatically:

- Is `total` already in minor units or major units?
- Were all v1 events in VND?
- Were there any foreign-currency transactions before v2?
- Does a negative number mean refund or error?
- Was rounding applied?

Without business evidence, defaulting `currency="VND"` is **business guessing**, not schema resolution.

### 4.2. Key rule

A migration is safe only when **there is a valid transformation for the entire historical dataset within scope**. If a subset of v1 events used another unit, you must apply migration logic by version/tenant/time period/metadata or quarantine cases lacking sufficient information.

## 5. Backward, forward, and full compatibility

These terms are easily inverted. In this lesson, they are defined at the producer/consumer level:

- **Backward compatibility:** a **new** reader can read data produced by an **old** writer.
- **Forward compatibility:** an **old** reader can read data produced by a **new** writer, within contract bounds.
- **Full compatibility:** both directions above hold.

### 5.1. Simple version matrix

| Writer | Reader | Question |
|---|---|---|
| v1 | v1 | Baseline, initial contract |
| v1 | v2 | Backward: can the new reader read old events? |
| v2 | v1 | Forward: can the old reader read new events? |
| v2 | v2 | Does the new release work with new data? |

### 5.2. Adding an optional field is usually backward-friendly, not automatically full

V1:

```json
{ "orderId": "O42", "totalMinor": 125000 }
```

V2:

```json
{ "orderId": "O42", "totalMinor": 125000, "channel": "MOBILE" }
```

The new reader can accept v1 if `channel` has a valid semantic default or nullable representation. An old reader can **only** read v2 if it allows ignoring the unknown `channel`, has no strict validator rejecting extra fields, and the new feature does not require the v1 consumer to understand `channel` to process correctly.

### 5.3. Adding a required field easily causes failures

If reader v2 requires `currency` and writer v1 never wrote it, reader v2 cannot read v1 without a default/upcaster backed by valid evidence.

If writer v2 uses a feature that reader v1 must understand yet lacks, forward compatibility can also fail even if the JSON parser raises no error.

### 5.4. Renaming is not like adding a field

V1:

```json
{ "total": 125000 }
```

V2:

```json
{ "totalMinor": 125000 }
```

A v1 reader looking for `total` will miss it; a v2 reader looking for `totalMinor` will also miss it on old events. This is a **breaking change** without aliases, a dual-field transition, or an upcaster.

### 5.5. Full compatibility is harder than it looks

Even if reader v1 can ignore a new field, it can still process **semantics** incorrectly if that field drives an important business rule. For example, v2 adds `isTestPayment`, yet the v1 revenue-reporting consumer never checks it and counts test payments as real money.

**Parser compatibility does not guarantee semantic compatibility.**

## 6. Transitive compatibility and multi-generation schemas

A registry can check compatibility only against the immediately preceding version or against **all prior schemas**.

Suppose:

```text
v1 -> v2 -> v3 -> v4
```

If reader v4 is only compatible with v3, it can still break when replaying a v1 event.

### 6.1. Non-transitive check

A policy such as `BACKWARD` is commonly interpreted to mean the new schema must be able to read data written under the previous schema according to the registry's specific check.

Checking a single step **does not automatically prove** that the latest reader can read every historical version.

### 6.2. Transitive check

A policy such as `BACKWARD_TRANSITIVE` may require a new schema to remain compatible with all prior versions under the same subject, depending on the registry's definition and implementation.

### 6.3. Choosing based on retention and replay

| History to read | Recommended compatibility check |
|---|---|
| Only recent messages in a very short window | Compatibility with a few confirmed versions may suffice |
| Replaying 2 years of data | Verify against every version that can exist in the log |
| Event sourcing retaining long-term history | Readers/upcasters must cover all remaining available history |
| Schema has breaking semantic changes | New event type/subject and explicit migration |
| Multi-version offline clients | Add forward-compatibility testing at the client protocol level |

### 6.4. Do not assume uniform rules across all registries

The exact naming and rules of `BACKWARD`, `FORWARD`, `FULL`, or `TRANSITIVE` depend on the registry implementation. When enabling a compatibility mode, read the documentation of **your active registry and serializer** and verify with real producer/consumer contract tests rather than relying solely on labels.

## 7. Three evolution phases: add, deprecate, remove

A safe rollout path is typically **expand → migrate → contract**.

### 7.1. Expand: add the new field

Instead of deleting `total` immediately:

```json
{
  "orderId": "O42",
  "total": 125000,
  "totalMinor": 125000,
  "currency": "VND"
}
```

During the transition window, the producer can emit both fields **if it is certain they share the same semantics**.

### 7.2. Migrate: let readers understand both

New reader:

```text
if totalMinor present:
    use totalMinor
else if total present and legacy unit known:
    convert to totalMinor
else:
    quarantine
```

Important:

- Do not allow the two fields to contradict each other silently.
- Track metrics counting events using legacy fallback.
- Distinguish missing from zero.
- Document which sources still send the legacy field.

### 7.3. Contract: stop writing the old field

Only remove the old field from new events once **every active reader requiring forward compatibility** has upgraded or the pipeline has an adapter. Stopping writes of the old field does **not** mean you can delete the decoder for old events if old events still remain in logs or backups.

### 7.4. Do not leave dual-field running indefinitely unmanaged

Writing two fields increases payload size and creates divergence risk. You need:

- A designated authoritative field.
- Synchronized values via a single code path.
- Contract tests preventing the two fields from differing.
- A deprecation date/condition.
- A policy for already-emitted history.

## 8. JSON events: flexible, yet easy to make “too flexible”

JSON does not enforce a formal schema by default. If a Java consumer uses Jackson to deserialize into a POJO, behavior depends on configuration.

### 8.1. Unknown fields

Producer v2 adds `channel`. An older reader can:

- Ignore the new field.
- Reject unknown fields.
- Store them in an extension map.
- Deserialize to `JsonNode` and extract fields selectively.

Jackson example:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderPlacedV1(
    String eventId,
    String orderId,
    long totalMinor
) {}
```

This prevents the parser from **failing when extra fields appear**, but it does not mean v1 business logic understands a critical new condition.

### 8.2. Missing vs. null vs. zero

```json
{}
```

```json
{ "totalMinor": null }
```

```json
{ "totalMinor": 0 }
```

These can represent three distinct states:

- Missing: writer did not support or include the field.
- Null: writer explicitly indicated “no value”.
- Zero: a valid zero amount.

A Java primitive `long` can cause missing/null fields to deserialize as `0` depending on deserializer/configuration, hiding data loss bugs. For critical events, check field presence and validate before converting to domain types.

### 8.3. JSON numbers alone do not express units

`125000` could be VND, cents, or integer minor units. The schema must specify **unit** and range. Values like `125000.0` or numbers exceeding `long` bounds require validation.

### 8.4. Unknown enum values

Reader v1:

```java
enum OrderStatus { PLACED, PAID }
```

Writer v2 adds `PARTIALLY_REFUNDED`. The old reader may throw when parsing the enum. If an `UNKNOWN` fallback is used, business workflows must handle it conservatively: **never treat UNKNOWN as PAID**.

### 8.5. JSON Schema helps, but is not sufficient

JSON Schema validates structure such as required properties, types, `additionalProperties`, and constraints. It does not inherently know whether `totalMinor` is captured money or cart total. Semantic contracts and invariants are still required.

## 9. Apache Avro: writer/reader schema resolution

Avro commonly appears in Kafka/CDC ecosystems due to compact binary encoding paired with schemas. A crucial point is that **the reader needs the matching writer schema to decode properly**.

### 9.1. Example schema v1

```json
{
  "type": "record",
  "name": "OrderPlaced",
  "namespace": "example.events",
  "fields": [
    { "name": "orderId", "type": "string" },
    { "name": "totalMinor", "type": "long" }
  ]
}
```

### 9.2. Schema v2 adding a field with a valid default

```json
{
  "type": "record",
  "name": "OrderPlaced",
  "namespace": "example.events",
  "fields": [
    { "name": "orderId", "type": "string" },
    { "name": "totalMinor", "type": "long" },
    { "name": "channel", "type": "string", "default": "UNKNOWN" }
  ]
}
```

When a reader using v2 reads data from writer v1, the default `channel="UNKNOWN"` can be applied for the field absent in the old writer, following Avro schema resolution rules.

### 9.3. A default does not make a field optional on the write path

In Avro, defaults are used during **schema resolution** when the reader expects a field the writer did not contain; they are not permission for a producer to arbitrarily omit a required field when serializing under that writer schema. Default and union usage must follow Avro rules rather than guessing from JSON POJOs.

### 9.4. Field renames and aliases

Avro provides **aliases** to support certain renames when resolved properly. For example, a reader schema having new field `totalMinor` with alias `total` can be part of a path for reading old writers; verify with your exact tooling, namespace, and compatibility mode.

**Aliases do not resolve semantic or unit changes.** If `total` used decimal major units while `totalMinor` uses integer minor units, renaming alone is not enough.

### 9.5. Type changes

Some type promotions are permitted in Avro (for example, certain numeric promotions), but **do not assume every type change is safe**. Converting `double` money into `long` minor units requires business conversion and validation.

### 9.6. Union with null

A nullable field in Avro needs an appropriate union declaration such as:

```json
{
  "name": "couponCode",
  "type": ["null", "string"],
  "default": null
}
```

Union branch order, defaults, and serialization behavior must match the Avro spec and tooling; do not infer schema design solely from Java's `Optional<String>`.

### 9.7. Why store a schema ID?

Binary Avro does not self-describe all fields from encoding alone without the writer schema. An envelope or Confluent-style serializer can embed a **schema identifier** in the message bytes, enabling consumers to fetch the exact writer schema from a registry.

If the registry or schema history is deleted, stored log bytes may no longer contain enough information to decode accurately.

## 10. Protocol Buffers: field numbers matter more than display names

In Protobuf, field numbers are part of wire compatibility. For example:

```proto
syntax = "proto3";

package example.events;

message OrderPlaced {
  string order_id = 1;
  int64 total_minor = 2;
}
```

The new producer adds:

```proto
syntax = "proto3";

package example.events;

message OrderPlaced {
  string order_id = 1;
  int64 total_minor = 2;
  string channel = 3;
}
```

An older reader may not understand `channel`, yet the parser can handle unknown fields according to protocol/runtime behavior. However, whether unknown fields are preserved or re-emitted varies across languages, format conversions, and application handling.

### 10.1. Never reuse field numbers

If field `total_minor = 2` is removed, **do not assign number 2 to another field**. Older serialized messages still carry tag 2, and a new reader would misinterpret it under the new meaning.

Use `reserved`:

```proto
message OrderPlaced {
  string order_id = 1;
  reserved 2;
  reserved "total_minor";
  int64 amount_minor = 4;
}
```

This example shows how to reserve the number/name of a removed field; in a real migration, you must also determine how to read historical data rather than merely reserving the tag.

### 10.2. Renaming vs. renumbering

Renaming a field in source code while **keeping the field number and wire type** can remain binary-compatible, though code contracts and JSON mappings may still be affected. Changing a field number to “rename” a field causes readers to treat it as a completely new field.

### 10.3. Presence and defaults

Proto3 has different presence/default semantics depending on field kind and syntax/features. Never assume `int64 amount_minor=0` means the writer explicitly sent 0. When business logic needs to distinguish absent from zero, use a presence-supporting field/`optional`, wrapper, or `oneof` per your schema/API rules.

### 10.4. Enum evolution

Adding an enum value can still affect old applications even when wire parsing succeeds. Test application logic when receiving unknown numeric enums; never map an unknown payment state to “approved”.

### 10.5. Do not change types arbitrarily

Some changes are wire-compatible under specific conditions yet **not semantic-compatible**. Changing `int64` to `string`, switching signed/unsigned types, reusing a `oneof`, or altering map representations requires checking Protobuf migration guidance and testing with real historical data.

## 11. Schema registry: policies must travel alongside data

A registry can store:

- Schema versions.
- Subject/namespace.
- Schema ID/fingerprint.
- Compatibility level.
- Referenced schemas.
- Metadata, ownership, and policies.
- Rules enforced when a producer registers a new schema.

### 11.1. Illustrative flow

```mermaid
sequenceDiagram
    participant P as Java Producer
    participant R as Schema Registry
    participant B as Event Log
    participant C as Java Consumer

    P->>R: Register/lookup writer schema v2
    R-->>P: Schema ID 204
    P->>B: Send bytes + schema ID 204
    B-->>C: Deliver bytes + ID
    C->>R: Fetch writer schema 204
    R-->>C: Writer schema v2
    C->>C: Resolve writer v2 -> reader target
    C->>C: Validate semantics, apply event
```

This is a conceptual diagram; exact wire formats, caches, and registry APIs depend on the stack. Not all schema registries use the same header layout.

### 11.2. The registry checks structure, not business validation

A schema registry may permit adding an optional field. Yet if legacy logic reads `totalMinor` while the new version shifts its meaning to “pre-tax price”, the schema can remain completely technically compatible while reports break.

**Semantic contract tests** and domain reviews remain essential.

### 11.3. Subject management

Subjects can be organized by topic, event type, record name, or combinations. When multiple event types share one subject with overly strict or overly loose compatibility, schema review becomes difficult. Define consistent naming and ownership.

### 11.4. Registry availability and caching

Consumers can cache schemas by ID. If the registry becomes unreachable, data whose schema is cached can still be decoded, whereas newly seen schemas may fail. Implement retry/backoff, bounded caching, and operational monitoring for the registry; never let an unknown schema be interpreted as an empty object.

### 11.5. Backing up schema history is part of recovery

A broker snapshot containing bytes and schema IDs is insufficient if registry history was purged or schema IDs were reassigned in a different namespace. Event-system backup and restore must include the schema registry and ID/subject mappings in a recoverable way.

## 12. Where does the version live: header, envelope, or payload?

An event envelope:

```json
{
  "eventId": "evt-100",
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "aggregateId": "O42",
  "aggregateVersion": 5,
  "occurredAt": "2026-11-14T10:00:00Z",
  "payload": {
    "totalMinor": 125000,
    "currency": "VND"
  }
}
```

Version metadata can live in:

- Payload fields.
- Message headers.
- Registry schema IDs.
- File/table metadata when archiving event history.
- A combination, when purposes are separated clearly.

### 12.1. Schema ID is not the business event version

A registry schema ID identifies writer serialization structure. A semantic change to `eventType` may still require an `eventVersion` or a new event type to clarify behavior even if the serializer schema barely changes.

### 12.2. Headers can be lost across system boundaries

An ETL export that writes only JSON payloads while dropping headers can strip schema metadata. If readers depend on headers to identify versions, preserve that metadata in the storage contract.

### 12.3. Every replay path must retain sufficient metadata

An event written to Kafka, exported to Parquet, stored in object storage, and replayed into a Java consumer must preserve:

- Original event ID.
- Original event type.
- Original schema/writer identity.
- Aggregate/source ordering if required.
- Payload bytes/fields.
- Timestamp/tenant/source context.
- Deletion/tombstone semantics.

Never generate a new `eventId` during replay and treat it as the same event.

## 13. Structural changes vs. semantic changes

Two changes may look similar on JSON paper yet carry very different risks.

### 13.1. Structural additive change

Adding `clientPlatform` as observability metadata:

```json
{ "clientPlatform": "ANDROID" }
```

If old consumers can ignore the field without impacting business contracts, this is typically a relatively low-risk change.

### 13.2. Semantic change

Changing `totalMinor` from “tax-inclusive total” to “pre-tax total” while keeping the exact same field name and type:

```json
{ "totalMinor": 125000 }
```

A schema validator will not catch this, yet reporting, payments, and billing can produce wrong numbers.

### 13.3. Keeping a field name while changing units is breaking

The value `100` might shift from USD cents to VND, meters to centimeters, or seconds to milliseconds. You need:

- A new field whose name reflects the unit.
- A new event version or event type.
- Conversions with verified conditions.
- Historical backfill where source data exists.
- Contract tests with samples across time periods.
- Tracking metadata if conversion cannot be deduced from the event alone.

### 13.4. Introduce a new event type for a new business fact

If `OrderPaid` previously meant “provider authorized payment”, and now you want it to mean “funds captured”, **do not keep the same event type and merely edit documentation**. Consider two explicit events:

```text
PaymentAuthorized
PaymentCaptured
```

Old consumers counting `OrderPaid` will not automatically understand the semantic split. Design explicit transition paths and versioned contracts.

### 13.5. Event immutability

A persisted event records a fact emitted under the contract in effect at that time. Updating consumers to **interpret** old events into a new representation can be valid, but **do not rewrite historical meaning** without an explicit migration and audit trail. When corrections are needed, consider correction/reversal events rather than silently mutating raw history.

## 14. When to introduce a new event type instead of bumping schemaVersion

Keep the same event type across versions when the core business meaning stays intact and a clear upgrade path exists.

Consider a new event type when:

- The underlying business fact changed fundamentally.
- An old event splits into two non-equivalent milestones.
- Old consumers would process a field wrongly even though parsing succeeds.
- Old payloads lack enough information for accurate upcasting.
- An action shifts from “request attempted” to “committed”.
- Units, accounting semantics, or authorization contracts change irreconcilably.
- Multiple consumers must subscribe to both facts during a transition window.

### 14.1. Do not proliferate versions just to avoid domain modeling

A chain of `OrderUpdatedV1`, `OrderUpdatedV2`, `OrderUpdatedV3` for every minor tweak adds unnecessary consumer complexity. Use schema evolution on the same event type when the semantic fact stays stable.

### 14.2. Yet do not cling to one type at all costs

If v1 and v2 are fundamentally different events, forcing an upcaster to “turn A into B” fabricates data. **Semantics take precedence over minimizing the count of event types.**

## 15. Which fields can be ignored vs. which must be understood?

A practical classification policy:

| Kind of new field | Can an old reader ignore it? | Example |
|---|---|---|
| Pure analytics/observability metadata | Yes, if it does not affect decisions | `clientPlatform` |
| Optional display-only field | Yes, if a valid fallback exists | `campaignLabel` |
| Business discriminator | Usually no if the consumer executes actions | `isTestPayment` |
| Money/currency/tax rule | Should not be defaulted blindly | `currency`, `taxIncluded` |
| Authorization/visibility | No when data leakage is possible | `visibility`, `tenantId` |
| Dedup/ordering identity | No when invariants depend on it | `eventId`, `aggregateVersion` |
| Tombstone/deletion marker | No when deletions must propagate | `deleted`, `op=d` |

### 15.1. Safe defaults must be conservative

If a new `visibility` field specifies `PRIVATE`, an old reader unaware of the field that defaults to `PUBLIC` can leak sensitive data.

When authorization metadata cannot be understood, serving layers should **fail closed** or delegate to an authorization authority rather than assuming unfamiliar metadata means public access.

### 15.2. Business-contract fields need explicit markers

Event schema documentation should specify:

- Required vs. optional.
- What defaults mean.
- Whether ignoring unknown values is allowed.
- PII classification.
- Unit and precision.
- Unknown enum policy.
- Retention/replay support.
- Source of truth.
- Producer and consumer owners.

### 15.3. Not every consumer needs the same reader model

A search projector may only need `orderId` and `status`. An accounting projector needs full `amount`, `currency`, `tax`, and adjustment policies. Consumers can maintain distinct DTOs/contracts, yet each must still be tested against every writer version it can encounter.
## 16. Upcasters: reading legacy events and normalizing into the new model

A common way for new readers to consume historical events is via an **upcaster**: taking an old representation and transforming it into the representation expected by current domain handlers.

```text
Raw v1 -> decode writer v1 -> upcast v1→v2 -> upcast v2→v3 -> Domain DTO
Raw v2 -> decode writer v2 -----------------> upcast v2→v3 -> Domain DTO
Raw v3 -> decode writer v3 ---------------------------------> Domain DTO
```

### 16.1. Decoders and upcasters are not the same

A decoder reads bytes according to the exact wire format, writer schema, and serialization settings. An upcaster transforms the structure or verified semantics of the already-decoded object.

If Avro data requires a schema ID to decode, you cannot point a Jackson JSON parser at raw binary and expect an upcaster to fix it.

### 16.2. An ideal upcaster is a pure function

\[
upcast_v(event_v) \longrightarrow event_{v+1}
\]

It should:

- Produce identical output for identical input.
- Make no HTTP, payment, or email calls.
- Never generate random event IDs.
- Never assign event timestamps using `now()`.
- Never query current FX rates to rewrite historical transactions.
- Never overwrite the original raw event.
- Throw/quarantine when required information is missing.
- Preserve IDs, ordering, and attribution metadata.

### 16.3. Why chain sequential steps?

Suppose v1→v2 renames a field and v2→v3 nests it into an object; reader v3 can compose the two steps. Steps can be compacted for replay performance if desired, provided equivalence is verified using golden fixtures.

### 16.4. Never fabricate historical data

If a v1 event lacks `currency`, defaulting to `VND` is permitted only if historical contract evidence proves **every** event in that scope used VND. Otherwise, look up authoritative as-of data, emit `UNKNOWN_LEGACY`, or route to a remediation queue rather than silently applying the customer's current currency.

## 17. Java 17 + Jackson: reading OrderPlaced v1, v2, and v3

Suppose the historical contract has been verified:

- **V1:** `total` is an integer in minor units, always VND.
- **V2:** `totalMinor` and `currency`, representing the same business fact.
- **V3:** nested `money: {minor, currency}` object.
- `eventId` and `orderId` remain unchanged across all versions.

**V1:**

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "eventId": "evt-100",
  "orderId": "O42",
  "total": 125000
}
```

**V2:**

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "eventId": "evt-100",
  "orderId": "O42",
  "totalMinor": 125000,
  "currency": "VND"
}
```

**V3:**

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 3,
  "eventId": "evt-100",
  "orderId": "O42",
  "money": {
    "minor": 125000,
    "currency": "VND"
  }
}
```

### 17.1. Canonical Java records

```java
public record Money(long minor, String currency) {
    public Money {
        if (minor < 0L) {
            throw new IllegalArgumentException(
                "OrderPlaced amount cannot be negative"
            );
        }
        if (currency == null ||
            !currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException(
                "Invalid currency code"
            );
        }
    }
}

public record OrderPlaced(
    String eventId,
    String orderId,
    Money money
) {
    public OrderPlaced {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId");
        }
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId");
        }
        java.util.Objects.requireNonNull(money);
    }
}
```

This model simplifies business rules: `OrderPlaced` requires a non-negative total. Do not reuse that exact invariant unchanged for refunds or reversal events.

### 17.2. Upcaster on `JsonNode`

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

public final class OrderPlacedReader {
    private static final ObjectMapper JSON = new ObjectMapper();

    private OrderPlacedReader() {}

    public static OrderPlaced read(String rawJson)
            throws Exception {
        JsonNode input = JSON.readTree(rawJson);
        ObjectNode normalized = normalize(input);

        if (!"OrderPlaced".equals(
                text(normalized, "eventType"))) {
            throw new IllegalArgumentException("Wrong event type");
        }

        JsonNode moneyNode = normalized.path("money");
        if (!moneyNode.isObject()) {
            throw new IllegalArgumentException("Missing money");
        }

        return new OrderPlaced(
            text(normalized, "eventId"),
            text(normalized, "orderId"),
            new Money(
                requiredLong(moneyNode, "minor"),
                text(moneyNode, "currency")
            )
        );
    }

    public static ObjectNode normalize(JsonNode input) {
        if (input == null || !input.isObject()) {
            throw new IllegalArgumentException("Expected object");
        }

        // Keep input and the original raw event unmutated.
        ObjectNode current = ((ObjectNode) input).deepCopy();
        int version = requiredVersion(current);

        if (version < 1 || version > 3) {
            throw new IllegalArgumentException(
                "Unsupported schema version: " + version
            );
        }

        while (version < 3) {
            current = switch (version) {
                case 1 -> fromV1ToV2(current);
                case 2 -> fromV2ToV3(current);
                default -> throw new IllegalArgumentException(
                    "Missing upcaster: " + version
                );
            };
            version = requiredVersion(current);
        }
        return current;
    }

    private static ObjectNode fromV1ToV2(ObjectNode v1) {
        if (requiredVersion(v1) != 1 ||
            !"OrderPlaced".equals(text(v1, "eventType"))) {
            throw new IllegalArgumentException("Not OrderPlaced v1");
        }

        long amount = requiredLong(v1, "total");

        // ONLY valid because of the verified historical contract:
        // all OrderPlaced v1 events are in VND minor units.
        ObjectNode v2 = v1.deepCopy();
        v2.remove("total");
        v2.put("totalMinor", amount);
        v2.put("currency", "VND");
        v2.put("schemaVersion", 2);
        return v2;
    }

    private static ObjectNode fromV2ToV3(ObjectNode v2) {
        if (requiredVersion(v2) != 2) {
            throw new IllegalArgumentException("Not v2");
        }

        long amount = requiredLong(v2, "totalMinor");
        String currency = text(v2, "currency");

        ObjectNode v3 = v2.deepCopy();
        v3.remove("totalMinor");
        v3.remove("currency");
        ObjectNode money = v3.putObject("money");
        money.put("minor", amount);
        money.put("currency", currency);
        v3.put("schemaVersion", 3);
        return v3;
    }

    private static int requiredVersion(JsonNode node) {
        JsonNode value = node.path("schemaVersion");
        if (!value.isIntegralNumber() ||
            !value.canConvertToInt()) {
            throw new IllegalArgumentException(
                "schemaVersion must be an integer"
            );
        }
        return value.intValue();
    }

    private static long requiredLong(
            JsonNode node, String name) {
        JsonNode value = node.path(name);
        if (!value.isIntegralNumber() ||
            !value.canConvertToLong()) {
            throw new IllegalArgumentException(
                "Required integer field: " + name
            );
        }
        return value.longValue();
    }

    private static String text(
            JsonNode node, String name) {
        JsonNode value = node.path(name);
        if (!value.isTextual() ||
            value.textValue().isBlank()) {
            throw new IllegalArgumentException(
                "Required text field: " + name
            );
        }
        return value.textValue();
    }
}
```

The sample targets Java 17 and Jackson with appropriate APIs; exact dependencies and package layout should follow your project's major versions. The `Money` and `OrderPlaced` records should reside in separate files/classes following standard Java organization.

### 17.3. Notable design choices

- Avoid `asLong(0)`: a missing amount must never silently become `0`.
- Check `canConvertToLong()`: overflowing numbers must never silently truncate.
- Validate the version before upcasting; unknown future versions must fail explicitly.
- Never generate a new `eventId`.
- Never overwrite timestamps with replay time.
- Never mutate the input `JsonNode`.
- Upcasters make no database or external provider calls.
- The default `VND` is used solely because **historical evidence** backs it.
- V1/v2/v3 represent the same business fact; do not abuse this technique to distort different facts.

### 17.4. What if raw payloads contain extra fields?

The upcaster currently preserves unknown fields in `ObjectNode`, while the domain DTO extracts only required fields. For sensitive data, apply policies to inspect or strip unknown fields before logging or forwarding downstream. Under strict schemas, validate unexpected fields outside the contract.

## 18. JUnit 5: golden fixtures for legacy schemas

A consumer tested only with v3 JSON will not know whether it can still read v1. Maintain a suite of **PII-redacted golden fixtures** from every version ever emitted in production.

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderPlacedReaderTest {

    @Test
    void v1IsReadableByNewReader() throws Exception {
        String v1 = """
            {
              "eventType":"OrderPlaced",
              "schemaVersion":1,
              "eventId":"evt-100",
              "orderId":"O42",
              "total":125000
            }
            """;

        OrderPlaced actual = OrderPlacedReader.read(v1);
        assertEquals(
            new Money(125000L, "VND"),
            actual.money()
        );
        assertEquals("evt-100", actual.eventId());
    }

    @Test
    void v2AndV3HaveSameBusinessMeaning() throws Exception {
        String v2 = """
            {
              "eventType":"OrderPlaced",
              "schemaVersion":2,
              "eventId":"evt-100",
              "orderId":"O42",
              "totalMinor":125000,
              "currency":"VND"
            }
            """;

        String v3 = """
            {
              "eventType":"OrderPlaced",
              "schemaVersion":3,
              "eventId":"evt-100",
              "orderId":"O42",
              "money":{"minor":125000,"currency":"VND"}
            }
            """;

        assertEquals(
            OrderPlacedReader.read(v2),
            OrderPlacedReader.read(v3)
        );
    }

    @Test
    void unknownFutureVersionIsRejected() {
        String future = """
            {
              "eventType":"OrderPlaced",
              "schemaVersion":99,
              "eventId":"evt-100",
              "orderId":"O42"
            }
            """;

        assertThrows(
            IllegalArgumentException.class,
            () -> OrderPlacedReader.read(future)
        );
    }

    @Test
    void missingAmountIsNotSilentlyZero() {
        String broken = """
            {
              "eventType":"OrderPlaced",
              "schemaVersion":1,
              "eventId":"evt-100",
              "orderId":"O42"
            }
            """;

        assertThrows(
            IllegalArgumentException.class,
            () -> OrderPlacedReader.read(broken)
        );
    }
}
```

### 18.1. Additional test cases to cover

- Very large v1 amounts / `long` overflow.
- Negative v1 amounts where business rules disallow them.
- Non-VND currencies in v2.
- Missing or null `currency` in v2.
- Missing/null/non-object `money` in v3.
- Floating-point or string `minor` instead of integer in v3.
- Unknown enums; unknown optional fields.
- Duplicate JSON field names and parser strictness.
- Preservation of `eventId`, `orderId`, original timestamp, and aggregate version.
- Deserialization with real Avro/Protobuf writer schemas when using binary formats.
- Repeated replays of the same raw event yielding identical normalized output.
- Raw bytes before/after upcast remaining unmodified.

### 18.2. Do not test only that deserialization does not throw

A decoder reading v1 that sets `amount=0` technically “succeeds” without throwing yet corrupts business state. Tests must assert **semantic equality**: monetary amounts, units, identities, and consumer decisions.

### 18.3. Writer–reader test matrix

For versions v1/v2/v3, verify key pairs:

| Writer | Reader | Property to verify |
|---|---|---|
| v1 | v2/v3 | Backward compatibility |
| v2 | v3 | Intermediate upgrade |
| v3 | v2 | Forward if rolling policy promises it |
| v3 | v1 | May not be supported; require an explicit plan |
| v1 | latest | Historical replay |
| future unknown | latest | Safe reject/quarantine |

Use **bytes/fixtures generated by real writers**, not just new JSON crafted inside the reader test.

## 19. Migration strategies

| Strategy | When to choose | Risks |
|---|---|---|
| **Read-time upcast** | Raw event history is immutable; new readers support legacy | Maintaining migration code long-term |
| **Dual-field producer** | Old consumers still require the old field | Divergent fields / larger payloads |
| **Side-by-side event types** | Business fact changes significantly | Double counting if subscribing to both |
| **Canonical adapter service** | Many consumers need one stable interface | Added hop / availability / lag |
| **Archive rewrite** | Audited historical normalization required | Easy to lose provenance if rushed |
| **Projection rebuild** | Target/search/warehouse schema changes | Requires no-gap replay and deduplication |
| **Legacy decoder** | Old format is rare yet mandatory to read | Ongoing maintenance/security burden |

### 19.1. Read-time upcasters fit event sourcing

Raw events remain untouched; reader vN handles every writer version through a transformation chain. Pros: strong auditability and rebuild fidelity; cons: CPU overhead and long-lived migration code.

### 19.2. Rewriting an archive requires provenance

When migrating an old archive to a canonical layout:

- Preserve original event ID and source position.
- Record checksums and migration run IDs.
- Retain the writer schema identifier or record the original schema.
- Maintain mapping from old bytes to new records.
- Reconcile record counts, correctness, and deletions.
- Trigger no external side effects during replay.
- Maintain rollback and old-archive retention per policy.

### 19.3. Never treat a projection as an automatic source of truth

A normalized search index is derived data. It does not become the authoritative event log merely because it holds the new schema, unless the architecture executes a formal ownership transfer and guarantees complete history.

## 20. Safe rolling upgrades across producers and consumers

A standard rollout sequence when changes are **compatible**:

```mermaid
flowchart TD
    A["V1 producers / V1 consumers"] --> B["Deploy V2 reader reading both V1 and V2"]
    B --> C["Schema registry/contract gates"]
    C --> D["Canary V2 producer"]
    D --> E["Monitor DLQ and semantic metrics"]
    E --> F["Upgrade all remaining consumers"]
    F --> G["Stop emitting legacy field if safe"]
    G --> H["Keep V1 decoder for replay"]
```

### 20.1. Why upgrade readers first?

If producer v2 emits events unreadable by reader v1, older consumers fail immediately. Deploying readers first to accept both versions avoids the incompatibility window.

However, third-party or offline consumers may not upgrade on the same schedule. In those cases, you need dual-field output, adapters, or versioned public contracts.

### 20.2. Canary and shadow

Send a limited share of v2 events through the new pipeline and compare:

- Serialization/registry rejections.
- Unknown-field/version errors.
- DLQ backlog.
- Consumer lag.
- Accuracy of financial totals and counts.
- Event payload size.
- Visibility/permission semantics.
- Upcaster latency.

### 20.3. Rollback does not erase already-emitted events

If producer v2 rolls back to v1, v2 events already written to the log remain there, so consumers must still read v2 on replay or resume. Never roll back consumer code to a v1-only version while valid v2 bytes remain in the stream.

### 20.4. Stopping writes of old fields does not mean removing old readers

Even when zero v1 producers remain active, logs and backups can still hold v1 events for years. Remove the v1 decoder only after proving **no v1 data remains to be read**, or after a verified archive migration.

## 21. Event sourcing: replay is the strictest test

In event sourcing, aggregate state is reconstructed from history:

```text
OrderPlaced(v1)
ItemAdded(v1)
PaymentAuthorized(v2)
OrderConfirmed(v3)
    -> Current state of Order O42
```

### 21.1. Current version alone is never enough

A new projection listening only to live v3 events may look healthy, yet when rebuilding from the start it must handle:

- Legacy event types.
- Renamed fields.
- Retired enum values.
- V1/v2 state snapshots.
- Historical corrections.
- Deletions and tombstones.
- Events that once carried different domain semantics.

### 21.2. Snapshot schemas differ from event schemas

```json
{
  "snapshotSchemaVersion": 2,
  "aggregateVersion": 100,
  "aggregateId": "O42",
  "state": { "legacyTotal": 125000 }
}
```

Snapshot decoding/migration is a separate path. If a snapshot decoder is missing, the system may fall back to rebuilding from raw events if the full log exists; if the log was truncated, recovery may fail.

### 21.3. Never replay external side effects

Replaying `PaymentCaptured` to rebuild reports must **not** call the payment gateway to capture funds again. Replaying `OrderConfirmed` to rebuild a search index must not resend confirmation emails. Separate rebuild mode from business action dispatch, backed by idempotency at external boundaries.

### 21.4. Replay requires original metadata

- Event ID.
- Aggregate/source version.
- Event/commit timestamps.
- Original writer schema.
- Tenant/account scope.
- Deletion state.
- Causal/partition position if required by the contract.

Never generate a new event ID inside an upcaster and treat it as the same message.

### 21.5. Missing events are not harmless

If a snapshot is at `aggregateVersion=100` and the stream resumes at `102` because `101` was lost, a clean schema migration still does not guarantee a valid aggregate. Gap detection and recovery protocols are mandatory.

## 22. CDC schema evolution in NoSQL: envelope and payload

A CDC record may look like:

```json
{
  "op": "u",
  "source": {
    "database": "app",
    "collection": "orders"
  },
  "before": {
    "_id": "O42",
    "total": 125000
  },
  "after": {
    "_id": "O42",
    "money": {
      "minor": 125000,
      "currency": "VND"
    }
  }
}
```

This is an illustrative example. Not every connector provides full before/after images.

### 22.1. Two schemas can evolve independently

1. **Connector envelope schema:** `op`, `source`, metadata, timestamps.
2. **Source payload schema:** old and new fields of the document/item/row.

Upgrading the connector can alter the envelope even when source documents are unchanged. Changing documents alters the payload even when the connector is unchanged.

### 22.2. Full after-state vs. change description

A MongoDB change stream update may carry only modified fields, **not the full document**. If a consumer treats a partial update as a full replacement, it can inadvertently wipe fields that were not sent.

Inspect the event operation type, snapshot/lookup semantics, and whether enough fields are present to rebuild the target.

### 22.3. A schema-less source does not eliminate downstream schema issues

A NoSQL collection can contain both:

```json
{ "amount": 125000 }
```

and:

```json
{ "amount": "125000" }
```

Same field name, different types/semantics; the Java consumer must enforce explicit disambiguation rules rather than assuming two documents are equivalent just because keys match.

### 22.4. Deletes and tombstones

CDC can represent deletions via:

- A delete operation carrying the key.
- Old/new images depending on engine and configuration.
- A null-valued tombstone in a compacted log.
- A soft-delete status field.
- A TTL expiration event where supported.

Do not skip a null message merely because it “has no payload” if null represents a tombstone. Likewise, do not equate every TTL expiration with a user-initiated delete.

### 22.5. Identity reuse after deletion

If a record is deleted and its ID is later reused, a consumer holding a tombstone at `sourceVersion=100` may reject the newly created entity at `version=1`. Use incarnation/generation markers or non-reusable business IDs; schema versioning does not solve aggregate revision resets.
## 23. Message key schema evolution can be riskier than value evolution

An event stream may partition by key:

```text
key = tenantId#orderId
```

If a new producer changes this to:

```text
key = orderId
```

then new events for the same order may land on a different partition than older events. This affects:

- Ordering per aggregate.
- Stream processor state locality.
- Load distribution.
- Deduplication/compaction keys.
- Tenant isolation.
- Consumer replay checkpoints.
- Canonical state lookup paths.

### 23.1. Keys are part of the protocol

Do not treat changing a key like renaming an ordinary JSON field. With stateful consumers, you need a verified migration plan, dual-read/routing, or versioned topics.

### 23.2. Compacted logs

In a compacted topic, updates sharing the same key are retained as the latest record under compaction rules. Changing the key causes both the old key and new key to coexist as two logical identities.

Appropriate key mappings or tombstones are needed to prevent “two records representing one order” after a rebuild.

### 23.3. Tenant scope

If IDs are unique only within a tenant, removing `tenantId` from the key can cause records from different tenants to collide. Consumers must never treat `orderId` alone as globally unique if the source does not guarantee global uniqueness.

### 23.4. Switching regions/partitioners

Never assume offsets or integer sequences across two partitions are directly comparable. A source ordering change requires protocol versions or aggregate sequences sufficient for consumers to detect stale updates.

### 23.5. Event IDs must remain stable

A message republished during migration must not be treated as a second business event. Preserve `eventId`/business operation IDs or store deduplication mappings where needed.

## 24. How does schema evolution affect reports and projections?

A reporting consumer does more than deserialize events; it aggregates data according to business semantics.

For example:

```text
V1: OrderPlaced.total = gross amount including tax
V2: OrderPlaced.totalMinor = gross amount including tax
V3: OrderPlaced.money.minor = gross amount including tax
```

A valid representation migration must yield the exact same gross amount across all three versions. If consumer v3 adds `taxMinor` on top of `money.minor`, reports double-count tax even though parsing succeeds cleanly.

### 24.1. Event counts vs. entity state counts

An order can be `Placed` once yet have `StatusChanged` many times. If a schema migration replaces one event type with multiple events representing one intent, consumers must avoid counting one order twice.

### 24.2. Retractions and corrections

A refund or reversal is a new business fact, not a reason to mutate the amount of a historical raw `PaymentCaptured` event without an audit trail.

Reports can record adjustment events or recompute from canonical facts, provided auditability and effective timestamps are preserved.

### 24.3. Do not invent unrecorded metadata

If a new report requires `marketingChannel` and v1 events never recorded it, an upcaster must not assign `ORGANIC` to every legacy record. Display `UNKNOWN_LEGACY`, report historical coverage by period, or pull from another reliable historical source.

### 24.4. Replay requires target-side idempotency

Running an upcaster twice on the same raw event must yield the same canonical representation. However, the projector still needs protection against incrementing aggregates twice on broker redelivery. Use stable event IDs, per-aggregate version guards, atomic fact ledgers, or full recomputation.

### 24.5. Migrating while live events arrive

When v1/v2/v3 source events coexist:

1. Build target v4 from event history.
2. Normalize each event using its exact writer schema.
3. Join the live stream using a checkpoint/no-gap protocol.
4. Apply versioned, idempotent projections.
5. Compare counts and business totals at the exact same watermark.
6. Cut over read routing once criteria are met.
7. Maintain rollback capability and keep legacy version support as long as needed.

## 25. Unknown schema versions: reject safely instead of guessing

The consumer receives:

```json
{
  "eventType": "PaymentCaptured",
  "schemaVersion": 999,
  "eventId": "evt-unknown",
  "amount": 125000
}
```

There is no v999 reader. If the system falls back to “parse unknown versions as latest”, it can **trigger incorrect business effects**.

### 25.1. Failure classes to distinguish

| Error | Nature | Usually appropriate handling |
|---|---|---|
| Unknown future schema | Unsupported contract yet | Quarantine / deploy compatible consumer |
| Old unsupported schema | Missing legacy decoder | Restore upcaster/migration |
| Missing writer schema ID | Cannot resolve schema | Registry recovery, never guess-decode |
| Corrupt bytes | Invalid payload data | DLQ with evidence |
| Missing required field | Contract violation | Quarantine / producer fix |
| Semantically invalid | Parses cleanly, violates business rules | Do not apply side effects |
| Registry network timeout | Potentially transient | Bounded retry with backoff/deadline |
| Target database unavailable | Potentially transient | Idempotent retry |
| Authorization denied | Policy/configuration | Fail closed |
| CDC retention gap | Missing history | Snapshot/rebuild, do not skip |

### 25.2. Stop vs. DLQ and continue?

If the consumer maintains a search index for an entity and a single failing update can be repaired via current-state backfill, quarantining and continuing with reconciliation may be acceptable.

If the consumer is an accounting ledger requiring every event in sequence, skipping an event and advancing the offset breaks balances. You may have to **pause the partition** until fixed or handled via compensating protocols.

The decision depends on **semantic invariants and ordering**, not merely lowering consumer lag.

### 25.3. DLQ records must preserve recovery metadata

- Raw message bytes or a secure pointer.
- Original schema ID, version, and event type.
- Topic/partition/offset or source position.
- Event ID, aggregate ID, and tenant.
- Error class and secret-scrubbed stack trace.
- Timestamp and consumer version.
- Retry count and last attempt time.
- Retention/deletion policy.
- Replay workflow reference.

### 25.4. Do not spin in infinite retries on malformed events

If a failure is deterministic (such as a missing required field), hot-retrying identical bytes wastes CPU, spikes lag, and blocks pipelines. Quarantine and alert; never silently drop critical events.

## 26. Retention limits for events, schemas, and legacy readability

Replayability depends on more than still having raw event bytes.

| Component | Impact if lost too early |
|---|---|
| Event log/archive | Historical facts lost |
| Writer schemas / registry ID map | Binary bytes cannot be decoded |
| Legacy decoders/upcasters | New code cannot interpret old shapes |
| Snapshot schemas | Legacy checkpoints become unreadable |
| CDC log/resume tokens | Consumers cannot resume from old offsets |
| Encryption keys | Archive exists yet remains unreadable |
| Historical reference data | Units/IDs cannot be converted accurately |
| Deletion/tombstone ledger | Replay may resurrect deleted records |
| Stable event IDs | Deduplication fails, duplicating business effects |
| Schema/semantic docs | Unknown whether historical defaults hold |

### 26.1. Retention policies must be coordinated

Suppose a topic retains 7 days, the warehouse needs 2-year report rebuilds, yet no raw event archive exists. You cannot promise “full replay” based solely on 7-day Kafka retention.

Persist immutable archives/snapshots with schema metadata and explicit backup/migration contracts.

### 26.2. Do not retain PII indefinitely just for convenient replay

Privacy and legal retention may mandate deleting or anonymizing personal data. Design for:

- Event data minimization.
- Pseudonymization/anonymization where appropriate.
- Encryption and key lifecycle management.
- A deletion/tombstone ledger.
- Suppression in derived targets.
- Backups/restores that do not resurrect deleted data unlawfully.
- Rebuilding projections from policy-compliant sanitized sources.

### 26.3. Registry backups matter as much as event backups

If binary events embed schema IDs and the registry is wiped, a broker backup alone cannot guarantee deserialization. Run recovery drills combining logs, registry/ID mappings, codecs, and upcasters.

### 26.4. Bytes can survive while meaning is lost

Raw event `total=100` without knowing the unit is a classic example. You cannot recover an accurate monetary figure by inventing a random default. Retaining semantic contracts and historical reference data is part of data retention.

## 27. When producers and consumers span multiple teams or organizations

Public event contracts often outlive any single engineering team.

### 27.1. Maintain a formal publication process

- Catalog of event types and owners.
- Supported schema versions.
- Compatibility policies.
- Deprecation schedules.
- Consumer notifications.
- Changelogs and example payloads.
- Data sensitivity classification.
- Retention and replay commitments.
- Unknown enum/default handling rules.
- Rollback and incident contacts.

### 27.2. Offline clients

A mobile client may stay offline for months and understand only v1. Producer v3 cannot assume all clients upgraded. Place a versioned API/sync adapter on the server side instead of exposing raw CDC or internal Kafka events directly to mobile apps.

### 27.3. Consumer-driven contract tests

Consumers can supply fixtures and invariants that producers must preserve:

```text
Given writer v2 OrderPlaced,
reader accounting-v1 must still obtain:
  eventId
  amount in minor units
  currency or a proven legacy default
```

Producer CI validates contracts of actively supported consumers alongside schema registry checks.

### 27.4. Dual-publishing must not create two logical events

If a producer emits both `OrderPlacedLegacy` and `OrderPlacedV2` for one order:

- Both records must be defined as **two representations of the same fact**, not two orders.
- Carry correlation/event identity linking them.
- Ensure no consumer subscribes to both and double-counts revenue.
- Maintain a retirement plan to stop legacy publishing.
- Never attach independent payment side effects to both.

## 28. Verifying semantic fidelity, not just structure

A v1→v3 upgrade must preserve:

- Event ID, aggregate ID, and tenant scope.
- Event type and meaning.
- Numeric values, units, currencies, and precision.
- Event timestamp, commit order, and aggregate revision.
- Authorization-critical fields.
- Delete/tombstone semantics.
- Stable operation/deduplication identity.
- Accurate reporting business totals.
- Zero duplicate side effects during replay.
- Deterministic output across repeated runs.

### 28.1. Canonical semantic checksums

Compare normalized tuples such as:

```text
(eventType, tenantId, eventId, orderId, amountMinor, currency)
```

after canonicalization. Identical tuples after upcasting may come from different JSON byte layouts while representing the exact same business meaning.

### 28.2. Shadow consumers and shadow targets

During migration:

1. Keep the v1 consumer serving production.
2. Point the v2 consumer to a shadow database/index.
3. Have both process the same event stream or snapshot+live feed.
4. Compare results at the **exact same source watermark**.
5. Classify diffs into lag, schema, logic, or data loss.
6. Cut over only once acceptance criteria pass.
7. Keep rollback paths and legacy decoders intact.

### 28.3. New reports may differ due to bug fixes

Not every discrepancy is a regression. If v1 miscalculated gross totals and v2 fixes the bug, document the KPI definition change and establish a proper baseline; never force two numbers to match when semantic definitions intentionally changed.

## 29. CDC across NoSQL engines: there is no mandatory universal envelope

### 29.1. MongoDB Change Streams

- Insert, update, replace, and delete events have distinct shapes.
- `updateDescription` may include only modified fields.
- Full-document lookup and resume tokens depend on mode/config.
- Changing document fields/types can break older Java DTOs.
- Oplog retention and invalidated resume tokens require explicit recovery.

### 29.2. DynamoDB Streams

- Stream view types dictate whether keys, new images, or old images appear.
- `AttributeValue` types distinguish `S`, `N`, `M`, `L`, `NULL`, sets, and binary.
- Changing an attribute from `N` to `S` can break deserializers even when the attribute name stays identical.
- TTL deletions, global tables, and replication events follow specific service contracts.
- Retention is finite; rebuilding after prolonged downtime may require a snapshot.

### 29.3. Cassandra CDC

- Depends on engine version, connector, and schema metadata.
- CQL mutations and tombstones differ semantically from domain events.
- Source schema migrations can impact connector decoders.
- Never treat every row mutation as a complete business event with full context.

### 29.4. Redis Streams

- Stream entries hold application-defined fields/values without a built-in schema registry.
- Consumer groups, pending entries lists, and redeliveries require deduplication.
- `XTRIM` and retention policies can discard older history.
- Redis Pub/Sub cannot replace a persisted log when replay is required.
- Renaming a field on a producer breaks older Java consumers without an adapter.

### 29.5. Kafka Connect and Debezium

- Envelopes commonly include `before`, `after`, `source`, `op`, timestamps, and transaction metadata.
- Snapshot events, incremental events, and tombstones carry distinct semantics.
- Converters and Single Message Transforms (SMTs) can reshape payloads or registry subjects.
- Upgrading a connector version does not automatically ensure consumers understand the new shape.
- Test using real fixtures captured from both pre-upgrade and post-upgrade connector versions.

### 29.6. Key takeaway

**Compatibility must be defined at each boundary: source storage, CDC connector, serializer/registry, broker transport, and business consumer.** Calling something “CDC” does not imply a single standardized JSON format across NoSQL engines.

## 30. Unsafe migrations that alter event-type semantics

Initial contract:

```text
OrderPaid = payment authorized
```

A team wants to change this to:

```text
OrderPaid = payment captured
```

This is not merely schema evolution. They are different facts: an authorization can still fail at capture, be voided, expire, or partially capture.

### 30.1. If you keep the old name

Accounting consumer v1 may count every `OrderPaid` as captured revenue; after deployment, subsequent events mean something different. An upcaster “adding a status field” cannot repair v1 records that never recorded capture outcomes.

### 30.2. Design explicit new events

```text
PaymentAuthorized
PaymentCaptured
PaymentCaptureFailed
PaymentRefunded
```

And plan existing consumer migrations per use case:

- Search/read: may care about authorized/confirmed visibility.
- Revenue: counts only captured events.
- Notifications: each milestone triggers its own template.
- Fraud: requires the full event sequence.

### 30.3. When old facts cannot be upgraded into new facts

Do not relabel historical `PaymentAuthorized` records as `PaymentCaptured` by renaming them. Run a supplemental migration from an authoritative payment ledger if available, or explicitly mark historical coverage differences. **Never rewrite business history just to force type compatibility.**

## 31. Versioning strategy and boundaries

Multiple distinct versioning layers exist:

| Field | Scope | Example |
|---|---|---|
| API version | Public request/response | `/v2/orders` |
| Domain event type/version | Meaning of emitted fact | `PaymentCaptured` v2 |
| Serializer schema ID | Wire byte format | Registry schema 204 |
| CDC connector version | Envelope and conversion | Connector 3.x |
| Source document schema | Old vs. new item/document | `schemaVersion=5` |
| Aggregate revision | State transition order | `aggregateVersion=71` |
| Projection schema | Read target/index layout | `search-v4` |
| Snapshot format version | State checkpoint | `snapshotSchemaVersion=3` |

### 31.1. Do not collapse these into one “version”

`schemaVersion=3` and `aggregateVersion=71` are unrelated concepts. Incrementing a revision for a state update is not schema evolution.

### 31.2. Consumers read across multiple layers

A Java consumer reading an event from Kafka may need:

1. Registry schema ID to decode raw bytes.
2. Domain event version to upcast semantics.
3. Aggregate revision to reject stale/reordered events.
4. Projection version to write the correct target layout.

Missing any one layer introduces a distinct failure mode.

### 31.3. Migration ownership

One team owns source documents, another owns the CDC connector, and another owns search projections. Assign clear ownership and review gates per compatibility boundary; never let automatic driver upgrades silently change public event contracts.

## 32. Safe upgrade steps on a real pipeline

Suppose you are migrating `OrderPlaced` v1→v2 to add currency.

### Phase A — Discovery

1. Inventory all producers, consumer groups, batch readers, exports, and offline clients.
2. Identify every raw writer version still present in logs and backups.
3. Verify the historical contract of `total` and currency.
4. Establish retention/cutoff windows and data ownership.
5. Inspect schema ID mappings and registry backups.
6. Classify the change as breaking, additive, or semantic.

### Phase B — Contract

1. Choose canonical `totalMinor` and `currency`.
2. Define required/optional fields and verified defaults.
3. Confirm v1 historical data can convert accurately.
4. Select the registry compatibility mode.
5. Build golden fixtures and consumer contract tests.
6. Publish the migration guide.

### Phase C — Readers first

1. Deploy consumers supporting both v1 and v2.
2. Monitor v1 upcast rates.
3. Configure alerts for unknown versions and decode errors.
4. Shadow-replay v1 historical samples.
5. Verify reporting totals remain accurate.
6. Confirm rollout completion across instances.

### Phase D — New writers

1. Canary producer v2.
2. Verify registry registration and serialization.
3. Monitor consumer lag and DLQ rates.
4. Watch for unexpected unknown-field rejections.
5. Track cross-version metrics.
6. Gradually ramp rollout.

### Phase E — Controlled contraction

1. Retire producer v1 once no longer needed.
2. Drop the legacy field only after forward-compatibility readers are cleared.
3. Retain the v1 decoder throughout the replay horizon.
4. Update schema documentation and deprecation notices.
5. Test rebuilding projections from legacy archives.
6. Verify backups and deletion compliance policies.

## 33. Rare failure modes after rollback or restore

### 33.1. Producer rolls back while v2 messages remain in the log

If v1 code understands only v1, rolling back the consumer alongside the producer can stall the pipeline on a v2 event emitted before rollback. **Readers must retain support for every version already present in the log**, even when writers roll back.

### 33.2. Restoring the event log without restoring the registry

Raw Avro bytes reference schema ID 204, yet the newly restored registry either lacks ID 204 or assigned it to a different schema. Decoding fails—or worse, misinterprets fields silently. Event-log and registry-mapping backups must be consistent.

### 33.3. Rebuilding from an old snapshot and resuming a newer stream

If a snapshot reflects aggregate version 100 while the stream starts at 120, that is not a schema migration issue—it is a **data gap**. Enforce checkpoint/offset validation and gap-free rebuild protocols.

### 33.4. Delete events vanishing during compaction or migration

A deleted record can resurrect from an old backup or older event if tombstones or deletion ledgers are omitted. An upcaster processing an old update must never override a newer deletion/version.

### 33.5. Replay generating new IDs

If a migration job assigns fresh UUIDs to old events, consumers deduplicating by event ID may count totals twice. Preserve original identities or verified deterministic mappings.

### 33.6. Two sources emitting the same event type with different meanings

If Service A and Service B both emit `OrderUpdated` under the same version with conflicting semantics, registry shape checks may not catch it. Enforce clear namespaces/owners, event type contracts, and domain validation.

## 34. Operational metrics for schema migration

| Metric | Meaning |
|---|---|
| `events_by_schema_version` | Share of v1/v2/v3 writers currently observed |
| `consumer_upcast_count` | Number of legacy events upcasted |
| `upcast_error_count` | Migration failures broken down by version |
| `unknown_writer_schema_count` | Schema IDs that cannot be resolved |
| `unknown_event_version_count` | Unsupported domain schema versions |
| `schema_registry_fetch_errors` | Schema lookup failures |
| `schema_registry_cache_hit_ratio` | Writer schema cache efficiency |
| `contract_violation_count` | Records violating schema or semantics |
| `malformed_event_dlq_age` | Age of oldest failing event in DLQ |
| `replay_oldest_event_age` | Oldest event still served by current readers |
| `projection_rebuild_mismatch_count` | Source-vs-target diff at the same cutoff |
| `missing_cdc_offsets` | Continuity gaps in change streams |
| `duplicate_event_drops` | Deduplication count during replay/redelivery |
| `late_old_schema_events` | Legacy schema events appearing post-deprecation |
| `legacy_default_usage` | Count of historical default applications |
| `field_conflict_count` | Dual-field payloads carrying conflicting values |
| `semantic_checksum_mismatch` | Canonical migration diverging from baseline |
| `consumer_version_skew` | Instances still running older consumer builds |
| `deletion_replay_rejection_count` | Old events blocked by tombstone/version guards |
| `privacy_redaction_coverage` | Targets confirming policy deletion/redaction |

### 34.1. Selective structured logging

A migration log entry can include:

```json
{
  "eventType": "OrderPlaced",
  "eventId": "evt-100",
  "writerSchemaVersion": 1,
  "normalizedSchemaVersion": 3,
  "consumerVersion": "orders-read-v7",
  "migrationPath": "v1-v2-v3",
  "status": "UPCASTED",
  "sourcePosition": "opaque-token"
}
```

Never log full card numbers, emails, PII, or sensitive payloads solely to debug compatibility.

### 34.2. Alert when unexpected versions appear off-schedule

Receiving v4 before its decoder is deployed, or seeing v1 reappear after producers were declared fully decommissioned, indicates misconfiguration, rogue legacy workers, unexpected replays, or unupgraded partner integrations.

### 34.3. Separate lag from completeness

A consumer showing zero lag while silently skipping unreadable legacy-schema events is still broken. Track success, error, and quarantine counts alongside event positions and consistency checks.
## 35. Testing compatibility and replay under the failure model

An effective schema-evolution test suite validates **real historical data shapes**, **transport paths**, and **downstream consequences**.

### Test 1 — New reader consumes writer v1

Take raw v1 fixtures captured from real serialization and run them through the new reader. Expect accurate canonical business fields with no missing values or fabricated defaults.

### Test 2 — Old reader encounters writer v2

If the API guarantees forward compatibility, test the actual old reader against v2 payloads. Expect optional fields to be ignored safely without altering logic; otherwise, block old-reader/v2 overlap in rollout gates.

### Test 3 — Transitive compatibility

Given `v1→v2→v3→v4`, test the latest reader against **the oldest retained v1**, not just v3.

### Test 4 — Unknown future version

Reader v3 receives an event with `schemaVersion` 99. Expect explicit quarantine/unsupported-version failure rather than speculative v3 parsing.

### Test 5 — Missing vs. null vs. zero

Supply one v1 event missing `total`, one with `total=null`, and one with `total=0`. Expect the first two to be rejected when required, and zero handled according to business contract.

### Test 6 — Field rename

Old event carries `total`, new carries `totalMinor`. Expect upcaster v1→v2 to preserve value and unit without dropping or double-counting.

### Test 7 — Dual-field conflict

A transition event carries `total=125000` alongside `totalMinor=130000`. Expect producer/consumer validation to detect the conflict instead of silently picking one.

### Test 8 — New enum value

Reader v1 receives `PARTIALLY_REFUNDED`. Expect safe fallback or rejection; never coerce unknown values into `PAID`.

### Test 9 — Precision and overflow

Test monetary amounts exceeding `Integer.MAX_VALUE`, decimal JSON numbers, Protobuf signed/unsigned boundaries, and Avro numeric promotions. Expect exact contract preservation without truncation or wraparound.

### Test 10 — Event time preserved on replay

Replay a year-old event. Expect `occurredAt` and reporting date buckets to retain historical values rather than shifting to `now()`.

### Test 11 — Event ID preserved

Decode and upcast the same raw event multiple times. Expect a stable `eventId`, never newly generated IDs that break deduplication.

### Test 12 — Missing writer schema in registry

An Avro message references an absent schema ID. Expect properly classified failure rather than speculative decoding with another schema.

### Test 13 — Temporary registry outage

Test both cached and uncached schemas; verify retry/backoff/cache behavior without routing transient errors prematurely to DLQ.

### Test 14 — Producer rollback while v2 remains in the log

Producer v2 emits events and rolls back to v1. Expect active consumers to handle **both v1 and v2** rather than assuming every event is now v1.

### Test 15 — Rebuilding reports from an old archive

Recompute revenue tables across all writer versions. Expect exact accounting totals at the same cutoff without double-counting.

### Test 16 — CDC partial update

A connector emits a change description containing one modified field. Expect consumers not to treat it as a full after-image and erase remaining fields.

### Test 17 — Deletes/tombstones across upgrades

An older v17 update arrives after a v19 delete. Expect the target not to resurrect the deleted record; tombstone/version guards must hold.

### Test 18 — Key schema change

A producer changes the message partition key so events for one aggregate land on different partitions. Expect the migration strategy to preserve ordering/dedup or consumers to tolerate reordering safely.

### Test 19 — Consumer stalled past CDC retention

A resume token expires. Expect explicit gap detection followed by snapshot+CDC rebuild rather than restarting from “now” and assuming completeness.

### Test 20 — Semantic change without JSON type change

`totalMinor` stays a `long` yet shifts from gross to net. Expect semantic contract tests or architecture review to block it despite structural registry checks passing.

### Test 21 — PII retention and replay

An older event containing PII must be erased per policy. Expect restores and rebuilds not to re-expose suppressed information.

### Test 22 — Two consumer versions during rolling deployment

A new producer emits v2 while v1 consumers are still active. Expect compatible behavior to be verified or rollout gates to hold the producer until readers reach coverage.

### Test 23 — Snapshot schema differs from event schema

A new reader loads a v2 snapshot and replays v3/v4 events. Expect both decoder/migration paths to operate independently without skipping aggregate revisions.

### Test 24 — Unknown event type

An accounting consumer encounters `PaymentReversed` before its handler ships. Expect strict contract handling rather than treating it as payment captured.

### Test 25 — Converter change

Upgrade a connector/converter from JSON→Avro or modify SMTs. Expect downstream consumers to handle envelopes, schema IDs, and keys properly without silently dropping tombstones.

### Test 26 — Concurrent replay and live updates

A shadow projector ingests a v1 archive while the live stream is at v3. Expect state never to regress by aggregate version, with dependency resolution for delta events.

### Test 27 — Canary schema migration

Enable the new producer for a slice of traffic. Expect error metrics, DLQ, lag, and semantic assertions to stay within acceptance thresholds, with rollback preserving historical readability.

### Test 28 — Metadata stripped in export

An ETL job exports raw JSON payloads while dropping schema ID headers. Expect the recovery pipeline to detect missing metadata rather than guessing the wrong `schemaVersion`.

## 36. Common anti-patterns

| Anti-pattern | Why it fails | Better approach |
|---|---|---|
| “If JSON parses, it’s compatible” | Field meaning may have changed | Semantic contract tests |
| “New schemas only need to read new events” | Historical replay hits old versions | Golden fixtures and upcasters |
| Renaming a field directly | Both old and new readers may miss fields | Expand–migrate–contract |
| Adding a required field with no default | Old writers lack the data | Verified optional/default or upcaster |
| Defaulting missing amounts to 0 | Silently corrupts revenue | Presence validation |
| Defaulting currency from current account | History may differ | Historical contract / as-of lookup |
| Changing gross to net on the same field | Registry does not catch it | New event type / semantic version |
| Letting old readers ignore new security flags | Can leak restricted data | Fail closed / authorization authority |
| Mapping unknown enums to success | Corrupts business workflows | Explicit UNKNOWN, quarantine |
| Neglecting schema registry history | Avro bytes become undecodable | Back up and restore registry |
| Using schema ID as aggregate revision | Two distinct versioning dimensions | Separate metadata fields |
| Changing Protobuf field number on rename | Breaks wire compatibility | Keep tag; reserve retired ones |
| Reusing deleted Protobuf tags | Old bytes take on wrong meaning | `reserved` |
| Thinking Avro defaults let writers omit fields | Resolution differs from writer validation | Follow spec/contract rules |
| Deleting legacy decoders after producer rollout | Logs still hold old events | Retain throughout replay horizon |
| Upcaster querying live database state | Makes replay nondeterministic | Pure, versioned transformations |
| Upcaster minting UUIDs/timestamps | Breaks deduplication and time analytics | Preserve original metadata |
| Dual-publishing versions without correlation | Causes double-counting | Stable logical fact identity |
| Quarantining and skipping critical events | Leaves gaps in business/report state | Replay and repair protocols |
| Hot-retrying malformed events | Causes poison-pill loops | DLQ + triage |
| Treating CDC partial changes as full docs | Wipes fields in projections | Apply deltas or fetch full state |
| Ignoring tombstones due to null payload | Resurrects deleted records on rebuild | Explicit delete semantics |
| Changing partition keys without ordering migration | Causes stale writes/reordering | Key migration protocol |
| Comparing target counts at different watermarks | Confuses lag with migration bugs | Same-cutoff reconciliation |
| Calling payment gateways during projection rebuilds | Triggers duplicate external side effects | Isolate pure replay |
| Restoring logs without registry | Loses decoding metadata | Coordinated recovery |
| Purging archive PII while exports linger | Fails privacy compliance | End-to-end data lifecycle |
| Rolling back readers without supporting emitted v2 | Pipeline breaks even on writer rollback | Sticky compatibility |
| Testing only Avro/Proto schema validators | Misses accounting/reporting semantics | Business integration tests |
| Every team using generic event name “Updated” | Ambiguous ownership and semantics | Domain-specific types/contracts |

## 37. Case study: migrating OrderPlaced from v1 to v3 across multiple consumers

Suppose you have:

```text
Source:        NoSQL Orders
Producer:      Orders Service
Event log:     Kafka
Consumers:     Search, Billing, BI, Notifications
Archive:       Object storage (2 years)
Schema format: JSON with version envelope
```

V1 wrote `total` in VND minor units. V2 added currency. V3 nested both into `Money`.

### 37.1. Pre-deployment discovery

- Search needs only order ID and status.
- Billing needs exact amount and currency.
- BI needs revenue by commit day and currency.
- Notifications needs buyer language and event ID.
- Object-storage archive holds v1/v2 events.
- Older Java consumers may enforce strict JSON deserialization.
- Rolling deployments mean v1 and v2 instances coexist transiently.

### 37.2. Define the canonical model

```java
record OrderPlaced(
    String eventId,
    String orderId,
    Money money
) {}
```

Upcasters v1→v2→v3 preserve original IDs and metadata. Defaulting VND for v1 is allowed solely because the v1 contract was verified.

### 37.3. Test replay and reconciliation

Replay golden v1/v2 samples and verify canonical `Money`; then have a shadow BI consumer compute the same period at a fixed watermark. If totals diverge, classify root causes:

- Missing event.
- Currency conversion.
- Duplicate event.
- Temporal bucket shift.
- Field migration bug.
- KPI definition change.

### 37.4. Upgrade readers first

Deploy v3-capable readers and monitor upcast and unknown-schema metrics. If any v1 consumer cannot upgrade yet, producers must continue emitting a compatible shape or use an adapter.

### 37.5. Enable producer v3

Canary a fraction of traffic and verify:

- New v3 events carry `schemaVersion=3`.
- Writers populate `Money.minor` and `Money.currency` accurately.
- No duplicate legacy v1 event is emitted alongside as a second logical event.
- Registry/contract gates pass.
- Search, BI, and Billing outputs match expectations.
- DLQ stays within normal baseline.

### 37.6. Cutover and deprecation

Once all active consumers support v3 and business SLOs stabilize, stop emitting v1/v2. **Keep v1/v2 reader code** because the two-year archive still contains legacy records.

### 37.7. Rebuilding reports a year later

Consume v1/v2 from archive and live v3 events. The pipeline resolves each writer schema, upcasts, applies projections idempotently, and reconciles at the same watermark—triggering no duplicate emails/charges and preserving original event times.

### 37.8. When VND cannot be assumed for v1

If discovery reveals some v1 events were actually in USD, **halt the default-VND migration**. Locate authoritative source evidence, classify affected events, emit correction events, or surface unknown coverage explicitly. Schema-compatible serializers cannot invent missing business facts.

## 38. Rules for a durable event contract

An event definition should capture:

```yaml
eventType: OrderPlaced
owner: OrdersService
semanticMeaning: "Order recorded successfully"
schemaVersion: 3
identity:
  eventId: "unique per logical event"
  aggregateId: "orderId"
ordering:
  aggregateVersion: "monotonically increasing per order"
fields:
  money.minor:
    type: int64
    unit: "minor currency unit"
    required: true
  money.currency:
    type: ISO-4217-like code
    required: true
compatibility:
  historicalReaders: [1, 2, 3]
  unknownVersion: quarantine
retention:
  policy: "per retention and privacy contract"
```

This is an **illustrative contract template**, not a standardized configuration file for every registry.

### 38.1. Every required field needs a provenance

When adding a required field, ask:

- Where does the new writer get it?
- Can old writers supply it?
- Where does the new reader get a valid default?
- Should missing values be rejected?
- What is its privacy/sensitivity classification?
- Does it vary by tenant, region, or time period?

### 38.2. Public events require a change process

- Schema PR with owner approval.
- Compatibility checks.
- Consumer contract tests.
- Historical golden fixtures.
- Canary rollout.
- Registry backup/versioning.
- Metrics and rollback plan.
- Deprecation announcements.
- Recovery rehearsal.

### 38.3. Do not treat the schema registry as the sole store of business meaning

The registry tracks field structure, whereas semantic contracts must be versioned and documented explicitly. A `long` field does not indicate cents vs. VND, nor does a `string` explain what `PUBLIC` vs. `PRIVATE` authorizes.

## 39. Schema evolution implementation checklist

### Event design

- [ ] Does the event type represent a stable business fact?
- [ ] Are the owner/producer and consumer list documented?
- [ ] Are `schemaVersion`, `aggregateVersion`, `eventId`, and source position kept distinct?
- [ ] Do fields clearly specify type, unit, required/default/nullable rules?
- [ ] Is there an explicit policy for unknown enums and fields?
- [ ] Are domain event schemas separated from CDC payloads/envelopes?
- [ ] Is event key/partitioning recognized as part of the contract?
- [ ] Are semantic impacts assessed when adding security or payment fields?

### Compatibility

- [ ] Can the latest reader decode the oldest retained writer version?
- [ ] Must old readers decode new writers during rolling deployments?
- [ ] Are backward/forward/full/transitive modes chosen appropriately?
- [ ] Are exact JSON/Avro/Protobuf runtime rules verified?
- [ ] Are Protobuf field tags prevented from reuse?
- [ ] Are Avro defaults, aliases, and schema resolution understood accurately?
- [ ] Are permissive parsers prevented from masking semantic mismatches?
- [ ] Do golden fixtures exist for every historical version?

### Java upcaster

- [ ] Are bytes decoded strictly with the matching writer schema?
- [ ] Is the upcaster deterministic and free of side effects?
- [ ] Are event ID, timestamp, and aggregate order preserved unchanged?
- [ ] Are `now()` and live database lookups avoided as historical defaults?
- [ ] Are missing, null, and zero distinguished explicitly?
- [ ] Are numeric overflow, type checks, and currency codes validated?
- [ ] Are unknown schemas safely rejected or quarantined?
- [ ] Do semantic equality tests cover v1→latest?
- [ ] Are metrics emitted per migration path?

### Rollout, replay, and legacy data

- [ ] Are readers upgraded before enabling breaking writer shapes?
- [ ] Are canary and shadow consumers in place?
- [ ] Are version skew, DLQ, lag, and semantic totals monitored?
- [ ] Does rollback preserve readability of versions already emitted?
- [ ] Are archives and the schema registry backed up together?
- [ ] Do snapshot schemas have independent migration paths?
- [ ] Are CDC retention/offset gaps detected automatically?
- [ ] Do rebuilds avoid firing payment/email side effects?
- [ ] Do replayed events preserve stable deduplication identities?
- [ ] Are deletes/tombstones and privacy suppressions replayed accurately?
- [ ] Are legacy decoders retired only after no readable historical data remains?

### Operations and security

- [ ] Are registry caching and outage policies well-defined?
- [ ] Are alerts set for unknown schemas/types?
- [ ] Do DLQ entries hold sufficient metadata alongside a replay runbook?
- [ ] Do data minimization and PII retention comply with policy?
- [ ] Does consumer authorization fail closed on unknown flags?
- [ ] Do queries/reconciliations compare at identical cutoffs?
- [ ] Is operational ownership assigned per compatibility boundary?
- [ ] Have end-to-end restores of event logs + registry + upcasters been rehearsed?

## 40. Practice exercises

### Exercise 1 — Backward vs. forward

Reader v2 reads event v1; reader v1 reads event v2.

**Task:** Identify which test verifies backward compatibility, which verifies forward compatibility, and when full compatibility holds.

### Exercise 2 — Required field

V2 adds a required `currency` field missing in v1.

**Task:** Propose three ways to handle this and state the conditions making a default valid.

### Exercise 3 — Field rename

V1 has `total`; v2 uses `totalMinor`.

**Task:** Design an expand–migrate–contract rollout and a producer rollback plan.

### Exercise 4 — Semantic change

V1 `amount` is gross, while v2 `amount` is net using the same `long` type.

**Task:** Explain why a schema registry might pass while business reports fail; propose a new event type or new field.

### Exercise 5 — Null/missing/zero

Given three JSON records with `totalMinor` missing, `null`, and `0`.

**Task:** Define `OrderPlaced`'s policy and show how a Java validator distinguishes all three.

### Exercise 6 — New enum value

Producer emits `PARTIALLY_REFUNDED`; an older consumer only knows `PAID`/`REFUNDED`.

**Task:** Design safe unknown-enum handling for accounting.

### Exercise 7 — JSON unknown fields

A v1 Jackson POJO enforces strict unknown-field rejection, and v2 adds `channel`.

**Task:** Does forward compatibility hold? Describe how to fix the reader and what tests are needed.

### Exercise 8 — Avro default

Reader schema v2 adds `channel` with default `UNKNOWN`.

**Task:** Explain when the default applies and why it does not permit writers to omit the field arbitrarily.

### Exercise 9 — Avro rename

V1 `total` changes to v2 `totalMinor`.

**Task:** Show where aliases/reader schema resolution help and why unit changes still require a separate semantic upcaster.

### Exercise 10 — Protobuf tag reuse

Field `total_minor=2` is removed and tag 2 is reused for `is_test_payment`.

**Task:** Explain the risk and the purpose of `reserved`.

### Exercise 11 — Protobuf presence

An `int64` field returns `0`; you cannot tell whether the writer sent `0` or omitted the field.

**Task:** Propose a presence-supporting representation when business logic must distinguish them.

### Exercise 12 — Schema registry

A Kafka message carries schema ID 204, and the restored registry lacks ID 204.

**Task:** Describe the failure mode and design a backup/recovery plan.

### Exercise 13 — Java upcaster

From the three v1, v2, and v3 payloads in this lesson, implement a decoder returning the same `OrderPlaced` DTO.

**Task:** Do not use `now()`, generate new IDs, or default missing amounts to `0`.

### Exercise 14 — Golden fixtures

Consumer v4 must read events persisted since v1.

**Task:** Construct test fixtures and a version matrix so coverage goes beyond testing only v3→v4.

### Exercise 15 — Rollback

Producer v2 emits events for 10 minutes, then rolls back to v1.

**Task:** State which versions readers must still support and why code rollback does not remove already-emitted messages.

### Exercise 16 — Event sourcing snapshots

Snapshot has `snapshotSchemaVersion=2` while the event stream is at v4.

**Task:** Design separate snapshot decoding + event upcasting, and explain how to handle missing events between snapshot and stream.

### Exercise 17 — Delete/tombstone

A v19 CDC delete was applied, and later a backfill sends an old v17 update.

**Task:** Design a target-side guard preventing record resurrection.

### Exercise 18 — CDC partial update

The connector emits only `updatedFields.price`, yet the projector uses full-document replacement.

**Task:** Identify the bug and design a delta-application or full-document lookup fix.

### Exercise 19 — Event key

The key changes from `tenantId#orderId` to `orderId`.

**Task:** Identify ordering, deduplication, and tenant-isolation risks, then design a migration plan.

### Exercise 20 — Unknown schema

A consumer encounters `schemaVersion` 999.

**Task:** Justify choosing stop vs. quarantine vs. DLQ; state when continuing is acceptable.

### Exercise 21 — BI report rebuild

V1 records lack `marketingChannel` while v3 includes it.

**Task:** Design a report that surfaces historical coverage without fabricating `ORGANIC` for old data.

### Exercise 22 — Payment semantics

A team proposes changing `OrderPaid` from authorized to captured.

**Task:** Propose explicit new event types and an accounting consumer migration plan.

### Exercise 23 — Retention

The event log retains 30 days, the archive keeps 2 years, and the registry keeps backups for only 90 days.

**Task:** Analyze archive-readability risks and improve the backup contract.

### Exercise 24 — Shadow migration

V1 and v3 projectors process the same stream, yet totals diverge.

**Task:** Design same-watermark reconciliation and classify potential diff causes.

### Exercise 25 — End-to-end plan

A pipeline uses MongoDB → CDC/Outbox → Kafka Avro/registry → Java consumers → OpenSearch/warehouse.

**Task:** Build a full migration plan to rename the price field and add currency, covering consumer inventories, writer/reader compatibility, golden fixtures, schema registry, CDC envelopes, Java upcasters, rolling deploys, rollback, replay, deletion, observability, and privacy.

## 41. References

In production, always verify against the **exact versions** of your serializer, schema registry, database, connector, and Java SDK. The official resources below cover detailed compatibility rules:

- [Apache Avro Specification](https://avro.apache.org/docs/current/specification/) — writer/reader schema resolution, defaults, unions, aliases, and encoding.
- [Protocol Buffers Language Guide](https://protobuf.dev/programming-guides/proto3/) — field numbers, syntax, enums, and presence.
- [Protocol Buffers Updating a Message Type](https://protobuf.dev/programming-guides/proto3/#updating) — compatibility considerations when modifying messages.
- [JSON Schema](https://json-schema.org/learn) — validation and schema composition.
- [Confluent Schema Registry Compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html) — backward, forward, full, and transitive policies in the registry.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/) — topics, partitions, retention, and consumer processing.
- [Debezium Documentation](https://debezium.io/documentation/) — CDC envelopes, snapshots, schema history, and change events.
- [MongoDB Change Streams](https://www.mongodb.com/docs/manual/changeStreams/) — change event types, resume tokens, and full-document options.
- [DynamoDB Streams](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Streams.html) — stream views, records, and retention.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — CQL, schema, and CDC semantics.
- [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/) — stream entries, consumer groups, and retention.
- [Jackson Databind](https://github.com/FasterXML/jackson-databind) — `JsonNode`, `ObjectMapper`, Java mapping.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — tests and fixtures.
- [Microservices Patterns — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html) — persisting event emission intent alongside commits.
- [Microservices Patterns — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — duplicate delivery handling.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — change streams, event logs, schema evolution, and derived data.

A schema registry can enforce structural constraints, but **it cannot replace the domain team's responsibility to prove that event meaning stays intact**. Especially around money, access control, deletions, and historical replay, verification must go far beyond successful deserialization.

## 42. Conclusion

**Schema evolution in events is the ability to evolve data contracts over time while continuing to interpret already-persisted messages accurately.** Because an event can outlive many application releases, the key question is not merely “what does the new producer write?”, but also “how do new readers interpret history, do old readers break, and do downstream consumers uphold their business promises?”.

Always distinguish:

1. **Event schemas** from **NoSQL source schemas**, **CDC envelopes**, and **projection schemas**.
2. **Backward compatibility** (new reader reading old writer) from **forward compatibility** (old reader reading new writer) and **transitive guarantees**.
3. **Wire-format compatibility** from **semantic compatibility**.
4. **Schema version** from **event ID, aggregate revision, and source log offset**.
5. **Read-time upcasting** from **rewriting raw event history**.
6. **Rebuilding projections** from **re-executing business side effects**.
7. **Stored data bytes** from **the ability to decode and understand that data correctly**.

Whether using JSON, Avro, or Protobuf, apply evolution rules suited to your format, retain writer schemas and registry history, never reuse retired field numbers improperly, and never use defaults to paper over missing historical facts. In Java, a **pure, deterministic upcaster with strict validation and golden fixtures across every legacy version** is a dependable tool for preserving readability.

During rollouts, **upgrade readers before enabling potentially breaking writers**, monitor version skew, canaries, DLQs, and semantic metrics, and ensure rollbacks do not break readability of already-emitted messages. When replaying from CDC or event archives, preserve event IDs, ordering, tombstones, schema metadata, and privacy policies.

Finally, ask this question for every change:

> **Three years from now, if a brand-new Java consumer must replay the system's very first event, will it know precisely which schema wrote those bytes, which business facts occurred, how to migrate legacy records without fabricating facts, and how to rebuild projections without triggering duplicate side effects?**

When the answer is backed by clear processes and automated tests, schema evolution is genuinely safe — rather than just a newly deployed JSON payload.



