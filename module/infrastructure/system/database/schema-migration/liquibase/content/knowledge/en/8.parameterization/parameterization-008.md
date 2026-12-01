# Keeping Changelogs Reproducible with Parameters and Default Values

## 1. Objectives and scope

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase helps manage schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. Practice covers verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

This lesson belongs to the **Parameterization** chapter and focuses on the question: **how do you use parameters and default values while keeping changelogs reproducible, inspectable, and consistently deployable?**

Parameterization lets one changelog serve multiple environments; however, if environments implicitly pick different values, the same file can produce different objects or data. The goal is not to eliminate all environment differences, but to explicitly govern permitted differences, pin values belonging to migration history, and record the configuration set actually used.

After this lesson, you can:

- Distinguish changelog substitution parameters, runtime configuration, and database-level default values.
- Determine which parameters must be supplied explicitly, which may have defaults, and which must remain immutable.
- Write changesets with property substitution that remain easy to review, predictable in SQL, and controllable for rollback.
- Understand the risks of changing properties for checksums, DATABASECHANGELOG, and already-deployed databases.
- Establish a two-path verification workflow: creating a fresh database and upgrading a database with existing history.

## 2. What makes a changelog reproducible?

A changelog is reproducible when the team can identify the **migration version**, **deployment inputs**, **target environment**, **changeset order**, and **expected outcome**. Distinguish two scenarios:

1. **Building a database from scratch:** running all applicable changesets from a known baseline state.
2. **Upgrading an existing database:** Liquibase reconciles the changelog against **DATABASECHANGELOG**, identifies unexecuted changesets, and checks history.

An identical changelog by content is not enough to guarantee identical outcomes if parameters, DBMSs, input data, or changeset filters differ.

| Input | Impact on reproducibility |
|---|---|
| Git commit and root changelog | Determines which changesets belong to the deployment |
| Included files, SQL, CSV data | Determines dependent content read |
| Resolved property values | Can change schema names, object names, SQL, or data |
| Liquibase/DBMS/driver versions | Affects SQL syntax and DDL support |
| Context, label, dbms filters | Determines which set of changesets executes |
| Initial database and existing data | Affects preconditions, constraints, and backfills |
| DATABASECHANGELOG history | Determines which changesets count as already deployed |
| Timezone, collation, default database | Can affect data values and comparison outcomes |

The practical goal is **conditional reproducibility**: if meaningful inputs are identical, the logical outcome can be explained and verified; where differences are permitted, it must be explicit where they diverge.

## 3. Property substitution in Liquibase

Liquibase supports referencing **changelog parameters** using placeholder syntax:

~~~text
${propertyName}
~~~

When processing a changelog, Liquibase looks up the corresponding property value from a supported configuration source and substitutes it into the referencing declaration. Properties can live inside the changelog or be supplied by deployment tooling, such as the CLI or Spring Boot configuration mechanisms.

Example of a **business-fixed** property:

~~~yaml
databaseChangeLog:
  - property:
      name: initialOrderStatus
      value: NEW

  - changeSet:
      id: 2026-11-19-001
      author: schema-team
      changes:
        - createTable:
            tableName: purchase_order
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: status
                  type: VARCHAR(20)
                  defaultValue: "${initialOrderStatus}"
                  constraints:
                    nullable: false
~~~

In the example, property **initialOrderStatus** has value NEW. When the changeset executes, Liquibase uses this value when defining the default for the status column. This value belongs to the migration's business meaning, so it must stay stable across environments expected to share the same structure and business rules.

Note: **properties are not prepared-statement bind parameters**. If a property is placed directly inside custom SQL, its value can become part of SQL syntax. Validate format, allowed value sets, and supply sources.

### Three easily confused configuration layers

| Layer | Example | Role |
|---|---|---|
| Changelog property | ${targetSchema}, ${initialOrderStatus} | Value substituted inside changelog content |
| Runtime configuration | Connection URL, changelog root, default schema, context/label | Determines where Liquibase connects and how it executes |
| Database default | defaultValue, defaultValueBoolean, DEFAULT CURRENT_TIMESTAMP | Database behavior when inserting or updating matching records |

A property substituted during changelog processing **does not mean** the database continues referencing that property on future INSERTs. The database operates according to the actual DDL definition that was applied.

## 4. Choosing parameters and defaults by degree of change

### 4.1. Values belonging to migration history

Values that define the business meaning of a change—such as initial default status, standard data codes, constraint names, or seed rules—must be reviewed alongside the changeset.

Example: initialOrderStatus = NEW.

**Rule:** if business rules change the default to PENDING in a later release, create a **new changeset** to adjust the schema default. Do not edit properties or content of an old, already-executed changeset.

### 4.2. Environment-varying values

These are infrastructure values the project explicitly permits to differ, such as target schema or target catalog names. For example, targetSchema may be shop_dev, shop_stage, shop_prod.

**Rule:** pass explicitly, validate, record the executed value, and ensure these differences do not alter business logic.

### 4.3. Operational values and secrets

URLs, connection accounts, passwords, tokens, or operational secrets. These should be supplied through a secret manager or appropriate deployment configuration mechanism.

**Rule:** never embed secrets in changelogs, SQL files, seed data, or expected SQL logs.

### 4.4. Mandatory values without defaults

Parameters selecting production targets or data update/delete scopes should be treated as mandatory. For instance, if a pipeline omits targetSchema and the changelog quietly defaults to shop_dev, update could target the wrong schema instead of failing early.

**Rule:** for parameters dangerous to omit, validate presence, format, and allowlist **before invoking Liquibase**. Do not assume every version or declaration format handles missing placeholders according to your project's deployment policy.

## 5. Rules for designing default values

A **good default** is one with a clear rationale that produces intended behavior when the executor omits a value.

Defaults are appropriate when:

- The value is a business constant of the changeset, identical across environments.
- The value applies only to local environments and lives in clearly scoped local configuration.
- Every run using the default is safe, verified, and does not unintentionally redirect the deployment target.
- Reviewers understand how the default affects SQL or data.

Defaults are inappropriate when:

- Selecting a production database or schema.
- Determining tenant, organization, data region, or access permissions.
- Enabling data deletion, large backfills, or selecting sensitive record sets.
- Substituting for a parameter that genuinely requires operator confirmation.
- Carrying time-varying values attached to historical changesets.

In particular, **never overload one property with two meanings**: sometimes a local default, sometimes a production selector, and sometimes a business-logic toggle. That makes it hard during audits to tell whether a wrong value came from configuration, the changelog, or database history.

## 6. Example: one changelog for multiple schemas

Suppose an application has schemas shop_dev, shop_stage, and shop_prod. Each environment needs the same table structure and standard status codes; only the **target schema** differs.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-002
      author: schema-team
      comment: Create order status table in the configured schema
      changes:
        - createTable:
            schemaName: "${targetSchema}"
            tableName: order_status_catalog
            columns:
              - column:
                  name: code
                  type: VARCHAR(30)
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: description
                  type: VARCHAR(255)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            schemaName: "${targetSchema}"
            tableName: order_status_catalog

  - changeSet:
      id: 2026-11-19-003
      author: schema-team
      comment: Load standard reference data
      changes:
        - insert:
            schemaName: "${targetSchema}"
            tableName: order_status_catalog
            columns:
              - column:
                  name: code
                  value: NEW
              - column:
                  name: description
                  value: New order
        - insert:
            schemaName: "${targetSchema}"
            tableName: order_status_catalog
            columns:
              - column:
                  name: code
                  value: COMPLETED
              - column:
                  name: description
                  value: Completed
      rollback:
        - delete:
            schemaName: "${targetSchema}"
            tableName: order_status_catalog
            where: "code IN ('NEW', 'COMPLETED')"
~~~

Key decisions:

1. **targetSchema** is a required externally supplied parameter, with no shared default for staging/production.
2. **NEW** and **COMPLETED** are stable business seed values, needing no separate parameters if they must stay identical across all environments.
3. DDL and data are split into two changesets, allowing independent impact review and rollback.
4. The target schema must already exist, or be created by a reviewed, scoped migration.
5. The Liquibase account must have sufficient privileges on the actual schema.

Note: this example is a design pattern; individual DBMSs may generate SQL and process rollbacks differently. Before deploying, preview expected SQL on the exact database engine.

### Risk when changing targetSchema between update and rollback

If update runs with targetSchema=shop_stage, yet a later rollback runs with targetSchema=shop_dev, the rollback resolved with the **current value** risks targeting the wrong schema.

Therefore, parameter sets affecting object names must be **tied tightly to deployment history** and saved in a manifest. Never change the target schema on a database with existing migration history expecting Liquibase to migrate all objects automatically.

## 7. Where should properties be supplied from?

Assign one owning source for each category of parameter:

| Source | Recommended content | Notes |
|---|---|---|
| Changelog | Business constants that must stay immutable in history | Versioned alongside migration code |
| Local configuration | Local schema and database names | Applies only in development environments |
| CI/CD configuration | Target schema name, context/label, non-secret values | Verified before deploy and recorded in manifest |
| Secret manager | Credentials, tokens, and security details | Never written to changelogs or SQL |
| Release manifest | Artifact, DBMS, parameters used (non-secret) | Used to verify and reproduce deployment conditions |

Example passing a changelog parameter via CLI in versions supporting the -D option:

~~~bash
liquibase -DtargetSchema=shop_stage --changelog-file=db/changelog/db.changelog-master.yaml update-sql
~~~

The command illustrates supplying a value; flag names, properties-file loading, and precedence across configuration sources must be confirmed for your actual Liquibase version. Inspect the generated SQL to verify **targetSchema** actually resolved to shop_stage.

**Do not define the same property across multiple sources and rely on unverified assumptions about override order.** Safe practice is establishing a parameter contract, assigning owning sources, inspecting actual values before update, and preventing local config from leaking into production.

## 8. Properties differ from database DEFAULTs

Example:

~~~yaml
databaseChangeLog:
  - property:
      name: initialStatus
      value: NEW
  - changeSet:
      id: 2026-11-19-004
      author: schema-team
      changes:
        - addColumn:
            tableName: purchase_order
            columns:
              - column:
                  name: status
                  type: VARCHAR(20)
                  defaultValue: "${initialStatus}"
~~~

When executed, Liquibase resolves initialStatus and generates the corresponding change. Afterward, the database retains the default value according to the applied DDL. If initialStatus is changed to PENDING in the old changelog, an already-deployed database **does not automatically alter its default** just because the file changed. On a fresh database, edited history can produce a different result.

To change a default for business reasons, create a **new changeset** adjusting the column's default. If existing rows must be updated, design a separate backfill plan.

Liquibase also supports typed default specifications depending on change type and DBMS:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-005
      author: schema-team
      changes:
        - addColumn:
            tableName: account_profile
            columns:
              - column:
                  name: enabled
                  type: BOOLEAN
                  defaultValueBoolean: true
              - column:
                  name: retry_count
                  type: INT
                  defaultValueNumeric: 0
~~~

Defaults that are database expressions, such as CURRENT_TIMESTAMP, may require attributes like defaultValueComputed depending on the DBMS. **A default value for new rows does not imply identical automatic backfilling of all existing rows across every DBMS.** Inspect generated SQL and its effect on existing data.

## 9. Sources of non-deterministic results

### 9.1. Time values

CURRENT_TIMESTAMP or NOW() yields different results across database creation runs. This may be valid for a timestamp meaning "creation time in this environment," but inappropriate for seed records requiring a fixed historical timestamp.

Clarify data semantics before choosing a default expression; avoid using deployment time in place of a business milestone.

### 9.2. Randomly generated IDs

Random UUIDs and sequences can produce different IDs across environments. If other tables or external systems reference seed IDs, consider stable business codes.

### 9.3. Input data and preconditions

A backfill computed from existing data will differ when customer counts or transaction states vary per environment. What needs to be reproducible is the **transformation rule over given inputs**, not requiring staging to contain identical records to production.

### 9.4. External dependent files outside the changelog

When using sqlFile or loadData, version-control SQL/CSV files, pin encoding, date formats, and relative paths. The same changelog with dependent SQL modified outside Git will yield different outcomes.

### 9.5. Contexts, labels, and DBMSs

If a changeset is selected to run only under the test context, test and production data may differ by design. Record filters explicitly in the manifest. Use official context/label mechanisms rather than substituting an entire SQL block via a custom property when only changeset filtering is needed.

## 10. Checksums and history: why not edit properties arbitrarily?

Liquibase identifies a changeset by **id + author + changelog path** (or logicalFilePath). After execution, it records history in **DATABASECHANGELOG** and uses checksums to detect certain changes to deployed content.

Parameterization introduces two related but distinct risks:

- **Content drift:** property values alter the generated SQL or data.
- **History drift:** the changeset is recorded as executed, yet the database no longer matches the migration's meaning at execution time.

Depending on change type, checksum computation, and Liquibase version, changing a property can affect the checksummed value or create drift not immediately caught by checksums. Therefore, **do not treat checksums as complete verification of equivalence between two environments**.

Practical rules:

1. Keep changesets and history-shaping business values immutable once deployed.
2. When structural or default adjustments are needed, create a new changeset.
3. Do not use runOnChange as a default way to re-run DDL or seed data; use it only when the changeset is explicitly designed to be safely re-runnable.
4. Never use clear-checksums to bypass errors caused by editing history.
5. If changing parameter sources or resolution logic, test on a database copy **with an existing DATABASECHANGELOG** before deploying.

**Scenario:** a changeset creates a table in schema shop_a, and later update is run on the same database with targetSchema=shop_b. If the changeset identity remains unchanged and history shows it already ran, Liquibase will not automatically assume it should recreate the table in the new schema. Changing a property is **not** a schema-transfer migration.

## 11. Designing rollbacks with parameters

Rollback undoes deployed changesets; it requires the right object, right order, and right database state.

A rollback referencing targetSchema resolves under the current configuration. If that value differs from initial deployment, the operation can touch the wrong object. Using properties for index, table, or catalog names carries the same risk.

To make rollbacks reliable:

- Record non-secret parameters in a manifest tied to the exact database and release.
- Before rollback, confirm the target schema/database and which changesets are actually recorded in history.
- Generate expected rollback SQL when supported by your tool and version; review SQL before executing.
- Assess data-loss effects, recoverability of prior data, and inter-change dependencies.
- Test against a database copy matching the target environment's data, DBMS, and history.
- When rollback is destructive or unsafe, consider a new forward-fix changeset.

**Having a rollback declared in the changelog does not guarantee rollback can recover lost data.** For example, dropColumn destroys column data; recreating the column does not restore that data.

## 12. Security and input value validation

Property substitution is not safe parameter binding like prepared statements. Counter-example to avoid:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: unsafe-demo
      author: demo
      changes:
        - sql:
            sql: "DELETE FROM customer WHERE tenant_id = ${tenantId}"
~~~

If tenantId comes from an untrusted source, the substituted string can alter SQL syntax or deletion scope. This is an example of what **must never be used** in production.

Best practices:

- Validate parameters selecting schemas, catalogs, or object names against an allowlist or explicit identifier rules.
- Never accept sensitive migration parameters from user input or untrusted CI branches.
- For standard data, prefer structured change types and reviewed literals.
- Never interpolate passwords, tokens, or secrets into SQL, and avoid printing all parameters in logs.
- For DBMS-dependent SQL, constrain with dbms and test on the exact target engine.

Distinguish substitution at **identifier**, **data literal**, and **free-form SQL fragment** positions. All three follow different escaping rules; a single generic string substitution cannot make all three safe.

## 13. Spring Boot: passing properties from application configuration

Spring Boot can integrate Liquibase at application startup. Example configuration for **local**:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    parameters:
      targetSchema: shop_local
~~~

The **spring.liquibase.parameters** property can supply changelog parameters when supported by your Spring Boot/Liquibase version. In staging and production, targetSchema must come from reviewed environment configuration rather than a shared local default.

Distinguish:

- **change-log** selects the root changelog.
- **parameters** supplies variables referenced by the changelog.
- **default-schema** configures Liquibase's default schema; it is not automatically equivalent to a property named targetSchema.
- **datasource** or Liquibase-specific connection settings determine the database actually connected to.

A common mismatch: the connection's default schema is A while placeholder targetSchema resolves to B. If some changesets specify schemaName and others leave schemaName blank, changes can land in two different schemas.

Standardize on either explicit schemaName or default-schema strategy, and verify actual SQL.

## 14. CI/CD pipeline to ensure reproducibility

### Step 1: confirm artifacts

Pin the Git commit containing changelogs, included files, sqlFile/loadData, and other required assets. Record Liquibase version, driver, DBMS, and critical deployment options.

### Step 2: generate deployment manifest

Example internal traceability record, **not a mandatory Liquibase configuration format**:

~~~yaml
deploymentId: release-2026-11-19-01
gitCommit: "<verified-commit>"
environment: staging
dbms: postgresql
liquibaseVersion: "<pinned-version>"
changelog: db/changelog/db.changelog-master.yaml
contextFilter: "<selected-filter>"
labelFilter: "<selected-filter>"
parameters:
  targetSchema: shop_stage
~~~

Store only recordable parameters; secrets never appear in the manifest.

### Step 3: validate mandatory parameters

The pipeline must halt if targetSchema is missing, empty, mismatched for the environment, or outside the allowlist. Also verify business-immutable values in the changelog and ensure contexts and labels are approved.

### Step 4: inspect expected SQL

Once connection and changelog are configured, follow the typical verification flow:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

Verify that schema names resolved properly, SQL has no unexpected placeholders, no secrets were injected, seed data matches design, preconditions are sound, and old changesets do not unexpectedly appear as pending.

Validate catches issues Liquibase supports checking; **it does not replace SQL review or post-run database inspection**.

### Step 5: verify both paths

1. **Fresh database:** run the changelog from a defined baseline state with the expected parameter set.
2. **Database with history:** upgrade a copy of an environment that ran prior releases to check checksums, schema drift, and data impact.

Then test running update a second time with the exact same configuration. Normal already-executed changesets should produce no new changes; for runAlways/runOnChange, verify the designed repeat behavior separately.

### Step 6: deploy and verify

After reviewing SQL and target parameters, run update. Reconcile **DATABASECHANGELOG**, schema, data, and logs. Store the manifest as evidence of parameters used when investigating or rolling back.

**Exit code 0 is not enough to prove reproducibility** if actual config was not recorded or schemas landed in the wrong place.

## 15. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Table created in wrong schema | Pipeline used local default or parameter was overridden | Check required parameters, allowlist, and pre-deploy SQL |
| Placeholder remains intact in SQL | Misspelled property name or value not loaded | Check config sources and version-specific syntax |
| Old changelog fails checksum | Historical changeset edited or content affecting checksum changed | Compare Git/history; use a new changeset for schema changes |
| Property changed but database unchanged | Changeset already recorded as executed | Do not expect automatic rerun; create a new migration |
| Fresh database has different seed than old database | Seed relied on timestamps, random IDs, or different properties | Clarify desired reproducibility level and pin standard data |
| Rollback touches wrong object | Schema name property at rollback differed from update | Retrieve exact value from manifest and verify database |
| Works locally, fails in production | Different DBMS, privileges, or initial state | Inspect SQL, privileges, and preconditions on target DBMS |
| Secret leaked in logs | Used property substitution for secrets | Move to secret store; restrict logging |
| Duplicate property name across multiple sources | Unmanaged precedence rules | Assign an owning source and verify resolved values |
| Changing default in changelog does not alter old DB | Default is already-applied DDL | Write a new changeset to adjust the default |

## 16. Practice exercise

You have three environments: local, staging, and production. The application uses the same changelog to manage table purchase_order. Requirements:

- Schemas are orders_local, orders_stage, and orders_prod respectively.
- The status column initially defaults to NEW across all three environments.
- The next release wants default PENDING **without backfilling old data**.
- Production must refuse to run if the target schema name is missing.
- Parameters used must remain inspectable months later.

**Questions:**

1. Which parameter must be passed per environment and should have no shared default?
2. Which value should remain fixed in historical changesets?
3. Should you edit property initialStatus=NEW to PENDING in the old changeset?
4. What information should be recorded in the manifest?
5. What must be verified on a fresh database versus a database that ran prior versions?
6. What risk arises if rollback uses a different targetSchema than update?

**Solution guide:**

- targetSchema is a required deployment parameter with a strict allowlist.
- NEW is the business default of the first changeset, invariant across environments.
- Switching to PENDING requires a **new** changeset adjusting the default; do not edit old changesets or accidentally update all existing records.
- The manifest records Git commit, Liquibase/DBMS versions, context/label, and targetSchema used; no secrets.
- Verify the fresh-database build path, the upgrade path with existing DATABASECHANGELOG, expected SQL, and post-deployment schema state.
- Rollback must target the exact schema that the original changeset targeted.

A passing solution must explain **why merely changing a property value is not equivalent to releasing a new migration**.

## 17. Pre-release checklist

- [ ] Properties are classified into business constants, environment configuration, or secrets.
- [ ] Default values have a clear purpose, scope, and owner.
- [ ] Parameters deciding production targets are required and validated before update.
- [ ] Meanings of executed changesets are not altered by changing properties or silently changing defaults.
- [ ] Every property has a defined owning source, avoiding ambiguous override chains.
- [ ] Changelogs and all related SQL/CSV files are versioned in the exact artifact.
- [ ] Generated SQL has been checked with actual parameters, DBMS, and contexts/labels.
- [ ] Tested on both a fresh database and a database with deployment history.
- [ ] Verified DATABASECHANGELOG and post-run schema state.
- [ ] Rollback operations are cross-checked against the update run's manifest.
- [ ] Secrets do not appear in changelogs, public manifests, or SQL logs.

## 18. Key takeaways

**Good parameterization** lets the same changelog operate across multiple environments with controlled differences. **Good default values** keep behavior predictable without hiding mandatory parameters.

Three core principles:

1. **Keep history stable:** values defining the meaning of executed migrations must stay immutable; business changes create new changesets.
2. **Govern inputs:** environment parameters are supplied, validated, and recorded; secrets are never interpolated into SQL.
3. **Verify by outcome:** reproducibility is evaluated through expected SQL, database state, and DATABASECHANGELOG across both fresh-build and upgrade paths.

That is the foundation for deploying schema and data changes with Liquibase in a predictable, auditable manner with a clear rollback plan.
