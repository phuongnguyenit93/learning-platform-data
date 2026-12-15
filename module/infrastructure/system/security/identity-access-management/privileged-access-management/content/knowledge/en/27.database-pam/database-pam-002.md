# Schema owner

## Lesson objectives

In the Database PAM chapter of the Privileged Access Management (PAM) module, a **schema owner** is the principal that owns a schema according to the database management system's model. This is a special privilege because it can affect the structure, authorization, and operability of a data region.

Do not equate "the application uses this schema" with "the application must own the schema." An application may only need to read or write certain tables, whereas ownership serves lifecycle administration and change deployment.

This lesson uses PostgreSQL as the technical example. Other database management systems have different schema, user, and ownership models; do not copy PostgreSQL semantics onto another product simply because both use the word schema.

After this lesson, you can:

- Distinguish schema owner, object owner, usage privilege, and object creation privilege.
- Identify the security impacts of ownership.
- Separate the owner role from the runtime identity and migration identity.
- Integrate owner privileges with JIT, vault, session control, and change approval.
- Inventory ownership, membership, and effective privileges.
- Manage ownership transfers, revocation, and evidence retention.

The statements below are intended for a controlled test environment. They illustrate privilege design, not a complete production migration, and are not executed automatically in this lesson.

## 1. What is a schema owner?

In PostgreSQL, a schema organizes named objects within a database. A schema can contain tables, views, sequences, functions, and other object types; each object has its own ownership. Nor is a schema a hard isolation boundary like a separate database. [PostgreSQL: Schemas](https://www.postgresql.org/docs/current/ddl-schemas.html)

Example:

```text
Database: appdb
  |
  +-- Schema: billing
        Owner: billing_owner
        |
        +-- Table: invoice
        |     Owner: billing_owner
        |
        +-- Table: imported_invoice
        |     Owner: integration_owner
        |
        +-- Function: calculate_fee(...)
              Owner: fee_function_owner
```

In this example, billing_owner owns the billing schema, but does not thereby become the owner of imported_invoice or calculate_fee.

Two separate questions must be answered:

1. Who owns the schema namespace?
2. Who owns each object located inside that namespace?

A report showing only the schema owner may miss roles that still own important tables or functions.

### Ownership is not a login name

An owner can be a role that cannot log in directly. Permitted principals can exercise that role's privileges through appropriate membership and activation mechanisms.

PostgreSQL supports NOLOGIN roles; such a role can still hold privileges and own objects, but cannot be used as the initial login identity. [PostgreSQL: CREATE ROLE](https://www.postgresql.org/docs/current/sql-createrole.html)

Therefore, it is unnecessary to create a "schema owner" password and distribute that password to multiple people. Ownership can be kept on a stable role while tightly controlling which identities are allowed to exercise its privileges.

## 2. How does ownership differ from usage privileges?

The following layers must be distinguished:

| Concept | Meaning in the PostgreSQL model |
|---|---|
| Schema owner | Owns the schema itself |
| USAGE on schema | Allows looking up and using objects subject to other required privileges |
| CREATE on schema | Allows creating objects inside the schema |
| Table or function owner | Owns that specific object |
| SELECT, INSERT, UPDATE, and corresponding privileges | Permits a specific type of operation on an object |
| Membership in an owner role | May provide a path to use owner privileges depending on configuration |

USAGE and CREATE are privileges on the schema; they do not replace privileges on individual tables or functions. GRANT syntax also distinguishes granting object privileges from granting role membership. [PostgreSQL: GRANT](https://www.postgresql.org/docs/current/sql-grant.html)

### Do not infer data privileges from the owner name

A schema owner does not automatically have SELECT privilege on every table owned by others within the schema. Conversely, a runtime role may have SELECT on a table without owning the schema.

This is an important distinction between structural administration and data access.

However, lacking read privilege on every table does not mean schema owner is a low-risk privilege. It can still severely impact integrity and availability.

### Do not turn an owner into a "read-only" role with ordinary REVOKE

In PostgreSQL, the right to modify or drop an object is tied to ownership. The owner can also re-grant ordinary privileges on objects they own. Therefore, revoking a data privilege from the owner itself does not create a boundary equivalent to removing ownership. [PostgreSQL: Privileges](https://www.postgresql.org/docs/current/ddl-priv.html)

If the requirement is for a principal to only read data, grant the appropriate read privilege. Do not grant owner and hope a few REVOKE statements will turn it into a read-only account.

## 3. Why is schema owner within PAM scope?

### 3.1. Impact on availability and dependencies

PostgreSQL allows a schema owner to drop the schema along with the objects inside it under the corresponding mechanism, even when the owner does not own some of those objects. CASCADE can also affect dependent objects outside the schema. [PostgreSQL: DROP SCHEMA](https://www.postgresql.org/docs/current/sql-dropschema.html)

This highlights a key distinction:

```text
Not owning a table
    does not mean
Unable to make that table unavailable through the schema lifecycle
```

Therefore, owner management must examine dependency scope as well, not just the list of tables the role can read.

### 3.2. Object creation privilege can affect execution paths

If a schema is used in search_path, the privilege to create objects in that schema can affect how unqualified names are resolved. Therefore, examine who is permitted to CREATE in schemas trusted by privileged code. [PostgreSQL: Schema Search Path](https://www.postgresql.org/docs/current/ddl-schemas.html#DDL-SCHEMAS-PATH)

In PAM design, object creation privilege should not be treated as a harmless developer convenience. It must be evaluated alongside functions, views, migrations, and applications using the schema.

### 3.3. An owner can be a point of privilege concentration

If the same role owns the schema, all tables, and many high-privilege functions, being able to assume that role carries a large blast radius.

That does not mean every system must assign a separate owner per table. It means the choice of ownership grouping granularity must be based on tasks and trust boundaries.

A shared owner role for all applications in the same database can turn a small migration task into a privilege affecting multiple business domains.

## 4. Three-tier identity design

A generally clear model separates:

```text
Owner role
  - Owns the schema and objects within the assigned scope
  - Does not log in directly
  - Not used as a runtime identity

Migration identity
  - Authenticates separately
  - Allowed to use owner privileges only in authorized deployment flows
  - Tied to job, change, and evidence

Runtime identity
  - Authenticates for the application
  - Holds only necessary data privileges
  - Has no path to assume owner
```

### Owner role

This role serves as a stable owning principal across the system lifecycle, rather than a personal account that easily disappears when staff change.

The organization must define who bears business accountability and who administers owner usage privileges. A role name is not by itself an accountable owner; a specific person or group must be assigned in the governance catalog.

### Migration identity

The migration identity is used to execute approved changes. It should not be the runtime credential embedded in every instance of the application.

Privilege to assume owner can be opened per job or change window. Where operations can be constrained via a runner or runbook, JEA can be applied to reduce execution scope.

### Runtime identity

Runtime only needs the operations serving its functionality. If an application only reads one view, do not grant full DML on all tables merely because they share a schema.

An SQL injection vulnerability or compromised runtime credential will have far worse consequences if runtime holds owner privileges. Separating identities does not eliminate application vulnerabilities, but it limits what that credential can do.

### Membership is a privilege path

NOLOGIN does not render an owner role harmless if multiple principals can inherit or SET ROLE into it.

Manage direct membership, membership through intermediate roles, and privileges to re-grant membership. A record showing an owner role has no password does not prove owner privileges are controlled.

## 5. PostgreSQL example in a test database

The example uses names starting with lab_. Execute only in a learning database using a principal with appropriate privileges.

Connection authentication is not configured with passwords embedded in scripts. In real practice, use mechanisms permitted by the environment and manage secrets separately.

### 5.1. Create separated roles

```sql
CREATE ROLE lab_billing_owner
    NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;

CREATE ROLE lab_billing_runtime
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;

CREATE ROLE lab_billing_migrator
    LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;

CREATE SCHEMA lab_billing AUTHORIZATION lab_billing_owner;

REVOKE ALL ON SCHEMA lab_billing FROM PUBLIC;

GRANT USAGE ON SCHEMA lab_billing TO lab_billing_runtime;
```

This assumes a clean lab database with new roles. The script does not check for name collisions, manage credentials, or cover connection, network, or privilege configuration from other roles.

Runtime is not granted membership in lab_billing_owner.

### 5.2. Allow migrator to explicitly activate owner

The following example uses PostgreSQL membership options supporting INHERIT, SET, and ADMIN. Verify against the deployed version:

```sql
GRANT lab_billing_owner TO lab_billing_migrator
    WITH INHERIT FALSE, SET TRUE, ADMIN FALSE;
```

The design intent is that migrator does not automatically inherit owner privileges through this membership during normal operations, can deliberately SET ROLE when authorized, and cannot use ADMIN on this membership to grant it further.

This remains a persistent membership after the GRANT statement. It does not have a JIT expiration merely because migrator uses SET ROLE. In production, a controller or privilege-granting workflow must manage when membership is created, terminated, and verified according to the design.

PostgreSQL distinguishes privilege inheritance from SET ROLE capability; membership usage privileges depend on the options and relevant membership paths. [PostgreSQL: SET ROLE](https://www.postgresql.org/docs/current/sql-set-role.html)

### 5.3. Create objects under the right owner

In a lab connection genuinely authenticated as lab_billing_migrator and granted the required privileges:

```sql
SELECT session_user, current_user;

SET ROLE lab_billing_owner;

SELECT session_user, current_user;

CREATE TABLE lab_billing.invoice (
    invoice_id integer PRIMARY KEY,
    tenant_code text NOT NULL,
    amount numeric(12, 2) NOT NULL
);

GRANT SELECT, INSERT, UPDATE
    ON TABLE lab_billing.invoice
    TO lab_billing_runtime;

RESET ROLE;
```

Note that the original session identity and the execution identity can differ after SET ROLE. Also verify the actual owner of the table, rather than assuming that because the schema has the desired owner, the table automatically does.

Do not use the same high-privilege administrative connection to conclude that runtime cannot SET ROLE. An administrative principal may still be able to switch roles beyond the privileges real runtime possesses. Denial tests must use the exact identity being verified.

### 5.4. Design privileges for future objects

A migration that creates additional tables needs to create them under the intended owner with appropriate ACLs. Default privileges can be configured for the object-creating role:

```sql
SET ROLE lab_billing_owner;

ALTER DEFAULT PRIVILEGES
    FOR ROLE lab_billing_owner
    IN SCHEMA lab_billing
    GRANT SELECT, INSERT, UPDATE ON TABLES TO lab_billing_runtime;

RESET ROLE;
```

Default privileges apply to objects created in the future; they do not modify ACLs of existing objects. They are tied to the role creating the object; they do not apply automatically simply because the schema belongs to that role. [PostgreSQL: ALTER DEFAULT PRIVILEGES](https://www.postgresql.org/docs/current/sql-alterdefaultprivileges.html)

The example addresses only one set of table privileges. Sequences, functions, views, and other object types must be evaluated according to actual need. Do not automatically add every privilege simply to make a permission denied message go away.

## 6. Inventorying schema and object owners

A schema owner check can use the catalog:

```sql
SELECT
    n.nspname AS schema_name,
    pg_catalog.pg_get_userbyid(n.nspowner) AS schema_owner
FROM pg_catalog.pg_namespace AS n
WHERE n.nspname = 'lab_billing';
```

pg_namespace stores schema identifiers, owners, and schema ACLs. [PostgreSQL: pg_namespace](https://www.postgresql.org/docs/current/catalog-pg-namespace.html)

Next, inspect relational objects inside:

```sql
SELECT
    n.nspname AS schema_name,
    c.relname AS object_name,
    c.relkind AS object_kind,
    pg_catalog.pg_get_userbyid(c.relowner) AS object_owner
FROM pg_catalog.pg_class AS c
JOIN pg_catalog.pg_namespace AS n
    ON n.oid = c.relnamespace
WHERE n.nspname = 'lab_billing'
  AND c.relkind IN ('r', 'p', 'v', 'm', 'S', 'f')
ORDER BY c.relkind, c.relname;
```

pg_class contains many relation types and their owners. The query above selects a few types for illustration; it is not a catalog of all database objects. [PostgreSQL: pg_class](https://www.postgresql.org/docs/current/catalog-pg-class.html)

For a complete inventory, add types appropriate to the system, such as routines and types, along with ACLs, default privileges, and memberships.

### Distinguish ownership from effective privileges

Specific privileges can be checked:

```sql
SELECT
    has_schema_privilege(
        'lab_billing_runtime', 'lab_billing', 'USAGE'
    ) AS can_use_schema,
    has_schema_privilege(
        'lab_billing_runtime', 'lab_billing', 'CREATE'
    ) AS can_create_in_schema,
    has_table_privilege(
        'lab_billing_runtime', 'lab_billing.invoice', 'SELECT'
    ) AS can_select_invoice,
    has_table_privilege(
        'lab_billing_runtime', 'lab_billing.invoice', 'TRUNCATE'
    ) AS can_truncate_invoice;
```

Privilege inquiry functions help check specific actions, but a true SELECT result does not prove runtime has no ownership path or other privileges. [PostgreSQL: System Information Functions](https://www.postgresql.org/docs/current/functions-info.html)

The PAM catalog should store expected owner, observed owner, owner usage paths, and the accountable person for handling detected configuration drift.

## 7. PAM workflow for schema owner usage

Owner privileges should not be granted for a generic reason like "need to fix the database." A request must be tied to a defined task:

```text
Request:
  requesting person or workload
  cluster / instance / database
  target schema and owner role
  approved migration or runbook
  artifact or revision to execute
  start time and deadline
  data impact and dependencies
  approver
  method to terminate privilege and verify
```

A ticket does not by itself create a technical restriction. If the runner can execute arbitrary SQL as owner, it still has owner execution scope even if the ticket only says "add one column."

### Proposed workflow

1. Create a change plan specifying the exact database and schema.
2. Check required privileges, dependencies, and recoverability.
3. Authorized approver approves the exact revision of the plan.
4. PAM opens the execution path for the dedicated identity of the job or operator.
5. Runner verifies the instance, database, schema, and current role.
6. Execute the approved artifact.
7. Reconcile results, ownership, and ACLs.
8. Block new usage, revoke temporary privileges, and handle sessions.
9. Store evidence and any incomplete exceptions.

If a script is modified after approval, the corresponding approval conditions must be re-applied. Do not compare only file names; the same migration filename can contain different contents.

### JIT and JEA solve two different problems

JIT limits when owner can be used. JEA limits the tasks and operational interface.

A person may only be allowed to trigger a specific defined artifact rather than receiving an open SQL shell. However, the runner, parameters, and artifact source must be protected. If the user can swap the artifact or inject SQL via parameters, the interface restriction may lose its meaning.

Do not hand an owner credential to a terminal just to run a task that the system could execute more safely via a dedicated job identity.

## 8. Vault, credentials, and owner identity

### An owner role does not necessarily have a secret

With a NOLOGIN owner, secrets usually belong to the login identity or an authentication integration, not to the owner role itself.

Manage separately:

- Credentials for opening the database connection.
- Membership or mechanism used to switch to owner.
- Permissions controlling runners and jobs.
- Permissions to modify PAM configuration and secret storage.

Changing the migrator's password does not automatically change schema ownership. Transferring ownership also does not automatically revoke a compromised credential's ability to access other places.

### When long-lived credentials exist

If an integration requires long-lived credentials, define the owner, storage location, retrieval permissions, rotation, and compromise response procedure. Do not record credentials in migration repositories, deployment logs, or tickets.

Do not reuse the same migration credential across multiple applications and environments if doing so removes the ability to limit scope and enforce accountability.

### Short-lived credentials can still carry overly broad privileges

Short duration reduces only part of the usage window. A credential that lives for a few minutes yet has a path to the owner of all schemas can still make persistent changes.

The design must restrict the database, owner role, and task, while reviewing paths that could grant additional privileges during that window.

## 9. Protecting privileged functions and search_path

Schemas often contain executable code in the form of functions or procedures. Therefore, an owner inventory should not list only tables.

In PostgreSQL, SECURITY DEFINER runs a function with the privileges of the function owner. Documentation advises caution with search_path and EXECUTE privileges, especially avoiding schemas where untrusted principals can write. [PostgreSQL: CREATE FUNCTION](https://www.postgresql.org/docs/current/sql-createfunction.html#SQL-CREATEFUNCTION-SECURITY)

### Design questions

- Who is the owner of the function?
- Who is allowed to alter the function definition?
- Who has EXECUTE?
- Does the function use qualified names or depend on any search_path?
- Is there dynamic SQL or input affecting object names?
- Can it access secrets, data, or other systems?
- Does changing the owner alter the execution scope?

Do not grant runtime ownership of a function just so it can call the function. Call privilege and logic-modification privilege are two distinct capabilities.

### When using a function as a JEA interface

A function can provide a narrow operation instead of handing out owner directly. For this model to be meaningful, it needs:

1. Restricted functionality and inputs.
2. Business scope verification.
3. Protection of the function's definition and owner.
4. Management of EXECUTE privileges.
5. Appropriate object name resolution.
6. Prevention of inputs becoming arbitrary SQL.
7. Evidence logging without exposing sensitive data.

A function taking a "SQL to run" parameter and executing it under owner privileges is not a narrow administrative interface.

### Do not rely on default settings without checking

An old database, a restored database, and a new database can have different ACL histories. Check actual privileges on shared schemas, routines, and default privileges.

Do not treat the fact that a statement runs successfully as proof that search_path and object creation privileges are safe.

## 10. Schema owner, table owner, and RLS

RLS, Row-Level Security, restricts row access according to table policies. In PostgreSQL, table owners normally do not undergo RLS in the same way as ordinary runtime; FORCE ROW LEVEL SECURITY changes part of this behavior, while superuser and BYPASSRLS have separate mechanisms. [PostgreSQL: Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)

Points to distinguish:

```text
Schema owner
    differs from
Table owner
    differs from
Runtime role with data privileges subject to row policies
```

If the same billing_owner owns both the schema and the tables, activating that role brings both sets of capabilities. Do not describe a migration session as a runtime session subject to all data restrictions merely because the normal application uses RLS.

### RLS does not replace owner control

A principal with table-administration capability must be evaluated as a privileged actor. Do not rely on an existing row policy to prove it cannot affect data or protective configuration.

Conversely, do not conclude that a separate schema owner automatically bypasses RLS on every table owned by others. Check the exact table owner, role attributes, memberships, and effective privileges.

### Lesson for multi-tenant systems

If an application uses a shared schema and RLS to isolate tenants, runtime should not use the owner of those tables for migration convenience.

If an organization uses per-tenant schemas, paths across schemas must be controlled. Tenant names in schema names do not by themselves restrict the privileges of an owner role granted across multiple regions.

Both approaches require verified privilege boundaries rather than relying on naming conventions.

## 11. Ownership transfer and personnel changes

### Do not let personal accounts hold unintended long-term ownership

A developer creating a table under their own account can become the actual owner of the table. When that person changes teams, removing access in another system does not automatically fix ownership in the database.

A stable owner role model reduces personnel dependency, but you must verify that migrations actually create objects under the right role.

### Transferring schema owner does not mean transferring all object owners

ALTER SCHEMA has an operation to change the owner of the schema itself. Conditions and execution privileges are defined separately. [PostgreSQL: ALTER SCHEMA](https://www.postgresql.org/docs/current/sql-alterschema.html)

An ownership transfer plan needs a separate map:

```text
Schema billing:
  old owner --> new owner

Table billing.invoice:
  old owner --> selected owner

Function billing.calculate_fee(...):
  old owner --> selected owner

Default privileges:
  future object creation configuration reviewed separately

Membership:
  old and new owner usage paths reviewed separately
```

Do not infer from a single schema-owner change command that all tables, routines, default privileges, and membership paths have been transferred as intended.

### Proposed transfer procedure

1. Capture ownership and ACL inventory before the change.
2. Identify objects to transfer and objects legitimately having different owners.
3. Check privileged functions, RLS, and application dependencies.
4. Prepare target roles and required administrative paths.
5. Execute approved changes.
6. Read back ownership of the schema and relevant object types.
7. Test runtime, migration, and denial cases.
8. Handle old owner, memberships, and credentials per defined scope.
9. Record before-and-after differences.

Avoid a broad ownership-reassignment command simply because an old role name appears in one schema. That role might legitimately own objects in another region. Determine the exact scope first.

### Restore and clone

After restore or clone, roles, owner mappings, and ACLs must be reconciled against the target environment. A copy meant for testing should not retain production privilege paths simply because the recovery tool created the objects.

Do not merely check "the application starts up." Check who owns objects and who can exercise privileges after recovery.

## 12. Terminating privileges and handling sessions

In a JIT workflow, separate:

- Stopping permission to create new connections or activations.
- Revoking temporary membership or grants.
- Handling still-live sessions.
- Reconciling committed changes.
- Investigating new privilege paths created during the owner window.

Do not assume changing a PAM record or a membership has ended all running activities. Session behavior, current role, and privilege checks must be verified against the engine version, connection mechanism, and pool in use.

### Connection pool is part of the privilege boundary

If migration and runtime share a pool or identity, session state can become difficult to control.

The design should define:

- Which pool is used for migration.
- Whether connections are reused for other tasks.
- How roles and session state are reset.
- How a connection failing mid-way is handled.
- How a session is attributed to a job or person.
- Who can terminate sessions and the impact on transactions.

Do not simply call RESET ROLE and assume all sensitive state has been cleared. Design the entire connection lifecycle according to driver and pool capabilities.

### Expiration does not automatically undo changes

A migration may have committed before privileges expired. Revoking owner does not revert data or structure to the previous state.

If a transaction or task is still running at the deadline, a defined policy is needed to stop, wait, or handle exceptions. Terminating a session can affect locks, rollbacks, and availability; it should not be a blind operation just to close a ticket.

The goal is to properly end the ability to use the privilege while safely managing existing work.

## 13. Audit evidence for schema owner

An evidence chain must link:

```text
Person or workload
    --> change request
    --> approved artifact
    --> connecting credential or identity
    --> owner activation
    --> executed statement / task
    --> result and post-change ownership
    --> privilege termination and verification
```

### Information to include

| Category | Typical content |
|---|---|
| Target | Instance, database, schema, and environment |
| Principal | Original identity, login identity, and execution role |
| Authority | Request ID, approval reference, artifact revision |
| Session | Session reference and required connection details |
| Operation | Change type, object, timestamp, and result |
| Post-state | Owner, ACLs, and relevant discrepancies |
| Closure | What was revoked, which sessions were handled, what awaits verification |

Not every audit system provides all fields above. Correlation across runner, PAM, and database must be designed according to actual capabilities.

Client-supplied application name or SQL comments can aid search, but are not independent identity evidence if the client can freely alter them.

### Keep logs useful without creating a sensitive data store

SQL can contain literals, tokens, or personal data. Do not log all parameters and results into monitoring systems by default.

Choose appropriate granularity, protect read access, apply retention limits, and link via necessary identifiers. For migrations, immutable artifacts plus execution metadata are usually more useful than spilling credentials or full data into logs.

### Signals requiring reconciliation

- Runtime unexpectedly becomes owner of a schema or table.
- A personal account appears as owner after a migration.
- An owner role has LOGIN enabled unexpectedly.
- A new membership to owner appears.
- A privileged function changes owner or definition.
- ACLs or default privileges expand abnormally.
- Migration succeeds but new objects belong to the wrong role.
- Owner operations occur that cannot be linked to an approved request.

Each signal needs an accountable owner and verification workflow. Do not automatically delete every privilege differing from baseline before confirming exceptions and ownership of the change.

## 14. Real-world scenario: migration creates table under wrong owner

### Context

An application uses a narrow runtime role. The deployment team has a migrator permitted to use billing_owner during a change window.

A script creates a new table but forgets to activate owner. Migrator happened to have CREATE on the schema from an old grant, so CREATE TABLE still succeeded.

### Consequences

The table may be created under migrator instead of the intended owner. Default privileges of billing_owner do not necessarily apply to objects created by another role. The application may encounter permission errors, while the migration account retains ownership beyond the intended job lifecycle.

If the team applies a quick fix by granting owner to runtime, an operational incident turns into privilege escalation.

### Properly scoped remediation

1. Identify the actual principal and role that created the table.
2. Compare owner and ACLs against the plan.
3. Check dependencies and impacts before transferring owner.
4. Fix ownership and data privileges via an authorized change.
5. Narrow migrator's excess CREATE grant if no longer needed.
6. Fix the runner to verify role before execution.
7. Verify future objects are created under the right owner.

A pre-run check might be:

```sql
SELECT
    current_database() AS database_name,
    session_user AS authenticated_role,
    current_user AS execution_role,
    current_user = 'lab_billing_owner' AS expected_owner_context;
```

The SELECT statement only returns data. The runner must actually read the result and halt on mismatch, while also verifying the right instance and database. Do not treat printing expected_owner_context=false to a log as having enforced the control.

## 15. Lab exercise: verifying owner boundaries

Use a separate database, dummy data, and fresh lab roles. The steps below do not require dropping schemas with real data or testing destructive statements on production.

### Step 1: Build the desired matrix

| Subject | Use schema | Required DML | Create / alter structure | Use owner | Delegate owner |
|---|---|---|---|---|---|
| Runtime | Yes | Per functionality | No | No | No |
| Unactivated migrator | Per design | Not by default | Not by default | Only when opened per workflow | No |
| Activated migration session | Per plan | Per change need | Within approved scope | Yes within window | Not by default |
| Auditor | Only as needed | Not by default | No | No | No |

The matrix is a design requirement. It must be mapped to actual ACLs, memberships, runners, and platform controls.

### Step 2: Apply the role and schema example

Apply the SQL section in a lab environment once authentication and appropriate administrative privileges are in place.

Save before-and-after inventories. Specifically check ownership of the invoice table and verify runtime holds no membership in owner.

Do not verify runtime using a superuser session and merely switching the role label in a UI. Use an actual connection or test mechanism reflecting the real principal.

### Step 3: Test scenarios

| Scenario | Expected result |
|---|---|
| Runtime performs granted DML | Permitted per ACLs and other policies |
| Runtime attempts to create table in schema | Denied if no other privilege path exists |
| Runtime attempts SET ROLE to owner | Denied |
| Runtime attempts to grant owner membership to others | Denied |
| Unactivated migrator creates table | Must not rely on a leftover CREATE grant |
| Migrator activates right owner then creates object | Actual owner matches plan |
| Object created under wrong role | Control or reconciliation detects it |
| New table created after setting default privileges | ACL matches configuration of table-creating role |
| Modify default privileges then inspect old table | Do not infer old tables had ACLs updated |
| A table in schema has a different owner | Inventory shows clearly, not conflated with schema owner |
| A function has special execution privilege | Owner, EXECUTE, and modification path reviewed separately |
| Runtime uses RLS | Verified via actual runtime, not via owner |
| Migration window ends | New privileges and live sessions handled per design |
| Pool returns connection to another task | No owner state leakage |
| Restore to new environment | Ownership, membership, and ACLs reconciled |
| Evidence inspection | Links identity, artifact, privilege, and result without exposing credentials |

For denial tests, an unexpected success must be investigated across all privilege paths: direct, membership, PUBLIC, and special attributes. Do not search only for a single GRANT line in scripts.

### Step 4: Finalize documentation

Documentation should include:

- Diagram of owner, migrator, and runtime.
- Schema inventory along with owners of relevant object types.
- Matrix of desired and observed privileges.
- JIT issuance and session termination method.
- One wrong-owner scenario detected and remediated.
- Unverified limitations in the real environment.

Passwords, tokens, or business data need not be placed in documentation to prove privilege control.

## 16. Common mistakes

**Giving runtime schema ownership to avoid permission errors.** Identify the missing data privilege and grant the exact privilege needed; do not use ownership as a generic troubleshooting tool.

**Assuming schema owner owns every table inside.** Inventory must separate schema owner and object owner.

**Assuming inability to read tables means owner is harmless.** Schema administrative privileges can still affect availability and dependencies.

**Creating a NOLOGIN owner and ignoring membership.** All inheritance paths, SET ROLE, and re-grant privileges still need management.

**Forgetting to activate owner during migration.** The runner must verify the execution role and check ownership after changes.

**Treating default privileges as a way to fix past ACLs.** Existing objects must be reviewed separately.

**Changing schema owner and concluding transfer is complete.** Handle object owners, privileged routines, default privileges, and role usage paths.

**Revoking in PAM without reconciling database and sessions.** Check privilege enforcement mechanisms, pools, and existing state.

**Logging all SQL and data.** Evidence must provide sufficient linkage without becoming a copy of sensitive data.

**Using a shared owner system-wide without assessing blast radius.** Ownership grouping granularity must match application boundaries and operational accountability.

Schema owner is an administrative authority, not a default prerequisite for applications to access data. A clear PAM design keeps ownership on a managed principal, opens usage paths only for necessary work, and verifies both objects and sessions after changes. Separating owner, migrator, and runtime keeps privileges purpose-bound and easier to reconcile throughout the database lifecycle.
