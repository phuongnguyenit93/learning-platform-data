# Distinguishing a Plugin Database from Data Owned by Other Plugins

## Learning Objectives

After completing this lesson in the **Plugin backend** chapter, you will be able to:

1. Explain why Backstage provisions a dedicated logical database for each backend plugin.
2. Distinguish a plugin-owned database from a shared database server/cluster used by multiple plugins.
3. Use the Database Service to obtain a Knex client for plugin-owned data.
4. Configure default database settings and override connections by plugin ID.
5. Create, run, and manage plugin schema migrations.
6. Determine when to call another plugin's API or service instead of querying its tables directly.
7. Design permissions, connection pools, backups, migrations, and tests around data ownership boundaries.

In the **DEVOPS_BACKSTAGE** module, each backend plugin may persist its own state, such as release history, integration metadata, background tasks, or plugin configuration. Backstage provides the Database Service to give plugins durable storage. However, a plugin must never query internal tables owned by another plugin simply because they reside on the same PostgreSQL cluster. Data ownership boundaries are part of the plugin architecture and must be preserved in code, configuration, migrations, and operations.

## 1. Two Easily Confused Concepts: Database Server and Plugin Database

When we say "each plugin has its own database," we must distinguish three layers:

| Layer | Meaning | Example |
| --- | --- | --- |
| Database server/cluster | Physical or managed database infrastructure | PostgreSQL cluster backstage-prod-db |
| Logical database | Separate database created inside the server/cluster | backstage_plugin_catalog, backstage_plugin_search |
| Plugin-owned data | Tables and records managed by a plugin in its logical database | entities, search_documents, release_records |

Backstage can share a single PostgreSQL cluster across many plugins. By default, the Database Manager creates logical databases by combining the prefix backstage_plugin_ with the plugin ID. Thus, catalog and search have separate logical databases even while connecting to the same PostgreSQL cluster.

```mermaid
flowchart TB
  PG[("PostgreSQL cluster<br/>backstage-prod-db")]
  subgraph DBs["Logical databases"]
    CAT[("backstage_plugin_catalog<br/>Catalog-owned data")]
    SEARCH[("backstage_plugin_search<br/>Search-owned data")]
    AUTH[("backstage_plugin_auth<br/>Auth-owned data")]
    REL[("backstage_plugin_release<br/>Release plugin data")]
  end
  PG --> CAT
  PG --> SEARCH
  PG --> AUTH
  PG --> REL
  C["Catalog backend"] --> CAT
  S["Search backend"] --> SEARCH
  A["Auth backend"] --> AUTH
  R["Release backend"] --> REL
```

This boundary provides several benefits:

- A plugin can evolve its schema and run migrations on its own lifecycle.
- Table names cannot collide with tables from other plugins.
- Connections, credentials, pools, and even database engines can be configured per plugin.
- Backups, restores, permissions, and incident investigations can be scoped more narrowly.
- Plugins can be deployed in separate backend instances without sharing internal tables.

**A separate logical database does not necessarily mean a separate server.** A single cluster can host many logical databases, which still share CPU, memory, disk, network, and cluster connection limits. When stronger resource isolation is required, dedicate a separate instance/cluster to plugins with heavy workloads or special security requirements.

## 2. What Kind of Data Does a Plugin Database Store?

A plugin should own the data it produces and manages throughout its lifecycle. For example:

| Plugin | Data the plugin may own | Other data sources the plugin may reference |
| --- | --- | --- |
| Catalog | Entity processing state, computed relations, and Catalog metadata | SCM repositories, catalog-info.yaml files, identity systems |
| Search | Search documents, index metadata, and indexing state | Catalog entities, TechDocs content, documents from other plugins |
| Auth | Authentication state and metadata per configuration | Identity providers such as OIDC/SAML |
| Scaffolder | Task state, logs, and project creation job status | Git providers, template repositories, Catalog |
| TechDocs | TechDocs backend metadata if applicable | Markdown sources, SCM, object storage |
| Custom Release plugin | Synced release history, deployment mappings, and task state | CI/CD APIs, Catalog entity references |

Not every piece of data displayed by a plugin belongs to that plugin. For instance, the Release plugin may need a Component and its owner from Catalog to display releases by service. Catalog is the owner of entity metadata; the Release plugin only needs to store entity references and the release information it manages itself.

### Rules for Determining Data Ownership

Before creating a table, answer:

1. Which system is the official source of truth (system of record)?
2. Which plugin is responsible for creating, updating, and deleting the data?
3. Does this data need durable storage, or is it rebuildable cache?
4. What data do other plugins need, and through which API/service can they fetch it?
5. When the schema changes, which team owns migrations and compatibility?

If data belongs to another plugin, the current plugin should normally store only a reference or a time-bounded cache. Never copy another plugin's entire tables just to perform convenient joins, as copies go stale and create two competing sources of truth.

## 3. Database Service and Plugin Data Scope

In the new backend system, a plugin requests coreServices.database. The service returns a Knex client bound to the database configuration in app-config.yaml. The Database Service is plugin-scoped; its goal is to give each plugin an isolated data store and encourage plugins to avoid depending directly on another plugin's database.

Backend plugin example:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const releasePlugin = createBackendPlugin({
  pluginId: 'release',
  register(env) {
    env.registerInit({
      deps: {
        database: coreServices.database,
        logger: coreServices.logger,
      },
      async init({ database, logger }) {
        const knex = await database.getClient();

        logger.info('Release plugin database is ready');

        // Pass knex into a model/repository owned by the Release plugin.
        const releaseStore = new ReleaseStore(knex);
        await releaseStore.initialize();
      },
    });
  },
});

export default releasePlugin;
```

In this example:

- pluginId is release and identifies the plugin.
- coreServices.database is the dependency provided by the backend system.
- database.getClient() returns the Knex client for the current plugin.
- ReleaseStore is the repository layer managed by the Release plugin.

Never pass the Release plugin's Knex client to Catalog or Search plugins to read or write their data. Treat the client as an internal persistence detail of the owning plugin.

### What Happens Without Database Configuration?

If backend.database is not configured, the Database Service automatically provides a simple in-memory SQLite 3 database for the plugin. Data in that database is lost whenever the backend restarts. This is convenient for local development or tests that do not require persistence, but it is unsuitable for production state.

## 4. Configuring a Shared PostgreSQL Cluster

Place base settings under backend.database in app-config.yaml. Example:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    prefix: backstage_plugin_
    knexConfig:
      pool:
        min: 0
        max: 5
        idleTimeoutMillis: 30000
```

With this configuration, the Database Manager uses the default PostgreSQL client for plugins and creates logical databases using the prefix plus plugin ID, such as:

| Plugin ID | Default Database |
| --- | --- |
| catalog | backstage_plugin_catalog |
| search | backstage_plugin_search |
| auth | backstage_plugin_auth |
| release | backstage_plugin_release |

Backstage's default prefix is backstage_plugin_. You can replace it with a custom prefix when multiple Backstage deployments share a PostgreSQL cluster to prevent database name collisions.

Never write passwords directly in configuration files committed to Git. Use environment variables or the deployment environment's secret manager. Database names and credentials shown here are illustrative only.

## 5. Overriding Connections per Plugin

You can configure a custom client, connection, and pool per plugin ID under backend.database.plugin, using the plugin name as the config key.

The config key must match the actual plugin ID registered by the backend plugin. If the plugin's client matches the default client or is omitted, the plugin's connection merges with the base configuration. If the plugin selects a different client type, the plugin's configuration is used as-is without inheriting the default client's connection.

### Using the Same PostgreSQL Cluster with Explicit Database Names

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    plugin:
      release:
        connection:
          database: platform_release_store
      catalog:
        connection:
          database: platform_catalog_store
```

release and catalog still use PostgreSQL, but each plugin connects to a designated logical database. Per-plugin connection configuration is useful when databases are pre-provisioned via Terraform/CloudFormation or when database names are assigned by infrastructure teams.

### Using a Different Client for One Plugin

You can use PostgreSQL for most plugins and in-memory SQLite for a plugin that needs only ephemeral data:

```yaml
backend:
  database:
    client: pg
    connection: ${POSTGRES_CONNECTION_STRING}
    plugin:
      preview:
        client: better-sqlite3
        connection: ':memory:'
```

When a plugin's client override differs from the default client, the plugin's connection configuration is used verbatim without inheriting the default PostgreSQL connection. Only install the database drivers actually used in the backend package.

### Configuring a Dedicated Pool per Plugin

A high-traffic plugin may require a different pool configuration:

```yaml
backend:
  database:
    knexConfig:
      pool:
        min: 0
        max: 5
        idleTimeoutMillis: 30000
    plugin:
      release:
        knexConfig:
          pool:
            min: 0
            max: 10
            idleTimeoutMillis: 30000
```

Each plugin calling getClient() receives its own Knex connection pool. PostgreSQL/MySQL pools default to min: 0; the Database Service does not run periodic queries to keep idle connections alive. You can enable backend.database.keepalive: true if your database environment requires periodic SELECT 1 checks, though it is false by default.

When sizing max, calculate total open connections across all plugins and backend replicas. For example, 8 plugins with pool max 5 running across 3 backend replicas can create far more connection load than a single pool of 5.

## 6. Schemas and Migrations Are the Plugin's Responsibility

The Database Manager manages connections and can create logical databases per configuration. It does not design or manage schema migrations for plugins. Each plugin is responsible for creating tables, upgrading schemas, and maintaining compatibility with its own code versions. Built-in Backstage plugins commonly use Knex migrations.

Example package layout:

```text
plugins/
└── release-backend/
    ├── package.json
    ├── src/
    │   ├── plugin.ts
    │   └── database/
    │       └── ReleaseStore.ts
    └── migrations/
        ├── 001_create_releases.js
        └── 002_add_environment.js
```

### Running Migrations

A plugin can invoke knex.migrate.latest() during init:

```ts
import {
  coreServices,
  createBackendPlugin,
  resolvePackagePath,
} from '@backstage/backend-plugin-api';

export const releasePlugin = createBackendPlugin({
  pluginId: 'release',
  register(env) {
    env.registerInit({
      deps: {
        database: coreServices.database,
        logger: coreServices.logger,
      },
      async init({ database, logger }) {
        const knex = await database.getClient();
        const migrationsDir = resolvePackagePath(
          '@internal/plugin-release-backend',
          'migrations',
        );

        if (!database.migrations?.skip) {
          logger.info('Running release database migrations');
          await knex.migrate.latest({
            directory: migrationsDir,
          });
        }

        const store = new ReleaseStore(knex);
        await store.initialize();
      },
    });
  },
});
```

database.migrations?.skip allows skipping migrations, which is useful when connecting to a read-only database or when migrations are executed by a separate deployment step. When skipping migrations, ensure the schema is already in the expected state before starting the plugin.

### Example Table Migration

File migrations/001_create_releases.js:

```js
exports.up = async function up(knex) {
  await knex.schema.createTable('releases', table => {
    table.increments('id').primary();
    table.string('entity_ref').notNullable().index();
    table.string('version').notNullable();
    table.string('environment').notNullable();
    table.string('status').notNullable();
    table.timestamp('created_at').notNullable().defaultTo(knex.fn.now());
  });
};

exports.down = async function down(knex) {
  await knex.schema.dropTableIfExists('releases');
};
```

The releases table is owned by the Release plugin. entity_ref is a reference to a Catalog entity; the plugin does not need to copy catalog_entities or read Catalog's database directly.

### Packaging Migration Files

If the plugin is published as a package, ensure the migrations directory is included in the published package. For example:

```json
{
  "files": [
    "dist",
    "migrations"
  ]
}
```

If migrations/ is missing from the published package, the plugin may work inside the monorepo yet fail when installed into a separate deployment. Inspect the tarball/package contents before publishing.

## 7. Data Owned by Other Plugins: Use Public APIs and Contracts

Backend plugins are designed to operate independently. Under Backstage's architecture, plugins communicate over the network; they do not call internal code directly or query another plugin's database. This allows plugins to be scaled or deployed on separate backend instances.

Example where the Release plugin needs a Component's owner:

- The Release plugin owns releases, deployment_events, and release mappings.
- Catalog owns entities, owners, lifecycles, and relations.
- The Release plugin stores an entity reference such as component:billing/invoice-api.
- When the latest name or owner is needed, the Release plugin calls the Catalog API via its public contract.

Data flow:

```mermaid
sequenceDiagram
  participant R as Release plugin
  participant DB as Release database
  participant C as Catalog API
  participant UI as Release API consumer
  R->>DB: Read releases by entity_ref
  DB-->>R: Release records
  R->>C: Fetch entity by entity_ref
  C-->>R: Entity metadata and owner
  R->>R: Assemble DTO for API
  R-->>UI: Release + Component summary
```

Never write queries like:

```sql
-- Avoid: depends on the Catalog plugin's internal schema
SELECT name, owner
FROM catalog_entities
WHERE name = 'invoice-api';
```

Catalog's table names, column types, and migration rules belong to the Catalog plugin. If Catalog alters its schema, direct SQL queries can break even while the public API remains compatible.

### Appropriate Ways to Share Data

| Need | Approach |
| --- | --- |
| Fetching entities, owners, or relations from Catalog | Call the public Catalog API/HTTP client |
| Checking Scaffolder task status | Call the Scaffolder backend API |
| Finding TechDocs documentation | Use the published TechDocs API/contract or docs URL |
| Adding an Entity Provider or Processor to Catalog | Create a backend module using Catalog extension points |
| Adding a Scaffolder action | Create a module using the Scaffolder actions extension point |
| Sharing logic across multiple plugins | Design a service/library with a stable contract respecting backend communication boundaries |
| Rebuildable external data | Store a cache or projection in the current plugin's database with explicit sync rules |

Backend modules are a special case: a module is installed alongside the plugin it extends and interacts via that plugin's extension points. Modules are not a backdoor for one plugin to read another plugin's database arbitrarily.

A module extending a plugin also receives plugin-scoped services bound to the target plugin's plugin ID. This gives the module the same service context as the target plugin, yet the module should still operate through published extension points and respect the target plugin's schema ownership rather than relying on uncontracted internal tables.

## 8. When Should You Store a Copy or Cache of Another Plugin's Data?

Sometimes a plugin needs external data for fast queries or to avoid repeated API calls. You can store a projection/cache in your own database, provided you maintain clear provenance and update policies.

For example, suppose the Release plugin needs to display owners for 20,000 release records:

| Field | How to Store |
| --- | --- |
| entity_ref | Primary reference key to Catalog |
| release_version | Data owned by the Release plugin |
| deployment_status | Data owned by the Release plugin or synced from CI/CD |
| owner_ref_snapshot | Cache/projection from Catalog with a sync timestamp |
| owner_display_name | Display cache that can be refreshed |

When using projections:

1. Clearly distinguish authoritative fields from cached fields.
2. Store source_updated_at or synced_at to measure staleness.
3. Maintain scheduled/event-driven refresh and retry logic when the source API fails.
4. Handle cases where the source entity is deleted or renamed.
5. Never allow the cache to write back into the source plugin's database.
6. If data is sensitive, enforce permissions before storing and returning it to users.

Caching improves performance but does not confer data ownership. The source plugin remains the authority on schema and business rules for the primary data.

## 9. Database Permissions and Production Operations

### Database Creation Permissions

The Database Manager may attempt to create logical databases if they do not exist yet. If per-plugin credentials lack database creation privileges or database names are infrastructure-managed, pre-create the databases using IaC such as Terraform/CloudFormation before starting Backstage. The Database Manager needs to check whether databases exist; PostgreSQL may require permission to read the database catalog.

Example PostgreSQL privilege to list databases per Backstage documentation:

```sql
GRANT SELECT ON pg_database TO backstage_db_manager;
```

This privilege allows querying the database catalog—it is not a reason to grant superuser privileges to application accounts. Depending on your provisioning workflow, you can separate a provisioning role (creating databases) from each plugin's runtime role (connecting and reading/writing only its own schema).

### Least Privilege per Plugin

Recommendations:

- Use a dedicated database role per plugin or per group of plugins sharing a trust boundary.
- Grant CONNECT only to the assigned logical database.
- Grant only the schema/table privileges required at runtime.
- Grant DDL privileges only to the migration process or migration role.
- Avoid sharing a single superuser account across all plugins.
- Do not grant access to another plugin's database without a reviewed architectural justification.
- Retrieve credentials from a secret manager; never commit passwords to app-config.yaml.

### Connection Pools and Total Connections

The Database Service creates a separate pool for each plugin calling getClient(). Total connections can be estimated as:

max_connections ≈ sum(plugin_pool_max × backend_replicas) + migration/admin/headroom

For example, 6 plugins with pool max 5 across 3 backend replicas can open up to 90 connections for those pools alone, excluding migrations, dashboards, backups, and administrative tasks. Size pool max against PostgreSQL limits and actual traffic rather than configuring each plugin in isolation.

### Backup and Restore

Per-plugin logical databases allow smaller backup/restore scopes, yet still require clear procedures:

1. Map which database belongs to which plugin.
2. Take consistent scheduled backups with appropriate retention.
3. Periodically test restores in an isolated environment.
4. Verify migrations and read queries after restore.
5. If restoring one plugin to an earlier point in time, evaluate whether references to Catalog or external services remain consistent.
6. Document RPO/RTO and operational owners.

## 10. Testing Plugin Databases

Backstage backend test utilities support testing plugins with test databases. For unit tests, in-memory SQLite can be used if queries and migrations are compatible. When production runs on PostgreSQL, you should still run integration tests against PostgreSQL because SQL behavior, constraints, indexes, and types can differ across engines.

Recommended test groups:

- **Migration tests:** an empty database migrates cleanly to the latest schema; re-running existing migrations does not corrupt data.
- **Repository tests:** inserts, updates, queries, and deletes affect only the current plugin's tables.
- **Isolation tests:** the plugin does not accidentally access another plugin's database/schema.
- **API tests:** data from other plugins is fetched via API contracts and handles errors/timeouts.
- **Permission tests:** unauthorized users cannot read sensitive data.
- **Upgrade tests:** upgrading the plugin version does not lose persisted data.
- **Pool tests:** the application closes pools and releases connections cleanly on shutdown.

Do not test only happy-path SQL queries. Test missing data, duplicate keys, transaction rollbacks, failed migrations, and unavailable databases.

## 11. Troubleshooting

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| Plugin starts but data vanishes after restart | Running on in-memory SQLite due to missing database config | Check backend.database and the active client |
| permission denied to create database | Runtime credentials lack privilege to create logical databases | Pre-create the database via IaC and set backend.database.plugin.release.connection.database |
| database does not exist | Wrong database override name or provisioning has not run | Verify prefix, pluginId, and database provisioning infra |
| Plugin connects to the wrong database | Incorrect plugin ID in config or connection override | Compare pluginId against backend.database.plugin.release |
| Migration directory does not exist | Migrations folder was omitted from package or path is wrong | Check resolvePackagePath and package files |
| Migrations re-run or report table exists | Missing migration tracking, out-of-band schema scripts, or concurrent multi-replica startup races | Check migration tables, locking, and deployment procedure |
| One plugin sees another plugin's data | Plugins point to the same database or code opens an external connection | Inspect backend.database.plugin and credentials |
| PostgreSQL runs out of connections | Pool max multiplied by plugins/replicas is too high | Sum pool limits, lower max, and monitor active/idle connections |
| Another plugin's API returns 401/403 | Token or user identity lacks permissions | Inspect service authentication, token scope, and authorization |
| Another plugin's API times out | Dependent plugin is slow or unreachable | Check discovery, networking, timeouts, retries, and circuit breakers |
| Cached external data goes stale | Missing timestamp or sync/retry mechanism | Check synced_at, refresh tasks, and source API |
| Database restore leaves inconsistent data | Plugin was restored to a different point in time than related sources | Check references, sync jobs, and reconciliation procedures |

### Quick Investigation Procedure

1. Record the pluginId and the actual database name the plugin connects to.
2. Check default settings and overrides under backend.database.plugin.
3. Inspect the database identity/role and privileges on that database.
4. Read startup logs, migration logs, and Knex errors.
5. Verify the failing table is owned by the current plugin.
6. If the data belongs to another plugin, inspect the API/service contract and the source plugin's logs.
7. After fixing, run migrations/tests and confirm no impact on other plugins' databases.

## 12. Plugin Database Design Checklist

- [ ] Identified which data the plugin owns and which system is the system of record.
- [ ] Plugin uses coreServices.database in the new backend system.
- [ ] No direct queries against another plugin's internal tables.
- [ ] Public APIs/services or suitable extension points are used for cross-plugin integration.
- [ ] pluginId is unique and matches database override configuration.
- [ ] Production uses a durable database, typically PostgreSQL.
- [ ] Connection settings and credentials are injected from a secret manager.
- [ ] Plugin has its own logical database or dedicated connection.
- [ ] Versioned schema migrations exist and migration files are packaged.
- [ ] Plan is in place for database creation privileges or pre-provisioning before deploy.
- [ ] Pool max is sized across total plugins and backend replicas.
- [ ] Backups, restore tests, retention, and operational ownership are defined.
- [ ] Cached/projected external data includes timestamps and refresh mechanisms.
- [ ] Integration tests verify isolation, APIs, permissions, and migrations.

## 13. Hands-on Exercise

**Context:** The Platform team is building release-backend to store release and deployment history per Component. The plugin needs to read owners and Component names from the Software Catalog. A PostgreSQL cluster has already been provisioned for Backstage; the team wants to ensure Release data does not depend on Catalog's internal schema.

**Requirements:**

1. Create a backend plugin with pluginId: release.
2. Declare the coreServices.database dependency and obtain a Knex client via database.getClient().
3. Configure a dedicated PostgreSQL logical database for release.
4. Create a migration for the releases table containing entity_ref, version, environment, status, and created_at.
5. Run migrations using knex.migrate.latest() and honor database.migrations?.skip.
6. Create a ReleaseStore repository that interacts solely with Release-owned data.
7. Store the entity reference component:billing/invoice-api rather than copying Catalog entities into Release tables.
8. When owner or title is needed, call the Catalog API via its public contract and handle errors/timeouts.
9. Optionally build a cache/projection with synced_at, never writing back to the Catalog database.
10. Write tests for migrations, repository, API integration, unauthorized users, and unavailable database.
11. Verify the Release database role cannot access Catalog's internal database.

**Completion criteria:** The Release plugin uses a dedicated logical database; migrations run cleanly on an empty database; release records are queryable by entity reference; Catalog data is retrieved via API; no queries touch Catalog tables; credentials and pools are securely configured; and tests demonstrate isolation.

## 14. Self-Check Questions

1. How does a per-plugin logical database differ from a separate database server?
2. Why does Backstage default to creating databases with the backstage_plugin_ prefix plus the plugin ID?
3. What service does coreServices.database provide, and what does getClient() return?
4. Why is in-memory SQLite unsuitable for production persistence?
5. Does the plugin database manager automatically handle schema migrations?
6. How is backend.database.plugin used to configure individual plugins?
7. Why should the Release plugin store entity_ref instead of reading catalog_entities directly?
8. When is a backend module permitted to use another plugin's extension point?
9. Why must total connection pools be calculated across all plugins and backend replicas?
10. If per-plugin credentials are used and the database does not yet exist, what must be prepared?

**Hints:** A logical database is a separate database within the same server/cluster; prefix plus pluginId forms the database name; coreServices.database provides the Database Service and getClient() returns a Knex client; in-memory SQLite loses data on restart; plugins own migrations; overrides configure client/connection/pool; Catalog data belongs to the Catalog plugin and must be fetched via API; a module extends its target plugin via extension points in the same backend instance; pool size multiplies by replicas; and databases must be pre-provisioned with appropriate permissions before startup.

## References

- [Backstage – Database Service](https://backstage.io/docs/backend-system/core-services/database/) — coreServices.database, Knex client, plugin scope, migrations, and connection pools.
- [Backstage – Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/) — default database names, prefix, connection overrides, and database creation privileges.
- [Backstage – Architecture Overview](https://backstage.io/docs/overview/architecture-overview/) — per-plugin logical databases and rationale for data isolation.
- [Backstage – Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/) — plugin isolation and network communication.
- [Backstage – Backend Services](https://backstage.io/docs/backend-system/architecture/services/) — service references, dependency injection, and service scopes.
- [Backstage – Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/) — modules, extension points, and boundaries with the target plugin.
- [Backstage – Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/) — designing plugin extensibility contracts.
- [Backstage – Persisting your TODOs](https://backstage.io/docs/golden-path/plugins/backend/persistence/) — Knex migration example, resolvePackagePath, and packaging migration files.

Examples in this lesson are based on Backstage's current Database Service and Database Manager. Configurations, drivers, migrations, and database provisioning workflows may vary by release or infrastructure; verify against your exact Backstage version and organizational database policies before deploying.
