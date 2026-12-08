# Schema Migration

In a system powered by a Domain-Specific Language (DSL), schemas describe the structure of data that programs can read, produce, validate, or exchange with external systems. Schemas define records, fields, data types, relationships, constraints, event payloads, API contracts, or storage layouts. When business requirements evolve, schemas must evolve too. **Schema migration** is the controlled process of transitioning schemas and existing data from one version to a new version.

For example, the initial version of `Order` had a `customerCode` field of type `String`. A later version adopts `customerId` with a dedicated identifier type, adds `currency`, and extracts shipping address into a nested record. This change impacts legacy records, DSL programs, queries, APIs, event consumers, running workflows, and deployed artifacts. Editing the schema declaration alone is insufficient; the system must specify how old data transforms and which components remain compatible.

A sound migration strategy defines source version, target version, data scope, deployment sequence, compatibility guarantees, result verification, and recovery plans. In large systems, migrations typically proceed across multiple phases so old and new versions coexist cleanly during a transition period. In long-running workflows, in-flight instances may continue holding contexts under old schemas even after new definitions are published.

This lesson covers the role of schemas in DSLs, change categories, versioning, backward and forward compatibility, migration plans, data conversion, expand-and-contract, migration DSLs, transactions, rollbacks, event and API schemas, workflow contexts, validation, testing, operations, and real-world examples.

## 1. What Are Schemas and Schema Migrations?

A schema is a structural and rule contract for data. It specifies which fields exist, each field's type, which fields are required, which constraints must hold, and how values relate.

Example:

~~~text
record Customer {
  id: CustomerId
  name: String
  email: String?
  createdAt: Instant
}

record Order {
  id: OrderId
  customerId: CustomerId
  total: Decimal
  status: OrderStatus
}
~~~

Schema migration is the process of changing this contract and bringing dependent components into compatibility with the new version.

### 1.1. Schemas Appear Across Multiple Layers

In a DSL ecosystem, schemas may describe:
- Domain models and records.
- Function inputs and outputs.
- Query results.
- Event payloads.
- API requests and responses.
- Database tables.
- Import/export files.
- Workflow contexts.
- Artifact manifests.

A change in a domain model can ripple across many other schemas. Build a dependency graph to identify every affected component.

### 1.2. Migration Is More Than Renaming Fields

Migrations may involve:
- Adding or deleting fields.
- Renaming fields.
- Changing data types.
- Changing nullability.
- Modifying enum values.
- Splitting or merging records.
- Altering relationships.
- Adding constraints.
- Changing units or business meaning.
- Transforming persisted records into new structures.

Changing `String` to `CustomerId` may require parsing and validation. Changing units from cents to currency `Decimal` requires value conversion, not just a type change.

### 1.3. Schema Migration vs. Code Migration

Schema migration alters data structures or stored records. Code migration updates DSL programs to consume the new schema. Both often proceed together yet follow distinct lifecycles and verification steps.

### 1.4. Schema Version vs. Data Version

Schema version identifies the contract version. Data version tracks how far persisted data has transitioned. In some systems they match; in others, data transitions incrementally and multiple versions coexist temporarily.

### 1.5. Migration Is Stateful

A migration may be:
- Unplanned.
- Prepared.
- Running.
- Completed.
- Failed.
- Resumable.
- Reverted or superseded.

Recording migration state and history prevents re-executing non-idempotent steps accidentally.

## 2. Why Do Schemas Change?

Schemas evolve alongside business domains, integrations, and technical needs.

### 2.1. Business Expansion

An `Order` might start with just `total`, then expand to capture `currency`, tax breakdowns, promotions, and shipping addresses. Schemas must model these new concepts.

### 2.2. Data Normalization

A plain text field may be structured into typed fields—such as splitting `fullName` into `givenName` and `familyName`. Splitting requires rules for values that cannot parse cleanly.

### 2.3. Data Quality

A once-optional field may become mandatory after historical records are cleansed and input flows updated.

### 2.4. System Integrations

External APIs evolve payloads, enums, or versions. DSL mappings must stay compatible with both source and target schemas.

### 2.5. Performance and Storage

Large tables may split, add indexes, switch storage representations, or partition. These are storage schema migrations that may leave public domain schemas untouched.

### 2.6. Security and Privacy

Sensitive fields may move to stricter storage tiers with dedicated encryption or retention policies. Migrations must handle both historical records and copies lingering in logs or caches.

## 3. Classifying Schema Changes

Classifying changes predicts compatibility impact.

| Change | Example | Common risk |
|---|---|---|
| Additive | Add optional field | Legacy consumers may ignore or reject unknown fields |
| Rename | `customerCode` to `customerId` | Legacy code cannot locate old field |
| Removal | Delete `legacyNote` | Legacy consumers still require the field |
| Type change | `String` to `Decimal` | Values fail to parse or lose precision |
| Nullability | Optional to required | Legacy records lack values |
| Enum change | Add new status value | Legacy consumers fail on unfamiliar values |
| Restructure | Split `address` into record | Requires transforms and query updates |
| Semantic change | `total` switches gross to net | Type unchanged while meaning shifts |

### 3.1. Additive Changes

Adding optional fields is easier to roll out if old consumers ignore unknown fields. Still verify whether serializers reject extra fields and whether databases need defaults.

### 3.2. Renames

Renames typically appear to consumers as deleting an old field and adding a new one. Supply compatibility mappings during transitions so producers and consumers can upgrade independently.

### 3.3. Removals

Delete fields only after zero producers, consumers, queries, reports, or workflows depend on them. Measure actual usage before deleting.

### 3.4. Type Changes

Type changes can lose information. Converting `Decimal` to `Integer` demands explicit rounding rules or rejecting fractional values. Never rely on implicit conversion rules.

### 3.5. Nullability Changes

Moving optional to required requires backfilling old records and ensuring all active writers populate values before enabling constraints.

### 3.6. Enum Evolution

Consumers should define explicit handling for unrecognized enum values: reject, retain raw string, fall back, or route to manual review. Never assume enums are frozen at compile time.

### 3.7. Semantic Changes

Changing field meaning carries severe risk even when name and type stay identical. If `total` previously meant gross and now means net, introduce a new field or new schema version rather than changing meaning silently.

## 4. Schema Versioning

Versioning ensures producers and consumers agree on which contract applies.

### 4.1. Explicit Versions

Attach versions directly to definitions:

~~~text
schema Order version 2 {
  id: OrderId
  customerId: CustomerId
  total: Decimal
  currency: CurrencyCode
}
~~~

Versions can be incrementing integers, semantic versions, or immutable identifiers depending on the platform.

### 4.2. Immutable Schema Versions

Published schema versions should be immutable. When changes are required, publish a new version. Mutating an old version in place causes historical artifacts to reinterpret differently on rebuild.

### 4.3. Schema Registries

A registry stores:
- Schema ID.
- Version.
- Schema body.
- Owner.
- Publication status.
- Compatibility policy.
- Dependencies.
- Publication timestamp.
- Migration paths.
- Checksums or signatures where needed.

### 4.4. Major/Minor Conventions

A common convention:
- Major: potentially compatibility-breaking changes.
- Minor: compatible extensions per policy.
- Patch: metadata or description edits leaving contracts intact.

Conventions must be specified precisely. Not every additive change is safe under every serializer.

### 4.5. Versions in Artifacts

DSL artifacts should record the schema and compiler versions they depend on. At startup, runtimes verify schema compatibility before processing work.

### 4.6. Versioning Does Not Replace Migration

Version numbers signal differences without specifying how data transforms. Pair versions with explicit migration definitions or transformation code.

## 5. Backward and Forward Compatibility

Compatibility describes how well different versions exchange data together.

### 5.1. Backward Compatibility

New schemas can read data written under old schemas—for example, adding an optional field while accepting historical records lacking that field.

### 5.2. Forward Compatibility

Old consumers can handle data written by new producers. Usually requires consumers to ignore unknown fields and handle unfamiliar enum values or tags safely.

### 5.3. Full Compatibility

Some systems use full compatibility when both backward and forward guarantees hold under a defined policy.

### 5.4. Compatibility Goes Beyond Structure

Two schemas with identical fields yet differing business semantics remain incompatible. Switching `amount` from USD to VND while keeping type `Decimal` is a critical breaking change.

### 5.5. Compatibility Matrix

| Producer | Consumer | Question |
|---|---|---|
| v1 | v1 | Does the current pair work? |
| v1 | v2 | Can new consumers read old data? |
| v2 | v1 | Can old consumers read new data? |
| v2 | v2 | Does the new pair work? |

Test every pair capable of coexisting during rollout.

### 5.6. Unknown Fields and Unknown Enums

Serializers often ignore extra fields automatically, whereas closed enums frequently fail deserialization on unknown values. Additive enum changes can break old consumers unless handled carefully.

## 6. Migration Plans

A migration plan outlines conversion steps and completion criteria.

### 6.1. Define Source and Target

Specify source schema, target schema, data scope, and components pinned to old versions.

### 6.2. Dependency Inventory

Locate all:
- DSL modules.
- Queries.
- API producers/consumers.
- Event handlers.
- Workflow definitions.
- Reports.
- Data exports.
- Caches.
- External integrations.
- Historical artifacts.

Do not overlook low-frequency consumers or scheduled batch jobs.

### 6.3. Define Transformations

Each change needs explicit mappings for:
- Source field.
- Target field.
- Conversion logic.
- Defaults.
- Null handling.
- Validation.
- Error policies.
- Data-loss policies.

### 6.4. Define Rollout Sequence

Example:
1. Deploy consumers able to read both old and new schemas.
2. Add new fields to storage.
3. Update producers to write new fields.
4. Backfill legacy records.
5. Verify converted records.
6. Cut over consumers to new fields.
7. Stop writing legacy fields.
8. Delete legacy fields after an observation window.

### 6.5. Define Success Criteria

Migration completes only when:
- All in-scope records are processed.
- Zero unresolved errors remain.
- New invariants hold.
- Consumers remain compatible.
- Zero reads/writes target legacy fields.
- Dashboards and audits confirm state.
- Rollback windows or recovery plans are settled.

### 6.6. Estimate Time and Resources

Backfilling millions of records impacts production. Batch writes, throttle rates, and estimate duration—accounting for index rebuilds, locks, replication lag, and storage growth.

## 7. Expand-and-Contract Migration

Expand-and-contract rolls out breaking schema shifts incrementally across smaller safe steps.

Suppose `customerCode` must transition to `customerId`.

### 7.1. Expand

Add `customerId` while keeping `customerCode`. Updated schemas and consumers read both.

~~~text
record Order {
  customerCode: String?
  customerId: CustomerId?
}
~~~

### 7.2. Dual Write or Compatibility Write

New producers write both fields during transition. Keep both values consistent and define which field is the source of truth.

### 7.3. Backfill

Convert legacy records:

~~~text
customerId = resolveCustomerId(customerCode)
~~~

Backfills must be idempotent, checkpointed, and report unconvertible records.

### 7.4. Switch Reads

Consumers switch to reading `customerId`. Fallbacks to `customerCode` may remain temporarily while monitoring fallback counts to know when legacy records are exhausted.

### 7.5. Stop Old Writes

Once all producers write the new field, stop writing `customerCode` and confirm zero consumers still rely on it.

### 7.6. Contract

Delete `customerCode` and compatibility code after observation and rollback windows close.

~~~text
Old schema
    |
    v
Expand: add new field
    |
    v
Dual-compatible application
    |
    v
Backfill old records
    |
    v
Switch reads to new field
    |
    v
Stop old writes
    |
    v
Contract: remove old field
~~~

### 7.7. Benefits and Costs

This strategy avoids synchronized big-bang deployments across all components. In return, schemas and applications carry temporary complexity requiring monitoring of dual writes and fallbacks.

## 8. Data Conversion

Data migration converts records from legacy representations to new representations.

### 8.1. Simple Mapping

Schema v1:

~~~text
record CustomerV1 {
  id: String
  fullName: String
}
~~~

Schema v2:

~~~text
record CustomerV2 {
  id: CustomerId
  givenName: String
  familyName: String?
}
~~~

Migration:

~~~text
migration customer_1_to_2 {
  from CustomerV1
  to CustomerV2

  transform old => {
    id: parseCustomerId(old.id),
    givenName: firstNamePart(old.fullName),
    familyName: remainingNamePart(old.fullName)
  }
}
~~~

Name splitting can misparse across cultural naming conventions or messy historical inputs. Define rules for single-word names, extra whitespace, titles, and anomalies, and consider retaining `legacyFullName` during transitions.

### 8.2. Type Conversion

Converting `String` to `Integer` requires:
- Trimming.
- Parsing.
- Range checks.
- Empty-string handling.
- Invalid-character handling.
- Per-record diagnostic logging.

Never coerce invalid strings to `0` if `0` carries distinct business meaning.

### 8.3. Default Values

Distinguish among:
- Business default values.
- Temporary backfill placeholders.
- `null` indicating unknown.
- Values derived from other fields.

Never inject arbitrary defaults merely to force a migration past validation.

### 8.4. Unit Conversion

When units change, scale values explicitly with defined rounding rules. Converting centimeters to meters requires specifying precision, ideally encoding units directly in schema types.

### 8.5. Splits and Merges

Splitting or merging fields requires checking for potential information loss. For irreversible transforms, retain original fields during the transition window.

### 8.6. Reference Migration

When IDs change format or namespace, remap foreign keys and validate all references. Ordering may require migrating parent records before child records or deferring constraints.

### 8.7. Diagnostics and Rejected Records

Route unconvertible records to error reports or quarantine stores tagged with reason codes, source IDs, and migration version. Never drop failures silently.

## 9. Migration DSLs

A DSL can declare migrations to standardize schema evolution specs.

### 9.1. Version Declarations

~~~text
schema Customer version 1 {
  id: String
  fullName: String
  email: String?
}

schema Customer version 2 {
  id: CustomerId
  givenName: String
  familyName: String?
  email: Email?
}
~~~

### 9.2. Migration Definitions

~~~text
migration Customer_1_to_2 {
  from Customer@1
  to Customer@2

  map id using parseCustomerId
  map fullName using splitPersonName
  rename email -> email

  validate target
}
~~~

Syntax is illustrative. Production DSLs must explicitly handle `fullName` cases that fail automatic splitting.

### 9.3. Migration Functions

Migrations can apply pure functions per record. Functions should be deterministic so identical inputs always yield identical outputs.

### 9.4. Migration Metadata

Declarations can capture:
- Migration ID.
- Source and target versions.
- Owner.
- Preconditions.
- Batch size.
- Timeout.
- Retry policy.
- Validation rules.
- Rollback strategy.
- Required approvals.

### 9.5. Migration Graphs

Across multiple versions, migrations form a graph:

~~~text
v1 ---> v2 ---> v3
         \
          ---> v2.1 ---> v3
~~~

Not every edge needs support. Publish official upgrade paths and avoid ambiguous parallel migration paths.

### 9.6. Direct vs. Sequential Migration

Convert `v1` directly to `v3` or chain through `v2`. Direct migrations run faster when mappings are clean; sequential migrations reuse existing steps while requiring older intermediate definitions to stay intact.

### 9.7. Static Validation

Compilers or migration planners can statically verify:
- Source schema exists.
- Target schema exists.
- Field mappings are valid.
- Types are compatible.
- Required fields are populated.
- Mappings are unambiguous.
- Migration paths are acyclic.
- Transformation functions are authorized.

## 10. Idempotent and Resumable Migrations

Large data migrations can be interrupted. Design them to resume or rerun safely.

### 10.1. Idempotency

An idempotent migration can run multiple times without altering results after the first pass—for instance, setting `customerId` only when unset and the source value has not changed.

### 10.2. Checkpoints

Persist progress by batch, partition, or key range. Upon worker restart, resume from the last committed checkpoint.

### 10.3. Batch Processing

Chunk data into bounded batches to:
- Shorten transactions.
- Limit table locks.
- Simplify retries.
- Bound memory usage.
- Track progress.

### 10.4. Never Assume Exactly-Once

Workers may crash after committing data yet before writing checkpoints, causing the next batch run to reprocess records. Idempotency or committing progress in the same transaction handles this cleanly.

### 10.5. Concurrency

Multiple workers can process disjoint partitions concurrently. Prevent workers from colliding on shared records or overwriting checkpoints out of order.

### 10.6. Rate Limiting

Backfills compete with production traffic. Throttle batch rates, CPU, and database writes to protect live workloads.

## 11. Transactions, Consistency, and Locking

Migrations touch numerous records and tables. Select suitable consistency guarantees.

### 11.1. Small Atomic Migrations

Small migrations fit inside single transactions, rolling back cleanly on failure.

### 11.2. Large Migrations

Never hold hour-long transactions across millions of rows. Use batched transactions with checkpoints, ensuring applications tolerate intermediate mixed states.

### 11.3. Consistency Invariants

For example, post-migration invariants:
- `customerId` references an existing customer.
- `currency` belongs to the supported set.
- `quantity` is positive.
- Required fields are non-null.
- Zero orphaned foreign keys exist.

### 11.4. Locking

DDL statements and backfills can lock tables. Understand lock modes, lock durations, and read/write impact, using online schema change tools where supported.

### 11.5. Dual-Write Consistency

When applications write both old and new fields, keep writes atomic or establish reconciliation. Partial failures leave fields out of sync.

### 11.6. Eventual Consistency

In distributed migrations, services update asynchronously. Define acceptable synchronization windows and read behavior during convergence.

## 12. Rollback and Forward Recovery

Rollback restores the system to its pre-migration state. Not every migration is fully reversible.

### 12.1. Reversible Migrations

Migrations are reversible when source data stays intact and transforms have exact inverses.

Adding an optional field is far easier to roll back than dropping a field and discarding data.

### 12.2. Irreversible Migrations

Merging fields or rounding numbers discards precision. Down-migrations cannot reconstruct lost original values accurately.

### 12.3. Backups and Snapshots

Before high-risk migrations, take appropriate backups or snapshots and test actual restoration rather than assuming job completion implies restorability.

### 12.4. Forward Recovery

When rollback is impossible, fix the migration and advance toward the target state. Preserve failed records, migration logs, and committed versions to avoid duplicate processing.

### 12.5. Application Rollback vs. Data Rollback

Applications may roll back while expanded schemas stay in place. Expand-and-contract lets older code run safely against expanded schemas if planned upfront.

### 12.6. Decision Points

Predefine criteria for when to:
- Auto-retry.
- Pause and hold state.
- Roll back a batch.
- Restore a snapshot.
- Switch to forward fix.
- Escalate to manual intervention.

## 13. Database Migrations and Schema DSLs

A DSL can model domain schemas and generate database DDL or migration scripts.

### 13.1. Adding Columns

~~~sql
ALTER TABLE orders
ADD COLUMN currency_code VARCHAR(3);
~~~

Adding nullable columns or columns with safe defaults is generally non-disruptive, though impact depends on the database engine and table size.

### 13.2. Backfilling

~~~sql
UPDATE orders
SET currency_code = 'VND'
WHERE currency_code IS NULL;
~~~

This example is valid only if all historical orders genuinely used `VND`. When currencies vary, derive from authoritative source records.

### 13.3. Adding Constraints

~~~sql
ALTER TABLE orders
ALTER COLUMN currency_code SET NOT NULL;
~~~

Enforce constraints only after data is verified and all writers supply values.

### 13.4. Index Migrations

Creating indexes impacts write throughput and locking. Use online or concurrent index creation where databases support it and monitor progress.

### 13.5. Renaming Columns

Avoid renaming columns in place while legacy applications run. Add the new column, dual-write, backfill, switch reads, then drop the old column.

### 13.6. Reviewing Generated Migrations

Migration generators must emit reviewable, diffable scripts testable in staging. Never auto-apply generated DDL to production merely because schema compilation passed.

## 14. API and Event Schema Migrations

API and event schemas serve independently deployed producers and consumers, placing compatibility at the center.

### 14.1. API Requests and Responses

When adding request fields, check if old servers ignore them. When adding response fields, check if old clients reject extra fields.

### 14.2. Event Schemas

Events persist long-term in brokers or event stores. New consumers must read months-old historical events.

### 14.3. Schema Registry Policies

Registries enforce backward, forward, or full compatibility checks before accepting new schema publications.

### 14.4. Event Upcasting

Consumers can upcast legacy events to newer internal models before handling. Upcasters should be deterministic, versioned, and tested against historical event fixtures.

### 14.5. Unknown Event Types

Consumers need explicit policies for unfamiliar event types: controlled skip, persist, dead-letter, or error. Avoid crashing entire consumers when protocols permit extensions.

### 14.6. Dual Publishing

Producers may publish v1 and v2 events concurrently during transitions, provided consumers do not process both and duplicate side effects. Correlation or logical event IDs enable deduplication.

### 14.7. Event Semantics

Field renames are easier to handle than semantic shifts. If `OrderPaid` previously meant authorized/captured and now means settled, create a new event type or version with clear semantics.

## 15. Migrating Workflow Contexts and DSL Definitions

Long-running workflows outlive deployments, keeping in-flight instances tied to legacy context schemas.

### 15.1. Pinning Definition Versions

Bind each instance to the workflow definition version that spawned it so runtimes interpret state and context consistently.

### 15.2. Context Migration

When migrating active instances to new definitions, handle:
- Current state.
- Context fields.
- Timers.
- Pending events.
- Child workflows.
- Retry metadata.
- Compensation status.

### 15.3. State Mapping

Renaming state `WAITING_PAYMENT` to `PAYMENT_PENDING` requires state mapping plus verifying subsequent transitions remain valid.

### 15.4. Active Instance Strategies

Options include:
- Letting old instances drain to completion.
- Migrating waiting instances at safe checkpoints.
- Migrating in batches.
- Applying new definitions strictly to newly started instances.

Choose based on runtime compatibility and workflow longevity.

### 15.5. Timers and Pending Events

Scheduled timers from old definitions may need preservation, cancellation, or rescheduling. Pending events must route cleanly to migrated instances.

### 15.6. Testing Instance Migrations

Build fixtures representing instances at key lifecycle states, migrate them, and verify context, state, timers, event subscriptions, and resumed execution.

## 16. Post-Migration Validation and Checks

Technical job completion does not prove data correctness.

### 16.1. Preconditions

Before running:
- Check source version.
- Verify backups.
- Check dependencies.
- Verify permissions.
- Check disk space.
- Check locks and maintenance windows.
- Verify application compatibility.

### 16.2. Row Counts

Compare pre- and post-migration counts, accounting for any filtered, merged, or quarantined rows.

### 16.3. Aggregate Checks

Compare monetary totals, item counts, min/max bounds, and key aggregates. For unit conversions, verify scaled totals match conversion rules.

### 16.4. Referential Integrity

Check foreign keys, orphaned records, and one-to-many relationships.

### 16.5. Domain Invariants

Run post-migration business validators:
- No negative amounts.
- Required fields populated.
- Enums within valid sets.
- State and context consistent.

### 16.6. Sample Inspection

Inspect representative records across categories:
- Typical records.
- Records with nulls or missing fields.
- Boundary-value records.
- Previously failed records.
- Records exercising conditional transformation branches.

### 16.7. Shadow Reads

During transitions, read both legacy and new representations and compare outputs without letting new values drive business decisions. This surfaces discrepancies before cutover.

## 17. Testing Migrations

Migrations mutate live historical data and demand dedicated testing.

### 17.1. Unit Testing Transformations

Test each mapping function with valid, null, boundary, and malformed inputs.

### 17.2. Fixture Tests

Maintain anonymized legacy schema fixtures representing real data. Run migrations and assert against expected target records.

### 17.3. Compatibility Tests

Test coexisting producer/consumer pairs per compatibility matrix.

### 17.4. Integration Tests

Run migrations against staging databases matching production engines and versions, validating DDL, indexes, constraints, and transactions.

### 17.5. Idempotency Tests

Run migrations twice and verify the second pass causes zero data corruption or unintended side effects.

### 17.6. Resume Tests

Interrupt a migration mid-batch, restart, and confirm checkpoint resumption skips or duplicates zero records.

### 17.7. Failure Injection

Simulate:
- Database connection drops.
- Lock timeouts.
- Disk exhaustion.
- Invalid source records.
- Worker crashes.
- Network partitions.
- Constraint violations.

Verify migrations halt or resume cleanly according to policy.

### 17.8. Performance Tests

Measure batch throughput, lock duration, replication lag, CPU, memory, and total runtime on production-scale datasets.

### 17.9. Production Rehearsal

Dry-run against protected snapshots or clones, recording timings, resource profiles, and rejected record counts to refine the plan.

## 18. Operating Migrations in Production

Production migrations require visibility and operational controls.

### 18.1. Migration Ledgers

Record migration ID, source/target versions, checksum, status, start/end timestamps, batch counts, record counts, errors, and initiating actor.

### 18.2. Single Runner or Coordination

Prevent concurrent runs of non-parallelizable migrations using locks or expiring leases with fencing tokens.

### 18.3. Progress Metrics

Monitor:
- Records scanned.
- Records migrated.
- Records rejected.
- Batch duration.
- Retry counts.
- Queue lag.
- Database load.
- Estimated remaining work.

### 18.4. Pause and Resume

Large migrations should support controlled pausing. On resume, re-verify schema and migration versions.

### 18.5. Throttling

Cap write rates to avoid degrading live transactions, tuning batch sizes dynamically to database load.

### 18.6. Alerts

Alert when:
- Error rates spike.
- Progress stalls.
- Lock waits lengthen.
- Replication lag exceeds thresholds.
- Disk fills up.
- Migration overruns its deadline.

### 18.7. Auditing

Record who approved, who executed, which versions ran, target environment, and rollback/forward-fix decisions while omitting unnecessary sensitive payloads.

## 19. Security and Data Privacy

Migrations access vast datasets and require strict privilege and privacy protections.

### 19.1. Least Privilege

Grant migration identities only required read access on sources and write access on targets—never shared administrator credentials.

### 19.2. Secret Management

Fetch credentials from secret managers or secured vaults. Never embed passwords in migration source, CLI arguments, or logs.

### 19.3. Data Minimization

Pass only needed fields into transforms. Never dump full records into diagnostics.

### 19.4. Encryption

Protect sensitive data in transit and at rest, applying identical policies to exports, snapshots, and staging stores.

### 19.5. Retention

Enforce explicit retention policies on old data copies, quarantine stores, and backups so migrations do not leave personal data scattered indefinitely.

### 19.6. Tenant Isolation

Per-tenant migrations must enforce tenant scoping at host or database boundaries rather than trusting tenant IDs from DSL inputs.

## 20. Complete Example: Upgrading `Order` Schema from v1 to v2

Suppose `Order` v1 stores customer codes as `String`, totals without currency, and shipping addresses as a single text field.

### 20.1. Schema v1

~~~text
schema Order version 1 {
  id: String
  customerCode: String
  total: Decimal
  shippingAddress: String?
}
~~~

### 20.2. Schema v2

~~~text
schema Order version 2 {
  id: OrderId
  customerId: CustomerId
  total: Money
  shippingAddress: Address?
  createdAt: Instant
}
~~~

### 20.3. Transformation Policy

- `id`: parse into `OrderId`; quarantine unparseable records.
- `customerCode`: resolve to `CustomerId` via the customer registry.
- `total`: attach currency from authoritative sources; never guess when currency cannot be determined.
- `shippingAddress`: parse legacy format; retain raw legacy text in a compatibility field or quarantine per policy if unparseable.
- `createdAt`: derive from audit timestamps when present; otherwise use an explicit unknown representation rather than fabricating fake timestamps.

### 20.4. Expand Phase

Add nullable new fields and update applications to read both v1 and v2 schemas. Producers start writing new fields wherever complete data exists.

### 20.5. Backfill

Run batched migrations by ID range. Each batch logs:
- Records read.
- Records converted.
- Records quarantined.
- Checkpoint.
- Duration.

### 20.6. Validation

Verify:
- Every `customerId` points to a valid customer.
- Every `Money` has amount and currency.
- Every address parsed cleanly or carries a legacy marker.
- Record counts reconcile completely.
- Total aggregates by currency match policy.

### 20.7. Switch Reads

Move queries and workflows to `customerId`, `Money`, and `Address`. Monitor fallback reads against legacy fields; never drop old fields while fallbacks remain non-zero.

### 20.8. Contract Phase

Once producers and consumers finish switching, stop dual-writing, wait out the rollback window, and delete `customerCode` and legacy `shippingAddress` in a separate migration.

### 20.9. Migration Record

~~~text
MigrationRun {
  id: "order-v1-v2"
  fromVersion: 1
  toVersion: 2
  status: COMPLETED
  scanned: 1200000
  migrated: 1198500
  quarantined: 1500
}
~~~

Numbers are illustrative. Quarantined records must follow a dedicated remediation process before declaring the dataset fully clean.

## 21. Common Mistakes in Schema Migration

**Changing schemas and deploying all components simultaneously.** Services update asynchronously. Use compatibility windows and phased rollouts.

**Dropping legacy fields too early.** Older consumers or workflows may still depend on them. Measure actual usage and contract only after confirmation.

**Changing types without conversion rules.** Data loses precision or fails parsing. Define rounding, null, and malformed-data policies explicitly.

**Adding required fields without backfilling.** Existing rows violate constraints. Add as nullable, backfill, and enable non-null constraints afterward.

**Using fabricated defaults.** Fake defaults make corrupt data look valid. Separate unknown values from genuine business defaults.

**Non-idempotent migrations.** Retries duplicate or re-transform data. Use stable keys and checkpoints.

**Monolithic transactions.** Prolonged locks and costly rollbacks ensue. Batch migrations whenever intermediate states are safe.

**Ignoring semantics.** Identical types with shifted meaning yield wrong results. Version or rename fields whenever meaning changes.

**Failing to test legacy consumers.** New enums or fields crash old clients. Test the compatibility matrix.

**Omitting migration history.** Teams lose track of what ran and who initiated it. Maintain migration ledgers and checksums.

**Assuming rollback is always possible.** Transformations can discard data. Plan forward recovery and backups beforehand.

**Ignoring active workflows.** New definitions fail reading old context schemas. Pin versions or migrate instances carefully.

**Skipping post-migration data verification.** Job completion proves nothing about correctness. Validate counts, aggregates, references, and invariants.

## 22. Process for Building and Deploying Schema Migrations

Follow this sequence:

1. **Inventory:** locate all dependent schemas, producers, consumers, and artifacts.
2. **Version:** create an immutable new schema version and define compatibility policy.
3. **Classify:** label additive, breaking, type, nullability, and semantic changes.
4. **Design:** specify transformations, defaults, error handling, and data-loss policies.
5. **Plan:** choose expand-and-contract, sequential, or direct migration.
6. **Validate statically:** verify mappings, types, required fields, and dependency graphs.
7. **Test:** run fixtures, compatibility, idempotency, resume, and failure injection tests.
8. **Rehearse:** run against snapshots or production-scale staging.
9. **Deploy expand:** ship compatible schemas and dual-capable applications.
10. **Backfill:** convert data in checkpointed, throttled batches.
11. **Verify:** check invariants, counts, aggregates, and consumer behavior.
12. **Switch:** shift reads and writes to the new schema.
13. **Contract:** drop old fields after the observation period.
14. **Record:** persist migration ledgers, metrics, and audits.

## 23. Conclusion

Schema migration transitions data contracts and dependent components to newer versions. In DSLs, schemas span domain models, queries, APIs, events, databases, artifacts, and workflow contexts. Even a small edit like renaming a field can ripple across numerous producers, consumers, and active instances.

A safe strategy combines immutable versioning, compatibility policies, dependency inventories, explicit transformations, observable execution, and post-migration validation. Expand-and-contract supports incremental rollouts while old and new versions coexist. Large migrations demand batching, checkpoints, idempotency, throttling, and recovery plans. Long-running workflows require pinning definitions or migrating state and context via tested mappings.

Treat every migration as a stateful, lifecycle-governed change with strict data stewardship. Knowing where data originates, how it transforms, which consumers depend on which schemas, and when legacy versions may retire lets a DSL ecosystem evolve while preserving consistency, compatibility, and reliability.
