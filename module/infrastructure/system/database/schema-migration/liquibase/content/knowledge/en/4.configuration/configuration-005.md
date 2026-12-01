# Distinguishing Catalog, Default Schema, and Tracking Schema

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, catalog and schema configuration determines how Liquibase locates objects inside a database. Three concepts must be kept distinct: **catalog**, **default schema**, and **Liquibase tracking table schema**. They are related but do not play the same role: the catalog defines the database scope as modeled by the DBMS; the default schema is where Liquibase looks up or creates application objects when a changeset omits an explicit schema; and the tracking schema is where Liquibase records migration history and its coordination lock.

Misconfiguring these values can cause migrations to create tables in the wrong place, prevent the application from finding its tables, cause Liquibase to create a brand-new history set and re-run changesets, or cause inconsistent schema management across environments. This lesson explains how to distinguish, configure, and verify those three locations when running Liquibase standalone or integrated with Spring Boot and CI/CD.

## 1. Catalog and Schema Are Two Different Levels of Scoping

A database management system typically organizes objects in multiple tiers. Catalog and schema are two common terms in SQL/JDBC metadata, though their exact meanings depend on the DBMS.

A common hierarchy can be pictured as follows:

~~~text
Database server
└── Catalog (typically corresponds to a database)
    └── Schema (namespace within the catalog)
        ├── Table
        ├── View
        ├── Sequence
        └── Stored procedure
~~~

For example, a sales system might have a catalog named **orders** and schemas **sales**, **inventory**, and **audit**. The **customer** table could reside in **orders.sales**, while an event-log table resides in **orders.audit**. When writing fully qualified names, a DBMS may use syntax such as **catalog.schema.table**, though separators, casing rules, and cross-catalog referencing capabilities vary across products.

A **catalog** is usually the scope containing schemas or databases. On SQL Server, a catalog typically corresponds to a database. On PostgreSQL, a connection operates within a single database; schemas are namespaces inside that database. On MySQL, the terms database and schema are largely synonymous, and JDBC typically represents the current database as the catalog. Oracle typically uses schema to refer to the set of objects owned by a user/owner; the database or service is determined by connection settings, and catalog does not act as an independent namespace like in SQL Server.

| DBMS | Common Interpretation | Example |
|---|---|---|
| PostgreSQL | Catalog is typically the database; schema is a namespace inside the database | database **orders**, schema **sales** |
| SQL Server | Catalog is typically the database; schemas group objects within the database | database **orders**, schema **sales** or **dbo** |
| MySQL | Database and schema are usually two names for the same scope; JDBC often returns the current database as catalog | database/schema **orders** |
| Oracle | Schema is typically tied to a user/owner; database/service lives at the connection layer | user/schema **SALES** in service **ORDERSDB** |

This table is a conceptual guide, not a universal name-mapping rule across all drivers. In actual configurations, rely on your DBMS, Liquibase version, JDBC driver, and how the database maps catalog/schema metadata. Never assume a schema name on one DBMS maps identically to the schema field on another DBMS.

## 2. Default Schema for Application Objects

Liquibase can create tables, columns, views, sequences, and other objects via changesets. If a changeset does not specify a schema for an object, Liquibase needs a default value to know where to execute the change.

The **defaultSchemaName** parameter supplies that default schema. The **defaultCatalogName** parameter supplies the default catalog when the DBMS and operation use catalogs. These two values direct the objects managed by the changelog; they do not specify where migration history is stored.

For example, suppose a team wants business tables to live by default in the **sales** schema inside the **orders** catalog. In Liquibase properties:

~~~properties
url=jdbc:sqlserver://localhost:1433;databaseName=orders
username=liquibase_user
password=<secret provided via environment>
defaultCatalogName=orders
defaultSchemaName=sales
~~~

In this configuration, the connection URL identifies the database the session targets. **defaultCatalogName** and **defaultSchemaName** supply defaults so Liquibase can locate objects in the changelog. Catalog names must match the DBMS's capabilities and the privileges of the connection account.

A changeset can specify the schema explicitly for important objects:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: create-customer
      author: platform
      changes:
        - createTable:
            catalogName: orders
            schemaName: sales
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(255)
                  constraints:
                    nullable: false
~~~

When a change declares **catalogName** or **schemaName**, Liquibase uses the specified scope for that change instead of falling back solely to defaults. This is useful when a single changelog manages multiple schemas, such as creating business tables in **sales** and audit tables in **audit**.

Note that catalog/schema names referenced in a changelog must already exist or be created by an appropriate step before Liquibase uses them. **defaultSchemaName** should not be treated as an instruction that automatically creates the schema. The deployment account must also hold sufficient privileges to create and alter objects at the target location.

## 3. Schema for Liquibase Tracking Tables

Liquibase stores migration history in dedicated management tables. The two most important tables are:

- **DATABASECHANGELOG**: records applied changesets, including identifier, execution timestamp, execution type, and checksum.
- **DATABASECHANGELOGLOCK**: manages a lock to prevent concurrent Liquibase processes from updating the same database in conflicting ways.

These two tables are not business tables. They are metadata that lets Liquibase know which migrations have run and whether any process currently holds update authority.

The **liquibaseSchemaName** parameter specifies the schema where Liquibase places its tracking tables. The **liquibaseCatalogName** parameter specifies the catalog holding these tables when the DBMS supports separate catalog configuration. Table names themselves can be customized using parameters such as **databaseChangeLogTableName** and **databaseChangeLogLockTableName**, though renaming them must also be managed consistently across deployments.

For example, suppose a team wants business tables in **sales** and migration history in **liquibase_meta**:

~~~properties
defaultCatalogName=orders
defaultSchemaName=sales
liquibaseCatalogName=orders
liquibaseSchemaName=liquibase_meta
~~~

Expected layout on a DBMS supporting this catalog/schema hierarchy:

~~~text
orders
├── sales
│   └── customer
└── liquibase_meta
    ├── DATABASECHANGELOG
    └── DATABASECHANGELOGLOCK
~~~

Both schemas can reside in the same catalog. Separating them clarifies permissions and avoids mixing deployment metadata with business objects. However, this is an architectural choice rather than a strict requirement. For a small application, a team may keep tracking tables and business tables in the same schema if that fits operational policy.

The tracking-table schema must be prepared before running Liquibase if the DBMS or configuration does not auto-create it. The Liquibase account must have permission to access, create, and update tables in this schema. The application runtime account may only need read/write access on the business schema and does not necessarily need permission to modify migration history tables.

## 4. Distinguishing the Settings with Operational Questions

These parameters are often confused because all of them contain the words catalog or schema. Associate each parameter with the question it answers:

| Configuration | Question | Affected Objects |
|---|---|---|
| **defaultCatalogName** | If a change omits catalog, which catalog does Liquibase use by default? | Database objects managed by changesets |
| **defaultSchemaName** | If a change omits schema, which schema does Liquibase use by default? | Tables, views, sequences, and application objects |
| **liquibaseCatalogName** | Which catalog stores Liquibase's management tables? | DATABASECHANGELOG and DATABASECHANGELOGLOCK |
| **liquibaseSchemaName** | Which schema stores Liquibase's management tables? | DATABASECHANGELOG and DATABASECHANGELOGLOCK |

If **defaultSchemaName=sales** and **liquibaseSchemaName=liquibase_meta**, a changeset creating a **customer** table without an explicit schema targets **sales.customer**, while migration history is recorded in **liquibase_meta.DATABASECHANGELOG**. Both settings can point to the same value if a team prefers a single shared schema.

Setting **liquibaseSchemaName** does not change the application's default schema. Conversely, setting **defaultSchemaName** does not move DATABASECHANGELOG into that schema automatically. When you want separate locations, both parameters must be configured.

## 5. Configuration in Liquibase CLI and Properties Files

With the Liquibase CLI, you can place these values in **liquibase.properties**:

~~~properties
url=jdbc:sqlserver://db.example.internal:1433;databaseName=orders
username=liquibase_user
password=<secret provided via environment>
defaultCatalogName=orders
defaultSchemaName=sales
liquibaseCatalogName=orders
liquibaseSchemaName=liquibase_meta
changeLogFile=db/changelog/db.changelog-master.yaml
~~~

Or pass the corresponding flags when running CLI commands:

~~~bash
liquibase \
  --default-catalog-name=orders \
  --default-schema-name=sales \
  --liquibase-catalog-name=orders \
  --liquibase-schema-name=liquibase_meta \
  update
~~~

Parameter names and configuration loading must match the Liquibase version used by your project. Do not put passwords directly into files committed to Git. Use environment variables, a CI/CD secret store, or an organization-approved credential provisioning mechanism.

If the application uses a database where catalog is not an independent level or switching catalogs within one connection is not supported, only configure catalog settings when needed and supported by the driver/DBMS. In particular, **defaultCatalogName** does not replace the connection URL, the database name in the URL, or credentials. Setting a different catalog does not open a new connection to a different database.

## 6. Configuration in Spring Boot

Spring Boot provides common Liquibase properties to set the changelog, default schema, and tracking schema. Example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/orders
    username: app_user
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
    default-schema: sales
    liquibase-schema: liquibase_meta
~~~

In this example:

- **spring.liquibase.default-schema** sets the default schema for changelog changes.
- **spring.liquibase.liquibase-schema** sets the schema storing DATABASECHANGELOG and DATABASECHANGELOGLOCK.
- **spring.datasource.url** identifies the database the application connects to; in this PostgreSQL example, it connects to the **orders** database.

Spring Boot property names may differ in formatting from Liquibase CLI option names. Do not assume every **defaultCatalogName** or **liquibaseCatalogName** parameter has a matching **spring.liquibase.*** property across all Spring Boot versions. If you need to configure catalog settings, check the configuration metadata for your exact Spring Boot/Liquibase versions and pass parameters through a mechanism supported by that version.

In multi-stage environments, schema names can be placed in profiles or externalized configuration:

~~~yaml
spring:
  liquibase:
    default-schema: sales
    liquibase-schema: liquibase_meta
~~~

The default values above fit the illustrative example. Development, staging, and production may use different schema names per organizational conventions, provided all configurations point to the right database and the right existing history objects.

## 7. Impact of Default Schema in Raw SQL and Account Privileges

Distinguish how Liquibase locates objects in structured changes from how the database resolves names inside plain SQL statements.

For changes with schema/catalog attributes, Liquibase has metadata to create objects at the specified or default location. Inside a changeset using **sql** or **sqlFile**, however, an SQL statement may contain an unqualified table name:

~~~sql
UPDATE customer
SET status = 'ACTIVE'
WHERE status IS NULL;
~~~

The name **customer** is not resolved identically across all databases. A database may rely on the user's default schema, session search path, or session configuration to resolve the table. Thus, setting **defaultSchemaName** in Liquibase should not be assumed to rewrite every unqualified identifier inside arbitrary SQL into a schema-qualified name.

For critical SQL or multi-schema changelogs, explicitly qualify schema names using your DBMS syntax:

~~~sql
UPDATE sales.customer
SET status = 'ACTIVE'
WHERE status IS NULL;
~~~

This is a common syntax example and must be adapted to your target DBMS and identifier rules.

Access permissions also need to be evaluated separately for both locations:

- On the business schema, Liquibase needs privileges to create or alter objects managed by changesets.
- On the metadata schema, Liquibase needs privileges to read, create, and update the tracking and lock tables.
- The runtime application should receive only the permissions needed for business operations; it should not receive schema administration privileges or permission to edit migration history unless required.

If your team uses a deployment account separate from the application runtime account, confirm both accounts hold the exact permissions needed on their respective schemas. Avoid fixing permission errors by granting broad database-wide administrative privileges.

## 8. DBMS Differences and Common Pitfalls

### PostgreSQL

PostgreSQL organizes schemas inside a database. One connection works against one database at a time; schemas like **public**, **sales**, or **liquibase_meta** are namespaces inside that database. You can use **defaultSchemaName** to direct application objects and **liquibaseSchemaName** to isolate tracking tables. Ensure the metadata schema exists and the Liquibase user has appropriate privileges. Additionally, the session **search_path** can affect how the database resolves unqualified names in SQL.

### SQL Server

SQL Server distinguishes databases (catalogs) from schemas. A database can contain schemas such as **dbo**, **sales**, and **audit**. Connection accounts typically have a default database and users have a default schema; Liquibase configuration must align with the database in the JDBC URL. Setting **defaultSchemaName=sales** does not automatically create the **sales** schema or grant permissions to the user.

### MySQL

MySQL generally treats database and schema as equivalent. The JDBC driver may represent the current database as a catalog rather than a schema. Therefore, when configuring **defaultCatalogName** or **defaultSchemaName**, verify the behavior of your Liquibase version and driver. Do not copy SQL Server or PostgreSQL settings to MySQL without verifying how they map.

### Oracle

In Oracle, a schema is typically tied to the user owning the objects. The schema name may match the username, and the deployment user needs appropriate privileges to create objects in its own schema or another schema. The database/service is defined by the connection configuration; do not treat **liquibaseSchemaName** as a service or database name. Check owner and grant rules when separating the application schema from the metadata schema.

Common operational errors:

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Business tables appear in public or dbo instead of the expected schema | defaultSchemaName not set, configuration not loaded, or SQL uses unqualified names | Check effective configuration, change schemaName attributes, and session default schema |
| DATABASECHANGELOG created in a different schema | liquibaseSchemaName not set or parameter not applied | Query metadata to locate the actual tracking tables |
| Liquibase reports missing history table and creates a new one elsewhere | Tracking location setting differs from where existing history lives | Verify catalog/schema and environment configuration before update |
| Migration fails due to lack of permissions | Liquibase user lacks privileges on business or metadata schema | Check grants separately for each schema |
| Works in development but creates tables in the wrong place in production | Different defaults, default user, or search_path | Compare URLs, Liquibase settings, and account privileges across environments |

## 9. Moving Tracking Tables Requires Preserving History

A major risk is changing **liquibaseSchemaName** after a project has already been deployed. Suppose history currently lives in **public.DATABASECHANGELOG**, while a new configuration switches to **liquibase_meta**. If Liquibase does not find the history table at the new location, it may treat the database as uninitialized and attempt to create a new set of tracking tables. When update runs, previously applied changesets may be treated as unrun, causing object-already-exists errors or duplicate data processing.

Therefore, moving the tracking tables must be treated as a planned operational change:

1. Identify the exact catalog/schema currently holding DATABASECHANGELOG and DATABASECHANGELOGLOCK.
2. Back up the database, or at minimum ensure a recoverable backup of the metadata tables.
3. Verify the Liquibase version, current configuration, user privileges, and target location.
4. Plan how to migrate both metadata tables to the new location using your DBMS capabilities, preserving all contents and required structure.
5. Update configuration so Liquibase points to the new location.
6. Run validation and inspect history with the same artifact, then confirm Liquibase recognizes previously applied changesets as already deployed.
7. Proceed with new migrations only after history and schema state are confirmed consistent.

Do not drop the old history table just to let Liquibase recreate it in a new schema. Do not use **changelogSync** or manually edit metadata to mask the fact that Liquibase is pointing to the wrong location. When multiple environments exist, rehearse the relocation procedure on a database copy before applying it to shared environments.

## 10. Multiple Schemas, Multi-Tenant, and Multiple Environments

A single database can contain multiple schemas serving different business domains. If one Liquibase execution manages multiple schemas, changesets must clearly specify which schema each object belongs to. You can set a default for the primary schema and specify explicit schemas for special changes. What matters is that every change has a clear scope, avoiding reliance on implicit default schemas that differ across environments.

In a multi-tenant model where each tenant has its own schema, you must decide how migration history is tracked. If tenants have independent update lifecycles, each tenant typically needs a corresponding history scope, such as its own DATABASECHANGELOG tables inside the tenant schema or a metadata strategy designed to distinguish tenants clearly. If multiple tenants share one history table where a changeset is recorded only once, Liquibase may not apply the same changeset to the remaining schemas as intended. Never share a single history without clearly defining the execution model.

In CI/CD, the same changelog artifact should be deployed sequentially across environments. Each environment may configure catalog/schema per its conventions, but must ensure:

- Connection settings point to the right database.
- The default schema for business objects is clearly defined.
- The metadata schema/catalog points to the existing history tables.
- The migration account has sufficient privileges in both locations.
- Verification steps confirm tables are created in the right schema and history is recorded in the right place.
- Multiple Liquibase processes are not racing to update the same database.

Environment-specific configuration should be managed via profiles, environment variables, or the deployment platform's secret/config store. Avoid modifying changelogs per environment solely to swap schema locations; use configuration and deployment parameters to keep migration content identical and traceable.

## 11. Configuration Verification Workflow

Before running update on a shared database, verify configuration in this order:

1. **Verify connection:** inspect the JDBC URL, database/service, user, and driver. Ensure the configured catalog is reachable from that connection.
2. **Verify business schema:** confirm the default schema exists, has the exact name, and the Liquibase user holds the necessary privileges.
3. **Verify metadata schema:** inspect the current location of DATABASECHANGELOG and DATABASECHANGELOGLOCK; if not yet created, confirm the target schema and table-creation privileges.
4. **Verify effective configuration:** inspect properties files, CLI arguments, environment variables, and Spring Boot properties to know which values are actually loaded.
5. **Preview SQL:** run **update-sql** with the exact configuration against the target database to inspect the statements Liquibase will execute.
6. **Check status:** run **status --verbose** and **validate**; confirm Liquibase recognizes existing history and lists only expected changesets.
7. **Test:** run against both a fresh database and a copy of a database with existing history to verify both initial installation and upgrades.

Example set of CLI verification commands:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

These commands must use the exact same connection and catalog/schema settings as the real deployment. **update-sql** previews the SQL but does not replace checking privileges, DBMS compatibility, or testing against a database copy.

For DBMSs supporting information schema, you can query metadata to locate the tracking tables. Adapt the general example below for your database:

~~~sql
SELECT
    TABLE_CATALOG,
    TABLE_SCHEMA,
    TABLE_NAME
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_NAME IN (
    'DATABASECHANGELOG',
    'DATABASECHANGELOGLOCK'
);
~~~

Some DBMSs do not expose identical columns in INFORMATION_SCHEMA or use proprietary metadata views. Use the appropriate catalog view, such as system views for SQL Server, PostgreSQL, or Oracle. The goal is to confirm which catalog/schema actually holds the history and lock tables, rather than relying solely on declared configuration.

## 12. Pre-Release Checklist

Before introducing a Liquibase configuration into a new environment or changing metadata locations, confirm:

- Catalog and schema are distinguished accurately for your DBMS and JDBC driver.
- Database/service is identified in the connection URL and the scope represented by catalog is understood.
- defaultCatalogName/defaultSchemaName are configured for application objects where needed.
- liquibaseCatalogName/liquibaseSchemaName are configured for DATABASECHANGELOG and DATABASECHANGELOGLOCK when separating locations.
- Spring Boot properties have been verified as supported in your project's exact version.
- Target schemas already exist and the Liquibase user holds appropriate privileges.
- Raw SQL inside changesets has been reviewed to avoid unintended reliance on search_path or a user's default schema.
- Verified that Liquibase recognizes existing history properly, especially when changing the tracking table schema.
- Tested both fresh database creation and upgrades, and previewed the generated SQL.

Catalog, default schema, and tracking schema solve three distinct scoping needs during migration execution. When configured clearly, Liquibase creates application objects in the right place, stores history in a separately governed location, and maintains consistent behavior across environments. This is the foundation for controlling schema and data changes, coordinating migrations with Spring Boot or CI/CD, and preserving long-term deployment history.
