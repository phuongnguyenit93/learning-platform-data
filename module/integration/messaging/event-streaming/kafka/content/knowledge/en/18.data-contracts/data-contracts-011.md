# Contract Testing and Schema Checks in CI

## Objectives

Kafka producers and consumers are typically developed and deployed by different teams. A producer may add a field, change a data type, change a key, or change an event's meaning while old consumers are still running. If a change is incompatible, consumers may fail to deserialize records, drop data, or misinterpret business logic even though the broker accepts and stores messages normally.

A data contract describes the shape and interpretation of events between producers and consumers. Schemas are one part of the contract; keys, headers, timestamps, partitioning, ordering, nullability, and business meaning matter just as much. Contract testing brings these rules into CI to catch incompatible changes before merging or deploying.

This lesson guides schema and contract checking in CI pipelines using Schema Registry, cross-version compatibility checks, producer/consumer contract tests, and safe schema change rollouts.

After this lesson, you will be able to:

- Distinguish schema validation, schema compatibility, and contract testing.
- Identify components of a Kafka event contract beyond the payload schema.
- Explain subjects, schema versions, schema IDs, and compatibility modes.
- Choose `BACKWARD`, `FORWARD`, `FULL`, or transitive modes appropriately.
- Integrate compatibility checks into CI via the Schema Registry API.
- Test producers, consumers, and old/new schema versions.
- Handle breaking changes with versioning and controlled rollouts.

## 1. Why Is Contract Testing Needed?

Suppose a producer emits an order event:

```json
{
  "orderId": "ORD-1001",
  "amount": 125000,
  "currency": "VND"
}
```

Current consumers read these three fields to record the order. A producer change might:

- Change `amount` from number to string.
- Rename `orderId` to `id`.
- Remove `currency`.
- Add a required `source` field without a default.
- Change the Kafka key from `orderId` to `customerId`.
- Alter the schema version header or change event meaning without changing the schema.

Some changes cause consumer deserialization failures. Others deserialize cleanly yet corrupt business logic. For instance, changing the key can route events for the same order to different partitions, breaking per-entity ordering.

CI must verify multiple layers:

| Verification Layer | Question |
|---|---|
| Syntax/schema validation | Is the schema valid per Avro, Protobuf, or JSON Schema? |
| Compatibility | Is the new schema compatible with published schemas per policy? |
| Producer contract | Does the producer emit the right key, value, headers, and event semantics? |
| Consumer contract | Can the consumer read all schema versions it must support? |
| Integration contract | Do producer, broker, Schema Registry, and consumer work together in a realistic environment? |
| Semantic contract | Do fields preserve units, meanings, nullability, ordering, and business rules? |

Schema compatibility does not replace contract testing. A schema can be structurally compatible while changing field meaning, such as `amount` shifting from VND to thousands of VND while staying an integer.

## 2. Components of a Kafka Data Contract

An event contract should specify at least the following components:

| Component | What to Agree Upon |
|---|---|
| Event identity | Event name/type, event ID, and contract version |
| Key | Data type, serialization method, key selection rule, and partitioning semantics |
| Value | Schema, fields, types, required/optional, defaults, and semantic meaning |
| Headers | Content type, schema metadata, correlation ID, trace context, tenant, or routing metadata |
| Timestamp | `CreateTime`/`LogAppendTime` and business timestamp inside payload |
| Partitioning | Key-to-partition strategy and per-entity ordering requirements |
| Delivery semantics | At-least-once, idempotency, transactions, or duplicate possibility |
| Evolution policy | Rules for adding, removing, changing fields, and old schema support duration |
| Ownership | Owning team, change approvers, and consumer notification channels |

Example contract for an order event:

```yaml
event:
  name: commerce.order-created
  topic: commerce.orders.events.v1
  owner: commerce-platform
  key:
    type: string
    meaning: orderId
    ordering: per-order
  value:
    schemaType: AVRO
    subject: commerce.orders.events.v1-value
    compatibility: BACKWARD_TRANSITIVE
  headers:
    required:
      - eventId
      - correlationId
      - traceparent
  semantics:
    delivery: at-least-once
    consumerMustBeIdempotent: true
    timestampMeaning: event occurrence time in UTC
```

This is an illustrative contract description managed in a repository; it is not a mandatory Kafka configuration format. Teams can store this metadata in a catalog or event API documentation.

### 2.1. Keys Are an Important Part of the Contract

Kafka ordering is guaranteed only within a single partition. If events for the same entity must be processed in order, producers usually use a stable entity ID as the key.

For example:

- Previously, the key was `orderId`.
- After a change, the key becomes `customerId`.
- Events for the same order may now route to different partitions than before.

The value schema may remain completely compatible, yet per-order ordering is no longer guaranteed. Therefore, contract tests must check key bytes or key semantics, not just value deserialization.

Changing partition counts can also alter the default partitioner's key-to-partition mapping. If ordering across an entity's lifecycle is a business requirement, evaluate partition expansion impacts before deploying.

## 3. Schema Registry and Managing Schema Versions

Kafka brokers store record bytes and do not understand Avro, Protobuf, or JSON Schema natively. Schema Registry is a separate service commonly used with serializers/deserializers to manage schemas and check compatibility. You can use Confluent Schema Registry or an API-compatible registry such as Apicurio; API and policy details depend on the product.

Key concepts:

| Concept | Meaning |
|---|---|
| Schema | Definition of structure and data types |
| Subject | Namespace the Registry uses to manage related schema versions |
| Schema version | Version number within a subject, typically incremented upon registering a new schema |
| Schema ID | Schema identifier in the Registry; serializers can write this ID into the wire format |
| Compatibility mode | Rule comparing new schemas against registered schemas |

A schema ID is not a schema version. Identical schemas may be deduplicated by the Registry and return the same schema ID, whereas subject versions track per-subject revision history. Never use schema ID as a business event version.

### 3.1. Subject Naming Strategies

With Confluent serializers, the subject naming strategy decides under which subject a schema is registered:

| Strategy | Typical Subject | Compatibility Scope |
|---|---|---|
| TopicNameStrategy | `<topic>-key` or `<topic>-value` | All records using the topic's key/value schema share the corresponding subject |
| RecordNameStrategy | Fully qualified record/message name | Topics using the same record name can share a subject |
| TopicRecordNameStrategy | `<topic>-<recordName>` | Schemas are separated by topic and record name |

For example, topic `commerce.orders.events.v1` using `TopicNameStrategy` has value subject `commerce.orders.events.v1-value`. Key schemas are managed separately under `commerce.orders.events.v1-key`.

The subject strategy directly governs compatibility scope. If multiple record types share a single subject, the policy applies across that subject's entire schema history. Pick a strategy before publishing events and keep it consistent across producers, consumers, and CI.

### 3.2. Schema Registry Is Not the Broker

Producers typically fetch a schema ID or register a schema with the Registry, then send record bytes to the Kafka broker. Consumers read bytes from the broker and use schema metadata to fetch the required schema from the Registry.

Therefore, pipelines must verify separately:

- Kafka broker is reachable with ACLs for produce/consume.
- Schema Registry is reachable with ACLs for schema registration/reading.
- Serializers/deserializers use the right subject strategy.
- Schema compatibility policies are configured on the right subjects.
- Consumers can retrieve needed schemas during deserialization.

Brokers may still accept bytes if a producer does not use a schema-aware serializer. That is not evidence that the event contract was validated.

## 4. Compatibility Modes

Compatibility describes whether a reader using one schema version can read data produced by a writer using another schema version. Common interpretations:

| Mode | Compatibility Direction | Meaning When Evolving from V1 to V2 |
|---|---|---|
| BACKWARD | New reader reads old data | Consumers using V2 can read records written under V1 |
| FORWARD | Old reader reads new data | Consumers using V1 can read records written under V2 |
| FULL | Both directions | Consumer V2 reads V1 data and consumer V1 reads V2 data |
| NONE | No compatibility check | Registry does not block schemas based on compatibility rules |

Transitive modes compare the new schema against multiple older versions in the subject rather than only the most recent version:

- `BACKWARD_TRANSITIVE`
- `FORWARD_TRANSITIVE`
- `FULL_TRANSITIVE`

For instance, `BACKWARD` typically checks the new schema against the previous schema version; `BACKWARD_TRANSITIVE` checks against the entire version history in the subject. Confirm your active Registry's exact semantics before setting policies.

### 4.1. Choosing a Mode by Rollout Pattern

- `BACKWARD` fits when new consumers deploy first, then new producers emit the new schema; new consumers must read old data still within retention.
- `FORWARD` fits when new producers deploy first while old consumers must still read new data during transition.
- `FULL` fits when producers and consumers can upgrade in either order and require bidirectional compatibility.
- Transitive fits when consumers may re-read data across multiple older schema versions, not just the immediately preceding version.
- `NONE` should only be used with an explicit migration plan and all consumers tested; it bypasses compatibility protection.

Do not pick a mode merely because its name sounds "safer". Modes must reflect deployment order, retention, replay windows, and still-supported consumers.

### 4.2. Mode Selection Example

Suppose a topic retains data for 30 days and consumers can replay any record within that window:

- If V2 consumers must read V1, backward compatibility is needed.
- If V1 consumers still run while producers roll out V2, forward compatibility is needed.
- If both occur, pick `FULL` or execute a deliberate phased rollout.
- If new consumers must read data from V1, V2, and V3, consider `BACKWARD_TRANSITIVE` instead of checking only V3 against V2.

Compatibility alone does not guarantee consumers continue working. Consumers may have incompatible business validations, enum mappings, or dependencies even when schema resolution succeeds.

## 5. Schema Evolution: Avro, Protobuf, and JSON Schema

Specific compatibility rules depend on the schema format and Registry. Do not apply one generic field rule across all three formats.

### 5.1. Avro

Avro record schemas define a record name and field list. When adding a field to a new schema, consumers reading old data need a way to supply a value for the new field, usually via a default.

Schema V1:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.example.events",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amount", "type": "long"},
    {"name": "currency", "type": "string"}
  ]
}
```

Schema V2 adds `source` with a default:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.example.events",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amount", "type": "long"},
    {"name": "currency", "type": "string"},
    {"name": "source", "type": ["null", "string"], "default": null}
  ]
}
```

Consumer V2 can read V1 records and receive `source=null` via schema resolution. However, verify defaults and union ordering per Avro rules; the example places `null` first to match `default: null`.

Changes requiring careful verification:

- Adding a field without a default can prevent new readers from reading old records.
- Changing data types is compatible only for promotions supported by the format.
- Removing fields can impact old readers or replayed data.
- Renaming fields requires checking aliases and compatibility mode.
- Changing enum symbols can expose old consumers to unknown symbols.

Never conclude "adding a field is always backward-compatible" or "removing a field is always forward-compatible" without running a compatibility checker on the actual schema.

### 5.2. Protobuf

Protobuf uses field numbers in its wire format. Field numbers are part of the contract and must never be reused after removing a field.

Example:

```protobuf
message OrderCreated {
  string order_id = 1;
  int64 amount = 2;
  string currency = 3;
}
```

If removing `currency`, reserve its field number and name with `reserved`:

```protobuf
message OrderCreated {
  string order_id = 1;
  int64 amount = 2;
  reserved 3;
  reserved "currency";
}
```

Principles:

- Never reuse deleted field numbers.
- Use `reserved` for removed numbers/names.
- Never change field types arbitrarily; some wire-compatible changes still cause semantic or runtime errors.
- Check enum numeric values and unknown-enum behavior per language/runtime.
- Check how the Registry handles message indexes and references if schemas use nested/imported messages.

Protobuf wire compatibility does not equal business contract compatibility. For example, changing `amount`'s meaning while keeping `int64` is undetectable at the wire format layer.

### 5.3. JSON Schema

JSON Schema describes JSON payloads with keywords such as `type`, `properties`, `required`, `additionalProperties`, `enum`, and `$ref`.

Example schema:

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "properties": {
    "orderId": {"type": "string"},
    "amount": {"type": "integer", "minimum": 0},
    "currency": {"type": "string"}
  },
  "required": ["orderId", "amount", "currency"],
  "additionalProperties": false
}
```

Changes like adding properties, modifying `required`, changing `additionalProperties`, or relaxing/tightening `enum`/numeric constraints affect compatibility in different directions. Results also depend on the dialect and the Registry's compatibility implementation.

For example, if an old consumer schema sets `additionalProperties: false`, a new producer adding a property can cause old consumers to reject payloads even though existing fields are intact. Therefore, run compatibility checks using the actual Registry and exact JSON Schema dialect.

## 6. Compatibility Checks in CI

CI should validate schemas before merging/deploying. Typical pipeline:

```mermaid
flowchart TD
    A[Pull request] --> B[Lint schema and contract metadata]
    B --> C[Parse/validate Avro, Protobuf, or JSON Schema]
    C --> D[Resolve subject and compatibility policy]
    D --> E[Compatibility check with Registry]
    E -->|Incompatible| X[Fail CI and require migration]
    E -->|Compatible| F[Generate classes / compile]
    F --> G[Producer contract tests]
    G --> H[Consumer compatibility tests]
    H --> I[Integration test with Kafka + Registry]
    I --> J[Review and merge]
    J --> K[Release: register schema per workflow]
```

CI should fail fast at the schema validation/compatibility step so developers get feedback before running expensive integration tests.

### 6.1. Preparing Subject and Policy

Before running checks, the pipeline must know:

- Key/value schema subjects.
- Schema type: `AVRO`, `PROTOBUF`, or `JSON`.
- Effective compatibility mode at subject or global level.
- Active baseline version.
- Registry endpoint and credentials.

Never infer subjects from topic names alone if serializers use `RecordNameStrategy` or `TopicRecordNameStrategy`. Subjects in CI must match the subjects producers actually register at runtime.

### 6.2. Checking Compatibility via REST API

Confluent Schema Registry provides an endpoint to test a schema against a subject's current version. Example request for Avro:

File `compatibility-request.json`:

```json
{
  "schema": "{"type":"record","name":"OrderCreated","namespace":"com.example.events","fields":[{"name":"orderId","type":"string"},{"name":"amount","type":"long"},{"name":"currency","type":"string"},{"name":"source","type":["null","string"],"default":null}]}",
  "schemaType": "AVRO"
}
```

Call the API:

```bash
curl --fail --silent --show-error --netrc-file "$SR_NETRC_FILE" -H "Content-Type: application/vnd.schemaregistry.v1+json" --data-binary @compatibility-request.json "$SCHEMA_REGISTRY_URL/compatibility/subjects/commerce.orders.events.v1-value/versions/latest"
```

Compatible response:

```json
{"is_compatible": true}
```

If `is_compatible` is `false`, CI must fail and print compatibility messages so developers know which change was rejected. HTTP errors such as 401/403, timeouts, or 404 must not be interpreted as compatible; those are pipeline errors requiring separate handling.

Example shell gate:

```bash
set -euo pipefail

response="$(curl --fail --silent --show-error --netrc-file "$SR_NETRC_FILE" -H "Content-Type: application/vnd.schemaregistry.v1+json" --data-binary @compatibility-request.json "$SCHEMA_REGISTRY_URL/compatibility/subjects/$SUBJECT/versions/latest")"

printf '%s\n' "$response" | jq .
printf '%s' "$response" | jq -e '.is_compatible == true' >/dev/null
```

This script uses `jq` to check the boolean; the runner needs `curl` and `jq` installed. `SR_NETRC_FILE` points to a netrc file created by the CI secret manager with restricted permissions (e.g., mode 600) containing the Registry hostname, username, and password. Using netrc avoids passing credentials directly in process arguments. If a subject has no versions yet, `/versions/latest` may return an error; pipelines need an explicit bootstrap/baseline step rather than treating that error as a pass.

### 6.3. Checking the Compatibility Mode

You can inspect the effective mode per subject:

```bash
curl --fail --silent --show-error --netrc-file "$SR_NETRC_FILE" "$SCHEMA_REGISTRY_URL/config/commerce.orders.events.v1-value"
```

Example response:

```json
{"compatibilityLevel":"BACKWARD_TRANSITIVE"}
```

If a subject lacks a specific setting, the mode may be inherited from global config. CI must know the actual effective mode, not merely read a local file or assume a default.

### 6.4. Do Not Register Production Schemas from Every Pull Request

Compatibility checking and schema registration are two distinct steps:

- Pull request: validate and check compatibility without necessarily creating a new version in the production Registry.
- Merge/release: register approved schemas in the Registry via the release workflow.
- Deploy producer: use pre-registered/permitted schemas per policy.

If every PR registers schemas in production, the Registry accumulates experimental versions, complicates auditing, and clutters subject history. Use an ephemeral Registry for integration tests and reserve the production Registry for release steps.

## 7. Producer Contract Tests

Producer contract tests verify emitted events match commitments, not just that `send()` throws no exceptions.

Items to verify:

- Correct topic.
- Correct key format and entity identity.
- Value deserializes against the published schema.
- Required fields are present with right types.
- Optional fields/defaults behave properly.
- Required headers are sent.
- Event type/version and timestamps are accurate.
- Key-based partition mapping/ordering does not shift unexpectedly.
- Producer handles Registry unavailability or disallowed schemas properly.

### 7.1. Payload Verification Example

Suppose a producer builds an event:

```json
{
  "orderId": "ORD-1001",
  "amount": 125000,
  "currency": "VND",
  "source": null
}
```

A contract test can assert:

```java
assertThat(record.topic()).isEqualTo("commerce.orders.events.v1");
assertThat(record.key()).isEqualTo("ORD-1001");
assertThat(record.value().getOrderId()).isEqualTo("ORD-1001");
assertThat(record.value().getAmount()).isEqualTo(125000L);
assertThat(record.value().getCurrency()).isEqualTo("VND");
assertThat(record.headers().lastHeader("eventId")).isNotNull();
assertThat(record.headers().lastHeader("correlationId")).isNotNull();
```

This illustrates assertions; actual record types depend on generated Avro classes, Protobuf messages, or JSON models.

### 7.2. Testing Keys and Partitioning

If the contract requires all events for an order to share the same key:

```java
assertThat(record1.key()).isEqualTo(orderId);
assertThat(record2.key()).isEqualTo(orderId);
```

To verify actual partitions, run integration tests with the same topic metadata and partitioner the application uses. Checking only the key string is insufficient if serializers could produce different bytes across versions.

## 8. Consumer Contract Tests

Consumers must read every schema version within the compatibility/replay window the system commits to supporting.

A test suite should include representative fixtures:

| Fixture | Purpose |
|---|---|
| Schema V1 record | Current consumer reads old events |
| Schema V2 record | Consumer supports new schema |
| Record missing optional field | Default/null handling works |
| Record with unknown optional field | Consumer does not fail if contract allows |
| Unknown enum value | Consumer has a clear policy: reject, fallback, or DLT |
| Null/empty value | Distinguishes tombstones, null fields, and empty strings |
| Malformed payload | Error handler routes record to retry/DLT per policy |
| Missing or wrong key/headers | Contract validation detects violations |

### 8.1. Consumer Fixture Test

Example test logic:

```java
@ParameterizedTest
@MethodSource("supportedOrderEventFixtures")
void shouldConsumeSupportedSchemaVersions(byte[] payload) {
    OrderCreated event = deserialize(payload);

    assertThat(event.getOrderId()).isNotBlank();
    assertThat(event.getAmount()).isGreaterThanOrEqualTo(0);
    handle(event);
}
```

Fixtures should be saved with their schema version and provenance. Never generate a "V1" payload using a V2 serializer and call it an old-data test; that does not prove consumers can read bytes published before migration.

### 8.2. Testing with Schema Registry

With schema-aware serializers/deserializers, integration tests should run against appropriate Kafka and Registry instances:

- Kafka Testcontainers or an isolated test Kafka environment.
- Schema Registry compatible with the active serializer.
- Subject naming strategy matching production.
- Published schema fixtures for all supported versions.
- Consumer `isolation.level` and transaction config if contracts rely on transactions.

Mock Registries are helpful for unit tests but do not replace integration tests with a real/compatible Registry. Mocks may fail to replicate exact compatibility rules, references, authentication, or wire formats.

## 9. Consumer-Driven Contracts and Provider Verification

In multi-team systems, consumer-driven contracts can complement schema compatibility:

1. Consumers specify the fields, headers, and semantic behaviors they actually rely on.
2. Contracts are stored versioned and linked to consumer/application versions.
3. Producer/provider CI verifies emitted events satisfy all published consumer contracts.
4. Producer releases deploy only after all active consumer contracts pass verification.

Schema Registry checks schema compatibility across versions within a subject. Consumer-driven contracts check the actual needs of individual consumers. Both mechanisms complement each other:

| Mechanism | Scope |
|---|---|
| Schema compatibility | Schema structure per policy and subject history |
| Consumer contract | Specific fields/headers/semantics a given consumer depends on |
| Integration test | Real end-to-end behavior among producer, broker, registry, and consumer |

Never let consumer contracts turn into manually copied field lists with no owners. Each contract needs a consumer owner, version, support horizon, and verification pipeline.

## 10. Sample CI Pipeline

A pipeline can be divided into stages:

| Stage | Action | Pass Criterion |
|---|---|---|
| 1. Lint | Format, naming, documentation, required metadata | Zero lint errors |
| 2. Schema parse | Parse Avro/Protobuf/JSON Schema and resolve references | Valid schema |
| 3. Compatibility | Check subject against Registry baseline | `is_compatible=true` |
| 4. Code generation | Generate Java classes/client models | Build succeeds |
| 5. Unit/contract tests | Producer/consumer tests, version fixtures | Assertions pass |
| 6. Integration | Ephemeral Kafka + Registry, serialize/produce/consume | End-to-end contract passes |
| 7. Security | Scan schema metadata and configs for secrets | No exposed credentials/PII |
| 8. Release | Register approved schema and publish artifacts | Registry version recorded |

Conceptual workflow example:

```yaml
name: event-contract-ci

on:
  pull_request:
    paths:
      - "schemas/**"
      - "src/**"
      - "contracts/**"

jobs:
  contract:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Validate schema
        run: ./scripts/validate-schemas.sh

      - name: Create Registry credentials file
        env:
          SR_NETRC_CONTENT: ${{ secrets.SR_NETRC_CONTENT }}
        run: |
          umask 077
          printf '%s' "$SR_NETRC_CONTENT" > "$RUNNER_TEMP/schema-registry.netrc"

      - name: Check Registry compatibility
        env:
          SCHEMA_REGISTRY_URL: ${{ secrets.SCHEMA_REGISTRY_URL }}
          SUBJECT: commerce.orders.events.v1-value
          SR_NETRC_FILE: ${{ runner.temp }}/schema-registry.netrc
        run: ./scripts/check-schema-compatibility.sh

      - name: Remove Registry credentials file
        if: always()
        run: rm -f "$RUNNER_TEMP/schema-registry.netrc"

      - name: Generate code and compile
        run: ./gradlew compileJava

      - name: Run contract tests
        run: ./gradlew contractTest

      - name: Run integration tests
        run: ./gradlew integrationTest
```

The workflow above is a structural template. Secret `SR_NETRC_CONTENT` holds netrc content for the right Registry hostname; Gradle task names, schema paths, and actions must be adapted to the repository. Create the credentials file from the secret store right before the compatibility check, set read-only permissions (600), and delete it afterward; never expose Registry passwords in command lines, artifacts, or CI logs. Use a service account with least privilege.

### 10.1. Schema Baselines Must Be Reproducible

CI needs an explicit baseline:

- A specific Registry subject/version; or
- Released schema artifacts stored in source control/artifact repositories; or
- An ephemeral Registry bootstrapped with all required schema versions.

Never compare a new schema against a dev Registry that may be manually edited or have versions deleted. CI results must be reproducible so developers know the exact baseline schema.

### 10.2. Pull Requests vs. Releases Differ

In pull requests:

- Check schema syntax and compatibility.
- Run contract tests with fixtures.
- Do not automatically publish schemas to production subjects.

In releases:

- Confirm the commit/tag is approved.
- Register the schema in the Registry under the right subject.
- Record the returned schema ID/version in release metadata.
- Deploy producers/consumers in the chosen rollout order.

If schema registration succeeds yet application deployment fails, the schema version may remain in the Registry. Do not delete versions arbitrarily; another producer may already use the registered schema.

## 11. Breaking Changes and Rollout Strategies

When a change is incompatible, do not modify the old schema and hope every consumer upgrades simultaneously. Use expand-and-contract:

1. **Expand:** add new fields or create a new topic/schema version while keeping old fields/contracts.
2. **Deploy consumers:** update consumers to read both old and new data.
3. **Deploy producers:** begin emitting new fields or switch to the new contract.
4. **Observe:** monitor consumer errors, DLT, schema usage, and version adoption.
5. **Contract:** remove old fields/old topics only after all consumers have migrated and the replay window no longer needs old data.

Example renaming `customerId` to `accountId`:

- Phase 1: producers emit both fields; new consumers prefer `accountId` and fall back to `customerId`.
- Phase 2: deploy all new consumers.
- Phase 3: confirm no old consumers remain.
- Phase 4: producers stop emitting `customerId`.
- Phase 5: remove the old field from the schema when policies and replay windows permit.

If semantics, keys, or event meanings change drastically, creating a new topic/event type version is usually clearer than cramming everything into the old schema.

### 11.1. Version the Topic or Version the Schema?

| Option | When Suitable |
|---|---|
| Schema version in same topic | Compatible change, consumers can read multiple versions, event semantics remain stable |
| New topic version | Breaking change in semantics, key, ordering, partitioning, or consumer populations needing separate migration |
| Event type/version in envelope | One topic carries multiple event types and consumers dispatch by type/version; requires suitable schema strategy |

Do not bump topic versions for every field addition; that proliferates unnecessary topics. Conversely, do not retain a single topic if semantics and routing changed so much that consumers cannot handle them together safely.

## 12. Checking Contracts Beyond Schemas

A schema compatibility gate only verifies structure per Registry rules. Add semantic tests:

| Rule | Test Example |
|---|---|
| Units | `amount` is always VND minor units or decimals per published contract |
| Required headers | `eventId` and `correlationId` must exist |
| Timestamps | `occurredAt` uses UTC and is not replaced with publish time |
| Key stability | Same entity must produce consistent key bytes |
| Ordering | Entity version/sequence does not decrease |
| Idempotency | Re-sending the same `eventId` creates no duplicate side effects |
| Null semantics | Null, absent, and empty string are distinguished per contract |
| Enum evolution | Consumers clearly fallback/reject upon encountering new enum symbols |
| Event meaning | `OrderCancelled` is not reused for a different status |
| Privacy | Payloads contain no secrets or unauthorized PII |

This is where consumer-driven contracts and domain tests catch changes that Schema Registry cannot understand.

## 13. Troubleshooting CI Contract Checks

| Symptom | Common Cause | Resolution |
|---|---|---|
| Compatibility check returns false | Incompatible field/type/required/enum change | Read compatibility messages; add default, use expand-and-contract, or version topic |
| CI returns 401/403 | Wrong credentials or service account lacks permission | Check secret store, Registry endpoint, and ACLs; never bypass auth errors |
| Subject not found | Wrong subject naming strategy or missing baseline | Verify topic/key/value subject and bootstrap released schemas |
| Schema parse passes yet compatibility fails | Valid syntax yet incompatible reader/writer resolution | Run checker under the exact format and mode |
| Producer tests pass yet old consumers fail | Only tested producer with new schema, missing old fixtures | Add consumer compatibility matrix and previously released wire-format data |
| Consumer deserialization passes yet business tests fail | Schema compatible yet semantic meaning changed | Add semantic contracts and domain assertions |
| Dev Registry passes, production fails | Different modes/subjects/version baselines | Check effective compatibility config and release baseline |
| CI creates many experimental schema versions | PRs register directly into production Registry | Separate compatibility checks from release registration |
| Key/ordering changes missed by schema gate | Key or partition semantics are not inside value schema | Add key contract and partitioning integration tests |
| Reference schema fails to resolve | Missing imported schemas/references in CI | Bootstrap all dependencies and pinned versions |

## 14. Runbook When a New Schema Is Incompatible

When CI blocks a change:

1. Identify the subject, schema type, current version, and effective compatibility mode.
2. Read compatibility errors to pinpoint the failing field or rule.
3. Identify which producers/consumers still use old schema versions.
4. Check retention and replay windows; how far back might consumers replay old data?
5. If possible, adjust the schema compatibly: add defaults, retain old fields, or relax validation.
6. If a breaking change is unavoidable, design dual-read/dual-write or a new topic version.
7. Add fixtures for old schema versions and test rollout order.
8. Re-run CI against a Registry baseline matching the release environment.
9. Document the migration plan, owner, deprecation date, and removal conditions for the old contract.

Never switch compatibility mode to `NONE` just to turn a pipeline green. If an incompatible migration is required, have an approved consumer and replay plan and log a time-bound exception.

## 15. Hands-On Labs and Self-Check

### Lab A — Checking Avro Compatibility in CI

1. Create subject `commerce.orders.events.v1-value` and register schema V1.
2. Configure `BACKWARD_TRANSITIVE`.
3. Create schema V2 adding `source` with default `null`.
4. Call the compatibility endpoint in preview mode and verify the result.
5. Try adding a field without a default; observe the checker rejecting it per Avro resolution.
6. Try changing `amount` from `long` to `string`; read the incompatibility reason.
7. Register the approved schema only during the release step.

### Lab B — Producer/Consumer Contract Tests

1. Create record fixtures for schema V1 and V2.
2. Write producer tests verifying topic, key, value, and headers.
3. Write consumer tests reading both V1 and V2 fixtures.
4. Add fixtures for unknown enums, missing optional fields, and malformed payloads.
5. Run integration tests against isolated Kafka and Schema Registry.
6. Verify DLT/error handlers receive undeserializable records properly.

### Lab C — Breaking Change Migration

1. Intentionally rename `customerId` to `accountId` incompatibly.
2. Observe CI failing the compatibility gate.
3. Design an expanded schema containing both fields with appropriate defaults/fallbacks.
4. Update consumers to read both fields.
5. Run the compatibility matrix with old/new fixtures.
6. Write a rollout plan and criteria for removing the old field.

### Self-Check Questions

1. How does schema validation differ from schema compatibility?
2. Why isn't schema compatibility enough to protect event semantics?
3. How does a schema ID differ from a schema version?
4. How does the subject naming strategy affect compatibility scope?
5. How does `BACKWARD` differ from `BACKWARD_TRANSITIVE`?
6. Why does adding an Avro field usually require a default for new consumers to read old data?
7. Why must Protobuf never reuse deleted field numbers?
8. How can `additionalProperties: false` cause old consumers to reject new payloads?
9. Why should CI run compatibility checks before code generation and integration tests?
10. Why shouldn't every PR register schemas into the production Registry?
11. Why must contract tests verify keys and headers in addition to value schemas?
12. When should you create a new topic version instead of only bumping the schema version?

## Conclusion

Contract testing turns commitments between producers and consumers into automated CI checks. Schema Registry manages subjects, schema versions, and compatibility policies; CI verifies new schemas prior to release. Producer/consumer contract tests further validate keys, headers, payloads, semantic meaning, ordering, and behavior with prior versions. When changes are incompatible, use expand-and-contract or a new topic version, deploy consumers before retiring old contracts, and register production schemas only during approved releases.

## References

- [Apache Kafka 4.1 — Design and message format](https://kafka.apache.org/41/design/design/)
- [Confluent Schema Registry — Schema evolution and compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html)
- [Confluent Schema Registry — REST API](https://docs.confluent.io/platform/current/schema-registry/develop/api.html)
- [Confluent serializers — Subject name strategy](https://docs.confluent.io/platform/current/schema-registry/fundamentals/serdes-develop/index.html#subject-name-strategy)
- [Apache Avro — Schema resolution](https://avro.apache.org/docs/1.12.0/specification/#schema-resolution)
- [Protocol Buffers — Updating a message type](https://protobuf.dev/programming-guides/proto3/#updating)
- [JSON Schema — Understanding JSON Schema](https://json-schema.org/understanding-json-schema/)
