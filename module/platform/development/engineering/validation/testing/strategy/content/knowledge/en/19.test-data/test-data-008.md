# Versioning Data Alongside Schemas and Applications

A system may deploy multiple application versions simultaneously while database schemas, persisted data, and inter-service contracts are at different versions. This frequently occurs during rolling deployments, independent service updates, background job execution, data migrations, or when maintaining compatibility with legacy clients.

If a team versions only source code without versioning schemas and data, a release may work in test environments yet fail during deployment. A new application may expect a column that does not exist yet; an old application may fail to understand a new enum value; records created by a previous version may lack required fields; or a migration may break an old application version during the transition window.

Versioning data alongside schemas and applications helps teams know which contract each component uses to interpret data, which version combinations are supported, and which rollout sequence is safe. This work covers designing evolvable schemas, managing migrations, creating compatible test data, verifying coexistence of old and new applications, and preparing recovery plans when deployments encounter issues.

The goal is not to force every component onto the same version number. The goal is to define and verify compatibility relationships across versions so changes can be deployed, tested, and operated under control.

## 1. Distinguishing Application, Schema, and Data Versions

Three closely related version types describe different things.

- **Application version:** the version of executable code, services, workers, mobile apps, or business-logic components.
- **Schema version:** the data structure and rules that a component reads or writes, including tables, columns, data types, constraints, indexes, API formats, and event schemas.
- **Data version:** the state, structure, or conventions of stored data or a test dataset at a point in time. It may reflect data created by older applications, migrated data, or data prepared under a specific rule set.

For example, orders application version 3.4 may run against database schema version 12 and read records created across multiple earlier application versions. A test dataset may carry its own version because it holds specific states and structures tailored to particular scenarios.

Do not infer schema version solely from application version. A schema may be upgraded before deploying the new application; multiple application versions may share one schema during transitions; and one application may support multiple schema versions or external contracts.

### Version Model to Record

| Component | Version information to manage | Example |
|---|---|---|
| Application | Build, release, commit, or image | `orders-service 3.4.0` |
| Database | Latest applied migration or schema revision | `db revision 012` |
| API | Endpoint or contract version | `Orders API v2` |
| Events | Schema and payload version | `OrderCreated v3` |
| Test dataset | Fixture, seed, or snapshot version | `order-fixtures 5` |
| Migration job | Script version, rules, and run ID | `customer-backfill 2` |
| Configuration | Configuration version or feature flag set | `config revision 18` |

These version identifiers are examples. Organizations may use migration numbers, hashes, tags, or other identifiers. What matters is identifying the exact component, schema, and data used in a test run or deployment.

## 2. Understanding Version Compatibility Relationships

A version combination is safe only when components can exchange and interpret data according to an agreed contract.

Two common concepts apply:

- **Backward compatibility:** a newer version of a component or schema can still work with data or contracts produced by an older version within a defined scope.
- **Forward compatibility:** an older version can continue operating when encountering newer data or contracts, within the bounds it was designed to ignore or handle.

These concepts depend on the component's role and the direction of change. For instance, adding an optional field to an API response is typically compatible with older consumers if consumers ignore unknown fields. However, changing an existing field's type or altering the meaning of a status can break consumers.

### Compatibility Is Not Just Structure

Two schemas may share identical field names yet differ in meaning. An `amount` field previously representing whole currency units is later changed to minor units without renaming; data stays syntactically valid, yet the application miscalculates.

When evaluating compatibility, inspect:

- Field names, types, and formats.
- Required/optional rules and default values.
- Business meaning, units, and rounding rules.
- Permitted enum values or statuses.
- Null, missing-value, and empty-value rules.
- Key relationships, constraints, and uniqueness.
- Event ordering, timing, and semantics.
- Access permissions and data protection.
- Ability to read legacy data after transformation.

A structurally compatible change can still break behavior. Therefore, tests must verify both data structure and data meaning.

### Building a Compatibility Matrix

A matrix can document supported version combinations:

| Application | Old schema | New schema | Decision |
|---|---|---|---|
| Old application | Supported | Supported only if verified | Document explicitly in transition plan |
| New application | Supported only if compatibility mechanisms exist | Supported | Target combination |
| Old worker | Needs verification | Needs verification | Do not assume compatibility |
| New worker | Needs verification | Needs verification | Test separately if deployed independently |

There is no need to test every theoretical combination. Identify combinations that can actually exist during rollout, rollback, background jobs, and operations. For rolling deployments, at minimum examine the window when old and new applications run simultaneously against the same schema.

## 3. Managing Schema Changes Step by Step

Schema changes can affect multiple application versions at once. A common safe pattern is splitting breaking changes into **expand–migrate–contract** phases.

### Expand Phase

Add new structures without breaking the currently running application. Examples:

- Add a new nullable column.
- Add a new table.
- Add an optional field to payloads.
- Create indexes in a database-appropriate way.
- Add capability to read new data while preserving the old read path.

In this phase, the old application must continue operating with the expanded schema. Do not drop or rename old structures immediately.

### Migrate Phase

Transition data and applications to the new representation:

- Backfill legacy data into the new field or table.
- Deploy application versions capable of reading both old and new data.
- Begin writing new data in the new structure.
- Verify consistency between old and new representations during the transition.
- Monitor counts of unmigrated records and migration errors.

Backfill jobs must be resumable after interruption, avoid duplicate processing, and record processed counts. For large datasets, batch work and throttle load instead of locking or updating an entire table in one long operation.

### Contract Phase

Remove old structures only after confirming no application, worker, report, or process still uses them.

Steps may include:

- Confirming every running instance has switched to the new structure.
- Stopping writes to the old field.
- Monitoring to confirm zero reads remain.
- Saving necessary evidence and backups.
- Dropping old fields, tables, or contracts in a separate change.
- Running tests confirming applications and background jobs still work.

The contract phase is usually a breaking change. Deploy it only after migration is complete and zero legacy consumers remain.

## 4. Example: Changing How Customer Names Are Stored

Suppose the current schema stores customer names in a single `full_name` field. The product wants to split it into `given_name` and `family_name` to support more flexible search and display.

A direct change deleting `full_name` and adding two new fields can crash running applications. Instead, execute in steps:

### Step 1: Expand Schema

Add `given_name` and `family_name`, initially nullable or with suitable defaults. Keep `full_name` so old applications continue reading and writing.

### Step 2: Deploy Compatible Application

Deploy a version that reads the new data when present while handling legacy records. During transition, decide how writes work so old and new representations do not diverge. If dual-writing, synchronization rules must be explicitly defined and tested.

### Step 3: Migrate Legacy Data

Backfill `given_name` and `family_name` from `full_name` per agreed rules. Names may have multiple components or defy simple split logic, so handle ambiguous cases and flag records needing review.

### Step 4: Verify and Switch Fully

Compare record counts, inspect missing data, sample complex cases, and verify the new application depends solely on the new representation. Monitor logs or metrics to catch any reads of `full_name`.

### Step 5: Contract Schema

Only after confirming no application or job reads/writes `full_name`, consider removing the old field. This requires a separate migration and an appropriate recovery plan.

This example shows a migration is not just an `ALTER TABLE` statement. It is a coordinated process across schemas, applications, data, consumers, and deployment plans.

## 5. Managing Migrations as Part of the Application Lifecycle

A migration is a versioned change to structure or data. Every migration should be managed as a release artifact with an identifier, ordering, content, execution preconditions, and applied evidence.

A migration may:

- Create or alter tables, columns, indexes, and constraints.
- Transform or normalize data.
- Create required reference data.
- Change types, units, or representations.
- Remove unused structures.

### Migration Design Principles

- Has a unique identifier and clear ordering.
- Can determine whether the migration has already run.
- Can be re-run safely or detect applied status.
- Avoids destructive data operations without a plan.
- Is tested on data of representative scale and shape.
- Includes logging, metrics, and failure detection.
- Has estimated duration and impact on locks, load, or storage.
- Has a recovery or roll-forward plan.
- Is tied to compatible application and schema versions.

Not every migration can be rolled back via a reverse migration. Once lossy data transformations or field deletions occur, recovery may require backups, change logs, or forward-fixing migrations. Assess recoverability before running migrations in critical environments.

### Idempotent / Safely Repeatable Migrations

A job may halt partway through. When re-run, it must not corrupt data or create duplicate records. Use unique keys, conditional updates, progress-tracking tables, or checkpoints.

Illustrative SQL example:

~~~sql
UPDATE customers
SET normalized_email = LOWER(TRIM(email))
WHERE normalized_email IS NULL
  AND email IS NOT NULL;
~~~

The `WHERE` clause ensures subsequent runs process only unconverted records. In real systems, account for concurrent updates, triggers, transactions, locks, and how applications write data while backfills run.

### High-Volume Data Migrations

For large tables, consider:

- Batching by key or data range.
- Rate-limiting to reduce system load.
- Recording checkpoints after each batch.
- Tracking success and failure counts.
- Handling failed records separately instead of halting everything if policy allows.
- Checking newly created data written while the migration is running.
- Ensuring the job can resume after interruption.

A technically successful migration does not prove data was transformed accurately. Include post-condition checks such as row counts, total values, relationships, null counts, and business invariants.

## 6. Versioning API and Event Schemas

Schemas exist outside databases too. APIs, message brokers, exchange files, and events all have data contracts that must evolve.

### Adding New Fields

Adding optional fields is usually lower risk than modifying or removing existing fields. Old consumers can ignore new fields if parsers and contracts allow it. However, if a new field becomes immediately required, old consumers may omit it and be rejected.

### Changing Field Types or Meanings

Changing strings to numbers, altering units, changing timezones, or changing status semantics can break consumers even when field names stay identical. The safe path is typically adding a new field or new contract version, migrating consumers along a roadmap, and then removing the old field.

### New Enum Values

Consumers may assume an enum contains only a fixed set of values. When a producer adds a new status, old consumers may error out or misbehave. Define how consumers handle unrecognized values—such as logging and routing to an unsupported state rather than crashing the whole flow.

### Removing or Renaming Fields

Perform only after confirming all consumers have migrated. For systems with many consumers, maintain an inventory of owners, active versions, and evidence of zero access to the old field.

### Managing Event Schemas

For asynchronous events, manage:

- Event name and version.
- Producer and consumers.
- Payload schema and field semantics.
- Event ID and correlation key.
- Emission timing, ordering, and replayability.
- Compatibility rules and legacy-version support windows.
- Behavior on unknown fields or new enum values.

Events stored in queues or historical stores may be replayed months later. Therefore, deleting old schemas can break new consumers processing historical messages.

## 7. Versioning Test Datasets

Test data also requires version control. A fixture can depend on the schema, business rules, and application state at creation time.

If data structures change without updating fixtures, tests can fail before reaching the behavior under verification. Conversely, if fixtures silently mutate without tracking, test results become hard to reproduce.

### Information to Attach to a Dataset

- Name and version identifier.
- Purpose and scenario groups using it.
- Compatible schema version.
- Related application or contract versions.
- Creation or seeding method.
- Required migrations or transformation steps.
- Input data and inter-record relationships.
- Cleanup or restoration rules.
- Data origin and limitations.
- Owner and update timestamp.

Metadata can live alongside fixtures:

~~~yaml
dataset: order-lifecycle
version: 5
schema_revision: 12
application_compatibility:
  minimum: 3.3
  maximum: 3.x
purpose:
  - order-payment-flow
  - cancellation-regression
created_by: test-data-builder
notes:
  - Uses synthetic customer and payment records
  - Requires the payment sandbox stub
~~~

This is an illustrative format example. Actual structure should follow project conventions. Never put secrets, tokens, or real personal data into metadata or fixtures.

### Controlled Fixture Changes

When schemas change:

1. Identify which fixtures use the old structure.
2. Assess which scenarios depend on changed fields or states.
3. Create a new fixture version or reproducible data migration.
4. Keep the old version if compatibility testing is still needed.
5. Run tests with both old and new data during the transition period.
6. Update metadata, documentation, and owners.
7. Retire old fixtures once no supported scenario needs them.

Do not modify shared fixtures without assessing impact on all tests using them. One default-value change can alter hundreds of scenarios without any change in test code.

## 8. Testing Old and New Applications Sharing One Schema

In rolling deployments, multiple application versions run simultaneously for a period. The schema must support every active version during that window.

Questions to answer:

- Can the old application read the expanded schema?
- Can the new application run before or only after migration?
- Do old background workers keep writing data in the old format?
- Are multiple mobile or desktop versions connecting simultaneously?
- Do batch jobs run during the transition?
- Does application rollback remain compatible with the new schema?
- Can old messages remain in queues after new consumers deploy?

### Version Testing Matrix

Build a matrix of combinations likely to occur:

| Combination | Question to verify |
|---|---|
| Old app + old schema | Does current behavior still pass before migration? |
| Old app + expanded schema | Does the old app ignore new structures and keep working? |
| New app + expanded schema | Does the new app read/write new data accurately? |
| New app + old data | Does the new app handle un-backfilled records? |
| Old app + migrated data | Can the old app still read data during transition? |
| Old worker + new events | Does the worker handle or ignore new fields safely? |
| New worker + historical events | Can the new consumer read old payloads? |
| Rollback version + current schema | Can the rolled-back app continue operating safely? |

Test only combinations relevant to the deployment strategy. If any combination is unsupported, prevent it operationally or document the exclusion condition explicitly.

## 9. Designing Migration and Data Transformation Tests

Migrations must be tested before applying to critical data. Testing should cover post-migration structure, transformed data, and application operability during transition.

### Pre-Migration Checks

- Confirm input schema matches expected version.
- Check whether existing data violates new constraints.
- Count records and identify missing or abnormal data.
- Check storage capacity, execution time, and lock impact.
- Verify backups or recovery options.
- Confirm the migration runs cleanly in an equivalent environment.

### In-Migration Checks

- Monitor progress and processed record counts.
- Test behavior when the job is interrupted.
- Verify re-runs do not create duplicate data.
- Test impact while the application continues reading/writing.
- Monitor errors, processing time, and system load.

### Post-Migration Checks

- Does the schema match expected structure and constraints?
- Are record counts reasonable?
- Are relationships and foreign keys still valid?
- Do converted values follow rules?
- Did total amounts, quantities, or reconciliation metrics shift unexpectedly?
- Do old and new applications behave per the compatibility matrix?
- Do critical queries perform acceptably?

### Testing Migrations on Representative Data

Test data should include:

- Normal records.
- Null or missing fields.
- Boundary and large values.
- Historical data across multiple versions.
- Duplicate or inconsistent records if the system can contain them.
- Unicode characters, date formats, and timezones.
- Cross-table or cross-object relationships.
- Records created or updated while the migration runs.

Representative data uncovers flawed assumptions that a small fixture of clean data would miss.

## 10. Managing Application and Schema Deployment Order

Deployment order is part of compatibility design. A correct migration run at the wrong moment can still bring a system down.

A common sequence for expanding schema changes:

1. Deploy expand migration, preserving old structures.
2. Verify the current application still works.
3. Deploy application version able to read both old and new data.
4. Migrate data in batches and monitor progress.
5. Switch all reads/writes to the new structure.
6. Confirm zero consumers remain on the old structure.
7. Deploy contract migration to drop old structures.
8. Run regression tests and post-deployment verification.

Not every change needs all eight steps. Simple additive changes may take fewer steps. High-volume data or many consumers may require more stages and longer observation windows.

### Monitoring During Rolling Deployments

During rollout, monitor:

- Application versions running on each instance.
- Applied schema revision.
- Ratio of requests or jobs per version.
- Read/write and data parsing errors.
- Unmigrated record counts.
- Consumers still reading legacy fields or events.
- Pending messages in queues.
- Which version background jobs are running on.

Without visibility into active versions, teams struggle to know when it is safe to contract old schemas.

## 11. Planning Rollback and Roll-Forward

Application rollback does not automatically mean schema rollback. A migration may not be safely reversible, especially once data has been transformed or old information deleted.

Distinguish:

- **Application rollback:** reverting executable code to the previous version.
- **Schema rollback:** reverting database structure.
- **Data recovery:** restoring records from backups, logs, or replicas.
- **Roll-forward:** deploying a new fix to repair current state without reverting all data.

### Checking Rollback Feasibility

Before releasing, determine:

- Can the old application run against the current schema?
- Does the new application write data that the old application cannot understand?
- Is the migration reversible without losing information?
- When was the backup taken and has restore been tested?
- Can backfills be paused and resumed later?
- If the schema cannot roll back, what is the roll-forward plan?
- Who holds authority to decide and execute recovery?

### Do Not Assume Reverse Migrations Are Safe

For example, when merging `given_name` and `family_name` into `full_name`, there may be no way to accurately restore original boundaries if name-splitting rules are ambiguous. A reverse migration may yield approximations while losing information.

For destructive changes, preserve old data during the transition window or take verified backups. Define retention periods and protection controls for that data.

## 12. Managing Reference Data and Seed Data

Seed data typically supplies values needed for the application to function, such as roles, status types, categories, currency units, or default configurations.

If seed data is unversioned, test and production environments can hold divergent values. A new application may expect a status code that does not exist yet or misinterpret old reference data.

Ensure you:

- Record which version or migration each seed belongs to.
- Use stable keys rather than relying on mutable display names.
- Make seeds safe to re-run (idempotent).
- Separate mandatory reference data from sample data.
- Never arbitrarily overwrite user-edited data.
- Test old applications when new reference values are added.
- Verify seed data after migrations.

For example, adding an `ORDER_REVIEW` status can impact old consumers assuming only `CREATED`, `PAID`, and `CANCELLED` exist. Test both where statuses are created and everywhere they are read or displayed.

## 13. Managing Schemas and Data in Test Environments

Each environment may have schemas and data at different points in time. This easily happens when a team runs migrations on staging while integration or other test environments have not updated yet.

A reliable test environment must know:

- Which application version is deployed.
- Which schema revision is applied.
- Which fixture set is loaded.
- Which seed migrations have run.
- Which services are mocked or replaced by sandboxes.
- Whether data is created fresh or retained from prior runs.
- How to reset and restore state.
- Who owns the environment and data.

### Creating Reproducible Environments

Automated migrations, versioned seed scripts, containers, or ephemeral environments can build test states. Environment provisioning must yield predictable, repeatable results.

If using snapshots, record schema version, creation timestamp, and post-snapshot changes applied. Do not use old snapshots without knowing whether they are compatible with the current application.

### Preventing Environment Version Drift

Schema drift occurs when environments diverge structurally in unexpected ways. Detect drift by comparing applied migrations, schema metadata, or automated structure checks.

When drift is detected, trace its source and bring the environment back to a managed state. Avoid editing schemas directly in one environment without recording a corresponding migration.

## 14. Designing a Compatibility Test Matrix

A compatibility matrix helps the team choose which version combinations to verify. It should be grounded in actual deployment timelines rather than every imaginable combination.

Example:

| Application | Schema | Dataset | Objective |
|---|---|---|---|
| Current version | Current schema | Current fixture | Baseline before change |
| Current version | Expanded schema | Current fixture | Confirm old app still runs |
| New version | Expanded schema | Old fixture | Confirm reading historical data |
| New version | Expanded schema | New fixture | Confirm target behavior |
| Rollback version | Post-migration schema | Backfilled data | Confirm app rollback capability |
| Old worker | New event schema | New event | Confirm old consumer handles safely |
| New worker | Old event schema | Historical event | Confirm new consumer reads old data |

APIs, brokers, mobile versions, configurations, and external providers can be added. When combinations are numerous, prioritize those present during rollout, rollback, and historical data processing.

### Test Levels in the Matrix

- Unit tests verify conversion rules and data handling logic.
- Migration tests verify structure and post-conditions.
- Contract tests verify producer and consumer compatibility.
- Integration tests verify the application works with real schemas and data.
- System tests verify cross-version journeys if rollout permits them.
- Operational tests verify monitoring, recovery, and migration resumability.

Avoid repeating the exact same assertions at every level. Each level should provide the appropriate type of evidence.

## 15. Comprehensive Example: Changing the Order Total Amount Field

Suppose the system currently has a `total_amount` field storing floating-point values. The team wants to move to a structure with `amount_minor` (integer in minor units) and `currency_code` to eliminate unit and currency ambiguity.

### Risks to Consider

- Old application still reads `total_amount`.
- New application requires `amount_minor` and `currency_code`.
- Historical data may have been rounded differently.
- API consumers may interpret amount in the old unit.
- Reports and reconciliation jobs may continue reading the old field.
- Application rollback may require `total_amount` to be maintained.
- Multi-currency orders cannot have totals arbitrarily summed together.

### Transition Plan

1. Add `amount_minor` and `currency_code`, keeping `total_amount`.
2. Deploy compatible application able to read the new form if present and handle legacy records.
3. Backfill data from `total_amount` per agreed rounding and currency rules.
4. Reconcile record counts, total values, and rounding discrepancies.
5. Switch new application to write and read the new structure.
6. Monitor consumers, reports, and jobs still using `total_amount`.
7. Confirm application rollback feasibility during the transition window.
8. Drop `total_amount` only after zero consumers remain and historical data decisions are settled.

### Required Tests

| Test | Evidence |
|---|---|
| Normal amount conversion | `amount_minor` and `currency_code` are accurate |
| Boundary values and rounding | Rounding rules applied consistently |
| Records missing currency | Handled by rule or flagged for investigation |
| Historical data | New application reads legacy records |
| Old app on expanded schema | No errors when new columns exist |
| New app on expanded schema | Reads and writes new structure accurately |
| Reports and reconciliation | Totals do not drift beyond defined thresholds |
| Application rollback | Old version still reads data during support window |

This example illustrates why data type changes require schema, data, application, and consumer tests. A passing migration alone does not verify correct business outcomes.

## 16. Tracking Progress and Compatibility Evidence

During a transition, the team needs to know what is done and what remains dependent. Track progress with a table:

| Item | Status | Evidence or completion criteria |
|---|---|---|
| Expand migration | Completed | New schema applied and old app still running |
| Compatible app | Completed | Tests against expanded schema pass |
| Backfill | In progress | Progress, errors, and checkpoints monitored |
| Data reconciliation | Pending verification | Counts and values match rules |
| New consumers | Deploying | Contracts and historical events tested |
| Drop old field | Not started | Waiting for confirmation of zero consumers |
| Rollback plan | Tested | Recovery or roll-forward evidence exists |

Status must reflect actual verification. Do not mark a migration done merely because the process finished; verify the data. Do not mark a consumer migrated merely because new code deployed; confirm active versions and zero access to the old contract.

### Linking Evidence to Deployments

Each significant deployment or migration should record:

- Application version.
- Schema revision.
- Dataset or seed version.
- Applied migrations.
- Compatibility test results.
- Reconciliation figures.
- Remaining exceptions or risks.
- Approver and timestamp.

This information supports post-release incident investigation and environment reproduction when needed.

## 17. Common Mistakes

- **Equating application version with schema version:** leads to wrong assumptions about timing and compatibility.
- **Renaming or dropping columns immediately:** old applications may still read or write old structures.
- **Testing only that a migration runs without error:** data may convert wrongly even if SQL succeeds.
- **Not testing legacy data:** the new application may work only on newly created data.
- **Ignoring workers and background jobs:** they may keep using old schemas or events after web apps update.
- **Not versioning fixtures:** test data silently becomes incompatible without clear cause.
- **Non-resumable backfills:** interrupted jobs can create duplicates or skip records.
- **Not testing rolling deployments:** old and new versions may run concurrently and write different data.
- **Assuming app rollback means schema rollback:** converted data may be irreversible.
- **Dropping old schemas too early:** historical consumers, reports, or slow jobs may still depend on them.
- **Not tracking schema drift:** divergent environments make test results unreliable.
- **Not saving version evidence:** hard to reproduce incidents and identify which combination ran.
- **Ignoring business semantics:** schemas can be type-compatible yet incompatible in units or meaning.

## 18. Pre-Change Review Checklist for Schema or Data Changes

Before a change impacting schemas, data, or applications, review:

| Aspect | Question |
|---|---|
| Scope | Which components, apps, and consumers use this data? |
| Versions | What are current app, schema, API, event, and fixture versions? |
| Compatibility | Which version combinations must coexist during rollout? |
| Migration | Does the change expand first, migrate, and contract later? |
| Legacy data | How are historical records read and converted? |
| New data | Can the old app encounter newly written records? |
| Background jobs | Do workers, batches, and consumers use old contracts? |
| Backfill | Can it be batched, resumed, and reconciled? |
| Testing | Are migrations, contracts, and old/new apps tested? |
| Rollback | Can the app roll back? Can schemas and data recover? |
| Observability | Do metrics, logs, and counts show when transition completes? |
| Ownership | Who owns migrations, data, apps, and contract decisions? |

If the answer for a critical risk is unclear, clarify it before deploying breaking changes.

## 19. Versioning Management Plan Template

The following template can be used for a data change:

~~~text
CHANGE NAME:
BUSINESS OBJECTIVE:
COMPONENT SCOPE:

CURRENT VERSIONS:
- Application:
- Schema:
- API / events:
- Dataset / seed:
- Workers / batches:

TARGET VERSIONS:
- Application:
- Schema:
- API / events:
- Dataset / seed:

COMPATIBILITY:
- Old app with expanded schema:
- New app with legacy data:
- Old consumer with new payload:
- New consumer with historical data:
- Unsupported combinations:

PLAN:
1. Expand:
2. Deploy compatible app:
3. Backfill / migrate:
4. Reconcile:
5. Switch consumers:
6. Contract:

TESTING:
- Migration:
- Old and new data:
- Contracts:
- Rolling rollout:
- Rollback / roll-forward:
- Post-deployment verification:

OBSERVABILITY:
- Records migrated:
- Records remaining:
- Read / write errors:
- Consumers still using old structure:

OWNERSHIP:
- Schema owner:
- Data owner:
- Application owner:
- Consumer owner:
- Approver:

REMAINING RISKS:
COMPLETION CRITERIA:
REVIEW DATE:
~~~

Adapt the template to your architecture. For small changes, document inside pull requests or migration docs. For major changes, multiple consumers, or critical data, maintain a dedicated transition plan and stage-by-stage evidence.

## Conclusion

Versioning data alongside schemas and applications is about controlling compatibility throughout development, deployment, and operations. Teams must distinguish application, schema, contract, and dataset versions; identify supported version combinations; design step-by-step migrations; and test both historical and new data.

When fixtures, seeds, schemas, and migrations all have explicit versions and owners, teams can reproduce environments, verify old and new applications, catch conversion bugs early, and make well-grounded rollback or roll-forward decisions. Compatibility evidence should be recorded alongside the application, schema, and data versions of every run so test results remain explainable and reproducible.
