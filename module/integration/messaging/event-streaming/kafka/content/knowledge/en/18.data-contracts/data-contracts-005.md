# Backward, Forward, Full Compatibility, and Transitive Checks

Kafka stores records as bytes; brokers do not understand the Avro, Protobuf, or JSON Schema structures inside payloads. When multiple producer and consumer versions operate concurrently, the system needs rules to determine whether a new schema can work with older schemas. Schema Registry typically provides mechanisms to store schema versions and check compatibility before allowing a new schema to be registered.

The three common compatibility directions are **BACKWARD**, **FORWARD**, and **FULL**. The **TRANSITIVE** keyword indicates that checks are performed against all previous versions of the subject rather than only the latest version.

Understanding reader/writer directions and check scopes helps roll out new schemas safely, especially when consumers must replay historical data or when multiple application versions run simultaneously during a rollout.

## 1. Why Is Schema Compatibility Needed?

Suppose producer version 1 writes an event to the `orders` topic with this structure:

~~~json
{
  "orderId": "order-123",
  "amount": 1250000
}
~~~

Later, producer version 2 adds a `currency` field:

~~~json
{
  "orderId": "order-123",
  "amount": 1250000,
  "currency": "VND"
}
~~~

Can old consumers read the new event? Can new consumers read the old event? The answer depends on the schema format and compatibility policy.

Without controlled schema evolution, a seemingly minor change can cause consumers to fail deserialization, silently drop data, or misinterpret field meanings. This is especially dangerous when producers and consumers deploy independently.

Schema compatibility helps detect certain incompatible structural changes early before the new schema is used to write data.

## 2. Reader Schema and Writer Schema

To understand compatibility modes, distinguish two roles:

- **Writer schema:** the schema a producer uses to serialize records.
- **Reader schema:** the schema a consumer uses to deserialize records.

When a consumer reads historical data, the writer schema may be older than the reader schema. When an old consumer reads new data, the writer schema is newer than the reader schema.

~~~mermaid
flowchart LR
    P1["Producer v1<br/>Writer schema v1"] --> K["Kafka topic<br/>serialized records"]
    P2["Producer v2<br/>Writer schema v2"] --> K
    K --> C1["Consumer v1<br/>Reader schema v1"]
    K --> C2["Consumer v2<br/>Reader schema v2"]
    R["Schema Registry"] <--> P1
    R <--> P2
    R <--> C1
    R <--> C2
~~~

With Schema Registry-integrated serializers, records usually carry a schema ID so consumers can look up the corresponding writer schema. The reader schema may be selected by the consumer or framework. Compatibility is evaluated by the ability to resolve between the writer schema and reader schema according to the format's rules.

Mnemonic:

- Backward: new reader can read old data.
- Forward: old reader can read new data.
- Full: both directions can read.

## 3. BACKWARD Compatibility

**BACKWARD** requires that the new schema can read data written with the most recent prior schema version.

In reader/writer terms:

- Writer: old schema.
- Reader: new schema.

For example, a producer wrote records using schema v1. The consumer is upgraded to schema v2. If schema v2 can read the old records, the change is backward-compatible.

### 3.1. Avro Example: Adding a Field with a Default

Schema v1:

~~~json
{
  "type": "record",
  "name": "Order",
  "namespace": "com.example",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amount", "type": "double"}
  ]
}
~~~

Schema v2 adds `currency` and declares a default:

~~~json
{
  "type": "record",
  "name": "Order",
  "namespace": "com.example",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amount", "type": "double"},
    {"name": "currency", "type": "string", "default": "VND"}
  ]
}
~~~

A consumer using schema v2 can read old records without `currency`; the Avro reader supplies the default value `VND`. Therefore, this is a backward-compatible change under Avro rules.

If a required field is added without a default, new consumers may fail to read old records because the old writer schema does not provide that field.

### 3.2. When Is BACKWARD Needed?

Backward fits when you want to deploy new consumers before new producers:

1. Deploy new consumers capable of reading old data.
2. Verify new consumers run stably.
3. Deploy new producers to begin emitting the new schema.
4. New consumers continue reading both old and new records.

This sequence is common in non-simultaneous rollouts.

## 4. FORWARD Compatibility

**FORWARD** requires that the previous schema version can read data written with the new schema.

In reader/writer terms:

- Writer: new schema.
- Reader: old schema.

This is useful when producers are upgraded first while some old consumers are still running.

### 4.1. Avro Example: Adding a Field

In the example adding `currency` in schema v2, old consumers using schema v1 can ignore the new field they do not recognize. Thus, adding a field is typically forward-compatible in Avro.

However, not every field addition is compatible in both directions. If schema v2 adds a field without a default, schema v2 cannot read v1 records even though v1 consumers can still read v2 records.

### 4.2. When Is FORWARD Needed?

Forward fits when you want to deploy new producers before new consumers:

1. Verify old consumers can read records formatted with the new schema.
2. Deploy new producers.
3. Old and new consumers can run together during the transition period.
4. Deploy new consumers later per plan.

Forward does not guarantee new consumers can read old data. If new consumers need to replay history, check backward compatibility as well.

## 5. FULL Compatibility

**FULL** requires both directions:

- New schema can read old data (backward).
- Old schema can read new data (forward).

`FULL` is the intersection of `BACKWARD` and `FORWARD` for the checked versions.

For example, adding `currency` with a default in schema v2 is typically compatible in both directions under Avro rules:

- Reader v2 reads v1 record: uses the default for `currency`.
- Reader v1 reads v2 record: ignores the unknown `currency` field.

Therefore, the change supports both consumer-first and producer-first rollouts.

`FULL` is often suitable when multiple producer and consumer versions can operate concurrently, or deployment order cannot be strictly controlled. In return, it restricts more types of schema changes compared to `BACKWARD` or `FORWARD` alone.

## 6. Comparing BACKWARD, FORWARD, and FULL

| Mode | Check Direction | Supported Scenario | Typical Rollout |
|---|---|---|---|
| BACKWARD | New schema reads data from old schema | New consumers read historical records | Consumers first, producers later |
| FORWARD | Old schema reads data from new schema | Old consumers read new records | Producers first, consumers later |
| FULL | Both directions | New consumers read old data and old consumers read new data | Can deploy either side in more flexible orders |

Some typical Avro change examples:

| Change from v1 to v2 | BACKWARD | FORWARD | FULL |
|---|---|---|---|
| Add field with default | Yes | Yes | Yes |
| Add field without default | No | Yes | No |
| Remove field without default in v1 | Possibly yes | No | No |
| Change `int` to `long` | Yes, via Avro promotion | No | No |
| Rename field without matching alias | Usually no | Usually no | No |

The results in this table are examples following Avro resolution rules. When removing a field, forward results also depend on whether the old reader schema had a default for that field. Protobuf and JSON Schema have their own rules; do not apply the Avro table mechanically to every format.

## 7. What Does TRANSITIVE Mean?

Modes without the `TRANSITIVE` suffix typically check the new schema against the **most recent previous version** in the same subject.

For example, a subject has the history:

~~~text
v1 -> v2 -> v3
~~~

When registering v3:

- `BACKWARD` checks v3 against v2.
- `FORWARD` checks v2 reading data written by v3.
- `FULL` checks both directions between v2 and v3.

If v3 is compatible with v2 but incompatible with v1, a non-transitive mode may still accept v3.

`TRANSITIVE` modes check the new schema against **all previous versions** in the subject:

- `BACKWARD_TRANSITIVE`: new schema can read data from every old schema.
- `FORWARD_TRANSITIVE`: every old schema can read data formatted with the new schema.
- `FULL_TRANSITIVE`: both directions are guaranteed across all old versions.

### 7.1. Example of Why Transitive Checks Matter

Suppose:

- v1 has field `legacyCode`.
- v2 removes field `legacyCode`.
- v3 changes additional fields.

If v2 could read v1, yet v3 can no longer read v1 records, a `BACKWARD` check against v2 alone might still succeed. Yet a v3 consumer replaying historical records from v1 will fail.

`BACKWARD_TRANSITIVE` checks v3 against both v1 and v2, catching this issue before registration.

~~~mermaid
flowchart TD
    V1["Schema v1"] --> V2["Schema v2"]
    V2 --> V3["Schema v3"]
    V3 --> L["Non-transitive:<br/>only checks v2"]
    V3 --> T["Transitive:<br/>checks v1 and v2"]
    L --> P["May miss<br/>incompatibility with v1"]
    T --> Q["Detects issues<br/>with older history"]
~~~

### 7.2. The Six Compatibility Modes Including Transitive Variants

| Mode | Checks |
|---|---|
| BACKWARD | New reader against the most recent prior writer schema |
| BACKWARD_TRANSITIVE | New reader against every prior writer schema |
| FORWARD | Most recent prior reader schema against new writer |
| FORWARD_TRANSITIVE | Every prior reader schema against new writer |
| FULL | Backward and forward against the most recent prior version |
| FULL_TRANSITIVE | Backward and forward against all prior versions |

`TRANSITIVE` is not a fourth direction. It expands the range of versions checked for `BACKWARD`, `FORWARD`, or `FULL`.

## 8. Choosing Non-Transitive vs. Transitive

Choose a policy based on data lifespan and whether consumers may need to replay history.

| Operational Condition | Recommendation |
|---|---|
| Consumers only read data created by the latest schema version | Non-transitive may suffice |
| Consumers may replay the entire retention window | Prefer transitive checks in the reader direction that must be supported |
| Multiple consumer versions coexist | `FULL` or policy matching rollout order |
| New producers must deploy before old consumers | Require `FORWARD` across the relevant version span |
| New consumers must read all old history | Require `BACKWARD_TRANSITIVE` |
| Both old producers and new consumers must work across all historical data | Consider `FULL_TRANSITIVE` |

Transitive modes are stricter and can reject changes allowed by non-transitive modes. This is intentional if the system needs long-term replay or still has old active consumers.

`FULL_TRANSITIVE` is not always best. Overly strict policies can make schema evolution difficult. Clearly identify which consumers read old data, which producers emit old schemas, and the topic's retention/replay horizon.

## 9. Compatibility Is Applied Per Subject

Schema Registry typically manages schemas by subject. With Confluent Schema Registry, the naming strategy determines which subject is used to store versions and check compatibility.

Common strategies:

| Strategy | Subject Naming | Meaning |
|---|---|---|
| TopicNameStrategy | orders-key or orders-value | Each topic has separate subjects for key and value; common default |
| RecordNameStrategy | Fully qualified record/type name | Topics can share a subject by record name |
| TopicRecordNameStrategy | Combination of topic and record name | Same record name on different topics has separate subjects |

For example, topic `orders` has two subjects:

- `orders-key`
- `orders-value`

Compatibility for key and value can be configured separately. A value schema change does not necessarily affect the key subject.

### 9.1. Subject-Level and Global Policies

Schema Registry can have a registry-wide default compatibility setting and per-subject overrides. When investigating a subject, inspect the effective configuration of that specific subject rather than looking only at the global default.

A schema ID can be reused when the same schema is registered across multiple subjects, but subject versions and compatibility policies remain distinct concepts. Do not confuse a schema ID with a subject's version number.

## 10. Compatibility Depends on Schema Format

Schema Registry supports multiple formats; each format has its own compatibility rules.

### 10.1. Avro

Avro uses writer/reader schema resolution. Key rules:

- Adding a field to the reader schema usually requires a default to read old data lacking that field.
- Readers can ignore fields present in the writer but absent from the reader.
- Avro supports certain type promotions, such as `int` to `long`.
- Aliases can assist with certain renames.
- Enums and unions have their own resolution rules.

For example, adding a field with a default is a common way to achieve backward compatibility.

### 10.2. Protobuf

Protobuf uses field numbers in its wire format. Key principles:

- Never reuse deleted field numbers.
- When removing a field, mark its field number and name as `reserved`.
- Avoid changing field numbers.
- Avoid switching to an incompatible wire type.
- Adding a new field with a new field number is usually safer than reusing an old field.

Example:

~~~protobuf
message Order {
  string order_id = 1;
  double amount = 2;

  reserved 3;
  reserved "legacy_code";

  string currency = 4;
}
~~~

### 10.3. JSON Schema

JSON Schema compatibility depends on keywords and how validators apply schemas, such as:

- `required`
- `properties`
- `additionalProperties`
- `type`
- `enum`
- `oneOf` and `anyOf`

For example, adding an optional property is generally less risky than adding a new property to the `required` list. However, `additionalProperties: false` can cause field additions to impact old consumers/validators. Verify with the actual Schema Registry and validator version.

Do not infer compatibility merely from JSON still parsing. Syntactically valid JSON is not guaranteed to be schema-compatible or preserve business semantics.

## 11. Configuring Compatibility in Schema Registry

You can set a policy for a subject via REST API:

~~~bash
curl -X PUT \
  -H "Content-Type: application/vnd.schemaregistry.v1+json" \
  --data '{"compatibility":"BACKWARD_TRANSITIVE"}' \
  http://localhost:8081/config/orders-value
~~~

Read a subject's configuration:

~~~bash
curl -X GET \
  http://localhost:8081/config/orders-value
~~~

Read the registry-wide default configuration:

~~~bash
curl -X GET \
  http://localhost:8081/config
~~~

Endpoints and content types may vary by product/version; consult the documentation for your deployed Schema Registry.

Do not set an overly permissive policy globally if subjects have different requirements. You can set a safe global default and intentionally override per subject.

## 12. Checking Compatibility Before Registering a New Schema

Schema Registry provides an API to check a candidate schema's compatibility with a subject. Example endpoint checking against the latest version:

~~~bash
curl -X POST \
  -H "Content-Type: application/vnd.schemaregistry.v1+json" \
  --data @candidate-schema.json \
  http://localhost:8081/compatibility/subjects/orders-value/versions/latest
~~~

The request file can hold the candidate schema in the API format, for example with Avro:

~~~json
{
  "schemaType": "AVRO",
  "schema": "{\"type\":\"record\",\"name\":\"Order\",\"namespace\":\"com.example\",\"fields\":[{\"name\":\"orderId\",\"type\":\"string\"},{\"name\":\"amount\",\"type\":\"double\"},{\"name\":\"currency\",\"type\":\"string\",\"default\":\"VND\"}]}"
}
~~~

The result typically includes an `is_compatible` field and error details if incompatible. Checking against `latest` alone does not automatically substitute for transitive checks when verifying the entire history; configure a transitive policy or use the corresponding endpoint/option for your Registry version to check across the required scope.

CI/CD workflows should:

1. Pull the candidate schema from source control.
2. Identify the exact subject per the naming strategy.
3. Read the effective compatibility policy.
4. Call the compatibility check API.
5. Block merges/releases if the schema is incompatible under the policy.
6. Register the schema only after checks succeed.
7. Run contract tests with data fixtures from previous versions.

Checking schemas before deploying producers catches bugs early, though testing actual serializers/deserializers and applications remains necessary.

## 13. Producer and Consumer Rollout Workflows

The compatibility policy dictates the safe rollout order.

### 13.1. When Using BACKWARD

Because new consumers can read old data:

1. Deploy new consumers.
2. Verify new consumers read existing data.
3. Deploy new producers emitting the new schema.
4. Monitor deserialization errors and lag.

This is the consumer-first strategy.

### 13.2. When Using FORWARD

Because old consumers can read new data:

1. Verify old consumers can read records formatted under the new schema.
2. Deploy new producers.
3. Monitor old consumers during the transition period.
4. Deploy new consumers afterward.

This is the producer-first strategy.

### 13.3. When Using FULL

New consumers read old data and old consumers read new data. Rollouts are more flexible, though business logic and actually running versions must still be tested.

### 13.4. When History Replay Is Needed

If new consumers may replay records across multiple schema versions, evaluate `BACKWARD_TRANSITIVE`. If old consumers need to read new data from new producers across multiple generations, evaluate `FORWARD_TRANSITIVE`.

`FULL_TRANSITIVE` fits when both directions are required across the entire history, though it restricts breaking changes more tightly.

## 14. Compatibility Does Not Guarantee Business Semantics

A schema can be structurally compatible while altering field meanings.

For example:

- `amount` was previously VND and is now written in USD while still using `double`.
- `status="PAID"` is reinterpreted as "payment requested" instead of "payment succeeded".
- Timestamps were milliseconds and switch to seconds while still using `long`.
- `customerId` keeps type `string` yet changes namespace or identifier rules.

Schema compatibility checks may not detect these semantic changes. Use contract tests, event documentation, semantic versioning, or new event types/versions when meanings change incompatibly.

Do not treat a passing compatibility check as sole proof that a release is safe. It checks readability under schema rules, not full application behavior.

## 15. When a Breaking Change Is Necessary

If a change cannot preserve backward/forward compatibility, use a controlled migration plan:

- Create a new event type or subject for the new contract.
- Optionally create a new topic version if contract boundaries need clear separation.
- Deploy new consumers reading both old and new data, or run two pipelines in parallel.
- If needed, use an adapter/upcaster to transform old schemas into the new internal model.
- Switch producers to the new contract after consumers are ready.
- Monitor and decommission the old stream once the retention/replay horizon has passed and old consumers are retired.

Do not rewrite written history to make a new schema "look compatible". Historical events must be read using the writer schema that was used when they were created.

## 16. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| New schema rejected | Incompatible under the subject's policy | Check Registry error and inspect reader/writer direction |
| CI passes yet consumer history replay fails | Only checked `latest` when transitive was needed | Use `BACKWARD_TRANSITIVE` or test every historical schema |
| New producer works yet old consumer fails | Selected `BACKWARD` but rolled out producer-first | Check `FORWARD` or change rollout order |
| New consumer cannot read old records | Only checked `FORWARD` | Check `BACKWARD` and historical writer schemas |
| Subject has a different policy than global | Subject-level override | Read configuration of the specific subject |
| Key schema changed yet value schema unchanged | Checking the wrong subject | Check the corresponding key subject and value subject |
| JSON parses yet deserialization/schema validation fails | JSON syntax does not equal schema-compatible | Inspect JSON Schema and validator |
| Protobuf incompatible after deleting field | Field number reused or wire type changed | Reserve number and name of deleted field |
| Schema compatible yet business logic wrong | Field meaning changed without structural change | Contract tests and event/semantic versioning |

## 17. Checklist for Choosing a Compatibility Policy

- [ ] Identified writer schema and reader schema in each direction.
- [ ] Distinguished `BACKWARD`, `FORWARD`, and `FULL`.
- [ ] Determined whether checks target `latest` or all prior versions.
- [ ] Transitive policy aligns with retention and replay horizon.
- [ ] Verified the right subject per the naming strategy.
- [ ] Checked subject-level overrides and global defaults.
- [ ] Avro changes have appropriate defaults/aliases/type promotions.
- [ ] Protobuf does not reuse field numbers and reserves deleted fields.
- [ ] JSON Schema tested against actual `required`/`properties`/`additionalProperties`.
- [ ] CI calls the compatibility API before registering or publishing new schemas.
- [ ] Tested consumers with fixtures from older schema versions.
- [ ] Producer/consumer rollout order aligns with compatibility direction.
- [ ] Verified semantic contract, not just schema structure.
- [ ] Breaking changes have dedicated migration and replay plans.

`BACKWARD`, `FORWARD`, and `FULL` describe the reader/writer directions supported across schema versions. `TRANSITIVE` extends the check from the most recent version to the entire subject history. Choosing the right policy depends on rollout order, active consumer versions, and how long data must remain replayable. Schema Registry helps block many unsafe structural changes, while contract tests and business semantics reviews remain essential to keep producers, consumers, and historical data working properly together.
