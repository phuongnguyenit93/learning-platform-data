# Principle of Least Privilege for Application Accounts

In the **Data Safety** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, protecting data is not just encrypting connections or avoiding SQL injection. Every Java application logs into the database management system using **an identity with specific privileges**. If that identity is granted overly broad privileges, a programming bug, leaked credential, or SQL injection point can turn into dropping tables, modifying data outside business scope, reading sensitive information, or altering database structure.

The **principle of least privilege** requires that every identity have only **the permissions it needs, on the objects it needs, for the time it needs** to perform approved tasks. This applies to API runtime accounts, batch jobs, consumers, migration tools, reporting, backups, and operations.

This lesson focuses on the Java persistence boundary: identifying genuinely needed privileges, distinguishing application authorization from database privileges, applying `GRANT`/`REVOKE` with PostgreSQL examples, managing secrets and connection pools, protecting multi-tenant data, testing privileges in CI, and preventing unintended privilege escalation.

## 1. Why Is a Database Account a Security Boundary?

Suppose an order service uses an account that can:

- `SELECT`, `INSERT`, `UPDATE`, `DELETE` on every table of every service.
- `CREATE`, `ALTER`, `DROP` objects in the schema.
- Read tables containing payment tokens and internal data.
- Use administrative privileges or bypass row-level security.

On the happy path, the Java code may run only a few valid business SQL statements. But if an endpoint has SQL injection, a library suffers remote code execution, or credentials leak, an attacker can use **all privileges of the account**, not just the SQL statements the developer intended to run.

If the API account can only read required columns and update `orders.status`, the database can reject many actions outside the service's responsibilities. This restriction **reduces the blast radius** when another defense layer fails.

```text
HTTP / Message
      |
      v
Java Application Service
(authentication, authorization, domain policy)
      |
      v
JDBC / JPA / Connection Pool
      |
      v
DB role: shop_api
   SELECT  shop.orders             -> allowed per GRANT/RLS
   UPDATE  shop.orders.status      -> allowed per GRANT/RLS
   DELETE  shop.orders             -> denied
   SELECT  billing.payment_tokens  -> denied
   ALTER   shop.orders             -> denied
      |
      v
Database: transactions, WAL, backups
```

**Least privilege is defense in depth**, not a substitute for authentication, business authorization, query parameterization, transactions, backups, or monitoring. An account can still cause harm using its legitimate privileges: `UPDATE status` can still be abused to bulk-change statuses if ownership checks and business conditions are missing.

## 2. Distinguishing Authentication, Database Authorization, and Business Authorization

| Concept | Question | Example |
| --- | --- | --- |
| **Authentication** | Which identity does the connection represent? | PostgreSQL driver authenticates role `shop_api`. |
| **Database authorization** | What can that identity do on which objects? | `shop_api` may `SELECT shop.orders`, not `DELETE`. |
| **Business authorization** | What can the end user do with which records? | Customer A may only view A's orders. |
| **Data governance** | Who approves, monitors, retains, and recovers data? | Rules for accessing sensitive info, audits, backups. |

Applications using a connection pool typically serve many end users through **the same database role**. PostgreSQL knows `current_user = shop_api` but **does not automatically know which customer sent the HTTP request**, unless the architecture passes a trusted context or uses a mechanism to distinguish identities at the DB.

Never assume that because a role has `SELECT`, every user is allowed to read every row. Database privileges define the **maximum capability of the process**, while business authorization restricts **who can exercise that capability and on which data**.

## 3. Building a Role-to-Task Privilege Matrix

A good privilege matrix answers four questions:

1. **Who?** API runtime, worker, reporting, migrator, backup, operations.
2. **On what?** Database, schema, table, column, sequence, function, view.
3. **Allowed to do what?** `CONNECT`, `USAGE`, `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `EXECUTE`, `CREATE`, ownership, and admin attributes.
4. **When/in what scope?** Production or staging, tenant, deployment version, maintenance window, temporary access.

Example for an e-commerce system:

| Identity | Legitimate need | Typical privileges to consider | Privileges to avoid |
| --- | --- | --- | --- |
| `shop_api` | Read, create, transition order status. | DML on specific tables/columns; RLS if needed. | DDL, owner, access to other schemas. |
| `shop_consumer` | Process events, inbox/outbox. | DML on granted coordination tables. | Modifying data outside the service. |
| `shop_report` | View approved aggregations. | `SELECT` on reporting views/projections. | Writing orders, reading raw sensitive data. |
| `shop_migrator` | Create/alter schemas on deploy. | DDL in the right environment via workflow. | Long-lived API runtime credential. |
| `backup_agent` | Back up/test restores. | Privileges specific to the tool and DBMS. | Full-access account if unnecessary. |
| Emergency account | Incident remediation with approval. | Elevated **temporary** access, audited. | Permanent shared usage. |

Not every project needs dozens of roles; separation should be proportional to risk and operational cost. However, **sharing a single full-privilege account across every service** signals missing boundaries.

## 4. PostgreSQL: Roles, Ownership, PUBLIC, and Inherited Privileges

PostgreSQL uses **roles** to manage identities and privileges. A role can have `LOGIN` to act as a connection identity, or `NOLOGIN` to group privileges and own objects.

Key concepts:

- **Object owner:** the owner has control and modification rights over the object; runtime accounts should not own business schemas/tables.
- **GRANT/REVOKE:** grants or revokes privileges on supported object types.
- **Role membership/inheritance:** effective privileges can come from other roles, depending on inheritance settings and `SET ROLE` capability.
- **PUBLIC:** a special group including all roles; privileges granted to `PUBLIC` can make a `REVOKE` targeting only a specific role insufficient.
- **SUPERUSER, CREATEDB, CREATEROLE, REPLICATION, BYPASSRLS:** privileges/attributes unsuitable for normal runtime accounts.

Database, schema, and table privileges are **separate layers**:

| Privilege | General meaning | Does not equate to |
| --- | --- | --- |
| `CONNECT ON DATABASE` | Allows connecting to the database subject to other controls. | Permission to read all tables. |
| `USAGE ON SCHEMA` | Allows referencing objects in the schema per object grants. | `SELECT` permission on every table. |
| `CREATE ON SCHEMA` | Allows creating objects in the schema. | Permission needed by a normal CRUD API. |
| `SELECT ON TABLE` | Allows reading the table or granted columns. | `UPDATE` permission or reading other tables. |
| `UPDATE (column)` | Allows modifying specific columns. | Modifying all columns or all rows regardless of business policy. |
| `EXECUTE ON FUNCTION` | Allows calling a function. | Guaranteeing the function only reads data. |

In PostgreSQL, ownership typically cannot simply be "revoked" like a `GRANT` from the owner itself. You must **avoid making runtime the owner from the beginning**.

## 5. Separating Migration Accounts from Runtime Accounts

A common design is: a non-login schema owner, a migration runner able to run DDL when needed, and an application principal with only required DML rights.

```text
CI/CD migration:
    shop_migrator (LOGIN)
          |
       SET ROLE
          v
    shop_owner (NOLOGIN)
          |
    CREATE/ALTER tables/indexes

Java service:
    shop_api (LOGIN)
          |
    SELECT/INSERT/UPDATE permitted columns
          |
    tables owned by shop_owner
```

PostgreSQL example, executed by an administrator with appropriate privileges:

```sql
CREATE ROLE shop_owner NOLOGIN;
CREATE ROLE shop_migrator LOGIN NOINHERIT;
CREATE ROLE shop_api LOGIN;
CREATE ROLE shop_report LOGIN;

GRANT shop_owner TO shop_migrator;

-- Run in target database, e.g., shopdb.
CREATE SCHEMA shop AUTHORIZATION shop_owner;

GRANT CONNECT ON DATABASE shopdb
    TO shop_migrator, shop_api, shop_report;
GRANT USAGE ON SCHEMA shop TO shop_api, shop_report;
```

The example contains no real passwords. Creating a `LOGIN` role **does not automatically provision password authentication credentials**; secrets/authentication mechanisms must be provisioned separately per platform.

**Important:** if `CONNECT` is already granted to `PUBLIC` by default or previously, the `GRANT CONNECT` lines above **do not turn the database into an exclusive whitelist**. Administrators must inventory existing privileges and consider `REVOKE CONNECT ON DATABASE shopdb FROM PUBLIC` in an impact-assessed migration, never running it casually when production databases are shared across services.

A migration can run via `shop_migrator` and switch roles before creating objects:

```sql
SET ROLE shop_owner;

CREATE TABLE shop.orders (
    id          UUID PRIMARY KEY,
    tenant_id   UUID NOT NULL,
    status      TEXT NOT NULL
                CHECK (status IN ('DRAFT', 'SUBMITTED', 'CANCELLED')),
    total_cents BIGINT NOT NULL CHECK (total_cents >= 0),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

RESET ROLE;
```

The role executing `SET ROLE` needs membership and settings compatible with the PostgreSQL version in use. **shop_api is not a member of shop_owner** and cannot switch into that role. Migrations must be reviewed/version-controlled; DDL accounts must not appear in long-lived application runtime configurations.

## 6. Granting Table and Column Privileges Instead of `GRANT ALL`

Suppose the API only needs to create and read orders, then transition valid statuses. For `shop.orders`:

```sql
-- Read only columns the API actually needs.
GRANT SELECT (id, tenant_id, status, total_cents, created_at)
ON TABLE shop.orders TO shop_api;

-- Create orders, without letting the API arbitrarily set created_at.
GRANT INSERT (id, tenant_id, status, total_cents)
ON TABLE shop.orders TO shop_api;

-- Only allowed to modify status, not amount or tenant.
GRANT UPDATE (status)
ON TABLE shop.orders TO shop_api;

-- Intentionally omit DELETE, TRUNCATE, TRIGGER, REFERENCES,
-- CREATE ON SCHEMA, ownership, or privileges on billing.*.
```

If buggy code runs `UPDATE shop.orders SET total_cents = ...`, PostgreSQL rejects it for lacking `UPDATE` privilege on that column. The role is also unable to `DELETE FROM shop.orders` or `TRUNCATE` by design.

### Privileges Needed for Expressions and `RETURNING`

Example conditional update:

```sql
UPDATE shop.orders
SET status = 'SUBMITTED'
WHERE id = :order_id AND status = 'DRAFT'
RETURNING id, status;
```

PostgreSQL also requires `SELECT` privileges on columns read in conditions/expressions or `RETURNING`. Placeholders like `:order_id` represent bound values in JDBC or SQL tools, not direct JDBC `PreparedStatement` syntax.

**Granting UPDATE on a column does not protect all business rules.** The API must still verify the caller, tenant, and state transitions; `UPDATE ... WHERE status = 'DRAFT'`, constraints, and RLS provide extra write-time guards. Do not use GRANTs as a substitute for domain policies.

## 7. Sequence, Function, and View Privileges Have Distinct Meanings

An application with sufficient table privileges can still lack permission to use a sequence or invoke an approved function. The fix is to **grant the specific missing privilege**, not elevate the role to owner.

### Sequence

```sql
CREATE SEQUENCE shop.order_number_seq;

-- When the application actually needs nextval on this sequence:
GRANT USAGE ON SEQUENCE shop.order_number_seq TO shop_api;
```

In PostgreSQL, `nextval` requires appropriate sequence privileges (`USAGE` or `UPDATE`); `currval` and `setval` have their own requirements. With identity columns or ORM-generated IDs, inspect the executed SQL before granting privileges. Do not grant `ALL ON ALL SEQUENCES IN SCHEMA shop` just because one ID fetch failed.

### Function

```sql
-- Function created and reviewed in migration.
GRANT EXECUTE ON FUNCTION shop.submit_order(uuid) TO shop_api;
```

`EXECUTE` privilege does not mean a function is harmless. A function can write data and can run with owner privileges if defined as `SECURITY DEFINER`. PostgreSQL often grants `EXECUTE` on new functions to `PUBLIC` by default unless altered. Sensitive functions require reviewing default privileges and revoking unwanted access **within the same migration transaction if feasible**, avoiding exposure windows.

### Reporting View

```sql
CREATE VIEW shop.order_status_report AS
SELECT status, COUNT(*) AS order_count
FROM shop.orders
GROUP BY status;

GRANT SELECT ON shop.order_status_report TO shop_report;
```

Views help expose a subset of data, but you must review owner/invoker privileges, RLS, and potential inference of sensitive data from small aggregates. A view does not automatically make every query or schema secure.

## 8. Default Privileges and Future Tables

A deployment error: runtime has grants on older tables, then a migration creates a new table and the API gets `permission denied`. Conversely, granting `ALL ON ALL TABLES` on every deploy can leak unreviewed new tables.

Two approaches:

1. **Explicit whitelist:** each migration grants exact table/column privileges needed by that application version. Suitable when schemas hold sensitive data or heterogeneous responsibilities.
2. **Policy-driven default privileges:** use only when a role is genuinely permitted to operate on **every future object** in that scope.

For example, if it is decided that `shop_read_all` may view every new table in schema `shop`:

```sql
CREATE ROLE shop_read_all NOLOGIN;

ALTER DEFAULT PRIVILEGES FOR ROLE shop_owner IN SCHEMA shop
    GRANT SELECT ON TABLES TO shop_read_all;

-- Do not automatically GRANT shop_read_all TO shop_api.
```

Limitations:

- Default privileges affect **future created objects**, not existing tables retroactively.
- `FOR ROLE shop_owner` applies to objects **created under `shop_owner`**; if a migration creates objects under a different role, the rule may not apply.
- `GRANT SELECT ON TABLES` on all new tables can be overly broad if a table containing secrets is later added to the schema.
- Default privileges for functions, sequences, and schemas must be reviewed separately.

When each table requires individual security review, **explicit GRANTs in migrations** are clearer and easier to audit.

## 9. Multi-Service: Why Separate DataSources by Responsibility?

An application with an API, consumer, and reporting does not necessarily need to share credentials:

```text
HTTP API       -> DataSource(shop_api)
                   READ + INSERT + UPDATE(status)

Async consumer -> DataSource(shop_consumer)
                   Inbox/outbox and required state

Reporting      -> DataSource(shop_report)
                   SELECT on report views

Migration      -> shop_migrator via separate pipeline
                   Versioned DDL
```

Separating roles ensures a dashboard bug cannot modify orders, the API cannot write directly to worker tables, and migration credentials do not exist in runtime processes.

**Trade-off:** if a business operation must write to two tables in the **same transaction**, you cannot arbitrarily split those steps across two independent datasources and expect `@Transactional` to keep them atomic. Choose boundaries compatible with your transaction mechanism or design another protocol. Least privilege must cooperate with atomicity, not break it.

## 10. Multi-Tenant: DB Privileges Do Not Replace Per-Customer Authorization

A role with `SELECT shop.orders` can technically still read rows belonging to multiple tenants. If a service is multi-tenant:

1. Obtain the tenant from a **trusted authentication context**, never blindly trusting client parameters.
2. Restrict all read/write paths by tenant; supplement with PostgreSQL **row-level security (RLS)** when appropriate for the threat model.

Scoped SQL example:

```sql
SELECT id, status, total_cents
FROM shop.orders
WHERE tenant_id = :authenticated_tenant_id
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

`:authenticated_tenant_id` is determined by the backend from the caller's permissions, not arbitrarily asserted input.

### PostgreSQL RLS Policy

An illustrative approach:

```sql
-- Run under controlled owner/migration privileges.
ALTER TABLE shop.orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY shop_orders_tenant_policy
ON shop.orders
FOR ALL TO shop_api
USING (
    tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
    tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

`USING` restricts which rows can be seen/affected per policy; `WITH CHECK` validates new values on insert/update. If `app.tenant_id` is absent, the expression matches no rows; if set to an invalid UUID string, queries may fail on cast. RLS **does not grant table privileges**: the role still needs corresponding GRANTs.

Limitations to keep in mind:

- Owners can bypass RLS by default unless `FORCE ROW LEVEL SECURITY` is configured; superusers and `BYPASSRLS` roles remain special exceptions. Runtime must not be the owner or hold those privileges.
- A role able to execute arbitrary SQL can set `app.tenant_id` itself; a policy relying solely on a variable mutable by the role itself **is not an absolute wall against SQL injection**. Parameter binding, application authorization, SQL controls, and stronger tenant isolation must be considered if the threat model demands it.
- Views, functions, other roles, and additional policies can affect actual behavior; test end-to-end.

### Tenant Context in Spring JDBC and Connection Pools

Set the tenant in a **transaction-local setting** so stale session state does not leak to subsequent requests:

```java
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class TenantOrderReader {
    public record OrderRow(UUID id, String status, long totalCents) {}
    private final JdbcTemplate jdbc;

    public TenantOrderReader(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public List<OrderRow> listForTenant(UUID authenticatedTenantId) {
        jdbc.queryForObject(
            "SELECT set_config('app.tenant_id', ?, true)",
            String.class,
            authenticatedTenantId.toString()
        );
        return jdbc.query("""
            SELECT id, status, total_cents
            FROM shop.orders
            ORDER BY created_at DESC, id DESC
            LIMIT 50
            """,
            (rs, n) -> new OrderRow(
                (UUID) rs.getObject("id"),
                rs.getString("status"),
                rs.getLong("total_cents")
            )
        );
    }
}
```

With `set_config(..., true)`, the change applies only within the current transaction; ensure both SQL calls execute on **the same connection managed by the Spring transaction manager**. The tenant ID must come from a trusted auth source. Using session-scoped `SET app.tenant_id = ...` without resetting on pool return risks **request B receiving A's tenant context**.

This RLS example is not a complete production configuration; test with the real runtime role, driver, transaction manager, batch/report paths, owner privileges, and injection scenarios.

## 11. SQL Injection and Least Privilege Are Complementary Layers

If Java concatenates user input directly into SQL, even a low-privilege role can still be exploited **within its granted permissions**.

**Avoid:**

```java
String sql = "SELECT status FROM shop.orders WHERE id = '" +
        orderIdFromRequest + "'";
// Untrusted data concatenated directly into SQL.
```

**Use JDBC PreparedStatement:**

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;

public final class JdbcOrderLookup {
    public String findStatus(Connection connection, UUID orderId)
            throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement(
                "SELECT status FROM shop.orders WHERE id = ?")) {
            statement.setObject(1, orderId);
            try (ResultSet rows = statement.executeQuery()) {
                return rows.next() ? rows.getString("status") : null;
            }
        }
    }
}
```

This code illustrates binding and **does not provide tenant authorization** unless the app enables/designs RLS or adds a tenant predicate. For identifiers such as table/column names, JDBC does not bind them via `?` as values; use an **allowlist** mapping external choices to fixed identifiers rather than inserting raw strings.

**Parameter binding prevents SQL injection** at query construction, while **least privilege reduces blast radius** if a malicious SQL execution path still arises. Neither replaces the other.

## 12. `search_path` and `SECURITY DEFINER` Can Create Escalation Paths

In PostgreSQL, an unqualified table or function name is resolved via `search_path`. If an untrusted role can create objects in a schema on the resolution path, sensitive SQL can be redirected to unintended objects.

Principles:

- Use schema-qualified identifiers such as `shop.orders` in sensitive queries.
- Do not grant `CREATE ON SCHEMA` to runtime when unnecessary.
- Review `CREATE` privileges on `public` and schemas in `search_path`.
- Limit `SECURITY DEFINER`; when used, review the owner, pin a trusted `search_path`, avoid uncontrolled dynamic SQL, and narrow `EXECUTE`.
- Do not treat a function as "read-only" just because callers invoke `SELECT function_name(...)`.

Example function skeleton needing careful review:

```sql
CREATE FUNCTION shop.read_order_count()
RETURNS BIGINT
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, shop, pg_temp
AS $func$
    SELECT COUNT(*) FROM shop.orders;
$func$;
```

If the function executes with owner privileges, callers can read aggregate results without having direct read privileges on the source table, depending on configuration. This is valid only when **deliberately designing a controlled data API**. Check RLS/owner policies and default `PUBLIC` EXECUTE grants to avoid creating an unreviewed sensitive data read path.

## 13. Runtime Accounts Must Never Run Migrations Automatically

A common mistake is using the same account that created tables during development as the production application account. It then owns the objects and can alter/drop them as owner.

A sound workflow:

1. **Provisioning:** admin creates databases, roles, schemas, authentication mechanisms, and network policies.
2. **Migration:** separate pipeline runs DDL as migrator/owner, with review and rollback/recovery plans.
3. **Runtime:** Java service uses an account with only needed DML.
4. **Maintenance/backup:** dedicated tools use separate task-specific roles.

Illustrative Spring Boot configuration:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db-internal:5432/shopdb
    username: shop_api
    password: ${DB_APP_PASSWORD}
  jpa:
    hibernate:
      ddl-auto: validate
```

`${DB_APP_PASSWORD}` is only a placeholder, not a password. Credentials must be supplied from a secret manager or equivalent secure mechanism. `ddl-auto: validate` is appropriate only when actually using JPA/Hibernate and wanting mapping validation; it does not replace migrations or privilege controls.

If schema validation/mismatch fails, the application should report a deployment failure and halt per procedure, **never switch to the migrator account** to patch the schema at runtime.

## 14. Reporting Accounts Also Need Privilege and Resource Limits

Reporting accounts typically do not need write privileges. Separating `shop_report` from `shop_api` reduces the risk of corrupting data if a dashboard has a bug or credentials leak.

However, a "read-only" role can still leak sensitive information or cause heavy load. Therefore:

- Grant `SELECT` on required views/projections, not all raw tables by default.
- Protect tenant data and guard against inference from aggregated statistics.
- Enforce statement timeouts and quotas/concurrency limits suited to system capacity.
- Route to read replicas if freshness requirements and topology permit; replicas do not replace authorization.
- Do not share reporting credentials with partners outside that privilege scope.

Confidentiality, integrity, and availability are all goals of least privilege.

## 15. Secret Management, TLS, and Existing Connections After Rotation

Database credentials must be treated as system access capability. Never hardcode passwords in Git, deployment guides, logged JDBC URLs, or widely shared SQL scripts.

Practices:

- Separate production, staging, and development credentials.
- Give each workload/service an appropriate identity; avoid sharing one account across services unnecessarily.
- Deliver secrets from a secret manager or access-controlled platform mechanism.
- Use TLS and verify server identity if required by deployment; combine with network/firewall/`pg_hba` configuration.
- Restrict where credentials appear in environment dumps, logs, traces, or debug screens.
- Maintain rotation, revocation, monitoring, and incident response policies for suspected exposure.

### Why Changing a Password Is Not Enough

Suppose HikariCP holds 20 authenticated connections as `shop_api`. When an administrator changes the password, **already authenticated sessions may continue running** until closed. Rotating a password does not prove all old sessions were immediately revoked.

Controlled rotation procedure:

1. Provision new credentials securely in a switchable manner.
2. Update workload config and recycle connection pools/instances.
3. Verify new connections succeed with runtime privileges.
4. Revoke old credentials and inspect existing sessions.
5. Check logs/audits if responding to a credential exposure incident, following security runbooks.

Terminating sessions can abort active transactions and must follow authorized operational procedures. In security incidents, also investigate potential unauthorized data access before rotation completed.

## 16. Schema and Privilege Changes During Rolling Deployments

Least privilege must be preserved as schemas evolve. For instance, a new version needs `UPDATE orders.shipping_status`, yet the migration forgot to grant UPDATE on that column, resulting in `permission denied` after deploy.

A sound workflow:

1. Design changes using **expand–migrate–contract** when multiple app versions run concurrently.
2. Review new SQL statements and privileges required by runtime, jobs, and reports.
3. Apply schema and appropriate GRANTs at a compatible rollout step.
4. Integration-test using **real runtime credentials**, not only the migrator.
5. Deploy the application and monitor SQL/privilege errors.
6. Revoke obsolete privileges once older versions and related jobs have stopped.
7. Keep GRANT/REVOKE in migrations and review privilege diffs before/after.

Avoid temporarily granting `ALL PRIVILEGES` "just to be safe" without an expiration or automated revocation check. Temporary grants easily become permanent.

## 17. Verifying Effective Privileges in PostgreSQL

Effective privileges can come from multiple paths: direct grants, memberships, `PUBLIC`, ownership, and functions. Therefore, you cannot inspect only migration SQL files and draw conclusions.

```sql
-- Runtime role attributes.
SELECT
    rolname,
    rolcanlogin,
    rolsuper,
    rolcreatedb,
    rolcreaterole,
    rolreplication,
    rolbypassrls
FROM pg_roles
WHERE rolname = 'shop_api';

-- Check database/schema/table privileges.
SELECT
    has_database_privilege('shop_api', 'shopdb', 'CONNECT')
        AS can_connect,
    has_schema_privilege('shop_api', 'shop', 'USAGE')
        AS can_use_schema,
    has_schema_privilege('shop_api', 'shop', 'CREATE')
        AS can_create_in_schema,
    has_table_privilege('shop_api', 'shop.orders', 'SELECT')
        AS can_select_whole_table,
    has_column_privilege('shop_api', 'shop.orders', 'status', 'UPDATE')
        AS can_update_status,
    has_table_privilege('shop_api', 'shop.orders', 'DELETE')
        AS can_delete_orders;
```

**Note:** `has_table_privilege(..., 'SELECT')` may return false when a role only has SELECT on **specific columns**. For column-level GRANTs, check each column:

```sql
SELECT
    has_column_privilege('shop_api', 'shop.orders', 'id', 'SELECT')
        AS can_read_id,
    has_column_privilege('shop_api', 'shop.orders', 'total_cents', 'SELECT')
        AS can_read_total,
    has_column_privilege('shop_api', 'shop.orders', 'status', 'UPDATE')
        AS can_change_status;

SELECT current_user, session_user, current_database();
```

If an API service should run as `shop_api` yet `current_user` is owner/migrator, investigate immediately. `current_user` and `session_user` can differ intentionally via `SET ROLE`; understand the context before concluding.

Privilege-inspection functions do not replace **running real SQL as the runtime role in a test environment**, especially when RLS, views, and `SECURITY DEFINER` can alter behavior.

## 18. Negative Tests: Confirming Prohibited Actions Are Actually Prohibited

Do not test only permitted operations; test that **prohibited actions are denied**:

| Scenario | Expectation for `shop_api` |
| --- | --- |
| Connect to target database with valid credentials. | Succeeds. |
| `SELECT` granted columns of `shop.orders`. | Succeeds, tenant-scoped if RLS enabled. |
| `INSERT` valid order into granted columns. | Succeeds when constraints/policies hold. |
| `UPDATE shop.orders SET status = ...`. | Succeeds if business/RLS conditions hold. |
| `UPDATE shop.orders SET total_cents = ...`. | **Permission denied**. |
| `DELETE FROM shop.orders`. | **Permission denied**. |
| `TRUNCATE shop.orders`. | **Permission denied**. |
| `CREATE TABLE shop.extra ...`. | **Denied** due to missing CREATE. |
| `ALTER/DROP TABLE shop.orders`. | **Denied** due to not owning object. |
| `SELECT billing.payment_tokens`. | **Denied** outside service scope. |
| Read/modify tenant B row under context A. | Inaccessible when tenant isolation is designed properly. |
| Call sensitive unapproved function. | **Denied** after accounting for PUBLIC privileges. |
| Switch to owner via `SET ROLE`. | **Denied**. |

Tests with destructive side effects must run against an **isolated database**, never trying `DROP`/`TRUNCATE` against production. In tests, if `DELETE ... WHERE id = random_uuid` returns 0 rows **without a permission error**, that may signal the role actually holds DELETE privilege rather than a successful negative test.

### Spring/JDBC Integration Test Skeleton

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;

class RuntimePrivilegeTest {
    // Inject JdbcTemplate configured as shop_api in the test environment.
    private JdbcTemplate jdbc;

    @Test
    void runtimeCannotDeleteOrders() {
        assertThrows(DataAccessException.class,
            () -> jdbc.update(
                "DELETE FROM shop.orders WHERE id = ?",
                UUID.randomUUID()
            )
        );
    }

    @Test
    void runtimeIdentityIsExpected() {
        String dbUser = jdbc.queryForObject(
            "SELECT current_user", String.class);
        assertEquals("shop_api", dbUser);
    }
}
```

This snippet is a **test skeleton** requiring a Spring test context, dependency injection, fixtures, and real PostgreSQL. Mock JDBC or an in-memory DB may not reproduce PostgreSQL roles, GRANTs, RLS, and ownership. Tenant tests must verify missing settings, transaction completion, and reusing the same pooled connection for another request.

**Never handle a permission denied error by automatically reconnecting as an admin account.** That creates a hidden privilege escalation path. Missing permissions are deployment/configuration defects that must fail clearly, log safely, and be resolved via reviewed migrations/grants.

## 19. Observability, Auditing, and Detecting Abnormal Privilege Expansion

Events worth tracking:

- Role creation/deletion or changes to `SUPERUSER`, `CREATEROLE`, `BYPASSRLS`.
- `GRANT`/`REVOKE` on databases/schemas/tables/sequences/functions, memberships, ownership.
- Migrations changing schemas or default privileges.
- Connections from unusual workloads/addresses, failed logins, exposed credentials.
- Spikes in permission denied errors after deploy or queries hitting out-of-scope schemas.
- Abnormal volumes of sensitive data queries, DDL outside maintenance windows.
- Credential rotation and unusually long-lived sessions.

Coordinate database audits/logs, application logs, secret manager events, and monitoring systems. No single SQL query proves all dangerous actions were recorded. When logging, avoid passwords, tokens, and personal data; role names, application names, trace IDs, operation names, and appropriate error codes are typically more useful than raw bind data.

Observability tools themselves must also follow least privilege. A centralized log store capturing every SQL statement with sensitive data yet readable by many people creates a **new leak surface**.

## 20. Emergency Access, Backups, and Operational Boundaries

Legitimate tasks require higher privileges than runtime: restores, emergency migrations, approved data fixes, or incident investigation. Do not solve these by switching the API config to a DBA account.

A **break-glass** procedure should include:

1. Specific purpose, target objects, and operations.
2. Separate identity, strong authentication, temporary time-bound elevation.
3. Risk-based approval/audit and a recovery plan.
4. Narrow scope and post-operation state verification.
5. Privilege revocation, checking remaining live sessions, and documenting results.

For backups, roles and tools must match the database's model. Yet **full backups also contain sensitive data**: protect files, decryption keys, access permissions, and restore tests. API runtime should never get permission to read the entire database just because the system requires backups.

## 21. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "The API runs internally, so superuser is fine for convenience." | Bugs, injection, dependencies, and credential leaks can still happen. |
| "Grant `GRANT ALL` and tighten later." | Excess privileges persist long-term; grant based on real SQL and tests. |
| "`USAGE ON SCHEMA` lets you read every table." | Object/column privileges are still required. |
| "Revoking a direct grant guarantees the role has no access." | Privileges may remain via PUBLIC, memberships, or ownership. |
| "Read-only SELECT cannot cause an incident." | It can still leak data or trigger heavy read load. |
| "A tenant ID in a custom setting is absolute security." | Must trust the source, reset per transaction, and prevent injection. |
| "`EXECUTE` on a function means read-only." | Functions can write or run with owner privileges. |
| "Migrations can use the API account and self-grant." | Separate owner/migrator/runtime by responsibility. |
| "A new password makes all old sessions vanish immediately." | Authenticated sessions can stay alive. |
| "Tests passing as owner prove runtime is secure." | Must test with the runtime role and negative tests. |
| "Permission denied means the client did something wrong." | Usually a service config/privilege bug needing an engineering fix. |
| "GRANT, RLS, and PreparedStatement replace each other." | They guard different boundaries and must work together. |

## 22. Least-Privilege Checklist for Java Applications

1. Do runtime, consumer, report, migrator, and backup have properly separated identities/credentials?
2. Does runtime lack `SUPERUSER`, `CREATEDB`, `CREATEROLE`, `REPLICATION`, `BYPASSRLS`, and unnecessary ownership?
3. Has every executed SQL statement been cross-checked against required table/column privileges?
4. Have schemas, sequences, views, functions, `PUBLIC`, and default privileges been reviewed?
5. Have role memberships and `SET ROLE` capabilities been checked?
6. Do all API, consumer, job, and report paths enforce proper tenant authorization/RLS?
7. Does the connection pool set/reset tenant context and handle rotation properly?
8. Are secrets kept out of code/logs, with TLS and policy-driven rotation?
9. Do migration grants fit rolling deployments and include a revocation workflow for old privileges?
10. Do integration tests use the runtime role and verify **prohibited actions**?
11. Is auditing in place to detect privilege escalation, anomalous access, and permission denied errors?
12. Are runbooks ready for credential revocation, break-glass access, and data recovery?

## 23. Self-Check Questions

**Question 1.** Why should an API that only reads and creates orders not connect to PostgreSQL as superuser?

Because superuser capabilities far exceed its needs, increasing blast radius if code, dependencies, or credentials are compromised. The API needs a runtime role with only required DML privileges.

**Question 2.** A role is granted `UPDATE(status)`. Why does `UPDATE ... WHERE id = ? RETURNING id, status` still need read privileges?

Because columns read in conditions/`RETURNING` still require corresponding `SELECT` privileges. Permission to update one column does not grant permission to read all columns.

**Question 3.** Why does `GRANT CONNECT ON DATABASE shopdb TO shop_api` not prove other roles cannot connect?

Because privileges may be granted to `PUBLIC` or via other roles; network policies and authentication configs also apply. Effective privileges must be checked.

**Question 4.** A migration creates a new table, and runtime hits permission denied. What should be checked?

Check the object-creating owner, table/column GRANTs, schema USAGE, default privileges on the right object-creating role, and the executed SQL. Do not elevate to superuser.

**Question 5.** Does `GRANT SELECT` on the orders table automatically prevent tenant A from seeing tenant B's orders?

**No.** Business authorization and/or RLS with a trusted tenant context is required.

**Question 6.** Why is setting a tenant ID at the session level without resetting in a JDBC pool dangerous?

Because the connection may be reused for another tenant. Use transaction-local settings on the same connection, proper authorization, and context-leak tests.

**Question 7.** Does changing `shop_api`'s password guarantee all old connections close immediately?

**No.** Authenticated sessions can persist; a recycle/revocation plan per runbook is required.

**Question 8.** What factors must be reviewed for a `SECURITY DEFINER` function?

Owner, `search_path`, dynamic SQL, `EXECUTE` grants from `PUBLIC`, accessed data, RLS, and caller-supplied arguments.

**Question 9.** Does a test passing as owner prove runtime has the right privileges?

**No.** Must test with runtime credentials and include negative tests for `DELETE`/`ALTER`, sensitive tables, and cross-tenant access.

**Question 10.** When hitting permission denied, should the API switch to `shop_migrator` and retry?

**No.** That is a hidden escalation path; report a technical error, alert, and fix grants through the proper workflow.

## Conclusion

**Least privilege is a core boundary of data safety**, not a final configuration afterthought. Java runtime accounts need exact privileges on the right tables/columns/schemas/functions; migrations and admin tasks use separate identities; effective privileges are verified across role inheritance, `PUBLIC`, ownership, and indirect call paths.

When designing persistence, combine **intentional `GRANT`/`REVOKE`**, parameterized SQL, business authorization, RLS where appropriate, credential protection, separation of duties, and testing with the real runtime account. Guarantees around transactions, backups, schema evolution, and performance remain essential, yet they cannot keep a system safe if an application account can do more than the task it is authorized to perform.
