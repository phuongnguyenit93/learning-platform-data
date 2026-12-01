# Property Substitution in Object Names and Configuration Values

## 1. Why parameterize a changelog?

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners need to manage schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment deployments, and Spring Boot or CI/CD integration. A practical problem is that **the same migration intent** may require different schema names, table names, index names, or configuration values across environments.

For example, a team deploys the invoice table into the `billing_dev` schema during testing, but into the `billing` schema in production. Hard-coding every name across multiple copies of a changelog easily causes content drift and makes history hard to manage. Liquibase provides **changelog properties** (changelog attributes/parameters) to write placeholders of the form `${propertyName}` in values where Liquibase supports substitution.

Core idea:

- **Changelog** describes the change to be executed.
- **Property** is a name-value pair declared in the changelog or passed in from the deployment process in a way supported by the Liquibase version.
- **Placeholder** `${propertyName}` is the position to be replaced with the property value.
- **Liquibase** resolves the appropriate values before generating/sending SQL to the DBMS.
- **DBMS** still validates the final SQL syntax, object names, privileges, and actual data.

Visual example:

```text
Changelog: schemaName = ${targetSchema}
           tableName  = ${tablePrefix}invoice

Property:  targetSchema = billing
           tablePrefix  = acct_

Result:    schemaName = billing
           tableName  = acct_invoice
```

This feature is called **property substitution**. It is useful when substituting properties into *values* of change types such as `schemaName`, `tableName`, `indexName`, `constraintName`, or `defaultValue`. It does not automatically make all parameters safe, does not automatically create missing schemas, and does not turn hand-written SQL into SQL portable across every DBMS.

### Learning objectives

After this lesson, you can:

1. Create and use properties in a YAML changelog.
2. Substitute properties into object names and configuration values supported by Liquibase.
3. Distinguish Liquibase properties from environment variables, Spring Boot configuration, and JDBC bind parameters.
4. Choose value sources, resolve naming collision risks, and verify substitution results.
5. Reuse the same changelog template across environments without accidentally modifying another schema or corrupting changeset history.
6. Verify SQL, preconditions, and rollback plans before running an actual migration.

## 2. Syntax and property resolution lifecycle

The standard reference form in Liquibase is:

```text
${propertyName}
```

The property name is placed inside curly braces, and this reference sits within the **value** of an attribute that Liquibase can process. For example:

```yaml
tableName: ${customerTable}
schemaName: ${targetSchema}
indexName: idx_${customerTable}_status
```

The resulting value is a text string at the corresponding position. If `customerTable = customer`, `idx_${customerTable}_status` becomes `idx_customer_status`. A placeholder can also sit between name components; it does not have to replace the entire field.

Conceptually, the process unfolds as follows:

```mermaid
flowchart TD
    A["Changelog file"] --> C["Liquibase loads changesets"]
    B["Property source"] --> C
    C --> D["Resolve ${...} expressions"]
    D --> E["Generate change/SQL for target DBMS"]
    E --> F["JDBC sends SQL"]
    F --> G["DBMS validates and executes"]
    G --> H["Liquibase manages DATABASECHANGELOG"]
```

This is a logical diagram, not a guarantee that every field, every SQL file, and every changelog format is processed identically. Substitution scope, how properties are loaded, and source precedence depend on the Liquibase version, change type, and integration mechanism. For critical migrations, **the generated SQL is the actual evidence of which values were substituted**.

### 2.1. Properties are configuration data, not YAML structure

A valid and purposeful example:

```yaml
- createTable:
    schemaName: ${targetSchema}
    tableName: ${invoiceTable}
```

Conversely, do not assume Liquibase lets you use properties to arbitrarily construct YAML keys or replace an entire changeset structure:

```yaml
# Do not use structural substitution like this:
- ${operationName}:
    tableName: invoices
```

Keys such as `createTable`, `addColumn`, `columns`, and `changes` are changelog syntax elements. Property substitution is used for **supported values**, while selecting change types must be expressed explicitly via the changelog, preconditions, or appropriate branches/changesets.

### 2.2. Pay attention to data types

When writing `defaultValue: ${initialStatus}`, the value is interpreted in the context of the `defaultValue` field. Liquibase does not magically convert every string into the desired SQL type. Choose the right attribute for the data field:

| Intent | Common Liquibase attribute | Example |
|---|---|---|
| String default value | `defaultValue` | `${initialStatus}` |
| Numeric default value | `defaultValueNumeric` | `${initialRetryCount}` |
| Boolean default value | `defaultValueBoolean` | `${enabledByDefault}` |
| Database-computed expression | `defaultValueComputed` | `CURRENT_TIMESTAMP` |
| Schema name | `schemaName` | `${targetSchema}` |
| Table name | `tableName` | `${tablePrefix}invoice` |

Check how the specific change type and DBMS interpret these values. For example, `CURRENT_TIMESTAMP` is a SQL expression; placing it in a string default field in an inappropriate change may cause the database to store literal text instead of a timestamp value.

## 3. Declaring properties directly in a YAML changelog

When values are stable and belong to the changelog design, you can declare `property` entries inside `databaseChangeLog`:

```yaml
databaseChangeLog:
  - property:
      name: targetSchema
      value: billing

  - property:
      name: tablePrefix
      value: acct_

  - property:
      name: initialStatus
      value: PENDING

  - changeSet:
      id: 001-create-invoice
      author: schema-team
      changes:
        - createTable:
            schemaName: ${targetSchema}
            tableName: ${tablePrefix}invoice
            columns:
              - column:
                  name: invoice_id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: status
                  type: varchar(24)
                  defaultValue: ${initialStatus}
                  constraints:
                    nullable: false
```

In this example, if the property values are applied as declared, Liquibase directs table creation to `billing.acct_invoice` and defines the default value `PENDING` for the `status` column. This is a syntax illustration; whether execution succeeds still depends on the `billing` schema already existing, the connecting user's privileges, syntax supported by the DBMS, and other conditions.

An important point about self-containment: properties inside the same changelog help readers understand a placeholder's meaning without guessing values from an external pipeline. However, **environment-specific values** usually need to be supplied by the deployment process rather than hard-coded in a single shared file. Do not define the same name across multiple sources without verifying the precedence rules of the Liquibase version in use.

### 3.1. Substituting multiple related object names consistently

When creating related tables, indexes, or constraints, use a consistent set of properties. Continuing the `acct_invoice` table example:

```yaml
  - changeSet:
      id: 002-add-invoice-status-index
      author: schema-team
      changes:
        - createIndex:
            schemaName: ${targetSchema}
            tableName: ${tablePrefix}invoice
            indexName: idx_${tablePrefix}invoice_status
            columns:
              - column:
                  name: status
      rollback:
        - dropIndex:
            schemaName: ${targetSchema}
            tableName: ${tablePrefix}invoice
            indexName: idx_${tablePrefix}invoice_status
```

This YAML snippet is a **continuation inside `databaseChangeLog`** of the previous example, not a standalone complete changelog file. Notice that `tablePrefix` appears in both `tableName` and `indexName`: if you substitute the prefix in one place but miss it elsewhere, Liquibase may create the index or roll back the wrong object.

Substituting constraint, sequence, or index names with properties is especially useful when an organization follows uniform naming rules. Still, check each DBMS's identifier length limits, reserved keyword lists, and case-sensitivity rules. String concatenation can produce names that are too long or invalid if prefix values are not controlled.

## 4. Substitution in configuration values and data

Beyond object names, properties can represent change type values such as initial status, column length, schema options, or data types. Distinguish between:

- **Values used to construct SQL/DDL:** e.g., `columnType`, `defaultValue`, or tablespace names.
- **Business data values:** e.g., status `PENDING` or configuration code `invoice_enabled`.
- **Liquibase runtime configuration:** e.g., JDBC URL, credentials, changelog file, context/label filters, or default schema.

The first two groups may appear inside changesets when the change genuinely requires them; the last group belongs to how the tool is invoked and should be managed by the configuration source of the CLI, Spring Boot, or CI/CD. Do not assume every tool configuration field can be substituted via placeholders inside the changelog.

### 4.1. Seed/initial data example

```yaml
databaseChangeLog:
  - property:
      name: featureCode
      value: invoice_auto_validation

  - property:
      name: enabledInitially
      value: "false"

  - changeSet:
      id: 010-add-feature-flag
      author: schema-team
      changes:
        - insert:
            tableName: feature_flag
            columns:
              - column:
                  name: code
                  value: ${featureCode}
              - column:
                  name: enabled
                  valueBoolean: ${enabledInitially}
```

The example assumes the `feature_flag` table already has two matching columns and the configuration code does not yet exist. If this changeset runs against a database containing a duplicate key record, the `INSERT` statement may fail. Property substitution **does not** provide duplicate-write protection or automatically turn an `INSERT` into an upsert.

### 4.2. Substitution in hand-written SQL

You may need properties inside a SQL statement processed by Liquibase, for example:

```yaml
- changeSet:
    id: 020-normalize-status
    author: schema-team
    changes:
      - sql:
          sql: >
            UPDATE ${targetSchema}.${tablePrefix}invoice
            SET status = 'PENDING'
            WHERE status IS NULL
```

This example illustrates property placement in a SQL statement. Expression expansion across `sql`/`sqlFile` forms, delimiter handling, and escape character behavior must be verified against the change type and Liquibase version. In particular, properties in hand-written SQL are **pre-execution text replacement**, not JDBC `PreparedStatement` bind parameters.

If a property value can be controlled by external users, direct insertion can break the SQL statement or open the door to SQL injection. Do not feed request input, unvalidated tenant names, or customer data into placeholders used to construct SQL.

## 5. Sources of property values

A property can come from a changelog declaration or a corresponding parameter-passing mechanism of the Liquibase runtime environment. Common architectural sources include:

| Source | Usage scope | Points to verify |
|---|---|---|
| `property` declaration in changelog | Fixed values, easy to read alongside the migration | Do not commit secrets or production-specific values to Git |
| Changelog parameters via Liquibase CLI, e.g. `-Dname=value` | Pipelines or deployment operations | Syntax and placement vary by version; do not expose sensitive values in command history |
| Configuration provided by a Java application to Liquibase | Programmatic or Spring Boot integration | Ensure parameters are forwarded to **changelog parameters** |
| Scripts/CI/CD reading values from environment config | Separating dev/test/prod | Environment variables must be **mapped** to the appropriate Liquibase parameter mechanism |
| Secret manager | Supplying connection credentials | Do not treat changelog placeholders as a secret-decryption tool |

Avoid assuming that simply declaring a `TARGET_SCHEMA` OS environment variable means `${targetSchema}` in the changelog will automatically receive that value. Environment variables, Spring Boot's configuration system, and changelog properties are configuration spaces that can be **linked through proper configuration**, but they do not always auto-bind under the same rules.

### 5.1. Example passing parameters outside the changelog

When you want to vary the schema per environment, you can **remove the three fixed `property` declarations** in the section 3 example and let the pipeline supply all properties. Command-line illustration using the `-D` parameter definition mechanism supported by applicable Liquibase versions:

```bash
liquibase --changelog-file=db/changelog.yaml   -DtargetSchema=billing_dev   -DtablePrefix=dev_   -DinitialStatus=PENDING   update-sql
```

This is illustrative syntax for a CLI that supports `-D` and the `update-sql` SQL generation command. Confirm current options using the documentation for your **exact Liquibase version**; on some versions or wrappers, option syntax and ordering may differ. The command above only **previews the SQL**; it does not mean `update` has run.

Only after verifying the database, schema, privileges, and expected SQL should you run the appropriate execution command:

```bash
liquibase --changelog-file=db/changelog.yaml   -DtargetSchema=billing_dev   -DtablePrefix=dev_   -DinitialStatus=PENDING   update
```

The command can be formatted on a single line if your shell environment does not support `\` line continuation as in Bash examples. Do not put credentials in the command; use protected connection configuration and runtime secrets.

**Do not mix two ways of supplying the same property name in the example above** without verifying the precedence rules of your active configuration. Liquibase has specific rules on scope, definition order, and property handling; concluding "which value definitely overrides which" should not be inferred solely from intuition about environment variables. The safe approach is to have one authoritative source per property per environment, then inspect the actual SQL.

### 5.2. Using Spring Boot

Spring Boot has its own configuration placeholder resolution mechanism; for instance, `${DB_URL}` in `application.yml` is interpreted by Spring when reading configuration, which is **not automatically a Liquibase changelog parameter**. Additionally, `spring.liquibase.change-log` specifies the changelog file to run, while datasource, username, password, default schema, or label/context filters belong to startup configuration.

If the application needs to pass a `targetSchema` property into the changelog, use the parameter-passing mechanism supported by your integrated Spring Boot/Liquibase version or configure Liquibase programmatically. Verify at the end that Liquibase receives the exact parameter and the substituted SQL points to the intended schema. Do not assume placing an arbitrary property under `spring.liquibase` will automatically populate every `${...}` in the changelog.

### 5.3. Per-environment configuration

A sound design should have an explicit configuration map:

| Environment | targetSchema | tablePrefix | Reason |
|---|---|---|---|
| Dev | `billing_dev` | `dev_` | Isolated experimentation |
| Test | `billing_test` | `test_` | Integration testing |
| Staging | `billing_stage` | `stage_` | Pre-deployment verification |
| Production | `billing` | `acct_` | Approved names |

This is only a sample value table, not a mandatory naming convention. If each environment already has an isolated database or schema, adding a prefix may be **unnecessary**. Do not introduce variations into object names merely because the tool supports parameterization; that can complicate application queries and migration history.

## 6. Object names are identifiers, not ordinary SQL strings

Using properties for `schemaName`, `tableName`, `indexName`, `columnName`, or `constraintName` requires understanding how the DBMS handles **identifiers**.

### 6.1. Naming and quoting rules

Database engines have different limits on length and valid characters; some normalize case for unquoted names, while others support names containing spaces when properly quoted. For example:

- Prefix `acct_` combined with `invoice` usually yields a predictable name: `acct_invoice`.
- Prefix `dev-` may produce `dev-invoice`, which easily causes SQL errors if unquoted or unsupported by the DBMS.
- Names like `Order`/`order` may collide with reserved keywords or lead to case differences depending on quoting behavior.
- Overly long names can exceed index or constraint limits on a DBMS.

You can enforce a team-standard set of valid names: starting with a letter or underscore, containing only Latin letters, digits, and underscores, with length bounded by the DBMS. This restriction is an **input validation rule designed by the team**, not a claim that every DBMS uses the exact same identifier grammar.

Liquibase has identifier handling and quoting configuration, yet a name valid in PostgreSQL is not guaranteed to be valid in Oracle, MySQL, or SQL Server. For names requiring special quoting, test the generated SQL on the target DBMS. Avoid concatenating quotes directly into property values if the change type already handles quoting, as that easily causes double-quoting or non-portable SQL.

### 6.2. Controlling dynamically generated name lengths

Suppose an index is named `idx_${tablePrefix}invoice_status`. If the prefix is very long, the index name can exceed DBMS limits. Establish short, stable naming conventions that do not depend on uncontrolled values. Truncating names ad hoc in one environment can cause collisions or prevent rollback from matching the created name.

When changing a prefix, check **every reference**: table names in `createTable`, `addColumn`, `createIndex`, `addForeignKeyConstraint`, preconditions, hand-written SQL statements, and rollbacks. If one location still retains the old name, the migration may execute partially or roll back the wrong object.

## 7. Property substitution differs from JDBC bind parameters

This is a critical boundary for both correctness and security.

**Liquibase changelog property substitution**: substitutes values into change descriptions or generated SQL statements before sending them to the DBMS.

**JDBC bind parameter**: the application sends SQL with parameter markers and supplies typed values via `PreparedStatement`. The driver and DBMS handle the values at data expression positions under prepared statement mechanics; bind parameters are not typically used to substitute table names or schema names.

Safe Java JDBC example for **data values**:

```java
String sql = "UPDATE invoice SET status = ? WHERE invoice_id = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, "PAID");
    statement.setLong(2, 42L);
    statement.executeUpdate();
}
```

Conversely, when you write SQL in a changelog:

```sql
UPDATE ${targetSchema}.${invoiceTable}
SET status = '${newStatus}'
WHERE invoice_id = 42;
```

Property substitution is not equivalent to `setString`. If `newStatus` contains quotes, the SQL syntax can break; if the data source is untrusted, it can cause SQL injection. Therefore, **only supply approved, validated, and source-controlled values to changelog parameters**, especially when properties are embedded in hand-written SQL. Never use property substitution as a SQL builder from user requests.

## 8. Interaction with changeset identity, checksums, and deployment history

Liquibase tracks changeset history using `DATABASECHANGELOG`; changeset identity consists primarily of `id`, `author`, and changelog file path. **Changing a property value does not automatically create a new changeset with a new ID.**

Here is a common misconception:

1. A database has already run changeset `001-create-invoice` with `targetSchema=billing_dev`.
2. The team keeps the same `id`, `author`, and changelog path, then switches to `targetSchema=billing_prod`.
3. The team runs `update` and expects Liquibase to create the table in the new schema.

That expectation is dangerous. For a run-once changeset, Liquibase already has a history record and generally does not treat a parameter change alone as a request to migrate a different object. Depending on the change type, post-resolution checksum, and version, checksum checks or different state outcomes may occur; **changing a property cannot be used as a reliable mechanism to deploy across multiple schemas in the same database**.

Distinguish among:

- **Two different databases**: each database has its own `DATABASECHANGELOG` history, so the same changelog with appropriate environment properties can be applied independently.
- **Two schemas in the same database sharing one Liquibase history table**: changing `targetSchema` with the same changeset identity does not guarantee running twice. You must explicitly design appropriate deployment units, history tables, or changesets.
- **An already-deployed database needing an object rename**: create a new migration changeset such as `renameTable`, `renameColumn`, or an equivalent change, accompanied by an application compatibility and rollback plan.

Checksums track the integrity of a changeset definition; they are not a full schema verification check. How a property change affects checksums depends on Liquibase internals and the change type. Accordingly, parameter changes should be tested against both a database with existing history and a clean database, not only on a fresh database.

### 8.1. Properties and `runAlways`/`runOnChange`

`runAlways` and `runOnChange` are attributes controlling changeset execution:

- `runAlways: true` causes the changeset to be considered for execution on every Liquibase update that selects it.
- `runOnChange: true` allows re-execution according to supported content-change detection mechanics.
- Changing a property **does not mean** you can automatically predict which flags will trigger, which checksums will change, or which SQL will execute across all versions.

Do not enable `runAlways` on `createTable` just to create the table in a second schema: the very next run on the original schema may fail with "table already exists," and changing the schema after deployment can make history hard to govern. Design migration scope intentionally.

## 9. Combining preconditions and rollbacks when using dynamic names

When object names are substituted with properties, preconditions and rollbacks must reference **the exact same resolved values**.

Example changeset that creates a table only when it does not yet exist:

```yaml
databaseChangeLog:
  - property:
      name: targetSchema
      value: billing

  - property:
      name: invoiceTable
      value: acct_invoice

  - changeSet:
      id: 101-create-invoice
      author: schema-team
      preConditions:
        - onFail: HALT
        - not:
            - tableExists:
                schemaName: ${targetSchema}
                tableName: ${invoiceTable}
      changes:
        - createTable:
            schemaName: ${targetSchema}
            tableName: ${invoiceTable}
            columns:
              - column:
                  name: invoice_id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
      rollback:
        - dropTable:
            schemaName: ${targetSchema}
            tableName: ${invoiceTable}
```

Notes:

1. The example assumes the schema already exists and the migration account has privileges. Properties do not auto-create schemas.
2. `onFail: HALT` ensures a database failing the condition is not silently marked as deployed.
3. Preconditions do not replace DBMS transactions and concurrency checks; an object can change between check and execution.
4. Rollback uses the same placeholders to target the same object. **If property values change between update and rollback, the revert statement may point to a different object.**
5. Dropping a table during rollback destroys data; evaluate backup/restore options before allowing it in production.

For safe rollback, the deployment system should persist the exact property set used for a given version and environment, and ensure rollback uses that exact configuration snapshot. Keep access secrets out of audit records; store only references or fingerprints if needed.

## 10. Parameterization across multiple environments with CI/CD and Spring Boot

### 10.1. CI/CD: separating deployment configuration from the changelog

A pipeline can receive validated values:

```text
DEPLOY_ENV = staging
TARGET_SCHEMA = billing_stage
TABLE_PREFIX = stage_
CHANGELOG_FILE = db/changelog.yaml
```

Then the Liquibase execution step passes the appropriate values as changelog parameters via the supported mechanism. Values used as SQL identifiers must be **validated against an allowlist of permitted environments** or explicit naming rules; never directly consume arbitrary strings from branch names or untrusted input.

Recommended workflow:

1. Select the exact target database, schema, and changelog version.
2. Confirm all required property values are supplied.
3. Verify concatenated object names do not exceed limits or collide.
4. Generate preview SQL (`update-sql` or the equivalent command for your Liquibase version).
5. Review critical DDL/DML statements and migration account privileges.
6. Run `update` following the approved release order.
7. Verify the history table, actual schema, and application.
8. Save the non-sensitive property values used for reference during investigation or rollback.

If passwords or tokens must be passed to Liquibase, supply them via a secret manager, connection configuration, or the platform's dedicated secrets mechanism. **Do not use changelog properties to store secrets**, and do not place passwords in source code or command history.

### 10.2. Spring Boot: distinguishing three configuration layers

When using Spring Boot with Liquibase, there are typically at least three layers:

| Layer | Example | Role |
|---|---|---|
| Spring Boot configuration | `spring.datasource.url`, `spring.liquibase.change-log` | Application configuration and Liquibase startup |
| Liquibase changelog parameters | `targetSchema`, `invoiceTable` | Substitutes placeholders inside the changelog |
| Database configuration | schema, user privileges, session settings | DBMS controls how SQL is processed |

Example values in Spring Boot's `application.yml`:

```yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    default-schema: billing
```

The configuration above only illustrates selecting the changelog and default schema for Liquibase. It **does not guarantee** that the `${targetSchema}` placeholder in the changelog file automatically receives the value `billing`. To use changelog parameters, configure the appropriate parameter-passing mechanism supported by your project's Liquibase/Spring Boot version. Always inspect the actual SQL or run an integration test to verify.

In multi-instance environments, if each application replica triggers Liquibase at startup, control concurrency, target database, and deployment sequence. Liquibase's lock coordinates processes sharing the same history scope, but it cannot fix misconfigured properties on individual replicas.

## 11. Testing property substitution

Do not stop at YAML syntax checks. A property can resolve cleanly as text yet cause SQL to point to the wrong schema or wrong column type.

### 11.1. Structured verification

| Check | Question to answer |
|---|---|
| Property source | Does every name have one clear value source? |
| Missing value | If a property is missing, does the tool raise an error or leave the placeholder intact? |
| Object name | Does the substituted SQL reference the exact schema, table, index, and constraint? |
| Data type | Do default values have the right type and proper quoting? |
| Privileges | Does the migration user have privileges on the actually selected schema? |
| Portability | Does the target DBMS support these identifiers and data types? |
| Re-run | How does the same database with an existing `DATABASECHANGELOG` react? |
| Revert | Does rollback use the exact property set from deployment? |
| Security | Do any values originate from untrusted sources or leak into logs? |
| Environment skew | Does test config accurately mirror production rules? |

### 11.2. Recommended test scenarios

Against a test database with appropriate privileges:

1. Prepare the `billing_dev` schema and configure properties `targetSchema=billing_dev`, `tablePrefix=dev_`.
2. Validate the changelog and generate preview SQL; record actual table/index names.
3. Execute `update`, verify the table is created in the right place, along with column structure and default values.
4. Run `update` a second time with the same parameters; the run-once table creation changeset must be recognized from history without creating a duplicate table.
5. On a **different** test database, supply `targetSchema=billing_test` and `tablePrefix=test_`; run from scratch to verify environment isolation.
6. Test failure behavior when a property is missing or a name is invalid, observing whether the tool fails before or during the SQL step.
7. Test rollback with **the exact same set of values** used during `update`.
8. On an already-deployed database, try changing a property value with the same changeset identity to observe checksum/historical state behavior; **do not adopt this as a multi-schema deployment strategy**.
9. Cross-check logs, `DATABASECHANGELOG`, and actual object lists. Also test no-op or halt-before-change cases to ensure error handling is predictable.

The steps above are practical guidelines. This article does not claim Liquibase was executed against a live database.

## 12. Common issues and diagnostics

| Symptom | Possible cause | Resolution |
|---|---|---|
| SQL still contains `${targetSchema}` | Property not supplied, misspelled name/syntax, or unsupported field for substitution | Check parameter sources and post-resolution SQL |
| Object created in unexpected schema | Duplicate property name, wrong environment config, or default schema overriding expectations | Inspect SQL, URL, schema, and connecting user privileges |
| Invalid identifier | Prefix contains disallowed characters, name too long, or wrong quoting | Validate names and inspect SQL for the target DBMS |
| Wrong default value type | Used `defaultValue` instead of the appropriate numeric/boolean/computed field | Select the type-appropriate change attribute and test |
| Same changeset does not run in new schema | Changeset already recorded in history on the same database | Design appropriate deployment units or new changesets |
| Changelog reports checksum mismatch | Changeset definition changed, or discrepancy requiring review under checksum rules | Compare content and properties across versions; do not edit history arbitrarily |
| Rollback touches wrong table | Property changed after `update` | Use the deployment configuration snapshot and inspect rollback SQL |
| SQL error due to quotes or special characters | Direct text substitution in hand-written SQL | Do not use arbitrary input; enforce allowlists and context-appropriate quoting |
| Works locally, fails in CI/CD | Pipeline failed to map property or selected wrong environment | Check commands, secret scope, target schema, and generated SQL |
| Secret appears in logs | Confused changelog properties with secret management | Revoke/rotate credentials and switch to a protected runtime secret source |

When debugging, prioritize inspecting the **post-resolution values** and the actual database objects targeted. In production, do not print credentials; log only non-sensitive parameters or values masked per policy.

## 13. Self-check exercise

**Prompt:** A team needs one changelog to create table `sales_order` in schema `app_dev` in dev and `app` in production. The initial value of the `state` column is `NEW` in both environments. Identify the required properties and how to control deployment.

Suggested choices:

- `targetSchema`: `app_dev` or `app` depending on environment.
- `orderTable`: `sales_order`, which can stay constant across both environments.
- `initialState`: `NEW`, a stable business value.

An illustrative changeset snippet (properties must be passed before running):

```yaml
databaseChangeLog:
  - changeSet:
      id: 201-create-sales-order
      author: schema-team
      changes:
        - createTable:
            schemaName: ${targetSchema}
            tableName: ${orderTable}
            columns:
              - column:
                  name: order_id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: state
                  type: varchar(24)
                  defaultValue: ${initialState}
```

**Expected answer:** Supply the three properties from controlled configuration (or place invariant values in the changelog), preview the SQL, verify the target database and schema, and run migrations separately on each environment with independent Liquibase history. When production and dev are two separate databases, the same changeset identity can appear in the history of **each database**. If they are merely two schemas in the same database sharing one history table, redesign how migrations are organized instead of just changing `targetSchema`.

### Reflection questions

1. Why can `${tablePrefix}invoice` be valid YAML yet invalid in a DBMS?
2. Why is `${initialState}` inside `defaultValue` different from a JDBC bind parameter?
3. If CI changes `targetSchema` on a database where the changeset has already run, what must be checked before expecting Liquibase to re-run it?
4. Why should database passwords not be placed in properties inside a changelog?
5. Why must rollback reuse the exact same set of property values from the update run?

## 14. Guiding principles

- Use `${propertyName}` to substitute **Liquibase-supported values**, not to dynamically construct YAML structure.
- Declare stable properties in the changelog; supply per-environment properties from a controlled authoritative source.
- Do not rely on environment variables or Spring Boot settings automatically becoming changelog properties without verifying the wiring between them.
- Design schema/table/index names using an allowlist or valid identifier rules; avoid untrusted prefixes.
- Choose fields matching the data type, especially numeric, boolean, and computed default values.
- Inspect SQL after substitution; do not treat this mechanism as equivalent to bind parameters for SQL injection protection.
- Record the non-sensitive configuration set for each deployment to aid diagnostics and rollback.
- Do not change properties to force an already-recorded changeset to re-run; design a new migration or explicit deployment scope when needed.
- Test against the target environment's actual DBMS, driver, privileges, and change history.
- Keep secrets in a secret manager or protected runtime source; changelogs should store migration intent only.

**Conclusion:** Parameterization helps Liquibase changelogs express consistent change intent while remaining flexible for object names and certain configuration values. Its effectiveness depends on clear property sources, verified substitution, valid object names, and proper `DATABASECHANGELOG` history management. In particular, remember that substitution is a deployment-time change-building mechanism, not a way to automatically re-run changesets or a security layer for SQL and secrets.
