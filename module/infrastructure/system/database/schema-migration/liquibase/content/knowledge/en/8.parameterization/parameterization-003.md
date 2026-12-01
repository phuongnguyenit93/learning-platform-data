# Property Scope, Declaration Order, and Precedence in Liquibase

## 1. The problem to solve

Liquibase allows using **properties** or **changelog parameters** to reuse values such as schema names, table names, data types, and technical constants. Instead of hard-coding a schema name into many changesets, we declare it once and reference it with the syntax <code>${property.name}</code>. This reduces duplication and helps apply the same changelog across environments designed to be compatible.

However, parameterization raises three additional questions that must be answered clearly:

1. **Scope:** which changelogs, environments, and DBMSs can use the property? Is a property in a parent changelog visible in child changelogs?
2. **Order:** if a property is declared in multiple places, does declaring it before or after an <code>include</code> statement matter?
3. **Precedence:** when the same name is supplied from the CLI, a configuration file, Spring Boot, and the changelog, which value does Liquibase use?

This lesson belongs to the **Parameterization** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The entire module focuses on managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Understanding property scope and precedence accurately is essential for migrations to be repeatable and verifiable across all environments.

**Objective:** after studying this lesson, readers can build a value-source map for a property, predict the value substituted into SQL, prevent accidental duplicate declarations, and verify the actual parameter set before running <code>update</code>.

## 2. Distinguishing three easily confused concepts

| Concept | What is it for? | Example | Notes |
|---|---|---|---|
| **Changelog parameter** | Replaces a symbolic string in the changelog definition with a supplied value | <code>${app.schema}</code> in <code>schemaName</code> | The property is resolved in the changelog context, not as a runtime SQL variable |
| **Liquibase runtime configuration** | Controls connection, root changelog, driver, default schema, contexts, labels, and CLI behavior | <code>url</code>, <code>changeLogFile</code>, <code>defaultSchemaName</code> | Has its own configuration-source/override rules depending on version and integration |
| **Environment variable / Spring property** | Supplies values to the process, pipeline, or application configuration | <code>APP_SCHEMA</code>, <code>spring.liquibase.parameters.appSchema</code> | Not every arbitrary environment variable automatically becomes a changelog parameter |

This distinction is critical. For example, <code>defaultSchemaName=app</code> is a Liquibase configuration option, whereas <code>${app.schema}</code> is a substitution placeholder in the changelog. Both values may be set identically, but Liquibase does not force them to stay synchronized. If a changeset contains <code>schemaName: ${app.schema}</code>, you must know exactly how the <code>app.schema</code> parameter was supplied.

Furthermore, **a changelog parameter is not a SQL bind parameter**. String substitution in a table name, schema name, or SQL does not provide the same protection and type checking as placeholders in a JDBC prepared statement. Never accept object names or SQL expressions from untrusted input and pass them directly into a changelog.

## 3. Syntax for declaring and using properties

YAML changelog example:

~~~yaml
databaseChangeLog:
  - property:
      name: app.schema
      value: inventory

  - property:
      name: app.indexPrefix
      value: idx_inv

  - changeSet:
      id: 001-add-product-index
      author: db-team
      changes:
        - createIndex:
            schemaName: ${app.schema}
            tableName: product
            indexName: ${app.indexPrefix}_product_code
            columns:
              - column:
                  name: code
~~~

Provided no value is supplied from another source with higher precedence and the two declarations above take effect, Liquibase replaces <code>${app.schema}</code> with <code>inventory</code> and <code>${app.indexPrefix}</code> with <code>idx_inv</code>. The expected index name is <code>idx_inv_product_code</code>.

On a database where the actual schema and table exist as expected, SQL preview commands help verify that the operation targets the right object. Do not look solely at the YAML file and assume the final SQL with certainty, because an external parameter source may already have been registered earlier.

When naming properties, you should:

- Use names that express intent, such as <code>inventory.schema</code>, <code>audit.indexPrefix</code>, or <code>migration.batchSize</code>.
- Avoid overly generic names like <code>name</code>, <code>schema</code>, or <code>value</code> in a repository with multiple changelogs.
- Keep casing and separator conventions consistent; do not assume every integration normalizes names the same way.
- Maintain an inventory of which properties are supplied by pipelines and which have defaults in the changelog.
- Avoid putting passwords, tokens, or sensitive data into substitutions that could appear in SQL previews and logs.

## 4. Property scope: changelog, included files, and environment

### 4.1. Properties shared across changelogs

In a common structure, the root changelog contains shared declarations before loading child changelogs. Two-file illustrative example **within the lesson content**, without requiring extra physical files to be created:

Root changelog <code>db.changelog-master.yaml</code>:

~~~yaml
databaseChangeLog:
  - property:
      name: inventory.schema
      value: inventory

  - property:
      name: inventory.auditPrefix
      value: audit_

  - include:
      file: db/changelog/001-create-product.yaml
~~~

Child changelog <code>001-create-product.yaml</code>:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-product
      author: db-team
      changes:
        - createTable:
            schemaName: ${inventory.schema}
            tableName: product
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

The design intent is to declare <code>inventory.schema</code> once in the root changelog so changes loaded afterward can use it. External parameter configuration can still influence the effective value. Confirm changelog loading order and parameter scope for your Liquibase version.

### 4.2. Global and local scope

Some Liquibase versions support the <code>global</code> attribute on a <code>property</code> declaration. When supported, a **global** configuration makes the property usable outside the declaring file; setting <code>global: false</code> can restrict the property to the current changelog. Exact scope and behavior depend on the version, so verify support before deploying.

Example of the local declaration concept in a supporting version:

~~~yaml
databaseChangeLog:
  - property:
      name: local.indexPrefix
      value: idx_product
      global: false

  - changeSet:
      id: 002-index-product-status
      author: db-team
      changes:
        - createIndex:
            tableName: product
            indexName: ${local.indexPrefix}_status
            columns:
              - column:
                  name: status
~~~

Local properties are useful when the same technical name may appear in multiple child changelogs without wanting them to affect each other unintentionally. Do not infer that <code>global: false</code> creates a local variable for a single changeset: the property boundary relates to **the changelog containing the declaration**, not simply the nearest changeset block.

If the version in use does not support local scope in the desired way, use module-specific prefixes in property names and centralize declarations; do not assume the feature will work automatically.

### 4.3. Environment and DBMS scope

In a changelog, a <code>property</code> declaration can include conditions such as <code>context</code> or <code>dbms</code> to choose a value appropriate for the environment or database management system. For example:

~~~yaml
databaseChangeLog:
  - property:
      name: audit.timestampType
      value: timestamptz
      dbms: postgresql

  - property:
      name: audit.timestampType
      value: datetime2
      dbms: mssql

  - changeSet:
      id: 003-create-audit-event
      author: db-team
      changes:
        - createTable:
            tableName: audit_event
            columns:
              - column:
                  name: created_at
                  type: ${audit.timestampType}
~~~

On PostgreSQL, the property declaration tagged <code>postgresql</code> is intended to supply <code>timestamptz</code>; on SQL Server, the declaration tagged <code>mssql</code> is intended to supply <code>datetime2</code>. Test on the exact DBMS because syntax and substitution support in each change attribute can depend on the Liquibase version.

Another example distinguishing environments:

~~~yaml
databaseChangeLog:
  - property:
      name: inventory.schema
      value: inventory_dev
      context: dev

  - property:
      name: inventory.schema
      value: inventory_prod
      context: prod
~~~

The example above is only meaningful when **an actual context filter is passed and verified**. Do not assume omitting a filter excludes every context-qualified declaration; some selection modes can allow multiple declarations to qualify. In that case, first-declaration precedence can yield an unexpected result.

**Contexts and labels are not synonymous with property scope.** They are also used to select changesets, so do not automatically assume all properties support the exact same set of conditions or syntax as a changeset. Distinguish selecting *values* from selecting *changes to execute*.

## 5. Declaration order: why position matters so much

### 5.1. Declare before first use

In a changelog with multiple <code>include</code> entries, Liquibase processes declarations and changes according to its changelog-reading mechanics. Therefore, the safe convention is to **declare shared parameters before the files that use them**.

Recommended example:

~~~yaml
databaseChangeLog:
  - property:
      name: inventory.schema
      value: inventory

  - include:
      file: db/changelog/010-tables.yaml

  - include:
      file: db/changelog/020-indexes.yaml
~~~

Risky example:

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/010-tables.yaml

  - property:
      name: inventory.schema
      value: inventory
~~~

If the earlier included file already needs <code>${inventory.schema}</code>, do not trust that a later declaration will retroactively backfill or update places already parsed. Specific behavior can vary across parsers/versions; the most verifiable approach remains placing parameters ahead of usage and running <code>validate</code> and <code>update-sql</code> on the assembled changelog.

### 5.2. The first declaration usually decides the value

A defining rule of changelog parameters in Liquibase is that **the first matching registered value is typically retained**; re-declaring the same name later should not be treated as a variable assignment that overwrites it. This is why care is needed with duplicate names across multiple included files.

Example:

~~~yaml
databaseChangeLog:
  - property:
      name: inventory.schema
      value: inventory_a

  - property:
      name: inventory.schema
      value: inventory_b

  - changeSet:
      id: 004-check-schema
      author: db-team
      changes:
        - createTable:
            schemaName: ${inventory.schema}
            tableName: schema_probe
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

With the same effective context, the <code>inventory_a</code> declaration comes first. Do not design migrations assuming the second declaration will change the schema name to <code>inventory_b</code>. In particular, when a parameter has already been supplied via the CLI or an integration mechanism before reading the changelog, declarations inside the changelog may not be the winning source.

To vary values between environments, supply parameters via a managed environment mechanism or use verifiable <code>context</code>/<code>dbms</code> conditions rather than intentionally defining duplicates hoping a later one overrides an earlier one.

### 5.3. Order in include and includeAll

With explicit <code>include</code>, order is shown by the position of entries in the root changelog. With <code>includeAll</code>, listing multiple files is affected by sorting rules, resource filters, and customization options of the Liquibase version. Thus, if an important property value depends on ordering across multiple files, do not rely on filenames by coincidence.

A maintainable architecture is:

1. The root changelog declares default properties or loads a dedicated parameter file first.
2. Child changelogs only consume published properties; avoid re-declaring shared names.
3. New migrations use distinct changeset identifiers and do not modify released changesets.
4. The pipeline pins the changelog and Liquibase version, then inspects expected SQL before running.

## 6. Precedence between external sources and changelog declarations

For a given property, distinguish **configuration source precedence** from **property registration order inside the changelog**. These are two related but non-identical mechanisms.

### 6.1. Common parameter sources

| Value source | Typical usage | What to verify |
|---|---|---|
| Liquibase command-line parameters | Pass values via <code>-Dname=value</code> in supported versions | Option order and exact CLI syntax |
| Defaults / properties file | Properties read when launching Liquibase | Exact file and how values map to changelog parameters |
| Java system properties | Properties supplied to the JVM running Liquibase | Which values the adapter/launcher forwards to Liquibase |
| Environment variables | Environment values supported by the CLI or wrapper | Variable names, precedence rules, and whether variables convert to changelog parameters |
| Spring Boot | <code>spring.liquibase.parameters.*</code> via Spring configuration mechanics | Resolved values after profiles, env, and command-line properties bind |
| <code>property</code> tag in changelog | Defaults/values conditioned on DBMS or context | Read order, scope, and name collisions |

In many usages, parameters supplied **outside the changelog** are registered before reading the changelog and thus can take precedence over default values declared with <code>property</code>. However, **there is no single precedence table guaranteed across every CLI version, Spring Boot release, Maven/Gradle plugin, and wrapper**. The order among CLI flags, defaults files, environment variables, and Java system properties must be confirmed for the exact tool/version in use.

Do not infer that all environment variables are used by Liquibase to substitute <code>${...}</code>. CLI variables like <code>LIQUIBASE_COMMAND_URL</code> typically configure the connection; they do not automatically create a changelog parameter named <code>inventory.schema</code>. To use arbitrary variables, perform an explicit pass/mapping step via a mechanism supported by the integration.

### 6.2. Example supplying parameters at runtime

Suppose the changelog has a default:

~~~yaml
databaseChangeLog:
  - property:
      name: inventory.schema
      value: inventory_local

  - changeSet:
      id: 005-create-category
      author: db-team
      changes:
        - createTable:
            schemaName: ${inventory.schema}
            tableName: category
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Reference CLI example:

~~~bash
liquibase --defaults-file=./liquibase-staging.properties -Dinventory.schema=inventory_stage update-sql
~~~

In versions supporting this <code>-D</code> mechanism, the value <code>inventory_stage</code> is supplied externally before the changelog runs. The expectation is that SQL targets the staging schema instead of the default <code>inventory_local</code>. **Always verify using the actual generated SQL and the help command of your Liquibase version**, since how changelog parameters are supplied can vary by adapter and version.

This example does not mean you should set username, password, or JDBC URL under the name <code>inventory.schema</code>. Each configuration group has its own purpose; managing each group clearly prevents targeting the wrong migration environment.

### 6.3. Decision table for name collisions

| Situation | Safe interpretation |
|---|---|
| Two <code>property</code> entries with the same name and same scope/conditions in one changelog | The earlier declaration may win; treat as a design bug to eliminate |
| Root and child changelogs declare the same shared name | Watch load order carefully; do not expect child to override parent |
| Property declared after its usage | Do not rely on the parser backtracking to substitute; move the declaration earlier |
| CLI value and changelog value share the same name | Verify which source wins for your version/adapter; check SQL preview |
| Properties with the same name but different <code>dbms</code> | Only one value should match the target DBMS; test missing or overlapping cases |
| Properties with the same name but different <code>context</code> | Ensure the active filter makes the qualifying declaration set unambiguous |
| Global and local properties share the same name | Check version support and scope boundaries; prefer distinct names |

These rules should be codified as repository conventions so reviewers do not have to guess from file positions.

## 7. Properties in Spring Boot and CI/CD pipelines

### 7.1. Passing parameters via Spring Boot

Spring Boot supports mapping properties into changelog parameters via <code>spring.liquibase.parameters</code> in the appropriate configuration. For example:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    parameters:
      inventory.schema: ${APP_SCHEMA:inventory}
      inventory.auditPrefix: audit_
~~~

In this example, <code>${APP_SCHEMA:inventory}</code> is a placeholder processed by Spring from the application environment; only after Spring resolves it is the value passed as changelog parameter <code>inventory.schema</code>. Meanwhile, <code>${inventory.schema}</code> inside the changelog is substituted by Liquibase when reading the migration. The two placeholder layers share similar syntax, yet have different processors and execution times.

What to verify at runtime:

- Which Spring profile is active, and which configuration sources override properties?
- Does Liquibase use the application datasource or a dedicated datasource?
- What is the actual resolved value of <code>spring.liquibase.parameters.inventory.schema</code>?
- Does the changelog path point to the exact artifact containing the reviewed version?
- Is another CI/CD job also running migrations against that database?

If the application has multiple instances and a pipeline already owns migration execution, you can configure <code>spring.liquibase.enabled=false</code> at runtime for application instances according to the release strategy. Enabling auto-run just to inspect parameters could accidentally execute a real migration.

### 7.2. Separating environments via CI/CD

A pipeline can supply values such as business schema, DBMS, context filter, and connection accounts from per-environment configuration/secrets. However, draw sharp boundaries:

- **Changelog parameter** determines strings substituted inside the migration, e.g., <code>inventory.schema</code>.
- **Connection configuration** determines which database the job connects to.
- **Context/label filter** determines which changesets qualify to run.
- **Default schema** can affect changes that do not explicitly specify a schema.

Do not assume setting changelog parameter <code>inventory.schema=inventory_prod</code> also changes <code>defaultSchemaName</code>, or vice versa. If two settings both represent the desired schema, the pipeline should check their consistency.

Example manifest for a preflight run:

~~~yaml
release: inventory-service-2026.11
environment: staging
liquibase:
  version: "<pinned-version>"
  changelog: db/changelog/db.changelog-master.yaml
  database: inventory
  defaultSchema: inventory_stage
  contexts: staging
  parameters:
    inventory.schema: inventory_stage
    inventory.auditPrefix: audit_
checks:
  propertySourcesReviewed: pending
  changelogValidated: pending
  pendingChangesetsReviewed: pending
  updateSqlReviewed: pending
~~~

This is an example **cross-check record**, not a mandatory direct Liquibase format. Checks should only be marked passing after obtaining evidence. Do not record secrets or dump all environment variables into logs.

## 8. Processing order and impact on schema changes

A common mistake is treating properties like program variables that can be reassigned anywhere. In Liquibase, a changelog primarily describes change history, not an ordinary imperative script. Outcomes also depend on when the parser reads properties, applies conditions, and generates substitutions for each change.

Consider a release workflow:

1. Liquibase initializes with connection configuration, changelog path, and parameters from external sources.
2. Liquibase reads the root changelog and included files according to the changelog structure.
3. Qualifying property declarations are registered by scope/order.
4. Placeholders <code>${...}</code> are resolved as the relevant changelog portion is parsed.
5. Liquibase reconciles changesets against the history table, execution conditions, and checksums; then prepares SQL operations.
6. Preview or update commands generate SQL based on database state and configuration at runtime.

This is a conceptual model for understanding value sources, not a guarantee of every internal step across all parser versions. In practice, trust only the verified results of the Liquibase version used by the project.

### 8.1. Impact on checksums and history

A changeset is identified by Liquibase via id, author, and changelog path (or logical file path when used). Deployment history and checksums help detect unexpected content modifications.

Changing a property declaration or an externally supplied value can cause the expected SQL to differ across environments, even while the changeset keeps the same name. Do not rely solely on checksums to prove parameters, schema names, or data were identical across every deployment: checksum mechanics and calculation timing depend on change type and tool version.

Operational principles:

- **Do not edit already-deployed changesets** just to change a desired property value.
- Manage parameter sets per environment alongside the artifact/release.
- For new schema or data changes, create new changesets and evaluate application compatibility.
- When a checksum mismatch occurs, investigate the origin of the change before considering any checksum-handling action.
- For rollback, also inspect the effective parameters of the rollback SQL; rollback may be unsafe if schema or data changed since the update.

### 8.2. Parameters do not guarantee safe repeatable migrations

Replacing <code>${inventory.schema}</code> with another schema does not mean the migration automatically adapts to every environment. DBMSs can differ in data types, table-creation privileges, index syntax, and transactions. Preconditions must express valid assumptions, migrations must be tested on the target DBMS, and large data changes require a dedicated plan.

If a property is not resolved, Liquibase or the DBMS may throw an error or generate unexpected SQL depending on context. Pipelines should fail early via validation, required-parameter checks, and actual SQL review rather than counting on errors to surface in one fixed way.

## 9. Practice predicting values: three cases

### Case A — Duplicate property in one changelog

~~~yaml
databaseChangeLog:
  - property:
      name: app.schema
      value: first_schema
  - property:
      name: app.schema
      value: second_schema
~~~

**Analysis:** two declarations with the same name and identical conditions constitute a conflict. Under the rule that the first matching value is typically retained, the expected value is <code>first_schema</code> if no external source supplied it first. Do not design a system relying on the later declaration overriding; remove the duplicate and verify with SQL preview.

### Case B — External value present

Changelog:

~~~yaml
databaseChangeLog:
  - property:
      name: app.schema
      value: local_schema
~~~

The pipeline supplies changelog parameter <code>app.schema=stage_schema</code> through a supported integration.

**Analysis:** the external value may be registered before reading the changelog, so <code>stage_schema</code> may be the effective value. To conclude with certainty, check the specific integration's precedence and SQL preview; do not look only at the <code>local_schema</code> declaration.

### Case C — Two declarations with different contexts

~~~yaml
databaseChangeLog:
  - property:
      name: app.schema
      value: stage_schema
      context: staging

  - property:
      name: app.schema
      value: prod_schema
      context: prod
~~~

**Analysis:** the intent is to select the schema by environment. If the <code>staging</code> filter is actually supplied and only the staging declaration qualifies, then <code>stage_schema</code> is the expected outcome. If the filter is left blank or wrong, an unwanted selection may occur; do not guess—verify the qualifying property set and expected SQL.

These three cases illustrate that **scope and conditions determine which declarations are valid, order determines which declaration comes first, and external sources can take effect before both**.

## 10. Property verification procedure before running Liquibase

When preparing a release, the team should apply the following steps:

1. **Pin the artifact and Liquibase version.** Record commit, changelog path, JDBC driver, and DBMS.
2. **List critical properties.** Especially schema names, table names, indexes, data types, and parameters related to data changes.
3. **Build a value-source map.** For each name, specify which changelog declares it, whether any CLI/Spring/CI source passes it beforehand, and whether <code>context</code>/<code>dbms</code> or <code>global</code> restrictions apply.
4. **Check include and declaration order.** Ensure properties are defined before child files use them; eliminate unintended duplicate names.
5. **Verify effective configuration.** Check database, schema, context filter, label filter, and parameter sources for the target environment.
6. **Run validate and status with the exact same configuration.** Confirm the changelog is valid and pending changesets match the expected scope.
7. **Generate and review SQL.** Read post-substitution object names, conditions, destructive DDL, seed data, history schema, and privileges.
8. **Keep parameters unchanged for update.** If the release, filters, or properties change after preview, re-run affected verification steps.
9. **Verify after deployment.** Cross-check DATABASECHANGELOG, schema state, and application results; record a manifest for traceability.

Reference CLI commands:

~~~bash
liquibase --defaults-file=./config/liquibase-staging.properties validate
liquibase --defaults-file=./config/liquibase-staging.properties status --verbose
liquibase --defaults-file=./config/liquibase-staging.properties update-sql
~~~

These commands must be tested with version-appropriate syntax. Do not use different parameters/secrets between the status, preview, and intended update steps. A successful validate does not prove a SQL statement will execute safely against production data.

### 10.1. Source and value tracking table

| Property | Intended source | Scope/condition | Verified effective value | Evidence |
|---|---|---|---|---|
| <code>inventory.schema</code> | Spring Boot or CLI parameter | Per environment | <code>inventory_stage</code> | SQL preview targeting staging schema |
| <code>inventory.auditPrefix</code> | Root changelog | Shared across child changelogs | <code>audit_</code> | Object names in SQL preview |
| <code>audit.timestampType</code> | Property with <code>dbms</code> | PostgreSQL | <code>timestamptz</code> | Column creation SQL and target DBMS |

These are illustrative values; deployers may only mark PASS after verifying the real target environment. Do not place passwords, tokens, or strings containing credentials in this table.

## 11. Common errors and fixes

| Symptom | Common cause | Resolution |
|---|---|---|
| Property does not seem to pick up the new value | Another declaration or external source already registered the same name earlier | Identify the winning source, remove duplicates, and preview SQL |
| Property works in one changelog but is missing in another | Local/global scope, include order, or version differences | Check scope boundaries and move declaration before usage |
| Migration uses the wrong schema in production | Missing context filter, duplicate property, or wrong CI parameter supplied | Check filters, value-source table, and SQL preview |
| Command runs with different values than dev machine | Java system property, environment variable, Spring profile, or defaults-file | Compare resolved configuration on the runner |
| Changed property, but existing table did not change | Corresponding changeset already recorded as executed | Create a new migration; do not edit history to force a rerun |
| Checksum mismatch reported | Deployed changelog content was modified or definition differs | Compare original artifact and assess before taking action |
| Placeholder remains in SQL or generates wrong object name | Missing property, misspelled name, or unmet context/dbms condition | Check parameter catalog and conditions |
| SQL differs unexpectedly across environments | DBMS/context-scoped properties or inconsistent runtime sources | Cross-check each parameter set and DBMS; run appropriate tests |
| Sensitive data leaked in logs/preview | Using substitution for secrets or dumping config | Move secrets to a proper manager; redact logs |

An anti-pattern to avoid is directly editing the <code>DATABASECHANGELOG</code> table or clearing checksums to force Liquibase to pick up another property. That makes deployment history hard to reconcile and does not fix the root cause of misconfiguration.

## 12. Review checklist before approving a parameterized migration

- [ ] Every property has a clear name, owner, and defined value source.
- [ ] Shared properties are declared or passed before child changelogs use them.
- [ ] No accidental duplicate names exist; if <code>context</code>/<code>dbms</code> conditions are used, all branches are verified.
- [ ] Scope features such as <code>global: false</code> are verified on the actual Liquibase version.
- [ ] CLI, defaults, environment variables, Java, Spring Boot, and CI/CD have no unexplained overrides.
- [ ] Changelog parameters and connection/default schema settings are cross-checked independently.
- [ ] SQL preview shows the exact substituted schema, table, column, index, data type, and data values.
- [ ] The exact same artifact, filters, and parameters will be used for update.
- [ ] Deployed changesets remain immutable; new changes get new changesets and an appropriate rollback/forward-fix plan.
- [ ] Untrusted data, passwords, or tokens are not fed into string substitution inside the changelog.
- [ ] Validate, status, and SQL review results are recorded in the pipeline.

## 13. Key takeaways

When encountering <code>${property.name}</code> in Liquibase, trace backward: **supply source → applicable scope → context/dbms conditions → registration order → effective value**. Properties in a changelog should not be used like arbitrarily reassignable variables; the first matching declaration and previously supplied sources can determine the value. Local/global capabilities must also be confirmed for your specific version.

Parameterization enables reusing changelogs across environments, yet safety comes from verifying actual values and post-substitution SQL. Combining clear naming rules, well-ordered changelogs, governed CI/CD configuration, and SQL review before update keeps migration history consistent, makes rollback or remediation easier, and reduces the risk of applying schema changes to the wrong object.
