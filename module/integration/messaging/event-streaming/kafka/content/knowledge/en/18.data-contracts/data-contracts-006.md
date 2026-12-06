# Adding, Changing, Removing Fields, and Default Values

Kafka stores events in topics as immutable records: once a record is written, changing the data contract does not automatically modify old records. Since producers and consumers are deployed at different times, a single topic can also contain data from multiple application versions. New consumers must read old events; old consumers may have to read new events during rolling deployments; a replaying consumer may read data that has existed for days or months.

Therefore, adding, changing, and removing fields and setting default values are decisions about **schema evolution**. You must consider the data format (JSON, Avro, Protobuf), compatibility direction, Kafka data retention, producer/consumer deployment order, and business semantics of fields. A change can still break the system even if JSON parses cleanly, if consumers misinterpret the meaning of values.

## 1. An Event's Data Contract

An event contract describes the structure and meaning of data emitted by producers and relied upon by consumers. Example `OrderCreated` event:

```json
{
  "eventId": "evt-1042-01",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-20T10:15:00Z",
  "orderId": "order-1042",
  "customerId": "customer-77",
  "totalAmount": 125000,
  "currency": "VND"
}
```

Fields play different roles:

| Field | Role | Can It Be Changed Arbitrarily? |
|---|---|---|
| `eventId` | Unique identifier of the event occurrence | No; must stay stable across retries/replays of the same event |
| `eventType` | Event type and business meaning | Should not change meaning under the same name |
| `schemaVersion` | Application-managed contract version, if used | Needs clear increment and compatibility rules |
| `occurredAt` | Timestamp when the business event occurred | Do not switch to publish time without changing the contract |
| `orderId` | Aggregate identifier, often used as the Kafka key | Changes can affect partitioning and ordering |
| `totalAmount` | Monetary amount in the specified unit | Do not change unit or type without a migration |
| `currency` | Currency unit | Must not be inferred implicitly when missing without a rule |

Schemas describe data shape; contracts also cover field meaning, units, timezones, null rules, value ranges, ordering, and handling of absent fields. Two payloads both using type `number` where one is VND and the other is USD still constitute a business-level breaking change.

## 2. Backward, Forward, and Full Compatibility

Before adding or removing a field, determine which consumers and producers must remain compatible during the rollout.

| Mode | Question | Interpretation |
|---|---|---|
| Backward compatibility | Can consumers using the new schema read data written with the old schema? | New reader reads old writer data |
| Forward compatibility | Can consumers using the old schema read data written with the new schema? | Old reader reads new writer data |
| Full compatibility | Do both directions work? | New reader reads old data and old reader reads new data |
| Incompatible | Does either reading direction fail or alter meaning? | Requires a separate version/topic/migration strategy |

With Schema Registry, compatibility is usually checked per subject. Non-transitive modes compare the new schema against the most recent previous version; transitive modes check against prior versions within the subject scope. Transitive matters when consumers can replay very old data, not merely data from the immediately preceding version.

The terms backward/forward describe the reading direction between writer schema and reader schema. Do not confuse them with deployment order. If the system requires old consumers to read new events during a rolling deployment, forward compatibility is needed; if new consumers must replay old events, backward compatibility is needed.

## 3. Adding a New Field

Adding a field is usually the easiest change to manage, yet you still need to know how old consumers handle unrecognized fields and how new consumers handle old records missing the field.

For example, adding `sourceChannel` to indicate whether an order came from web, mobile, or store:

```json
{
  "eventId": "evt-1042-01",
  "eventType": "OrderCreated",
  "orderId": "order-1042",
  "totalAmount": 125000,
  "currency": "VND",
  "sourceChannel": "mobile"
}
```

### Conditions for Safely Adding a Field

- The new field should be optional or have a read default suitable for old data.
- Old consumers must ignore unknown fields or have a matching compatibility mechanism.
- New consumers must define behavior when old records lack the field.
- Never assign a fabricated value if that value falsifies business logic.
- The new field should not become required until all producers emit it and all old data has been handled per plan.

### Avro: New Fields Need Defaults for New Readers to Read Old Data

In Avro, when the reader schema has a field absent from the old writer schema, the reader needs a default for that field so schema resolution can supply a value when reading old records.

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.example.events",
  "fields": [
    { "name": "orderId", "type": "string" },
    { "name": "totalAmount", "type": "long" },
    {
      "name": "sourceChannel",
      "type": ["null", "string"],
      "default": null
    }
  ]
}
```

When a reader using the new schema reads a record written with the old schema, `sourceChannel` is read as `null`. Avro's default is a schema resolution rule when a field is absent in the written data; it does not modify old payloads in the topic and does not mean old producers start emitting that field.

Defaults only apply when the field is absent from the writer schema. If the writer schema includes the field and a record explicitly writes `null`, the reader receives `null`; Avro does not replace that explicit null with the default. A default in an Avro schema also does not cause producers to populate the new field during serialization.

### Protobuf: Adding a Field with a New Field Number

```protobuf
message OrderCreated {
  string order_id = 1;
  int64 total_amount = 2;
  optional string source_channel = 3;
}
```

Field numbers are wire format identifiers. When adding a field, pick a number never previously used in that message. Never reuse deleted field numbers. In proto3, `optional` distinguishes an unset field from a field explicitly set to its default value when presence matters.

For proto3 scalar fields not declared `optional`, an unset field is read as the type's default value (e.g., `0`, `false`, or empty string), and applications cannot distinguish it from a producer explicitly setting that exact value. Use `optional` when the contract needs to know whether a field is present.

### JSON / JSON Schema: Adding an Optional Property

```json
{
  "type": "object",
  "properties": {
    "orderId": { "type": "string" },
    "totalAmount": { "type": "integer" },
    "sourceChannel": {
      "type": ["string", "null"],
      "default": null
    }
  },
  "required": ["orderId", "totalAmount"]
}
```

Because the property is not in `required`, old records may omit the field. In JSON Schema, the `default` keyword is primarily an annotation describing a default value; standard validators do not automatically inject values into payloads. Applications must apply defaults explicitly if deserialized objects need specific values.

### Can Old Consumers Read the New Field?

Many JSON mappers ignore unknown properties by default, though not every consumer does. Consumers with strict unknown-property validation enabled, incompatible DTOs, or strict schema validators may reject payloads containing new fields. In Avro, readers typically ignore fields present in the writer schema but absent from the reader schema. In Protobuf, unknown fields are usually preserved as unknown fields in wire processing depending on the runtime.

Do not rely on an assumption that "this format is tolerant" without testing real consumers. Check all consumers reading the topic, including connectors, replay jobs, and third-party applications.

## 4. Default Values: Absent Field vs. Null Field

The following three states can carry different meanings:

```json
{}
```

```json
{ "sourceChannel": null }
```

```json
{ "sourceChannel": "mobile" }
```

| State | Possible Meaning |
|---|---|
| Field absent | Producer does not know the field yet, or lacks the information |
| Field present with `null` | Producer knows the field, and the value is absent/cleared, if defined by the contract |
| Field has a value | Producer supplied specific information |

Do not automatically treat missing and null as identical. For example, for `middleName`, missing may mean an older producer version did not send the field, while null may mean the user deliberately cleared their middle name. For `discountAmount`, missing may need a default of 0, whereas null may indicate it has not been calculated yet.

### Defaults Do Not Backfill Old Data

If the new schema declares default `sourceChannel="unknown"`, old records in Kafka keep their exact bytes and still lack the field. Reader schemas or applications can present the default value upon reading; brokers do not rewrite old records. If historical reporting requires normalized values, apply the logic in consumers/projections or run a separate migration job.

### Choosing Semantically Valid Defaults

| Field | Possible Valid Default | When Not to Use |
|---|---|---|
| `sourceChannel` | `"unknown"` if the contract allows classifying unknown sources | Do not use `"web"` merely because web is the most common channel |
| `retryCount` | `0` if absence truly means zero retries | Do not use if the field represents retries in another system with unknown history |
| `currency` | `"VND"` only if the contract/topic guarantees all records are VND | Do not infer from the service's locale or host country |
| `isGift` | `false` if absence is defined as equivalent to not a gift | Do not use if missing means the buyer was never asked |
| `occurredAt` | Usually has no safe business default | Never substitute consumer read time or deployment time |

Defaults should be defined in the contract and applied consistently by all consumers. Avoid letting each service pick a different default.

## 5. Changing Data Types or Field Meanings

Changing an existing field is usually riskier than adding a field. Old consumers may fail to parse the new type or parse it yet misinterpret the value.

| Change | Risk | Guidance |
|---|---|---|
| `int` to `long` | May be safe in some schemas like Avro via promotion, but DTO/JSON consumers might restrict types | Check schema format and all consumers; test boundary values |
| `number` to `string` | Consumers doing numeric calculations may fail | Add a new field, dual-write, and migrate |
| `amount` from VND to cents | Payload stays numeric yet meaning shifts 100x | Do not change the old field's meaning; create a new field/version and publish units |
| `timestamp` from local time to UTC | Consumers may misinterpret instants | Standardize format/timezone and perform a versioned migration |
| `customerId` from string to object | Consumer key/lookup logic breaks | Create a new field or new event version |
| Scalar to nullable | Old consumers may not handle null | Check presence/null semantics and compatible rollout |
| Rename field | In wire schemas, can equate to remove + add; affects generated code/JSON mappings | Dual-read/dual-write during the transition period |

Some formats support controlled type promotions. For instance, Avro allows certain numeric conversions like `int` to `long` and `float` to `double` per schema resolution rules. This does not mean every JSON/Java client or every value is safe. Check the compatibility checker and test with real data before relying on promotions.

### Do Not Change Meaning Under the Same Field Name

For example, `totalAmount` used to represent pre-tax total and is changed to post-tax total. The schema remains `long` and JSON parses successfully, yet reporting and reconciliation consumers can produce wrong numbers. This is a breaking change to the semantic contract.

If the meaning changes, create new fields like `grossAmount`/`netAmount`, add explicit currency/units, or create a new event type/version. Maintain the old field during the transition period and document its deprecation date.

## 6. Renaming a Field: Treat as Add and Remove

Renaming `customerId` to `buyerId` is not just a code refactor. Old consumers read `customerId`; new consumers may read only `buyerId`; historical events still carry the old name.

A compatible strategy is:

1. Add optional `buyerId`, keeping `customerId`.
2. New producers emit both fields with the same value during the transition period.
3. New consumers prefer `buyerId`, falling back to `customerId` when reading old events.
4. Update all consumers and replay jobs.
5. Once the support window for old producers/consumers expires and old data is handled per plan, stop emitting `customerId`.
6. Remove the old field from the schema only when no consumers need it and compatibility policies permit.

Do not dual-write two fields if they can diverge. If both exist and values conflict, the contract must define which field is the source of truth and how conflicts are resolved.

## 7. Removing a Field

Removing a field raises two questions:

- Do old consumers still need this field to read new events?
- Do new consumers still need this field when replaying old events?

In a system with rolling deployments, removing a field from producers before old consumers are upgraded can break old consumers. Removing a field from reader schemas too early can also lose information applications still need during replays.

### Safe Removal Workflow

1. Mark the field deprecated in contract documentation and notify consumer owners.
2. Deploy consumers that no longer depend on the old field, while still reading events with or without it.
3. Wait for all production consumers, batch jobs, connectors, and replay tools to transition.
4. Stop producers from emitting the old field; keep reading historical events if needed.
5. Monitor topic retention, archives, DLTs, and maximum replay windows.
6. Remove the field from the schema only after compatibility and replay requirements have been evaluated.

In Avro, removing a field from a new writer schema can break old readers if the old reader schema requires that field without a default. Old reader schemas need an appropriate default to read new records missing the field. In JSON, old consumers may reject messages when a required field is missing. In Protobuf, deleted field numbers and names must be marked `reserved` to prevent reuse.

### Protobuf: Reserving Deleted Fields

```protobuf
message OrderCreated {
  string order_id = 1;
  int64 total_amount = 2;

  reserved 3;
  reserved "legacy_channel";
}
```

Never reuse a deleted field number for another field. If reused, bytes from old records could be misinterpreted as a new field with an entirely different meaning. Reserving the name as well prevents name reuse in JSON/text representations and generated APIs.

### Retention Changes Compatibility Scope

If a topic retains data for 30 days yet a consumer only replays up to 7 days, the contract must stay compatible at least with data readable within 7 days plus any relevant archives/DLTs. If data is stored indefinitely or replayed from object storage, very old schemas must be accounted for.

Retention does not automatically guarantee old fields have vanished: records may still reside in backups, compacted topics, DLTs, or external storage outside Kafka. Relying solely on the main topic's `retention.ms` to remove a field is insufficient.

## 8. Enums, Unions, and New Values

Adding an enum value can break old consumers even when field structure is unchanged. For instance, a producer emits `status="REFUNDED"`, while an old consumer only knows `CREATED`, `PAID`, and `CANCELLED` and uses a switch without a default branch.

Principles:

- Consumers should have explicit handling for unknown enums: log, alert, ignore per contract, or route to DLT.
- Never map an unknown status to a business status with different side effects, such as `CANCELLED`.
- With Avro enums, reader schemas may need an enum default to read unknown symbols per resolution rules.
- With Protobuf, keep enum numbers stable; reserve numbers and names when removing values, and never reuse them.
- With JSON Schema, check `enum`/`const` because consumer validators may reject new values.

When adding a new status, deploy consumers that understand that status before producers start emitting it, unless contracts and consumers already handle unknown values safely.

## 9. Kafka Keys Are Part of the Contract

Schema evolution is not limited to values. Keys typically determine partitions, thereby affecting ordering and load distribution.

If `orderId` is currently the key and the producer switches to `customerId`, events for the same order may land in different partitions. Kafka only guarantees ordering within a single partition; changing keys can cause consumers to see events for the same aggregate across multiple partitions out of order.

Before changing a key, evaluate:

- Which entity requires ordering guarantees: order, customer, or account?
- Do consumers rely on the key for deduplication, state partitioning, or joins?
- Is topic migration or dual-publishing needed during the transition?
- Is the partition count changing simultaneously? Increasing partitions can also map keys to different partitions with the default partitioner.
- Can a stable `aggregateId` serve as the key while placing other identifiers in the value?

Changing keys should be treated as a behavioral contract change, even if the JSON schema does not change.

## 10. Expand-Contract: Producer and Consumer Rollout Strategy

For production event contracts, the safe approach is usually to expand first, transition consumers, and only then contract. This pattern is commonly called **expand-contract**.

```mermaid
flowchart TD
    A[Schema v1 running] --> B[Expand: add optional/default field]
    B --> C[Deploy consumers reading both v1 and v2]
    C --> D[Deploy producers emitting new field]
    D --> E[Monitor consumers and data]
    E --> F[Remove dependency on old field]
    F --> G[Contract: stop emitting then remove old field]
```

Recommended sequence when adding a field:

1. Define the new schema with appropriate optional/default fields.
2. Check compatibility in CI/Schema Registry.
3. Deploy new consumers first; consumers must read both old records missing the field and new records containing it.
4. Deploy new producers to begin emitting the field.
5. Monitor the proportion of records containing the field, deserialization/validation errors, and consumer lag.
6. Only after all consumers needing the field are ready should business logic treat the field as required.

Recommended sequence when removing a field:

1. Deploy consumers that no longer use the old field yet still accept historical records containing it.
2. Stop producers from emitting the old field.
3. Wait for old producers to stop, new data to lack the field, and replay requirements to be satisfied.
4. Remove the field from the schema per compatibility policy while retaining schema history.

Do not perform an add and remove in a single deployment if producers and consumers cannot be upgraded simultaneously.

## 11. Versioning Events and Schemas

Versions can be managed via Schema Registry IDs, subject schema versions, or a `schemaVersion` field in an event envelope. Avoid two conflicting sources of version truth.

| Management Approach | Pros | Considerations |
|---|---|---|
| Schema Registry version/ID | Tied to concrete schemas and compatibility checks | Depends on format/serializer and subject strategy |
| `schemaVersion` in payload | Easy to observe; supports plain JSON and routing logic | Applications must keep version aligned with the actual schema |
| Event type version (`OrderCreatedV2`) | Clear contract boundary on breaking changes | Increases event types and requires parallel consumer support |
| Topic version (`orders.v2`) | Isolates new streams and allows changing partitions/retention policies | Increases operational overhead; requires migration/bridges; avoid unnecessary fragmentation |

Do not bump a version just for adding a compatible field if Schema Registry already manages schema evolution. Conversely, breaking semantic or wire-format changes may warrant a new event type/topic version even if only a single field changes.

## 12. Testing Compatibility Before Release

A test that only serializes and deserializes with the same new schema does not prove compatibility. Cross-version testing is required:

| Writer | Reader | Objective |
|---|---|---|
| Old producer/schema | New consumer/schema | Verify backward compatibility and defaults for new fields |
| New producer/schema | Old consumer/schema | Verify forward compatibility during rolling deployments |
| Old producer/schema | Old consumer/schema | Preserve existing behavior |
| New producer/schema | New consumer/schema | Verify target contract |
| Very old historical event | Current consumer | Verify transitive/replay horizon |

Tests should use realistic sample payloads, including:

- New field missing.
- New field set to `null`.
- New field with default and non-default values.
- New enum or unknown values.
- Numeric boundary values (min/max) and values exceeding old types.
- Payloads with unknown fields, deprecated fields, and removed fields.
- Events with old keys and new keys if key migration occurs.

With Schema Registry, check compatibility against the right subject and right transitive/non-transitive mode. For JSON without a registry, use contract tests between producers and consumers rather than isolated DTO unit tests alone.

## 13. Java Example: Consumer Reading a New Field with Fallback

For JSON, wrappers can distinguish absent information from populated values. The example below illustrates applying a default at the application layer:

```java
public record OrderCreated(
    String eventId,
    String orderId,
    Long totalAmount,
    String currency,
    String sourceChannel
) {
    public String effectiveSourceChannel() {
        return sourceChannel == null ? "unknown" : sourceChannel;
    }
}
```

The `effectiveSourceChannel()` method is an application rule; Jackson does not automatically apply JSON Schema `default` keywords. If you need to distinguish missing from explicit `null`, a simple DTO may fall short because both can map to `null`; use a custom deserializer, `JsonNode.has()`/`hasNonNull()`, or a wrapper representing presence.

Example parsing manually to distinguish them:

```java
JsonNode root = objectMapper.readTree(payload);

boolean fieldPresent = root.has("sourceChannel");
boolean fieldHasValue = root.hasNonNull("sourceChannel");

String sourceChannel = fieldHasValue
    ? root.get("sourceChannel").asText()
    : "unknown";
```

Here `fieldPresent=false` means the field is missing; `fieldPresent=true` and `fieldHasValue=false` means the field is present with `null`. If the two cases carry distinct business meanings, preserve both flags in the model instead of collapsing them into one string.

## 14. Changes That Commonly Cause Breaking Changes

| Change | Why Dangerous |
|---|---|
| Adding a required field without a default | New consumers cannot read old events missing the field; old producers cannot send the required field |
| Changing a field's type | Old consumers may fail to parse or cast incorrectly |
| Changing unit/meaning while keeping name | Payload parses yet business logic computes wrong results |
| Renaming without dual-read/dual-write | Old consumers or replay tools cannot find the field |
| Removing a field as soon as producers stop emitting it | Old consumers and historical data may still need the field |
| Adding an enum without unknown handling in consumers | Old switches/validators may throw exceptions |
| Changing key/partitioning | Per-aggregate ordering and load distribution change |
| Switching null to missing or vice versa | Consumers may interpret "unknown", "deleted", and "default" differently |
| Changing timestamp format/timezone | Events may be ordered wrongly or assigned wrong business times |

## 15. Monitoring After a Contract Change

After rollout, monitor both schemas and consumer behavior:

| Signal | What to Check |
|---|---|
| Schema compatibility check | Was the new schema accepted by the registry under the right policy? |
| Serialization/deserialization errors | Can producers/consumers read the new schema? |
| Presence rate of new field | Which producers have not emitted the field or are still mid-rollout? |
| Rate of missing/null/default | Are consumers applying defaults unusually often? |
| Unknown enum/value count | Are producers emitting values consumers do not yet understand? |
| Consumer lag and DLT rate | Did the schema change stall partitions or increase poison records? |
| Event version by producer | Are old producers still emitting old schemas past the migration deadline? |
| Ordering/version gaps | Did changing keys or versions disrupt aggregate ordering? |

Do not rely solely on deserialization success rates. An event can deserialize cleanly yet still carry the wrong currency unit, timezone, or semantics. Track business metrics such as orders with negative amounts, events missing currency, or unrecognized statuses.

## 16. Lab Exercise: Safely Adding, Changing, and Removing Fields

Use a test topic `orders.events` with `OrderCreated` version 1.

1. Create schema v1 with `orderId`, `totalAmount`, and `currency` and publish some records.
2. Add optional `sourceChannel` with an appropriate default; register the new schema and verify backward compatibility.
3. Have a new consumer read v1 records lacking `sourceChannel`; verify the default is applied properly at the reader/application layer.
4. Have an old consumer read new records containing `sourceChannel`; verify unknown fields are handled per actual configuration.
5. Try sending `sourceChannel=null`, an omitted field, and a populated field; verify the three states are not conflated wrongly.
6. Try changing `totalAmount` from integer to string or changing units; verify compatibility checkers/tests catch the breaking change.
7. Try renaming `customerId` to `buyerId` using dual-write/dual-read and test both old producers and old consumers.
8. Mark a field deprecated, stop producers from emitting it, and verify new consumers can still replay historical events.
9. With Protobuf, remove a test field and reserve its number/name; verify the field number is never reused.
10. Run the old/new producer and consumer contract test matrix, including historical events.

Run this in a lab registry/topic. Never modify production schema subjects or delete fields used by consumers without a migration plan.

## 17. Pre-Merge Checklist for New Schemas

- Determine whether new fields are optional or required, plus the meaning of missing/null.
- Choose defaults grounded in business logic; never use convenient placeholders to mask missing data.
- Verify backward/forward/full compatibility aligned with the rollout.
- Enable transitive compatibility if very old data can still be replayed.
- Check consumer behavior on unknown fields and unknown enums.
- Never change type, unit, timezone, or semantics under the same field name without migration.
- When renaming, include a dual-read/dual-write phase and conflict-resolution rules.
- When removing Protobuf fields, reserve field numbers and names; never reuse numbers.
- Review keys and ordering if changing aggregate identifiers or partitioning.
- Deploy compatible consumers before producers when rolling deployments require it.
- Wait for the retention/replay horizon to pass before dropping support for reading old fields.
- Test old writer/new reader, new writer/old reader, and historical events.
- Monitor missing/null/default rates, schema errors, DLT, and business metrics post-rollout.

## 18. Common Misconceptions

- **Assuming adding a field is always backward compatible:** new readers must handle old records missing the field; in Avro, new fields typically need a default in the reader schema.
- **Assuming JSON Schema `default` automatically injects values:** `default` is typically an annotation; applications/validators must apply it explicitly.
- **Assuming missing and null mean the same thing:** they can represent two distinct business states.
- **Assuming a default updates historical records in Kafka:** old records keep their exact bytes; defaults only affect how they are read/interpreted.
- **Assuming numeric type changes are always safe:** promotions depend on format, clients, and value bounds.
- **Assuming a rename is just renaming a Java variable:** old events still carry the old field name and old consumers may need it.
- **Deleting a field right after producers stop emitting it:** replaying consumers may still need to read old data.
- **Reusing Protobuf field numbers:** historical bytes may be misinterpreted as the new field.
- **Checking schemas without checking semantics:** identical data types can still change units or meaning.
- **Assuming bumping a version solves every breaking change:** versions only help when paired with migration rules and consumers actually supporting multiple versions.

Safe contract evolution requires coordinating schema compatibility, business semantics, producer/consumer rollouts, and Kafka retention/replay windows. Adding fields as optional/default, transitioning changes via dual-read/dual-write, removing fields only after consumers and historical data no longer depend on them, and testing both compatibility directions reduces the risk of a single deployment breaking an entire event stream.
