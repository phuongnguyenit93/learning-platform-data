# Declaring Access Privileges and Supporting Objects with SQL

## 1. Objectives and context

Liquibase is not only for creating tables, adding columns, or defining foreign keys. A database release may also need to **grant privileges to application accounts**, update access permissions after creating new tables, or declare **schemas**, **sequences**, **views**, **functions**, **extensions**, **indexes**, and other supporting objects. Many of these operations depend deeply on the syntax and security model of each DBMS, making **direct SQL** inside Liquibase changelogs a practical option.

However, **GRANT**, **REVOKE**, **CREATE OR REPLACE**, **ALTER DEFAULT PRIVILEGES**, or **DROP** statements are not mere technical SQL snippets. They determine who can read data, who can alter structure, which objects can be invoked, and what continues to work after a rollback. A flawed migration can grant overly broad permissions or disrupt the system even when every changeset reports a successful status.

This lesson belongs to the **SQL and Objects** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module scope covers managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. The lesson focuses on **declaring access privileges and supporting objects via versioned SQL**, bringing database security and infrastructure changes into the same verifiable deployment workflow.

After this lesson, you should be able to:

1. Explain differences among users, roles, object owners, access privileges, and ownership.
2. Author Liquibase changesets to grant or revoke required privileges on schemas, tables, sequences, views, and functions.
3. Choose among **sql**, **sqlFile**, structured change types, and formatted SQL changelogs.
4. Understand PostgreSQL specifics such as **PUBLIC**, **USAGE** privilege on schemas, sequence privileges, and **ALTER DEFAULT PRIVILEGES**.
5. Define and update supporting objects in dependency order, with rollbacks and post-deployment checks.
6. Recognize risks of excessive privileges, inherited permissions, dynamic SQL, running in the wrong environment, and modifying shared objects.
7. Integrate privilege and object verification into dev/test/production and CI/CD workflows.

Execution examples primarily use **PostgreSQL**; do not copy GRANT statements or function-creation syntax verbatim to MySQL, SQL Server, or Oracle without verification.

## 2. Why manage GRANT and supporting objects alongside migrations?

Imagine an application just added the **app.orders** table. Liquibase creates the table cleanly, yet the **app_runtime** account lacks SELECT or INSERT privileges, causing the application to throw permission denied errors right after release.

A team might fix this manually by logging into the database with an admin account and running GRANT. That solves the immediate incident but creates new problems:

- Granted privileges are absent from the changelog, making dev/test hard to reproduce accurately against production.
- No source code explains **why** privileges were granted or who approved them.
- It is unclear when to revoke privileges after the application stops using an object.
- Restoring or rebuilding a database easily misses required permissions.
- Someone may grant overly broad permissions to resolve an outage quickly, violating least-privilege principles.
- Automated tests may pass under admin credentials in test while failing under restricted production accounts.

Bringing privilege changes into Liquibase creates a **versioned deployment plan**: create objects, grant permissions, verify permissions, deploy the application, and revoke legacy permissions once safe. Still, changelogs do not replace identity management systems, IAM policies, account governance, or DBA provisioning workflows. Some roles and secrets should still be provisioned by external infrastructure.

## 3. Understanding users, roles, owners, and privileges

In PostgreSQL, a **role** is an entity used to manage permissions and can carry the LOGIN attribute to act as a connection account. Roles can be granted privileges directly or inherit privileges through membership in other roles, depending on configuration. Other DBMSs have their own user/role models.

| Concept | Meaning | Example |
|---|---|---|
| Login role | Identity used to connect to the database | svc_orders |
| Group/privilege role | Bundle of privileges assigned to multiple accounts | app_reader, app_writer |
| Object owner | Owner of an object, typically able to ALTER/DROP and manage grants per DBMS | migration_owner |
| Object privilege | Specific permission such as SELECT, INSERT, UPDATE, DELETE, USAGE, or EXECUTE | SELECT ON app.orders |
| Role membership | Relationship where one role is a member of another role | svc_orders is a member of app_writer |
| PUBLIC | Special privilege group encompassing roles per PostgreSQL's model | Default EXECUTE on new functions |

Core distinctions: **having SELECT privilege does not mean owning the table; being the table owner does not automatically mean being able to log in from anywhere; and having the right username does not prove the connection targets the right database**.

A practical model separates:

- **migration_owner**: owns schemas and objects, runs DDL operations or delegates DDL via appropriate mechanisms.
- **app_reader**: read-only access to permitted tables or views.
- **app_writer**: read/write access on needed business tables, without default ALTER/DROP privileges.
- **svc_orders**: application account granted appropriate membership via role governance workflows.

**Do not use superuser accounts for routine migrations** when a restricted-privilege role suffices. Granting memberships or creating login roles itself may require elevated privileges; delegate that to the proper identity/database management system or a separate bootstrap job.

## 4. Supporting objects and commonly associated privileges

| Object | Role | Common SQL changes | What to watch |
|---|---|---|---|
| Schema | Namespace organizing objects | CREATE SCHEMA, GRANT USAGE | Schema access differs from per-table privileges |
| Table | Stores business data | GRANT SELECT/INSERT/UPDATE/DELETE | Do not grant ALL PRIVILEGES just to fix one query error |
| Sequence | Allocates sequential values, usable with serial/nextval | CREATE SEQUENCE, GRANT USAGE | Sequence privileges are separate from table privileges |
| View | Exposes a named query | CREATE OR REPLACE VIEW, GRANT SELECT | View privileges and base-table privileges follow distinct rules |
| Function | Encapsulates computations or DB operations | CREATE OR REPLACE FUNCTION, GRANT EXECUTE | Avoid broad EXECUTE grants; scrutinize SECURITY DEFINER |
| Procedure | Routine callable via CALL | CREATE PROCEDURE, GRANT EXECUTE | Syntax and transactions vary by DBMS |
| Index | Supports performance and certain constraints | CREATE INDEX, DROP INDEX | Can lock tables, consume space; not an independent role privilege like tables |
| Trigger | Executes logic on DML/DDL events | CREATE TRIGGER, DROP TRIGGER | Depends on function, table, and creator privileges |
| Extension | Adds data types, functions, or DBMS capabilities | CREATE EXTENSION | May require high privileges and affect the entire database |
| Type/synonym | Defines custom types, aliases, or specialized SQL contracts | CREATE TYPE, CREATE SYNONYM | Not all DBMSs support the same syntax |

The concept of "supporting objects" does not mean everything must always be written in raw SQL. When Liquibase has an appropriate change type like createTable, createIndex, or createView, structured change types usually improve portability and clarify intent. **Use direct SQL** when needing DBMS-specific features, GRANT/REVOKE statements, or capabilities the chosen change type cannot fully express.

## 5. Privilege design principles: least privilege, scoped, and owned

Before writing GRANT, answer:

1. **Who needs the privilege?** A stable business role or an individual user?
2. **Which operations are needed?** Only SELECT, or INSERT/UPDATE/DELETE, EXECUTE, USAGE?
3. **On which objects?** One table, one view, one schema, or the entire database?
4. **Who grants it?** The owner or a role with GRANT OPTION—not every connection account.
5. **Should privileges apply to future objects?** If yes, manage default privileges per DBMS.
6. **When should it be revoked?** Identify when the application stops needing it; avoid revoking privileges actively serving production.
7. **How is it verified?** Query metadata/effective privileges and test using the real runtime role.

For example, a read-only reporting app should never receive **CREATE ON SCHEMA app** or **DELETE ON ALL TABLES IN SCHEMA app**. A dashboard reading only views should receive SELECT on the appropriate view rather than SELECT on every table holding personal data.

Also distinguish **direct privileges** from **effective privileges**. A direct REVOKE may fail to block access if the role still receives privileges through membership or PUBLIC. Security checks must inspect the full privilege chain.

## 6. Unified PostgreSQL example context

Suppose the operations team has:

- Learning database **shop_lab**.
- Existing schema **app**.
- Table **app.orders** with columns order_id, status, total_amount, created_at.
- Two roles **app_reader** and **app_writer**, pre-created by infrastructure or DBAs.
- A Liquibase execution account holding the privileges needed to grant object permissions, typically the owner or a role with appropriate GRANT OPTION.
- Application accounts managed in a separate step, with no passwords or login details placed in changelogs.

Goals:

- app_reader gets USAGE on schema app and SELECT on table orders.
- app_writer gets USAGE on schema app and SELECT, INSERT, UPDATE, DELETE on table orders.
- Do not grant CREATE/DROP to the two runtime roles merely because they read/write data.
- When adding views or sequences later, grant matching privileges rather than assuming table grants automatically propagate to all objects.

**Assumptions must be verified in the real database.** A GRANT running cleanly in shop_lab does not prove matching roles exist in production or that every account is permitted to use them.

## 7. Declaring GRANT in a Liquibase YAML changeset

Example changeset using **sql** to grant privileges:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 101-grant-orders-access
      author: platform-team
      comment: Grant least-privilege access on orders table
      preConditions:
        - onFail: HALT
        - onError: HALT
        - dbms:
            type: postgresql
        - tableExists:
            schemaName: app
            tableName: orders
        - sqlCheck:
            expectedResult: "2"
            sql: |
              SELECT COUNT(*)
              FROM pg_roles
              WHERE rolname IN ('app_reader', 'app_writer')
      changes:
        - sql:
            sql: GRANT USAGE ON SCHEMA app TO app_reader, app_writer;
        - sql:
            sql: GRANT SELECT ON TABLE app.orders TO app_reader;
        - sql:
            sql: |
              GRANT SELECT, INSERT, UPDATE, DELETE
              ON TABLE app.orders TO app_writer;
      rollback:
        - sql:
            sql: |
              REVOKE SELECT, INSERT, UPDATE, DELETE
              ON TABLE app.orders FROM app_writer;
        - sql:
            sql: REVOKE SELECT ON TABLE app.orders FROM app_reader;
        - sql:
            sql: REVOKE USAGE ON SCHEMA app FROM app_reader, app_writer;
~~~

### 7.1. Explanation

- **id** and **author** help Liquibase identify the changeset; never edit identifiers after deployment.
- **dbms** requires PostgreSQL; GRANT SQL must not be assumed portable across every DBMS.
- **tableExists** catches running before table creation.
- **sqlCheck** confirms both expected role names exist. Returning 2 does not prove they have the right privileges; the GRANT step and post-verification are still required.
- Each **sql** item holds one statement, making it easier to read and isolate errors than an overly long block.
- **rollback** describes REVOKE; this is a learning example that must be carefully evaluated before use in multi-service environments.

### 7.2. Two important limitations of GRANT rollbacks

**First:** if app_reader/app_writer already held similar privileges from another source, a rollback REVOKE may alter state unexpectedly. A changeset does not record every pre-existing grant path prior to running.

**Second:** revoking USAGE on a schema can break applications even while table privileges remain. Never roll back a privilege-granting changeset in production without assessing which services depend on those privileges. In large systems, split privileges by object and revocation timing, and only roll back when the initial baseline is confirmed.

If a user only holds SELECT via a parent role, revoking SELECT directly from a child role may not remove effective access. Inspect role membership and PUBLIC to achieve the intended security outcome.

## 8. Verifying GRANT/REVOKE on PostgreSQL

PostgreSQL's effective-privilege inspection functions are more useful than just looking at executed SQL statements.

~~~sql
SELECT
    has_schema_privilege('app_reader', 'app', 'USAGE') AS reader_schema_usage,
    has_table_privilege('app_reader', 'app.orders', 'SELECT') AS reader_can_select,
    has_table_privilege('app_reader', 'app.orders', 'INSERT') AS reader_can_insert,
    has_table_privilege('app_writer', 'app.orders', 'INSERT') AS writer_can_insert,
    has_table_privilege('app_writer', 'app.orders', 'DELETE') AS writer_can_delete;
~~~

Expected outcomes per the learning design are reader has USAGE/SELECT, reader lacks INSERT, and writer has INSERT/DELETE. However:

- A role can gain extra privileges via membership or PUBLIC, so verify **effective privileges** rather than just one changeset's GRANT statement.
- Role privileges do not mean the end user has logged in or been assigned the role properly.
- Table privileges do not guarantee queries succeed if schema USAGE is missing.
- **Row-Level Security (RLS)**, view policies, column privileges, and function logic can further restrict or expand actual behavior.

You can inspect grant lists via information_schema depending on privileges and DBMS:

~~~sql
SELECT
    grantee,
    table_schema,
    table_name,
    privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'app'
  AND table_name = 'orders'
ORDER BY grantee, privilege_type;
~~~

Information in information_schema can be filtered by the querying user's privileges. A query returning few rows does not prove no other grants exist in the database. For production audits, combine metadata, role memberships, and testing with the exact runtime identity.

## 9. Schema privileges do not replace table privileges

In PostgreSQL, **USAGE ON SCHEMA app** permits resolving/looking up objects inside the schema without granting SELECT on any tables inside. Conversely, granting SELECT on a table without USAGE on its schema can still prevent an application from accessing the table by schema-qualified name.

Example:

~~~sql
GRANT USAGE ON SCHEMA app TO app_reader;
GRANT SELECT ON TABLE app.orders TO app_reader;
~~~

If a role receives **CREATE ON SCHEMA app**, it gains the ability to create objects in the schema. This privilege is far stronger than USAGE and should not be granted broadly to runtime roles.

When an application needs to read a specific set of tables, prefer **granting per listed object** instead of:

~~~sql
-- Use with caution; DO NOT treat as a safe default.
GRANT SELECT ON ALL TABLES IN SCHEMA app TO app_reader;
~~~

Schema-wide commands can expose unreviewed or sensitive tables. In PostgreSQL, **GRANT ON ALL TABLES** applies to existing objects within matching scope and **does not automatically define privileges for tables created in the future**.

## 10. Sequence privileges: an easily overlooked example

In PostgreSQL, a column backed by a serial-style sequence or calling **nextval** may need explicit privileges on the sequence, even when the role already has INSERT on the table.

Example:

~~~sql
GRANT USAGE ON SEQUENCE app.orders_order_id_seq TO app_writer;
~~~

Depending on specific needs, some sequence operations involve SELECT or UPDATE rather than just USAGE. Identify the active ID-generation mechanism and its required privileges. **Identity columns** and **serial/nextval** have privilege differences; do not assume every INSERT automatically needs the same sequence privilege.

An illustrative changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 102-grant-order-sequence
      author: platform-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - dbms:
            type: postgresql
        - sequenceExists:
            schemaName: app
            sequenceName: orders_order_id_seq
      changes:
        - sql:
            sql: |
              GRANT USAGE
              ON SEQUENCE app.orders_order_id_seq
              TO app_writer;
      rollback:
        - sql:
            sql: |
              REVOKE USAGE
              ON SEQUENCE app.orders_order_id_seq
              FROM app_writer;
~~~

The example assumes the sequence exists, falls under team governance, and is not used outside policy by other roles. Never assume every similarly named sequence serves the order_id column: inspect database metadata.

Verify:

~~~sql
SELECT has_sequence_privilege(
    'app_writer',
    'app.orders_order_id_seq',
    'USAGE'
) AS writer_sequence_usage;
~~~

If the application still hits permission denied despite having INSERT, identify the exact denied object from the error message and metadata—never fix it by granting ALL PRIVILEGES wholesale.

## 11. Objects created later: ALTER DEFAULT PRIVILEGES

GRANT on existing tables **is not a default rule for future tables**. If the application needs consistent privileges on tables created in the future, PostgreSQL supports **ALTER DEFAULT PRIVILEGES**.

Suppose new tables in schema app are created by role **migration_owner**. A change can declare:

~~~sql
ALTER DEFAULT PRIVILEGES
FOR ROLE migration_owner
IN SCHEMA app
GRANT SELECT ON TABLES TO app_reader;
~~~

Key points to understand:

1. Default privileges apply to objects **created afterward**; they do not retroactively grant privileges on existing tables.
2. They depend on **the role that actually creates the object**. If a job creates a table under a different role, migration_owner's rule will not apply.
3. Changing default privileges requires appropriate administrative privileges over the creator role.
4. Default privileges for tables, sequences, and functions are separate object groups.
5. Default privileges do not replace per-table privilege reviews on sensitive data.

Corresponding rollback:

~~~sql
ALTER DEFAULT PRIVILEGES
FOR ROLE migration_owner
IN SCHEMA app
REVOKE SELECT ON TABLES FROM app_reader;
~~~

This rollback only changes the privilege policy **for future new objects** in the matching scope; it does not automatically revoke privileges already granted on tables created while the policy was active.

**Note on PUBLIC:** PostgreSQL has global role-level and schema-level defaults. A schema-level REVOKE cannot always reverse a broad global default. Especially for functions, inspect default EXECUTE rules for PUBLIC and configuration timing rather than assuming one local REVOKE always closes every access path.

## 12. Defining and granting privileges on views

A view can serve as a stable SQL interface for applications or reports to query. Example exposing only active order counts:

~~~sql
CREATE OR REPLACE VIEW app.active_order_summary AS
SELECT
    status,
    COUNT(*) AS order_count,
    COALESCE(SUM(total_amount), 0) AS total_amount
FROM app.orders
WHERE status = 'ACTIVE'
GROUP BY status;
~~~

If the team wants the reporting account **report_reader** to read only the view:

~~~sql
GRANT USAGE ON SCHEMA app TO report_reader;
GRANT SELECT ON TABLE app.active_order_summary TO report_reader;
~~~

**Assumptions:** report_reader already exists; app.orders and referenced columns exist; the view owner has read access on source tables. Do not grant SELECT on app.orders to report_reader if the real goal is restricting readers solely to the view.

### 12.1. Views are not automatically complete security boundaries

View permission and row-level security rules differ across DBMSs, and in PostgreSQL depend on how the view is created, owner privileges, and the **security_invoker** option on supported versions. Granting SELECT on a view **can** allow reading data from base tables even when the reader lacks direct SELECT on those tables; review the data returned by the view and any RLS conditions.

When modifying a view definition, test output data, column names/types, existing grants, and all dependent views/functions. CREATE OR REPLACE VIEW cannot arbitrarily modify the column contract on PostgreSQL; breaking changes may require a separate transition changeset.

### 12.2. When to choose runOnChange?

A fully defined view can be declared in a **runOnChange: true** changeset if the team wants it to re-run when the changeset's checksum changes. This fits objects replaceable without losing business data.

Conversely, **do not use runOnChange by default for GRANT/REVOKE or destructive ALTER TABLE**. Privilege changes are point-in-time security decisions; when policy changes, a new changeset explicitly showing added or revoked grants is far more traceable than silently editing a deployed changeset.

An older release with an older view definition could also overwrite a newer release if run late with runOnChange. Production pipelines must enforce artifact ordering.

## 13. Functions: EXECUTE privilege and PUBLIC impact

PostgreSQL allows defining functions in SQL. Example side-effect-free string-processing function:

~~~sql
CREATE OR REPLACE FUNCTION app.normalize_code(input_text text)
RETURNS text
LANGUAGE sql
IMMUTABLE
AS $body$
    SELECT UPPER(BTRIM(input_text));
$body$;
~~~

After creating the function, if policy permits only role app_writer to call it:

~~~sql
REVOKE ALL ON FUNCTION app.normalize_code(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.normalize_code(text) TO app_writer;
~~~

**Why care about PUBLIC?** In PostgreSQL, EXECUTE privilege on new functions is commonly granted to PUBLIC by default. If you only GRANT EXECUTE to app_writer without addressing the broader default grant, other roles can still execute the function.

REVOKE and GRANT should run in an order and scope that avoids an unintended exposure window. You can group them in a transactional changeset on PostgreSQL when supported by the statements and Liquibase execution mode, after real verification.

Functions with **SECURITY DEFINER** are especially sensitive because they execute with the owner's privileges rather than the caller's. Inspect search_path, full schema qualification, EXECUTE grants, and safety of internal SQL. An unreviewed SECURITY DEFINER function can become a privilege escalation vector even when callers hold only EXECUTE.

### 13.1. Why can splitStatements matter?

Functions or procedures often contain multiple semicolons in their body. If Liquibase splits statements on an unsuitable delimiter, SQL may be sent in invalid fragments.

A YAML changeset can use:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 103-create-normalize-function
      author: platform-team
      runOnChange: true
      preConditions:
        - onFail: HALT
        - dbms:
            type: postgresql
      changes:
        - sql:
            splitStatements: false
            sql: |
              CREATE OR REPLACE FUNCTION app.normalize_code(input_text text)
              RETURNS text
              LANGUAGE sql
              IMMUTABLE
              AS $body$
                  SELECT UPPER(BTRIM(input_text));
              $body$;
      rollback:
        - sql:
            sql: |
              DROP FUNCTION IF EXISTS app.normalize_code(text);
~~~

The function can re-run when its definition changes. However, **the DROP FUNCTION rollback deletes the object**, without automatically restoring the previous definition. It can break systems calling the function; consider a forward fix or restoring the prior definition from a verified release.

A function whose signature changes can create a new overload rather than replacing the old function; do not assume CREATE OR REPLACE replaces arbitrary changes.

## 14. Managing schemas and sequences with controlled SQL

For a new project, you may sometimes need to create a schema before creating tables and granting privileges:

~~~sql
CREATE SCHEMA app;
~~~

Using **CREATE SCHEMA IF NOT EXISTS** can be convenient in learning environments, yet it cannot verify that an existing schema has the expected owner and privileges. In production, it is better to check actual state before treating the schema as ready.

A sequence is another supporting object:

~~~sql
CREATE SEQUENCE app.invoice_number_seq
START WITH 1000
INCREMENT BY 1;
~~~

Keep clear distinctions:

- A sequence **does not automatically bind** to a table column merely by sharing a name.
- If the application calls nextval, verify privileges on the sequence.
- Dropping and recreating a sequence can reset value allocation state or cause ID collisions without proper planning.
- If a sequence is bound to a column via dependency or ownership, inspect the impact of DROP/ALTER operations.

In Liquibase, when an appropriate change type like createSequence exists, prefer it over raw SQL to express intent more clearly. Use direct SQL only when specialized syntax or attributes are genuinely needed.

Some organizations manage schemas, extensions, or owners during a DBA-executed bootstrap step. **Do not create or alter ownership of shared objects simply because the changelog has permission to execute.** Establish which system owns each object's lifecycle.

## 15. Indexes, triggers, extensions: not every object should be treated identically

### 15.1. Indexes and transaction concerns

Suppose PostgreSQL has a very large app.orders table. An index supporting queries by created_at can be created with:

~~~sql
CREATE INDEX ix_orders_created_at
ON app.orders (created_at);
~~~

To reduce write blocking, PostgreSQL supports **CREATE INDEX CONCURRENTLY** under specific conditions; this command cannot run inside a normal transaction block. An illustrative Liquibase changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 104-create-orders-index-concurrently
      author: platform-team
      runInTransaction: false
      preConditions:
        - onFail: HALT
        - dbms:
            type: postgresql
        - tableExists:
            schemaName: app
            tableName: orders
      changes:
        - sql:
            sql: |
              CREATE INDEX CONCURRENTLY ix_orders_created_at
              ON app.orders (created_at);
      rollback:
        - sql:
            sql: |
              DROP INDEX CONCURRENTLY IF EXISTS app.ix_orders_created_at;
~~~

**Apply only after checking your specific Liquibase and PostgreSQL versions.** Setting runInTransaction: false introduces partial-state risk if multiple commands exist or tooling fails mid-way. A failed CREATE INDEX CONCURRENTLY can leave behind an invalid index requiring intentional cleanup. Never use runInTransaction: false as a generic workaround to bypass DDL or transaction errors.

### 15.2. Triggers depend on functions and tables

A trigger depends on the function it calls and the table it attaches to. Typical migration ordering:

1. Create the appropriate trigger function.
2. Create or verify the target table.
3. Declare the trigger on the table.
4. Test INSERT/UPDATE/DELETE operations to ensure proper firing.
5. Verify user privileges and trigger side effects.

When removing triggers/functions, reverse the order properly and protect features relying on them. In PostgreSQL, functions run under dedicated security rules; trigger functions should never be treated as arbitrary privilege-escalation paths for callers.

### 15.3. Extensions require privileges and independent review

Example PostgreSQL syntax:

~~~sql
CREATE EXTENSION IF NOT EXISTS pgcrypto;
~~~

This command is illustrative only; **do not run it on production** without approval. Extensions can create many objects, affect schemas, privileges, upgradeability, and require special deployment account permissions. Some extensions have trusted policies and differing installation rules across PostgreSQL versions.

A **DROP EXTENSION** rollback can wipe out dependent objects or break features in other applications. If extensions are managed centrally by infrastructure, the application changelog should verify presence and request separate administration rather than owning the extension lifecycle itself.

## 16. Choosing sql, sqlFile, or formatted SQL changelog

Liquibase supports multiple ways to store SQL. Base the decision on size, DBMS specificity, and review workflows.

### 16.1. sql: embedding SQL directly in YAML

Suitable when statements are short, tied closely to one change, and easy to review:

~~~yaml
changes:
  - sql:
      sql: GRANT SELECT ON TABLE app.orders TO app_reader;
~~~

Advantage: SQL and changeset metadata sit side by side. Limitation: for long functions/procedures, multi-line YAML and semicolon rules become hard to maintain.

### 16.2. sqlFile: storing SQL in a separate versioned file

Example referencing SQL in a changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 105-grant-report-access
      author: platform-team
      preConditions:
        - onFail: HALT
        - dbms:
            type: postgresql
      changes:
        - sqlFile:
            path: sql/grants/report-access.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: true
            endDelimiter: ";"
      rollback:
        - sql:
            sql: REVOKE SELECT ON TABLE app.active_order_summary FROM report_reader;
~~~

**This is a structural example, not a request to create files in this lesson.** In real deployments, the path must point to an existing SQL file managed in the same repository, with content such as:

~~~sql
GRANT USAGE ON SCHEMA app TO report_reader;
GRANT SELECT ON TABLE app.active_order_summary TO report_reader;
~~~

**Warning:** the illustrative rollback only revokes SELECT on the view and **does not revoke USAGE on the schema**. That may be intentional if USAGE is shared with other objects, or an oversight if the role no longer needs the schema. Every privilege must have an owner and a clear revocation plan.

**relativeToChangelogFile: true** resolves the path relative to the changelog containing the change, avoiding dependence on the CLI working directory. **splitStatements** and **endDelimiter** must be evaluated when SQL contains functions, blocks, or special delimiters; do not leave defaults on if they break statements.

### 16.3. Formatted SQL changelog

Some teams store metadata and SQL in the same **Liquibase formatted SQL** file:

~~~sql
--liquibase formatted sql

--changeset platform-team:106-grant-reader dbms:postgresql
GRANT USAGE ON SCHEMA app TO app_reader;
GRANT SELECT ON TABLE app.orders TO app_reader;
--rollback REVOKE SELECT ON TABLE app.orders FROM app_reader;
--rollback REVOKE USAGE ON SCHEMA app FROM app_reader;
~~~

This suits SQL-focused teams, yet requires understanding how Liquibase splits changesets, detects rollbacks, comments, and delimiters in your exact tool version. Not every plain SQL syntax automatically becomes Liquibase formatted SQL just by sitting in a .sql file.

### 16.4. Raw SQL has limited portability

Structured change types let Liquibase map to SQL tailored for each DBMS. Raw SQL is emitted with semantics understood only by a specific DBMS. Therefore, changelogs containing GRANT, CREATE EXTENSION, or SQL functions should generally carry **dbms** conditions, testing on supported engines, and clear error policies.

## 17. Preconditions and rerunnability

GRANT/REVOKE can often be invoked repeatedly at the SQL level without throwing errors when a privilege is already granted/revoked, yet **that does not mean the changeset should re-run**.

Liquibase tracks each changeset through **DATABASECHANGELOG**. For normal changesets:

- First run with no history: evaluates preconditions then executes.
- Subsequent runs, once cleanly recorded: generally skipped.
- Editing a deployed changeset's content: can raise a checksum error.
- When privilege policy needs updating: create a new changeset with a new id clearly expressing the granted or revoked permissions.

Example checking a role prior to granting:

~~~yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - dbms:
      type: postgresql
  - sqlCheck:
      expectedResult: "1"
      sql: |
        SELECT COUNT(*)
        FROM pg_roles
        WHERE rolname = 'app_reader'
~~~

This condition confirms the role exists; it does not prevent privileges from being altered later by another process. **Preconditions are not continuous drift-auditing tools.** If drift detection is required, inspect metadata/privileges outside changeset history and maintain an approved reconciliation workflow.

Do not use **MARK_RAN** just to let a pipeline continue when a required role or object is missing; that records the changeset as completed even though the privilege was never granted. **HALT** is the safe choice for mandatory security conditions.

## 18. Safety when parameterizing GRANT and objects

Sometimes teams want one changelog for dev, test, and production schemas with varying schema or role names. Liquibase supports changelog parameters, yet property substitution is string/value replacement during changelog processing—**not equivalent to prepared statements** or safe JDBC binding.

Schema, role, and object names are **SQL identifiers**. If interpolated into raw SQL from untrusted input, they can cause syntax errors, misdirected grants, or SQL injection risks. Never let user requests or untrusted data arbitrarily determine the role name in a GRANT.

Use a controlled mapping table:

| Environment | Allowed schema | Runtime role |
|---|---|---|
| Dev | dev_app | dev_app_reader |
| Test | test_app | test_app_reader |
| Production | app | app_reader |

In CI/CD, validate that values belong to an environment **allowlist**; review resolved SQL; never rely on job names alone as proof of the connected database. If a role does not exist, halt and investigate instead of creating users/roles with passwords inside changelogs.

**Never store passwords, tokens, private keys, or connection strings containing secrets in GRANT SQL, changelogs, or update-sql output.** Secrets belong in secret management systems and are supplied to deployment processes per policy.

## 19. Ownership and differences across DBMSs

SQL statements in this lesson target PostgreSQL. Important differences:

| Topic | PostgreSQL | Differences to check in other DBMSs |
|---|---|---|
| Role/user | Roles can have LOGIN, memberships, and object privileges | MySQL, Oracle, and SQL Server organize principals, users, and roles under distinct models |
| Schema USAGE | USAGE ON SCHEMA is needed to resolve objects | SQL Server has a different schema permission model; MySQL uses database-level privileges |
| Sequence | USAGE/SELECT/UPDATE privileges on sequences | Other engines have different sequence/identity syntax and models |
| Default privileges | ALTER DEFAULT PRIVILEGES by creator role | Syntax cannot be translated verbatim to every DBMS |
| Function EXECUTE | EXECUTE and notable default PUBLIC grants | Procedure/function privileges and definer/invoker rules vary |
| Extension | CREATE EXTENSION and trusted/privilege policies | Other DBMSs use different packages, plugins, or capabilities |
| Transactional DDL | Many DDL commands support transactions, with exceptions like CREATE INDEX CONCURRENTLY | MySQL and other DBMSs have implicit commits and varying DDL limits |

In multi-DBMS systems, split changesets by **dbms**, use common change types where possible, and test each branch on its target DBMS. Do not craft a "syntactically pretty" SQL changelog and assume it runs across all engines.

### 19.1. GRANT and ownership are not the same operation

A GRANT does not change a table's owner. Transferring ownership requires a different statement with its own privilege requirements and consequences. Changing owners can alter future ALTER/DROP capabilities and grant policies, especially when default privileges or owner-context functions are involved.

Never transfer object ownership to an application runtime account merely to work around a runtime error. Keep a stable ownership model for schemas and objects managed by Liquibase.

## 20. Rolling back privileges and supporting objects

Rollbacks can be grouped into three categories:

**Group A — access privileges:** e.g., GRANT SELECT reversed via REVOKE SELECT. Still, verify whether the grant existed beforehand and whether the role retains effective access via membership/PUBLIC.

**Group B — new supporting objects:** e.g., CREATE VIEW reversed via DROP VIEW. If the view is already used by applications or has dependencies, DROP can disrupt service; sometimes a corrective definition or separate changeset is better.

**Group C — shared administrative objects:** extensions, schemas, roles, or default privileges may serve multiple services. Automatic rollback via DROP/REVOKE may be inappropriate; recovery may require coordination by DBAs or infrastructure teams.

| Change | Expressible rollback | Question to confirm |
|---|---|---|
| GRANT SELECT on table | REVOKE SELECT | Did the grant pre-exist? Do other services use it? |
| GRANT EXECUTE function | REVOKE EXECUTE | Do PUBLIC or parent roles still hold access? |
| ALTER DEFAULT PRIVILEGES | REVOKE matching default privilege | How are objects created during the interim handled? |
| CREATE VIEW | DROP VIEW or restore prior definition | Are apps/objects dependent on it? |
| CREATE FUNCTION | DROP FUNCTION or corrective definition | What about signature, overloads, and EXECUTE grants? |
| CREATE SEQUENCE | DROP SEQUENCE | Will allocated values and ownership links be lost? |
| CREATE INDEX | DROP INDEX | Query plans, uniqueness, and online DDL feasibility? |
| CREATE EXTENSION | Often should not auto-DROP | Are there dependent objects or shared services? |

**Do not treat rollback SQL as a complete inverse of a security action.** Effective permissions can stem from multiple sources, and data/object lifecycles evolve after a GRANT. Every rollback needs bounded scope, preconditions, or at least clear operational evidence.

## 21. Safe CI/CD workflow for SQL privileges and objects

A pipeline can deploy following these steps:

1. **Pin versions:** use the exact tested changelog revision, Liquibase version, Java runtime, and JDBC driver.
2. **Identify owners:** which role creates objects, which role can GRANT, and who manages login roles and secrets.
3. **Verify target:** actual host, database, schema, and account match the intended environment.
4. **Verify dependencies:** roles, schemas, tables, sequences, and views/functions exist in exact order.
5. **Validate changelog:** run Liquibase validate.
6. **Preview SQL:** generate update-sql, inspect GRANT/REVOKE, roles, schemas, and risky DROP/CREATE operations.
7. **Test in test/staging:** run migrations using near-production privileges, not solely superuser.
8. **Verify effective privileges:** use has_*_privilege or equivalent tools; test reads/writes with the runtime role.
9. **Production gate:** evaluate approvals, backups/recovery where objects hold data or many dependencies, and deployment window.
10. **Monitored deployment:** single job with clear ownership, secret-free logs, reconciled against DATABASECHANGELOG.
11. **Post-check:** privileges match the allowed set, application features work, and no leftover excessive grants or orphaned objects remain.

Example commands:

~~~bash
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties status --verbose
liquibase --defaults-file=liquibase.properties update-sql
~~~

After review and approval:

~~~bash
liquibase --defaults-file=liquibase.properties update
~~~

Command names may vary by CLI version; older documentation may call it updateSQL. **validate does not prove GRANT will succeed in production**, and **update-sql does not prove roles and effective privileges are accurate**. Verify against the target database or a representative environment.

When Spring Boot runs Liquibase at startup and CI/CD also runs migration jobs, assign a single owner per release. DATABASECHANGELOGLOCK coordinates process concurrency, but it is not an authorization mechanism and does not resolve two different app versions trying to grant/revoke conflicting privileges.

## 22. Hands-on Scenario: granting read access for reporting

**Context:** a sales application has table app.orders. A reporting service needs to view ACTIVE order counts without reading the entire orders table and without write privileges.

### Step 1. Prepare database and role

In learning database **shop_lab**, inspect schema app and table orders. Role **report_reader** is pre-created by infrastructure or DBAs; do not commit passwords or login-role creation commands into the lesson.

### Step 2. Create the view

Write a changeset creating **app.active_order_summary** per the definition in section 12. The migration account has appropriate ownership and view-creation privileges; review what data the view may expose.

### Step 3. Grant privileges

Write a changeset executing GRANT USAGE ON SCHEMA app and GRANT SELECT ON app.active_order_summary TO report_reader. Do not GRANT SELECT on app.orders to report_reader if the requirement limits access to the view alone.

### Step 4. Pre-execution check

Run validate and update-sql against shop_lab. Confirm the SQL contains no GRANT ALL, grants nothing to PUBLIC, and touches no other databases/schemas.

### Step 5. Execute

Run update using a migration account with required privileges. Verify the changeset row in DATABASECHANGELOG.

### Step 6. Verify privileges

~~~sql
SELECT
    has_schema_privilege('report_reader', 'app', 'USAGE') AS schema_access,
    has_table_privilege(
        'report_reader', 'app.active_order_summary', 'SELECT'
    ) AS view_select,
    has_table_privilege(
        'report_reader', 'app.orders', 'SELECT'
    ) AS base_table_select;
~~~

Under least privilege, expect schema_access = true, view_select = true, and base_table_select = false. If base_table_select = true, investigate the privilege source: membership, PUBLIC, or an earlier direct GRANT.

### Step 7. Test querying with the actual role

Using an authorized login/role-switch mechanism, test SELECT on the view and direct SELECT on orders using the exact runtime identity—not owner/superuser. Also observe RLS, data scope, and application queryability.

### Step 8. Verify rollback in lab

Only when no dependent applications remain, test REVOKE SELECT on the view and confirm the role can no longer read it. Never drop shared schemas or views just to demonstrate rollback if other services still use them.

**Expected outcome:** learners can explain why SELECT on a view does not imply SELECT on the base table, why schema USAGE is required, and why GRANT rollbacks must account for before/after effective privileges.

## 23. Error scenarios and resolution

| Symptom | Possible cause | Resolution |
|---|---|---|
| GRANT reports role does not exist | Role not bootstrapped yet or misspelled | Check pg_roles and role-creation workflow; halt migration conditionally |
| permission denied on GRANT | Deployment role is not owner/lacks GRANT OPTION | Identify owner and grant policy; do not escalate to superuser casually |
| App still cannot SELECT | Missing schema USAGE, table privilege, or role membership | Check has_schema_privilege, has_table_privilege, runtime connection |
| App can INSERT but fails ID generation | Missing sequence privilege for nextval or wrong ID config | Check column type, sequence, and required privileges |
| REVOKED yet role can still read | Inherited via membership, PUBLIC, or another grant path | Audit effective privileges and all grant chains |
| Function callable by unintended roles | PUBLIC retains EXECUTE or overly broad GRANT | Check default privileges and effective EXECUTE rights |
| View change breaks application | Column contract altered; unexamined dependencies | Review CREATE OR REPLACE and consumers; use multi-phase transition |
| Function SQL mis-split | Inappropriate splitStatements/endDelimiter | Adjust SQL handling and test on DBMS |
| CREATE INDEX CONCURRENTLY fails | Ran in transaction or hit contention/bad data | Check runInTransaction, index state, recovery plan |
| SQL file not found | Wrong path or relativeToChangelogFile | Check project structure and paths inside artifact |
| Right changelog ran in wrong schema | Wrong JDBC URL, default schema, or placeholder | Verify target database/schema and resolved SQL |
| Rollback strips needed permissions | REVOKE affected a shared role | Check baseline and dependencies before rolling back |
| Checksum mismatch | Edited an executed privilege/object changeset | Preserve history; create new changeset or follow controlled change process |
| Right role yet denied on data rows | RLS or application security policy | Distinguish table privileges from row-level policies |

Never edit DATABASECHANGELOG directly, nor use clear-checksums or MARK_RAN merely to hide permission errors or skip missing mandatory objects. If overly broad permissions were accidentally granted, assess impact immediately, issue corrective revocations, and re-verify effective privileges.

## 24. Checklist before promoting SQL changesets to production

- [ ] Clearly identified which role receives which privilege, on which object, and why.
- [ ] Avoided granting ALL PRIVILEGES or CREATE/ALTER/DROP to runtime roles unless genuinely needed.
- [ ] Roles and schemas already exist with proper owners; login/secret creation is managed outside app changelogs.
- [ ] Understand the difference between schema USAGE and table/sequence/function privileges.
- [ ] Checked role memberships, PUBLIC, RLS, and effective privileges where appropriate.
- [ ] Understand that GRANT on existing tables does not automatically extend to future tables.
- [ ] If using ALTER DEFAULT PRIVILEGES, creator role and future scope are explicit.
- [ ] All DBMS-specific SQL has preconditions/DBMS limits and was tested on the target engine.
- [ ] Ordering of object creation before GRANT and revocation before DROP is sound.
- [ ] sqlFile paths, encoding, delimiters, and splitStatements were verified with real tooling.
- [ ] Reviewed SQL after parameter substitution; schema/role names come strictly from allowlists.
- [ ] No passwords, tokens, or sensitive data appear in changelogs, update-sql, logs, or CI artifacts.
- [ ] Understand rollback can break other services' privileges or drop objects, with a recovery plan ready.
- [ ] Tested migration using a near-production privilege role, not solely superuser.
- [ ] Verified DATABASECHANGELOG, metadata, and privileges with the runtime role post-deploy.
- [ ] Changelog was peer-reviewed, versioned, and promoted through dev/test before production.

## 25. Conclusion

**Declaring access privileges and supporting objects with SQL** lets Liquibase govern a fuller set of changes supporting a database release, beyond schemas and data alone. **GRANT/REVOKE** statements, schema creation, sequences, views, functions, indexes, or extensions can sit inside changesets with **id/author**, **preconditions**, **rollbacks**, **checksums**, and history in **DATABASECHANGELOG**.

Still, a privilege migration is only trustworthy when it enforces **least privilege**, verifies the **right target role and database**, accounts for **effective privileges via membership/PUBLIC**, manages **object dependencies**, reviews actual SQL, and provides sound rollback handling. In the DATABASE_SCHEMA_MIGRATION_LIQUIBASE module, this approach bridges DBMS-specific SQL with verified Liquibase workflows across dev, test, production, and Spring Boot/CI/CD pipelines—reducing manual permission grants while strengthening change traceability.
