# Preserving Data and Handling Compatible Migrations During Upgrades

## 1. Objectives and scope

Upgrading a containerized application typically involves swapping the image, creating new containers, updating configuration, and sometimes changing data structures. Images and containers can be replaced rapidly, whereas databases, uploaded files, business state, and user data must survive across many deployments. If data lives only inside a writable layer or a volume gets recreated inadvertently, a routine upgrade can turn into a data-loss incident.

Another risk arises when the new application version expects a different database schema than the running version. During a rolling deployment, old and new versions may run side by side for a period. If a migration renames or drops a column as soon as the new version starts, remaining old replicas may still query that column and fail. Conversely, deploying new code before the schema is ready causes the new code to query nonexistent columns or tables.

This lesson belongs to the **Safe Application Deployment and Update Lifecycle** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Data preservation and compatible migrations bridge container lifecycles with the lifecycle of the data applications rely on.

After this lesson, learners can:

- Distinguish image/container lifecycles from database and volume lifecycles.
- Preserve data across container recreations, rolling updates, and application rollbacks.
- Design migrations using the expand-contract pattern so old and new versions stay compatible.
- Separate migrations from per-replica startup and run migrations once in a controlled manner.
- Execute batched data backfills that can resume after interruption.
- Prepare backups, test restore capabilities, and define RPO/RTO.
- Choose between application rollback and schema roll-forward depending on data state.
- Test upgrades, monitor rollouts, and clean up old schemas after the compatibility window closes.

## 2. Distinguishing container lifecycles and data lifecycles

### 2.1. Containers are replaceable; data must persist

Containers are created from images with their own writable layers. When a container is deleted, its writable layer disappears too. Consequently, business data must never be written solely into a container's private filesystem.

Common storage locations:

| Component | Lifecycle | Appropriate usage |
|---|---|---|
| Image | Tied to tag/digest and registry | Application code, runtime, libraries |
| Writable layer | Tied to one container | Temporary files, regenerable caches |
| Named volume | Independent of containers, Docker-managed | Databases or data requiring persistence |
| Bind mount | Tied to a host path | Data or configuration administered on the host |
| External object storage/database | Independent of container host | Large files, shared data, dedicated data services |

During version upgrades, you normally replace images and containers while keeping volumes or data services intact. Recreating containers must never inadvertently spin up a fresh, empty volume.

### 2.2. Named volumes and Compose projects

Compose volume declaration example:

~~~yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
~~~

Compose normally prefixes actual volume names with the project name, such as **orders_db-data**. If the project name changes, a new project creates a separate volume and the database initializes on an empty directory while old data sits in the prior volume.

Before upgrading, check:

~~~bash
docker compose config
docker compose ps
docker volume ls
docker inspect db --format '{{json .Mounts}}'
~~~

Verify the volume attaches to the exact database data directory and the project name remains stable. For volumes managed outside the project, declare **external: true** with an explicit name per operational procedures. External volumes must be created and managed separately.

### 2.3. Cleanup commands that can delete data

| Command | Typical effect |
|---|---|
| docker compose stop | Stops containers, keeps volumes |
| docker compose down | Removes project containers/networks, keeps named volumes |
| docker compose down -v | Deletes project-managed named volumes and associated anonymous volumes per command scope |
| docker rm -v CONTAINER | Removes anonymous volumes attached to the container; named volumes stay |
| docker volume rm NAME | Deletes the specified volume if unused |
| docker system prune --volumes | Can remove volumes not attached to any container |

Never run prune commands or **down -v** in production upgrade workflows without verifying affected data and holding tested backups. Name volumes explicitly and separate image/container cleanup from data management operations.

### 2.4. Volumes do not replace backups

Volumes preserve data across container replacements, yet offer no protection against accidental deletion, application bugs, ransomware, filesystem corruption, or faulty migrations. Maintain independent backups with retention policies, access controls, and restore testing.

For databases, volume snapshots or raw file copies while actively writing may produce inconsistent backups. Use native backup tools, platform-consistent snapshots, or database-appropriate write-freeze procedures.

## 3. Schema migrations and version compatibility

### 3.1. Schema as a contract between application and data

Applications access databases via tables, columns, indexes, constraints, data types, and relationships. A code version assumes a specific schema. When the schema changes, every still-running application version must remain compatible during the deployment window.

Example:

- Version A reads and writes the **full_name** column.
- Version B wants two columns: **first_name** and **last_name**.
- Dropping full_name immediately when B deploys breaks remaining A replicas.
- Letting B read first_name before the migration creates that column breaks B.

Safe migrations must account for multiple coexisting versions and continuous writes throughout the rollout.

### 3.2. Backward compatibility and forward compatibility

In application and database deployments:

- **Backward-compatible schema change:** the new schema still allows the old application version to function.
- **Forward-compatible application change:** new code can function against either the old or new schema during transition, depending on design.
- **Expand:** add new structures without removing old ones yet.
- **Contract:** remove old structures once no versions or processes still depend on them.

The goal is maintaining a compatibility window long enough to deploy code, migrate data, and confirm system stability.

### 3.3. Why rolling deployments require compatibility

In a rolling deployment, systems replace groups of replicas sequentially instead of stopping everything at once. For a period, both exist simultaneously:

~~~text
Load balancer
    |
    +-- API v1 (old)
    +-- API v1 (old)
    +-- API v2 (new)
    +-- API v2 (new)
          |
        Database
~~~

Both v1 and v2 may read and write the same database. Migrations must keep schema and data valid for both versions during this window. Also account for background workers, cron jobs, queue consumers, batch tasks, and old versions on other nodes, as they may also depend on the old schema.

## 4. The expand-contract pattern

Expand-contract splits schema changes into small phases, maintaining compatibility while shifting applications and data.

~~~mermaid
flowchart TD
    A["Old schema + App v1"] --> B["Expand: add new columns/tables, keep old structures"]
    B --> C["Deploy v1/v2-compatible App"]
    C --> D["Backfill data to new structures"]
    D --> E["Switch reads/writes to new structures"]
    E --> F["Confirm no clients use old structures"]
    F --> G["Contract: drop old structures in a later release"]
~~~

### 4.1. Phase 1: Expand

Add new structures without breaking old code:

- Add nullable columns or columns with safe defaults.
- Add new tables.
- Add indexes in a database-appropriate online manner.
- Add constraints in deferred/non-validating modes if supported by the engine.
- Keep all old columns, tables, and behaviors intact.

Example adding two new columns:

~~~sql
ALTER TABLE customers
  ADD COLUMN first_name TEXT,
  ADD COLUMN last_name TEXT;
~~~

The old version keeps reading/writing full_name. New columns do not need immediate usage. Check DDL locking behavior for your specific database engine before running in production.

### 4.2. Phase 2: Deploy compatible code

Deploy an application version that understands both old and new structures. Options include:

- Read new columns when populated; otherwise fall back to old columns.
- Dual-write both formats during transition.
- Or continue writing old structures and run backfill before switching write paths.
- Ensure code runs cleanly while older replicas remain active.

Illustrative transition logic:

~~~text
read customer name:
  if first_name/last_name populated:
      use first_name + last_name
  else:
      fall back to full_name
~~~

This logic is illustrative. Define clear rules for empty strings, nulls, Unicode, spaces, and unstructured names. Avoid naive string splitting if real data lacks guaranteed formatting.

### 4.3. Phase 3: Data backfill

Migrate existing records to the new structure in batches. Backfills should:

- Filter for unprocessed records.
- Be safe to rerun without corrupting data.
- Track checkpoints or cursors.
- Cap batch sizes and rate-limit execution.
- Handle concurrent updates to records.
- Expose metrics for succeeded, failed, and remaining records.

Avoid giant single UPDATE statements on large tables that hold long locks, bloat transaction logs, or disrupt live traffic. Batch by primary key, time range, or partition.

### 4.4. Phase 4: Switch reads and writes

Once backfill completes and data is reconciled:

1. Switch code reads to the new columns/tables.
2. Monitor errors and compare outputs.
3. Maintain compatible writes for the rollback window if required by design.
4. Confirm all replicas and workers run the new version.
5. Stop writing old structures once no consumer needs them.

Dual-writing preserves compatibility but risks divergence if one write succeeds and the other fails. Use shared transactions when in the same database, or controlled retry/reconciliation mechanisms. Never enable dual-writes without drift detection and repair.

### 4.5. Phase 5: Contract

Drop old columns or tables only after:

- Zero old application replicas remain.
- Old workers, schedulers, consumers, and batch jobs are upgraded.
- No reports or external integrations read old structures.
- Backfill is complete and reconciled.
- The required rollback window has closed.
- Backup/restore and roll-forward plans are prepared.

Contract usually ships in a separate release after the expand phase. Never bundle dropping old columns into the initial deploy that introduces the new schema.

## 5. Example migration: splitting full_name into first_name/last_name

Suppose the customers table currently has full_name. The new app wants two separate fields.

### 5.1. Expand migration

~~~sql
ALTER TABLE customers
  ADD COLUMN first_name TEXT,
  ADD COLUMN last_name TEXT;
~~~

The old column remains. Old application versions continue operating. Verify whether the DDL acquires significant locks on your database engine and version.

### 5.2. Batched backfill

An illustrative example assuming a predefined name-splitting rule:

~~~sql
UPDATE customers
SET first_name = split_part(full_name, ' ', 1),
    last_name = substring(full_name from position(' ' in full_name) + 1)
WHERE id > :lower_id
  AND id <= :upper_id
  AND first_name IS NULL
  AND full_name IS NOT NULL;
~~~

This query illustrates a simple rule only. Do not apply directly to human names without business analysis covering single-word names, multiple spaces, multi-part names, nulls, and records updated mid-backfill.

Divide ID ranges into small batches, record completed batches, and allow resuming from checkpoints. Checking first_name IS NULL avoids overwriting already-migrated or edited records, though rules are still needed to prevent drift between last_name and the other fields.

### 5.3. Deploy compatible code

New code can:

- Read first_name and last_name once populated.
- Fall back to full_name for un-backfilled rows.
- Write both old and new fields within one transaction during transition.
- Emit metrics for fallback counts to track remaining legacy rows.

Once fallback counts drop to zero and data reconciles, plan to drop dependence on full_name.

### 5.4. Contract in a subsequent release

Once no code reads full_name and the rollback window expires:

~~~sql
ALTER TABLE customers
  DROP COLUMN full_name;
~~~

This destructively removes the old column data. Before executing, take backups and check dependencies such as views, indexes, triggers, reports, and integrations. After dropping, rolling back binaries to the old version is likely incompatible; recovery typically requires rolling forward or restoring data per a separate plan.

## 6. Designing safe, runnable migrations

### 6.1. Versioned migrations and history

Use a schema migration tool instead of ad-hoc untracked SQL commands. Tools normally maintain a history table tracking version, checksum, applied timestamp, and status.

Conceptual example:

~~~sql
CREATE TABLE schema_migrations (
  version VARCHAR(100) PRIMARY KEY,
  checksum VARCHAR(128) NOT NULL,
  applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

This structure is illustrative; migration frameworks create their own tables with different schemas and metadata. Never manually create a table colliding with your framework's name.

The history table identifies applied migrations and detects checksum tampering. Never edit an already-applied migration in shared environments; create a new migration to modify forward.

### 6.2. Run migrations once under coordination

Do not let every API replica execute all migrations in its startup entrypoint. During rolling deployments, multiple replicas starting together can execute identical migrations simultaneously, causing:

- Concurrent processes attempting to add the same columns or indexes.
- Lock contention.
- Repeated migrations or inconsistent history state.
- Slow or failing replica startups due to DDL.
- Unclear ownership when a deployment migration fails.

Instead, run migrations as a dedicated step/job using coordination locks or the migration framework's built-in locking. Only start serving code that expects the new schema after the job succeeds.

### 6.3. Migrations should be idempotent or have clear state

Idempotent means rerunning causes no unintended side effects. Not all DDL can be written purely idempotently, so workflows must track how far a migration progressed and how to recover if interrupted mid-flight.

Design practices:

- Assign unique migration versions.
- Record status only after transaction commit.
- Wrap in transactions where the database and DDL allow.
- For non-transactional migrations, split into resumable steps.
- Use locks to block concurrent migration runners.
- Verify checksums and state before re-running.
- Never mark a migration successful if only part of the work finished.

IF NOT EXISTS avoids errors when an object already exists, but does not verify the existing object has the right definition. Verify actual data types, constraints, and indexes.

### 6.4. Separate schema migrations from long data backfills

Schema migrations usually create tables/columns/indexes/constraints. Data backfills may run for minutes or hours and need throttling. Separating them helps:

- Bound DDL lock durations.
- Track data progress independently.
- Resume backfills after job interruptions.
- Control database load.
- Keep the application serving during transition.

Avoid running a massive single transaction for an entire backfill if it increases bloat, holds long locks, or strains replication.

## 7. Handling breaking changes

Certain changes can break old applications:

- Dropping or renaming columns.
- Changing data types so old code fails to read them.
- Adding NOT NULL without a compatible default.
- Altering data semantics that old code still assumes.
- Changing serialization or message schema formats.
- Removing enum values still written by old versions.
- Altering keys or relationships shared across services.

### 7.1. Renaming a column

Instead of renaming immediately:

1. Add the new column.
2. Deploy code writing compatibly to both columns.
3. Backfill historical data.
4. Switch reads to the new column.
5. Monitor fallbacks and confirm zero reads on the old column.
6. Drop the old column in a later release.

### 7.2. Adding a NOT NULL constraint

Adding a NOT NULL column immediately can fail if existing rows lack a valid default or trigger heavy table rewrites. A phased approach:

1. Add a nullable column.
2. Deploy code that always writes valid values.
3. Backfill historical rows in batches.
4. Verify zero nulls remain.
5. Add the constraint using an engine-appropriate approach.
6. Update models and validation once the constraint is active.

### 7.3. Changing data types

If changing a type risks precision loss or breaks old code, add a new column with the target type, convert data, verify results, and switch the app. Keep the old column until all consumers migrate.

For currency, timestamps, timezones, JSON, or encodings, define exact conversion rules and test edge cases. Never treat a successful ALTER command as proof that data converted accurately in business terms.

## 8. Safe data backfills

### 8.1. Batching and rate limiting

Backfilling large tables should batch over a stable key:

~~~text
checkpoint = last_processed_id

while records remain:
    fetch one batch after checkpoint
    transform data
    commit
    save checkpoint
    sleep per throttle policy
~~~

Cap each batch by row count or execution time. Tune pacing based on query latency, CPU, I/O, replication lag, and live application load.

### 8.2. Resuming after interruption

Persist checkpoints durably, such as the last processed key or completed ID range. If stopped, the next run resumes from the checkpoint and can safely recheck the final batch.

Update checkpoints after the batch data commits. Recording checkpoints before committing risks skipping rows on crash. Committing data before crashing prior to checkpoint update causes batch replay—hence transforms must be idempotent.

### 8.3. Handling concurrent writes

While a backfill runs, the live application keeps updating rows. Choose a strategy:

- Transactional dual-writes updating both old and new structures.
- Change logs or CDC to apply updates occurring after snapshot.
- Batched backfill followed by a final reconciliation pass.
- Very brief write freeze if business-approved and scheduled.

Without handling concurrent writes, backfills can overwrite newer values with stale ones or miss updates. Decide the strategy before starting the job.

### 8.4. Reconciling after backfill

Do not rely solely on batch completion counts. Verify:

- Source vs. target row counts.
- Null or unconvertible row counts.
- Checksum or comparison mismatches between old and new values.
- Data distributions across business segments.
- Rows updated mid-backfill.
- Fallback rate in new code.
- Replication lag and query errors.

Keep an error log with record IDs and failure reasons without logging sensitive data. Resolve exceptions per business procedures before contracting the old schema.

## 9. Backups, restores, and recovery planning

### 9.1. Defining recovery objectives

Before migrating, determine:

- **RPO (Recovery Point Objective):** maximum tolerable data loss measured in time.
- **RTO (Recovery Time Objective):** target duration to restore service.
- Scope of data to back up: databases, volumes, object storage, uploads, and configs.
- Who is authorized to execute restores and approve traffic cutover.
- Backup storage location, retention, encryption, and access permissions.

Backups must live independently of production volumes. Storing backups on the same host or storage failure domain risks losing both primary data and copies together.

### 9.2. Verifying backups before migration

Minimum procedure:

1. Confirm the most recent backup succeeded.
2. Check timestamp, size, and checksums if available.
3. Inspect backup tool logs.
4. Confirm sufficient WAL/binlogs or transaction logs exist for point-in-time recovery.
5. Practice restoring into an isolated environment.
6. Run integrity checks and business queries.
7. Measure restore duration against RTO.

A backup file's existence does not prove it can restore. Restore rehearsals provide essential proof before destructive migrations.

### 9.3. Snapshots and consistency

Volume snapshots help, yet actively written databases need consistency guarantees. Depending on database and storage, use checkpoints, flushes, freezes, or integrated snapshots. Rely on native backup tools or database-aware backup services to avoid partial-transaction copies.

For PostgreSQL, use logical dumps or physical backups with WAL depending on requirements. For MySQL, use consistent tools and options like properly flagged mysqldump or dedicated physical backups. Choose based on data volume, restore time, and point-in-time recovery goals.

### 9.4. Never treat binary rollback as a restore substitute

Rolling back the application restores old code, not data modified or deleted by migrations. Before destructive migrations, determine whether schema rollback is safe or requires restoring the database from backup.

If a migration wrote new data or dropped old columns, restoring backups loses transactions committed after the backup timestamp. Plan transaction log replay or reconciliation if newer records must be preserved.

## 10. Running migrations in Docker Compose

### 10.1. Separating migrations into a dedicated service/job

Compose example:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

  migrate:
    image: registry.example.com/team/orders-api:2.0
    command: ["./orders-api", "migrate", "up"]
    depends_on:
      db:
        condition: service_healthy
    restart: "no"
    secrets:
      - db_password

  api:
    image: registry.example.com/team/orders-api:2.0
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    secrets:
      - db_password

volumes:
  db-data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

This configuration is illustrative. Ensure the image and application actually support the migration command, read secrets from the configured path, and target the same database. Never commit secret files to repositories. In real Compose deployments, secret management depends on environment and version.

### 10.2. Running migrations intentionally

Run migrations upfront:

~~~bash
docker compose run --rm migrate
~~~

Once it succeeds, deploy the API:

~~~bash
docker compose up -d api
~~~

In the example, **service_completed_successfully** lets the API service depend on successful completion of the migrate service at Compose startup. If the migration fails, do not proceed with deploying code requiring the new schema.

Prevent multiple operators or pipelines from running migrations concurrently. Use locking in the migration framework or CI/CD orchestration so only one migration runner modifies the schema at a time.

### 10.3. Preserving volumes across updates

Do not change volume names across releases without a data migration plan. API images can change tags or digests, while database volumes require stable references.

Before running docker compose down, up --force-recreate, or changing project names, inspect docker compose config and docker inspect to verify volumes. Never use down -v as a default pipeline cleanup step.

## 11. Deploying on orchestration platforms

### 11.1. Kubernetes Jobs for migrations

In Kubernetes, migrations commonly run as a Job or dedicated pipeline step. The Job uses the target release image, connects to the database via appropriate Secrets/ConfigMaps, and exits with a code signaling success or failure.

General flow:

1. Prepare backups and confirm database readiness.
2. Create the migration Job using the chosen image digest.
3. Wait for Job completion and inspect logs/exit status.
4. If successful, update the application Deployment.
5. Monitor rollout and health/readiness.
6. If failed, halt new code deployment and remediate based on actual state.

Do not let every replica run migrations in container entrypoints without clear locking and coordination.

### 11.2. PersistentVolumeClaims and Pod lifecycles

Pods can be recreated or rescheduled across nodes. Data needing preservation must reside on PersistentVolumeClaims or external storage services with suitable semantics rather than ephemeral container filesystems.

Check storage class, access modes, reclaim policies, snapshots/backups, and multi-node attachment behavior. An existing PVC does not automatically guarantee backups exist or data can recover from storage failures.

### 11.3. StatefulSets do not replace migrations

StatefulSets manage stable identities and storage for stateful Pods according to workload characteristics. They do not automatically make database schemas compatible with new application versions. Migrations still require explicit planning, ordering, concurrency control, and recovery procedures.

## 12. Application rollback, schema rollback, and roll-forward

### 12.1. Application rollback

If new code has bugs while the schema stays compatible with old code, roll back the image to the previous digest. This is usually much faster than restoring a database.

Retaining old structures during the compatibility window prevents the new schema from blocking application rollbacks. Also check workers, scheduled jobs, and message consumers, as they may have written data in new formats.

### 12.2. Schema rollback

Schema rollback can be dangerous if new data was already written to new columns or formats. For instance, after storing only first_name and last_name, dropping those columns and reverting to code reading only full_name loses information.

Roll back schemas only when:

- A tested down-migration exists.
- New data can convert backward without information loss.
- No new application instances are still writing to the schema.
- Backups and restore procedures are verified.

Not every migration is cleanly reversible.

### 12.3. Roll-forward

When schemas have changed and new data already exists, rolling forward is often safer: keep the current schema and ship a code fix or follow-up migration to restore service.

For example, if new code reads the wrong column while written data remains valid, release a patch reading the right current structure instead of forcing the database backward.

### 12.4. Decision matrix

| Scenario | Typically suitable approach |
|---|---|
| Code bug, schema still compatible with old version | Roll back application image |
| Additive migration succeeded, new code fails | Roll back code if old code works with expanded schema |
| Backfill interrupted with checkpoints | Pause/resume job per state; do not drop new structures |
| Data converted to new format unreadable by old code | Roll forward or perform verified reverse conversion |
| Migration deleted data irreversibly | Restore backup/PITR per plan or roll forward |
| Wrong volume mounted | Stop writes, identify right volume/source, back up, then remount |

## 13. Risks in production migrations

### 13.1. Long locks and downtime

DDL statements can lock tables or block queries depending on database engine, version, and operation. Before running, know the lock mode, expected duration, online capability, and impact on open transactions.

In PostgreSQL, index creation can often use CREATE INDEX CONCURRENTLY to minimize write blocking, though it has constraints and cannot run inside standard transaction blocks. In MySQL, online DDL algorithms depend on engine, alteration type, and version. Always consult documentation and test against production-sized datasets.

### 13.2. Competing migrations

Multiple replicas or pipelines running identical migrations cause lock contention or inconsistent states. Enforce a single coordinated migration runner using distributed locks or advisory locks. Locks must have timeouts and cleanup handling if a runner crashes.

### 13.3. Message queues and event schemas

Database schema changes often accompany queue message changes. During rolling deploys, old producers and new consumers (or vice versa) coexist. Use schema versioning, optional new fields, sensible defaults, and consumers that ignore unknown fields if supported by the protocol.

Never rename or remove message fields right when new producers start emitting. Transition in phases: consumers read both, producers switch to the new format, old queues drain, then contract.

### 13.4. Caches and sessions

Caches may store serialized objects from the old version. When new code changes formats, use versioned keys or controlled fallback/eviction. Sessions in Redis or databases may be shared across differently versioned replicas; session schemas must stay compatible across the rolling window.

### 13.5. Cron jobs, workers, and background tasks

APIs are not the only components touching schemas. Workers, crons, schedulers, consumers, and admin jobs must also be upgraded or verified compatible. A long-running legacy worker might keep querying a dropped column long after the API finished switching.

Before contracting, verify all running processes, active jobs, legacy deployments, and scheduled tasks.

## 14. Data-preserving upgrade workflow

A practical workflow divides into checkpoints:

### Pre-deployment

1. Record current image digest, schema version, and volume configuration.
2. Verify database volumes or data services match the target environment.
3. Verify backups, WAL/binlogs, and restore rehearsal results.
4. Review release notes and list schema/data changes.
5. Classify migrations as additive, destructive, or data backfills.
6. Confirm old code remains compatible with the expanded schema.
7. Establish RPO, RTO, rollback window, and accountable owners.

### During deployment

1. Run the expand migration via a coordinated single runner.
2. Inspect migration history and logs.
3. Run batched data backfill with checkpoints and throttling.
4. Reconcile data and conversion errors.
5. Deploy compatible application version via rolling update.
6. Monitor healthchecks, readiness, error rates, latency, and database load.
7. Switch reads/writes to new structures once data is ready.

### Post-deployment

1. Confirm all replicas and workers run the new version.
2. Monitor fallback rates, dual-write mismatches, and queries hitting old schemas.
3. Retain old structures throughout the defined rollback window.
4. Verify fresh backups and restore capability.
5. Schedule a separate release to contract the old schema.
6. Drop old structures once all consumers have migrated.
7. Update runbooks, migration history, and recovery plans.

~~~mermaid
flowchart TD
    A["Preflight: backup + schema review"] --> B["Expand migration"]
    B --> C["Batched backfill"]
    C --> D["Data reconciliation"]
    D --> E["Rolling deploy compatible code"]
    E --> F["Switch reads/writes"]
    F --> G["Monitor and hold rollback window"]
    G --> H["Contract in separate release"]
~~~

## 15. Guided practice: upgrading schemas while running the old version

This exercise uses a test database and synthetic data. Never run destructive migrations on production.

### Step 1: create the initial schema

~~~sql
CREATE TABLE customers (
  id BIGINT PRIMARY KEY,
  full_name TEXT NOT NULL
);

INSERT INTO customers (id, full_name)
VALUES
  (1, 'An Nguyen'),
  (2, 'Binh Tran'),
  (3, 'Chi Le');
~~~

Assume API v1 only reads and writes full_name.

### Step 2: expand the schema

~~~sql
ALTER TABLE customers
  ADD COLUMN first_name TEXT,
  ADD COLUMN last_name TEXT;
~~~

Confirm API v1 still accesses full_name cleanly. Do not drop the old column yet.

### Step 3: run a bounded backfill

With simple lab data, migrate a few rows using a known rule. Record processed row counts and inspect target values. In real environments, batch, persist checkpoints, and handle concurrent updates.

### Step 4: deploy compatible code

Run an application version able to read the new structure and fall back to the old one. Verify old and new versions read/write compatibly during transition.

### Step 5: reconcile

Compare row counts, converted values, nulls, and edge cases. Only switch reads exclusively to the new columns after data meets acceptance criteria.

### Step 6: contract after compatibility period

In a separate release, after no code uses full_name and the rollback window ends, consider dropping the old column. Test backup restoration and verify roll-forward plans before applying to real environments.

## 16. Data preservation and migration checklist

Before every version upgrade, confirm:

- Business data resides on named volumes, verified bind mounts, or independent data services.
- Persistent data never relies on container writable layers.
- Volume names, Compose project names, and mount targets are stable.
- Pipelines never run unplanned down -v or volume prunes.
- Backups are verified and restore rehearsals have been conducted.
- RPO/RTO and recovery owners are defined.
- Migrations have versions, checksums, history tracking, and locks.
- Only one migration runner alters schemas at a time.
- Expanded schemas stay compatible with running old versions.
- New code stays compatible throughout schema transitions.
- Data backfills support batching, checkpoints, throttling, and safe reruns.
- Concurrent writes are handled with an explicit strategy.
- Backfilled data is reconciled.
- Workers, crons, consumers, and external integrations are accounted for in the compatibility window.
- Binary rollbacks are not confused with data rollbacks.
- Contract happens only after all old consumers stop using the old schema.
- Roll-forward or restore plans exist before destructive migrations.
- Post-deploy monitoring tracks health, error rates, latency, database load, and migration status.

## 17. Conclusion

Preserving data during upgrades begins with separating data lifecycles from container lifecycles. Images and containers are replaceable, whereas databases, uploads, and business data must reside in volumes or storage services with independent lifecycles, backed by tested backup and restore procedures.

Migrations must preserve compatibility while old and new versions coexist. The expand-contract pattern introduces new structures, deploys compatible code, backfills data, switches read/write paths, and removes old structures only in a later release. Migrations should run via a single coordinated job with history tracking, locking, and resumability—never let every replica execute DDL concurrently at startup.

Application rollbacks do not automatically revert schemas or data. Keep old schemas through the rollback window, verify backups, define RPO/RTO, and prepare roll-forward or restore plans before destructive steps. Combining stable volumes, phased migrations, controlled backfills, reconciliation, and post-deployment observability enables container updates without data loss or unexpected outages.
