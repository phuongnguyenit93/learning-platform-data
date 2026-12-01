# Separating the Migration Account from the Application Runtime Account

## 1. Why Must These Two Accounts Be Separated?

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase manages schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. Teams also need to verify migrations, prepare rollbacks, coordinate across multiple environments, and integrate with Spring Boot or CI/CD. A foundational security decision is using **an account with permissions to change database structure for Liquibase** and **an account with only the necessary business permissions for the runtime application** as two distinct identities.

Liquibase may need to create tables, columns, indexes, sequences, constraints, views, triggers, or procedures. A changeset may also backfill data and write state to metadata tables such as `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`. Therefore, the migration account usually has broader privileges than the application runtime account.

An application serving requests typically only needs to read/write data, call procedures, or access a few predefined schemas. If the application is exploited, suffers a SQL injection vulnerability, or leaks its credentials, the runtime account should not be able to arbitrarily `DROP TABLE`, alter structures, replace procedures, or delete migration history.

Separating accounts helps:

- Reduce blast radius if runtime credentials are compromised.
- Keep DDL privileges within a controlled, audited deployment step.
- Prevent every application replica from holding schema modification privileges.
- Distinguish processes permitted to deploy database changes from processes handling business traffic.
- Simplify credential rotation, incident investigation, and compliance audits.

The core principle is **least privilege**: each identity receives only the permissions needed for its task, on the exact database/schema/objects, and for the exact duration needed.

## 2. Two Identities, Two Responsibilities

### 2.1. The Migration Account

This account is used by Liquibase when executing changelogs. Depending on the migrations, it may need to:

- Create or alter tables, columns, indexes, sequences, constraints, views, functions, procedures, and triggers.
- Read schema metadata to evaluate preconditions or check state.
- Read/write/update records in Liquibase history and lock tables.
- Read or update data when a changeset performs data migrations/backfills.
- Perform operations on managed schemas and approved dependent objects.

This account's privileges must still be bounded. A migration user does not by default need server administration rights, permission to create logins, manage other databases, read every schema, or grant permissions to other principals.

### 2.2. The Runtime Account

The runtime account is the datasource identity the application uses when handling requests. It typically needs:

- `SELECT` on tables/views read by the application.
- `INSERT`, `UPDATE`, `DELETE` on tables the application is allowed to write to.
- Permission to use sequences/identities according to the DBMS mechanism.
- `EXECUTE` on functions/procedures if invoked by the application.
- `USAGE` or equivalent privileges to access required schemas and objects.

The runtime account typically does not need:

- `CREATE`, `ALTER`, `DROP` on business schemas.
- Permission to create databases, schemas, users, roles, or extensions.
- Permission to modify/delete `DATABASECHANGELOG` or `DATABASECHANGELOGLOCK`.
- Database ownership or server-wide administrative privileges.
- Access to internal migration schemas if the application does not need to read them.

### 2.3. Comparison by Task

| Task | Migration Account | Runtime Account |
|---|---|---|
| Create/alter tables, columns, indexes | Yes, within assigned scope | No |
| Add constraints/defaults/sequences | Yes | No |
| Create or replace views/routines | Yes when changelog requires it | Read/call only if needed |
| Backfill data | Has DML needed for the changeset | Business DML |
| Write `DATABASECHANGELOG` and lock | Yes | No |
| Read/write request data | Only when migration needs it | Yes per business logic |
| Create users/roles or grant permissions | Usually no | No |
| Full database/server administration | Not by default | No |

Do not use a single DBA/root user for both Liquibase and the application. Migration permissions may be broader than runtime permissions, but they should still only cover the schemas and object types the module needs to manage.

## 3. Deployment Lifecycle with Separate Accounts

A workflow can be divided into three stages:

1. **Bootstrap:** A DBA or infrastructure automation creates the initial database, schemas, roles, and grants. This stage may require elevated administrative rights, but those credentials must not be stored in the application.
2. **Migration:** A CI/CD job or Liquibase process uses migration credentials to validate, inspect SQL, and execute changesets. Liquibase records history in the metadata schema.
3. **Runtime:** The application starts up with runtime credentials, operating only on authorized objects and data.

~~~mermaid
flowchart TD
    A[DBA / Infrastructure bootstrap] --> B[Schema and roles]
    B --> C[CI/CD migration job]
    C --> D[Liquibase validate and update]
    D --> E[DATABASECHANGELOG and new schema]
    E --> F[Deploy application]
    F --> G[Runtime datasource]
    G --> H[Only required DML / EXECUTE permissions]
~~~

A CI/CD job can finish migrations before rolling out the new application version. If the migration fails, the pipeline stops before serving traffic with the new code. This approach also ensures DDL credentials are only issued to the migration job for the deployment window.

### 3.1. Choosing Where to Run Liquibase

| Execution Approach | How It Works | Considerations |
|---|---|---|
| Spring Boot auto-runs Liquibase at startup | Auto-configuration runs migrations when the application starts | Every instance may need access to migration credentials; startup order and secrets must be managed |
| Dedicated job in CI/CD or deployment platform | An independent step runs Liquibase before deploying the application | Better privilege separation; must keep versions/artifacts/config aligned between job and app |

For production, a dedicated migration job is usually easier to restrict and audit. If an organization chooses startup migrations, it must still configure a separate Liquibase connection and avoid giving DDL privileges to the runtime datasource.

`DATABASECHANGELOGLOCK` helps serialize multiple Liquibase runners sharing the same metadata tables. It does not replace database permissions, prevent the runtime app from having DDL privileges, or turn a group of migrations into a distributed transaction.

## 4. Configuring Spring Boot with Two Credential Sets

Spring Boot allows configuring the application datasource and Liquibase connection details separately. For example:

~~~yaml
spring:
  datasource:
    url: ${APP_DB_URL}
    username: ${APP_DB_USER}
    password: ${APP_DB_PASSWORD}

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    url: ${MIGRATION_DB_URL}
    user: ${MIGRATION_DB_USER}
    password: ${MIGRATION_DB_PASSWORD}
    default-schema: app
    liquibase-schema: liquibase_meta
~~~

In this configuration, `spring.datasource.*` is the connection the application uses for runtime operations; `spring.liquibase.url`/`user`/`password` is the separate connection Liquibase uses. `default-schema` specifies the default schema for business objects when a changeset does not specify a schema; `liquibase-schema` specifies the schema containing Liquibase metadata tables.

Environment variable names are illustrative; actual values must be injected from a secret manager or deployment platform. Never hardcode passwords in committed YAML files, Docker images, logs, or arguments easily exposed in process lists.

### 4.1. When to Use a `@LiquibaseDataSource`-Annotated Datasource?

If the application requires multiple datasources or configures datasources in Java, Spring Boot can pick a bean annotated with `@LiquibaseDataSource` as the datasource for Liquibase under the corresponding auto-configuration. This is useful when:

- The application has separate runtime and migration datasources.
- You need custom pool/driver/credential configuration for the Liquibase connection.
- You do not want to rely on a URL/user/password declared via `spring.liquibase.*`.

Verify the auto-configuration conditions for your exact Spring Boot version. When a separate datasource is misconfigured, Liquibase may fall back to the primary datasource or the app may boot against an unexpected target database. Inspect the selected bean, redacted URL, database/catalog, and schema before allowing updates.

### 4.2. Running the Application After Migration Completes

If a CI/CD job already ran Liquibase separately, the runtime application can disable auto-migration:

~~~yaml
spring:
  liquibase:
    enabled: false
~~~

This avoids requiring every application instance to hold migration credentials. Disable this only in processes that genuinely are not responsible for migrations; the dedicated job's configuration must keep Liquibase enabled and use the matching artifact/changelog. In local or developer environments, startup migration can still be used if policy permits.

### 4.3. Do Not Use the Same Username for Both Connections

Simply defining two connection pools with the same username does not create a security boundary. You need two genuinely distinct database principals with different privileges verified in the DBMS. Naming variables `APP_DB_USER` and `MIGRATION_DB_USER` while passing the exact same value also fails the goal of privilege separation.

## 5. Permission Example on PostgreSQL

The following example illustrates an `orders` database with a business schema `app` and a metadata schema `liquibase_meta`. Bootstrap statements are run by a DBA or a principal with permission to create roles/schemas; passwords are issued through a separate credential management workflow.

~~~sql
CREATE ROLE orders_migrator LOGIN;
CREATE ROLE orders_runtime LOGIN;

CREATE SCHEMA app AUTHORIZATION orders_migrator;
CREATE SCHEMA liquibase_meta AUTHORIZATION orders_migrator;

GRANT CONNECT ON DATABASE orders TO orders_runtime;
GRANT USAGE ON SCHEMA app TO orders_runtime;

GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
TO orders_runtime;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA app
TO orders_runtime;

ALTER DEFAULT PRIVILEGES FOR ROLE orders_migrator
IN SCHEMA app
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO orders_runtime;

ALTER DEFAULT PRIVILEGES FOR ROLE orders_migrator
IN SCHEMA app
GRANT USAGE, SELECT ON SEQUENCES TO orders_runtime;
~~~

In this example:

- `orders_migrator` owns both schemas, so it can create objects within that scope and manage Liquibase metadata.
- `orders_runtime` has access to the `app` schema and DML privileges on existing tables/sequences.
- Default privileges grant DML permissions on new tables/sequences created by `orders_migrator` in the `app` schema.
- Runtime is not granted access to the `liquibase_meta` schema and has no DDL permissions in `app`.

This is a simplified illustrative model; real databases also need to account for `CONNECT`, `PUBLIC` schema permissions, individual object owners, functions/procedures, views, sequences, and other schemas. `ALTER DEFAULT PRIVILEGES` only applies to objects created by the named role in that schema; if migrations run under a different owner, default privileges must be configured for that exact owner. When a stricter model is needed, you can use a `NOLOGIN` owner role and allow a migration principal to assume that role via a configured `SET ROLE`/membership mechanism, rather than letting the migration login own objects directly.

### 5.1. Checking Permissions by Object

In PostgreSQL, schema privileges and table privileges are two separate layers. `USAGE ON SCHEMA` allows resolving objects inside the schema; it does not automatically grant `SELECT` or DML on tables. Conversely, table grants do not ensure a user can access the schema if `USAGE` is missing.

Sequences must also be considered separately. An application inserting into a table with a sequence-backed column may need `USAGE` on the sequence, depending on how values are generated. For functions/procedures, verify `EXECUTE` privileges. For views using `security_invoker` or related security options, evaluate permissions according to the PostgreSQL version's semantics.

## 6. Other DBMSs Also Need Role Separation

Role/user concepts differ across database engines; do not copy PostgreSQL commands verbatim to another engine. Design guidelines:

| DBMS | Migration Account | Runtime Account |
|---|---|---|
| PostgreSQL | Owner or role permitted DDL in app schema and Liquibase metadata | Schema `USAGE` plus DML/sequence/function grants as needed |
| MySQL | Required DDL on managed database/schema and DML for changesets | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, and needed routine privileges |
| SQL Server | User/role with create/alter object rights in managed schema and metadata updates | Schema/object rights such as `SELECT`, DML, `EXECUTE` per business logic |
| Oracle | Schema owner or principal granted appropriate DDL; Liquibase metadata protected | Explicitly granted object privileges or application role |

### 6.1. MySQL

In MySQL, a schema typically corresponds to a database. The runtime account can be granted DML on the business database:

~~~sql
GRANT SELECT, INSERT, UPDATE, DELETE
ON orders_app.*
TO 'orders_runtime'@'app-host';
~~~

The migration account additionally needs appropriate DDL rights such as `CREATE`, `ALTER`, `DROP`, `INDEX`, `REFERENCES`, along with permissions needed to create views/routines/triggers if the changelog includes those objects. `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` also need to be created/updated. Grant privileges only on the target database—never on `*.*` unless there is a specific operational requirement.

### 6.2. SQL Server

You can separate logins/users and database roles. The runtime account is granted permissions at the schema or object level; the migration account is granted DDL permissions scoped to the managed schema. Avoid placing the runtime user in `db_owner` or administrative server roles. Check ownership chaining, sequence permissions, schemas, and stored procedures; `GRANT EXECUTE` may be preferable to direct permissions on every table if the application only accesses data through procedures.

### 6.3. Oracle

Oracle ties a schema to the user that owns the objects. Many systems use a dedicated schema owner for application objects and a runtime user granted object privileges via roles/grants. Migrations should run as the schema owner or a user granted specific DDL privileges. Do not grant `DBA` to the runtime user; system privileges like `CREATE ANY TABLE` have very broad scope and should be avoided unless truly necessary.

Across all three DBMSs, verify permissions on Liquibase metadata tables, locking permissions, DDL rights for each change type, and precondition behavior. A migration might succeed on PostgreSQL yet lack `CREATE ROUTINE` on MySQL or the equivalent privilege on SQL Server/Oracle.

## 7. Permissions Needed for Metadata and Changesets

Liquibase maintains at least two management tables:

- `DATABASECHANGELOG`: records processed changesets, checksums, timestamps, execution types, and related metadata.
- `DATABASECHANGELOGLOCK`: coordinates runners to prevent multiple Liquibase processes from updating the same history simultaneously.

The migration account must have read and update permissions on these two tables. If they do not yet exist, Liquibase needs permission to create them in the metadata schema, or a DBA must bootstrap them beforehand. The normal runtime account does not need to read or modify these two tables.

Beyond metadata, examine the actual changesets:

- `createTable`, `addColumn`, `createIndex`, `addForeignKeyConstraint` require the corresponding DDL privileges.
- `sql`/`sqlFile` may require broader permissions than standard change types, depending on the SQL statements.
- Backfills require read and update permissions on the target tables.
- Creating functions/procedures/triggers requires the corresponding privileges and potentially permissions to reference other objects.
- Preconditions may read the catalog or data; minimal read access is needed to evaluate them.

Do not derive a single grant list for every module. Use the actual changelog and object types as the basis for a permission matrix.

## 8. Structuring CI/CD So Migration Credentials Never Enter Runtime

A production pipeline can execute the following flow:

1. Build an artifact containing the exact master changelog and referenced SQL files.
2. Run `validate` and changelog structure checks.
3. Connect to a test database using a migration principal, run `status` and `update-sql`.
4. Run a real `update` test on a representative database; verify schema, data, permissions, and rollback/forward-fix.
5. Approve the release and target database.
6. Issue migration credentials from the secret store to the migration job for the required duration.
7. Run `update`, recording logs/audits without secrets.
8. Revoke or rotate credentials per policy; deploy the application with runtime credentials.
9. Verify the application functions using the runtime account without DDL privileges.

Example check commands using a dedicated Liquibase configuration file:

~~~bash
liquibase --defaults-file=config/liquibase-migration.properties validate
liquibase --defaults-file=config/liquibase-migration.properties status --verbose
liquibase --defaults-file=config/liquibase-migration.properties update-sql
~~~

The properties file in the example must be delivered securely to the job, with restricted read permissions and without committed secrets. Configuration can be injected via environment variables or a secret manager as supported by the CI/CD platform. Avoid passing passwords directly on the command line, as they may be captured in shell history, logs, or process metadata.

### 8.1. Aligning Artifacts and Configuration

The migration job and the application must use the exact same release artifact or pinned commit. If the job executes a changelog from commit A while the application packages commit B, the database state may not match the running source code. Record the version/commit, Liquibase version, DBMS version, contexts/labels, and target database in deployment logs, without recording credentials.

### 8.2. Prevent Replicas from Competing for Migration Privileges

If every Spring Boot replica starts Liquibase simultaneously, locking serializes the history update, yet every replica still needs to retrieve migration credentials and hold DDL privileges. That widens the attack surface. For production, a dedicated migration job with its own identity prior to rollout is generally easier to control. If startup migration is an architectural requirement, limit the number of runners, ensure every replica uses the same artifact and configuration, and keep runtime credentials separate from Liquibase credentials.

## 9. Secret Management and Credential Lifecycle

Migration credentials carry higher value than runtime credentials because they can alter structure or data. You must:

- Store them in a secret manager/vault or platform secret mechanism.
- Expose them only to pipelines/jobs or workloads responsible for migrations.
- Restrict who can read the secrets and log accesses.
- Never commit them to Git, Docker images, packaged config files, or documentation.
- Never print passwords, JDBC URLs with credentials, tokens, or secrets to logs.
- Rotate them periodically and after any incident/exposure.
- Revoke old migration privileges or credentials when no longer needed.
- Use TLS and verify certificates when connecting to databases over the network.

### 9.1. Rotating Without Disrupting the Application

A safe rotation procedure typically consists of:

1. Creating a new credential for the principal or creating a replacement migration principal.
2. Providing the new secret to the migration job and testing connectivity in a test environment.
3. Switching the pipeline to the new credential.
4. Verifying the migration job works and audit logs record the right identity.
5. Revoking the old credential once no jobs are still using it.

Runtime credentials are rotated on their own lifecycle. There is no need to grant DDL privileges to runtime just to simplify password rotation.

### 9.2. Distinguishing Secret Access from Database Privileges

A CI service account might be able to read a secret, but that does not mean it should be granted direct database access outside migration execution windows. Conversely, a database user with DDL privileges should not be handed out to every developer or every application pod. Enforce two layers of control: who can retrieve the credential and what that credential can do inside the database.

## 10. Verifying Privilege Separation

Do not just look at two usernames in a config file. Prove separation through behavior and privilege metadata:

### 10.1. Positive Tests with the Migration Account

In a verification test database:

- Connecting with the migration principal succeeds.
- `validate`, `status`, and `update-sql` can read the necessary changelog/metadata.
- `update` can create objects and update `DATABASECHANGELOG`.
- A changeset with a backfill can execute its authorized DML.
- The Liquibase lock is acquired and released properly.

### 10.2. Negative Tests with the Runtime Account

Connect using the runtime principal and verify:

- Valid application queries/DML succeed.
- Cannot create tables or indexes in the business schema.
- Cannot `ALTER` or `DROP` business objects.
- Cannot modify/delete `DATABASECHANGELOG` or `DATABASECHANGELOGLOCK`.
- Cannot create roles/users or access out-of-scope schemas.
- Cannot invoke sensitive routines without `EXECUTE` grants.

Negative permission tests should run on a dedicated test database/schema; some DDL statements commit implicitly or do not roll back like DML. You can also inspect DBMS catalog/permission views and review grant scripts.

### 10.3. Post-Deploy Verification

After migration, confirm:

1. Liquibase recorded the changesets in the right metadata schema.
2. The business schema contains the expected objects and constraints.
3. The runtime user has read/write/execute privileges within its exact scope.
4. The runtime user has no DDL privileges and cannot access the metadata schema.
5. The application starts, passes health checks, and main business flows succeed.
6. Logs/audits identify the migration principal and the executed release.

`DATABASECHANGELOG` proves that Liquibase recorded changeset state; it does not prove that the runtime user is properly restricted. Privileges must be verified independently.

## 11. Common Design Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Sharing one username for app and Liquibase | Every process has the same DDL privileges | Create two genuinely separate database principals |
| Granting `db_owner`, `DBA`, or superuser to runtime | Compromised credentials can destroy the database/server | Grant only DML/`EXECUTE` on needed schemas/objects |
| Separating datasources without separating DB roles | Both pools still share identical privileges | Review grants in the database, not only YAML |
| Forgetting sequence or routine permissions | App fails on inserts/procedure calls | Add needed object privileges and run integration tests |
| Forgetting default privileges | Newly created tables are inaccessible to runtime | Configure default grants per object owner/DBMS |
| Runtime can read Liquibase metadata | Exposes internal history or allows tampering if grants are too broad | Restrict the metadata schema to the migration principal |
| Migration job and app use different artifacts | Source/changelog mismatches database state | Pin the same commit/artifact and version |
| Migration secret inside image or Git | Hard to revoke and easy to copy | Inject from a secret manager at runtime |
| Relying on Liquibase lock as a security control | Runtime can still run DDL if granted permissions | Use proper database grants and separate network identity |
| Making migration account DBA "just in case" | Overly large blast radius | List change types and scope grants per schema |
| Skipping post-deploy permission verification | Misconfigured grants can persist long-term | Run permission tests and periodic audits |

## 12. Real-World Scenario: Releasing a New Column

An order service needs to add a `delivery_note` column to the `purchase_order` table. The new application reads/writes this column; the migration needs to add the column and potentially backfill data from an agreed source.

Workflow:

1. DBA bootstraps `app_migrator`, `app_runtime`, the business schema, and the metadata schema.
2. `app_migrator` has DDL privileges in the managed schema and DML privileges needed for the backfill.
3. `app_runtime` only has DML on business tables along with required sequence/routine permissions.
4. CI runs `validate`, `status`, and `update-sql` with migration credentials on a test database.
5. CI runs the migration and verifies `DATABASECHANGELOG`, table structure, and backfilled data.
6. CI verifies the runtime account cannot `ALTER TABLE` or `DROP TABLE` in the schema.
7. The production migration job receives short-lived migration credentials and runs the approved release.
8. The application deploys with runtime credentials; no DDL privileges are needed to read/write `delivery_note`.

If the migration fails, halt the application rollout and inspect database state. If changes were partially applied according to DBMS transaction behavior, use Liquibase history, schema metadata, and actual object state to decide between retry or forward-fix. Never manually edit `DATABASECHANGELOG` to mask an error.

## 13. Pre-Production Checklist

- [ ] Two separate database principals exist for migration and runtime.
- [ ] Runtime only has the DML/`EXECUTE`/sequence/schema access genuinely required.
- [ ] Runtime has no `CREATE`/`ALTER`/`DROP` or unrequested administrative rights.
- [ ] Migration has required DDL/DML, strictly within the assigned database/schema.
- [ ] Migration principal can read/write Liquibase metadata and lock tables.
- [ ] The metadata schema is protected from the runtime account.
- [ ] Permissions on tables, sequences, views, functions, procedures, triggers, and new objects have been reviewed.
- [ ] Default privileges are configured for objects created by the exact owner.
- [ ] Spring Boot uses `spring.datasource.*` for runtime and a separate Liquibase connection when using startup migrations.
- [ ] If using a separate Liquibase datasource, the exact bean and target database have been verified.
- [ ] If migrations run in CI/CD, credentials are issued only to the job and the app holds no DDL secrets.
- [ ] Secrets are absent from Git, images, command lines, and logs; rotation/revocation procedures exist.
- [ ] `validate`, `status`, `update-sql`, and a trial `update` have been run using the migration account.
- [ ] Runtime account has passed valid-access tests and denied-DDL tests.
- [ ] Audit records capture principal, release, target database, and migration timestamp.
- [ ] A rollback/forward-fix plan and post-migration verification procedure exist.

**Conclusion:** separating the migration account from the application runtime account establishes a clear privilege boundary across the entire database lifecycle. Liquibase uses a dedicated principal to manage DDL, migration data, and history; the application uses a runtime principal holding only the required business permissions. Spring Boot supports configuring a separate Liquibase connection or an explicitly selected datasource; CI/CD can issue migration credentials inside an isolated job and then deploy the application with runtime credentials. When privileges are scoped by schema/object, secrets are managed separately, and both allowed and denied permissions are verified, `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` can deploy database changes more safely without handing DDL rights to every request-serving process.
