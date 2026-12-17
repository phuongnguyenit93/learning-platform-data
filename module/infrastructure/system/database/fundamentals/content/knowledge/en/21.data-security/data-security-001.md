# Identity Authentication and Access Authorization

An order management application has multiple types of users: customers viewing their own orders, support staff looking up assigned orders, warehouse staff updating delivery statuses, and administrators managing configurations. If every connection to the database uses a single account with full privileges, a bug in the application or a leaked credential can compromise the entire dataset.

To protect data, the system needs to answer two different questions:

- **Who is connecting?** This is the **authentication** problem: verifying the identity of a user, application, or service.
- **What is that identity allowed to do?** This is the **authorization** problem: determining which resources may be read, inserted, updated, deleted, or administered.

Successful authentication does not mean the user is allowed to access every table. Authorization must be tied to the authenticated identity, roles, data scope, and business rules. This lesson belongs to the **Data Security** chapter of the **DATABASE_FUNDAMENTALS** module, connecting the database management system, data models, SQL, keys, and integrity constraints with access control and secure operations.

The hands-on statements focus on **PostgreSQL**. The concepts and principles apply to other DBMSs, though syntax, authentication mechanisms, privileges, and role handling must be checked against the documentation of the product in use.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **authentication** from **authorization**, and user authentication from service authentication.
2. Identify principal, account, role, group role, credential, privilege, and policy.
3. Explain the **least privilege** principle, separation of duties, and the access-right lifecycle.
4. Describe common authentication methods: passwords, SCRAM, digital certificates, Kerberos/LDAP, and authentication via an identity management platform.
5. Use group roles and `GRANT`/`REVOKE` to assign privileges by responsibility in PostgreSQL.
6. Distinguish database connection privileges, schema usage privileges, table/column/sequence privileges, and object ownership.
7. Configure default privileges for new objects and understand the limitations of `ALTER DEFAULT PRIVILEGES`.
8. Explain Row-Level Security (RLS) and the risks of passing tenant context.
9. Recognize risks such as shared accounts, overly broad privileges, SQL injection, exposed secrets, and unrevoked accounts.
10. Design workflows for testing, logging, and reviewing access privileges.

## 2. How Do Authentication and Authorization Differ?

### 2.1. Authentication: Proving Identity

**Authentication (AuthN)** is the process of verifying whether a principal truly owns the identity it claims.

A principal can be:

- An individual user: an employee, customer, or administrator.
- An application account: the backend of a sales service.
- A service account: a queue-processing worker, backup job, or reporting job.
- A host or workload: a workload in a cloud environment or container cluster.

A credential is the proof used for authentication, such as a password, private key, digital certificate, token, or Kerberos ticket. Credentials must be protected and have their own lifecycle.

For example: a user connects to PostgreSQL using the `report_reader` account; the server checks the configured authentication method and verifies the credential. If successful, the connection is bound to the corresponding role.

### 2.2. Authorization: Determining Permitted Actions

**Authorization (AuthZ)** decides which actions an authenticated principal is allowed to perform on which resources.

For example:

- `report_reader` is allowed to read reporting tables.
- `order_writer` is allowed to insert and update orders.
- `support_agent` is only allowed to view orders within their support scope.
- `db_migrator` is allowed to create or alter table structures during deployment.

An account can authenticate successfully and still receive an error when accessing a table for which it has not been granted privileges. That is the correct outcome of the security mechanism.

### 2.3. Example Access Flow

~~~text
User / Application
        |
        v
Declare identity + credential
        |
        v
AUTHENTICATION
DBMS / Identity Provider verifies identity
        |
        v
Authenticated principal
        |
        v
AUTHORIZATION
Check role, privilege, policy, data scope
        |
        +---- Not permitted ---> Deny
        |
        v
Execute permitted operation
        |
        v
Log / audit per policy
~~~

### 2.4. Questions That Should Not Be Conflated

| Question | Mechanism |
|---|---|
| Who is connecting? | Authentication |
| Is the credential valid? | Authentication |
| Is connecting to the database allowed? | Authorization/connect privilege |
| Is reading the `orders` table allowed? | Authorization |
| May all rows be read, or only rows belonging to one's tenant? | Object-level or row-level authorization |
| May the table structure be altered? | Authorization/ownership and administrative privileges |

**Key takeaway:** AuthN establishes identity; AuthZ decides what that identity may do. A secure system needs both.

## 3. Principal, Role, Account, and Credential

### 3.1. Principal and Account

A **principal** is an entity recognized by the system in security decisions. An account is a representation of a principal in a specific system. One person may have accounts in the operating system, identity provider, application, and DBMS; those accounts are not automatically the same identity.

For example, employee `linh.nguyen` logs into the application via SSO. The backend connects to PostgreSQL using the service account `orders_api`. The DBMS sees `orders_api`, and does not implicitly know that the acting person is `linh.nguyen`.

If traceability back to the end user is needed, the application must pass the user identity through a trusted channel and record it at the appropriate layer. Do not assume a shared DBMS account name can replace individual identity.

### 3.2. Roles in PostgreSQL

PostgreSQL uses **role** as the unit for managing identities and privileges. A role can:

- Have the `LOGIN` attribute to log in.
- Lack `LOGIN` and serve as a group role for bundling privileges.
- Own a database, schema, or object.
- Have administrative attributes such as `CREATEDB`, `CREATEROLE`, `REPLICATION`, `BYPASSRLS`, or `SUPERUSER`.

Example:

~~~sql
-- Group role: bundles read privileges.
CREATE ROLE app_reader NOLOGIN;

-- Group role: bundles write privileges.
CREATE ROLE app_writer NOLOGIN;

-- Account used for connections from the backend.
CREATE ROLE orders_api LOGIN;

-- Grant the account inheritance of privileges from the group roles.
GRANT app_reader TO orders_api;
GRANT app_writer TO orders_api;
~~~

In PostgreSQL, role membership and the `INHERIT` attribute affect how member privileges are used. By default, a new role has `INHERIT`; if membership options are changed, check inheritance behavior and `SET ROLE` for the version in use.

### 3.3. Do Not Use Administrative Accounts for Applications

A continuously running application should not connect using:

- PostgreSQL `SUPERUSER`.
- A system administrative account such as `postgres`.
- An account with `CREATEDB`, `CREATEROLE`, `BYPASSRLS`, or configuration-modification privileges unless required.
- The schema/table owner if it only needs to read and write data.

The runtime account should only have privileges required for business queries. Migration tasks should use a separate identity that operates only during the deployment workflow.

### 3.4. Credentials and Secrets

Credentials are sensitive data: passwords, private keys, client secrets, tokens, or certificates. Do not write them directly into:

- Source code or repositories.
- Committed configuration files.
- Logs, error messages, or tickets.
- Screenshots and widely shared documents.
- Shell commands that can be saved in history or appear in the process list.

Applications should retrieve secrets from a secret manager or protected store, restrict which people/applications can read them, and have rotation and revocation procedures. Do not reuse personal passwords for service accounts.

## 4. Principles of Access Control Design

### 4.1. Least Privilege

A principal should only be granted the privileges necessary to complete its task, within the required scope and duration.

For example:

- An email-sending service only needs to read addresses and notification statuses.
- A payment worker only needs to update payment statuses through designed operations.
- Reporting staff only need `SELECT` on approved reporting views.
- The migration account has DDL privileges during deployment; the runtime account does not need those privileges.

Do not grant `ALL PRIVILEGES`, `SUPERUSER`, or ownership just to "avoid permission denied errors." When a privilege is missing, identify the specific operation and resource and grant the exact privilege needed.

### 4.2. Separation of Duties

A single account should not simultaneously create users, grant itself the highest privileges, modify sensitive data, and delete audit logs. Separating roles reduces risk from mistakes or abuse:

| Role | Responsibility | Typical Privileges |
|---|---|---|
| `app_reader` | Read business data. | `SELECT` on required tables/views. |
| `app_writer` | Insert/update business data. | Restricted `INSERT`/`UPDATE`/`DELETE`. |
| `db_migrator` | Deploy schema changes. | DDL within managed schemas. |
| `backup_operator` | Perform backup/restore per procedure. | Specialized privileges, not used by regular apps. |
| `security_admin` | Manage roles and policies. | Scoped `CREATEROLE`/`GRANT OPTION`. |
| `auditor` | Inspect logs and privileges. | Read access to protected audit sources. |

Role names are illustrative examples; map them to your organization's actual responsibilities.

### 4.3. Default Deny and Intentional Granting

When a principal has not been granted a privilege, the operation should be denied. Broad privileges via `PUBLIC`, shared roles, or default schemas must be reviewed. In particular, do not grant write privileges to everyone just to get the application running.

In PostgreSQL, default privileges on databases/schemas can vary by version and initialization method. Check the current privileges instead of assuming every installation is identical.

Specifically, PostgreSQL often grants certain default privileges to the `PUBLIC` role, including `CONNECT` and `TEMPORARY` on new databases under default configurations. Privileges on the `public` schema also differ across versions and upgraded databases. If a strict default-deny policy is needed, review and revoke `PUBLIC` privileges according to a plan; do not run broad `REVOKE` statements before identifying administrative accounts and applications that depend on those privileges.

### 4.4. Scoped and Time-Bound Privileges

A privilege may apply only to:

- A single database or schema.
- A single table, view, sequence, or function.
- Specific columns.
- A subset of rows by tenant or owner.
- A controlled deployment window or processing session.

Temporary privileges should have an explicit expiration time or revocation step. Privileges granted for a finished project must be removed after the work is complete.

## 5. Common Authentication Methods

### 5.1. Passwords

A password is a secret that a user proves they know. When using passwords:

- Each principal needs its own sufficiently strong password that is not reused.
- The server should store a **password verifier** using an appropriate password-hashing mechanism, not plaintext passwords.
- Passwords must be sent over a channel protected by TLS.
- Procedures are needed for resetting, rotating on incident, and revoking credentials.

Hashed passwords do not replace transport encryption. TLS protects data in transit; password hashing protects verifiers if authentication data is exposed. The two layers address two different risks.

### 5.2. SCRAM in PostgreSQL

PostgreSQL supports the **SCRAM-SHA-256** password authentication method. SCRAM is a challenge-response mechanism that verifies knowledge of the password without sending the plaintext password as a string in the authentication protocol.

Check the password encryption configuration:

~~~sql
SHOW password_encryption;
~~~

When creating or resetting passwords, use `scram-sha-256` per your PostgreSQL version's guidance. In `psql`, you can use the interactive command:

~~~text
\password orders_api
~~~

`\password` is not SQL; it prompts for the password in `psql` and avoids placing secrets directly in statements that could be saved in history. Confirm that clients and integrated systems support SCRAM before migrating away from legacy methods.

### 5.3. Certificate-Based Authentication

A service can authenticate using a client certificate:

- The client possesses a private key and a certificate.
- The server validates the certificate against a trusted CA and identity-mapping rules.
- The private key must be protected; certificates have expiration dates, renewal workflows, and revocation workflows.

Client certificates allow workloads to authenticate without distributing a shared password. However, installing only a TLS server certificate does not mean clients are authenticated with client certificates; the two certificate roles must be distinguished.

### 5.4. Identity Providers and Centralized Authentication

Organizations can integrate the DBMS with LDAP, Kerberos/GSSAPI, PAM, certificates, or an identity management platform. Benefits:

- Centralizes account lifecycle and authentication policies.
- Supports SSO or organizational identity-based authentication.
- Revokes access from the identity system when personnel leave the organization.
- Reduces the number of separate passwords to manage.

External integration does not automatically grant table privileges. After authentication, the DBMS still needs to map the identity to a role and check privileges/policies.

### 5.5. Methods That Should Not Be Used Indiscriminately

| Method | Characteristics | Notes |
|---|---|---|
| `trust` | Requires no credentials for connections matching the rule. | Consider only in controlled, isolated local environments; do not use for application networks. |
| `peer` | Verifies operating-system identity for local connections on supported platforms. | Useful for local administration; requires proper user mapping. |
| `md5` | Legacy password method. | Prefer SCRAM when both client and server support it. |
| `password` | Sends the password in the protocol's authentication mechanism. | Use only over TLS; do not confuse with how passwords are hashed in storage. |
| `cert` | Authenticates via client certificate. | Requires managing CA, private keys, expiration, and revocation. |

### 5.6. MFA and Multi-Layered Authentication

**Multi-Factor Authentication (MFA)** requires combining two or more factor types, such as something the user knows (password), something they have (security key), or a biometric characteristic. MFA is especially useful for administrative accounts, remote access, and administrative portals.

MFA is typically enforced at the identity provider, VPN, bastion, or intermediary access layer. Do not assume every database login protocol can natively toggle MFA as a simple option. Identify which hop in the connection flow MFA protects and whether any path can bypass that layer.

## 6. PostgreSQL: Connection and Authentication Control

### 6.1. Role of pg_hba.conf

In PostgreSQL, `pg_hba.conf` defines authentication rules by connection type, database, role, client address, and authentication method. Each line has the general structure:

~~~text
# TYPE  DATABASE  USER  ADDRESS          METHOD
hostssl appdb     orders_api 10.20.0.0/16 scram-sha-256
~~~

This is an illustrative example for a TCP connection using TLS (`hostssl`) from the specified network range with SCRAM authentication. Replace the database, role, network, and method for your actual environment; do not copy sample network ranges into production.

Key points:

- PostgreSQL evaluates lines in order; the **first matching line** is used.
- If authentication on the first matching line fails, PostgreSQL does not continue trying subsequent lines as a fallback list.
- `hostssl` matches only TCP connections with SSL/TLS; server-side TLS must be configured.
- `local` rules apply to local socket connections; `host` rules can match unencrypted or encrypted TCP connections.
- Changes to `pg_hba.conf` must be reloaded per operational procedures; keep a backup administrative access path to avoid locking yourself out of the server.

### 6.2. TLS Protects Data in Transit

When applications connect to the database over a network, TLS protects the confidentiality and integrity of data in transit. Client configuration must verify the server certificate and hostname according to policy; encrypting without verifying the server's identity may be insufficient against misrouted connections or spoofed servers.

Example PostgreSQL client connection string:

~~~text
host=db.example.internal
dbname=appdb
user=orders_api
sslmode=verify-full
~~~

This is an illustrative configuration; the client must have a trusted CA and the hostname must match the certificate. Do not place passwords directly into examples or committed configuration files.

### 6.3. Verify Configuration Before Deployment

Minimum procedure:

1. Check the authentication method currently applied to the database and role.
2. Check the order of rules in `pg_hba.conf`.
3. Confirm the client driver supports the new method.
4. Confirm the TLS server certificate and client trust store.
5. Test connecting with a least-privilege application account.
6. Test a failed connection from an unauthorized identity or network.
7. Keep an active administrative session open until the new rules are confirmed.

Do not modify authentication configuration on a running system based solely on an example; have a deployment, testing, and rollback plan.

## 7. PostgreSQL: Granting Privileges by Role and Object

### 7.1. Creating Group Roles and Application Roles

Simple model example:

~~~sql
CREATE ROLE app_owner NOLOGIN;
CREATE ROLE app_reader NOLOGIN;
CREATE ROLE app_writer NOLOGIN;
CREATE ROLE orders_api LOGIN INHERIT;

GRANT app_reader TO orders_api;
GRANT app_writer TO orders_api;
~~~

Meaning:

- `app_owner` owns schemas and objects created by the migration process.
- `app_reader` bundles required read privileges.
- `app_writer` bundles required write privileges.
- `orders_api` is the backend's login role; it inherits privileges from the group roles according to membership configuration.

In a real environment, you can split reader and writer into two separate login roles if a service only needs one type of operation. The fewer runtime privileges, the smaller the blast radius if credentials are compromised.

### 7.2. Creating a Schema and Granting Connect Privileges

Assuming the database already exists and the administrator has appropriate privileges:

~~~sql
CREATE SCHEMA app AUTHORIZATION app_owner;

GRANT CONNECT ON DATABASE appdb TO orders_api;

GRANT USAGE ON SCHEMA app TO app_reader, app_writer;
~~~

Privileges have different scopes:

- `CONNECT` allows a role to open a connection to the database.
- `USAGE` on a schema allows referencing objects in that schema provided the role has privileges on the objects themselves.
- `CREATE` on a schema allows creating new objects in the schema; do not grant this to runtime accounts unless needed.

Having `USAGE` on a schema **does not automatically** grant `SELECT` on tables. Privileges must be granted separately for each object type.

### 7.3. Granting Table Read Privileges

~~~sql
GRANT SELECT
ON TABLE app.orders, app.products
TO app_reader;
~~~

Only roles that are members of `app_reader` receive read access to these two tables via that grant path. Do not grant `SELECT` across the entire schema if the application only needs a few tables.

### 7.4. Granting Write and Sequence Privileges

~~~sql
GRANT INSERT, UPDATE
ON TABLE app.orders
TO app_writer;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA app
TO app_writer;
~~~

Sequences are commonly used to generate key values. Table write privileges do not automatically imply permission to use sequences. If the application inserts rows relying on `nextval()` of a sequence, grant the appropriate privilege.

Distinguish `SERIAL`/directly invoked sequences from `GENERATED ... AS IDENTITY` columns: with identity columns, the DBMS generates values through a mechanism tied to the column, and `INSERT` on the table is the primary privilege the application needs; do not grant extra sequence privileges merely because an internal sequence is visible. Grant separate sequence privileges only when the application actually calls the sequence or uses a construct requiring that privilege.

In PostgreSQL, `UPDATE` or `DELETE` statements that reference columns in filter conditions/expressions may also require `SELECT` on the columns being read. Grant column-level `SELECT` where needed instead of opening read access to all columns if data is sensitive.

### 7.5. Column-Level Grants

For example, a role may read order IDs and statuses, but not internal notes:

~~~sql
GRANT SELECT (order_id, status)
ON app.orders
TO support_agent;

GRANT UPDATE (status)
ON app.orders
TO support_agent;
~~~

Column privileges narrow the data a principal can read or modify. However, inspect views, functions, and other inherited privileges; an existing table-level `SELECT` privilege can be broader than the intended column privilege.

### 7.6. Ownership Differs from Granted Privileges

An object owner has special administrative control over that object, including the ability to alter or drop the object and manage privileges. `GRANT SELECT` does not turn the recipient into the owner.

Common design pattern:

- A `NOLOGIN` owner role owns schemas/tables.
- A migration role is allowed to make DDL changes per workflow and can `SET ROLE` to the owner when needed.
- Runtime roles receive only specific DML privileges.

Do not use a runtime account as the owner just so the application can create tables or modify schemas on the fly.

## 8. Default Privileges, Revoking, and Auditing Privileges

### 8.1. Privileges Granted on Existing Tables Do Not Automatically Apply to Future Tables

The statement:

~~~sql
GRANT SELECT
ON ALL TABLES IN SCHEMA app
TO app_reader;
~~~

only grants privileges on matching tables/views **that already exist at the time it runs**. Tables created afterward do not automatically inherit this privilege.

To grant default privileges for future objects created by a specific owner:

~~~sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT ON TABLES TO app_reader;
~~~

This statement affects only future objects created by `app_owner` in schema `app`. It does not retroactively modify privileges on existing tables, does not apply to other owners, and does not automatically grant `USAGE` on the schema.

Whoever runs `ALTER DEFAULT PRIVILEGES FOR ROLE app_owner` must have appropriate privileges, typically `app_owner` or a member permitted to manage that role's configuration. If migrations create objects using a different owner, `app_owner`'s default privileges will not automatically apply.

### 8.2. Default Privileges for Sequences

If new tables use sequences and readers/writers need corresponding privileges, configure separate default privileges:

~~~sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT USAGE, SELECT ON SEQUENCES TO app_writer;
~~~

Default privileges depend on **the role that creates the object**. If migrations run under a different role, configure default privileges for that exact role or ensure migrations switch to the owner before creating objects.

### 8.3. Revoking Privileges

~~~sql
REVOKE UPDATE
ON TABLE app.orders
FROM app_writer;
~~~

This statement revokes the `UPDATE` privilege granted to `app_writer` on the table. If `orders_api` still receives `UPDATE` from another role, from another grant, or via other memberships, the operation may still be permitted.

Therefore, when revoking:

1. Identify all grant paths: direct, role membership, `PUBLIC`, ownership, and administrative privileges.
2. Revoke from the exact role that received the grant.
3. Check `GRANT OPTION` or re-grant privileges if any exist.
4. Check active sessions and connection pools.
5. Re-test using the runtime account itself.

### 8.4. GRANT OPTION and Re-Granting Privileges

`WITH GRANT OPTION` allows the recipient to grant that privilege onward to other principals. This is an administrative privilege carrying higher risk than normal usage privileges.

Only grant `GRANT OPTION` when there is a clear delegation requirement. When revoking, review dependent grants made through that option and the DBMS's `CASCADE`/`RESTRICT` rules.

### 8.5. Checking Privileges in PostgreSQL

PostgreSQL provides privilege-checking functions:

~~~sql
SELECT
    has_database_privilege('orders_api', 'appdb', 'CONNECT')
        AS can_connect,
    has_schema_privilege('orders_api', 'app', 'USAGE')
        AS can_use_schema,
    has_table_privilege('orders_api', 'app.orders', 'SELECT')
        AS can_read_orders,
    has_table_privilege('orders_api', 'app.orders', 'UPDATE')
        AS can_update_orders;
~~~

You can inspect memberships:

~~~sql
SELECT
    member_role.rolname AS member,
    granted_role.rolname AS granted_role
FROM pg_auth_members AS m
JOIN pg_roles AS member_role
  ON member_role.oid = m.member
JOIN pg_roles AS granted_role
  ON granted_role.oid = m.roleid
ORDER BY member, granted_role;
~~~

Inspection queries help review configuration; final verification should still run using the actual login role in a new session to confirm membership, RLS, ownership, and connection settings.

## 9. Row-Level Security: Restricting Data by Row

### 9.1. Why Is Table-Level SELECT Sometimes Insufficient?

Suppose an `orders` table stores orders for multiple customers or tenants. Granting `SELECT` on the table to an application role allows reading every row covered by that privilege. Yet business rules may require:

- Customers only view their own orders.
- Employees only view orders in their assigned region.
- Tenant A's service must not read Tenant B's data.

**Row-Level Security (RLS)** allows the DBMS to enforce policies that restrict which rows a role can read or modify. RLS supplements table/column privileges; the principal still needs standard SQL privileges to perform operations.

### 9.2. Enabling RLS and Creating Policies in PostgreSQL

Multi-tenant table example:

~~~sql
CREATE TABLE app.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);

ALTER TABLE app.orders ENABLE ROW LEVEL SECURITY;
~~~

Illustrative policy based on tenant context:

~~~sql
CREATE POLICY orders_tenant_policy
ON app.orders
TO orders_api
USING (
    tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::BIGINT
)
WITH CHECK (
    tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::BIGINT
);
~~~

Meaning:

- `USING` restricts which rows the role is allowed to see or affect for applicable operations.
- `WITH CHECK` verifies whether newly inserted rows or post-UPDATE rows satisfy the policy.
- If the `app.tenant_id` context has not been set, the comparison does not evaluate to true; the query is not widened to read all tenants.

PostgreSQL policies are **PERMISSIVE** by default. Multiple permissive policies applying to the same role/command are combined with `OR`; if any single permissive policy allows a row, it can pass that layer. **RESTRICTIVE** policies are combined with `AND` alongside applicable policies. Therefore, adding a broad permissive policy can accidentally widen access even though the older tenant policy remains. When designing multiple policies, build a role/command matrix and test the combined outcome rather than reading each policy in isolation.

The role also needs corresponding SQL privileges, for example:

~~~sql
GRANT USAGE ON SCHEMA app TO orders_api;
GRANT SELECT, INSERT, UPDATE ON app.orders TO orders_api;
GRANT USAGE, SELECT ON SEQUENCE app.orders_order_id_seq TO orders_api;
~~~

The sequence name in the example depends on how the table was created and configured; verify the actual name before granting privileges.

### 9.3. Setting Context Within a Transaction

Once the backend authenticates the user and determines the tenant from trusted data, it can set local context within a transaction:

~~~sql
BEGIN;

SET LOCAL app.tenant_id = '42';

SELECT order_id, status, total_amount
FROM app.orders
ORDER BY order_id;

COMMIT;
~~~

`SET LOCAL` retains the value only until the end of the transaction, reducing the risk of context leaking across a connection pool. Each request must start a transaction and set the verified tenant before querying data; if the transaction rolls back or ends, the local setting is reverted.

### 9.4. Security Limits of Custom Session Settings

**Do not treat `app.tenant_id` as proof of identity if an untrusted principal can run arbitrary SQL.** A PostgreSQL role allowed to execute arbitrary SQL can set the custom setting to another tenant and re-query. Therefore, the pattern above is only safe when:

- End users do not connect directly using the backend role.
- The backend authenticates identity and resolves the tenant from a trusted source.
- The backend runs only controlled queries using parameter binding and disallows arbitrary SQL.
- Every data-access path goes through a transaction that sets the proper context.
- The application role does not own the tables, does not have `BYPASSRLS`, and has no administrative privileges that bypass policies.

If users or tenants have direct SQL connections, you need distinct DBMS identities, unforgeable role mappings, or stronger isolation mechanisms. RLS cannot fix an authentication model that already allows a principal to spoof a tenant.

### 9.5. Table Owners and RLS

In PostgreSQL:

- Superusers and roles with the `BYPASSRLS` attribute bypass RLS.
- Table owners normally bypass policies unless `FORCE ROW LEVEL SECURITY` is enabled.
- When `FORCE` is enabled, the owner is also subject to policies in normal operations; superusers and `BYPASSRLS` still bypass them.

You can require the owner to be subject to RLS:

~~~sql
ALTER TABLE app.orders FORCE ROW LEVEL SECURITY;
~~~

This is an additional layer of defense, not a reason to use an owner or superuser for the application. Table-level operations like `TRUNCATE` are not filtered per row by RLS; those privileges must be controlled separately.

### 9.6. RLS Does Not Replace Table Privileges

If a role lacks `SELECT` on a table, a policy allowing certain rows will not grant `SELECT`. Conversely, if a role has `SELECT` while RLS is enabled and no policy applies, PostgreSQL applies **default deny** to rows.

Testing must include:

- A role without table privileges.
- A role with table privileges but no matching policy.
- A role with a policy and valid context.
- Missing or invalid context.
- New rows bearing a different tenant ID.
- Owner, superuser, and `BYPASSRLS` roles.

You can test using the application role inside a test transaction:

~~~sql
BEGIN;
SET ROLE orders_api;
SET LOCAL app.tenant_id = '42';
SELECT order_id, tenant_id FROM app.orders ORDER BY order_id;
ROLLBACK;
~~~

Using `SET ROLE` in the example requires the test session to have permission to switch to that role. This is a way to verify privileges/RLS in a test environment; do not use an administrative account as a substitute for testing with the real runtime login.

## 10. Views, Functions, and Privilege Boundaries

### 10.1. Using Views to Expose a Narrow Data Interface

A view can expose only the columns an application or user needs:

~~~sql
CREATE VIEW app.order_summary AS
SELECT order_id, customer_id, status, total_amount
FROM app.orders;

GRANT SELECT
ON app.order_summary
TO report_reader;
~~~

Views decouple storage structure from the query interface and can hide sensitive columns. However, views do not automatically enforce every row/column rule: you must understand view execution permissions by owner/invoker, DBMS security options, and how RLS interacts with views.

PostgreSQL 15 and later offer the `security_invoker` option for views. Choose the appropriate semantics, test with actual roles, and do not assume that granting `SELECT` on a view is always equivalent to granting privileges on the underlying table.

### 10.2. SECURITY DEFINER Functions

PostgreSQL allows a function to run with its owner's privileges using `SECURITY DEFINER`. This is useful when exposing a narrow operation without granting full direct table privileges to the application.

However, such functions carry risks if:

- `search_path` allows a principal to create objects spoofing object names referenced by the function.
- Dynamic SQL concatenates strings from user input.
- The function holds broader privileges than needed for the operation it provides.
- `EXECUTE` is granted to `PUBLIC` or inappropriate roles.

Risk-mitigation principles:

1. Use trusted schemas and pin a safe `search_path` inside the function.
2. Schema-qualify object references where appropriate.
3. Use parameter binding; strictly control identifiers in dynamic SQL.
4. Revoke `EXECUTE` from `PUBLIC` if the function is not meant for all roles.
5. Grant `EXECUTE` only to the business roles that need it.
6. Audit the function owner and the privileges that owner holds.

### 10.3. Function Execution Privileges

Example grant:

~~~sql
REVOKE EXECUTE
ON FUNCTION app.close_order(BIGINT)
FROM PUBLIC;

GRANT EXECUTE
ON FUNCTION app.close_order(BIGINT)
TO order_operator;
~~~

Parameter types in the signature must match the actual function. When revoking privileges, inspect direct grants, memberships, and other functions the role may call.

## 11. Preventing SQL Injection and Protecting Application Identity

### 11.1. Never Concatenate User Input into SQL

Unsafe pattern:

~~~text
sql = "SELECT * FROM app.orders WHERE customer_id = " + input
~~~

If input can alter the structure of the SQL statement, a user can make the application execute unintended commands. With an over-privileged connection, consequences can include reading, modifying, or deleting out-of-scope data.

Use parameterized queries:

~~~sql
SELECT order_id, status
FROM app.orders
WHERE customer_id = $1;
~~~

`$1` is a PostgreSQL-style placeholder in a prepared statement/driver; the exact placeholder syntax varies by library. Values are passed separately rather than concatenated directly into the SQL string.

### 11.2. Dynamic Identifiers Require Allowlists

Parameter binding normally applies to **values**, not table names, column names, or SQL keywords. If the application needs to pick a sort column, map the selection against an allowlist:

~~~text
allowed_sort_columns = {
    "date": "created_at",
    "amount": "total_amount"
}
~~~

Use only validated identifiers properly quoted by the driver or library. Never insert user-supplied column names directly into SQL statements.

### 11.3. Least Privilege Reduces SQL Injection Impact

Parameterized queries are an essential defense layer. If an injection bug still occurs, a runtime role with only `SELECT` on specific views or limited DML reduces the blast radius. Runtime accounts should not have privileges to:

- Create/drop databases or roles.
- Alter unrelated schemas.
- Read unnecessary confidential tables.
- Disable RLS or use `BYPASSRLS`.
- Read filesystem files, load extensions, or run non-business administrative operations.

No single control replaces authentication, authorization, parameter binding, input validation, and monitoring.

### 11.4. Shared Connection Identity and End Users

In a common architecture, many end-user requests flow through the same backend and the same DB login role. The DBMS sees only the backend account; if user-level auditing is needed, the application must record the authenticated actor in controlled logs/audit trails.

Do not trust `user_id` or `tenant_id` values sent directly by the client. The backend must verify object access rights from a trusted identity/session before executing queries. If using RLS with session context, setting that context must likewise be controlled by the trusted backend as described in the previous section.

## 12. Account Lifecycle and Privilege Management

### 12.1. Provisioning

An access request should specify:

- The person or workload requiring access.
- Business justification and approving data owner.
- Required database, schema, table, column, or policy.
- Required actions: read, write, execute function, or administer.
- Start time and end time if access is time-bound.

After approval, assign roles according to defined functional groups. Do not create ad-hoc custom grants for each request when a group role already describes the responsibility.

### 12.2. Role Changes (Mover)

When an employee switches teams or a service changes responsibilities:

1. Identify old privileges that are no longer needed.
2. Revoke old privileges.
3. Grant new roles matching the new responsibility.
4. Check role memberships and indirect privileges.
5. Verify using the principal's session after the change.

Only adding new roles without removing old ones causes privilege creep over time.

### 12.3. Revocation on Departure or Decommissioning (Deprovisioning)

When an employee leaves the organization, a workload is retired, or a vendor contract ends:

- Disable the identity at the identity provider.
- Prevent new connections to the DBMS.
- Revoke unneeded memberships and privileges.
- Rotate secrets that may have been known by that principal.
- Handle open sessions per operational procedures.
- Retain logs and audit evidence per retention policy.

In PostgreSQL, you can block a role from new logins:

~~~sql
ALTER ROLE orders_api NOLOGIN;
~~~

`NOLOGIN` does not automatically terminate existing sessions. When sessions must be disconnected, administrators must assess the impact before using the appropriate backend termination mechanism. Do not run disconnect commands on production systems without verifying the exact role and impact scope.

### 12.4. Credential Rotation

Credentials should be rotated:

- According to risk policy and system capabilities.
- When personnel or vendors with access depart.
- When a secret is suspected of being exposed or appearing in logs/repositories.
- When changing workloads, environments, or trust boundaries.

Rotation workflows must coordinate the secret manager, application, connection pool, and DBMS. Changing the password in the DBMS without updating the secret used by the application causes connection errors; updating the secret before the DBMS accepts the new credential can also disrupt service.

For critical services, consider creating a replacement identity, shifting the workload to the new identity, verifying operation, and then revoking the old identity to minimize downtime.

### 12.5. Emergency Accounts (Break-Glass)

Some incidents require temporary administrative privileges. Break-glass accounts must:

- Be stored and protected separately from regular accounts.
- Be used only with documented justification and procedural approval.
- Have strong authentication, monitoring, and actor logging.
- Be time-bound and scope-limited.
- Have credentials rotated and usage reviewed afterward.

Do not use break-glass accounts for daily work or applications.

## 13. Auditing and Access Monitoring

### 13.1. What Needs to Be Logged?

Depending on system sensitivity, auditing may need to record:

- Successful/failed logins, identity, connection source, and timestamp.
- Role and membership creation, modification, and disabling.
- Privilege grants/revocations, owner changes, and policy changes.
- Schema, table, view, function, or security-configuration changes.
- Access to or modification of sensitive data within monitored scope.
- Administrative actions, emergency-privilege usage, and authorization errors.

Not every `SELECT` needs full SQL text and parameter values logged. Determine audit requirements, performance impact, privacy, and storage capacity before enabling overly broad logging.

### 13.2. PostgreSQL Logging and Audit Extensions

PostgreSQL provides settings for logging connections and statements. Example configuration parameters to consider:

~~~text
log_connections = on
log_disconnections = on
log_statement = 'ddl'
~~~

These are directional examples; parameter names, applicability scope, and reload/restart requirements must be verified by version. `log_statement = 'ddl'` logs DDL statements, not a full log of every data read/write.

Organizations needing finer-grained auditing can evaluate extensions such as **pgAudit** if appropriate for their version, policy, and operational capacity. Extensions do not replace access controls; configure event types, filter sensitive data, check disk capacity, and benchmark performance.

### 13.3. Protecting the Audit Logs Themselves

Audit logs are valuable only if monitored actors cannot arbitrarily alter or delete them using application privileges:

- Ship logs to a separate store or centralized logging system.
- Restrict read and administrative access to logs.
- Synchronize clocks across machines.
- Protect logs from unauthorized tampering and set retention periods.
- Do not log passwords, tokens, private keys, or unnecessary sensitive data.
- Review alerts and ensure clear ownership for incident response.

### 13.4. Distinguishing Application Logs from DBMS Audit Logs

Application logs can capture end users, request IDs, tenants, and business actions. DBMS logs typically record connection roles, sessions, statements, or database events. The two sources complement each other:

| Source | Useful Information |
|---|---|
| Identity provider | Identity, MFA/SSO events, user status changes. |
| Application | End user, request ID, verified tenant, business action. |
| DBMS | Connection role, session, privileges, access errors, DDL/DML per audit config. |
| Network layer | Connection source, traffic flow, TLS, and anomalous events. |

Correlating sources requires synchronized clocks and proper correlation IDs. Do not treat a client-supplied `application_name` field as trustworthy identity proof if the client is untrusted.

## 14. Authorization Testing Matrix

### 14.1. Building a Matrix by Responsibility

Example:

| Principal/Role | View Orders | Edit Status | View Internal Notes | Schema Admin |
|---|---:|---:|---:|---:|
| `report_reader` | Yes, via reporting view | No | No | No |
| `support_agent` | Yes, within assigned scope | Yes, status column | No | No |
| `orders_api` | Per app/RLS policy | Per backend duty | Only if needed | No |
| `db_migrator` | Per migration rights | Per deployment workflow | Per approval | Yes, in managed schemas |
| `security_admin` | Not by default | Not by default | Not by default | Scoped role/policy admin |

This matrix is a specification to be verified. Naming a role `support_agent` does not make the DBMS infer business rules; the matrix must be mapped into `GRANT`s, role memberships, views, and RLS policies.

### 14.2. Positive and Negative Testing

For each privilege:

- **Positive test:** a valid principal performs an allowed operation.
- **Negative test:** an invalid principal attempts the same operation and must be denied or see no rows.
- **Boundary test:** test another tenant's data, sensitive columns, newly created objects, and unset context cases.
- **Privilege path test:** verify whether privileges originate from a direct role, group role, `PUBLIC`, owner, or administrative attribute.

Do not test only with administrative accounts. Run tests using the exact login role the application uses in production.

### 14.3. Multi-Tenant RLS Testing

For tenant policies, verify at minimum:

1. Tenant A can read Tenant A's rows.
2. Tenant A cannot read Tenant B's rows.
3. Tenant A cannot `UPDATE` Tenant B's rows.
4. Tenant A cannot `INSERT` rows with `tenant_id = B`.
5. Missing context does not expose all rows.
6. Connection pooling does not retain Tenant A's context when serving Tenant B's request.
7. Owner, superuser, and `BYPASSRLS` are separately controlled.
8. Access paths through views/functions also respect the security intent.

### 14.4. Periodic Privilege Reviews

A review cycle should look for:

- `LOGIN` roles without a clear owner or purpose.
- Roles unused for an extended period.
- Roles holding `SUPERUSER`, `CREATEROLE`, `CREATEDB`, or `BYPASSRLS` beyond necessity.
- Direct grants instead of controlled group roles.
- Stale memberships that were not revoked.
- Overly broad privileges on schemas/databases and `PUBLIC`.
- New tables missing expected default privileges.
- Application accounts owning objects or holding unnecessary DDL privileges.
- Missing, overly broad, or write-path-incomplete RLS policies.

## 15. Common Security Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using one `SUPERUSER` account for all services | A single leaked credential can compromise the entire DBMS. | Separate login roles per workload with least privilege. |
| Confusing authentication with authorization | Validly logged-in users may receive overly broad privileges. | Enforce privilege and policy checks after AuthN. |
| Sharing accounts between humans and services | Difficult to trace actors and revoke with precision. | Separate personal, runtime, and migration identities. |
| Granting table privileges while forgetting schema | Queries fail, or schema privileges get opened too broadly as a quick fix. | Grant `USAGE` on the right schemas and object privileges separately. |
| Granting privileges only on existing tables | New tables lack intended privileges. | Configure `ALTER DEFAULT PRIVILEGES` for the object-creating owner. |
| Assuming direct `REVOKE` is sufficient | Privileges remain via memberships or other grants. | Audit all grant paths and re-test with the real role. |
| Letting the application own tables | Runtime can alter schemas or manage privileges beyond need. | Use a `NOLOGIN` owner and a separate migration role. |
| Enabling RLS while running runtime as owner/`SUPERUSER` | RLS can be bypassed. | Separate the owner, omit `BYPASSRLS`, and test with the runtime login. |
| Trusting client-supplied session settings | Clients can spoof tenant/user context. | Only a trusted backend sets context; disallow arbitrary SQL. |
| Using `SECURITY DEFINER` with unsafe `search_path` | Spoofed objects could execute with owner privileges. | Pin `search_path`, schema-qualify references, restrict `EXECUTE`. |
| Concatenating input into SQL | SQL injection can exceed business boundaries. | Parameterized queries and identifier allowlists. |
| Storing secrets in source or logs | Credentials can be copied and reused. | Secret manager, read access restrictions, and rotation. |
| Failing to revoke accounts when staff depart | Access outlives business need. | Joiner-mover-leaver workflow and periodic reviews. |
| Not auditing grants and role changes | Hard to detect or investigate privilege escalation. | Log privilege changes and protect logs separately. |

## 16. Self-Check Exercises

### Question 1. Authentication and Authorization

An employee logs into the database successfully, but `SELECT` on the `payroll` table is denied. Which mechanisms are functioning correctly?

**Answer:** Authentication verified the identity; authorization denied the request because the principal lacks read privilege on the table. The two outcomes do not conflict.

### Question 2. Group Roles

Why grant `SELECT` to `app_reader` and make `report_api` a member, rather than granting every privilege directly to every login role?

**Answer:** Group roles bundle privileges by duty, reduce repetitive configuration, and make review and revocation easier. Membership and inheritance still need to be checked.

### Question 3. Schema Privileges

A role has `USAGE` on schema `app` but does not have `SELECT` on table `app.orders`. Can the role read the table?

**Answer:** No. `USAGE` allows referencing objects inside the schema; `SELECT` on the table must be granted separately.

### Question 4. Sequences

An application inserts into a table with a sequence-generated ID column and gets a permission denied error calling `nextval()`. What should be checked?

**Answer:** Check the actual sequence being used and grant appropriate `USAGE` privilege if the application calls the sequence directly or uses a generator type requiring sequence privileges. Do not grant broad database-wide privileges to fix the error.

### Question 5. Default Privileges

You ran `GRANT SELECT ON ALL TABLES IN SCHEMA app TO app_reader`. Will a table created tomorrow automatically receive `SELECT`?

**Answer:** No. That statement applies to existing tables. `ALTER DEFAULT PRIVILEGES` is needed for the exact object-creating role and schema.

### Question 6. Revoking Privileges

You ran `REVOKE UPDATE` directly from `orders_api`, yet the account can still update rows. Why?

**Answer:** The privilege may still come from a group role, another grant, `PUBLIC`, ownership, or administrative privileges. All grant paths must be audited.

### Question 7. RLS

A role has `SELECT` on a table and RLS is enabled, but no policy applies. How does PostgreSQL handle it?

**Answer:** It denies row access by default under RLS (default deny). RLS does not automatically grant table privileges.

### Question 8. Tenant Context

An end user can run arbitrary SQL using the backend role and sets `app.tenant_id = '99'`. Does an RLS policy relying on that setting adequately isolate tenants?

**Answer:** No. The user can forge the context themselves. Only a trusted backend should set context after verifying identity; never allow end users to run arbitrary SQL.

### Question 9. Table Ownership

Why should a runtime account not own tables that have RLS?

**Answer:** The owner normally bypasses RLS unless `FORCE ROW LEVEL SECURITY` is enabled; runtime could also hold object-administration privileges beyond need. Separate the `NOLOGIN` owner from the runtime login.

### Question 10. SQL Injection

Why are parameterized queries safer than concatenating input into SQL strings?

**Answer:** Values are passed separately from statement structure and cannot alter SQL syntax the way string concatenation can. Dynamic identifiers must still be allowlisted and safely quoted.

### Question 11. Account Revocation

An employee leaves the organization. Is setting their PostgreSQL role to `NOLOGIN` sufficient to complete revocation?

**Answer:** Not yet. `NOLOGIN` prevents new connections, but existing open sessions may remain active. You must disable the identity, revoke memberships/secrets, handle open sessions, and retain audit logs per procedure.

### Question 12. Privilege Testing

List at least four tests needed for a customer-support role that should only view orders belonging to its assigned tenant.

**Suggested Answer:** Can read assigned tenant's orders; cannot read another tenant's orders; cannot update/insert for another tenant; missing context triggers default deny; context does not leak across the connection pool; cannot bypass via views/functions; tested using the actual login role.

## 17. Key Takeaways

1. **Authentication** verifies identity; **authorization** decides what that identity can do on which resources. Successful authentication does not grant data privileges on its own.
2. Use separate principals and roles for users, applications, migrations, and administration; favor **least privilege**, separation of duties, and group roles.
3. Credentials are secrets that must be protected, rotated, and revoked. SCRAM authenticates passwords; TLS protects data in transit and requires verifying server identity.
4. In PostgreSQL, database, schema, table, column, sequence, and ownership privileges are distinct layers. `USAGE` on a schema does not automatically grant `SELECT` on tables.
5. `GRANT` assigns privileges; `REVOKE` requires auditing every grant path. `ALTER DEFAULT PRIVILEGES` applies only to future objects created by the corresponding creator role.
6. RLS restricts rows but does not replace table privileges. Owners, superusers, and `BYPASSRLS` roles can bypass policies; `TRUNCATE` is not filtered per row.
7. Session-context-based RLS is trustworthy only when set by an authenticated backend and end users cannot run arbitrary SQL to spoof tenants.
8. Views and `SECURITY DEFINER` can expose narrow privilege interfaces, but owner, `search_path`, `EXECUTE`, and dynamic SQL must be controlled.
9. Parameterized queries prevent SQL injection via values; dynamic identifiers need allowlists. Least privilege reduces impact if an application bug occurs.
10. The privilege lifecycle covers provisioning, modification, revocation, credential rotation, break-glass access, auditing, and periodic reviews. Tests must include both allowed and denied cases.
