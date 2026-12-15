# Repository authorization: enforcing permissions directly at the data access layer

In a multi-user and multi-tenant system, a successful login only confirms **who is calling**. Before reading or modifying a record, the system must also determine **whether that caller is allowed to perform this action on that specific record**. **Repository authorization** embeds access constraints into data read/write operations, ensuring that query results only include objects the subject is permitted to handle.

This lesson belongs to the **Data access** section of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. The focus is on combining role-based permissions (RBAC), record and context attributes (ABAC), object ownership, and tenant boundaries; enforcing them on the server, auditing, and testing access vulnerabilities such as IDOR/BOLA.

## 1. The problem: knowing an ID does not mean having permission

Suppose a document management application has the following endpoints:

~~~http
GET /tenants/{tenantId}/documents/{documentId}
PATCH /tenants/{tenantId}/documents/{documentId}
~~~

Each document stores **tenant_id**, **owner_id**, **visibility** (private/tenant), **status** (draft/published), and **deleted_at**. Users are assigned the role of reader, editor, or admin within each tenant.

The following implementation has a vulnerability if permission checks are missing:

~~~typescript
const document = await documentRepository.findById(req.params.documentId);
return res.json(document);
~~~

An authenticated user only needs to guess or obtain someone else's document ID to request reading it. This is a **Broken Object Level Authorization (BOLA)** vulnerability, often called IDOR when referencing objects by ID. Middleware that checks tokens, hiding buttons in the UI, or using hard-to-guess UUIDs does not solve this vulnerability.

Even the code below is not yet safe enough:

~~~typescript
const document = await documentRepository.findById(req.params.documentId);
if (document.tenantId !== req.params.tenantId) throw new Error("Forbidden");
~~~

The `tenantId` value in the URL is supplied by the caller; if the application has not verified membership in that tenant, the comparison above does not prove authorization. In addition, another code branch might forget this check. A repository intended for user-initiated operations should express **access scope inside query conditions**, along with business rules at the service layer when needed.

## 2. Defining the policy before writing queries

An authorization decision has four components:

| Component | Example in the document application | Trusted source |
|---|---|---|
| **Subject** | userId, membership status, tenant role | Authenticated session and server-side membership table |
| **Action** | document:read, document:update | Server-defined endpoint or use case |
| **Resource** | tenant_id, owner_id, visibility, status | Actual record in the database |
| **Context** | active operating tenant, timestamp, session state | Server-verified context |

For example, suppose we establish the following policy:

| Action | Required conditions | Who is allowed? |
|---|---|---|
| Read a document | Active membership; same tenant; not soft-deleted | Owner; or admin in the tenant; or any active member if visibility = tenant |
| Edit title | Active membership; same tenant; not soft-deleted; status = draft | Admin in the tenant; or editor **who is also the owner** |
| Read list, search, count | Every document must satisfy the read policy | Computed only over the set of documents permitted to be read |

From this, the read condition can be written as:

~~~text
allowRead =
  activeMembership(user, document.tenantId)
  AND document.tenantId = selectedTenantId
  AND document.deletedAt IS NULL
  AND (
    userIsTenantAdmin
    OR document.ownerId = userId
    OR document.visibility = "tenant"
  )
~~~

Permissions are evaluated **per resource and per action**. An admin of tenant A does not automatically have read permission for tenant B. An editor cannot edit every document: in this example, they may only edit drafts they own. If the product policy differs, the conditions must be changed intentionally and tests must be updated as well.

**Deny by default:** if membership is missing, the tenant is unknown, the record is not found, or conditions cannot be proven, deny access. Do not take `role`, `ownerId`, or self-asserted access rights from the client as the basis for granting permissions.

## 3. Which layer is responsible?

Typical processing flow:

~~~mermaid
flowchart TD
    A[HTTP / API / Job] --> B[Authentication: identify subject]
    B --> C[Service: select action, validate input]
    C --> D[Repository: query with authorization conditions]
    D --> E[(Database)]
    E --> D
    D --> C
    C --> F[Response]
~~~

- **Authentication** verifies identity. It does not decide permissions for individual documents.
- **Service / policy layer** represents the business action, validates input, and checks conditions that require coordinating multiple components. The service should not assume any arbitrary ID is safe to retrieve.
- **Repository** receives subject context and applies tenant, membership, and object attribute conditions to data operations. For critical actions, authorization conditions can live directly inside the write statement to avoid a gap between check and update.
- **Database** can add Row-Level Security (RLS), foreign key constraints, and transactions as an additional defense layer.

Not every project needs to place the entire policy inside the repository. What is mandatory is that **no data access path exposed to users bypasses the policy**. Raw query functions, if still needed for system tasks, must restrict callers, be clearly named, and be separated from user-facing access APIs.

## 4. Implementing read queries with permission checks

Suppose PostgreSQL has two tables:

~~~sql
-- The key (tenant_id, user_id) is unique.
tenant_memberships(
  tenant_id, user_id, role, status
)

documents(
  id, tenant_id, owner_id, title,
  visibility, status, deleted_at, updated_at
)
~~~

One way to enforce this is to **JOIN with active membership** and directly filter readable records. The TypeScript code below illustrates a parameterized PostgreSQL access API; table/column names are illustrative for the example:

~~~typescript
type Principal = {
  userId: string;    // Obtained from the authenticated session
  tenantId: string;  // Tenant requested for access
};

type DocumentRow = {
  id: string;
  tenant_id: string;
  owner_id: string;
  title: string;
  visibility: "private" | "tenant";
  status: "draft" | "published";
};

interface Database {
  query<T>(sql: string, params: readonly unknown[]): Promise<{ rows: T[] }>;
}

async function findReadableDocument(
  db: Database,
  principal: Principal,
  documentId: string
): Promise<DocumentRow | null> {
  const sql = `
    SELECT d.id, d.tenant_id, d.owner_id,
           d.title, d.visibility, d.status
    FROM documents AS d
    JOIN tenant_memberships AS m
      ON m.tenant_id = d.tenant_id
     AND m.user_id = $3
     AND m.status = 'active'
    WHERE d.id = $1
      AND d.tenant_id = $2
      AND d.deleted_at IS NULL
      AND (
        m.role = 'admin'
        OR d.owner_id = m.user_id
        OR d.visibility = 'tenant'
      )
  `;

  const result = await db.query<DocumentRow>(sql, [
    documentId,
    principal.tenantId,
    principal.userId
  ]);
  return result.rows[0] ?? null;
}
~~~

With this query, modifying `tenantId` in the URL will not bypass permissions: the caller must have an active membership row corresponding to **the document's own tenant**. The role is read from server-side data at query execution time; the system does not have to trust a long-lived role stored in a JWT.

Key points to understand:

1. **id = $1** identifies the requested record, but is not sufficient to grant permission.
2. **tenant_id = $2** restricts the operating tenant, while the membership JOIN confirms the caller belongs to that tenant.
3. **deleted_at IS NULL** excludes soft-deleted records from the result set.
4. The OR branch enforces admin permission, ownership permission, and read permission for documents with `visibility = 'tenant'`.
5. Placeholders **$1, $2, $3** are passed via SQL parameters; concatenating strings from input increases SQL injection risk.

When there is no result, the API typically returns **404 Not Found** so it does not disclose whether the document exists but belongs to someone else. For actions denied due to known functional permissions (for instance, a user is not allowed to use the data export feature), the API may return **403 Forbidden**. Choose a consistent convention and do not let responses, processing time, public logs, or error messages leak sensitive data.

## 5. Safe updates: checking permissions and writing in the same statement

A common mistake is:

~~~text
1. SELECT document
2. Check owner, role, status
3. UPDATE documents SET ...
~~~

Between steps 2 and 3, the document's owner may change, its status may change, or membership may be revoked. This is the **time-of-check/time-of-use (TOCTOU)** problem. For single-record update operations, put the permission and state conditions directly into the UPDATE statement itself:

~~~typescript
async function updateDraftTitle(
  db: Database,
  principal: Principal,
  documentId: string,
  nextTitle: string
): Promise<{ id: string; title: string } | null> {
  const sql = `
    UPDATE documents AS d
       SET title = $2,
           updated_at = NOW()
      FROM tenant_memberships AS m
     WHERE d.id = $1
       AND d.tenant_id = $3
       AND d.deleted_at IS NULL
       AND d.status = 'draft'
       AND m.tenant_id = d.tenant_id
       AND m.user_id = $4
       AND m.status = 'active'
       AND (
         m.role = 'admin'
         OR (m.role = 'editor' AND d.owner_id = m.user_id)
       )
    RETURNING d.id, d.title
  `;

  const result = await db.query<{ id: string; title: string }>(sql, [
    documentId,
    nextTitle,
    principal.tenantId,
    principal.userId
  ]);
  return result.rows[0] ?? null;
}
~~~

A result of **0 rows updated** could mean the document does not exist, permissions are insufficient, it was deleted, or it is no longer in `draft` status. Do not infer the reason and expose it to the client if unauthorized; the same 404 response can be used for these cases.

Remember to validate and enforce length limits on **nextTitle** at the application layer before calling the repository. If business logic requires updating multiple fields or multiple tables simultaneously, wrap the statements in a transaction and consider row locking or optimistic locking (a `version` column) to handle conflicts. An UPDATE statement with permission conditions narrows the TOCTOU window for that specific operation, but does not replace all transaction consistency requirements.

## 6. Lists, counts, search, and relations must also be permission-scoped

Repository authorization does not only apply to single-record retrieval endpoints. A query can leak information even when it does not return the full data.

| Operation | How to design the permission scope |
|---|---|
| **GET by ID** | Only return records satisfying tenant, membership, and read permissions |
| **List / Search** | Filter permissions **in SQL before** sorting and pagination; do not load everything and filter in the application |
| **Count / Aggregate** | Count, compute statistics, and aggregate over the exact set of records the caller is allowed to read |
| **Export / Report** | Reuse the list read permission scope; do not create "special" queries that omit conditions |
| **Update / Delete / Bulk** | Every affected record must satisfy conditions for the corresponding action; measure the affected row count |
| **Nested resource** | Check permissions on the parent resource and parent–child relationship while keeping tenant consistency |
| **Create reference** | Verify the linked resource ID belongs to the valid tenant and the caller has permission to link it |

For example, if a caller is only allowed to view 10 documents, returning **count = 12,000** across the entire tenant can disclose unauthorized data scale. If pagination fetches 100 records first and then filters in code, page results may be incomplete or miss documents; the permission filter must sit before LIMIT/OFFSET or cursor logic.

A practical design should have **a reusable way to apply permission filters** (a scope builder, query specification, policy SQL, or controlled database view). When policy changes, ensure single-record access, lists, statistics, and data exports do not diverge. Be careful with ORMs when using eager loading, JOINs, subqueries, separate counts, or raw SQL: these access paths must still carry the appropriate scope.

For multi-tenant relationships, you can reinforce them at the database level with composite foreign keys containing **tenant_id** if the data model allows. Do not rely on a valid ID to assume related resources are also permitted to be read.

## 7. Row-Level Security as a defense layer

If using PostgreSQL, **RLS** can enforce a tenant boundary directly at the database. The following example only illustrates **tenant isolation** and does not replace the owner/visibility/role policies in the queries above:

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_scope ON documents
FOR ALL
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

The application sets the verified tenant context **within the transaction** before querying:

~~~sql
BEGIN;
SELECT set_config('app.tenant_id', $1, true); -- $1: active tenant being processed
-- Execute SELECT / UPDATE with subject and record policies.
COMMIT;
~~~

The **true** parameter of `set_config` limits the setting to the current transaction, preventing tenant context from leaking to another request when connections are reused. When there is no valid tenant context, the check expression will not match—meaning deny by default.

Several deployment conditions must be checked:

- The application account must not have the **BYPASSRLS** privilege; superusers can still bypass RLS. **FORCE ROW LEVEL SECURITY** handles the case of normal table owners.
- Do not use client-sent `tenantId` directly to set RLS without verifying membership/permissions. Database session variables are only trustworthy when the process setting them is controlled.
- Background jobs, administrative tasks, migrations, and queries through connection pools must have appropriate context. Permission policies for special system accounts must be defined separately and strictly controlled.
- RLS protects at the row level; column filtering, action authorization, output content control, and state-machine business rules are still necessary.

If using an ORM or another DBMS, equivalents can be implemented via query scopes and database account privileges, while testing the tool's actual limitations.

## 8. Common mistakes and how to detect them

| Mistake | Consequence | Fix or verification |
|---|---|---|
| Only checking if logged in | Users read/modify other users' records | Check action + object + tenant on the server |
| Taking `ownerId`, `role`, or `tenantId` from body and trusting it immediately | Privilege escalation or tenant spoofing | Get `userId` from session; verify membership and roles on the server |
| Unscoped `findById` function called from user-facing API | IDOR/BOLA | Use repository APIs with subject context and permission filters |
| List is scoped, but count/export is not | Indirect data leakage | Share the same read policy across all query operations |
| Checking permissions first, writing later without conditions in UPDATE | Modifying data whose state/permissions changed | Enforce permission conditions inside the write statement or a transaction with proper synchronization |
| Caching by `documentId` without tenant/scope | Returning data cached from another user's context | Scope cache keys appropriately; invalidate when permissions/attributes change |
| Background job uses a privileged account without tenant context | Queries crossing tenant boundaries | Pass tenant and system principal according to granted permissions; audit jobs |
| Trusting the UI to hide the edit button | Direct API calls from client still succeed | Test directly via HTTP/API with multiple principals |

Do not log secret data when denying access. Audit logs should include **userId / service principal, tenantId, action, resourceId, outcome, timestamp, and correlationId**, with appropriate retention policies and read permissions. Depending on sensitivity, also restrict logging resource IDs outside the caller's permissions to less-protected log channels.

## 9. Test matrix for repository authorization

For the policy in section 2, create sample accounts and data in at least two tenants. Test at both the API **and** repository/database layers to catch access paths that forget scope.

| Subject | Document | Action | Expected |
|---|---|---|---|
| Unauthenticated | Any | Read | 401 |
| Tenant A reader, active | Private document owned by self in A | Read | Allow |
| Tenant A reader, active | Tenant-visible document in A owned by someone else | Read | Allow |
| Tenant A reader, active | Private document in A owned by someone else | Read | Deny / not found |
| Tenant A admin, active | Any non-deleted document in B | Read | Deny / not found |
| Revoked tenant A member | Tenant-visible document in A | Read | Deny |
| Tenant A editor, active | Draft owned by self in A | Update title | Allow |
| Tenant A editor, active | Draft owned by someone else in A | Update title | Deny |
| Tenant A admin, active | Draft owned by someone else in A | Update title | Allow |
| Tenant A admin, active | Published document in A | Update title | Deny |
| Tenant A reader, active | Soft-deleted document in A | Read | Deny / not found |

Beyond individual rows, test:

1. **Direct references:** swap `documentId`, `tenantId`, and child resource IDs in the URL/body; verify scope cannot be bypassed.
2. **Other query paths:** list, search, sort, pagination, count, aggregate, export, eager loading, raw SQL, and bulk update all return the exact authorized set.
3. **Concurrent changes:** revoke membership, transition status from draft to published, or change owner during an update; confirm results match consistency rules.
4. **DB integration tests:** with RLS, run using **the application's actual database role**, test missing tenant context and connection pool reuse; do not run only as superuser.
5. **Responses and audit:** sensitive data does not appear in errors, public logs, or caches; allow/deny events are recorded appropriately.

A good test does not just invoke the policy function with synthetic data, but executes real queries across different tenants and principals. It catches JOIN bugs, mis-parenthesized OR conditions, missing filters in subqueries, or differences in how an ORM generates SQL.

## 10. Checklist when designing a new repository

- Every read/write function has a trusted **principal** source and defines a clear **action**.
- Policy evaluates at least tenant, membership, and relevant record attributes; deny by default.
- Read, list, count, export, and update use consistent permission scopes.
- Updates enforce permission conditions directly in SQL or ensure equivalence via an appropriate transaction.
- Raw query repositories are restricted to controlled call paths; limit bypasses via ORM/raw queries.
- Tests cover same-tenant users, cross-tenant users, different roles, other users' resources, revoked memberships, and concurrent changes.
- Error outputs and audit logs support investigation without leaking unauthorized data.

**Self-check:** (1) Why is comparing `document.tenantId` against `tenantId` in the URL insufficient? (2) What happens if list is permission-filtered but count is not? (3) Why should permission conditions be inside UPDATE when record state can change? (4) Which part does tenant-based RLS solve, and which part still requires action/resource-level policy?

When policies are translated into testable and consistently applied data access conditions, the repository becomes an effective enforcement point. It helps protect often-overlooked flows such as search, export, bulk processing, and background tasks, alongside single-record read/write APIs.
