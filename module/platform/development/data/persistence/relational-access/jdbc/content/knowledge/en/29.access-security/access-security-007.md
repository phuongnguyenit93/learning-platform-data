# Isolating Schemas or Data Sources by User Scope

> **Chapter:** Access Security  
> **Context:** Java applications using **JDBC** via `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, and transactions to access relational data for multiple users, organizations, or customers (*tenants*). Primary examples use Java 17+ and PostgreSQL; SQL mechanisms such as Row-Level Security and `search_path` are DBMS-specific.

A document management system serves multiple companies. Alice belongs to Company A, Bob belongs to Company B. Both have a document with internal ID `42`. When Alice calls the API to download a document, how do we guarantee the SQL does not mistakenly fetch Bob's document? If the program uses a JDBC pool, a connection that previously served A may be handed to B; is there a way to guarantee old schema or tenant state does not linger?

This is the problem of **data isolation by access scope** (*tenant isolation / data isolation*). One approach uses shared tables filtered by `tenant_id`. Another creates a **separate schema** per tenant. A third provisions a **separate connection source (`DataSource`)** pointing to a database or database account corresponding to the tenant. Each option has different operational costs and defense strength; no `Connection.setSchema()` call automatically replaces authorization checks.

This lesson focuses on combining the isolation model with **connection/transaction ownership, SQL parameterization, connection pool configuration, DBMS privileges, and cross-access testing**. The goal is not only querying "the right data" in the normal case, but **never accessing the wrong data when tenant context is missing, wrong IDs are passed, the driver/pool reuses connections, or errors occur mid-transaction**.

## 1. Distinguishing User, Tenant, Schema, and DataSource

These concepts are often conflated:

| Concept | Example | Role |
|---|---|---|
| **Principal / user** | Logged-in Alice | Identity from authentication |
| **Tenant** | Company A or Workspace A | Data scope / administrative unit; one user may belong to multiple tenants |
| **Authorization** | Alice has permission to read A's documents | Decision made after authenticating identity |
| **Schema** | `tenant_a.documents` | Namespace holding tables, views, functions… inside a database; does not prove privilege isolation on its own |
| **Database** | Dedicated database for A | Storage unit / logical database depending on DBMS |
| **DataSource** | A `javax.sql.DataSource` configured for A | Factory issuing JDBC `Connection`s; may or may not be pooled |
| **Connection pool** | Pool holding 10 connections to the database | Mechanism reusing physical connections; **does not automatically guarantee tenant isolation** |
| **Database role/user** | `app_a_reader` | Identity/privileges enforced by the DBMS for SQL in a session |

**Authentication answers "who is calling?"; authorization answers "which scope may this person enter?"; isolation answers "how do SQL and the DBMS prevent data of other scopes from being read or modified?"**

Do not infer from `userId` that every individual needs a separate database or pool. With hundreds of thousands of users, that creates unmanageable numbers of connections and infrastructure objects. Isolation is usually designed **per tenant/organization/workspace**, while per-user rights are checked within the tenant via ACLs, roles, or application/database policies.

### Most Important Security Rule

**The Tenant ID used to route or filter data must come from an authenticated and authorized context**, never directly trusted from a query parameter such as `?tenantId=...`.

If users are allowed to select a workspace in a request, the backend must verify that the user is an authorized member of that workspace **before obtaining a DataSource, selecting a schema, or running SQL**. Then pass an approved tenant identifier throughout the use case.

## 2. Common Data Isolation Models

| Model | Physical organization | Pros | Risks and costs |
|---|---|---|---|
| **Shared table with `tenant_id`** | `documents(tenant_id, document_id, ...)` | Fewer schemas/pools, simple migrations, centralized ops | Missing tenant filter in one SQL query leaks data; needs RLS/extra policies |
| **Schema per tenant** | `tenant_a.documents`, `tenant_b.documents` in same DB | Clear namespaces, partial independence of schema/privileges | Must run migrations across many schemas; `search_path`/pool state and DB privileges are error-prone |
| **Database per tenant** | `db_a`, `db_b` | Clearer admin/backup/resource boundaries depending on infra; separate users possible | Many databases, migrations, monitoring, backups, and connection pools |
| **Dedicated cluster/instance per tenant group** | Group A on cluster 1, Group B on cluster 2 | Fits strict resource-isolation needs | High orchestration complexity/cost, routing and failover challenges |
| **Hybrid** | Small tenants shared; large tenants in dedicated DBs | Balances cost and isolation needs | Tenant migration, routing, and version migrations are more complex |

**Isolation strength does not depend solely on the model name.** If all tenants share a DB role with `SELECT` across all schemas, a SQL bug or injection can still read across tenants despite separate schemas. Conversely, a shared table with **Row-Level Security (RLS)** and proper DB privileges can defend far better than merely remembering to write `WHERE tenant_id = ?` in the application.

Selection criteria also include tenant count, data per tenant, independent backup/restore needs, compliance requirements, region portability, latency, migration cost, resource isolation needs, and existing operational models.

## 3. Where to Enforce: From Request to JDBC

An architecturally sound path:

```mermaid
flowchart TD
    A["HTTP request / message"] --> B["Authentication: identify principal"]
    B --> C["Authorization: verify tenant membership and action permission"]
    C --> D{"Tenant permitted?"}
    D -->|No| X["Reject before DB access"]
    D -->|Yes| E["Create AuthorizedTenantContext"]
    E --> F["Select DataSource / schema / tenant predicate"]
    F --> G["One Connection for use case/transaction"]
    G --> H["PreparedStatement and ResultSet"]
    H --> I["Commit / rollback and close"]
```

Do not let DAOs guess the tenant from a thread-local that might be forgotten to be cleared, or take values directly from requests. Establish an **explicit contract**: a trusted component determines the tenant, the service uses that exact tenant, and the DAO never receives two conflicting tenant identifiers.

Conceptual Java example:

```java
record AuthorizedTenantContext(
    java.util.UUID tenantId,
    java.util.UUID principalId
) {}

// Conceptual example: requireAccess must perform real permission checks.
AuthorizedTenantContext context =
    authorizationService.requireAccess(
        authenticatedPrincipal,
        requestedTenantId,
        "DOCUMENT_WRITE"
    );

documentService.create(context, newDocument);
```

`authorizationService`, `authenticatedPrincipal`, and `newDocument` here are illustrative names for application components; they are **not** JDBC-provided classes or variables.

An `AuthorizedTenantContext` has security meaning only if it **cannot be arbitrarily instantiated from unverified data**. In real applications, restrict where the context can be created and enforce membership, role, tenant status, and object-level permission checks before use.

## 4. Shared-Table Model: Composite Keys and Tenant Predicates

Suppose the system has a shared PostgreSQL database where each document belongs to a tenant:

```sql
CREATE SCHEMA app_data;

CREATE TABLE app_data.documents (
    tenant_id UUID NOT NULL,
    document_id UUID NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    owner_user_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (tenant_id, document_id)
);

CREATE INDEX documents_by_tenant_created
    ON app_data.documents (tenant_id, created_at DESC, document_id);
```

The **composite primary key** allows the same `document_id` to exist in two different tenants while ensuring unambiguous identification. With child tables such as `document_comments`, consider foreign keys including the tenant:

```sql
CREATE TABLE app_data.document_comments (
    tenant_id UUID NOT NULL,
    document_id UUID NOT NULL,
    comment_id UUID NOT NULL,
    content TEXT NOT NULL,

    PRIMARY KEY (tenant_id, document_id, comment_id),
    FOREIGN KEY (tenant_id, document_id)
        REFERENCES app_data.documents (tenant_id, document_id)
);
```

The composite foreign key prevents a comment record in tenant A from referencing a document in tenant B via `document_id` alone. DBMS constraints supplement Java-layer defenses; they do not replace reader/writer authorization.

### Properly Scoped SQL Statements

```sql
-- Read a document the current tenant is allowed to access.
SELECT document_id, title
FROM app_data.documents
WHERE tenant_id = ?
  AND document_id = ?;

-- Update exactly one row within the same tenant.
UPDATE app_data.documents
SET title = ?
WHERE tenant_id = ?
  AND document_id = ?;

-- Delete exactly one row within the tenant.
DELETE FROM app_data.documents
WHERE tenant_id = ?
  AND document_id = ?;
```

**Every operation**—reads, updates, deletes, batches, joins, exports, and aggregates—must respect tenant boundaries. Queries like `SELECT COUNT(*)` or `SELECT EXISTS(...)` can also disclose information about other tenants if predicates are missing.

A risky design:

```sql
-- Wrong: ignores tenant; may read or modify another tenant's document.
SELECT document_id, title
FROM app_data.documents
WHERE document_id = ?;
```

Even when `document_id` is a hard-to-guess random UUID, **never treat unpredictability as an authorization mechanism**. Check tenant/roles and enforce constraints in the DBMS.

## 5. JDBC DAO with Explicit Tenant Predicates

The following DAO receives a caller-owned connection, binds values with `PreparedStatement`, and returns explicitly scoped results:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import java.util.UUID;

record DocumentSummary(UUID documentId, String title) {}

final class DocumentDao {

    Optional<DocumentSummary> find(
            Connection connection,
            UUID authorizedTenantId,
            UUID documentId
    ) throws SQLException {

        String sql = """
            SELECT document_id, title
            FROM app_data.documents
            WHERE tenant_id = ? AND document_id = ?
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setObject(1, authorizedTenantId);
            ps.setObject(2, documentId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                return Optional.of(new DocumentSummary(
                    rs.getObject("document_id", UUID.class),
                    rs.getString("title")
                ));
            }
        }
    }

    void insert(
            Connection connection,
            UUID authorizedTenantId,
            UUID documentId,
            UUID ownerUserId,
            String title,
            String body
    ) throws SQLException {

        String sql = """
            INSERT INTO app_data.documents (
                tenant_id, document_id, owner_user_id, title, body
            ) VALUES (?, ?, ?, ?, ?)
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setObject(1, authorizedTenantId);
            ps.setObject(2, documentId);
            ps.setObject(3, ownerUserId);
            ps.setString(4, title);
            ps.setString(5, body);

            if (ps.executeUpdate() != 1) {
                throw new SQLException("Expected one inserted document");
            }
        }
    }

    int rename(
            Connection connection,
            UUID authorizedTenantId,
            UUID documentId,
            String title
    ) throws SQLException {

        String sql = """
            UPDATE app_data.documents
            SET title = ?
            WHERE tenant_id = ? AND document_id = ?
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setString(1, title);
            ps.setObject(2, authorizedTenantId);
            ps.setObject(3, documentId);
            return ps.executeUpdate();
        }
    }
}
```

This example uses **PostgreSQL JDBC** to bind and read `UUID` types with `setObject`/`getObject(..., UUID.class)`. Vendor type mapping must be verified on the target driver; for DBMSs storing UUIDs as `CHAR/BINARY`, binding may differ.

The DAO **does not** call `getConnection()` itself when given a connection by the service for a shared transaction; it never calls `commit()`, `rollback()`, or `close()` on the caller's connection. The DAO closes only the statements/result sets it creates.

**Do not interpret `0` updated rows as "the document definitely does not exist."** With RLS policies, a row belonging to another tenant may be hidden and appear non-existent. The API should return a message aligned with the security contract, avoiding disclosing the existence of records in other tenants.

## 6. Strengthening Defense with PostgreSQL Row-Level Security

A `tenant_id = ?` predicate depends on every application SQL statement. One coding mistake in a new query can leak data. PostgreSQL supports **Row-Level Security (RLS)** so the DBMS enforces row-level policies as an added layer of defense.

Example policy: the database allows operations only on rows whose `tenant_id` matches the tenant context set in the transaction.

### 6.1. Enabling RLS and Declaring the Policy

Assume infrastructure created an application role **`app_runtime` that does not own tables, lacks `BYPASSRLS`, and is not a superuser**. Role creation and login provisioning are handled at provisioning time, not per request.

```sql
ALTER TABLE app_data.documents ENABLE ROW LEVEL SECURITY;

-- Force regular table owners to also be subject to RLS.
-- Superuser / BYPASSRLS roles remain exceptions per PostgreSQL.
ALTER TABLE app_data.documents FORCE ROW LEVEL SECURITY;

CREATE POLICY document_tenant_isolation
ON app_data.documents
FOR ALL
TO app_runtime
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::UUID
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::UUID
);

GRANT USAGE ON SCHEMA app_data TO app_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE
ON app_data.documents TO app_runtime;
```

Explanation:

- `USING` filters which rows the application can **see / operate on**, depending on statement type.
- `WITH CHECK` restricts data **inserted or new state after UPDATE**, preventing moving a row to another tenant outside the policy.
- `current_setting('app.tenant_id', true)` fetches PostgreSQL's context variable; `true` allows returning `NULL` when the setting is unset.
- `NULLIF(..., '')::UUID` prevents cast errors when a transaction-local setting has ended and PostgreSQL returns an empty string in certain cases. If the setting is absent/NULL, comparing against tenant UUID does not succeed, so no access opens.
- `FORCE ROW LEVEL SECURITY` reduces the risk of an owner accidentally bypassing policy, yet does not replace using a non-owner runtime role.
- **RLS is a policy layered on top of table privileges.** The runtime role still needs appropriate `GRANT`s and must not hold admin rights that disable policies.

To test missing context, use the actual runtime role inside a test transaction. With no tenant set, `SELECT` sees no rows per the policy above; inserting a row not matching the policy is rejected. Never test solely with a superuser or `BYPASSRLS` role, as they do not reflect application boundaries.

### RLS with Application-Set Variables Has Security Limits

**The `app.tenant_id` variable is not a PostgreSQL-generated authentication proof.** If an attacker can run arbitrary SQL under the same `app_runtime` role, they can attempt changing the context variable via SQL and reading another tenant. Therefore:

1. **Tenant context must originate from trusted authorization**, never untrusted input.
2. Use `PreparedStatement` with parameterization and never concatenate arbitrary SQL.
3. Keep the runtime role least-privilege; do not grant unneeded DDL/`BYPASSRLS`/owner rights.
4. If the threat model demands isolation even if application SQL code is abused, consider **separate DB roles/credentials per tenant or separate databases**; a custom setting on a shared DB role does not establish that boundary alone.
5. For highly sensitive data, build complete policies covering child tables, views, `SECURITY DEFINER` functions, exports, and routine execution rights; enabling RLS on a single table is not enough.

## 7. Setting Tenant Context Properly in a JDBC Transaction

In PostgreSQL, context can be set **only for the current transaction** via `set_config(name, value, is_local=true)`. This is superior to a session variable persisting across connection borrows, since a connection pool can reuse a physical connection for the next tenant.

However, `is_local=true` only behaves as intended inside an explicit transaction. Thus the mandatory sequence in the example is:

1. Service receives an **authorization-approved tenant**.
2. Borrow a `Connection`.
3. `setAutoCommit(false)` before running the SQL setting context.
4. Execute `SELECT set_config('app.tenant_id', ?, true)` **on that connection**.
5. Invoke multiple DAOs with **that exact connection**.
6. Commit or roll back. PostgreSQL automatically ends the transaction-local setting scope.
7. Close/return the connection to the pool without retaining references for reuse.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

public final class TenantJdbc {
    @FunctionalInterface
    public interface SqlWork<T> {
        T run(Connection connection) throws SQLException;
    }

    private final DataSource dataSource;

    public TenantJdbc(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public <T> T inTenantTransaction(
            UUID authorizedTenantId,
            SqlWork<T> work
    ) throws SQLException {

        Objects.requireNonNull(
            authorizedTenantId, "authorizedTenantId"
        );
        Objects.requireNonNull(work, "work");

        try (Connection connection = dataSource.getConnection()) {
            // This method explicitly owns the local JDBC transaction.
            // It does not accept a connection already in a caller transaction.
            if (!connection.getAutoCommit()) {
                throw new SQLException("Expected an idle auto-commit connection");
            }

            connection.setAutoCommit(false);

            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                setLocalTenant(connection, authorizedTenantId);

                T result = work.run(connection);

                connection.commit();
                transactionEnded = true;
                return result;

            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;

                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                throw failure;

            } finally {
                // Do not re-enable autoCommit when rollback outcome is uncertain.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException resetFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
        }
    }

    private static void setLocalTenant(
            Connection connection, UUID tenantId
    ) throws SQLException {

        String sql = """
            SELECT set_config('app.tenant_id', ?, true)
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setString(1, tenantId.toString());

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Tenant context was not set");
                }
            }
        }
    }
}
```

Calling the DAO inside the authorized scope:

```java
DocumentDao dao = new DocumentDao();
TenantJdbc tenantJdbc = new TenantJdbc(dataSource);

// authorizedTenantId must be verified at the authorization layer.
Optional<DocumentSummary> document =
    tenantJdbc.inTenantTransaction(
        authorizedTenantId,
        connection -> dao.find(
            connection, authorizedTenantId, requestedDocumentId
        )
    );
```

The call snippet assumes `authorizedTenantId` and `requestedDocumentId` come from appropriate context/input; only `authorizedTenantId` must be the output of authorization. To perform an `INSERT`, the callback also receives that connection, calls `dao.insert(...)`, and returns; `TenantJdbc` commits if the entire callback succeeds.

**Scope of applicability:** `TenantJdbc` is for local JDBC transactions where the service owns the `Connection`. In Spring/JTA or container-managed transaction environments, use the framework's transaction manager and transaction-participating connection; do not call `dataSource.getConnection()` and `commit()` as an independent transaction.

### Why Not Use `SET app.tenant_id = 'A'` on Pooled Connections?

A **session-level** variable can persist after `Connection.close()` if the pool does not reset that custom variable. Request B might borrow A's physical connection and see A's context if code forgets to set context or setting fails.

With `set_config(..., true)` inside an explicit transaction, PostgreSQL scopes the value to the transaction; on commit/rollback, the local value expires. Still, **do not treat that as a guarantee that all session attributes are reset by the pool**: `setSchema()`, `search_path`, roles, and other session variables may follow different rules. Test connection reuse and always **fail closed** when tenant context is absent.

### What If Rollback or Close Also Fails?

When a DAO throws `SQLException`, the code above attempts rollback and attaches any rollback error via `suppressed`. If rollback fails, it **does not re-enable auto-commit**, because flipping false to true can commit an open transaction. The connection is closed/returned to the pool per implementation; the pool must discard or reset broken connections per policy.

If `commit()` fails close to database execution, the outcome may be **indeterminate**, regardless of what rollback subsequently reports. Write operations should use stable request/document IDs and reconcile via a fresh connection before retrying. Setting tenant context properly does not replace idempotency design.

## 8. RLS Is Not the Only Way to Prevent Cross-Tenant Access

A multi-layered model is usually stronger than a single layer alone:

| Layer | Example | What does it prevent? |
|---|---|---|
| Authentication | Verify principal | Prevents anonymous/spoofed access at application layer |
| Authorization | Check principal has access to tenant and document | Prevents users from picking another tenant |
| Tenant predicate | `WHERE tenant_id = ?` in SQL | Avoids accidental operations when DAO follows contract |
| Composite PK/FK | `(tenant_id, document_id)` | Prevents cross-tenant references in table relationships |
| RLS | PostgreSQL `USING`/`WITH CHECK` | Blocks some queries missing tenant filters |
| DB role/GRANT | Low-privilege runtime role, no `BYPASSRLS` | Narrows allowed SQL scope |
| Separate routing | Separate pool/DB credentials per tenant | Strengthens boundaries when infra/role isolation is needed |
| Audit/test/observability | Alice/A and Bob/B tests, log tenant IDs | Detects regressions and cross-access incidents |

RLS typically applies per table, so audit **new tables, views, functions, routines, joins, and export paths**. A view or function with elevated privileges can alter security semantics per DBMS and configuration; test with the actual runtime role, not just the owner role.

When joining two tables that both have `tenant_id`, ensure the join condition includes the tenant too:

```sql
-- Assume document_comments has tenant_id and document_id.
SELECT d.document_id, d.title, c.comment_id, c.content
FROM app_data.documents AS d
JOIN app_data.document_comments AS c
  ON c.tenant_id = d.tenant_id
 AND c.document_id = d.document_id
WHERE d.tenant_id = ?
  AND d.document_id = ?;
```

Joining on `document_id` alone can mismatch rows when IDs are only unique **within each tenant**, even if the main query filters by tenant. RLS policies must also be deployed on `document_comments` rather than assuming a parent table's policy automatically protects child tables.

## 9. Schema-Per-Tenant Model

If each tenant has its own schema, the database can be organized as:

```text
database: multi_tenant_app
  ├── schema tenant_alpha
  │     ├── documents
  │     └── document_comments
  ├── schema tenant_beta
  │     ├── documents
  │     └── document_comments
  └── schema shared
        └── schema_migrations
```

PostgreSQL example:

```sql
-- Run at provisioning/migration time, never per request.
CREATE SCHEMA tenant_alpha;
CREATE SCHEMA tenant_beta;

CREATE TABLE tenant_alpha.documents (
    document_id UUID PRIMARY KEY,
    title TEXT NOT NULL
);

CREATE TABLE tenant_beta.documents (
    document_id UUID PRIMARY KEY,
    title TEXT NOT NULL
);
```

Advantages include separating table names by namespace, allowing distinct permission policies, and supporting certain schema-level backup/migration workflows. However, **a schema is not inherently a security boundary**: `USAGE` on schemas and table read/write rights are governed by DB roles. If the application role has full access on both `tenant_alpha` and `tenant_beta`, a sufficiently privileged SQL query can still access both via qualified names.

### 9.1. Two Ways to Select a Schema from JDBC

**Approach 1 — write the schema-qualified name in SQL** after looking it up from a trusted registry:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.regex.Pattern;

static String safeTenantSchema(String schemaFromRegistry) {
    // Illustrative policy: only system-allocated names.
    // Syntax validation does NOT replace tenant ownership checks.
    if (schemaFromRegistry == null ||
        !Pattern.matches("tenant_[a-z0-9_]{1,50}", schemaFromRegistry)) {
        throw new IllegalArgumentException("Invalid schema name");
    }
    return schemaFromRegistry;
}

static String readTitle(
        Connection connection,
        String trustedSchema,
        java.util.UUID documentId
) throws SQLException {

    String schema = safeTenantSchema(trustedSchema);

    // PostgreSQL identifier quoted. schema comes only from registry
    // of an authorization-approved tenant.
    String sql = "SELECT title FROM \"" + schema
        + "\".documents WHERE document_id = ?";

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setObject(1, documentId);

        try (ResultSet rs = ps.executeQuery()) {
            return rs.next() ? rs.getString("title") : null;
        }
    }
}
```

**Never use a client-supplied schema name directly.** `PreparedStatement` does not allow binding identifiers such as table/schema names with `?`. The regex check above only avoids dangerous identifier syntax; **authorization and the tenant → schema mapping in the registry determine which schema is valid for the request**. A trusted registry must also forbid system schemas, duplicate names, and unauthorized config mutations.

**Approach 2 — change the connection's schema/search path** using `Connection.setSchema(String)` where supported by the driver:

```java
// Illustrates only connection-state manipulation.
// Not a standalone complete transaction method.
String original = connection.getSchema();

try {
    connection.setSchema(trustedSchemaFromAuthorizedRegistry);
    // Execute SQL only after tenant permissions are verified.
} finally {
    connection.setSchema(original);
}
```

**Risks of Approach 2:** schema state is **connection/session state**, which can linger when a pooled physical connection is reused, depending on driver/pool. `setSchema()` may be unsupported or map differently across DBMSs. Calling `setSchema(original)` in `finally` can also fail and mask the primary SQL exception unless suppressed exceptions are managed.

If using Approach 2, the service must manage the entire boundary:

1. Verify tenant and schema from the registry.
2. Save the initial schema on the newly borrowed connection.
3. Set the schema and run SQL within a scope dedicated strictly to that tenant.
4. Complete the transaction and restore the schema before returning the connection.
5. If restoration fails or the connection is broken, **stop using the handle** so the pool discards/resets it per policy.
6. Test against the exact DBMS/driver/pool to ensure no old schema state leaks to new requests.

**Never treat `setSchema` as an "authorization check."** The database still applies the connected role's privileges; if the role can access other schemas via qualified names or alter `search_path`, this merely picks a default namespace.

### 9.2. `search_path` and Unqualified Object Names

In PostgreSQL, `search_path` affects resolution of unqualified table, function, and object names. If users can influence `search_path` or a schema where they hold object-creation rights, SQL using unqualified names can resolve to unintended objects.

When building security boundaries, prefer:

- Never granting `CREATE` on schemas in the search path to runtime roles unnecessarily.
- Never taking `search_path` from client input.
- Considering **schema-qualified SQL** for critical objects.
- Auditing functions with elevated privileges (`SECURITY DEFINER`), since object resolution can affect privileged execution paths.
- Testing behavior after returning a connection to the pool and when a request lacks tenant context.

## 10. Separate DataSource or Database per Tenant Model

When tenants need dedicated databases/credentials, the application can use a **DataSource router**:

```mermaid
flowchart TD
    A["Authenticated + AuthorizedTenantContext"] --> B["TenantDataSourceRouter"]
    B --> C{"Permitted Tenant ID"}
    C -->|A| D["DataSource A / Pool A"]
    C -->|B| E["DataSource B / Pool B"]
    C -->|Unconfigured| F["Fail closed"]
    D --> G["Database/role A"]
    E --> H["Database/role B"]
```

Business code must never synthesize database URLs from `tenantId`. Bootstrap/provisioning creates preconfigured `DataSource`s and the router looks them up by an **authorized** tenant ID.

### 10.1. Simple Router Example

```java
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

public final class TenantDataSourceRouter {
    private final Map<UUID, DataSource> routes;

    public TenantDataSourceRouter(Map<UUID, DataSource> routes) {
        this.routes = Map.copyOf(routes);
    }

    public DataSource forAuthorizedTenant(UUID authorizedTenantId) {
        Objects.requireNonNull(authorizedTenantId, "authorizedTenantId");

        DataSource selected = routes.get(authorizedTenantId);

        if (selected == null) {
            throw new IllegalStateException(
                "No DataSource configured for authorized tenant"
            );
        }
        return selected;
    }
}
```

Usage in a service:

```java
DataSource selected =
    router.forAuthorizedTenant(authorizedTenantId);

try (Connection connection = selected.getConnection();
     PreparedStatement ps = connection.prepareStatement(
         "SELECT document_id, title FROM documents WHERE document_id = ?"
     )) {

    ps.setObject(1, requestedDocumentId);

    try (ResultSet rs = ps.executeQuery()) {
        // Map results and close resources while still in scope.
    }
}
```

This code assumes **each `DataSource` connects to a database holding only data provisioned for that tenant**, or at least the pool's role is restricted to that exact tenant scope. If two `DataSource`s point to the same database and role with full privileges across all tenants, selecting the right router entry **does not yet establish a strong DBMS boundary**.

Note: `forAuthorizedTenant` is named after its contract, yet the method **does not authenticate users itself**. Callers must verify permissions beforehand and pass the right tenant; never mistake a method name for access control.

### 10.2. Pool Cost with Many DataSources

If each tenant has a dedicated pool, total connections can grow rapidly:

```text
Active tenants             = 200
Maximum pool size / tenant = 10
Maximum total slots        = 2,000
```

With multiple application instances, the configured total multiplies across instances. Even when idle pools do not open the full maximum, **connection limits and lifecycles must still be managed**. Never instantiate `new HikariDataSource(...)` **per request** or per DAO call.

Practical strategies:

- Create pools for bounded sets of active tenants with explicit lifecycles.
- Size pools based on workload and database limits rather than defaulting to 10 for every tenant.
- Consider grouping tenants across shared databases/pools with appropriate roles and row policies.
- Close pools when tenants are deprovisioned or the app shuts down; never close a pool after every request.
- Monitor active/idle/pending/acquisition timeouts per tenant and database.
- Cap simultaneously active pools/tenants; define handling for unrouted tenants.

**Do not equate "one DataSource per user" with "more secure."** If every user gets a pool, large systems quickly exhaust connections and become unmanageable. Security comes from authentication, authorization, database privileges, credential/schema/DB isolation, and testing; pool count is not a security metric.

## 11. Combining Schema Isolation with DB Roles/GRANTs

With schema-per-tenant, **distinct roles** can enforce limits at the DBMS layer instead of relying solely on the application choosing the right schema.

Conceptual PostgreSQL example:

```sql
-- Assume role tenant_alpha_app was created during provisioning.
GRANT USAGE ON SCHEMA tenant_alpha TO tenant_alpha_app;
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA tenant_alpha
TO tenant_alpha_app;

-- Do NOT GRANT privileges on tenant_beta to tenant_alpha_app.
-- Use a separate tenant_beta_app role with privileges on tenant_beta.
```

Easily missed details:

- `USAGE` on a schema and table privileges are **different** privileges.
- Privileges on tables created in later migrations may need `ALTER DEFAULT PRIVILEGES` or explicit GRANT steps; check who owns objects and who runs migrations.
- A role inheriting privileges of another role via membership/inheritance, or invoked through privileged views/functions, can expand access scope.
- If the runtime role owns tables/schemas or holds broad admin rights, designed boundaries can be bypassed.
- Pools typically bind to fixed credentials/roles; giving each tenant a separate role may require separate DataSources or strictly tested role-switching mechanisms.

Granting privileges at the database creates a barrier even when a query omits a tenant filter. However, **database privileges do not replace per-document/object authorization** within the same tenant. For instance, Alice and a colleague both belong to A, yet only Alice may read a confidential document; a shared role for A cannot distinguish the two users.

## 12. Transactions, Connection Pools, and Tenant Context Leakage Risks

A standard JDBC transaction is tied to **one `Connection`**. DAOs within the same use case must use the connection selected for that tenant.

```text
Request A
  - authorize tenant A
  - borrow connection #17
  - set tenant/schema context for A
  - DAO 1 + DAO 2 + DAO 3 (same connection)
  - commit/rollback
  - cleanup/close -> pool

Request B
  - authorize tenant B
  - borrow logical connection (may reuse physical #17)
  - set tenant/schema context for B, never inheriting A
  - query + commit/rollback
  - cleanup/close -> pool
```

Typical bugs:

| Design flaw | Potential consequence | Safeguard |
|---|---|---|
| DAO calls `getConnection()` inside a transaction already holding tenant context | New connection lacks context or leaves transaction, causing wrong/inconsistent queries | Service passes one connection throughout |
| `setSchema(A)` then returning pooled connection without reset | Request B may use namespace A | Guaranteed cleanup and reuse tests; prefer routing/schema-qualified SQL where suitable |
| Using session-level tenant variable | Value may survive into the next borrow | Transaction-local context and fail closed |
| Taking tenant from HTTP header without verification | User modifies header to probe another tenant | Authorization before routing |
| Caching only by `document_id`, missing tenant | Serves A's cached result to B | Tenant-scoped cache keys + proper authorization |
| Batch has items from multiple tenants while setting one context | Reads/writes wrong scope, policy error, or mixed data | Partition batches by tenant and check each item |
| Background job lacks auth context | Queries without tenant or reuses stale context | Properly privileged service/job principal and explicit context |
| Calling `setAutoCommit(true)` when rollback failed | Can accidentally commit an open transaction | Reset only after transaction has cleanly ended |
| Transaction reads/writes across two different DataSources | `rollback()` on connection A does not roll back B | Design distributed transaction/saga/outbox if genuinely needed |

**Do not try to "recover" a broken connection by switching tenant/schema and rerunning SQL.** After a network failure, abort, or failed rollback, stop using the handle, let the pool check/discard the physical connection per policy, and use a fresh connection for the next attempt.

### Uncertainty Boundary on Commit

If commit loses its response, the database may have committed while Java sees `SQLException`. If the request uses a new `document_id` on every retry, unintended duplicates can be created. Store a stable ID/idempotency key **scoped to the tenant** and query to reconcile on the exact DataSource/schema/RLS context before deciding to retry. Never reconcile across a different route, as that can lead to wrong conclusions or data leaks.

## 13. When to Choose Which Model?

| Project conditions | Option often worth considering | What to verify |
|---|---|---|
| Very many small tenants, uniform schema, cost optimization | Shared table with `tenant_id`, composite keys, and RLS if supported | Policies on all tables/roles, fail closed, cross-access tests |
| Many tenants needing separate namespaces and migrations | Schema-per-tenant | Privileges/search path, migration cost, schema/session rollback |
| Large tenants needing dedicated backup/restore or resources | Database-per-tenant or tenant groups | Pool counts, provisioning, credentials, migrations, monitoring |
| Strict isolation even under app SQL bugs | Separate DB/role/credentials; combined with authorization checks | Actual infra isolation level, shared admin/backup paths |
| One user authorized across multiple tenants | Tenant context selected after authz per request | Each request uses only one verified tenant; avoid cache/context leaks |
| Legitimate cross-tenant job | Dedicated admin job privilege, separate execution path | Auditing, privilege limits, never give default runtime role BYPASSRLS |
| Highly dynamic tenant count | Bounded router/pool lifecycle | Prevent unbounded pool creation and block unprovisioned tenants |

**No model eliminates the need for testing.** Shared tables can be guarded by strong policies; dedicated databases can still be misrouted; separate schemas can still use overly broad roles. What matters is defining the threat model and placing boundaries in **both the application and the DBMS**.

## 14. Cross-Access Testing: A Mandatory Part of the Design

A few tests proving "Alice can read Document A" are insufficient. You must test **wrong users, wrong tenants, colliding IDs, pool reuse, and concurrently changing data**.

### Integration Test Matrix

| Scenario | Setup | Expected result |
|---|---|---|
| Read within permitted tenant | Alice authorized for A, `document_id = X` in A | Returns Document A |
| Cross-tenant read | Alice belongs only to A, requests tenant B | Blocked at authorization **before SQL** |
| Referencing B's ID while in A | Alice picks A, sends ID existing only in B | Does not return B's record |
| Colliding IDs across A/B | Both tenants have `document_id = X` | Exact record per tenant, no mix-up |
| Cross-tenant UPDATE/DELETE | Alice sends ID existing only in B while in A | Does not modify/delete B, matching row count or policy |
| INSERT spoofing tenant | Context A while SQL tries inserting `tenant_id=B` | Rejected by RLS `WITH CHECK` |
| Missing tenant context | Runtime role queries RLS without setting `app.tenant_id` | Sees no rows / cannot write |
| Wrong DB role | Role A attempts SELECT from schema B | Database rejects via GRANT |
| Pool reuse A → B | Two sequential requests, forcing physical session reuse | B does not see A's tenant context/schema |
| Mid-transaction error | First SQL succeeds, second SQL fails | Rolls back all changes, leaks no context |
| Background job | Run job without valid principal/tenant | Fails closed or uses dedicated authorized job principal |
| Cross-tenant cache | Same document ID with different payloads | Cache key/context never serves A's data to B |
| Reporting/export | `COUNT(*)`, joins, batches, and exports | Sees only data within granted scope |
| Policy/migration update | Add tenant-related table or column | Security tests continue passing on new schema |

### Testing PostgreSQL RLS Without Context

When testing **fail-closed** behavior, use a connection logged in as the real runtime role and ensure no tenant setting remains active:

```sql
BEGIN;

-- With the policy in Section 6, without a valid app.tenant_id
-- this SELECT returns no tenant data.
SELECT document_id, title
FROM app_data.documents;

ROLLBACK;
```

In test environments, note that if the connection previously set a **session-level** setting, the test is no longer truly "missing context." Run on a clean session or properly reset settings and verify state. With `set_config(..., true)`, use only inside an explicit transaction; confirm no context remains once the transaction ends.

### Testing Two Tenants Reusing a Connection

A test suite should run these steps on a small-sized pool:

1. Use runtime principal A, verify tenant A; set RLS context A in a transaction and read document A.
2. Commit/roll back and close the logical connection.
3. Use runtime principal B, verify tenant B; borrow a connection from the pool.
4. **Before setting B**, if the RLS policy relies strictly on transaction-local context, attempt a protected read in a clean transaction: **must not see A's data**.
5. Set B, query the same `document_id`, and confirm only record B is returned; never A.
6. Repeat along exception/rollback paths and confirm the pool never re-issues a connection with unsafe state.

Do not use `Connection.toString()` or object identity as proof the same physical session was reused. You may use test/pool instrumentation or a DBMS-provided session ID to observe it directly; the ultimate proof remains **zero cross-tenant data access**, regardless of which physical session is handed out.

## 15. Operations, Migrations, and Safe Observability

Isolating tenant data does not end at a SQL statement:

- **Provisioning:** new tenants receive IDs, schemas/databases/roles at the right tier; grant privileges and run migrations in a controlled sequence.
- **Migrations:** with schema-per-tenant, track each schema's version; avoid tenant A having a column B lacks, breaking routers/DAOs.
- **Deprovisioning:** revoke routes/credentials/pools, handle stored data and backups per policy; never reuse old tenant identifiers carelessly.
- **Backup/restore:** a shared database can make restoring a single tenant harder; separate databases simplify that in some setups while multiplying backup artifacts.
- **Pool management:** with multiple DataSources, total maximum connections across all application instances must fit within the DBMS budget.
- **Observability:** log request ID, approved principal/tenant ID, route ID, SQL operation, duration, and row counts; **never log sensitive data** or credentials.
- **Security testing:** add cross-tenant tests in CI for every endpoint/DAO, including batches, jobs, and reporting.
- **Schema/role audits:** periodically verify runtime roles hold no DDL, owner, `BYPASSRLS`, or unintended cross-tenant privileges.

**Do not infer from a log showing the right tenant ID that the database actually used the right tenant.** Verification requires combining query tests, DB constraints, policies, actual routing, and data-layer audit logs.

## 16. Common Mistakes and Fixes

| Mistake | Why is it dangerous? | Fix |
|---|---|---|
| Using `tenantId` from request without checking membership | User can pick another tenant | Authorize before all routing/queries |
| Relying only on hard-to-guess UUIDs and skipping tenant predicate | ID is an identifier, not permission | Composite keys, RLS/ACL, and authorization checks |
| Using `WHERE document_id = ?` on shared tables | Can read/edit rows of other tenants | Always include `tenant_id` and composite keys |
| Joining only on `document_id` | Mismatches colliding IDs across tenants | Include `tenant_id` in join condition |
| Enabling RLS yet testing as superuser | Tests bypass policies | Test using runtime role without BYPASSRLS |
| Letting users pick `search_path` or schema | Can target unauthorized namespaces | Trusted registry, least privilege, no SQL identifier injection |
| Treating `setSchema()` as authorization | It only changes default namespace | Separate DB GRANT/roles and authz |
| Leaving schema/tenant variables across pool without reset | Next request inherits prior context | Transaction-local context, cleanup, and reuse tests |
| Creating a DataSource/pool per user/request | Too many physical connections | Router managing bounded pools per tenant/group |
| DAO borrowing its own connection inside a transaction | Context/transaction gets dropped | Service passes the same connection |
| Caching by document ID without tenant | Cross-tenant leak despite valid SQL | Tenant-aware cache keys and authz |
| Using RLS custom setting as SQL injection defense | Arbitrary SQL can overwrite setting | PreparedStatement, tight DB rights, consider role/DB isolation |
| Skipping exports, batches, and background jobs | Infrequent paths still read/write across tenants | Enforce tenant scope on every data path |
| Retrying failed commit with new ID / wrong route | Duplicates or cross-tenant reconciliation errors | Stable IDs, reconcile on exact tenant |

## 17. Practice Exercises

1. **Classification:** describe differences among shared-table with `tenant_id`, schema-per-tenant, and database/DataSource-per-tenant. State each approach's isolation strength and pool/migration cost.
2. **Create shared tables:** implement `app_data.documents` with `PRIMARY KEY (tenant_id, document_id)` and `document_comments` with a composite foreign key.
3. **Write a safe DAO:** implement `find`, `insert`, `rename` using `PreparedStatement` and `tenant_id` passed from an authorization-checked service. Test two tenants using the same `document_id`.
4. **Enable RLS:** create a least-privilege runtime role, enable `ENABLE/FORCE ROW LEVEL SECURITY` and `USING/WITH CHECK` policy; verify reads without context and inserts for another tenant.
5. **Bind transaction-local tenant:** use `TenantJdbc.inTenantTransaction()` with `set_config(..., true)` to run two DAOs on one connection and commit/roll back. Read data after rollback to confirm no partial commit.
6. **Test pool leaks:** run two requests A → B through a small pool; verify transaction B inherits none of A's context on both success and failure paths.
7. **Separate schemas:** create `tenant_alpha.documents` and `tenant_beta.documents`. Write a router fetching schemas from a registry without concatenating client input into SQL; test `setSchema()` in a test environment and verify cleanup.
8. **Separate roles:** create a test role with privileges only on `tenant_alpha`, run `SELECT` against `tenant_beta.documents`, and verify rejection.
9. **DataSource routing:** create two test DataSources pointing to two distinct databases/roles; implement `TenantDataSourceRouter`, ensure unrouted tenants are blocked, and calculate total connection budgets as tenants scale.
10. **Check less-obvious paths:** write cross-tenant tests for `COUNT(*)`, joins, batch updates, exports, and caching with colliding document IDs.
11. **Design threat model:** analyze cases where an attacker guesses UUIDs, tampers with tenant headers, triggers SQL injection, or exploits pool state. Pick appropriate defense layers per scenario.
12. **Migration plan:** propose how to add a column across 500 tenants when each has its own schema; address version tracking, migration rollback, monitoring, and privilege controls.

### Pre-Production Checklist

- [ ] Tenant ID is determined from authentication **and** authorization, never trusting direct input.
- [ ] Shared-table, schema-per-tenant, or database/DataSource-per-tenant is explicitly chosen per threat model.
- [ ] Every DAO, JOIN, aggregate, batch, export, and background job enforces the right tenant scope.
- [ ] `PreparedStatement` binds values; dynamic schema/table names come solely from a trusted registry/allowlist.
- [ ] Separate schemas have tightly configured `USAGE`/table/role privileges, not relying only on `search_path`.
- [ ] If using RLS, policies are tested with the real runtime role, without `BYPASSRLS`.
- [ ] RLS context is set within an explicit transaction scope, never leaking to subsequent pool borrows.
- [ ] Services own transaction boundaries, sharing one connection across DAOs when atomicity is needed.
- [ ] Auto-commit or schema is never arbitrarily reset when rollback fails or connections break.
- [ ] Routers never create pools per request and maintain a total connection budget.
- [ ] Cache keys, idempotency keys, logs/audits, and reconciliation include full tenant scope.
- [ ] Cross-access integration tests exist for colliding object IDs and pool reuse.
- [ ] Provisioning, migration, backup, credential rotation, and deprovisioning procedures exist.

**Completion criteria:** the learner distinguishes user, tenant, schema, database, `DataSource`, and pool; chooses an isolation model fitting security and operational requirements; uses authorized tenant context, composite keys, and parameterized SQL; implements PostgreSQL RLS with transaction-local context or trusted-registry schema/DataSource routing; ensures pooled connections do not leak tenant state; and builds tests preventing cross-tenant reads and writes in JDBC applications.
