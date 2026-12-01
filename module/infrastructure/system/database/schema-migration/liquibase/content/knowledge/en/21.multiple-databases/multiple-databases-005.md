# Managing Multiple Schemas and Catalogs in One Application

## 1. The Multiple Schemas and Catalogs Problem

An enterprise application may operate across multiple schemas within the same database, or connect to multiple distinct databases/catalogs. For example, a sales platform might have a `sales` schema holding orders, a `crm` schema holding customers, and an `audit` schema storing history; an integration application might connect simultaneously to a `billing` catalog and a `reporting` catalog. In multi-tenant environments, each customer may even receive its own dedicated schema or database.

These models look similar from the application perspective, yet they differ in connections, permissions, migration history, and transaction boundaries. If you merely swap schema names in a changelog without defining the scope of `DATABASECHANGELOG`, a changeset might execute only for the first tenant and be skipped by Liquibase for all remaining tenants. If the wrong datasource is used, a migration can modify a different database than the one the service expects.

This lesson belongs to the **Multiple Databases** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module teaches how to manage schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on organizing multiple schemas/catalogs in one application so every change hits the right target, records in the right history, and obeys dependency order.

After this lesson, you should be able to:

1. Distinguish databases/catalogs from schemas and understand differences across DBMSs.
2. Choose a Liquibase model for multiple schemas in one database or multiple catalogs/databases.
3. Configure default schemas/catalogs and specify schemas/catalogs per change.
4. Design `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` scoping matched to the deployment unit.
5. Manage schema-per-tenant, dedicated datasources, and multiple Liquibase instances.
6. Control dependencies, permissions, rollbacks, deployment order, and per-target testing.

## 2. Distinguishing Database, Catalog, and Schema

The terms catalog and schema do not share the same physical meaning across all database management systems. Identify your DBMS's model rather than guessing from Liquibase parameter names.

| Concept | General Meaning | Example |
|---|---|---|
| Database | Database unit connected to or administered independently per DBMS | appdb, billingdb |
| Catalog | Container/namespace for database objects as represented by the DBMS | Some DBMSs map catalog to database |
| Schema | Namespace grouping tables, views, sequences, functions, and other objects | sales, crm, audit |
| Object | Concrete component inside a namespace | sales.orders, crm.customer |

### 2.1. Interpretation by DBMS

| DBMS | Common Organization | Deployment Notes |
|---|---|---|
| PostgreSQL | One connection targets one database; each database contains multiple schemas | Cannot switch to another database via schemaName alone; schema is a namespace inside a database |
| SQL Server | One server hosts multiple databases; each database contains multiple schemas | Three-part names like database.schema.object appear in some queries, but cross-database DDL and permissions have special rules |
| MySQL | The terms database and schema are often used nearly synonymously | Database name generally acts as namespace; do not apply the PostgreSQL model directly |
| Oracle | Schema is tied to a database user/owner | Schemas are typically managed as owner namespaces; privileges and synonyms play major roles |

In Liquibase, `defaultCatalogName`, `defaultSchemaName`, `catalogName`, and `schemaName` specify where objects are created or looked up. However, `catalogName` is not a portable way to switch a JDBC connection to an independent database. To manage another database, you normally need a matching connection and Liquibase instance for that database.

### 2.2. Three Common Architectural Models

**Model A — multiple schemas, one database:** one application connects to one database and manages namespaces such as `sales`, `crm`, and `audit`. A single Liquibase instance can manage multiple schemas if permissions and the DBMS allow it; each change must specify the right schema.

**Model B — multiple catalogs/databases:** one application uses multiple datasources, each connecting to a distinct database. Each database typically requires its own Liquibase instance and migration history.

**Model C — schema-per-tenant or database-per-tenant:** one codebase deploys the same changelog across many tenants. Each tenant needs an explicit strategy for history, locking, parameters, and progress tracking so migrations are neither skipped nor misdirected.

Do not force all three models into one generic configuration. They differ in connection boundaries, transactionality, permissions, and rollback units.

## 3. Choosing a Migration Management Unit

Before writing changelogs, answer: what scope of state is a single Liquibase update responsible for advancing to the target version?

| Migration Unit | Appropriate Model | Governance Question |
|---|---|---|
| Entire database | Multiple schemas sharing one lifecycle and synchronized releases | Can one history accurately represent all objects? |
| Per schema | Independent schemas or tenants upgraded separately | Are history and lock tables isolated per schema? |
| Per catalog/database | Databases with dedicated datasources, permissions, and release schedules | Does each database have its own Liquibase instance and config/artifacts? |
| Group of linked schemas | One service owning several interdependent schemas | How are ordering and cross-schema consistency coordinated? |

A migration unit must define:

- A clearly identified connection target.
- A managed schema/catalog scope.
- An explainable changeset history.
- An appropriate locking and coordination mechanism.
- A minimal set of parameters and least-privilege grants.
- A tested rollback/forward-fix procedure.

Without defining this unit, teams risk creating changesets without knowing which schemas ran them, or pipelines reporting green while some tenants remain un-upgraded.

## 4. Managing Multiple Schemas in a Single Database

When multiple schemas live in the same database and a single Liquibase connection has privileges to access them, they can be managed in one changelog. Specify `schemaName` explicitly for objects outside the default schema.

YAML example creating two tables in two schemas:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-sales-order
      author: platform
      changes:
        - createTable:
            schemaName: sales
            tableName: orders
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: customer_id
                  type: bigint

  - changeSet:
      id: 002-create-crm-customer
      author: platform
      changes:
        - createTable:
            schemaName: crm
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: display_name
                  type: varchar(200)
~~~

This example assumes both schemas already exist, the migration user has table creation privileges, and the DBMS supports this layout. If schemas do not exist yet, create them with suitable change types or separate provisioning before creating tables.

### 4.1. Specify Schema on Every Necessary Change

Do not specify `schemaName` only on `createTable` and forget subsequent changesets. Change types such as `addColumn`, `createIndex`, `addForeignKeyConstraint`, `dropTable`, or `sql` may also need the corresponding schema. For example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-add-order-index
      author: platform
      changes:
        - createIndex:
            schemaName: sales
            tableName: orders
            indexName: idx_orders_customer
            columns:
              - column:
                  name: customer_id
~~~

For cross-schema foreign keys within the same database, specify both child and referenced table schemas if supported by the DBMS:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 004-add-sales-crm-foreign-key
      author: platform
      changes:
        - addForeignKeyConstraint:
            baseTableSchemaName: sales
            baseTableName: orders
            baseColumnNames: customer_id
            referencedTableSchemaName: crm
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_orders_customer
~~~

This applies to two schemas in the same database with compatible key types. Cross-schema reference support, permissions, and syntax depend on the DBMS. Never assume specifying `schemaName` allows foreign keys to reference across independent databases/catalogs.

### 4.2. defaultSchemaName Is Only a Default

`defaultSchemaName` specifies the default schema Liquibase uses when a change omits an explicit schema. It does not force objects into that schema if another schema is explicitly declared, nor does it substitute for verifying the connection's actual schema.

Illustrative CLI example:

~~~bash
liquibase \
  --url=jdbc:postgresql://db-host:5432/appdb \
  --default-schema-name=sales \
  --changelog-file=db/changelog/master.yaml \
  update
~~~

Flags and spelling depend on CLI version. If a changeset must create objects in `crm`, declare `schemaName: crm` explicitly. That avoids relying on `search_path` or default settings that might accidentally vary across environments.

### 4.3. defaultCatalogName and catalogName

`defaultCatalogName` serves an analogous role for default catalogs when both the DBMS and Liquibase support the concept. `catalogName` on a change identifies an object's catalog. However:

- Not all DBMSs distinguish catalogs and schemas in the same way.
- Not all change types support identical catalog attributes.
- Setting `catalogName` does not automatically open a new connection or validate that the target database is right.
- Some DBMSs restrict cross-database DDL or require elevated privileges.

In PostgreSQL, a JDBC connection is bound to one database; managing another database normally requires a separate connection. In SQL Server, cross-database naming may appear in queries, but that does not make all DDL and transactions portable. In MySQL, database/schema terminology differs from PostgreSQL.

## 5. Managing DATABASECHANGELOG with Multiple Schemas

This is the single most critical design point when sharing one changelog across multiple schemas.

Liquibase records executed changesets in `DATABASECHANGELOG`. An entry is primarily identified by the combination of `id`, `author`, and changelog path (`filename` or configured `logicalFilePath`). If one history table is shared across multiple schemas, a changeset with the same identity is recorded once.

### 5.1. Shared History for Linked Schemas

Suppose a release always updates both `sales` and `crm` as one unit. A shared `DATABASECHANGELOG` can fit well:

- One changeset creates `sales.orders`.
- One changeset creates `crm.customer`.
- One changeset adds the FK from `sales.orders` to `crm.customer`.

Liquibase records changesets sequentially in a single history table. On future updates, those changesets do not re-run simply because another schema was touched. This behavior is right when the deployment unit is the entire schema group.

The requirement is that the pipeline verifies all objects within the release scope reached the expected state. If a changeset partially executes due to a DBMS error without full rollback, history and physical objects can drift; investigate before retrying.

### 5.2. Separate History per Schema or Tenant

If each tenant owns an independent schema upgraded separately, sharing one `DATABASECHANGELOG` causes a logic bug:

1. Run the changelog for tenant A; changeset 001 creates `orders` in schema A and is recorded in the shared history.
2. Run the same changelog for tenant B while still pointing to that shared history.
3. Liquibase sees changeset 001 already ran and skips it; `orders` in schema B is never created.

The solution is isolating history per independent deployment unit—for example, placing `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` inside each tenant's schema, or using dedicated history tables in an administrative schema. Each run must point to that tenant's history.

History configuration parameters typically cover the Liquibase metadata schema and table names, such as `liquibaseSchemaName` and changelog/lock table names. Exact parameter names vary by CLI version, API, or Spring Boot integration; check the documentation for your project's exact version.

### 5.3. Do Not Confuse Object Schema with History Table Schema

`defaultSchemaName` controls the default schema for application objects. `liquibaseSchemaName` controls where Liquibase metadata tables reside in supported DBMSs/integrations. They serve distinct purposes.

For example, suppose a tenant owns schema `tenant_a`, while history lives in an admin schema `migration_control`. If all tenants share the exact same `DATABASECHANGELOG` table in `migration_control`, changesets with identical identities are still recorded only once. Changing `defaultSchemaName` to `tenant_a` alone does not isolate history.

If each tenant must track progress independently, separate history identity/scope explicitly: use a per-tenant metadata schema or controlled per-tenant history table names. Never mutate changeset contents arbitrarily just to generate distinct identities.

### 5.4. DATABASECHANGELOGLOCK Also Needs Proper Scoping

`DATABASECHANGELOGLOCK` coordinates Liquibase processes sharing the same lock table. When tenants have independent histories, decide whether lock tables should also be per-tenant or shared to serialize runs. Per-tenant locks allow concurrent runs but can raise DBMS load; a shared lock reduces contention yet makes tenants wait on one another.

Never treat Liquibase's lock as a business lock. It does not stop applications or DBAs from altering schemas/data outside the migration pipeline.

## 6. Schema-per-Tenant: Deploying One Changelog Across Tenants

In a schema-per-tenant architecture, each tenant has its own schema sharing a common structure. Example:

~~~text
appdb
  ├── tenant_001
  │     ├── customer
  │     └── orders
  ├── tenant_002
  │     ├── customer
  │     └── orders
  └── tenant_003
        ├── customer
        └── orders
~~~

The application selects a schema based on the active tenant, while migrations must roll out across every schema. One approach runs the same changelog repeatedly, each run configured with:

- `defaultSchemaName` matching the tenant.
- `liquibaseSchemaName` matching the tenant or an isolated metadata scope.
- A valid datasource/database connection.
- Defined contexts/labels/filters.
- Independent changeset history tracking which tenants upgraded.

### 6.1. Changelog with a Schema Parameter

YAML example using a property:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-create-orders
      author: platform
      changes:
        - createTable:
            schemaName: ${tenant.schema}
            tableName: orders
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: created_at
                  type: timestamp
~~~

The pipeline supplies `tenant.schema` per tenant, such as `tenant_001`. Verify property precedence rules for your Liquibase version and configuration sources; values passed via CLI or integrations may override changelog defaults.

Accept schema names only from a controlled registry or deployment configuration. Never pass arbitrary user/request input into changelog identifiers. Validate that the schema name is valid, belongs to the tenant, and contains no unexpected quoting or SQL syntax.

### 6.2. Per-Tenant Execution Loop

The workflow can be represented as:

~~~text
Fetch approved tenant list
             |
             v
Resolve tenant schema + history table
             |
             v
Verify connection, permissions, and preconditions
             |
             v
Validate + status + SQL preview
             |
             v
Run Liquibase update for tenant
             |
             v
Verify objects + DATABASECHANGELOG
             |
             v
Record success/failure checkpoint
             |
             v
Move to next tenant
~~~

You do not have to upgrade all tenants simultaneously. At large scale, deploy in batches or canaries while monitoring locks, CPU, I/O, replication lag, and application errors. Maintain clear per-tenant progress states so runs can resume cleanly after a single tenant fails.

### 6.3. Concurrency Limits

Running 100 tenants in parallel does not make migrations finish 100x faster. All schemas still share CPU, I/O, buffer pools, WAL/redo logs, storage, and connection pools on one database server. Concurrent DDL can contend on metadata locks and resources, degrading core service traffic.

Choose concurrency based on load testing and operational limits. Start sequentially or with a small worker count, then scale up with evidence. Never share one Liquibase instance/connection to execute multiple changelogs concurrently without understanding API and locking constraints.

## 7. Multiple Catalogs/Databases: One Datasource per Independent Target

When an application connects to multiple independent databases, each database needs its own connection configuration and history scope. Example:

~~~text
Orders Service
   ├── ordersDataSource  → orders_db
   │       └── Liquibase orders
   │             ├── DATABASECHANGELOG
   │             └── DATABASECHANGELOGLOCK
   |
   └── billingDataSource → billing_db
           └── Liquibase billing
                 ├── DATABASECHANGELOG
                 └── DATABASECHANGELOGLOCK
~~~

In this architecture:

- The `orders` changelog runs exclusively against `ordersDataSource`.
- The `billing` changelog runs exclusively against `billingDataSource`.
- Each database maintains its own history.
- Credentials and permissions are provisioned separately under least privilege.
- The pipeline records per-target results; never assume two databases update atomically together.

### 7.1. A Liquibase Instance Is Not a Distributed Transaction Coordinator

Two independent databases generally cannot update inside a single transaction simply because they belong to one application. If Liquibase updates `orders_db` successfully and `billing_db` fails, the actual state is:

- Orders is on the new version.
- Billing remains on the old version.
- The application may need compatibility mode while recovering.

Never assume Liquibase will roll back the first database when the second fails. Design dependencies and deployment sequencing explicitly, or use backward-compatible/forward-fix patterns.

### 7.2. Spring Boot Configuration with Multiple Liquibase Beans

In Spring Boot, one datasource is normally paired with one Liquibase configuration. With multiple datasources, define separate `SpringLiquibase` beans or the version-appropriate integration pattern:

~~~java
@Bean
SpringLiquibase ordersLiquibase(
        @Qualifier("ordersDataSource") DataSource dataSource) {
    SpringLiquibase liquibase = new SpringLiquibase();
    liquibase.setDataSource(dataSource);
    liquibase.setChangeLog("classpath:/db/changelog/orders-master.yaml");
    liquibase.setDefaultSchema("orders");
    liquibase.setLiquibaseSchema("orders");
    return liquibase;
}

@Bean
SpringLiquibase billingLiquibase(
        @Qualifier("billingDataSource") DataSource dataSource) {
    SpringLiquibase liquibase = new SpringLiquibase();
    liquibase.setDataSource(dataSource);
    liquibase.setChangeLog("classpath:/db/changelog/billing-master.yaml");
    liquibase.setDefaultSchema("billing");
    liquibase.setLiquibaseSchema("billing");
    return liquibase;
}
~~~

This illustrates the `SpringLiquibase` API and binding separate datasources/changelogs. Constructors, setters, bean lifecycle, and `LiquibaseProperties` binding can change across Spring Boot/Liquibase versions. Check the exact dependency API in use, annotate `@Qualifier` explicitly, and prevent auto-configuration from creating an unintended extra Liquibase bean.

If the two Liquibase beans have deployment ordering dependencies, coordinate order explicitly—for example, via a dedicated migration job or application context ordering. Never rely on incidental bean initialization order.

### 7.3. Separate Credential Configuration

The orders migration user does not need DDL permissions on `billing_db`. Likewise, the billing migration user should not be able to alter the `orders` schema unnecessarily. Separating credentials helps:

- Limit blast radius if a datasource is misconfigured.
- Audit changesets cleanly by owner.
- Eliminate excessive privileges.
- Clarify which service owns which objects.

Never hardcode passwords or secrets in changelogs, source code, or logs. Use a secret manager or the platform's secure configuration mechanism.

## 8. Cross-Schema and Cross-Catalog Dependencies

Dependencies between two schemas in the same database can often be expressed via schema-qualified objects and FKs/views depending on the DBMS. Dependencies across two independent catalogs/databases are far trickier:

- A DBMS may permit cross-database queries while disallowing cross-database FKs.
- A DBMS may use database links, synonyms, or linked servers with specialized permissions and syntax.
- A change in database A may depend on database B already being ready.
- There is no atomic transaction guarantee between two Liquibase instances without dedicated distributed coordination.

### 8.1. Sequencing Deployments

For example, `billing` needs to read `customer_id` owned by `orders`:

1. Ensure the schema/contract in `orders` is ready.
2. Deploy `billing` capable of reading the new format or tolerating the transitional state.
3. Run `billing` migrations once the dependency is satisfied.
4. Verify cross-database integration with application tests.
5. Remove legacy structures only after neither side depends on them.

Do not write an SQL precondition on the `billing` datasource assuming it can query the `orders` catalog when both databases are not on the same connection or the DBMS disallows cross-catalog access. In that case, the pipeline needs an external gate or a check over a dedicated connection.

### 8.2. Establish a Single Authority for Shared Objects

If multiple services share the `crm` schema, assign clear ownership for that schema's changelog. Do not allow both the orders service and billing service to define changesets managing `crm.customer` in separate histories without governance, as that leads to:

- Two `DATABASECHANGELOG` tables reflecting inconsistent states.
- One service dropping/modifying an object another service actively relies on.
- Two pipelines running concurrent DDL against the same object.
- One service's rollback breaking the other service.

A shared schema should have one authoritative migration stream or an agreed release coordination mechanism.

## 9. Distinguishing Schema-per-Tenant from Shared-Schema Multi-Tenancy

Not every multi-tenant application requires multiple schemas.

| Model | Data Layout | Migration Characteristics |
|---|---|---|
| Shared schema | All tenants share tables, separated by `tenant_id` | Single shared structure; requires tenant data isolation and tenant-scoped indexes |
| Schema-per-tenant | Each tenant has tables in its own schema | Same changelog runs multiple times with per-tenant schema parameters and history |
| Database-per-tenant | Each tenant has its own database | Per-tenant datasource/Liquibase instance or connection; independent history |

A shared schema does not run table-creation changesets per tenant; shared tables already exist once. Schema-per-tenant must guarantee every schema receives every changeset. Database-per-tenant must handle connections, credentials, histories, and concurrency per database.

Choosing a model is an architectural decision impacting backup, restore, security, operations, and cost. Never try switching from shared schema to schema-per-tenant merely by changing `defaultSchemaName`.

## 10. Controlling search_path, Default Schemas, and Identifiers

Many applications rely on default schemas or session search paths. This is convenient, yet easily hits the wrong target if connection pools reuse sessions or configurations diverge across environments.

PostgreSQL example:

~~~sql
SHOW search_path;
SELECT current_database(), current_schema();
~~~

These commands inspect the session's active database and schema. If changelog SQL states:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY
);
~~~

the target schema depends on the session `search_path`/default schema and Liquibase configuration. When targeting a specific schema, use `schemaName` in the change or DBMS-appropriate fully-qualified SQL:

~~~sql
CREATE TABLE sales.orders (
    id BIGINT PRIMARY KEY
);
~~~

Schema names and quoting must match the DBMS; the snippet above uses standard PostgreSQL syntax with lowercase names. Avoid hardcoding environment-specific schema names when a controlled property works cleanly.

### 10.1. Casing in Identifiers

PostgreSQL folds unquoted identifiers to lowercase; Oracle typically folds to uppercase; MySQL table-name rules depend on configuration and filesystem; SQL Server depends on collation. Consequently, the same schema name can be stored or resolved differently.

When managing multiple schemas:

- Adopt a consistent naming convention, typically lowercase `snake_case` where suitable.
- Avoid schemas differing solely by letter case.
- Do not embed manual quote characters inside `schemaName`/`catalogName` in changelogs.
- Inspect SQL previews and actual catalog metadata post-deployment.
- Use `objectQuotingStrategy` intentionally if quoted identifiers are required.

### 10.2. Connection Pools and Session State

Never assume every request gets a fresh session. Connection pools reuse sessions, and settings like `search_path` or active roles can persist across checkouts unless properly reset.

For applications switching schemas per tenant, enforce a safe mechanism to set and reset schema/session context, and test concurrent requests from different tenants sharing the pool. Liquibase migrations should run with dedicated connections and explicit schema targets rather than inheriting leftover session state from application traffic.

## 11. Changelog Parameters and Per-Environment Configuration

A changelog can use properties for reuse across schemas:

~~~yaml
databaseChangeLog:
  - property:
      name: app.schema
      value: sales

  - changeSet:
      id: 020-create-audit-event
      author: platform
      changes:
        - createTable:
            schemaName: ${tenant.schema}
            tableName: audit_event
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

`sales` is an illustrative default. The pipeline can supply `app.schema` per tenant or environment. Verify precedence between changelog properties, config files, environment variables, CLI flags, and Spring Boot integration for your version.

### 11.1. Do Not Confuse Schema Parameters with Database URLs

`app.schema` only substitutes a schema name inside the changelog. It never changes the database targeted by the JDBC URL. To switch from `orders_db` to `billing_db`, select the corresponding datasource/URL.

This rule is vital in multi-catalog applications: changing a schema parameter cannot turn a connection bound to `orders_db` into a connection to `billing_db`.

### 11.2. Do Not Use Context/Label in Place of Schema Isolation

Contexts and labels filter changesets by purpose or release stage. They do not create independent histories per tenant. If you run the same changesets with the same history table across multiple schemas, contexts/labels do not solve the fact that the changesets are already recorded once.

Keep responsibilities distinct:

- Property/default schema: where objects are created.
- Datasource/catalog: which database is connected.
- Context/label: which changesets are selected.
- `DATABASECHANGELOG`: which changesets are recorded in that history unit.
- `DATABASECHANGELOGLOCK`: which process currently holds the coordination lock for that history.

## 12. Preconditions to Guard the Right Target

When a changelog targets multiple schemas, preconditions should verify the exact target schema instead of relying on an ambiguous default schema.

Example checking schema and table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 030-add-audit-column
      author: platform
      preConditions:
        - onFail: HALT
        - onError: HALT
        - schemaExists:
            schemaName: ${tenant.schema}
        - tableExists:
            schemaName: ${tenant.schema}
            tableName: audit_event
      changes:
        - addColumn:
            schemaName: ${tenant.schema}
            tableName: audit_event
            columns:
              - column:
                  name: actor_id
                  type: varchar(80)
~~~

This example assumes `schemaExists` and `tableExists` preconditions are supported in your Liquibase/DBMS version. If the schema does not exist, `HALT` stops the changeset; if metadata cannot be read, `onError` also halts.

A precondition only checks state at evaluation time. It does not prevent another process from altering the object immediately afterward, does not prove object creation privileges, and does not verify all tenant schemas ran. The pipeline must iterate checks per tenant and store results.

### 12.1. Verifying the Right Catalog/Database

A `dbms` precondition confirms the engine, not the exact database/catalog. You may need DBMS-specific SQL checks or connection metadata checks in the pipeline. PostgreSQL example:

~~~sql
SELECT current_database();
~~~

Never use one generic SQL query across all DBMSs to verify catalogs. If a pipeline manages multiple datasources, validate datasource names and URLs before invoking Liquibase.

## 13. Rollbacks in Multi-Schema/Catalog Environments

Rollbacks must follow the chosen management unit:

- Multiple schemas sharing one history: rollback may revert multiple changesets spanning schemas in that unit.
- Independent per-tenant histories: rolling back tenant A does not automatically roll back tenant B.
- Multiple catalogs with separate Liquibase instances: rolling back each database is an independent operation requiring ordered coordination.

### 13.1. Avoid Rolling Back One Schema and Breaking a Dependent Schema

If `sales.orders` has an FK referencing `crm.customer`, rolling back a change in `crm` can break `sales`'s dependency. Before rolling back, map the dependency graph and sequence steps:

1. Stop or drain application traffic relying on objects about to be removed.
2. Drop dependent FKs/views/triggers in child schemas if required by the plan.
3. Roll back objects in the parent schema.
4. Verify data, catalogs, and application health.

Never assume rollback order is simply reverse file order; inspect actual executed changesets and dependencies created afterward.

### 13.2. Multiple Databases Have No Shared Atomic Rollback

Suppose `orders_db` rolls back cleanly while `billing_db` rollback fails. The two databases now sit in mismatched states. The application must safely tolerate the intermediate state, or affected features must be paused during recovery.

For data transformations, DDL rollback does not restore data. Plan backups, mappings, forward fixes, or restores. Never treat a Liquibase tag as a synchronized point-in-time snapshot across multiple databases.

## 14. Testing and Verification per Target

A changelog spanning multiple schemas/catalogs must be verified for each execution profile:

| Check | One Database, Multiple Schemas | Multiple Databases/Catalogs |
|---|---|---|
| Connection | Right database, privileges across schemas | Right datasource/URL per database |
| Default schema/catalog | Does not write to unintended namespace | Configured separately per connection |
| Object changes | Accurate `schemaName`/`catalogName` | Changelog matches target DBMS and database |
| History | Shared or isolated per release unit | Typically independent per database |
| Locking | Shared lock may serialize schema groups | Separate lock per database/instance |
| Dependencies | Checked across schemas in same DB | Coordinated across DBs via pipeline |
| Rollback | Evaluate impact across all schemas in shared history | Independent rollbacks plus drift handling |

Pre-update verification steps:

1. Record target database/catalog, schema, DBMS/version, and datasource.
2. Confirm migration user has least-privilege grants required.
3. Run `validate` and `status` with exact changelog, properties, and contexts/labels.
4. Generate SQL preview and inspect fully-qualified object references.
5. Check `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` in the intended history scope.
6. Dry-run on one representative schema/tenant.
7. Compare objects and data post-update.
8. Test rollback or forward fix in an isolated environment.
9. Roll out in batches with bounded concurrency.

### 14.1. Illustrative CLI Commands

~~~bash
liquibase --defaults-file=./config/tenant-001.properties validate
liquibase --defaults-file=./config/tenant-001.properties status --verbose
liquibase --defaults-file=./config/tenant-001.properties update-sql
liquibase --defaults-file=./config/tenant-001.properties update
~~~

Command names and flags vary by Liquibase version; some versions expose SQL generation as `updateSQL`. Use exact syntax and the reviewed artifact/properties. Never expose passwords directly in shell history or logs.

### 14.2. Post-Deployment Verification

Do not inspect only the exit code. For every schema/catalog:

- Confirm tables, columns, indexes, constraints, and views exist in the right schema.
- Verify data and business invariants.
- Read `DATABASECHANGELOG` to confirm which history recorded the changesets.
- Confirm locks have been released.
- Verify application runtime permissions.
- Run smoke tests against the target datasource/schema.
- Record a per-tenant/database pass or fail checkpoint.

A partially completed pipeline must clearly report which targets succeeded and which failed—never collapse results into a single “migration succeeded” status.

## 15. Organizing CI/CD for Multiple Schemas and Catalogs

### 15.1. Pipeline for Multiple Schemas in One Database

A pipeline can:

1. Fetch the list of eligible schemas from a registry.
2. Verify schema existence, ownership, and migration grants.
3. Select corresponding properties and history scope per schema.
4. Run validate/status/preview.
5. Deploy in batches with bounded concurrency.
6. Persist per-schema results, checkpoints, and metrics.
7. Stop or pause if errors exceed threshold.

If schemas belong to one coupled release, they can deploy under one shared changelog/history, provided ordered steps succeed and partial-failure handling exists.

### 15.2. Pipeline for Multiple Databases

Each database needs:

- Dedicated datasource/secrets.
- Target-specific root changelog and parameters.
- Dedicated Liquibase history/locking.
- Verified DBMS/version compatibility.
- Declared deployment ordering and dependencies.
- Individual status reports alongside a consolidated release manifest.

If database B depends on a new schema in database A, the pipeline must enforce a gate verifying A before updating B. Never rely on an unsupported cross-database transaction.

### 15.3. Parallel or Sequential Execution?

Parallel execution shortens elapsed time for independent databases, but increases connection count, I/O load, and pressure on shared infrastructure. Sequential execution is simpler to control yet lengthens the release window. Decide based on:

- Independence of databases/schemas.
- DBMS load and DDL concurrency capacity.
- Locking and transaction properties of each change.
- Application SLOs and maintenance window constraints.
- Resume capability after errors and checkpoint reliability.

Never run two pipelines concurrently on the same objects simply because each pipeline uses a different `DATABASECHANGELOG`. Separate history locks do not eliminate DBMS DDL locks.

## 16. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Changing `defaultSchemaName` while sharing tenant history | Changesets run once; later tenants are skipped | Isolate history per tenant or design one deployment for the schema group |
| Confusing `schemaName` with database/catalog | SQL hits wrong namespace or fails to reach target database | Distinguish JDBC URL, catalog, and schema |
| Omitting schema in changesets | Relies on varying default schema/`search_path` | Use explicit `schemaName` on important objects |
| Liquibase bean wired to wrong datasource | Migration alters the wrong database | Use `@Qualifier` and verify connection identity |
| Unordered multiple Liquibase beans | Dependent DB migrates before foundational DB | Coordinate order in application context or CI/CD |
| One `DATABASECHANGELOG` across independent tenants | Later tenants skip already-recorded changesets | Use per-tenant history or properly designed logical units |
| Separate histories for shared objects | Multiple pipelines modify the same object | Assign one owner and one migration authority |
| Using contexts/labels to mimic isolated history | Changesets remain marked ran in shared history | Separate history; never confuse filters with identity |
| Unbounded parallel runs across all tenants | Lock contention, high CPU/I/O, replication lag | Cap concurrency and monitor load |
| Checking only overall exit code | Some tenants/databases may remain un-migrated | Report per-target status and reconcile post-run |
| Rolling back one DB ignoring dependent DBs | Application enters incompatible state | Map dependency graph and orchestrate rollbacks |
| Using `catalogName` to switch JDBC database | Connection remains bound to initial database | Configure dedicated datasource/connection per database |
| Checking object existence without checking history | Manual objects may look like executed changesets | Reconcile catalog metadata with `DATABASECHANGELOG` |
| Overprivileged migration account | Misconfiguration can impact unintended databases | Separate credentials and apply least privilege |
| Leftover `search_path` from connection pool | Tenant queries may hit wrong schema | Reset session context and use schema qualification |

## 17. Hands-On Exercises

### Exercise A — Two Schemas in One Database

Create a test database with `sales` and `crm` schemas. Use one changelog to create `sales.orders` and `crm.customer`, then add appropriate indexes and FKs.

Steps:

1. Run `validate` and `update-sql`.
2. Verify SQL targets the right schemas.
3. Run `update` and inspect catalog objects.
4. Query `DATABASECHANGELOG` and confirm each changeset recorded once.
5. Test rollback in an isolated database and verify dependencies.

Goal: understand when shared history fits when both schemas form a single release unit.

### Exercise B — Two Independent Tenant Schemas

Create `tenant_001` and `tenant_002`. Use the same changelog with a `tenant.schema` property but separate history per tenant.

Steps:

1. Run `update` for `tenant_001`.
2. Run `update` for `tenant_002`.
3. Confirm both schemas contain the objects.
4. Confirm each history recorded its own changesets.
5. Re-run `update` on `tenant_001` and verify no duplicate objects are created.
6. Simulate failure on `tenant_002`, then resume without mis-running `tenant_001`.

Goal: prove that changing a schema property does not automatically isolate history; history configuration must be separated explicitly.

### Exercise C — Two Catalogs/Databases

Create `orders_db` and `billing_db` in a test environment. Configure two datasources and two Liquibase instances with separate changelogs/histories.

Steps:

1. Verify each Liquibase instance uses its matching datasource.
2. Run migrations for `orders` and `billing`.
3. Simulate `billing` failing after `orders` succeeds.
4. Inspect the intermediate state and confirm the application operates safely.
5. Practice forward-fixing or rolling back each database independently.

Goal: understand that two databases do not update atomically merely because they belong to the same application.

## 18. Pre-Operations Checklist

- [ ] Databases/catalogs/schemas are distinguished accurately per DBMS.
- [ ] Migration unit is defined: whole database, per schema, per tenant, or per catalog.
- [ ] Every datasource/connection has a clear name, URL, owner, and privilege set.
- [ ] `defaultSchemaName`/`defaultCatalogName` are not used in place of connection targeting.
- [ ] Changesets specify schema/catalog explicitly when needed, without relying on uncontrolled `search_path`.
- [ ] `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` reside in the chosen history scope.
- [ ] Independent tenants have isolated histories; co-released schemas may intentionally share history.
- [ ] Contexts/labels are never used as substitutes for history isolation.
- [ ] Multiple Liquibase instances have distinct datasources, changelogs, and configurations.
- [ ] Cross-schema/database dependencies have explicit ordering and verification gates.
- [ ] Cross-catalog DDL/queries are verified as supported on the target DBMS.
- [ ] Concurrency is capped and monitored for load, locking, and replication lag.
- [ ] Preconditions verify target schema and state without replacing connection validation.
- [ ] Rollbacks are reviewed for blast radius and data recoverability.
- [ ] Pipelines report status per schema/database with checkpointing and resume support.
- [ ] Post-deploy verification covers objects, data, history, permissions, and app functionality.

## 19. Summary

Managing multiple schemas and catalogs in one application requires separating **connection target**, **object namespace**, and **migration history unit**. `defaultSchemaName`/`schemaName` identify schemas; `defaultCatalogName`/`catalogName` carry DBMS-specific meaning; datasources/JDBC URLs determine which database is actually connected. `DATABASECHANGELOG` tracks changeset identities within one history scope, so sharing history across independent tenants causes changesets to run only for the first tenant.

For coupled schemas inside one database, a single changelog and shared history can work well when deployed as one unit. For schema-per-tenant or multiple independent databases, isolate history/lock scopes and Liquibase instances per unit alongside a pipeline managing ordering, concurrency, and partial failures. A reliable workflow is **define model → select datasource/schema/history → verify dependencies and permissions → preview → deploy per target → verify each history and object set → manage rollbacks/forward fixes**. This structure keeps Spring Boot and CI/CD multi-database management predictable, traceable, and safe to operate.
