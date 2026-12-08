# Testing Schema, Data, and Application Version Migrations

An architectural change often involves more than source code. When a system needs to add columns, change data types, split tables, migrate databases, normalize data, or change how applications read and write, multiple application versions and data structures may coexist for a period. If a migration runs incorrectly, data can be lost, relationships broken, older applications may fail, or deployments may become impossible to roll back safely.

Testing schema, data, and application version migrations aims to prove that the new structure, transformed data, and involved application versions remain compatible across every release phase. Testing must verify data correctness, read/write capability, migration performance, safety upon rerun or interruption, and recovery plans. A migration that finishes yet leaves the application unable to use the new data is still a failure; a new application running on the new schema while breaking the older version during a rolling deployment is also a risk to prevent.

## 1. Distinguishing schema migration, data migration, and application version transition

Three transition types frequently occur together yet must be verified distinctly:

- **Schema migration:** altering storage structures such as tables, columns, data types, indexes, constraints, views, triggers, partitions, or relationships.
- **Data migration:** transforming existing data to a new representation or rule—for example, normalizing country codes, splitting address fields, converting currencies, or merging records.
- **Application version transition:** deploying application versions that read, write, or interpret data differently. During the transition window, multiple versions may access the same database, queue, or event store concurrently.

For example, replacing `customer.full_name` with `first_name` and `last_name` involves altering the schema, migrating existing data into the two new fields, and updating applications to read/write the new structure. If the older application keeps running during deployment, it may only know `full_name`; the newer application may only know the two new fields. Consequently, testing migrations solely on an empty database is insufficient.

Map dependencies across schemas, data, and application versions. For each change, identify which components read, write, validate, or emit events based on that structure.

## 2. Defining transition scope and risks

Before designing tests, clarify:

- Which databases, schemas, tables, collections, topics, or data stores are changing?
- How many existing records, what sizes, and what distributions exist?
- Which applications, workers, batch jobs, reports, and consumers use the affected structures?
- How long will old and new versions coexist?
- Are there downtime windows, read-only windows, or zero-downtime deployment requirements?
- Does the migration execute once, in batches, online, or via a separate pipeline?
- Is there sensitive data, or are there retention, deletion, or audit mandates?
- Can schema and data be rolled back, or must they roll forward?
- If the migration halts mid-run, can it resume safely?
- Which metrics confirm data and applications transitioned accurately?

Prioritize risks by consequence. Data loss, balance mismatches, broken authorization, or unrecoverable states generally carry higher risk than an index change with no business impact. Prioritize deep testing for financial data, order states, tenant permissions, identity data, and widely referenced tables.

## 3. Building baselines and representative test data

Migrations must be tested on realistic data. Datasets that are too small or overly clean miss legacy data issues, nulls, special characters, duplicate records, missing relationships, and high volumes.

A test dataset should include:

- Valid records conforming to the current schema.
- Null, empty, default, and boundary values.
- Duplicate or near-duplicate records under business rules.
- Parent-child relationships, foreign keys, and referenced records.
- Historical data originating from multiple application versions.
- Deprecated legacy values that still exist.
- Unicode characters, timezones, locales, and varied formats.
- Large volumes or skewed distributions to evaluate performance.
- Soft-deleted, archived, or inactive records.
- Transitional or inconsistent data requiring handling.

Do not copy sensitive production data into test environments without approved protection mechanisms. Prefer synthetic or properly sanitized data. Document dataset sources, versions, and generation methods so results are reproducible.

Before running a migration, capture needed baselines: record counts, counts by status, business aggregates, group checksums or hashes, and key relationships. Full-table checksums are not always suitable; pick meaningful reconciliations that avoid exposing data.

## 4. Testing post-migration schema correctness

After the migration runs, verify the actual structure against the intended schema.

Checkpoints include:

- Were tables, columns, collections, and data types created, modified, or dropped properly?
- Are nullability, defaults, unique constraints, and foreign keys accurate?
- Do indexes, partitions, views, triggers, and stored procedures exist with exact definitions?
- Do lengths, precision, scale, and collations fit the data?
- Are object permissions and ownership still intact?
- Did the migration leave behind temporary objects or obsolete structures?
- Are ORM mappings, generated clients, and schema registries synchronized?
- Can consumers deserialize the new structure?

Verify using database metadata or schema diffs rather than relying solely on the migration command returning a zero exit code. For systems supporting multiple database engines or versions, verify against the exact target engine and configuration since DDL behavior can vary.

A schema change can be syntactically valid yet violate business rules. For instance, converting an `amount` column from integer to decimal requires checking precision, scale, and rounding rules; checking column type alone does not prove monetary amounts were preserved.

## 5. Testing data integrity and correctness

After a data migration, prove the new data is semantically equivalent to the old data under the transformation rules.

Common verification checks:

- Compare pre- and post-migration record counts across scopes.
- Reconcile aggregates by group, status, or time window.
- Verify primary keys were neither lost nor unexpectedly duplicated.
- Verify relationships and foreign keys.
- Confirm no values fall outside permitted domains.
- Verify records transformed according to rules.
- Reconcile business totals such as order counts, balances, or total sums.
- Verify dropped or merged records have documented reasons and audit trails.
- Check timestamps, timezones, units of measure, and formatting.
- Verify the new data can be read and updated by the application.

For intentionally lossy transformations, clearly define which data is merged, rounded, dropped, or anonymized and who approved it. Do not treat every count delta as a failure if migration rules permit filtering invalid records; however, every discrepancy must be explainable and reported.

For example, when splitting an address into multiple fields, test missing street numbers, multi-line addresses, Unicode characters, and non-standard formats. A split that succeeds technically yet swaps province and district contents remains a data defect.

## 6. Testing compatibility between application versions and schemas

During rolling deployments or independent service deployments, old and new applications may access the schema simultaneously for a time. Define a compatibility matrix.

| Application version | Old schema | Expanded schema | Final schema |
|---|---|---|---|
| App N-1 | Works per baseline | Must keep working during compatibility phase if rollout requires | No support needed once old version is retired |
| App N | Supported only if designed with backward compatibility | Works with new structure | Works per final design |
| Worker/consumer N-1 | Reads/writes per old contract | Must handle new fields or messages safely during coexistence | May be incompatible once old version stops |
| Worker/consumer N | Supports old schema only if designed for compatibility | Works with expanded schema | Works per final contract |

Replace the real matrix with the system's actual versions and rollout phases. Not every combination needs support, yet combinations that can occur during rollout must be tested or ruled out via explicit deployment controls.

Key questions:

- Can the old app read the schema after the expand step?
- Does the new app function before backfill completes?
- Can old and new apps write to the same record without overwriting or losing updates?
- Do old workers understand messages emitted by new producers?
- Do APIs and events maintain backward compatibility across the transition window?
- Can the old version safely resume after a portion of data has been migrated?

Test both reads and writes. An old application may read a new column safely yet fail to populate required values on write; a new application may write a new field that causes the old application to misinterpret state.

## 7. Using the Expand-Contract strategy for zero-downtime changes

Expand-contract splits migrations into compatible steps so old and new applications can operate concurrently during the transition.

Example: replacing `full_name` with `first_name` and `last_name`:

1. **Expand:** add the two new columns while keeping `full_name`.
2. Deploy applications able to read both old and new formats; on write, update both or use controlled synchronization.
3. **Backfill:** migrate existing data from `full_name` to the two new columns in batches.
4. Verify data and switch applications to read the new fields.
5. Stop writing `full_name` once no legacy versions or consumers depend on it.
6. **Contract:** drop the old column and compatibility code in a separate change after confirming safety.

At each step, specify which application versions can run, which data is migrated, and criteria to advance. Do not drop old structures immediately after deploying the new app because workers, batch jobs, or older instances may still rely on them.

If using dual-writes, test scenarios where one write succeeds and the other fails, write ordering, retries, and discrepancy handling. Dual-writes do not automatically guarantee both representations stay consistent.

## 8. Testing backfills and batched migrations

Backfill is the process of transforming pre-existing data. On large tables, batched processing is usually required to limit locks, load, and disruption.

Verify:

- Batch sizes and processing durations.
- Pagination ordering or checkpoints.
- Records inserted or updated while backfill runs.
- Retries when a batch fails.
- Re-running an already completed batch.
- Resuming from checkpoint after process termination.
- Corrupt records or incomplete data.
- CPU, memory, I/O, and connection limits.
- Impact on queries from live application traffic.
- Reconciling counts and states after each batch.

Migrations should be resumable or safely re-runnable by design. If re-runs could duplicate data, overwrite newer updates, or trigger side effects, enforce idempotency keys, checkpoints, or processing states.

For concurrently changing data, define a strategy for handling new writes during backfill: pausing writes, dual-writes, change data capture, or another sync mechanism. Test race conditions and ensure new updates are not overwritten by stale backfill passes.

## 9. Testing idempotency and resumability of migrations

Migrations may be interrupted by timeouts, lost connections, disk exhaustion, or process kills. Understand post-failure state and how resumption works.

Scenarios:

- Initial migration run on the source schema.
- Re-running after completion.
- Halting mid-batch then resuming.
- Database connection drop during updates.
- Process crashing after writing data yet before saving checkpoint.
- One invalid record causing a batch failure.
- Two processes accidentally launching the same migration concurrently.
- Migration executing against a database with partial changes already applied.
- Out-of-order migration scripts or missing prior versions.

Idempotent means repeating an operation produces no unintended side effects. Not every migration is naturally idempotent; if re-runs are unsafe, enforce locking, state tracking, and clear recovery steps.

After interruption, inspect committed data, checkpoints, transactions, and migration ledger state. Do not just check whether the process finishes on retry; reconcile final results to catch missing or double-processed records.

## 10. Testing rollback, roll-forward, and data recoverability

Rolling back schemas and data can be harder than rolling back application code. A migration that deletes or merges data may be irreversible without preserving originals or recovery rules.

Before migrating, clarify:

- Can DDL be rolled back on the target database engine?
- Can data be restored from backup or snapshot?
- Are transactions generated post-migration preserved during restoration?
- Can older app versions read the already migrated data?
- Is roll-forward via a fix-forward migration needed instead?
- Do recovery time and potential data loss meet targets?
- Who holds authority to decide and execute rollback/restore?

Test on a representative copy:

1. Create a snapshot or backup per procedure.
2. Execute the migration.
3. Generate some new transactions post-migration.
4. Simulate a failure requiring recovery.
5. Perform rollback or restore per runbook.
6. Reconcile data before and after recovery.
7. Verify applications, workers, and integrations operate.
8. Record duration, data loss (if any), and limitations.

Restoring a backup can lose transactions written after the backup timestamp. Therefore, maintain a replay, reconciliation, or roll-forward plan to preserve new data. Never treat “backup exists” as proof that recovery has been verified.

## 11. Testing API, event, and consumer compatibility

The database schema is only part of the data contract. Distributed systems also include APIs, messages, events, file exports, and schema registries.

When changing structures, check:

- Can older producers emit messages readable by new consumers?
- Do new producers emit fields or enums unrecognized by older consumers?
- Do new required fields have defaults or transition strategies?
- Do consumers ignore unknown fields per contract?
- Can event replays handle historical data?
- Are schema versions recorded and validated?
- Do file exports/imports preserve compatible formats?
- Are consumers idempotent when receiving redelivered messages during transition?

Enum changes are often hazardous when older consumers use exhaustive checks without fallback branches. Adding a new value can break consumers even when the schema remains valid. Test contracts on both producer and consumer sides, especially while multiple versions coexist.

## 12. Testing performance and operational impact of migrations

A migration can be data-correct yet cause prolonged locks, latency spikes, or resource exhaustion. Measure impact at near-production scale.

Metrics to monitor:

- Total migration and per-batch completion times.
- Record processing throughput.
- CPU, memory, disk I/O, and network usage.
- Lock waits, deadlocks, and transaction durations.
- Replication lag and synchronization delay.
- Query latency and error rates of live applications.
- Queue depth and consumer lag.
- Temp space, logs, and WAL/binlog growth.
- Retry rates and failed batches.

Test on data representative in size and distribution. DDL locking behavior varies by engine and version; verify on the exact target database version. For online migrations, test while applications actively read/write to observe real interference.

Define stop thresholds and throttling mechanisms. If migration degrades live service beyond allowed limits, throttle down or halt safely rather than pushing through just to hit estimated schedules.

## 13. Testing boundary data, lossy conversions, and business rules

A migration may convert most records cleanly while failing on rare edge cases. Design tests around business rules rather than data types alone.

Example when converting currency from smallest-unit integers to decimals:

- Test negative, zero, and large values.
- Test precision and scale.
- Test rounding and currency-specific rules.
- Test nulls or invalid legacy values.
- Reconcile totals per account and transaction.
- Verify reports and APIs interpret the new unit accurately.

When merging two fields or multiple records, test precedence rules for conflicting values, history preservation, and duplicate handling. If a migration discards information, secure explicit approval, log audit records, and archive source data per policy.

For temporal data, check timezones, daylight saving transitions, timestamp precision, and event ordering. For strings, check Unicode normalization, collations, and lengths. For IDs, check formats, uniqueness, and referential integrity.

## 14. Testing access permissions and data protection during transitions

Migrations frequently run under privileged accounts and touch large data volumes. Therefore, verify security throughout the process as well.

- Migration accounts hold minimum necessary privileges.
- Secrets do not appear in logs, command outputs, or artifacts.
- Post-migration read/write permissions remain accurate by role and tenant.
- Row-level security, policies, grants, and ownership are preserved.
- Sensitive data is not written into unprotected temporary tables or logs.
- Backups, snapshots, and test copies are protected.
- Audit logs record executor, timestamp, and migration version.
- Temporary elevated privileges are revoked upon completion.
- Migrations do not inadvertently widen application permissions.

If schema changes affect tenants or permissions, verify tenant data cannot mix. Test with multiple roles and verify both direct queries and API flows reading migrated data.

## 15. Designing a migration test suite

A migration test suite should span multiple layers:

| Test layer | Objective | Examples |
|---|---|---|
| Transform unit tests | Verify small data conversion rules | Date reformatting, name splitting |
| Schema tests | Verify structure and constraints | Column types, indexes, foreign keys |
| Migration integration tests | Run migration on real or compatible DB engine | Upgrade from schema N to N+1 |
| Data reconciliation tests | Compare pre/post data | Counts, aggregates, relationships |
| Version compatibility tests | Test old/new apps against schema | App N-1 with expanded schema |
| Failure/restart tests | Test interruption and re-runs | Stop mid-batch and resume |
| Performance tests | Assess locking and resources | Backfill on large dataset |
| Security tests | Verify permissions and sensitive data | Tenant isolation, migration roles |
| Recovery tests | Validate rollback/restore/roll-forward | Restore snapshot and reconcile |

Separate fast pull-request tests from large-scale migration tests if environment costs are high. However, migrations must pass appropriate gates prior to release. Schema and transform tests can run on every change, while large-dataset, performance, and restore tests run in dedicated environments on schedule or ahead of major releases.

## 16. Integrating migration testing into CI/CD

A pipeline can be structured as follows:

~~~text
Validate migration files
    |
    v
Build application and migration artifact
    |
    v
Create disposable database from source schema
    |
    v
Load representative fixture / snapshot
    |
    v
Run upgrade migration
    |
    +--> Verify schema
    |
    +--> Reconcile data
    |
    +--> Test old/new application compatibility
    |
    +--> Test restart/idempotency where applicable
    |
    v
Run application smoke and integration tests
    |
    v
Publish migration evidence and approval gate
~~~

Exact steps depend on the CI platform and database. Migration test environments should be freshly provisioned or controllably reset for repeatable results. Never use a shared database that another pipeline could mutate mid-run.

Migration artifacts must bind to commits and application versions. Reports should document source schema, target schema, dataset, record counts, execution duration, explained discrepancies, database version, and compatibility results.

## 17. Coordinating rollouts between migrations and applications

Deploying migrations and applications requires explicit sequencing. A common plan:

1. Take a backup or snapshot and verify restore capability.
2. Execute the compatible expand step.
3. Verify the expanded schema.
4. Deploy application versions with compatible read/write logic.
5. Run backfill and monitor progress.
6. Reconcile data and remediate faulty records.
7. Switch applications to rely on the new structure.
8. Monitor all consumers, workers, and batch jobs.
9. Retire old versions and confirm zero access to the legacy structure.
10. Execute the contract step to drop legacy structures when conditions are met.

In practice, steps may interleave depending on architecture. What matters is that each step has entry/exit criteria, an owner, and recovery methods. Never run the contract step just because the main application updated; confirm workers, reports, operational scripts, and external consumers have also switched over.

## 18. Managing findings, discrepancies, and go/no-go decisions

During migration testing, record findings and decisions by severity.

A report should include:

- Migration ID, commit, and application version.
- Source and target schemas.
- Dataset and snapshot timestamp.
- Pre/post record counts and reconciliation metrics.
- Explained versus unexplained discrepancies.
- Duration, resource utilization, and locks.
- Tested application/worker versions.
- Errors, batch retries, and resumption states.
- Rollback/restore rehearsal results if executed.
- Residual risks, owners, and approvals.

Define go/no-go criteria upfront. For example: zero unexplained critical data discrepancies; legacy versions still within the deployment window keep functioning; migration completes within resource bounds; backup/restore evidence exists; and mandatory security gates pass.

If minor discrepancies are accepted under rules, document the criteria and approver. Never ignore discrepancies just to hit a release window.

## 19. Example: migrating an order status field

A system currently stores `status` as free-text strings like `new`, `paid`, `shipped`, `cancelled`. The team wants to standardize on status codes and introduce a status history table.

### Change design

- Add `status_code` and table `order_status_history`.
- Retain legacy `status` during the transition period.
- New app reads `status_code` when present, falling back per rules otherwise.
- On write, update the new structure while maintaining compatibility with older versions per designed mechanism.
- Backfill legacy records to standard codes and populate initial history per rules.
- Once all consumers move to the new structure, drop legacy `status` in a separate release.

### Test scenarios

1. Run migration on a dataset containing valid statuses, unexpected strings, nulls, and historical records.
2. Reconcile order counts per status before and after.
3. Verify mappings for `new`, `paid`, `shipped`, `cancelled`, and handling of unrecognized values.
4. Run the old application against the expanded schema.
5. Run the new application both before and after backfill.
6. Send status updates while backfill runs to test race conditions.
7. Stop the process mid-batch and resume.
8. Verify events and reports interpret statuses accurately.
9. Restore a snapshot in a test environment and reconcile data.
10. Contract the schema only after zero consumers still use the legacy field.

If a record has an unrecognized status, the team needs explicit rules such as flagging it for investigation or mapping per business decision. Never blindly default it to `new`, as that corrupts order states and reports.

## 20. Common mistakes when testing migrations

- **Running migrations only on an empty database:** misses historical data and edge cases.
- **Checking only migration command exit codes:** fails to verify schema, data, and application behavior.
- **Skipping legacy application versions:** causes failures during rolling deployments.
- **Dropping legacy structures prematurely:** breaks workers, batch jobs, or reports still depending on them.
- **Skipping interruption tests:** migrations fail to resume or create duplicates on retry.
- **Ignoring performance impact:** locks and backfills degrade live service.
- **Believing application rollback restores data:** transformed data or external side effects may be irreversible.
- **Skipping business reconciliation:** row counts match while values or statuses are wrong.
- **Using unprotected production data:** introduces privacy and security exposure.
- **Neglecting consumers outside the main app:** breaks APIs, queues, reports, or batch jobs.
- **Failing to store evidence:** leaves teams unable to explain discrepancies or reproduce incidents.

## 21. Process for testing schema, data, and version migrations

A comprehensive workflow can be applied as follows:

1. **Map dependencies:** identify schemas, data, producers, consumers, workers, and app versions.
2. **Assess risks:** identify critical data, downtime constraints, compatibility, and recovery needs.
3. **Prepare baselines:** create representative snapshots/datasets and record pre-migration metrics.
4. **Design transition steps:** expand, backfill, switch, and contract; specify criteria for each step.
5. **Design compatibility matrix:** specify app version and schema pairs requiring support.
6. **Test schema and transforms:** verify structures, mappings, constraints, and business rules.
7. **Test migration operations:** batches, retries, idempotency, restarts, locks, and performance.
8. **Test recovery:** rehearse rollback, restore, or roll-forward on a copy.
9. **Integrate into CI/CD:** automate gates, store evidence, and bind to artifacts.
10. **Controlled rollout:** deploy in sequence, monitor, and reconcile data.
11. **Contract and close transition:** remove legacy structures only after all consumers switch.
12. **Monitor post-release:** check data errors, latency, queues, reconciliation, and recoverability.

~~~mermaid
flowchart TD
    A["Map schema, data, and consumers"] --> B["Baseline and risk assessment"]
    B --> C["Design expand / backfill / switch / contract"]
    C --> D["Test schema and transformation rules"]
    D --> E["Test old/new version compatibility"]
    E --> F["Test restart, performance, and recovery"]
    F --> G{"Evidence passes?"}
    G -->|No| H["Fix migration or recovery plan"]
    H --> D
    G -->|Yes| I["Deploy expand and compatible application"]
    I --> J["Backfill and reconcile data"]
    J --> K["Switch consumers to new structure"]
    K --> L["Verify no legacy dependencies remain"]
    L --> M["Contract and monitor post-release"]
~~~

## 22. Checklist for testing schema, data, and application version migrations

Before approving a migration or related release, verify:

- Have schema, dataset, application, and consumer scopes been mapped?
- Does the test dataset represent historical data, boundary values, and realistic scale?
- Have baselines for counts, relationships, and business aggregates been saved?
- Does the post-migration schema match expected types, constraints, indexes, permissions, and objects?
- Is data reconciled by business rules rather than row counts alone?
- Have old and new versions been tested across coexistence phases?
- Are expand-contract steps and legacy structure removal timing clear?
- Does backfill support checkpoints, retries, idempotency, and faulty record handling?
- Have concurrent updates and race conditions been tested while migration runs?
- Has the migration been tested for interruption, rerun, and resumption?
- Are locks, replication lag, resources, and app latency within bounds?
- Are APIs, events, queues, reports, and consumers compatible?
- Have backup, restore, rollback, or roll-forward been rehearsed?
- Are migration privileges, secrets, audit logs, and sensitive data protected?
- Have go/no-go gates, approvers, and discrepancy handling plans been defined?
- Is there evidence that all consumers left the legacy structure before contracting?

Testing schema, data, and application version migrations must prove all three parts hold together: the new structure is valid, data preserves its meaning under rules, and every version allowed to coexist operates safely. When migrations are phased, tested on representative data, exercised for interruption and recovery, and tied to versioned evidence, teams reduce the risk of data loss and incompatible deployments. Remove legacy structures only after verifying all consumers and recovery plans per design.
