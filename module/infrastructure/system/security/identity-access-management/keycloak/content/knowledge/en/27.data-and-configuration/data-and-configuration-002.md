# Database Accounts and Operational Privileges

Keycloak's database account is an infrastructure identity capable of reading and modifying core data of the identity system. If this account has overly broad privileges or is compromised, the blast radius can include users, clients, roles, groups, credentials, and trust relationship configurations across multiple realms.

Proper design must balance two requirements: Keycloak has sufficient permissions to operate and execute supported upgrade procedures, while operational accounts hold no privileges beyond their duties. This goal cannot be achieved merely by renaming the `admin` account to something else.

This lesson belongs to the **Data and Configuration** chapter and focuses on separating runtime, migration, backup, restore, and monitoring accounts, as well as verifying permissions in production Keycloak systems. The content does not depend on the language or framework of integrated applications.

## 1. Distinguish Three Types of Identities

| Identity | Where Is It Managed? | Example Tasks |
|---|---|---|
| Realm user or service account | Keycloak | Logging in, obtaining tokens, calling APIs by role/scope |
| Keycloak admin account | Keycloak and administrative access policies | Managing realms, clients, users, or configurations |
| Database account | Database management system | Opening connections and accessing tables/schemas for Keycloak |

A database account is not a realm user. Granting a role in Keycloak does not directly grant SQL privileges, and revoking a Keycloak admin role does not automatically revoke database connection credentials.

The reverse is also important: someone who can read database data can access sensitive information even if they cannot log in to the Admin Console. Therefore, database permissions must be treated as part of the identity trust domain.

## 2. Scope of the Runtime Account

Keycloak uses the database for persisted state and configuration depending on the version and operating mode. The application account typically needs to read, write, and delete its own data; it cannot be treated as a read-only application.

Activities that can generate data writes include:

- Creating/modifying users, groups, roles, and clients.
- Updating credentials and authentication-related information.
- Saving realm, identity provider, or other provider configurations.
- Storing types of sessions, events, and state configured for persistence.
- Cleaning up expired data or updating system state.

Exact tables, sequences, and operations depend on the version, database system, and features in use. Do not trim permissions based on a list of tables observed during a single login and assume it suffices for every flow.

### Privileges Runtime Should Not Have by Default

- Superuser or server-wide database administration privileges.
- Creating new databases, creating accounts, or granting privileges to other accounts.
- Reading/writing schemas of unrelated applications.
- Managing replication or server configuration if no defined need exists.
- Operating system access or executing privileged functions outside application scope.

A database account that only accesses the Keycloak schema remains a highly sensitive account. Least privilege narrows the infrastructure blast radius; it does not make the data inside the schema less sensitive.

## 3. Do Not Confuse Realms with Database Permission Boundaries

Multiple realms in the same deployment can share the same database/schema and the same connection account. That account is not automatically restricted by the administrative permissions of individual realms.

For example, realms `students` and `employees` have different application administration teams but reside in the same database of one Keycloak cluster. If the runtime credential permits access to both sets of data, compromising that credential can impact both realms.

If the organization requires stronger data/infrastructure separation between tenants or environments, evaluate instance, database, schema, credential, and network architectures accordingly. Do not assume creating another realm creates another database security boundary.

In particular, never share database accounts and data between production and test environments just to simplify configuration.

## 4. Separating Operational Duties

A reference model:

| Duty | Dedicated Identity | Expected Permission Scope |
|---|---|---|
| Keycloak runtime | `kc_runtime` | Data privileges needed for operations; no database-wide administration |
| Schema migration/upgrade | `kc_migration` or equivalent controlled mechanism | Required DDL/ownership privileges within the schema per supported procedure |
| Backup | `kc_backup` | Privileges needed for the chosen backup method |
| Restore | `kc_restore` or recovery coordination role | Privileges to create/restore in the appropriate target environment |
| Monitoring | `kc_monitor` | Selected metadata/statistics, restricted from application data |
| Emergency DB administration | Protected privileged identity | Time-bound emergency tasks with auditing and clear scope |

Names here are illustrative. What matters is that credentials, effective permissions, and access lifecycles are separated—not merely having multiple role names sharing the same password or full privileges.

### Do Not Distribute Migration Credentials to Every Replica Unnecessarily

If the procedure supports separating migrations, upgrade privileges should only be present during the phase and on the component that needs them. Afterward, runtime workloads do not continue holding credentials capable of altering schemas unnecessarily.

However, do not assume Keycloak in every version can start with a DML-only account via a simple toggle. Verify how schema checks/updates actually work before splitting permissions.

## 5. DML, DDL, and Ownership Privileges

### DML

Privileges such as reading, inserting, updating, and deleting data allow application operations on existing objects. Some database systems have separate privileges for sequences or supporting objects.

### DDL

Creating, altering, or dropping tables, indexes, constraints, and other objects is typically needed during migrations. They may not be needed during steady-state runtime if supported and verified for the procedure/version.

### Ownership

The owner of a database/schema/table may possess capabilities beyond the `GRANT` statements visible in a configuration snippet. Revoking an explicit privilege does not reliably remove an owner's capabilities.

Similarly, role memberships, inherited privileges, or the ability to switch to another role can allow an account to attain privileges overlooked by a reviewer.

A permission audit must inspect:

- Account attributes, such as superuser or privileges to create roles/databases.
- Directly and indirectly granted roles.
- Privilege inheritance and the ability to assume other roles.
- Owners of the database, schema, and objects.
- Privileges via groups/`public` role or equivalent mechanisms.
- Default privileges or permission-granting policies for new objects.

Do not inspect only a current permission-granting SQL file and conclude the account is minimal.

## 6. Schema Migration Specifics at Keycloak Startup

Keycloak has mechanisms to check and handle schemas matching its version. In workflows, schema updates may occur at startup, depending on configuration and supported upgrade methods.

If the runtime account has DDL revoked while the workflow still expects it to update the schema automatically, a restart or upgrade may fail even though the service previously ran fine.

### Two Models to Evaluate

**Combined model:** one application account holds the privileges required for both startup/upgrade and runtime within the Keycloak database/schema. This model may be simpler, though the workload retains broader privileges over the long term.

**Separated-duties model:** migrations are executed by a separate identity/workflow; runtime uses a smaller privilege set. This model should only be adopted when fully supported by the version, configuration, and deployment workflow, including required startup operations.

Do not declare the separated model working just because a manual migration created tables. Verify:

1. Normal startup with a schema matching the version.
2. Which tables/metadata or migration locks startup needs to access.
3. Upgrades along a supported path, with proper stop/start ordering and compatibility.
4. Permissions on newly created objects after migration.
5. That replicas/regions and recovery procedures behave identically.

Do not manually edit Keycloak tables or migration metadata to bypass permission errors. Doing so can break consistency and create a state unsupported by the upgrade process.

### Coordinating Migrations

Multiple nodes starting simultaneously may require coordination through product/database mechanisms. Deployment design must adhere to supported upgrade methods, rather than assuming any versions can be mixed in an arbitrary rolling upgrade.

If encountering a lock or incomplete migration, investigate the actual running process and database state. Do not habitually delete locks before confirming no operation is still in progress.

## 7. Conceptual PostgreSQL Privilege Example

The following example illustrates the idea of granting data privileges to a runtime role in a schema that already exists and has been migrated via an appropriate procedure. It is not a certified privilege set for all Keycloak versions or all schema management methods.

```sql
-- Database iam_db and schema keycloak have already been prepared.
-- Credentials/authentication mechanisms are supplied via a separate channel, not written in the script.
CREATE ROLE kc_runtime
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION;

GRANT CONNECT ON DATABASE iam_db TO kc_runtime;
GRANT USAGE ON SCHEMA keycloak TO kc_runtime;

GRANT SELECT, INSERT, UPDATE, DELETE
    ON ALL TABLES IN SCHEMA keycloak
    TO kc_runtime;

-- Only needed when deployment objects/versions actually use sequences.
GRANT USAGE
    ON ALL SEQUENCES IN SCHEMA keycloak
    TO kc_runtime;
```

Points to verify before applying:

- Runtime does not own objects or hold role memberships granting broader unintended privileges.
- Privileges from `PUBLIC` or other roles do not expose unrelated schemas/databases.
- Startup and migration have processes aligned with the granted permissions.
- Required metadata tables and sequence behaviors have been tested.
- Database authentication is not configured to allow arbitrary connections simply because the role has `LOGIN`.

The `ON ALL TABLES` privilege applies to tables currently existing within the schema at execution time. It does not automatically guarantee that every new table after an upgrade will receive the same privileges.

### Default Privileges for New Objects

Default privileges can be managed per role that actually creates objects, for example:

```sql
-- Only valid if new objects are created under the corresponding kc_owner role.
ALTER DEFAULT PRIVILEGES FOR ROLE kc_owner IN SCHEMA keycloak
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO kc_runtime;

ALTER DEFAULT PRIVILEGES FOR ROLE kc_owner IN SCHEMA keycloak
    GRANT USAGE ON SEQUENCES TO kc_runtime;
```

If migration creates objects under a different role, these default privileges do not automatically apply to them. The owner role, login role, and object-creating role must be understood accurately.

Do not copy this privilege set to another database system and just rename statements. Each system has its own ownership, schema, sequence, and operational privilege model.

## 8. Backup, Restore, and Monitoring Do Not Share Runtime Privileges

### Backup

An account that can read the database for backups can still read password hashes, client secrets, or key material stored within that scope. "Read-only" does not mean low-sensitivity for an identity system.

Logical dump, snapshot, or physical backup methods have different privilege requirements. A replication/physical backup mechanism may confer much broader capabilities than certain table read permissions. Choose methods and privileges per the database system's documentation, and protect backup artifacts as sensitive data.

Do not reuse the runtime credential for every backup job simply because it is already in the secret store.

### Restore

Restoring typically requires creating or replacing data/objects in the target environment. These privileges differ from merely reading a backup.

Run restore tests in an isolated environment; verify the connection string does not point to production before writing data. Production restore privileges must belong to a controlled workflow, not sit permanently in a backup verification job.

### Monitoring

Monitoring needs connection, storage, lock, latency, or replication statistics within scope. It should not by default have permission to read entire user/credential tables.

Some statistics views or query logs can expose SQL text, identifiers, or data. Evaluate the privileges and outputs of monitoring tools, not just business table query permissions.

### Human Access

Avoid a single shared account for all on-call operators. Individual identities or traceable access mechanisms identify who made changes rather than showing only a generic `dbadmin` name.

## 9. Database Credentials and Network Paths

### Storing and Distributing Credentials

Store credentials in an appropriate secret management system and grant read access per workload/environment. Do not write passwords into images, Git, command history, tickets, or diagnostic outputs.

Example configuration intent:

```text
Database vendor:     supported system in deployment
Database/schema:     dedicated to the corresponding Keycloak environment
Runtime username:    scoped runtime identity
Runtime credential:  supplied via secret manager
Database endpoint:   address verified via TLS per configuration
```

Connection URLs may contain credentials or sensitive parameters. Configuration logging tools must mask them properly, not just mask a field named `password`.

### TLS and Server Authentication

A connection that is encrypted but fails to verify the server properly can still be routed to an unwanted endpoint. TLS configuration must match the database system's certificate, hostname, and trust store.

If the platform supports machine identity authentication or short-lived credentials, evaluate integration with pooling and credential lifecycles. Do not assume changing the authentication mechanism eliminates the need to handle refresh/reconnect.

### Restricting Connection Sources

The database should only accept necessary sources: Keycloak workloads, migration, backup, and monitoring by design. Network restrictions limit the blast radius of leaked credentials, though they do not replace SQL permissions.

A compromised workload on the same network can attempt to connect if firewall rules are overly permissive. Define sources at the granularity supported by the platform and audit fallback access paths.

## 10. Connection Pools Are Also Resource Usage Privileges

Each Keycloak node can maintain a connection pool. The database's maximum connection count must cover multi-node deployment states, including temporary extra replicas during rolling deployments and operational tasks.

A rough calculation model:

```text
N_max_nodes × P_pool_per_node
+ C_migration_backup_monitoring
+ C_other_apps
+ C_reserve
<= Usable_connection_limit
```

For example, four nodes during rollout, each with a maximum of 30 connections, use up to 120 connections. If operational tasks and other applications need 50, sufficient buffer must remain within the calculated usable limit, not just the server's nominal limit.

Pay attention to:

- Scaling up node counts can exceed limits even when each node's configuration is unchanged.
- A rollout creating new nodes before old ones stop can spike connections.
- Aggressive retries during database errors can slow recovery.
- Very long timeouts can cause requests to pile up and mask problems.
- Per-role connection limits can be useful but must align with valid total pools.

Do not increase pools indefinitely to fix every latency error. Investigate queries, locks, capacity, database resources, and application behavior based on evidence.

## 11. Credential Rotation and Open Connections

Changing a database password does not necessarily close already-authenticated connections immediately. Pools may continue using old connections and only fail when opening new ones.

A rotation workflow must verify:

1. Credential overlap capability per the chosen database/platform mechanism.
2. How the new credential is distributed to every replica and job.
3. Whether workloads require pool reload/restart.
4. That a new connection genuinely authenticates successfully with the new credential.
5. That the old credential can no longer open new connections after cutover completes.
6. That existing connections are handled according to target policy, especially during credential exposure incidents.

Depending on the database system, a new identity or supported overlap mechanism may be used. If changing the login role, check ownership, default privileges, and related permissions; do not just copy the password.

### Revoking Accounts During an Incident

Disabling login or revoking connection privileges does not guarantee all existing database sessions are terminated. Verify database system behavior and terminate relevant connections per procedure.

Do not bulk-terminate all connections to a shared database without assessing impact. Identify the principal, source, and sessions to terminate, while ensuring legitimate workloads have a recovery path with safe credentials.

## 12. Do Not Edit Keycloak Data Directly as a Routine Admin Tool

A SQL account with update permissions can bypass Keycloak's validation, auditing, cache invalidation, and logic. Editing tables directly to change roles, reset credentials, or resolve errors can create inconsistent state.

Prefer the Admin Console, Admin REST API, or supported mechanisms for administrative actions. If special database intervention is required, follow a specific procedure appropriate for the version and incident, rather than turning an ad-hoc SQL query found online into standard operating procedure.

Likewise, do not query the entire credential table to diagnose a single login error. Choose less sensitive evidence if sufficient to identify the problem.

## 13. Privilege Verification Matrix

| Scenario | Expected Outcome |
|---|---|
| Runtime starts with version-matched schema | Succeeds under the chosen privilege model |
| Login, MFA, profile update, and refresh per config | Legitimate operations encounter no permission errors |
| Create/edit clients, roles, groups via permitted admin tools | Database supports application operations properly |
| Runtime accesses unrelated application schema | Denied |
| Runtime creates database/role or uses out-of-design privileges | Denied |
| Migration on test copy | Completes along the supported upgrade path |
| New tables/sequences after migration | Have proper runtime permissions, not relying on luck |
| Backup/restore test | Operates with scoped identity and environment |
| Monitoring | Reads needed stats, cannot expand data access beyond target |
| Credential rotation | New connections succeed with new credential; old credential handled per plan |
| Rollout/failover | Does not exceed pool limits and does not revert to old credentials/permissions |

"Error-free" testing must cover key write behaviors and background jobs. A passing health check does not prove all required operational privileges are sufficient.

Conversely, if a DDL test is denied yet runtime is an owner or can switch to another privileged role, one cannot conclude privileges have been removed. Full effective permissions must be audited.

## 14. Diagnosing Common Errors

### Database Login Failed

Check endpoint, username, authentication method, loaded credential, TLS, and source restrictions. Do not grant extra SQL permissions to fix an error that failed before passing connection authentication.

### `permission denied` on Schema or Table

Identify the failing statement/operation, actual schema, owner, effective role, and when the object was created. After a migration, new objects might lack proper permissions because default privileges were set for the wrong creator role.

Do not fix with superuser before determining the exact missing privilege. An error caused by pointing to the wrong database/schema requires fixing configuration, not expanding account access to other data.

### Runtime Works Fine but Upgrade Fails

Check the migration model, DDL permissions, ownership, and required metadata. This may be a gap in the separated-duties workflow, not a reason to manually edit the schema to skip migration.

### Connection Errors Occur Only During Rollout

Compare total pool usage at peak node count, per-role/server limits, and concurrent operational jobs. A per-node pool that seems reasonable can still push the total over the threshold.

### After Password Change Some Nodes Work While Others Fail

Nodes retaining pooled connections may not have re-authenticated; new nodes must open connections with the supplied credential. Check secret versions and run a new-connection test rather than concluding rotation succeeded based only on old nodes.

### Backup Account Lacks Write Privileges Yet Remains Sensitive

Secret-reading risk still exists. Restrict where it is used, access duration, data export capabilities, and artifact protection rather than treating read-only as sufficient.

## 15. Operational Example for the Learning Platform

A Keycloak cluster has three replicas, a dedicated database, and a deployment workflow that may create one temporary extra replica. The platform team wants to avoid having every replica permanently hold upgrade privileges.

The verified plan on an environment copy:

- Determine how the Keycloak version checks/updates schemas and which startup permissions are actually needed.
- Prepare a migration identity following the supported upgrade procedure.
- Grant runtime tested data privileges without unintended object ownership.
- Configure new-object privileges for the exact role that actually creates them.
- Use separate backup and monitoring accounts, with outputs free of secrets.
- Size pools for four replicas during rollout, not just three steady-state replicas.
- Rehearse upgrades, rotation, and restores before applying to production.

During the first drill, login succeeded, but an administrative write to a new table failed. The cause was that the table was created under a different role than the one configured in default privileges. The team fixed the creation/permission-granting process and re-tested, rather than granting superuser to runtime.

Another lesson was that after rotation, old replicas still held open connections and appeared healthy, while new replicas failed authentication. A new-connection test caught an un-updated secret reference before wide rollout.

## 16. Privilege Design Completion Criteria

An appropriate database account design needs evidence that:

- Runtime holds no infrastructure privileges beyond defined needs.
- Effective permissions are audited across memberships, ownership, and default privileges.
- Migration/startup/upgrade are supported under the chosen privilege model.
- Backup, restore, monitoring, and human access have clear identities/scopes.
- Credentials, TLS, and connection sources are protected.
- Pools are sized for scaling, rollouts, and operational tasks.
- Rotation/revocation handles both new connections and existing sessions per objectives.
- Recovery and failover do not reinstate removed credentials or permissions.

Database permissions are privileges over the identity platform at the storage layer. Proper restrictions must pair with verified operability, so every account has only the permissions it needs and every change phase has a clear execution path.