# Producer and Consumer Deployment Strategies When Changing Contracts

## Lesson Objectives

Kafka producers and consumers are typically developed, deployed, and scaled independently. When changing a data contract, old and new versions may run concurrently for a period; old records remain in topics and may be re-read days later. Therefore, a syntactically valid schema change can still break running consumers or cause data to be misinterpreted.

After this lesson, you will be able to:

- Classify contract changes into additive, conditionally compatible, and breaking changes.
- Distinguish backward, forward, full, and transitive compatibility.
- Choose producer/consumer deployment order based on the change's compatibility.
- Apply the expand-and-contract strategy to change fields without halting the entire system.
- Design dual-read, dual-write, and migrations to new topics/versions.
- Test new producers with old consumers and new consumers with old data.
- Plan rollbacks, replays, deserialization error tracking, and consumer lag monitoring.
- Coordinate Schema Registry, Java/Spring Kafka, Kafka Connect, and Kafka Streams during a migration.

## 1. Why Does Changing a Contract Need a Rollout Plan?

In an event-streaming system, producers write records to topics while one or more consumer groups read data at their own pace. These components are not necessarily deployed at the same time.

For example, a release might unfold as follows:

```text
Time T0: producer v1  ---> topic orders ---> consumer v1
                                  |
                                  +--------> analytics v3

Time T1: consumer v2 begins deploying, producer is still v1
                                  |
Time T2: consumer v1 and v2 coexist
                                  |
Time T3: all consumers upgraded to v2, producer is still v1
                                  |
Time T4: producer v2 begins writing new contract
                                  |
Time T5: old and new data coexist in the topic
```

Between T4 and when old data expires from retention, new consumers may have to read both old and new records. If consumers roll back, old versions may encounter new records. A safe migration must account for both reading directions, overlap periods, and replayability.

Key risks when changing contracts:

- Old consumers do not understand new fields, new enums, or new data types.
- New consumers require fields absent from old records.
- New producers send data with altered meaning that remains valid by type.
- Some instances have upgraded while others still run the old version.
- Topics still hold old records after producers switch to the new schema.
- Replays or offset resets deliver old records to newly upgraded consumers.
- Key changes route events for the same entity to different partitions, breaking ordering.

## 2. Classify Changes Before Choosing Deployment Order

Do not start by editing a DTO and deploying. First determine which category the change belongs to.

| Change Type | Example | Risk Level | Typical Rollout Direction |
|---|---|---|---|
| Additive | Add optional field with default | Low to medium | Consumer-first, then producer |
| Relaxing contract | Allow null or add an enum value consumers can ignore | Medium | Upgrade consumers to tolerate new values first |
| Rename field | `customerName` to `fullName` | Medium to high | Dual-read/dual-write across transition phase |
| Change type | `amount` from integer to string/decimal | High | New field or v2 contract/topic |
| Change meaning | `amount` from VND to USD while keeping numeric type | Very high | New field/version, data and consumer migration |
| Remove field | Drop `legacyCode` | High if old consumers remain | Remove dependency, wait out replay window, then delete |
| Change key or partitioning | Key from `orderId` to `customerId` | Very high | Dedicated migration; evaluate per-partition ordering and state |
| Change wire format | JSON to Avro/Protobuf | High | Controlled topic/version or conversion stage |

A change can be compatible at the schema layer yet breaking at the business layer. For example, `amount` stays `long` yet switches unit from VND to cents; Schema Registry may accept it, yet consumers will miscalculate if unaware semantics changed.

## 3. Properly Understanding Compatibility Directions

Compatibility is usually described by reading capability between a writer schema and a reader schema.

| Mode | Meaning | Related Rollout Scenario |
|---|---|---|
| Backward | New schema can read data written under old schema | Upgrade consumers first, then producers begin writing new schema |
| Forward | Old schema can read data written under new schema | New producers and old consumers can coexist during transition |
| Full | Satisfies both backward and forward | Useful when old and new producers/consumers run concurrently |
| Transitive | Checks compatibility against multiple or all prior versions per policy | Suitable when topics retain data from multiple schema generations |

Exact mode names and check details depend on the Schema Registry. With Confluent Schema Registry, confirm the compatibility mode at the global or subject level, and verify how the registry compares the new schema against prior versions.

### 3.1. Compatibility Does Not Guarantee Consumer Code Works Properly

The Registry checks schema rules supported by the format. It does not know whether:

- Consumers handle unknown enums.
- Fields carry the right currency unit or timezone.
- Consumers assume field ordering or event ordering.
- Side effects are safe during record replay.
- Business logic treats a new field as required despite the schema marking it optional.

Therefore, schema compatibility checks, contract tests, and application behavior tests are all needed.

### 3.2. Compatibility Policy Must Match Rollout

If you want to deploy new consumers first and they must read old records, backward compatibility is needed. If new producers emit records first while old consumers still run, forward compatibility is needed and old consumers must safely handle unknown fields/enums. When both versions coexist and both directions are needed, use full compatibility if the format and contract permit.

Do not rely solely on `BACKWARD` or `FULL` labels while ignoring actual deployment order. Write down the exact producer/consumer version matrix that must interoperate and test those pairs.

## 4. Safe Rollout Principles

A contract change workflow should follow these principles:

1. **Expand first, contract later:** add new capabilities before removing old capabilities.
2. **Consumers tolerate both old and new data:** during transition, consumers should read both shapes.
3. **Producers emit new data only once consumers are ready:** avoid emitting new fields or enums while consumers cannot understand them.
4. **Keep semantics stable:** if meaning changes, represent the change with a new field/version.
5. **Never change keys arbitrarily:** keys can determine partitions and ordering.
6. **Keep old data readable:** retention and replay windows can outlast deployment windows.
7. **Have stop and rollback criteria:** know when to halt rollout, revert producers, or switch to a v2 topic.
8. **Measure outcomes:** track deserialization errors, DLQ, consumer lag, throughput, and business invariants.

## 5. Consumer-First Strategy for Additive Changes

This is usually the simplest option when adding optional fields while keeping existing field meanings intact.

### 5.1. Deployment Sequence

Suppose `OrderCreated` has `orderId` and `totalAmount`; the new version adds `salesChannel`.

```text
Step 1: Consumer v2 is deployed
        - Reads old records without salesChannel
        - Reads new records with salesChannel

Step 2: Wait for all relevant consumer instances/groups to reach v2

Step 3: Producer v2 begins writing salesChannel

Step 4: Monitor deserialization errors, business validation, and lag

Step 5: Consider further changes only after the compatibility/replay window
```

Consumer-first ensures producers do not emit the new field while consumers are upgrading. Consumer v2 must handle absent fields using explicit defaults or business branches.

### 5.2. JSON Example: Adding an Optional Field

Old payload:

```json
{
  "eventId": "evt-1001",
  "orderId": "ORD-101",
  "totalAmount": 250000
}
```

New payload:

```json
{
  "eventId": "evt-1002",
  "orderId": "ORD-102",
  "totalAmount": 320000,
  "salesChannel": "MOBILE"
}
```

New consumers must not assume `salesChannel` is always present:

```java
JsonNode channelNode = payload.path("salesChannel");
String salesChannel = channelNode.isMissingNode() || channelNode.isNull()
    ? "UNKNOWN"
    : channelNode.asText();

processOrder(payload.path("orderId").asText(), salesChannel);
```

The `UNKNOWN` value must have an agreed business meaning. If no valid default exists, the consumer should keep `null` or route the record to enrichment handling rather than assigning a misleading value.

### 5.3. Avro Example: Adding a Field with a Default

Old schema:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "fields": [
    {"name": "eventId", "type": "string"},
    {"name": "orderId", "type": "string"},
    {"name": "totalAmount", "type": "long"}
  ]
}
```

New schema:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "fields": [
    {"name": "eventId", "type": "string"},
    {"name": "orderId", "type": "string"},
    {"name": "totalAmount", "type": "long"},
    {
      "name": "salesChannel",
      "type": ["null", "string"],
      "default": null
    }
  ]
}
```

The new reader schema has a default to read records written under the old schema lacking this field. Before registering the schema, run a compatibility check against the subject's policy. Do not confuse an Avro reader schema default with producers automatically populating the default in every new record.

## 6. Controlled Producer-First Strategy

Sometimes producers must emit new data before all consumers upgrade, such as when multiple teams deploy independently. Use this approach only if old consumers can read new records and the contract passes forward compatibility checks.

### 6.1. Prerequisites

- The new field is additive and old consumers can ignore unknown fields.
- New enums do not make old consumers throw exceptions or enter wrong branches.
- JSON deserializers do not fail on unknown properties, or DTOs are configured explicitly.
- Protobuf readers preserve the ability to skip unknown fields per wire format.
- Avro/Schema Registry policy permits new writer, old reader direction.
- New producers do not alter semantics of existing fields.

If uncertain about these conditions, use consumer-first or deploy a new topic/version.

### 6.2. Unknown Enums Are a Distinct Risk

Old consumers may ignore unknown fields yet still fail on a new enum value. For example, a producer adds `salesChannel=PARTNER`, while old consumers only recognize `WEB` and `MOBILE`.

Consumers need an explicit unknown/fallback branch, or consumers must roll out before producers emit the new enum. Do not assume all JSON/Avro/Protobuf libraries handle unknown enums identically.

## 7. Expand-and-Contract When Renaming or Removing Fields

Directly renaming a field is usually a breaking change because old consumers may read only the old name. The safe approach is to keep both fields during a transition period.

Suppose renaming `customerName` to `fullName`.

### 7.1. Expand Phase

Producers temporarily write both fields with the same meaning:

```json
{
  "eventId": "evt-2001",
  "customerName": "Nguyen An",
  "fullName": "Nguyen An"
}
```

New consumers prefer the new field and fall back to the old field:

```java
JsonNode nameNode = payload.path("fullName");
if (nameNode.isMissingNode() || nameNode.isNull()) {
    nameNode = payload.path("customerName");
}

if (nameNode.isMissingNode() || nameNode.isNull()) {
    throw new IllegalArgumentException("Missing customer name");
}

String fullName = nameNode.asText();
```

During this phase:

- Old consumers continue reading `customerName`.
- New consumers read `fullName`, falling back to `customerName` for old records.
- New producers write both fields.
- Dashboards monitor records missing `fullName` and consumers still using the old field.

### 7.2. Transitioning All Consumers

Deploy new consumers across all relevant services, connectors, stream topologies, batch jobs, and replay tools. Wait for all old instances to stop completely and confirm no clients still depend on the old field.

New consumers must keep reading historical records containing only `customerName` throughout the retention/replay window. Never drop the fallback simply because current producers already write `fullName`.

### 7.3. Contract Phase

Once all consumers use the new field and old data falls outside the supported replay scope, producers can stop writing the old field. Later, in a separate release, the new schema may drop the old field per compatibility policy.

```text
Release A: producer writes old + new; consumer reads new, falls back to old
Release B: all consumers upgraded to new logic
Release C: producer stops writing old field
Release D: after replay window, schema contract removes old field
```

Do not merge all four phases into a single deployment when multiple independent consumers exist.

## 8. Changing Data Types or Semantics: Consider a New Version

A change like `totalAmount` from integer to decimal, or switching units from VND to USD, can be incompatible even if the field name stays the same.

### 8.1. Add a New Field Instead of Changing Old Field Meaning

For instance, keep `totalAmountVnd` and add `totalAmountUsd` or `totalAmountMinorUnits` with clearly defined semantics. New consumers prefer the new field; producers can dual-write during transition if conversion rules are exact.

Never write the same value into a new field without clearly defining conversion, rounding, scale, currency, and exchange rate timestamp.

### 8.2. Create a v2 Contract or Topic

If structure or semantics change significantly, create a new topic such as `orders.v2` or a separate subject/schema version. This lets v1 consumers continue reading the old contract while v2 consumers deploy independently.

Choose topic-level versioning when:

- Multiple fields change types or semantics simultaneously.
- Keys/partitioning change.
- Wire format changes and old consumers cannot read it.
- Independent migration/replay is needed.
- V1 must be retained long-term for systems unable to upgrade yet.

Do not create a v2 topic merely to add an optional field if existing schema evolution handles it safely. New topic versions increase operational overhead for ACLs, retention, monitoring, and migrations.

## 9. Dual-Write and Dual-Read When Migrating Topics/Versions

### 9.1. Dual-Read

Consumers can read both v1 and v2 during migration and normalize into an internal domain model. Use separate adapters per version so business logic does not repeatedly check versions everywhere.

```java
sealed interface OrderEvent permits OrderEventV1, OrderEventV2 {}

OrderEvent normalize(String topic, byte[] value) {
    return switch (topic) {
        case "orders.v1" -> decodeV1(value);
        case "orders.v2" -> decodeV2(value);
        default -> throw new IllegalArgumentException("Unsupported topic: " + topic);
    };
}
```

This is pseudocode illustrating an adapter. Preserve event IDs and source versions to deduplicate when the same event appears on both topics.

### 9.2. Dual-Write

Producers can publish the same logical event to both `orders.v1` and `orders.v2` for a period. This requires handling:

- Both publishes may succeed/fail asynchronously without appropriate transactions.
- Consumers may receive the same event from both topics and process duplicates.
- Global ordering across two topics is not guaranteed.
- Stable event IDs are required to reconcile both representations.
- Increased network, disk, replication, and consumer load during migration.

If both topics reside in the same Kafka cluster, a transactional producer can write to both output topics in a single Kafka transaction. Consumers need `read_committed` to see only committed transactions. If the data source is a database, a transactional outbox typically fits to ensure events emit from committed DB state; Kafka transactions do not automatically form distributed transactions between a database and Kafka.

### 9.3. Do Not Dual-Write Arbitrarily Across Services

If every service publishes two versions in its own way, one service may easily forget to update v2, emit two events with different IDs, or drift between topics. Centralize migration logic at the producer boundary, outbox publisher, or a managed bridge, with metrics confirming parity.

### 9.4. Cutover and Decommissioning v1

A cutover plan can include:

1. Create topic v2, schemas/subjects, ACLs, retention, and monitoring.
2. Deploy consumers reading v1/v2 or dedicated v2 consumers.
3. Enable dual-write/bridge and verify parity by event ID.
4. Shift business traffic to v2 consumers.
5. Monitor lag, errors, and business reconciliation.
6. Stop v1 producers once all necessary consumers have migrated.
7. Retain v1 for the agreed rollback/replay period.
8. Afterward, stop v1 consumers and schedule topic deletion per retention policy.

## 10. Impact of Keys, Partitions, and Headers

Value schema changes are usually easier to control than key changes. Keys typically select partitions, so changing key encoding or values can route records for the same entity to different partitions.

Example:

```text
Before: key = orderId
  ORD-101 -> orders partition 2

After: key = customerId
  CUS-42  -> orders partition 5
```

Two consecutive events for the same order may land in different partitions. Kafka does not guarantee ordering across partitions, so consumers may observe events in a different order than before.

When changing keys:

- Identify which entity requires ordering guarantees.
- Evaluate the partitioner and partition count.
- Consider creating a v2 topic to avoid mixing two partitioning strategies.
- Plan state store or projection rebuilds if the key is a state key.
- Never alter key serializers/normalization during a rolling deploy if producer instances might generate unexpected partition mappings.

Headers such as `event-type`, `content-type`, `schema-version`, and `traceparent` are also part of the contract. If renaming headers or changing byte encodings, roll out consumers similarly to value fields. Kafka does not automatically use headers to select deserializers for all consumers.

## 11. Implementation with Java and Spring Kafka

### 11.1. Producer Writing Both Old and New Fields

Example Spring service emitting JSON during the expand phase:

```java
public void publishCustomerUpdated(Customer customer) {
    ObjectNode payload = objectMapper.createObjectNode();
    payload.put("eventId", customer.eventId());
    payload.put("customerId", customer.id());

    // Transitional contract: write both old and new fields.
    payload.put("customerName", customer.fullName());
    payload.put("fullName", customer.fullName());

    kafkaTemplate.send("customers", customer.id(), payload);
}
```

After confirming all consumers read `fullName` and the old replay window is covered, the producer can stop writing `customerName` in a separate release.

### 11.2. Consumer Reading Both Fields Compatibly

```java
@KafkaListener(topics = "customers", groupId = "customer-projection")
public void consume(JsonNode payload) {
    String name = readText(payload, "fullName");
    if (name == null) {
        name = readText(payload, "customerName");
    }
    if (name == null || name.isBlank()) {
        throw new IllegalArgumentException("Customer name is missing");
    }

    updateProjection(payload.path("customerId").asText(), name);
}

private String readText(JsonNode payload, String field) {
    JsonNode node = payload.get(field);
    return node == null || node.isNull() ? null : node.asText();
}
```

In production, distinguish absent fields, `null`, and empty strings if those three cases carry distinct business meanings. Do not call `asText()` without type validation if payloads are untrusted.

### 11.3. Deserialization Errors and DLT

During migrations, consumers may encounter records violating schemas or having unexpected field types. Observability and error handling are essential:

- Log topic, partition, offset, event ID, and schema/version if available.
- Distinguish transient failures from invalid payloads.
- Use error handlers and a Dead Letter Topic (DLT) per application policy.
- Never infinitely retry a poison message that stalls a partition.
- Maintain a workflow to fix data or replay from DLT once consumers support the new contract.

DLTs do not replace compatibility. They are an isolation mechanism for failed records to enable controlled investigation and recovery.

## 12. Testing the Producer/Consumer Matrix

Do not test only new producers with new consumers. Test all version pairs that can coexist during rollouts and replays.

| Producer Writing | Consumer Reading | Verification Question |
|---|---|---|
| v1 | v1 | Does baseline behavior still work? |
| v1 | v2 | Do new consumers read old records and apply missing/default fields properly? |
| v2 | v1 | Do old consumers tolerate new fields/enums/formats? |
| v2 | v2 | Does the new flow work and hold business invariants? |
| Stored v1 in topic | Replayed v2 consumer | Can new consumers read historical data? |
| Stored v2 in topic | Rolled-back v1 consumer | Can rollback consumers read already-published data? |

If the v2 producer / v1 consumer pair is incompatible, rollout must ensure v1 consumers have stopped before v2 producers emit new data. If that cannot be guaranteed, forward/full compatibility or separate topics/versions are needed.

### 12.1. Contract Tests

Contract tests should verify:

- Required fields, types, nullability, defaults, and enums.
- Currency units, timezones, timestamp semantics, and ranges.
- Keys and headers.
- Old consumers reading new payloads when required by rollout.
- New consumers reading old payloads and replayed records.
- Schema Registry accepting/rejecting schemas per expected policy.
- Deserialization failures routed and observed properly.

### 12.2. Testing with Stored Real Data

Build fixtures from multiple schema versions still within retention rather than generating only fresh records under the current schema. Long-lived topics may hold records written by multiple producer generations. New consumers must read all versions the system commits to support.

## 13. Rollback and Recovery After a Failed Rollout

Rolling back consumers and rolling back producers carry different risks.

### 13.1. Rolling Back Consumers

If producers have already emitted new fields/enums/formats, old consumers may fail to read that data. Before rolling back consumers, confirm old consumers remain compatible with every record written since new producers started.

If incompatible:

- Keep new consumers and roll back producers to a compatible dual-write mode if possible.
- Pause emitting new data or route to a separate v2 topic.
- Deploy a consumer hotfix capable of reading both formats.
- Quarantine unreadable records to DLT and replay after fixing.

Never immediately reset offsets to skip deserialization errors; that silently drops business records.

### 13.2. Rolling Back Producers

Producers can revert to the old schema if new consumers can still read old records. However, if new consumers already treat the new field as mandatory, old producers can trigger consumer business validation failures.

During the expand phase, consumers should keep fallbacks so old producers continue working. This is a key benefit of contracting only after the rollout stabilizes.

### 13.3. Replays and Offsets

Replays can cause consumers to reprocess old records, so:

- Keep event IDs stable across versions.
- Make side effects idempotent or use an inbox/deduplication table.
- Explicitly identify which groups are reset and which topics/partitions are affected.
- Use `--dry-run` before resetting offsets with Kafka CLI.
- Monitor lag, throughput, and downstream load during replays.

New schemas must read old data for the entire replay window permitted by the system, not just the rollout window.

## 14. Monitoring Migrations with Metrics and Logs

During a contract change, track at minimum:

- Producer versions and active schema IDs/versions being emitted.
- Record counts per version/format.
- Deserialization errors and validation errors by consumer group.
- Records sent to DLT and age of the oldest failed record.
- Consumer lag, throughput, and processing latency.
- Rate of records missing new fields or still using old fields.
- Count of consumer instances still running old versions.
- Parity between v1/v2 topics by event ID during dual-writes.
- Business invariants such as order counts, total amounts, or final statuses.

Logs should include event ID, topic, partition, offset, producer/service version, and schema version. Avoid logging full payloads if they contain personal data or secrets.

## 15. Common Mistakes and Anti-Patterns

| Anti-Pattern | Consequence | Proper Approach |
|---|---|---|
| Deploying new producers before consumers are ready | Old consumers may fail or drop data | Consumer-first or verify forward compatibility |
| Adding a field while consumers treat it as always required | Old records missing the field break handlers | New consumers handle missing/null/default |
| Renaming a field directly | Old consumers cannot find the field | Dual-write and dual-read during expand phase |
| Deleting a field right when producers stop writing it | Replaying old records still contain/lack expected fields | Wait out replay window and check all consumers |
| Relying on Schema Registry compatibility as business guarantee | Units/semantics can change while schema remains valid | Contract tests and business invariants |
| Letting old consumers receive new enums without fallback | Runtime exceptions or wrong branches | Unknown enum policy or upgrade consumers first |
| Dual-writing two topics without a shared event ID | Cannot deduplicate or reconcile | Use stable event IDs and verify parity |
| Assuming two topics share ordering | Events can arrive out of order | Use versions/sequences or coordinated migration |
| Changing keys in a rolling deploy | Same entity may go to different partitions | Separate key/partition migration, often via v2 topic |
| Rolling back consumers without checking new records | Old consumers fail reading already-emitted data | Check compatibility before rollback |
| Resetting offsets to bypass poison messages | Drops unprocessed business data | DLT, fix consumers, and replay under control |
| Deleting schema/versions referenced by records | Consumers cannot decode historical records | Retain schemas for the entire retention/replay window |

## 16. Sample Rollout Workflow

For additive changes or renames suitable for expansion, use this workflow:

1. **Inventory:** list all producers, consumer groups, Kafka Connect connectors, Streams topologies, batch jobs, and topic-reading tools.
2. **Contract:** define field/key/header changes, semantics, defaults, and compatibility mode.
3. **Schema check:** test-register the new schema in a test environment and run compatibility checks.
4. **Consumer-first:** deploy consumers able to read both old and new schemas; preserve fallback logic.
5. **Verify consumers:** confirm no remaining instances or apps depend on old fields if later steps remove them.
6. **Producer expand:** emit new fields or dual-write old/new fields.
7. **Observe:** monitor schema IDs, deserialization errors, DLT, lag, and business invariants.
8. **Contract:** stop emitting old fields once old consumers are gone and replay windows are covered.
9. **Cleanup:** remove fallback code/old schema fields in a later release; retain schema versions needed to read historical records.
10. **Document:** update owners, versions, deprecation dates, and rollback procedures.

For major breaking changes, replace producer expand with creating a v2 topic/subject, dual-publishing or bridging, cutting over consumers, and deprecating v1 on a separate schedule.

## 17. Pre-Release Checklist

- Have all producers, consumer groups, and connectors/stream jobs using the topic been listed?
- Has the change been classified as additive, rename, semantic, or breaking?
- Have backward/forward/full compatibility been aligned with deployment order?
- Can new consumers read old records within the retention/replay window?
- Do old consumers need to read new records during the overlap window?
- Have unknown fields, unknown enums, nulls, and defaults been tested?
- Do keys, partition mappings, or ordering change?
- Have Schema Registry compatibility checks run against the right subject?
- Are there contract tests covering the producer/consumer version matrix?
- Are stable event IDs and idempotency in place for replays/dual-writes?
- Is there a DLT and runbook for deserialization errors?
- Are metrics tracking schema versions, lag, DLT, parity, and business invariants?
- Have rollout halt criteria and producer/consumer rollback steps been defined?
- Will contracting/removing fields happen only after old consumers and replay windows no longer depend on them?

## 18. Self-Check Questions

1. Why shouldn't producers and consumers be treated as a single deployment unit?
2. How do backward compatibility and forward compatibility differ?
3. When adding an optional field, why are consumers usually deployed before producers?
4. When is producer-first acceptable?
5. Why can't Schema Registry compatibility detect changing units from VND to USD?
6. What risks does expand-and-contract solve when renaming fields?
7. How should dual-reading consumers prefer new fields and fall back to old fields?
8. Why must you wait out the replay window before removing old fields?
9. When should you create a v2 topic instead of evolving on the current topic?
10. What duplicate and ordering risks arise when dual-writing two topics?
11. Why can changing keys alter per-entity ordering?
12. Which producer/consumer version pairs must be tested for a rollout?
13. Why can rolling back consumers be dangerous after producers have emitted a new schema?
14. How do DLTs aid safe migrations, and what are their limits?
15. Which metrics confirm a migration is complete?

## Conclusion

Changing a Kafka data contract is a coordination process across multiple versions of producers, consumers, and existing records in topics. For additive changes, typically upgrade consumers to read old and new data before producers emit new fields. For renames, use dual-read/dual-write and remove old fields only after the replay window. For breaking changes in types, semantics, keys, or wire formats, consider a v2 contract/topic and controlled cutover. Compatibility checks, contract tests, event IDs, DLTs, metrics, and rollback plans make migrations observable and recoverable.
