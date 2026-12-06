# Expand, Migrate, and Contract Pattern (Expand-Contract)

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, a deployment can change both application code and the structure and storage of data. A new application release may need to add columns, change formats, split tables, or migrate data to a different model. These changes must be coordinated with the rollout process because for a period of time, multiple application versions may run simultaneously and access the same database.

The **expand-contract** pattern divides a data change into compatible phases. First, the system expands the schema in a way that still allows the old version to operate. Next, the application gradually transitions to the new structure while data is backfilled and verified. Finally, once no components depend on the old structure anymore, the team contracts the schema by removing unused parts.

This approach avoids requiring all application instances and the database to change simultaneously. It is especially useful for rolling deployments, canary releases, blue-green deployments, and systems where multiple services or workers share a schema.

After this lesson, learners will be able to:

- Explain why schema changes must be compatible with multiple application versions.
- Distinguish the expand, data migration, cutover, and contract phases.
- Design controlled dual-read or dual-write flows during the transition phase.
- Backfill data in batches with retry capability and checkpoint resumption.
- Verify completeness, consistency, and readability of new data before cutover.
- Plan rollbacks or roll-forwards, and manage locks and migrations in deployment pipelines.

## 1. Data Changes Are Part of a Release

An application change often comes with data changes. For example, a new version needs to add a payment status field, rename a customer column, normalize addresses, or move large data into a separate table. If the schema changes incompatibly, the old version can fail even when the old artifact runs normally.

In a rolling deployment, old and new versions typically coexist for a period. Background workers, cron jobs, consumers, and other services may also access the same database. Therefore, the schema during the transition must support all active versions.

| Component | Can Coexist During Rollout | Requirement to Guarantee |
|---|---|---|
| Old application version | Yes | Can still read/write the schema after the expand step |
| New application version | Yes | Operates properly even when new data is not yet backfilled |
| Old background workers | Yes | Do not overwrite or misinterpret new data |
| New background workers | Yes | Can process both old and converted records |
| Migration job | Can run alongside the application | Has checkpoints, load throttling, and retry capability |
| Consumers or dependent services | Yes | Data contracts are not broken during transition |

Thus, a migration should not be treated as a standalone SQL command executed before or after deployment. It is part of the release plan, requiring defined ordering, compatibility, observability, and recovery.

## 2. The Expand-Contract Principle

Expand-contract breaks a breaking change into multiple small changes, each keeping the system operational.

<box>
  <title>Transition Sequence</title>
</box>

~~~mermaid
flowchart LR
    A["Old schema"] --> B["Expand: add new structure"]
    B --> C["Application compatible with both old and new"]
    C --> D["Backfill and verify data"]
    D --> E["Cutover: read/write using new structure"]
    E --> F["Contract: remove old structure"]
    F --> G["Final new schema"]
~~~

Main phases:

1. **Expand:** add new columns, tables, indexes, or structures in a way that does not stop the current version from working.
2. **Compatibility release:** deploy an application capable of working with both the old and new schemas.
3. **Data migration:** backfill or convert existing data in batches.
4. **Validation:** verify that the new data is complete and accurate before switching read paths.
5. **Cutover:** switch the application to read/write the new structure and monitor results.
6. **Contract:** only after no consumers depend on the old structure, remove the old columns, tables, or legacy logic.

Not every change needs dual-writes or backfills. If only adding a nullable column with no need to convert existing data, the workflow can be shorter. However, the compatibility principle during the rollout window still must be upheld.

## 3. Version and Schema Compatibility Matrix

Before writing a migration, build a matrix showing which schema states each application version can work with.

| Application Version | Old Schema | Expanded Schema | Contracted Schema |
|---|---|---|---|
| Current V1 | Supported | Must remain supported | No longer allowed to run |
| Compatible V2 | May be supported | Supported | May be supported |
| Post-cutover V3 | Not necessarily | Supported | Supported |
| Old worker or consumer | Supported | Must be tested | No longer allowed to run |

The actual matrix depends on the type of change. When adding a new column, V1 usually continues working if the column is nullable or has an appropriate default. When dropping an old column, V1 will fail if it still accesses that column. Therefore, contract is only executed once confirmed that no instances, jobs, consumers, or operational tools still need the old schema.

An important question is: if the rollout stops partway through, is the current database state still compatible with running versions? If the answer is no, the plan must be revised before release.

## 4. Expand Phase: Adding Structures Compatibly

Expand creates the new structure while keeping the old structure intact. The goal is for the schema to serve both the current application and the next compatible version.

Common operations:

- Adding nullable columns.
- Adding new tables without dropping old tables.
- Adding indexes online or concurrently if supported by the database.
- Adding enum values or new statuses that old consumers can ignore.
- Adding views or compatibility layers.
- Adding constraints initially in check/unvalidated mode or verifying data first, then enforcing later.

For example, the `orders` table currently has a `customer_name` column. The new version wants to use `display_name`. The expand phase adds `display_name` while keeping `customer_name`:

~~~sql
ALTER TABLE orders
ADD COLUMN display_name VARCHAR(200);
~~~

This is an illustrative SQL example. How columns are added, locking impact, and whether defaults can be used depend on the specific database engine and version. For large tables, inspect lock duration, DDL execution time, and workload impact before running in production.

Key principles:

1. Add the new structure before the new application depends on it.
2. Avoid dropping or renaming the old structure in the same release as the expand step.
3. Evaluate lock impact, index builds, replication lag, and long-running transactions.
4. Run migrations with observability, timeouts, and an abort mechanism.
5. Verify the schema after migration before continuing the rollout.

Expand should be designed to be safe on re-runs or backed by a migration history table to track completed operations. Do not repeatedly execute a column-add command without checking state if the database does not support idempotency for that statement.

## 5. Deploying the Compatible Application Version

After the new schema is expanded, deploy an application version that can work with both old and new structures. This is the compatibility release.

For example, V2 can:

- Read `display_name` if a value exists, and use `customer_name` otherwise.
- Write both fields during the transition if V1 must remain operational.
- Not require all records to be backfilled immediately.
- Handle unconverted records according to a clear rule.
- Not delete or overwrite old data before validating new data.

The compatible application must function properly in every expected transition state. Test at least:

- V1 running against the expanded schema.
- V2 running against the expanded schema with un-backfilled data.
- V1 and V2 running concurrently during a rolling deployment.
- V2 reading both backfilled and un-backfilled records.
- Old and new workers processing data concurrently if there is an overlap period.

If a single version compatible with both schemas cannot be deployed, use an adapter step or intermediate release. Do not jump directly from the old schema to the new schema while the application is still rolling out incrementally.

## 6. Dual-Write and Dual-Read During Transition

When data is moving from an old field or table to a new structure, the application may need to read or write in both places for a period.

**Dual-write** writes changes to both old and new structures. It allows the old version to continue reading old data while the new version uses new data.

**Dual-read** reads from the new structure first, falling back to the old structure when new data is absent or invalid.

Example dual-read logic:

~~~text
if display_name exists and is valid:
    return display_name
else:
    return customer_name
~~~

Example dual-write within the same database transaction:

~~~sql
BEGIN;

UPDATE orders
SET customer_name = :name,
    display_name = :name
WHERE id = :order_id;

COMMIT;
~~~

A single transaction only guarantees atomicity when both writes reside in the same database engine and transaction boundary. When writing to two databases or calling an external service, you cannot assume both operations will succeed together. In such cases, transactional outbox, event-driven synchronization, retries, and reconciliation are needed.

Dual-write carries several risks:

- One write branch succeeds while the other fails if they are not in the same transaction.
- Two application versions may write different values to the two fields.
- Backfill may overwrite newer data if not properly conditioned.
- Increased write operations and database pressure.
- Difficulty determining which field is the source of truth during transition.

Therefore, define the source of truth, synchronization rules, precedence, and when to stop dual-writing. Do not keep dual-writes longer than necessary.

## 7. Batch Data Backfilling

Backfilling is the process of populating or converting existing data from the old structure to the new structure. For large tables, do not default to running a massive single transaction, as it can hold locks for a long time, generate huge transaction logs, increase replication lag, or degrade production queries.

A safe backfill workflow typically:

1. Selects record ranges by primary key or partition.
2. Processes a bounded batch.
3. Only updates unconverted records or records with a lower version.
4. Commits each batch independently.
5. Saves a checkpoint after the batch succeeds.
6. Monitors throughput, errors, locks, and replication lag.
7. Resumes from the checkpoint if the job stops.
8. Can be re-run without causing divergence.

Example pseudocode:

~~~text
checkpoint = load_checkpoint(job_id)

while has_more_records:
    batch = fetch_records_after(checkpoint, batch_size)

    for record in batch:
        transformed = convert(record.customer_name)

        update orders
           set display_name = transformed
         where id = record.id
           and display_name is null

    commit_batch()
    checkpoint = batch.last_id
    save_checkpoint(job_id, checkpoint)
~~~

The update condition prevents overwriting `display_name` values written by the new application after the backfill started. In practice, contention between writers and backfill must be handled more carefully, potentially using `updated_at`, row versions, or compare-and-set rules.

Key considerations:

- Batch size must be small enough to minimize locks and transaction duration.
- Include throttling to cap CPU, I/O, and replication lag.
- Support pause/resume when production load increases.
- Backfill must be idempotent or use checkpoints and deduplication.
- Track counts of records read, updated, skipped, and failed.
- If data changes continuously, include a strategy to catch up on changes made during backfill.

Backfills should not run silently. They are production workloads requiring dashboards, alerts, owners, and resource limits just like other critical jobs.

## 8. Synchronizing Changes Occurring During Backfill

While the backfill scans old data, the application may still create or update records. Without a synchronization mechanism, a record could be overwritten by the backfill with an old value after a user just updated it with a new value.

Common strategies:

- **Dual-write:** the application writes both structures within the same transaction if possible.
- **Change Data Capture (CDC):** captures changes made during execution and applies them to the new structure.
- **Updated-at/version check:** only backfill if the record has not changed since it was read.
- **Short write pause:** temporarily pause writes during a controlled window if business requirements allow.
- **Reconciliation pass:** run a post-backfill comparison pass to find missing or divergent records.

For example, the backfill reads `customer_name` of order 100 as "An". Meanwhile, the user updates the name to "Bình" and the new application writes `display_name` as "Bình". If the backfill subsequently overwrites `display_name` with "An", the new data is lost. Updating only when `display_name` is still null avoids this specific case, but does not solve every data model. If the new value can legitimately be null or multiple attributes need syncing, a reliable version or timestamp is required.

CDC can help catch up on continuous changes, but event ordering, replay capability, schema evolution, and duplicate handling must be verified. CDC does not automatically resolve logical conflicts between two writers.

## 9. Verifying Data Before Cutover

Do not switch all read traffic to the new structure merely because the backfill job reported completion. Data must be checked for both volume and content.

Common checks:

- Count of records needing conversion versus records having new values.
- Count of records still missing or holding invalid values.
- Checksum or hash comparisons by partition.
- Business query result comparisons between old and new structures.
- Verification of unique constraints, foreign keys, and data relationships.
- Edge-case checks such as nulls, Unicode, long strings, or unusual legacy values.
- Reconciliation of aggregates such as total amounts, order counts, or status counts by group.
- Monitoring CDC lag and confirming no unapplied events remain.

Example query to count missing records:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE display_name IS NULL;
~~~

This query is only meaningful if `display_name` must have a value for all records in scope. If null is valid, filter according to appropriate business criteria.

Shadow reads can be used: the application reads old data to return results to users while reading the new structure in the background for comparison without using the new result for responses. Limit load and ensure shadow queries do not overload the database.

Cutover should only begin when data criteria pass, discrepancies are explained, and the data owner approves.

## 10. Cutover: Switching to the New Structure

Cutover is the point when the application shifts its primary read or write source to the new structure. This is a behavioral change requiring release gates and observability.

A possible sequence:

1. Confirm backfill and reconciliation are complete.
2. Verify no missing records remain outside acceptable scope.
3. Enable reading from the new structure for a cohort or percentage of traffic.
4. Compare metrics and business results against the old read path.
5. Gradually expand to all traffic.
6. Shift the source of truth to the new structure if required by the design.
7. Monitor for a period before contracting.

Feature flags can control read or write paths, but must include fallbacks and auditing. When switching read sources, remember that some instances may still run old revisions. If some instances read old and some read new, data must remain consistent throughout the overlap phase.

Do not cut over and contract in the same step without a verification period. Keeping the old structure a little longer makes application recovery easier, provided retaining it introduces no data or security risks.

## 11. Contract: Removing the Old Structure

Contract is the phase of shrinking the schema after verifying all consumers have moved to the new structure. Operations may include:

- Dropping old columns.
- Dropping unused tables or views.
- Dropping redundant indexes.
- Removing dual-write and fallback logic.
- Removing compatibility code.
- Enforcing new constraints.
- Revoking permissions or jobs that only served the old migration.

Contract is usually harder to reverse than expand. Before executing, verify:

1. No old application versions remain running.
2. No workers, cron jobs, reports, or operational scripts access the old structure.
3. No external consumers depend on the old schema.
4. Backfill and reconciliation pass acceptance criteria.
5. The new source of truth is confirmed.
6. Appropriate backups or recovery options exist.
7. DDL has a plan for handling locks and execution duration.

If uncontrolled or unverified consumers exist, delay contraction. Keeping the old structure for an extra release is usually less risky than dropping it too early.

## 12. Managing Locks, Transactions, and Production Impact

DDL and backfills can directly affect traffic. An `ALTER TABLE` command may require locks; index builds can consume I/O; long transactions can retain old row versions and bloat storage; large migrations can increase replication lag.

Before running a migration, assess:

- Database lock types and lock hold duration.
- Table size and record count.
- Impact on query plans and indexes.
- Transaction duration and transaction log volume.
- Replication lag and failover readiness.
- Connection limits and background load.
- Timeout, cancellation, and retry mechanisms.
- Behavior if the migration is interrupted partway.

Do not assume all DDL is online or that all databases share identical semantics. Some systems support concurrent index creation or online schema changes; some operations can still lock tables or block queries. Check documentation for the exact database engine and test on a representative data copy.

Migrations should have clear history, identifiers, checksums, or versions. A migration that has already succeeded should not be edited directly in the repository in a way that mismatches deployment history. New changes should be expressed as subsequent migrations.

## 13. Rollback and Roll-Forward in Data Changes

Not every migration is reversible. Dropping columns or merging data can lose information; rolling back a schema cannot automatically restore deleted values.

| Phase | Reversibility | Handling Approach |
|---|---|---|
| After expand, before new app uses schema | Usually easy | Keep expanded schema and halt release |
| After compatibility release | Code rollback usually possible if schema stays compatible | Keep new structure and run tested old version |
| During backfill | Depends on writes and checkpoints | Pause/resume, fix job, or continue backfill |
| After read cutover | Can revert if old data stayed in sync | Switch read path back to old after verifying |
| After writing only to new structure | Harder to roll back if old structure wasn't updated | Roll-forward or controlled reverse data sync |
| After contract/removing old data | Usually cannot simply roll back | Restore/PITR or data-planned roll-forward |

**Rollback** returns the application or configuration to a previous state. **Roll-forward** applies a new migration or version to fix the current state. Once data has changed irreversibly, roll-forward is usually safer than trying to restore an old schema without complete data.

Separate application rollback from data rollback. Deploying an old image does not automatically reverse migrations. Runbooks must document the current schema version, applied migrations, and compatibility of the rollback target.

## 14. Coordinating Expand-Contract with CI/CD

Pipelines should split migrations into controllable steps instead of cramming all data changes into an unconditional script.

A reference flow:

~~~mermaid
flowchart TD
    A["Review schema change"] --> B["Check compatibility and migration plan"]
    B --> C["Deploy expand migration"]
    C --> D["Verify schema"]
    D --> E["Deploy compatibility release"]
    E --> F["Run batch backfill"]
    F --> G["Validate and reconcile data"]
    G --> H{"Cutover criteria met?"}
    H -->|No| I["Pause, investigate, and fix"]
    I --> F
    H -->|Yes| J["Cutover read/write paths"]
    J --> K["Observe during verification window"]
    K --> L{"No old consumers remain?"}
    L -->|No| M["Keep old schema and keep monitoring"]
    M --> K
    L -->|Yes| N["Approve contract"]
    N --> O["Contract migration"]
    O --> P["Final schema verification"]
~~~

Checkpoints/gates may include:

- Migration review and compatibility confirmation.
- Dry-run or testing on a data copy.
- Lock and execution duration checks.
- Expand schema verification.
- Coexistence testing of old and new versions.
- Monitoring backfill throughput, errors, and lag.
- Verifying record counts, checksums, and business invariants.
- Cutover approval.
- Confirming no old consumers remain before contract.
- Approval for destructive contract migration.

Expand and contract can be separate releases, even days or weeks apart. Separating them buys observation time and lowers risk if stopping partway is required.

## 15. Example: Changing `customer_name` to `display_name` in the `orders` Table

Suppose the `orders` table has a `customer_name` field. A new version wants to standardize the display name into `display_name` to support additional formatting rules.

**Step 1 — Expand:** add a nullable `display_name`, keep `customer_name`. Test locks and migration on staging.

**Step 2 — Compatibility release:** deploy V2. V2 reads `display_name` if present, falling back to `customer_name` otherwise. When writing new orders, V2 writes both fields within the same database transaction. V1 keeps working because `customer_name` has not been dropped.

**Step 3 — Backfill:** a job migrates old records in batches. It only updates `display_name` when the record does not have a newer value, logs checkpoints, and is re-runnable.

**Step 4 — Reconciliation:** compare record counts, check for anomalous data, and reconcile cases updated by users during backfill.

**Step 5 — Cutover:** once data passes criteria, enable the new read path for a slice of traffic. Monitor outcomes and expand to all instances. V2 keeps the fallback during the verification period.

**Step 6 — Stop dual-write:** once no V1 or old consumers remain, switch the source of truth to `display_name`. Retain `customer_name` for a safety period so application recovery remains possible if needed.

**Step 7 — Contract:** in a later release, confirm no code, reports, workers, or scripts use `customer_name`. After approval, drop the old column and remove fallback logic.

If errors appear after Step 5, the team can switch the read path back to `customer_name` provided dual-write kept both fields synchronized. Once dual-write stops and only `display_name` is written, rolling back to V1 may be unsafe; controlled reverse synchronization or roll-forward is needed. If `customer_name` was already dropped, recovery requires backup/PITR or a new migration.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Renaming or dropping columns in the same release as new code | Old versions fail during rolling deployment | Add new structure first, remove in a contract release |
| Running backfill in one giant transaction | Long locks, huge logs, and production impact | Batch, checkpoint, and throttle |
| Backfill overwriting new data | Updates occurring during conversion are lost | Use versions/timestamps and update conditions |
| Undefined source of truth | Dual-writes produce two different values | Define write ownership and sync rules |
| Switching read path before validation | Users see missing or incorrect data | Validate and shadow-read before cutover |
| Contracting too early | Workers or old versions stop working | Audit all consumers and old releases |
| Assuming migrations can roll back | Data loss during reversal | Classify migrations and prepare roll-forward |
| Ignoring replication lag | Replicas fall behind or failover becomes unsafe | Monitor lag and rate-limit backfill |
| Editing an already-run migration | Schema history diverges across environments | Create a new versioned migration |
| Not testing V1/V2 coexistence | Failures appear only during the rollout window | Run compatibility tests and staging rehearsals |
| Running DDL without lock assessment | Requests blocked or timed out | Test on the exact database engine and realistic size |
| Missing contract approval | Destructive changes occur uncontrolled | Require release gates and data owner approval |

## 17. Pre-Schema-Change Checklist

### Design and Compatibility

- [ ] Current schema and target schema are identified.
- [ ] Compatibility matrix covers applications, workers, and consumers.
- [ ] Expand does not stop the current version from working.
- [ ] Source of truth during dual-read/write is defined.
- [ ] Plan exists to handle new data created during backfill.

### Migration and Backfill

- [ ] Migration is versioned and reviewed.
- [ ] Locks, transactions, indexes, and replication lag are evaluated.
- [ ] Backfill runs in batches with throttling and checkpoints.
- [ ] Backfill can retry or resume safely.
- [ ] Metrics exist for record counts, errors, and progress.
- [ ] Safeguards prevent overwriting newer data.

### Validation and Cutover

- [ ] Missing records, malformed data, and business invariants are checked.
- [ ] Shadow reads or result comparisons exist where appropriate.
- [ ] CDC or catch-up mechanism meets required lag thresholds.
- [ ] Data owner confirms cutover criteria.
- [ ] Release gate exists to halt if data checks fail.

### Contract and Recovery

- [ ] No applications, workers, reports, or scripts still use the old schema.
- [ ] Post-cutover observation window is complete.
- [ ] Contract is separated from expand and has dedicated approval.
- [ ] Clear distinction between rollbackable operations and roll-forward operations.
- [ ] Backup/PITR and data runbooks are verified.
- [ ] Release record logs schema version, migration ID, and verification results.

## 18. Conclusion

Expand-contract enables changing schemas and data across multiple small releases while keeping coexisting application versions operational. Expand opens up new structures compatibly; the compatibility release lets applications work with both forms; backfill and validation migrate data under control; cutover shifts read/write paths; and contract removes old structures only when no consumers depend on them.

The pattern's success relies on a compatibility matrix, clear source of truth, commit ordering, checkpointing, backfill observability, and contract approval gates. When migrations are treated as part of the release plan with explicit roll-forward options, teams can evolve data during continuous deployments while minimizing downtime, data loss, and unsafe rollbacks.
