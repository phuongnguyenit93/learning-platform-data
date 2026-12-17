# Privileges on Databases, Schemas, Tables, and Operations

A course management application has many types of users: students viewing their enrollment information, staff updating class statuses, background jobs importing data, and administrators altering table structures. If every connection uses a single all-powerful account, a bug in the application or a wrong SQL statement can affect the entire database.

A DBMS provides **privileges** to determine which role is permitted to connect, see a schema, read tables, insert rows, update specific columns, call functions, or perform administrative operations. Good privilege design ensures each component has only the capabilities required for its job.

This lesson belongs to the **Data Security** chapter of the **DATABASE_FUNDAMENTALS** module. Content uses PostgreSQL as the primary example. Privilege names, role models, and granting mechanics can differ across PostgreSQL, MySQL, SQL Server, Oracle Database, and SQLite.

After this lesson, you will be able to:

- Distinguish identity authentication from operation authorization.
- Understand login roles, group roles, ownership, and the principle of least privilege.
- Describe privilege layers at the database, schema, table, column, sequence, and function levels.
- Use `GRANT`, `REVOKE`, `ALTER DEFAULT PRIVILEGES`, and `SET ROLE`.
- Design read, write, owner, and migration roles with separate responsibilities.
- Understand why `USAGE` on a schema and privileges on tables must be granted separately.
- Distinguish data-manipulation privileges from structural-change and administrative privileges.
- Inspect effective privileges, handle `PUBLIC`, role membership, `search_path`, and row-level security.
- Deploy privilege changes safely via migrations and verify using real accounts.

## 1. Authentication and Authorization Are Two Separate Concerns

**Authentication** answers the question: "Who is this connection?"

For example: PostgreSQL verifies the `app_runtime` account using a configured authentication mechanism such as password, certificate, LDAP, Kerberos, or another appropriate method.

**Authorization** answers the question: "What is this identity or role permitted to do?"

For example:

- Is `app_runtime` allowed to connect to database `training_db`?
- Is the role allowed to access schema `app`?
- Is it allowed to read table `app.enrollments`?
- Is it allowed to update the `status` column?
- Is it allowed to delete rows or truncate the entire table?
- Is it allowed to create functions, triggers, or new tables?

A successfully authenticated connection **does not mean** it is allowed to read every table. Conversely, being granted a privilege on a table does not automatically allow someone to log into the server.

You can visualize the path:

```mermaid
flowchart TD
    A["Client sends connection info"]
    B["Authentication: verify identity"]
    C["CONNECT: allowed into database?"]
    D["USAGE: allowed to access schema?"]
    E["Privilege: allowed to act on object?"]
    F["RLS/Policy: which rows can be seen or edited?"]
    G["Execute operation"]
    X["Deny"]
    A --> B
    B -->|Success| C
    B -->|Failure| X
    C -->|Yes| D
    C -->|No| X
    D -->|Yes| E
    D -->|No| X
    E -->|Yes| F
    E -->|No| X
    F -->|Allowed| G
    F -->|Blocked| X
```

This diagram illustrates common control layers. Depending on the statement, a DBMS may also check privileges on sequences, functions, views, row policies, ownership, and other security mechanisms.

## 2. Roles in PostgreSQL: Users and Privilege Groups

In PostgreSQL, a **role** is the central object for managing identities and privileges. A role can:

- Have the `LOGIN` attribute to serve as a connection identity.
- Lack `LOGIN` and act as a privilege group.
- Own databases, schemas, tables, sequences, or functions.
- Be granted direct privileges on objects.
- Be a member of another role to receive privileges via membership.

PostgreSQL does not strictly separate "user" and "group" into two distinct object types. A user can be modeled as a role with `LOGIN`; a group is usually a `NOLOGIN` role.

Example:

```sql
CREATE ROLE app_reader NOLOGIN;
CREATE ROLE app_writer NOLOGIN;
CREATE ROLE app_owner NOLOGIN;

CREATE ROLE app_runtime LOGIN;
```

Meaning:

- `app_reader`: read privilege group.
- `app_writer`: write privilege group.
- `app_owner`: role owning application objects.
- `app_runtime`: identity the application uses to connect.

There is no need to create a high-privilege account for every service. You can grant membership to the login role:

```sql
GRANT app_reader TO app_runtime;
GRANT app_writer TO app_runtime;
```

When membership permits privilege inheritance, `app_runtime` can use the privileges of both group roles. Inheritance behavior and `SET ROLE` capability also depend on role attributes and membership options in your PostgreSQL version; check the active policy.

**Principle:** group roles describe required privileges; login roles represent specific connections or services. This separation lets you adjust privileges without granting individual permissions to every account.

## 3. Least Privilege

**Least privilege** means each role is granted only the privileges needed for its duty, within the necessary scope and duration.

For example, an application that reads course listings does not need:

- `DROP TABLE`.
- `CREATE` schema.
- `TRUNCATE` on the enrollments table.
- `UPDATE` on payment status.
- Database ownership.
- Superuser privileges.

If an application only needs to view three columns of a table, you can restrict privileges at the column level or provide a view containing only permitted fields.

Suggested table:

| Component | Need | Suitable Role |
| --- | --- | --- |
| Lookup API | Read published data. | `app_reader` |
| Enrollment update API | Read and modify select business data. | `app_writer` with scoped privileges |
| Migration | Create/alter tables, indexes, functions. | `app_owner` or dedicated deployment role |
| Reporting job | Read data or summary views. | Dedicated read role for reporting |
| DB administration | Manage config, roles, backups. | Separate admin role, used with controls |

Do not share a single superuser role across applications, migrations, and administrators. A superuser can bypass many ordinary privilege checks and cause wide damage if credentials are exposed.

## 4. At Which Layers Are Privileges Granted?

In PostgreSQL, privileges are granted across many object types:

| Object Layer | Representative Privileges or Capabilities | Purpose |
| --- | --- | --- |
| **Database** | `CONNECT`, `CREATE`, `TEMPORARY` | Connect, create schemas, or create temporary tables. |
| **Schema** | `USAGE`, `CREATE` | Look up objects or create objects in a schema. |
| **Table / view** | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER` | Read, write, delete, reference, or create triggers. |
| **Column** | `SELECT`, `INSERT`, `UPDATE`, `REFERENCES` | Restrict operations to specific columns. |
| **Sequence** | `USAGE`, `SELECT`, `UPDATE` | Get next value, read, or set sequence value. |
| **Function / procedure** | `EXECUTE` | Call routine. |
| **Type / domain** | `USAGE` | Use user-defined data types. |
| **Foreign data wrapper / server** | Specific privileges such as `USAGE` | Use external data sources per configuration. |

Privileges at these layers **do not automatically substitute for each other**. Having table read privilege does not mean having schema creation privilege; having `USAGE` on a schema does not mean having `SELECT` on all tables inside it.

## 5. Privileges on a Database

A role generally needs the `CONNECT` privilege to open a connection to a database.

```sql
GRANT CONNECT
ON DATABASE training_db
TO app_runtime;
```

Common database privileges:

- `CONNECT`: allows connecting.
- `CREATE`: allows creating schemas, publications, and certain database-level objects depending on the DBMS.
- `TEMPORARY` or `TEMP`: allows creating temporary tables.

Example granting only connection access:

```sql
GRANT CONNECT ON DATABASE training_db TO app_runtime;
REVOKE CREATE ON DATABASE training_db FROM app_runtime;
```

`REVOKE CREATE` only has an effect if the role currently holds that privilege directly, via membership, or via `PUBLIC`; check effective privileges after making changes.

### A Database Privilege Does Not Grant Read Access to All Tables

Even when `app_runtime` has `CONNECT`, it still needs privileges on the schemas and objects its queries use. Granting `CONNECT` does not automatically allow the role to read `app.enrollments`.

PostgreSQL has default privileges on newly created databases, including privileges related to `CONNECT` and `TEMPORARY` for `PUBLIC` in typical configurations. Therefore, when restricting access, inspect privileges granted directly as well as those coming from `PUBLIC` and memberships.

## 6. Privileges on Schemas: USAGE and CREATE

A schema is a namespace containing tables, views, sequences, functions, and other objects.

Two key privileges:

- `USAGE`: allows looking up/accessing object names within the schema, provided the role also holds necessary privileges on the objects themselves.
- `CREATE`: allows creating new objects in the schema.

Example:

```sql
GRANT USAGE ON SCHEMA app TO app_reader;
GRANT USAGE ON SCHEMA app TO app_writer;
```

To allow a deployment role to create tables:

```sql
GRANT USAGE, CREATE ON SCHEMA app TO app_owner;
```

`USAGE` on a schema does not grant table read access. For instance, a role with `USAGE` but without `SELECT` on `app.enrollments` still cannot read the table.

Likewise, having `SELECT` on a table without `USAGE` on its containing schema causes access via that schema name to be denied.

### Why Restrict CREATE on Shared Schemas?

If an untrusted role has `CREATE` on a schema that the application uses in `search_path`, it can create objects with colliding names to cause ambiguity during name resolution. Therefore:

- Only trusted deployment or owner roles should have `CREATE`.
- Ordinary runtime roles only need `USAGE`.
- Do not place schemas writable by untrusted users in a priority position in the `search_path` of sensitive code.

## 7. Privileges on Tables and Views

Common table operation privileges in PostgreSQL:

| Privilege | Permits |
| --- | --- |
| `SELECT` | Reading rows/columns subject to privilege scope and other policies. |
| `INSERT` | Inserting rows. |
| `UPDATE` | Updating rows/columns. |
| `DELETE` | Deleting rows. |
| `TRUNCATE` | Emptying the table. |
| `REFERENCES` | Creating foreign keys referencing the table/columns. |
| `TRIGGER` | Creating triggers on the table, if other privilege conditions are met. |

Granting read access:

```sql
GRANT SELECT
ON TABLE app.enrollments
TO app_reader;
```

Granting write access:

```sql
GRANT INSERT, UPDATE, DELETE
ON TABLE app.enrollments
TO app_writer;
```

Granting privileges across multiple tables in a schema:

```sql
GRANT SELECT
ON ALL TABLES IN SCHEMA app
TO app_reader;
```

```sql
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
TO app_writer;
```

In PostgreSQL, `ALL TABLES IN SCHEMA` covers tables and views within supported syntax scope; check the exact object types and required privileges. Table privileges do not grant ownership.

### DELETE Is Not the Same as TRUNCATE

A role with `DELETE` can remove rows by condition; `TRUNCATE` is a separate privilege. Do not grant `TRUNCATE` to a business application if it does not need to empty entire tables.

## 8. Column-Level Privileges: Restricting Which Data Can Be Read or Edited

PostgreSQL supports certain privileges at the column level, useful when a role only needs to view or edit a subset of data.

Example reading only course code and status:

```sql
GRANT SELECT (enrollment_id, course_code, status)
ON TABLE app.enrollments
TO app_reader;
```

Example allowing a role to update only status:

```sql
GRANT UPDATE (status)
ON TABLE app.enrollments
TO app_status_editor;
```

You can restrict insertable columns:

```sql
GRANT INSERT (student_id, course_code, status)
ON TABLE app.enrollments
TO app_enroller;
```

### Broad Table Privileges Can Negate Column Restrictions

If a role already has table-level `SELECT`, it can read all columns permitted by that table privilege; adding a grant to read only three columns does not narrow the broader existing privilege.

Similarly, table-level `UPDATE` allows updating all applicable columns; column-level `UPDATE` is not a deny command for the remaining columns.

To enforce column-level restrictions, inspect all grant paths: direct, via role membership, `PUBLIC`, and ownership.

### When to Use a View?

If an API should only see a subset of columns or transformed data, a view can provide a clean data interface:

```sql
CREATE VIEW app.public_enrollment_summary AS
SELECT enrollment_id, course_code, status
FROM app.enrollments;
```

Then grant `SELECT` only on the view to the read role, and do not grant read access to the base table unless needed. Design views, owner/invoker rights, and RLS properly for your PostgreSQL version to avoid unintentionally widening access.

## 9. Privileges on Sequences

Sequences are commonly used to provide auto-increment values. PostgreSQL has three main privileges:

- `USAGE`: allows calling `nextval` and certain related operations.
- `SELECT`: allows reading sequence state via `currval`/`last_value` per rules.
- `UPDATE`: allows setting values or calling state-updating operations like `setval`.

Example granting sequence usage in a schema:

```sql
GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA app
TO app_writer;
```

If the application calls `nextval` directly or uses a `serial` column, sequence privileges may need to be granted separately; `INSERT` on a table does not automatically imply permission to call every sequence.

For `IDENTITY` columns, value generation and privilege checks differ from `serial`; verify behavior on your target PostgreSQL version instead of mechanically granting broad sequence privileges.

**Do not grant `UPDATE` on a sequence if the application only needs to generate new IDs.** Permission to reset values can corrupt ID generation if misused.

## 10. Privileges to Call Functions and Procedures

A role may need to invoke computation, lookup, or business-logic routines.

Example:

```sql
GRANT EXECUTE
ON FUNCTION app.calculate_fee(integer)
TO app_runtime;
```

Granting access to existing functions in a schema:

```sql
GRANT EXECUTE
ON ALL FUNCTIONS IN SCHEMA app
TO app_runtime;
```

PostgreSQL also provides syntax to grant privileges on routines, including procedures in supported versions. When routines share names or are overloaded, specify the parameter type signature to avoid granting to the wrong routine.

### EXECUTE Does Not Mean the Function Runs with All Caller Privileges

PostgreSQL functions default to running with the caller's privileges (`SECURITY INVOKER`). Functions declared `SECURITY DEFINER` run with the function owner's privileges, creating a special security boundary that requires careful review.

A `SECURITY DEFINER` function can expose a controlled operation without giving the caller direct access to tables. However, if the function fails to validate inputs, uses an unsafe `search_path`, or grants `EXECUTE` too broadly, it can become a privilege-escalation path.

### Default EXECUTE Privilege for PUBLIC

In PostgreSQL, new functions typically have `EXECUTE` granted to `PUBLIC` by default. If strict control is needed, consider revoking this privilege from existing functions and configuring default privileges for functions created in the future.

Example:

```sql
REVOKE EXECUTE
ON ALL FUNCTIONS IN SCHEMA app
FROM PUBLIC;
```

Revoking default privileges for new functions created by the owner role:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
```

This is a policy change whose impact on applications and shared routines must be checked before deployment.

## 11. Object Ownership Differs from Operational Privileges

A role with `SELECT`, `INSERT`, or `UPDATE` does not become the table owner.

An **owner** has control over the object, including many administrative capabilities such as altering structure, changing the owner, or dropping the object, beyond ordinary data manipulation privileges. Superusers can bypass many privilege checks.

Example:

```sql
CREATE SCHEMA app AUTHORIZATION app_owner;
```

Tables can be created after switching to the owner role:

```sql
SET ROLE app_owner;

CREATE TABLE app.enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL,
    course_code VARCHAR(20) NOT NULL,
    status VARCHAR(20) NOT NULL
);

RESET ROLE;
```

Objects created while the active role is `app_owner` will belong to that role (barring object-specific nuances). This keeps ownership consistent even when migrations are launched via a deployment account with membership.

Do not let the application runtime role own tables simply because it needs `INSERT` or `UPDATE`. If runtime owns tables, restricting DDL privileges becomes difficult to achieve as intended.

## 12. Separating Owner, Migration, and Runtime Roles

A common model:

| Role | LOGIN? | Responsibility |
| --- | --- | --- |
| `app_owner` | No | Owns application schemas and objects. |
| `app_reader` | No | Read privilege group. |
| `app_writer` | No | Permitted write privilege group. |
| `app_runtime` | Yes | Application connection account, receiving reader/writer memberships. |
| `migration_runner` | Yes or via deployment mechanism | Runs migrations with needed privileges to switch to owner. |
| `db_admin` | Yes, controlled | Administers databases, roles, backups, and operations. |

Deployment accounts can be granted appropriate membership to `SET ROLE app_owner` during migrations. There is no need to store a password for a `NOLOGIN` owner role.

Runtime accounts should use dedicated credentials stored in a secret manager or suitable secrets-management system. Do not write real passwords into migrations, source code, or SQL documentation.

## 13. Example of Least-Privilege Provisioning

Assuming schema `app` is created and table `app.enrollments` already exists. The following statements illustrate configuring read and write roles:

```sql
-- Group roles, not used for direct login.
CREATE ROLE app_reader NOLOGIN;
CREATE ROLE app_writer NOLOGIN;
CREATE ROLE app_owner NOLOGIN;

-- Application connection role.
CREATE ROLE app_runtime LOGIN;

-- Attach privilege groups to runtime.
GRANT app_reader TO app_runtime;
GRANT app_writer TO app_runtime;

-- Database connect privilege.
GRANT CONNECT ON DATABASE training_db TO app_runtime;

-- Schema lookup privilege.
GRANT USAGE ON SCHEMA app TO app_reader, app_writer;

-- Read role only reads tables.
GRANT SELECT
ON ALL TABLES IN SCHEMA app
TO app_reader;

-- Write role can read and modify data.
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
TO app_writer;

-- Sequence privileges for flows using sequences directly/serial.
GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA app
TO app_writer;
```

This example grants write privileges across all tables in schema `app`, which may be broader than an actual application needs. For systems with audit, payment, or internal tables, grant on each specific table needed rather than using `ALL TABLES`.

### Checking the Runtime Role

```sql
SELECT
    has_database_privilege('app_runtime', 'training_db', 'CONNECT')
        AS can_connect,
    has_schema_privilege('app_runtime', 'app', 'USAGE')
        AS can_use_schema,
    has_table_privilege('app_runtime', 'app.enrollments', 'SELECT')
        AS can_read_enrollments,
    has_table_privilege('app_runtime', 'app.enrollments', 'DELETE')
        AS can_delete_enrollments;
```

Effective-privilege checks are more informative than merely reading the `GRANT` statements that were run, because privileges can come from memberships or `PUBLIC`.

## 14. Default Privileges for Objects Created in the Future

A statement like:

```sql
GRANT SELECT ON ALL TABLES IN SCHEMA app TO app_reader;
```

applies only to **objects existing at the time the command runs**. Tables created later do not automatically receive this privilege.

PostgreSQL provides `ALTER DEFAULT PRIVILEGES` to configure privileges for new objects created by a specific role.

Example:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT ON TABLES TO app_reader;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLES TO app_writer;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT USAGE, SELECT ON SEQUENCES TO app_writer;
```

From that point on, new tables and sequences created by `app_owner` in schema `app` will receive the corresponding privileges.

### Default Privileges Have Three Important Limitations

1. **Not retroactive:** does not grant privileges on existing tables. Use `GRANT ON ALL TABLES` or `ALL SEQUENCES` for existing objects.
2. **Tied to the creating role:** if migrations create tables under a different role, `app_owner`'s default privileges do not automatically apply.
3. **Not a schema privilege:** roles using the objects still need `USAGE` on the schema.

### Function Default Privileges and PUBLIC

PostgreSQL defaults to granting `EXECUTE` on new functions to `PUBLIC`. For a strict policy, configure default privileges on the exact function-creating role:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
```

In PostgreSQL, global and schema-level default privileges combine in specific ways; a schema-level `REVOKE` cannot remove privileges granted by global default privileges. Thus, when revoking default `PUBLIC` privileges, understand the configuration scope and test with a dummy function created under the exact role.

## 15. PUBLIC: Privileges Shared with Every Role

`PUBLIC` is a special group representing every role in the database. If a privilege is granted to `PUBLIC`, every role can receive that privilege unless another mechanism restricts it.

Example:

```sql
GRANT CONNECT ON DATABASE training_db TO PUBLIC;
```

This allows any role to receive `CONNECT` via `PUBLIC`.

To revoke:

```sql
REVOKE CONNECT ON DATABASE training_db FROM PUBLIC;
```

Then re-grant to the necessary role:

```sql
GRANT CONNECT ON DATABASE training_db TO app_runtime;
```

Do not run mass revocations in production before identifying whether administrative tools, background jobs, and legitimate users rely on `PUBLIC` privileges.

### Why Must PUBLIC Be Checked?

A role may not have been granted `SELECT` directly, yet still be able to read a table because the privilege was granted to `PUBLIC`. Inspecting only privileges attached directly to a role is insufficient to determine effective privileges.

## 16. GRANT OPTION and the Ability to Re-Grant Privileges

Normally, a role receiving a privilege can use it, but cannot automatically grant it onward to others.

If re-granting needs to be allowed, use `WITH GRANT OPTION`:

```sql
GRANT SELECT
ON TABLE app.enrollments
TO app_data_steward
WITH GRANT OPTION;
```

`app_data_steward` can grant that `SELECT` privilege to other roles within permitted scope.

Re-granting creates an additional privilege-management branch. When revoking, review downstream privileges granted through that grant option. PostgreSQL supports `RESTRICT` and `CASCADE` in `REVOKE`:

- `RESTRICT`: refuses to revoke if dependent grants created via the grant option still exist.
- `CASCADE`: also revokes dependent grants made through the grant option.

Example:

```sql
REVOKE SELECT
ON TABLE app.enrollments
FROM app_data_steward
RESTRICT;
```

Do not grant `WITH GRANT OPTION` to ordinary application roles without a clear administrative requirement.

## 17. REVOKE: Revoking Privileges and Checking Inherited Privileges

`REVOKE` revokes a previously granted privilege:

```sql
REVOKE DELETE
ON TABLE app.enrollments
FROM app_writer;
```

However, if `app_writer` is still a member of another role holding `DELETE`, or `PUBLIC` has the privilege, the role may still be able to perform the operation.

Revocation procedure:

1. Identify currently effective privileges and their grant sources.
2. Revoke from the direct role if that is the source.
3. Check memberships and `PUBLIC` privileges.
4. Check ownership or administrative privileges that can bypass restrictions.
5. Re-test using the exact login/runtime role.
6. Confirm the application and legitimate jobs still function.

**`REVOKE` is not an absolute deny command.** PostgreSQL primarily uses a grant model; there is no universal `DENY` privilege to override every grant path as in some other DBMSs.

## 18. Schema Privileges and search_path

In PostgreSQL, `search_path` governs which schemas are searched when a query uses an unqualified object name.

Example:

```sql
SET search_path TO app, public;

SELECT *
FROM enrollments;
```

The DBMS searches for the `enrollments` object following the schema order in `search_path`.

This can cause confusion if multiple schemas contain objects with the same name. For sensitive statements or migrations, qualify explicitly:

```sql
SELECT *
FROM app.enrollments;
```

### Untrusted Schema Risk

If an untrusted role has `CREATE` in a schema appearing ahead of a trusted schema in `search_path`, it can create a function or object with the same name to hijack name resolution.

Principles:

- Do not grant `CREATE` on shared schemas to runtime roles unless needed.
- Prefer schema-qualified names in sensitive SQL.
- Configure `search_path` under strict control.
- Especially review `SECURITY DEFINER` functions.
- Do not include schemas writable by untrusted users in the search path of high-privilege code.

## 19. Table Privileges Do Not Mean Row-by-Row Privileges: Introducing RLS

Table `SELECT` privilege generally allows reading all rows not excluded by the query or other mechanisms. If each student should only view their own enrollments, table privileges alone are not enough.

PostgreSQL provides **Row-Level Security (RLS)** to control which rows may be read or modified.

Example enabling RLS:

```sql
ALTER TABLE app.enrollments
ENABLE ROW LEVEL SECURITY;
```

An illustrative role-based policy:

```sql
CREATE POLICY enrollment_reader_policy
ON app.enrollments
FOR SELECT
TO app_reader
USING (true);
```

This policy allows `app_reader` to read rows covered by the policy; it does not restrict per student because the condition is `true`. Real policies need conditions matching your identity and tenant model.

A policy can use `USING` to determine which existing rows can be read/updated/deleted, and `WITH CHECK` to determine whether newly inserted or post-update rows are accepted.

### Key Points to Remember About RLS

- RLS adds a row-filtering layer; the role still needs ordinary SQL privileges on the table.
- When RLS is enabled with no applicable policy, the default behavior is to deny rows for roles subject to RLS.
- Table owners normally bypass RLS unless `FORCE ROW LEVEL SECURITY` is enabled.
- Superusers and roles with `BYPASSRLS` bypass RLS.
- If an application shares one database login across many users, `current_user` is always that same role; it cannot serve as each student's individual identity.

Do not treat a session variable arbitrarily set by a client as proof of identity if the client can run arbitrary SQL. RLS is safe only when the identity or tenant context is established and protected via a trusted path.

## 20. Privileges for Creating Tables, Triggers, Foreign Keys, and DDL

Some lesser-noticed but important privileges:

- `CREATE` on a schema allows creating tables, views, sequences, and supporting objects in that schema.
- `REFERENCES` allows creating foreign keys referencing a table/columns.
- `TRIGGER` allows creating triggers on a table, when other privilege requirements are met.
- `TRUNCATE` allows emptying a table.
- Ownership is normally required for operations such as `ALTER TABLE`, `DROP TABLE`, and major structural changes.

Example:

```sql
GRANT REFERENCES
ON TABLE app.students
TO app_schema_migrator;

GRANT TRIGGER
ON TABLE app.enrollments
TO app_trigger_manager;
```

Do not grant these privileges to a runtime role simply because it needs to insert or update rows.

### DDL and DML

| Category | Examples | Representative Privileges |
| --- | --- | --- |
| DML | `SELECT`, `INSERT`, `UPDATE`, `DELETE` | Data manipulation privileges on tables/views. |
| DDL | `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE` | Creation privilege in schemas and object ownership/admin privileges. |
| Data administration | `TRUNCATE`, sequence management | Respective dedicated privileges. |
| Routines | `CALL`, `SELECT function()` | `EXECUTE` on the routine. |

Having `UPDATE` does not imply `ALTER TABLE`; having `DELETE` does not imply `DROP TABLE`.

## 21. Checking Effective Privileges in PostgreSQL

PostgreSQL provides privilege-checking functions, useful during migrations and troubleshooting.

Example:

```sql
SELECT
    has_database_privilege(
        'app_runtime', 'training_db', 'CONNECT'
    ) AS can_connect,
    has_schema_privilege(
        'app_runtime', 'app', 'USAGE'
    ) AS can_use_schema,
    has_table_privilege(
        'app_runtime', 'app.enrollments', 'SELECT'
    ) AS can_select_table,
    has_table_privilege(
        'app_runtime', 'app.enrollments', 'DELETE'
    ) AS can_delete_table;
```

Checking column privileges:

```sql
SELECT
    has_column_privilege(
        'app_runtime', 'app.enrollments', 'status', 'UPDATE'
    ) AS can_update_status,
    has_column_privilege(
        'app_runtime', 'app.enrollments', 'student_id', 'UPDATE'
    ) AS can_update_student_id;
```

Checking sequences:

```sql
SELECT has_sequence_privilege(
    'app_runtime',
    'app.enrollments_enrollment_id_seq',
    'USAGE'
);
```

Actual sequence names depend on how the schema/table was created and naming conventions. Look them up in the catalog instead of guessing.

### psql Tools

In `psql`, useful commands include:

- `\du`: list roles and attributes.
- `\dn+`: inspect schemas and privileges.
- `\dp`: inspect privileges on tables/views/sequences.
- `\ddp`: inspect default privileges.
- `\z`: alias displaying object privileges similarly to `\dp`.

For deeper investigation, inspect `pg_roles`, `pg_auth_members`, `information_schema`, and `has_*_privilege` functions. A single list of `GRANT`s does not reflect full effective privileges due to memberships, `PUBLIC`, and ownership.

## 22. Testing with the Actual Role

After granting privileges, test using the application role or switch roles in a test session:

```sql
SET ROLE app_runtime;

SELECT enrollment_id, course_code, status
FROM app.enrollments;

RESET ROLE;
```

Test a disallowed operation in a test environment:

```sql
SET ROLE app_runtime;

DROP TABLE app.enrollments;

RESET ROLE;
```

If the role does not own the table and lacks required administrative privileges, the DDL operation must be denied. Never use production tables to test destructive commands; use a test database.

Test both permitted and disallowed operations:

| Operation | Expected Result for Read Role |
| --- | --- |
| Database `CONNECT` | Permitted if granted. |
| `SELECT` on granted table | Succeeds. |
| Table `INSERT` | Denied if ungranted. |
| Table `UPDATE` | Denied if ungranted. |
| Table `DELETE` | Denied if ungranted. |
| `CREATE TABLE` in schema | Denied without `CREATE`. |
| `DROP TABLE` | Denied if not owner/sufficiently privileged. |

Testing under the exact role uncovers privileges arriving via membership or `PUBLIC` that grant scripts may not make obvious.

## 23. Managing Privileges Through Migrations

Privileges are part of schema configuration and should be managed in version control.

A privilege migration should:

1. Create group roles if missing per administrative procedure.
2. Grant database and schema privileges.
3. Grant privileges on existing tables, views, sequences, and routines.
4. Configure default privileges for the object-creating role.
5. Revoke unnecessary broad privileges after verifying dependencies.
6. Test using the runtime role.
7. Document the reason for every sensitive privilege.

Do not let every application deployment blindly run uncontrolled `GRANT ALL` statements. Migrations must be reviewable, safely repeatable by design, and have a rollback plan.

### Default Privileges Depend on the Object Creator

If a migration connects as `migration_runner` but creates a table while the active role is still `migration_runner`, `app_owner`'s default privileges do not apply.

You can run:

```sql
SET ROLE app_owner;

CREATE TABLE app.audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type TEXT NOT NULL
);

RESET ROLE;
```

The table is created under the intended owner, and `app_owner`'s default privileges apply. That is why the effective role should be standardized when running migrations.

## 24. Common Authorization Errors

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using superuser for the application | A single bug can affect the entire database/server. | Use a restricted runtime role. |
| Granting `CONNECT` and thinking it is enough | Queries still fail due to missing schema/table privileges. | Check each privilege layer. |
| Having schema `USAGE` without `SELECT` | Cannot read the table. | Grant required object privileges. |
| Granting table `SELECT` while forgetting schema `USAGE` | Cannot access the object name through the schema. | Grant both at the proper scope. |
| Granting `ALL PRIVILEGES` to every role | Privileges exceed need. | Grant each specific privilege. |
| Running `GRANT ON ALL TABLES` once | New tables do not automatically receive privileges. | Configure default privileges. |
| Setting default privileges for the wrong owner | Tables created by another role lack privileges. | Standardize `SET ROLE` in migrations. |
| Forgetting sequence privileges | `nextval` or sequence operations are denied. | Grant appropriate sequence privileges when needed. |
| Using `REVOKE` while forgetting memberships | Role still retains privileges via another role. | Check effective privileges and role memberships. |
| Ignoring `PUBLIC` | Any role may inherit unexpected privileges. | Audit `PUBLIC` privileges. |
| Giving runtime `CREATE` on a schema | Can create objects causing shadowing in `search_path`. | Grant only to trusted roles. |
| Letting runtime own tables | Runtime gains excessive DDL/admin capabilities. | Separate owner and runtime. |
| Thinking `UPDATE` implies `ALTER TABLE` | DML does not grant DDL. | Grant ownership/migration privileges separately. |
| Thinking table privileges restrict rows | Users can read more rows than intended. | Design appropriate RLS or views. |
| Using `SECURITY DEFINER` without checks | Can create a privilege-escalation path. | Review owner, `search_path`, `EXECUTE`, and inputs. |
| Checking only migration files | Misses inherited and default privileges. | Test with real roles and `has_*_privilege` functions. |

## 25. Workflow for Designing a Privilege Matrix

Before granting privileges, build a matrix by actor and operation.

Example:

| Actor | Database | Schema | Table enrollments | Sequence | DDL |
| --- | --- | --- | --- | --- | --- |
| Read API | CONNECT | USAGE | SELECT | No if not used directly | No |
| Write API | CONNECT | USAGE | SELECT, INSERT, UPDATE as needed | USAGE if calling needed sequences | No |
| Migration | CONNECT | USAGE, CREATE | Required owner/migration privileges | Manage objects | Yes within schema scope |
| Reporting | CONNECT | USAGE | SELECT on approved views/tables | No | No |
| DB Admin | Per admin policy | Per duty | Per duty | Per duty | Per duty |

Then:

1. Define login roles for each service/user.
2. Create group roles by duty.
3. Assign memberships intentionally.
4. Grant database, schema, and object privileges.
5. Grant column privileges or use views when data restriction is needed.
6. Configure default privileges for the owner.
7. Consider RLS if row-level restriction is needed.
8. Inspect `PUBLIC`, owner, superuser, and roles allowed to bypass RLS.
9. Test both allowed paths and paths that must be denied.
10. Monitor and review privileges periodically.

### Pre-Production Privilege Checklist

- [ ] The application uses a dedicated runtime role, not superuser.
- [ ] The owner role does not need to log in routinely.
- [ ] Authentication and authorization are separated.
- [ ] `CONNECT` is granted on the right database.
- [ ] `USAGE` is granted on required schemas.
- [ ] Proper table/view/column privileges are granted.
- [ ] Sequences and routines have been checked.
- [ ] `CREATE`, `TRUNCATE`, `REFERENCES`, `TRIGGER`, and DDL are restricted.
- [ ] Default privileges are configured for the exact object-creating role.
- [ ] Privileges from `PUBLIC` and memberships have been audited.
- [ ] RLS has been considered if row-level limits are needed.
- [ ] `SECURITY DEFINER` and `search_path` have been reviewed.
- [ ] Tested with the actual runtime role.
- [ ] Migrations and justifications for privileges are stored in version control.

## 26. Differences Between DBMSs

Role and privilege models share the same goals but are not identical across products:

| DBMS | Notable Characteristics |
| --- | --- |
| **PostgreSQL** | Roles with or without `LOGIN`; database/schema/table/column/sequence/function privileges; memberships; default privileges; RLS. |
| **MySQL** | User accounts and roles; global, database, table, column, routine privileges; roles must be assigned and activated per config/session. |
| **SQL Server** | Server-level logins, database users, and database roles; supports `GRANT`, `DENY`, `REVOKE`; distinct ownership and schema permission model. |
| **Oracle Database** | Users, system privileges, object privileges, and roles; system privileges like creating a session differ from per-object privileges. |
| **SQLite** | No built-in role and `GRANT`/`REVOKE` model like server DBMSs; access control typically relies on file permissions, OS processes, and the application layer. |

A PostgreSQL `GRANT` statement will not necessarily run unchanged on MySQL, SQL Server, or Oracle. When implementing, consult the official documentation and version of the target DBMS.

## 27. Self-Check Exercises

### Exercise 1 — Authentication and Authorization

An account connects to the database successfully but cannot read table `app.enrollments`. Is the problem necessarily in authentication?

**Hint:** No. Authentication succeeded; check `CONNECT`, schema `USAGE`, and `SELECT` on the table.

### Exercise 2 — Group Roles

Why create `app_reader NOLOGIN` and grant it to `app_runtime`, instead of granting every privilege directly to every application account?

**Hint:** Group roles centralize privileges by duty, making granting, revoking, and auditing consistent across multiple login roles.

### Exercise 3 — Schema Privileges

A role has `SELECT` on a table but lacks `USAGE` on the schema containing the table. Will accessing `app.enrollments` succeed?

**Hint:** No. Both `USAGE` on the schema and read privilege on the object are required.

### Exercise 4 — Column Privileges

A role has `UPDATE(status)` but no permission to update `student_id`. Can it change an enrollment's status?

**Hint:** Yes, provided it has the other required privileges; column privileges allow updating the listed column without granting access to the remaining columns.

### Exercise 5 — Broad Table Privileges

A role has `SELECT` on the whole table and is later granted `SELECT` on only three columns. Do those three columns become its maximum limit?

**Hint:** No. The broader table privilege still permits reading all columns covered by that grant. Revoke the broad privilege or use a view/different role.

### Exercise 6 — Sequences

An application calls `nextval` directly and is denied despite having `INSERT` on the table. What should be checked?

**Hint:** Check `USAGE` on the corresponding sequence and privileges on the schema containing the sequence. Handling for `identity` and `serial` may differ.

### Exercise 7 — Default Privileges

You ran `GRANT SELECT ON ALL TABLES IN SCHEMA app TO app_reader`, then created a new table. Why does the read role not automatically have privileges on the new table?

**Hint:** `ON ALL TABLES` applies only to objects existing at runtime. Configure `ALTER DEFAULT PRIVILEGES` for the exact table-creating role.

### Exercise 8 — Owner and Runtime

An application only needs to update enrollment statuses. Should `app_runtime` own the table?

**Hint:** No. Grant `UPDATE` on the required column/table; let an owner or migration role manage DDL.

### Exercise 9 — PUBLIC

A role has no direct `SELECT` grant, yet can still read a table. What is one possible reason?

**Hint:** The privilege was granted via `PUBLIC` or role membership. Check effective privileges rather than only direct `GRANT`s.

### Exercise 10 — REVOKE

You revoked `DELETE` from `app_writer`, yet the application can still delete rows. What should be checked?

**Hint:** Check memberships in other roles, `PUBLIC` privileges, other direct grants, and ownership.

### Exercise 11 — RLS

A role has `SELECT` on a table and RLS is enabled, yet it sees only some rows. Why?

**Hint:** The table privilege allows querying; the RLS policy further filters rows. Inspect roles, policies, ownership, and `BYPASSRLS`.

### Exercise 12 — DDL Privileges

A role has `INSERT`, `UPDATE`, and `DELETE` but cannot create new tables. Is this a bug?

**Hint:** No. DML on existing tables differs from `CREATE` on a schema and required database-level privileges.

### Exercise 13 — SECURITY DEFINER

A `SECURITY DEFINER` function is granted `EXECUTE` to all users. What must be reviewed?

**Hint:** Function owner, function privileges, input validation, `search_path`, referenced objects, and whether callers can abuse the function to act outside intended scope.

### Exercise 14 — Privilege Testing

After a migration, which approach is more reliable: reading the `GRANT` statements, or logging in / switching to the runtime role and testing operations?

**Hint:** Combine both, though testing as the runtime role alongside `has_*_privilege` functions verifies effective privileges across memberships and `PUBLIC`.

---

**Takeaway:** Privileges on databases, schemas, tables, columns, sequences, and routines are separate layers. A role needs the right privilege at each layer to perform its work; `CONNECT` does not grant table read access, `USAGE` on a schema does not grant `SELECT`, and DML privileges do not imply ownership or DDL. Separate runtime roles from owner/migration roles, grant privileges by duty, configure default privileges for the exact object-creating role, check `PUBLIC` and memberships, and verify with actual accounts. Least privilege limits the blast radius when an account or application has a bug or is compromised.
