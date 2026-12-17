# Object Owners and Application Accounts

> **Chapter:** Data Security  
> **Scope:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, table structures, keys, and integrity constraints; learners understand normalization, basic SQL, transactions, concurrency, indexing, and principles for choosing, connecting to, and operating data stores.

## 1. Why Distinguish Object Owners from Application Accounts?

A sales system typically has multiple components accessing the database simultaneously:

- Administrators create databases, schemas, tables, and configure privileges.
- Migration tools alter table structures when releasing new versions.
- API services read products, create orders, and update payment statuses.
- Background workers read job queues and update processing results.
- Reporting tools only need to read specific tables or views.
- Backup accounts perform operations for backup and recovery.

If all components share a single high-privilege account, a SQL bug, application vulnerability, or leaked credential can compromise the entire database. If the API account can create/drop tables, alter privileges, or read all data, the potential damage is far greater than the API's actual requirements.

Security design must answer two separate questions:

1. **Who owns the database objects?** The owner has control over the object such as altering definitions, granting privileges, or dropping the object according to DBMS rules.
2. **Which accounts are permitted to use the objects?** Privileges such as `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `USAGE`, or `EXECUTE` are granted to roles/users as needed.

In PostgreSQL, a role that owns a table typically has strong control over that table. An application account that only needs to read/write data should be granted the necessary privileges, and should not implicitly become a table owner or superuser.

**Core principle:** separate the identity used to own/manage schemas from the identity used to run daily application traffic; grant privileges according to the smallest task required.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish role, user/login, owner, and grantee.
2. Explain how object ownership differs from privileges granted via `GRANT`.
3. Identify privilege levels across database, schema, table, column, sequence, and function.
4. Design a non-login owner role and a least-privilege runtime account.
5. Separate application, migration, reporting, and operational accounts.
6. Use `GRANT`, `REVOKE`, role membership, and `SET ROLE` at a foundational level.
7. Configure default privileges for objects created in the future.
8. Understand the boundaries of `PUBLIC`, superuser, ownership, and row-level security.
9. Avoid overly broad privileges, shared accounts, and insecure password storage.
10. Build workflows for auditing, rotating, and revoking access when staff/services change.

## 2. Concepts: Role, Account, Owner, and Privilege

DBMSs differ in terminology and identity models. PostgreSQL uses **role** as the primary unit for both login-capable identities and privilege groups.

### 2.1. Roles in PostgreSQL

A role can:
- Have the `LOGIN` attribute to connect as an account.
- Lack `LOGIN` and act as a privilege group or owner role.
- Be a member of another role via a membership relationship.
- Receive privileges directly or via membership, depending on configuration and version.
- Serve as the owner of a database, schema, table, sequence, or function.

Example roles used solely as privilege groups:

```sql
CREATE ROLE app_readonly NOLOGIN;
CREATE ROLE app_writer NOLOGIN;
CREATE ROLE app_owner NOLOGIN;
```

These roles are not direct login accounts. They represent groups of responsibilities.

A role can be permitted to log in:

```sql
CREATE ROLE orders_api LOGIN;
CREATE ROLE reporting_api LOGIN;
CREATE ROLE migration_runner LOGIN;
```

In production, creating accounts also requires configuring passwords/secrets or secure authentication mechanisms, connection limits, and appropriate attributes. The example above illustrates only the `LOGIN` attribute, not a complete authentication configuration.

### 2.2. How Do User and Role Differ?

In modern PostgreSQL, "user" is usually a term for a role with the `LOGIN` attribute. The statement:

```sql
CREATE USER orders_api;
```

is essentially equivalent to creating a role with login permission by default under `CREATE USER` syntax.

This differs from some other DBMSs:
- MySQL uses accounts defined by user/host pairs, such as `'app'@'10.%'`.
- SQL Server distinguishes instance-level logins from database users inside a database.
- Oracle ties users and schemas more tightly together in its object model.

Therefore, do not apply PostgreSQL role syntax or assumptions unchanged to every DBMS.

### 2.3. Object Owner

The owner is the role recorded by the DBMS as having control over an object. For example:
- A database has an owner.
- A schema has an owner.
- A table/view has an owner.
- A sequence has an owner.
- A function/procedure has an owner.

In PostgreSQL, an owner holds object control through the ownership mechanism, including the ability to alter definitions, grant privileges, and drop the object. This control is not simply a `GRANT ALL` entry that can be revoked like ordinary privileges.

A role with `SELECT` on a table does not thereby become the table owner. Conversely, an owner has object-administration capabilities far exceeding data read/write access.

### 2.4. Grantee and Privilege

- **Grantee:** the role receiving a privilege.
- **Grantor:** the role granting a privilege.
- **Privilege:** a permitted action, such as `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `REFERENCES`, `TRIGGER`, `USAGE`, `EXECUTE`.

Example:

```sql
GRANT SELECT ON TABLE app.orders TO reporting_api;
```

`reporting_api` is the grantee; `SELECT` is the privilege; `app.orders` is the target object. This role does not become the owner.

## 3. How Does Ownership Differ from GRANT?

This is the most important distinction in this lesson.

### 3.1. Ownership Is More Than Read/Write Access

Suppose `app_owner` owns table `app.orders`:

```sql
ALTER TABLE app.orders
ADD COLUMN source_channel VARCHAR(30);
```

The owner role can alter the table definition and manage privileges on the object according to DBMS rules. An ordinary runtime account granted only `SELECT`, `INSERT`, or `UPDATE` cannot arbitrarily alter the schema.

### 3.2. GRANT Grants Permission to Use an Object

Example:

```sql
GRANT SELECT, INSERT, UPDATE
ON TABLE app.orders
TO orders_api;
```

The application can read, insert, and update data per the granted privileges. It does not automatically gain permission to:
- `ALTER TABLE`.
- `DROP TABLE`.
- Change the owner.
- Grant arbitrary privileges to other roles without an appropriate grant option.
- Create objects in any schema.

### 3.3. REVOKE Does Not Strip Ownership

```sql
REVOKE UPDATE
ON TABLE app.orders
FROM orders_api;
```

After this statement, the `UPDATE` privilege is revoked per the applicable scope and grant chain. However, if `orders_api` is the owner, merely revoking `UPDATE` does not remove the control granted by ownership.

Therefore, to prevent a runtime account from altering schemas, ensure it **does not own objects** and has no membership allowing it to switch to the owner role.

### 3.4. Ownership and Role Switching

PostgreSQL can allow an account to become a member of the owner role. Depending on membership options and version, that role might be able to `SET ROLE` to the owner role.

Consequently, auditing privileges does not stop at `GRANT ... ON TABLE` statements. You must also check:
- Role memberships.
- `SET`/`INHERIT` permissions under the version's model.
- Whether the role has `CREATEROLE`, `SUPERUSER`, `BYPASSRLS`, or other privileged attributes.
- Whether there is an indirect membership path to the owner role.

Do not grant the owner role to a runtime account simply "for convenience when running migrations."

## 4. Basic Object Levels and Privileges in PostgreSQL

PostgreSQL enforces privileges at multiple levels. A privilege at the database level does not automatically substitute for privileges at the schema/table level.

| Object Level | Example Privileges | General Meaning |
|---|---|---|
| Database | `CONNECT`, `CREATE`, `TEMPORARY` | Connect, create schemas/database-level objects within scope, use temporary objects |
| Schema | `USAGE`, `CREATE` | Look up objects in schema; create new objects |
| Table/View | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, ... | Read and modify data |
| Column | `SELECT`, `INSERT`, `UPDATE` | Restrict privileges to specific columns |
| Sequence | `USAGE`, `SELECT`, `UPDATE` | Use or administer sequences by function/operation |
| Function/Procedure | `EXECUTE` | Invoke routine |
| Type/Domain | `USAGE` | Reference data types per DBMS privileges |

### 4.1. Database CONNECT

A role needs the `CONNECT` privilege to connect to a database, unless it holds special privileges bypassing standard checks:

```sql
GRANT CONNECT ON DATABASE sales_db TO orders_api;
```

Having `CONNECT` does not mean the role can read tables. It still needs `USAGE` on the schema and appropriate privileges on tables/sequences/functions.

### 4.2. Schema USAGE and CREATE

Example:

```sql
GRANT USAGE ON SCHEMA app TO orders_api;
```

`USAGE` allows the role to resolve/access objects in the schema if it also holds privileges on those objects. `USAGE` does not permit creating new tables.

Object-creation privilege:

```sql
GRANT CREATE ON SCHEMA app TO migration_runner;
```

`CREATE` permits creating objects in the schema, though the created object normally belongs to the role executing the creation statement (or the current role after `SET ROLE`), not automatically to the schema owner.

Runtime API accounts usually only need `USAGE`, not `CREATE`.

### 4.3. Table Privileges

```sql
GRANT SELECT
ON TABLE app.products
TO reporting_api;

GRANT SELECT, INSERT, UPDATE
ON TABLE app.orders
TO orders_api;
```

Do not grant `DELETE` if the API has no business requirement to delete orders. If the application only transitions order statuses, you can restrict update privileges to a column:

```sql
GRANT UPDATE (status)
ON TABLE app.orders
TO orders_api;
```

Column privileges narrow scope, but do not replace business validation and row-level security.

### 4.4. Sequence Privileges

If an ID column uses `DEFAULT nextval('...')` (a pattern common with `SERIAL` or explicitly created sequences), the inserting account may need privileges on the corresponding sequence:

```sql
GRANT USAGE
ON SEQUENCE app.orders_order_id_seq
TO orders_api;
```

Do not grant `UPDATE` on sequences to runtime if the application only needs to fetch default values. Exact privileges depend on which sequence operations/functions the application uses.

**Specific note on identity columns in PostgreSQL:** when inserting into a `GENERATED ... AS IDENTITY` column, direct privileges on the internal sequence are not checked the same way as an explicit `nextval()` call. Therefore, do not mechanically add sequence privileges for every identity column; verify the exact ID generation mechanism and whether sequences are called directly.

### 4.5. Function Privileges

If the API should only invoke a business function:

```sql
GRANT EXECUTE
ON FUNCTION app.create_order(BIGINT, NUMERIC)
TO orders_api;
```

Parameter signatures must be specified when overloads exist. You can design the application to call only controlled functions/procedures instead of granting broad direct privileges on many tables, provided you understand transaction semantics and routine security.

## 5. Owner Role and Runtime Account Model

A common design separates roles by responsibility.

| Role/Account | LOGIN? | Responsibility |
|---|---:|---|
| `app_owner` | No | Owns application schemas and objects |
| `app_migrator` | Yes | Runs controlled migrations, can `SET ROLE app_owner` |
| `orders_api` | Yes | Reads/writes orders per runtime privileges |
| `reporting_api` | Yes | Read-only access to reporting data/views |
| `backup_operator` | Yes | Performs backups using specialized privileges |
| `db_admin` | Yes | Database/cluster-level administration per operational workflow |

Role names are examples only. Each system should separate privileges according to its real architecture and duties.

### 5.1. Creating a Non-Login Owner Role

```sql
CREATE ROLE app_owner NOLOGIN;
```

This role owns schemas and objects created under that role's context. Because it lacks `LOGIN`, applications cannot use it directly as an ordinary connection account.

### 5.2. Creating Migration and Runtime Accounts

```sql
CREATE ROLE app_migrator LOGIN;
CREATE ROLE orders_api LOGIN;
CREATE ROLE reporting_api LOGIN;
```

In production, authenticate via a secret manager, certificates, or an appropriate identity mechanism; never store plaintext passwords in source code or committed config files.

### 5.3. Granting Intentional Membership

```sql
GRANT app_owner TO app_migrator;
```

This is a membership example allowing the migration runner to switch roles within a controlled workflow. Configure membership options appropriately for your PostgreSQL version and verify whether the role is allowed to `SET ROLE`.

Do not grant this membership to `orders_api` or `reporting_api`.

### 5.4. Creating a Schema Under the Owner Role

A migration can switch to the owner role and then create the schema:

```sql
SET ROLE app_owner;

CREATE SCHEMA app AUTHORIZATION app_owner;

CREATE TABLE app.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL
);

RESET ROLE;
```

In the example, the table is created while `app_owner` is the current role, so the table owner is `app_owner`. The migration account performs this via its granted membership.

If the schema already exists, transferring ownership or altering objects must be done in a separate controlled migration; do not assume `CREATE SCHEMA` will alter an existing schema.

### 5.5. Granting Runtime Privileges

```sql
GRANT CONNECT ON DATABASE sales_db TO orders_api;
GRANT USAGE ON SCHEMA app TO orders_api;

GRANT SELECT, INSERT
ON TABLE app.orders
TO orders_api;

GRANT UPDATE (status)
ON TABLE app.orders
TO orders_api;

GRANT CONNECT ON DATABASE sales_db TO reporting_api;
GRANT USAGE ON SCHEMA app TO reporting_api;
GRANT SELECT ON TABLE app.orders TO reporting_api;
```

Sequence names for identity/serial columns should be determined from the actual schema rather than guessed. In PostgreSQL, you can look up the sequence bound to a column using `pg_get_serial_sequence('app.orders', 'order_id')`.

Table-privilege examples illustrate the principle. Real systems may use views, functions, or row-level security to restrict data by tenant/user.

## 6. Application Accounts Need Least Privilege

**Least privilege** means each account holds only the privileges needed to perform its defined task.

### 6.1. Runtime Accounts Should Not Be Superuser

Do not use superuser accounts for:
- Web APIs.
- Background workers.
- Reporting jobs.
- BI tools.
- Shared mobile/backend accounts.
- Routine scheduled tasks.

A superuser can bypass most standard privilege checks, alter configurations, and broadly affect the cluster. If runtime credentials leak, the entire database or cluster may be compromised.

### 6.2. Do Not Use Owner Accounts as Application Accounts

If `orders_api` is the owner:
- It can alter schemas.
- It can drop objects the application relies on.
- It can grant privileges to other roles under ownership rules.
- It becomes hard to separate runtime and migration responsibilities.
- SQL injection vulnerabilities can have a larger blast radius.

Separating a `NOLOGIN` owner role reduces the chance that the application accidentally or maliciously executes schema-administration operations.

### 6.3. Separate Accounts by Service and Function

The order API, reporting, payment worker, and backup job should not share the same credential.

Example:
- `orders_api`: order operations.
- `payment_worker`: updates payment attempts and payment statuses.
- `reporting_api`: reads only approved views/datasets.
- `backup_operator`: backups using dedicated privileges and protocols.

If one credential leaks, impact is bounded to that account's privileges. Separating identities also enables audit logs to identify which service performed an action.

### 6.4. One Service May Need Multiple Roles by Task

A worker might have:
- A daily runtime role.
- A migration role used only during deployment.
- A read role for diagnostics.
- Emergency operational privileges granted temporarily per procedure.

Not every single operation requires a new user, but you should not use one all-powerful account across every execution path.

## 7. Schema-Level Privileges and Future Objects

A common mistake is granting privileges on current tables while forgetting tables created later.

### 7.1. GRANT ON ALL TABLES Applies Only to Existing Objects

Example:

```sql
GRANT SELECT
ON ALL TABLES IN SCHEMA app
TO reporting_api;
```

This statement grants privileges on existing tables/views in the schema within PostgreSQL's supported scope. It **does not automatically** apply to tables created later.

### 7.2. ALTER DEFAULT PRIVILEGES

To grant default privileges for future objects created by `app_owner`:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT ON TABLES TO reporting_api;
```

For future tables created by `app_owner` in schema `app`, `reporting_api` will receive `SELECT` per this default privilege setting.

Key points:
- Default privileges are tied to **the role creating the object**.
- Must be configured for the exact role executing `CREATE`.
- Specify the schema explicitly if you want to scope it.
- The configuration affects only objects created in the future, not existing tables.
- A role's default privileges do not automatically merge across memberships as many beginners assume.

If the migration runner executes `CREATE TABLE` without `SET ROLE app_owner`, the object may belong to `app_migrator`; default privileges configured for `app_owner` will not apply as expected.

### 7.3. Default Privileges for Sequences

If runtime needs to use sequences on new tables:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT USAGE ON SEQUENCES TO orders_api;
```

Grant only if the application truly needs that sequence privilege. With identity columns, internal sequence usage should still be verified based on how the column is defined and runtime privileges.

### 7.4. Default Privileges Do Not Replace Schema Checks

A role with `SELECT` on a table but without `USAGE` on the schema may still be unable to access the table by schema-qualified name. Check each layer:
1. Database connect privilege?
2. Schema `USAGE`?
3. Table/column privileges?
4. Sequence/function privileges if the statement needs them?
5. Any RLS or other policy restricting rows?

## 8. PUBLIC and Default Privileges

In PostgreSQL, `PUBLIC` is a pseudo-role representing all roles. Granting a privilege to `PUBLIC` means all roles receive that privilege under PostgreSQL's privilege mechanism.

Example:

```sql
GRANT CONNECT ON DATABASE sales_db TO PUBLIC;
```

This grants `CONNECT` to every role via `PUBLIC`. Because privileges accumulate from multiple sources, revoking `CONNECT` directly from one role does not remove the privilege that role still receives through `PUBLIC`. To restrict connections, evaluate existing privileges, revoke `CONNECT` from `PUBLIC`, and intentionally re-grant it to allowed roles. Do not grant broadly just so "every service works."

### 8.1. Checking PUBLIC Privileges

You can revoke a specific privilege:

```sql
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
```

This is a common hardening example. Before applying in an existing environment, check the PostgreSQL version, privileges currently used by extensions/migrations, and dependent applications.

Do not run sweeping `REVOKE ALL` commands across an entire database without checking privileges and dependencies. It can break legitimate tools.

### 8.2. PUBLIC Is Not a Specific User

You cannot log in under the name `PUBLIC`. It represents a set of privileges applied to all roles. When checking effective privileges, account for direct privileges, memberships, and `PUBLIC` privileges.

### 8.3. Default Privileges Are Not PUBLIC Privileges

Default privileges for new objects and `PUBLIC` privileges are two different concepts. An object-creating role can have its own default privileges; meanwhile, the DBMS also has certain built-in defaults depending on object type and version. Check the catalog and DBMS documentation rather than assuming all objects are private by default.

## 9. Role Membership and SET ROLE

Membership allows a role to receive privileges from another role or switch to it according to configuration.

### 9.1. Membership to Bundle Privileges

Example:

```sql
CREATE ROLE order_reader NOLOGIN;
GRANT USAGE ON SCHEMA app TO order_reader;
GRANT SELECT ON TABLE app.orders TO order_reader;

GRANT order_reader TO reporting_api;
```

`reporting_api` can receive read privileges via membership. Bundling privileges helps manage multiple accounts by functional group.

### 9.2. SET ROLE

If `app_migrator` is permitted to switch to `app_owner`:

```sql
SET ROLE app_owner;

CREATE TABLE app.migration_example (
    id BIGINT PRIMARY KEY
);

RESET ROLE;
```

Objects created while the current role is `app_owner` will belong to the owner role according to object-creation context.

`SET ROLE` is not a way for runtime to escalate privileges arbitrarily. Role-switching privileges must be intentionally granted and controlled. Do not grant `app_owner` membership to an API account simply to avoid permission errors.

### 9.3. INHERIT and SET Across PostgreSQL Versions

How membership privileges are inherited and how `SET ROLE` works have changed across PostgreSQL versions. Newer versions support membership options such as `INHERIT`, `SET`, and `ADMIN` at the membership-grant level; older versions had a different role-attribute model.

When deploying:
- Read documentation for the exact version.
- Do not rely on default assumptions from a different version.
- Verify `pg_has_role`, `SET ROLE`, and actual privileges.
- Restrict `ADMIN OPTION` because it allows granting membership onward.

## 10. Column Privileges and Views to Restrict Data

Not every application needs to read every column.

### 10.1. Column-Level Grants

For example, a customer table has email, name, and internal notes:

```sql
GRANT SELECT (customer_id, customer_name)
ON TABLE app.customers
TO reporting_api;
```

The role can read the two granted columns, and does not automatically gain read access to `email` or `internal_note` unless granted elsewhere.

Column privileges are useful for restricting sensitive data, but check:
- Whether a table-level `SELECT` grant already covers the columns.
- Whether views/functions could leak data through another path.
- Whether joins and filters allow inferring sensitive information.
- Whether the application genuinely needs the column.

### 10.2. Views as a Data Interface Layer

Example creating a view that exposes only reporting data:

```sql
CREATE VIEW app.customer_summary AS
SELECT
    customer_id,
    customer_name,
    region_code
FROM app.customers;
```

Then:

```sql
GRANT SELECT
ON app.customer_summary
TO reporting_api;
```

You can grant privileges only on the view and withhold direct privileges on the underlying table, depending on the DBMS's view security and owner context semantics. In PostgreSQL, views typically check privileges on underlying tables using the view owner's rights (barring `security_invoker` options and related mechanisms). Design carefully so the view does not become a bypass leaking data.

### 10.3. Views Do Not Replace Row-Level Security

Views restrict columns or shape data. If each tenant/user should see only rows within their scope, you may need row-level security (RLS), views with safe predicates, or appropriate query logic.

## 11. Owner, Superuser, and Privileges That Bypass Normal Controls

PostgreSQL has several special identities/privileges:

- **Superuser:** bypasses most privilege checks and can administer the entire cluster.
- **Object owner:** controls owned objects; holds object-management privileges per DBMS mechanics.
- **Role with `BYPASSRLS`:** can bypass row-level security per PostgreSQL rules.
- **Role with `CREATEROLE`/`CREATEDB`:** holds role/database administrative privileges in respective scope.

Do not grant these attributes to ordinary runtime accounts.

### 11.1. Ownership and RLS

RLS is a policy-based row filtering mechanism. In PostgreSQL, table owners are normally exempt from RLS checks unless `FORCE ROW LEVEL SECURITY` is enabled; superusers and roles with `BYPASSRLS` also have exceptions.

This means: if the application connects using the owner role, RLS policies may not filter rows the way you expect. Separating owner and runtime roles reduces this risk, though you must still verify policies, session identity, and actual privileges.

### 11.2. RLS Does Not Replace Table Privileges

To access a table, a role still needs privileges like `SELECT`/`INSERT`/`UPDATE`/`DELETE`. RLS adds conditions on which rows can be operated on; it does not grant table access by itself.

### 11.3. Do Not Use Superuser to Fix Permission Errors

When an application encounters `permission denied`, check:
- Database `CONNECT`.
- Schema `USAGE`.
- Table/column privileges.
- Sequence `USAGE`.
- Function `EXECUTE`.
- Role membership.
- Owner.
- RLS policies.
- `search_path`.

Elevating the application to superuser hides privilege design errors and expands the blast radius.

## 12. SECURITY DEFINER Functions and search_path Risks

PostgreSQL supports functions running with the creator/owner's privileges rather than the caller's privileges via `SECURITY DEFINER`. This is a powerful mechanism that must be designed securely.

### 12.1. Example Business Function

Suppose the application is only allowed to call a function to submit a request:

```sql
CREATE FUNCTION app.request_refund(p_order_id BIGINT)
RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, app
AS $$
BEGIN
    UPDATE app.orders
    SET refund_requested = TRUE
    WHERE order_id = p_order_id;
END;
$$;
```

Then grant:

```sql
REVOKE ALL ON FUNCTION app.request_refund(BIGINT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.request_refund(BIGINT) TO orders_api;
```

This only illustrates function privileges; a real function must verify that the caller is authorized to request a refund for that order, validate state, and record an audit entry. If a function holds broad owner privileges without validating inputs/authorization, it can become a privilege-escalation path.

### 12.2. Why Does search_path Matter?

If a `SECURITY DEFINER` function references an unqualified object, an attacker could exploit a same-named object in a schema the caller can create in or place earlier in `search_path`.

Countermeasures:
- Set a safe, fixed `search_path` on the function.
- Schema-qualify critical tables, functions, and objects.
- Revoke `CREATE` on schemas callers should not control.
- Do not let untrusted roles create objects in schemas searched earlier.
- Validate all dynamic SQL and input parameters.
- Grant `EXECUTE` only to required roles.

### 12.3. SECURITY DEFINER Is Not the Default Solution

Use it only when a controlled operation must execute with owner privileges. Most applications can use normal table/view/function privileges. Every `SECURITY DEFINER` function must be reviewed as a security boundary.

## 13. Application Accounts and Credential Management

A database account is a technical identity; a password/token/certificate is the credential proving that identity.

### 13.1. Do Not Embed Credentials in Source Code

Avoid:
- Hardcoding passwords in committed `.env` files.
- Writing passwords in SQL migrations.
- Putting credentials into logs or error messages.
- Using the same password across dev, staging, and production.
- Sharing a DBA account across an entire team.

Instead, use:
- A secret manager or vault.
- Environment variables injected by the deployment platform.
- Certificates or workload identity where supported by infrastructure.
- Tested rotation workflows.
- Secret read permissions scoped by service identity.

### 13.2. Rotating Passwords/Credentials

When rotating credentials:
1. Create/store the new secret in the secret manager.
2. Update service configuration.
3. Verify connections with the new credential.
4. Shift traffic/workers to the updated version.
5. Revoke the old credential after confirming no clients still use it.
6. Monitor authentication errors and connection pools.
7. Record an audit trail.

Changing the password directly while connection pools or multiple instances have not updated can cause widespread service connection failures.

### 13.3. Decommissioned Accounts

When a service is retired:
- Disable `LOGIN` or revoke credentials.
- Confirm no jobs/workers still use it.
- Revoke unneeded role memberships and grants.
- Handle object ownership if the old account owns objects.
- Retain audit logs per policy.
- Drop the role only after resolving dependencies.

Do not drop a schema owner role simply because an old migration account was retired; transfer ownership through an explicit migration procedure.

## 14. Auditing: Knowing Which Account Did What

Separating accounts makes audit logs meaningful. If every service shares one user, it is difficult to tell which component performed an action.

Track:
- Login role name.
- Involved database/schema/object.
- Timestamp and connection source.
- Statement/action type per logging policy.
- Success/failure outcome.
- `GRANT`/`REVOKE`/`ALTER OWNER` changes.
- Migration tasks.
- Unusual connections or special privilege usage.

Do not write passwords, tokens, personal data, or sensitive payloads into logs. Auditing must balance investigative capability, storage cost, and privacy protection.

### 14.1. Checking Owners and ACLs in PostgreSQL

Useful `psql` commands:

```sql
\du
```

Lists roles and attributes.

```sql
\dn+
```

Views schemas and privileges.

```sql
\dp app.*
```

Views privileges on tables/views/sequences in the schema.

You can check the database owner:

```sql
SELECT
    datname,
    pg_get_userbyid(datdba) AS owner
FROM pg_database
WHERE datname = 'sales_db';
```

Check table owners:

```sql
SELECT
    schemaname,
    tablename,
    tableowner
FROM pg_tables
WHERE schemaname = 'app'
ORDER BY tablename;
```

Specific catalogs and views may vary by version/privileges. These queries are a starting point for inspection, not a replacement for a full audit of effective privileges across memberships, `PUBLIC`, and other mechanisms.

## 15. Transferring Ownership Safely

During application handoff or role standardization, you may need to transfer object ownership from an old role to a new owner role.

Example:

```sql
ALTER TABLE app.orders OWNER TO app_owner;
```

To change owner, the executing role must meet PostgreSQL's privilege requirements: typically requiring current ownership capability, `SET ROLE` ability to the new owner, and the new owner holding `CREATE` privilege on the containing schema (along with related requirements).

### 15.1. Transferring Ownership Is Not GRANT

`GRANT SELECT` only grants read access. `ALTER TABLE ... OWNER TO ...` changes the owning role. The two operations have different goals.

### 15.2. Transferring Ownership by Object Group

An ownership migration may need to handle:
- Tables.
- Views/materialized views.
- Sequences.
- Functions/procedures.
- Types.
- Schemas.
- Database.
- Large objects or extension objects if present.

Do not transfer only table ownership while forgetting default sequences, functions, or dependent views. Inventory and check dependencies before and after.

### 15.3. REASSIGN OWNED and DROP OWNED

PostgreSQL provides administrative commands such as `REASSIGN OWNED` and `DROP OWNED`, but their blast radius is broader than a single table. Use them only after understanding the exact role, current database, and affected objects. Do not run `DROP OWNED` as a quick "permission cleanup" in production without review.

## 16. Conceptual Differences Between DBMSs

Each product organizes accounts, schemas, and ownership differently.

| DBMS | Identity | Ownership/Permission Overview |
|---|---|---|
| PostgreSQL | Roles with/without `LOGIN`; membership | Roles own databases/schemas/objects; `GRANT`/`REVOKE` on objects |
| MySQL | Accounts by user and host | Privileges granted at global/database/table/column/routine; database/schema often synonymous in usage |
| SQL Server | Server logins and database users | Schemas have owners; object permissions granted to database principals/roles |
| Oracle | Users and roles | Users own schema objects; object/system privileges and roles granted per Oracle model |

You cannot translate PostgreSQL's `NOLOGIN owner role` pattern verbatim to every DBMS without reviewing equivalent mechanisms. The security goal remains similar: separate administrative identities from runtime and apply least privilege.

## 17. Complete Example: Authorizing a Sales Application

This section brings together a simple design pattern for PostgreSQL. Run it in a test database using an administrative role with privileges to create roles/schemas/objects. Role and table names are illustrative; adapt them to your real system.

### 17.1. Create Roles

```sql
CREATE ROLE sales_owner NOLOGIN;
CREATE ROLE sales_migrator LOGIN;
CREATE ROLE sales_api LOGIN;
CREATE ROLE sales_reporter LOGIN;
```

### 17.2. Allow the Migration Runner to Switch to Owner

```sql
GRANT sales_owner TO sales_migrator;
```

In production, verify membership options and `SET ROLE` policy for your PostgreSQL version.

### 17.3. Create Schema and Tables Under Owner

```sql
SET ROLE sales_owner;

CREATE SCHEMA sales AUTHORIZATION sales_owner;

CREATE TABLE sales.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE sales.order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES sales.orders(order_id),
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

RESET ROLE;
```

### 17.4. Grant Privileges for the Runtime API

```sql
GRANT CONNECT ON DATABASE sales_db TO sales_api;
GRANT USAGE ON SCHEMA sales TO sales_api;

GRANT SELECT, INSERT
ON TABLE sales.orders, sales.order_items
TO sales_api;

GRANT UPDATE (status)
ON TABLE sales.orders
TO sales_api;
```

The example uses identity columns, so it does not grant direct privileges on internal sequences merely for inserting. If the schema uses `SERIAL` or `DEFAULT nextval(...)` and the application needs to invoke sequences, identify the exact sequence and grant `USAGE` as needed; actual names may differ by naming convention.

### 17.5. Grant Read Access for Reporting

```sql
GRANT CONNECT ON DATABASE sales_db TO sales_reporter;
GRANT USAGE ON SCHEMA sales TO sales_reporter;
GRANT SELECT ON sales.orders, sales.order_items TO sales_reporter;
```

Do not grant `INSERT`/`UPDATE`/`DELETE` to the reporter if it only needs to read.

### 17.6. Verify from Each Account

Connect as `sales_api`:
- Can `SELECT`/`INSERT` on granted tables.
- Can `UPDATE` the `status` column.
- Cannot `ALTER`/`DROP` tables.
- Cannot create tables in the schema without `CREATE`.
- Cannot access other tables without grants.

Connect as `sales_reporter`:
- Can `SELECT` granted tables.
- Cannot `INSERT`/`UPDATE`/`DELETE`.
- Cannot create schemas/objects.

Connect as `sales_migrator`:
- Can run migrations per granted workflow.
- Can `SET ROLE sales_owner` when membership allows.
- Should not be used for API traffic.

Results must be verified via actual connections with each role; reading `GRANT` statements is insufficient to prove effective privileges because memberships, `PUBLIC`, ownership, and RLS also apply.

## 18. Pre-Release Privilege Review Checklist

### 18.1. Ownership

- [ ] Database owner is an appropriate administrative role.
- [ ] Application schemas and tables belong to a non-login owner role.
- [ ] Runtime accounts do not own tables/schemas/databases.
- [ ] Runtime accounts hold no membership in the owner role or privileged roles.
- [ ] Ownership of sequences/functions/views has also been verified.

### 18.2. Runtime Privileges

- [ ] Each service has its own identity or clearly bounded privilege group.
- [ ] `CONNECT` granted only for needed databases.
- [ ] `USAGE` granted only on schemas requiring access.
- [ ] Only needed `SELECT`/`INSERT`/`UPDATE`/`DELETE` privileges granted.
- [ ] Column privileges considered when sensitive fields must be restricted.
- [ ] `USAGE` on sequences granted only if needed.
- [ ] `EXECUTE` granted only on needed functions.
- [ ] `CREATE` on schemas not granted to runtime unless required.
- [ ] `SUPERUSER`, `CREATEDB`, `CREATEROLE`, or `BYPASSRLS` not granted to runtime.

### 18.3. Default Privileges and Membership

- [ ] Default privileges configured for the exact role actually creating objects.
- [ ] Existing-object privileges distinguished from future-object privileges.
- [ ] Memberships have clear scope and purpose.
- [ ] `SET ROLE`/`INHERIT` tested for the target version.
- [ ] `ADMIN OPTION` not granted broadly unless needed.

### 18.4. Credentials and Auditing

- [ ] Secrets are not present in source code/logs.
- [ ] Each service has its own credential and rotation workflow.
- [ ] Old accounts are disabled/revoked when decommissioned.
- [ ] Auditing covers privilege and ownership changes.
- [ ] Actual privileges tested from each account type.
- [ ] Incident response procedure exists for compromised credentials.

## 19. Common Mistakes

**"Having `GRANT SELECT` makes you the owner."** No. `SELECT` only grants read access; the owner holds much broader control over the object.

**"`REVOKE ALL` removes every privilege from a role."** Not necessarily. Ownership, superuser, memberships, `PUBLIC`, and other grant paths can still permit actions.

**"The API account must be the owner to run SQL."** No. Runtime only needs required data privileges; migrations/administration can use separate roles.

**"A `NOLOGIN` owner role needs no protection."** Memberships still need protection. If runtime can `SET ROLE` to the owner, `NOLOGIN` alone no longer separates privileges.

**"`GRANT ON ALL TABLES IN SCHEMA` applies to future tables."** No. It applies to existing objects; `ALTER DEFAULT PRIVILEGES` is needed for objects created later.

**"The owner's default privileges automatically apply when the migrator creates a table."** Not if the current role creating the object is the migrator. Configure for the exact creator role or `SET ROLE` to the owner during migration.

**"`USAGE` on a schema allows creating tables."** No. `CREATE` is a separate privilege.

**"`CONNECT` to the database lets you read all tables."** No. Schema and object privileges plus other controls are required.

**"Foreign keys or primary keys automatically grant access."** No. Constraints and privileges are two separate mechanisms.

**"One shared account is easier to manage, so it is safer."** No. It makes auditing, rotation, and limiting damage when credentials leak harder.

**"Views always protect underlying data."** Not if the view/function design or owner context is improper; inspect security semantics and alternate access paths.

**"RLS replaces `GRANT`."** No. RLS filters rows after table privileges permit the operation; the role still needs table privileges.

**"`SECURITY DEFINER` is just a fix for `permission denied`."** No. It executes with owner privileges and can create a privilege-escalation path if `search_path`/inputs/authorization are unsafe.

**"Changing owner is just changing a display name."** No. Ownership changes object control and can affect migrations, default privileges, and administrative workflows.

**"If testing with a DBA account succeeds, runtime will succeed."** No. DBAs have elevated privileges; always test with the exact runtime account.

## 20. Practice Exercises

Based on the PostgreSQL model in this lesson, determine the required privileges before viewing the answers.

### Exercise 1. Distinguishing Owner and Grantee

Role `reporting_api` is granted `SELECT` on table `app.orders`. Does it become the owner?

*Answer:* No. It is only a grantee receiving `SELECT`. The owner remains the role recorded by the DBMS as the table's owner.

### Exercise 2. Separating the Owner Role

Why is `app_owner` commonly created as `NOLOGIN`?

*Answer:* So the object-owning role is not used directly as a daily connection account. The migration runner can be granted membership and `SET ROLE` per procedure; runtime should not have this escalation path.

### Exercise 3. Connect Privilege

`orders_api` has `SELECT` on a table but lacks `CONNECT` on the database. Can it connect using its `SELECT` privilege?

*Answer:* No. `CONNECT` is a database-level privilege; `SELECT` does not replace it.

### Exercise 4. Schema Privileges

A role has database `CONNECT` and table `SELECT`, but lacks schema `USAGE`. Why might `SELECT * FROM app.orders` be denied?

*Answer:* PostgreSQL requires `USAGE` on the schema to resolve/access objects inside the schema, in addition to privileges on the table.

### Exercise 5. USAGE and CREATE

An API account only needs to read/write existing tables. Should `CREATE` on the schema be granted?

*Answer:** Usually no. Grant `USAGE` and required table privileges; reserve `CREATE` for migration/owner roles if needed.

### Exercise 6. Column Privileges

An API should only update order status, not edit the total amount. Illustrate the appropriate `UPDATE` privilege.

*Answer:*

```sql
GRANT UPDATE (status)
ON app.orders
TO orders_api;
```

Ensure there is no table-level `UPDATE` or other membership broadening privileges further.

### Exercise 7. Sequences

An API inserts into a table with an identity/default sequence and hits `permission denied` on the sequence. Which privilege should be checked?

*Answer:* Check `USAGE` on the corresponding sequence, alongside `INSERT` on the table and schema privileges. Grant only the needed sequence privilege.

### Exercise 8. Default Privileges

You ran `GRANT SELECT ON ALL TABLES IN SCHEMA app` for the reporter. Will a table created tomorrow automatically receive `SELECT`?

*Answer:* No. `ALTER DEFAULT PRIVILEGES` is required for the role that actually creates tables in that schema.

### Exercise 9. Object-Creating Role

Default privileges were configured `FOR ROLE app_owner`, but the migration runner creates a table without `SET ROLE`. Why might default privileges not apply?

*Answer:* Default privileges are bound to the object-creating role. If the current role creating the table is the migration runner, `app_owner`'s configuration does not automatically apply as expected.

### Exercise 10. PUBLIC

What does `GRANT SELECT ON app.customers TO PUBLIC` mean?

*Answer:* Every role receiving privileges under the `PUBLIC` mechanism can `SELECT` that table, unless blocked by other controls. This is a broad grant that requires careful consideration.

### Exercise 11. Membership

`orders_api` is granted membership into `app_owner`. Why is this a risk even though `app_owner` is `NOLOGIN`?

*Answer:* Runtime may be able to inherit or `SET ROLE` to the owner depending on membership options/version. `NOLOGIN` does not prevent another role from switching to that role if permitted.

### Exercise 12. RLS

A table has RLS enabled, but the application connects using the owner role. Why might policies not filter rows as expected in PostgreSQL?

*Answer:* Table owners are normally exempt from RLS unless `FORCE ROW LEVEL SECURITY` is set; superuser/`BYPASSRLS` also have exceptions. Runtime should use a non-owner role and test policies.

### Exercise 13. SECURITY DEFINER

A `SECURITY DEFINER` function references an unqualified table and uses a `search_path` containing a schema where untrusted users can create objects. What is the risk?

*Answer:* An object or function with the same name in `search_path` could shadow it and execute under owner privileges. Pin a safe `search_path`, schema-qualify references, and restrict `CREATE`.

### Exercise 14. Shared Accounts

An API, worker, and reporting service share one database user. State three drawbacks.

*Answer:* Hard to identify which service performed an action; privileges must be broad enough for all needs; rotating/revoking one service breaks the others; hard to contain damage if credentials leak.

### Exercise 15. Transferring Ownership

A table currently belongs to `old_migrator`; it needs to be transferred to `app_owner`. Is `GRANT SELECT` enough?

*Answer:* No. `GRANT SELECT` only grants read access. An `ALTER TABLE OWNER TO` procedure or appropriate ownership-transfer tool is needed, along with handling dependencies and related objects.

### Exercise 16. Runtime Migrations

An API application needs to run an `ALTER TABLE` statement at startup to add a missing column itself. What is wrong with this design?

*Answer:* Runtime must hold broad schema/DDL privileges, increasing risk. Separate migrations from the runtime process; the deployment runner holds schema-change privileges, while the API holds only data privileges.

### Exercise 17. Views

Reporting only needs customer names and regions, not emails. How can a view be used?

*Answer:* Create a view selecting only `customer_id`, `customer_name`, `region_code` and grant `SELECT` on the view to reporting. Check view/base-table privileges per DBMS semantics, and do not grant direct table access unless needed.

### Exercise 18. Reviewing Effective Privileges

Why is reading only the `GRANT` statements in migrations insufficient to prove runtime has only the needed privileges?

*Answer:* You must account for ownership, superuser, role memberships, `PUBLIC`, default privileges, column grants, schema/database privileges, RLS, and function/view security contexts. Test using the actual runtime account.

## 21. Key Takeaways

- A **role** is the identity/privilege unit in PostgreSQL; roles with `LOGIN` act as accounts, while `NOLOGIN` roles are typically used as privilege groups or owners.
- **Owner differs from grantee**: the owner controls the object; `GRANT` assigns specific privileges like `SELECT`/`INSERT`/`UPDATE`/`DELETE`/`EXECUTE`.
- Privileges are checked across multiple layers: **database `CONNECT` → schema `USAGE` → object/column/sequence/function privileges**, alongside memberships and other security mechanisms.
- **Separate owner and runtime**: use a `NOLOGIN` owner role to own schemas/objects; the migration runner has controlled schema-change rights; the API receives only needed data privileges.
- **Least privilege** limits blast radius: do not use superuser/owner for daily application traffic, and do not grant `CREATE`/`DELETE`/`UPDATE` unnecessarily.
- `GRANT ON ALL TABLES` affects existing objects; **`ALTER DEFAULT PRIVILEGES`** configures privileges for future objects created by a specified role.
- **Role membership** can create inheritance or `SET ROLE` paths; inspect both indirect privileges and membership options.
- **`PUBLIC`** represents all roles; granting privileges to `PUBLIC` has broad reach.
- **RLS does not replace table privileges**; owner/superuser/`BYPASSRLS` have exceptions that must be clearly understood.
- **`SECURITY DEFINER`** must pin `search_path`, schema-qualify objects, validate inputs, and grant `EXECUTE` only as needed.
- Application accounts should be separated by service, credentials securely managed/rotated, and critical actions audited.
- **Testing with the exact runtime account** is required to verify actual privileges; DBA accounts can mask authorization mistakes.

Good ownership and application-account design separates schema administration from business operations, bounds each service's privileges, and improves auditability. Start from the question "what does this service truly need to do?", then grant the exact privileges on the exact objects at the right time, and verify with the identity that will run in production.
