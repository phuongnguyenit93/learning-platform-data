# Organizing Databases or Schemas per Plugin

## 1. Objectives and Context

Backstage has multiple backend plugins storing data concurrently: Catalog stores entities and relations, Auth stores authentication-related information, Scaffolder stores tasks, and internal plugins may store release history, approvals, or operational metadata. If every plugin created tables in the same data area without conventions, table names could collide, access privileges would be hard to restrict, and one plugin's migrations could affect another plugin.

The Backend System provides `coreServices.database` so each plugin receives a Knex client bound to its own database configuration. The Database Manager can partition data in two primary ways:

- **Database-per-plugin:** each plugin uses its own logical database. This is the default mode.
- **Schema-per-plugin:** multiple plugins share a single PostgreSQL database, but each plugin has its own schema.

Both approaches establish storage boundaries per plugin, making table naming, migrations, connections, and operational permissions clearer to manage. This lesson belongs to the **Storage and Scheduled Tasks** chapter of the DEVOPS_BACKSTAGE module, focusing on choosing and configuring data partitioning.

After this lesson, you will be able to:

1. Distinguish database, schema, and table in Backstage's storage model.
2. Explain how `DatabaseService` provides a separate Knex client per plugin.
3. Choose between database-per-plugin and schema-per-plugin based on infrastructure constraints.
4. Configure default databases and per-plugin overrides.
5. Manage migrations independently per package/plugin.
6. Control connection pools, database privileges, and safe transition workflows.

## 2. Storage Layers to Distinguish

### 2.1. Database Server, Database, Schema, and Table

In PostgreSQL, these concepts form a hierarchy:

| Component | Role | Example |
| --- | --- | --- |
| Server/cluster | PostgreSQL service managing connections and databases | `postgres-prod.internal` |
| Database | Unit containing schemas, tables, and other objects | `backstage` |
| Schema | Namespace grouping objects within a database | `catalog`, `auth`, `scaffolder` |
| Table | Stores structured data rows | `entities`, `tasks`, `release_record` |

Database-per-plugin creates distinct logical databases on a shared PostgreSQL server/cluster. It does not require each plugin to have its own dedicated database server.

Schema-per-plugin keeps a single database and creates separate namespaces for each plugin. For example, schemas `backstage_catalog` and `backstage_auth` can reside together inside the `backstage` database.

### 2.2. Why Partition by Plugin?

Data partitioning provides several benefits:

- **Avoid name collisions:** two plugins can both use a table named `settings` without colliding.
- **Independent migration management:** a plugin can evolve its schema without coordinating migrations across all other plugins.
- **Permission boundaries:** a DBA can grant permissions per database or per schema to corresponding roles.
- **Per-plugin configuration:** each plugin can use its own connection, database name, or pool settings.
- **Easier operational visibility:** know which plugin owns which data during backups, storage checks, and incident investigations.

Database/schema partitioning is a storage and operational boundary. It does not replace API-level authorization, does not automatically encrypt data, and does not guarantee plugins cannot access another plugin's data if the database role still holds overly broad permissions.

### 2.3. Database Service in the Backend System

`coreServices.database` is a plugin-scoped core service. A plugin declares this dependency in `env.registerInit`, then calls `database.getClient()` to obtain a Knex client.

```mermaid
flowchart TD
    B["Backstage backend instance"]
    B --> DM["Database manager"]
    DM --> C["backend.database config"]
    DM --> P1["DatabaseService: catalog"]
    DM --> P2["DatabaseService: auth"]
    DM --> P3["DatabaseService: release-insights"]
    P1 --> D1["Logical DB or schema catalog"]
    P2 --> D2["Logical DB or schema auth"]
    P3 --> D3["Logical DB or schema release-insights"]
```

A plugin receives a client scoped to its `pluginId`. In database-per-plugin mode, the client connects to the logical database created/selected for that plugin. In schema-per-plugin mode, the client is configured to operate within the corresponding schema.

## 3. Database-per-Plugin vs. Schema-per-Plugin

### 3.1. Database-per-Plugin — Default Mode

By default, Backstage creates logical databases named `backstage_plugin_<pluginId>`. For example:

| Plugin ID | Default Logical Database |
| --- | --- |
| `catalog` | `backstage_plugin_catalog` |
| `auth` | `backstage_plugin_auth` |
| `scaffolder` | `backstage_plugin_scaffolder` |

These databases can live on the same PostgreSQL server. The Database Manager supports custom prefixes and per-plugin connection overrides.

Advantages:

- Clear database boundary.
- Separate database credentials/privileges can be granted.
- A plugin can use its own database or connection string.
- DBAs can easily back up/restore individual databases if infrastructure supports it.

Conversely, database-per-plugin may not fit when the organization is only allocated one database, lacks permission to create new databases, or hits managed service database count limits.

### 3.2. Schema-per-Plugin — Sharing a Single PostgreSQL Database

If you can only use a single PostgreSQL database, you can set:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    pluginDivisionMode: schema
```

In this mode, Backstage creates a separate schema for each plugin inside the `backstage` database. For instance, `catalog` and `auth` plugins get independent schemas. `pluginDivisionMode` defaults to `database`; setting `schema` switches partitioning to PostgreSQL schemas.

You can add `schemaPrefix` to avoid colliding with existing schemas:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    pluginDivisionMode: schema
    schemaPrefix: backstage_
```

With this prefix, schemas can be named `backstage_catalog`, `backstage_auth`, and `backstage_scaffolder`. Schema names after prepending the prefix must not exceed PostgreSQL's 63-byte limit. Check the actual length of plugin IDs and prefixes when establishing a naming convention.

### 3.3. Comparing the Two Modes

| Criterion | Database-per-plugin | Schema-per-plugin |
| --- | --- | --- |
| Scope | Separate logical database | Separate schema within the same database |
| PostgreSQL databases | Multiple databases | Single database |
| Privilege separation | Roles/credentials can be granted per database | Privileges can be granted per schema |
| Infrastructure constraints | Requires creating/managing multiple databases | Suitable when only one database is allocated |
| Backup/restore | Can operate per database | Typically handled at database level; schema backup depends on tooling |
| Naming | `backstage_plugin_<pluginId>` by default | Schema per plugin, optional prefix |
| Isolation | Database boundary | Namespace boundary within a database |

Neither option automatically fits every system. Choose based on DBA permissions, managed database policies, backup/restore requirements, isolation level, and number of plugins.

## 4. Using `DatabaseService` in a Backend Plugin

### 4.1. Declaring the Dependency and Obtaining a Knex Client

Plugins access the database via `coreServices.database`, without manually reading connection strings or creating their own pools:

The backend package must include the database driver matching the configuration, such as `pg` for PostgreSQL or `better-sqlite3` for SQLite. If the plugin uses the Knex migration API/CLI, declare `knex` in the backend plugin package dependencies.

```ts
import {
  coreServices,
  createBackendPlugin,
  resolvePackagePath,
} from '@backstage/backend-plugin-api';

export const releaseInsightsPlugin = createBackendPlugin({
  pluginId: 'release-insights',

  register(env) {
    env.registerInit({
      deps: {
        database: coreServices.database,
        logger: coreServices.logger,
      },
      async init({ database, logger }) {
        const knex = await database.getClient();

        if (!database.migrations?.skip) {
          const migrationsDir = resolvePackagePath(
            '@internal/plugin-release-insights-backend',
            'migrations',
          );

          await knex.migrate.latest({
            directory: migrationsDir,
          });
        }

        logger.info('Release Insights database is ready');
      },
    });
  },
});
```

`getClient()` returns a Knex client configured for the current plugin. `resolvePackagePath()` locates the migrations directory inside the backend package, avoiding dependence on the process's current working directory.

`database.migrations?.skip` allows skipping migrations when the environment's connection is read-only. Only enable skip when migrations are executed by another managed process; otherwise, the plugin may start with an outdated schema or missing tables.

### 4.2. Passing the Client to a Repository/Model Layer

Pass the Knex client into the persistence layer instead of having route handlers create connections themselves:

```ts
import type { Knex } from 'knex';

export class ReleaseRepository {
  constructor(private readonly db: Knex) {}

  async listByService(serviceName: string) {
    return this.db('release_record')
      .where({ service_name: serviceName })
      .orderBy('created_at', 'desc');
  }

  async add(input: {
    id: string;
    serviceName: string;
    version: string;
  }) {
    await this.db('release_record').insert({
      id: input.id,
      service_name: input.serviceName,
      version: input.version,
    });
  }
}
```

Do not hard-code schema names into queries like `catalog.release_record` or `backstage_catalog.release_record`. The database service already provides a client scoped to the plugin partition; the plugin only needs to reference table names within its own schema. This allows the same code to run under both database-per-plugin and schema-per-plugin modes.

### 4.3. Do Not Create a New Pool per Request

Call `database.getClient()` during plugin initialization and reuse the client/pool. Do not create a new Knex instance for each HTTP request, as that increases connection count, complicates lifecycle management, and bypasses Backstage's pool configuration.

If the plugin has separate repository/service classes, pass the client into their constructors. Do not export the database client to the frontend or other plugins.

## 5. Organizing Migrations per Plugin

### 5.1. Each Plugin Owns Its Migrations

Migrations belong to the plugin's backend package. For example:

```text
plugins/
  release-insights-backend/
    src/
      plugin.ts
      database/
        ReleaseRepository.ts
    migrations/
      001_init_release_record.js
      002_add_release_source.js
```

Do not place migrations from multiple plugins into a shared directory. Each plugin manages schema versions for the data area it owns.

### 5.2. Creating Tables with Knex Migrations

Example migration creating the `release_record` table:

```js
exports.up = async function up(knex) {
  await knex.schema.createTable('release_record', table => {
    table.uuid('id').primary();
    table.string('service_name', 255).notNullable();
    table.string('version', 100).notNullable();
    table.timestamp('created_at').notNullable().defaultTo(knex.fn.now());

    table.unique(
      ['service_name', 'version'],
      'release_record_service_version_unique',
    );
    table.index(['service_name', 'created_at']);
  });
};

exports.down = async function down(knex) {
  await knex.schema.dropTable('release_record');
};
```

`up` applies changes; `down` reverts the corresponding migration. Migrations should be reversible when safe and meaningful. For irreversible data changes, document a backup/restore plan or compensating migration.

### 5.3. Running Migrations at Plugin Startup

Backstage Database Service does not design business schemas for plugins automatically. Plugins are responsible for running migrations. The pattern in section 4.1 uses:

```ts
const migrationsDir = resolvePackagePath(
  '@internal/plugin-release-insights-backend',
  'migrations',
);

if (!database.migrations?.skip) {
  await knex.migrate.latest({
    directory: migrationsDir,
  });
}
```

Knex records executed migration state so it does not reapply the same migration. When deploying multiple replicas, ensure migrations are coordinated safely. You can run migrations at startup if the workflow and database locks are controlled, or extract them into a one-off migration job run before application rollout. Do not let multiple independent migration processes alter the schema concurrently without coordination.

In a Yarn workspace, add dependencies to the corresponding packages:

```bash
yarn workspace @internal/plugin-release-insights-backend add knex
yarn --cwd packages/backend add pg
```

Only install drivers that the deployment actually uses; if plugins use multiple client types, install all required drivers.

### 5.4. Rolling-Deployment-Compatible Migrations

When multiple backend versions run concurrently during a rollout, migrations should follow the expand/contract pattern:

1. **Expand:** add new columns/tables/indexes in a way that old code still works.
2. **Deploy code:** introduce new code using the new fields, reading both old and new data during transition if needed.
3. **Backfill:** convert old data in retryable batches.
4. **Verify:** confirm no code or records still depend on the old structure.
5. **Contract:** drop old columns/tables in a later release.

Avoid deploying code requiring a new column before the migration adds that column. Also avoid dropping old columns in the same release where previous-version replicas are still accessing them.

## 6. Shared Configuration and Per-Plugin Overrides

### 6.1. Default PostgreSQL Configuration

Plugins sharing the same client type and default connection can inherit the root configuration:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
```

Connection configuration should come from deployment environment variables/secrets. Do not commit real passwords to the repository or expose credentials in logs.

If `backend.database` is omitted, the Database Service defaults to provisioning a separate in-memory SQLite 3 database per plugin. This is convenient for experimentation, but data is lost on backend restart; do not use it for data requiring persistence.

### 6.2. Overriding Database/Connection for a Plugin

Configuration can be placed under `backend.database.plugin.<pluginId>`. For example, the `auth` plugin using its own database and credentials:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    plugin:
      auth:
        connection:
          host: ${AUTH_DB_HOST}
          port: ${AUTH_DB_PORT}
          user: ${AUTH_DB_USER}
          password: ${AUTH_DB_PASSWORD}
          database: backstage_auth
```

Overrides are useful when a plugin has a dedicated database server, database name, or credentials. If a plugin overrides `client` with a different driver type than the root client, the plugin's connection config is used as its own configuration; do not assume it automatically inherits all properties from the base connection.

When a plugin's client type matches the default client or is unset, the plugin configuration extends the root configuration. When a plugin switches to a different client type, its connection configuration is used verbatim; declare all properties required for that driver.

### 6.3. One Plugin Using SQLite, Another Using PostgreSQL

Backstage allows plugins to override the client type as well:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    plugin:
      local-cache:
        client: better-sqlite3
        connection: ':memory:'
```

This is only an example for ephemeral caches/tasks that do not need persistence. Do not use in-memory SQLite for data that must survive restarts or be shared across multiple backend replicas.

### 6.4. Changing the Database or Schema Prefix

With database-per-plugin, you can change the prefix of databases created by Backstage:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: postgres
    prefix: company_backstage_
```

With schema-per-plugin, use `schemaPrefix`:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    pluginDivisionMode: schema
    schemaPrefix: company_
```

`prefix` and `schemaPrefix` serve two different partitioning modes. Do not use them interchangeably.

## 7. Connection Pools and Resource Limits

### 7.1. Pools Managed per Plugin

Each plugin calling `getClient()` receives a Knex connection pool. You can configure the pool globally:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    knexConfig:
      pool:
        min: 0
        max: 5
        idleTimeoutMillis: 30000
```

Or override the pool for a specific plugin:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    knexConfig:
      pool:
        min: 0
        max: 5
    plugin:
      catalog:
        knexConfig:
          pool:
            min: 0
            max: 10
            idleTimeoutMillis: 30000
```

Connection limits must be calculated across the entire backend deployment. If there are `R` replicas and `P` plugins each with pool max `M`, the theoretical total connections can approach `R × P × M`, plus connections for jobs, migrations, and operational tools. This is an upper-bound estimate; pools only open connections on demand.

### 7.2. Idle Pools and Keepalive

For PostgreSQL/MySQL, pools by default can close idle connections after the idle timeout and reopen them when needed. The Database Service does not send periodic queries by default to keep every pool alive.

`backend.database.keepalive: true` enables a periodic `SELECT 1` per plugin if the database/proxy environment requires connections to stay active. The default is `false`. Only enable it when there is a clear operational reason, as it increases background activity on the database.

### 7.3. Budgeting Connections

When choosing `pool.max`:

1. Determine the maximum number of backend replicas during autoscaling.
2. List plugins that actually call `getClient()`.
3. Determine the maximum pool size per plugin.
4. Reserve connections for migrations, admin tasks, and other applications sharing the database server.
5. Check connection limits on PostgreSQL/managed services.
6. Load test with plugin and replica counts close to production.

Do not set a uniformly high `max` for every plugin if only a few plugins have heavy database workloads.

## 8. Access Permissions and Data Security

### 8.1. Database/Schema Creation Permissions

The Database Manager may attempt to create the database if it does not exist and credentials have suitable permissions. If per-plugin credentials lack permission to create databases, a DBA or infrastructure-as-code must pre-create that database.

For PostgreSQL, the management account may also need permission to read the database list to check existence. If a database is configured with per-plugin credentials that lack database creation privileges, the DBA must pre-provision the database. Exact privileges depend on configuration and PostgreSQL version; grant the minimum needed rather than using superuser at runtime.

In schema-per-plugin mode, the DBA must create/grant privileges on the shared database and corresponding schemas. Plugin runtimes should only have necessary privileges on their own schemas.

### 8.2. Least Privilege

- Separate migration/DDL roles from runtime roles if the operational model requires it.
- Grant only `USAGE` and necessary privileges on required schemas/tables.
- Do not grant every plugin read/write access to all other plugins' schemas.
- Store credentials in a secret manager or platform secret mechanism.
- Enable TLS for network connections and verify certificates per organization policy.
- Do not log connection strings or passwords.

### 8.3. Database/Schema Isolation Does Not Replace Authorization

Plugin-scoped database clients help Backstage organize and partition storage. However, if a runtime role has access to all databases/schemas, or a plugin opens arbitrary connections directly, that boundary is no longer a strong security control.

For sensitive data:

- Enforce authorization at the backend API layer.
- Grant appropriately scoped database roles.
- Consider row-level security if multiple tenants share a plugin schema.
- Control migration roles and runtime roles.
- Audit data access per compliance requirements.

Do not use schema-per-plugin to replace a multi-tenant model. Plugins still need to filter by tenant/user and enforce policies in business queries.

## 9. Switching Between Database and Schema Modes

### 9.1. Changing Modes Does Not Migrate Data Automatically

This is a critical operational point: changing `pluginDivisionMode` from `database` to `schema` only instructs the Database Manager to connect to data areas according to the new configuration. It does not automatically move tables or data from old databases into new schemas.

Similarly, enabling `schemaPrefix` on an existing deployment with data will create schemas with the new prefix. Data in old schemas is not automatically copied to the new schemas; plugins may start reading empty new schemas while old data remains in the previous location.

### 9.2. Recommended Cutover Process

Before switching modes:

1. Inventory plugins, current databases/schemas, data sizes, and migration versions.
2. Take a restorable backup and test restoring it in a test environment.
3. Create target databases/schemas and grant privileges prior to deployment.
4. Choose an appropriate data transfer tool: `pg_dump`/`pg_restore`, logical copy, or a verified ETL process.
5. Preserve table names, sequences, indexes, constraints, and required migration metadata.
6. Test plugins against target data and compare record counts and integrity.
7. Schedule a maintenance window or use an appropriate synchronization strategy to prevent split writes during cutover.
8. Deploy the new configuration, verify startup/migrations, and test reading data.
9. Only remove old data areas after confirming application stability and meeting backup retention requirements.

Do not delete old databases/schemas immediately after changing config. Keep a rollback path until you verify the new data is complete and the application is reading/writing the right location.

### 9.3. Switching from SQLite to PostgreSQL

Changing `client` and `connection` from SQLite to `pg` does not migrate data automatically. You must export/import data or run a dedicated migration process while checking dialect differences:

- UUID, timestamp, and boolean data types.
- Index/constraint syntax.
- Transactions and locking.
- Collation/case sensitivity.
- Raw SQL or dialect-specific functions.

Test the migration on a near-production copy of the data before cutover.

## 10. Testing and Troubleshooting

### 10.1. Testing Partitioning

| Case | Expected Result |
| --- | --- |
| Two plugins both create a table named `settings` | No conflict because they reside in separate data areas |
| Plugin `catalog` runs migrations | Only Catalog's schema/database changes |
| Plugin uses schema mode | Queries do not need hard-coded schema names |
| Plugin has a connection override | Connects to the exact specified database/host/credentials |
| In-memory SQLite restarts | Data is lost, matching test/ephemeral intent |
| Runtime role lacks DDL permissions | Startup migration fails clearly or separate migration job handles it |
| Migrations are re-run | Knex does not reapply recorded migrations |
| Multiple backend replicas start simultaneously | Migrations are coordinated/locked safely |

### 10.2. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Data disappears after restart | Using in-memory SQLite | Use a persistent database for data that must be retained |
| Plugin connects to wrong database | Wrong `pluginId` in override or config merge issue | Check `backend.database.plugin.<pluginId>` |
| Plugin tables do not appear | Migrations haven't run or `migrations.skip` is enabled | Check migration logs and migrations directory |
| `permission denied to create database` | Runtime credential lacks database creation permission | DBA pre-creates database or grants minimum required permission |
| New schema empty after enabling prefix | Prefix created new schemas; old data wasn't moved | Copy data and verify before cutover |
| Two plugins collide on tables | Manually sharing connection/schema or hard-coding schema names | Use `coreServices.database` and do not bypass partitioning |
| `relation does not exist` | Query ran before migration or wrong search path/schema | Check migrations, client, and division mode |
| Pool connection exhaustion | `max` too high or requests hold connections too long | Recalculate pool budget; close transactions/cursors properly |
| PostgreSQL refuses connections | Wrong host/port/credentials/TLS or firewall | Check secrets, network policy, and SSL |
| Concurrent migrations locked | Multiple replicas starting together or overlapping migration jobs | Coordinate migrations to run once; check Knex lock and rollout |
| Plugin cannot read another schema | DB/schema permissions disallow it | Grant appropriate permissions if valid use case; avoid broad defaults |

### 10.3. Pre-Production Checklist

- Database client and driver are installed in the backend package.
- `backend.database` uses PostgreSQL or an appropriate persistent database.
- Each plugin has clear data area and migration ownership.
- `pluginDivisionMode` is chosen to match infrastructure constraints.
- `prefix`/`schemaPrefix` is finalized before production data exists.
- Databases/schemas and roles are provisioned.
- Connection pools are sized for replica count and plugins.
- Migrations are tested, backed up, and have a rollback plan.
- Runtime does not use superuser or overly broad DDL credentials.
- Monitoring is in place for connection count, pool wait, migration failures, and storage growth.

## 11. Sample Workflow for DEVOPS_BACKSTAGE

Assume the module includes `catalog`, `scaffolder`, `auth`, and the internal `release-insights` plugin:

1. Choose PostgreSQL as the production database backend.
2. If the DBA provides multiple databases, keep the default `pluginDivisionMode: database` and use `backstage_plugin_<pluginId>` naming.
3. If the DBA provides only a single `backstage` database, configure `pluginDivisionMode: schema` and set `schemaPrefix` before initial initialization.
4. Each plugin declares `coreServices.database` and calls `getClient()` during init.
5. Each backend package owns its own `migrations` directory.
6. Plugins run migrations using Knex before exposing APIs that require data tables.
7. The DBA provisions roles/schemas and least-privilege permissions for runtime/migration.
8. Connection pools are bounded per plugin workload.
9. Backup pipelines and restore drills run periodically; any partitioning change must have a cutover plan.

With this organization, Catalog, Scaffolder, Auth, and Release Insights can share a single PostgreSQL server while maintaining independent data areas and migration histories.

## 12. Practice Exercise

A Backstage instance runs Catalog, Scaffolder, and the internal `release-insights` plugin. The DBA only provides a single PostgreSQL database named `backstage`. Currently, `release-insights` uses in-memory SQLite, so release history is lost after every restart.

Complete the following:

1. Explain why current data is lost and why moving to persistent storage is necessary.
2. Configure PostgreSQL with `pluginDivisionMode: schema` and `schemaPrefix`.
3. Describe the schema each plugin will use.
4. Write plugin init code obtaining `coreServices.database` and calling `getClient()`.
5. Write a migration creating the `release_record` table with a primary key, unique constraint, and index.
6. Explain how `resolvePackagePath` locates the migrations directory.
7. Design runtime and migration role permissions.
8. Calculate the connection budget if there are 3 replicas, 4 database-using plugins, and each pool has `max: 5`.
9. Write a backup, data copy, and cutover plan if the system already has data in an old schema.
10. Propose tests confirming plugins do not overwrite each other's tables.

**Completion criteria:** accurate understanding of database-per-plugin and schema-per-plugin; valid PostgreSQL configuration; plugin obtains Knex client via `DatabaseService`; migrations owned by the plugin; connection pools and permissions bounded; data backed up/cut over with verification.

## Official References

- [Backstage – Database Service](https://backstage.io/docs/backend-system/core-services/database/)
- [Backstage – Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/)
- [Backstage – Switching Backstage from SQLite to PostgreSQL](https://backstage.io/docs/tutorials/switching-sqlite-postgres/)
- [Backstage – Backend Services](https://backstage.io/docs/backend-system/architecture/services/)
- [Backstage – Persisting your TODOs](https://backstage.io/docs/golden-path/plugins/backend/persistence/)
- [Knex – Migrations](https://knexjs.org/guide/migrations.html)
- [PostgreSQL – Schemas](https://www.postgresql.org/docs/current/ddl-schemas.html)
