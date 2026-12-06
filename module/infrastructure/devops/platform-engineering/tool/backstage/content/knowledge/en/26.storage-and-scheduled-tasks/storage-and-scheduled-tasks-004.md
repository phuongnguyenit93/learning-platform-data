# Managing Data Migrations Alongside Application Versions

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service experience for developers. Backend plugins store configuration, task status, deployment history, and integration metadata in databases. When schemas change, the Platform team must deploy migrations alongside application versions so data is preserved and running backend instances remain compatible throughout the upgrade.

Data migration is part of a release. A new application version may need new tables, columns, indexes, constraints, or transformations of legacy data. If migrations run at the wrong time, run repeatedly, break compatibility with old code, or lack a recovery plan, the portal can go down even though the application image built cleanly.

After this lesson, learners will be able to:

1. Understand the role of Database Service and Knex in Backstage backend plugins.
2. Distinguish application versions from schema/database migration versions.
3. Create and run migrations using Knex.
4. Package migration files with backend plugins.
5. Plan schema compatibility during rolling deployments.
6. Use the expand–migrate–contract strategy to avoid downtime.
7. Choose migration execution timing: plugin startup vs. a dedicated migration job.
8. Manage migration locks, transactions, backfills, and rollbacks.
9. Test upgrades from older schemas and verify data post-migration.

## 2. Why Manage Migrations Alongside Application Versions?

Applications and databases have different lifecycles:

- **Application version** defines code, dependencies, APIs, and how a plugin reads/writes data.
- **Schema version** defines existing tables, columns, indexes, constraints, and data types.
- **Migration history** records which schema changes have been applied to the database.

These three are closely linked but not identical. Deploying a new image does not automatically change the schema; conversely, running a migration does not mean all backend instances have switched to the new code.

For example, Release Insights currently stores the environment name in column `environment_name`. The new version wants to use column `environment`:

1. Old code only reads/writes `environment_name`.
2. A migration adds column `environment`.
3. New code begins writing both columns and reads data using compatibility rules.
4. Legacy data is backfilled into the new column.
5. Once all old instances are decommissioned, code switches to using only the new column.
6. A subsequent migration drops the old column.

If the old column is dropped immediately when deploying new code, running old instances during a rolling update may encounter SQL errors. Therefore, the schema must stay compatible with every application version that can coexist during rollout and rollback.

## 3. Database Service in Backstage

The Backend System provides `coreServices.database` for plugins to access databases via Knex. The Database Service has these characteristics:

- Provides a Knex client scoped to the plugin.
- Gives each plugin its own logical database to reduce data conflicts.
- Handles connections according to `backend.database` configuration.
- Can create logical databases according to backend operator rules.
- Does not manage schema migrations automatically for plugins.

If `backend.database` is unconfigured, a plugin may receive an in-memory SQLite 3 database. Data in that database is lost when the service restarts. This mechanism is useful for local development and testing; production requires configuring a persistent database.

### 3.1. Production Database Configuration

Example using PostgreSQL:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
~~~

Connection values are supplied via deployment environment variables or a secret manager. Do not commit passwords or connection strings containing secrets to the repository.

PostgreSQL is a common production choice in Backstage. In-memory SQLite suits local tests. If using another database engine, test migrations on that exact engine because DDL syntax, transactions, indexes, and locking can differ.

### 3.2. Per-Plugin Database Isolation

Database Service provides a database client within a plugin's context. Therefore:

- Plugins should not read another plugin's internal tables directly.
- Do not rely on another plugin's table names as an API.
- Each plugin owns its own migration history and schema.
- A module running inside a target plugin's logical database should use a separate prefix for its tables and migration bookkeeping to avoid collisions.

If a Catalog module adds tables to Catalog's logical database, use a dedicated prefix for its tables and migration state table. Do not share the target plugin's default migration table name if both maintain independent migration sets.

## 4. Migrations Are the Plugin's Responsibility

Backstage Database Service provides a Knex client, but the framework does not automatically define or execute schema migrations for every plugin. A plugin must:

1. Store migration files inside its package.
2. Obtain the Knex client via `database.getClient()`.
3. Locate the migrations directory within the package.
4. Invoke `knex.migrate.latest()` or its chosen migration tool.
5. Initialize logic depending on the schema only after required migrations finish.

Knex is the standard choice among Backstage plugins. Another tool may be used if there is a clear technical justification, provided equivalent migration history, locking, transactions, packaging, and release controls are ensured.

## 5. Creating Migrations with Knex

### 5.1. Package Structure

Example backend package:

~~~text
plugins/release-history-backend/
├── package.json
├── migrations/
│   ├── 20261101090000_create_release_history.js
│   └── 20261115120000_add_environment_and_status.js
└── src/
    ├── plugin.ts
    ├── index.ts
    └── service/
        └── ReleaseHistoryStore.ts
~~~

Each migration is a small, ordered, uniquely named change. Timestamps paired with brief descriptions are commonly used for sorting and lookup.

### 5.2. Creating Migration Files

In a Backstage workspace:

~~~sh
yarn workspace @internal/plugin-release-history-backend add knex
yarn workspace @internal/plugin-release-history-backend knex migrate:make create_release_history --migrations-directory ./migrations
~~~

The first command adds Knex to the package needing its API/types or CLI. The second creates a new migration file in the `migrations` directory. Files can be created manually if the team uses a custom generator, while preserving naming conventions and formats recognized by Knex.

### 5.3. Writing `up`/`down` Migrations

The first migration creates the release history table:

~~~js
// migrations/20261101090000_create_release_history.js
exports.up = async function up(knex) {
  await knex.schema.createTable('release_history', table => {
    table.uuid('id').primary();
    table.string('component', 255).notNullable();
    table.string('version', 128).notNullable();
    table.string('environment_name', 64).notNullable();
    table.timestamp('created_at').notNullable().defaultTo(knex.fn.now());
    table.index(
      ['component', 'environment_name'],
      'release_history_component_environment_idx',
    );
  });
};

exports.down = async function down(knex) {
  await knex.schema.dropTableIfExists('release_history');
};
~~~

`up` applies schema changes; `down` reverts the corresponding migration. Write `down` to cleanly reverse `up` in development/test environments. However, never assume every production migration can be safely rolled back once the application has written data under the new schema.

The second migration expands the schema with new environment and status columns:

~~~js
// migrations/20261115120000_add_environment_and_status.js
exports.up = async function up(knex) {
  await knex.schema.alterTable('release_history', table => {
    table.string('environment', 64).nullable();
    table.string('status', 32).nullable();
  });
};

exports.down = async function down(knex) {
  await knex.schema.alterTable('release_history', table => {
    table.dropColumn('environment');
    table.dropColumn('status');
  });
};
~~~

Making new columns nullable during the expand phase allows old code to continue inserting without knowing about the new columns. Add `NOT NULL` only after data has been backfilled and every writer supplies a value.

### 5.4. Never Edit Released Migrations

Once a migration has run in any shared environment:

- Do not modify the contents of old migration files.
- Do not rename files already recorded in migration history.
- Do not delete old files from the package.
- Create a new migration to make subsequent schema changes.

Knex stores executed migrations in a history table, typically `knex_migrations`. This table lets the tool know which files completed and which batches were applied. Editing an old file after it ran in production can leave environments with the same migration name but different schemas.

## 6. Integrating Migrations into a Backend Plugin

The plugin retrieves the database service, resolves the migrations directory from its package, and runs migrations:

~~~ts
import {
  coreServices,
  createBackendPlugin,
  resolvePackagePath,
} from '@backstage/backend-plugin-api';

export const releaseHistoryPlugin = createBackendPlugin({
  pluginId: 'release-history',
  register(env) {
    env.registerInit({
      deps: {
        database: coreServices.database,
        logger: coreServices.logger,
        httpRouter: coreServices.httpRouter,
      },
      async init({ database, logger, httpRouter }) {
        const knex = await database.getClient();
        const migrationsDir = resolvePackagePath(
          '@internal/plugin-release-history-backend',
          'migrations',
        );

        if (!database.migrations?.skip) {
          logger.info('Running Release History database migrations');
          await knex.migrate.latest({
            directory: migrationsDir,
          });
        }

        const store = new ReleaseHistoryStore(knex);
        httpRouter.use(await createRouter({ store, logger }));
      },
    });
  },
});
~~~

Order matters: the plugin runs required migrations before instantiating services or registering routes that may query the new schema. If a migration fails, `init` must fail so the backend does not report the plugin ready while the database has an invalid structure.

### 6.1. Packaging the `migrations` Directory

When the package is published or bundled into a backend image, migration files must be included in the artifact. In `package.json`:

~~~json
{
  "files": [
    "dist",
    "migrations"
  ]
}
~~~

If `migrations` is missing from the package artifact, local development may work while the production image fails to find files to execute. Inspect package tarballs or container image contents in CI.

### 6.2. Skipping Migrations on Read-Only Databases

Database Service exposes `database.migrations?.skip`. A plugin can honor this property when migrations are managed by a separate deployment workflow or the database connection is read-only.

Do not enable skip to hide failing migrations. If a plugin expects a new schema version and migrations have not run, the application may start but fail on the first request. The pipeline must verify migrations completed before deploying code that depends on the new schema.

## 7. Knex Migration History, Transactions, and Locks

Knex uses migration history to track applied and pending migrations. Common operations:

| API/CLI | Purpose |
| --- | --- |
| `knex.migrate.latest()` | Run all unapplied migrations |
| `knex.migrate.list()` | List completed and pending migrations |
| `knex.migrate.currentVersion()` | Read the current migration version |
| `knex.migrate.rollback()` | Revert the most recent migration batch |
| `knex.migrate.up()` | Run the next or specified migration |
| `knex.migrate.down()` | Revert the last or specified migration |

Knex runs each migration inside a transaction by default if the database/DDL supports it. Transactions help prevent failed migrations from leaving partial changes in many cases. Some specialized DDL or index operations cannot run inside a transaction; disable transactions for such a migration only after checking database engine constraints.

### 7.1. Migration Locks

Knex uses a lock table to prevent multiple processes from running the same migration batch simultaneously. A process acquires the lock before running migrations; other processes wait for the lock to be released.

Locking reduces the risk of two replicas applying the same migration concurrently. However, locks do not replace a controlled release workflow:

- Long migrations can cause other replicas to wait during startup.
- If a process crashes while holding the lock, migrations may remain blocked until the lock is resolved.
- DDL can hold locks on business tables and impact live requests.
- A migration may succeed while old code is incompatible with the new schema.

If you have verified no migration process is running yet Knex reports a stuck migration lock, you can run `knex migrate:unlock` following Knex operational procedures. Never delete the lock table manually or unlock while a migration is still running.

## 8. Application Versions and Schema Compatibility

Avoid tying a single migration strictly to a single app version and assuming an app rollback automatically rolls back the schema. Determine which set of schemas each code version can read and write.

For example:

| Phase | App Version | Schema Version | Behavior |
| --- | --- | --- | --- |
| Initial | v1 | S1 | Uses only `environment_name` |
| Expand | v1 | S2 | Schema has both `environment_name` and `environment`; v1 code still works |
| Dual-write | v2 | S2 | v2 code writes both columns, reads with compatible fallback |
| Switch read | v3 | S2 | v3 code reads `environment`; may keep writing both during rollback window |
| Contract | v4 | S3 | Schema drops old column after no old app remains |

During a rolling deployment, v1 and v2 may run concurrently for a period. Therefore S2 must be compatible with both. Only after no v1/v2 instances remain and the rollback window has elapsed should the legacy structure be removed.

### 8.1. Expand–Migrate–Contract

This strategy breaks breaking changes into small releases:

~~~mermaid
flowchart LR
  A["S1: legacy column"] --> B["Expand S2<br/>add nullable new column"]
  B --> C["App v2<br/>dual read/write"]
  C --> D["Backfill old rows"]
  D --> E["App v3<br/>read new column"]
  E --> F["Wait for old app versions<br/>and rollback window to end"]
  F --> G["Contract S3<br/>drop legacy column"]
~~~

**Expand:** add new tables/columns/indexes so old code continues working. Avoid directly deleting or renaming objects used by old code.

**Migrate:** deploy code supporting both old and new schemas; dual-write if needed; backfill legacy data in batches; verify counts and correctness.

**Contract:** after all old instances are removed and rollback to old code is no longer needed, drop the legacy columns/tables/indexes.

### 8.2. Why Not Rename or Drop Immediately?

Suppose app v1 queries `environment_name`. If a migration renames the column to `environment` before all v1 instances stop, requests from old instances will fail. If app v2 is deployed before the migration, new code queries a nonexistent column and also fails.

Expand–contract establishes a phase where the schema contains both structures, allowing old and new code to operate concurrently during rollout.

## 9. Backfilling Large Datasets

Schema migrations and data backfills have different operational characteristics:

- **Schema migration:** adds columns, tables, indexes, or constraints; typically must finish before new code uses the structure.
- **Data backfill:** reads and transforms many existing records; can take minutes/hours and place load on the database.

For small tables, backfills can live inside a migration if transactions and runtime are controlled. For large tables, separate them into retryable jobs:

1. Split data into batches by primary key or stable cursor.
2. Process a bounded count per batch.
3. Record a checkpoint or watermark to track progress.
4. Design operations to be idempotent so reruns do not corrupt data.
5. Throttle rate to avoid competing for connections with production requests.
6. Log progress, succeeded count, and error count.
7. Support pausing/resuming and retrying failed records.

Do not run a full-table update statement during startup of every backend replica if it can lock the table for a long time or cause readiness timeouts. Large backfills should be operated as scheduled, monitored jobs with appropriate database permissions.

### 9.1. Batch Backfill Example

Illustrative example processing by ID range:

~~~ts
import type { Knex } from 'knex';

async function backfillEnvironment(knex: Knex) {
  const batchSize = 500;
  let lastId: string | undefined;

  while (true) {
    const query = knex('release_history').select('id', 'environment_name');
    if (lastId) {
      query.where('id', '>', lastId);
    }
    const rows = await query.orderBy('id').limit(batchSize);

    if (rows.length === 0) {
      break;
    }

    await knex.transaction(async trx => {
      for (const row of rows) {
        await trx('release_history')
          .where({ id: row.id })
          .whereNull('environment')
          .update({ environment: row.environment_name });
      }
    });

    lastId = rows[rows.length - 1].id;
  }
}
~~~

This is an illustrative skeleton and must be adapted to your primary key type, sort order, and actual database load. The `whereNull('environment')` condition ensures reruns do not overwrite data already converted or updated by new code.

If a table has non-sequential IDs or records are inserted during backfill, define a snapshot/cutoff or use a watermark plus a final reconciliation pass so no new records are missed.

## 10. Choosing Migration Execution Timing

There are two common deployment patterns.

### 10.1. Migrations at Plugin Startup

The plugin calls `knex.migrate.latest()` inside `init`. Pros:

- Simple, no extra deployment step needed.
- Plugin does not register routes before the schema is ready.
- Knex locks protect processes running migrations concurrently.
- Fits small plugins with fast, backward-compatible migrations.

Cons:

- Multiple replicas may wait on the lock concurrently.
- Startup/readiness probes can be delayed by migrations.
- App runtime needs DDL privileges on the database.
- Harder to control migration timing separately from application rollout.

### 10.2. Dedicated Migration Job in the Pipeline

The pipeline runs a single job using the same release artifact to apply migrations before updating backend replicas.

Pros:

- Full control over timing and concurrency limits.
- Dedicated logs, approvals, timeouts, and outcomes.
- Can use database credentials restricted to DDL privileges for the migration job.
- Backend runtime may only need read/write data permissions once the schema is ready.
- Fits large schemas, multiple replicas, or controlled releases.

Cons: the pipeline must guarantee the migration job completes before deploying code needing the new schema. Failure handling must explicitly halt the app rollout.

### 10.3. Selection Recommendations

| Scenario | Suitable Model |
| --- | --- |
| Local development, small plugins | Startup migrations |
| Single backend replica, fast migrations | Startup migrations can work |
| Multi-replica production | Dedicated migration job is usually easier to control |
| Large backfills or slow DDL | Dedicated job with checkpoints/monitoring |
| Read-only database for app runtime | Dedicated migration job and `migrations.skip` if supported by plugin |
| Breaking changes | Expand–contract or planned maintenance window |

Whichever model you choose, a single release workflow should be responsible for verifying the schema has reached the required version before enabling new code.

## 11. Synchronizing Migrations with the Release Pipeline

A production release should follow a clear order:

1. **Build:** build frontend/backend artifacts and package migration files.
2. **Validate:** run lint, tests, check migration list, and verify compatibility.
3. **Backup:** confirm the latest database backup/snapshot and restore capability.
4. **Preflight:** check connectivity, database privileges, disk space, locks, and estimated duration.
5. **Migrate:** execute the migration job or let plugin startup run migrations per policy.
6. **Verify schema:** verify migration history, tables/columns/indexes, and required record counts.
7. **Deploy app:** roll out backend before or with frontend per compatibility contract.
8. **Canary:** check APIs, logs, error rates, queries, and new data.
9. **Complete:** expand rollout and update the release record.

### 11.1. Release Manifest

Store alongside each release:

| Field | Example |
| --- | --- |
| Application version | `devops-backstage-2026.11.30.2` |
| Plugin package version | `@internal/plugin-release-history-backend@1.4.0` |
| Database engine | PostgreSQL |
| Required schema | `release-history: 20261115120000` |
| Migration artifact | SHA or image digest containing migration files |
| Migration mode | startup or dedicated job |
| Compatibility | App v1.4 compatible with schema S2/S3 |
| Rollback target | App v1.3 compatible with schema S2 |
| Verification | migration list + smoke test |

Schema version can be determined from Knex's migration ledger; the release manifest identifies which application version requires which migration and which versions remain compatible.

### 11.2. Controlling Rollout When a Migration Fails

If the migration job fails:

- Do not proceed with deploying the app version that depends on the new schema.
- Keep the current app version running if the schema remains compatible.
- Collect migration name, error, transaction status, and lock state.
- Verify whether the migration rolled back its transaction or left partial changes.
- Fix the issue via a new migration or forward-fix matching database state.
- Only rerun after confirming schema and lock state.

Do not delete rows from the migration ledger to force a rerun without understanding how far changes were applied. Reconcile actual schema against migration history before intervening.

## 12. Application Rollback vs. Database Rollback

App rollback and schema rollback are two separate decisions:

| Situation | Approach |
| --- | --- |
| New app fails, schema stays backward-compatible | Roll back app, keep expanded schema |
| Migration added nullable column/table | Usually safe to keep new schema when rolling back app |
| Migration already backfilled data | Keep new data; do not reverse-delete if old app is unaffected |
| Migration dropped/renamed old column | Cannot safely roll back old app if schema no longer has that column |
| Migration transformed data destructively | Requires backup/restore or forward-fix; `down` may not restore lost data |

In production, prefer **roll forward** when a migration has modified data or new app instances have already written data. `down` migrations are useful in development/test and for simple reversible schema changes, but they do not replace backups.

Before releases with risky DDL:

- Take a backup/snapshot and test restore.
- Assess lock duration, table size, and index builds.
- Test migrations on a near-production copy of the data.
- Identify compatible app versions before/after the migration.
- Prepare a forward-fix if safe rollback is not possible.

Do not run `rollback --all` in production as a default recovery step. That command can destroy required structures or cause data loss.

## 13. Testing Migrations

Every schema change should be tested from both a fresh database and an existing populated database:

| Test | Goal |
| --- | --- |
| Fresh install | All migrations run from an empty database |
| Upgrade path | Database from older release upgrades to new schema |
| Migration history | Knex accurately records executed and pending migrations |
| Data integrity | Row counts, relations, and values are accurate after migration |
| Idempotent backfill | Re-running the job does not corrupt data |
| Dev/test rollback | `down` returns schema to expected state |
| Compatibility | Old code works against the expanded schema |
| Multi-replica | Multiple processes do not unexpectedly run the same batch concurrently |
| Database dialect | Migrations run on the production engine |
| Performance | Execution time and lock duration are acceptable |

### 13.1. Using Knex to Inspect Migrations

Useful commands:

~~~sh
knex migrate:list
knex migrate:latest
knex migrate:rollback
~~~

Run rollbacks only in test/development databases or environments with an explicit plan. In production, migration jobs should record executed migration names, batch, start/end times, and outcomes.

### 13.2. Testing with Backend Test Utilities

Backstage provides `@backstage/backend-test-utils` and `TestDatabases` to test plugins against test databases. You can:

- Boot the plugin using the test backend harness.
- Use SQLite for fast tests.
- Run additional PostgreSQL Testcontainers if PostgreSQL is your production engine.
- Test migrations from a clean slate.
- Create an older schema version and then apply new migrations.
- Verify queries/services continue working after migrations.

SQLite and PostgreSQL differ in DDL, locking, types, and indexes. SQLite tests alone are insufficient to prove production PostgreSQL migrations will be safe.

## 14. Optimizing Migrations for Production Databases

Certain changes require care depending on table size and engine:

- Adding nullable columns is usually easier to deploy than adding `NOT NULL` immediately.
- Backfill in batches rather than updating millions of rows in one long transaction.
- Creating indexes on large tables requires evaluating locks; PostgreSQL offers `CREATE INDEX CONCURRENTLY`, though it cannot run inside a default transaction.
- When a migration must run outside a transaction, explicitly declare its transaction configuration and test separately.
- Avoid changing column types or constraints in the same release as complex hard-to-rollback code changes.
- Use appropriate lock and statement timeouts; monitor replication lag if the database has replicas.
- Run migrations during low traffic when DDL may impact latency.

Example Knex migration disabling transactions for a PostgreSQL-specific operation:

~~~js
exports.up = async function up(knex) {
  await knex.raw(
    'CREATE INDEX CONCURRENTLY release_history_created_at_idx ON release_history (created_at)',
  );
};

exports.down = async function down(knex) {
  await knex.raw(
    'DROP INDEX CONCURRENTLY IF EXISTS release_history_created_at_idx',
  );
};

exports.config = { transaction: false };
~~~

This example is specific to PostgreSQL. Do not copy these statements verbatim to SQLite/MySQL. Before using, verify your PostgreSQL version, privileges, concurrency behavior, and how Knex handles transactions in your environment.

## 15. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Plugin cannot find migrations directory | Migration files missing from package artifact or wrong resolve path | Check `resolvePackagePath` and `package.json` `files` |
| App reports missing table/column after deploy | Migrations did not run or were skipped | Check `database.migrations?.skip` and Knex migration history |
| Multiple replicas hang at startup | Instances running `migrate.latest()` together or slow migration | Check locks; consider a dedicated migration job |
| Migration reports already locked | Previous process crashed or lock wasn't released | Verify no migration is running before unlocking |
| Migration works locally but fails in production | Different database engine, privileges, or DDL behavior | Test on the same engine and privileges as production |
| Old app errors after migration | Non-backward-compatible schema change | Roll forward compatible schema or roll back app only if schema permits |
| Migration history differs from actual schema | Migration file edited/deleted or ledger modified | Reconcile schema and ledger; plan controlled repair |
| Backfill runs too long | Large batches, missing index, or lock contention | Reduce batch size, add checkpoints, inspect query plan, run as separate job |
| New data overwritten by backfill | Non-idempotent backfill or missing guard condition | Use conditional updates, cutoff, and reconciliation |
| Rollback causes data loss | `down` dropped tables/columns after new app wrote data | Prefer forward-fix/restore; avoid automatic rollback |
| Released package missing migration files | `files` whitelist only includes `dist` | Add `migrations` to package `files` and verify artifact |

### Diagnostic Workflow

1. Record application version, plugin package version, and database engine.
2. Check backend logs for the migration name and first error.
3. Read Knex migration list/history.
4. Inspect the actual schema in the database.
5. Check the lock table and active migration processes.
6. Verify migration artifacts inside the image/package.
7. Determine whether running app versions are compatible with the current schema.
8. Choose forward-fix, app rollback, or restore based on actual data state.
9. Proceed with rollout only after migrations and smoke tests pass.

## 16. Practice Exercise

**Scenario:** The `release-history` plugin of DEVOPS_BACKSTAGE stores release history in PostgreSQL. Version v1 uses the `environment_name` column. Version v2 wants to switch to `environment` and add `status`. The portal runs three backend replicas and uses rolling deployments.

**Requirements:**

1. Configure Database Service for PostgreSQL.
2. Create the initial migration creating the `release_history` table.
3. Create an expand migration adding nullable `environment` and nullable `status` columns.
4. Update v2 code to read with fallback and dual-write both environment columns.
5. Write a batch backfill job with checkpoints and idempotent conditions.
6. Test v1 against expand schema S2.
7. Test v2 with both old and new data.
8. Run the migration job prior to rolling deploy of v2.
9. Verify Knex migration history and data integrity after backfill.
10. Switch code to read only the new column in the next release.
11. Create the contract migration dropping the old column only after no v1 instances remain and the rollback window ends.
12. Test rolling back app v2 to v1 while the schema still retains both columns.
13. Test migrations on a PostgreSQL Testcontainer.
14. Write a runbook handling migration locks and migration failures.

**Completion criteria:** At no point does app v1 run against a schema with the old column dropped; legacy data is fully backfilled; the migration job runs once per release; code and schema have a compatibility matrix; rolling back the app does not require rolling back the schema during the expand phase.

## 17. Pre-Production Checklist

- [ ] Database Service is configured for a persistent database.
- [ ] In-memory SQLite is not used as the production database.
- [ ] The plugin owns its own schema and migrations.
- [ ] Migration files have unique, ordered names and are not edited after release.
- [ ] `up` and `down` are tested in a test environment.
- [ ] Migration files are packaged inside the package artifact.
- [ ] Plugin uses `resolvePackagePath` to locate the migrations directory.
- [ ] `database.migrations?.skip` is enabled only when migrations are managed elsewhere.
- [ ] Schema migrations finish before rolling out code depending on the schema.
- [ ] Concurrently running app versions are compatible with the current schema.
- [ ] Breaking changes use expand–migrate–contract.
- [ ] Large backfills use batches, checkpoints, retries, and monitoring.
- [ ] Migration locks/transactions and timeouts are well understood.
- [ ] DDL on large tables is checked for lock duration.
- [ ] Backup/snapshot and restore procedures are verified.
- [ ] App rollback and database rollback have separate plans.
- [ ] A dedicated migration job is used when production requires rollout control.
- [ ] CI tests fresh install, upgrade path, and production database dialect.
- [ ] Release manifest records app version, plugin version, and required schema.
- [ ] Runbooks exist for migration failures, stale locks, and forward-fixes.

## 18. Takeaways

Backstage Database Service supplies a plugin-scoped Knex client, but plugins are responsible for managing schema migrations. Knex migration history tracks applied changes; migration locks help prevent multiple processes from applying the same batch simultaneously. Application versions and schema versions must be managed as two separate axes: each release must know which schemas the code supports. During rolling deployments, use **expand–migrate–contract** so old and new code run together during transition; backfill large datasets in batches safely and retryably; contract only after old instances and the rollback window expire. For DEVOPS_BACKSTAGE, synchronizing migration artifacts, release manifests, backups, verification, and rollout gates lets you upgrade plugins without disrupting the developer portal or losing data.

## References

- [Backstage — Database Service](https://backstage.io/docs/backend-system/core-services/database/)
- [Backstage — Persisting your TODOs](https://backstage.io/docs/golden-path/plugins/backend/persistence/)
- [Backstage — Database Configuration](https://backstage.io/docs/getting-started/config/database/)
- [Backstage — Deploying to Production](https://backstage.io/docs/next/golden-path/deployment/)
- [Knex — Migrations](https://knexjs.org/guide/migrations)
- [Knex — Migration API and Transactions](https://knexjs.org/guide/migrations.html)
