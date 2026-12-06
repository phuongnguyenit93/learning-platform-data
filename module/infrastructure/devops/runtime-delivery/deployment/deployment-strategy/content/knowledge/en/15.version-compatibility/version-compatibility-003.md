# Managing Event and Message Schema Changes

## 1. Why Must Schema Changes Be Managed?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level, while practicing traffic shifting, health checks, release observation, ensuring data compatibility, and rollback on Kubernetes or cloud platforms. When services communicate via an event broker, queue, or message bus, version changes also affect messages already written earlier and consumers that have not yet been updated.

An event emitted by a producer today can sit in a broker for hours, be processed by a consumer later, land in a dead-letter queue and be replayed days later, or be used to backfill data during a migration. Therefore, an event or message schema is a contract that outlives a single deployment.

**Schema evolution** is the process of changing data structure or meaning over time while preserving communication across active producers, consumers, and running versions. A change is safe only when all involved parties understand the new data, old data, and how to handle unknown elements.

This lesson focuses on managing schemas for:

- Domain events emitted after a business action occurs.
- Queue messages used for asynchronous processing.
- Command messages instructing a service to perform an action.
- Long-lived events stored for replay, audit, or rebuilding read models.
- Messages traversing multiple services, topics, partitions, or deployment regions.

After this lesson, learners will be able to:

1. Explain producer/consumer compatibility and schema evolution.
2. Distinguish backward, forward, and full compatibility.
3. Assess the impact of adding, deleting, renaming, retyping, and changing the meaning of fields.
4. Design schemas for JSON, Avro, and Protocol Buffers.
5. Use a schema registry, data contracts, and contract tests to govern changes.
6. Sequence producer/consumer deployments appropriately for each type of change.
7. Handle old events, replays, backfills, retries, and dead-letter queues.
8. Determine when a new event version or multi-stage migration is needed.
9. Combine schema evolution with progressive delivery and rollback.

## 2. Schemas Are Contracts Between Producers and Consumers

The producer creates and sends messages. The consumer reads messages and interprets the data to perform an action or update state. The two components may be deployed at different times, by different teams, and across different clusters.

For example, an Order service emits an `OrderPlaced` event:

~~~json
{
  "eventId": "evt-10001",
  "eventType": "OrderPlaced",
  "occurredAt": "2026-11-30T10:15:00Z",
  "data": {
    "orderId": "ord-501",
    "customerId": "cus-81",
    "totalAmount": 1250000
  }
}
~~~

Consumers can use this event to:

- Deduct inventory.
- Send notifications to customers.
- Generate invoices.
- Update reports.
- Sync to an analytics system.

A schema change can affect multiple consumers even if the producer modifies only one service. If the producer starts sending `totalAmount` as a string, a consumer parsing an integer may fail. If the producer drops `customerId`, an email consumer may lack required data. If `totalAmount` changes units from VND (đồng) to thousands of VND while keeping the same field name, the message still parses, yet business outcomes are wrong.

Thus, distinguish between:

- **Structural compatibility:** whether consumers can parse and read the message structure.
- **Semantic compatibility:** whether field meanings, units, business rules, and emission timing remain identical.
- **Operational compatibility:** whether consumers can process messages under retries, replays, high load, and mixed versions.

A schema registry can usually verify part of structural compatibility. It cannot automatically prove that business semantics remain valid.

## 3. Types of Schema Changes

### 3.1. Adding Fields

Adding an optional field is typically the lowest-risk change if old consumers ignore unknown fields and new consumers can read old messages where the field does not yet exist.

Example adding `currency`:

~~~json
{
  "orderId": "ord-501",
  "totalAmount": 1250000,
  "currency": "VND"
}
~~~

Decisions to make:

- Is the field required immediately upon release?
- Is the default value genuinely valid in business terms?
- Will old consumers reject unknown fields?
- Can new consumers handle messages lacking this field?
- Might the producer emit messages with the field null, missing, or empty?

If the new consumer needs `currency`, do not immediately emit a required field and assume all old events already contain it. You can roll out in multiple steps: add an optional field, update consumers to read old messages too, then have the producer write the field; only later consider requiring the field in the contract.

### 3.2. Removing Fields

Removing a field can break old consumers reading that field. Before deleting, locate every consumer, dashboard, pipeline, replay job, and data lake using the field.

A safe sequence:

1. Mark the field as deprecated in documentation and schema.
2. Update consumers so they no longer depend on the field.
3. Monitor telemetry confirming no consumers are reading it.
4. Stop the producer from writing the field if needed.
5. Wait through retention, replay, and backfill windows that may still use the old schema.
6. Only then delete the field in a verified schema change.

Do not delete a field just because the primary consumer service has been updated. A weekly analytics job or an old consumer in another cluster may still need it.

### 3.3. Renaming Fields

Renaming is typically equivalent to deleting the old field and adding a new field. Some formats support aliases or mapping mechanisms, but do not assume every serializer and consumer interprets them identically.

You can use a transition phase:

- Producer emits both old and new fields.
- Consumer reads the new field and falls back to the old field.
- Telemetry tracks the rate of messages still missing the new field.
- Once all consumers have migrated, the producer stops emitting the old field.
- After the compatibility window, the new schema drops the old field.

If both fields appear together, explicitly define which field is the source of truth and how to handle differing values.

### 3.4. Changing Data Types

Changing types can cause parse failures, loss of precision, or misinterpretation.

Examples:

- `amount`: integer → string.
- `customerId`: integer → UUID string.
- `createdAt`: epoch milliseconds → ISO-8601 timestamp.
- `items`: object → array.
- `price`: currency in VND (đồng) → currency in minor units.

Do not treat a "wider" new type as always compatible. An old consumer may not understand the new type; a new consumer may fail to parse old messages. For money, timestamps, and quantities, explicitly define units, timezones, precision, and rounding rules.

If a type change cannot be made compatible, create a new field or new event version, migrate consumers along a roadmap, and retire the old field after the support period ends.

### 3.5. Changing Enums or Value Sets

Adding an enum value can break consumers that use exhaustive `switch` statements or reject unknown values. For example, adding `ON_HOLD` to order status can break an old consumer that knows only `CREATED`, `PAID`, and `CANCELLED`.

Consumers should have an appropriate unknown-value branch, such as storing an unrecognized status, logging a warning, and avoiding erroneous side effects. However, do not silently coerce an unknown value into another business status.

Before a producer emits new values, confirm relevant consumers have been updated to understand or safely handle them.

### 3.6. Changing Meaning Without Changing Structure

This is a dangerous kind of change because schema validation may still succeed.

For example, `totalAmount` previously meant tax-inclusive total and later changes to tax-exclusive. Or `occurredAt` previously meant when the business event occurred and later changes to when the message was published.

Field name, type, and requiredness do not change, yet consumers get different results. Treat semantic changes as contract-breaking changes. Use a new field or a new event type/version, document the definition clearly, and migrate consumers in a controlled way.

## 4. Backward, Forward, and Full Compatibility

These terms describe message readability between a producer's schema (writer) and a consumer's schema (reader). Always state the reading direction to avoid confusion.

### 4.1. Backward Compatibility

The new schema can read data written with the old schema.

In other words, new consumers can read old messages. This matters when consumers are deployed before producers: new consumers must handle existing data in the broker or old replayed data.

For example, a new consumer adds a `currency` field while providing a valid default when reading old messages lacking that field. In formats such as Avro, defaults in the reader schema participate in field resolution.

### 4.2. Forward Compatibility

The old schema can read data written with the new schema.

In other words, old consumers can continue reading new messages. This matters when producers are updated before consumers, or when new messages arrive while some consumers still run old versions.

For example, the producer adds an optional field and old consumers ignore unknown fields. This is safe only if the format, serializer, parser, and consumer logic genuinely allow unknown fields.

### 4.3. Full Compatibility

Full compatibility requires both directions:

- New consumers can read old messages.
- Old consumers can read new messages.

This is a valuable target when producers and consumers release independently, run in mixed-version overlap, or are owned by multiple teams.

However, structural full compatibility does not guarantee that semantics, ordering, or side effects remain correct. Contract tests and business verification are still required.

### 4.4. Summary Table

| Mode | Question | Supported Scenario |
|---|---|---|
| Backward | Can the new schema read old data? | New consumers deployed before producers; replaying old events |
| Forward | Can the old schema read new data? | New producers emit before all consumers are updated |
| Full | Can both new and old consumers read each other's data? | Independent producer/consumer releases, mixed-version |
| None | No compatibility check | Use only with external controls and explicit risk acceptance |

Some schema registries offer `BACKWARD_TRANSITIVE`, `FORWARD_TRANSITIVE`, or `FULL_TRANSITIVE` modes. The key distinction is checking against only the latest schema versus the entire registered history. Read your registry's exact definitions; mode names and defaults vary by product.

### 4.5. Compatibility Over Time

Suppose there are three schema versions:

- V1: only `orderId` and `amount`.
- V2: adds optional `currency`.
- V3: adds optional `taxAmount`.

A V3 consumer can read V1 if it handles missing new fields. However, if V3 removes `amount` or changes its semantics, V1 replays and consumer rollbacks can fail.

If a registry compares V3 only against V2, it might miss a change that breaks V1. For topics with long retention or historical consumer replays, consider transitive compatibility and test against all schemas actually present in stored data.

## 5. Design Rules for JSON, Avro, and Protocol Buffers

No single rule applies identically to every format. Schema resolution, unknown field handling, defaults, and enums differ.

### 5.1. JSON and JSON Schema

JSON is flexible, readable, and often used for REST events or messages. However, consumers may parse JSON into objects and apply strict validation.

Example simple JSON Schema:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["orderId", "amount"],
  "properties": {
    "orderId": {
      "type": "string"
    },
    "amount": {
      "type": "integer",
      "minimum": 0
    },
    "currency": {
      "type": "string",
      "default": "VND"
    }
  },
  "additionalProperties": true
}
~~~

Points to watch:

- Optional fields should not be placed in `required` until data presence is guaranteed.
- `default` in JSON Schema is primarily metadata for validators/tools; not every validator automatically injects defaults into payloads.
- `additionalProperties: false` can cause consumers or validators to reject new fields, turning an additive change into a breaking change for strict validators.
- `null` differs from a missing field. If `null` is allowed, the schema must allow it explicitly.
- Changing `type`, `enum`, `required`, or constraints can invalidate old or new messages.
- Consumers should handle unknown fields intentionally and never rely on JSON property order.

If using JSON Schema for compatibility checks, know which rules your schema diff tool enforces. Do not assume every optional-field change is accepted by every registry.

### 5.2. Avro

Avro stores schemas separately and uses both a writer schema and a reader schema to resolve data. Resolution allows changes such as adding fields with defaults in the reader schema or skipping writer fields no longer needed by the reader.

Example Avro schema:

~~~json
{
  "type": "record",
  "name": "OrderPlaced",
  "namespace": "com.example.events",
  "fields": [
    {
      "name": "orderId",
      "type": "string"
    },
    {
      "name": "amount",
      "type": "long"
    },
    {
      "name": "currency",
      "type": "string",
      "default": "VND"
    }
  ]
}
~~~

Key points:

- Adding a field to the reader schema requires a default to read old records lacking that field.
- A reader can ignore fields in the writer schema that the reader does not need.
- Renaming a field requires aliases or a transition plan; do not rename directly.
- Type changes are compatible only for specific Avro-supported promotions; verify exact type pairs.
- Defaults must have valid types and values per the schema.
- Changing `namespace` or record `name` can affect resolution.

Test both writer V1 → reader V2 and writer V2 → reader V1 if the system requires full compatibility.

### 5.3. Protocol Buffers

Protocol Buffers (Protobuf) use field numbers in the wire format. Field numbers are the primary field identifier; field names primarily serve source code and JSON mapping.

Example:

~~~protobuf
syntax = "proto3";

message OrderPlaced {
  string order_id = 1;
  int64 amount_minor = 2;
  string currency = 3;

  reserved 4;
  reserved "legacy_note";
}
~~~

Important rules:

- Never change the field number of a released field.
- Never reuse deleted field numbers; use `reserved`.
- Also reserve deleted field names to avoid accidental reuse in JSON/text mappings.
- Adding a new field with a new number is generally additive on the wire, but old consumers and business logic must still handle it appropriately.
- Changing field types or wire types can cause errors or misinterpretation; do not change types arbitrarily.
- Changing `repeated`, `optional`, `oneof`, or `map` requires checking semantics and generated code.
- When adding enum values, old consumers must handle unknown numeric values safely.
- Do not rely on unknown fields being preserved across every parse/serialize step, especially when messages pass through JSON or different runtimes.

In `proto3`, scalar fields can have different presence semantics depending on declarations and language edition/features. When you need to distinguish "field omitted" from "default value sent," use explicit presence such as `optional` or an appropriate structure, and test generated code for your target languages.

### 5.4. Quick Comparison

| Aspect | JSON / JSON Schema | Avro | Protobuf |
|---|---|---|---|
| Field identifier | Property name | Field name and schema resolution | Field number |
| New field | Depends on validator and consumer | Reader default is critical | New number; check consumers |
| Removing field | Consumers may still need old field | Reader/writer resolution has specific rules | Reserve number and name |
| Renaming | Usually remove + add | Aliases can help | Wire number stays the same; source/JSON names have impact |
| Unknown fields | Parsers may keep or drop depending on implementation | Handled by schema resolution | Binary runtime often preserves, but do not rely on it across all conversions |
| Schema governance | JSON Schema validator/registry | Avro schema + registry | `.proto`, compiler, and registry |

Choose a format based on system requirements, but every format requires a versioning process, compatibility checks, producer/consumer tests, and replay management.

## 6. Schema Registry and Data Contracts

### 6.1. What Does a Schema Registry Do?

A Schema Registry stores and manages registered schemas, schema versions, subjects or scopes, and compatibility rules. Producers or consumers can use schema IDs to encode/decode messages in supported formats.

A registry can help:

- Prevent producers from registering schemas that violate the chosen compatibility mode.
- Issue schema IDs and manage version history.
- Let consumers fetch the appropriate schema to decode messages.
- Track schemas in use by topic or subject.
- Enforce review workflows and registration permissions.

A registry does not automatically guarantee:

- Producers emit events at the right business moment.
- Consumers process semantics correctly.
- No duplicate events exist.
- Old data has been backfilled.
- All consumers have upgraded.
- No messages are written by a producer bypassing the registry.
- Safe rollback against already-emitted data.

Therefore, a registry is one control layer within a data contract, not the entire solution.

### 6.2. Subjects and Compatibility Scope

A schema registry can bind schemas to subjects by topic, record name, or a custom naming strategy. Subject scope determines which schemas are compared against one another.

For example, if two different event types share one topic, using a single shared subject can make compatibility checks overly strict or fail to reflect each event's true contract. Conversely, making subjects too granular can miss interactions across events within the same domain.

Define:

- Which event types have separate schemas.
- Which topics carry multiple event types.
- Which producers have permission to register schemas.
- Which consumers are allowed to use which schema versions.
- How long retention/replay windows require preserving schemas.
- Which compatibility mode applies to each subject.

### 6.3. Schema Checks in CI/CD

Pipelines should verify schemas before artifacts are released:

1. Lint schemas and check naming conventions.
2. Compare against registered schemas according to the compatibility mode.
3. Run serialization/deserialization tests.
4. Run the compatibility matrix across supported producer/consumer versions.
5. Run contract tests for critical events.
6. Verify migration, replay, and default values.
7. Package schema version/ID with release metadata.
8. Allow publishing only after required checks pass.

A compatibility-breaking schema change may be acceptable if a new event type/version is created with a clear migration plan. Never disable compatibility checks just to make a pipeline green without documented exceptions and approvers.

### 6.4. Example Declarative Policy

The YAML below is an illustrative policy, not the exact configuration syntax of a specific registry:

~~~yaml
eventContract:
  subject: orders.OrderPlaced
  format: avro
  compatibility: BACKWARD_TRANSITIVE
  owners:
    producer: order-service
    consumers:
      - inventory-service
      - billing-service
      - analytics-pipeline
  retention:
    replayWindowDays: 30
  requiredChecks:
    - schemaLint
    - compatibilityCheck
    - producerConsumerContractTest
    - replayFixtureTest
~~~

Compatibility mode names, subjects, and retention settings must map to actual tooling. Keep the list of known consumers and owners up to date so reviews do not rely solely on the registry.

## 7. Envelopes, Event Types, and Schema Versions

### 7.1. Separating Envelope from Payload

An envelope contains common metadata for routing, tracing, and event lifecycle management. The payload contains event-specific business data.

An envelope may look like:

~~~json
{
  "eventId": "evt-10001",
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "occurredAt": "2026-11-30T10:15:00Z",
  "producer": "order-service",
  "aggregateId": "ord-501",
  "traceId": "trace-example",
  "data": {
    "orderId": "ord-501",
    "amountMinor": 1250000,
    "currency": "VND"
  }
}
~~~

Metadata fields must have clear semantics:

- `eventId`: unique identifier for an event used for deduplication.
- `eventType`: business event type; avoid using volatile internal class names.
- `schemaVersion`: version of the payload or event contract per agreed convention.
- `occurredAt`: business timestamp when the event happened, distinct from broker ingestion time.
- `producer`: service emitting the event.
- `aggregateId`: business entity identifier where applicable.
- `traceId`: links the event to the processing flow's trace.
- `data`: payload matching the event type's schema.

Not every system needs every field. Keep the envelope stable and avoid putting personal data or secrets into metadata unnecessarily.

### 7.2. Schema ID Differs from Event Version

A schema registry may assign a schema ID to each registered schema. The schema ID is used to look up the schema for decoding; it is not necessarily the business version of the event.

For instance, the same event type can get a new schema ID when an optional field is added, which does not mean event semantics shifted to a new major version. Conversely, a contract-breaking semantic change may require a new event type or version even if the JSON structure looks similar.

Distinguish between:

- **Schema ID:** identifier of the schema inside the registry.
- **Schema revision/version:** registry-tracked order of schema changes.
- **Event type:** business event category.
- **Event contract version:** semantic/contract version understood by consumers.

Document these conventions so producers and consumers do not confuse schema IDs with event versions.

### 7.3. When Is a New Event Version Needed?

You can keep the same event type and use schema evolution when changes are additive, semantics are unchanged, and consumers are built for compatibility.

Consider a new event version when:

- Field meaning changes.
- Units or calculation rules change.
- Aggregate boundaries or event meaning change.
- Removing or renaming fields cannot go through a compatibility phase.
- Structural changes prevent old consumers from processing safely.
- A clear transition path between two contracts is needed.

Avoid bumping versions for every minor field addition if the schema registry and compatibility policy already handle it. Conversely, do not stay on an old version just to avoid changing topics when semantics have diverged.

## 8. Producer and Consumer Deployment Sequencing

Deployment order must be driven by compatibility direction and how the system handles old/new data. There is no universal "consumer always first" or "producer always first" rule for every change.

### 8.1. Adding an Optional Field: Consumer-First

Suppose producer V1 sends:

~~~json
{
  "orderId": "ord-501",
  "amount": 1250000
}
~~~

Producer V2 will add `currency`. New consumers must support both old messages missing the field and new messages containing it.

Sequence:

1. Register the new schema and verify backward compatibility per policy.
2. Deploy consumer V2 capable of reading both old and new messages.
3. Confirm consumer V2 runs cleanly on current data.
4. Deploy producer V2 to start writing `currency`.
5. Monitor the ratio of messages with the new field and consumer errors.
6. After the support window ends, consider requiring the field or cleaning up fallback logic.

This is consumer-first because new consumers must be ready before the producer begins emitting the new field. If the producer emits first, old consumers may reject or misprocess messages.

### 8.2. Retiring a Field: Multi-Stage Consumer and Producer

Suppose you want to remove `customerName` because consumers will look up that information from another service.

Sequence:

1. Update consumers so they no longer depend on `customerName`.
2. Monitor logs/telemetry and confirm all consumers have switched.
3. Stop the producer from writing `customerName`, though the schema may still allow the field.
4. Wait out retention/replay/backfill windows and check for legacy consumers.
5. Remove the field from the schema in a separate change if policy permits.

Never delete a field before all consumers—including batch jobs and data pipelines—have stopped depending on it.

### 8.3. Producer-First When Forward Compatibility Is Proven

Sometimes a producer needs to emit a new field before consumers deploy. This is safe only if old consumers can read new messages and ignore that field, or an appropriate routing/compatibility layer exists.

For example, the producer adds an optional field and all old consumers ignore unknown fields. In that case, you can deploy the producer first, then update consumers to use the new field.

Prove this with tests against old consumer binaries/schemas. Never assume every parser is tolerant.

### 8.4. Compatibility-Breaking Changes

If a change cannot remain bidirectionally compatible, do not emit the new schema directly on the same contract old consumers are using.

Options:

- Create a new event type/version.
- Create a new topic for the new contract.
- Use an adapter or translator between old and new schemas.
- Dual-read in consumers to understand both forms.
- Controlled dual-publish if necessary, with event IDs and deduplication.
- Run migration/replay to convert historical data if business rules require it.

Dual-publishing can cause duplicates or out-of-order delivery if two topics fall out of sync. Define the source of truth, idempotency, partition keys, and the procedure to stop publishing the old version.

## 9. Replay, Retention, Backfill, and Dead-Letter Queues

### 9.1. Old Messages Can Reappear After Schema Changes

Event brokers retain messages according to retention policies. Consumers may reset offsets to replay; batch jobs may re-read object storage; dead-letter queues may be redriven after bug fixes. Therefore, old schemas must remain supported longer than the moment producers stop emitting them.

Manage:

- Topic retention duration.
- DLQ retention duration.
- Event archive/storage retention.
- Window during which backfills or replays can occur.
- Consumer groups still reading old data.
- Schema registry retention and ability to retrieve old schema IDs.

Do not delete old schemas from the registry merely because the current producer uses a new schema. While old messages exist, consumers need the schema to decode them.

### 9.2. Replay Requires Idempotency

Replays can deliver the same event to a consumer multiple times. Consumers must handle repeated delivery safely:

- Store processed `eventId`s or equivalent idempotency keys.
- Use transactions or the inbox pattern to prevent writing data multiple times.
- For external side effects outside the database, use idempotency keys on target APIs or outbox/inbox patterns.
- Preserve the original event ID when replaying an existing event; if generating new events from a backfill, assign distinct IDs and provenance.

Do not mint a new ID every time an old event is replayed if consumers rely on IDs for deduplication.

### 9.3. Upcasters and Adapters

When consumers must process multiple old schemas, an upcaster can transform old payloads into the new internal model before business logic runs.

Example:

- V1 has `amount`.
- V2 has `amountMinor` and `currency`.
- A V1 upcaster can map `amount` to `amountMinor` and assign `currency` per verified rules.

Do not invent defaults when historical semantics are unknown. If V1 data omitted `currency`, assign `VND` only when the old contract strictly guaranteed `amount` was always in VND.

Upcasters should be versioned, tested with fixtures for every old schema, and instrumented with metrics counting converted events. For semantic changes that cannot be inferred, handle them separately or backfill from an authoritative data source.

### 9.4. Dead-Letter Queues

DLQs store messages that failed processing after retries or under error policies. When redriving:

1. Determine whether the failure came from schema, data, dependency, or business validation.
2. Record the message's schema ID/version.
3. Confirm the new consumer supports that schema.
4. Repair data or apply an adapter if necessary and controlled.
5. Replay with rate limiting.
6. Monitor duplicates, ordering, and side effects.
7. Record succeeded/failed message counts after redrive.

Do not redrive an entire DLQ immediately after deploy without knowing the root cause and consumer capacity.

## 10. Partition Keys, Ordering, and Message Semantics

Schema changes can alter partitioning or processing order if the key or key serialization changes.

For example, if the partition key used to be `orderId` and changes to `customerId`, events for the same order may land in different partitions than before, altering ordering guarantees. In systems requiring per-aggregate ordering, this can corrupt state.

Check:

- Did the key change type or serialization?
- Do events for the same aggregate still land in the same partition?
- Do consumers assume per-key ordering?
- Does repartitioning or increasing partition count affect ordering?
- Do retries/replays preserve partition keys and sequences?
- Can events arrive late or duplicated?

Payload schemas and message keys are two related but distinct contracts. Do not validate payloads while neglecting keys.

## 11. Event Schemas Do Not Replace Data Contracts

A data contract describes more than field structure. It may include:

- Producer and consumer owners.
- Event purpose and semantics.
- Emission frequency and latency.
- Schema format and compatibility mode.
- Nullability, unit, timezone, and enum rules.
- Partition key, ordering, and delivery semantics.
- Retention, replay, and DLQ policies.
- Access permissions, sensitive data, and storage policies.
- Publish and consume SLAs/SLOs.
- Deprecation process and breaking-change notice rules.

For example, `occurredAt` must clarify whether it is business occurrence time or service publish time. `amountMinor` must state that units are the smallest currency unit. `customerId` must document uniqueness scope and how deleted users are handled.

A syntactically valid schema without clear semantics is still a weak contract.

### 11.1. Rules for Managing Sensitive Data

Do not add emails, phone numbers, tokens, or personal data to events merely for consumer convenience. Events may persist in brokers, archives, DLQs, and data lakes longer than source records.

Before adding sensitive fields:

- Confirm purpose and which consumers truly require them.
- Review topic and archive access controls.
- Define retention, masking, or encryption.
- Define how user deletion requests are handled.
- Keep secrets and credentials out of events.
- Record data classification in the contract.

Schema compatibility cannot substitute for privacy reviews or access controls.

## 12. Schema Change Workflow in CI/CD

A schema release workflow may look like:

~~~mermaid
flowchart TD
    A["Propose schema change"] --> B["Review semantics and data contract"]
    B --> C["Lint and validate schema"]
    C --> D["Compatibility check against history"]
    D --> E["Producer/consumer contract tests"]
    E --> F["Test replay with old fixtures"]
    F --> G{"Breaking change?"}
    G -->|No| H["Deploy compatible consumer"]
    H --> I["Deploy producer in proper order"]
    I --> J["Observe metrics and DLQ"]
    G -->|Yes| K["Create new version/topic or adapter"]
    K --> L["Controlled migration and dual-read/publish"]
    L --> J
    J --> M["Deprecate old schema after retention window"]
~~~

### 12.1. Review Steps

1. Document the change purpose and impacted consumers.
2. Classify the change: additive, removal, rename, type, enum, or semantic.
3. Determine required backward/forward/full compatibility.
4. Check against the latest schema and historical schemas still subject to replay.
5. Write fixtures for old and new messages.
6. Run producer/consumer contract tests.
7. Verify keys, ordering, retention, DLQ, and replay.
8. Define deployment order and rollback/roll-forward plan.
9. Attach schema version/ID to the release record.
10. Monitor post-release metrics and record the deprecation date.

### 12.2. Post-Release Metrics

| Group | Metric | Meaning |
|---|---|---|
| Producer | Publish success, serialization error | Is the producer creating valid messages? |
| Consumer | Deserialization error, schema resolution error | Can consumers read new/old schemas? |
| Broker | Lag, throughput, retention usage | Are messages processed in time? |
| Retry/DLQ | Retry count, DLQ rate, redrive success | Are messages repeatedly failing? |
| Business | Event-to-state consistency, duplicate side effects | Are consumers producing correct state? |
| Contract | Schema version distribution | Which producers still emit old schemas? |

Segment metrics by topic, event type, schema ID/version, producer release, and consumer group. Avoid high-cardinality labels such as event ID.

## 13. Migration Example: Adding `currency` to `OrderPlaced`

### 13.1. Initial State

V1:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "data": {
    "orderId": "ord-501",
    "amount": 1250000
  }
}
~~~

In the V1 contract, `amount` is always in VND. Billing and analytics consumers rely on this rule.

### 13.2. Goal

V2 supports multiple currencies. Add `currency` and standardize `amount` into `amountMinor`, defined semantically as an integer in the smallest unit of `currency`.

Because `amount` and `amountMinor` do not share identical semantics across all currencies, do not rename or redefine directly without a migration.

### 13.3. Safe Roadmap

**Phase 1 — Prepare Consumers**

- Update consumers to read both V1 and V2.
- If `currency` is absent in transitional events, apply fallback only when the source guarantees VND.
- Add contract tests with V1 and V2 fixtures.
- Deploy consumers first.

**Phase 2 — Producer Emits Transitional Schema**

- Producer continues emitting V1 or a transitional payload containing both old and new fields.
- Write `currency: "VND"` and verified `amountMinor`.
- Do not emit multi-currency data until consumers and downstream systems support it.
- Observe consumers processing new events.

**Phase 3 — Expand Producer**

- Enable V2 emission for a producer ring or selected tenant cohort.
- Verify currency and amount in business terms.
- Check downstream reports, invoices, and reconciliation.
- Expand once guardrails hold.

**Phase 4 — Deprecate V1**

- Confirm no consumers still depend on `amount`.
- Wait through retention/replay windows or ensure V1 upcasters remain active.
- Stop emitting the old field or move to a dedicated V2 event contract.
- Remove legacy compatibility logic only after verification.

### 13.4. V2 Example

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "data": {
    "orderId": "ord-501",
    "amountMinor": 1250000,
    "currency": "VND"
  }
}
~~~

This example uses the same numeric value because for VND the smallest unit is 1 đồng. For currencies with different minor units, consumers must use `currency` metadata to interpret the value correctly. Never hardcode an assumption that every currency has the same decimal scale.

## 14. Rolling Back After a New Schema Has Been Emitted

Rolling back an application does not delete new messages from the broker. If producer V2 has already emitted V2 events, a consumer rolled back to V1 may fail to read them.

Before rolling back, answer:

- Can the producer stop emitting the new schema immediately?
- Can old consumers read the new messages?
- Are new messages still sitting in topics, DLQs, or archives?
- Have databases/read models already updated under new semantics?
- Can we roll forward consumers to support both schemas instead?
- Is an adapter/upcaster needed to translate new messages back to the old model?
- Have irreversible side effects already occurred?

### 14.1. Rollback Rules

- If the new schema is backward compatible and old consumers can read new messages via verified forward compatibility, you can roll back the producer or consumer per runbook.
- If old consumers cannot read new messages, do not revert consumers before handling new messages; prefer rolling forward a compatible consumer or using an adapter.
- If semantics changed or new data cannot be interpreted under V1, binary rollback may be unsafe; roll forward or perform business-level data recovery.
- Keep old schemas in the registry until no messages remain that need decoding.
- Do not delete topics or reset offsets to hide schema errors.

A safe rollback plan must cover code, schemas, in-flight messages, consumer offsets, DLQs, and written data.

## 15. Practice Exercise: Adding a Field and Changing Event Semantics

### Goal

Simulate changing the `OrderPlaced` schema from V1 to V2. Learners must determine compatibility, deploy producer/consumer in order, test old/new messages, and rehearse rollback.

### Preparation

- An Order V1 producer.
- A Billing V1 consumer.
- A test broker or queue.
- A schema registry or CI validator.
- V1 and V2 message fixtures.
- A DLQ or failed-message storage mechanism.
- Dashboards/logs recording schema version, producer release, and consumer group.
- An environment capable of replaying old messages.

### Tasks

1. Document the V1 schema and list consumers using each field.
2. Propose adding an optional `currency` field; verify whether a default is valid.
3. Choose a compatibility mode and explain which reading directions must be protected.
4. Run a compatibility check against schema V1.
5. Update the consumer to read messages missing or containing `currency`; run fixture tests.
6. Deploy the new consumer and verify V1 event handling.
7. Update the producer to emit `currency`; start with a test cohort.
8. Verify the consumer handles V2 events; monitor deserialization errors, lag, and DLQ.
9. Test an old consumer against a V2 message to verify forward compatibility.
10. Try adding a new enum value and observe how the consumer handles unknown values.
11. Replay V1 fixtures through the new consumer; verify business outcomes.
12. Rehearse rolling back the producer while V2 messages remain in the broker.
13. Write a deprecation plan for the old field and when schema V1 can be removed.

### Results Recording Table

| Test | Writer Schema | Reader Schema | Result | Notes |
|---|---|---|---|---|
| New consumer reads old event | V1 | V2 |  |  |
| Old consumer reads new event | V2 | V1 |  |  |
| New consumer reads new event | V2 | V2 |  |  |
| Replay historical fixture | V1 | Current consumer |  |  |
| Unknown enum value | V2 | Old consumer |  |  |
| Producer rollback with V2 messages still present | V2 | Rolled-back consumer |  |  |

### Analysis Questions

- Is adding an optional field always backward and forward compatible? What depends on the parser or registry?
- Why does `default` in JSON Schema not necessarily inject values into payloads automatically?
- In what situation does an Avro reader require a default?
- Why must Protobuf never reuse deleted field numbers?
- If an old consumer rejects unknown enum values, how must deployment order change?
- Why does replay require retaining old schemas longer than when producers stop emitting them?
- If `amount` semantics change while staying an integer, can a schema registry detect it?
- Is rolling back the producer enough when V2 messages remain in the broker?
- When is a new event version or new topic required?

### Completion Criteria

- Producer/consumer list and field dependencies documented.
- Schema changes and compatibility modes classified.
- Writer/reader tests run for old and new data.
- Consumer/producer deployment order justified by compatibility.
- Replay and DLQ verified with historical schemas.
- Event IDs/idempotency protect against duplicate processing.
- Rollback rehearsed while new messages still exist.
- Deprecation plan and schema removal timing grounded in retention.

## 16. Checklist Before Releasing a New Schema

- [ ] Identified producer owner and all known consumers.
- [ ] Documented semantics, units, timezones, nullability, and enum values.
- [ ] Classified change: add, remove, rename, type, enum, or semantic.
- [ ] Selected appropriate backward/forward/full compatibility.
- [ ] Checked new schema against latest schema and historical schemas needed for replay.
- [ ] JSON Schema does not inadvertently reject unknown fields or nulls.
- [ ] Avro reader defaults/aliases verified.
- [ ] Old Protobuf field numbers are neither modified nor reused.
- [ ] Producer and consumer contract tests run with old/new fixtures.
- [ ] Message keys, partitioning, and ordering are not altered unexpectedly.
- [ ] Consumers are ready before producers emit the new form where required.
- [ ] Retention, DLQ, archive, and replay can still fetch old schemas.
- [ ] Event IDs and idempotency protect replays/retries.
- [ ] Telemetry exists by event type, schema version, producer, and consumer group.
- [ ] Pause, rollback, or roll-forward plan exists.
- [ ] Deprecation deadline and criteria for deleting old schemas are defined.
- [ ] Data privacy, access control, and retention reviewed.

## 17. Self-Assessment

Learners complete the lesson when they can evaluate a schema change from both writer and reader perspectives, determine which directions old and new data can be read, and choose an appropriate rollout order. Learners must understand that schema validation does not catch every semantic change, a registry does not replace contract tests, and application rollback does not delete already-emitted messages.

**Pitfalls to avoid:** deleting fields before every consumer stops using them; changing types or units while keeping field names; assuming unknown fields are always accepted; reusing Protobuf field numbers; deleting old schemas while messages remain within retention; replaying without idempotency; or rolling back to old consumers while incompatible new messages sit in the broker.

The end result is a schema evolution workflow with data contracts, compatibility modes, writer/reader tests, deployment ordering, a replay plan, and a rollback runbook. As a result, producers and consumers can release independently while accurately processing messages that span multiple versions.
