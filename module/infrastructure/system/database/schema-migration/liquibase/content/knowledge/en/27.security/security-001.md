# Least-Privilege Permissions for Migration Accounts

## 1. Objectives and Context

Liquibase needs to connect to the database to read deployment history, acquire a coordination lock, and execute changesets. These operations typically require broader permissions than the account an application uses to read and write business data. If a single administrative account is shared between migration and runtime, a SQL bug, application vulnerability, or leaked credential can lead to unauthorized schema modifications or deletions beyond the intended scope.

**The principle of least privilege** requires that each identity has only the exact permissions needed for its task, on the exact database/schema/objects, and for the exact duration required. With Liquibase, this typically means separating the migration account from the runtime account, restricting DDL permissions by schema, protecting history tables, managing secrets separately, and granting production permissions only to controlled deployment jobs.

This lesson belongs to the **Security** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's goal is to master managing schema and data changes using Liquibase with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on **least-privilege permissions for migration accounts**, covering identity models, metadata permissions, DBMS-specific DDL/DML privileges, testing, and permission revocation.

After completing this lesson, you should be able to:

1. Distinguish between runtime accounts, migration accounts, schema owners, and DBA/break-glass accounts.
2. Identify the permissions Liquibase needs to read/write `DATABASECHANGELOG`, `DATABASECHANGELOGLOCK`, and execute changesets.
3. Restrict migration permissions by database, schema, object type, and release task.
4. Understand why `ALTER`/`CREATE` privileges do not equal ownership of all objects.
5. Configure Spring Boot and CI/CD to use separate migration credentials without placing secrets in changelogs.
6. Design runtime permissions that are strictly sufficient for the operations the application needs.
7. Test both allowed operations and operations that must be denied.
8. Establish processes for granting, rotating, auditing, and revoking permissions.

## 2. How Does Least Privilege Apply to Migrations?

A migration account should not be a superuser, database owner, or server-wide administrator by default. It only needs the permissions required to execute approved changes within the application's scope.

When designing permissions, answer five questions:

- **Who?** A CI/CD job, a Spring Boot application, a DBA, or a developer?
- **Where?** Which database, catalog, schema, or set of objects?
- **What?** `SELECT`/`INSERT`/`UPDATE` on metadata tables, `CREATE`/`ALTER` on a schema, or `GRANT` privileges?
- **When?** At all times, only during a release window, or only during a one-time bootstrap?
- **What evidence?** Which ticket, commit, pipeline run, approver, and logs prove that the permissions were used properly?

Permissions should be granted per task and narrowed by scope. For example, a job that only adds a column to the `app` schema does not need permission to create logins, install server-wide extensions, read every database, or modify replication settings.

### 2.1. Four Identity Types to Distinguish

| Identity | Purpose | Typical Permissions |
|---|---|---|
| Runtime application | Handle requests and business logic | `SELECT`/`INSERT`/`UPDATE`/`DELETE` on objects the application needs; `EXECUTE` on required routines |
| Liquibase migrator | Run reviewed migrations | Read/write Liquibase metadata and DDL/DML needed for the scoped schema |
| Schema/object owner | Own database objects | Manage the lifecycle of objects within the assigned schema |
| DBA/break-glass | Bootstrap, recovery, or special incident handling | Broad administrative privileges, used with approval, time limits, and auditing |

There may also be read-only accounts for reporting, auditing, or monitoring. Never use a DBA account for runtime simply because it makes permission errors go away.

### 2.2. Separating Permissions by Lifecycle

Certain operations are only needed during the bootstrap phase:

- Creating the initial database/schema.
- Creating roles/logins and assigning memberships.
- Installing extensions or configuring the DBMS.
- Creating the Liquibase metadata schema.
- Setting up ownership and default privileges.

After bootstrap, the migration account usually only needs to modify objects within its assigned schema. Do not retain privileges to create logins, grant arbitrary permissions, or administer the server if routine migrations do not require them.

## 3. Permission Model: Database, Schema, and Object

Privilege names and scopes vary by DBMS, but they can be broken down into layers:

1. **Database connection:** allows opening a session to the right database.
2. **Schema privileges:** allows viewing or creating objects within a schema.
3. **Object privileges:** allows reading, writing, or executing on tables, sequences, views, and functions.
4. **Ownership:** allows altering the structure of or dropping objects according to the DBMS's model.
5. **Administrative privileges:** creating roles, granting permissions, managing databases/servers, or changing global settings.

Not all DBMSs use the same terminology. In particular, **object read/write privileges do not automatically allow `ALTER` or `DROP` on an object**. Many database systems require the principal to own the object or hold corresponding administrative privileges.

Therefore, before granting permissions, list what the planned changesets need to do: `CREATE TABLE`, `ADD COLUMN`, `CREATE INDEX`, `ALTER VIEW`, `CREATE FUNCTION`, `GRANT`, `DROP`, or data backfills. Do not grant a broad role solely based on the statement "Liquibase needs write access to the database".

## 4. What Permissions Does a Migration Account Need?

Liquibase typically needs permissions in two separate groups.

### 4.1. Permissions on Metadata Tables

Liquibase uses history and lock tables, typically:

- **DATABASECHANGELOG:** records executed changesets, checksums, timestamps, and execution status.
- **DATABASECHANGELOGLOCK:** coordinates access to prevent multiple Liquibase processes from updating the history concurrently.

The migration account needs to read and update these tables. If Liquibase must create them for the first time, the account also needs permission to create objects in the metadata schema. Once the tables are bootstrapped and permissions are granted explicitly, schema creation privileges can be narrowed according to organizational policy.

Specific internal operations may vary by Liquibase version and DBMS. Test with the exact tool version and intended production permissions; do not grant database-wide administrative privileges just to work around a metadata initialization error.

### 4.2. Permissions on the Application Schema

Depending on the changesets, a migration may need to:

- Create tables, views, sequences, functions, or indexes.
- Add/modify columns, constraints, and defaults.
- Change view/function definitions.
- Insert or update reference data.
- Grant permissions to the runtime role if the process allows it.
- Drop obsolete objects in approved migrations.

Not every project needs all of these permissions. A release that only adds a column may not need permission to create roles, install extensions, or drop tables.

### 4.3. Runtime Permissions Differ from Migration Permissions

Runtime typically needs data manipulation permissions, not the ability to create tables or alter structures:

| Application Need | Permissions Potentially Needed |
|---|---|
| Read data | `SELECT` |
| Create records | `INSERT` |
| Update records | `UPDATE` |
| Delete per business logic | `DELETE` |
| Generate keys from a sequence | `USAGE`/`SELECT` depending on DBMS |
| Invoke functions/procedures | `EXECUTE` |
| Access schema | `USAGE` or equivalent permission |

Do not grant `TRUNCATE`, `ALTER`, `DROP`, `CREATE USER`, `GRANT OPTION`, or broad administrative privileges to runtime unless the application has a specifically approved requirement.

## 5. Object Ownership Matters More Than a Broad GRANT List

Many DBMSs distinguish between privileges granted on an object and ownership of that object. For example, a role might be allowed to `SELECT` or `INSERT` on a table, yet be unable to `ALTER TABLE` or `DROP TABLE`.

This commonly causes errors when:

1. A DBA creates tables owned by `app_owner`.
2. Liquibase connects as `app_migrator`.
3. `app_migrator` has DML or `CREATE` privileges in the schema.
4. A changeset needs to alter a table owned by `app_owner`.
5. The DBMS rejects it because the migration principal lacks the required ownership/control privileges.

The solution is to define a stable ownership model:

- Application objects belong to a managed owner role.
- Liquibase executes under an identity that has owner privileges through a tested mechanism.
- Runtime only receives permissions to use the objects.
- DBAs retain bootstrap and break-glass privileges.

Do not resolve ownership errors by granting `db_owner`, `ALL PRIVILEGES` across the entire database, or superuser by default.

## 6. Example Role Model on PostgreSQL

PostgreSQL distinguishes between login roles and group roles. A reference model:

~~~sql
-- These bootstrap commands are executed by a DBA/authorized role.
CREATE ROLE app_owner NOLOGIN;
CREATE ROLE app_runtime NOLOGIN;
CREATE ROLE app_migrator LOGIN;
CREATE ROLE app_runtime_login LOGIN;

GRANT app_owner TO app_migrator;
GRANT app_runtime TO app_runtime_login;
~~~

Meaning:

- `app_owner` is the role that owns the application schema/objects.
- `app_migrator` is the connection identity for the migration job.
- `app_runtime` is the data permission group needed by the application.
- `app_runtime_login` is the login for the application process.

This is an architectural example, not a script to run verbatim in every environment. Passwords must be set using a secure secret process, and membership options as well as the PostgreSQL version must be verified.

**Note on the owner role:** simply granting membership via `GRANT` does not mean every object created by `app_migrator` will automatically belong to `app_owner`. If new objects should be owned by `app_owner`, the Liquibase session must actually execute with the appropriate current role, for example via a `SET ROLE` mechanism configured and tested on the connection. Without such a mechanism, choose a simpler and consistent ownership model, such as making the migration principal the owner of the assigned schema. Always verify `current_user` and object ownership after a migration.

### 6.1. Granting Connection and Schema Access

Suppose the DBA has created the `orders` database, the `app` schema owned by the owner role, and the `liquibase_meta` metadata schema owned by the migrator:

~~~sql
CREATE SCHEMA app AUTHORIZATION app_owner;
CREATE SCHEMA liquibase_meta AUTHORIZATION app_migrator;

GRANT CONNECT ON DATABASE orders TO app_migrator;
GRANT CONNECT ON DATABASE orders TO app_runtime_login;
~~~

If the migration session runs as `app_owner`, ensure the role-switching mechanism is established before running DDL. If the migration principal directly owns the schema, adjust ownership and grants accordingly.

Do not grant `CREATE ON DATABASE` to migrations just so they can alter tables in an existing schema. Creating schemas/databases is a separate scope and should only be granted when changesets genuinely require it.

### 6.2. Liquibase Metadata Permissions

If `liquibase_meta` is created and owned by `app_migrator`, that account can create the history tables in this schema. If the DBA pre-creates the metadata tables, grant only the exact permissions needed for reading/writing both tables and sequence privileges if used by the version/DBMS.

Spring Boot configuration can specify a separate metadata schema:

~~~yaml
spring:
  liquibase:
    liquibase-schema: liquibase_meta
    database-change-log-table: DATABASECHANGELOG
    database-change-log-lock-table: DATABASECHANGELOGLOCK
~~~

Property names and behavior must be verified against the Spring Boot version. Do not give the runtime role `UPDATE`/`DELETE` permissions on Liquibase history tables if the application is not responsible for administering them.

### 6.3. Runtime Permissions on Tables and Sequences

After the schema is created, the DBA or owner role can grant runtime permissions:

~~~sql
GRANT USAGE ON SCHEMA app TO app_runtime;

GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
TO app_runtime;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA app
TO app_runtime;
~~~

This is a PostgreSQL example. Grant only the DML permissions the application actually needs; these can be narrowed by table or table group rather than the entire schema. If using identity/sequence columns, verify the exact permissions required for key generation.

### 6.4. Default Privileges for New Objects

Permissions granted on existing tables do not automatically apply to tables created in the future. PostgreSQL supports default privileges:

~~~sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_runtime;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT USAGE, SELECT ON SEQUENCES TO app_runtime;
~~~

Default privileges are bound to the role that creates the object. If Liquibase creates objects under a role other than `app_owner`, the settings above may not apply. Verify which role actually creates the objects and test with a new table/sequence in a test environment.

Do not grant DML permissions by default on all objects across all schemas if runtime only needs a small subset. Default privileges are long-term changes and should be reviewed like security code.

## 7. PostgreSQL Schema and Object Privileges

Some common PostgreSQL privileges:

| Scope | Privilege | Meaning and Limitations |
|---|---|---|
| Database | `CONNECT` | Open a connection to the database |
| Database | `CREATE` | Create schemas or supported database-level objects; not permission to `ALTER` all tables |
| Schema | `USAGE` | Look up/access objects in the schema when holding corresponding object privileges |
| Schema | `CREATE` | Create new objects in the schema |
| Table | `SELECT`/`INSERT`/`UPDATE`/`DELETE` | Data manipulation |
| Table | `REFERENCES` | Create a foreign key referencing the table when permission requirements are met |
| Table | `TRIGGER` | Create a trigger on the table where applicable |
| Sequence | `USAGE`/`SELECT`/`UPDATE` | Use, read, or update a sequence |
| Function | `EXECUTE` | Invoke a function/procedure |
| Object ownership | Appropriate owner/role | Alter definition or drop an object per ownership rules |

PostgreSQL has no single simple `GRANT` equivalent to `ALTER` permissions on all objects owned by another role. Ownership and membership must be designed separately. `GRANT ALL PRIVILEGES ON ALL TABLES` also does not make the grantee the owner.

## 8. Permissions on MySQL and MariaDB

MySQL/MariaDB uses accounts defined by user and host pairs, for example `app_migrator` connecting from a specific subnet or runner. Avoid creating accounts with broad host wildcards if the infrastructure allows restricting connection sources.

A common pattern:

- The migration account has DDL/DML privileges on the exact application database.
- The runtime account only has the required `SELECT`/`INSERT`/`UPDATE`/`DELETE` and `EXECUTE` privileges.
- Group roles are used if the version supports them and the organization manages roles.
- Do not grant server-wide privileges such as `SUPER` or account management privileges for routine migrations.

Illustrative runtime permission example:

~~~sql
GRANT SELECT, INSERT, UPDATE, DELETE
ON orders.*
TO 'app_runtime'@'10.%';
~~~

The `10.%` host portion is only an example. Replace it with the actual network range and authentication policy of your system.

Migrations may need privileges such as `CREATE`, `ALTER`, `INDEX`, `REFERENCES`, `CREATE VIEW`, `SHOW VIEW`, `TRIGGER`, or `DROP` depending on the changesets. Do not grant all of them out of habit; derive the list from reviewed migrations and test with an account holding the intended privileges.

`DROP` can destroy tables or objects. If production policy forbids drops during routine releases, destructive operations can be separated into an approved DBA process instead of granting broad privileges to every pipeline.

MySQL does not have a schema/object ownership model like PostgreSQL. Privileges are evaluated by account, database/table/routine, and active roles. Verify the effective grants for the exact account/host and active role state upon connection.

## 9. Permissions on SQL Server

SQL Server distinguishes between server logins, database users, schemas, and database roles. An application typically uses a runtime login/user, while the migration pipeline uses a separate database user.

Avoid granting overly broad built-in roles like `db_owner` or `db_ddladmin` just to make Liquibase succeed. Instead, determine what permissions each operation requires, such as:

- `CONNECT` to the database.
- `CREATE TABLE`/`VIEW`/`PROCEDURE` as needed.
- `ALTER` on the assigned schema.
- `SELECT`/`INSERT`/`UPDATE`/`DELETE` on runtime tables.
- `EXECUTE` on stored procedures/functions.
- Permissions on sequences or types if used by changesets.

SQL Server has distinct database-level and schema-level permissions. Creating an object may require the corresponding `CREATE` privilege at the database level and `ALTER` permission on the target schema. `ALTER` on a schema also has broad scope, so schemas should be isolated per application.

Principle example:

~~~sql
-- Illustrative; execute using an authorized principal.
CREATE ROLE app_runtime_role;
GRANT SELECT, INSERT, UPDATE, DELETE
ON SCHEMA::app TO app_runtime_role;
~~~

If the application only needs certain tables, grant object-level permissions rather than schema-wide access. For migrations, create a separate role and grant DDL permissions only on the scoped schema. Verify owner/schema and effective permissions with a test migration; do not assume them simply because a user was added to a shared role.

## 10. Permissions on Oracle

In Oracle, a schema is typically tied to the user that owns the objects. The migration account needs privileges to create or modify the corresponding object types in its own schema, such as creating tables, views, sequences, procedures, or triggers.

Be cautious with system privileges containing the `ANY` suffix, such as `CREATE ANY TABLE` or `ALTER ANY TABLE`, as they can allow operations across other schemas. Do not grant `DBA`, `SYSDBA`, or `UNLIMITED TABLESPACE` just to avoid quota/permission errors.

Items to verify include:

- `CREATE SESSION` to connect.
- Specific object creation privileges in the schema owned by the migration user.
- Appropriate tablespace quotas instead of unlimited whenever possible.
- Explicitly granted access to objects in other schemas.
- `EXECUTE` privileges on required packages/procedures.
- How synonyms, roles, and privileges inside stored procedures are managed.

Exact permission setup depends on the Oracle version and schema design. DBAs should bootstrap users/roles/quotas; Liquibase should only receive the privileges needed for approved changesets.

## 11. Separating the Metadata Schema from the Application Schema

`DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` can be stored in a separate schema, such as `liquibase_meta`, to:

- Restrict who can read/modify deployment history.
- Separate metadata administration privileges from runtime privileges.
- Simplify backup and monitoring of migration history.
- Prevent the application from accidentally accessing internal tables.
- Manage metadata ownership and permissions independently of business objects.

Illustrative configuration:

~~~yaml
spring:
  liquibase:
    liquibase-schema: liquibase_meta
    default-schema: app
~~~

`liquibase-schema` and `default-schema` have different meanings. A schema used to store metadata does not have to be the default schema for application tables.

Before using a separate metadata schema, verify that the DBMS supports the configuration, that the schema already exists or Liquibase has permission to create it, and that the migration account has read/write access to the tables. Do not grant metadata permissions to runtime unless there is a specific requirement.

## 12. Configuring Spring Boot to Use a Separate Account

Spring Boot can use the application's primary datasource to run Liquibase or connect separately via `spring.liquibase.*` properties. Specifically, `spring.liquibase.url`, `spring.liquibase.user`, and `spring.liquibase.password` define a separate migration connection; `spring.datasource.*` continues to describe the application datasource. Set these properties only when you genuinely want two connections with different identities.

Example of separating two identities:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/orders
    username: app_runtime
    password: ${APP_DB_PASSWORD}

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    url: jdbc:postgresql://db.internal:5432/orders
    user: app_migrator
    password: ${MIGRATION_DB_PASSWORD}
    default-schema: app
    liquibase-schema: liquibase_meta
~~~

Here:

- The primary datasource uses `app_runtime` for business operations.
- Liquibase uses `app_migrator` to read/write metadata and execute migrations.
- Both connections point to the `orders` database in the example.
- Passwords are resolved from environment configuration sources, not stored in the repository.

Property names and auto-configuration behavior may vary by Spring Boot version. Check the configuration metadata for your project's version.

### 12.1. Why Must Both Target the Same Database?

If the application datasource points to database A while `spring.liquibase.url` points to database B, migrations may succeed in B while the application queries A. This produces hard-to-diagnose failures after startup.

In multi-database environments, verify the host, port, database, schema, and account identity of both connections. You can log a non-sensitive database identifier in a preflight step to confirm the correct target; never log passwords or full JDBC URLs if they contain secrets.

### 12.2. Disabling Auto-Migration When CI/CD Owns Migrations

If the pipeline is the sole owner of production migrations, the application can disable Liquibase auto-run in the production profile:

~~~yaml
spring:
  liquibase:
    enabled: false
~~~

In that case, the CI/CD job must run migrations using its own account before rolling out the application. Do not disable auto-run without an alternative mechanism in place, or the database may remain un-updated.

Do not place migration credentials inside a secret set accessible to every runtime replica if the application does not need to run migrations.

## 13. Migration Accounts in CI/CD

A secure pipeline should separate its stages:

1. Build an immutable changelog artifact.
2. Validate and review `update-sql`.
3. Verify the target environment/database.
4. Request approval for production if required by policy.
5. Issue or fetch migration credentials from a secret store for that specific job.
6. Run a single migration job with permissions within the assigned schema.
7. Post-verify history, schema, and data.
8. Revoke or expire temporary credentials.
9. Log the approver, job, commit, artifact, and outcome.

A production migration account should not be exposed to every feature branch or pull request. Pull requests can use test databases and separate test credentials. Production credentials should only be supplied to release pipelines that have passed protection gates.

### 13.1. Restricting Connection Sources

If the DBMS and infrastructure support it, allow migration connections only from approved runners, subnets, or workload identities. Combine:

- Network policies/firewalls.
- TLS and appropriate authentication.
- Short-lived secrets or credential rotation.
- Database allowlists.
- Audit logs.
- Session limits and timeouts.

Do not use IP allowlists as a replacement for authentication. Both network controls and database identity are required.

### 13.2. Single Migration Owner

Do not let a CI job and every Spring Boot replica share migration privileges without coordination. Liquibase has `DATABASECHANGELOGLOCK`, but permissions and locking at the pipeline layer still need to be designed.

Use concurrency groups or per-database/environment locks to ensure only one release job owns migrations at a time. Other jobs must wait or fail clearly.

## 14. Never Put Credentials in Changelogs

A changelog is migration source code, typically stored in Git and packaged inside artifacts. Never place inside it:

- Usernames/passwords.
- Tokens or private keys.
- JDBC URLs containing authentication details.
- Cloud/database secrets.
- Account creation statements with plaintext passwords.
- Production connection details.

Use environment variables or a secret manager for connection configuration. For example:

~~~yaml
spring:
  liquibase:
    user: ${MIGRATION_DB_USER}
    password: ${MIGRATION_DB_PASSWORD}
~~~

The placeholders only illustrate variable names. Secret sources must be configured in CI/CD or the runtime platform, and resolved values must not be printed to logs.

If a migration needs to issue `GRANT`, write the target privileges explicitly, but never embed role secrets in a changeset. Creating logins/passwords normally belongs to DBA/identity platform provisioning workflows, not application schema changelogs.

## 15. GRANT Statements in Changesets and Responsibility Boundaries

A changeset may need to grant permissions to a runtime role after creating a table. Example on PostgreSQL:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 410-grant-customer-read
      author: platform-team
      dbms: postgresql
      changes:
        - sql:
            sql: GRANT SELECT ON app.customer TO app_runtime;
      rollback:
        - sql:
            sql: REVOKE SELECT ON app.customer FROM app_runtime;
~~~

This example is only appropriate if the `app_runtime` role has already been bootstrapped and the executing principal has permission to issue `GRANT`. The rollback only revokes the exact privilege granted by the changeset; if the privilege already existed beforehand from another source, revoking it could remove a legitimate permission.

Before managing `GRANT` with Liquibase, determine:

- Who creates roles and manages memberships?
- Who owns the objects and has grant authority?
- Are permissions also granted by another system?
- Could a rollback accidentally revoke pre-existing permissions?
- Do all target DBMSs have equivalent syntax and semantics?

Do not allow migrations to grant additional privileges to themselves or create principals with broader privileges without a separate governance process. This is an important boundary between schema migration and identity/access management.

## 16. Permissions for Changesets with Special DDL

Changesets may require higher privileges than routine DDL:

| Operation | Risk/Permissions to Consider |
|---|---|
| `CREATE TABLE`/`ALTER TABLE` | Impacts structure and data; requires appropriate owner/`ALTER` privileges |
| `DROP TABLE`/`COLUMN` | Can destroy data; requires separate approval |
| `CREATE INDEX CONCURRENTLY`/`ONLINE` | Requires index creation privileges and understanding of failure states |
| `CREATE FUNCTION`/`PROCEDURE` | Routine creation privileges, ownership, and `EXECUTE` rights |
| `CREATE EXTENSION` | May require administrative/DBMS-specific privileges; best bootstrapped separately |
| `CREATE USER`/`ROLE` | Modifies identities, usually belongs to DBA/identity provisioning |
| `GRANT`/`REVOKE` | Requires appropriate grantor rights; can expose data or cause outages |
| Changing owner | Can affect all permissions and object lifecycles |
| Changing server configuration | Outside the scope of normal schema migration privileges |

One changeset requiring special administrative privileges does not mean every migration needs those privileges. You can separate DBA-executed bootstrap steps from application migrations to keep day-to-day privileges narrower.

## 17. Testing Permissions with Allow and Deny Principles

Do not only verify that migrations succeed. You must also prove the account **cannot perform actions outside its scope**.

### 17.1. Testing Allowed Operations

With the migration role in a test database:

- Connect to the right database.
- Read and write `DATABASECHANGELOG`.
- Acquire and release `DATABASECHANGELOGLOCK`.
- Create/modify objects within the assigned schema.
- Run DML required by the migration.
- Complete the changeset and record history.

### 17.2. Testing Operations That Must Be Denied

Attempt using the migration role:

- Reading another out-of-scope database.
- Creating arbitrary logins/roles.
- Modifying another application's schema.
- Dropping the database or changing server settings.
- Granting privileges to an unapproved principal.
- Accessing unrelated secrets or data.

Denial results are part of security testing. If every operation succeeds, the account may be over-privileged.

### 17.3. Testing the Runtime Role

The runtime role must be able to execute defined business operations and be denied DDL:

- Read/write tables per use cases.
- Call allowed functions/procedures.
- Cannot `CREATE`/`ALTER`/`DROP` schema objects.
- Cannot `UPDATE`/`DELETE` Liquibase history tables.
- Cannot create roles or grant privileges.
- Cannot access internal/sensitive tables outside its scope.

Run tests using the actual runtime identity—never use an owner or superuser in integration tests and assume production permissions are right.

## 18. Testing Migrations on Clean Databases and Existing Databases

Required permissions can differ between two scenarios:

- **New database:** Liquibase may need to create metadata tables, schemas, or all application objects.
- **Inherited/existing database:** schemas and metadata may already be bootstrapped; migrations only need to alter existing objects.
- **Restored database:** owners/grants may differ from the source environment.
- **Multi-schema database:** the migration role should only have privileges in the application's schema.

Test at least two scenarios: bootstrapping a database from an empty state and upgrading a database from a released version. If you only test on a database created by the same superuser account, you have not verified the real permission model.

## 19. Auditing and Tracing Migration Permissions

A production migration must be able to answer:

- Which job connected?
- Which database identity was used?
- Who approved the release?
- Which commit and changelog artifact ran?
- Which changesets were applied?
- What operations did the account perform?
- Were there any permission errors, grants, or out-of-scope accesses?
- Were credentials revoked/expired afterward?

Combine Liquibase logs, DBMS audit logs, CI/CD logs, and the secret manager. Avoid writing passwords/tokens or sensitive data to logs. Retain logs according to retention policies and access controls.

`DATABASECHANGELOG` helps trace changesets, but it does not replace audit logs for principals, direct SQL outside Liquibase, or DBA actions.

## 20. Credential Rotation and Revocation

Migration credentials typically carry higher value than runtime credentials because they can alter database structure. You should:

- Use separate secrets per environment.
- Never reuse dev/test/production passwords.
- Rotate credentials per policy and after suspected exposure.
- Prefer short-lived credentials/workload identities if the platform supports them.
- Revoke credentials of runners or personnel who no longer need access.
- Never leave production secrets on developer machines or in CI logs.
- Check stale connection pools/sessions after changing credentials.

When revoking permissions, check active sessions and running jobs. Do not revoke mid-way through a production migration without a stop/recovery plan; permission changes can cause an in-flight job to fail partway through.

## 21. Diagnosing Common Permission Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Cannot connect to database | Missing `CONNECT`, wrong host/user, or network issue | Verify identity, network, and connection privileges |
| Cannot create `DATABASECHANGELOG` | Missing `CREATE` in metadata schema | Bootstrap schema/table or grant proper creation privilege |
| Cannot update `DATABASECHANGELOGLOCK` | Missing `UPDATE`/`SELECT` on lock table | Grant minimal metadata privileges and test lock lifecycle |
| `CREATE TABLE` denied | Missing schema/database `CREATE` or wrong owner | Check schema scope and executing principal |
| `ALTER TABLE` denied despite `GRANT` DML | Data privileges are not ownership/DDL privileges | Check owner/role membership and current role |
| Cannot create index | Missing table/schema privileges or DBMS restriction | Identify specific privilege by DBMS and index type |
| Function creates but runtime call fails | Missing `EXECUTE` or inner object privileges | Grant minimal execution privilege and check security mode |
| Application cannot use sequence | Missing `USAGE`/`SELECT` or equivalent privilege | Check sequence/identity grants |
| New table not writable by runtime | Default privileges not configured for object-creating owner | Verify object creator and default privileges |
| `GRANT` fails | Migration principal lacks appropriate grant authority | Separate provisioning/DBA or adjust grantor |
| Migration passes in test but fails in production | Test uses owner/superuser, production uses narrow role | Test with exact production privileges and DBMS version |
| Runtime can `DROP` tables | Runtime role was granted overly broad DDL privileges | Revoke privileges and trace inherited grant sources |

When encountering a permission error, do not immediately grant the highest privilege. Identify the exact statement, effective principal, object owner, and missing permission scope.

## 22. Permission Provisioning Workflow for a Liquibase Project

An applicable workflow:

1. **List changesets:** classify DDL, DML, metadata, `GRANT`, and administrative operations.
2. **Define scope:** database, schema, objects, and DBMS/version.
3. **Design identities:** runtime, migrator, owner, and DBA/break-glass.
4. **Bootstrap:** DBA/identity platform creates database, schemas, roles, owners, and secrets.
5. **Grant metadata permissions:** create or grant needed access for `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
6. **Grant migration permissions:** only permissions needed for scoped changesets.
7. **Grant runtime permissions:** minimal DML/`EXECUTE`, no DDL unless required.
8. **Configure Spring Boot/CI:** separate credentials and verify target database.
9. **Test allow/deny:** verify valid operations succeed and out-of-scope operations fail.
10. **Release:** a single job owns the migration, with approvals and logging.
11. **Post-verify:** inspect object owners, grants, history, and application functionality.
12. **Revoke:** expire or revoke temporary permissions upon completion.

If a new changeset requires permissions outside the current model, update the permission design through a security review process. Never silently add privileges to a production account just to make a pipeline green.

## 23. Checklist Before Granting Production Permissions

- [ ] Runtime and migration use separate identities.
- [ ] Schema/object owner is defined and consistent.
- [ ] Migration only accesses the exact database/schema within scope.
- [ ] Liquibase metadata has an appropriate schema/owner and read/write permissions.
- [ ] Migration account does not have superuser/DBA/`db_owner` by default.
- [ ] Login creation, server administration, or `GRANT OPTION` are not granted unless necessary.
- [ ] DDL privileges are derived from reviewed changesets.
- [ ] Runtime only has required DML/`EXECUTE` privileges.
- [ ] Default privileges apply to the exact role that creates objects.
- [ ] Spring Boot uses separate migration credentials or CI/CD clearly owns migrations.
- [ ] Secrets live in a secret manager/environment, never in changelogs/Git/logs.
- [ ] Network/TLS/identity restricts connection sources.
- [ ] Allow and deny tests run using the actual identities.
- [ ] Audit logs link to job, commit, artifact, and approver.
- [ ] A plan exists for credential rotation/revocation and handling open sessions.
- [ ] Runbooks exist for missing permissions, stale locks, or partially failed migrations.

## 24. Conclusion

Least-privilege permissions for migration accounts begin by **separating runtime, migrator, owner, and DBA identities**, then granting privileges by database/schema/object and by the exact operations changesets require. Liquibase needs privileges to read/write metadata tables and execute migrations, but that does not mean it needs database-wide or server-wide administrative rights.

A sustainable model keeps object ownership consistent, limits runtime to necessary DML/`EXECUTE`, uses separate migration credentials in controlled jobs, and tests both allowed and denied operations. `GRANT` statements, role bootstrapping, and special administrative actions require clear responsibility boundaries, approvals, and auditing.

This approach supports the goal of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module: managing changelogs, changesets, preconditions, checksums, and verified deployment history; coordinating multiple environments and integrating Spring Boot or CI/CD while protecting the database through clear identities, minimal sufficient privileges, and an audit trail.
