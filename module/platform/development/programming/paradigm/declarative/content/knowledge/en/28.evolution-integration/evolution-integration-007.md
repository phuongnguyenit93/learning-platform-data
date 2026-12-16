# Migrating Data Alongside Specifications When Contracts Change

## 1. Why Must Data Contracts Evolve Under Control?

A declarative system typically has multiple components relying on a shared contract: producers create data, consumers read data, queries or DSLs describe transformations, engines execute them, and target systems persist results.

When a contract changes, editing a schema in one place is not enough. A new producer may emit fields an old consumer does not understand; an old query may assume a different unit of measurement; a table may be backfilled while a stream still emits events in the old format; or a new desired state cannot be interpreted by an older controller.

Contract evolution must answer:

- Which components are reading or writing which version?
- Is the change compatible with currently running producers and consumers?
- How is historical data transformed?
- During transition, how do two versions coexist?
- How do we verify that new data and results match business intent?
- Can we roll back, and does rollback lose new data?

The goal is to migrate both data and specifications to the new contract without creating a period where the system interprets the exact same value in two conflicting ways.

## 2. A Contract Is More Than a Schema

A data contract typically includes:

- Structure: field names, types, relationships, and cardinality.
- Semantics: what each field represents, units, and value domains.
- Rules for null/missing/default values.
- Keys, identity, and ordering.
- Compatibility and versioning rules.
- Read/write permissions and tenant boundaries.
- Freshness, delivery, and consistency expectations.
- Handling of unknown values or enum variants.

For example, knowing a field `total` has type `decimal` is insufficient. Consumers must know whether `total` is pre-tax or post-tax, which currency it uses, what scale it has, and how refunds are represented.

A structural change may be syntactically compatible while still breaking business meaning.

## 3. Distinguishing Schema Evolution and Semantic Evolution

Schema evolution changes how data is represented:

- Adding fields.
- Renaming fields.
- Changing types.
- Splitting one field into multiple fields.
- Changing relationships or keys.

Semantic evolution changes meaning:

- `total` changing from pre-tax to post-tax.
- `timestamp` changing from processing time to event time.
- `distance` changing from miles to kilometers.
- `status PAID` changing from "payment recorded" to "payment reconciled."
- `null` changing from "unknown" to "not applicable."

Semantic evolution is harder to detect because payloads still parse successfully. Every contract change needs a clear description of meaning alongside before/after examples.

## 4. Identifying Producers, Consumers, and Ownership

Before changing a contract, inventory:

| Role | Responsibility |
| --- | --- |
| Producer | Creates records, events, or desired-state documents |
| Consumer | Reads and interprets the contract |
| Contract owner | Approves semantics and versions |
| Data owner | Accountable for data quality and access permissions |
| Migration owner | Coordinates backfills and cutovers |
| Runtime owner | Ensures engines/connectors support the new version |

A single table or event topic may serve many consumers upgrading at different speeds. Never assume all consumers deploy simultaneously.

Identify every active consumer in practice, including batch jobs, dashboards, data exports, webhooks, replay workers, and infrequently run systems.

## 5. Versioning Contracts

Each contract version should carry a stable identifier:

~~~text
contract: payment
version: 3
owner: payments-platform
effective_from: 2026-12-01
~~~

Versioning makes it possible to:

- Know which schema a producer used to emit data.
- Select the appropriate reader or adapter.
- Reproduce historical data.
- Verify compatibility prior to deployment.
- Know when an older version can be retired.

Do not infer versions solely from deployment dates or topic names if multiple versions can coexist.

## 6. Backward, Forward, and Full Compatibility

Compatibility terms must specify reader/writer perspective:

| Type | Meaning |
| --- | --- |
| Backward compatibility | New readers can read data created by old writers |
| Forward compatibility | Old readers can read data created by new writers |
| Full compatibility | Both directions are supported |
| Transitive compatibility | Checked across multiple or all prior versions, not just the immediately preceding one |

Exact names and validation rules vary by schema registry or serialization format. Consult the exact contract of the tooling you use.

Schema compatibility does not guarantee semantic compatibility. For instance, an old reader may parse a new amount while still misinterpreting the currency.

## 7. Usually Compatible Changes vs. Easily Breaking Changes

| Change | Common Risk |
| --- | --- |
| Add optional field | Old consumers can ignore it if the format supports unknown fields |
| Add enum value | Exhaustive consumers may fail or misprocess |
| Add required field | Old readers or old producers may fail to satisfy it |
| Remove field | Consumers still referencing the field fail |
| Rename field | May equate to deleting and adding in the schema |
| Narrow domain/type | Existing values may become invalid |
| Change units | Payload still parses, but meaning is wrong |
| Change keys | Can break partitioning, joins, and deduplication |

Do not judge compatibility by a text diff alone. Verify how serializers, schema registries, databases, and consumers actually handle the change.

## 8. Rules for Optional, Null, and Default Fields

Three states are commonly confused:

- Field is absent.
- Field is present with value `null`.
- Field has a default value.

A consumer may handle these three differently. For example, missing `discount_rate` may mean an old producer did not send it; `null` may mean undetermined; `0` may mean no discount.

When adding a field, determine:

- Is the field required from day one?
- Are defaults applied at the producer, schema reader, or database?
- Is it safe for old consumers to ignore the new field?
- Is `null` within the value domain?
- During backfill, are historical values inferred or kept unknown?

Do not use default `0` to mask missing data if `0` carries real business meaning.

## 9. Adding a Field Does Not Mean Skipping All Checks

Adding an optional field is usually low-risk structurally, yet still requires checking:

- Do consumers reject unknown fields?
- Do parsers enforce payload size limits?
- Could the new field accidentally carry sensitive data?
- Does it change overload resolution or automatic mapping?
- Do queries using `SELECT *` change output shape?
- Does anything downstream depend on column order or field count?

In particular, positional queries and positional mappings can break even when name-based schemas remain compatible.

## 10. Renaming Fields with Add–Copy–Switch–Remove

Suppose `customer_name` is being renamed to `display_name`.

Never rename directly while old consumers remain. A safe workflow:

1. Add `display_name`, keeping `customer_name`.
2. Have producers write both fields with identical semantics.
3. Backfill `display_name` from historical data.
4. Have new consumers prefer `display_name` with a temporary fallback.
5. Monitor read rates of the old field.
6. Move all consumers to `display_name`.
7. Stop writing `customer_name`.
8. Delete `customer_name` only once all consumers and replay dependencies are gone.

If the two fields have different normalization rules, do not copy mechanically. Define the mapping first.

## 11. Changing Data Types

Changing types requires checking both value domains and representations:

- Integer to long widens the numeric range, yet clients and serializers must still be checked.
- Decimal to floating point can lose precision.
- String to enum can reject previously valid values.
- Timestamp to date drops time of day and timezone.
- Nullable to non-null can fail migration if missing data exists.

Never pick a cast merely because it runs without error. Specify which values are preserved, rounded, overflowed, or discarded.

## 12. Changing Units or Numeric Scale

For example, old data stored `distance` in miles while the new contract uses kilometers.

Old payload:

~~~json
{
  "distance": 10.0
}
~~~

New payload:

~~~json
{
  "distance": {
    "value": 16.09344,
    "unit": "km"
  }
}
~~~

Merely renaming the field or keeping the same numeric value breaks calculations. You must:

- State the unit in the contract.
- Choose precision and rounding policies.
- Convert historical data.
- Ensure consumers do not convert twice.
- Attach version or unit metadata to distinguish old vs. new data.

## 13. Splitting One Field into Multiple Fields

For example, `amount` previously held the number while implicitly assuming USD. The new contract splits it:

~~~json
{
  "amount": {
    "value": "125.00",
    "currency": "USD"
  }
}
~~~

This is both a structural and semantic change. Consumers need to know:

- Is currency required?
- How does decimal scale depend on currency?
- Are unknown currencies supported?
- May two amounts in different currencies be added?
- Where do exchange rates and conversion timestamps come from?

Never directly add amounts in different currencies merely because both are decimals.

## 14. Changing Enums and Unknown States

New producers may emit new enum values. Old consumers may:

- Fail parsing.
- Fall into a default branch.
- Skip the event.
- Assign the wrong state.

A resilient consumer needs an unknown-value policy:

~~~text
switch status:
  case CREATED: ...
  case PAID: ...
  case REFUNDED: ...
  default:
    preserve raw value
    mark as UNSUPPORTED
    emit metric
~~~

Never map arbitrary unknown values to `PAID` or a default success status.

## 15. Changing Keys and Identity

Keys can be used for:

- Primary keys.
- Joins.
- Partitioning.
- Deduplication.
- Caching.
- Idempotency.
- Ordering.

Changing `customer_id` to a composite key of `tenant_id` and `customer_id` affects more layers than the schema alone:

- Partition assignments change.
- Keyed operator state must migrate.
- Cache keys must be invalidated.
- Foreign keys and materialized views must update.
- Consumers need to know the key version.

Treat key changes as data and state migrations, not mere column renames.

## 16. Expand–Migrate–Contract

This deployment pattern works well when multiple versions coexist:

~~~text
EXPAND
  Add new schema/field and compatibility path
       |
       v
MIGRATE
  Dual-write or adapt + backfill + validate
       |
       v
SWITCH
  Move consumers to the new contract
       |
       v
CONTRACT
  Stop old writes and remove old representation
~~~

Each phase needs completion criteria and stop conditions. Never move to contract merely because the new producer deployed; verify that legacy consumers, replay jobs, and backlogs no longer depend on the old version.

## 17. The Expand Phase

Expand prepares the system to understand both old and new contracts:

- Add new columns or fields compatibly.
- Update the schema registry.
- Deploy readers capable of reading both forms.
- Add translation adapters or views.
- Update catalogs and documentation.
- Keep legacy write paths running during transition.

In this phase, do not delete old fields or require every producer to emit the new field yet.

## 18. The Migrate Phase

Migrate transitions data and consumers:

- Dual-write for a bounded window if necessary.
- Backfill historical data.
- Shift consumers in cohorts.
- Compare old and new outcomes.
- Monitor parse errors, missing fields, and semantic mismatches.
- Ensure data from both batch and streaming paths is handled.

Migration must be resumable after failures. Re-running a job must not duplicate records or apply unit conversions twice.

## 19. The Switch Phase

Switch is when primary consumers move to the new contract.

You can switch:

- By tenant.
- By traffic percentage.
- By consumer group.
- By partition or shard.
- At a clean business boundary timestamp.

Maintain observability and rollback readiness during this phase. A consumer running the new binary may still be reading legacy data through an adapter; measure that so you know when contracting is safe.

## 20. The Contract Phase

Remove the old representation only when:

- No producers still write the old field.
- No consumers still read the old field.
- Backfill is complete and verified.
- Replay/archive policies cover legacy data.
- Caches and materialized views are updated.
- Dashboards and exports no longer depend on it.
- The rollback window has closed or a roll-forward plan exists.

Removing old fields is a potentially breaking operation. Require migration reviews and sign-offs from consumer owners.

## 21. Dual-Write: Benefits and Risks

Dual-writing persists the same change to both old and new representations:

~~~text
Business update
      |
      +----> old_amount
      |
      +----> amount.value + amount.currency
~~~

Dual-write keeps old and new consumers working together, while introducing the risk of diverging records if one write succeeds and the other fails.

Mitigate risk by:

- Writing within the same transaction if in the same database.
- Using a transactional outbox when emitting events.
- Using idempotency keys.
- Tracking sync status.
- Running reconciliation jobs to detect drifted records.
- Designating which store is the source of truth during transition.

Never assume two independent writes are atomic.

## 22. Dual-Read and Adapters

Dual-read allows consumers to read the new field if present, otherwise convert from the old field:

~~~text
if new_amount exists:
  use new_amount
else:
  adapt legacy_amount using legacy_currency
~~~

Adapters should:

- Have a version and an owner.
- Handle `null`/missing explicitly.
- Never apply conversions twice.
- Emit fallback-count metrics.
- Have a retirement date or condition.

If both old and new fields are present and conflict, specify which field is authoritative and record the conflict.

## 23. Backfilling Historical Data

Backfilling converts stored data to the new contract:

~~~text
Read old records
      |
      v
Validate source version
      |
      v
Transform to new schema
      |
      v
Validate transformed record
      |
      v
Write new representation
      |
      v
Record checkpoint/progress
~~~

A backfill must define:

- Time range or partition scope.
- Input snapshot or watermark.
- Processing order.
- Retries and checkpoints.
- Error/quarantine handling.
- Throttling to protect online workloads.
- Count and value reconciliation.

Never backfill mutable data without a strategy to sync changes occurring after the snapshot.

## 24. Synchronizing Snapshots and Change Streams

When migrating both history and live updates, a common approach is:

1. Take a consistent snapshot at position `S`.
2. Backfill the snapshot.
3. Read the change stream starting after `S`.
4. Apply changes in order or by version.
5. Reconcile up to a target watermark/offset.

Without a consistent boundary between snapshot and change stream, updates can be missed or applied twice.

CDC connectors must provide clear semantics for offsets, transaction boundaries, ordering, and deletes/tombstones.

## 25. Idempotent Migration

An idempotent migration can be re-run without further corrupting data.

Example:

~~~text
if record.schema_version < 3:
  transform record from v2 to v3
  persist schema_version = 3
~~~

Do not check merely whether a new field exists. Use a version or migration marker to track which transformation rules already ran on the record.

For non-idempotent transforms like multiplying money by an exchange rate, re-running can cause major errors. Store source versions, transformation versions, and verifiable outputs.

## 26. Never Overwrite Original Data Without a Recovery Path

In critical migrations, consider:

- Preserving raw sources or immutable events.
- Storing mappings from old records to new records.
- Recording migration versions.
- Recording row counts and checksums per partition.
- Taking a pre-cutover snapshot.

Raw sources enable re-transforming data if a mapping bug is discovered. However, they still require retention, access control, and data protection under policy.

## 27. Versioning Events

Events typically outlive individual deployments. Each event should carry a schema version or equivalent metadata:

~~~json
{
  "event_id": "evt-501",
  "event_type": "PaymentCaptured",
  "schema_version": 3,
  "occurred_at": "2026-12-09T10:15:00Z",
  "data": {
    "amount": {
      "value": "125.00",
      "currency": "USD"
    }
  }
}
~~~

Consumers use the version to choose a decoder or upcaster. Never guess schema version from which fields happen to be present if payload shapes can overlap.

Emitted events should generally be treated as immutable. When event meaning changes, emit a new event version or new event type while keeping history readable.

## 28. Upcasters and Historical Adapters

An upcaster converts older events into the current internal model at read time:

~~~text
PaymentCaptured v1
      |
      v
Upcaster v1 -> current model
      ^
      |
PaymentCaptured v2
      |
      v
Upcaster v2 -> current model
~~~

Upcasters should:

- Be pure and deterministic whenever possible.
- Have test fixtures for every version.
- Preserve information that cannot be inferred.
- Never fabricate missing data.
- Remain re-runnable as the internal model evolves.

If conversion requires external data such as exchange rates at transaction time, persist or reference the exact snapshot of that data.

## 29. Schema Registries and Compatibility Gates

A schema registry helps manage schema versions and check compatibility before producers publish.

A CI gate can:

1. Fetch the new schema.
2. Compare against active versions.
3. Run the selected compatibility rules.
4. Run contract tests against representative consumers.
5. Block deployment if unapproved breaking changes exist.

A compatibility gate checks only what the schema format describes. It will not automatically catch unit changes, timezone shifts, or status meaning changes.

## 30. Format-Specific Evolution Rules

Each serialization format has its own evolution rules:

- JSON typically allows consumers to ignore unknown fields when parsers are configured accordingly.
- Avro uses writer/reader schema resolution and defaults under Avro rules.
- Protocol Buffers relies on field numbers; deleted field numbers must never be reused and should be marked `reserved`.
- Database schemas have their own DDL, constraints, views, and transaction semantics.

Do not apply one compatibility rule across all formats. In Protobuf, renaming a field while keeping its field number may be wire-compatible, yet source code/API names may still require migration. Never reuse retired field numbers.

## 31. Database Schema Migration

Database schema changes must account for application versions running concurrently.

Example adding a column:

~~~sql
ALTER TABLE payments
ADD COLUMN currency CHAR(3);
~~~

Next steps:

- Deploy application code able to read both old and new columns.
- Write `currency` for new records.
- Backfill historical records under approved rules.
- Validate nulls and domain constraints.
- Move queries/views to the new column.
- Add `NOT NULL` or constraints once data complies.
- Drop the old column only during the contract phase.

DDL statements may lock tables or alter execution plans. Verify online migration behavior on your specific database engine.

## 32. Migrations and Declarative Specifications

Not only data changes; queries, rules, DSLs, and desired-state documents also need versions.

A specification may declare:

~~~text
specification: revenue-report
version: 4
input_contract: payment-v3
output_contract: revenue-v2
~~~

The runtime must know:

- Which contract the spec was written against.
- Which adapters can convert inputs.
- Which version the output uses.
- Which engine versions support the grammar and operators.
- Which policies apply.

Never silently interpret old specs under new semantics if that changes outputs.

## 33. DSL Grammar Evolution

DSLs can evolve too:

- Adding new syntax.
- Changing keywords.
- Adding types or operators.
- Changing precedence rules.
- Changing default semantics.
- Removing legacy syntax.

Compilers should have grammar versions or source migration tools. ASTs/IRs can normalize to canonical form while retaining source mappings for diagnostics and reviews.

While legacy syntax remains supported, deprecation warnings should state:

- Which syntax is scheduled for removal.
- The replacement form.
- The last version supporting it.
- Tools to check or auto-migrate.

## 34. Do Not Confuse AST Compatibility with Semantic Compatibility

An old DSL source may parse cleanly under a new compiler yet produce different outcomes because:

- Operator overloads resolve differently.
- Null semantics changed.
- Default timezone changed.
- Optimizers apply new rewrites.
- Function implementations changed.
- Type coercions changed.

Therefore, migration tests must compare outputs on representative fixtures—not merely confirm the parser succeeds.

If legacy semantics must hold, version language semantics or function libraries and select matching behavior when running old specs.

## 35. Desired-State Contract Evolution

Desired-state documents describe target state. When fields or resource models change, old and new controllers can interpret the exact same document differently.

Example:

~~~yaml
apiVersion: platform.example/v1
kind: WorkerPool
spec:
  replicas: 4
~~~

A new version may replace `replicas` with an autoscaling policy:

~~~yaml
apiVersion: platform.example/v2
kind: WorkerPool
spec:
  scaling:
    min: 2
    max: 8
~~~

You cannot automatically convert `replicas=4` into `min=2, max=8` without knowing business intent. Define explicit mappings or require spec owners to decide.

## 36. Reconciliation During Version Transitions

During rollout, multiple artifacts may coexist:

- Spec v1.
- Spec converted to v2.
- Controller v1.
- Controller v2.
- Observed resources created from older generations.

Controllers should report:

- Desired generation.
- Observed or reconciled generation.
- Contract version.
- Conditions and conversion errors.
- Applied resource version.

Never report `Ready` merely because a document parsed. Verify actual state satisfies desired state under the new version's semantics.

## 37. API Versioning and Adapter Boundaries

APIs can version by path, header, or media type:

~~~text
/api/v1/payments
/api/v2/payments
~~~

Boundary adapters translate external version requests/responses into an internal model:

~~~text
API v1 ----\
            +--> Canonical payment model --> Domain logic
API v2 ----/
~~~

A canonical model prevents domain logic from having to understand every external version. However, adapters must not drop essential information or assign defaults that alter semantics.

## 38. Anti-Corruption Layers

An anti-corruption layer shields the domain model from concepts and rules specific to external systems.

It can:

- Rename fields.
- Translate enums.
- Normalize units.
- Map identities.
- Translate error and retry semantics.
- Isolate partner transaction models from the internal domain model.

Adapters should have dedicated tests and telemetry tracking how much legacy versions are still used. Avoid scattering complex mapping logic across consumers.

## 39. Migrating Between Systems with Different Consistency Models

When integrating two systems, one side may support ACID transactions while the other supports only eventual consistency.

A single database transaction cannot span:

- Internal database.
- Message broker.
- Partner HTTP API.
- Object storage.

Designs must clarify consistency boundaries and intermediate states. Use outboxes, inboxes, idempotency, and reconciliation to handle partial failures where one step succeeds and another fails.

## 40. Transactional Outbox When Event Contracts Change

When database updates and event publications must remain consistent, a transactional outbox writes the business change and event record inside the same transaction:

~~~text
Database transaction
  - update payment row
  - insert outbox event v3
          |
          v
Outbox publisher
          |
          v
Message broker
~~~

Publishers may redeliver after failures. Consumers need idempotency via event ID or inbox deduplication.

When changing event schemas, outbox records must store the version and payload matching the contract. Never re-serialize historical events using a new schema if that alters the content or semantics of an event that already happened.

## 41. Retries, Ordering, and Idempotency in Migrations

Migration jobs and consumers may retry. Define:

- Stable migration keys.
- Event IDs and source offsets.
- Idempotency keys for writes.
- Ordering per aggregate or partition.
- Version checks to reject stale updates.
- Dead-letter and replay policies.

If two versions write to the same entity, specify which version is authoritative. A late-arriving old event must never overwrite newer state merely because a consumer processed it later.

## 42. Data Validation Before and After Migration

Pre-migration validation:

- Are schemas and types valid?
- Are there unexpected nulls or missing fields?
- Are domain values within bounds?
- Are keys unique?
- Are relationships intact?
- Does data belong to the intended tenant and source snapshot?

Post-migration validation:

- Do record counts match?
- Are critical sums or aggregates preserved?
- Is key mapping bijective or within expected cardinality?
- Are any records stuck in intermediate states?
- Can new consumers read the data?
- Are new constraints satisfied?

Never check only row counts. A migration can preserve cardinality while corrupting values.

## 43. Reconciliation Between Old and New Sources

Reconciliation compares two representations:

~~~text
Legacy source
     |
     v
Transform to canonical form
     |
     +------------------+
                        |
New representation ----+--> Compare by stable key
                             |
                             v
                       Match / Mismatch
~~~

Compare by stable keys and published normalization rules.

Classify outcomes into:

- Match.
- Missing in new.
- Missing in old.
- Value mismatch.
- Duplicate key.
- Invalid source record.
- Not comparable.

Do not lump every discrepancy into a generic checksum mismatch when root-cause analysis is needed.

## 44. Canary Migration and Progressive Rollout

You do not need to migrate all data or consumers at once.

You can:

1. Select a small tenant or partition.
2. Run transforms and dual-read.
3. Compare outputs.
4. Track error rates, latency, and mismatches.
5. Expand scope gradually.
6. Halt rollout if thresholds are exceeded.

Canaries must cover representative cohorts, including edge cases and anomalies. Picking only clean data misses bugs with nulls, currencies, timezones, or duplicates.

## 45. Rollback and Roll-Forward

Rollback returns to the previous version. It is safe when:

- New data can still be represented in the old schema.
- New writers have not emitted values unreadable by old readers.
- Migration maintains copies or reversible mappings.
- Side effects can be compensated.

Once data has been written that cannot be expressed in the old schema, rolling back code risks losing information. Roll-forward is then usually safer: patch the new version to read and process the already-written data correctly.

Plans must explicitly state:

- Rollback conditions.
- Rollback window duration.
- Which data would be lost or irreversible.
- How consumers recover.
- How already-emitted events are handled.

## 46. Backward Compatibility of Outputs and Consumers

Not only input contracts need compatibility. Outputs also have consumers:

- API responses.
- Downstream events.
- Materialized views.
- Export files.
- Dashboards.
- Other rules or models.

Adding a field to an output can break strict parsers. Changing column order or column names can break positional mappings.

Run consumer-driven contract tests and publish deprecation notices before removing fields or event types.

## 47. Consumer-Driven Contract Testing

Consumer-driven contract tests capture actual consumer expectations:

- Used endpoints or event types.
- Required fields.
- Needed types and semantics.
- Error behavior.
- Authentication scopes.
- Supported versions.

Producers run tests against these contracts before deploying.

Do not let a single consumer dictate every internal implementation detail to the producer. Contracts should capture behavior the consumer genuinely depends on, avoiding locking down non-interface details.

## 48. Contract Tests for Declarative Specifications

For queries, DSLs, or rules, fixtures should verify:

- Source contract version.
- Field and type resolution.
- Null/missing semantics.
- Operator and function versions.
- Output schemas.
- Business invariants.
- Results on both old and new data.

A query parsing cleanly is not enough. Tests must verify semantics across all supported contract versions.

If an engine optimizes queries, run differential tests between reference plans and optimized plans on identical snapshots.

## 49. Testing Migrations with a Version Matrix

Build a producer/consumer matrix:

| Producer | Consumer | Expectation |
| --- | --- | --- |
| v1 | v1 | Baseline |
| v1 | v2 | New reader reads old data |
| v2 | v1 | Old reader reads new data if forward-compatible |
| v2 | v2 | Target behavior |

Not every pair must be supported. However, every pair that can coexist during rollout must be tested.

For multiple historical versions, test transitive compatibility and replay from archived data.

## 50. Observability During Migration

Monitor:

- Record counts by schema version.
- Share of producers/consumers still on old versions.
- Adapter fallback counts.
- Backfill progress and lag.
- Invalid/quarantined record counts.
- Mismatches by field and partition.
- Retries and duplicates.
- Consumer lag.
- Error rates and latency.
- Requests still hitting legacy API versions.

Set rollout halt thresholds and contract-phase exit criteria based on metrics. Never delete compatibility paths merely because metrics drop to zero briefly if slow-running replay or batch jobs still depend on them.

## 51. Deprecation and Change Announcements

Deprecation notices should state:

- The deprecated contract/version.
- Rationale and impact.
- Replacement version.
- Mapping or migration guide.
- Warning start date.
- Scheduled end-of-support date.
- How to detect remaining consumers.
- Owner for handling exceptions.

Deprecation does not mean immediate deletion. Allow time for consumers to upgrade and legacy data to drain.

## 52. End-to-End Example: Migrating Payment `amount` to `amount + currency`

### Legacy Contract

~~~json
{
  "payment_id": "P-100",
  "amount": "125.00"
}
~~~

The old contract implicitly assumed all amounts were USD.

### New Contract

~~~json
{
  "payment_id": "P-100",
  "amount": {
    "value": "125.00",
    "currency": "USD"
  },
  "contract_version": 2
}
~~~

You cannot dual-write two different types into the same `amount` field in one payload. During transition, keep string `amount` for old consumers and add a transitional field `amount_v2` for new consumers:

~~~json
{
  "payment_id": "P-100",
  "amount": "125.00",
  "amount_v2": {
    "value": "125.00",
    "currency": "USD"
  },
  "contract_version": 1,
  "schema_revision": 2
}
~~~

Once legacy consumers retire, official contract v2 can adopt the object `amount` structure shown above and drop the transitional `amount_v2` field.

In the transitional payload, `contract_version` stays `1` because legacy semantics are preserved; `schema_revision` increments to reflect the added field. Official contract v2 changes both the structure and semantics of `amount`.

A transitional payload works only if v1 consumers ignore unknown fields. If v1 consumers reject unknown fields, use separate versioned topics/endpoints or boundary adapters instead of sharing one payload.

### Migration Plan

1. Expand: add `amount_v2` while keeping string `amount`; new readers understand both the legacy contract and transitional field.
2. Producers dual-write with currency resolved from the business source.
3. Backfill historical records with `USD` only when the old contract genuinely guaranteed that assumption.
4. Reconcile by `payment_id`, comparing decimal values and currencies.
5. Switch new consumers to `amount_v2.value + amount_v2.currency`.
6. Monitor fallbacks and legacy consumer versions.
7. Stop writing the old field once zero consumers remain.
8. Contract: publish the v2 `amount` object contract, drop string `amount` and transitional `amount_v2` after deprecation and rollback windows close.

### Edge Cases to Handle

- Legacy records with no currency evidence: quarantine or mark `UNKNOWN`, never guess `USD`.
- Invalid currency: reject or dead-letter per policy.
- Invalid decimal scale: never round silently.
- Old consumers expect string `amount`; never send an object structure in that field until consumers upgrade.
- Event replay: use `schema_version` and matching upcasters.

### Completion Criteria

- Zero producers writing the old field.
- Zero consumers reading the old field.
- Backfill and reconciliation meet agreed thresholds.
- Zero records with undetermined currency outside handled exceptions.
- New queries and reports produce accurate results across both historical and new data.

## 53. Contract Migration Design Checklist

Before deploying, verify:

- Are contract owners and consumer inventories clear?
- Are structural and semantic changes separated?
- Are versions and compatibility directions defined?
- Are `null`, missing, defaults, units, and timezones semantically explicit?
- Do keys or ordering change?
- Are adapters or upcasters available for legacy data?
- Does expand–migrate–switch–contract have per-phase exit criteria?
- Does dual-write use transactions/outboxes and idempotency?
- Do snapshots and CDC share a consistent boundary?
- Does backfill have checkpoints, retries, and quarantine?
- Does validation check values, keys, and invariants?
- Are specs/queries/rules versioned against input/output contracts?
- Do API/event/database/DSL/desired-state consumers have contract tests?
- Is rollback genuinely reversible?
- Are metrics tracking fallbacks, lag, mismatches, and old-version usage?
- Have consumer owners signed off on contract-phase criteria?

## Conclusion

When contracts change, systems must evolve data representations and declarative interpretations together. Expand–migrate–switch–contract provides a path for multiple versions to coexist; adapters, upcasters, backfills, CDC, and reconciliation move data under control.

Evaluate both structure and semantics. A new payload can parse cleanly yet produce wrong outcomes if units, timezones, keys, or status meanings shifted. Versioning contracts, validating compatibility, keeping a clear source of truth, making migrations idempotent, and verifying with contract tests allow producers, consumers, and declarative engines to adopt the new model without corrupting data or outcomes.
