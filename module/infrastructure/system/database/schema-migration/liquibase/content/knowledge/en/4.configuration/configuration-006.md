# Naming and Placing Liquibase Management Tables

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. The two core metadata tables that help Liquibase maintain history and coordinate updates are **DATABASECHANGELOG** and **DATABASECHANGELOGLOCK**. When deploying to a database with multiple schemas, multiple applications, or multiple pipelines, naming and placement for these two tables must be designed consistently.

Proper configuration helps operations teams locate migration history, grant clear permissions, avoid conflicts across applications, and ensure every Liquibase process points to a single set of metadata. The content below focuses on table names, the schema/catalog holding the tables, configuration in the Liquibase CLI and Spring Boot, and safe configuration transitions.

## 1. The Two Metadata Tables Managed by Liquibase

Liquibase typically creates and uses two tables in the target database:

| Default Table | Role | Typical Data |
|---|---|---|
| DATABASECHANGELOG | Records changesets already processed on the database | ID, AUTHOR, FILENAME, DATEEXECUTED, ORDEREXECUTED, EXECTYPE, MD5SUM, and deployment info |
| DATABASECHANGELOGLOCK | Coordinates update rights across Liquibase processes | Lock ID, LOCKED status, lock timestamp, and lock holder |

**DATABASECHANGELOG** is the ledger of the changelog. Liquibase uses the changeset identifiers and recorded metadata to determine what still needs to run. This table answers which changesets have been deployed, when they were recorded, and what execution type was saved.

**DATABASECHANGELOGLOCK** provides locking while Liquibase performs updates. A process acquires the lock before running migrations; another process connecting to the same lock table waits until the lock is released or the configured wait timeout expires. This mechanism reduces the risk of two processes concurrently updating the same migration stream on the same database.

The default names are typically uppercase DATABASECHANGELOG and DATABASECHANGELOGLOCK. Liquibase allows overriding both table names via configuration parameters. Each database or deployment stream needs a clear, consistent way to identify its metadata set.

## 2. Distinguishing Table Names from Table Placement

Three configuration decisions are commonly confused:

1. **Metadata table names:** determines what the history table and lock table are named.
2. **Metadata schema/catalog:** determines which schema or catalog holds those two tables.
3. **Default schema/catalog for application objects:** determines where tables, indexes, constraints, and objects created by changesets are placed when the changelog does not specify one explicitly.

Liquibase provides dedicated parameters for each decision:

| Purpose | Liquibase Parameter | Meaning |
|---|---|---|
| History table name | databaseChangeLogTableName | Name of the table storing processed changesets |
| Lock table name | databaseChangeLogLockTableName | Name of the lock coordination table |
| Schema storing metadata tables | liquibaseSchemaName | Schema Liquibase uses for the two management tables |
| Catalog storing metadata tables | liquibaseCatalogName | Catalog Liquibase uses for the two management tables |
| Default schema for application objects | defaultSchemaName | Default schema for objects in the changelog |
| Default catalog for application objects | defaultCatalogName | Default catalog for objects in the changelog |
| Tablespace for metadata tables | liquibaseTablespaceName | Tablespace used when creating metadata tables on supporting DBMSs |

For example, a PostgreSQL database might be organized as follows:

~~~text
database: commerce
|
+-- platform_meta
|   +-- orders_liquibase_changelog
|   +-- orders_liquibase_lock
|
+-- orders
|   +-- orders
|   +-- order_items
|   +-- payments
|
+-- billing
    +-- invoices
    +-- payment_attempts
~~~

In this configuration, liquibaseSchemaName is platform_meta, while defaultSchemaName is orders. The two parameters serve different scopes. When a changeset explicitly specifies a schema or catalog for an object, the explicit setting in the changeset must be considered alongside the default configuration.

### 2.1. Choosing Manageable Table Names

Table names should clearly indicate the application or migration stream that owns them. Some useful conventions:

| Scope | History Table | Lock Table |
|---|---|---|
| An application named orders | orders_liquibase_changelog | orders_liquibase_lock |
| A billing service | billing_dbchangelog | billing_dbchangeloglock |
| A shared migration suite | platform_dbchangelog | platform_dbchangeloglock |

Agree on the following principles:

- Use one consistent naming convention across all environments.
- Use a clearly paired set of names so operators can tell the history table and lock table belong to the same stream.
- Choose short, stable names compatible with the DBMS's identifier length limits.
- Avoid SQL reserved keywords and special characters that complicate metadata queries.
- Prefer identifiers that do not require double quotes; letter casing should follow the DBMS's rules.
- Do not include environment names like dev, staging, or prod in table names if the same logical configuration promotes across environments. Table names should represent the application or migration stream.
- Document table names and schemas in operational docs, deployment configs, and privilege-granting procedures.

Metadata table names are part of the history identification configuration. Changing table names between runs can cause Liquibase to find a brand-new table with no history. Therefore, treat naming as a long-term deployment design decision.

### 2.2. Pairing History and Lock Tables

The history table and lock table should be configured together for each migration stream. If an application renames its history table yet shares another stream's lock table, two applications may end up waiting on one lock or using coordination misaligned with ownership boundaries.

For two independent applications sharing one database:

- If they jointly manage a single changelog and deployment lifecycle, they can share one metadata table pair. Changesets must have stable identifiers without collisions across files.
- If each application has its own changelog, release schedule, and ownership, use separate history and lock table pairs. This separates history and coordination scope.
- If multiple processes share one table pair, all must agree on table names, schema, catalog, and connection settings. One process using default names while another uses custom names can create two disconnected histories.

Sharing a lock table across independent streams can serialize updates and force unrelated deployments to wait on one another. Using separate lock tables per stream reduces cross-application contention while requiring administrators to monitor each metadata pair.

## 3. Selecting Schema and Catalog for Metadata Tables

### 3.1. Separating the Management Schema from Business Schemas

In a multi-schema database, a common pattern is placing metadata tables in a dedicated management schema. Example:

~~~text
database: commerce
|
+-- platform_meta
|   +-- orders_liquibase_changelog
|   +-- orders_liquibase_lock
|
+-- orders
|   +-- orders
|   +-- order_items
|   +-- payments
|
+-- billing
    +-- invoices
    +-- payment_attempts
~~~

Benefits of this layout:

- Operators locate deployment history in one standardized place.
- Read/write metadata privileges can be granted specifically to the migration account.
- Privileges to alter business schemas can be clearly separated from privileges to update history tables.
- Inventory and backup tools can include the management schema in protected scopes.
- Multiple applications can share a single management schema while each maintains its own pair of tables.

The metadata schema usually needs to be created ahead of time via provisioning or by a DBA. The account running Liquibase must hold privileges to create and manipulate both tables in that schema. Depending on the DBMS and grant model, the account may need schema usage, table creation, select, insert, update, and delete permissions.

### 3.2. Catalog and Tablespace

Some DBMSs organize databases by catalog, schema, and tablespace with distinct semantics. liquibaseCatalogName identifies the catalog storing metadata tables; liquibaseTablespaceName specifies the tablespace when supported by the DBMS and driver. These parameters complement liquibaseSchemaName.

Do not treat catalog and schema as interchangeable terms. Understand the hierarchy of your DBMS and check which catalog the database connection actually points to. In environments without separate catalogs or where the DBMS does not support tablespaces in the way Liquibase configures them, leave the corresponding parameters at system defaults.

### 3.3. Distinguishing Default Schema from Liquibase Schema

The following example illustrates placing metadata tables in platform_meta and application objects in orders:

~~~properties
liquibaseSchemaName=platform_meta
defaultSchemaName=orders
databaseChangeLogTableName=orders_liquibase_changelog
databaseChangeLogLockTableName=orders_liquibase_lock
~~~

If you only configure defaultSchemaName=orders, Liquibase uses that default schema for changelog objects when resolving schemas, while metadata tables still follow Liquibase's configured location or the connection default. If you only configure liquibaseSchemaName=platform_meta, metadata tables live in the management schema, while business objects follow whatever schema is declared in the changelog or the database default schema.

Inspect both values carefully in multi-schema environments. Omitting either setting can cause Liquibase to create metadata tables in the connection account's default schema or create business objects in an unintended schema.

## 4. Configuration in Liquibase CLI and Properties Files

### 4.1. Configuration in `liquibase.properties`

Shared parameters can be placed in a Liquibase configuration file:

~~~properties
url=jdbc:postgresql://localhost:5432/commerce
username=commerce_migrator
changeLogFile=db/changelog/db.changelog-master.yaml

liquibaseSchemaName=platform_meta
defaultSchemaName=orders
databaseChangeLogTableName=orders_liquibase_changelog
databaseChangeLogLockTableName=orders_liquibase_lock
~~~

In this example, the password is supplied separately via a secret manager or an environment variable mechanism supported by the runner/Liquibase, such as the command config environment variable LIQUIBASE_COMMAND_PASSWORD. Never store plaintext production passwords in a repository. Properties files can be split by environment or generated from secure pipeline configuration.

### 4.2. Overriding Parameters from the CLI

When testing configuration or inspecting a specific database, parameters can be passed on the command line:

~~~bash
liquibase \
  --liquibase-schema-name=platform_meta \
  --default-schema-name=orders \
  --database-changelog-table-name=orders_liquibase_changelog \
  --database-changelog-lock-table-name=orders_liquibase_lock \
  status --verbose
~~~

Once the configuration is confirmed, use the exact same parameter set with verification and deployment commands such as validate, history, update-sql, and update. Parameters must remain consistent between pre-deployment checks and actual execution.

CLI option names use kebab-case; property names in properties files typically use camelCase. Verify against your Liquibase version when rolling out new configuration, especially when upgrading CLI or plugin versions.

## 5. Configuration in Spring Boot

Spring Boot provides the spring.liquibase property group to configure Liquibase at application startup. Example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/commerce
    username: commerce_app
    password: ${DB_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
    liquibase-schema: platform_meta
    default-schema: orders
    database-change-log-table: orders_liquibase_changelog
    database-change-log-lock-table: orders_liquibase_lock
    user: commerce_migrator
    password: ${LIQUIBASE_PASSWORD}
~~~

In this configuration:

- spring.datasource defines the application's default connection.
- spring.liquibase.change-log points to the root changelog.
- spring.liquibase.liquibase-schema selects the schema storing metadata tables.
- spring.liquibase.default-schema selects the default schema for changelog objects.
- spring.liquibase.database-change-log-table and spring.liquibase.database-change-log-lock-table specify the names of the two management tables.
- spring.liquibase.user and spring.liquibase.password can provide credentials dedicated to migrations.

Spring Boot property names must match the Spring Boot version in use. Check configuration metadata and documentation for your project's version when upgrading the framework. When using Java configuration or multiple profiles, ensure the final resolved values match across every instance.

Separating the migration account from the runtime account limits privileges. The migration account may need DDL privileges on the business schema and DML privileges on the metadata schema. The runtime account typically needs only data access required for application functionality. Do not grant metadata table-creation privileges to every runtime connection if a pipeline or dedicated migration job already handles that work.

## 6. Access Permissions and Table Creation Lifecycle

Liquibase can initialize management tables on first run if they do not exist and the account holds appropriate privileges. With a dedicated metadata schema, prepare the schema and grants before running. Permissions typically break down by phase:

| Activity | Permissions Typically Needed |
|---|---|
| Create metadata schema | Administrative or schema-creation privilege per DBMS |
| Initial creation of both metadata tables | Table-creation privilege in the metadata schema |
| Read history | SELECT on DATABASECHANGELOG |
| Write history | INSERT and necessary update privileges |
| Coordinate lock | SELECT, INSERT, UPDATE, and DELETE as required by Liquibase operations |
| Run business changesets | Corresponding DDL/DML privileges on the target schema |

Exact permissions depend on the DBMS, how Liquibase creates tables, the grant model, and changesets. Test with the exact account the pipeline or application will use. A successful run using a DBA account does not prove the production migration account has sufficient permissions.

If the metadata schema is managed by DBAs, provisioning can pre-create the schema and grant access to the migration role. If organizational policy requires pre-creating the metadata tables as well, ensure the table structure matches your Liquibase version and let Liquibase inspect/initialize history via supported workflows. Do not redesign the columns of those two tables for reporting needs.

## 7. Deployment Example with Two Applications in One Database

Suppose the commerce database hosts two independent applications: orders and billing. Each application has its own changelog, release cadence, and owning team.

Recommended configuration:

| Property | Orders | Billing |
|---|---|---|
| Metadata schema | platform_meta | platform_meta |
| History table | orders_liquibase_changelog | billing_liquibase_changelog |
| Lock table | orders_liquibase_lock | billing_liquibase_lock |
| Default schema | orders | billing |
| Migration role | orders_migrator | billing_migrator |

With this configuration, history for the two applications is isolated and locking for each stream is independent. Each migration role should be granted only the permissions needed on its respective metadata tables and application business schema.

Properties example for Orders:

~~~properties
liquibaseSchemaName=platform_meta
defaultSchemaName=orders
databaseChangeLogTableName=orders_liquibase_changelog
databaseChangeLogLockTableName=orders_liquibase_lock
~~~

Properties example for Billing:

~~~properties
liquibaseSchemaName=platform_meta
defaultSchemaName=billing
databaseChangeLogTableName=billing_liquibase_changelog
databaseChangeLogLockTableName=billing_liquibase_lock
~~~

The two configurations can run independently. If a single change must modify both schemas simultaneously, the teams must designate migration ownership and deployment order. Splitting metadata sets does not automatically create distributed transactions across applications.

If the two applications are actually one system sharing a single changelog and release pipeline, a single shared metadata set may be simpler. Base the decision on ownership boundaries, release schedules, access permissions, and operational coordination.

## 8. Changing Names or Locations of Existing Metadata Tables

Renaming metadata tables directly impacts how Liquibase recognizes history. For example, suppose a database already has DATABASECHANGELOG with many recorded changesets. A new release configures orders_liquibase_changelog. Liquibase may look up the new table, find no existing history, and treat prior changesets as unapplied. The next update risks re-running old migrations.

Therefore, never change metadata table names or schemas merely by editing a single config line in production. Plan a verified transition:

1. Identify the exact table names and schemas currently used by every process.
2. Stop or coordinate migration processes so no update currently holds a lock.
3. Back up the database, or at minimum both metadata tables along with the structure and data needed for recovery.
4. Determine the migration method supported by your DBMS: rename tables, move schemas, or perform a controlled copy. Preserve all history records and required structure intact.
5. Handle the lock table too. Verify no active lock remains before moving; keep lock state consistent and verify the new locking mechanism.
6. Update configuration synchronously across CLI, Spring Boot, pipelines, operational jobs, and any instance capable of running Liquibase.
7. Run history, status --verbose, and validate with the new configuration. Cross-check row counts and history contents against the backup or original source.
8. Run update-sql to review the changesets Liquibase expects to run. If the output unexpectedly lists all old history as pending, stop and investigate metadata configuration.
9. After validating in a test environment, deploy within an approved change window and retain evidence.

Do not create a blank new metadata table and use changelogSync to mask lost history. changelogSync is appropriate only for baseline workflows after verifying schema and corresponding content. It is not a substitute for migrating history data from the old table.

If compatibility must be maintained during transition, clearly define which configuration version is allowed to run and prevent two processes from updating one database using two different table name sets.

## 9. Verifying Table Location and Names After Configuration

After configuring, verify using both Liquibase and the DBMS catalog. On PostgreSQL, check table existence and placement with:

~~~sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_name IN (
    'orders_liquibase_changelog',
    'orders_liquibase_lock'
)
ORDER BY table_schema, table_name;
~~~

Inspect a portion of history to confirm Liquibase writes to the expected table:

~~~sql
SELECT id, author, filename, dateexecuted, orderexecuted, exectype
FROM platform_meta.orders_liquibase_changelog
ORDER BY orderexecuted;
~~~

Check lock state using a read-only query:

~~~sql
SELECT *
FROM platform_meta.orders_liquibase_lock;
~~~

Lock table column names and data types may vary by Liquibase version and DBMS. Using SELECT * in inspection examples reveals the actual structure; lock administration operations should go through supported Liquibase mechanisms.

After confirming physical placement, run verification commands using the exact deployment configuration:

~~~bash
liquibase validate
liquibase history
liquibase status --verbose
liquibase update-sql
~~~

Results should confirm Liquibase finds the expected history, does not create an unintended duplicate set of metadata tables, and does not treat old changesets as pending. update-sql previews impact; execute update only after reviewing and confirming the target database.

### 9.1. Checking by DBMS

Catalog queries differ across database management systems:

| DBMS | Common Metadata Source | What to Confirm |
|---|---|---|
| PostgreSQL | information_schema.tables, pg_catalog | Schema, table name, owner, and privileges |
| MySQL | information_schema.tables | Database/catalog and table name |
| Oracle | USER_TABLES, ALL_TABLES, DBA_TABLES | Owner/schema, table name, and visibility privileges |
| SQL Server | sys.tables, sys.schemas | Schema, table name, and owning principal/permissions |

Default names and case-folding behavior depend on the DBMS. When configuring quoted identifiers or names with special characters, check how Liquibase generates statements and how the catalog stores names.

## 10. Common Configuration Errors and Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| Liquibase creates DATABASECHANGELOG in an unintended schema | Missing liquibaseSchemaName or connection uses a different default schema | Check URL, user, current schema, and metadata configuration |
| Liquibase reports missing history table and creates a new one | Inconsistent table name or schema across runs | Compare CLI flags, properties, Spring profiles, and pipeline config |
| Old changesets suddenly appear pending en masse | Liquibase is reading a new/empty history table | Halt update; locate the original history table and verify configuration |
| Permission error when initializing tables | Migration role lacks privileges to create tables or operate in metadata schema | Check schema permissions, owner, and grants |
| Permission error on subsequent runs | Account can create tables but lacks read/write history or lock permissions | Check SELECT/INSERT/UPDATE/DELETE and effective privileges |
| Two applications wait long on locks | Shared lock table or another process currently running migrations | Identify lock holder, wait timeout, and stream boundaries |
| Duplicate metadata tables created across multiple schemas | Processes connect with different users/schemas or inconsistent settings | Inspect catalog, schema, and effective configuration per process |
| Table name rejected by DBMS | Name too long, SQL keyword, casing rules, or identifier quoting | Pick simpler names, check DBMS limits, and query the catalog |

When encountering lock errors, inspect the lock holder and deployment logs first. Never manually set LOCKED=false, delete the lock row, or drop the lock table while a migration might still be running. If a lock was genuinely orphaned after an abnormal process exit, use the release-locks command per Liquibase guidance only after confirming no update process is active.

## 11. Operational Principles for Multiple Environments and CI/CD

Metadata configuration should be managed as part of versioned migration configuration. Dev, test, staging, and production should follow the same table-naming and schema conventions within a given logical database architecture; URLs, credentials, and business schemas may vary by environment.

In a pipeline:

1. Load connection settings and metadata table names from a controlled configuration source.
2. Confirm the target database, catalog, metadata schema, and business schema.
3. Run validate, history, and status --verbose with the exact parameters that will be used for migration.
4. Review update-sql and confirm pending changesets match the release.
5. Run migrations from one designated job or process.
6. Confirm the history table updated in the right schema and the lock was released.
7. Archive logs, changelog version, and environment metadata for auditability.

With multi-replica Spring Boot deployments, if every instance has Liquibase enabled, all must receive identical table names and metadata placement. Liquibase locking helps coordinate, though centralizing migrations into a dedicated deployment step generally makes privileges and history easier to control. If the pipeline already runs migrations before application startup, consider disabling automatic Liquibase execution in runtime instances per project configuration.

Do not use different table names per random run or per host name. Do not allow production profiles and production pipelines to use different metadata configurations. If a name/schema change is necessary, manage it as a dedicated operational migration with backups, a cutover window, and verification steps.

## 12. Checklist Before Deploying Configuration to Production

- [ ] History table and lock table names are standardized and documented.
- [ ] Both tables are placed in the expected schema/catalog.
- [ ] liquibaseSchemaName and defaultSchemaName are clearly distinguished by purpose.
- [ ] CLI, Spring Boot, and CI/CD processes use the exact same metadata parameters.
- [ ] Metadata schema already exists or has a controlled creation process.
- [ ] Migration role holds sufficient privileges on both metadata and business schemas.
- [ ] Runtime role holds only permissions needed by the application.
- [ ] Table names comply with DBMS identifier limits and casing rules.
- [ ] history, status --verbose, and validate return expected results on the target database.
- [ ] update-sql does not show re-execution of already-deployed changesets.
- [ ] Lock table no longer holds an active lock after normal migration completion.
- [ ] Backups and recovery procedures are ready before renaming or moving metadata tables.
- [ ] Logs and verification evidence are archived alongside the changelog version.

## 13. Conclusion

The names and locations of **DATABASECHANGELOG** and **DATABASECHANGELOGLOCK** determine where Liquibase stores history and coordinates updates. Choose stable names aligned with the application or migration stream, place tables in an appropriate management schema, and explicitly configure liquibaseSchemaName, liquibaseCatalogName, databaseChangeLogTableName, and databaseChangeLogLockTableName.

At the same time, keep the metadata schema concept separate from defaultSchemaName for business objects. Any change to names or placement of tables with existing history must undergo a verified transition, be updated synchronously across CLI, Spring Boot, and CI/CD, and be re-confirmed via Liquibase history and the database catalog.
