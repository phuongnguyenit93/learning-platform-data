# Schema Migration

Application events are the data contract between the publishing module and the listening modules or receiving systems. Over time, business requirements change: adding attributes, changing data types, splitting fields, updating enums, or changing how dates and times are represented. If a producer deploys a new schema before consumers can read it, the event stream may fail deserialization or misinterpret the data's meaning. **Schema migration** is the process of evolving an event contract in stages so that producers, consumers, and historical data can operate together during the transition period.

Safe migration requires managing both the schema of new events and old events that remain in the publication store, Kafka topics, or archives. You need to know which consumers are reading, what data will be replayed, whether a change is compatible, and which version can be rolled back to. Simply changing a Java class and deploying everything at once is not enough to ensure distributed systems transition cleanly together.

## 1. Why must event schemas evolve under control?

Producers and consumers are often deployed independently. A producer may emit events using a new schema while a consumer is still running an older version. Conversely, a new consumer may need to read old records created months earlier.

A schema change can affect:

- Deserialization: the consumer cannot convert bytes into an object.
- Validation: the payload is missing required fields or contains out-of-range values.
- Mapping: the same field is interpreted with a different unit or meaning.
- Ordering and replay: a new consumer must read historical events as well.
- Downstream contracts: another system uses a field that was renamed or removed.
- Data retention: old events remain in storage longer than the lifecycle of a single application version.

For example, event v1 contains an `amount` field as an integer in the smallest currency unit. The new version wants to use a decimal amount and a currency. Simply changing the type of `amount` without conversion rules can cause older consumers to misread the value or fail.

Schema migration must preserve business meaning. Syntactic compatibility does not guarantee semantic compatibility: a field that still deserializes but changes from milliseconds to seconds can still cause severe bugs.

## 2. Distinguishing event schema, event contract, and schema registry

Three related but distinct concepts:

| Concept | Role |
|---|---|
| Event schema | Technical structure of the payload: field names, types, required/optional, and data rules |
| Event contract | Business meaning, emission conditions, semantics, owner, ordering, and how consumers use the event |
| Schema Registry | A service that manages schema versions, identifiers, and compatibility rules for supported formats |

A Schema Registry does not define business meaning on its own. Two schemas can be structurally compatible while changing a field's meaning. Conversely, a contract change may require migration even when the JSON structure does not change.

The Spring Modulith Event Publication Registry is also a different component. It tracks the publication of application events to listeners and their completed/incomplete status. It is not a Schema Registry and does not manage compatibility across payload versions.

For internal events used only within a single application, the schema can be managed alongside source code and contract tests. When externalizing events via Kafka or sharing them across multiple applications, you need a clear process for publishing schemas and enforcing consumer compatibility.

## 3. Determining compatibility before changing a schema

Compatibility describes the ability of writers and readers on different versions to exchange data. Common names in schema registries include:

| Mode | Question to answer |
|---|---|
| Backward | Can a new reader read data written with an old schema? |
| Forward | Can an old reader read data written with a new schema? |
| Full | Do both new readers with old data and old readers with new data work? |
| Transitive | Are compatibility rules checked only against the immediately preceding version or against the entire schema history? |

Specific checks depend on the format and Schema Registry. Avro, Protobuf, and JSON Schema have different compatibility rules; do not assume that adding a field or renaming a field behaves identically across all three formats.

When producers and consumers are deployed independently, check both directions:

- New consumers must be able to read existing old events.
- Whether old consumers might encounter new events during the rollout window.

If consumers need to be rolled out before producers, backward-compatible changes are usually preferred. If a new producer must run while old consumers still exist, ensure forward compatibility or apply a dual-write/dual-read strategy.

Technical compatibility does not replace contract tests. Tests must verify default values, units, nullability, and business semantics.

## 4. Classifying schema changes

Before choosing a migration approach, classify the change:

| Change | Risk | Common approach |
|---|---|---|
| Add optional field | Low if old consumers ignore unknown fields | Add field with clear default/optional semantics |
| Add required field | High for old data and old producers | Add as optional first, backfill/dual-write, then enforce required |
| Remove field | High if old consumers still use it | Stop reading first, stop writing later, remove in a later version |
| Rename field | Usually incompatible | Add new field, dual-read/dual-write during transition |
| Change data type | Usually incompatible | Add new field or version the contract |
| Add enum value | Can break old consumers | Consumers handle unknown values or use a new version |
| Change unit/meaning | Very high even when data type is unchanged | New field with clear name/contract and controlled migration |
| Change nested structure | Depends on format and reader | Compatibility tests, upcaster, or new version |

Do not treat renaming a field as an internal refactoring if payloads have already been stored or external consumers depend on it. An emitted event is historical data; changing a Java class does not change old records in the broker or archive.

## 5. Using the expand-migrate-contract strategy

A safe rollout splits migration into three phases:

1. **Expand:** extend the schema so old and new systems can coexist.
2. **Migrate:** move producers, consumers, and data step by step.
3. **Contract:** remove legacy fields or compatibility paths once no consumer depends on them.

Example of renaming `customerName` to `customerDisplayName`:

~~~text
Phase 1 — Expand
Producer writes both customerName and customerDisplayName
New consumer prefers customerDisplayName, falls back to customerName

Phase 2 — Migrate
Deploy new consumer to all receiving groups
Monitor consumer versions and new data

Phase 3 — Contract
Producer stops writing customerName
Consumer stops falling back
A later schema version removes customerName
~~~

During the transition phase, specify which field is the authoritative source if both fields appear with different values. Do not let producers and consumers pick different rules independently.

Do not delete the old field immediately after the producer stops writing it. Old consumers may still be reading previously stored data. Only contract after verifying all consumers have migrated and accounting for the retention/replay window of old events.

## 6. Example: adding an optional field

Suppose v1 has the payload:

~~~json
{
  "eventId": "d1a7c3d0-0000-4000-8000-000000000001",
  "orderId": "a3a0a1d0-0000-4000-8000-000000000001",
  "status": "PAID"
}
~~~

The new version adds `currency`:

~~~json
{
  "eventId": "d1a7c3d0-0000-4000-8000-000000000001",
  "orderId": "a3a0a1d0-0000-4000-8000-000000000001",
  "status": "PAID",
  "currency": "VND"
}
~~~

New consumers must handle old events that lack `currency`. A default can be used only if that default matches the semantics of historical data. If `currency` cannot be safely inferred, the field should not be assumed to be `VND`; keep an unknown state or retrieve it from an authoritative source.

With JSON, consumers typically ignore unknown fields if the deserializer is configured appropriately, but a producer adding a field does not guarantee every reader ignores it. Test actual serializers/deserializers and validation. With Avro, defaults on new fields play a role in schema resolution and must follow format rules.

## 7. Renaming or changing field types with dual-read/dual-write

Renaming a field should usually be done as adding a new field. For example, changing `totalAmount` from integer minor units to decimal:

~~~json
{
  "schemaVersion": 2,
  "totalAmountMinor": 125000,
  "totalAmount": "1250.00",
  "currency": "VND"
}
~~~

During the transition period:

- Producers write the new field and may continue writing the old field.
- New consumers prefer the new field; if missing, they convert from the old field according to published rules.
- Old consumers continue reading the old field.
- Metrics record how many events still require fallback.
- Once all consumers have upgraded and old data passes the window needing reading, producers stop writing the old field.
- A subsequent schema version removes the old field.

For monetary amounts, decimals must have clear scale and rounding rules. Do not convert integer minor units to decimal by guessing decimal places from the currency if the contract has not defined it. Also avoid floating-point numbers for money.

Dual-write increases payload size and creates two competing data sources. Define which field is authoritative during migration and test that both fields always represent the same value.

## 8. Managing enums and unknown values

Enums often break consumers when a producer adds a new value that old consumers do not recognize. For example, a consumer only knows `CREATED`, `PAID`, and `CANCELLED`, while the producer begins emitting `REFUNDED`.

Consumers can:

- Use a data type that allows unknown values and handle fallback.
- Map unrecognized values to an `UNKNOWN` state if business logic permits.
- Quarantine the event if the new value affects critical decisions.
- Emit the new value only after compatible consumers have been deployed.

Do not map every unknown enum value to an existing valid state such as `CANCELLED` or `PAID`; doing so corrupts business logic. If the new state carries important semantics, old consumers should halt or quarantine instead of proceeding on wrong assumptions.

Contracts should explicitly specify consumer behavior when encountering unsupported enum values and include tests for unknown values.

## 9. Versioning event contracts

Schemas can be versioned in one of the following ways:

- A `schemaVersion` field in the envelope.
- Version in the event type or logical target.
- Version in the topic name.
- Schema identifier stored in message headers or Schema Registry.

Envelope example:

~~~json
{
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "eventId": "d1a7c3d0-0000-4000-8000-000000000001",
  "occurredAt": "2026-11-25T10:15:30Z",
  "payload": {
    "orderId": "a3a0a1d0-0000-4000-8000-000000000001",
    "totalAmount": "1250.00",
    "currency": "VND"
  }
}
~~~

A version in the payload is helpful when the same topic contains multiple schemas or consumers need to choose a mapper. A Schema Registry ID pinpoints the exact schema used to write the record. Both mechanisms can coexist, though they should not be treated as identical.

Do not bump the version for internal changes that do not affect the contract. Conversely, semantic or type changes affecting consumers must be clearly documented. Versions must have a support policy and deprecation timeline for older versions.

## 10. Upcasting historical events

When a new consumer reads old events, it may need to convert old payloads to the new internal model. This conversion process is commonly called upcasting.

Example where v1 uses `amountMinor` and v2 uses decimal `amount`:

~~~java
OrderPaidV2 upcast(OrderPaidV1 oldEvent) {
    BigDecimal amount = new BigDecimal(oldEvent.amountMinor())
        .movePointLeft(2);

    return new OrderPaidV2(
        oldEvent.eventId(),
        oldEvent.orderId(),
        amount,
        oldEvent.currency()
    );
}
~~~

This example is only valid if the v1 contract specifies that `amountMinor` has two decimal places. If currencies have different scales or old data does not store currency, conversion needs metadata or an authoritative source. Do not apply a fixed division when historical semantics do not guarantee it.

An upcaster should:

- Be deterministic: the same old payload always produces the same new model.
- Not call external APIs or depend on mutable state.
- Have unit tests for every supported schema version.
- Preserve event ID, `occurredAt`, and causation metadata.
- Document which fields are derived and which cannot be recovered.

Do not mutate historical payloads in place in Kafka or archives just to fit a new schema. Consumers can upcast on read or run an audited migration to a new data store, depending on the architecture.

## 11. Migrating topics for incompatible contracts

If a change cannot be made compatible within the same topic, create a new versioned topic, for example:

~~~text
orders.order-paid.v1
orders.order-paid.v2
~~~

A transition plan may include:

1. Deploy v2 consumers and verify they can read the v2 topic.
2. Deploy producers emitting v2; if needed, continue emitting v1 during the transition period.
3. Compare record counts, event IDs, and processing results between both streams.
4. Switch downstream consumers to v2.
5. Monitor consumer lag and errors on v1/v2.
6. Stop emitting v1 once all consumers have moved.
7. Retain the v1 topic long enough for replay and audit per retention policy.

Dual-publishing can produce two records representing the same event. Consumers must not process both as two independent business events. Keep the same event ID or a stable migration identity so downstream can deduplicate; each consumer needs a rule for selecting the authoritative topic.

Do not change the meaning of a topic already used by multiple consumers without a rollout plan. Versioned topic names isolate contracts, though they also add operational overhead for ACLs, retention, dashboards, and decommissioning procedures.

## 12. Deploy consumers first or producers first?

Rollout order depends on the type of change:

| Change | Typical suitable order |
|---|---|
| Add optional field, new consumer understands it | Tolerant consumers first, producer emits field later |
| Consumers start falling back between new/old fields | Dual-read consumers first, dual-write producers later |
| Retire old field | Verify consumers no longer read old field, then producer stops writing, finally remove from schema |
| Incompatible change | Create new contract/topic version, deploy new consumers before switching producers |
| Add enum value | Consumers support unknown/new values first, producer emits new value later |

Before rollout, inventory every consumer: internal listeners, externalized consumers, data pipelines, analytics, replay jobs, and partner systems. An infrequently active consumer may still read old data when restarted.

Do not rely solely on all services having been deployed to conclude a migration is complete. Observe actual consumer versions, fallback rates, schema IDs, and topic backlogs.

## 13. Relation to Spring Modulith application events

In Spring Modulith, application events can be used between internal modules and externalized to external systems. For example:

~~~java
@Externalized("orders.order-paid.v1")
public record OrderPaid(
    UUID eventId,
    UUID orderId,
    Instant occurredAt,
    long schemaVersion
) {}
~~~

The logical target in the annotation identifies the externalization destination according to the integration in use. It does not automatically create a Schema Registry subject, Kafka topic, or serializer. Mapping the target to a physical topic and payload format must be configured in the integration/adapter.

When changing an event schema:

- Identify which internal listeners use the current event class.
- Identify which externalized consumers receive the payload.
- Check publications that are still incomplete and could be resubmitted after rollout.
- Maintain listener compatibility while old events are still being delivered.
- If changing the Java class, an adapter or mapper may be needed to keep the external contract stable.
- Test the publication lifecycle separately from schema compatibility and consumer behavior.

The Event Publication Registry tracks event delivery to listeners; it does not transform schemas automatically. Schema Registry (if used) manages payload schemas and does not replace publication tracking.

## 14. Managing historical data and replay

Old events may reside in many places: Kafka topics, event stores, archives, audit databases, or publication stores. Before dropping support for an old schema, determine how far back data may still be replayed.

You need:

- A list of supported schema versions.
- Upcasters/readers for every version requiring replay.
- Retention and archive policies.
- A dedicated consumer group for replay if reading from Kafka.
- Deduplication mechanisms preserving stable event IDs.
- Checkpoints and audit trails for the migration process.
- A plan for handling unconvertible payloads.

If Kafka retention is shorter than the business replay window, maintain a separate archive or event store. Do not assume the Event Publication Registry retains all completed historical events.

Replay can run over large datasets and generate heavy load. Use batching, checkpoints, rate limits, and separate projection generations if replay rebuilds read models. Do not alter offsets of active production consumers to run a migration if doing so could lose or duplicate work for the existing group.

## 15. Rollback and backward compatibility during transition

Schema rollback differs from rolling back a typical deployment. Once a producer has emitted new payloads, rolling back the producer binary does not remove new records already in the broker.

Before deployment, verify:

- Can old consumers read new payloads?
- Can old producers read new data from the database or event source?
- Does the v1 topic still receive records during rollback?
- Can emission of the new schema be stopped without losing events?
- If dual-publishing, how do you prevent duplicate consumer processing?
- When rolling back a consumer, can it read records emitted while the new version was running?

A good migration maintains a compatibility window long enough for rollback. If compatibility cannot be preserved, establish a forward-fix or controlled data conversion plan rather than assuming redeploying an old version restores the prior state.

## 16. Testing schema migration

A test suite should verify both new schemas and old data:

1. Deserialize fixtures for all supported schema versions.
2. Serialize new events and verify schema ID/version and payload.
3. Check backward/forward/full compatibility per registry policy.
4. Test missing optional fields, nulls, and defaults.
5. Test unknown enum values.
6. Test upcasters for historical events and determinism of output.
7. Test dual-write producers do not emit conflicting values.
8. Test dual-read consumers prefer the new field and fall back correctly.
9. Test v1/v2 topics and deduplication during dual-publish.
10. Replay old data through new consumers and verify business outcomes.
11. Simulate old consumers reading new payloads during rollout if compatibility requires it.
12. Test rollback and events emitted prior to rollback.

Keep realistic payload fixtures for each version in the test repository or contract test suite. Do not generate fixtures solely from current classes, as that does not represent historical schemas. With Schema Registry, test schema registration and compatibility modes in an isolated test environment.

## 17. Observing migration progress

Migration requires metrics and logs to know which consumers have transitioned and which data still uses old schemas:

| Metric | Purpose |
|---|---|
| Event count by schema version | Know whether producers are still emitting old versions |
| Consumer version | Track running consumer versions |
| Deserialization failure | Detect incompatible schemas |
| Upcast count | Measure the volume of historical events requiring conversion |
| Legacy field fallback count | Know if consumers still depend on old fields |
| Topic v1/v2 throughput | Monitor dual-publish streams |
| Consumer lag by topic/group | Determine if consumers have caught up |
| Quarantine count | Detect unconvertible events |
| Replay progress | Track checkpoints and processed event counts |

Logs should include event ID, schema version, event type, topic, consumer group, migration run ID, and upcast outcome when relevant. Do not use event ID or order ID as metric tags due to high cardinality.

Only contract an old schema when fallback counts remain at 0 for a sufficient period, old consumers have been decommissioned, and the replay window no longer requires reading that schema. Observing no old events on a single occasion does not prove it is safe to drop support.

## 18. Schema migration workflow

An actionable workflow:

1. **Inventory:** list producers, consumers, topics, schema versions, and historical data.
2. **Classify:** categorize the change as compatible or contract-breaking.
3. **Design:** define defaults, mappings, versions, upcasters, and rollout order.
4. **Validate:** verify schema compatibility and run contract tests.
5. **Expand:** deploy tolerant consumers supporting both old and new schemas.
6. **Migrate:** update producers, dual-write, or dual-publish as needed.
7. **Observe:** monitor fallbacks, errors, lag, schema versions, and replay.
8. **Contract:** retire old fields/topics once sufficient evidence exists.
9. **Retain:** keep fixtures/upcasters/archives according to the published support window.

Each step needs an owner and completion criteria. Do not proceed to contract merely because new code has been merged or deployed.

## 19. Checklist before releasing a new schema

Before releasing a new schema to production, confirm:

- The event contract has a clear owner and documented semantics.
- All internal and external consumers have been inventoried.
- The change has been classified and compatibility direction determined.
- Defaults, nullability, enums, decimals, timestamps, and units are unambiguous.
- New consumers can read old events still within retention.
- Old consumers can handle new events or rollout has already retired them.
- Upcasters are tested and do not depend on mutable data.
- Dual-read/dual-write has authoritative rules and deduplication.
- Topic versioning, Schema Registry, and ACLs are prepared if needed.
- Publication registry and retries continue working during transition.
- Replay, rollback, archival, and retention plans are in place.
- Metrics/alerts define when the old schema can be contracted.

Schema migration is the process of transitioning a contract across multiple producer versions, consumer versions, and historical data. By classifying compatibility, executing expand-migrate-contract, maintaining readers for old events, testing upcasters, and observing live consumers, Spring Modulith modules can evolve event contracts without disrupting communication between modules and integrated systems.
