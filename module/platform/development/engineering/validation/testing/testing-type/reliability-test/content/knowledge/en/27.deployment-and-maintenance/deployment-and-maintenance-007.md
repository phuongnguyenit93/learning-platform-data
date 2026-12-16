# Application Rollback When Data Has Changed

## Lesson Objectives

In reliability testing (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), rolling back an application after a faulty deployment can look simple if it only means reverting the binary or container image to the previous version. However, while the new version was active, the application may have altered schemas, written data in a new format, emitted new events, updated indexes, or executed side effects with external systems. In that situation, the old version may fail to read the new data, misinterpret states, or overwrite validly created information.

This lesson explains how to design and test application rollbacks when data has changed. The focus is on distinguishing code rollback from data rollback, assessing compatibility across application versions and schemas, managing forward/reverse migrations, choosing when to halt writes, preserving newly created data, handling events and side effects, and verifying the system after reverting to the previous version. The goal is to restore serviceability without losing valid data, creating inconsistent state, or letting two versions write under conflicting rules.

After this lesson, you will be able to:

- Explain why application rollback is not synonymous with database rollback.
- Evaluate compatibility across code versions, schemas, data, and events.
- Design expand-contract migrations to sustain multi-version operation.
- Distinguish safe rollback, rollback requiring data conversion, and forward-fix.
- Identify conditions requiring halting writes, draining requests, or pausing consumers before rollback.
- Plan protection for data created while the new version was active.
- Test rollback across migrations, events, caches, indexes, and side effects.
- Verify integrity, idempotency, SLI/SLO, and recovery time after rollback.

## 1. Why Is Rollback Complex When Data Has Changed?

A release often changes more than source code. A new version may:

- add, rename, change types of, or drop database columns;
- alter constraints, indexes, or relationships between tables;
- write data in a new format;
- change the semantics of business states;
- emit events with a new schema;
- create files or objects with a new structure;
- alter cache keys or values;
- update search indexes or read models;
- send commands to external systems;
- run background jobs or schedulers producing side effects.

If the new version deploys and reveals bugs, reverting the binary to the old version solves only part of the problem. The old version may start up yet fail to understand the new schema. It may drop new fields, write default values that erase data meaning, or fail queries against a renamed column.

For example, version V1 stores order status as PENDING and CONFIRMED. Version V2 expands to PENDING, CONFIRMED, PARTIALLY_FULFILLED, and CANCEL_REQUESTED. If V2 has written the new statuses, V1 may not understand them. If V1 treats any unknown value as PENDING, it may trigger wrong processing. If V1 rejects the new data, the API may stop serving.

Another example: V2 splits customer_name into first_name and last_name, then stops writing the old column. Upon rolling back V1, old code needs customer_name, but that column is no longer updated. Restoring old code does not restore lost data or reconstruct values properly.

Therefore, rollback must answer three questions:

1. Can the previous application version run against the current schema and data?
2. Is data created by the new version preserved and interpreted accurately?
3. Can side effects that occurred during deployment be reconciled or safely continued?

## 2. Distinguishing Code, Schema, and Data Rollback

Do not use the word "rollback" indiscriminately for every recovery action. Each layer has its own scope and risk.

| Action Type | Contents | Primary Risk |
|---|---|---|
| Application rollback | Revert binary, container image, or artifact to the previous version | Old code is incompatible with current schema or data |
| Configuration rollback | Restore config, feature flags, or routing | Old config does not fit data created by new code |
| Schema rollback | Revert database structure to the old shape | Can lose columns, constraints, or new data |
| Data rollback | Restore snapshot or revert data to an earlier recovery point | Loses valid transactions generated after the snapshot |
| Event rollback/replay | Adjust offsets, replay, or compensate events | Duplicate or skipped side effects |
| External compensation | Undo or adjust operations in external systems | Not all side effects are reversible |

Application rollback is usually the least data-destructive option if the old version remains compatible with the current schema. Schema rollback or data restore requires separate evaluation because it can discard information users created after release.

### 2.1 When Is Application-Only Rollback Enough?

Code-only rollback works when:

- the new schema remains backward compatible with the old version;
- tables and columns needed by the old version still exist;
- new data contains no values that cause old code to misinterpret semantics;
- events and objects created during V2 can still be read by V1 or handled independently;
- configs and feature flags can revert to a compatible state;
- background jobs leave no unreconciled side effects.

This should be the target in release design: enabling reversion to the previous version without restoring the database.

### 2.2 When Is Code Rollback Insufficient?

A data conversion or recovery plan is needed when:

- V2 deleted or overwrote information V1 requires;
- data is encrypted or serialized in a format V1 cannot read;
- new business states have no safe mapping back to old states;
- V2 executed external transactions;
- new events are incompatible with old consumers;
- migrations altered data semantics;
- old code might overwrite new data once it resumes operating.

In these scenarios, you may need a compatibility layer, data backfill, dual-read, forward-fix, compensation, or a dedicated restore plan. Never trigger reverse migrations automatically just because a deployment rolled back.

## 3. Compatibility Matrix Between Application and Data

Before release, know which application versions can run against which schema versions and how they read/write data.

A reference matrix:

| Application | Schema V1 | Expanded Schema V2 | Contracted Schema V3 |
|---|---|---|---|
| App V1 | Supported | Supported only if changes are backward compatible | Unsupported if old columns/formats were removed |
| App V2 | May be supported if code is compatible | Supported | May require upgraded code |
| App V3 | Not necessarily supported | Supported | Supported |

The actual matrix must be grounded in migrations and code behavior. Never infer compatibility solely from the application starting successfully.

### 3.1 Forms of Compatibility

- **Backward compatible schema:** the new schema still satisfies queries and writes from old code.
- **Forward compatible reader:** old readers ignore new fields or unknown values under safe rules.
- **Backward compatible data format:** data written by the new version remains readable by the old version.
- **Event compatibility:** new producers emit events that old consumers still understand or can ignore extended fields on.
- **Configuration compatibility:** old versions can start with current config or converted config.
- **Operational compatibility:** jobs, caches, indexes, and background workers do not produce state the old version cannot handle.

### 3.2 Compatibility Contract

For every change, document:

- first version that produces new data;
- first version that can read that data;
- last version that can write the old format;
- which versions still support the current schema;
- how unknown enum values are handled;
- how nullable or absent fields are handled;
- when old columns or formats may be deleted;
- conditions under which rollback is no longer supported.

This is vital input for go/no-go decisions and the retention window for rollback capability.

## 4. Designing Expand-Contract Migrations

Expand-contract is a multi-step schema evolution strategy allowing old and new code to coexist for a period. It reduces the need for data rollback when a release fails.

### 4.1 Expand Phase

Add new structures without breaking old structures:

- add nullable columns or columns with compatible defaults;
- add new tables;
- add indexes using lock-minimizing techniques;
- add event fields while keeping old fields;
- expand enums or schema readers to accept new values;
- keep old columns without changing read/write behavior yet.

In this phase, the old version must keep working. Test both old code and new code against the expanded schema.

### 4.2 Migrate Phase

Transition data and application incrementally:

1. deploy code able to read both old and new formats;
2. begin writing the new field or dual-writing if needed;
3. backfill legacy data to the new structure in batches;
4. verify counts, checksums, and invariants;
5. switch readers to new data;
6. monitor discrepancies between old and new columns;
7. preserve the ability to revert to the old reader during observation.

Dual-write must be designed carefully because two writes may not be atomic. If one succeeds and the other fails, data diverges. Use outbox, appropriate transactions, or reconciliation mechanisms.

### 4.3 Contract Phase

Remove old structures only after:

- zero old code instances remain;
- zero jobs or consumers read the old format;
- backfill is complete and reconciled;
- zero traffic or clients depend on old fields;
- the rollback window for the old version has closed;
- appropriate backups and recovery plans exist;
- approval is obtained for the breaking change.

Contracting may include dropping old columns, removing dual-writes, deleting adapters, or stopping old event schema emission. This step reduces rollback capability to the old version; execute it as a separate release change.

### 4.4 Example: Renaming a Column

Suppose the initial schema has customer_name and the new version wants display_name.

**Expand:**

~~~sql
ALTER TABLE customer ADD COLUMN display_name VARCHAR(200);
~~~

The new application reads display_name if present, otherwise falls back to customer_name. On writes, it can update both during transition under a consistent rule.

**Migrate:**

~~~sql
UPDATE customer
SET display_name = customer_name
WHERE display_name IS NULL;
~~~

In large environments, backfills should run in batches, with checkpoints and resumability. Afterward, compare record counts and values across both columns.

**Contract:**

Only after all readers switch to display_name and the rollback window ends should you schedule dropping customer_name in a separate migration. Do not bundle the drop into the first release if code rollback capability is still needed.

The SQL above illustrates the idea only; syntax and locking/backfill strategies must match the database engine, table size, and actual load.

## 5. Forward Migrations and Reverse Migrations

Forward migrations move schema or data to a new state. Reverse migrations attempt to return them to the old state. Not every migration can be fully reversed.

### 5.1 Reversible Migrations

For instance, adding a nullable column can usually be dropped if no data needs keeping and no code depends on it. However, if V2 already wrote meaningful data to the new column, dropping it loses data.

A migration is reversible only if both structure and data semantics can be restored. Being able to run DROP COLUMN successfully does not mean data was restored.

### 5.2 Lossy Migrations

The following changes usually cannot be reversed automatically:

- merging multiple fields into one without keeping originals;
- reducing numeric precision or truncating strings;
- deleting old data;
- collapsing multiple statuses into a single shared status;
- encrypting data and discarding old keys;
- changing IDs or relationships without retaining mappings;
- aggregating data such that original individual records cannot be reconstructed.

For lossy changes, keep backups, mappings, or copies of old data before migrating. Without them, schema rollback may recreate the old structure but cannot restore content.

### 5.3 Preconditions for Reverse Migrations

Before running a down migration, verify:

- whether old code genuinely requires the old schema;
- whether newly generated data exists in new columns/tables;
- whether new data has a one-to-one reverse mapping;
- whether any records contain enums or statuses absent from the old schema;
- whether the migration can run online;
- whether writes must be halted or consumers paused;
- whether backups/snapshots and restore points are available;
- whether execution duration fits within RTO.

If new data cannot map back to the old schema without data loss, do not run the reverse migration. Consider keeping the new schema and rolling back code with a compatibility layer or deploying a forward-fix.

## 6. Safe Rollback Strategies

Multiple strategies exist depending on compatibility level and failure nature.

### 6.1 Roll Back Code, Keep New Schema

This is typically the preferred option when schemas are designed backward-compatibly. Revert application artifacts to the previous version while retaining new columns/tables.

Conditions:

- old version ignores new fields or can read the new schema;
- no new data values cause old code to misbehave;
- old code does not delete or overwrite new data;
- new jobs and consumers are stopped or remain compatible;
- configuration is compatible with the old version.

### 6.2 Roll Back Code with a Compatibility Adapter

If old code requires an old format while current data has converted, use an adapter or view to provide a compatible interface. The adapter translates new fields back to the old format while the old version runs.

For instance, a view can expose customer_name by concatenating first_name and last_name. However, verify normalization rules, whitespace, missing names, and international data. Adapters are safe only when mappings preserve required semantics.

### 6.3 Forward-Fix

If schema or data changed in a way that cannot be safely reversed, keep the new version or deploy a patched version. Forward-fix is often suitable when:

- migrations are no longer reversible;
- new data has been created and cannot be discarded;
- old versions do not understand new states;
- rolling back code poses greater data risk than patching the new version.

Forward-fix still requires controlling traffic, migrations, and side effects. Never use this term to skip risk assessment; identify the smallest change that restores user journeys.

### 6.4 Restore Data from Backup

Restoring a snapshot may be necessary when data is corrupted or a migration caused damage. However, restoring brings data back to an earlier point in time, potentially losing valid transactions after the snapshot.

Before restoring:

- identify the recovery point and how much data will be lost;
- save or extract post-snapshot data if possible;
- identify events needing replay;
- reconcile external side effects;
- communicate recovery status and bounds;
- verify RPO/RTO;
- confirm other components can recover to a compatible state.

Never restore an entire database just to roll back code if reverting application artifacts is sufficient.

## 7. Controlling Writes and Background Processing During Rollback

When multiple application versions run concurrently, they may write data under different rules. Before switching versions, determine how writes are controlled.

### 7.1 Halting or Restricting Writes

You may need to:

- pause endpoints that create or update data;
- switch some journeys to read-only;
- drain in-flight requests;
- stop schedulers from dispatching new jobs;
- pause consumers or workers;
- wait for open transactions to finish;
- record operation IDs for ambiguous requests.

Halting the entire system is not always necessary. You can restrict only affected routes, provided no writers keep using the new schema or format in ways the old version cannot understand.

### 7.2 Draining Requests and Transactions

Before swapping binaries:

1. Stop accepting new requests for the rollback scope.
2. Wait for in-flight requests to finish within deadline.
3. Identify timed-out requests that may have committed.
4. Wait for active transactions or safe batches to finish.
5. Record ambiguous operations and feed them into reconciliation.
6. Verify zero writers of the new version remain.
7. Shift routing to the old version per chosen strategy.

Do not kill processes immediately while committing or flushing data unless the incident demands emergency shutdown and a recovery plan exists.

### 7.3 Pausing Consumers and Schedulers

Consumers may be reading new events or writing new schemas. Schedulers may dispatch periodic jobs in a new format. Before rollback, inspect:

- consumer groups and offsets;
- unprocessed events;
- running jobs;
- retry queues and dead-letter queues;
- unpublished outbox entries;
- leases or locks;
- already executed side effects.

After restoring the old version, resume consumers or schedulers only if they are compatible with current events and data. Otherwise, keep them paused and deploy compatible consumers.

## 8. Data Created While the New Version Was Active

The period V2 served traffic before rollback often holds critical data. Inventory changes and decide what to keep, convert, reconcile, or discard per business rules.

### 8.1 Classifying New Data

- New records with schema compatible with V1.
- Records with new fields that V1 can safely ignore.
- Records using enums or statuses unknown to V1.
- Records transformed in a lossy manner.
- New files/objects with new formats or metadata.
- New events emitted to brokers.
- New derived data in caches/search/analytics.
- External transactions executed.
- Pending jobs or side effects.

For each category, log source, count, timestamp, version, and handling plan. Never assume new data is disposable merely because it came from a brief release.

### 8.2 Never Delete Data Just to Make Old Code Run

A dangerous shortcut is deleting new records or values so the old version stops throwing errors. That can destroy user-confirmed transactions.

Instead, consider:

- keeping the new schema and adding an adapter;
- converting with verified mappings;
- quarantining unsupported values;
- keeping affected routes in restricted mode;
- deploying old code patched with read compatibility;
- forward-fixing if safe compatibility is impossible.

If test data genuinely must be purged, verify exact scope and ensure zero real business data is included.

### 8.3 Reconciliation

Reconciliation cross-checks state across applications, databases, brokers, and external systems. It is especially critical when timeouts or rollbacks occur mid-workflow.

For example, with payments:

- list operation IDs sent during V2;
- retrieve external transaction IDs;
- query provider status;
- compare against internal payment records;
- classify transactions as charged, not charged, or unknown;
- update state per rules and never initiate new charges without verification.

Reconciliation must be idempotent, audited, and resumable. Do not rely solely on application logs since logs can be incomplete or written at different times from commits.

## 9. Events, Messages, and Schema Compatibility

Rolling back an application can cause old consumers to receive events emitted by new producers. This is a data compatibility case requiring dedicated verification.

### 9.1 Event Schema Evolution

A new event may:

- add optional fields;
- add enum values;
- rename or change field types;
- alter the meaning of existing fields;
- change partition keys;
- change ordering or emission logic;
- increment schema versions.

Adding optional fields is usually easier to keep compatible than changing meanings or dropping fields. Old consumers must ignore unknown fields and handle new enums safely. If a new enum changes business meaning, never treat it as an old status by default.

### 9.2 Keeping Consumers Compatible

Before rolling back producers/consumers, verify:

- emitted event schema versions;
- events sitting in brokers and retry/DLQ topics;
- whether old consumers can deserialize them;
- how new enum values are handled;
- where offsets are committed;
- which side effects events already produced;
- whether replay creates duplicate side effects.

If old consumers cannot understand new events, keep consumers paused or deploy compatible adapters/consumers. Never reset offsets arbitrarily to dodge errors; doing so can skip valid events.

### 9.3 Outbox, Inbox, and Idempotency

Transactional outbox ties database mutations to events to publish. Inbox or deduplication records help consumers recognize already processed events.

In rollback tests, verify:

- outbox records created by V2 remain readable by the old publisher;
- event IDs do not change on retries;
- old consumers do not apply the same event twice;
- offsets do not advance past committed database state;
- unprocessed events are preserved;
- incompatible events are quarantined with evidence.

## 10. Caches, Search Indexes, and File Formats

Databases are not the only layer impacted by rollbacks. Caches and derived data stores can also hold new formats.

### 10.1 Cache Keys and Values

V2 may change cache keys, value structures, or TTL calculations. V1 may misparse new values or miss old keys.

Risk mitigations:

- version cache namespaces;
- keep compatible readers during transition;
- invalidate new caches on rollback if safe regeneration is possible;
- prevent V1 from overwriting new values in old formats;
- warm caches under controlled load;
- verify freshness and source data.

Never wipe a cache blindly if it holds non-reconstructible state such as sessions, locks, or tokens.

### 10.2 Search Indexes and Read Models

If V2 changed mappings or document schemas, V1 may fail to query the new index. You may need to keep the old index, build a versioned index behind an alias switch, or rebuild from the primary source.

On rollback:

- determine where index aliases currently point;
- inspect documents written during V2;
- verify V1 can read current mappings;
- rebuild or switch aliases back to a compatible index if needed;
- do not delete the new index before confirming data can be regenerated.

### 10.3 File and Object Formats

V2 may write files in a new format or with new metadata. V1 needs a compatible parser or adapter. Otherwise, files must be converted or retained and handled by a compatible new service.

Verify checksums, versions, encryption keys, metadata, and readability. Never overwrite new objects with old versions solely to restore format.

## 11. Deployment Strategies to Reduce Rollback Risk

The best way to make rollback safe is designing releases so the previous version remains runnable over a transition window.

### 11.1 Blue-Green Deployment

Two environments are prepared in parallel. Traffic cuts over from blue to green after checks. If issues appear, routing can switch back to blue.

However, blue must remain compatible with the database and data created by green. Blue-green does not automatically solve schema compatibility. Use expand-contract and test green-written data before treating routing rollback as safe.

### 11.2 Canary Deployment

Only a small percentage of traffic goes to the new version. Monitor SLI/SLO, error rates, latency, data, and side effects. If issues arise, halt expansion or shift traffic back to the old version.

Canary narrows the scope of affected data without eliminating risk. Some operations can be irreversible even when serving a small fraction of users.

### 11.3 Feature Flags

Feature flags decouple code deployment from feature activation. If a new feature fails, the flag can be turned off without rolling back the entire binary.

However, turning off a flag does not undo data written while the flag was active. Verify:

- whether the flag halts all new write paths;
- whether already created data can be read by old code paths;
- whether in-flight jobs or emitted events continue;
- whether the flag is checked in both APIs and workers;
- whether flag values sync across instances.

### 11.4 Rolling Deployment and Mixed-Version Operation

In rolling deployments, V1 and V2 run concurrently. Schemas and events must remain compatible with both during transition. Test both V1 reading V2-written data and V2 reading V1-written data.

Never run a contract migration while V1 instances still exist. Track instance, worker, and consumer counts by version before removing old structures.

## 12. Controlled Rollback Procedure

A reference procedure requires gates and evidence at each step.

### Phase A — Scope Identification

1. Confirm the failing release and version.
2. Identify affected journeys, tenants, regions, and components.
3. Identify executed migrations and current schema state.
4. Inventory data, events, and side effects created since V2 started.
5. Evaluate whether the previous version is compatible with current schema and data.
6. Choose application rollback, compatibility adapter, forward-fix, or data restore.
7. Identify approvers and stop conditions.

### Phase B — Protecting Current State

1. Record release ID, config version, and migration version.
2. Record transaction IDs and ambiguous operations.
3. Confirm backups/restore points if needed.
4. Pause schedulers and consumers that could produce incompatible side effects.
5. Drain requests or restrict writes on the affected scope.
6. Reconcile in-flight or timed-out transactions.
7. Verify zero V2 writers remain outside the defined scope.

### Phase C — Switching Application

1. Prepare V1 artifacts with verified checksums and release provenance.
2. Confirm configs, secrets, and runtimes are compatible with V1.
3. Shift traffic per chosen strategy.
4. Start V1 and verify readiness.
5. Run read smoke tests first, then writes using reconcilable test data.
6. Monitor schema, query, serialization, and event consumer errors.
7. Open full writes only when compatibility gates pass.

### Phase D — Handling Data and Pending Work

1. Retain the new schema if still compatible.
2. Run adapters or backfills if needed.
3. Reconcile transactions and side effects created during V2.
4. Identify resumable events, jobs, and messages.
5. Invalidate or rebuild caches/indexes if needed.
6. Resume consumers in batches with bounded concurrency.
7. Verify zero duplicate, lost, or orphaned data.

### Phase E — Confirming Recovery

1. Run end-to-end tests for priority journeys.
2. Check SLI/SLO and error budgets.
3. Check database constraints, indexes, and business invariants.
4. Reconcile events and external transactions.
5. Monitor queues, retries, and latency post-rollback.
6. Record actual RTO and impacted data.
7. Retain evidence and disposition decisions for any remainder.

Do not delete the new schema or recovery backups immediately after V1 comes back up. Retain them per retention policy and observation windows for investigation or re-advancing if late issues emerge.

## 13. Designing Rollback Test Scenarios

Each test must state before/after versions, migrations, created data, side effects, compatibility criteria, and evidence. Do not test merely that deployment tooling flips an image tag back.

| Scenario | Condition | Outcome to Verify |
|---|---|---|
| Rollback after additive migration | V2 adds nullable column and keeps old column | V1 starts and reads/writes properly with the new schema |
| Rollback after backfill | Data copied to new column | V1 reads data with zero loss; both columns stay aligned |
| Rollback after new enum | V2 wrote statuses unknown to V1 | V1 handles safely or gate blocks rollback |
| Rollback after destructive migration | Old column was dropped | Do not assume V1 runs; choose adapter, forward-fix, or restore |
| Rollback after new event schema | Broker holds V2 events | Consumer V1 reads them or events are safely held/converted |
| Rollback with running job | Worker V2 created partial side effects | Job resumes/reconciles without duplicates |
| Rollback after payment timeout | Provider may have processed | External transaction reconciled before retry |
| Rollback cache/index | Values or mappings changed | V1 reads no corrupted data; cache/index rebuilt or versioned |
| Mixed-version deployment | V1 and V2 run concurrently | Both read/write data compatibly |
| Rollback after heavy V2 writes | Valid user data exists | Zero data discarded merely to restore V1 code |

### 13.1 Testing Rollback After Additive Migration

1. Deploy V1 and write baseline data.
2. Run migration adding new column while keeping old column.
3. Deploy V2 and write both fields per policy.
4. Verify backfill and consistency.
5. Generate representative traffic.
6. Roll code back to V1 while keeping the schema.
7. Verify V1 reads and writes properly.
8. Compare data before and after rollback.
9. Verify V2-created records are neither lost nor misinterpreted.

### 13.2 Testing Rollback When New Data Is Incompatible

1. Create schema/test fixtures with new enums or formats.
2. Let V2 write several records.
3. Verify V1 does not support the new values.
4. Run the compatibility gate.
5. Verify the system does not automatically route V1 traffic onto incompatible data.
6. Test an adapter or forward-fix in the test environment.
7. Verify mappings are lossless.
8. Reconcile data and side effects.

The expected outcome may be an intentional rollback block. A pipeline that refuses a dangerous rollback is behaving correctly.

### 13.3 Testing Mixed-Version and Rolling Rollback

During traffic transitions, V1 and V2 may coexist. Test:

- V1 reading V2-created records;
- V2 reading V1-created records;
- both versions updating the same record;
- events emitted from both versions;
- workers and schedulers enforcing single ownership for side effects;
- consistent configs and feature flags;
- old version not stripping new fields or writing defaults that lose data.

## 14. Pass Criteria and Evidence

A rollback passes only when the application serves accurately against current data and side effects are controlled.

### 14.1 Technical Criteria

- Old artifact matches expected checksum and version.
- Configs, secrets, and runtimes are compatible.
- Database schema suffered no unplanned alterations.
- V1 reads/writes current data per compatibility contract.
- Migrations lose no data that must be retained.
- Consumers and workers handle events with proper schemas/offsets.
- Caches and indexes serve no corrupt data.
- Zero V2 instances or unintended writers keep writing.

### 14.2 Business Criteria

- Confirmed pre-rollback transactions remain intact.
- Data created by V2 is preserved or accurately converted.
- Zero duplicate transactions or side effects.
- UNKNOWN states are reconciled.
- Users never see false success statuses.
- Critical journeys meet SLI/SLO post-rollback.
- Background tasks resume or are quarantined per policy.

### 14.3 Evidence to Retain

| Category | Evidence |
|---|---|
| Release | Release ID, artifact digest, config version, deploy/rollback timestamps |
| Schema | Migration version, schema diff, compatibility matrix |
| Data | Record counts, checksums, business invariants, mapping/backfill results |
| Runtime | Instance versions, readiness, error rates, startup logs |
| Traffic | Routing, canary percentages, write pause/drain timeline |
| Messaging | Event schemas, offsets, consumer groups, replay/DLQ |
| Side effects | External transaction IDs, idempotency key references, reconciliation |
| Performance | p95/p99, throughput, queues, connection pools |
| Recovery | RTO, RPO, timestamp SLI recovered, gate decisions |

Logs need correlation IDs or operation IDs linking deployments, database transactions, and external calls. Never store credentials, tokens, or sensitive payloads in evidence.

## 15. Measuring RTO, RPO, and Data Impact

Rollback RTO is not just binary swap time. Measure from problem detection until business journeys regain serviceability criteria.

Milestones to measure:

- release defect detected;
- rollback decided;
- writes halted or restricted;
- requests drained and workers paused;
- traffic shifted;
- old version ready;
- compatibility tests passed;
- consumers/jobs resumed;
- reconciliation completed;
- SLI/SLO back on target.

RPO must assess what data was written while the new version ran and what data was preserved. If rolling back code only while preserving schema/data, RPO may be unaffected. If restoring a snapshot, identify every post-snapshot transaction and replay/reconciliation feasibility.

A report must distinguish:

- lost data;
- data requiring backfill;
- data requiring conversion;
- transactions requiring reconciliation;
- events requiring replay;
- irreversible side effects;
- data preserved intact and verified.

Never report RPO as 0 merely because the database stayed up. Prove every confirmed transaction is in a recovered state.

## 16. Common Pitfalls

- **Rolling back binary and assuming recovery:** schemas and data may be incompatible. Check compatibility before opening traffic.
- **Running down migrations immediately after rollback:** can wipe new data. Evaluate contents and mappings first.
- **Treating add-column migrations as always safe:** defaults, constraints, locks, and old-code writes can still fail. Test on realistic schemas.
- **Deleting new enums or records so V1 runs:** loses valid business state. Use adapters, mappings, or forward-fix.
- **Ignoring emitted events:** old consumers may fail on new events. Check schemas, offsets, and replay.
- **Not stopping V2 writers:** V1 and V2 write under conflicting rules, diverging data after cutover.
- **Not draining requests:** active transactions can commit after rollback starts. Track in-flight requests and ambiguous operations.
- **Toggling off a feature flag and assuming data reverted:** flags do not undo already committed side effects.
- **Retrying unknown transactions blindly:** can double-charge or double-order. Reconcile via external references before retrying.
- **Restoring snapshots just to roll back code:** can lose valid post-snapshot data. Restore only for data corruption with a replay plan.
- **Ignoring caches/indexes/file formats:** old code may read or fail on derived formats.
- **Testing only startup:** app may start while queries or business logic fail. Run end-to-end and invariant checks.
- **Not retaining evidence:** hard to tell what data changed and whether rollback lost data. Save migrations, timelines, and reconciliation results.

## 17. Completion Checklist

Before concluding that application rollback when data has changed is safe, confirm:

- [ ] Release, migrations, and impacted data scope are identified.
- [ ] Compatibility matrix across application versions and schema/data versions exists.
- [ ] Code, config, schema, data, and event rollbacks are distinguished.
- [ ] Migrations follow expand-contract where multi-version support is needed.
- [ ] Irreversible migrations are identified with data plans.
- [ ] Decisions to keep new schema, use adapters, forward-fix, or restore are justified.
- [ ] Requests, transactions, consumers, workers, and schedulers are drained/paused properly.
- [ ] V2 writers stopped before V1 receives writes.
- [ ] Data created during V2 is preserved or reconciled.
- [ ] Event schemas, offsets, outbox/inbox, and idempotency are verified.
- [ ] Caches, search indexes, and object formats are compatible or rebuilt.
- [ ] External side effects are reconciled prior to retries.
- [ ] V1 passes readiness, compatibility tests, and end-to-end tests.
- [ ] Constraints, indexes, checksums, and business invariants are valid.
- [ ] SLI/SLO, RTO, and RPO are measured post-rollback.
- [ ] Report archives artifacts, migrations, timelines, data, and disposition decisions.

## Conclusion

Rolling back an application after data has changed is a compatibility and state-preservation challenge, not just reverting a binary. Designing expand-contract migrations, keeping schemas compatible during the rollback window, controlling writers and background processing, and reconciling events and side effects reduce data-loss risk. Only when code rollback is verified against current data, ambiguous transactions are resolved, and business journeys pass recovery gates can teams confirm the system has safely recovered.
