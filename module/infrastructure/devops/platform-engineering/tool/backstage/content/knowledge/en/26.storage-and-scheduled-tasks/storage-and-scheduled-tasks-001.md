# Choosing PostgreSQL for Production Deployment According to Support Guidelines

## Learning Objectives

After this lesson, you will be able to:

- Explain why PostgreSQL is Backstage's preferred database choice for production.
- Distinguish production PostgreSQL from in-memory SQLite used in development and testing.
- Install the PostgreSQL driver and configure `backend.database`.
- Manage per-plugin databases using the Database Manager.
- Override connection, database name, and pool settings per plugin.
- Protect credentials, TLS, and connections to managed PostgreSQL.
- Understand that migration responsibility belongs to each backend plugin.
- Use `DatabaseService` and Knex to query data safely.
- Calculate connection pools based on the number of replicas and plugins.
- Prepare backup, restore, monitoring, and pre-release checks.

## 1. Why Choose PostgreSQL for Backstage Production?

Backstage stores operational data for many backend plugins such as Catalog, Auth, Scaffolder, Search, and organization-developed plugins. Data must persist across restarts, support multiple backend instances, and be able to be backed up and restored when incidents occur.

The Backstage architecture documentation highlights two primarily tested databases:

| Database | Suitable Role |
| --- | --- |
| **PostgreSQL** | Preferred database for production |
| **SQLite** | Primarily used as an in-memory database for mocks, development, and testing |

MySQL variants are reported to work via Knex, but are not as thoroughly tested as PostgreSQL. Therefore, when deploying Backstage in production according to official support guidelines, PostgreSQL should be chosen. [Architecture Overview](https://backstage.io/docs/next/overview/architecture-overview/)

In-memory SQLite loses data when the process restarts. It is useful for quickly running a local Backstage app, but is not suitable as a persistent data store for production. [Database](https://backstage.io/docs/getting-started/config/database/)

## 2. Database Architecture in Backstage

Backstage provides `DatabaseService` to backend plugins via the core service `coreServices.database`. The service returns a Knex client configured according to `app-config.yaml`.

The Database Manager creates a separate logical database for each plugin. By default, the database name has the format:

**backstage_plugin_ + pluginId**

For example:

| Plugin ID | Default Database |
| --- | --- |
| auth | backstage_plugin_auth |
| catalog | backstage_plugin_catalog |
| scaffolder | backstage_plugin_scaffolder |
| search | backstage_plugin_search |
| deployment | backstage_plugin_deployment |

These databases can reside on the same PostgreSQL server or cluster. Separating logical databases helps plugins manage schemas and migrations independently, avoid table name collisions, and reduce direct dependencies between plugins. [Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/)

~~~mermaid
flowchart TD
    APP[Backstage Backend]
    APP --> DM[Database Manager]
    DM --> AUTH[Auth Database]
    DM --> CAT[Catalog Database]
    DM --> SCAF[Scaffolder Database]
    DM --> SEARCH[Search Database]
    DM --> CUSTOM[Custom Plugin Database]
    AUTH --> PG[(PostgreSQL)]
    CAT --> PG
    SCAF --> PG
    SEARCH --> PG
    CUSTOM --> PG
~~~

Separating databases per plugin does not mean every plugin must have its own PostgreSQL server. A single PostgreSQL instance can serve multiple plugin databases. Infrastructure, access permissions, and scalability can be managed centrally.

## 3. Installing the PostgreSQL Driver

The backend package requires the PostgreSQL driver `pg`:

~~~bash
yarn --cwd packages/backend add pg
~~~

Only install the driver for the database type actually used. If all plugins use PostgreSQL, `pg` is the required driver. There is no need to install `better-sqlite3` for production unless a specific plugin is configured to use SQLite. [Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/)

After installing, verify that the dependency is saved in `packages/backend/package.json` and the lockfile is updated in the same deployment change.

## 4. Basic PostgreSQL Configuration

Backstage reads database configuration from `backend.database` in `app-config.yaml` or the corresponding environment configuration file.

Example shared configuration:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
~~~

Environment variable meanings:

| Variable | Meaning |
| --- | --- |
| POSTGRES_HOST | DNS or address of the PostgreSQL endpoint |
| POSTGRES_PORT | PostgreSQL port, typically 5432 |
| POSTGRES_USER | Database user used by Backstage |
| POSTGRES_PASSWORD | Database user password |

This example shares a single PostgreSQL endpoint. The Database Manager will create databases per plugin if permissions and the environment allow. Declaring a shared database name is not required because logical database names are managed per plugin. [Database](https://backstage.io/docs/getting-started/config/database/)

Do not commit real passwords to Git. Inject environment variables from a secret manager, Kubernetes Secret, CI/CD secrets management system, or the secret injection mechanism used by your deployment platform.

## 5. Separate Databases per Plugin

The Database Manager uses the root configuration as the default for plugins. You can override the database name or connection under `backend.database.plugin`, with the subkey being the plugin ID.

### 5.1. Changing the Database Name for a Plugin

Example using a database name provisioned by the operations team for the Auth plugin:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    plugin:
      auth:
        connection:
          database: backstage_auth_prod
~~~

In this example, Auth uses the database `backstage_auth_prod`; other plugins continue using default names with the prefix.

### 5.2. Changing the Database Prefix

When multiple Backstage deployments share a PostgreSQL instance or cluster, you can change the prefix to separate namespaces:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    prefix: portal_prod_
~~~

With this prefix, Catalog can use `portal_prod_catalog` and Auth uses `portal_prod_auth`. Choose a stable prefix tied to the environment or deployment to prevent two Backstage instances from accidentally pointing to the same database.

### 5.3. Per-Plugin Connection

You can configure each plugin to use a separate database, user, or credentials:

~~~yaml
backend:
  database:
    client: pg
    connection: postgresql://base_user:${BASE_DB_PASSWORD}@postgres.internal:5432
    plugin:
      auth:
        connection: postgresql://auth_user:${AUTH_DB_PASSWORD}@postgres.internal:5432/backstage_auth
      catalog:
        connection: postgresql://catalog_user:${CATALOG_DB_PASSWORD}@postgres.internal:5432/backstage_catalog
~~~

This is useful when infrastructure is provisioned via Terraform, CloudFormation, or a managed database platform and each plugin is issued separate database credentials. If using a URI, URL-encode passwords containing special characters such as `@`, `:`, `/`, or `#`; object-style connection configuration is generally easier to manage.

When a plugin has a `client` configuration different from the root client, the plugin's connection config is used as-is rather than inheriting the root PostgreSQL configuration. If the client does not change, the per-plugin configuration can extend the shared configuration according to Database Manager rules.

### 5.4. Using PostgreSQL for Most Plugins, SQLite for a Specific Plugin

Backstage allows overriding `client` at the plugin level. The example below illustrates this configuration capability; for production, only use SQLite if that plugin truly does not require persistent data:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    plugin:
      local-demo:
        client: better-sqlite3
        connection: ':memory:'
~~~

Do not use an in-memory configuration for data that must survive restarts. [Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/)

## 6. Managing Databases When the Account Lacks `CREATE DATABASE` Permission

In production environments, a database administrator may create databases via Terraform or a separate provisioning workflow. Backstage's runtime account is typically restricted and lacks permission to create new databases.

When credentials in per-plugin configuration lack permission to create databases, you must:

1. Pre-create the database for each plugin.
2. Ensure the database name matches `backend.database.plugin`, the plugin ID key, and the `connection.database` field.
3. Grant connect and necessary schema operation privileges to the database user.
4. Grant read permission on database metadata so the Database Manager can check database existence if required by the configuration.
5. Confirm Backstage does not need to create new databases at startup.

According to Backstage documentation, if per-plugin credentials are used because the root account lacks database creation permissions, the database must exist before the service starts. The database service will use the existing database and will not create it using an unprivileged credential. For PostgreSQL, the guide notes that read access to the `pg_database` catalog may be needed in some existence-check configurations:

~~~sql
GRANT SELECT ON pg_database TO backstage_runtime;
~~~

Only grant necessary privileges to the operational role and verify against your organization's PostgreSQL security policy. [Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/)

## 7. Securing Connections and Credentials

Production databases store Catalog data, identities, task state, and plugin data. Connections must be encrypted and credentials must be managed as secrets.

### 7.1. TLS and Certificate Verification

When PostgreSQL resides outside the host or cluster running Backstage, enable TLS and verify the server certificate. For managed PostgreSQL services, use the provider's official CA bundle.

Example node-postgres SSL configuration:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      ssl:
        rejectUnauthorized: true
        ca:
          $file: /etc/backstage/certs/postgres-ca.pem
~~~

The CA path must exist inside the Backstage container or runtime. Do not set `rejectUnauthorized: false` as a quick fix for production certificate errors, as doing so prevents the client from verifying the server's identity.

### 7.2. Separating Runtime Credentials from Provisioning Credentials

The Database Manager may need database creation permissions during bootstrap. Runtime plugins only need permissions to use their own database and schema. If infrastructure requires least privilege:

- Use a provisioning account to create databases and roles.
- Use a runtime account with connect and required DDL/DML permissions within the corresponding database.
- Configure per-plugin connections when separate credentials are needed.
- Do not use a PostgreSQL superuser for the Backstage runtime.

Migrations may require privileges to create tables, indexes, and alter schemas. Explicitly decide whether migrations run under the runtime role or a dedicated migration role in the pipeline.

### 7.3. Managed PostgreSQL and IAM Authentication

Backstage configuration documentation provides guidance on connecting to managed PostgreSQL services using specific connection types. These options can help avoid static passwords:

| Platform | Configuration Mechanism |
| --- | --- |
| AWS RDS | `type: rds`, region, IAM authentication, and SSL CA bundle |
| Google Cloud SQL | `type: cloudsql` with instance connection name and Cloud IAM |
| Azure Database for PostgreSQL | `type: azure` with token credential and renewal mechanism |

Example AWS RDS IAM:

~~~yaml
backend:
  database:
    client: pg
    connection:
      type: rds
      region: ap-southeast-1
      ssl:
        ca:
          $file: /etc/backstage/certs/rds-ca-bundle.pem
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
~~~

With IAM authentication, the PostgreSQL user must be configured with the corresponding `rds_iam` role on RDS. The connection must use TLS and the CA bundle to verify the server. Do not add a static password to the configuration if the connector issues short-lived tokens.

The `type` and token credential properties depend on the connector and Backstage version in use. Cross-check the provider's documentation before applying to a live environment. [Database: AWS, Google Cloud, and Azure](https://backstage.io/docs/getting-started/config/database/)

## 8. Connection Pools and Connection Limits

Each plugin calling `database.getClient()` receives its own Knex connection pool. When Backstage has many plugins and many backend replicas, the total number of connections can grow rapidly.

You can configure a default pool for plugins:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    knexConfig:
      pool:
        min: 0
        max: 5
        idleTimeoutMillis: 30000
~~~

Backstage Database Service allows configuring the Knex pool under `backend.database.knexConfig`, and overriding per plugin under `backend.database.plugin`, with the subkey being the plugin ID and the `knexConfig` field. The example above limits each plugin pool to a maximum of 5 connections in the shared configuration.

### 8.1. Estimating Total Connections

When sizing PostgreSQL, estimate total connections using the formula:

\[
Connections_{max} \approx Replicas \times
\sum_{plugin=1}^{n} PoolMax_{plugin}
\]

For example, Backstage runs 3 replicas, has 8 active plugins, and each plugin has a pool max of 5:

\[
3 \times 8 \times 5 = 120
\]

This number is the theoretical ceiling if all pools reach max simultaneously. You must add connections from migration jobs, monitoring, admin tools, and other services sharing PostgreSQL.

Do not increase `pool.max` just to work around timeout errors. First inspect slow queries, connection leaks, transaction hold times, and PostgreSQL's `max_connections` limit.

### 8.2. Idle Connections and Keepalive

PostgreSQL and MySQL pools default to `min: 0` per Knex recommendations. The Database Service does not send periodic queries to keep idle pools active; Knex can close idle connections after the timeout and reopen them when needed.

If the database environment or network requires keeping connections active, you can enable:

~~~yaml
backend:
  database:
    keepalive: true
~~~

`keepalive` defaults to `false`. Only enable it when there is a specific operational reason, because keeping idle connections alive increases the number of active sessions on PostgreSQL. [Database Service](https://github.com/backstage/backstage/blob/master/docs/backend-system/core-services/database.md)

### 8.3. Overriding the Pool for Heavy Plugins

A read-heavy plugin may need a different pool than the rest:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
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
~~~

When increasing the pool for Catalog, recalculate total connections across all backend replicas. Each plugin has its own pool, so `max` cannot be treated as a global limit for the entire Backstage instance.

## 9. Using `DatabaseService` in a Backend Plugin

Plugins should not manually create connections with `pg` for a separate database if the need can be met by core `DatabaseService`. Using the service allows operators to manage connections, clients, and plugin databases centrally.

Declaring the dependency:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        database: coreServices.database,
      },
      async init({ database }) {
        const client = await database.getClient();
        // Pass the client to the plugin's model/repository.
      },
    });
  },
});
~~~

`getClient()` returns a Knex client configured for the plugin. The database name and pool are selected by the Database Manager based on `pluginId` and runtime configuration. [Database Service](https://github.com/backstage/backstage/blob/master/docs/backend-system/core-services/database.md)

### 9.1. Separating Models from HTTP Routes

Do not write SQL directly inside route handlers. Create a model or repository to encapsulate queries and transactions:

~~~ts
import type { Knex } from 'knex';

export class DeploymentStore {
  constructor(private readonly db: Knex) {}

  async getByEntityRef(entityRef: string) {
    return this.db('deployment_snapshots')
      .where({ entity_ref: entityRef })
      .first();
  }
}
~~~

Routes only call the model and convert results into HTTP responses. This approach enables testing queries independently, reusing logic, and evolving schemas more easily.

### 9.2. Using Transactions for Multi-Table Changes

If a business operation updates multiple tables, use a transaction to ensure changes succeed or roll back together:

~~~ts
await client.transaction(async trx => {
  await trx('deployment_snapshots')
    .where({ entity_ref: entityRef })
    .update({ status: 'healthy' });

  await trx('deployment_events').insert({
    entity_ref: entityRef,
    event_type: 'status-updated',
  });
});
~~~

Do not hold a transaction open while waiting on external APIs or slow operations. Long-running transactions hold connections and locks for extended periods, reducing throughput and risking deadlocks.

## 10. Managing Schema Migrations

Backstage Database Service provides a Knex client, but does not automatically manage schema migrations for plugins. Plugins are responsible for defining and running migrations in their own way. Built-in Backstage plugins typically use Knex migrations. [Backend Plugins](https://backstage.io/docs/plugins/backend-plugin/)

### 10.1. Organizing the Migrations Directory

Example:

~~~text
plugins/deployment-backend/
├── migrations/
│   ├── 20260101000000_init_deployment_snapshots.ts
│   └── 20260102000000_add_deployment_events.ts
└── src/
    ├── database/
    │   └── DeploymentStore.ts
    └── plugin.ts
~~~

Migration names should have timestamps or a stable ordering. Do not edit migrations that have already run in production; create a new migration for subsequent schema changes.

### 10.2. Running Migrations at Plugin Initialization

Example using the current Database Service:

~~~ts
import {
  coreServices,
  createBackendPlugin,
  resolvePackagePath,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        database: coreServices.database,
        logger: coreServices.logger,
      },
      async init({ database, logger }) {
        const client = await database.getClient();
        const migrationsDir = resolvePackagePath(
          '@internal/plugin-deployment-backend',
          'migrations',
        );

        if (!database.migrations?.skip) {
          await client.migrate.latest({
            directory: migrationsDir,
          });
        }

        logger.info('Deployment database is ready');
      },
    });
  },
});
~~~

`database.migrations?.skip` allows skipping migrations in special situations, such as when a plugin only connects to a read-only database. Do not use this option if the schema needs to be created or upgraded during deployment.

### 10.3. Making Backward-Compatible Schema Changes

With systems running multiple backend replicas, a new version may be deployed while old instances are still serving requests. Therefore, migrations should follow an expand-and-contract approach:

1. Add new columns or tables while keeping old code working.
2. Deploy new code that can read/write the new structure.
3. Backfill data in batches if needed.
4. Shift traffic completely to the new code.
5. Drop old columns or structures in a later migration.

Avoid renaming or dropping columns that running code still needs. Test migrations against a dataset copy close to production size before release.

### 10.4. Migrations and Database Privileges

The runtime role must have sufficient permissions for migrations if migrations run at plugin startup. If the organization uses a dedicated migration job:

- Run migrations using a role granted DDL privileges.
- Keep only necessary DML privileges on the runtime role once the schema is ready.
- Ensure the migration job completes before rolling out code that depends on the new schema.
- Do not let multiple independent pipelines run uncontrolled migrations concurrently.

Knex has migration bookkeeping and locking to manage migration progress, but the release process still needs to ensure proper ordering and rollback capability.

## 11. Backup, Restore, and Availability

Production PostgreSQL must be operated as a critical data service for Backstage.

### 11.1. Backup and Point-in-Time Recovery

Choose a backup strategy aligned with your organization's RPO/RTO:

- Scheduled automated backups.
- Point-in-time recovery if supported by managed PostgreSQL.
- Backups prior to major migrations or high-risk schema changes.
- Store backups separately from the primary database.
- Encrypt backups and restrict restore permissions.

A backup is only valuable once restore capability has been verified. Conduct restore drills in a separate environment and confirm Backstage can start, plugin migrations succeed without errors, and critical data is readable.

### 11.2. High Availability and Failover

For production requiring high uptime, use managed PostgreSQL HA or a PostgreSQL cluster with tested failover. Backstage must connect through an endpoint targeting the primary/writer when plugins perform writes.

After failover, check:

- Whether the connection pool recovers when old connections are closed.
- Whether the backend retries transient connection errors appropriately.
- Whether in-flight transactions handle errors safely.
- Whether health/readiness probes reflect database status.
- Whether alerts fire when connection exhaustion or replication lag increases.

Do not blindly retry write operations indefinitely if you do not know whether the previous operation committed. For operations that can be retried, design idempotency keys or check state before repeating.

### 11.3. Monitoring

Monitor at a minimum:

| Metric | Signals to Watch |
| --- | --- |
| Active connections | Approaching the `max_connections` limit |
| Idle connections | Pool holding many inactive connections |
| Connection wait/acquire time | Requests waiting long for connections |
| Query latency | Slow queries or sudden spikes |
| Lock waits/deadlocks | Transactions contending for resources |
| Disk usage | Database storage growing rapidly |
| CPU, memory, IOPS | Database under heavy load |
| Backup age/restore status | Backups not running or untested |
| Replication lag | Replicas lagging behind primary |

Correlate database metrics with backend plugin logs to identify which plugin generates high query volume or holds connections too long.

## 12. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `ECONNREFUSED` | Wrong host/port, PostgreSQL not running, or network policy blocking | Check endpoint, firewall, DNS, and database status |
| `password authentication failed` | Wrong username/password or secret not injected | Check secret reference and database role |
| `database does not exist` | Plugin database not created or misconfigured name | Check prefix and `connection.database` under `backend.database.plugin` by plugin ID |
| `permission denied to create database` | Runtime credential lacks database creation permission | Pre-provision database and grant appropriate privileges |
| TLS certificate error | Wrong CA bundle or untrusted certificate | Update CA bundle and verify hostname |
| `too many connections` | Combined pools across plugins/replicas exceed limit | Recalculate connection budget and reduce pool max |
| Query timeout | Slow query, lock, or exhausted pool | Inspect query plan, locks, and connection wait |
| Migration table/column missing | Migrations not run or run against wrong database | Check migration directory and plugin database |
| Migration permission denied | Runtime role lacks DDL privileges | Grant migration role privileges or run a migration job |
| Data lost after restart | Using in-memory SQLite | Switch to PostgreSQL persistent storage |
| Plugin writes to wrong database | Wrong `pluginId` or connection override | Check plugin ID and per-plugin config |
| Pool fails to recover after failover | Old connections closed or improper retry behavior | Check pool, timeouts, and driver behavior |

## 13. Checklist for Choosing PostgreSQL in Production

Before taking Backstage to production, verify:

- [ ] PostgreSQL version is supported by the database platform with an upgrade plan.
- [ ] `pg` driver is installed in the backend package.
- [ ] `backend.database.client` is set to `pg`.
- [ ] Host, port, and credentials are sourced via secret injection.
- [ ] TLS verifies the server certificate.
- [ ] Logical databases for plugins are provisioned or Database Manager has creation permission.
- [ ] Database prefix does not collide with other deployments.
- [ ] Plugin-specific overrides match exact `pluginId`s.
- [ ] Runtime database role is not a superuser.
- [ ] Connection pool is sized for replica count and plugins.
- [ ] Migrations have an execution, monitoring, and rollback process.
- [ ] Backup, restore, and point-in-time recovery have been tested.
- [ ] Monitoring alerts on connection exhaustion, query latency, and disk usage.
- [ ] Failover has been tested in staging.

## 14. Reference Deployment Workflow

1. **Provision PostgreSQL:** create instance or managed cluster, database roles, and network access.
2. **Choose authentication:** password secret or IAM-based authentication per provider.
3. **Install driver:** add `pg` to the backend package.
4. **Configure Backstage:** declare `backend.database.client` as `pg` and connection settings.
5. **Separate databases per plugin:** use the default prefix or configure individual databases.
6. **Set up permissions:** distinguish provisioning role, migration role, and runtime role.
7. **Configure pools:** set max and idle timeout according to the connection budget.
8. **Run in staging:** verify databases are created, plugins start, and migrations complete.
9. **Test recovery:** restart backend, fail over database, and restore backup.
10. **Release to production:** monitor metrics, logs, and migration status during rollout.

## 15. Practice Exercises

### Exercise A — Configuring PostgreSQL for Backstage

A Backstage app currently uses in-memory SQLite. You need to migrate it to PostgreSQL.

Requirements:

1. Install `pg` in the backend package.
2. Write `backend.database` with host, port, user, and password from environment variables.
3. Explain why in-memory SQLite is unsuitable for production.
4. Describe how to verify data persists after restarting the backend.

### Exercise B — Separating Databases per Plugin

The organization has pre-provisioned database names for Auth, Catalog, and Scaffolder.

Requirements:

1. Configure the base PostgreSQL connection.
2. Override database names in `backend.database.plugin`.
3. Propose prefixes for two environments: staging and production.
4. Identify required privileges when databases are pre-provisioned.

### Exercise C — Connection Pool Limits

Backstage runs 4 replicas and has 7 plugins using a database. Each plugin is configured with pool max equal to 6.

Requirements:

1. Calculate the theoretical maximum total connections.
2. Propose how to reduce pools for low-load plugins.
3. Explain the role of `idleTimeoutMillis`.
4. Identify metrics to monitor to avoid connection exhaustion.

### Exercise D — Managing Migrations

The Deployment plugin needs to add a `deployment_events` table while the old version is still serving requests.

Requirements:

1. Create a migration adding the table without breaking old code.
2. Describe the expand-and-contract process.
3. Identify database role privileges required for migrations.
4. Propose how to deploy migrations in a multi-replica environment.

### Exercise E — Designing Production PostgreSQL

You need to deploy Backstage on Kubernetes with managed PostgreSQL.

Requirements:

1. Choose password-based or IAM-based authentication.
2. Design TLS and CA bundle handling.
3. Define backup, restore, and failover approaches.
4. Calculate the connection budget by replica count and plugins.
5. Write a pre-release production checklist.

## 16. Takeaways

PostgreSQL is Backstage's preferred database for production; in-memory SQLite is better suited for development and testing. The `backend.database` configuration provides the default connection, while `backend.database.plugin` keyed by plugin ID enables separating databases, credentials, and pools per plugin.

Backstage provides `DatabaseService` and Knex clients so plugins access persistence uniformly. Plugins remain responsible for schema migrations. Production requires managing secrets, TLS, database roles, connection pools, backup, restore, failover, and monitoring as part of operating the developer portal.

## Official Reference Documentation

- [Database — PostgreSQL setup](https://backstage.io/docs/getting-started/config/database/)
- [Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/)
- [Database Service](https://github.com/backstage/backstage/blob/master/docs/backend-system/core-services/database.md)
- [Backend Plugins — Making Use of a Database](https://backstage.io/docs/plugins/backend-plugin/)
- [Architecture Overview — Databases](https://backstage.io/docs/next/overview/architecture-overview/)
- [Knex Documentation](https://knexjs.org/guide/)
