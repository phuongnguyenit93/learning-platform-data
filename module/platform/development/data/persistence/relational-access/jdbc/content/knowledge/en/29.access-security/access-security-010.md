# Assessing Risks of Dynamic SQL and High-Privilege Routines in JDBC

## 1. The Security Problem: Input Data Must Not Become Execution Privilege

In **JDBC** applications, Java typically uses `DataSource` to acquire a `Connection`, `PreparedStatement` to execute parameterized SQL, `ResultSet` to read data, and transactions to write multiple changes consistently. These APIs form a solid foundation, yet **do not automatically guarantee** proper authorization when allowing:

- **Dynamic SQL**: the application builds part of the SQL statement at runtime, such as table names, sort columns, search predicates, operators, or `ASC/DESC` directions.
- **High-privilege procedures/functions**: the DBMS lets callers invoke a routine running under the **owner's** privileges or another privilege context, even when the caller cannot directly read or modify the underlying tables.

A dangerous mistake is checking parameter types or using `PreparedStatement` and assuming the rest is automatically safe. **Parameterization protects the data/SQL boundary; authorization protects the user/resource boundary.** Both are required.

The goal of this lesson is to evaluate **attack surfaces, privilege scopes, and trust points**, and build a testable design using Java and PostgreSQL. PostgreSQL examples illustrate specific mechanisms only; `SECURITY DEFINER`, `search_path`, privilege grants, and transaction rules in other DBMSs may differ.

| Risk | Root cause | Potential impact |
| --- | --- | --- |
| SQL injection via values | Concatenating user values directly into SQL strings. | Bypassing filters, reading/modifying unintended data, or executing altered SQL structures. |
| SQL injection via identifiers | Accepting table/column/sort direction names and concatenating into SQL. | Accessing unauthorized resources, altering query semantics. |
| Row-level privilege escalation (*broken object-level authorization*) | Query takes arbitrary `tenant_id`/`order_id` from client without verifying permissions. | Reading/modifying another tenant's or user's records despite parameterized queries. |
| *Confused deputy* high-privilege routine | Low-privilege caller directs a powerful routine to act out of scope. | Editing forbidden tables, querying sensitive info, bypassing approval workflows. |
| Object name resolution hijacking | High-privilege routine uses schema-unqualified table/function names with an unsafe `search_path`. | Attacker-created objects can be invoked inside a high-privilege context. |
| Overly broad privileges | Granting `EXECUTE` to `PUBLIC` or direct `UPDATE` on internal tables. | Callers gain capabilities beyond business needs. |
| Inference channels and data leaks | Errors, messages, logs, or execution timing reveal state of forbidden rows. | Disclosing existence or details of unauthorized data. |

**Overarching principle:** treat every value from HTTP requests, imported files, externally configured SQL, and unverified tokens as **untrusted**. Use DB privileges and user rights only after passing through a trusted authentication/authorization mechanism.

## 2. Map Trust Boundaries Before Writing SQL

```mermaid
flowchart TD
    A[Client: filter, sort, page, resource ID] --> B[HTTP / API controller]
    B --> C[Authenticate identity and business authorization]
    C --> D[Dynamic SQL syntax allowlist]
    D --> E[Repository: PreparedStatement, bound values]
    E --> F[DataSource: least-privilege DB role]
    F --> G[DBMS: GRANT, RLS, constraints]
    G --> H{Need high-privilege operation?}
    H -- No --> I[CRUD within allowed scope]
    H -- Yes --> J[Restricted routine, checked and audited]
    J --> K[Internal tables accessible only by owner]
```

There are **two distinct identities** to separate:

1. **Business user**: authenticated into the application, perhaps allowed only to view tenant A or approve transactions in one department.
2. **Database role**: the actual account `DataSource` uses to connect to the DBMS, such as `app_reader` or `payment_worker`.

If all HTTP requests pass through one **shared DB account**, `SESSION_USER` or the DBMS login only identifies the **shared connection account**, not which HTTP user is calling. A client-sent `userId`/`tenantId` parameter is **not proof of identity** either. When designing high-privilege routines, identify the true source of authentication and how that authority reaches the DBMS without allowing client spoofing.

### Five Risk-Assessment Questions

1. **Who controls syntax?** Can input alter table names, columns, operators, `ORDER BY`, or whole SQL blocks?
2. **Who controls data scope?** Are `tenant_id`, `owner_id`, or `document_id` verified against the authenticated identity?
3. **Under what privileges does SQL execute?** Are direct `SELECT`, `UPDATE`, `DELETE` granted; can owner-privileged routines be invoked?
4. **What can a routine do unexpectedly?** Does it run dynamic SQL, touch internal tables, DDL, other tenants' data, extensions, or external services?
5. **When an error occurs, what is exposed and logged?** Are raw `SQLException`s, SQL with sensitive parameters, secrets in connection URLs, or protected contents surfaced?

Assessment must examine the **actual capabilities of the DB role and code paths**—not merely reading a role name like `"read_only"` or trusting that a route sits behind auth middleware.

## 3. `PreparedStatement` Parameterizes Values, Not Table/Column Names

When filters are **values**, bind them with `?`:

```java
String sql = """
    SELECT order_id, total_amount
    FROM app.orders
    WHERE tenant_id = ? AND status = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authenticatedTenantId);
    ps.setString(2, requestedStatus);
    try (ResultSet rows = ps.executeQuery()) {
        while (rows.next()) {
            // Read rows belonging to the permitted tenant.
        }
    }
}
```

Here, `authenticatedTenantId` must come from a **server-created authorization context**, never trusting a `tenantId` in the query string. `requestedStatus` is data and must never become SQL syntax.

Placeholders do not replace **identifiers** or syntax:

```sql
-- Not a valid way to pick dynamic tables in JDBC:
SELECT order_id FROM ? WHERE tenant_id = ?;

-- ? does not represent an ORDER BY column name:
SELECT order_id FROM app.orders ORDER BY ?;
```

In the second query, some DBMSs treat `?` as a **constant value expression** or reject the syntax; it does not become a client-requested column name. Similarly, you cannot bind an `ASC` or `DESC` keyword via `setString()`.

**Common mistake** is working around this limit by concatenating input directly:

```java
// WRONG: sortColumn and sortDirection come directly from the request.
String sql = "SELECT order_id FROM app.orders " +
             "ORDER BY " + sortColumn + " " + sortDirection;
```

This is **intentionally wrong code**; never apply it to untrusted data. Even when the driver allows only a single statement, input can still alter the query's structure and meaning. Banning semicolons or "escaping all quotes" is not enough to validate an identifier or sort direction.

## 4. Safe Dynamic SQL via Syntax Allowlists

When the product genuinely needs multi-column sorting, **translate client choices into one of the server-defined constants**. The following repository example uses Java 17+, JDBC, and an illustrative PostgreSQL schema `app.orders(order_id, tenant_id, status, created_at, total_amount)`:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class SafeOrderSearch {
    private final DataSource dataSource;

    public SafeOrderSearch(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    // Only server-controlled SQL names may enter the query.
    public enum SortColumn {
        CREATED_AT("created_at"),
        TOTAL_AMOUNT("total_amount");

        private final String sqlName;
        SortColumn(String sqlName) { this.sqlName = sqlName; }
        public String sqlName() { return sqlName; }
    }

    public enum SortDirection {
        ASC("ASC"), DESC("DESC");
        private final String keyword;
        SortDirection(String keyword) { this.keyword = keyword; }
        public String keyword() { return keyword; }
    }

    public record OrderView(
        long id, OffsetDateTime createdAt, BigDecimal totalAmount
    ) {}

    public List<OrderView> find(
            long authorizedTenantId,
            String status,
            SortColumn column,
            SortDirection direction,
            int limit) throws SQLException {

        Objects.requireNonNull(column, "column");
        Objects.requireNonNull(direction, "direction");
        if (authorizedTenantId <= 0 || status == null
                || status.isBlank() || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid query parameters");
        }

        String sql = """
            SELECT o.order_id, o.created_at, o.total_amount
            FROM app.orders AS o
            WHERE o.tenant_id = ? AND o.status = ?
            ORDER BY o.%s %s, o.order_id DESC
            LIMIT ?
            """.formatted(column.sqlName(), direction.keyword());

        List<OrderView> found = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, authorizedTenantId);
            ps.setString(2, status);
            ps.setInt(3, limit);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    found.add(new OrderView(
                        rs.getLong("order_id"),
                        rs.getObject("created_at", OffsetDateTime.class),
                        rs.getBigDecimal("total_amount")
                    ));
                }
            }
        }
        return List.copyOf(found);
    }
}
```

Key takeaways:

- `column.sqlName()` and `direction.keyword()` **can only come from enum declarations**, never raw strings from requests.
- Controllers must **parse user choices into enums** and reject unknown values before calling the repository; never construct enums or column names dynamically from client text.
- `authorizedTenantId` comes from server authorization, while `status` and `limit` remain **bound** via `PreparedStatement`.
- `ORDER BY ... order_id DESC` provides a unique tie-breaker, preventing arbitrary ordering when sort values tie. When changing combinations of sort directions, design pagination logic accordingly.
- Code reads at most 100 rows and closes `ResultSet`, statement, and connection with proper lifecycles.
- `OffsetDateTime` requires driver support for JDBC 4.2 mapping to the DBMS's timestamp type; test on the deployed driver.

### If `LIKE` Search Is Needed

Parameterization still applies, yet `LIKE` has its **own pattern language**. If users need to search for a **literal** string, escape pattern wildcards rather than only binding the value:

```sql
SELECT order_id FROM app.orders
WHERE tenant_id = ?
  AND reference_code LIKE ? ESCAPE '!';
```

The example convention uses `!` as the escape character, so the server turns `!` into `!!`, `%` into `!%`, and `_` into `!_` before adding surrounding `%` for substring matching. Binding prevents **SQL injection**; escaping the pattern prevents **unintended broad matching**. They serve two distinct goals.

## 5. Dynamic SQL Still Risks Privilege Escalation Even Without Injection

A properly bound query can still fail **object-level authorization**:

```java
// WRONG on authorization if orderId comes from client without ownership checks.
String sql = "SELECT order_id, total_amount " +
             "FROM app.orders WHERE order_id = ?";
```

The application must verify the caller may read that order, e.g., adding a trusted filter:

```sql
SELECT order_id, total_amount
FROM app.orders
WHERE order_id = ?
  AND tenant_id = ?;
```

`order_id` can come from the request, while `tenant_id` must come from **authenticated/authorized** context or be enforced by the DBMS via trusted policies. With a shared role in a connection pool, letting clients pick `tenant_id` cannot pass as authorization.

Not every query requires the exact same tenant filter: summary reports, admin workflows, or payment jobs may be granted cross-tenant scope. However, **that scope must be explicitly authorized**, never an accidental side effect of dynamic SQL.

### Read/Write Dynamic Tables Only When Truly Necessary

If software must query one of three predefined tables, use a **server-side logical-name-to-fixed-identifier mapping** or static SQL statements:

```java
enum ReportSource {
    ACTIVE("app.active_orders"),
    ARCHIVE("app.archived_orders");

    private final String qualifiedTable;
    ReportSource(String qualifiedTable) {
        this.qualifiedTable = qualifiedTable;
    }
    String qualifiedTable() { return qualifiedTable; }
}
```

**Never build a generic "pick any table and column and run SELECT/UPDATE" API** for clients. Such features routinely extend capabilities past business boundaries, even with properly quoted identifiers.

## 6. High-Privilege Routines: Benefits and Attack Surface

Many DBMSs allow invoking a routine (stored procedure or function) under the **owner's** privileges rather than the caller's. In PostgreSQL, this mechanism is `SECURITY DEFINER`; by default routines typically use `SECURITY INVOKER`. Other DBMSs provide mechanisms like `EXECUTE AS` or definer/invoker rights with their own specifics.

High-privilege routines **can be helpful**: a web app lacks direct `UPDATE` rights on ledger or audit tables, yet a dedicated worker can invoke a narrow routine to perform valid updates. However, the routine becomes a **privileged surface**. Without thorough checks:

- Callers can pass an out-of-scope ID and trick the routine into modifying forbidden rows.
- The routine might use dynamic SQL, an unsafe `search_path`, or functions/triggers created by low-privilege roles.
- `EXECUTE` might be granted too broadly, e.g., callable by every login instead of only the authorized worker.
- The routine owner might own tables, bypass some row-level security policies, or hold unneeded DDL privileges.
- The routine might leak row counts, error details, intermediate data, or timing about unauthorized records.

```mermaid
flowchart LR
    A[Low-privilege HTTP caller] --> B[App authorization]
    B --> C[Worker DB role granted EXECUTE]
    C --> D[SECURITY DEFINER routine]
    D --> E[Check permitted conditions]
    E --> F[UPDATE internal table as owner]
    D --> G{Routine too broad?}
    G --> H[Confused deputy / privilege escalation]
```

**Assessment rule:** `EXECUTE` privilege does not automatically equal permission to modify **every** row the routine can touch. Before granting `EXECUTE`, inspect controllable parameters, SQL predicates, involved tables, routine chaining, and who produces the evidence authorizing an action.

## 7. PostgreSQL Example: Granting Only a Narrow Business Capability

Consider a system receiving payment results from a provider through an **authenticated worker**. The worker may mark an order paid **only if** the DBMS has recorded a receipt verified by a trusted payment verification system. The worker **does not need** `UPDATE` on the whole orders table or permission to edit receipts.

Illustrative schema:

```sql
-- Run DDL using a controlled schema/table owner role.
-- Roles and schemas must be provisioned properly by a DBA before deploy.
CREATE SCHEMA IF NOT EXISTS app;
CREATE SCHEMA IF NOT EXISTS api;

CREATE TABLE app.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total_amount NUMERIC(12, 2) NOT NULL,
    paid_at TIMESTAMPTZ
);

CREATE TABLE app.payment_receipts (
    receipt_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL UNIQUE
        REFERENCES app.orders(order_id),
    verified_at TIMESTAMPTZ NOT NULL
);
```

Assume `payment_receipts` is inserted/updated solely by **another payment verification component** with a trusted account and workflow. If `payment_worker` could set `verified_at` itself or forge receipts, the check below loses all meaning. A "verified" table is only as trustworthy as **its write privileges and verification flow**.

Here the procedure does not accept `tenantId` from the client to decide permissions. It takes only `orderId`, and the DBMS checks order status and the presence of a verified receipt. The goal is not allowing **every web user** to update any order: only the **payment processing worker** account may invoke the procedure after verifying the provider event.

### Owner-Privileged Procedure

```sql
-- Execute under the trusted owner role of the procedure and internal tables.
CREATE OR REPLACE PROCEDURE api.mark_order_paid(p_order_id BIGINT)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $body$
BEGIN
    UPDATE app.orders AS o
    SET status = 'PAID',
        paid_at = clock_timestamp()
    WHERE o.order_id = p_order_id
      AND o.status = 'AUTHORIZED'
      AND EXISTS (
          SELECT 1
          FROM app.payment_receipts AS r
          WHERE r.order_id = o.order_id
            AND r.verified_at IS NOT NULL
      );

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Order is not eligible for payment completion'
            USING ERRCODE = 'P0001';
    END IF;
END;
$body$;
```

Intentional safety properties:

- **No dynamic SQL** because the task only updates the fixed table `app.orders`. Static SQL is far easier to audit for permissions than a routine accepting table names.
- `SECURITY DEFINER` executes statements inside the routine with the routine owner's privileges. **Choose the owner carefully**: a least-privilege role able to read receipts and update the needed table, never a superuser or `BYPASSRLS` role.
- `SET search_path = pg_catalog, pg_temp` restricts unqualified name resolution, while tables are explicitly schema-qualified (`app.orders`, `app.payment_receipts`). In PostgreSQL, placing `pg_temp` last helps reduce temp-table name hijacking risks.
- `WHERE` ties the update to a **valid status** and **payment proof**, not merely matching an order ID.
- `IF NOT FOUND` signals when no row satisfied the condition. Callers must not treat this error as proof of whether an order exists; client-facing responses must follow authorization policy.
- The procedure **never creates receipts**, nor accepts SQL strings, column names, or target statuses from callers.
- `paid_at` is written by the server, never taken as an arbitrary client timestamp.

This remains **one piece of the payment workflow**. A real system must ensure receipts accurately reflect provider verification, match amount/order/tenant, and defend against event replay. If `PAID` is already set, the procedure above rejects as ineligible; real workflows may choose a different **idempotency** design keyed by unique transaction ID, designed explicitly before deployment.

### Grant `EXECUTE` Only to the Authorized Role

PostgreSQL may grant `EXECUTE` on new routines to `PUBLIC` by default, so **revoke broad privileges immediately upon routine creation**. The following assumes a DBA created `payment_worker_role` and added the worker's login account as a member. Run creation/revoke/grant in an administrative migration workflow:

```sql
-- Best executed with CREATE PROCEDURE + REVOKE + GRANT
-- inside the same migration transaction.
BEGIN;

REVOKE ALL ON SCHEMA app FROM PUBLIC;
REVOKE ALL ON SCHEMA api FROM PUBLIC;

REVOKE ALL ON TABLE app.orders, app.payment_receipts
    FROM PUBLIC;

-- Worker only needs ability to locate the routine in schema api.
GRANT USAGE ON SCHEMA api TO payment_worker_role;

-- Never leave broad EXECUTE privileges open after deploy.
REVOKE EXECUTE ON PROCEDURE api.mark_order_paid(BIGINT)
    FROM PUBLIC;
GRANT EXECUTE ON PROCEDURE api.mark_order_paid(BIGINT)
    TO payment_worker_role;

COMMIT;
```

These privilege statements are **part of the control**, not a guarantee that all other access paths are closed. DBAs must check direct `GRANT`s, **role memberships**, default privileges, and other schemas. If `payment_worker_role` inherits rights to modify `app.orders` from some group role, the "call procedure only" design is broken even though `REVOKE ... FROM PUBLIC` ran properly.

**Important on atomic deployment:** `CREATE PROCEDURE` and `REVOKE`/`GRANT` were shown separately for clarity. In real deployments, wrap routine creation and revoking `EXECUTE FROM PUBLIC` in the **same migration transaction**, avoiding a window where the new routine exists with broad defaults. Also configure appropriate `ALTER DEFAULT PRIVILEGES` for future routines.

### Do Not Turn `SECURITY DEFINER` into a Shared Superuser

Prefer a **non-login owner role** holding only privileges required on the target tables/routines. Never grant `SUPERUSER`, `CREATEROLE`, `CREATEDB`, or `BYPASSRLS` just "so the procedure is sure to work." Block untrusted roles from `CREATE` on schemas holding routines, tables, and helper functions; attacker-controlled objects must never become components of a high-privilege routine.

## 8. Calling Procedures from Java with a Dedicated Account

JDBC has no API to "enable high privileges"; **privileges come from the connection's DB role and grants inside the DBMS**. The application layer should separate the payment worker's `DataSource` from the web reader's `DataSource` when the two components have different privilege scopes.

PostgreSQL supports `CALL` via `PreparedStatement`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;

public final class PaymentCompletionGateway {
    private final DataSource workerDataSource;

    public PaymentCompletionGateway(DataSource workerDataSource) {
        this.workerDataSource =
            Objects.requireNonNull(workerDataSource, "workerDataSource");
    }

    public void markPaid(long verifiedOrderId) throws SQLException {
        if (verifiedOrderId <= 0) {
            throw new IllegalArgumentException("Invalid orderId");
        }

        // This DataSource connects using a role ONLY for the trusted worker.
        try (Connection connection = workerDataSource.getConnection();
             PreparedStatement call = connection.prepareStatement(
                 "CALL api.mark_order_paid(?)")) {

            call.setLong(1, verifiedOrderId);
            call.execute();
        }
    }
}
```

`verifiedOrderId` must come from a **verified payment event** matching business records; never expose a public API letting arbitrary clients call this method with arbitrary IDs. Inside the procedure lies another layer checking **DBMS state/evidence**. Per-tenant or per-user authorization needs other trusted mechanisms; the illustrative routine is intentionally restricted to the system-level payment worker.

If using `CallableStatement` with `{call ...}` escape syntax, verify the target driver's translation rules. For instance, pgJDBC has settings governing function/procedure call syntax; never assume `{call ...}` and `CALL ...` behave identically across all versions/DBMSs. The code above uses SQL `CALL` directly and binds the value via JDBC.

**Transactions:** The illustrative procedure contains no internal `COMMIT`/`ROLLBACK`; running a single `CALL` on an `autoCommit=true` connection lets the DBMS manage the statement's transaction. If the same business operation updates other tables or an outbox, the service must open **one transaction on the same connection** and explicitly commit/roll back. In PostgreSQL, `SECURITY DEFINER` procedures and procedures with a `SET` clause face specific restrictions on internal transaction control; do not design this procedure to call `COMMIT` inside itself.

## 9. Dynamic SQL Inside High-Privilege Procedures Is Even Riskier

Dynamic SQL inside a high-privilege routine opens an additional path for input into a powerful context. Consider this **wrong** idea:

```sql
-- WRONG: conceptual illustration only, never use in production.
-- p_table_name is a table name sent by the caller.
EXECUTE 'SELECT COUNT(*) FROM app.' || p_table_name;
```

Even without a SQL injection payload, a caller can pick **a table other than** the allowed business table. Proper identifier quoting only stops one class of syntax/injection bugs; it **does not grant valid authorization to inspect that table**.

In PostgreSQL PL/pgSQL, when choosing one table from a fixed set is **truly unavoidable**, a safer construction is:

```sql
-- Illustrative snippet inside PL/pgSQL after authentication/authorization.
-- v_source is assigned solely from literals inside CASE.
CASE p_source
    WHEN 'active'  THEN v_source := 'orders';
    WHEN 'archive' THEN v_source := 'archived_orders';
    ELSE
        RAISE EXCEPTION 'Unsupported source';
END CASE;

EXECUTE format(
    'SELECT COUNT(*) FROM app.%I WHERE tenant_id = $1',
    v_source
) INTO v_count USING p_authorized_tenant_id;
```

Two mechanisms carry separate responsibilities here:

1. `CASE` maps the client logical name to a **developer-chosen table allowlist**.
2. `format('%I', ...)` properly quotes the identifier, while `USING` binds the **data value**. Never use `format('%s', untrusted)` to splice arbitrary SQL syntax.

**This snippet is not a complete production routine**; in particular, `p_authorized_tenant_id` must be an authenticated/authorized tenant from a trusted source. If callers can choose any tenant freely, the routine still leaks row counts of other tenants **despite zero SQL injection**. Never grant `EXECUTE` on a routine counting cross-tenant data to unauthorized users.

Prefer **static SQL and fixed branches** whenever only a few tables/queries exist. Dynamic SQL is not strictly forbidden, yet every syntax-controlling input needs allowlists, scope limits, and permission testing.

## 10. `search_path`, Object Shadowing, and Routine Owners

A `SECURITY DEFINER` routine can be affected by **how PostgreSQL resolves names**. If the routine uses schema-unqualified table/function names and `search_path` includes a schema where low-privilege roles can create objects, an attacker can make SQL inside the routine reference an object **different from what the author intended**.

Defenses:

- **Schema-qualify** all application tables, views, and functions inside routines, e.g., `app.orders` instead of `orders`.
- Set a safe `SET search_path` on the routine containing only trusted schemas; place `pg_temp` last where applicable per PostgreSQL rules, and avoid schemas where callers hold `CREATE`.
- Audit `CREATE` and `USAGE` privileges on schemas, especially shared schemas; never assume everything in `public` comes from trusted sources.
- Use a **least-privilege** owner; never make superuser the routine owner just to silence permission errors.
- Check function/operator calls, type casts, and dynamic SQL: **schema-qualifying table names alone is insufficient** if other expressions can still resolve unexpectedly.
- Never rely on the caller session's `search_path`. High-privilege routines must configure their own safe execution environment.

In PostgreSQL, table owners can often **bypass row-level security (RLS)** on those tables unless appropriate enforcement is configured (such as `FORCE ROW LEVEL SECURITY`); `BYPASSRLS` roles and superusers follow separate rules. Because `SECURITY DEFINER` runs as the routine owner, it can alter how RLS policies apply compared to ordinary queries. **Never assume the web role's RLS automatically applies identically inside a high-privilege routine.**

When multiple tenants share a connection role, RLS policies relying on a session variable that clients or arbitrary SQL can set **are not a strong authentication boundary**. Evaluate trusted context-setting mechanisms, how pools reset sessions, `SET` spoofing risks, and consistency with prepared statements/routines. Where hard DBMS enforcement is required, consider isolated role/schema/privilege models or DBMS-verified authentication mechanisms.

## 11. Designing a Least-Privilege Matrix

To assess a system, write down **who can do what** before authoring `GRANT` statements. Example for an order-reading and payment-processing architecture:

| Component / role | Privileges to grant | Privileges NOT to grant |
| --- | --- | --- |
| Web reader | `SELECT` on scoped views/tables, or restricted read-only routines. | `UPDATE` receipts, `EXECUTE api.mark_order_paid`, DDL, and ownership. |
| Payment worker | `USAGE` on `api` and `EXECUTE` on the specific payment routine. | Direct edits to `app.orders` and `app.payment_receipts`, creating arbitrary routines/schemas. |
| Trusted payment verifier | Write receipt data after provider verification, per defined schema/constraints. | Changing order statuses via arbitrary general SQL when unnecessary. |
| Routine owner | Minimum privileges to read receipts and update order status, owning required procedures. | `SUPERUSER`, `BYPASSRLS`, database-wide admin rights. |
| Migration / deployment role | Create/alter schemas, tables, routines, and grant privileges per approved workflow. | Being used as the connection account for ordinary HTTP requests. |

**A role holding only `EXECUTE` can still wield very broad power** if the routine is written broadly. Therefore, inspect *routine bodies* and dependencies, not merely table-privilege lists.

In Java systems, role separation can be represented by two `DataSource`s configured with **different accounts**:

```text
webDataSource       -> DB role app_web_reader
paymentWorkerSource -> DB role payment_worker_role
migration tool      -> DB role schema_migrator (not used at runtime)
```

This is a recommended architecture, not an automatic JDBC feature. **Credentials** should be protected by a secret manager or deployment config, never hard-coded in Java, logged in URLs, or committed to source. A `DataSource`'s role is fixed when opening connections; applications should never let clients pick roles or `DataSource` names via HTTP parameters.

### Preventing Session State Leakage Across Pools

If an application must change `SET ROLE`, `search_path`, session variables, or security state on a connection, account for the **connection pool**. `Connection.close()` on a proxy typically returns the physical connection to the pool; certain DBMS-specific session states may not be reset by JDBC/pools the way the app expects.

It is safer to use **separate pools/accounts per purpose**, preventing a low-privilege request from receiving a physical connection carrying high-privilege state from an earlier request. When transaction-local variables are unavoidable, understand `SET LOCAL` scope and transaction endings clearly; never treat a caller-supplied variable as proof of authentication.

## 12. Auditing and Error Handling for High-Privilege Routines

Privileged actions must be **observable** without leaking data. On success, minimum audit records typically include:

- Trusted business event identifier or idempotency key (never blindly taken verbatim from clients).
- Authorized action name, e.g., `mark_order_paid`, and modified resource type.
- Server-generated timestamp, executing DB role/service, outcome, and request correlation ID.
- Business user if applicable, **only when identity was authenticated and crossed trust boundaries properly**.
- Categorized error info (permission, constraint, timeout, disconnect) instead of copying full exceptions/SQL with sensitive data.

**Distinguish in-transaction audits from out-of-transaction error logs:**

| Record type | Characteristics |
| --- | --- |
| Audit table in same transaction as order update | If the transaction rolls back, both the order change and audit row roll back. Suited for recording evidence of **committed** changes. |
| System/monitoring log outside transaction | Can capture **rejected or failed** calls even when DB rolls back; content and log viewers must be protected. |
| Outbox in same transaction | Useful for publishing events post-commit without emitting prematurely before data persists; consumers must be idempotent. |

Inside `SECURITY DEFINER` routines, `current_user` reflects the owner role executing the code, while `session_user` reflects the DB login account. **Neither identifies the HTTP end user** when the app uses a shared DB account. Never read `current_user` inside a definer procedure and record "end user paid."

### Never Expose Details on Authorization Failure

A `SQLException` may contain table names, constraints, SQL text, or driver internals. Never return `e.getMessage()` verbatim in HTTP responses. Standard handling:

1. **In service**: keep `SQLException` and `SQLState` for diagnostics; roll back if owning the transaction.
2. **In private logs**: log correlation ID, business step, error category, SQLState, and vendor code; mask/omit sensitive data.
3. **To clients**: return an appropriate normalized error (unauthorized, not found, or conflict), aligned with policy avoiding resource enumeration.

For instance, if an API clearly distinguishes "order does not exist" from "order exists but you lack access" for unauthorized callers, it can become an **order ID enumeration channel**. Not every app must collapse all errors into one code, yet differences must be **evaluated deliberately**.

### Transaction Failures and Indeterminate Commit Outcomes

In JDBC, distinguish failures during procedure execution, reading results, and commit. A `SQLException` does not guarantee the physical connection is dead, nor that the transaction rolled back. If the network drops right during `commit()`, the client may **not know whether the transaction committed**.

For payments, never auto-retry `CALL api.mark_order_paid(?)` on the broken connection and never insert a duplicate event into the DB. Use unique transaction/receipt IDs, reconcile DB state over a **fresh connection**, and enforce explicit idempotency. If rollback fails, preserve the primary exception and attach the rollback error via `addSuppressed()`.

## 13. Security Test Matrix: From the Caller's Privilege Perspective

Security tests must run against a **real DBMS and real roles**, not just mocked `PreparedStatement`s. Unit tests can prove a repository does not concatenate values into SQL; they cannot prove the DB account gets rejected when attempting to modify a table.

| Scenario | Expected outcome |
| --- | --- |
| Valid sort `created_at/total_amount` and `ASC/DESC` | Controller maps to enum and query runs in exact order for permitted tenant. |
| Sort by column name not in allowlist | Rejected **before** building SQL; unknown string never reaches `ORDER BY`. |
| Input containing quotes, special chars, or SQL syntax | Bound as data; does not alter query structure. |
| `LIKE` search with `%`, `_`, and escape char | When literal search is required, pattern is escaped properly; no unintended broad matches. |
| Accessing real `orderId` belonging to another tenant | Does not return or edit data; response reveals nothing beyond policy. |
| `app_web_reader` calls `api.mark_order_paid` | **Rejected by DBMS**, not just blocked in Java routing. |
| `payment_worker_role` runs `UPDATE app.orders` directly | **Rejected by DBMS** since role holds only `EXECUTE` on the routine. |
| Worker calls procedure without verified receipt | Does not update order; receives controlled business error. |
| Worker calls procedure with verified receipt and valid state | Updates exact single order; records outcome/audit properly. |
| Worker tries selecting order ID outside job scope | Controlled by trusted event source and DB rules/privileges; no arbitrary client path. |
| Caller creates object in writable schema | Routine does not resolve wrong object; `search_path` and schema qualification verified. |
| Role granted extra privilege via group membership | Re-verify effective privileges, not just direct `GRANT`s. |
| Enable RLS then call high-privilege routine | Verify whether actual policies apply as designed. |
| SQL error or timeout mid-procedure | Transaction and connection cleaned up properly; internal errors not returned to clients. |
| Duplicate payment event or disconnect on commit | No duplicate business write; status check/idempotency workflow handles recovery. |

In PostgreSQL, use **dedicated test accounts** per role, or `SET ROLE` in a test environment with valid permissions, to verify real privileges. Never run tests that create roles, alter grants, or kill connections in production.

Beyond functional tests, inspect internal routine dependencies: triggers, helper functions, views, default expressions, and other tables affected **indirectly**. A short stored procedure does not automatically have a small privilege surface if it invokes another high-privilege function or an unaudited trigger.

## 14. Severity-Based Risk Rating

Assessment should weigh **exploitability × impact**, not simply count dynamic SQL statements:

| Situation | Priority level | Why |
| --- | --- | --- |
| Client data concatenated directly as table name / SQL fragment | **Very high** | Client controls syntax bypassing allowlists. |
| `SECURITY DEFINER` routine with broad `EXECUTE` and uncontrolled dynamic SQL | **Very high** | Combines untrusted data with elevated DB privileges. |
| High-privilege routine accepts arbitrary ID without verifying permission/scope | **Very high** | Acts as a confused deputy even without SQL injection. |
| Routine owner holds unnecessary superuser or `BYPASSRLS` rights | **High** | Amplifies impact when routine logic has bugs. |
| `search_path` includes schema where low-privilege roles can `CREATE` | **High** | Increases risk of object-name resolution hijacking. |
| Sharing one powerful DB role across all pooled requests | **High** | Every app bug inherits broad blast radius. |
| Allowlist present yet tenant filter not from trusted context | **High** | Prevents SQL injection but fails to prevent row-level privilege escalation. |
| Query selects only among fixed enums, binds values, and uses least-privilege DB role | **Lower** | Syntax is bounded; still requires business and resource testing. |

Final severity also depends on affected data, effective privileges, authentication, call frequency, deployment environment, and active defenses. This table is a **review prioritization guide**, not an automated scoring formula for every system.

### Design Decision: Reject, Constrain, or Delegate?

- **Reject** when the goal is giving untrusted users a "SQL console" without matching sandboxing, authorization, statement limits, and resource controls.
- **Constrain** when only a few sort/filter fields are needed: pick fixed SQL statements or enum allowlists, and use `PreparedStatement` for values.
- **Delegate under control** when a worker genuinely needs a privileged action: grant `EXECUTE` on a narrow routine, least-privilege owner, check business invariants, and record audits.
- **Re-verify before expanding** whenever adding tables, schemas, functions, or privileges: one new grant/DDL can alter the trust boundary of existing routines.

## 15. Implementation Checklist for Dynamic SQL and High-Privilege Routines

1. **Classify inputs:** identify data values, identifiers, keywords, business filters, or full SQL statements.
2. **Bind all values:** use `PreparedStatement` or `USING` in PL/pgSQL; never concatenate untrusted values into SQL.
3. **Allowlist syntax:** let clients pick only among server-defined columns, sort directions, and operations.
4. **Check permissions per object:** `orderId`/`tenantId` must be checked against authenticated identity; bound queries can still escalate privileges.
5. **Separate DB roles:** readers, writers/workers, verifiers, and migrators never share high-privilege accounts.
6. **Grant least-privilege DB rights:** `GRANT` only needed tables/views/routines; check `PUBLIC`, role memberships, and default privileges.
7. **Narrow routines:** use static SQL when possible; accept only needed inputs, check state/evidence before updating.
8. **Lock down definer context:** non-superuser owner, safe `search_path`, schema-qualify objects, and block unintended `CREATE`.
9. **Evaluate RLS:** never assume caller policies apply inside owner-privileged routines.
10. **Protect pooled sessions:** prevent `SET ROLE`, search path, or security variables from leaking across connection reuse.
11. **Bound resources:** cap `LIMIT`, filter lengths, timeouts, call rates, and expensive query generation.
12. **Handle errors and audits safely:** never return driver/DB details to clients; log both committed changes and rejected calls.
13. **Handle transactions/idempotency:** never retry privileged operations after indeterminate commit outcomes without reconciling.
14. **Test real privileges:** run under permitted and denied roles, with multi-tenant data, malformed inputs, and failure cases.
15. **Review after every migration:** DDL, privilege, trigger, helper-function, or driver changes can alter the security surface.

## 16. Key Takeaways

In **JDBC**, `PreparedStatement` **separates values from SQL syntax**, yet cannot arbitrarily parameterize table names, column names, and keywords. When dynamic SQL is necessary, use **server-controlled allowlists**, bind values, and always restrict **authorized data scope**. A stored procedure or function running with elevated privileges is a **powerful delegation point**, never inherently safe simply because logic resides inside the DBMS: ensure a least-privilege owner, revoke overly broad `EXECUTE`, guard `search_path`/RLS, check permissions and business conditions **inside** the routine, and verify using real roles.

Practical conclusion: **SQL injection, row-level privilege escalation, and routine-based privilege escalation are three distinct risks**. Blocking one does not automatically block the other two. A resilient design combines **parameterized JDBC, service-layer authentication and authorization, proper DBMS `GRANT`/RLS, transaction management, auditing, and integration testing** on the real driver and database system.
