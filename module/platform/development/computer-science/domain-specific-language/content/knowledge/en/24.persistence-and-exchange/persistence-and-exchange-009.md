# Data Compatibility

In systems using a DSL (*Domain-Specific Language*), data is commonly stored in databases, files, or object stores, or exchanged between services via APIs, message queues, and event streams. Data structures change over time as products add properties, change types, split modules, or update business rules. **Data compatibility** is the ability of different versions of programs, schemas, and data formats to continue reading, writing, exchanging, or interpreting data accurately according to a defined contract.

For example, the first version of a DSL defines:

```text
model Customer {
    id: String
    name: String
}
```

Later, the system needs to add an email:

```text
model Customer {
    id: String
    name: String
    email: String?
}
```

Adding `email` can be compatible with old data if the new reader accepts missing fields and handles them clearly. However, changing `id` from `String` to `Integer`, or changing the meaning of `name` while keeping the same field name, can prevent old data from being read properly.

Data compatibility is not just whether a parser can read a file. It also involves field meanings, units of measure, nullability, defaults, event ordering, validation rules, how schemas are upgraded, and the ability of multiple application versions to run simultaneously during deployment.

## 1. Data, schemas, and contracts

To understand compatibility, distinguish actual data, the schema describing data, and the contract between components.

### 1.1. Data

Data consists of stored or transmitted values. Example:

```json
{
  "id": "C-1024",
  "name": "An"
}
```

Data can reside in databases, JSON files, messages, event logs, or caches.

### 1.2. Schemas

A schema describes data structure and constraints, such as field names, types, requiredness, value bounds, and cross-field relationships.

DSL example:

```text
model Customer {
    id: String
    name: String
    age: Integer?
}
```

Schemas can be used to validate data, generate code, create tables, define API contracts, or generate serializers/deserializers.

### 1.3. Data contracts

A *data contract* describes what the producer commits to provide and what the consumer is allowed to assume. A contract can include:

- Field names and types.
- Required vs. optional fields.
- Default values and how absent values are interpreted.
- Units of measure, timezone, encoding, and formatting.
- Null, enum, and unrecognized value rules.
- Ordering, uniqueness, and identifier stability rules.
- Business meaning of each field.
- Versioning policy and support durations.

Two schemas can share identical types yet still be contract-incompatible if data meaning changes. For instance, an `amount: Decimal` field keeps the same type after a system switches units from USD to VND without updating names or metadata. Consumers will read values yet misinterpret them.

## 2. Compatibility in persistence and exchange

Data compatibility arises across many different boundaries.

| Boundary | Compatibility question |
|---|---|
| Application and database | Can the new application version read/write the current database schema? |
| Producer and consumer | Does the consumer understand messages sent by a new producer version? |
| File and program | Can the new program version read files saved by an old version? |
| Event log | Can a new consumer replay historical events? |
| API and client | Do old clients keep working when the server updates response schemas? |
| Cache | Is old cached data still valid under new schemas and semantics? |
| Backup and restore | Can backups be restored by the current software version? |

A change may be compatible at one boundary yet incompatible at another. For example, adding an optional field can be compatible in JSON yet require a database migration if the new column is declared `NOT NULL` without a default.

## 3. Backward, forward, and full compatibility

Three terms are commonly used to describe cross-version data reading: backward compatibility, forward compatibility, and full compatibility. Clarify whether the perspective is reader or writer, as some literature uses different conventions.

Suppose we have an old schema `V1` and a new schema `V2`.

### 3.1. Backward compatibility

Under common schema evolution conventions, **backward compatible** means a new reader can read data written under an old schema.

```text
Old writer (V1) ---> Data V1 ---> New reader (V2)
```

For example, `V2` adds an optional `email` field, whereas `V1` data lacks it. The `V2` reader accepts the missing field and treats it as absent or applies an appropriate default.

### 3.2. Forward compatibility

**Forward compatible** means an old reader can read data written under a new schema, usually by ignoring or safely handling unknown parts.

```text
New writer (V2) ---> Data V2 ---> Old reader (V1)
```

For example, writer `V2` adds an `email` field, and reader `V1` is designed to ignore unknown fields. Reader `V1` can still read `id` and `name`.

Not every format automatically supports this behavior. A strict parser may reject unknown fields; a protocol with unknown-field preservation can keep that field across read-write cycles.

### 3.3. Full compatibility

**Full compatibility** usually means both directions are supported:

- New readers can read old data.
- Old readers can read new data.

This is a useful goal when producers and consumers upgrade independently or during rolling deployments.

### 3.4. Compatibility is more than successful parsing

A reader can parse data without errors yet still misinterpret it. For instance, `V2` changes `duration` from seconds to milliseconds while keeping an integer type. Reader `V1` parses the number, yet behaves off by a factor of 1,000.

Therefore, assess both structural readability and preservation of data meaning.

## 4. Schema compatibility and data compatibility

These two concepts are related yet distinct:

- **Schema compatibility:** can the new schema be used with old readers/writers or old schemas under a specific policy?
- **Data compatibility:** can actual records or messages be interpreted accurately under the new version?

A schema can be structurally compatible while old data violates new rules. For instance, schema `V1` allows `age` from 0 to 150; schema `V2` restricts it to 18 to 120. The field type remains integer, yet some old records are no longer valid.

Conversely, a schema can change form while data remains convertible via explicit migration. For example, renaming `fullName` to `displayName` can be handled via migration or compatible mapping.

## 5. Common schema changes

Each kind of change impacts readers, writers, databases, and consumers differently.

### 5.1. Adding an optional field

Old schema:

```text
model Customer {
    id: String
    name: String
}
```

New schema:

```text
model Customer {
    id: String
    name: String
    email: String?
}
```

This is generally an easy-to-keep-compatible change if:

- New readers accept old data missing `email`.
- Old readers can ignore the new field if reading `V2` data.
- Writers do not require all old consumers to understand the new field.
- Database migrations create the new column appropriately.

### 5.2. Adding a required field

If adding:

```text
email: String
```

new readers may reject old records lacking `email`. Old writers also do not know to supply this field.

What may be needed:

- A meaningful default value.
- A migration backfilling old data.
- A transition period allowing the field to be absent.
- Switching to required only after all records are updated.

Do not set an artificial default merely to pass a migration if that value distorts business meaning.

### 5.3. Removing a field

Removing a field can leave new readers unable to see old data. Old readers may still expect that field when reading data written by new writers.

A safe workflow typically includes:

1. Mark the field deprecated.
2. Stop new consumers from using the field.
3. Confirm producers stop writing the field or keep dual-writing during transition.
4. Deploy compatible readers.
5. Physically remove only after old consumers have upgraded and needed data has migrated.

### 5.4. Renaming a field

Renaming `name` to `displayName` is usually not a simple rename for persisted data. Old readers look for `name`, new readers look for `displayName`.

Strategies can include:

- Keeping a read alias for the old name.
- Temporarily reading both names with clear precedence.
- Writing both names during transition.
- Running a migration to copy data and then retiring the old field.
- Mapping at the serialization layer to decouple internal names from wire format names.

If both fields appear together with differing values, a rule determining which value is authoritative is required.

### 5.5. Changing a field type

Changing types can be risky. Example:

```text
quantity: Integer
```

to:

```text
quantity: Decimal
```

Some readers can convert safely, yet old consumers may assume integer values. Changing from `String` to `Integer` can also fail on non-numeric data.

Before changing types, assess:

- The existing value set.
- Conversion and rounding rules.
- Overflow and value domain bounds.
- Behavior on invalid data.
- Cross-version readability.

### 5.6. Changing nullability

Changing an optional field to required can invalidate old data. Changing required to optional can affect consumers assuming a value always exists.

Null, absent, and default must be distinguished. A field omitted in JSON is not necessarily equivalent to a field present with `null`.

### 5.7. Adding an enum value

Schema `V1`:

```text
enum Status {
    PENDING
    PAID
}
```

Schema `V2` adds `REFUNDED`. Old readers may not recognize the new value. If a reader uses exhaustive switching and rejects unknown enums, new data will break old consumers.

A compatible protocol should define unknown-enum handling, such as an `UNKNOWN` value, preserving the raw value, or emitting diagnostics while retaining data.

### 5.8. Changing nested structures

Moving:

```text
customerName: String
```

to:

```text
customer {
    name: String
}
```

is a major structural change. Read/write adapters, data migrations, or a new schema version may be required. Simply editing the field in the DSL does not automatically transform stored records.

## 6. Schema change evaluation table

The table below is a general guide. Actual outcomes depend on the serialization format, strict vs. permissive readers, and schema registry policies.

| Change | New reader reads old data | Old reader reads new data | Notes |
|---|---|---|---|
| Add optional field | Usually yes | Usually yes if ignoring unknown fields | Needs absent/default rules |
| Add required field | Usually no if data missing | Possibly if reader ignores new field | Needs default or backfill |
| Remove field | Possibly if reader does not need field | Usually no if old consumer requires field | Needs deprecation and transition |
| Rename field | Not automatic | Not automatic | Usually equivalent to remove + add |
| Change type | Depends on convertibility | Depends on ability to read new type | Check data and semantics |
| Required to optional | Usually yes | Potentially unsafe for consumers assuming presence | Consumers must handle absent/null |
| Add enum value | Possibly | May fail if reader is strict | Needs unknown-value handling |
| Change unit of measure | Parses yet may misinterpret | Parses yet may misinterpret | Needs metadata or version/migration |
| Change timezone convention | Parses yet may shift time | Similar | Needs explicit UTC/offset convention |

## 7. Null, absent, and default

These three states are often confused yet carry distinct meanings.

Suppose the schema is:

```text
nickname: String?
```

In JSON, one might encounter:

```json
{}
```

```json
{ "nickname": null }
```

```json
{ "nickname": "An" }
```

They can mean:

- **Absent:** producer did not supply the field.
- **Null:** producer supplied the field to indicate no value.
- **Value:** producer supplied a concrete value.

If the schema has a default, the reader may apply the default when absent, yet not apply it on explicit `null`. This rule must be defined clearly.

### 7.1. Reader defaults and writer defaults

Defaults can be applied at two points:

- **Reader default:** when reading data missing a field, the reader fills in the value.
- **Writer default:** the writer explicitly writes the default value into the data.

These two approaches yield different stored outputs. Reader defaults help read old data without immediate migration; writer defaults make fields explicit in new data.

### 7.2. Defaults must be semantically stable

If a default changes from `currency = USD` to `currency = EUR`, old data omitting `currency` may be interpreted differently depending on reader version. This is a semantic change even though the schema structure did not change.

When defaults carry critical meaning, consider materializing values into the data or storing the schema version so readers know which default applies.

## 8. Compatibility across interchange formats

Each serialization format has its own rules for schema evolution and unknown fields.

### 8.1. JSON

JSON has objects, arrays, strings, numbers, Booleans, and null. JSON does not inherently enforce a schema, so applications often use JSON Schema, OpenAPI, or DSL models to validate.

A permissive reader can ignore unknown fields:

```json
{
  "id": "C-1024",
  "name": "An",
  "email": "an@example.com"
}
```

An old reader using only `id` and `name` continues working if it ignores `email`. However, a strict validator forbidding undeclared properties can reject the new payload.

JSON does not dictate whether changing types or field meanings is compatible. Schemas and applications govern that.

### 8.2. Protocol Buffers

Protocol Buffers uses field numbers to identify fields on the wire. When evolving schemas, used field numbers must never be reused for another field. Removed fields should be marked `reserved` per Protobuf rules to prevent misinterpreting old data.

Illustrative example:

```protobuf
message Customer {
  string id = 1;
  string name = 2;
  string email = 3;
}
```

When removing field `3`, keep that number and name reserved under proper Protobuf syntax. Changing field numbers can cause severe wire-data misinterpretation.

### 8.3. Avro

Avro supports schema resolution between writer and reader schemas. Readers can apply defaults to handle new or absent fields under specific rules. Compatibility depends on the writer/reader schema pair and change type.

### 8.4. XML

XML can be validated using XSD or an equivalent schema. Changes to namespaces, element names, attributes, cardinality, or types can impact consumers. Whether consumers ignore unknown elements depends on parsers and policies.

### 8.5. CSV

CSV typically lacks rich type metadata. Changes to column order, header names, delimiters, encoding, or null representations can break consumers.

If using CSV for long-term exchange, provide explicit headers, specify encoding, quoting, newlines, and accompany with schema versions or metadata.

### 8.6. Database schemas

Databases can enforce constraints such as `NOT NULL`, unique, foreign keys, and check constraints. A migration adding a required column can fail on a populated table without a suitable default/backfill.

Database schemas must also remain compatible with coexisting application versions during rollouts.

## 9. Schema versioning

Versioning informs producers and consumers which contract the data follows.

Strategies include:

- Version in message or file metadata.
- Version in topic or endpoint name.
- Schema ID stored alongside payloads.
- Package/module version in dependency declarations.
- Version in database migration history.

JSON example:

```json
{
  "schemaVersion": 2,
  "id": "C-1024",
  "name": "An",
  "email": "an@example.com"
}
```

### 9.1. Explicit versioning

Explicit versioning lets readers select the right adapter or decoding rules. However, handling unknown versions and retention policies for old versions must be defined.

### 9.2. Schema registries

A schema registry is a service or repository storing schemas with versions and IDs. Producers register schemas, messages carry schema IDs, and consumers fetch matching schemas to decode or verify compatibility.

Registries centralize schema management, yet do not automatically guarantee correct semantics. Policies checking changes before publishing new schemas are needed.

### 9.3. Schema version vs. application version

Schema versions and application versions do not necessarily increment together. A new application may keep using the current schema; a new schema may be consumed by multiple applications.

Do not assume `appVersion = schemaVersion` if the two lifecycles evolve independently.

## 10. Compatibility policies in schema registries

Registries or schema management tools can enforce policies:

- **Backward:** the new schema can be used by new readers to read old-schema data.
- **Forward:** old readers can read new-schema data.
- **Full:** supports both directions.
- **Transitive:** checks compatibility across multiple prior versions, not just the immediately preceding one.
- **None:** no automated compatibility checks applied.

Exact naming and enforcement depend on the registry. Read the exact definition of the tool in use.

### 10.1. Non-transitive and transitive

Suppose we have `V1`, `V2`, and `V3`. `V3` may be compatible with `V2` yet incompatible with `V1`. If `V1` messages still exist in the event log, checking `V3` against `V2` alone is insufficient.

Transitive compatibility checks changes against multiple historical versions per the chosen policy.

### 10.2. Choosing a policy

A system processing long-lived stored events may need a stricter policy than an internal API upgraded simultaneously. Policies must align with data lifespan and consumer upgradeability.

## 11. Data migration strategies

When schema changes prevent reading old data directly, migration is needed to transform data into the new form.

Migration is a controlled program or operation transforming persisted data from an old schema to a new schema.

Field rename example:

```text
fullName -> displayName
```

A migration can:

1. Add the `display_name` column.
2. Copy values from `full_name` to `display_name`.
3. Update the application to read the new field.
4. Update the application to write the new field.
5. Verify data transferred completely.
6. Deprecate and later drop the old column.

### 11.1. One-step migration

A one-step migration can work when a system is small, downtime is acceptable, and data does not need compatibility with older application versions.

Workflow:

```text
Stop application
    -> backup
    -> migrate schema and data
    -> deploy new application
    -> verify
    -> resume traffic
```

### 11.2. Expand-and-contract

For systems requiring continuous uptime, expand-and-contract reduces risk when multiple application versions coexist.

**Expand:** extend the schema so both old and new versions operate, e.g., adding a new column while retaining the old one.

**Migrate:** backfill old data into the new column, potentially dual-writing during transition.

**Switch:** switch readers and writers to the new field once data is ready.

**Contract:** delete the old field only after no consumers rely on it.

### 11.3. Backfill

Backfill is the process of updating existing records to satisfy a new schema or semantics. Backfills can run in batches to avoid table locks or overloading the system.

Include checkpoints, resumability after errors, and counters of processed records.

### 11.4. Dual read and dual write

During transition, applications can read both old and new fields, or write both.

Dual read needs precedence rules when both fields exist. Dual write must handle cases where one write succeeds and the other fails.

Do not maintain dual write longer than necessary because it multiplies possible states and complicates consistency.

## 12. Rolling out multiple producer and consumer versions

In distributed systems, producers and consumers may deploy at different times. Temporarily, multiple versions run side by side.

Example:

```text
Producer V1 ----+
                +----> Message topic ----> Consumer V1
Producer V2 ----+                      \-> Consumer V2
```

If producer `V2` starts writing new fields before all consumers upgrade, old consumers must handle new payloads or producers must wait until consumers are compatible.

### 12.1. Consumer-first rollout

A common strategy when adding fields:

1. Deploy new consumers capable of reading both old and new data.
2. Wait until old consumers are replaced.
3. Deploy new producers writing the new field.
4. After stabilization, retire old-field support if needed.

### 12.2. Producer-first rollout

Producer-first is only safe if existing consumers are already designed to ignore or handle new data. Otherwise, new messages can break old consumers.

### 12.3. Rolling deployment

In rolling deployments, old and new instances serve requests concurrently. Schemas and APIs must remain compatible throughout the entire window, not just after rollout finishes.

### 12.4. Replaying historical data

New consumers may have to read messages written years earlier. Compatibility must account for historical data, not just messages generated today.

## 13. Compatibility in APIs and events

APIs and events are data exchange contracts between components.

### 13.1. Adding fields to responses

Adding response fields is usually compatible with clients that ignore unknown fields. However, clients generated from strict schemas or validators forbidding additional properties may reject new responses.

### 13.2. Adding fields to requests

Adding optional fields to requests is usually easier to keep compatible than required fields. If a new server requires a new field that old clients do not send, requests may fail.

### 13.3. Removing fields

Removing fields from responses can break old clients assuming those fields always exist. Removing fields from requests can prevent old servers or gateways from recognizing payloads.

### 13.4. Immutable events

Events typically represent facts that happened in the past. Altering old event meanings can break replay and auditing. A useful principle is keeping published event semantics intact, adding new events or versioned schemas when major changes are needed.

### 13.5. Commands and events

Commands typically request an action; events describe what happened. Compatibility rules can differ: commands need the server to understand incoming fields, whereas events require all historical consumers to interpret emitted payloads.

## 14. Semantic compatibility

Structural compatibility does not guarantee semantic compatibility. Some changes are dangerous precisely because payloads still parse.

### 14.1. Units of measure

A field:

```text
distance: Decimal
```

may originally store meters and then switch to kilometers. The type is unchanged yet values require conversion or explicit unit metadata.

### 14.2. Currency

`amount: Decimal` is insufficient without knowing currency. Changing interpretation from USD to VND corrupts monetary figures even when schemas remain valid. Represent amounts alongside currencies or use unit-bearing domain types.

### 14.3. Time

Timestamps must specify timezone, precision, and handling of offsetless times. Switching from local time to UTC without converting data shifts points in time.

### 14.4. String encoding and normalization

Changing encoding, Unicode normalization, or case-sensitivity rules can impact keys, searches, and data comparisons.

### 14.5. Enum meaning

Keeping an enum name while altering business meaning can cause old consumers to act incorrectly. If `CANCELLED` previously meant user cancellation and now includes system auto-cancellation, evaluate consumers relying on that classification.

### 14.6. Ordering and uniqueness

Consumers may assume a list is sorted or a field is unique. If the contract changes these assumptions without changing the schema, the system can still fail.

## 15. Field identifiers and field numbers

Some formats use field names, while others use numbers or stable tags.

### 15.1. Field names

JSON typically uses field names such as `customerId`. Renaming breaks old readers looking for the old name unless aliases or mappings exist.

### 15.2. Field numbers

Protocol Buffers uses field numbers to identify fields on the wire. Published field numbers must be treated as long-term identifiers.

### 15.3. Never reuse identifiers

If a field is removed, never reuse its old field number or identifier for a new meaning. Legacy data can still carry that identifier and be misread as the new field.

### 15.4. Stable identifiers in DSLs

A DSL can support declaring stable IDs:

```text
model Customer {
    @fieldId(1) id: String
    @fieldId(2) name: String
}
```

These IDs can be used when generating Protobuf, binary formats, or schema registries. Specify uniqueness scope, reservation rules, and rename handling.

## 16. Data migration and rollback

Data-altering migrations are usually harder to undo than code changes. Design rollback paths before executing.

### 16.1. Backup and restore

Before risky migrations, have recoverable backups with verified restore procedures. An untested backup is not a recovery guarantee.

### 16.2. One-way migrations

Some transformations lose information, such as merging two fields into one or rounding `Decimal` to `Integer`. Original data cannot be restored unless supplemental information is saved.

### 16.3. Roll-forward

If a migration cannot roll back safely, errors can be fixed via a forward migration. Knowing current schema and data state is required to craft an accurate fix step.

### 16.4. Idempotent migrations

An idempotent migration can be re-run without causing erroneous side effects or corrupting data. Not all migrations are naturally idempotent; design state checks, checkpoints, and execution guards.

### 16.5. Separating schema migration and data migration

Changing database structure and transforming millions of rows can run in two separate steps. Separating them helps manage locks, runtimes, and failure recovery.

## 17. Compatibility in DSLs and compilers

A DSL can embed compatibility information directly into schemas or metadata.

Example:

```text
schema Customer version 2 {
    id: String
    name: String
    email: String? @since(2)
}
```

Or deprecation declarations:

```text
model Customer {
    id: String

    @deprecated(since = "2", replacement = "displayName")
    name: String

    displayName: String?
}
```

Compilers can use metadata to:

- Emit warnings when new code references old fields.
- Generate serializers supporting both old and new names during transition.
- Generate migration scripts or migration descriptors.
- Check new schemas against supported versions.
- Generate schema change documentation.
- Build adapters between internal models and wire formats.

### 17.1. Schema evolution rules

A DSL can define evolution rules:

```text
compatibility {
    mode = BACKWARD
    unknownFields = PRESERVE
    removedFieldIds = RESERVE
}
```

This is illustrative syntax. The compiler or registry must define exact option meanings and validate new schemas before accepting them.

### 17.2. Adapters and mappings

If the internal schema changes while the wire format must remain stable, adapters can be used:

```text
wire.customer_name <-> model.displayName
```

Adapters decouple external names and structures from internal models. Verify bidirectional mappings if both reading and writing are supported.

### 17.3. Versioned serializers

Serializers can pick how to write per version:

```text
serialize(customer, targetVersion = 1)
serialize(customer, targetVersion = 2)
```

This helps serve legacy consumers during transition periods. However, maintaining more wire versions increases maintenance, testing, and support costs.

## 18. Safe schema change workflow

A schema change should be evaluated across its full lifecycle rather than merely editing the DSL model.

Reference workflow:

1. Define change goals and new semantics.
2. List affected producers, consumers, databases, files, and events.
3. Classify backward/forward/full compatibility per deployment scenario.
4. Inspect existing data and edge-case values.
5. Choose versioning, adapter, or migration strategies.
6. Deploy readers capable of handling both old and new forms if needed.
7. Expand schemas or storage compatibly.
8. Backfill or transform data in batches.
9. Switch producers to the new form.
10. Monitor read/write errors and old-field usage metrics.
11. Retire old fields once no consumers depend on them.
12. Update documentation and compatibility policies.

Exact sequencing depends on the system. For minor changes in a monolith, the process may be simpler; for event streams or distributed services, coexisting versions must be accounted for.

## 19. Testing data compatibility

Compatibility testing must confirm not only valid schemas, but also that real producers and consumers work properly.

### 19.1. Schema compatibility tests

Compare new schemas against published schemas to catch policy-forbidden changes. Check added/removed fields, types, defaults, enums, and field identifiers.

### 19.2. Golden data

Save sample payloads from earlier versions and verify current readers read them accurately.

Example:

```text
fixtures/
├── customer-v1.json
├── customer-v2.json
└── customer-v3.json
```

These fixtures catch cases where a new schema parses yet misinterprets historical data.

### 19.3. Cross-version tests

Test these pairings:

- Old writer with new reader.
- New writer with old reader.
- New writer with new reader.
- New reader with data from multiple older versions.

Not every pairing needs support, yet policy must state which pairings are guaranteed.

### 19.4. Round-trip tests

Reading and re-writing data can drop unknown fields, ordering, or metadata. Round-trip tests verify information needing preservation survives the deserialize/serialize cycle.

### 19.5. Migration tests

Test migrations on representative data including normal records, nulls, absents, boundary values, and malformed records. Check pre/post record counts and business invariants.

### 19.6. Contract tests

Producers and consumers can verify contracts independently. Producers confirm payloads conform to schema; consumers confirm they handle payloads permitted by the contract.

### 19.7. Semantic tests

Test units, timezones, currencies, enums, and data ordering. These are cases schema validators may not detect.

## 20. Observability during data evolution

During rollouts, monitor:

- Message distribution by schema version.
- Deserialization failure counts.
- Percentage of records missing new fields.
- Number of consumers still reading old fields.
- Backfill progress.
- Records rejected by validation.
- Processing latency and retry counts.
- Number of historical events still using old schemas.

Metrics help decide when to advance to the next stage or drop old fields.

### 20.1. Do not log sensitive data

Migration diagnostics and logs should record schema versions, protected record IDs, and error types. Do not log passwords, tokens, or full personal data unnecessarily.

### 20.2. Dead-letter queues

Messages that fail decoding or validation can be routed to a dead-letter queue for investigation. Record schema version, error, and message origin while protecting payloads per data policies.

## 21. Compatibility examples

### 21.1. Adding an optional field in JSON

`V1`:

```json
{
  "id": "C-1024",
  "name": "An"
}
```

`V2`:

```json
{
  "id": "C-1024",
  "name": "An",
  "email": "an@example.com"
}
```

Reader `V2` handles payload `V1` by treating `email` as absent. Reader `V1` handles payload `V2` if it ignores unknown fields. This is a case capable of full compatibility with permissive readers.

### 21.2. Renaming a field via transition phase

`V1` uses `name`, `V2` wants `displayName`. During transition, writers can emit both:

```json
{
  "name": "An",
  "displayName": "An"
}
```

New readers prefer `displayName` and fall back to `name`. After all consumers upgrade and data is backfilled, `name` can be retired.

If both fields carry different values, an explicit authoritative-field rule and metrics to detect skew are needed.

### 21.3. Changing time units

`V1`:

```json
{ "timeout": 30 }
```

Suppose `V1` interprets `timeout` in seconds. If `V2` wants milliseconds, do not keep the same name and change semantics silently. Rename to `timeoutMs`, add unit metadata or an explicit schema version, and convert the data.

### 21.4. Adding an enum value

`V1`:

```text
Status = PENDING | PAID
```

`V2`:

```text
Status = PENDING | PAID | REFUNDED
```

Old consumers need a strategy for `REFUNDED`: ignore safely if business rules allow, map to `UNKNOWN`, retain raw value, or reject with clear diagnostics. Which to pick depends on whether the consumer must distinguish the new state.

## 22. Common pitfalls

**Assuming successful parsing equals compatibility.** Data can parse yet have wrong units, timezones, or business meaning.

**Adding required fields without backfilling.** New readers can reject old data or database migrations can fail.

**Renaming fields as if merely refactoring code.** Old payloads and stored data still carry old names; aliases, adapters, or migrations are needed.

**Reusing removed field numbers or identifiers.** Historical data can be misread as the new field with wrong meaning.

**Not distinguishing absent, null, and default.** These three states can have distinct semantics and affect schema evolution.

**Checking only adjacent versions.** Event logs or archive files may hold data from much older versions.

**Deploying new producers before old consumers without checking forward compatibility.** Old consumers can reject new payloads.

**Deleting old fields too early.** An unupgraded consumer or historical replay job may still rely on that field.

**Changing units while keeping type and name unchanged.** Schema validators may miss interpretation bugs.

**Not testing migrations on representative real data.** Nulls, exceptions, or quirky legacy records can cause migrations to fail.

## 23. Key takeaways

- Data compatibility is the ability of schema versions, producers, consumers, and programs to continue reading, writing, and interpreting data per contract.
- Backward compatibility usually refers to new readers reading old data; forward compatibility refers to old readers reading new data; full compatibility supports both directions.
- Schema compatibility does not guarantee semantic compatibility; units of measure, timezones, currency, and enum meanings must also be preserved.
- Adding optional fields is usually easier to keep compatible than adding required fields; renaming and changing types require clear strategies.
- Absent, `null`, and default are distinct states if defined so by the contract.
- Each serialization format has its own evolution rules; respect field identifiers and unknown-field behavior.
- Schema versioning and schema registries help identify contracts, yet policies verifying changes are still needed.
- Migrations may require expand-and-contract, backfills, dual read/write, and rollback or roll-forward plans.
- Multiple versions of producers and consumers often coexist during rolling deployments.
- Testing must cover schema compatibility, golden data, cross-version, round-trip, migration, and semantic tests.
- DSLs/compilers can support deprecation metadata, schema versions, adapters, migration descriptors, and versioned serializers.

## 24. Self-check questions

1. How does data compatibility differ from schema compatibility?
2. How are backward, forward, and full compatibility understood from reader/writer perspectives?
3. Why is adding an optional field usually easier to keep compatible than adding a required field?
4. When renaming a field, what strategies allow old and new readers/writers to coexist?
5. Distinguish absent, `null`, and default. How should readers handle them?
6. Why can adding an enum value break old consumers even when message structure is unchanged?
7. Why must published field numbers in Protocol Buffers never be reused?
8. How do schema registries help manage compatibility? What semantic issues can registries not solve?
9. What phases make up expand-and-contract?
10. Why is consumer-first rollout usually safe when adding a new field?
11. Give an example of a schema change that does not break parsing yet causes data misinterpretation.
12. What bugs do golden data and round-trip tests help uncover?
13. When is transitive compatibility required instead of checking only adjacent versions?
14. Propose a compatibility plan for changing `fullName` to `displayName` in a system with multiple consumers and long-lived stored data.
