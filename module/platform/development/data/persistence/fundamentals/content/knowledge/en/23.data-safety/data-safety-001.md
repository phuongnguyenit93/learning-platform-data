# Authentication and Authorization for Data Store Access

A Java API can use `PreparedStatement` properly, open a valid transaction, and persist data durably, yet still leak customer information if the database connection uses an administrative account with permission to read all data. Likewise, a user who has successfully logged in does not necessarily have permission to view someone else's order. If the system only checks "has a token" and then queries `SELECT * FROM orders WHERE id = ?`, changing the ID in the request can expose another person's data.

**Authentication** answers the question **"Who is making the request?"**. **Authorization** answers **"What is the authenticated identity allowed to do on which resources, and in what context?"**. In a real-world persistence system, end users, the Java application, database accounts, migration jobs, and backup tools all have their own identities and permissions. Authorization policies cannot be replaced by the fact that "the database has a password set".

This lesson belongs to the **Data Safety** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners will design data store access boundaries for Java, control credentials, build least-privilege roles, enforce tenant-level and object-level authorization, protect connections, manage transactions/pools, observe access, and test denied cases. The focus is on combining **data correctness**, **security**, and **operability**.

## 1. Authentication and Authorization Are Two Separate Steps

For example, a customer logs in and requests to view order `123`:

~~~http
GET /orders/123
Authorization: Bearer <access-token>
~~~

The server must solve two independent problems:

1. **Authentication:** validate the token/credential, expiration, signature or issuer, audience, and required attributes to identify the sender. If authentication fails, do not proceed as a valid customer.
2. **Authorization:** after identifying the customer as `customer-42`, verify whether order `123` is within the scope the customer is allowed to view. A valid token does **not** grant permission to read every `order_id`.

At the same time, the API accesses PostgreSQL using a **database principal** such as `shop_runtime`. The database must authenticate that principal and allow only the granted operations. End users normally **do not connect directly to the database**; the API enforces permissions on their behalf.

| Component | Identity to identify | Permissions to control |
| --- | --- | --- |
| End user | User/service account authenticated at the API | Which orders can they view/modify? |
| Java application | Service/workload identity or DB login | Which tables can it SELECT/INSERT/UPDATE? |
| Migration job | Dedicated operational account | When can it ALTER schema, CREATE INDEX? |
| Reporting job | Approved data-reading identity | Which fields/tables can it only SELECT? |
| Backup job | Backup account with appropriate permissions | Where can it back up, read copies, and restore? |
| Operator | Audited individual identity | Through which workflow can they access production? |

A TLS connection protects the transport channel and can support mutual authentication, but **TLS does not itself decide which orders a customer can read**. Successful authentication is also not proof of successful authorization.

## 2. Multiple Layers of Defense Along the Data Access Path

A typical path:

~~~mermaid
flowchart TD
    A[Client / user] --> B[API: authenticate token]
    B --> C[Use case: resource-level authorization]
    C --> D[Repository / persistence adapter]
    D --> E[DB connection: authenticate principal]
    E --> F[DB roles, GRANT / RLS / constraints]
    F --> G[(Data)]
    H[Secret manager / workload identity] --> E
    I[TLS and network policy] -. protects connection path .-> E
    J[Audit / monitoring] -. monitors .-> C
    J -. monitors .-> F
~~~

This is the **defense in depth** model: each layer addresses a different group of risks.

- **Network boundary**: only authorized workloads have a network route to the database; configure firewalls/private networks and TLS.
- **Credential/identity boundary**: the database accepts authorized service principals rather than sharing one administrative password across all applications.
- **Database privilege boundary**: privileges at the database/schema/table/view/column/function level, plus row-level security if used.
- **Application authorization boundary**: which resources user A can act on, and in which business states.
- **Data handling boundary**: secrets, sensitive data, backups, logs, and query results are restricted according to policy.

No single layer replaces all the others. For instance, `GRANT SELECT ON orders` grants SELECT to a **service role**, but if there are millions of orders belonging to many customers, the application must still restrict to the right customer identity; a broad SELECT role is not a read permission for every end user.

## 3. Threat Model: Who Can Cause Improper Access?

Before writing policies, identify failure paths and objects to protect:

| Threat | Example | Primary defense |
| --- | --- | --- |
| Client tampers with ID parameter | Changing `/orders/123` to `/orders/124` | Object-level authorization in use case and query |
| API missing tenant constraint | `WHERE id = ?` without tenant scope | Query scoping; properly designed RLS if needed |
| SQL injection | Input injects additional query conditions | Parameterized queries, identifier allowlist, least DB privileges |
| Exposed credentials | JDBC URL/password appears in logs or repo | Secret manager, rotation, revocation, restricted privileges |
| Compromised service | Attacker uses the service's DB account | Least privilege, network segmentation, audit, restrict accessible data |
| Mistaken migration command | Running `DROP TABLE` or deleting data by mistake | Separate role, review, backup/restore, staged rollout |
| Over-privileged reporting | Dashboard SELECTs all PII | Read-only role, views/projections, column privileges |
| Cross-tenant data mixing | Cache key/repository lacks tenant | Verify tenant from principal, contract tests, RLS when appropriate |
| Backup/snapshot leak | Backup file placed in a public bucket | IAM, encryption, retention, audit, restore testing |

**Data authorization has two dimensions:** controlling **actions** (read/write/delete/DDL) and controlling **object scope** (tenant, customer, data rows, sensitive columns). A policy that controls only actions while omitting scope can still lead to data leaks.

## 4. Principals, Roles, and the Principle of Least Privilege

A **principal** is an identity authenticated by the system. A **role** is a mechanism for grouping or assigning privileges, which may include login capability depending on the technology. PostgreSQL uses roles for both identities and privilege groups; do not assume a role name always corresponds to an individual person.

The principle of **least privilege**:

> Each workload should be granted only the exact permissions it needs, on the exact data scope it needs, for the duration it needs; never grant broader privileges just to avoid configuration work.

Example of role separation:

| Role | Responsibility | Recommended permissions |
| --- | --- | --- |
| `shop_runtime` | Handle normal use cases | SELECT and required DML operations on selected tables |
| `shop_readonly` | Read approved aggregations | SELECT on appropriate views/tables/columns, no writes |
| `shop_migrator` | Modify schema via pipeline | DDL within approved scope and window |
| `shop_backup` | Back up/restore per policy | Required backup privileges; do not use normal app role |
| `shop_owner` | Own schemas and objects | NOLOGIN when possible; do not use as runtime credential |

Do not grant `SUPERUSER`, `CREATEDB`, `CREATEROLE`, `BYPASSRLS`, `TRUNCATE`, or `CREATE` just to make a `GET /orders` endpoint work. If a service needs additional permissions, identify the **use case and resources** before expanding scope.

**Least privilege must be verified, not just named:** a role named `readonly_user` can still write if it received `GRANT INSERT` through another role. You must inspect role memberships, default privileges, inherited privileges, schema grants, and object grants.

## 5. PostgreSQL: Grant Specific Privileges Instead of Using an Admin Account

The SQL below illustrates how to organize this. Run role/schema/GRANT creation using an **authorized migration/admin principal**, never inside an HTTP handler. Assume the DB name is `shopdb` and `app.orders` is being created by an appropriate owner:

~~~sql
-- Administrative step: create principals/roles (credentials configured separately).
CREATE ROLE shop_owner NOLOGIN;
CREATE ROLE shop_runtime LOGIN;
CREATE ROLE shop_readonly LOGIN;

-- A role with permission to create schemas/objects performs the appropriate steps.
CREATE SCHEMA app AUTHORIZATION shop_owner;

-- Table DDL executes under the owner or a role with ownership privileges.
SET ROLE shop_owner;
CREATE TABLE app.orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    customer_id  BIGINT NOT NULL,
    status       TEXT NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL
                 CHECK (total_amount >= 0)
);
RESET ROLE;

-- Grant connection and schema usage only when needed.
GRANT CONNECT ON DATABASE shopdb TO shop_runtime, shop_readonly;
GRANT USAGE ON SCHEMA app TO shop_runtime, shop_readonly;

-- API may only read columns needed for the use case.
GRANT SELECT (id, tenant_id, customer_id, status, total_amount)
    ON app.orders TO shop_runtime;

-- Only allowed to insert/update predefined columns.
GRANT INSERT (tenant_id, customer_id, status, total_amount)
    ON app.orders TO shop_runtime;
GRANT UPDATE (status)
    ON app.orders TO shop_runtime;

-- Sample reporting job only needs to read ID/status.
GRANT SELECT (id, status)
    ON app.orders TO shop_readonly;
~~~

**Explanation:**

- `shop_owner` owns the table but does not allow direct login connections. A migration pipeline granted appropriate administrative privileges can create tables under that owner; `SET ROLE` succeeds only when the executor is permitted to switch to that role.
- `shop_runtime` does not own the table and cannot alter the schema, delete rows, or update `tenant_id`.
- `shop_readonly` cannot write. Column-level grants reduce the access surface, though you still need to account for effects from **views, functions, inherited roles**, and other grants.
- `GRANT CONNECT` does not guarantee the role will successfully log in: PostgreSQL also has **connection authentication configuration** (such as `pg_hba.conf` in self-managed deployments or managed DB mechanisms) and matching credentials.
- Column-level privileges in the example do not yet solve **per-row** authorization. Application scoping or RLS is required.

### Table, Schema, and Database Privileges Are Distinct

A role with `GRANT SELECT ON app.orders` still needs appropriate schema usage permission. `CONNECT` on the database does not implicitly allow reading tables. Conversely, `USAGE ON SCHEMA app` does not mean permission to SELECT every table in the schema.

In particular, inspect the default privileges of the existing environment: a role may inherit privileges via `PUBLIC` or another role membership. For example, tightening default `CONNECT` from `PUBLIC` requires evaluating the impact on existing clients before running `REVOKE`. Do not run mass revoke statements in production without a recovery plan.

## 6. Privileges on New Objects: Avoiding Privilege Drift

A common operational mistake is granting permissions on existing tables, then creating a new table that the application cannot access — or conversely, accidentally granting too broadly via wildcards.

PostgreSQL provides **default privileges** for objects created **in the future** by a specified role. For example:

~~~sql
-- Run by a role permitted to alter default privileges
-- of shop_owner; applies when shop_owner creates new tables in app.
ALTER DEFAULT PRIVILEGES FOR ROLE shop_owner IN SCHEMA app
    GRANT SELECT ON TABLES TO shop_readonly;
~~~

What you need to understand:

- The command affects only **tables created later** by `shop_owner` in the specified schema; it does not retroactively change grants on existing tables.
- If migrations run under a **different object-creating role**, default privileges configured for `shop_owner` may not apply.
- Granting SELECT on **every new table** can be too broad for sensitive data. In environments requiring strict least privilege, you may choose explicit grants in each migration instead of wildcard defaults.
- Privileges for sequences, functions, types, and views do not always match table privileges. For instance, when using `SERIAL`/sequences directly, separate sequence privileges may be needed; `IDENTITY` has different semantics.

Auditing privileges after migrations should be part of the deployment checklist, not a one-time setup step.

## 7. Application-Layer Authorization: Resource Ownership, RBAC, and ABAC

Database roles protect the **application's** operational scope, whereas use cases must protect the **user's** operational scope.

Common models:

- **RBAC (Role-Based Access Control):** roles such as `CUSTOMER`, `SUPPORT`, `ADMIN` are permitted to perform a set of actions.
- **ABAC (Attribute-Based Access Control):** permissions depend on attributes of the principal, resource, and context, such as tenant, ownership relationship, order status, or assigned support team.
- **Object-level authorization:** checking permissions against the specific requested resource ID.
- **Policy-based authorization:** centralizing rules in a policy service/module rather than scattering them across controllers and repositories.

Policy example:

~~~text
ALLOW viewOrder(principal, order)
  IF principal.tenantId == order.tenantId
  AND (
      principal.customerId == order.customerId
      OR principal.hasPermission("orders:support:read")
         AND principal.isAssignedTo(order)
  )
~~~

A `SUPPORT` role name alone is not enough: support staff may only be allowed to view orders within their assigned scope. `ADMIN` also does not necessarily have permission to access customer data across tenants or unapproved sensitive data.

### Avoiding IDOR/BOLA Vulnerabilities

A dangerous mistake:

~~~java
// Wrong if the user can freely supply orderId without an authorization check.
Order order = orders.findById(request.orderId());
return toDto(order);
~~~

Repository contracts should allow authorization scope to travel with the query, for example:

~~~java
public interface OrderReadPort {
    Optional<OrderSummary> findVisibleForCustomer(
            long tenantId, long customerId, long orderId);
}
~~~

An appropriate JDBC query:

~~~sql
SELECT id, status, total_amount
FROM app.orders
WHERE id = :orderId
  AND tenant_id = :authenticatedTenantId
  AND customer_id = :authenticatedCustomerId;
~~~

`authenticatedTenantId` and `authenticatedCustomerId` **must come from the authenticated/authorized principal**, never trusting `tenantId` or `customerId` fields directly from the request body.

If no record is found due to **non-existence** or **insufficient permissions**, the API may choose to return `404` to limit leaking resource existence, or `403` depending on product policy. The HTTP status code choice does not replace the permission check. Be consistent and avoid letting response bodies accidentally disclose information.

## 8. Protecting the Write Path: Do Not Check Permissions Only on Reads

Authorization must apply across **SELECT, INSERT, UPDATE, DELETE, and business actions**. For example, a user may read their own order but lack permission to cancel a shipped order:

~~~text
customer A
  can view A's order 123
  can change address when status is PENDING
  cannot change address when status is SHIPPED
  cannot transition order 123 to REFUNDED by sending an arbitrary status
~~~

The application service should verify:

1. Does the principal have permission to perform this **action type**?
2. Which tenant/customer does the resource belong to, and is it within the permitted scope?
3. Does the business state allow the action?
4. Does the DB write protect against a **race** between reading and updating?

Example of a conditional update:

~~~sql
UPDATE app.orders
SET status = 'CANCELLED'
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND customer_id = :customerId
  AND status = 'PENDING';
~~~

Check the affected row count: `1` means a matching row was updated at write time; `0` means no row matched, possibly because it does not exist, permissions are lacking, or the status already changed. Never report success when 0 rows were updated. If multiple columns/aggregates participate in an invariant, use transactions, optimistic locking, or an appropriate coordination mechanism.

**Authorization and consistency are connected:** checking ownership in one query and then writing by ID in another query **can** create a vulnerability if ownership/state can change between the two steps. Put essential invariants directly into the write statement or a transaction with appropriate locking/versioning.

## 9. Row-Level Security in PostgreSQL

**Row-Level Security (RLS)** allows PostgreSQL to enforce row-level policies when a role accesses a table. It is a useful additional defense layer in multi-tenant systems; it does not completely replace application authentication and authorization.

Assume `app.orders` has `tenant_id` and role `shop_runtime` does **not** own the table, is not a superuser, and does not have `BYPASSRLS`. An illustrative policy using a tenant ID set in the transaction:

~~~sql
-- Run by a role with permission to alter table/policies.
ALTER TABLE app.orders ENABLE ROW LEVEL SECURITY;

-- Force policy enforcement on table owner in appropriate cases;
-- superusers and BYPASSRLS roles still have special exceptions.
ALTER TABLE app.orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_select_tenant
ON app.orders
FOR SELECT
TO shop_runtime
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::BIGINT
);

CREATE POLICY orders_insert_tenant
ON app.orders
FOR INSERT
TO shop_runtime
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::BIGINT
);

CREATE POLICY orders_update_tenant
ON app.orders
FOR UPDATE
TO shop_runtime
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::BIGINT
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::BIGINT
);
~~~

**Meaning:**

- `USING` restricts which rows can be read or selected for UPDATE under the corresponding policy.
- `WITH CHECK` validates the **new row state** on INSERT/UPDATE. If updating `tenant_id` is allowed without a proper condition, data can be improperly moved across tenants.
- When `app.tenant_id` is not set, the expression returns `NULL`, the comparison does not evaluate to true, and unauthorized rows are filtered out or writes are rejected per policy.
- If `app.tenant_id` contains text that cannot be cast to BIGINT, the query may fail; the application layer must validate input beforehand.
- If additional policies are used, you must understand **how PostgreSQL combines multiple permissive/restrictive policies**. Adding a broad policy can accidentally widen access scope.
- Because the policies above apply only to `shop_runtime`, `shop_readonly` **will not automatically see any rows** once RLS is enabled; reporting needs a separately reviewed read policy or another controlled access model.

**Important:** RLS does not itself grant table privileges. The role still needs appropriate `GRANT`s. Conversely, `GRANT SELECT` does not disable policies applied to the role.

### RLS Limitations to Know

1. **Superusers and roles with `BYPASSRLS`** can bypass policies. Table owners also typically bypass unless `FORCE ROW LEVEL SECURITY` is enabled; verify exact semantics/exceptions for your PostgreSQL version.
2. A policy relying on a **custom session variable** such as `app.tenant_id` is safe only when the path that sets the variable belongs to **trusted application code**. Any SQL role capable of executing arbitrary SQL can set custom variables itself; therefore **do not treat an app-set GUC value as a hard boundary against SQL injection capable of arbitrary SQL execution or a compromised service**.
3. If you need **strong tenant isolation even against a compromised DB principal**, consider separate principals/roles or databases per tenant, controlled IAM/database role bindings, or a tenant identification mechanism not arbitrarily mutable by the querying principal.
4. `SECURITY DEFINER` functions, views, and indirect access mechanisms may have different privilege execution rules; audit them when introducing them into the system.
5. Policies do not replace domain constraints, database constraints, and transactions. They handle row access control, not lost updates or double spends.

## 10. JDBC and Connection Pools: Tenant Context Must Be Bound to the Transaction

When using a connection pool, the same physical connection can sequentially serve requests for tenant A and then tenant B. If a session variable is set once and forgotten without resetting, tenant B risks inheriting A's context.

With PostgreSQL, you can use `set_config(..., true)` to set a parameter **scoped to the current transaction**, matching the intent of `SET LOCAL`. Java example:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class TenantOrderReader {
    private final DataSource dataSource;

    public TenantOrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    // tenantId and orderId have already been authenticated/verified in the use case;
    // shown only to illustrate binding context to a transaction.
    public Optional<String> findStatus(
            long authenticatedTenantId, long orderId) throws SQLException {
        if (authenticatedTenantId <= 0 || orderId <= 0) {
            throw new IllegalArgumentException("Invalid ID");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                // Set transaction-local GUC after starting the transaction.
                try (PreparedStatement ps = connection.prepareStatement(
                        "SELECT set_config('app.tenant_id', ?, true)")) {
                    ps.setString(1, Long.toString(authenticatedTenantId));
                    try (ResultSet ignored = ps.executeQuery()) {
                        ignored.next();
                    }
                }

                Optional<String> result;
                try (PreparedStatement ps = connection.prepareStatement(
                        "SELECT status FROM app.orders " +
                        "WHERE id = ? AND tenant_id = ?")) {
                    ps.setLong(1, orderId);
                    ps.setLong(2, authenticatedTenantId);
                    try (ResultSet rs = ps.executeQuery()) {
                        result = rs.next()
                                ? Optional.ofNullable(rs.getString(1))
                                : Optional.empty();
                    }
                }

                connection.commit();
                return result;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
~~~

This snippet is a **plain JDBC example**, assuming the runtime role is genuinely subject to RLS and all protected queries execute within the transaction where the variable was set. `try-with-resources` returns the connection to the pool afterward; scoping the parameter to the transaction reduces the risk of leaking context after commit/rollback.

Common pitfalls:

- **Autocommit:** if you set a transaction-local variable in an autocommit statement and then run SELECT in another statement, the context may have already expired. You must explicitly define the transaction boundary.
- **Pool reuse:** avoid session-wide `SET app.tenant_id = ...` without a verified reset mechanism; rollback does not automatically reset every session-level setting.
- **Async/reactive:** do not pass transaction context across threads or sessions without a proper framework-supported context propagation mechanism.
- **Spring transactions:** adapters must use the connection bound by the transaction manager; manually calling `DataSource.getConnection()` and managing commits separately can bypass the use case's transaction.
- **RLS + application:** keep `tenant_id = ?` in critical queries to clarify intent, optimize queries, and reduce the impact of misconfiguration; do not treat an application-set GUC variable as an unforgeable policy.
- **Failure outcomes:** if the connection drops right at commit of a write command, handle the uncertain outcome; calling rollback in a catch block does not prove data was not committed.

## 11. Database Connection Authentication: Passwords, Certificates, and IAM

Connection authentication mechanisms have different threat models and lifecycles:

| Mechanism | How it works | Points to watch |
| --- | --- | --- |
| **Username/password** | Database verifies a secret tied to the login | Storage, rotation, algorithm/DB config strength |
| **Client certificate / mTLS** | Verifies client identity via certificate | CA trust, identity mapping, expiry/revocation |
| **Managed identity / IAM DB auth** | Service uses workload identity or short-lived token supported by the service | IAM policy, token lifetime, pool/refresh and role mapping |
| **OS/service identity** | Maps host/workload identity to DB per deployment mechanism | Host/pod boundary, identity spoofing, audit |

None of these mechanisms replaces `GRANT`/RLS. For example, IAM confirms the "order-service" workload may connect, but the DB role must still have least-privilege permissions on tables. Short-lived tokens reduce risk compared to static passwords, but do not by themselves handle accounts with long-lived open sessions.

### Protecting Credentials

- Prefer a **secret manager** or platform-supported workload identity; never hardcode passwords/URIs containing secrets in source code, committed config files, or unit test logs.
- Restrict which principals can **read secrets**, not just DB write permissions; different services should not fetch each other's credentials.
- Separate credentials for **dev, staging, and production**. Avoid copying production passwords onto personal laptops.
- Rotate and revoke credentials when personnel/workloads change, during incidents, or according to policy.
- Do not log `SQLException` messages with JDBC URLs containing credentials or dump full sensitive configs to logs.
- For passwords, configure secure database authentication methods per version/deployment, such as PostgreSQL SCRAM-SHA-256 when appropriate; avoid weak or obsolete auth methods.

If credentials leak, changing the password **without checking existing sessions, still-valid tokens/certs, and role permissions** may fail to close all access paths.

## 12. TLS and Networking: Do Not Let Security "Stop at the Firewall"

An internal connection between a Java service and a database can still traverse multiple hosts/nodes/proxies. Private networks **reduce attack surface**, but do not prove all traffic is safe if another workload/host is compromised.

Configuration guidelines:

1. Use TLS as supported by the driver and DB; properly verify the **certificate chain and hostname**.
2. With PostgreSQL JDBC, consider settings like `sslmode=verify-full` and appropriate trust roots; do not assume `sslmode=require` verifies server identity to the same extent.
3. Use firewalls/security groups/network policies so DB ports are open only to permitted services; avoid public Internet exposure without valid reason and proper controls.
4. Identify who traverses proxies/load balancers/database gateways, where TLS terminates, and which segments remain protected.
5. Treat administrative access restrictions and backup/replication channel security similarly to runtime API connections.

Example PostgreSQL JDBC URL **illustrating connection channel configuration only**, containing no credentials:

~~~text
jdbc:postgresql://db.internal.example:5432/shopdb?sslmode=verify-full
~~~

Applications should obtain URLs, trust configurations, and credentials from deployment configuration/secret managers rather than hardcoding real values. Depending on the driver, supply proper trust roots and resolve host certificates. Environment variables can also leak via process diagnostics or improper host permissions; protect them alongside other secrets.

Do not disable hostname verification, use `trustAll`, or deliberately skip certificate checks because an environment is "internal only".

## 13. SQL Injection and Authorization Are Two Complementary Barriers

SQL injection occurs when untrusted data is interpreted as **statement structure**. An anti-pattern:

~~~java
String sql = "SELECT id, status FROM app.orders WHERE id = "
        + request.getParameter("orderId");
~~~

Replace with bind parameters:

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT id, status FROM app.orders " +
        "WHERE id = ? AND tenant_id = ?")) {
    ps.setLong(1, orderId);
    ps.setLong(2, authenticatedTenantId);
    try (ResultSet rs = ps.executeQuery()) {
        // Map data to an authorized DTO.
    }
}
~~~

**Least-privilege database permissions do not replace parameterization**: if the runtime role can SELECT all orders, SQL injection can still leak data within that role's scope. Conversely, prepared statements do not replace object-level authorization: a `WHERE id=?` query with a bound ID can still return another user's order if code omits authorization checks.

You cannot bind **table names, column names, ORDER BY keywords, or sort directions** the way you bind values. If an API allows dynamic sorting, use an **allowlist** mapping API values to fixed SQL identifiers:

~~~java
String orderBy = switch (requestedSort) {
    case "createdAt" -> "created_at";
    case "total" -> "total_amount";
    default -> throw new IllegalArgumentException("Sort not allowed");
};
// Interpolate ONLY controlled fixed identifiers; bind all values.
~~~

Do not grant `CREATE FUNCTION`, `TRIGGER`, `EXECUTE`, or broad DDL to runtime just to "be able to run any query". These privileges can open paths to execute logic or access data indirectly outside the intended scope.

## 14. Views, Functions, Stored Procedures, and Indirect Privileges

Table privileges are not the whole picture. A database also has **views, functions, procedures, triggers, and extensions**, each of which can execute under different privilege contexts.

For example, a reporting role does not need to read all customer data. An owner-managed view can return aggregations:

~~~sql
-- DDL run by an appropriate owner.
CREATE VIEW app.order_status_counts AS
SELECT tenant_id, status, COUNT(*) AS order_count
FROM app.orders
GROUP BY tenant_id, status;

GRANT SELECT ON app.order_status_counts TO shop_readonly;
~~~

**Warning:** views are not automatically a secure tenant boundary. Privileges and RLS behavior through a view depend on **owner/caller semantics and view attributes** in your PostgreSQL version. In common configurations, views may run with the owner's privileges; when the owner can bypass RLS, view users may see more data than expected. If using views to enforce tenant isolation, verify roles, PostgreSQL version, `security_invoker` mode if supported, and actual policies via integration tests. Conversely, if the owner is subject to `FORCE ROW LEVEL SECURITY` without an appropriate policy, the view may return no data.

For functions:

- `SECURITY INVOKER` and `SECURITY DEFINER` have different privilege semantics.
- `SECURITY DEFINER` functions run with the owner's privileges, so restrict `EXECUTE`, lock down `search_path`, avoid dynamic SQL from untrusted input, and audit carefully.
- Do not assume every new function is admin-only: PostgreSQL has **default function execution privileges** that must be reviewed and narrowed per policy.
- Triggers can write to other tables; the application role does not see that write path from the individual SQL statement. Side-effect paths must be included in privilege and transaction reviews.

If database functions are not needed, do not create complex authorization layers inside functions just to avoid an explicit permission check in the application service.

## 15. Separating Runtime, Migration, Batch, and Human Operators

Using one credential across all environments/roles is a major risk:

~~~text
API runtime ----\
Migration job ----> single database account with owner privileges
BI dashboard ----/
Developer shell --/
~~~

When one workload is compromised, the attacker inherits every privilege held by the shared account. Audits also struggle to answer **who executed a command**.

Separate them into:

~~~mermaid
flowchart LR
    A[API runtime] --> B[shop_runtime: minimal DML]
    C[Report worker] --> D[shop_readonly: restricted SELECT]
    E[Migration pipeline] --> F[shop_migrator / owner privileges]
    G[Operator via approval] --> H[Supervised admin role]
    B --> I[(Database)]
    D --> I
    F --> I
    H --> I
~~~

Operational principles:

1. Migration/DDL runs only via an **authorized pipeline or process**, never through an HTTP endpoint.
2. Backfill jobs need table/column privileges suited to their task; do not default to superuser because data volume is large.
3. Reporting tools do not need `INSERT` or `DELETE`; PII read access must be based on genuine need.
4. Emergency "break-glass" access should be granted under control, audited, and revoked per procedure.
5. Permission to read backups/snapshots is a **data access path** requiring protection equivalent to the database itself.

For owner and migration roles, separating administrative rights does not mean blocking operations: policy can allow **temporary** elevation through a clearly controlled path rather than granting permanent owner rights to every pod.

## 16. Credential Rotation and Connection Pools

A Java service typically holds pooled connections for many minutes or longer. When credentials change, two states exist:

- **New connections:** must authenticate with valid credentials/tokens.
- **Existing connections:** depending on the DB/auth mechanism, changing a password may **not automatically terminate already authenticated sessions**.

A practical rotation procedure needs to:

1. Issue new credentials or update identity mappings per policy.
2. Configure new connections to use the new secret/token; ensure the app and pool actually reload.
3. Create/drain/recycle old connections in a controlled manner without cutting transactions mid-flight.
4. Revoke old credentials and handle old sessions according to risk and policy, not merely by updating environment variables.
5. Check infrequent jobs, migrations, backups, and auxiliary services that might still use old credentials.
6. Monitor failed authentications, pool creation errors, connection churn, and incident logs.

**With short-lived IAM tokens**, never fetch a single token at startup and reuse it forever to open new connections: when the token expires, the pool needs a valid token when opening new connections. Integration details depend on the driver/SDK, DataSource, and cloud mechanism; do not roll your own token cache without understanding concurrency/expiry.

Successful secret rotation must be **tested with a new connection** and verified against granted permissions, not merely confirmed by the secret manager reporting "updated".

## 17. Observing Permissions: Audits, Logs, and Anomaly Signals

Even a least-privilege system needs visibility into access events:

| Signal group | What to monitor | Notes |
| --- | --- | --- |
| Authentication failures | Wrong credentials, nonexistent user/role, expired token | Never log passwords/tokens |
| Authorization denials | Permission denied errors, API policy denials | Distinguish system faults from unauthorized access |
| DDL and privilege changes | `GRANT`, `REVOKE`, role membership, schema changes | Tie to approver/change workflow |
| Data exports/bulk reads | Abnormal result volumes, full table scans from unexpected accounts | Baseline by workload, not just individual SELECTs |
| Tenant-scope violations | Queries rejected by policy or cross-tenant attempts caught by app | Avoid logging PII inside rejected payloads |
| Credential changes | Rotation, revocation, logins from different workloads | Watch lingering sessions |
| Backup access | Who reads/downloads snapshots, bucket policy changes | Backups may contain all data |

PostgreSQL has logging and audit tools/extensions depending on the environment. Not every read/write operation is recorded into a detailed audit trail **by default**. Define log contents, retention, log read permissions, protection against tampering/deletion, and performance impact.

For queries containing personal data, **do not** enable raw parameter logging or full response dumps just to investigate bugs. Use correlation IDs/trace IDs and structured audit events storing the minimum appropriate evidence.

### Do Not Use HTTP Success Rate as a Security Metric

An API can return HTTP 200 continuously while still leaking another tenant's data. Monitor **counts of policy denials, blocked cross-tenant accesses, privilege drift, and security regression tests**, and establish an investigation workflow for anomalous access behavior.

## 18. Non-Relational Stores and Storage Services Also Have Access Models

Not every data store uses SQL `GRANT` or PostgreSQL RLS. Learn the **specific access control model of each product**:

| Technology | Common mechanisms | Boundaries to verify |
| --- | --- | --- |
| MongoDB | Database roles, privileges per database/collection, authentication/TLS | Does the service role need write access to every collection? Where is tenant scope checked in filters? |
| Redis | ACL users, command categories, key patterns, TLS depending on deployment | Is the cache user blocked from `FLUSHALL`/unnecessary commands? Key prefixes alone do not isolate tenants |
| Cassandra | Roles/authentication, GRANT per keyspace/table | Who can SELECT/MODIFY which tables/partitions, is cluster access secured? |
| Neo4j | Authentication, role privileges by graph/database and operation | Can traversal queries reach data outside the user's scope? |
| OpenSearch/Elasticsearch | User/role/index privileges, document/field-level security depending on product/version/tier | Do search indexes contain PII or cross-tenant data? |
| Object storage (S3-compatible) | IAM, bucket policy, object policy/ACL depending on system, encryption | Who can list/get/put/delete objects? How long are presigned URLs valid? |

Common principles:

- **Each service has its own identity**, avoiding shared administrative accounts.
- **Restrict commands and resources**, not just TCP connectivity.
- **Objects may hold multi-tenant data**; scope queries, keys, buckets/prefixes, and policies appropriately.
- **Backups, CDC, indexers, and consumers** are also principals requiring dedicated permissions.
- **SDKs/drivers must verify server TLS** according to product capabilities.

For example, a Redis key `tenant:501:cart:42` is not proof of tenant isolation if the Redis role can read `tenant:*` and the application can be tricked into constructing arbitrary keys. ACL command/key patterns together with application authorization checks still need to be configured and tested.

## 19. Data Leaks Through Caches, Exports, and Backups

Not all data access flows through the primary repository. Data can leak via side paths:

~~~text
Database -> Redis cache -> API
         -> search index -> search API
         -> analytics/report -> CSV export
         -> backup/snapshot -> object storage
         -> logs/traces -> observability platform
~~~

Every copy should have:

- A **data owner** and justification for existing.
- **Access permissions** restricted to operational need.
- **Encryption in transit/at rest** per policy and target system.
- **Retention**, deletion/update mechanisms, and reconciliation workflows.
- **Audit** of who accesses or exports the data.

For instance, an API enforces RLS in PostgreSQL yet caches every `OrderDTO` under a cache key containing only `orderId`, then returns cached entries to any user who knows the ID. On a cache hit, database RLS **is not invoked**, so **application authorization must still run before fetching/returning cached data** and cache keys must include proper context.

Similarly, if CSV export uses `shop_readonly` and that role can read the whole table, database privileges alone will not prevent accidentally exporting personal data. Both the report query scope and who can download the file must be restricted.

## 20. Classifying Access Errors and Operating Safely

Do not map every DB error to "not found" or retry indefinitely:

| Situation | Interpretation | Recommended action |
| --- | --- | --- |
| PostgreSQL SQLSTATE `28P01` | Password authentication failed | Check secret/rotation/auth config; do not hammer with retries |
| SQLSTATE `42501` | Insufficient privilege | Check GRANT, schema/RLS/roles; do not grant superuser as a quick fix |
| RLS query returns 0 rows | May not exist or filtered by policy | Map per API policy, do not assume definitively deleted |
| Role lacks `USAGE ON SCHEMA` | Cannot access objects despite table grant | Check schema grants and role inheritance |
| TLS certificate/hostname error | Cannot verify endpoint securely | Fix trust chain/endpoint, do not disable verification |
| Credential expired when opening connection | Token/pool refresh misconfigured | Recreate connections with valid credentials and monitor |
| Database connection timeout | Connectivity/load failure, not necessarily permission denied | Monitor pool/network/DB, bounded retry if appropriate |
| Cross-tenant access denied | Policy working or client accessed out of scope | Controlled audit, do not disclose data |

Exact SQLSTATEs depend on the error type and PostgreSQL/driver; the table illustrates common codes. Do not parse full English exception strings to make privilege decisions or return errors. JDBC exposes `SQLException.getSQLState()`, and you should **preserve cause and correlation info** to aid investigation.

If an application role lacks permissions due to a new migration, the fix is to identify the **exact object and operation** and add the minimal grant in a reviewed migration. Never recover production by running an unreviewed `GRANT ALL ON ALL TABLES`.

## 21. Matrix Testing Authentication and Authorization

Security testing does not merely verify that valid customers can read data. **Denied** tests prove the guardrails actually enforce boundaries.

| Scenario | Expected outcome to verify |
| --- | --- |
| Missing token / expired token | API rejects before exposing data |
| Valid token for tenant A, viewing tenant B order | Returns no data / performs no write |
| Customer A viewing another order in same tenant | Denied without business permission |
| User with support role but unassigned | Cannot read out-of-scope orders |
| Read-only user sends UPDATE/DELETE | Rejected at API/use case |
| Runtime DB role attempts `ALTER TABLE` or `DROP TABLE` | DB rejects due to missing DDL privilege |
| Readonly DB role attempts INSERT/UPDATE | DB rejects |
| Runtime role attempts to read ungranted column | DB rejects unless indirect path allows |
| RLS without tenant context | Query sees no unauthorized rows or fails closed |
| RLS tenant A and tenant B | Sees only rows for matching tenant in test environment |
| Pool reuses connection after tenant A | Does not carry A's context into request B |
| Input contains SQL special characters | Bind parameter does not alter query structure |
| Cache hit holds another tenant's data | Still rejected by application authorization |
| Old credential after rotation | New connections blocked per policy; old sessions handled per plan |
| Backup/export account out of scope | Cannot access sensitive data |

### Integration Testing on PostgreSQL

1. Create two test tenants and corresponding orders using a setup role.
2. Connect using the **actual runtime role** in the test environment, not owner/superuser.
3. Enable RLS and run the same SQL under tenant contexts A and B, verifying result sets and affected rows.
4. Attempt `UPDATE` with the readonly role and `ALTER TABLE` with the runtime role, confirming rejection.
5. Use a pool for two consecutive requests from different tenants, **requiring transaction-local context**, and verify zero data leakage.
6. Test read queries, update queries, cache paths, and exports rather than only a single controller.

In particular, an RLS test executed as the **table owner** or superuser can give false confidence due to bypass rules. Always run tests using the exact principal that the production service uses.

### Post-Migration Privilege Testing

When adding tables, views, or functions, run a verification suite checking grants/role memberships **against the migrated schema**. Testing only current production state can miss an upgrade that accidentally opens new permissions or breaks service access on the next rollout.

## 22. Exercise: Designing Access Control for an E-Commerce Platform

Suppose a system has three consumer groups:

- `Order API`: creates orders, reads customer orders, and transitions statuses per use case.
- `Reporting Service`: computes order counts/total revenue per tenant, without needing shipping addresses or phone numbers.
- `Migration Worker`: adds a `tax_amount` column and backfills historical data.

The database has table `orders(id, tenant_id, customer_id, status, total_amount, phone, shipping_address, tax_amount)`. Two tenants A/B share one PostgreSQL cluster. The API uses a connection pool.

**Solve:**

1. Design at least three database roles. Which needs DDL, which needs only SELECT, and which may UPDATE?
2. Should `Reporting Service` receive `GRANT SELECT ON orders` for all columns? Propose an appropriate view or query/column grants.
3. The API has authenticated a customer in tenant A. What query prevents accidentally reading tenant B's orders or another customer's orders in the same tenant?
4. If using PostgreSQL RLS with `app.tenant_id`, what scope must setting the variable on a pooled connection have? Why?
5. Does RLS based on an app-set tenant variable stop a SQL injection that can execute arbitrary `set_config` calls under the same DB role?
6. Runtime uses the migration worker's credentials for deployment convenience. What is the biggest risk?
7. When rotating passwords while the pool still holds old connections, what needs to be checked?
8. Which **denied** integration tests are mandatory before deployment?

**Suggested solution:**

- Separate `order_runtime`, `report_readonly`, and `schema_migrator`, plus a `NOLOGIN` owner role if appropriate. Only migrator/owner may execute DDL through an approved workflow.
- Reporting reads a projection/view or minimal columns; do not grant SELECT on phone/address if reports do not need them.
- Scope queries by **authenticated tenant/customer**, e.g. `WHERE tenant_id = ? AND customer_id = ? AND id = ?`; enforce business rules in the use case.
- Use `SET LOCAL` or `set_config(..., true)` **within the same transaction** as the query; prevent leaking tenant context across reused connections.
- GUC variables can be modified by SQL running under that role, so they are not a hard boundary against arbitrary SQL injection or service compromise. Parameterization, app authorization, least privilege, and appropriate DB isolation remain mandatory.
- Migration credentials can alter schemas/delete data; compromise causes far broader damage than runtime privileges.
- Rotation must handle new/old connections, token expiry, secret loading, session revocation per policy, and authentication error monitoring.
- Test cross-tenant SELECT/UPDATE, cross-customer access, readonly write, runtime DDL, SQL injection, pool reuse, cache/export paths, and post-migration grants.

## 23. Checklist Before Allowing a Java Service to Access a Data Store

1. **Identities:** know the principals for users, services, migrations, reports, and backups; no shared un-audited credentials.
2. **Authentication:** validate tokens/identities at the API and connection credentials at the database, with expiration/rotation.
3. **Privilege scope:** define required tables/columns/functions and actions; never grant owner/superuser to runtime.
4. **Object authorization:** every read/write operation checks tenant, resource ownership, and business state.
5. **RLS:** if used, verify policies, owner bypass, role grants, source of tenant context, and test with the real runtime role.
6. **Connection pool:** transaction-local context/cleanup prevents cross-request leaks; connections return properly scoped.
7. **Queries:** bind all values, allowlist identifiers, never concatenate SQL/CQL/JSON/Cypher from untrusted input.
8. **Transport:** TLS with server verification, restricted network access, and clear proxy/replica policies.
9. **Secrets:** secrets/workload identities are protected, kept out of repos/logs, with rotation/revocation plans.
10. **Indirect privileges:** audit views, functions, SECURITY DEFINER, role inheritance, default grants, and export paths.
11. **Copies:** caches, search indexes, CDC, reports, backups, and object storage each have access/retention policies.
12. **Sensitive data:** return only needed fields; encryption/retention/logging follow policy.
13. **Monitoring:** audit authentication, authorization, privilege changes, and anomalous access events.
14. **Testing:** always include negative tests and cross-tenant tests on a DB with production-like roles/schemas.
15. **Recovery:** have clear runbooks for rotating credentials, revoking sessions, fixing misconfigured policies/grants, and reconciling data.

**Conclusion:** persistence security does not stop at connecting successfully with a username/password. **Authentication** establishes trusted identities at each layer; **authorization** constrains actions and data scope; **transactions, constraints, and concurrency control** keep valid operations correct under parallel requests. In Java, a sustainable design uses service identities and least-privilege roles, enforces resource authorization in application services, configures database privileges/RLS per threat model, protects credentials/connections, and verifies everything with denied-access tests before deployment.
