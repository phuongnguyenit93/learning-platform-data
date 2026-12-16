# Schema, Configuration, and Message Format Compatibility

## Objectives

A deployment may allow a service to start cleanly yet break communication between concurrently running versions. A new producer sends a field an old consumer does not understand; a new consumer requires a field missing from old messages; a newly added configuration default alters behavior; or a field type change causes deserialization failures. In rolling deployments, old and new versions typically coexist for a time, so compatibility must be verified across the entire communication path.

Schemas, configurations, and message formats together form the contract between components. A schema describes data structure and semantics; a message format defines how data is encoded and transmitted; configuration governs how each version interprets and processes that data. A seemingly small individual change can still break the contract if consumers, producers, deployments, or rollbacks are not updated in coordination.

This lesson belongs to the **Deployment and Maintenance** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It covers classifying backward/forward compatibility, evolving schemas safely, managing message versions and formats, verifying configuration across versions, deploying with expand-and-contract, and verifying rollback/replay. The goal is to prove components communicate correctly throughout rollout, failover, and recovery, even when multiple versions run temporarily.

## 1. Schema, Configuration, and Message Contracts

These three contract groups are related but have distinct scopes:

| Contract | Description | Example Change | Possible Failure |
|---|---|---|---|
| Schema | Data structure, types, constraints, and semantics | Add field, change type, change enum | Parse failure, data loss, semantic misinterpretation |
| Message format | Serialization, envelope, encoding, and transport metadata | JSON to Avro, change field number, change content type | Consumer fails to deserialize or reads wrong field |
| Configuration | Values controlling runtime behavior | Add timeout, change default, rename key | Service fails to start, behavior diverges across versions |

For example, a message has a **retry_after_ms** field:
- Schema defines whether the field is an integer, optional, or required.
- Message format specifies how the field is encoded and which schema version is referenced.
- Configuration may dictate whether the consumer honors the retry value or enforces another runtime limit.

If the schema permits the field and the consumer ignores it, that may be valid behavior. If config requires the field to be present while an old producer omits it, rollout can fail even though the serializer parses successfully.

### Compatibility Is a Property of Component Pairs

You cannot declare a schema "compatible" without specifying:
- Which producer generates the data.
- Which consumer reads the data.
- Which versions run concurrently.
- How long old messages may remain in queues.
- Whether data is archived and read back days or months later.
- Whether replay from archives or dead-letter queues occurs.
- Whether rollback brings back an old consumer.

Test the producer/consumer matrix and stored data rather than comparing only the new schema to the immediately preceding one.

## 2. Distinguishing Backward, Forward, and Full Compatibility

These terms are widely used in schema evolution, though naming conventions vary across registries and tools. In this lesson, definitions are consumer-oriented:

- **Backward compatibility:** a new consumer can read data produced under an old schema.
- **Forward compatibility:** an old consumer can read data produced under a new schema.
- **Full compatibility:** both directions are supported: new consumers read old data and old consumers read new data.
- **Transitive compatibility:** verifying compatibility across multiple prior versions within a configured span, not just the immediately previous version.

Example:

| Producer Writes | Consumer Reads | Question |
|---|---|---|
| Schema v1 | Consumer v2 | Can the new consumer read old messages? |
| Schema v2 | Consumer v1 | Can the old consumer tolerate new messages? |
| Schema v3 | Consumer v1 | Is it compatible across multiple changes? |
| Schema v1 in archive | Consumer v3 | Can long-term archived data be replayed? |

### Example: Adding a Field

Schema v1:

~~~json
{
  "order_id": "string",
  "amount": "number"
}
~~~

Schema v2 adds an optional field:

~~~json
{
  "order_id": "string",
  "amount": "number",
  "currency": "string"
}
~~~

If consumer v1 ignores unknown fields and the serializer supports unknown fields, it can read v2 messages. Consumer v2 can also read v1 messages if currency has a default or is handled as optional. However, if consumer v2 requires currency to always contain a valid value, old messages may parse fine yet fail validation or business logic.

Thus, parse compatibility is not enough. Verify semantic compatibility: consumers must understand the meaning properly and handle missing or cross-version data.

## 3. Distinguishing Parse Compatibility and Semantic Compatibility

A message can deserialize cleanly yet still carry the wrong meaning.

For example:
- Field amount stays a number but changes unit from VND to cents.
- Field status stays a string but adds a new status that old consumers default to PAID.
- Timestamp stays an integer but switches from seconds to milliseconds.
- Field customer_id gets reused for external account ID instead of internal ID.
- null is interpreted as "no change" in one version and "clear value" in another.

Verify two layers:

1. **Structural compatibility:** data can be parsed, validated, and mapped to the right fields.
2. **Semantic compatibility:** values are interpreted accurately, invariants hold, and business behavior remains compatible.

Schema registries or compilers check part of the structure. Contract tests and integration tests must verify semantics—especially for currency, timestamps, statuses, identities, measurement units, and null/default rules.

## 4. Typically Safe vs. Risky Schema Changes

There is no rule that "adding a field is always safe." Safety depends on serializers, consumer behavior, validation, and data lifetime.

| Change | Typical Risk Level | What to Verify |
|---|---|---|
| Add optional field | Low to medium | Old consumers ignore it; new consumers have defaults |
| Add required field | High | Old producers not sending the field will break new consumers |
| Remove field | High | Old consumers or replay still need the field |
| Rename field | High | Reader/writer mapping, aliases, and transition period |
| Change data type | High | Parsing, precision, range, and semantics |
| Add enum value | Medium to high | How old consumers handle unknown values |
| Change default | Medium to high | Whether messages missing the field change behavior |
| Relax limits | System-dependent | Whether consumers, storage, and downstream tolerate new values |
| Tighten validation | High | Whether historical data remains valid |
| Change meaning while keeping name | Very high | Parses cleanly yet causes business errors |

### Adding an Optional Field

A new field is generally safer when:
- Old producers do not send the field.
- New consumers have defaults or a missing-field branch.
- Old consumers ignore unknown fields.
- The schema format handles unknown fields as expected.
- No downstream logic assumes the field is always present.

### Removing or Renaming a Field

Typically use a deprecation phase:
1. Add the new field.
2. Producers write both old and new fields for a period.
3. Consumers read the new field, falling back to the old field.
4. Monitor usage of the old field.
5. Wait until all consumers and replay windows no longer need the old field.
6. Stop writing the old field.
7. Delete the field only after the defined compatibility period expires.

Do not rename by deleting the old field and adding the new field in a single release if old/new versions coexist or old messages remain.

## 5. Managing Enums and Unknown Values

Enums carry risk when a producer adds a new value while old consumers only know the old value set.

For example, consumer v1 knows:

~~~text
PENDING
APPROVED
REJECTED
~~~

Producer v2 adds:

~~~text
REQUIRES_REVIEW
~~~

Old consumers may:
- Reject the message during deserialization.
- Map the new value to UNKNOWN.
- Drop the event.
- Take an unsafe default branch.
- Crash the worker and trigger a retry loop.

### Rules for Handling Unknown Enums

- Provide an UNKNOWN/UNRECOGNIZED value if the format supports it.
- Never map an unknown status to a success status.
- Emit structured logs and metrics by event type/version.
- Quarantine or dead-letter if it cannot be processed safely.
- Preserve the raw value if needed for investigation/replay.
- Verify state transitions and invariants.
- Have a policy on whether to upgrade consumers or producers first.

With protobuf, enums should preserve published numeric values and never reuse removed numbers; unknown values must be handled per runtime and generated-code semantics. With JSON, consumers should handle unknown strings if the contract permits. Exact rules depend on the schema language and library in use.

## 6. Changing Data Types, Precision, and Units

Type changes can corrupt data or introduce precision errors even when parsing reports no errors.

For example:
- Integer to floating point can lose precision for large numbers.
- Seconds to milliseconds inflates time 1,000x.
- Decimal to binary floating point introduces currency rounding errors.
- String ID to integer strips leading zeros.
- Signed to unsigned makes negative values unrepresentable.
- A field's new range exceeds old consumer limits.

### Safe Conversion Approach

- Inventory ranges and actual stored data.
- Specify exact units and semantics.
- Add a new field with a clear name/unit when needed.
- Dual-write during transition.
- Dual-read with defined precedence.
- Run verifiable backfills on historical data.
- Compare old and new values using invariants.
- Remove the old field only after consumers and archives no longer need it.

For financial data, use decimal or integer types in the smallest unit with defined ranges; never silently change units without versioning the contract.

## 7. Null, Absent, and Default Are Not the Same

Three states can carry distinct meanings:
- **Absent:** field does not appear.
- **Null:** field appears with value null.
- **Default:** consumer or schema assigns a value when the field is absent.

For example, in a profile update API:
- Absent may mean keep the field unchanged.
- Null may mean clear the field.
- Empty string may mean set to empty string.
- Default may apply on record creation but not on update.

If a serializer or mapper conflates these states, consumers may accidentally delete data or overwrite values.

### Clarify Explicitly

- Do optional fields allow null?
- Is absent treated as unchanged or defaulted?
- Are defaults applied at the producer, schema, consumer, or database?
- Do defaults change across versions?
- When reading historical data, which default applies?
- On patch/update, does null mean clear or omitted?

Contract tests should include separate cases for absent, null, empty, and explicit default for every semantically critical field.

## 8. Schema Versioning and Message Envelopes

A message should carry enough metadata for consumers to know how to interpret its contents. This can use schema IDs, schema versions, or versioned content types.

Example envelope:

~~~json
{
  "message_id": "msg-91a",
  "event_id": "evt-72b",
  "event_type": "OrderUpdated",
  "schema_name": "order.updated",
  "schema_version": 4,
  "content_type": "application/json",
  "producer": "order-service",
  "occurred_at": "2026-12-10T04:20:00Z",
  "correlation_id": "journey-42",
  "payload": {
    "order_id": "order-1007",
    "status": "APPROVED"
  }
}
~~~

This is an illustrative example. Systems may use schema registry IDs, media type parameters, or binary headers instead of JSON fields.

### Versioning Policy

Choose and document:
- Whether versions belong to the message type, schema, or API.
- Whether versions increment on structural or semantic changes.
- Whether consumers select schemas by ID or content type.
- Whether multiple concurrent versions are supported.
- How long old versions remain supported.
- Where archives store schema descriptors.
- How replay tools select decoders by version.

Do not infer schema version solely from deployment build. A new build may still emit an old message schema; an old consumer build may support multiple schema versions.

## 9. Notes for Common Message Formats

### JSON

- Fields are typically identified by name.
- Consumers can ignore unknown fields, though not every library does so by default.
- Check required, nullable, default, and additionalProperties settings.
- Number types do not distinguish integer/decimal identically across runtimes.
- Enums are typically represented as strings and must handle unknown values.
- Key ordering should carry no meaning.

### Protocol Buffers

- Field numbers are part of the wire contract.
- Never reassign published field numbers to a different meaning.
- When removing fields, reserve numbers and names if the schema language supports it.
- Adding new fields is generally more compatible if old readers ignore unknown fields.
- Never reuse published enum numeric values.
- Check generated code and runtime version behavior.

### Avro

- Reader schemas and writer schemas can be used together to resolve fields.
- Reader schema defaults govern how fields absent in the writer schema are read.
- Field names, type promotions, and unions must be checked against resolution rules.
- Schema registry compatibility modes must match backward/forward/transitive requirements.

### CSV or Positional Formats

- Column order may be part of the contract.
- Inserting a column in the middle can shift consumer field reads.
- Headers, delimiters, quoting, encoding, and null representations must be specified.
- Consumers must handle added/missing columns per policy.
- Never infer schemas from column positions without an explicit header/version.

No single compatibility rule applies identically to every serializer. Run tests with the exact libraries, runtimes, and production-like configurations.

## 10. Managing Configuration as a Versioned Contract

Configuration can alter schema and message consumer behavior. A new config field can change timeouts, retries, batch sizes, validation modes, routing, or feature flags.

For example:

~~~yaml
consumer:
  max_batch_size: 100
  processing_timeout_ms: 3000
  retry:
    max_attempts: 5
    backoff_ms: 250
  unknown_enum_policy: quarantine
~~~

When the new version adds unknown_enum_policy, old versions may not recognize this key. If the parser rejects unknown keys, a rolling deployment may cause old processes to restart or fail to load the new config. If the parser ignores unknown keys, old behavior runs without enforcing the desired policy.

### What Config Schemas Should Describe

- Key name and type.
- Required/optional.
- Default value.
- Allowed range/enum.
- Unit and semantics.
- Scope: global, service, instance, tenant, or route.
- Secret/reference vs. plain value.
- Dynamically reloadable vs. requiring restart.
- Version introduced/deprecated/removed.
- Dependencies or constraints between keys.

### Validation

Check:
- Types and ranges.
- Enum values.
- Required keys.
- Cross-field constraints.
- Software version dependencies.
- That secret references exist without exposing secrets.
- Proper application of defaults.
- Unknown key handling per policy.
- Config source precedence.

Do not accept invalid configs and silently fall back to defaults if that alters critical semantics. For critical keys, failing fast with clear errors is usually safer than running with misconfiguration.

## 11. Defaults, Precedence, and Dynamic Configuration

A value can come from multiple sources:
- Built-in defaults.
- Config files.
- Environment variables.
- Command-line arguments.
- Secret/config services.
- Feature flags.
- Runtime overrides.

Define precedence order and how to observe the effective value. Two instances running the same version can behave differently if given different configs.

### Checking Defaults

When adding a new key:
- How do old consumers unfamiliar with the key behave?
- When the key is absent, do new consumers apply the right default?
- Are old config templates compatible with the new binary?
- Is the new config accepted by the old binary?
- Are defaults appropriate for production, staging, and test?
- Does the default change behavior compared to the previous version?

### Dynamic Reload

If configs reload without restart:
- Is the update atomic?
- Could one request read half old config and half new config?
- Is validation run before activation?
- If reload fails, does the process keep the old config or enter an error state?
- Is there a version/digest and timestamp for each activation?
- Can config rollback be executed quickly and verified?

A config snapshot must link to an instance and effective timestamp. Storing a desired file in a repository does not prove running processes applied that value.

## 12. Expand-and-Contract for Incompatible Changes

When removing, renaming, or changing field semantics, use multi-phase migrations to avoid requiring all producers and consumers to upgrade simultaneously.

A typical sequence:

~~~text
Phase 1: EXPAND
  - Add new field/format
  - Consumers accept both old and new
  - Producers retain old data

Phase 2: MIGRATE
  - Producers write new field (possibly dual-write)
  - Consumers prefer new field, fall back to old field
  - Monitor usage and mismatches

Phase 3: VERIFY
  - Backfill stored data
  - Confirm all consumers support the new field
  - Verify replay and rollback windows

Phase 4: CONTRACT
  - Stop writing old field
  - Wait for retention/replay windows to expire
  - Remove old field in a later release
~~~

### Example: Renaming customer_name to display_name

1. Add display_name while keeping customer_name.
2. New consumers read display_name, falling back to customer_name.
3. Producers write both fields with identical semantics.
4. Compare values and track consumer versions.
5. Backfill old records.
6. Stop writing customer_name once old consumers are no longer active.
7. Wait for archive and replay windows to close.
8. Drop the old field in a separate change.

If dual-writing two fields cannot guarantee consistency, pick one source of truth and rules for handling mismatches. Never leave two fields able to diverge without detection.

## 13. Rolling Deployment with Mixed Producer and Consumer Versions

During rolling deployments, instances do not switch versions simultaneously. Thus, these pairs may coexist:
- Old producer → old consumer.
- Old producer → new consumer.
- New producer → old consumer.
- New producer → new consumer.

Determine which pairs can coexist and for how long.

### Compatibility Matrix

| Producer | Consumer | Required Condition |
|---|---|---|
| P1 | C1 | Old baseline works |
| P1 | C2 | New consumer reads old messages |
| P2 | C1 | Old consumer tolerates new messages or producer has not enabled new field yet |
| P2 | C2 | Target version pair works |
| P2 | C1 after rollback | Rollback still reads messages emitted during rollout |
| P1 | C2 after failback | New consumer keeps reading old data still in queues |

Testing P2→C1 is frequently overlooked. A new producer deployment may emit messages old consumers cannot yet parse before all consumers upgrade.

### Typically Safe Deployment Order

For additive changes:
1. Deploy consumers able to read both old and new schemas.
2. Verify new consumers against old data.
3. Deploy producers supporting the new schema without emitting new fields yet if needed.
4. Enable emitting new fields via canary or feature flag.
5. Monitor parse errors, unknown fields, and business outcomes.
6. Remove legacy support only after rollback/replay windows expire.

Exact order depends on who produces and reads data. If old consumers cannot read the new format, producers must not emit the new format until all relevant consumers upgrade or isolated routing is used.

## 14. Rollback and Mixed-Version Recovery

Rolling back binaries does not automatically roll back data or emitted messages. New producers may have written schema v2 to queues; after rollback, consumer v1 returns and cannot read those messages.

Check:
- Can the rolled-back binary read existing messages?
- Does the rolled-back config contain keys the old binary does not understand?
- Are database migrations reversible?
- Have new fields already been written to durable storage?
- Was a feature flag enabled for part of traffic?
- Were v2 messages published or archived?
- Can old consumers safely handle unknown fields/values?
- Could rollback lose new fields or overwrite newer data?

### Rollback Compatibility Window

Preserve the ability to read both old and new data while rollback remains possible. If that cannot be maintained, plan a forward-fix or data conversion before rolling back. Never assume rollback is just redeploying an old image.

### Failback After DR

One region may run a new version while the failover region still runs an old version. On failback, messages and database state may carry new schemas. Verify consumers in the failback region are compatible before receiving traffic or replaying backlogs.

## 15. Out-of-Sync Database and Message Schema Migrations

Database schemas and event/message schemas are often deployed at different times. A service may write a new database schema while still emitting old events, or emit new events while downstream consumers have not upgraded.

### Database Migration Rules

- Use additive migrations first: add safe nullable/defaulted columns.
- Deploy code able to read both old and new schemas.
- Backfill in bounded, observable batches.
- Switch writes to new fields.
- Verify data and indexes.
- Drop old fields only after all binaries and jobs stop accessing them.
- Have backup/restore and rollback strategies.

### Transactional Consistency

If a transaction updates the database and writes an outbox event, keep both actions in the same transaction when architecture supports it. Publishers emit events according to the defined schema version. If a migration transforms data while publishers are running, specify which events come from old vs. new data and how consumers must handle them.

Never run destructive migrations before all related applications and jobs are compatible.

## 16. Contract Tests and Automated Compatibility Checks

Compatibility testing should run before deployment against real artifacts.

### Consumer-Driven Contract Tests

Consumers declare the fields, values, and semantics they require. Producers verify emitted messages satisfy that contract. Include:
- Required fields.
- Optional fields and defaults.
- Enum values.
- Null/absent behavior.
- Types/ranges/precision.
- Ordering and event identity.
- Version metadata.
- Error behavior on unknown values.

Contract tests need fixtures of old messages still within retention or archives. Generating fixtures only from current code fails to test historical data readability.

### CI Compatibility Checks

Pipelines can:
1. Fetch current and candidate schemas.
2. Run backward/forward/transitive compatibility checks per policy.
3. Compile or generate code for target runtimes.
4. Serialize using old/new producer versions.
5. Deserialize using old/new consumer versions.
6. Run semantic assertions and invariants.
7. Check old/new configs against corresponding binaries.
8. Produce reports and block release on violations.

### Minimum Test Matrix

| Producer Fixture | Consumer | Expectation |
|---|---|---|
| Old message | New consumer | Reads and processes accurately |
| New additive message | Old consumer | Ignores/preserves semantics per contract |
| New message with new enum | Old consumer | Safe unknown policy |
| Message missing optional field | New consumer | Proper default/fallback |
| Message with null | New consumer | Exact null semantics |
| Old message in archive | Current consumer | Replay succeeds |
| Old config | New binary | Proper defaults and migration |
| New config | Old binary | Clear rejection or ignore per policy |
| Mixed-version rollout | Mixed producers/consumers | No lost messages or corrupted data |

## 17. Testing Configuration and Feature Flags in Rollouts

Feature flags are often used to turn on new schemas or messages gradually. Flags add another compatibility dimension: the same binary can execute two different behaviors.

Verify:
- What the flag's default state is.
- Whether flags sync across instances.
- Whether flag changes are atomic.
- Whether producers and consumers share the same rollout cohort.
- Whether flag rollback is compatible with already emitted data.
- Whether config caches can go stale.
- Whether instances with the flag enabled can be identified.
- Whether flags are cleaned up after migration finishes.

Never enable a producer to emit a new schema if consumers in the receiving cohort do not support it yet. Use topic routing, queues, or versioned endpoints to isolate cohorts when needed.

### Versioned Config Validation

Configs should declare minimum/maximum application versions when a key only has meaning from a specific release onward. When deploying an old binary, the config service must know which keys to ignore and which must fail startup. Never let behavior depend on key parsing order or implicit defaults.

## 18. Testing Replay, Dead-Letter, and Long-Term Stored Data

Messages can outlive a deployment lifecycle. Replaying weeks or months later may run a new consumer against an old schema, or an old consumer against a new message.

Verify:
- Schema descriptors/versions are stored with messages or can be looked up.
- Registries retain schemas throughout the archive/replay retention period.
- Replay tools choose decoders by schema ID.
- Unknown enums and fields are handled safely.
- Dedup/idempotency still works on replay.
- Dead-letter payloads retain complete metadata.
- Payload migrations are repeatable and audited.
- Reprocessing creates no duplicate side effects.
- Replay configs are reproducible or versioned.

When fixing payloads in a DLQ, preserve the original payload, converted payload, reason, and tool version. Never overwrite original evidence.

## 19. Deployment and Compatibility Test Matrix

| Scenario | How to Test | Pass Criteria |
|---|---|---|
| Consumer-first rollout | New consumer reads old messages | Zero parse/semantic errors |
| Producer-first rollout | New producer sends to old consumer | Unknown fields/values handled properly or new format not yet enabled |
| Mixed version | Run multiple builds simultaneously | All pairs in rollout matrix are compatible |
| Config expansion | Add config key | Old/new binaries handle per policy |
| Config default change | Omit key to use default | Behavior detected and intentional |
| Schema rename | Phased dual-read/write | No dropped fields or data skew |
| Type migration | Write new field and backfill | Precision/range/invariants hold |
| Rollback | Redeploy old binary | Reads created data/messages |
| Failback | Old region resumes traffic | Consumers/configs/schemas compatible |
| Archive replay | Read historical messages | Decoder and semantics accurate |
| DLQ replay | Reprocess fixed failed payloads | Zero duplicate effects |
| Unknown enum | Consumer encounters new value | Quarantine/unknown policy works |
| Partial deployment | Some instances not upgraded | Producers do not send incompatible data to them |
| Config reload | Dynamic change under load | Atomic reload or fallback to old config |

## 20. Practical Example: Adding a Required Field to an Event

Suppose a producer wants to add fulfillment_region to OrderCreated events. New consumers use this field for processing routing. If the field is marked required immediately, old messages in queues or archives can cause new consumers to fail.

### Safe Approach

1. Add fulfillment_region as optional.
2. New consumers read the field if present; if missing, apply a well-defined fallback or quarantine if it cannot be inferred safely.
3. Deploy new consumers to all instances and test old fixtures.
4. Producers begin dual-writing or emitting the new field after consumers are ready.
5. Monitor the rate of messages missing the field and routing outcomes.
6. Backfill or drain remaining old messages.
7. Wait until queues, DLQs, and archives fall outside the old support window.
8. Only then consider making the field required in a new contract version.

### Pass Criteria

- New consumers read old messages without semantic errors.
- Old consumers do not receive new messages beyond their support capabilities.
- Every new event has a valid region after cutover.
- Old messages are handled under defined fallback/quarantine rules.
- Zero orders misrouted or lost.
- Rollback still reads emitted messages.
- Dashboards show schema version and message share by version.

## 21. Compatibility Observability and Evidence

Compatibility must be monitored at runtime, not just in CI.

### Metrics

- Message parse/deserialization failures.
- Schema version by producer and consumer.
- Unknown field/enum counts if instrumentation supports it.
- Validation failures by field.
- Config load/reload failures.
- Config version/digest by instance.
- Consumer lag and DLQ depth.
- Retry rate and replay count.
- Business invariant violations.
- Mixed-version replica count.
- Old field usage and migration progress.

Never use message IDs or transaction IDs as metric labels. Use logs/traces for detailed correlation and metrics by schema version, service, consumer, event type, or deployment cohort with bounded cardinality.

### Logs and Traces

Record:
- Message type and schema version.
- Producer/consumer build.
- Config version/digest.
- Correlation/event ID.
- Parse/validation outcome.
- Unknown value policy outcome.
- Retry/DLQ decision.
- Migration/dual-write mismatches.
- Deployment cohort and instance.

Never log sensitive payloads or secrets. Keep payload references/hashes when reconciliation is needed.

### Evidence per Run

- Experiment ID and Run ID.
- Before/after schemas and compatibility report.
- Config snapshot/digest.
- Producer/consumer builds and image digests.
- Old/new message fixtures.
- Contract/integration test results.
- Deployment timeline.
- Parse/validation/DLQ metrics.
- Rollback/replay outcomes.
- Business reconciliation.

## 22. Common Pitfalls

**Assuming adding a field is always backward-compatible.** New consumers may immediately enforce the field in validation. Check defaults, optionality, and semantics.

**Checking only schema compilation.** Successful parsing does not guarantee correct business meaning. Run semantic contract tests.

**Deploying new producers before consumers.** Old consumers may fail to read new messages. Check rollout matrices and deployment order.

**Dropping old fields as soon as new ones appear.** Old messages, old consumers, and replays may still need them. Use expand-and-contract.

**Changing meaning while keeping name/type.** Parsers do not catch semantic bugs. Version the contract or add a new field.

**Not handling unknown enums.** Consumers may crash or mis-map statuses. Enforce an UNKNOWN/quarantine policy.

**Treating null and absent identically.** May accidentally delete data or apply wrong defaults. Test each case separately.

**Recording only desired config.** Runtime overrides may differ. Record effective config version/digest per instance.

**Rolling back binaries without rolling back messages.** Queues may still contain new schemas. Maintain a compatibility window or migration/replay plan.

**Not retaining schema descriptors for archives.** Historical replays fail to decode or interpret accurately. Persist schema IDs/versions durably.

**Not testing old configs against new binaries.** Deployments may start with unexpected defaults. Test config compatibility in CI.

**Evaluating compatibility only against the immediately previous version.** Older data may remain in archives. Check transitive compatibility across the retention horizon.

## 23. Schema, Configuration, and Message Format Compatibility Checklist

### Contracts and Versioning

- [ ] Schema, message format, and config contracts are distinguished.
- [ ] Backward, forward, full, and transitive compatibility are directionally defined.
- [ ] Producer, consumer, and version matrices are enumerated.
- [ ] Messages have schema IDs/versions and stable event identities.
- [ ] Semantic compatibility is tested alongside parse compatibility.
- [ ] Unknown fields, enums, and versions have explicit policies.
- [ ] Null, absent, empty, and defaults have distinct semantics.

### Schema Evolution

- [ ] New fields have appropriate optionality/defaults.
- [ ] Field renames/removals use expand-and-contract.
- [ ] Type/unit/precision migrations have dual-read/write and backfill plans.
- [ ] Enum numeric values or field identifiers are never reused in violation of contracts.
- [ ] Historical data and archives are tested.
- [ ] Schema descriptors are retained across the entire replay horizon.

### Configuration and Deployment

- [ ] Config schemas define types, ranges, defaults, scopes, and versions.
- [ ] Precedence and effective configs are recorded.
- [ ] Old/new configs are tested against corresponding binaries.
- [ ] Dynamic reloads have validation and rollback behavior.
- [ ] Feature flags do not enable producers before supporting consumers.
- [ ] Rolling deployments test every producer/consumer pair.
- [ ] Rollback and failback can read emitted data/messages.
- [ ] Database migrations follow expand-and-contract without early field drops.

### Testing and Evidence

- [ ] CI runs backward/forward/transitive compatibility per policy.
- [ ] Contract tests use historical message fixtures.
- [ ] Integration tests run real serializers/runtimes.
- [ ] Replay and DLQs are tested.
- [ ] Parse errors, unknown enums, config failures, and DLQs are observed.
- [ ] Builds, schema versions, and config digests are traceable.
- [ ] Business invariants hold during mixed-version rollouts.
- [ ] Acceptance criteria and rollback triggers are locked before deployment.

Schema, configuration, and message format compatibility is essential for systems to stay operational while multiple versions coexist, historical data remains readable, and deployments require rollback or failback. When contracts are versioned, changes roll out in stages, consumers handle old/new data intentionally, and compatibility is verified via fixtures and business journeys, teams reduce disruption and data corruption risks from unsynchronized changes.
