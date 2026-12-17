# Accounts, Roles, and the Principle of Least Privilege

> **Chapter:** Data Security  
> **Module:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, tables, keys, integrity constraints, normalization, SQL, transactions, concurrency, indexing, connections, and data store operations.  
> **Illustrative DBMS:** PostgreSQL. Account models and privilege syntax in other DBMSs may differ.

An application typically has multiple components that need database access: business read/write APIs, reporting services, background workers, migration tools, and administrators. If all of them log in with a single high-privilege account, a bug in the application or a leaked credential can compromise all data and system configurations.

**Login accounts, roles, and privileges** help separate responsibilities. Rather than granting broad privileges to every connection, the system creates roles by duty, grants the exact privileges needed on databases/schemas/tables/functions, and lets application accounts inherit those privileges. This is how the **principle of least privilege** is applied.

This lesson uses PostgreSQL to explain roles and memberships, privileges at each level, object ownership, default privileges for new objects, how to check and revoke privileges, and common configuration mistakes.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish login accounts, group roles, object privileges, and ownership.
2. Explain why PostgreSQL uses roles for both users and privilege groups.
3. Create roles with and without `LOGIN`, grant memberships, and understand privilege inheritance.
4. Distinguish privileges at the database, schema, table, column, sequence, and function levels.
5. Design separate read, write, migration, and owner roles.
6. Grant privileges with `GRANT` and revoke them with `REVOKE` at specific scopes.
7. Configure `ALTER DEFAULT PRIVILEGES` for objects created in the future.
8. Understand why ownership differs from `GRANT`ed privileges and why application accounts should not own tables.
9. Verify privileges using system functions and test with actual connection identities.
10. Recognize high-risk privileges such as `SUPERUSER`, `CREATEROLE`, `CREATEDB`, and `BYPASSRLS`.
11. Apply least privilege to multi-tenant applications, reporting accounts, and migration processes.
12. Plan periodic access reviews, revocation, and auditing.

## 2. Three Concepts: Identity, Role, and Privilege

In PostgreSQL, a **role** is the central object for managing identities and privileges. A role can either log in or act strictly as a group role.

- **Login role:** a role with the `LOGIN` attribute, used to authenticate connections.
- **Group role:** a role typically with `NOLOGIN`, representing a shared set of privileges.
- **Membership:** a relationship allowing one role to become a member of another role.
- **Privilege:** permission to perform an action on an object, such as `SELECT` on a table or `USAGE` on a schema.
- **Ownership:** ownership of a database object; the owner has special administrative control over that object.

```mermaid
flowchart TD
    A["Login role<br/>app_writer_login"] -->|"membership"| B["Group role<br/>app_write"]
    B -->|"inherits read privileges"| C["Group role<br/>app_read"]
    B --> D["INSERT / UPDATE / DELETE"]
    C --> E["SELECT"]
    D --> F["Tables in schema app"]
    E --> F
    G["Owner role<br/>app_owner NOLOGIN"] -->|"owns"| F
```

In this model, `app_writer_login` is the connection identity; `app_write` bundles write privileges; `app_read` bundles read privileges; `app_owner` owns the schema/tables without needing to serve as a runtime connection account.

### 2.1. PostgreSQL Uses the Same Object Type for Users and Groups

PostgreSQL uses the same object type for user roles and group roles. `CREATE USER` is equivalent to `CREATE ROLE ... LOGIN`; `CREATE GROUP` is historical compatibility syntax for a group role.

```sql
CREATE ROLE reporting_login LOGIN;
CREATE ROLE app_read NOLOGIN;
```

The `reporting_login` role can log in; `app_read` only represents a privilege set. Both are roles in the PostgreSQL catalog.

### 2.2. Roles Exist at the Cluster Level

PostgreSQL roles are managed at the cluster level, not created separately inside each individual database. However, access privileges for databases/schemas/tables are granted on specific objects and must be checked within the target database.

A role can connect to multiple databases if granted corresponding privileges. Therefore, creating a role does not automatically restrict that role to a single database.

## 3. LOGIN, NOLOGIN, and Role Attributes

| Attribute | Meaning | Common Usage |
|---|---|---|
| `LOGIN` | Allows the role to log in | Service/user accounts |
| `NOLOGIN` | Cannot log in directly | Group roles, owner roles |
| `INHERIT` | Inherits privileges from member roles via membership | Application roles |
| `NOINHERIT` | Does not automatically inherit member privileges | Roles that must explicitly `SET ROLE` |
| `SUPERUSER` | Bypasses most privilege checks | Special administrative accounts only |
| `CREATEDB` | Allowed to create databases | DBAs/required automation |
| `CREATEROLE` | Can create/manage roles within PostgreSQL limits | Identity administration |
| `REPLICATION` | Special privilege for replication connections | Replication components |
| `BYPASSRLS` | Bypasses row-level security | Controlled special-purpose roles |

Example:

```sql
CREATE ROLE app_read NOLOGIN INHERIT;
CREATE ROLE app_write NOLOGIN INHERIT;
CREATE ROLE app_owner NOLOGIN;

CREATE ROLE app_reader_login LOGIN INHERIT;
CREATE ROLE app_writer_login LOGIN INHERIT;
CREATE ROLE migration_login LOGIN NOINHERIT;
```

Ordinary runtime applications do not need `CREATEDB`, `CREATEROLE`, `REPLICATION`, or `BYPASSRLS`.

### 3.1. Do Not Grant SUPERUSER to Applications

An application account with `SUPERUSER` can bypass most access controls and perform dangerous administrative actions. If credentials leak, the impact can spread across multiple databases and objects.

Do not use `SUPERUSER` as a quick fix for "permission denied" errors. Identify the exact object and action the application truly needs, then grant the proper privilege.

### 3.2. CREATEROLE and CREATEDB Are Not Convenience Privileges Either

An ordinary web service does not need to create roles or databases while handling requests. Granting these privileges widens the blast radius of application bugs and makes auditing harder.

### 3.3. LOGIN Does Not Automatically Grant Table Read Access

A role with `LOGIN` can only be used to authenticate a connection. It does not automatically have table read access. A `NOLOGIN` role can still own tables and grant privileges to other roles.

## 4. Creating Roles and Managing Membership

### 4.1. Creating Group Roles

```sql
CREATE ROLE app_read NOLOGIN INHERIT;
CREATE ROLE app_write NOLOGIN INHERIT;
CREATE ROLE app_owner NOLOGIN;
```

These roles are not used directly to open connections. They bundle privileges by responsibility.

### 4.2. Creating Login Accounts

```sql
CREATE ROLE app_reader_login LOGIN INHERIT;
CREATE ROLE app_writer_login LOGIN INHERIT;
CREATE ROLE migration_login LOGIN NOINHERIT;
```

Do not write real passwords in source code, migration files, Git, or shared examples. Provision/rotate secrets through your organization's security workflow using a secret manager and rotation policy. PostgreSQL can use SCRAM-SHA-256; connection authentication also depends on `pg_hba.conf` and TLS.

### 4.3. Granting Membership

```sql
GRANT app_read TO app_reader_login;
GRANT app_read TO app_write;
GRANT app_write TO app_writer_login;
GRANT app_owner TO migration_login;
```

If `CONNECT` was revoked from `PUBLIC` as shown in Section 6.1, explicitly grant connect to the migration identity because it must connect before it can use `SET ROLE`:

```sql
GRANT CONNECT ON DATABASE shopdb TO migration_login;
```

In this example, `app_write` is a member of `app_read` and was created with `INHERIT`, so read privileges are inherited alongside write privileges. `app_writer_login` inherits `app_write`'s privileges.

`migration_login` was created with `NOINHERIT` so it does not automatically exercise `app_owner` privileges in every statement. When running migrations, it explicitly switches roles:

```sql
SET ROLE app_owner;

-- Run migration with current_user = app_owner.

RESET ROLE;
```

`SET ROLE` requires a membership that permits switching to the target role. Membership option details may differ across PostgreSQL versions; verify permissions and the version in operation.

### 4.4. Checking the Current Identity

```sql
SELECT
    session_user,
    current_user,
    current_role;
```

- `session_user` is typically the role authenticated when the connection started.
- `current_user` is the role currently used for privilege checks.
- After `SET ROLE`, `current_user` changes to the chosen role; `session_user` still reflects the initial connection identity.

## 5. Privileges Granted Across Multiple Object Levels

PostgreSQL has multiple privilege layers. Having a privilege at one layer does not automatically grant privileges at the next layer.

| Object Level | Some Privileges | Effect |
|---|---|---|
| Database | `CONNECT`, `CREATE`, `TEMPORARY` | Connect, create schemas, create temporary tables |
| Schema | `USAGE`, `CREATE` | Look up objects in schema, create objects |
| Table/view | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE` | Read/write rows or empty entire table |
| Column | `SELECT`, `INSERT`, `UPDATE` | Read/write specific columns |
| Sequence | `USAGE`, `SELECT`, `UPDATE` | Use `nextval`/`currval`/`setval` per privilege |
| Function/procedure | `EXECUTE` | Call routine |
| Type/domain | `USAGE` | Use type in certain contexts |

To read table `app.customers`, a role usually needs:

1. Ability to connect to the database.
2. `USAGE` on schema `app`.
3. `SELECT` on table `app.customers`.

Having `CONNECT` while missing schema `USAGE` or table `SELECT` will still cause the query to be denied.

## 6. Database-Level Privileges

Assuming an existing database named `shopdb`:

```sql
GRANT CONNECT ON DATABASE shopdb TO app_read, app_write;
```

`CONNECT` allows a role to open a connection to the database. It does not grant permission to read tables or use schemas.

Common database privileges:

- `CONNECT`: allows connecting.
- `CREATE`: allows creating schemas.
- `TEMPORARY` or `TEMP`: allows creating temporary tables.

Runtime accounts usually only need `CONNECT`. Do not grant `CREATE` at the database level to an application if it does not need to create schemas itself.

### 6.1. Default PUBLIC Privileges

`PUBLIC` is a pseudo-role of which every role is a member. In PostgreSQL, databases typically have `CONNECT` and `TEMPORARY` granted to `PUBLIC` by initial default. Thus, merely running `GRANT CONNECT` for an app role **does not mean other roles are blocked**.

If the system requires a controlled connection allowlist, `PUBLIC` privileges can be revoked:

```sql
REVOKE CONNECT, TEMPORARY ON DATABASE shopdb FROM PUBLIC;

GRANT CONNECT ON DATABASE shopdb
TO app_read, app_write;
```

This is a broad-impact change: existing tools, users, and services may lose the ability to connect or create temporary tables. Apply only after inventorying legitimate roles and planning testing/rollout.

## 7. Schema-Level Privileges

Suppose the application uses schema `app`:

```sql
CREATE SCHEMA app AUTHORIZATION app_owner;

REVOKE ALL ON SCHEMA app FROM PUBLIC;

GRANT USAGE ON SCHEMA app TO app_read, app_write;
```

- `USAGE` allows looking up/resolving objects in the schema if the role also has privileges on the object itself.
- `CREATE` allows creating new objects in the schema.
- `USAGE` does not automatically grant `SELECT` on every table.
- Do not grant `CREATE` on the application schema to ordinary runtime accounts.

### 7.1. The public Schema

In many systems, the `public` schema exists out of the box. Who has permission to create objects in this schema depends on the PostgreSQL version and configured privileges. Unneeded `CREATE` privileges can be checked and revoked:

```sql
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
```

Do not apply blindly on shared databases; first identify which applications or extensions need to create objects in that schema.

### 7.2. Search Path and Untrusted Schemas

`search_path` determines which schemas PostgreSQL searches for unqualified object names. If an untrusted role has `CREATE` in a schema appearing ahead of the application schema, it can create an object with the same name and affect how SQL statements are resolved.

Countermeasures:

- Do not allow runtime roles to create objects in schemas on the application's `search_path`.
- Use a dedicated schema with clear ownership and privileges.
- Consider schema-qualifying critical objects, such as `app.customers`.
- Set a safe `search_path` per role/database where appropriate and test functions/extensions as well.

Example default configuration:

```sql
ALTER ROLE app_reader_login
SET search_path = pg_catalog, app;

ALTER ROLE app_writer_login
SET search_path = pg_catalog, app;
```

The `app` schema must be protected so untrusted roles cannot create spoofed objects inside it. Do not use publicly writable schemas as lookup locations for sensitive routines.

## 8. Table Privileges: SELECT, INSERT, UPDATE, and DELETE

Create an owner-managed table:

```sql
CREATE TABLE app.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    display_name TEXT NOT NULL,
    email TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Read role:

```sql
GRANT SELECT ON app.customers TO app_read;
```

Write role:

```sql
GRANT INSERT, UPDATE, DELETE
ON app.customers
TO app_write;
```

In the Section 4 model, `app_write` inherits `app_read`, so it can both read and write the table. Do not grant `TRUNCATE`, `REFERENCES`, or `TRIGGER` if the application does not need them.

### 8.1. SELECT

Allows reading data in the table/view. If the table contains emails, financial details, or sensitive data, verify whether the reader actually needs all columns.

### 8.2. INSERT

Allows inserting rows. `NOT NULL`, `CHECK`, FK, and `UNIQUE` constraints still apply. Having `INSERT` does not automatically grant read or update access.

### 8.3. UPDATE

Allows modifying data. Can be restricted to specific columns as in Section 10. `UPDATE` statements may also require read privileges on columns appearing in expressions or `WHERE` conditions.

### 8.4. DELETE

Allows deleting rows. This is a sensitive privilege because it can remove business data. Grant only to workflows requiring deletion, backed by retention/audit rules and protective constraints.

### 8.5. TRUNCATE Differs from DELETE

`TRUNCATE` is a separate privilege that can rapidly erase an entire table's contents and has different locking behavior from `DELETE`. An application that only needs to delete individual records usually does not need `TRUNCATE`.

## 9. Privileges for Existing and Future Tables

`GRANT ... ON ALL TABLES IN SCHEMA` affects only objects that already exist at the time of execution. It does not automatically grant privileges to tables created later.

### 9.1. Granting Privileges on Existing Tables

```sql
GRANT SELECT
ON ALL TABLES IN SCHEMA app
TO app_read;

GRANT INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
TO app_write;
```

### 9.2. Granting Needed Sequence Privileges

For tables using sequences (for example, `SERIAL` columns or direct sequence calls by the application), the write role may need `USAGE`:

```sql
GRANT USAGE
ON ALL SEQUENCES IN SCHEMA app
TO app_write;
```

`USAGE` permits calling `nextval` and `currval` per sequence privilege rules. Grant `UPDATE` only if the application genuinely needs to call `setval`. Privilege behavior for identity columns and sequences should be tested against the actual schema/driver.

### 9.3. Default Privileges for New Objects

Use `ALTER DEFAULT PRIVILEGES` so future tables created by `app_owner` receive default read/write privileges:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT ON TABLES TO app_read;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT INSERT, UPDATE, DELETE
ON TABLES TO app_write;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT USAGE ON SEQUENCES TO app_write;
```

These settings apply only to **objects created afterward by the exact role `app_owner`** in the current database. If migrations create tables under a different owner, `app_owner`'s default privileges do not apply.

### 9.4. Default EXECUTE Privilege on Functions

PostgreSQL by default grants `EXECUTE` on new functions/procedures to `PUBLIC`. To lock down this privilege under least privilege, revoke the global default grant for the function-creating role:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
```

To handle existing functions:

```sql
REVOKE EXECUTE
ON ALL FUNCTIONS IN SCHEMA app
FROM PUBLIC;
```

Then `GRANT EXECUTE` to the roles that need to invoke each specific function. Global and schema-scoped default privileges follow additive rules; a schema-only `REVOKE` cannot override an existing global default grant. Configure the exact function-creating role and verify privileges after migration.

## 10. Column-Level Privileges: Reading or Editing Only What Is Necessary

A table may hold both display fields and sensitive fields: `customer_id`, `display_name`, `email`, `tax_identifier`, and `internal_note`.

If a reporting role only needs the ID and display name, you can grant column-level `SELECT`:

```sql
CREATE ROLE app_profile_reader NOLOGIN;

GRANT CONNECT ON DATABASE shopdb TO app_profile_reader;
GRANT USAGE ON SCHEMA app TO app_profile_reader;

GRANT SELECT (customer_id, display_name)
ON app.customers
TO app_profile_reader;
```

This role has no table-level `SELECT`. The following query is allowed:

```sql
SELECT customer_id, display_name
FROM app.customers;
```

A query reading `email` will be denied if the role was not granted that privilege:

```sql
SELECT email
FROM app.customers;
```

### 10.1. Column Privileges Do Not Remove Already-Granted Table Privileges

If a role already holds `GRANT SELECT ON app.customers` at the table level, omitting a column from a column grant does not revoke read access to that column. Table-level and column-level privileges combine additively.

To enforce column-level restrictions, do not grant table-wide `SELECT` to that role; if table-level access was granted directly or via membership, audit and revoke the source grant appropriately.

### 10.2. Column-Level UPDATE

Example allowing a role to edit the display name without editing email:

```sql
CREATE ROLE app_profile_editor NOLOGIN;

GRANT CONNECT ON DATABASE shopdb TO app_profile_editor;
GRANT USAGE ON SCHEMA app TO app_profile_editor;

GRANT SELECT (customer_id)
ON app.customers
TO app_profile_editor;

GRANT UPDATE (display_name)
ON app.customers
TO app_profile_editor;
```

The role still needs privileges on columns referenced in the `UPDATE`/`WHERE` clauses. Test with the actual role to confirm the statements the application needs have sufficient privileges.

## 11. Privileges on Sequences and Functions

### 11.1. Sequences

Sequences are commonly used to generate auto-increment values. Three common privileges:

| Privilege | Capability |
|---|---|
| `USAGE` | Call `nextval` and `currval` |
| `SELECT` | Read sequence state, including `currval`/`last_value` per privilege rules |
| `UPDATE` | Call `nextval` and `setval` per privilege rules |

Grant only what is needed:

```sql
GRANT USAGE ON SEQUENCE app.customers_customer_id_seq
TO app_write;
```

Actual sequence names depend on how the column/sequence was created. Do not guess names; inspect the catalog or schema. Do not grant `UPDATE` if the application only needs to generate IDs.

### 11.2. Functions/Procedures

For a role to call a function, `EXECUTE` is required:

```sql
GRANT EXECUTE
ON FUNCTION app.customer_summary(BIGINT)
TO app_read;
```

Parameter types in the function identifier must match the actual signature. `EXECUTE` does not automatically grant read access to underlying tables when the function runs with invoker rights; if the function uses `SECURITY DEFINER`, carefully inspect the owner's privileges and `search_path`.

### 11.3. SECURITY DEFINER Must Be Protected

A `SECURITY DEFINER` function runs with the privileges of the function owner, so it can expand privileges for the caller. It is useful for exposing a narrow operation, but risky if:

- The function accepts arbitrary identifiers or dynamic SQL.
- `search_path` contains untrusted schemas.
- The owner has overly broad privileges.
- The function performs operations without validating tenant/input.

Use `SECURITY DEFINER` only with clear justification; set a safe `search_path`, schema-qualify objects, and `GRANT EXECUTE` only to the right roles.

## 12. Ownership Differs from GRANT

The role that owns a table has special administrative privileges over the object: it can alter definitions, drop the object, grant privileges to other roles, and manage permissions on that object. These capabilities are not merely an ordinary `GRANT` entry.

Example:

```sql
CREATE ROLE app_owner NOLOGIN;
CREATE SCHEMA app AUTHORIZATION app_owner;
```

If `app_owner` owns schemas/tables, runtime accounts do not need to own objects. The migration role can switch to the owner when needed:

```sql
SET ROLE app_owner;

CREATE TABLE app.audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

RESET ROLE;
```

### 12.1. Why Should app_writer_login Not Own Tables?

If the application account owns tables, a SQL bug or compromised execution could alter/drop schemas, change permissions, or drop objects. Separating the `NOLOGIN` owner and using a dedicated migration role narrows the privilege scope of the runtime process.

### 12.2. REVOKE Does Not Remove Ownership

`REVOKE ALL ON TABLE` does not turn an owner into a role without administrative control over the object. To transfer ownership, use the appropriate `ALTER ... OWNER TO` and check dependencies:

```sql
ALTER TABLE app.customers
OWNER TO app_owner;
```

Changing ownership requires appropriate privileges and can affect default privileges/migrations. Plan before applying on a running system.

## 13. Role Membership and Privilege Inheritance

Privileges can come directly from the login role, from group roles of which it is a member, or from `PUBLIC`.

```sql
GRANT app_read TO app_write;
GRANT app_write TO app_writer_login;
```

With roles having `INHERIT`, `app_writer_login` can use privileges inherited through the membership chain. This is convenient, but it also means a new membership can expand runtime privileges.

### 13.1. Membership Is Not an Object Privilege

`GRANT app_read TO app_writer_login` grants membership into role `app_read`. `GRANT SELECT ON app.customers TO app_read` grants privileges on the table. The two operations serve different roles.

### 13.2. NOINHERIT and SET ROLE

A `NOINHERIT` role does not automatically use privileges from member roles, but can switch roles via `SET ROLE` if membership allows it. This keeps administrative/migration privileges opt-in rather than active in every statement.

### 13.3. Auditing Indirect Privileges

When a role has unexpected privileges, do not check only direct `GRANT`s to the login. Check:

- Direct and nested memberships.
- `INHERIT`/`NOINHERIT` attributes.
- Privileges granted to `PUBLIC`.
- Table, schema, database, and function privileges.
- Object ownership.
- Whether the role has `SUPERUSER` or `BYPASSRLS`.

## 14. Verifying Effective Privileges

Do not just read `GRANT` scripts and assume final privileges are correct. Connect with the corresponding role and verify.

### 14.1. Checking Privileges via System Functions

```sql
SELECT
    has_database_privilege(
        'app_writer_login', 'shopdb', 'CONNECT'
    ) AS can_connect,
    has_schema_privilege(
        'app_writer_login', 'app', 'USAGE'
    ) AS can_use_schema,
    has_table_privilege(
        'app_writer_login', 'app.customers', 'SELECT'
    ) AS can_select,
    has_table_privilege(
        'app_writer_login', 'app.customers', 'UPDATE'
    ) AS can_update,
    has_table_privilege(
        'app_reader_login', 'app.customers', 'DELETE'
    ) AS reader_can_delete;
```

Expected results in the example model:

| Check | Result |
|---|---|
| writer CONNECT | true |
| writer USAGE schema | true |
| writer SELECT | true (inherits `app_read`) |
| writer UPDATE | true |
| reader DELETE | false |

Privilege-checking functions have variants for database/schema/table/column/function. Use the right function and exact object to check.

### 14.2. Checking Identity in a Session

```sql
SELECT
    session_user,
    current_user,
    current_database(),
    current_schema();
```

If using `SET ROLE`, compare `session_user` with `current_user` to see both the connection identity and effective role.

### 14.3. Testing Privileges with SET ROLE

In a lab environment, a superuser or administrative role with appropriate membership can run:

```sql
SET ROLE app_reader_login;

SELECT customer_id, display_name
FROM app.customers
LIMIT 5;

-- Attempt UPDATE to confirm it is denied.
UPDATE app.customers
SET display_name = 'Test'
WHERE customer_id = -1;

RESET ROLE;
```

The `UPDATE` statement must be denied if the reader lacks `UPDATE` privilege. After an error inside a transaction, PostgreSQL may mark the transaction aborted; roll back if needed before reusing the session.

**Testing privileges with an actual role connection** remains essential, as it validates authentication, database `CONNECT`, schema, and object privileges together.

### 14.4. Useful psql Commands

In `psql`, the following are client meta-commands, not standard SQL:

- `\du` — view roles and attributes.
- `\du+` — view additional role details.
- `\dn+` — view schemas and privileges.
- `\dp` — view table/sequence privileges.
- `\l+` — view databases and privilege information.
- `\df+` — view functions and attributes.

You can combine catalog/privilege-function checks with connection tests to confirm configuration.

## 15. Revoking Privileges: REVOKE and Its Limitations

Example revoking write privileges:

```sql
REVOKE INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
FROM app_write;
```

Or removing membership:

```sql
REVOKE app_write
FROM app_writer_login;
```

Revoking public `EXECUTE` privilege on existing functions:

```sql
REVOKE EXECUTE
ON ALL FUNCTIONS IN SCHEMA app
FROM PUBLIC;
```

### 15.1. REVOKE Does Not Necessarily Remove Every Privilege Path

If `app_writer_login` still receives the privilege from another role, from `PUBLIC`, or directly on the table, revoking a single `GRANT` may not remove that privilege.

Privileges can come from multiple sources; audit memberships and effective privileges.

### 15.2. Revoking Default Privileges Differs from Revoking Granted Privileges

`REVOKE` on existing objects does not automatically delete default privileges used for objects created later. Conversely, changing default privileges does not revoke privileges on existing tables. Both scopes must be handled for a complete change.

### 15.3. Revoking Privileges Can Disrupt Running Services

Before revoking in production, identify which roles use the privilege, check queries, roll out in sequence, and prepare a configuration rollback plan. Do not mass-revoke privileges without knowing dependencies.

## 16. Multi-Tenant Security and Row-Level Security

Table `SELECT` privilege permits reading data within the scope of that privilege. In a multi-tenant application, granting table privileges alone does not guarantee that a user in Tenant 10 cannot read rows belonging to Tenant 20.

PostgreSQL supports **Row-Level Security (RLS)** to add row-level policies. Example enabling the feature:

```sql
ALTER TABLE app.customers ENABLE ROW LEVEL SECURITY;
```

Then create policies restricting readable/writable rows according to the session's tenant context. The mechanism passing tenant context must be trustworthy; if an application can arbitrarily set session variables trusted by the policy, RLS cannot protect identity boundaries as intended.

Points to remember:

- RLS supplements row-level controls; it does not replace table `GRANT`s.
- Table owners normally bypass RLS unless `FORCE ROW LEVEL SECURITY` is used.
- Superusers and roles with `BYPASSRLS` bypass RLS.
- Runtime roles should not be owners or have `BYPASSRLS` if policies are meant to apply.
- Test using the exact role and production-like connection path.

RLS is an additional layer of defense; application-layer authorization and the tenant model must still be explicit.

## 17. Application, Migration, and DBA Accounts Should Be Separated

| Role | LOGIN? | Responsibility | Typical Privileges |
|---|---:|---|---|
| `app_owner` | No | Owns schemas/objects | Ownership; not used as runtime login |
| `app_read` | No | Read privilege group | `SELECT` on required tables |
| `app_write` | No | Write privilege group | `INSERT`/`UPDATE`/`DELETE`; inherits read if needed |
| `app_reader_login` | Yes | Reporting service | `app_read` membership |
| `app_writer_login` | Yes | Business API | `app_write` membership |
| `migration_login` | Yes | Schema deployment | Can `SET ROLE app_owner` per workflow |
| DBA role | Per policy | System administration | Necessary admin privileges, audited |

Separation ensures:

- Runtime APIs cannot alter schemas or grant privileges themselves.
- Reporting services cannot accidentally edit/delete data.
- Migrations can create objects under the standard owner.
- Audit logs distinguish read, write, and deployment connections.
- If one secret is leaked, the blast radius is limited to that role.

### 17.1. Avoid Shared Accounts Across Multiple Services

If the API, ETL, and dashboard share a single login, database logs struggle to distinguish traffic sources and revoking privileges affects every service. Create distinct identities for each application/component with different needs.

### 17.2. Secrets and Connections

- Store secrets in a secret manager or secure configuration mechanism.
- Do not commit passwords to repositories or logs.
- Use appropriate authentication and transport encryption.
- Maintain credential rotation and revocation workflows.
- Restrict read permissions on configuration files containing connection strings.
- Do not use superuser in the API's connection string.

## 18. DEFAULT PRIVILEGES and Standard Migration Workflows

A common operational mistake: a DBA grants privileges on all existing tables, then a migration creates a new table and the application immediately hits `permission denied`. The reason is that `GRANT` on existing tables does not automatically apply to new tables.

The workflow should be standardized:

1. Identify the owner role that creates objects.
2. Create schemas with that owner.
3. Configure default privileges while acting as that owner.
4. Create tables, sequences, and functions under the standard owner.
5. Grant specific privileges to runtime roles.
6. Verify privileges on both existing and newly created objects.
7. Run migrations/tests in the pipeline using the migration role, then verify with the runtime login.

Example:

```sql
-- Migration identity permitted to SET ROLE app_owner.
SET ROLE app_owner;

ALTER DEFAULT PRIVILEGES
IN SCHEMA app
GRANT SELECT ON TABLES TO app_read;

ALTER DEFAULT PRIVILEGES
IN SCHEMA app
GRANT INSERT, UPDATE, DELETE
ON TABLES TO app_write;

ALTER DEFAULT PRIVILEGES
IN SCHEMA app
GRANT USAGE ON SEQUENCES TO app_write;

CREATE TABLE app.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount NUMERIC(14,0) NOT NULL
        CHECK (total_amount >= 0)
);

RESET ROLE;
```

If `app_owner` had default privileges configured beforehand, the new table receives the corresponding privileges. If migrations run under another role, configure default privileges for the exact object-creating role or switch roles consistently.

## 19. Periodic Auditing and Privilege Reviews

Access privileges change over time: staff switch teams, services are retired, migrations add new tables, role memberships expand. Periodic reviews are needed rather than one-time setup.

A review cycle should answer:

- Which roles have `LOGIN`?
- Which roles have `SUPERUSER`, `CREATEDB`, `CREATEROLE`, `REPLICATION`, or `BYPASSRLS`?
- Which logins are members of which group roles?
- Are any roles no longer in use?
- Do any tables/schemas/functions grant privileges to `PUBLIC`?
- Do any runtime roles own tables or schemas?
- Can any roles `CREATE` in schemas on `search_path`?
- Are any new tables missing default privileges?
- Are there `UPDATE`/`DELETE`/`TRUNCATE` privileges exceeding business need?
- Is there unnecessary read access to sensitive columns?
- Are service accounts shared across multiple applications?

You can inspect roles and attributes via:

```sql
SELECT
    rolname,
    rolcanlogin,
    rolsuper,
    rolcreatedb,
    rolcreaterole,
    rolinherit,
    rolreplication,
    rolbypassrls
FROM pg_roles
ORDER BY rolname;
```

Memberships can be inspected via the `pg_auth_members` catalog and privilege-checking functions; catalog structures may vary by version. Combine catalog inspection with connection reviews and authentication logs to identify which accounts are genuinely active.

## 20. Common Mistakes

| Mistake | Risk | Fix |
|---|---|---|
| Using superuser for the API | The application can bypass most controls | Use a dedicated login with a narrow-privilege group role |
| Granting `GRANT ALL` for convenience | Privileges exceed need and are hard to audit | Grant each specific privilege individually |
| Granting `CREATE` on runtime schemas | Can create objects causing shadowing via `search_path` | Allow `CREATE` only for migration/owner |
| Letting app login own tables | Runtime can alter schemas/drop objects | `NOLOGIN` owner, migration uses `SET ROLE` |
| Granting only `CONNECT` and forgetting schema/table | Connects successfully, but queries are denied | Check the chain database → schema → object |
| Thinking `NOLOGIN` has no privileges | A `NOLOGIN` role can still own/grant privileges | Distinguish login capability from privileges |
| Thinking `REVOKE` on one role removes all access | Privileges may still be inherited from other roles/`PUBLIC` | Audit all privilege sources |
| `GRANT ON ALL TABLES` and forgetting future tables | New tables fail with `permission denied` | Use `ALTER DEFAULT PRIVILEGES` |
| Configuring default privileges for the wrong owner | Migrations creating tables under another role miss privileges | Configure for the exact creator role |
| Granting table-wide `SELECT` for reporting | Exposes sensitive columns | Use column privileges/views/RLS as appropriate |
| Thinking table `GRANT SELECT` protects tenants | Users can read another tenant's rows | Use RLS and tenant-scoped authorization |
| Letting `PUBLIC` `EXECUTE` all functions | Increases routine call surface | Revoke and grant to needed roles |
| Putting untrusted schemas on `search_path` | Risk of object/function shadowing | Safe `search_path`, disallow arbitrary `CREATE` |
| Sharing one login across all services | Hard to audit and revoke individually | Separate identity per service |
| Putting passwords in SQL/repositories | Credential leakage | Secret manager, SCRAM, and rotation |
| Not testing with the real login | Effective privileges may differ from expectations | Connect with each role and test operations |

## 21. Self-Practice Exercises with Answers

### Exercise 1 — Role and User

In PostgreSQL, how does `CREATE USER analyst` differ from `CREATE ROLE analyst LOGIN`?

**Answer:** `CREATE USER` is shorthand equivalent to creating a role with the `LOGIN` attribute. PostgreSQL uses the same role model for logins and groups.

### Exercise 2 — NOLOGIN

Can role `app_read NOLOGIN` be granted `SELECT` on a table?

**Answer:** Yes. `NOLOGIN` only prevents direct login; the role can still receive privileges and be inherited by other login roles via membership.

### Exercise 3 — Membership

What does `GRANT app_read TO app_reader_login` grant?

**Answer:** It grants membership for the login role into group role `app_read`. Specific `SELECT` privileges must still be `GRANT`ed to `app_read` on the target tables/schemas.

### Exercise 4 — Privilege Chain

To read `app.customers`, besides `SELECT` on the table, what other privileges are needed?

**Answer:** Database `CONNECT` and `USAGE` on schema `app`, if not already granted via `PUBLIC` or another source.

### Exercise 5 — Least Privilege

A service only runs `SELECT`. Should you grant `INSERT`, `UPDATE`, `DELETE`, and `TRUNCATE` to avoid future errors?

**Answer:** No. Grant only `SELECT` on the exact objects that need to be read. New requirements should be reviewed and granted separately.

### Exercise 6 — Owner

Why should a runtime API account not own tables?

**Answer:** The owner has special administrative control and can alter definitions, drop objects, and grant privileges. Separating a `NOLOGIN` owner and a migration role limits damage if runtime has a bug or is compromised.

### Exercise 7 — Default Privileges

Does `GRANT SELECT ON ALL TABLES IN SCHEMA app TO app_read` automatically apply to a table created tomorrow?

**Answer:** No. It applies to tables existing at execution time. `ALTER DEFAULT PRIVILEGES` is needed for the exact table-creating role.

### Exercise 8 — Wrong Creator Role

Default privileges are configured `FOR ROLE app_owner`, but migrations create tables as `migration_login` without `SET ROLE app_owner`. Will new tables receive the default privileges?

**Answer:** Not under `app_owner`'s configuration, because the objects were created by `migration_login`. Create objects under the proper owner or configure default privileges for the role actually creating objects.

### Exercise 9 — Column Privilege

A reporting role is only granted `GRANT SELECT(customer_id, display_name)`. Can it read `email`?

**Answer:** No, unless it has table-level `SELECT` or another grant covering `email`. If the role already inherits table-wide `SELECT`, the column grant does not narrow that access.

### Exercise 10 — Sequence

An application needs to call `nextval` on a sequence. What is the typical minimum privilege needed?

**Answer:** `USAGE` on the sequence. Do not grant `UPDATE` if the application does not need `setval`.

### Exercise 11 — PUBLIC

Does `PUBLIC` refer to a special account that logs in?

**Answer:** No. `PUBLIC` is a pseudo-role of which every role is a member; `GRANT`ing to `PUBLIC` has broad scope reaching every role.

### Exercise 12 — REVOKE

You ran `REVOKE UPDATE` from `app_write`, yet the login can still `UPDATE`. What could be the cause?

**Answer:** The login may still receive `UPDATE` via another role, a direct `GRANT`, `PUBLIC`, or nested memberships. Audit all effective privilege sources.

### Exercise 13 — SUPERUSER

An application reports `permission denied` when running `SELECT` on a table. Should `SUPERUSER` be granted to fix it?

**Answer:** No. Check `CONNECT`, schema `USAGE`, table `SELECT`, membership, and ownership; grant the exact missing privilege.

### Exercise 14 — Search Path

Why should an untrusted role not have `CREATE` in a schema placed ahead of the application schema in `search_path`?

**Answer:** That role can create an object with the same name and affect how unqualified SQL statements resolve, causing shadowing and unexpected routine execution risks.

### Exercise 15 — RLS

A role has `SELECT` on a table and RLS is enabled. Does `SELECT` automatically allow reading all rows?

**Answer:** No. RLS policies further restrict rows; however, owners, superusers, and `BYPASSRLS` can bypass policies per PostgreSQL rules.

### Exercise 16 — Runtime and Migration

Why use separate logins for app runtime and migrations?

**Answer:** Runtime needs narrow business privileges; migrations need privileges to create/alter schemas. Separating identities reduces risk and improves action auditing.

### Exercise 17 — Checking Privileges

Which function checks whether a login has `SELECT` on a specific table?

**Answer:** `has_table_privilege('app_reader_login', 'app.customers', 'SELECT')`.

### Exercise 18 — Secrets

Should a database password be placed inside a migration file shared across all environments?

**Answer:** No. Secrets must be managed outside source code via a secret manager/secure configuration mechanism, with rotation and restricted access.

## 22. Checklist for Implementing Accounts and Least Privilege

1. Does each application/service have its own login identity?
2. Do `NOLOGIN` group roles bundle privileges by duty?
3. Are logins members of only the roles they truly need?
4. Do any roles hold `SUPERUSER`, `CREATEDB`, `CREATEROLE`, `REPLICATION`, or `BYPASSRLS` unnecessarily?
5. Is runtime separated from owner and migration identities?
6. Is database `CONNECT` privilege controlled?
7. Do schema `USAGE`/`CREATE` privileges match actual needs?
8. Does runtime have `CREATE` in any unnecessary schemas?
9. Are `SELECT`/`INSERT`/`UPDATE`/`DELETE` scoped by table/column?
10. Are `TRUNCATE`, `TRIGGER`, `REFERENCES`, or sequence `UPDATE` granted beyond need?
11. Are default privileges for new tables/sequences/functions configured for the exact creator role?
12. Has the default `EXECUTE` privilege for `PUBLIC` been reviewed?
13. Does `search_path` contain any untrusted schemas or schemas where runtime can `CREATE`?
14. Have `PUBLIC` grants and nested memberships been audited?
15. Have tests been run with the real login, not just `SET ROLE` from an admin account?
16. Have RLS/tenant isolation been verified if tables hold multi-tenant data?
17. Are secrets stored and rotated securely?
18. Are audit logs and periodic privilege review schedules in place?
19. Does the `REVOKE` procedure assess impact on running services?
20. Is there a procedure to revoke memberships, credentials, and privileges when a service/user is decommissioned?

## 23. Core Takeaways

**Accounts identify who connects; roles bundle privileges by responsibility; privileges define which actions are permitted on objects; ownership defines who administers objects.** Separating these four concepts builds an auditable and revocable access model.

In PostgreSQL, prioritize:

- `NOLOGIN` group roles for read, write, and ownership duties.
- Separate logins for each application/component.
- Runtime holding only `CONNECT`, `USAGE`, and required table/column/function privileges.
- `NOLOGIN` owner; migrations explicitly using `SET ROLE` when creating or altering schemas.
- `ALTER DEFAULT PRIVILEGES` for the exact role creating new objects.
- Auditing memberships, `PUBLIC`, ownership, `search_path`, and effective privileges.
- Combining with RLS when row/tenant data restriction is required.
- Secret managers, connection authentication, auditing, and periodic reviews.

**Least privilege is not a single `GRANT` statement.** It is the ongoing process of designing roles, granting exact privileges per object layer, testing with real identities, monitoring changes, and revoking privileges no longer needed. In **DATABASE_FUNDAMENTALS**, this is the foundation for protecting data and operating a database management system more safely.
