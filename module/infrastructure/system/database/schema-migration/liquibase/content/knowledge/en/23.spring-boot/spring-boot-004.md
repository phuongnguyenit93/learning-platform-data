# Configuring Contexts, Labels, and Schemas by Profile in Spring Boot

## 1. Goal and Context

Within the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, teams use Liquibase to manage schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history; while also needing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. An application typically runs across local, development, test, staging, and production. Environments may share a changelog while needing to select different changesets, schemas, datasources, and privileges.

Spring Boot profiles select runtime configurations. Liquibase contexts and labels filter changesets. Schema properties define the namespace for business objects and where Liquibase metadata is stored. Understanding the role of each layer allows a single artifact to be released consistently while still applying the right changes for each environment.

After this lesson, you should be able to:

- Distinguish between Spring profiles, Liquibase contexts, labels, and DBMS attributes.
- Configure context/label filters in application configuration per profile.
- Distinguish the default schema for business objects from the schema storing Liquibase history.
- Pass profile-specific schemas into the changelog via parameters.
- Verify the changeset set and expected SQL before running `update`.
- Design datasources, permissions, and safe production workflows.

## 2. Four Distinct Mechanisms

### 2.1. Spring Profiles Select Application Configuration

A profile is a Spring mechanism for selecting appropriate property sources. For example, `dev` uses the development datasource and `app_dev` schema; `test` uses the testing database; `prod` uses the production endpoint and production business schema. A profile is not a changeset attribute. It affects Liquibase when Spring Boot maps values into `spring.liquibase.*` or Liquibase parameters.

### 2.2. Contexts Select Deployment Scenarios

A changeset can declare a `context` such as `common`, `dev`, or `test`. Spring Boot passes the filter via `spring.liquibase.contexts`. Contexts are useful for separating shared schemas, development/test sample data, or a migration group used only in a specific workflow.

Contexts are not an access-control mechanism. When no context filter is supplied, Liquibase may select changesets tagged with contexts according to default rules. Therefore, do not attach `prod` context and assume a changeset will automatically be excluded from other environments.

### 2.3. Labels Group Changes by Release or Feature

A label is a tag on a changeset, commonly used to group baselines, features, or release waves—for example, `baseline`, `billing`, `release-2026-11`, and `seed`. Spring Boot passes label filters via `spring.liquibase.label-filter` in supported versions.

Label filters have Liquibase's own expression syntax; verify AND/OR/NOT syntax and capabilities for the version in use. Labels do not select profiles and do not replace contexts. A changeset can carry both contexts and labels and must satisfy the relevant filter conditions.

### 2.4. DBMS Filter Selects the Database Engine

The `dbms` attribute selects engines such as `postgresql`, `mysql`, `mssql`, or `oracle`. It does not mean `dev` or `prod`. A changeset with `dbms: postgresql` can run in any matching PostgreSQL environment if other conditions permit.

| Mechanism | Role | Example |
|---|---|---|
| Spring profile | Select runtime configuration | `dev`, `test`, `prod` |
| Liquibase context | Select deployment scenario | `common`, `dev-seed` |
| Liquibase label | Select release/feature group | `baseline`, `billing` |
| Liquibase `dbms` | Select database engine | `postgresql`, `mssql` |

## 3. Configuring Liquibase in Spring Boot

Example base configuration in `application.yml`:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: ${DB_APP_SCHEMA:app}
    liquibase-schema: ${DB_LIQUIBASE_SCHEMA:liquibase_meta}
    parameters:
      appSchema: ${DB_APP_SCHEMA:app}
      auditSchema: ${DB_AUDIT_SCHEMA:audit}
~~~

Key properties:

- `enabled` turns Liquibase auto-configuration on or off.
- `change-log` points to the master changelog inside the artifact classpath.
- `default-schema` is the default schema for business objects when a changeset does not specify a schema.
- `liquibase-schema` is the schema storing `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
- `parameters` supplies substitution variables in the changelog, such as `${appSchema}`.

Environment variables and defaults in this example are illustrative only. Production should receive explicit values from deployment configuration/secret stores; never allow the system to silently fall back to a default schema if it is not the approved schema.

### 3.1. Datasource Used by Liquibase

If no dedicated Liquibase connection is configured, Spring Boot typically uses the auto-configured application datasource. When a separate migration user is needed, you can configure `spring.liquibase.url`, `spring.liquibase.user`, and `spring.liquibase.password` depending on the Spring Boot version.

The runtime account typically only needs read/write permissions on business data; the migration account may need privileges to create/alter tables, indexes, constraints, and write metadata. Separating the two accounts reduces the application's privileges after migration completes.

Never commit passwords to Git or profile files. Use environment variables, a secret manager, or the platform's credential provisioning mechanism. With multiple datasources, explicitly specify which datasource Liquibase uses—such as a bean annotated with `@LiquibaseDataSource` or a dedicated Liquibase connection. Never assume the first datasource is always the database to migrate.

### 3.2. Permissions and Metadata Schema

`liquibase-schema` specifies where metadata is stored; it does not guarantee Liquibase can create the schema itself regardless of permissions. Depending on the DBMS, the schema may need to be pre-created by a DBA/provisioning step or bootstrapped by a step with sufficient privileges. The Liquibase user needs privileges to:

- Create, read, and update `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
- Create/modify business objects in the target schema.
- Read metadata queried by preconditions.

Do not grant broad owner/admin privileges to the application account just to get migrations working. Separate bootstrap, migration, and runtime permissions.

## 4. Profile-Based Configuration

Spring Boot loads the base configuration and then applies property sources for active profiles. Example:

### application-dev.yml

~~~yaml
spring:
  config:
    activate:
      on-profile: dev
  liquibase:
    contexts: common,dev
    label-filter: baseline,dev
    default-schema: app_dev
    liquibase-schema: liquibase_dev
    parameters:
      appSchema: app_dev
      auditSchema: audit_dev
~~~

### application-test.yml

~~~yaml
spring:
  config:
    activate:
      on-profile: test
  liquibase:
    contexts: common,test
    label-filter: baseline,test
    default-schema: app_test
    liquibase-schema: liquibase_test
    parameters:
      appSchema: app_test
      auditSchema: audit_test
~~~

### application-prod.yml

~~~yaml
spring:
  config:
    activate:
      on-profile: prod
  liquibase:
    contexts: common,prod
    label-filter: baseline,prod
    default-schema: app
    liquibase-schema: liquibase_meta
    parameters:
      appSchema: app
      auditSchema: audit
~~~

This is an illustrative configuration; profile and schema names must match real environments. Scalar properties like `contexts` and `label-filter` are overridden according to Spring property source precedence rather than merged with base file values. Therefore, declare the full desired filter set in each profile, such as `common,prod` if shared changesets carry context `common`.

### 4.1. Activating Profiles Externally

~~~bash
SPRING_PROFILES_ACTIVE=dev
~~~

Or via launch arguments:

~~~bash
java -jar app.jar --spring.profiles.active=prod
~~~

In Kubernetes, profiles are typically supplied via Deployment, ConfigMap/Secret, or container environment variables. Avoid hard-coding `spring.profiles.active` inside `application-prod.yml`; the profile should be selected by the runtime environment.

Spring allows multiple active profiles simultaneously, such as `dev,metrics`. In that case, multiple configuration files may contribute properties; environment variables or higher-precedence property sources can also override schemas/contexts. Before deployment, inspect the effective configuration with secrets redacted: active profiles, datasource target, business schema, metadata schema, contexts, label filter, and changelog.

## 5. Declaring Contexts and Labels in the Changelog

Example master changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: create-customer-table
      author: database-team
      context: common
      labels: baseline
      changes:
        - createTable:
            schemaName: ${appSchema}
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: full_name
                  type: VARCHAR(200)
                  constraints:
                    nullable: false

  - changeSet:
      id: insert-development-customer
      author: database-team
      context: dev
      labels: dev
      changes:
        - insert:
            schemaName: ${appSchema}
            tableName: customer
            columns:
              - column:
                  name: id
                  valueNumeric: 900001
              - column:
                  name: full_name
                  value: Development Example

  - changeSet:
      id: add-customer-search-index
      author: database-team
      context: common
      labels: release-2026-11
      changes:
        - createIndex:
            schemaName: ${appSchema}
            tableName: customer
            indexName: idx_customer_full_name
            columns:
              - column:
                  name: full_name
~~~

With the dev configuration above, the context filter includes `common` and `dev`, and the label filter includes `baseline` and `dev`. The table-creation and sample-data changesets are selected; the index changeset labeled `release-2026-11` is not selected by that label filter. To include the index in a release wave, add the corresponding label to the filter.

### 5.1. Changesets Without Contexts or Labels

Changesets without a declared context are typically still considered for execution even when a context filter is active. Similarly, changesets without labels are typically not excluded merely because a label filter is specified. Never treat empty fields as a way to hide migrations from production.

### 5.2. Context Expressions

Liquibase supports context expressions with OR/AND/NOT and parentheses; exact syntax depends on version. Simple forms like `common,prod` generally represent OR across contexts. When using complex expressions, verify your version's parser and test with `status`/`update-sql` using the exact filter.

The `@` prefix in a context indicates that the context must be explicitly requested in the filter where supported by Liquibase. It can reduce the risk of special changesets running when an operator omits a filter, but it is **not a security boundary** and does not replace permission/deployment controls.

### 5.3. Label Expressions

Label filters can express OR, AND, NOT, and parentheses depending on version. Example:

~~~text
baseline AND (billing OR customer-api)
~~~

Verify labels attached to changesets and your Liquibase version before using expressions. An incorrect filter can skip required migrations or pull in unintended changesets. Labels do not verify whether the deployer is authorized to run a release.

## 6. Schemas by Profile: Two Different Namespaces

### 6.1. Business Schema and Metadata Schema

Distinguish:

- **Default schema / application schema:** where Liquibase creates business tables, views, indexes, or constraints when a changeset omits a schema.
- **Liquibase schema:** where changeset tracking and lock tables live, typically `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.

PostgreSQL example:

~~~text
app_dev.customer
app_dev.purchase_order
liquibase_dev.databasechangelog
liquibase_dev.databasechangeloglock
~~~

In production, the business schema might be `app` and metadata `liquibase_meta`. Separating metadata clarifies permission boundaries and lifecycle management; it is not mandatory for every system if operational policy does not require it.

### 6.2. Default Schema and Liquibase Schema

~~~yaml
spring:
  liquibase:
    default-schema: app_prod
    liquibase-schema: liquibase_meta
~~~

`default-schema` is the default schema for business objects; `liquibase-schema` specifies the metadata schema. Spring Boot property names differ from Liquibase core/CLI property spelling.

If a changeset declares `schemaName` explicitly, it determines the schema for that object. This is useful in multi-schema changelogs or when avoiding reliance on the default schema. However, hard-coding `app_dev` in a changelog could cause production to create objects in the dev schema if filters fail to exclude the changeset; use parameters or environment-specific default schemas instead.

### 6.3. Schemas Do Not Mean the Same Thing Across All DBMSs

| DBMS | Common Meaning |
|---|---|
| PostgreSQL | Schema is a namespace inside a database; `search_path` affects unqualified name resolution |
| MySQL | Schema is generally synonymous with database in syntax and metadata |
| SQL Server | Schema is a namespace inside a database, such as `dbo` or `app` |
| Oracle | Schema is tied to the user owning the objects; user and schema are tightly coupled |

Therefore, `default-schema: app` does not behave identically across all four DBMSs. Verify users, privileges, database/catalog, and schema owners for the specific engine.

## 7. Passing Schema Names into the Changelog via Parameters

When the same changelog must target different schemas per profile, parameters can be passed:

~~~yaml
spring:
  liquibase:
    parameters:
      appSchema: app_dev
      auditSchema: audit_dev
~~~

In the changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: create-audit-event
      author: database-team
      context: common
      changes:
        - createTable:
            schemaName: ${auditSchema}
            tableName: audit_event
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: event_type
                  type: VARCHAR(80)
~~~

Liquibase substitutes `${auditSchema}` with the parameter value while processing the changelog. If a parameter is missing, execution may fail or leave the placeholder literal depending on configuration/version; production must never silently fall back to an unintended default schema.

Parameters suit controlled deployment values such as schema names or tablespaces. Never concatenate arbitrary user input as SQL identifiers/fragments via parameters. For dynamic identifiers, restrict via an allowlist and test quoting; for data values, use proper change types and binding rather than SQL string concatenation.

### 7.1. Schemas Must Be Bootstrapped

If the target schema does not yet exist, determine who creates it:

- Infrastructure/DBA creates the schema and owner before the application starts.
- A separate bootstrap step with appropriate privileges creates the schema.
- Liquibase creates the schema via a changeset if the DBMS and privileges permit; the metadata schema must already be ready for Liquibase to record history.

Do not assume `default-schema` automatically creates the schema. In PostgreSQL, `CREATE` privilege on the database and privileges inside a schema play different roles; SQL Server, Oracle, and MySQL have their own owner/privilege models. Verify actual privileges on each engine.

## 8. Profile-Based Configuration Example

### 8.1. Base Configuration

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    parameters:
      appSchema: ${DB_APP_SCHEMA:app}
      auditSchema: ${DB_AUDIT_SCHEMA:audit}
~~~

### 8.2. Development

~~~yaml
spring:
  config:
    activate:
      on-profile: dev
  datasource:
    url: ${DEV_DB_URL}
    username: ${DEV_DB_USER}
    password: ${DEV_DB_PASSWORD}
  liquibase:
    contexts: common,dev
    label-filter: baseline,dev
    default-schema: app_dev
    liquibase-schema: liquibase_dev
    parameters:
      appSchema: app_dev
      auditSchema: audit_dev
~~~

### 8.3. Production

~~~yaml
spring:
  config:
    activate:
      on-profile: prod
  datasource:
    url: ${PROD_DB_URL}
    username: ${PROD_DB_USER}
    password: ${PROD_DB_PASSWORD}
  liquibase:
    contexts: common,prod
    label-filter: baseline,prod
    default-schema: app
    liquibase-schema: liquibase_meta
    parameters:
      appSchema: app
      auditSchema: audit
~~~

User and schema names here are illustrative; production credentials must come from a secret store and follow least privilege. If using a separate datasource for Liquibase, configure Liquibase's own URL/user/password and ensure it points to the right database. If sharing the application datasource, Liquibase uses that datasource's privileges.

## 9. Safety During Production Deployment

### 9.1. Contexts and Labels Are Not Security Controls

Do not rely solely on `contexts` or `label-filter` to stop risky changesets from running in production. If a filter is omitted, overridden, or the wrong profile is chosen, the selected changeset set may differ from expectations. Changesets without contexts/labels may still be selected. Therefore:

- Production pipelines must pass explicit filters and verify effective configuration.
- The Liquibase account must only hold privileges within the required schema scope.
- Only reviewed artifacts are deployed.
- Target URL/database/schema are verified before execution.
- Approvals are required for migrations risking data loss, long locks, or major changes.

### 9.2. Avoid Dangerous Default Profiles

If the application starts without an explicit profile, never let the default configuration point to production. Local/dev defaults should target a safe database; production must be explicitly activated by the deployment platform. You can require non-empty schema/URL environment variables in production and fail fast if missing.

### 9.3. Hibernate Should Not Compete for DDL Management

If Liquibase is the source of schema management, configure Hibernate to only validate or avoid modifying the schema:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
~~~

`validate` instructs Hibernate to verify mappings against the schema; `none` can be chosen if the organization does not want Hibernate validating at startup. Avoid running Hibernate `update` alongside Liquibase, because two schema modification mechanisms can produce unmanaged results outside the same history.

## 10. Verifying Configuration Before Update

With the right environment profile and configuration, run verification steps in the pipeline or a safe environment:

~~~bash
liquibase --defaults-file=config/liquibase-dev.properties validate
liquibase --defaults-file=config/liquibase-dev.properties status --verbose
liquibase --defaults-file=config/liquibase-dev.properties update-sql
~~~

In Spring Boot, running the CLI with a separate properties file is only meaningful if it uses the exact same changelog, DBMS, contexts, label filter, schema, parameters, and Liquibase version as runtime.

### 10.1. Configuration Matrix

| Property | Development | Production |
|---|---|---|
| Spring profile | `dev` | `prod` |
| Liquibase contexts | `common,dev` | `common,prod` |
| Label filter | `baseline,dev` | `baseline,prod` |
| Default schema | `app_dev` | `app` |
| Liquibase schema | `liquibase_dev` | `liquibase_meta` |
| Datasource | Development DB | Production DB |

Before `update`, verify the actual active profile, URL/database, Liquibase user, default schema, metadata schema, contexts, label filter, schema parameters, pending list from `status --verbose`, and SQL from `update-sql`.

### 10.2. Post-Update Verification

After running migrations on a test database or approved target environment:

- Query `DATABASECHANGELOG` in the right metadata schema to confirm changesets, `EXECTYPE`, timestamp, and checksums.
- Inspect business objects in the target schema, not just the history table.
- Check row counts, constraints, defaults, indexes, and permissions.
- Run application smoke tests using the actual runtime datasource.
- Verify dev-only changesets do not appear in production and production data contains no dummy seeds.

A row in `DATABASECHANGELOG` proves Liquibase recorded an execution in history; it does not by itself prove business data is completely accurate or that objects were not modified manually afterward.

## 11. Multiple Datasources and Multiple Databases

An application may connect to business, audit, or reporting databases. Do not assume a single `spring.liquibase.*` configuration automatically runs changelogs against every datasource. You must define the changelog for each database, datasource/credentials for each runner, metadata schemas, filters, migration ordering, and failure handling when one database succeeds while another fails.

Spring Boot can use a datasource bean marked `@LiquibaseDataSource` for Liquibase in an appropriate configuration. With multiple runners, you typically need to configure each `SpringLiquibase` bean, changelog, and datasource explicitly; avoid having two runners inadvertently apply the same master changelog to the same database.

Migrations across multiple databases do not automatically form an atomic distributed transaction. If database A updates successfully while database B fails, you must have a retry/forward-fix plan and inspect each history independently.

## 12. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Dev runs unwanted seeds | Context filter omitted or changeset lacks context | Check `spring.liquibase.contexts` and `status` |
| Prod skips common changesets | Profile overrides contexts to only `prod` | Declare the full set `common,prod` |
| Label filter drops migrations | Changeset label does not match filter | Compare labels and `label-filter` |
| Migration creates tables in wrong schema | `default-schema`/parameter/`schemaName` overridden | Check effective config and SQL preview |
| Metadata lands in business schema | `liquibase-schema` unset or different user default schema | Pin metadata schema and grants |
| Schema does not exist | Assumed `default-schema` auto-creates schemas | Bootstrap schema beforehand or add appropriate changeset |
| Works locally, fails permissions in prod | Runtime user mistakenly used as migration user | Separate credentials and grant role-based privileges |
| CLI and Spring Boot pick different changesets | Differing version, contexts, labels, parameters, or changelog | Synchronize all configuration settings |
| Liquibase hits wrong database | Profile/URL overridden by env var or property source | Verify target safely before migration |
| Two runners compete | Multiple datasources/beans share changelog or metadata | Assign distinct runners, datasources, schemas, and locks |
| Hibernate creates schema outside history | `ddl-auto=update` running concurrently | Switch to `validate`/`none` when Liquibase manages DDL |

## 13. Real-World Scenario: Same Artifact for Dev and Production

An order management service releases a single Spring Boot artifact for development and production. The team needs to create the `customer` table, search indexes, and sample data for developers to work with. Production needs the tables/indexes but must never receive fake customer data.

Design:

1. Table-creation changesets carry context `common` and label `baseline`.
2. Index changesets carry context `common` and the release label.
3. Seed changesets carry context `dev` and label `dev`.
4. `application-dev.yml` selects contexts `common,dev`, label filter `baseline,dev`, and schema `app_dev`.
5. `application-prod.yml` selects contexts `common,prod`, label filter `baseline,prod`, and schema `app`.
6. Both profiles pass `appSchema` into the changelog and use dedicated metadata schemas.
7. CI generates previews against dev and production-like databases and compares changeset lists.
8. The production pipeline runs only the reviewed artifact, using the migration user and separate approval.

Expected outcome: the same changelog source is used while each environment selects the right changesets and schemas; shared changes deploy everywhere; dev seeds are excluded in production; each database's Liquibase history accurately reflects executed changesets.

## 14. Checklist Before Merging Configuration

- [ ] Clearly distinguished Spring profiles, Liquibase contexts, labels, and `dbms`.
- [ ] `spring.liquibase.change-log` points to the right master changelog in the artifact.
- [ ] Dev/test/prod profiles declare complete desired contexts and label filters.
- [ ] Understood behavior of changesets without contexts/labels; never used filters as a security boundary.
- [ ] Business schema and Liquibase metadata schema are configured separately with clear rationale.
- [ ] `default-schema`, `liquibase-schema`, and parameters are not unexpectedly overridden by other property sources.
- [ ] Target schemas already exist or have a bootstrap step with proper permissions.
- [ ] Liquibase datasource targets the right database; migration account is separated from runtime when needed.
- [ ] Secrets are not in Git or logs; profiles contain no real passwords.
- [ ] Changelogs using schema parameters enforce an allowlist rather than arbitrary SQL concatenation from input.
- [ ] Ran `validate`, `status --verbose`, and `update-sql` using each environment's exact configuration.
- [ ] Verified `DATABASECHANGELOG` history, schema, and data after test updates.
- [ ] Hibernate does not concurrently auto-update schemas outside Liquibase.
- [ ] With multiple datasources, each runner has clear, isolated changelog, datasource, schema, and history.
- [ ] Production deployment enforces target verification, approval, and least privilege.

**Conclusion:** Configuring contexts, labels, and schemas by profile enables Spring Boot to select the right changeset groups and namespaces for each environment. Spring profiles supply runtime settings; Liquibase contexts and labels filter changes; `default-schema` sets the default schema for business objects; `liquibase-schema` defines where history and locks live. These must be verified alongside datasources, permissions, parameters, and DBMS behavior. Combining `validate`, `status`, `update-sql`, testing on representative databases, and post-`update` verification enables `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` to deploy consistently via Spring Boot/CI/CD while cleanly controlling differences across development, test, staging, and production.
