# Ensuring Producers and Consumers on Different Versions Share the Same Data Contract

> **Chapter:** Queues and Background Jobs  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practicing traffic shifting, health checks, release observability, data compatibility assurance, and rollback on Kubernetes or cloud platforms.

In asynchronous systems, producers and consumers are often deployed at different times. A new producer version may emit messages while old consumers are still running; messages held in a queue may only be read hours or days after release. Therefore, a message must not only be valid for code running at publish time. It must also be readable by every consumer capable of receiving it throughout its storage retention and replay lifecycle.

A data contract (message contract) defines the structure, types, meaning, required rules, and interpretation of messages between producers and consumers. Ensuring compatibility requires verifying both schema and semantics. A change may still parse cleanly yet cause consumers to misinterpret currency units, order statuses, or timestamp meanings.

After this lesson, learners can:

- Distinguish backward, forward, and full compatibility of message schemas.
- Evaluate compatibility across multiple producer/consumer versions.
- Modify fields, data types, enums, and semantics safely.
- Sequence consumer and producer rollouts so versions coexist safely.
- Use schema registries, schema versioning, and CI compatibility checks.
- Design event envelopes, handle unknown fields/enums, and process legacy messages.
- Manage retries, DLQs, replays, and rollbacks when contracts change.
- Run contract tests prior to Rolling Update, Blue-Green, or Canary deployments.

## 1. What does a message contract contain?

A message typically has two layers:

1. **Envelope/metadata:** event identifier, event type, timestamp, producer, correlation/causation ID, schema version, and routing metadata.
2. **Payload:** business data the consumer needs to process, such as an order created, payment completed, or inventory updated.

Example order message:

```json
{
  "event_id": "evt-01JABC123",
  "event_type": "orders.created",
  "schema_version": 2,
  "occurred_at": "2026-11-30T14:20:00Z",
  "producer": "orders-api",
  "correlation_id": "req-8f42",
  "payload": {
    "order_id": "ord-2048",
    "customer_id": "cus-120",
    "total_minor": 1250000,
    "currency": "VND",
    "customer_locale": "vi-VN"
  }
}
```

This example only illustrates structure. Real contracts must specify required fields, allowed values, encoding, nullability rules, measurement units, timezones, enums, size limits, and the semantics of every field.

### 1.1. Structure is not the entire contract

A JSON payload can parse cleanly and still fail business logic:

- Producer sends `total: 1250` in dong, while consumer interprets it as thousands of dong.
- Producer switches `occurred_at` from UTC to local time while keeping the same field.
- Producer changes `status: "paid"` to mean "payment request submitted," while consumer treats it as "payment confirmed."
- Producer switches `customer_id` from an internal ID to a CRM system ID without changing the field name.
- A new consumer assumes events always arrive in strict order, while the broker only guarantees ordering within a single partition.

Therefore, contracts must document both **schema** and **business meaning**. Automated schema checks cannot detect every semantic change.

### 1.2. Contracts need clear ownership

For each event type or topic, define:

- The team owning the producer and contract.
- Supported consumers and the registration process for new consumers.
- The schema source of truth and where changes are reviewed.
- Compatibility policies and support windows for legacy schemas.
- Queue/topic retention and replay eligibility windows.
- Field/event deprecation workflows and consumer notification processes.

Never let producers alter payloads for internal convenience without checking the impact on other consumers.

## 2. Backward, forward, and full compatibility

Compatibility terms describe whether readers and writers on different versions can exchange data. State the check direction explicitly, because some schema registry tools phrase compatibility relative to the new schema versus the old schema.

### 2.1. Backward compatibility

New schemas/consumers can read messages written using old schemas.

Example: consumer v2 reads v1 messages even though v1 lacks `customer_locale`. Consumer v2 needs defaults or fallback logic when that field is absent.

### 2.2. Forward compatibility

Old consumers can read messages written using new schemas.

Example: consumer v1 reads v2 messages containing the added `customer_locale` field. This is safe only if the old consumer's parser and logic tolerate unknown fields or the serializer/format ignores unknown fields.

### 2.3. Full compatibility

Both directions hold: new consumers read old messages and old consumers read new messages. This is a valuable target when producers and consumers roll out independently and multiple versions coexist over a period.

### 2.4. Adjacent-version vs. transitive compatibility

A change might be compatible with the immediately preceding schema yet incompatible with an older schema whose messages still reside in the queue.

- **Non-transitive:** validates the new schema against only the most recent prior version.
- **Transitive:** validates the new schema against all prior versions within the retained scope.

If a topic retains messages for 30 days and consumers can replay from 30 days ago, checking only the adjacent version is insufficient. Compatibility policies must span the retention period, still-supported consumers, and replay windows.

### 2.5. Reader/writer compatibility matrix

| Writer emitting message | Reader processing | Verification question |
|---|---|---|
| Producer v1 | Consumer v1 | Does the current baseline work? |
| Producer v1 | Consumer v2 | Does the new consumer read old messages and handle absent fields? |
| Producer v2 | Consumer v1 | Does the old consumer ignore new fields and preserve semantics? |
| Producer v2 | Consumer v2 | Do both new versions share the same contract? |
| Producer v2 | Consumer v1 replaying old messages | Is the old consumer still permitted to replay within retention? |

A deployment is safe only when every writer/reader pair that can actually meet in runtime is compatible, or separated via explicit topics, versions, or routing.

## 3. Common safe and risky schema changes

### 3.1. Adding an optional field

Adding a new field is usually the easiest change to keep compatible if:

- Old consumers ignore unknown fields.
- New consumers accept old messages lacking the field.
- The field has defined semantics and defaults/fallbacks.
- Producers begin emitting the field only after consumers needing it are deployed.

For example, adding an optional string `customer_locale`. New consumers fall back to a default locale when absent. Old consumers ignore it without parse errors.

### 3.2. Adding a required field

A newly required field can cause new consumers to reject old messages lacking it. If old producers still run or queues retain old messages, rollouts will fail.

Safe approach:

1. Add the field as optional or with an explicit default.
2. Deploy consumers able to process messages both with and without the field.
3. Update producers to always send the field.
4. Observe the rate of messages missing the field across the entire support window.
5. Enforce required validation only once no old writers remain and old messages are outside active scope, or consumers retain legacy handling paths.

### 3.3. Removing a field

Removing a field from a producer can break old consumers that still require it. Removing it from a new schema can also break the ability of new consumers to read historical messages.

Procedure:

- Mark the field deprecated and stop using it in consumers.
- Update all consumers before producers stop emitting the field.
- Monitor telemetry to confirm no consumer dependencies remain.
- Retain logic to read old messages across the required retention/replay window.
- Remove from the contract only after support expires or topic/version migration completes.

### 3.4. Renaming a field

Renaming a field effectively deletes the old field and adds a new one. Never rename directly in a single release when producers and consumers may run different versions.

Example renaming `customer_name` to `display_name`:

1. Add `display_name` while retaining `customer_name`.
2. Producers emit both fields during the transition from a single source of truth.
3. New consumers prefer the new field and fall back to the old field.
4. Upgrade all consumers and verify replay.
5. Stop emitting the old field once no old readers remain.
6. Stop reading the old field after the support and retention periods pass.

### 3.5. Changing a data type

Changing types—such as integer to string, timestamp to integer, or object to array—can break old parsers and logic.

When changes are needed:

- Add a new field with a clear name and semantics.
- Support both old and new types in a bridge consumer.
- Switch producers to the new field once readers are ready.
- Test overflow, precision, nulls, encoding, and timezones.
- Never reuse the same field name with a new type if old consumers might receive that message.

### 3.6. Enums and new values

Adding an enum value can break old consumers if code uses exhaustive switches or rejects unknown values.

Consumers should safely handle unknown values—for instance, routing events to quarantine or using an `UNRECOGNIZED` state if supported by the format/library. Never automatically map unknown values to an old business state if that could trigger incorrect actions.

### 3.7. Field change matrix

| Change | Risk | Recommended rollout approach |
|---|---|---|
| Add optional field | Low to medium | Old consumers ignore unknown; new consumers have fallbacks |
| Add required field | High | Optional first, consumer bridge, producer next, tighten validation last |
| Remove field | High | Deprecate, remove reader usage, wait for retention/replay, then remove |
| Rename field | High | Add new + dual emit + dual read/fallback, then retire old |
| Change field type | High | Add new field, versioned transition, and test precision |
| Add enum value | Medium to high | Readers handle unknown explicitly without faulty side effects |
| Change field meaning | Very high | New field/event or major version; never silently alter semantics |
| Change nested object/union | Format-dependent | Check unknown fields, discriminators, and generated code |

## 4. Semantic changes and durable event design

Schema compatibility does not guarantee semantic compatibility. Before modifying a contract, document:

- What each field represents and its units.
- When the event is emitted: before or after business commit.
- Whether the event represents a past fact or current snapshot state.
- Whether multiple events can be emitted for the same entity.
- The scope within which event ordering is guaranteed.
- How consumers handle duplicates.
- Whether the event is an immutable fact or a mutable snapshot.

### 4.1. Event facts vs. state snapshots

- **Event fact:** describes what happened, e.g., `order.created`, `payment.captured`. Historical meaning does not mutate when current state changes.
- **State snapshot:** describes state at a point in time, e.g., `order.snapshot.v3`. Consumers need snapshot versions and rules for handling stale vs. newer snapshots.

Never turn `order.created` into a latest-state update message if consumers assume it occurs only once.

### 4.2. Do not reuse event names with new meanings

If `payment.completed` previously meant "provider confirmed capture" and is repurposed to mean "capture request submitted," consumers may trigger fulfillment prematurely. Create a new event type or version with clear semantics.

### 4.3. Timestamps and units

Standardize:

- Timestamps with explicit timezones, typically UTC RFC 3339/ISO 8601.
- Monetary units made explicit, e.g., minor units plus currency, avoiding floats with unclear precision.
- Durations stating units (ms, s) or using fixed-convention types/fields.
- Namespaced IDs when multiple systems can generate colliding values.
- Distinct semantics for null, missing, and empty string; never treat them interchangeably.

### 4.4. Stable envelope, versioned payload

Keep the envelope consistent so routing, tracing, and observability do not change with every payload version. Example:

```json
{
  "id": "evt-123",
  "type": "orders.created",
  "source": "orders-api",
  "subject": "orders/ord-2048",
  "time": "2026-11-30T14:20:00Z",
  "datacontenttype": "application/json",
  "dataschema": "https://schemas.example.test/orders-created/2",
  "data": {
    "order_id": "ord-2048",
    "total_minor": 1250000,
    "currency": "VND"
  }
}
```

This follows a CloudEvents-like style; use only attributes supported by your actual specification/implementation. Avoid placing conflicting schema versions in multiple places. If a registry embeds a schema ID in message headers, the payload does not necessarily have to repeat the full schema URL.

## 5. Schema registries and data formats

A schema registry manages schemas, versions, compatibility policies, and IDs referenced by producers/consumers. It validates changes prior to publishing, though it cannot automatically guarantee semantics or proper rollout ordering.

### 5.1. JSON Schema

JSON is easy to inspect and flexible, but rules for unknown fields, `required`, `additionalProperties`, `null`, and defaults must be explicit.

Example schema v1:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/orders-created/1",
  "type": "object",
  "properties": {
    "order_id": { "type": "string" },
    "total_minor": { "type": "integer", "minimum": 0 },
    "currency": { "type": "string", "minLength": 3, "maxLength": 3 }
  },
  "required": ["order_id", "total_minor", "currency"],
  "additionalProperties": true
}
```

Setting `additionalProperties: false` causes consumers/validators to reject messages with new fields. This may be intentional for strict contracts, but requires coordinated versioning or upgrading consumers before producers emit new fields.

### 5.2. Avro

Avro uses writer and reader schemas for decoding. Field defaults in the reader schema apply when reading messages written with an older writer schema lacking that field. Defaults must be defined in the reader schema per Avro rules; do not assume a default causes producers to automatically send values.

When changing schemas, test writer/reader schema resolution, unions, and logical types. Use a schema registry supporting compatibility checks to catch unsafe changes.

### 5.3. Protocol Buffers

With Protobuf:

- Never reuse deleted field numbers; reserve numbers and names where appropriate.
- Add new fields with unused field numbers.
- Do not make breaking changes to wire types or semantics of active fields.
- Test new enum values and how generated code in each language represents unknown values.
- Check `oneof`, presence semantics, and differences across proto2/proto3 or editions.

Example:

```protobuf
syntax = "proto3";

message OrderCreated {
  string order_id = 1;
  int64 total_minor = 2;
  string currency = 3;
  string customer_locale = 4;
}
```

When removing a field, never reuse tag number `4` for another meaning. Mark `reserved 4;` and `reserved "customer_locale";` to prevent accidental reuse.

### 5.4. Choosing a compatibility mode

| Policy | Practical meaning | When to consider |
|---|---|---|
| Backward | New readers can read messages written with old schemas | Consumers upgrade before producers |
| Forward | Old readers can read messages written with new schemas | Producers may upgrade before consumers |
| Full | Both directions | Independent producer/consumer rollouts; multiple versions coexist |
| Backward transitive | New readers compatible with all prior schemas in scope | Queues with long retention/replay |
| Full transitive | Bidirectional across all prior schemas | Multiple consumer/producer generations supported |

Exact mode names and rules vary by registry and format. Read your tool's documentation and verify with actual writer/reader tests; never rely purely on labels like `BACKWARD` or `FULL`.

## 6. Schema and event versioning

You do not need to bump a major version for every compatible field addition. Distinguish:

- **Schema version:** version of the payload structure in the registry.
- **Event type:** business event name such as `orders.created`.
- **Event version:** semantic/payload version used by consumers for interpretation.
- **Application version:** binary version of the producer or consumer.

All four versions can differ. A new producer binary may still emit event schema v1; a new consumer binary may read multiple legacy schemas.

### 6.1. Version in payload or headers?

Schema ID/version can live in broker headers, the envelope, or registry metadata. Pick one authoritative source and ensure consumers can inspect it before deserializing.

If using headers:

- Headers must survive retries, DLQs, and replays.
- Bridge/republish workers must copy schema metadata accurately.
- Consumers need clear fallbacks if old messages lack headers.

If using an envelope field:

- The envelope itself must stay stable across versions.
- The version must be inspected before parsing the payload against a specific schema.

### 6.2. When is a new topic or event version needed?

Consider a new topic or event type/version when:

- Semantic changes break old consumers.
- Structural changes cannot remain compatible during transition.
- Consumers must migrate in groups and be observed separately.
- Old and new contracts must coexist for an extended duration.

Do not create a new topic for every minor change, as that multiplies topics, ACLs, subscriptions, dashboards, and deprecation steps. Split only along real contract boundaries.

## 7. Producer and consumer rollout sequencing

Deployment order is decisive whenever versions coexist.

### 7.1. Additive changes: deploy consumers first

Suppose producers will add `customer_locale`:

1. **Consumer v2:** deploy first, capable of reading old messages without the field and understanding/ignoring the new field when present.
2. **Verify:** all relevant consumer groups run compatible versions; monitor lag, DLQ, and deserialization errors.
3. **Producer v2:** begin emitting the new field without altering old field semantics.
4. **Observe:** verify whether old consumers remain and confirm new payloads process properly.
5. **Tighten constraints:** only after all consumers needing the field are upgraded should you consider requiring it in consumers/contracts.

This is the common order when new consumers read old messages. If old consumers fail to ignore new fields or validators reject unknown fields, use separate topics/versions or upgrade consumers before producers emit the field.

### 7.2. Producers before consumers only when forward compatibility is proven

Producers can upgrade first only if old consumers are verified capable of reading the new schema and semantics remain unchanged—e.g., adding an optional field where every old consumer ignores unknown fields.

Never assume every JSON parser, generated client, or strict validator ignores unknown fields. Run contract tests against actual legacy consumer binaries.

### 7.3. Breaking changes: establish a bridge phase

When changing `customer_name` into a `customer` object:

1. Publish schema v2 alongside or add new fields compatibly to the current schema.
2. Deploy bridge consumers understanding both v1 and v2.
3. Verify all consumer groups can read both.
4. Deploy producers switching to v2 or controlled dual-publishing.
5. Monitor consumer lag, DLQ, semantic mismatches, and business outcomes.
6. Stop emitting v1 once all consumers have migrated.
7. Retain v1 reading capability across retention/replay windows or migrate old messages.
8. Retire the v1 contract only when no messages or consumers still need it.

### 7.4. Rollout matrix

| Change | Recommended order | Condition |
|---|---|---|
| Add optional field | Tolerant consumers first, producers second | Consumer v2 reads old messages; consumer v1 ignores new fields |
| Producer adds enum value | Consumers handle unknown values first | Unknown values cause no faulty business actions |
| Rename field | Bridge consumers first, dual-emitting producers second | Fallbacks and a single source of truth exist |
| Change data type | Bridge consumers or topic v2 first | Parsers handle old/new types without precision loss |
| Change semantics | New event type/topic version | Consumers migrate intentionally without mixing semantics |
| Remove old field | Producers stop sending first, consumers stop reading last | Retention/replay expired and no old consumers remain |

## 8. How consumers must handle unknown messages

### 8.1. Unknown fields

If the format and parser allow unknown fields, consumers can ignore unrecognized fields that do not affect their logic. However:

- Never ignore fields required for business decisions.
- Never reject an entire message simply for having extra fields if the contract allows them.
- Never re-serialize a message and drop unknown fields if the consumer acts as a proxy/bridge expected to preserve data.
- Log schema versions and field issues without logging sensitive payloads.

### 8.2. Unknown enums

For new enums, choose business-appropriate behavior:

- If safe to ignore, emit a metric and continue.
- If deferred processing is needed, send to quarantine/DLQ with an explicit reason.
- If the new value could alter funds, permissions, or transaction state, fail closed for that message and alert instead of guessing.

Never map every unknown enum value to `SUCCESS`, `ACTIVE`, or a default state that triggers side effects.

### 8.3. Unsupported versions

Consumers should check versions before processing. If a version falls outside supported bounds:

1. Do not deserialize with the wrong schema.
2. Record event ID, schema ID/version, topic/partition/offset, and consumer version.
3. Route the message to quarantine/DLQ per policy, preserving required metadata.
4. Alert the contract owner and preserve replayability once consumers upgrade.

If an error is merely a missing optional field, apply defaults/fallbacks. If the schema is incompatible, do not retry infinitely, as that creates a poison-message loop.

### 8.4. Legacy messages and replay

Queue retention and DLQs may hold messages longer than rollout durations. New consumers must handle legacy schemas; otherwise replays weeks later can fail even though live traffic looks healthy.

Keep old schemas in the registry for at least as long as replay is required, or maintain adapters/upcasters converting old messages into current internal models. Never delete old schemas merely because current producers stopped emitting them.

## 9. Retries, DLQs, and poison messages during upgrades

### 9.1. Error classification

| Error class | Examples | Action |
|---|---|---|
| Transient | Database timeout, network reset | Retry with backoff and jitter |
| Throttling | Rate limit, overloaded dependency | Retry per `Retry-After`/backoff, cap concurrency |
| Schema incompatible | Missing required field, wrong type | Quarantine/DLQ, alert contract owner; no infinite retries |
| Unsupported version | Consumer cannot interpret new event version | Retain message, upgrade consumer, or route to compatible handler |
| Business invalid | Invalid currency/status | DLQ/quarantine and investigate producer/data quality |
| Duplicate | Event redelivered | Idempotency/deduplication |

### 9.2. Preventing a rollout DLQ storm

During rollout, monitor DLQ rates by schema ID, event type, producer version, and consumer version. If errors climb after new producers start emitting:

- Halt producer promotion or dial back routing to the new version.
- Retain failing messages for analysis; never purge the DLQ.
- Diagnose whether the error is parsing, semantics, or downstream dependency.
- Fix consumers or roll back producers if new messages remain compatible with old producers.
- Replay in a controlled fashion post-fix, relying on idempotency to prevent duplicate processing.

Never dump an entire DLQ back into a freshly recovered consumer immediately. Ramp up in batches while tracking backlogs, dependencies, and duplicate side effects.

### 9.3. Offsets and commits

For offset/ack consumers, commit only after successful processing per system semantics. If database writes succeed and the worker crashes before committing offsets, messages may be redelivered; consumers must be idempotent. If offsets commit before side effects complete, messages can be lost from processing even though business state never committed.

When changing consumer versions, never reset offsets arbitrarily. Consumer rollbacks must account for committed offsets, in-flight messages, and DLQ/retry state to prevent gaps or uncontrolled duplication.

## 10. Contract testing in CI/CD

Compatibility must be tested before releasing new producers or consumers.

### 10.1. Schema checks

- Validate new schemas against registry compatibility policies.
- Verify schema ID/version and subject/topic mappings.
- Check required fields, defaults, enums, unions, nullability, and unknown fields.
- Validate transitive compatibility against schemas still inside retention/replay windows.

### 10.2. Actual writer/reader checks

Run a matrix test suite:

- Serialize messages with old producers/schemas, deserialize with new consumers.
- Serialize with new producers/schemas, deserialize with old consumers where forward compatibility is required.
- Test historical fixture payloads and replayed DLQ messages.
- Test generated code across all active programming languages.
- Verify semantics: units, timezones, enums, ordering, duplicates, and side effects.

### 10.3. Consumer-driven contracts

Consumers can publish the fields and semantics they depend upon. Producers run tests confirming emitted payloads satisfy those expectations.

Consumer-driven contracts help when independent teams develop separately, though versions must be governed to avoid locking producers into irrelevant internal details. If a consumer only needs `order_id` and `total_minor`, it should not force producers to preserve unrelated internal fields.

### 10.4. Example CI gate

```text
1. Build producer/consumer artifact
2. Validate schema against registry policy
3. Run old-writer -> new-reader tests
4. Run new-writer -> old-reader tests where required
5. Replay retained fixtures and DLQ samples
6. Run semantic and idempotency tests
7. Publish artifact only when all required gates pass
```

CI gates do not replace production observability. A schema may pass validation yet live data can include edge values never tested or trigger rare consumer code paths.

## 11. Relation to Rolling Update, Blue-Green, and Canary

### 11.1. Rolling Update

Old and new producer and consumer replicas coexist. During this window:

- New producers emit only contracts old consumers still accept, or wait until new consumers are ready.
- New consumers must read old queued messages.
- Do not assume the entire consumer group changes versions simultaneously.
- Watch partition assignments/rebalances, in-flight messages, and offsets as Pods replace one another.

### 11.2. Blue-Green

Blue and green may both connect to the broker. If both consumer groups process the same topic, each group may receive every message and duplicate side effects. Explicitly decide:

- Does Green run shadow/read-only or as an active consumer?
- Does Green use a separate consumer group for validation or replace Blue's group?
- Who owns offsets and side effects?
- At cutover, how are in-flight messages and lag across both pools handled?

Never run Blue and Green concurrently as two active consumers executing the same business logic without proper partitioning or idempotency.

### 11.3. Canary

Canary producers may emit a fraction of messages under a new schema; consumers must understand those messages before traffic percentages increase. Canary consumers can read a subset of partitions/messages or shadow for comparison, without duplicating side effects.

Metrics must break down by producer version, consumer version, schema version, and event type. Small error rates can easily be masked by high volumes of legacy messages.

### 11.4. Recreate

Recreate stops old consumers/producers before starting new ones. Queues continue buffering messages during downtime. New consumers must read messages persisted by old producers. New producers may emit new messages while other system consumers remain un-upgraded, so compatibility must still be maintained.

## 12. Rolling back after new contracts are emitted

Binary rollback does not delete published messages. If producer v2 emitted messages with new fields or semantics, reverting to producer v1 does not remove those messages from queues.

Before rolling back consumers:

- Check whether queues/topics contain new-schema messages.
- Verify whether old consumers can read them.
- If not, keep bridge consumers or route new messages to compatible handlers.
- Do not delete schema registry entries or DLQ messages needed for replay.
- Audit offsets, in-flight items, and committed side effects.

Before rolling back producers:

- Halt emission of messages under the faulty contract.
- Identify published v2 messages and which consumers processed them.
- If semantics were wrong, issue compensating events linked to original event IDs; never rewrite history by re-emitting old events with altered meanings.
- Reconcile data and idempotency before replaying.

If a new contract cannot be backward-compatible, rolling forward with a consumer patch supporting both schemas is often safer than rolling back to consumers unable to read persisted messages.

## 13. Complete example: adding locale to `orders.created`

Suppose topic `orders.events` has producer v1 and two consumers: `billing-worker` v1 and `notification-worker` v1. A new release wants to add `customer_locale` so notifications select the right language.

### 13.1. Schema v1

```json
{
  "order_id": "ord-2048",
  "customer_id": "cus-120",
  "total_minor": 1250000,
  "currency": "VND"
}
```

### 13.2. Additive schema v2

```json
{
  "order_id": "ord-2048",
  "customer_id": "cus-120",
  "total_minor": 1250000,
  "currency": "VND",
  "customer_locale": "vi-VN"
}
```

### 13.3. Release sequence

1. Register schema v2 and run compatibility checks against v1.
2. Deploy `notification-worker` v2: reads both v1/v2 messages; if locale is absent, falls back to profile default locale.
3. Deploy `billing-worker` if parser changes are needed; if it safely ignores unknown fields with unchanged semantics, it might not require immediate release, though tests must prove this.
4. Wait for relevant consumer groups to stabilize; inspect lag and deserialization errors.
5. Deploy `orders-api` v2 to emit `customer_locale`.
6. Monitor percentage of messages with locale, notification languages, DLQ, and consumer lag.
7. Consider requiring the field in consumers only after all producers and retained legacy messages are handled per policy.

### 13.4. If old consumers cannot read schema v2

If `billing-worker` v1 uses a strict validator rejecting unknown fields:

- Do not enable producer v2 on the existing topic before upgrading the billing worker.
- Either publish v2 events to a separate topic/version and bridge consumers, or upgrade consumers first.
- If dual-publishing, ensure each business action executes side effects once; share an event ID/idempotency key with a clear cutover plan.
- Retain v1 messages across the required rollback/replay window.

## 14. Practice exercise: rolling out mixed-version producers and consumers

Execute in a staging environment with a broker and simulated data. Never modify production schemas without a release plan.

1. **Create contract v1.** Define event `orders.created` with ID, total, currency, and timestamp; document semantics.
2. **Build producer/consumer v1.** Publish v1 messages and verify consumers process correctly.
3. **Build consumer v2.** Add support for optional `customer_locale`, keeping compatibility with v1 fixtures.
4. **Test consumer v1.** Feed v2 messages to determine whether the parser ignores new fields or rejects them.
5. **Register schema v2.** Run backward/forward/full and transitive compatibility checks per chosen policy.
6. **Roll out consumers first.** Run a Rolling Update to consumer v2; verify zero deserialization errors, lag spikes, or DLQ growth.
7. **Roll out producers.** Begin emitting the new field in staging; test consumer v1/v2 across the compatibility matrix.
8. **Test a new enum.** Emit an unknown value and confirm consumers handle it per policy without invalid side effects.
9. **Test old messages.** Replay v1 fixtures and DLQ messages after consumer v2 is deployed.
10. **Practice rollback.** Revert producers to v1 after emitting v2; confirm consumers read queues holding both schemas.
11. **Check deprecation.** Stop emitting an old field in staging; confirm consumers, replays, and dashboards no longer depend on it.
12. **Report.** Record schema versions, compatibility outcomes, rollout order, lag, DLQ, replays, and side effects.

Results table:

| Indicator | Result |
|---|---|
| Topic/event type | … |
| Producer version/schema version | … |
| Consumer group/version | … |
| Compatibility policy and result | … |
| Old-writer → new-reader | … |
| New-writer → old-reader | … |
| Unknown field/enum handling | … |
| Deserialization errors by schema version | … |
| Consumer lag pre/post rollout | … |
| DLQ count and reasons | … |
| Legacy message replay | … |
| In-flight/duplicate side effects | … |
| Producer/consumer rollback outcome | … |
| Legacy field/event eligible for deprecation? | … |

**Completion criteria:** learners demonstrate new consumers read old messages; verify old consumers read new messages if policy requires; sequence producer/consumer deployments properly; handle unknown fields/enums; replay old messages; and roll back binaries without making published messages unreadable.

## 15. Pre-change checklist for message contracts

- [ ] Events/topics have owners, a schema source of truth, and a consumer inventory.
- [ ] Contracts specify schemas plus semantics, units, timezones, ordering, and duplicate behavior.
- [ ] Backward/forward/full and transitive policies are defined per retention/replay window.
- [ ] New schemas are validated in the registry/CI against all supported versions.
- [ ] New consumers read old messages and handle absent fields.
- [ ] Old consumers ignore new fields or producers wait for consumer upgrades before emitting.
- [ ] Renames, type changes, and semantic changes use bridges or new event/topic versions.
- [ ] Enums and unknown fields have explicit behavior without guessing business state.
- [ ] Schema ID/version is preserved across retries, DLQs, and replays.
- [ ] Consumers enforce idempotency and commit offsets/acks after processing per semantics.
- [ ] Rollouts have explicit sequencing, bake times, health gates, and pause controls.
- [ ] Dashboards track deserialization errors, lag, DLQ, schema version, and producer/consumer versions.
- [ ] Rollback plans account for new messages already in queues, not just binaries.
- [ ] Old schemas are retained while messages or consumers still need to read them.
- [ ] Deprecation completes only when all readers, writers, and replay paths are cleared.

**Operational principle:** producers and consumers can run different versions concurrently for long periods. Design contracts so supported versions can all read messages, upgrade consumers before producers emit new structures when needed, retain old schemas for queued/replayed messages, and verify both semantics and syntax before every release.
