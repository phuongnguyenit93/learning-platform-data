# Ensuring Authorization Predicates Are Always Present in JDBC Queries

In the **Access Security** chapter, an especially dangerous flaw is running **valid SQL that lacks data-scoping predicates by user or organization**. No SQL injection is needed: a single `SELECT` missing `tenant_id`, an `UPDATE` filtering only by `id`, or a `COUNT(*)` without the same authorization scope can expose data or modify another person's records.

With **JDBC**, Java applications access relational databases via drivers and `DataSource`, using `PreparedStatement` to parameterize SQL, `ResultSet` to read results, and transactions for consistent CRUD. However, **parameterization does not automatically add authorization conditions**. Applications must be designed so every query capable of reaching protected data enforces the exact authenticated scope.

This lesson uses a multi-tenant document system with document owners and tenant managers. The same approach applies to projects, departments, permission groups, medical records, or any data source with a "who may view and edit which rows" policy.

After this lesson, you will be able to:

- Distinguish **authentication, authorization, business filtering, and SQL injection**.
- Apply **deny by default / fail closed** when authorization context is missing.
- Place `tenant_id`, `owner_user_id`, and permission conditions directly into `SELECT`, `COUNT`, `UPDATE`, and `DELETE`.
- Avoid `OR`, `JOIN`, dynamic query, pagination, and batch bugs that drop authorization scope.
- Structure the Java/JDBC layer so **creating unscoped queries is difficult**, while using Row-Level Security (RLS) as an added defense layer where the DBMS supports it.
- Write tests verifying **another tenant's/user's data cannot be read or modified**, even when record identifiers are guessed.

## 1. Four Concepts Easily Confused

| Concept | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is making the request? | Logged-in user `user_id = 41` |
| **Authorization** | What may this user do to which resources? | View only documents they own in tenant 7 |
| **Business filtering** | Which dataset subset within their allowed scope does the user want? | Only documents with `status = 'ACTIVE'` |
| **SQL parameterization** | How do we pass values into SQL without turning values into SQL syntax? | `WHERE tenant_id = ? AND status = ?` |

All four are necessary and **do not replace one another**.

For instance, this SQL query already uses a placeholder:

~~~sql
SELECT id, title FROM documents WHERE id = ?;
~~~

It prevents the `id` parameter from being interpreted as SQL syntax, yet **does not check tenant or owner**. If the application accepts `id` from `/documents/100`, a user can try IDs of other documents. This is **Broken Object Level Authorization (BOLA/IDOR)**.

A query with an explicit permission scope:

~~~sql
SELECT id, title
FROM documents
WHERE tenant_id = ?
  AND id = ?
  AND owner_user_id = ?;
~~~

The three values must come from different sources:

- `tenant_id`: tenant authenticated by the server and **verified as accessible to the user**.
- `id`: resource requested by the user, which is **untrusted** input.
- `owner_user_id`: user identity authenticated by the server, **never taken from the request body to decide permissions**.

**Core principle:** Access permissions must govern **which rows SQL is allowed to touch**, not merely whether already-fetched rows get displayed.

## 2. Data Model Underlying Row-Level Authorization

Suppose a multi-tenant document system has two tables. The following DDL targets DBMSs supporting foreign keys, transactions, and `BIGINT`:

~~~sql
CREATE TABLE tenant_users (
    tenant_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    owner_user_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, owner_user_id)
        REFERENCES tenant_users (tenant_id, user_id)
);
~~~

Here, `id` only needs to be unique **within a tenant**; hence the **full record key** is `(tenant_id, id)`.

Suppose the data is:

| tenant_id | id | owner_user_id | title |
| ---: | ---: | ---: | --- |
| 7 | 100 | 41 | Plan A |
| 7 | 101 | 42 | Report B |
| 8 | 100 | 51 | Contract C |
| 8 | 102 | 51 | Document D |

Two tenants can both have a document `id = 100` **by numeric ID**. A query with only `WHERE id = 100` could read both records. Even when IDs are globally unique, **tenant checks remain mandatory**: ID unpredictability is not an authorization mechanism.

### Example Policy

For clear SQL semantics, assume the following policy is approved:

1. **MEMBER**: may read, edit, and delete only documents in the **current tenant** **owned by themselves**.
2. **TENANT_MANAGER**: may read and manage **all documents in the current tenant**, never across tenants.
3. Unauthenticated users, non-members of the tenant, or users lacking a valid role: **no access**.

This policy serves to teach SQL construction. In real applications, replace it with the permission matrix approved by your product/security teams. Never assume every app allows managers to view all documents.

## 3. Authorization Context Must Be Created Server-Side

A common mistake:

~~~java
// UNSAFE: tenantId taken directly from request parameter.
long tenantId = Long.parseLong(request.getParameter("tenantId"));
repository.findByTenant(tenantId);
~~~

If a user in tenant 7 sends `tenantId=8`, a SQL statement with `WHERE tenant_id = ?` will still query the wrong scope.

Proper workflow:

~~~mermaid
flowchart LR
    A["Request + token/session"] --> B["Authenticate identity"]
    B --> C["Verify tenant and membership role"]
    C --> D["Create trusted AccessScope"]
    D --> E["Repository selects scope-bound SQL"]
    E --> F["PreparedStatement binds parameters"]
    F --> G["DBMS returns rows within scope"]
~~~

Responsibilities of the authentication/authorization layer:

- Verify token/session signature, expiration, issuer, and required constraints.
- Verify the account is still active and holds membership in the selected tenant.
- Determine roles from a trusted source such as system permissions or verified claims aligned with permission-update policies.
- Reject when tenant, role, or membership is missing; **never default to the first tenant or query globally**.
- If switching tenants in the UI, verify membership in the target tenant before constructing a new scope.

An illustrative data type:

~~~java
import java.util.Objects;

enum TenantRole {
    MEMBER, TENANT_MANAGER
}

record AccessScope(
        long tenantId,
        long actorUserId,
        TenantRole role
) {
    AccessScope {
        if (tenantId <= 0 || actorUserId <= 0) {
            throw new IllegalArgumentException(
                "Tenant and actor must be valid"
            );
        }
        Objects.requireNonNull(role, "role");
    }

    boolean isManager() {
        return role == TenantRole.TENANT_MANAGER;
    }
}
~~~

**Trust-boundary note:** a constructor checking positive numbers and `role != null` **cannot prove the user actually holds that role**. `AccessScope` must only be instantiated by the component that authenticated and authorized the caller; never let a controller construct scope from client-supplied `tenantId`, `actorUserId`, or `role`.

If an organization requires immediate permission revocation, stale role claims inside a token may be insufficient. Define a policy checking permission versions, short token lifetimes, or re-checking permissions in the DB when appropriate.

## 4. Authorization Predicates Are Mandatory; UI Filters Are Optional

In every query, separate:

- **Mandatory authorization predicate**: always present, constructed from trusted `AccessScope`.
- **Optional business predicate**: user-selectable, yet can only **narrow** the authorized row set.

For example, user 41 in tenant 7 wants documents with status `ACTIVE` or `REVIEW`:

~~~sql
SELECT d.id, d.title, d.status
FROM documents d
WHERE d.tenant_id = ?
  AND d.owner_user_id = ?
  AND (d.status = ? OR d.status = ?)
ORDER BY d.id;
~~~

Never write:

~~~sql
-- WRONG: the second OR branch can bypass tenant and owner.
SELECT d.id, d.title, d.status
FROM documents d
WHERE d.tenant_id = ?
  AND d.owner_user_id = ?
  AND d.status = ?
   OR d.status = ?;
~~~

Because `AND` has higher precedence than `OR`, the flawed query equals:

~~~sql
WHERE (
    d.tenant_id = ?
    AND d.owner_user_id = ?
    AND d.status = ?
) OR d.status = ?;
~~~

Thus, **any row matching the final OR status** can appear regardless of tenant and owner.

### What If Multiple Valid OR Conditions Exist?

Wrap optional conditions **inside a parenthesized group** after the permission predicate:

~~~sql
WHERE d.tenant_id = ?
  AND d.owner_user_id = ?
  AND (
      d.status = ?
      OR d.title LIKE ?
  );
~~~

If business rules have an "owner or shared user" policy, that is also an `OR` expression, yet **every authorized branch must stay within the common tenant** and rely on a verified sharing relationship. Never add `OR 1 = 1` or request-controlled conditions as a "quick filter bypass."

### Mistakes with Missing Filter Values

~~~java
// Risky: authorization filter vanishes when actorId is null.
if (actorId != null) {
    sql.append(" AND owner_user_id = ?");
}
~~~

If the actor cannot be determined, the right behavior is **denying access** rather than running a broader query.

**Fail closed:** missing scope or permission predicate → explicit failure, never "return all data so the user doesn't hit an error."

## 5. Using `PreparedStatement` with Explicitly Scoped SQL

A safe repository should expose purpose-built methods like `findVisibleById(scope, id)` rather than offering `findById(id)` and expecting callers to remember permission filters externally.

Java 17+ example for the policy in Section 2:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

record Document(
    long tenantId, long id, long ownerUserId,
    String title, String status, long version
) {}

public final class DocumentRepository {
    public Optional<Document> findVisibleById(
            Connection conn, AccessScope scope, long documentId
    ) throws SQLException {
        Objects.requireNonNull(conn, "conn");
        Objects.requireNonNull(scope, "scope");

        String sql = scope.isManager()
            ? """
              SELECT tenant_id, id, owner_user_id,
                     title, status, version
              FROM documents
              WHERE tenant_id = ? AND id = ?
              """
            : """
              SELECT tenant_id, id, owner_user_id,
                     title, status, version
              FROM documents
              WHERE tenant_id = ?
                AND id = ?
                AND owner_user_id = ?
              """;

        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setLong(1, scope.tenantId());
            ps.setLong(2, documentId);

            if (!scope.isManager()) {
                ps.setLong(3, scope.actorUserId());
            }

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                return Optional.of(new Document(
                    rs.getLong("tenant_id"),
                    rs.getLong("id"),
                    rs.getLong("owner_user_id"),
                    rs.getString("title"),
                    rs.getString("status"),
                    rs.getLong("version")
                ));
            }
        }
    }
}
~~~

### Why Two SQL Templates Are Sound

The SQL template is selected based on the **verified role**, not arbitrary request parameters. Both always include `tenant_id = ?`; MEMBER additionally includes `owner_user_id = ?`.

Compared to a complex condition with `OR` or an `isAdmin` flag:

- Each permission path has SQL that is easy to read and review.
- When adding a new role, the repository must **add an explicit policy**, never defaulting to unfiltered access.
- Each query can be measured and tested independently.
- No user-supplied table or column names enter SQL.

**Important:** `scope.isManager()` is trustworthy only when the authentication layer verified the role within that tenant. Constructing `AccessScope(..., TENANT_MANAGER)` from client input breaks this design.

### What Should Be Returned When a Document Is Not Found?

`Optional.empty()` can have at least three causes: no document with that ID, document in another tenant, or user lacks permission. Applications often avoid leaking details to curb resource enumeration; for example, returning a "not found or unauthorized" response per API policy.

**Do not run an extra `SELECT` without permission predicates just to distinguish 404 vs. 403** if the caller has no right to probe resource existence. Doing so can disclose that a sensitive record exists.

## 6. Rules Applying to Every CRUD Operation

Authorization conditions are not only for `SELECT`. They must attach to **rows permitted to be modified or deleted**.

| Operation | Conditions to enforce |
| --- | --- |
| `SELECT` single row | `tenant_id` + view permission by owner/role/sharing |
| `SELECT` list | Scope in `WHERE` **before** `ORDER BY`/`LIMIT` |
| `COUNT/SUM/EXISTS` | Same permission scope as list; never reveal counts outside scope |
| `INSERT` | Tenant/owner taken from trusted scope, validate valid relationships |
| `UPDATE` | Scope in the **UPDATE statement itself**; optionally add version against overwrites |
| `DELETE` | Scope in the **DELETE statement itself**; delete only permitted rows |
| `UPSERT` | Both insert and conflict/update paths must preserve tenant, keys, and permissions |
| `BATCH` | Every bind iteration preserves trusted scope; roll back per policy |
| `JOIN/CTE` | Never pull unauthorized rows into results or observable intermediate calculations |

### 6.1. `INSERT`: Never Trust `tenant_id` from the Request

~~~java
static int insertOwned(
        Connection conn, AccessScope scope,
        long newId, String title
) throws SQLException {
    String sql = """
        INSERT INTO documents (
            tenant_id, id, owner_user_id,
            title, status, version
        )
        VALUES (?, ?, ?, ?, ?, 0)
        """;

    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        // Both tenant and owner come from the authenticated context.
        ps.setLong(1, scope.tenantId());
        ps.setLong(2, newId);
        ps.setLong(3, scope.actorUserId());
        ps.setString(4, title);
        ps.setString(5, "DRAFT");

        return ps.executeUpdate();
    }
}
~~~

Input validation such as `newId > 0`, `title` length limits, and business rules are still necessary. The composite foreign key `(tenant_id, owner_user_id)` in the illustrative schema helps block linking a document to a member **belonging to another tenant**.

When inserting a document on behalf of someone else, policy must explicitly grant that permission (e.g., TENANT_MANAGER with a valid owner in the same tenant), rather than reusing `insertOwned` and accepting an arbitrary `owner_user_id`.

### 6.2. `UPDATE`: Check Permissions Inside the SQL Statement Itself

**Unsafe:**

~~~java
// Wrong: separate check, then write filters only by id.
if (canEditDocument(scope, documentId)) {
    executeUpdate("UPDATE documents SET title = ? WHERE id = ?");
}
~~~

Between check and write, permissions or resource state can change (*time-of-check/time-of-use race*); the write could also alter a document with the same `id` in another tenant.

**Better pattern for an owning MEMBER:**

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static boolean renameIfOwnedAndUnchanged(
        Connection conn, AccessScope scope,
        long documentId, long expectedVersion, String newTitle
) throws SQLException {
    String sql = """
        UPDATE documents
        SET title = ?, version = version + 1
        WHERE tenant_id = ?
          AND id = ?
          AND owner_user_id = ?
          AND version = ?
        """;

    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setString(1, newTitle);
        ps.setLong(2, scope.tenantId());
        ps.setLong(3, documentId);
        ps.setLong(4, scope.actorUserId());
        ps.setLong(5, expectedVersion);

        return ps.executeUpdate() == 1;
    }
}
~~~

Meaning:

- `tenant_id` prevents writing across organizations.
- `owner_user_id` enforces owner rights under the example policy.
- `version` is an **optimistic locking** predicate preventing overwriting newer edits.
- `executeUpdate() == 0` may mean not found, unauthorized, or version conflict; do not leak the cause if API policy forbids it.
- Do not auto-retry with the stale `expectedVersion`. Reload/resolve conflict per business logic.

For a TENANT_MANAGER allowed to edit any document in the tenant, use a **dedicated write path with verified role** and keep `tenant_id = ?` in the `UPDATE`. Never drop the owner predicate in the MEMBER method simply because a request sends `isManager=true`.

### 6.3. `DELETE`: Never Broaden Scope

~~~java
static boolean deleteOwned(
        Connection conn, AccessScope scope, long documentId
) throws SQLException {
    String sql = """
        DELETE FROM documents
        WHERE tenant_id = ?
          AND id = ?
          AND owner_user_id = ?
        """;

    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setLong(1, scope.tenantId());
        ps.setLong(2, documentId);
        ps.setLong(3, scope.actorUserId());
        return ps.executeUpdate() == 1;
    }
}
~~~

If tables have `ON DELETE CASCADE`, deleting one row can delete dependent rows as well. Design **same-tenant** foreign keys, check affected counts, and require permission to delete related resources per policy.

## 7. `JOIN` and Foreign Keys: Avoid Joining Data Across Tenants

In multi-tenant systems, filtering the primary table is necessary yet **not always enough** if a `JOIN` pulls matching child data from another tenant.

Suppose there is a table:

~~~sql
CREATE TABLE document_tags (
    tenant_id BIGINT NOT NULL,
    document_id BIGINT NOT NULL,
    tag_id BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, document_id, tag_id),
    FOREIGN KEY (tenant_id, document_id)
        REFERENCES documents (tenant_id, id)
);
~~~

Appropriate query for MEMBER:

~~~sql
SELECT d.id, d.title, t.tag_id
FROM documents AS d
JOIN document_tags AS t
  ON t.tenant_id = d.tenant_id
 AND t.document_id = d.id
WHERE d.tenant_id = ?
  AND d.owner_user_id = ?
  AND t.tag_id = ?
ORDER BY d.id;
~~~

In this query:

1. `WHERE d.tenant_id = ?` establishes the user's tenant.
2. `WHERE d.owner_user_id = ?` restricts documents to the owner per policy.
3. `ON t.tenant_id = d.tenant_id` binds tag data of the **same tenant**.
4. The composite foreign key ensures linked rows cannot point to another tenant's document, regardless of whether application code wrote the JOIN properly.

**Mistake to avoid:**

~~~sql
-- Wrong when document_id is only unique within each tenant:
SELECT d.id, t.tag_id
FROM documents d
JOIN document_tags t ON t.document_id = d.id
WHERE d.tenant_id = ?;
~~~

This can join another tenant's tags when two tenants share `document_id = 100`.

### `LEFT JOIN`: Misplacing Conditions Can Change Semantics

When retrieving documents even without tags, place table `t`'s filter inside `ON`:

~~~sql
SELECT d.id, d.title, t.tag_id
FROM documents d
LEFT JOIN document_tags t
  ON t.tenant_id = d.tenant_id
 AND t.document_id = d.id
 AND t.tag_id = ?
WHERE d.tenant_id = ?
  AND d.owner_user_id = ?;
~~~

Moving `t.tag_id = ?` into `WHERE` effectively turns it into an inner join, dropping untagged rows. That is a query-semantics bug; also ensure permission conditions on the primary table remain enforced.

### `EXISTS`, `CTE`, and `UNION`

With `EXISTS`, correlate subqueries using **both tenant and document keys**:

~~~sql
SELECT d.id, d.title
FROM documents d
WHERE d.tenant_id = ?
  AND d.owner_user_id = ?
  AND EXISTS (
      SELECT 1
      FROM document_tags t
      WHERE t.tenant_id = d.tenant_id
        AND t.document_id = d.id
        AND t.tag_id = ?
  );
~~~

With `UNION ALL`, each branch returning sensitive data must be checked for permissions **individually**; tenant filtering in one branch does not protect the other branch.

Do not assume "filtering on the outside" of a complex query is always safe when inner subqueries aggregate, count, sort, or limit over unauthorized data. Verify **observable result semantics**, not just superficial SQL string matching.

## 8. Pagination and Aggregations Must Use the Same Permission Scope

A common mistake is paginating or counting before filtering permissions in Java:

~~~java
// UNSAFE AND SEMANTICALLY WRONG:
List<Document> page = queryAny100Documents();
page.removeIf(d -> !canView(scope, d));
~~~

Consequences:

- Unauthorized data has already crossed from the DB into application memory, where it can be logged, cached, or exposed by other paths.
- A page may end up with only a few rows even when many valid rows remain in the DB.
- `totalCount`, statistics, or "X records remaining" messages can leak unauthorized data.
- Inefficient on large datasets.

**Right:** apply permissions in SQL **before** `ORDER BY`, `LIMIT`, and `OFFSET`:

~~~sql
-- Example for MEMBER on PostgreSQL/MySQL:
SELECT id, title, status
FROM documents
WHERE tenant_id = ?
  AND owner_user_id = ?
  AND id > ?
ORDER BY id
LIMIT ?;
~~~

`id > ?` is a keyset cursor; `LIMIT ?` is PostgreSQL/MySQL syntax, not portable across all DBMSs. Other DBMSs may use `FETCH FIRST` or equivalent pagination features.

Apply the same policy for totals:

~~~sql
SELECT COUNT(*)
FROM documents
WHERE tenant_id = ?
  AND owner_user_id = ?;
~~~

And aggregations:

~~~sql
SELECT status, COUNT(*) AS row_count
FROM documents
WHERE tenant_id = ?
  AND owner_user_id = ?
GROUP BY status;
~~~

**Note:** If a search query lists documents filtered by `status` or `title`, the `COUNT(*)` used for displaying "total results" must share the **exact same permission conditions and business filters**. Never add permissions only to the list query.

### Technique to Avoid Losing Mandatory Conditions

In a repository, create **purpose-specific** methods:

- `listVisibleForMember(scope, filters, cursor)`
- `listVisibleForManager(scope, filters, cursor)`
- `countVisible(scope, filters)`
- `existsVisibleById(scope, id)`
- `updateOwned(scope, ...)`

Each method holds verified, tested SQL. Never expose `searchAllDocuments(String arbitraryWhereClause)` to controllers hoping callers remember to append `tenant_id`.

## 9. Dynamic SQL: Parameterize Values Only, Allowlist Structure

Dynamic SQL commonly involves filters, sorting, or field selection. `PreparedStatement` secures **values**, yet placeholders cannot substitute table names, column names, or SQL keywords.

For example:

~~~sql
-- WRONG intent: placeholder does not replace column name.
SELECT id, title
FROM documents
WHERE tenant_id = ?
ORDER BY ?;
~~~

`ORDER BY ?` typically evaluates as a **constant expression value**, not the column name the user wants to sort by.

The proper way is **selecting structure from a fixed application-defined set**, while still binding values:

~~~java
static String sortClause(String requestedSort) {
    return switch (requestedSort) {
        case "id_asc" -> " ORDER BY id ASC";
        case "id_desc" -> " ORDER BY id DESC";
        case "title_asc" -> " ORDER BY title ASC, id ASC";
        default -> throw new IllegalArgumentException(
            "Unsupported sort"
        );
    };
}
~~~

Apply it to a base query that **already enforces permission predicates**:

~~~java
String sql = """
    SELECT id, title, status
    FROM documents
    WHERE tenant_id = ?
      AND owner_user_id = ?
    """ + sortClause(requestedSort);
~~~

Never concatenate `requestedSort` directly into SQL. When optional conditions exist, append them as **`AND (...)`**, keeping the mandatory permission clause intact and unbypassable.

### Limits of "Appending a WHERE String Everywhere"

A helper like `appendTenantPredicate(sql)` can break when SQL contains `GROUP BY`, `UNION`, `WITH`, subqueries, `OR` clauses, or comments. Never base security on regex-rewriting arbitrary SQL strings.

Safer alternatives:

1. Repositories return **fixed-scope queries** per use case.
2. Query builders using an AST or explicit condition structure, with permission predicates **enforced** by type/interface.
3. DBMS policies such as RLS as a secondary defense, especially with many complex SQL paths.

Do not mistake a test checking for the substring `"tenant_id"` in SQL as proof of proper authorization. `tenant_id = ? OR 1 = 1` contains that word while bypassing the scope.

## 10. Transactions and Batches: Every Step Must Stay Within Scope

When a business workflow spans multiple SQL statements, each statement needs permission review. A valid `SELECT` does not rescue a subsequent `UPDATE` missing its scope filter.

Example workflow updating status across multiple documents in a tenant:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;

static void markOwnedReviewed(
        Connection conn,
        AccessScope scope,
        List<Long> ids
) throws SQLException {
    String sql = """
        UPDATE documents
        SET status = 'REVIEWED', version = version + 1
        WHERE tenant_id = ?
          AND id = ?
          AND owner_user_id = ?
        """;

    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        for (long id : ids) {
            ps.setLong(1, scope.tenantId());
            ps.setLong(2, id);
            ps.setLong(3, scope.actorUserId());
            ps.addBatch();
        }

        int[] counts = ps.executeBatch();
        if (counts.length != ids.size()) {
            throw new SQLException("Incomplete batch result");
        }

        for (int count : counts) {
            if (count == Statement.SUCCESS_NO_INFO) {
                // Only know the command succeeded.
                // If business logic requires exact 1 row, verify further.
                throw new SQLException(
                    "Unable to verify updated row count"
                );
            }
            if (count != 1) {
                throw new SQLException(
                    "Document not found or insufficient permissions"
                );
            }
        }
    }
}
~~~

**This method does not commit**: the service layer must own `Connection`, set `autoCommit = false`, invoke needed steps, and `commit()` when all succeed; on error it must `rollback()`, handling rollback/indeterminate-commit errors properly.

`ids` is input data requiring count limits and format validation. On every bind iteration, `tenant_id` and `actorUserId` still come from `AccessScope`, never per-item from the request. `PreparedStatement` prevents SQL injection, while `WHERE` governs which rows may be modified.

**Do not treat count `0` as a technical error to retry infinitely.** It can indicate an attempt to modify an unauthorized row or a missing document. If business rules require "all-or-nothing," roll back the entire transaction.

## 11. Row-Level Security (RLS): A Defense Layer Below the Application

When the DBMS supports **Row-Level Security**, row-filtering policies can be enforced inside the database. This provides strong **defense in depth** if a developer forgets `WHERE tenant_id = ?` in a query.

This section uses **PostgreSQL** for illustration; RLS syntax and support are **not portable** across all DBMSs.

### 11.1. Tenant Isolation Policy

Assume the DB account used by the application is role `app_runtime`, **not a superuser, without BYPASSRLS, and not the table owner**.

~~~sql
-- Run by an appropriately privileged admin/migration account.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_guard
ON documents
FOR ALL
TO app_runtime
USING (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')::BIGINT
)
WITH CHECK (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')::BIGINT
);

-- Depending on owner management strategy, consider:
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

GRANT SELECT, INSERT, UPDATE, DELETE
ON documents TO app_runtime;
~~~

This is a **tenant-level policy**, not the complete owner/role policy from Section 2. The application still enforces MEMBER vs. TENANT_MANAGER rules; if DBMS enforcement of owner constraints is also desired, design matching policies/roles and verify how policies combine.

**Watch out with PostgreSQL:** Multiple *permissive* policies combine with **OR**, not AND. One accidentally broad policy can nullify the restriction of another policy. With multiple policies, understand permissive/restrictive combinations, `USING`/`WITH CHECK`, role privileges, and test each operation. Never assume "having one tenant policy" automatically means every other policy also enforces tenant isolation.

### 11.2. If Tenant Is Missing, Access Must Close

The function:

~~~sql
current_setting('app.tenant_id', true)
~~~

returns the transaction/session setting if present, and `NULL` when absent. In the policy expression, `tenant_id = NULL` never evaluates to `TRUE`, so **no rows pass through**. `NULLIF(..., '')::BIGINT` also turns empty strings into `NULL`; non-numeric values trigger an error instead of becoming a global query.

This works only if the executing DB role **is actually subject to RLS**, the policy is active, and no bypass exists. Superusers, `BYPASSRLS` roles, or table owners in some setups can bypass RLS. `FORCE ROW LEVEL SECURITY` covers table owners yet does not override superuser/BYPASSRLS rules.

### 11.3. Bind Tenant to the **Current Transaction**, Never Leaking to Other Connections

In PostgreSQL, transaction-local settings are set via `set_config(..., true)`:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void setPostgresTenantForTransaction(
        Connection conn, AccessScope scope
) throws SQLException {
    if (conn.getAutoCommit()) {
        throw new SQLException(
            "Manual transaction required for transaction-local tenant"
        );
    }

    String sql = "SELECT set_config('app.tenant_id', ?, true)";
    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setString(1, Long.toString(scope.tenantId()));

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException(
                    "Unable to set tenant context"
                );
            }
        }
    }
}
~~~

Service layer usage:

~~~java
try (Connection conn = dataSource.getConnection()) {
    conn.setAutoCommit(false);

    try {
        setPostgresTenantForTransaction(conn, scope);

        // Subsequent SQL statements on THIS SAME connection/transaction.
        runScopedBusinessOperation(conn, scope);

        conn.commit();

    } catch (SQLException | RuntimeException failure) {
        try {
            conn.rollback();
        } catch (SQLException rollbackError) {
            failure.addSuppressed(rollbackError);
        }
        throw failure;
    }
}
~~~

Here `runScopedBusinessOperation` is purely illustrative. Production code must handle restoring `autoCommit` to its initial state after safe transaction completion and discarding untrusted connections when rollback fails.

**Why does `true` in `set_config` matter?** That is PostgreSQL's `is_local` parameter: the setting is scoped to the current transaction instead of lingering across future borrows of the same pooled connection. Never use long-lived session variables without a reliable reset mechanism.

**RLS does not replace authentication:** if the app lets clients control `app.tenant_id` directly or run arbitrary SQL under `app_runtime`, users can still abuse session context. Only server layers that verified the tenant may call scope-binding helpers; apply least privilege and parameterization.

### 11.4. Testing RLS with a Production-Like Role

Never test RLS with a migration/superuser account and conclude data is isolated. Test using the **actual role used in production**:

1. Do not set `app.tenant_id` → `SELECT` on an RLS-protected table must see zero rows.
2. Set tenant 7 → see only tenant 7 documents.
3. Attempt `INSERT` or `UPDATE` assigning a row to tenant 8 → must be blocked by policy/constraint.
4. Reuse a connection across transactions for tenant 7 then tenant 8 → zero scope leakage from the prior transaction.
5. Verify views, `SECURITY DEFINER` functions, stored procedures, and owner privileges cannot alter RLS semantics. Review them separately before letting the app role invoke them.

If this table has foreign keys, triggers, or privileged functions, evaluate related data execution paths; RLS does not automatically ensure every function or out-of-table side effect shares the same permission policy.

## 12. Security Should Not Depend on a Single Mechanism

A layered design typically comprises:

~~~mermaid
flowchart TD
    A["Authenticated user"] --> B{"Authorized for tenant?"}
    B -- "No" --> X["Reject"]
    B -- "Yes" --> C["Trusted AccessScope"]
    C --> D["Repository with tenant/owner predicates"]
    D --> E["Parameterized PreparedStatement"]
    E --> F["Least-privilege DB role + RLS if available"]
    F --> G["Same-tenant PK/FK constraints"]
    G --> H["Transaction + updated row count checks"]
    H --> I["Return only authorized data"]
~~~

Each layer addresses a distinct risk class:

| Layer | Purpose |
| --- | --- |
| Authentication / tenant membership | Prevent unauthorized callers from creating a scope |
| Repository scoped SQL | Never omit permission filters in any SELECT/CRUD statement |
| `PreparedStatement` | Prevent input data from becoming SQL syntax |
| Low-privilege DB runtime role | Limit blast radius if a query is buggy or abused |
| Row-Level Security | DBMS-side row-level guard, when properly configured |
| Composite PK/FK | Prevent cross-tenant data links caused by logic bugs |
| Optimistic locking / transactions | Prevent overwrites and preserve business consistency |
| Tests + review + observability | Catch new access paths that drop scope |

RLS is valuable, yet not a reason to remove `WHERE` tenant clauses from application code: explicit predicates **document the permission contract**, support index performance, and allow granular owner/role policies. Conversely, relying solely on app code without DB constraints magnifies the impact of one missed query filter.

## 13. Testing Authorization: Negative Cases Must Be Tested

A solid test suite must set up **at least two tenants and two users within a tenant**, with intentionally overlapping or guessable IDs:

~~~text
Tenant 7:
  user 41 MEMBER
  user 42 MEMBER
  user 43 TENANT_MANAGER
  documents: (id=100, owner=41), (id=101, owner=42)

Tenant 8:
  user 51 MEMBER
  documents: (id=100, owner=51), (id=102, owner=51)
~~~

### Minimum Test Matrix

| Caller | Action | Expected |
| --- | --- | --- |
| Tenant 7, user 41 MEMBER | Read document (7,100), owner 41 | Succeeds |
| Tenant 7, user 41 MEMBER | Read document (7,101), owner 42 | Not visible |
| Tenant 7, user 41 MEMBER | Read document (8,100), owner 51 | Not visible |
| Tenant 7, user 43 TENANT_MANAGER | Read document (7,101) | Succeeds per policy |
| Tenant 7, user 43 TENANT_MANAGER | Read document (8,102) | Not visible |
| Tenant 7, user 41 MEMBER | Update/Delete (7,101) | 0 rows, data untouched |
| Tenant 7, user 41 MEMBER | Update/Delete (8,100) | 0 rows, data untouched |
| Request without valid scope | Any read/write operation | Rejected |
| Tenant 7, user 41 MEMBER | Count and list documents | Counts/lists only user 41's rows |
| Request attempts setting `isManager=true` | Any operation | No privilege escalation |
| RLS runtime role, no tenant context | `SELECT` on `documents` | 0 rows |
| Reusing pooled connection from tenant 7 to 8 | Read tenant 8 data | Zero tenant 7 rows leaked |

### Required Test Categories

**1. API/repository integration tests.** Run against the real system DBMS/driver using the exact deployed SQL. Assert that unauthorized data is **not returned**, not just that valid data is returned.

**2. Mutation tests.** After an unauthorized `UPDATE` or `DELETE`, query with an authorized test connection/role to verify the original record **was not altered**. Do not rely solely on HTTP status.

**3. Malicious input tests.** Other tenant IDs, overlapping IDs across tenants, nonexistent IDs, forged roles, `OR` filters, invalid sort fields, and batch lists containing out-of-scope IDs.

**4. Indirect flow tests.** CSV exports, summary reports, search/autocomplete, count endpoints, background jobs, stored procedures, and file download APIs must also enforce policy.

**5. Connection pool/RLS tests.** Reuse a connection across two tenants in two transactions, rollbacks/timeouts/exceptions, verifying no session context remains.

### Do Not Just Assert That SQL "Contains tenant_id"

A test like:

~~~text
assertTrue(sql.contains("tenant_id"))
~~~

is insufficient. It fails to detect `OR 1=1`, missing owner predicates, broken JOINs, or an unrestricted `UNION` branch.

The goal is **behavioral testing**: from a tenant 7 user, there is no way to read or modify tenant 8 data through any exposed query path.

## 14. Observability and Operations: Catching Scope Bugs Before Incidents

During code reviews and production operations, check:

- Do all document query methods **require an `AccessScope` parameter**?
- Are there `findAll()`/`deleteById()`/`countAll()` paths callable from user APIs without a scope?
- Have dynamic SQL, joins, views, reports, batches, and stored procedures received dedicated policy reviews?
- Are any `tenantId` or `isAdmin` variables taken straight from requests without verification?
- Does any code filter permissions **after** paginating, counting, or fetching data?
- Is `executeUpdate() == 0` handled as conflict/unauthorized rather than retried with fewer conditions?
- Do DB connections use a low-privilege role, and are RLS policies/tests run under that exact role?
- Is there audit logging for administrative actions overriding owner scope, while avoiding sensitive data in logs?

### Log Properly Without Leaking Data

You may log operation name, request ID, verified role, tenant identifier classified at appropriate sensitivity, affected row count, error code, and authorization outcome. Avoid logging full document contents, tokens, or SQL containing sensitive values.

**Be careful with `404`/`403`:** in some APIs, returning different statuses for "does not exist" vs. "unauthorized" can leak resource existence. Response policy should be designed intentionally and consistently across read/update/delete.

### Performance of Authorization Predicates

Authorization conditions are mandatory requirements, not optional parts to drop for tuning:

~~~sql
-- Composite key already supports lookup by tenant and id:
PRIMARY KEY (tenant_id, id);

-- An index matching MEMBER workload can be added:
CREATE INDEX idx_documents_tenant_owner_id
ON documents (tenant_id, owner_user_id, id);
~~~

Evaluate indexes against real query plans; never blindly add dozens of unneeded indexes. If a query is slow, optimize indexes, filter order, batch size, or pagination—**never remove `tenant_id`/owner predicates** to "make it faster."

## 15. Case Studies

**Scenario A.** A controller passes `documentId` into `SELECT ... WHERE id = ?`. The SQL uses `PreparedStatement`. Is that safe enough?

**Answer:** No. Parameterization prevents injection but does not determine whether the caller has permission to view that row. `tenant_id` and appropriate owner/role predicates are required.

**Scenario B.** User 41 of tenant 7 sends `tenantId=8` in the query string. The repository still uses `WHERE tenant_id = ?`. Could tenant 8 data be accessed?

**Answer:** Yes, if the server binds the tenant directly from the request. `tenantId` must be verified against user permissions or taken from a verified tenant context.

**Scenario C.** A SQL query has `WHERE tenant_id = ? AND owner_user_id = ? AND status = ? OR status = ?`. What is the bug?

**Answer:** Due to `AND` having higher precedence than `OR`, the final status branch loses tenant/owner restrictions. It needs `AND (status = ? OR status = ?)`.

**Scenario D.** The application checks `canEdit(id)` returning true, then executes `UPDATE documents SET title=? WHERE id=?`. Why is this still dangerous?

**Answer:** The UPDATE lacks permission and tenant predicates; it can overwrite a row with the same ID or hit a race condition if permissions/data change between check and update. Place predicates inside the UPDATE itself and use version when needed.

**Scenario E.** Tenant 7 and tenant 8 both have `document_id = 100`. What error can `JOIN ... ON t.document_id = d.id` cause?

**Answer:** It can match tags from the other tenant. Join on both `tenant_id` and `document_id`, and use a composite foreign key.

**Scenario F.** The list query filters by owner, yet `SELECT COUNT(*) FROM documents WHERE tenant_id=?` is used for total count. What happens?

**Answer:** The count can disclose the number of documents belonging to other owners in the tenant. Apply the exact same permission predicates and business filters as the list query.

**Scenario G.** In a batch, 9 updates affect 1 row while the 10th returns 0. Business logic requires all-or-nothing. Should the first 9 be committed?

**Answer:** No. Because one statement failed the permission/existence postcondition, roll back the entire transaction and report an appropriate result. Never drop scope conditions to "rescue" the 10th item.

**Scenario H.** PostgreSQL RLS is enabled, yet the application connects as superuser to run SQL. Can tenants be considered reliably isolated?

**Answer:** No. Superusers bypass RLS. Use a low-privilege runtime role, audit `BYPASSRLS`/ownership, and test with a production-like role.

**Scenario I.** Two permissive PostgreSQL policies exist: one tenant-scoped and another allowing all documents with `status='PUBLIC'`. What is the risk?

**Answer:** Permissive policies combine with OR, allowing PUBLIC documents from other tenants through despite the tenant policy. Design policy combinations properly (e.g., a restrictive tenant guard when multiple policies exist) and test cross-tenant access.

**Scenario J.** After a transaction error, a pooled connection is reused for another tenant while session variable `app.tenant_id` still holds the old tenant. What can happen?

**Answer:** Data may be filtered by the wrong tenant or leak permissions if RLS relies on session variables. Use transaction-local settings, proper rollback/cleanup, and test pool reuse.

**Scenario K.** A member may view their own documents, and search supports a client-sent `sortBy` string. Can you write `"ORDER BY " + sortBy`?

**Answer:** No. Placeholders do not replace identifiers and arbitrary SQL concatenation risks injection. Pick column names/orders from a fixed whitelist; continue binding filter values with `PreparedStatement`.

**Scenario L.** An endpoint returns only total revenue, not individual documents. Does `SUM` need permission scoping?

**Answer:** Yes. Totals are observable information and can leak out-of-scope data. Tenant/role/owner predicates matching policy are required.

## Key Takeaways

- **Authorization must live directly in the SQL touching data**: every `SELECT`, `COUNT`, `SUM`, `EXISTS`, `UPDATE`, `DELETE`, `INSERT`, and batch needs the appropriate policy.
- **`PreparedStatement` prevents SQL injection on values but does not enforce authorization**. Scope must come from authenticated/verified server-side membership and roles.
- **Permission predicates are mandatory; business filters may only narrow results**. Watch parentheses with `OR`, every `UNION` branch, full tenant keys in `JOIN`, and paginating after permission filtering.
- **Fail closed**: reject when valid actor/tenant/role is absent; never drop predicates to keep the system "working."
- **Permission predicates belong inside `UPDATE`/`DELETE`**, paired with version checks when needed; zero affected rows is never a reason to retry broader SQL.
- **PostgreSQL RLS is defense in depth**, requiring a low-privilege runtime role, understanding permissive/restrictive policies, and transaction-local tenant binding with connection pools.
- **Test authorization bypass with at least two tenants**, across reads, counts, writes, batches, joins, and connection reuse—not merely asserting SQL strings contain `tenant_id`.
