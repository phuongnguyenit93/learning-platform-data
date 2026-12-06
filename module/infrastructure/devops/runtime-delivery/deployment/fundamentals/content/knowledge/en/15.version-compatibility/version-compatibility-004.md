# Changing Message, Event, and Serialized Data Structures

In distributed systems, services typically exchange data via HTTP APIs, message brokers, event streams, files, or data stores. A producer may release a new version before all consumers are upgraded; a message written to a queue may be read hours or days later; stored data may be deserialized by an application version deployed in the future. Therefore, data structure changes must maintain communication compatibility across versions throughout the transition period.

Version compatibility for messages, events, and serialized data is the ability of components released at different times to still understand and process data according to an agreed contract. This is especially important during rolling deployments, canaries, rollbacks, message reprocessing, and data migrations. A change may pass unit tests yet still break old consumers when they encounter a new field, a new enum, a changed data type, or an older stored payload.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, this topic connects artifact and rollout management to data contracts across versions. The goal is to design evolvable schemas, deploy producers and consumers in a safe order, preserve the ability to read old data, and plan for handling cases requiring incompatible changes.

## 1. Messages, Events, and Serialized Data

Three related concepts with distinct scopes:

- **Message:** a unit of data sent from one component to another, typically via a queue or broker. A message can be a command, request, response, or information to be processed.
- **Event:** a record describing something that happened in the business domain, such as `OrderCreated`, `PaymentAuthorized`, or `UserEmailChanged`. Events are usually treated as immutable data once published.
- **Serialized data:** a representation of data in a format suitable for transmission or storage, such as JSON, Protocol Buffers, Avro, XML, or a custom binary format.

A message can carry an event, though not every message is an event. For example, `GenerateInvoice` is a command requesting work to be performed; `InvoiceGenerated` is an event recording an outcome that has occurred. Distinguishing them clarifies who owns the schema, who can alter the data, and how consumers should react.

A data contract typically covers:

1. Payload structure and the type of each field.
2. Required, optional, and nullable fields, plus default values.
3. Identifier, timestamp, currency, and measurement unit rules.
4. Business semantics of each field.
5. Encoding, serialization, and schema version rules.
6. Envelope or metadata for routing, tracing, and deduplication.
7. Compatibility policy between producers and consumers.

A payload that decodes successfully does not guarantee valid business meaning. For instance, changing an `amount` field from VND to thousands of VND still produces a valid number yet can corrupt every transaction. Compatibility must cover both structure and semantics.

## 2. Why Do Schemas Need Compatibility Across Multiple Versions?

In continuously deployed systems, producers and consumers are rarely upgraded at the exact same moment. Several situations can occur:

- A new producer sends messages to an old consumer.
- A new consumer reads old messages still sitting in the queue.
- A consumer runs multiple replicas across two versions during a rollout.
- An event emitted today is replayed weeks later.
- A file saved by an old version is read by a new application.
- A rollback brings back old code after new data has already been written.

If the new schema is compatible only with itself, a rollout can create a window where versions cannot communicate. Failures can surface late—when messages reach a slow consumer or when a replay process is triggered.

Example: version 1 emits an event containing `customer_name`; version 2 renames it to `display_name` and removes the old field. A version 2 producer sends the new event while a version 1 consumer is still running and reads only `customer_name`. The old consumer may skip the data, produce an empty value, or fail depending on how it deserializes. If events are already in the queue, rolling back the producer will not make the new messages disappear.

Schema compatibility is a prerequisite for deploying producers and consumers independently without synchronizing a release across the entire system.

## 3. Backward, Forward, and Full Compatibility

These terms describe reading capability between old and new schemas. Common conventions:

- **Backward compatibility:** a consumer/reader using the new schema can read data written under the old schema.
- **Forward compatibility:** a consumer/reader using the old schema can read data written under the new schema.
- **Full compatibility:** both directions are supported; old and new schemas can read each other's data according to the format and registry rules.
- **Breaking change:** a change that breaks at least one reading direction or semantics.

| Relationship | Verification question | Common example |
|---|---|---|
| Backward | Can new code read old messages? | Adding a new field with a valid default |
| Forward | Can old code read new messages? | Old consumer ignores unknown fields |
| Full | Can both old and new code read data written by the other? | Format-dependent changes, typically requiring optional fields and default rules |
| Incompatible | Is there a version unable to parse or understand the data? | Changing types, deleting required fields, or changing semantics |

A specific schema registry may define compatibility in terms of writer schema and reader schema, so you must read the exact conventions of the tool in use. Never rely solely on a mode's name to conclude every change is safe.

Structural compatibility alone is not enough. If `status` `PAID` changes meaning from "payment request received" to "funds settled," consumers may parse it successfully yet misunderstand the business state. Semantic changes must also be treated as contract changes.

## 4. Generally Safe and Unsafe Schema Changes

Some changes are easier to keep compatible, though format, readers, and usage must always be evaluated:

| Change | Risk | Mitigation |
|---|---|---|
| Adding an optional field | Old consumers may ignore it; new consumers must handle absence | Specify defaults/nullability and check old readers |
| Adding a required field | Old data lacks that field | Add in phases; support defaults or backfill |
| Removing a field | Old consumers may still need the field | Stop writing first, verify consumers, then stop reading and delete |
| Renaming a field | Old and new readers use different names | Use a dual-write/dual-read phase or a new schema version |
| Changing data type | May fail parsing or lose precision | Add a new field and perform a controlled transition |
| Adding an enum value | Old consumers may not recognize the new value | Provide fallback/unknown handling explicitly |
| Changing units or meaning | Parsing succeeds yet business logic breaks | Rename/version the field and migrate explicitly |
| Changing serialization format | Readers may not recognize the wire format | Use content type/schema ID and a transition roadmap |

No "adding a field is always safe" rule applies to every consumer. A consumer may use a strict JSON parser and reject unfamiliar properties; a generated client may expect the new field; a payload-signing system may treat any modified byte as an invalid signature. Check the actual behavior of libraries and contracts.

## 5. Field Design Rules for Evolvable Schemas

When designing a new schema, prioritize:

- Use field names that describe business meaning rather than tying tightly to internal variable names.
- Distinguish required, optional, and nullable fields.
- Define meaningful defaults; avoid placeholder values like `0` or empty strings if they could be mistaken for real data.
- Use data types capable of representing expected values and ranges.
- Specify clear units for currency, time, capacity, and ratios.
- Never reuse a retired field for a different purpose.
- Plan handling for unknown enum values or fields.
- Keep schemas small, stable, and free of unnecessary nesting.
- Separate transport metadata from business data.
- Document semantics, constraints, and valid examples in schema documentation.

For monetary fields, specify currency and decimal representation. Using floating-point for money can introduce binary rounding errors; prefer integers in the smallest currency unit or decimal representations with a specified scale. For time, prefer timestamps with explicit time zones or UTC conventions; avoid sending date-time strings without time zones if consumers might interpret them differently.

## 6. Adding New Fields Compatibly

Suppose an `OrderCreated` event currently has the structure:

~~~json
{
  "event_id": "evt-901",
  "order_id": "ord-125",
  "customer_id": "cus-32",
  "total_amount": 1250000
}
~~~

The new version wants to add `currency` and `sales_channel`. An extended schema might look like:

~~~json
{
  "event_id": "evt-901",
  "order_id": "ord-125",
  "customer_id": "cus-32",
  "total_amount": 1250000,
  "currency": "VND",
  "sales_channel": "web"
}
~~~

Determine how old consumers handle unfamiliar properties. With common JSON parsers, unknown properties are typically ignored unless strict mode is enabled, though this is not guaranteed by JSON itself or every library. New consumers must have rules for reading older events lacking `currency` or `sales_channel`.

For example, if all historical events used VND, a default of `VND` can be defined in the new consumer's translation layer. Only use a default when the business domain guarantees it is accurate. If historical data could span multiple currencies, do not hardcode `VND`; derive it from a reliable source or mark it unknown.

Before releasing the new producer, confirm that new consumers can read both old and new events and that old consumers do not fail when receiving new events.

## 7. Renaming or Changing Types: Use Expand-and-Contract

Renaming a field directly is usually incompatible. Suppose `customer_name` needs to be replaced by `display_name`. A safe workflow includes:

1. **Expand:** add `display_name` to the schema while keeping `customer_name`.
2. **Deploy readers:** update consumers to read `display_name` while falling back to `customer_name` if older data lacks the new field.
3. **Deploy writers:** producers begin writing both fields during the transition period with the same meaning and normalization rules.
4. **Observe:** monitor the ratio of events containing `display_name` and verify all consumers read the new field.
5. **Stop old writes:** stop writing `customer_name` after all consumers and replay processes are ready.
6. **Contract:** remove the old field from the schema only when the compatibility window ends and no consumers need it.

This pattern is known as expand-and-contract. It applies to messages, events, APIs, and database schemas. Steps must be rolled out in order to avoid creating a compatibility gap.

If writing both fields is impossible or data could conflict, designate a canonical source and precedence rules. Do not let two fields coexist without defining which field is authoritative.

## 8. Enums and Unknown Values

Enums are commonly used for statuses, event types, or payment methods. When a producer adds a new value, old consumers may encounter a value their code does not recognize.

For example, a new version adds `REFUNDED` to an order status enum. An old consumer only knows `PENDING`, `PAID`, and `CANCELLED`. If the consumer uses a switch without a default branch, it may crash or drop the event.

Consumers should be designed with a branch handling unknown values:

- Parse unknown values without breaking the entire message if the format supports it.
- Record logs/metrics to detect new enums.
- Map to an `UNKNOWN` state only when business logic allows and it will not corrupt critical decisions.
- Never silently infer a new value into an old state with a different meaning.
- For impactful commands, reject safely or route the message to an error-handling area if the command is not understood.
- Deploy consumers supporting the new enum before producers begin emitting that value.

Distinguish notification events from commands. A consumer can ignore an irrelevant new event if the contract permits; however, it should not ignore an unrecognized command, as that could silently drop a business request without raising an error.

## 9. Protocol Buffers and Field Number Rules

Protocol Buffers uses field numbers in its wire format. When modifying a `.proto` file, keep released field numbers stable.

Key rules:

- Do not change the field number of an existing field.
- Do not reuse deleted field numbers.
- Mark removed field numbers and names with `reserved` to prevent reuse.
- Do not change wire types incompatibly.
- Prefer adding new fields with new numbers.
- Consumers should handle unknown fields according to Protobuf runtime behavior.
- Verify compatibility across generated code versions.

Example:

~~~protobuf
message OrderCreated {
  string event_id = 1;
  string order_id = 2;
  int64 total_amount_minor = 3;
  string currency = 4;

  reserved 5;
  reserved "legacy_customer_name";
}
~~~

If field 5 was previously released and later deleted, keep it in the `reserved` list. Never reuse number 5 for a new meaning, as old messages could be decoded into a different field and cause subtle data corruption.

Renaming a field in `.proto` generally does not alter the wire format if the field number and type remain unchanged, though it can affect source APIs, JSON mapping, or generated code. Check both binary compatibility and JSON representation if the system uses both.

## 10. Avro, Schema Registries, and Reader/Writer Schemas

Avro typically stores data alongside its schema or references a schema managed in a registry. On read, the system can use the data's writer schema and the application's current reader schema to resolve differences.

Common rules:

- Adding a new field with a default in the reader schema can allow a new reader to read old data lacking that field.
- Removing a field from the reader schema can allow the reader to ignore fields present in the old writer schema.
- Type changes are compatible only when Avro supports the corresponding promotion and data stays within valid bounds.
- Union types must be handled properly in both writer and reader schemas.
- Defaults must be valid for the schema and have clear semantics.

A schema registry can enforce modes like `BACKWARD`, `FORWARD`, `FULL`, or variants comparing across multiple prior versions. The specific mode dictates which versions the registry compares a new schema against and in which direction. Configure policies according to retention needs and message lifetimes.

A registry catches incompatible structural changes before producers release, yet it does not verify business semantics automatically. Changes to currency units, status meanings, or calculation rules still require separate review and testing.

## 11. Event and Envelope Versioning

Not every field change requires creating a new event type. Schemas can evolve compatibly within the same event type. When a major change alters semantics or cannot be read compatibly, consider explicit versioning.

An event envelope may contain:

~~~json
{
  "event_id": "evt-901",
  "event_type": "OrderCreated",
  "schema_version": 2,
  "occurred_at": "2026-12-02T08:30:00Z",
  "producer": "order-service",
  "correlation_id": "corr-77",
  "payload": {
    "order_id": "ord-125",
    "total_amount_minor": 1250000,
    "currency": "VND"
  }
}
~~~

The envelope should separate transport metadata from business payload. Useful fields include:

- Unique event ID for deduplication.
- Event type or subject.
- Schema ID/version.
- Timestamp of when the event occurred, in a consistent timezone standard.
- Producer/source.
- Correlation ID and causation ID for tracing execution flows.
- Tenant or partition key if required by architecture.

A version in the envelope is only useful if consumers know how to handle each version. Define explicitly what happens when encountering a newer version: parse via schema registry, apply an adapter, route to a dead-letter queue, or perform a controlled rejection. Never assume consumers can process any version just because the payload is still JSON.

## 12. Choosing a Versioning Strategy

Common strategies include:

| Strategy | Implementation | When appropriate |
|---|---|---|
| Additive evolution | Add optional fields, keep old fields | Small, compatible changes |
| Explicit schema version | Attach version or schema ID to messages | Need to select reader/adapter by version |
| New event type | Emit a new event type when semantics change significantly | Consumers need to clearly distinguish behaviors |
| Versioned topic/stream | Create a new topic or stream for the new contract | Need to separate consumers and retention by version |
| Upcasting | Transform old events into the new internal representation on read | Long-term event storage needing one unified internal model |
| Dual-read/dual-write | Read or write both old and new schemas during transition | Migrations needing time across multiple producers/consumers |

Do not create a new version for every minor field addition if compatibility can be maintained. Too many versions bloat code branches, test matrices, and operational overhead. Conversely, do not force the same event type when semantics have shifted so much that old consumers will misinterpret it.

A useful rule of thumb: small structural changes with clear fallbacks can evolve the schema; changes to business meaning or event semantics typically warrant a new version or event type.

## 13. Consumers Must Handle Old and Unknown Data

Consumers must be designed to receive payloads that do not match the current schema exactly. Key principles:

- Require only the fields genuinely needed for processing.
- Define defaults and fallbacks for absent fields.
- Handle unknown fields per parser policy.
- Validate types, ranges, and business invariants after deserialization.
- Distinguish parse errors, validation errors, and business errors.
- Route unprocessable messages to a dead-letter queue or quarantine area with a clear reason.
- Retain enough raw payload and metadata for investigation/replay per data policy.
- Never ignore required errors and report processing as successful.

The tolerant reader pattern lets a consumer tolerate new fields that do not affect it. However, "ignore everything you don't understand" can be dangerous for critical commands or meaningful events. Tolerance should be bounded by the contract: ignore non-impacting extensions, but reject values that alter business outcomes when the consumer does not understand them.

## 14. Rolling Deployment When Producers and Consumers Differ in Version

During a rollout, multiple versions may run simultaneously. Establish a compatibility matrix between producers and consumers:

| Producer | Consumer | Verification question |
|---|---|---|
| Old | Old | Does the current flow continue working? |
| Old | New | Can new consumers read historical data and old messages? |
| New | Old | Can old consumers tolerate new messages? |
| New | New | Does the new contract function correctly? |

The deployment order is generally safer when consumers are upgraded before producers:

1. Expand the schema to support both old and new forms.
2. Deploy new consumers capable of reading both forms.
3. Monitor new consumers processing old messages correctly.
4. Deploy new producers starting to write new fields/events.
5. Monitor new message rates, deserialization errors, and dead-letter queues.
6. Wait for the old queue to drain or determine the retention/replay window.
7. Stop writing old fields when no consumers or processes need them anymore.
8. Remove old compatibility code in a separate release.

This order is not universally right for every change. If producers and consumers have special dependencies, build a dedicated compatibility matrix. The rule is to prevent producers from emitting data that active consumers cannot process.

## 15. Replay, Retention, and Historical Data

Event streams and queues can retain data longer than an application version's lifespan. A new consumer may be replayed from an older offset, or operations may replay messages after fixing a bug. Consequently, old schemas can still appear even after producers have stopped emitting them.

Determine:

- Message/event retention period.
- Earliest point from which replay can occur.
- Schemas/versions that still require support.
- Policy for storing schemas and serializer metadata.
- How old events are transformed into the current internal model.
- How corrupted or unsupported events are handled.
- How processed data is regenerated without duplicate side effects.

An upcaster is a layer converting old events into the new internal structure at read time. For example, if old events use `customer_name`, an upcaster maps it to `display_name`. Upcasters should be deterministic functions, tested with historical fixtures, and must not mutate stored raw events.

Do not delete schema registry versions or decoding dependencies simply because the producer has released a new version. Keep schemas and decoders long enough to read all data surviving under retention and replay policies.

## 16. Contract Testing and Schema Checks in CI/CD

Contract testing verifies that producers and consumers both comply with the data contract. It can be applied at multiple levels:

- **Schema validation:** payloads conform to JSON Schema, Protobuf, Avro, or declared schemas.
- **Compatibility check:** compares the new schema against supported versions.
- **Producer test:** verifies producers emit the right event type, fields, types, and semantics.
- **Consumer test:** runs consumers against fixtures from both old and new schema versions.
- **Consumer-driven contract:** consumers publish the parts of the contract they actually depend on; producers verify they do not break them.
- **Integration test:** sends messages through a real broker or test environment to verify serialization, routing, retries, and acknowledgements.
- **Replay test:** runs a set of historical events through the new consumer to verify readability.

A pipeline might execute:

1. Lint and validate schemas.
2. Check compatibility against a registry or canonical schema set.
3. Generate code if using generated clients.
4. Run unit tests with old/new payloads.
5. Run producer-consumer contract tests.
6. Scan artifacts and dependencies.
7. Release only when critical contracts pass.

Do not check schema syntax alone. Test edge values, absent fields, nulls, unknown enums, timestamps, decimals, large payloads, and appropriately sanitized real historical data.

## 17. Handling Incompatible Messages and Dead-Letter Queues

When a consumer cannot parse or validate a message, a clear policy is needed. Infinitely retrying a schema-error message rarely solves the problem and can block other messages in a partition or queue.

A handling process:

1. Classify the error: serialization, unsupported schema version, validation, or business error.
2. Record event ID, schema ID/version, producer, and failure reason.
3. Retry only for transient errors like timeouts or unavailable dependencies.
4. Route unprocessable messages to a dead-letter queue/quarantine per policy.
5. Retain raw payloads and metadata under control for investigation.
6. Fix the consumer or build an adapter/upcaster.
7. Replay at a controlled rate while monitoring idempotency and results.
8. Reconcile counts of processed, skipped, or remaining messages.

A DLQ is not an indefinite storage dumping ground. It requires retention policies, access controls, alerts, and remediation workflows. During replay, avoid pushing failed messages back onto the main queue at an uncontrolled rate.

## 18. Example: Changing a Payment Event Structure

Suppose the old `PaymentCaptured` event contains:

~~~json
{
  "event_type": "PaymentCaptured",
  "schema_version": 1,
  "payment_id": "pay-410",
  "amount": 1250000
}
~~~

The new version needs to support multiple currencies and distinguish pre-fee and post-fee amounts. Directly changing `amount` from an integer to an object would break old consumers. A safer transition:

**Phase 1 — Expand:** add `amount_minor` and `currency`, keeping the old `amount`. New consumers read the new fields if present; otherwise, they use an adapter from schema v1 following defined rules.

**Phase 2 — Update consumers:** deploy consumers supporting both schema v1 and v2. Run replay tests on old events and verify results.

**Phase 3 — Update producers:** start writing `amount_minor` and `currency`, while maintaining the old `amount` during the compatibility period if semantics permit. If `amount` cannot represent the same semantics, emit a new event version/type instead of writing two misleading values.

**Phase 4 — Observe:** monitor the ratio of v1/v2 events, deserialization errors, DLQs, remaining old consumers, and reconciliation results.

**Phase 5 — Contract:** once retention/replay windows expire and all consumers have migrated, stop writing the old field. Removing the old field is performed in a separate schema change.

Throughout the process, the event ID must remain stable for the same logical event; consumers need idempotency so replays or retries do not create duplicate transactions. Monetary data must carry explicit units and currency, not merely renamed fields.

## 19. Pre-Schema-Change Checklist

Contract:

- [ ] Identified producers, consumers, brokers, file stores, and historical readers.
- [ ] Documented schemas, fields, types, required/optional/nullability, and defaults.
- [ ] Determined required backward, forward, or full compatibility.
- [ ] Evaluated changes to semantics, units of measurement, and business rules.
- [ ] Included schema version or schema ID when needed.
- [ ] Reused no previously released field numbers/tags.
- [ ] Defined handling for unknown fields, enums, and newer versions.

Deployment:

- [ ] New consumers can read old data.
- [ ] Old consumers tolerate new data, or producers do not yet emit new data.
- [ ] Producer/consumer rollout order is defined.
- [ ] Dual-read/dual-write phases are planned if needed.
- [ ] Migration/backfill or upcasting plan is in place.
- [ ] Replay window and retention are accounted for.
- [ ] DLQ, retries, and idempotency have been tested.

Verification:

- [ ] Schema compatibility checks run in CI.
- [ ] Contract tests include fixtures across multiple versions.
- [ ] Integration tests verify serialization and broker behavior.
- [ ] Replay tests check historical data.
- [ ] Metrics track parse errors, unknown enums, and DLQs.
- [ ] Rollback or forward-fix plans exist for every phase.
- [ ] Old fields/schemas are removed only when no consumer or data needs them.

## Conclusion

Message, event, and serialized data structures are contracts between components that may be deployed at different times. Making changes safely requires understanding backward and forward compatibility, designing evolvable fields, preserving wire-format identifiers, managing versions, and deploying producers and consumers in order. Contract tests, schema registries, replay tests, upcasting, idempotency, and dead-letter handling help detect or isolate incompatible data. By accounting for both in-flight messages and historical data, teams can roll out, roll back, and upgrade individual services without breaking data flows.
