# Managing Connection Pools, TLS, and Database Account Privileges

## Learning Objectives

After this lesson, you will be able to:

1. Explain how Backstage `DatabaseService` uses Knex to provide separate connections per plugin.
2. Configure pools with min, max, idle timeout, and acquire timeout.
3. Calculate connection budgets when Backstage runs multiple replicas and multiple backend plugins.
4. Set up PostgreSQL TLS with a CA certificate and server identity verification.
5. Distinguish TLS encryption, certificate verification, and database account authentication.
6. Design database roles following the principle of least privilege.
7. Distinguish database creation privileges, schema migration privileges, and runtime query privileges.
8. Configure shared connections or per-plugin credentials.
9. Monitor pool saturation, connection errors, migrations, and certificate expiration.
10. Test connections safely in staging before deployment.

> **DEVOPS_BACKSTAGE Context:** The developer portal integrates the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience; the backend also connects to CI/CD, cloud, and DevOps systems. These plugins may write Catalog data, pipeline states, release metadata, and task histories to the database. Properly sized connection pools, verified TLS, and least-privilege database accounts help the portal stay stable as services and users grow.

## 1. Databases in the Backstage Backend Architecture

Backstage provides `coreServices.database` so backend plugins receive a Knex client configured in `app-config.yaml`. Plugins retrieve the client via `database.getClient()` and use Knex to run queries or migrations.

Key characteristics:

- The database service is scoped per plugin.
- Each plugin calling `getClient()` gets its own Knex pool.
- Shared configuration lives under `backend.database`.
- You can override the client, connection, or pool for a specific plugin at `backend.database.plugin.<pluginId>`.
- If no database is configured, some setups default to in-memory SQLite; data will be lost when the backend restarts.
- The database service does not design schemas or run migrations automatically for plugins; plugins must have an appropriate migration strategy.

Example of a plugin obtaining a client:

```ts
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
        logger: coreServices.logger,
      },

      async init({ database, logger }) {
        const client = await database.getClient();

        logger.info('Deployment database client is ready');

        // Use the client to run queries or migrations.
      },
    });
  },
});
```

Do not create a new Knex client for each HTTP request. Use the injected database service so requests within the same plugin share the pool managed by Backstage.

## 2. How Connection Pools Work

Opening a TCP/TLS connection to PostgreSQL has overhead: DNS lookup, TCP handshake, TLS handshake, authentication, and session setup. If every request created and closed its own connection, the backend would repeat these steps continuously.

A connection pool maintains a set of connections that multiple database operations can borrow and return.

```mermaid
flowchart TD
    REQ[HTTP request or scheduled task] --> KNEX[Knex query]
    KNEX --> POOL[Plugin pool]
    POOL -->|idle connection| DB[(PostgreSQL)]
    POOL -->|no connection available| WAIT[Wait to acquire]
    WAIT -->|connection granted| DB
    DB --> DONE[Query completes]
    DONE --> RETURN[Return connection to pool]
    RETURN --> POOL
```

A pool typically has these limits:

| Property | Meaning |
| --- | --- |
| `min` | Minimum number of connections to retain |
| `max` | Maximum number of connections the pool can open |
| `idleTimeoutMillis` | How long an idle connection is kept before closing |
| `acquireTimeoutMillis` | Maximum time to wait to borrow a connection before throwing an error |
| `createTimeoutMillis` | Maximum time to create a new connection if supported by driver/pool configuration |

`min` and `max` apply per pool. Because Backstage maintains separate pools per plugin, `max: 5` must not be interpreted as the entire backend using at most five connections.

### 2.1. Pool `min` and `max`

- `min: 0` allows the pool to close all idle connections when demand drops.
- `min` greater than 0 retains some connections even after the idle timeout expires.
- `max` limits concurrent connections a plugin's pool is allowed to open.
- When concurrent database requests exceed idle connections, new requests wait.
- If waiting exceeds `acquireTimeoutMillis`, Knex throws an acquire timeout error.

Current Backstage documentation notes that PostgreSQL and MySQL have a default pool minimum of 0; idle connections may be closed after timeout. Since Backstage 1.56, periodic per-plugin keepalive is also disabled by default. Verify your portal's actual release before relying on default values.

### 2.2. Shared Pool Configuration

Example pool configuration limiting each plugin to at most five connections:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    knexConfig:
      pool:
        min: 0
        max: 5
        acquireTimeoutMillis: 30000
        idleTimeoutMillis: 30000
    keepalive: false
```

These numbers are only an illustrative starting point. Measure load, latency, concurrent queries, and database limits before choosing production values.

### 2.3. Overriding Pools per Plugin

If Catalog has more queries than a small reporting plugin, you can allocate different pools:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
    knexConfig:
      pool:
        min: 0
        max: 5
        acquireTimeoutMillis: 30000
        idleTimeoutMillis: 30000
    plugin:
      catalog:
        knexConfig:
          pool:
            min: 0
            max: 10
            acquireTimeoutMillis: 30000
            idleTimeoutMillis: 30000
      search:
        knexConfig:
          pool:
            min: 0
            max: 3
            acquireTimeoutMillis: 30000
            idleTimeoutMillis: 30000
```

`catalog` and `search` are configured by plugin ID. Verify the merge behavior of the Backstage release you are deploying; plugin configurations with the same client type typically inherit the base configuration and override specified values.

### 2.4. Calculating the Connection Budget

With multiple replicas, total connections can grow rapidly. You can estimate an upper bound:

```text
C_peak = R × Σ(P_i × M_i) + C_admin + C_migration + C_other

R           = number of backend replicas
P_i         = plugins with an initialized pool per replica
M_i         = pool.max for plugin i
C_admin     = administrative/monitoring connections
C_migration = migration/deployment connections
C_other     = connections from other services
```

For example:

- 3 backend replicas.
- 8 plugins with active pools per replica.
- Each pool has `max: 5`.

The theoretical ceiling from Backstage is 3 × 8 × 5 = 120 connections, excluding migrations, admin, and other systems. This is an upper bound; it does not mean every pool always keeps all connections open.

When sizing:

1. Identify PostgreSQL's `max_connections`.
2. Reserve headroom for other services, operators, backups, and migrations.
3. Estimate the peak replica count during rolling deployments or autoscaling.
4. Calculate `pool.max` per plugin, not only the default pool.
5. Monitor actual connections and adjust.
6. Avoid setting high `min` across many plugins and replicas because idle connections multiply.

Do not solve pool saturation by immediately raising `max_connections`. First identify which requests hold connections too long, uncommitted transactions, slow queries, or excessive concurrent background tasks.

### 2.5. Idle Timeout and Keepalive

`idleTimeoutMillis` lets the pool close idle connections. Too low a value causes the backend to recreate connections repeatedly; too high keeps more idle connections open than necessary.

`backend.database.keepalive: true` re-enables periodic `SELECT 1` queries per plugin as provided by Backstage. Only enable it when a database proxy, firewall, or network policy closes idle connections prematurely and you have confirmed keepalive resolves that specific issue. Keepalive does not replace TCP keepalive, timeouts, or infrastructure health checks.

## 3. TLS Between Backstage and PostgreSQL

TLS encrypts data transmitted over the network between the backend and the database. This protects passwords, queries, and returned data from eavesdropping in transit.

Distinguish three aspects:

1. **Encryption:** data is transmitted over a TLS connection.
2. **Server verification:** the client checks that the certificate has a trusted chain and matching hostname.
3. **Client authentication:** the database verifies user/password, IAM token, or client certificate.

Enabling TLS without verifying the certificate can still allow a client to connect to a rogue server. Production should verify the certificate chain and hostname per database provider policy.

### 3.1. PostgreSQL Server Requires a Certificate

PostgreSQL must be configured to support TLS on the server side. The server holds a certificate and private key; clients must trust the CA that signed that certificate.

To require clients to connect via TLS, the PostgreSQL administrator must configure `hostssl`/appropriate rules in `pg_hba.conf` and server SSL policy. Do not rely solely on the client having an `ssl` option.

The server's private key must be protected with proper file permissions. PostgreSQL on Unix requires the key to be inaccessible to group/world, typically mode `0600` or an equivalent permission layout supported by PostgreSQL documentation.

### 3.2. Configuring Backstage to Verify the CA

Backstage uses the PostgreSQL client `pg`. You can configure the CA certificate in `connection.ssl.ca`; the CA file can be mounted into the container and referenced via `$file`.

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      ssl:
        ca:
          $file: /etc/backstage/certs/postgres-ca.pem
```

In this example:

- `postgres-ca.pem` is the CA certificate or bundle required by the database provider.
- The path must exist inside the container/pod running the backend.
- The file should be mounted read-only and updated according to certificate rotation procedures.
- The server's certificate must match the hostname the backend uses to connect.
- Do not commit passwords or private keys to the repository.

For Amazon RDS, Backstage guides using the RDS certificate bundle in `ssl.ca`. Other cloud databases may provide CA bundles or require specific settings; follow your provider's guidance.

### 3.3. Why You Should Not Disable Certificate Verification

Some example configurations might show:

```yaml
ssl:
  rejectUnauthorized: false
```

This prevents the client from rejecting unverified certificates. It may help temporarily connect to a test environment, but weakens protection against spoofed servers and man-in-the-middle attacks.

Do not use `rejectUnauthorized: false` as a default production setting. Install the proper CA bundle, fix the hostname, or fix the certificate chain instead of bypassing verification.

### 3.4. Mutual TLS

Some environments require a client certificate in addition to the server certificate. In that case:

- The PostgreSQL server needs a CA that trusts the client certificate.
- `pg_hba.conf` needs `hostssl` rules and appropriate client certificate verification, such as `clientcert=verify-ca` or `verify-full`.
- The backend needs the corresponding client certificate and private key.
- The client key must be protected as a secret.
- Exact configuration depends on `pg`, PostgreSQL, and database provider versions.

Mutual TLS does not replace database roles. Certificates prove client identity at the TLS layer; PostgreSQL still enforces the permissions of the database role authenticated for the session.

### 3.5. Testing TLS and Rotating Certificates

Before production:

1. Connect from the actual Backstage container/pod to the database.
2. Confirm TLS is active.
3. Confirm the certificate chain is trusted.
4. Confirm hostname/SAN matches.
5. Test with a wrong certificate or untrusted CA and ensure the connection is rejected.
6. Rehearse CA/certificate rotation in staging.
7. Update the CA bundle before the old certificate expires.
8. Monitor handshake errors and certificate expiration times.

## 4. Database Roles and the Principle of Least Privilege

Administrative PostgreSQL accounts such as `postgres` should not be used for production backends. The backend only needs access to the databases/schemas serving installed plugins.

A PostgreSQL role can be granted privileges at multiple levels:

| Layer | Example Privileges | Used For |
| --- | --- | --- |
| Cluster | `SUPERUSER`, `CREATEDB`, `CREATEROLE` | Server/role administration; backend runtime normally does not need these |
| Database | `CONNECT`, `CREATE`, `TEMPORARY` | Connecting or creating schemas/objects in a database |
| Schema | `USAGE`, `CREATE` | Accessing or creating objects within a schema |
| Table | `SELECT`, `INSERT`, `UPDATE`, `DELETE` | Reading and modifying data |
| Sequence | `USAGE`, `SELECT`, `UPDATE` | Using sequences/identities when inserting and reading IDs |
| Function | `EXECUTE` | Calling permitted functions |

### 4.1. Separating Provision, Migration, and Runtime Accounts

Responsibilities can be divided into three roles:

| Role | Responsibilities | Required Privileges |
| --- | --- | --- |
| Provisioner/DBA | Create databases, roles, schemas, backup policies | Administrative privileges needed during provisioning |
| Migration identity | Create/alter tables, indexes, sequences, and schemas | DDL within the plugin's database/schema |
| Runtime identity | Run queries when backend serves requests | Necessary DML plus `CONNECT`/`USAGE` |

This is the target privilege model. Separating the migration identity is only feasible when the deployment workflow runs migrations under a dedicated identity. If a plugin runs `client.migrate.latest()` itself during `init`, the account used by the plugin at startup needs DDL privileges for that migration.

For Backstage core plugins, check each plugin's and version's migration lifecycle. Do not assume every migration can be moved to a separate job without changing configuration or startup workflows.

### 4.2. Separate Databases per Plugin

Backstage `DatabaseManager` defaults to organizing logical databases per plugin, typically named `backstage_plugin_<pluginId>`. This reduces table name collisions and isolates data.

Example DBA setup creating a dedicated database and role for Catalog:

```sql
-- Run using a DBA/provisioner account.
CREATE ROLE backstage_catalog LOGIN PASSWORD 'replace-with-secret';

CREATE DATABASE backstage_plugin_catalog
  OWNER backstage_catalog;
```

The `backstage_catalog` account can manage objects inside its database via ownership, without needing `SUPERUSER`, `CREATEROLE`, or `CREATEDB` at the cluster level.

If the DBA pre-created the database and the application role lacks database creation permissions, ensure the database exists before Backstage starts. Backstage documentation notes `DatabaseManager` may need read permission on `pg_database` to check if a database exists:

```sql
GRANT SELECT ON pg_database TO backstage_catalog;
```

Only grant read access to this catalog table when your `DatabaseManager` configuration/version requires checking database existence. Do not grant broader privileges just to bypass provisioning errors.

### 4.3. Configuring Per-Plugin Credentials

Backstage supports per-plugin connection settings by plugin ID:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_DEFAULT_USER}
      password: ${POSTGRES_DEFAULT_PASSWORD}
      ssl:
        ca:
          $file: /etc/backstage/certs/postgres-ca.pem

    plugin:
      catalog:
        connection:
          database: backstage_plugin_catalog
          user: ${CATALOG_DB_USER}
          password: ${CATALOG_DB_PASSWORD}

      search:
        connection:
          database: backstage_plugin_search
          user: ${SEARCH_DB_USER}
          password: ${SEARCH_DB_PASSWORD}
```

These examples illustrate per-plugin configuration when plugins share the `pg` client. Verify how your deployed Backstage release merges connection config. If a plugin selects a client type different from the base client, the plugin's config may be used as a whole instead of inheriting the base connection.

Separating roles per plugin ensures a leaked credential does not automatically grant access to every plugin's data. However, each role must still match the provisioned database and migration strategy.

### 4.4. Single Database Using Multiple Schemas

If infrastructure only provides one database, Backstage can use `pluginDivisionMode: schema` to separate schemas per plugin:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      database: backstage
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      ssl:
        ca:
          $file: /etc/backstage/certs/postgres-ca.pem
    pluginDivisionMode: schema
    schemaPrefix: backstage_
```

Schema names can be constructed from the prefix and plugin ID, e.g., `backstage_catalog`. Check PostgreSQL identifier length limits and Backstage naming conventions.

Note: enabling `schemaPrefix` on an existing deployment may cause Backstage to create and use new schemas; this configuration does not automatically migrate data from old schemas. Plan data migration before changing this in production.

When sharing a database, grant each role privileges on its corresponding schema. Avoid granting `CREATE` on the `public` schema to all roles. PostgreSQL warns that users with `CREATE` on a schema in `search_path` can create objects affecting how other roles' queries resolve.

### 4.5. DML and Sequence Privileges for Runtime

If migrations are run by a separate identity, the runtime role may only need:

- `CONNECT` on the database.
- `USAGE` on the schema.
- `SELECT`, `INSERT`, `UPDATE`, `DELETE` on required tables.
- Sequence privileges needed for inserts and reading IDs.

The `GRANT` statements below assume schema `catalog_data` is owned by `backstage_catalog_migrator` and migrations actually create objects under that role. If objects are created by a different role, adjust `FOR ROLE` in default privileges to match the actual owner; PostgreSQL does not apply one role's default privileges to objects created by another role.

Illustrative example for schema `catalog_data`:

```sql
GRANT CONNECT ON DATABASE backstage TO backstage_catalog_runtime;

GRANT USAGE ON SCHEMA catalog_data TO backstage_catalog_runtime;

GRANT SELECT, INSERT, UPDATE, DELETE
  ON ALL TABLES IN SCHEMA catalog_data
  TO backstage_catalog_runtime;

GRANT USAGE, SELECT, UPDATE
  ON ALL SEQUENCES IN SCHEMA catalog_data
  TO backstage_catalog_runtime;
```

Privileges on existing objects do not automatically apply to objects created later. You can configure default privileges for the role creating tables:

```sql
ALTER DEFAULT PRIVILEGES
  FOR ROLE backstage_catalog_migrator
  IN SCHEMA catalog_data
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES
  TO backstage_catalog_runtime;

ALTER DEFAULT PRIVILEGES
  FOR ROLE backstage_catalog_migrator
  IN SCHEMA catalog_data
  GRANT USAGE, SELECT, UPDATE ON SEQUENCES
  TO backstage_catalog_runtime;
```

Database, schema, and role names must be adapted to your environment. These statements are PostgreSQL examples; test them in a staging database and verify migrations/runtime actually execute under the intended roles before applying. If using schema mode, the DBA must ensure the migration role owns the plugin's schema and the runtime role only receives `USAGE` and necessary DML privileges.

## 5. Migrations and DDL Privileges

Knex supports migrations, but plugins must choose how migrations run. Example in plugin init:

```ts
const client = await database.getClient();

if (!database.migrations?.skip) {
  await client.migrate.latest({
    directory: migrationsDir,
  });
}
```

If migrations run during startup, the connecting account must be able to create/alter relevant tables, indexes, and sequences in the plugin's schema. Grant DDL privileges scoped to the right database/schema; cluster-level admin rights are unnecessary.

Common organizational approaches:

1. **Startup migrations:** simple for small plugins; runtime identity needs DDL rights on that schema.
2. **Deployment pipeline migrations:** migration identity runs before backend rollout; runtime identity can have DML only.
3. **Controlled migrations:** require approval for risky schema changes, with backups and a rollback plan.

Do not run migrations concurrently from multiple independent jobs without locking/coordination. Knex migrations maintain a migration state table; verify locking and retry behavior during multi-replica rollouts.

### 5.1. Checking Privileges by Operation

| Operation | Privileges to Check |
| --- | --- |
| Connect to database | `CONNECT` |
| Locate schema | `USAGE` |
| Create table/index | `CREATE` on schema and appropriate ownership |
| Read table | `SELECT` |
| Insert records | `INSERT` |
| Update records | `UPDATE` |
| Delete records | `DELETE` |
| Use sequences | `USAGE`/`SELECT`/`UPDATE` per operation |
| Run migrations | DDL within required schema/database scope |

If you encounter `permission denied for schema`, check `USAGE` and `CREATE` on the schema. If errors occur on tables/sequences, check object-specific privileges and default privileges for newly created objects.

## 6. Protecting Credentials and Connection Configuration

Database passwords, IAM tokens, CA bundles, and client private keys must all be managed as sensitive information.

Principles:

- Use a secret manager or the deployment platform's secret injection mechanism.
- Use environment variables/secret configs rather than hard-coding passwords in tracked files.
- Never print connection strings, passwords, or tokens into logs.
- Never place database credentials in frontend configuration.
- Restrict secret read access within the namespace/container.
- Rotate credentials on a schedule with a synchronized update process.
- When rotating passwords, use a transition period or overlapping credentials if supported by the database/provider.
- Use IAM database authentication or workload identity if supported by your provider and Backstage version.
- CA certificates are not private keys, but still require version and expiration management.

Backstage supports several cloud PostgreSQL authentication methods such as Azure Entra, Google Cloud IAM, and AWS RDS IAM. These require provider-specific setup; for instance, RDS IAM requires the appropriate DB role, `rds-db:connect` permission on the workload identity, and TLS.

## 7. Scheduled Tasks and Connection Pool Pressure

In DEVOPS_BACKSTAGE, plugins may run scheduled tasks to sync Catalog, update deployment statuses, refresh caches, or collect release metadata.

Background tasks share the pool with plugin requests if they call the same `DatabaseService`. Therefore:

- Limit concurrency of background tasks.
- Avoid holding transactions open while calling external APIs.
- Do not hold connections during network waits.
- Read/write in appropriately sized batches.
- Commit transactions early and return connections immediately upon completion.
- Avoid running the same job concurrently across multiple replicas if the job is not designed for distributed execution.
- Offload long or heavy tasks to a dedicated queue/worker when needed.

A slow sync task can hold connections long enough to make HTTP requests wait on the pool. When investigating acquire timeouts, inspect both HTTP traffic and schedulers.

## 8. Observability and Diagnostics

### 8.1. Monitoring on PostgreSQL

You can query `pg_stat_activity` to inspect connections, states, and execution duration:

```sql
SELECT
  usename,
  datname,
  state,
  count(*) AS connections
FROM pg_stat_activity
GROUP BY usename, datname, state
ORDER BY connections DESC;
```

Check long-running sessions:

```sql
SELECT
  pid,
  usename,
  datname,
  state,
  wait_event_type,
  wait_event,
  now() - query_start AS query_age,
  left(query, 160) AS query_sample
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY query_start;
```

Do not share query samples if they may contain sensitive data. Restrict access to database dashboards and logs.

### 8.2. Monitoring on the Backstage Side

Monitor:

- Current connections vs. `max_connections`.
- Connections by database role and plugin database.
- Pool acquire timeouts and waiting requests.
- Query latency and transaction duration.
- Idle and idle-in-transaction connections.
- TLS handshake and certificate verification errors.
- Authentication or permission errors.
- Migration duration, locks, and startup failures.
- Background tasks showing abnormal runtime spikes.

If Knex pool instrumentation is available, track active, idle, pending acquire, and pending create connection counts. Specific metric names depend on your application's instrumentation; do not assume every Backstage installation exports these metrics out of the box.

### 8.3. Common Errors Table

| Error/Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Knex timeout acquiring a connection` | Pool exhausted, queries/transactions holding connections too long | Check concurrency, slow queries, transactions, and pool budget |
| `too many clients already` | Combined connections from replicas/plugins exceed DB limit | Recalculate combined pool max, reduce replicas/pools, or adjust DB after evaluation |
| `password authentication failed` | Wrong secret, locked role, or rotated password | Check secret injection, role, and rotation timing |
| `no pg_hba.conf entry` | Client host/TLS/auth method does not match server rules | Check network source, `hostssl`, and auth rules |
| `certificate verify failed` | Wrong/expired CA or hostname mismatch | Update CA bundle and verify hostname/SAN |
| `permission denied for database` | Missing `CONNECT` or database not provisioned | Grant permission on right database and confirm existence |
| `permission denied for schema` | Missing `USAGE`/`CREATE` | Grant right schema privileges per migration/runtime role |
| `permission denied for table` | Missing DML privilege or default privileges | Check `GRANT` on existing and future tables/sequences |
| `relation does not exist` | Migrations have not run or wrong `search_path`/schema | Check migration table, schema, and plugin division config |
| Migration lock held | Previous migration failed or concurrent run | Check migration state and resolve lock safely |

Do not arbitrarily delete migration locks or migration tables. First identify which process holds the lock, which migrations ran, and whether the schema is in a partial state.

## 9. Safe Deployment Workflow

A workflow applicable to DEVOPS_BACKSTAGE plugin databases:

1. Identify databases, plugin IDs, schemas, and types of data to store.
2. Estimate the pool budget based on plugins and peak replica count.
3. Have the DBA pre-provision databases/roles/schemas if the backend runtime lacks creation permissions.
4. Configure per-plugin connections where credential separation is needed.
5. Set up TLS with a CA bundle and hostname verification.
6. Grant `CONNECT`, schema, table, and sequence privileges as required.
7. Decide whether migrations run at startup or via the deployment pipeline.
8. Verify secret injection and certificate mounts inside containers.
9. Run connection, migration, and CRUD query tests in staging.
10. Verify the runtime role cannot create databases or manage roles.
11. Rehearse password/CA rotation and confirm backend recovery.
12. Deploy a canary or single replica first, monitoring pools and database metrics.
13. Expand rollout once connections, latency, and error rates stabilize.

### 9.1. Pre-Production Checklist

- [ ] PostgreSQL databases are provisioned per plugin or schema strategy.
- [ ] Pool max is sized based on replica and plugin counts.
- [ ] Pool min does not hold unnecessary idle connections.
- [ ] Acquire timeout and idle timeout match real-world latency.
- [ ] TLS is enabled and CA/hostname verification succeeds.
- [ ] `rejectUnauthorized: false` is not used in production configuration.
- [ ] Runtime role is not a superuser and lacks `CREATEDB`/`CREATEROLE` if unneeded.
- [ ] Migration identity holds only DDL privileges within its assigned scope.
- [ ] Runtime role has only needed DML privileges if migrations run separately.
- [ ] Schema/table/sequence privileges and default privileges are verified.
- [ ] Credentials and CA bundles are securely injected.
- [ ] Backup, restore, migration, and rollback plans are in place.
- [ ] Dashboards/alerts exist for connection saturation, query latency, and certificate expiry.

## 10. Hands-on Lab: Configuring PostgreSQL for Catalog and Search

**Scenario:** DEVOPS_BACKSTAGE runs three backend replicas. Catalog has high read/write traffic; Search has lighter load. Both use managed PostgreSQL and connect over TLS.

**Tasks:**

1. Determine PostgreSQL's connection limit and the budget allocated to Backstage.
2. Calculate pool max across replicas and plugins.
3. Configure a shared pool with `min: 0`, suitable `max`, and timeouts.
4. Override pools for Catalog and Search based on expected load.
5. Provision separate databases or separate schemas for each plugin.
6. Create separate roles for Catalog and Search.
7. Do not grant superuser, `CREATEDB`, or `CREATEROLE` to the backend runtime.
8. Install the CA bundle in the container and configure `connection.ssl.ca`.
9. Verify connections are rejected when using a wrong CA.
10. Run migrations with an identity holding appropriate DDL privileges.
11. Verify runtime roles can only perform granted operations.
12. Run concurrent HTTP requests alongside scheduled tasks to observe pool behavior.
13. Use `pg_stat_activity` to compare actual connections against estimates.
14. Document procedures for password/CA rotation and recovery when the DB is unavailable.

Notes template:

```markdown
# Backstage Database Operations Review

## Topology
- Backstage replicas:
- Plugin IDs:
- PostgreSQL max_connections:
- Other connection consumers:

## Pool budget
- Plugin:
- Pool min:
- Pool max:
- Acquire timeout:
- Idle timeout:
- Estimated peak connections:

## TLS
- TLS required by server:
- CA bundle:
- Hostname verification:
- Client certificate required:
- Certificate rotation plan:

## Database roles
- Provisioner:
- Migration identity:
- Runtime identity:
- Database/schema:
- CONNECT/USAGE/CREATE:
- Table privileges:
- Sequence privileges:
- Cluster-level privileges:

## Validation
- Connection test:
- TLS invalid-CA test:
- Migration test:
- Runtime permission test:
- Concurrent request/task test:
- pg_stat_activity observation:

## Operations
- Backup/restore:
- Secret rotation:
- Certificate expiry alert:
- Pool saturation alert:
- Rollback owner:
```

### Self-Assessment Criteria

- Can explain why each plugin has its own pool.
- Can calculate connection budgets across multiple replicas.
- Chooses `min`/`max` and timeouts based on load rather than copying blindly.
- Configures CA and verifies the server certificate.
- Distinguishes TLS from database authentication.
- Separates provision, migration, and runtime privileges.
- Knows when `DatabaseManager` requires pre-provisioned databases.
- Verifies database, schema, table, and sequence privileges accurately.
- Monitors pool saturation and scheduled-task pressure.
- Has backup, rotation, rollout, and rollback plans.

## 11. Connection to DEVOPS_BACKSTAGE Capabilities

Managing pools, TLS, and database privileges forms the operational foundation for developer portal capabilities:

- **Software Catalog:** stores entities, ownership, relations, and ingestion status; pools must withstand large sync bursts.
- **Software Templates:** backend actions may create metadata or persist task states.
- **TechDocs:** build/publish metadata and statuses may be stored by plugins.
- **Search:** indexing and querying generate different database loads than Catalog.
- **Identity and Permission:** user, group, and credential mapping data must be protected by appropriate role and schema scopes.
- **CI/CD and cloud integration:** scheduled tasks and integration plugins need bounded transactions, pools, and database privileges.
- **Platform operations:** TLS, backups, migrations, observability, and rotation keep the portal operating reliably.

Each plugin needs a clear connection budget and data boundary. Database roles should only hold permissions needed for the databases/schemas the plugin owns; TLS must verify the server; migrations must have an appropriate workflow and identity.

## References

Official documentation:

- [Backstage Database Service](https://backstage.io/docs/backend-system/core-services/database/): `DatabaseService`, Knex client, per-plugin pools, min pool, and keepalive.
- [Backstage Database Configuration](https://backstage.io/docs/getting-started/config/database/): PostgreSQL setup, environment variables, TLS CA bundle, and cloud IAM authentication.
- [Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/): per-plugin databases, separate connections, database provisioning, and privilege checks.
- [Switching Backstage from SQLite to PostgreSQL](https://backstage.io/docs/tutorials/switching-sqlite-postgres/): pool settings and plugin division mode.
- [Knex Guide](https://knexjs.org/guide/): pools, connection options, and PostgreSQL driver configuration.
- [PostgreSQL Secure TCP/IP Connections with SSL](https://www.postgresql.org/docs/current/ssl-tcp.html): TLS server, certificates, client certificates, and security configuration.
- [PostgreSQL Privileges](https://www.postgresql.org/docs/current/ddl-priv.html): database object privileges, `GRANT`, and `REVOKE`.
- [PostgreSQL Schemas and Privileges](https://www.postgresql.org/docs/current/ddl-schemas.html): schema `USAGE`/`CREATE`, `search_path`, and securing the `public` schema.
