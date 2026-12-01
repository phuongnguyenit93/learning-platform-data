# Declaring and Using Changelog Properties in Liquibase

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we learn how to manage schema and data changes with Liquibase through changelogs, changesets, preconditions, checksums, and deployment history, while executing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A key technique in the **Parameterization** chapter is using **changelog properties** to reuse configuration values across multiple changesets without copying the same string everywhere.

For example, the same changelog can deploy to different schemas per environment, name tables according to a unified convention, or reuse default values. However, property substitution also makes migration outcomes depend on runtime configuration. Therefore, it is necessary to understand clearly **where to declare them, how to reference them, which values are actually used, and what happens to history after deployment**.

## 1. What is a changelog property?

A changelog property is a **name–value** pair provided by Liquibase to substitute into references within a changelog. The common reference syntax is **a dollar sign, curly braces, and the property name**, for example ${appSchema}, ${tablePrefix}, or ${initialStatus}.

For instance, instead of typing the schema name in dozens of changesets:

~~~yaml
databaseChangeLog:
  - property:
      name: appSchema
      value: commerce

  - changeSet:
      id: 001-create-orders
      author: database-team
      changes:
        - createTable:
            schemaName: ${appSchema}
            tableName: orders
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Liquibase resolves ${appSchema} to the configured value, here commerce, when processing the changeset. The example above describes the intent to create the orders table in the commerce schema. To run in practice, the commerce schema must exist and the migration account must have the corresponding privileges.

Three layers should be distinguished:

| Concept | Example | Role |
|---|---|---|
| **Property declaration** | name: appSchema, value: commerce | Provides a value to reference |
| **Property reference** | schemaName: ${appSchema} | Placeholder for Liquibase to substitute the value |
| **Database change** | createTable, addColumn, sql | Executes DDL/DML with the resolved value |

**Property substitution is text replacement in the changelog definition.** It is not like SQL prepared-statement parameter binding; it does not automatically validate whether a value is a safe schema name, table name, data type, or SQL expression.

## 2. Why use changelog properties?

Appropriate use cases include:

- **Reusing the same schema or object name:** reduces repeating the schema name across many changesets.
- **Separating configuration across environments:** dev can use schema commerce_dev, staging can use commerce_stage, and production can use commerce, within the designed deployment strategy.
- **Managing a naming convention:** for example, table prefixes or index names that must remain consistent across changes.
- **Parameterizing a controlled default value:** for example, an initial default status, when there is a genuine reason for per-environment configuration.
- **Reusing a changelog for test initialization:** different configurations for test databases and integration databases.
- **Reducing reliance on hard-coded configuration:** pipelines can supply parameters through a consistent interface.

Changelog properties are **not appropriate** if they cause the same changeset to produce unexpectedly different data models, or if used to hide passwords and sensitive information inside SQL/changelogs. Only parameterize values that have a clear purpose and can be verified.

## 3. Declaring properties in a YAML changelog

In a YAML changelog, a property declaration is an element directly under databaseChangeLog:

~~~yaml
databaseChangeLog:
  - property:
      name: appSchema
      value: commerce

  - property:
      name: tablePrefix
      value: shop_

  - property:
      name: initialStatus
      value: PENDING

  - changeSet:
      id: 001-create-orders
      author: database-team
      changes:
        - createTable:
            schemaName: ${appSchema}
            tableName: ${tablePrefix}orders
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
                  defaultValue: ${initialStatus}
~~~

After resolving the values, the target table is commerce.shop_orders and the default value of the status column is PENDING. This is an illustrative example; the table name and default declaration must be compatible with the actual DBMS.

### 3.1. Place declarations before usage

Place shared properties at the top of the changelog or in a declaration section loaded before the changesets that need them. The order of include and includeAll can affect which value source is read first. When a project has multiple sub-changelogs, agree on one clear location for shared properties rather than duplicating declarations across multiple files.

### 3.2. Use meaningful property names

Use names that reflect their actual purpose:

| Recommended name | Meaning |
|---|---|
| appSchema | Schema containing business objects |
| tablePrefix | Unified prefix for tables |
| auditIndexName | Specific index name |
| initialStatus | Initial status value |
| seedBatchSize | Parameter for a specifically designed seed/backfill job |

Avoid overly generic names like value, data, or name. In large changelogs, group prefixes such as ordersSchema or billingSchema can be used to reduce confusion between applications.

### 3.3. Values are text; consider the usage context

Liquibase substitutes properties in the changelog as character strings. When a property is used for a table or schema name, the string must be valid under the DBMS identifier rules. When a property is part of a SQL statement, consider quotes, data types, special characters, and SQL injection risk.

For example, the initialStatus value PENDING in the defaultValue attribute of a change type behaves differently from inserting the same string into raw SQL without quotes. With hand-written SQL, the author must construct statements valid for the DBMS syntax, validate supplied values, and review the SQL after substitution.

## 4. Declaring properties in an XML changelog

With XML, you can use the property tag and reference it with the same syntax:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      http://www.liquibase.org/xml/ns/dbchangelog
      https://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <property name="appSchema" value="commerce"/>

    <changeSet id="001-create-customer" author="database-team">
        <createTable schemaName="${appSchema}" tableName="customer">
            <column name="id" type="BIGINT">
                <constraints primaryKey="true" nullable="false"/>
            </column>
        </createTable>
    </changeSet>
</databaseChangeLog>
~~~

The meaning is equivalent to YAML: the property is declared and its value is used at the schemaName position. When running in a real project, choose the XML/XSD schema compatible with the Liquibase version in use.

YAML and XML are two representations of the same changelog model. Keep naming conventions and property scopes consistent when a project contains multiple file formats.

## 5. Using properties in formatted SQL changelogs

Formatted SQL changelogs can reference values provided by Liquibase:

~~~sql
--liquibase formatted sql

--changeset database-team:001-create-orders
CREATE TABLE ${appSchema}.orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) DEFAULT 'PENDING'
);

--rollback DROP TABLE ${appSchema}.orders;
~~~

In this example, appSchema must have a value from an appropriate configuration source before Liquibase processes it. If using the commerce schema, the expected SQL contains commerce.orders. Verify DDL and rollback support on the target DBMS.

**References in raw SQL require strict input control.** Property substitution is not safe SQL variable binding; an invalid schema value or one supplied from an untrusted source can make the SQL invalid or dangerous.

To prevent errors, prefer restricting properties to values from an allowlist, use consistent identifier conventions across all environments, and review the SQL generated by Liquibase before execution.

## 6. Sources of property values

Properties can be defined directly in the changelog or passed in from the execution tool depending on configuration and Liquibase version. Common sources include:

| Source | Example | When to use |
|---|---|---|
| Changelog | property name/value in YAML or XML | Fixed, default values for the changelog |
| Liquibase CLI | Parameter defined as -Dname=value | Manual migration runs or CI/CD jobs |
| Liquibase/runner configuration | Properties or parameter mechanisms supported by the current version | Pipelines and environment configuration |
| Spring Boot | spring.liquibase.parameters | Spring Boot applications running Liquibase themselves |
| Java API | ChangeLogParameters passed to Liquibase | Tools integrating Liquibase programmatically |

### 6.1. Example passing from Liquibase CLI

Suppose a changelog references ${appSchema} and ${tablePrefix}. In a test environment, you can pass:

~~~bash
liquibase -DappSchema=commerce_test -DtablePrefix=shop_ --changelog-file=db/changelog/db.changelog-master.yaml update-sql
~~~

After inspecting the expected SQL and confirming the target database, you can use the same set of parameters in the update command:

~~~bash
liquibase -DappSchema=commerce_test -DtablePrefix=shop_ --changelog-file=db/changelog/db.changelog-master.yaml update
~~~

CLI parameter syntax and ordering should be checked against the Liquibase version being run. The deployment process must use the same value source for validate, status, update-sql, and update.

### 6.2. Notes on precedence and scope

Do not rely on a vague assumption that "a property declared later overrides an earlier property." Within a changelog, already-defined properties are typically governed by first-value-wins rules and are not arbitrarily redefined; external sources, contexts, DBMS settings, and integration methods can introduce specific precedence cases.

Safe practice rules:

1. Choose **one authoritative source** for each property in each environment.
2. Set default values in the changelog only when appropriate and when how external sources override them is well defined.
3. Avoid defining the same property name with different values across multiple included files.
4. Avoid relying on unstable include ordering to change values.
5. Review resolved values via update-sql and verify postconditions.
6. Record the Liquibase version, runner/framework, configuration source, and verification results.

Do not change a property value "midway" between changesets assuming it behaves like a reassignable variable in a program. Changelog properties are meant to configure changelog processing, not act as mutable state variables.

## 7. Distinguishing changelog properties from other Liquibase configurations

It is easy to confuse author-defined properties with parameters that control Liquibase itself:

| Mechanism | Example | Purpose |
|---|---|---|
| Changelog property | appSchema=commerce | Substitution value inside the changelog |
| defaultSchemaName | defaultSchemaName=commerce | Default schema for objects managed by the changelog |
| liquibaseSchemaName | liquibaseSchemaName=platform_meta | Location of the DATABASECHANGELOG and DATABASECHANGELOGLOCK metadata tables |
| Context | contextFilter=dev | Selects changesets by environment or task scope |
| Label | labels=seed-data | Groups changesets for filtering at execution time |
| Precondition | tableExists | Checks conditions before running a change |
| Checksum | MD5SUM in DATABASECHANGELOG | Helps verify consistency of an already-executed changeset definition |

For example, ${appSchema} in schemaName selects the schema for a specific object, whereas defaultSchemaName is used when a change type does not specify a schema. Meanwhile, liquibaseSchemaName controls where Liquibase stores its history and lock tables; it should not automatically be assumed to be the same as appSchema.

**Contexts and labels decide which changesets are selected; properties decide which values are substituted into the changelog.** The two mechanisms can work together, but they do not replace one another.

### 7.1. Example using a property with a precondition

A changeset adding an index to an existing table can reference the schema consistently in both the precondition and the change:

~~~yaml
databaseChangeLog:
  - property:
      name: appSchema
      value: commerce

  - changeSet:
      id: 002-add-orders-index
      author: database-team
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: ${appSchema}
            tableName: orders
      changes:
        - createIndex:
            schemaName: ${appSchema}
            tableName: orders
            indexName: idx_orders_status
            columns:
              - column:
                  name: status
~~~

The precondition helps halt execution when the table does not exist yet; it does not automatically check every index risk, such as whether the index already exists or has a conflicting name. For a production migration, appropriate checks should be added and the SQL reviewed on the specific DBMS.

## 8. Parameterization by DBMS or environment

Liquibase can declare properties under certain conditions, such as dbms or context in supported formats and versions. However, when the goal is to clarify differences between environments, it is often easier to manage by configuring values directly in the runner or pipeline and keeping the changelog from a single source.

For example, a changelog using:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-create-audit
      author: database-team
      changes:
        - createTable:
            schemaName: ${appSchema}
            tableName: audit_event
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Deployment environments might use:

| Environment | appSchema value | Expected SQL |
|---|---|---|
| Local | commerce_local | CREATE TABLE commerce_local.audit_event ... |
| Test | commerce_test | CREATE TABLE commerce_test.audit_event ... |
| Production | commerce | CREATE TABLE commerce.audit_event ... |

Confirm that the schema already exists, the account has privileges, and whether other migrations rely on the same schema. Do not use arbitrary schema names for a "quick test" on a database containing production data.

### 8.1. Contexts and property values

If an application uses contexts such as dev or prod, changesets can be organized by context for seed data, auxiliary features, or selectively permitted changes. At the same time, appSchema and configuration values must still be passed explicitly for each environment.

**Avoid expecting a context to generate a property value on its own.** A property is only substituted if there is an appropriate declaration or parameter source. When property declarations carry context/dbms conditions, verify the supported capabilities and value selection order of your Liquibase version, especially in changelogs with many included files.

### 8.2. Limiting parameterization of schema logic

Changelog properties are not a tool for turning a changelog into an arbitrary program. If the same id/author/file path creates a table with a customer_id column in environment A, while environment B creates the table without that column due to property values or conditional SQL, comparing history becomes very difficult.

Use properties for parameters **designed to differ**, such as schema location or controlled prefixes; use conditional changesets and explicit migration branches when genuine structural differences exist.

## 9. Spring Boot integration

In a Spring Boot application, changelog properties can be passed via spring.liquibase.parameters:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
    default-schema: commerce
    parameters:
      appSchema: ${APP_SCHEMA:commerce}
      tablePrefix: shop_
      initialStatus: PENDING
~~~

Explanation:

- spring.liquibase.change-log points to the root changelog.
- spring.liquibase.parameters is the set of values passed into Liquibase for substitution in the changelog.
- The syntax ${APP_SCHEMA:commerce} here is a **Spring placeholder**, reading the APP_SCHEMA environment variable and using commerce as the default value. It is processed by Spring during application configuration.
- The syntax ${appSchema} appearing **inside the changelog** is a Liquibase placeholder. The two syntax layers may look similar, but they are processed at different times.
- spring.liquibase.default-schema is a Liquibase configuration parameter with a distinct role from the appSchema property.

When using different profiles, verify the final resolved Spring configuration after merging application.yml, application-{profile}.yml, environment variables, and external configuration sources. Do not read just one file and assume it represents the actual runtime values when the application starts.

### 9.1. When migrations run in a separate pipeline

Some systems let Spring Boot run Liquibase on each instance; others use a dedicated CI/CD job and disable automatic migration at application startup.

If both the pipeline and the application can run migrations, they must use the same URL, metadata schema, changelog, context, label, and required property values. Misconfiguration can cause one job to deploy to schema A while application instances use schema B.

With multiple instances, the Liquibase lock coordinates processes over the same set of metadata tables. However, the lock does not fix configuration mismatches between processes. A dedicated migration job makes it easier to govern configuration, privileges, and deployment order.

## 10. CI/CD integration: pinning and verifying values

The pipeline should include a step to resolve properties before executing SQL. A feasible workflow is:

~~~text
Immutable changelog commit
           |
           v
Load target environment configuration
           |
           v
Confirm appSchema, tablePrefix, and database URL
           |
           v
liquibase validate
           |
           v
liquibase status --verbose
           |
           v
liquibase update-sql + review
           |
           v
liquibase update
           |
           v
Verify DATABASECHANGELOG + schema + data
~~~

Before execution, verify that no unresolved placeholders remain in the expected SQL, schema/table names are on the allowlist, DDL privileges are appropriate, and the migration is not targeting the wrong database. After running, store the changelog version, non-sensitive property set, connection configuration with secrets masked, and post-verification results.

### 10.1. Do not arbitrarily change properties after a changeset has run

A changeset using ${initialStatus} to create a default value may already have run with PENDING. After deployment, changing initialStatus to NEW does not automatically update the default in the database to NEW. Conversely, changing a property can affect how checksums are validated or how a re-run changeset generates SQL.

Therefore, **changing a property value is not a new migration**. If a business requirement changes a column's default, create a new changeset such as addDefaultValue or DBMS-reviewed raw SQL with a clear history entry.

### 10.2. Managing properties during rollback

If a migration uses ${appSchema} and its rollback also references ${appSchema}, a subsequent rollback must point to the exact schema that was originally updated. Changing appSchema between update and rollback can cause the rollback to affect a different schema or fail.

For complex changes, version deployment configurations alongside releases, review rollback-sql in the exact target environment, and test the recovery procedure before going to production. Rollback does not automatically guarantee recovery of deleted data or irreversible transformations.

## 11. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| SQL still contains ${appSchema} | Property not supplied or misspelled name | Check declarations, CLI/Spring parameters, and update-sql |
| Table created in an unexpected schema | Wrong appSchema value or different defaultSchemaName than expected | Verify final config, connection, and DBMS catalog |
| Values on staging differ from production | Different or unmanaged configuration sources | Record property values and review per environment |
| Invalid table/index name | Special characters, length exceeded, or wrong identifier case | Follow DBMS identifier conventions and an allowlist |
| Included changelog duplicates property | Multiple sources define the same name | Establish one authoritative source; check include order |
| Property change causes checksum mismatch | Property affects already-run changeset definition or parser/version changed | Investigate history, restore definition, and create a corrective changeset |
| Rollback fails because object not found | Different schema value used than during update | Restore the correct configuration and review rollback SQL |
| Pipeline leaks secrets | Password/token placed in changelog property or logs | Use a secret manager; remove secrets from changelogs and logs |
| Precondition checks the wrong table | Property resolved to wrong schema or table name | Inspect SQL, catalog, and precondition results on a test database |

Handle errors at the right layer: changelog syntax/definition, value source, include paths, connection configuration, privileges, or schema state. Do not use clear-checksums to bypass poorly understood discrepancies.

## 12. Hands-on verification exercise

Objective: deploy a changelog with the appSchema and tablePrefix properties, inspect resolved values, and understand the limitations of changing properties after deployment.

**Prerequisites:** A test PostgreSQL instance or DBMS with equivalent schema support; privileges to create schemas/tables; do not connect to production. Pre-create schemas practice_a and practice_b using the corresponding administration tool before running.

### Step 1. Write a changelog using properties

~~~yaml
databaseChangeLog:
  - property:
      name: tablePrefix
      value: lab_

  - changeSet:
      id: practice-001-create-order
      author: learner
      changes:
        - createTable:
            schemaName: ${appSchema}
            tableName: ${tablePrefix}orders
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
                  defaultValue: PENDING
      rollback:
        - dropTable:
            schemaName: ${appSchema}
            tableName: ${tablePrefix}orders
~~~

Here tablePrefix has a default value from the changelog; appSchema is supplied by the runtime environment. The example includes a rollback to illustrate reusing properties, but a dropTable rollback destroys data in the table if data already exists; use only in an empty lab environment.

### Step 2. Preview the expected SQL

Supply appSchema via the CLI of your Liquibase version:

~~~bash
liquibase -DappSchema=practice_a --changelog-file=db/changelog/practice.yaml validate
liquibase -DappSchema=practice_a --changelog-file=db/changelog/practice.yaml update-sql
~~~

Check the statement creating table practice_a.lab_orders; confirm no unresolved ${appSchema} or ${tablePrefix} strings remain. If the SQL is incorrect, check the value source and property names before running.

### Step 3. Deploy and verify

~~~bash
liquibase -DappSchema=practice_a --changelog-file=db/changelog/practice.yaml update
liquibase -DappSchema=practice_a --changelog-file=db/changelog/practice.yaml history
~~~

Verify that table practice_a.lab_orders exists and the database's DATABASECHANGELOG table records practice-001-create-order. Check the id and status columns and the default of status through DBMS metadata.

### Step 4. Observe the consequences of changing a property

On the **same test database**, replace appSchema with practice_b in the SQL preview command:

~~~bash
liquibase -DappSchema=practice_b --changelog-file=db/changelog/practice.yaml update-sql
~~~

Do not run update without understanding the outcome. Liquibase may continue to treat the changeset as already executed based on history, or encounter checksum/behavior differences depending on the version and how the property participates in the definition; changing appSchema does not automatically create the corresponding table in practice_b. This is why you should not use the same history table expecting a single changeset to re-execute automatically across multiple schemas just because a property changed.

To test an independent deployment to another schema, use a separate lab database or an intentionally separated Liquibase history table, then compare the two environments. Do not copy, delete, or directly edit DATABASECHANGELOG to force changesets to re-run.

### Step 5. Summarize the results

Record: the set of properties used, the SQL after resolution, which table was actually created, the recorded history, and the behavior when changing the property value. Explain why changing a property cannot replace a migration changeset when the data model needs to change.

## 13. Checklist for designing changelog properties

- [ ] Each property has a clear name, purpose, and defined value source.
- [ ] Default values are appropriate and do not rely on accidental include ordering.
- [ ] No duplicate property names with different values unless scope is explicitly designed.
- [ ] Changelog properties are clearly distinguished from defaultSchemaName and liquibaseSchemaName.
- [ ] Property substitution is not confused with SQL bind parameters.
- [ ] All schema/table/index names and strings inserted into SQL are validated.
- [ ] Passwords/tokens or secret data are not placed in changelog properties that could be logged or emitted in SQL.
- [ ] CLI, Spring Boot, and CI/CD configurations are consistent for the same environment.
- [ ] update-sql has been reviewed and no unresolved placeholders remain.
- [ ] Checksums and history have been checked on previously deployed databases.
- [ ] There is a plan to alter the schema via new changesets if a property's business meaning changes later.
- [ ] Rollback uses the exact values originally applied and has a data protection plan.
- [ ] Both the upgrade path from an older database and deployment on a fresh test database have been tested.
- [ ] Non-sensitive configuration evidence is stored alongside the changelog version.

## 14. Conclusion

**Changelog properties** replace repeated configuration values in Liquibase with named references such as ${appSchema} and ${tablePrefix}. They support sharing a single changelog structure within designed environment boundaries, while still requiring clear understanding of where values come from, when they are resolved, and how they affect deployed changesets.

In schema and data management practice, use properties in a controlled manner, inspect SQL before execution, preserve changeset history, and create new changesets when structural requirements change. Combined with preconditions, checksums, planned rollbacks, and configuration-managed CI/CD, this approach makes migrations verifiable and reproducible across environments.
