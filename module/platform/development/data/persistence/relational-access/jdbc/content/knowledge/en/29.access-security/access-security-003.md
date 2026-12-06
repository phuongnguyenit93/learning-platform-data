# Designing Least-Privilege Database Permissions in JDBC

In the **Access Security** chapter, a Java application using JDBC not only needs to prevent SQL injection with `PreparedStatement`, but also must restrict **what actions the database account is allowed to perform**. If the account for a customer lookup API is granted permission to modify every table, create schemas, or delete data, a coding bug or compromised credential can cause damage far beyond what the API needs to do.

**Principle of least privilege:** each identity accessing the DB is granted only the privileges needed to perform approved operations, on the right data objects and in the right environment. Unnecessary privileges must be removed; never use an admin or schema-owner account for routine CRUD work.

This lesson walks through building a permission matrix from business requirements, separating runtime/migration/reporting roles, illustrating `GRANT`/`REVOKE` with PostgreSQL, combining `DataSource`, `Connection`, and `PreparedStatement`, and testing with the application's actual account. It also distinguishes **DB permissions**, **application-level user authorization**, and the **`Connection.setReadOnly(true)` hint** so they are not mistaken for a single security mechanism.

## 1. What Does Least Privilege Protect Against?

Suppose a system has these functions:

- An API to view customer information and update customer email.
- A reporting job that only reads certain customer fields.
- A migration tool that creates tables, indexes, and alters schemas when deploying new versions.

If all three functions share one account that owns the entire database, an unintended SQL statement in the reporting job could still `UPDATE` or `DELETE` business tables. When a runtime account is compromised, an attacker can exploit object-creation or schema-modification rights even though normal endpoints never do those things.

The model should be layered:

```text
User / service calling API
             |
             v
Authentication + application-layer permission checks
             |
             v
JDBC Repository -> DataSource -> workload's DB account
                                      |
                                      v
                         DB-enforced privileges
                         on schema / table / column / row

Separate deployment pipeline -> migration identity -> controlled DDL
```

**Different protection scopes:**

| Layer | Question | Example |
| --- | --- | --- |
| Application authorization | May user A modify customer B? | Authentication, tenant check, business role |
| DB privileges | May the JDBC account `DELETE` from `customer`? | `GRANT SELECT`, `GRANT UPDATE`, `REVOKE DELETE` |
| DB row policy | Which rows may this account read? | Row-level security (RLS), policy-filtered view |
| Secrets/connectivity | Who can obtain credentials and connect to DB? | Secret manager, TLS, private network, dedicated accounts |

One layer does not replace the others. `PreparedStatement` parameterizes SQL values, but **does not narrow the connected account's privileges**. Conversely, least-privilege DB accounts still do not replace authentication and business authorization checks at the API.

## 2. Start with an Operation – Object – Scope Matrix

Before writing `GRANT`, inventory the **SQL actually executed** in each workload. For each statement, identify:

1. Tables, views, sequences, or procedures accessed.
2. Operations: `SELECT`, `INSERT`, `UPDATE`, `DELETE`, or routine calls.
3. Columns read and written; including columns in `WHERE`, `JOIN`, and `RETURNING`.
4. Tenant/row scope; which rules are enforced by the DB and which are currently handled by the application.
5. Which identity runs it: API, worker, reporting, migration, or administration.

Example permission matrix:

| Workload | Tables/columns to read | Write privileges needed | Not needed |
| --- | --- | --- | --- |
| `customer-api` | `customer.id`, `tenant_id`, `email`, `status` | `INSERT(tenant_id,email,status)`; `UPDATE(email,status)` | `DELETE`, editing `credit_limit`, `ALTER TABLE` |
| `customer-report` | `id`, `tenant_id`, `status` | None | `INSERT`, `UPDATE`, `DELETE`, reading `email`/`credit_limit` |
| `schema-migration` | Metadata/schemas to modify | `CREATE`, `ALTER`, `DROP` per process | Not used as HTTP runtime account |
| `support-tool` | View filtering/hiding sensitive fields | As needed and approved | Read access to all columns of base table |

This matrix is only an example: in a real system, every privilege must derive from code, operational needs, and data regulations. If an API truly needs to delete customers, design a controlled deletion path or separate identity—**do not implicitly enable `DELETE` for every workload**.

**Key rule:** Do not grant `SELECT *` simply because an existing repository runs `SELECT * FROM customer`. Fix the SQL to select only needed columns, then grant privileges accordingly; permission design and query design should reinforce each other.

## 3. Separating Runtime, Reporting, and Migration Roles

A practical architecture should have distinct DB identities by **operational purpose**:

- **Runtime role/account:** executes approved CRUD; does not own tables, has no DDL privileges, cannot grant privileges to other accounts.
- **Read-only/reporting role/account:** accesses only reporting tables/views and columns; has no data write privileges.
- **Migration/DDL identity:** used by a controlled deployment pipeline; holds scoped schema modification rights, never used as API credentials.
- **Admin/backup/monitoring identity:** separated by responsibility; high privileges must have access controls, logging, and appropriate lifetimes.

If the database supports separating group roles from login accounts, grant privileges to a **non-login** role and make the runtime account a member:

```text
           customer_access_role (non-login)
             /                         \
            / GRANT to member           \ SELECT/INSERT/UPDATE privileges
           v                             v
      customer_api_login           app.customer

        migration_login -------> schema owner/migration
        report_login ----------> read-only role
```

Role membership, inheritance, `PUBLIC` defaults, and role management syntax differ across PostgreSQL, MySQL, SQL Server, Oracle, and others. **Do not copy role-management SQL verbatim from one DB to another.** Each DBMS needs an actually tested privilege policy.

Avoid sharing credentials across development, staging, and production environments. A compromised test account must never become an access path to production.

## 4. PostgreSQL Example: Granting Exact Privileges Needed by a Customer API

To illustrate, assume migration created the schema and table:

```sql
-- PostgreSQL example, run under migration/owner identity,
-- NOT run under the normal application account.
CREATE SCHEMA app;

CREATE TABLE app.customer (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    email        TEXT NOT NULL,
    status       TEXT NOT NULL,
    credit_limit NUMERIC(12, 2) NOT NULL DEFAULT 0,
    UNIQUE (tenant_id, email)
);
```

The API business logic only needs to view `id`/`email`/`status` and create or update customers within the corresponding tenant. It must **not** read/modify `credit_limit`, delete records, or alter table structure.

Example privilege policy:

```sql
-- PostgreSQL: run by an admin/owner account with CREATE ROLE
-- and GRANT privileges on the relevant objects.
CREATE ROLE customer_access NOLOGIN;
CREATE ROLE customer_api LOGIN;

-- Database name 'appdb' is illustrative; substitute real name on deploy.
GRANT CONNECT ON DATABASE appdb TO customer_api;

-- USAGE allows looking up object names in the schema, not SELECT itself.
GRANT USAGE ON SCHEMA app TO customer_access;

-- Read only the four necessary columns:
GRANT SELECT (id, tenant_id, email, status)
    ON TABLE app.customer TO customer_access;

-- Insert only the functional columns:
GRANT INSERT (tenant_id, email, status)
    ON TABLE app.customer TO customer_access;

-- Update only email and status:
GRANT UPDATE (email, status)
    ON TABLE app.customer TO customer_access;

-- Allow the login account to use privileges via the group role.
GRANT customer_access TO customer_api;
```

The `customer_api` account must have authentication configured securely by an identity provisioning/secret manager system. **Never place DB passwords directly in SQL files, source code, or Git commits.** The `CREATE ROLE ... LOGIN` example intentionally omits secrets; the actual authentication mechanism must be configured and verified during deployment.

Key points to understand:

- `GRANT USAGE ON SCHEMA` permits accessing object names in the schema according to the role's privileges; on its own it grants neither `SELECT` nor `INSERT` on tables.
- `GRANT SELECT (id, tenant_id, email, status)` is **column-level** read access. `SELECT *` includes `credit_limit` and will be rejected by the DB, which is the intended behavior.
- `INSERT` does not allow explicitly setting `id` because that column is not in the granted list. For PostgreSQL `IDENTITY` columns, default value generation follows different rules than `BIGSERIAL` calling a sequence directly; if a schema uses `SERIAL`/`nextval(...)`, appropriate sequence privileges may also be needed, though never grant `USAGE ON ALL SEQUENCES` by default.
- `UPDATE (email,status)` prevents modifying `credit_limit`. An `UPDATE` statement using `WHERE id = ? AND tenant_id = ?` also requires `SELECT` privilege on the referenced columns; that read privilege is already included in the example.
- Do not grant `DELETE`, `TRUNCATE`, `CREATE`, or table ownership to runtime. A bug calling `DELETE` should be blocked by the DB rather than prevented solely by code review.

**Warning about defaults:** In PostgreSQL, privileges can come from multiple sources (role membership, previously granted privileges, `PUBLIC`, ownership, superuser, etc.). The `GRANT` commands above **do not automatically revoke** broader privileges a role already inherited elsewhere, and `GRANT CONNECT` does not mean only `customer_api` can connect. Verify effective and default privileges in the real environment; perform broad `REVOKE`s only after assessing impacts on other applications.

## 5. When to Use `REVOKE` and Why Looking Only at `GRANT` Is Not Enough

`REVOKE` removes a granted privilege per DBMS syntax, yet effective privileges may still remain through another role, `PUBLIC`, or object ownership. A PostgreSQL example:

```sql
-- Illustrative only: must be run by a user with grant administration rights.
REVOKE DELETE ON TABLE app.customer FROM customer_access;

-- Audit privileges arising from PUBLIC (if any) before applying:
-- REVOKE ... FROM PUBLIC;
```

If `customer_access` was never granted `DELETE`, `REVOKE` changes nothing. If `customer_api` is also a member of another role holding `DELETE`, that statement is **not enough** to block deletion. If it is the table owner or a high-privilege account, many normal privilege restrictions do not apply as expected.

**The right design** is to create a low-privilege runtime identity from the start and audit inheritance paths, rather than starting with an admin account and continually revoking individual privileges. When upgrading the system, change-control processes must review both new `GRANT`s and new memberships.

### Privileges on New Objects

A migration creating a new table does not automatically give runtime access to that table. Depending on the DB and defaults, new privileges may need to be granted in the migration. PostgreSQL offers `ALTER DEFAULT PRIVILEGES` to define default privileges for future objects created by a role, though granting overly broad defaults for every new table easily violates least privilege.

For systems requiring column-level privileges, an easily auditable approach is **declaring object-specific `GRANT`s in each migration**, then running verification tests. Avoid using `GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA ...` as a quick fix when a screen hits an access-denied error.

## 6. JDBC Must Still Use Parameterized SQL and Proper Tenant Context

DB privileges protect object and column boundaries; the application must still filter the right customer/tenant using an **authenticated identity**, never trusting an arbitrary `tenantId` from the request.

The following repository uses a `DataSource` with **low-privilege runtime credentials**, requesting only columns granted via `GRANT SELECT`. The SQL explicitly qualifies the schema and binds values using `?`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource runtimeDataSource;

    public CustomerRepository(DataSource runtimeDataSource) {
        this.runtimeDataSource = Objects.requireNonNull(runtimeDataSource);
    }

    public record Customer(long id, String email, String status) {}

    public Optional<Customer> findById(long trustedTenantId, long id)
            throws SQLException {
        String sql = """
                SELECT id, email, status
                FROM app.customer
                WHERE tenant_id = ? AND id = ?
                """;

        try (Connection connection = runtimeDataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, trustedTenantId);
            ps.setLong(2, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Customer(
                        rs.getLong("id"),
                        rs.getString("email"),
                        rs.getString("status")));
            }
        }
    }

    public boolean updateEmail(
            long trustedTenantId, long id, String newEmail)
            throws SQLException {
        Objects.requireNonNull(newEmail, "newEmail");
        String sql = """
                UPDATE app.customer
                SET email = ?
                WHERE tenant_id = ? AND id = ?
                """;

        try (Connection connection = runtimeDataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setString(1, newEmail);
            ps.setLong(2, trustedTenantId);
            ps.setLong(3, id);
            int updated = ps.executeUpdate();
            if (updated > 1) {
                throw new SQLException(
                        "UPDATE must not affect more than one customer");
            }
            return updated == 1;
        }
    }
}
```

This example uses Java 16+ (`record` and SQL text blocks) and assumes `DataSource` is configured at the infrastructure layer with the `customer_api` account. The code **does not fall back to an admin account** when encountering a permission error. `trustedTenantId` must be determined from server-side identity/authorization; if taken directly from a client-modifiable parameter, `WHERE tenant_id = ?` does not establish a safe tenant boundary.

**Do not use `SELECT *`** in this code: besides wasting bandwidth, it attempts to read `credit_limit`, which the runtime role intentionally lacks. `ResultSet` reads only permitted columns, and connections and statements are closed with `try-with-resources`.

If multiple tables must be updated within one business operation, the layer owning the transaction must use **one `Connection`** with appropriate privileges and manage `commit`/`rollback`. Do not ad-hoc combine two `DataSource`s of differing privilege levels into one transaction; design a clear workflow for that unit of work.

## 7. Table/Column Privileges Do Not Automatically Isolate Tenant Data

With `GRANT SELECT ... ON app.customer` above, the DB allows the runtime account to read the **granted columns across all rows** of the table unless a row-restriction mechanism is also in place. If a developer forgets `WHERE tenant_id = ?`, the DB can still return another tenant's data.

Three protection layers are often used together:

| Layer | Example | Limitation |
| --- | --- | --- |
| Application authorization | Validate token, derive tenant, bind `WHERE tenant_id = ?` | Code/endpoint bug may omit the condition |
| Row-restricted view or routine | Grant `SELECT` only on a controlled view | Must analyze security context and base table permissions |
| Row-level security (RLS) if DB supports | DB policy enforced by identity/context | Must understand owner bypass, privileges, and trusted context injection |

PostgreSQL supports **row-level security** with `USING`/`WITH CHECK` policies; other DBs have equivalent mechanisms or alternatives. RLS reduces the blast radius when a repository omits a tenant predicate, yet proper design requires identifying a **source of tenant identity the DB can trust**.

Conceptual policy example:

```text
SELECT/UPDATE:
    only view and operate on rows with tenant_id = trusted current tenant

INSERT:
    only allow creating rows with tenant_id = permitted tenant
```

**Important warning:** If RLS reads the tenant from a session variable that the runtime account itself can freely modify, merely calling `SET app.tenant_id = ?` is not inherently a boundary against an attacker who compromises that account. Evaluate the threat model, identity provisioning, `SET` privileges, owner/superuser roles, and bypass paths per DB documentation. Tenant isolation must also be tested with the **same driver, pool, and transaction management** used in production.

If a system uses separate DB accounts per tenant or separate database/schema models, operational and connection pool costs rise while privilege boundaries differ. Decisions should be based on security requirements and scale, not merely on writing a `WHERE` clause.

## 8. `setReadOnly(true)` and `PreparedStatement` Do Not Replace `GRANT`

Two misconceptions easily lead to insecure designs:

### Confusing the JDBC Read-Only Hint with a Read-Only Account

```java
try (Connection connection = reportingDataSource.getConnection()) {
    connection.setReadOnly(true);
    // This is a JDBC hint for the driver/DB, not an authorization mechanism.
}
```

`Connection.setReadOnly(true)` is a **hint of read-only intent** and may enable driver/DB optimizations or read-only modes. The JDBC specification **does not guarantee** that all write statements will be blocked. A report that must never alter data needs an **account with true read-only DB privileges**, not just the `readOnly` flag.

### Confusing SQL Parameterization with Authorization

`PreparedStatement` prevents parameter data from being interpreted as SQL syntax in valid bind positions. It **does not block** a hard-coded `DELETE` statement if the account holds delete privilege. Therefore:

```java
// Still parameterized SQL, but must be rejected by DB if role lacks DELETE.
try (PreparedStatement ps = connection.prepareStatement(
        "DELETE FROM app.customer WHERE id = ?")) {
    ps.setLong(1, customerId);
    ps.executeUpdate();
}
```

The snippet above **must not be run against production data** to test privileges. When negative testing is needed, use an isolated test environment and roll back. It also illustrates why **excess privileges must not be granted**: SQL injection prevented at the parameter layer does not protect against an intentional or buggy dangerous code path.

Table names, column names, or `ORDER BY` clauses **cannot be bound with standard JDBC `?`**. If an API supports choosing a sort column, map user values to an **allowlist** of application-defined SQL expressions; never concatenate raw identifiers from requests, and never let users arbitrarily choose a DB role.

## 9. Managing Credentials and Connection Pools by Privilege Level

`DataSource` is the boundary the application uses to borrow connections. In practice, applications can configure different `DataSource`s for different workloads:

```text
customerApiDataSource   --> customer_api_login   --> restricted SELECT/INSERT/UPDATE
reportingDataSource     --> report_login         --> SELECT via approved tables/views
migration pipeline      --> migration_login      --> DDL via deployment workflow
```

**Do not** create a single pool using an admin account and switch roles per request to "save connections." Session state can linger on reused connections; if not reset accurately, a subsequent request can inherit the previous request's role, schema, transaction, or tenant context.

Operational principles:

1. Store credentials in a **secret manager** or infrastructure secret-injection mechanism; never hard-code in Java, public config files, or test logs.
2. Where supported, use **TLS for DB connections** and configure certificate/hostname verification per the driver—never disable TLS verification just to "make the connection work."
3. Separate accounts across production/staging/dev, across API/reporting/migration, and across workloads with differing data needs.
4. Configure pools with appropriate sizes and privileges; use `try-with-resources` to return connections promptly.
5. During **secret rotation or privilege revocation**, plan to refresh or recreate existing physical connections per the pool's mechanism. An already-authenticated connection may stay alive until replaced; verify on the DB when new privileges take effect.
6. Never log credentials, SQL containing sensitive values, or customer info in stack traces or pool diagnostics.
7. If `SET ROLE`, `setSchema(...)`, or session variables must be used, design explicit reset/transaction boundaries, test error paths, and verify effective privileges after returning and re-borrowing a connection.

**`Connection.setSchema(...)` is not a privilege grant or revocation operation.** It changes table-name resolution context (if supported by the driver) without stripping privileges the account holds in other schemas. To avoid targeting the wrong object, important business SQL should use explicit schema names or a verified safe `search_path` policy.

## 10. Verify Effective Privileges, Not Just Migration Files

In PostgreSQL, privileges can be inspected using catalog functions such as:

```sql
SELECT
    current_user,
    session_user,
    has_table_privilege(
        current_user, 'app.customer', 'DELETE') AS can_delete_customer,
    has_column_privilege(
        current_user, 'app.customer', 'email', 'UPDATE') AS can_update_email,
    has_column_privilege(
        current_user, 'app.customer', 'credit_limit', 'SELECT')
        AS can_read_credit_limit;
```

Expected output for the example runtime account: `can_delete_customer = false`, `can_update_email = true`, `can_read_credit_limit = false`. This is **PostgreSQL-specific syntax**, not portable SQL across DBs.

In addition, write integration tests that **log in using the exact production-like `DataSource` credentials** and verify:

| Test case | Expected outcome |
| --- | --- |
| `SELECT id,email,status` on `app.customer` | Succeeds |
| `UPDATE email WHERE tenant_id = ? AND id = ?` on valid fixture | Succeeds when condition matches |
| `INSERT(tenant_id,email,status)` | Succeeds, generates ID per schema |
| `SELECT credit_limit FROM app.customer` | Rejected by DB |
| `UPDATE app.customer SET credit_limit = ...` | Rejected by DB |
| `DELETE FROM app.customer ...` | Rejected by DB |
| `CREATE TABLE app.some_table ...` | Rejected by DB |
| Reporting role executes `INSERT` or `UPDATE` | Rejected by DB |
| API uses tenant different from caller's permission | Rejected/returns no data per app and DB policy |

Negative tests must run in an **isolated test database**, never on production tables. Tests must distinguish rejection due to **DB privileges** from a SQL statement matching zero rows or having a syntax error. An `UPDATE` returning `0` rows does not prove the role is forbidden to update; and any arbitrary `SQLException` does not prove a privilege error if its SQLState/vendor code indicates another failure.

In JDBC, `SQLException.getSQLState()`, `getErrorCode()`, and driver/DB info can be logged for investigation, without hard-coding a single error code across all DBMSs:

```java
try {
    repository.updateEmail(trustedTenantId, customerId, newEmail);
} catch (SQLException error) {
    System.err.printf("SQLState=%s, vendorCode=%d%n",
            error.getSQLState(), error.getErrorCode());
    throw error; // Upper layer decides how to map to a business error.
}
```

This snippet assumes `repository`, `trustedTenantId`, `customerId`, and `newEmail` already exist. In real applications, never return raw SQL exceptions or DB structural details to HTTP callers; log in a controlled way and map to messages that do not leak sensitive details.

## 11. Privilege Lifecycle Risks as Schema and Code Evolve

Least privilege is not a one-time task when creating a database. The following changes can cause the privilege model to drift from reality:

- **Migration adding a sensitive column:** `SELECT *` under a role with table-wide `SELECT` will start reading the new column. Column-level privileges or views provide tighter bounds, though they require testing when schemas change.
- **Migration creating a new table:** pipelines must grant privileges specifically for the consuming workload; never grant `ALL` on the whole schema by default.
- **New job sharing the API account:** a job's needs can cause a shared role to gradually accumulate excessive privileges. Consider a separate identity instead of expanding privileges for all services.
- **Role membership changes:** privileges can expand via parent roles or `PUBLIC` even without modifying the specific `GRANT` script.
- **Feature removal:** obsolete privileges and credentials must be revoked rather than leaving behind lightly monitored accounts.
- **DB/driver/pool upgrades:** changes in session, auth, role, or connection-reset semantics can affect protection boundaries.
- **Incident response:** revoking credentials must account for lingering connections, secret rotation, access logs, and modified objects; updating a config string alone may be insufficient.

A sound change process follows **review privilege matrix → per-object privilege migration → positive/negative tests → real-runtime verification → monitoring**. Audit tables, views, sequences, routines, and schemas—not just business tables.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| API uses admin/owner account for CRUD | Minor bug can alter/drop schemas or massive data | Separate runtime and migration |
| `GRANT ALL PRIVILEGES` to fix an access error | Creates persistent excess privileges | Identify exact required SQL/columns and grant specifically |
| Checking only direct `GRANT`s | Misses privileges via other roles, `PUBLIC`, or ownership | Check effective privileges using the actual account |
| Treating `setReadOnly(true)` as write protection | DB/driver may not enforce blocking writes | Use a true read-only DB account |
| Assuming `PreparedStatement` performs authorization | Endpoint can still query another tenant's rows | Authenticate and enforce tenant context |
| `SELECT *` at runtime | Reads too many columns; may expose new columns after migration | Select explicit columns and grant as needed |
| Runtime role has `CREATE`/`ALTER`/`DROP` | Expands application attack surface | Use a separate migration identity |
| One admin pool plus per-request `SET ROLE` | Role state can leak across borrows | Pool per credential/workload; verified session reset |
| Hard-coding JDBC passwords in source/logs | Exposes credentials and hinders rotation | Secret manager, TLS, log controls |
| Forgetting sequence/routine/view privileges | Valid SQL still gets rejected | Inventory required auxiliary objects |
| Testing permissions with an admin account | Tests pass while real runtime lacks or exceeds privileges | Use real production-like credentials |
| Ignoring row-level permissions in multi-tenant systems | Table `SELECT` privilege can read other tenants | Context-aware authorization, consider RLS |

## 13. Practice Building a Least-Privilege Policy

Using the `app.customer` table from Section 4 in a test PostgreSQL environment:

1. **List SQL paths:** which columns does the repository `SELECT`, `INSERT`, and `UPDATE`? Does it use `WHERE tenant_id`, `RETURNING id`, sequences, or procedures?
2. **Build the matrix:** mark privileges for API, reporting, and migration. Explicitly note privileges **not** granted.
3. **Create roles:** use a separate admin identity to create a non-login privilege role, runtime account, and reporting account. Grant `CONNECT`, `USAGE`, and column privileges per the matrix.
4. **Run the JDBC repository:** configure `DataSource` with runtime credentials; use `PreparedStatement` to call `findById` and `updateEmail`. Verify the program needs no privilege escalation.
5. **Run negative tests:** verify queries reading `credit_limit`, `DELETE`, and DDL are rejected by the DB. Do not check only affected row counts.
6. **Test another tenant:** call the API with an identity that does not own the requested customer; confirm the application layer never trusts client-supplied tenants and check DB-level solutions if required.
7. **Add a column via migration:** add a sensitive column; verify the API account cannot inadvertently read the new column. Update the privilege matrix and tests if a feature needs access.
8. **Test the connection pool:** borrow, execute, and return connections; verify no role/tenant state persists outside a single request. Test rotation/reconnect in the test environment.
9. **Write a report:** document each privilege with its business justification, owning account, positive/negative test results, and review plan upon schema changes.

**Self-check:**

- Why can a parameterized `PreparedStatement` still not replace `GRANT`/`REVOKE` privileges?
- Why might a role with `SELECT` on a table not automatically be restricted to the current tenant's rows?
- Does `GRANT USAGE ON SCHEMA` already allow reading tables?
- Which column privileges does `UPDATE ... WHERE tenant_id = ? AND id = ?` require beyond `UPDATE(email)`?
- Why does `REVOKE DELETE` on a role not always remove delete privileges from its members?
- Why is `Connection.setReadOnly(true)` not a security boundary?
- After credential rotation, can previously authenticated physical connections still remain open?

**Key takeaway:** Least privilege in JDBC is enforced by the **database**, not by a `Connection` setter. Separate runtime, reporting, and migration accounts; grant `CONNECT`/`USAGE` alongside `SELECT`, `INSERT`, and `UPDATE` on the exact objects/columns; avoid unnecessary `DELETE`/DDL privileges; and check privileges inherited via roles and `PUBLIC`. Combine DB privileges with `PreparedStatement`, tenant verification, secret/pool management, and **testing with the actual low-privilege credentials** so an application bug cannot easily exceed the data scope the service is meant to handle.
