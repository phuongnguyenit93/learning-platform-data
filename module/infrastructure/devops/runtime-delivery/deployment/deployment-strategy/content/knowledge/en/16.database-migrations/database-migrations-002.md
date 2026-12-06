# Applying Expand-Migrate-Contract to Support Two Concurrent Versions

**Chapter: Database Migrations**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` service. During Rolling Update, Blue-Green, Canary, or Ring Deployments, old and new application versions often coexist for a period of time. If a new version requires a different schema immediately, requests from old Pods can fail, old workers may fail to read new events, or application rollback may no longer be safe.

The **Expand–Migrate–Contract** pattern breaks database changes into small, compatible steps. First, expand the schema so old and new code work together; next, deploy compatible code, migrate data in batches, and verify; finally, remove old structures once no dependent consumers remain. This approach reduces downtime and establishes a clear rollback window.

## 1. Why Do Two Application Versions Need a Compatible Schema?

In a Rolling Update with 10 replicas, Kubernetes may replace Pods one by one. Meanwhile, some Pods still run version 1 while new Pods already run version 2. Requests are distributed by the load balancer to both groups.

If version 2 renames column `customer_name` to `display_name` and drops the old column immediately upon deployment, version 1 Pods still querying `customer_name` will fail. Similar situations occur with:

- Blue and Green both connecting to the same database during the cutover window.
- Canary receiving a portion of traffic while Stable handles the rest.
- Old workers consuming messages emitted by new producers.
- Old mobile apps or agents continuing to call APIs after the backend upgrades.
- One region updating its schema earlier than other regions.
- Rolling back the application to an old version after the new version has written data in a new format.

The schema must remain compatible with every version that may still run or any consumer that may still send data during the deployment window.

Example diagram:

~~~mermaid
flowchart TD
    A["Old database schema"] --> B["EXPAND: add new structures, keep old structures"]
    B --> C["Version 1 and version 2 operate together"]
    C --> D["MIGRATE: dual-write/backfill/validate"]
    D --> E["Switch reads to new structures"]
    E --> F["Wait for rollback and compatibility window to end"]
    F --> G["CONTRACT: drop old structures"]
    G --> H["New schema is canonical"]
~~~

The core point is that every step must be safe when old and new code run concurrently. A new Pod becoming Ready must not be treated as proof that the schema is compatible.

## 2. The Three Phases: Expand, Migrate, and Contract

| Phase | Goal | Typical changes | Step transition condition |
|---|---|---|---|
| Expand | Expand schema in a backward-compatible way | Add nullable columns, new tables, indexes, new API fields, or new event fields | Old code still functions; migration has completed |
| Migrate | Transition code and data to new structures | Deploy bridge version, dual-write, backfill, validate, switch read path | New data is complete and consistent; no old writers remain |
| Contract | Remove old structures | Stop dual-writes, drop old columns/tables/indexes, remove compatibility code | No old readers/writers remain; rollback window and support window have ended |

The three phases can span multiple releases. They do not all need to complete in the same deployment.

A useful rule: **every migration should expand compatibility first, shift behavior second, and delete old parts last**.

## 3. Define a Compatibility Matrix Before Modifying the Schema

Before writing a migration, list which versions can coexist and which schema they require.

Example:

| Application | Old schema | Expanded schema | Post-contract schema |
|---|---|---|---|
| Version 1 | Supported | Must continue operating | Unsupported |
| Bridge version | Not necessarily | Supported | No longer needed |
| Version 2 | May be unsupported | Supported | Supported |
| Old worker | Reads/writes old format | Must be compatible | Unsupported |
| New worker | Per compatibility contract | Supported | Supported |

During Expand, the new schema must allow old code to keep running. During Migrate, the bridge version must know how to read/write safely when data is not yet fully migrated. After Contract, only versions confirmed compatible with the new schema are permitted to run.

Identify separately:

- API request/response schemas.
- Database tables, columns, indexes, and constraints.
- Event/message formats and consumer versions.
- Cache keys and serialized values.
- Session/token formats.
- Batch jobs, scheduled jobs, and reporting queries.
- Data warehouses, CDC pipelines, and operational tools.

A column no longer used by the API may still be read by reports, ETLs, or workers. Searching only the main service's codebase is insufficient to decide on deletion.

## 4. EXPAND: Add New Structures Without Breaking Old Code

Expand is an additive database change. Old code continues using old structures; new structures are added so new versions can transition gradually.

Typically suitable operations:

- Adding nullable columns.
- Adding new tables.
- Adding indexes in a way that minimizes locking.
- Adding optional fields to APIs or events.
- Adding constraints in an unvalidated state, then validating separately.
- Creating views or compatibility layers if needed.

Operations to avoid during Expand:

- Dropping or renaming columns used by old code.
- Changing data types in ways that break old queries.
- Adding NOT NULL without an appropriate default/backfill strategy.
- Changing the meaning of an existing field.
- Altering event formats so old consumers cannot parse them.
- Running a large migration holding long locks on a high-traffic table.

### 4.1. Example: Adding a New Column

Suppose table `customers` has column `full_name`. The new version wants to store display names in `display_name`.

~~~sql
ALTER TABLE customers
ADD COLUMN display_name text;
~~~

The new column is nullable so old code can still read and write `full_name`. Do not drop the old column in this step.

Check database-specific behavior. Even when an operation looks additive, an ALTER statement may require metadata locks or cause impact if long transactions exist. For large tables, test in a production-like environment and set appropriate lock/time limits.

### 4.2. Creating Indexes with Reduced Write Impact

In PostgreSQL, indexes can be created concurrently:

~~~sql
CREATE INDEX CONCURRENTLY idx_customers_display_name
ON customers (display_name);
~~~

`CREATE INDEX CONCURRENTLY` reduces write blocking compared to regular index creation, but consumes resources and can fail if errors occur. This command cannot run inside a transaction block. After a failure, check and clean up invalid indexes before retrying.

Do not index every column just because you can. Base indexing on query plans, workload, and query goals.

### 4.3. Adding Constraints Incrementally

In PostgreSQL, you can add a foreign key in an unvalidated state and validate existing data separately:

~~~sql
ALTER TABLE orders
ADD CONSTRAINT fk_orders_customer
FOREIGN KEY (customer_id)
REFERENCES customers(id)
NOT VALID;

ALTER TABLE orders
VALIDATE CONSTRAINT fk_orders_customer;
~~~

This decouples establishing the constraint from checking all historical data. However, the constraint still applies to new operations per PostgreSQL semantics; read the documentation for your database version and evaluate locks/capacity before running.

## 5. Deploying a Bridge Version to Support Both Schemas

After Expand, you can deploy an intermediate version (bridge version) that understands both old and new structures.

Example strategy:

1. Old code only reads/writes `full_name`.
2. Bridge version continues reading `full_name`, while writing both `full_name` and `display_name`.
3. During rollout, old versions can still write `full_name`; the bridge version still reads the old field so data does not diverge.
4. Once all old writers are replaced, backfill missing data and verify both columns are consistent.
5. Deploy a version that reads `display_name` as the primary source, while keeping fallback/dual-write capability during the rollback window.
6. Contract only after no version or consumer requires `full_name`.

This is a safe approach when the old column remains the canonical data source during the overlap period.

If the new version must read the new field immediately while old code still writes the old field, there must be a mechanism to sync writes from old code. Database triggers, compatibility views, or CDC can be used depending on the system. Do not backfill once and assume data will stay synchronized: old code can continue writing after the backfill completes.

### 5.1. Example: Dual-Write in the Same Transaction

A bridge version can write both columns in a single transaction:

~~~sql
BEGIN;

UPDATE customers
SET
  full_name = :legacy_name,
  display_name = :new_name
WHERE id = :customer_id;

COMMIT;
~~~

If both values represent the same piece of information, clearly define normalization rules so they do not differ in whitespace, Unicode, formatting, or business meaning.

Dual-writing two columns in the same database transaction ensures both updates commit or roll back together. When writing to two independent databases or services, atomicity cannot be assumed; outbox, CDC, retries, and reconciliation are needed.

### 5.2. Triggers to Support Old Writers

If old versions cannot be replaced immediately while the new version must read the new column, a database trigger can sync data when old writers update the old column.

Illustrative PostgreSQL example:

~~~sql
CREATE OR REPLACE FUNCTION sync_customer_display_name()
RETURNS trigger AS $$
BEGIN
  IF NEW.full_name IS DISTINCT FROM OLD.full_name THEN
    NEW.display_name := NEW.full_name;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_sync_customer_display_name
BEFORE UPDATE ON customers
FOR EACH ROW
EXECUTE FUNCTION sync_customer_display_name();
~~~

A real trigger must also handle INSERTs, NULL values, precedence when both columns are updated together, and cases where the application actively writes to the new column. The snippet above only illustrates old-to-new synchronization when the old field changes; it is not a complete trigger for all schemas.

Triggers also add hidden logic inside the database and overhead to every write. They require an owner, metrics, tests, and a plan to remove the trigger once old writers are gone.

## 6. MIGRATE: Batched Data Backfill

Once new structures exist and writers are controlled, old data must be converted to the new format.

Backfills on large tables should not default to running a single UPDATE statement. An overly large transaction can:

- Hold row locks for a long time.
- Generate excessive WAL/transaction logs.
- Increase replication lag.
- Increase bloat and vacuum pressure.
- Exhaust connections or I/O.
- Impact production request latency.
- Be difficult to retry if the process fails midway.

Split data into small batches with checkpoints and rate limiting.

### 6.1. Idempotent Backfill by Primary Key

PostgreSQL example migrating data from `full_name` to `display_name` in batches:

~~~sql
WITH batch AS (
  SELECT id
  FROM customers
  WHERE display_name IS NULL
    AND full_name IS NOT NULL
  ORDER BY id
  LIMIT 1000
  FOR UPDATE SKIP LOCKED
)
UPDATE customers AS c
SET display_name = c.full_name
FROM batch
WHERE c.id = batch.id;
~~~

The `display_name IS NULL` condition lets the job rerun without overwriting newer data updated by the application. However, batch selection and update predicates must match the data source rules.

If using `SKIP LOCKED`, a batch may skip locked rows. Therefore, do not simply advance a checkpoint to the highest ID and conclude every prior row was processed. Continue scanning rows matching the condition or use a partition/checkpoint strategy proven not to miss data.

### 6.2. Checkpoints and Resumability

A migration job should store:

- Migration ID and schema version.
- Partition or primary key range currently processed.
- Last committed batch.
- Counts of rows read, updated, skipped, and failed.
- Start/end timestamps.
- Checksums or validation results per partition.
- Status: Paused, Running, Completed, or Failed.

Illustrative checkpoint example:

~~~yaml
migration:
  id: customers-display-name-v2
  source: customers.full_name
  target: customers.display_name
  state: Running
  strategy: primary-key-batches
  batchSize: 1000
  lastCompletedPartition: "id:500000-510000"
  updatedRows: 487213
  startedAt: "2026-11-30T10:00:00Z"
~~~

Checkpoints must be updated after the batch commits successfully. If the job crashes after commit but before saving the checkpoint, the retry must recognize already-migrated data and avoid drift. This is why idempotent predicates and verifying actual data matter more than relying solely on a progress pointer.

### 6.3. Throttling Backfill Speed

Monitor these metrics before and during execution:

- Database CPU, IOPS, and storage throughput.
- Query latency and lock wait.
- Replication lag.
- WAL generation and disk growth.
- Connection pool utilization.
- Deadlocks, timeouts, and retries.
- Batch success rate and duration per batch.

You can reduce batch size, add pauses, limit concurrency, or pause the job when thresholds are exceeded. Do not run multiple concurrent backfills on the same table without evaluating contention.

## 7. Verifying Data After Backfill

Do not switch the read path just because the migration job reports Completed. Verify data against business rules.

Example counting rows not yet backfilled:

~~~sql
SELECT count(*) AS missing_display_name
FROM customers
WHERE full_name IS NOT NULL
  AND display_name IS NULL;
~~~

Comparing two columns when they must represent the same value:

~~~sql
SELECT count(*) AS mismatched_rows
FROM customers
WHERE display_name IS DISTINCT FROM full_name;
~~~

If normalization rules differ, do not compare the two columns directly. Use the proper transformation expression:

~~~sql
SELECT count(*) AS mismatched_rows
FROM customers
WHERE display_name IS DISTINCT FROM normalize_name(full_name);
~~~

Beyond row counts, check:

- NULL counts and missing data rates.
- Out-of-range values.
- Length or encoding.
- Duplicate keys and uniqueness.
- Referential integrity.
- Aggregates by partition/tenant/region.
- New records written during backfill.
- Application read results on the new data.

Sampling can be used for deep inspection, but sampling does not replace invariants that must be verified exhaustively. For financial or access-control data, check all critical conditions completely.

## 8. Switching the Read Path Incrementally

Once new data is complete and old writers are controlled, the application can transition to reading the new structures.

A common sequence:

1. Bridge version reads old field, dual-writes old and new.
2. Backfill historical data.
3. Check mismatches and newly arriving data.
4. Switch read path to the new field in a small cohort.
5. Compare old and new read results (shadow read) for a limited time.
6. Expand the cohort when results match.
7. Retain fallback or dual-read during the rollback window if still required.
8. Once stable, stop reading the old field.

Shadow reads must avoid duplicating side effects. Execute two read queries or compute comparison results only; do not execute two write operations.

If falling back from the new field to the old field, collect metrics on how often fallback occurs. A sustained non-zero fallback rate may indicate incomplete backfill, writers not dual-writing, or invalid data.

## 9. CONTRACT: Removing Old Structures When Safe

Contract is the phase of deleting old components no longer in use.

Perform only when:

- No supported Pods/workers/clients read or write the old field.
- No dependent queries, reports, ETLs, CDC pipelines, or jobs remain.
- Backfill and validation have passed.
- The new read path has been stable through an observation window.
- The rollback window has ended or a clear data recovery plan exists.
- Regions have reached the schema compatibility target.
- Owner and cleanup plan are approved.

Example dropping the old column:

~~~sql
ALTER TABLE customers
DROP COLUMN full_name;
~~~

This operation can break rollback to versions that still read `full_name`. Do not run it merely because the new version receives 100% of traffic; account for workers, old clients, reporting, and unconverged regions.

After Contract, if reverting to an old version is necessary, recovery may require restoring backups, recreating columns, and reverse backfilling. Rolling forward to fix issues is usually safer once the old schema is removed and data has changed.

## 10. Example Timeline for Two Coexisting Versions

Suppose version 1 uses `full_name` and version 2 wants to use `display_name`.

| Time | Database | Application | Condition |
|---|---|---|---|
| T0 | Only `full_name` | V1 | Baseline |
| T1 – Expand | Add nullable `display_name` | V1 | V1 still runs normally |
| T2 – Bridge | Both columns exist | V1 and bridge V1.5 | Bridge reads old, writes both |
| T3 – Backfill | Old data copied to new column | V1 and V1.5 | Old column remains canonical while V1 still writes |
| T4 – Migrate | Data verified consistent | V1.5 and V2 | No V1 writers remain; switch reads to new column |
| T5 – Observe | Both columns still exist | V2 | New read path stable, rollback window |
| T6 – Contract | Drop old column | V2 | No old consumers remain, contract approved |

This timeline illustrates maintaining compatibility while Rolling Update replaces Pods. If there are multiple writers such as APIs, workers, and batch jobs, all must be included in the compatibility matrix; confirming only the main Deployment has updated is insufficient.

## 11. Example Versioned Migration in Kubernetes

Application Pods should not all run migrations at startup. During a Rolling Update, multiple Pods can start simultaneously and execute DDL/backfill concurrently, causing contention or duplicate runs.

One way to organize this is a dedicated migration Job:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: catalog-expand-2026-042
  namespace: production
spec:
  backoffLimit: 3
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/catalog-migrations:2026.042
          command:
            - /app/migrate
            - expand
            - --migration-id
            - customers-display-name-v2
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: catalog-db
                  key: url
~~~

This example only illustrates a Job running a single migration step. In production, add a least-privilege service account, network policy, resource limits, secret handling, timeouts, logging, metrics, and migration locking.

### 11.1. Ensuring a Single Migration Runner

If multiple pipelines or clusters interact with one database, locking is needed at the database or migration tool layer to prevent two runners from executing the same migration simultaneously.

Options:

- A migration framework with built-in version and lock tables.
- PostgreSQL advisory locks using a stable key per database/schema.
- An orchestrator designating a single runner, alongside idempotency and migration status checks.
- Leader/lease at the orchestration layer combined with database state verification.

Do not rely solely on Job names or `replicas: 1`; Jobs can be recreated, pipelines can retry, or two clusters can launch concurrently.

### 11.2. Separating DDL and Backfill

Small DDLs and large data backfills have different operational profiles. Separate them into observable steps:

- Expand Job: add columns, indexes, or constraints.
- Application rollout: deploy bridge version.
- Backfill Job: run checkpointed batches.
- Validation Job: verify invariants.
- Read-switch rollout: enable reading the new field by cohort.
- Contract Job: drop old structures once approved.

This allows pausing or retrying individual steps without rerunning the entire migration.

## 12. Handling Multi-Region Migrations

In multi-region systems, determine whether the database is shared global, primary/replica, or per-region independent.

**Single shared database:** DDL migrations typically run once on the database owner/primary. Applications in all regions must be compatible with the new schema once changes replicate or become visible per the database architecture.

**Independent per-region databases:** each region requires its own migration state. The release orchestrator must track schema versions and migration results per region, just like tracking application versions.

**Primary/replica or multi-primary:** check DDL replication semantics, replication lag, and conflict behavior. Do not assume a migration on the primary means all replicas have applied it and are ready for immediate reads.

A tracking table:

| Region | App version | Schema version | Backfill | Replication lag | Gate |
|---|---|---|---|---|---|
| ap-southeast-1 | 2.4.0 | v18 | 100% | 0.4s | Pass |
| ap-northeast-1 | 2.3.5 | v18 | 100% | 0.8s | App rolling out |
| eu-west-1 | 2.3.5 | v17 | Not run | 1.2s | Wave not open |

Do not open the new application in a region whose schema has not reached the compatibility target. Likewise, do not globally contract a schema while any region or consumer still needs old structures.

## 13. Rollback at Each Phase

Application rollback and database rollback are two distinct tasks.

| Phase | Can roll back app? | Schema handling |
|---|---|---|
| Before Expand | Yes | Schema unchanged |
| After Expand | Usually yes | Keep additive structures; old version still works |
| Bridge rollout | Yes if bridge compatible | Keep both old and new columns |
| During Backfill | Usually yes if old schema kept and old column still canonical | Stop job, check checkpoint; backfilled data can stay |
| After read-path switch | Conditionally | Keep dual-write/fallback during rollback window |
| After stopping dual-write | Risk increases | Must verify old version does not need new data |
| After Contract | Usually cannot roll back app alone | Requires restore/recreate schema or roll-forward |

### 13.1. Why Is Database Rollback Harder Than Application Rollback?

An old image can be redeployed, but data written in a new format does not automatically revert to the old format. For example, version 2 writes `display_name` with new rules; if version 1 only reads `full_name`, rolling back may show stale data or lose updates.

Before switching the read path or stopping dual-writes, answer:

- Can the old version read all data written by the new version?
- Can new data be converted back to the old format without losing information?
- Are there records that exist only in the new column/table?
- Can old workers, CDC, reports, or clients read the current schema?
- How long must the compatibility window remain open?

Do not automatically run down migrations just because a Deployment rolled back. Down migrations can delete data or cause irrecoverable information loss.

## 14. Common Migration Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Renaming/dropping columns in the same release | Old Pods fail on queries | Additive expand, keep old columns through overlap |
| Backfilling in one huge transaction | Locks, WAL, replication lag, and latency spike | Small batches, throttling, and checkpoints |
| Backfilling before controlling old writers | New data becomes stale as old versions keep writing | Deploy bridge or triggers/CDC first |
| Dual-write without consistency rules | Both columns diverge in value | Define canonical source, transactions, and validation |
| Letting every Pod run startup migrations | Multiple runners compete | Dedicated Job and migration lock |
| Switching read path without validation | Missing or wrong data | Check invariants and shadow reads |
| Contracting immediately at 100% traffic | Old workers/clients or rollback lose compatibility | Wait for support/rollback windows and inventory consumers |
| Rolling back app without checking schema | Old version cannot read new data | Compatibility matrix and rollback rehearsal |
| Running DDL without evaluating locks | Requests slow down or time out | Test, set lock timeouts, and plan operations |
| Not monitoring replication | Other regions have not received schema/data | Gate on schema version and replication lag |

## 15. Runbook for Implementing Expand–Migrate–Contract

**Step 1 – Survey dependencies**

- List every service, worker, job, report, and client reading/writing the schema.
- Identify the oldest still-supported version.
- Record current and target schema versions.
- Define the compatibility matrix and rollback window.

**Step 2 – Expand**

- Create an additive migration.
- Evaluate locks, DDL runtime, indexes, and replication.
- Run the migration with a single runner.
- Verify old code still works with the expanded schema.

**Step 3 – Deploy bridge**

- Deploy code that reads/writes with a compatible strategy.
- Use a progressive rollout.
- Verify old/new writers and workers operate together.
- Monitor query errors, constraints, and metrics.

**Step 4 – Migrate data**

- Run batched backfill.
- Save checkpoints after commit.
- Throttle speed by DB load and replication lag.
- Ensure the job can pause/resume safely.
- Check concurrently arriving data.

**Step 5 – Validate and switch read path**

- Check NULLs, mismatches, constraints, and business invariants.
- Run shadow reads or compare outputs.
- Enable the new read path by cohort.
- Monitor fallbacks and errors during an observation window.

**Step 6 – Contract**

- Verify no old readers/writers remain.
- Verify workers, reports, CDC, and regions have converged.
- Confirm related rollback/support windows have ended.
- Stop dual-writes and remove compatibility layers.
- Drop old columns/tables/indexes in a separate planned migration.
- Retain artifacts, backups, and migration history per policy.

**Step 7 – Close migration**

- Verify application and data post-contract.
- Update schema inventory.
- Close migration ID and archive results.
- Document any remaining active exceptions.

## 16. Lab: Zero-Downtime Column Rename

Perform in a lab or staging with PostgreSQL and a two-version application.

**Step 1 – Preparation**

- Create table `customers` with `full_name`.
- Deploy version 1 reading/writing only the old column.
- Create sample data including NULLs, Unicode, and long strings.
- Record baseline query latency and row counts.

**Step 2 – Expand**

- Add nullable `display_name`.
- Create indexes if queries require them.
- Verify version 1 still works.
- Record the schema migration ID.

**Step 3 – Deploy bridge**

- Deploy the bridge version supporting both columns.
- While version 1 is still running, keep `full_name` as the canonical read source.
- Bridge writes both columns in a transaction.
- Verify requests from both versions do not error.

**Step 4 – Backfill**

- Run batches of 1,000 rows or an appropriate lab size.
- Save a checkpoint after each batch.
- Stop the job midway and restart it to verify idempotency.
- Monitor locks, latency, and remaining rows.

**Step 5 – Validate and switch reads**

- Compare `display_name` with the normalized result from `full_name`.
- Confirm no version 1 writers remain.
- Enable the new read path for one cohort.
- Run shadow reads and compare results.
- Expand once guardrails pass.

**Step 6 – Rollback rehearsal**

- While both columns still exist, roll back the app to bridge or version 1.
- Check that the old version can read newly written data.
- Confirm no updates are lost.
- Do not run the contract migration during the rollback drill.

**Step 7 – Contract**

- Only after completing the support/rollback window, stop dual-writes.
- Confirm no queries depend on `full_name`.
- Drop the old column in a separate migration.
- Test the app, workers, and reports after contract.

### Recording Sheet

| Item | Result to record |
|---|---|
| Schema | Version before/after Expand and Contract |
| Compatibility | App/worker versions able to run concurrently |
| Expand | DDL, lock time, and outcome |
| Bridge | Read source, write behavior, and version |
| Backfill | Batch size, checkpoint, row count, and rate |
| Validation | Missing, mismatch, constraints, and business checks |
| Read switch | Cohort, timing, fallbacks, and metrics |
| Rollback | Target version, schema compatibility, and data |
| Contract | Removed old consumers and timestamp |
| Conclusion | Pass / Fail / Inconclusive and remaining risks |

## 17. Completion Criteria

A migration supporting two concurrent versions is considered controlled when the operations team can prove:

- A compatibility matrix was built for applications, workers, clients, events, and schemas.
- Expand only added compatible structures; old code kept working.
- Migrations ran in a controlled manner without concurrent execution across multiple Pods/pipelines.
- The bridge version had clear read/write rules and did not cause data drift.
- Backfill was batched, idempotent, checkpointed, and pause/resume capable.
- Replication lag, locks, WAL, database load, and errors were monitored.
- Data was validated against invariants before switching the read path.
- The rollback window preserved sufficient schema and data for old versions.
- Contract occurred only when no old consumers remained and the appropriate support window closed.
- A migration report, release ID, schema version, and post-deployment evidence exist.

Expand–Migrate–Contract allows code and schemas to evolve through compatible steps. While old and new versions run concurrently, old structures must remain long enough, data must migrate with checkpoints, and every read/write switch must be backed by evidence. Only remove old schemas after consumers have moved on and rollback no longer depends on them.
