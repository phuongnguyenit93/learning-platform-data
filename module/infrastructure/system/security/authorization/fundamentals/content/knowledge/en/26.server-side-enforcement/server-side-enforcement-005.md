# Enforce at the Data Layer — Enforcing Authorization Directly at the Data Tier

> **Chapter:** Server-side enforcement  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** Do not stop at controller permission checks. Ensure **every read, write, update, delete, aggregation, and export** is constrained by **subject – action – resource – context** when querying or mutating actual data.

A SaaS application has two tenants: `t1` and `t2`. User `u17` has permission to read shared documents in `t1`. A controller is written as:

~~~ts
// WRONG: controller only checks that the user is logged in.
app.get("/documents/:id", requireLogin, async (req, res) => {
  const doc = await documentRepo.findById(req.params.id);
  res.json(doc);
});
~~~

If `u17` knows ID `doc44` belonging to tenant `t2`, `u17` can send `GET /documents/doc44`. The `findById` query does not constrain tenant, membership, object read permission, or document status, so the database can return a record outside `u17`'s scope. This is a classic **Broken Object Level Authorization (BOLA/IDOR)** vulnerability.

A superficial fix like hiding the access button in the UI does not solve the issue. Even if the controller calls `canReadDocument()` before querying, another path such as a GraphQL resolver, batch export, queue worker, report job, or raw SQL can still bypass it.

**Enforcing at the data layer** means applying or reinforcing authorization boundaries **where data is retrieved and mutated**: repositories, query builders, ORMs, database policies, stored procedures, and transactions. The goal is not to completely replace the PDP/PEP, but to ensure authorization decisions are **enforced accurately on actual rows, fields, and write conditions**.

### After This Lesson, You Can

- Distinguish API/service authorization from enforcement in repositories and the DB.
- Design queries that always constrain **tenant, object, action, owner, role, or ACL**.
- Use PostgreSQL Row-Level Security (RLS) as **defense in depth**, understanding `USING`, `WITH CHECK`, DB roles, and RLS limits.
- Avoid bypasses via ORM `findById`, raw SQL, joins, batches, aggregates, caching, and exports.
- Protect writes with **guarded UPDATE/DELETE/INSERT**, transactions, versioning, and TOCTOU checks.
- Separate field-read permissions from field-edit permissions, preventing mass assignment and sensitive disclosure.
- Cover REST, GraphQL, gRPC, workers, scheduled jobs, and service accounts.
- Design auditing, negative tests, multi-tenant tests, and schema/policy change reviews.

## 1. What Is the Data Layer in an Authorization Architecture?

The **data layer** is the code and infrastructure directly reading/writing data: ORM repositories, query builders, DAOs, database views, stored procedures, raw SQL, search indexes, object storage adapters, or distributed stores holding authorization relations.

A common flow:

~~~mermaid
flowchart TD
    A[Client or Worker] --> B[Authentication]
    B --> C[API / Service PEP]
    C --> D[PDP evaluates action/object/context]
    D --> E{PERMIT?}
    E -- No --> F[DENY no side effect]
    E -- Yes --> G[Repository with access scope]
    G --> H[Query with tenant/object/policy filters]
    H --> I[DB constraints / RLS / transaction]
    I --> J[Projection and outcome audit]
~~~

Each layer has a distinct responsibility:

| Layer | Responsibility | Failure If Missing |
|---|---|---|
| **Authentication** | Identify trusted actor | Spoofed or unauthenticated identity |
| **PDP** | Decide which action an actor may take on which resource | Lack of explicit policy |
| **Service PEP** | Block operation unless PERMIT | Side-effect paths before permission checks |
| **Repository/query** | Retrieve exact rows within exact scope | BOLA/IDOR or cross-tenant queries |
| **RLS/DB permissions** | Add mandatory boundary directly inside the DB | Other raw SQL omits tenant filter |
| **Transaction/constraints** | Maintain conditions under concurrent data changes | TOCTOU, lost updates, cross-tenant mutations |
| **Serializer/field projection** | Return only permitted fields | Leaking secrets or sensitive metadata |

**Principle:** The more entry points a system has, the more it needs a **controlled data-access path** and the less it can assume the frontend or a single controller protects every query.

## 2. Distinguishing "Checking Permission" from "Enforcing Permission"

A PDP decision:

~~~text
subject  = user:u17
action   = document.read
resource = document:doc42
context  = { tenant:t1, accountActive:true }

effect = PERMIT
~~~

This is a decision for **one specific request**, not a license to query the entire `documents` table.

If the service subsequently executes:

~~~sql
SELECT * FROM documents;
~~~

then a PERMIT for `doc42` does not make this query safe. Actual reading must **constrain `doc42`, tenant `t1`, policy, and the allowed fields**.

Similarly, a PERMIT for `document.updateTitle` does not permit:

~~~sql
UPDATE documents SET owner_id = :newOwnerId
WHERE id = :documentId;
~~~

because changing owner is a **different action**. Proper enforcement translates permission into concrete scope and operations, rather than treating every PERMIT as broad "database access."

### Data-Centric Mindset

~~~text
Authn:   Who is logged in?
Authz:   Are they allowed to read/update this specific resource?
Query:   Which exact rows are permitted to be retrieved?
Write:   Which fields may be modified, and in which state?
Commit:  Do permission conditions still hold when the write commits?
Result:  Which exact fields are actually returned or exported?
~~~

## 3. Running Scenario: Multi-Tenant SaaS Documents

Assumptions:

~~~text
Tenant t1:
  u17: member of tenant t1, owner of doc42
  u18: member of t1, direct viewer of doc42
  u19: member of t1, project manager of p1
  u20: member of t1, not shared on doc42

Tenant t2:
  u17: viewer in t2, not a manager
  u30: owner of doc44

Documents:
  doc42: tenant=t1, project=p1, owner=u17,
         status=draft, locked=false
  doc43: tenant=t1, project=p1, owner=u20,
         status=restricted, locked=false
  doc44: tenant=t2, project=p1, owner=u30,
         status=draft, locked=false

Direct share:
  doc42#viewer@u18
~~~

Illustrative policy:

- Users must have active membership in the document's tenant.
- `document.read` is permitted if the actor is owner, direct viewer, or granted via project policy.
- `document.updateTitle` is permitted if owner or eligible project editor, document is `draft`, and unlocked.
- `document.transferOwnership` must use a separate workflow, never title UPDATE.
- `document.readRestrictedFields` is a separate permission.
- `doc43` is not exposed merely by sharing tenant `t1`.
- A document's real tenant is never taken from client-supplied body/URL.

### Requests

| Request | Expected | Why |
|---|---|---|
| u17 reads doc42 | PERMIT | Owner in same tenant |
| u18 reads doc42 | PERMIT | Direct viewer in same tenant |
| u20 reads doc42 | DENY | No grant path |
| u17 reads doc44 while only a viewer in t2 | Depends on t2 read policy | Ownership in t1 does not carry to t2 |
| u18 reads doc44 via t1 route | DENY | Wrong tenant/object scope |
| u20 updates title of doc42 | DENY | Neither owner nor editor |
| u17 updates title of doc42 when draft/unlocked | May PERMIT | Matches updateTitle policy |
| u17 changes ownerId of doc42 via updateTitle | DENY | Wrong business action |
| u19 exports all documents in t1 | Not automatically PERMIT | Export/bulk has separate action and scope |

**Note:** Tenant membership is only a baseline condition; it **does not grant read access to every document** in the tenant.

## 4. Querying by ID Alone Is an Anti-Pattern

A common mistake:

~~~ts
const document = await db.documents.findUnique({
  where: { id: documentId }
});

if (!document) return notFound();
return document;
~~~

If `documentId` is known or guessable, the query can return resources outside the tenant or ACL. Hard-to-guess UUIDs **are not authorization**.

A better pattern:

~~~ts
const document = await db.documents.findFirst({
  where: {
    id: documentId,
    tenantId: trustedTenantId,
    deletedAt: null,
    OR: [
      { ownerId: authenticatedActorId },
      {
        directShares: {
          some: {
            subjectUserId: authenticatedActorId,
            relation: "viewer"
          }
        }
      }
    ]
  },
  select: {
    id: true,
    tenantId: true,
    title: true,
    status: true
  }
});
~~~

This is **ORM pseudocode** for the owner/direct-viewer model, omitting project inheritance, classification, or policy context. It illustrates **pushing access conditions into the query itself** and **explicitly selecting returned fields**.

**Do not:** run a broad query for all documents, load everything into memory, and filter with `documents.filter(canRead)`. That leaks data into logs/caches/memory, hurts performance, breaks pagination, and risks missing filters on another branch.

## 5. Tenant Scope: An Always-Present Condition

In multi-tenant systems, queries must constrain the real tenant:

~~~sql
-- $1 tenantId from trusted server context
-- $2 documentId from parsed route
SELECT d.id, d.title, d.status
FROM documents AS d
WHERE d.tenant_id = $1
  AND d.id = $2
  AND d.deleted_at IS NULL;
~~~

**Yet tenant filtering alone is not enough to read a document.** Object-level policy—such as owner/ACL/project grants or an equivalent RLS policy—is still required.

Use sensible composite identities:

~~~text
document key = (tenantId, documentId)
project key  = (tenantId, projectId)
membership   = (tenantId, userId)
~~~

If `projectId=p1` exists in both t1 and t2, joining solely on `projectId` can attach the wrong tenant's relations.

### Avoid Trusting Input

~~~text
URL: /tenants/t1/documents/doc42
Body: {"tenantId":"t2"}
Auth session: actor u18, selected tenant t1
DB: doc42 actually belongs to t1
~~~

Resolve actor/session membership, target tenant, and resource tenant on the server. Clients may request a scope, but **cannot prove they hold permission in that scope**.

## 6. Guarded SELECT: Filtering Objects by ACL

Direct owner or direct viewer example:

~~~sql
-- $1 trusted tenantId
-- $2 actorId from authentication
-- $3 documentId from route
SELECT d.id, d.title, d.status
FROM documents AS d
WHERE d.tenant_id = $1
  AND d.id = $3
  AND d.deleted_at IS NULL
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $2
      AND m.active = TRUE
  )
  AND (
    d.owner_id = $2
    OR EXISTS (
      SELECT 1
      FROM document_shares AS s
      WHERE s.tenant_id = d.tenant_id
        AND s.document_id = d.id
        AND s.subject_user_id = $2
        AND s.relation = 'viewer'
        AND (s.expires_at IS NULL
             OR s.expires_at > CURRENT_TIMESTAMP)
    )
  );
~~~

If the query returns 0 rows, the service **has no basis to return the document to the actor**. On public APIs, returning 404 is common to curb existence disclosure; if using 403, evaluate disclosure goals and UX per policy.

**Important:** This SQL represents only part of the illustrative policy. If permissions can be inherited via projects/groups, design and test those grant paths as well; never silently omit valid grants or accept unintended relations.

## 7. Joins Must Constrain Tenant on Every Edge

A flawed join:

~~~sql
-- WRONG: project_id may collide across tenants.
SELECT d.id, p.name
FROM documents AS d
JOIN projects AS p
  ON p.id = d.project_id
WHERE d.tenant_id = $1;
~~~

If project IDs are unique only **within a tenant**, the query can join project metadata from t2 onto a t1 document.

A better pattern:

~~~sql
SELECT d.id, p.name
FROM documents AS d
JOIN projects AS p
  ON p.id = d.project_id
 AND p.tenant_id = d.tenant_id
WHERE d.tenant_id = $1
  AND d.id = $2;
~~~

Beyond queries, use **composite foreign keys** to protect integrity:

~~~sql
-- Example when schema defines (tenant_id,id) as a unique key:
ALTER TABLE documents
ADD CONSTRAINT fk_document_project_same_tenant
FOREIGN KEY (tenant_id, project_id)
REFERENCES projects(tenant_id, id);
~~~

Consider composite keys on ACL/group/ownership tables as well, preventing relationships from pointing to resources in another tenant.

### Nested ORM Includes Can Also Leak

~~~ts
// Risky if model relations do not enforce tenant:
include: { project: true, shares: true, comments: true }
~~~

Never assume nested loaders preserve the parent's tenant filter. Inspect relation mappings, join keys, and field projections, especially with GraphQL DataLoaders or raw SQL.

## 8. Read, List, and Search Must Share the Same Scope

A common bug:

~~~text
GET /documents/:id   -> has canReadDocument()
GET /documents       -> filters only tenant
GET /search?q=...     -> no ACL filter
GET /export           -> no filter at all
~~~

Every action needs matching scope. A sound rule:

~~~text
ListVisibleDocuments(actor, tenant, filters, pagination)
  -> returns exact set of documents permitted to read
GetDocument(actor, tenant, id)
  -> returns one element of that set if present
SearchDocuments(actor, tenant, query)
  -> searches within the visible set
ExportDocuments(actor, tenant, filter)
  -> checks both export permission and authorized dataset
~~~

The **visible** set may differ from the **exportable** set. Search snippets, counts, autocomplete, and metadata can also disclose document titles or existence.

A strong approach uses a **policy-aware query builder** or controlled database views. Still, review them whenever policies change and avoid generic "base repository" classes that let arbitrary queries bypass scoping.

## 9. Pagination, Counts, and Aggregates Also Need Authorization

A list returns a filtered page while computing count over the whole table:

~~~sql
-- WRONG if caller may only see a subset.
SELECT count(*) FROM documents WHERE tenant_id = $1;
~~~

This can reveal how many documents other users own. Totals, histograms, group-bys, sort keys, min/max, and suggestion data all require authorization evaluation.

### Principled Pattern

~~~text
visible_docs = set permitted by tenant + ACL + context
items = paginate(sort(filter(visible_docs)))
count = count(visible_docs)
aggregates = aggregate(visible_docs)
~~~

In practice, push predicates into SQL/CTEs/controlled views. Never filter in memory after `LIMIT/OFFSET`; filtering post-pagination breaks page sizes, breaks totals, and can leak metadata through gaps.

### Side Channels

Even without returning data, differences between 403/404, response times, and counts can hint at document existence. A single `WHERE` clause cannot eliminate all side channels; design consistent API/error responses where warranted.

## 10. Data-Layer Enforcement Is More Than `WHERE tenant_id`

Common conditions:

| Category | Facts to Check | Example |
|---|---|---|
| Tenant | Actual actor/resource tenant | `document.tenantId=t1` |
| Object owner | Current owner | `ownerId=actorId` |
| ACL/ReBAC | Direct share, group, parent project | `viewer@user:u18` |
| RBAC | Role within tenant/project | `project_manager@t1/p1` |
| ABAC | Resource state, classification, time | `draft AND unlocked` |
| Field-level | Fields allowed to read/write | `title` vs. `ownerId` |
| Workflow | Action allowed only in valid state | `draft -> submitted` |
| Time-bound grant | Unexpired grant | `expiresAt > now` |
| Actor state | Active membership/account | `suspended=false` |
| Context | MFA, device, purpose, consent | Per action and risk |
| Explicit deny | Higher-precedence prohibition | Restricted classification |

**A query with only `tenant_id=$1` does not guarantee object-level authorization.** The data layer can enforce rows/tenants/fields, while off-DB conditions like MFA freshness, business approvals, or risk scores require an external PDP/PIP.

## 11. Query Filters vs. PDP: Do Not Let Two Policy Sources Contradict Each Other

Two integration patterns exist:

**A. PDP decides first, repository enforces scope.**

~~~text
PDP: can actor perform document.read on doc42?
If PERMIT:
  repository.findAuthorizedById(actor, tenant, doc42)
  -> query with tenant + ACL guard
~~~

**B. Query returns candidate authorized resources, PDP refines by context.**

~~~text
Repository: find candidate resources with tenant + ACL
PDP: further filter by classification/status/device/MFA
Only serializer emits permitted response.
~~~

Both must avoid a mismatch where the PDP runs v4 policies while the repository hardcodes v2 viewer rules. You can:

- Share a versioned policy engine or predicate library.
- Define baseline protective predicates, then apply PDP deny rules.
- Use an authorization query API that compiles valid scopes for list/search.
- Write contract tests proving "rows returned by query" are never broader than final PDP decisions.
- Review policy migrations before updating ACL schemas or semantics.

**The data layer is an enforcement boundary, not a place to invent an uncontrolled second policy.**

## 12. What Is RLS and When Is It Useful?

**Row-Level Security (RLS)** is a feature in some databases, such as PostgreSQL, that lets the DB **filter or block rows** by policy when a database role queries.

Example intent:

~~~text
Application: SELECT * FROM documents
Database RLS: sees only rows belonging to the authenticated context tenant.
~~~

RLS is especially valuable when:

- Multiple developers write raw/ORM queries.
- You want a safety net against missing tenant filters.
- Multiple APIs/workers share one database.
- You want the DB to enforce row predicates for SELECT/UPDATE/DELETE/INSERT per role.

Yet RLS **does not know whether the actor completed MFA or holds consent** unless the application injects that context securely. RLS also does not automatically replace field-level redaction, off-DB aggregate policies, object-storage access, or business workflows.

### Trust Boundary of RLS

A DB policy relying on `current_setting('app.tenant_id')` is meaningful only when:

1. The tenant value is server-verified from authentication/membership.
2. The app sets the context on **the same connection/transaction** running the query.
3. Users/clients cannot inject or run arbitrary SQL to alter the context.
4. The DB runtime role is not a superuser, lacks `BYPASSRLS`, and cannot access tables outside policy.
5. Connection pools do not leak context across requests.
6. RLS applies to every protected table and policies match object/field permissions.

A runtime role can set custom PostgreSQL settings if allowed to run arbitrary SQL; hence **custom-GUC-based RLS is not a standalone defense against SQL injection or a fully compromised app server**. Parameterized queries, least-privilege DB roles, and application authorization remain mandatory.

## 13. PostgreSQL Row-Level Security: USING and WITH CHECK

Assume `documents` has a UUID `tenant_id`, and the app uses a DB role `app_runtime` that is **not** a superuser and lacks `BYPASSRLS`. Basic tenant guard layer:

~~~sql
-- Executed by an authorized migration/database owner.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

-- Illustrative policy for tenant boundary.
CREATE POLICY documents_tenant_guard
ON documents FOR ALL TO app_runtime
USING (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

**`USING`** restricts existing rows a role may see/affect for applicable commands. **`WITH CHECK`** validates new/modified rows after INSERT/UPDATE, preventing out-of-scope moves from tenant t1 to t2.

- Missing setting: `current_setting(..., true)` returns NULL; comparing against NULL yields no permitted rows.
- Empty setting is converted to NULL by `NULLIF`; an invalid UUID errors rather than silently creating a PERMIT.
- `FORCE ROW LEVEL SECURITY` stops the table owner from bypassing RLS by default; superusers and `BYPASSRLS` roles still retain PostgreSQL bypass privileges.
- Runtime DB roles should hold only necessary privileges; never run requests as the migration owner.
- Related tables like `document_shares`, `project_memberships`, and `tenant_memberships` still need their own policies/privileges checked.

**Warning: This is only a tenant guard, NOT a document ACL.** Different actors in t1 could all see t1 documents if queries skip owner/share policies. You still need object/action authorization in the repository or precise RLS rules.

### Policy Composition Trap

PostgreSQL **permissive policies** for the same command/role generally combine with OR; **restrictive policies** combine with AND alongside matching permissive policies.

~~~text
tenant policy (permissive): tenant = t1
owner policy (permissive):  owner = actor
If combined with OR:
  tenant = t1 OR owner = actor
  NOT tenant = t1 AND owner = actor.
~~~

Never naively add a permissive owner policy next to the tenant guard assuming both must pass. Design **policy composition** intentionally and test using the actual runtime role. Either combine predicates in one policy or pair a restrictive tenant guard with an appropriately tested permissive grant policy.

## 14. Tenant Context in Transactions and Connection Pools

Application-context RLS is only relatively safe when the tenant is **server-verified** from authentication/membership and bound to the **exact database connection**:

~~~ts
// Pseudocode: all queries in the callback share the same transaction.
async function withTenantContext<T>(
  db: Database,
  trustedTenantId: string,
  fn: (tx: Transaction) => Promise<T>
): Promise<T> {
  return db.transaction(async (tx) => {
    await tx.query(
      "SELECT set_config('app.tenant_id', $1, true)",
      [trustedTenantId]
    );
    return fn(tx);
  });
}
~~~

`set_config(..., true)` sets the value local to the transaction. This prevents carrying over the prior request's tenant context when the connection pool reuses connections.

Conditions to verify:

1. `trustedTenantId` is resolved after authentication and actual membership/assignment checks.
2. `set_config` and queries run on the **same connection/transaction**, never jumping connections.
3. Transaction context does not leak after commit/rollback.
4. Missing tenant context causes the DB to return zero rows (fail closed).
5. Workers and batch jobs set dedicated contexts per tenant; never let an entire batch reuse the first context.
6. Watch connection poolers / transaction-pooling proxies; test rollbacks and reuse.
7. Never use client-controlled SQL string interpolation to set context.
8. Runtime roles must not arbitrarily alter schemas/policies or hold `BYPASSRLS`.

**Security limit:** Custom GUCs in PostgreSQL are not proof of an authenticated actor. If an attacker achieves arbitrary SQL execution under the app role, they can attempt to overwrite the GUC. Thus this style of RLS is **defense in depth**, not a substitute for SQL injection prevention, least-privilege runtime roles, and service-layer authorization.

## 15. UPDATE: Check Both Old Row and New Row

A statement can match an authorized row yet **move that row to another tenant**:

~~~sql
-- WRONG if newTenant is client-supplied without policy checks.
UPDATE documents
SET tenant_id = $newTenant
WHERE id = $documentId;
~~~

For UPDATE, require:

- **Old row** is within tenant/object scope and actor has edit permission.
- **New row** still satisfies tenant/owner/field policies.
- Sensitive columns like `tenant_id`, `owner_id`, `classification` are excluded from `updateTitle` DTOs.
- Ownership/project moves use dedicated actions and transactions.
- RLS `USING`/`WITH CHECK` plus DB constraints help block cross-scope changes.

An illustrative update policy combining both tenant and owner in **one expression**:

~~~sql
-- Alternative policy example under an explicit design strategy;
-- DO NOT add arbitrarily alongside the permissive tenant policy above.
CREATE POLICY documents_owner_update
ON documents FOR UPDATE TO app_runtime
USING (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
  AND owner_id =
    NULLIF(current_setting('app.actor_id', true), '')::uuid
)
WITH CHECK (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
  AND owner_id =
    NULLIF(current_setting('app.actor_id', true), '')::uuid
);
~~~

`owner_id = actor` fits some updates, yet would block ownership transfers in another workflow. **DB policies must match permissions/actions and avoid accidental ORs**; never force every business action through one update policy and then enable superuser to "fix" it.

## 16. Guarded UPDATE: Preventing BOLA, Mass Assignment, and TOCTOU

Instead of loading a resource and updating by ID alone, put **owner, tenant, state, and version** conditions right into the mutation:

~~~sql
-- $1 tenantId, $2 actorId, $3 documentId,
-- $4 newTitle, $5 expectedVersion.
UPDATE documents AS d
SET title = $4,
    version = d.version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE d.tenant_id = $1
  AND d.id = $3
  AND d.owner_id = $2
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND d.deleted_at IS NULL
  AND d.version = $5
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $2
      AND m.active = TRUE
  )
RETURNING d.id, d.version;
~~~

Benefits:

- Cannot update documents outside the tenant.
- Cannot update unowned objects under the sample policy.
- Does not write if locked/non-draft or if version changed.
- Cannot alter any column other than `title`.
- `RETURNING` confirms whether a write **actually happened**.

If 0 rows return, HTTP mapping must reflect policy and contract (404/403/409). Never report success based solely on a PDP PERMIT.

**Note:** If membership in another table is modified concurrently, a single conditional statement under weak isolation may not suffice for all consistency guarantees. For sensitive operations, use transaction locking/rechecks or versioning bound to the authoritative source.

## 17. INSERT Must Set Tenant and Owner from Trusted Sources

A common mistake:

~~~ts
// WRONG: body can overwrite tenantId/ownerId/status chosen by the client.
await documents.insert(request.body);
~~~

A `document.create` command accepts only allowed fields like `title`, while the server sets tenant/owner/project:

~~~sql
-- $1 tenantId from authenticated context
-- $2 actorId, $3 projectId, $4 generated documentId
-- $5 validatedTitle
INSERT INTO documents (
  tenant_id, id, project_id, owner_id, title,
  status, locked, version
)
SELECT p.tenant_id, $4, p.id, $2, $5,
       'draft', FALSE, 1
FROM projects AS p
WHERE p.tenant_id = $1
  AND p.id = $3
  AND EXISTS (
    SELECT 1
    FROM project_memberships AS m
    WHERE m.tenant_id = p.tenant_id
      AND m.project_id = p.id
      AND m.user_id = $2
      AND m.active = TRUE
      AND m.can_create_documents = TRUE
  )
RETURNING id, tenant_id, owner_id;
~~~

When the result is empty, no resource is created. Composite foreign keys between document and project prevent cross-tenant data integrity drift.

With `INSERT ... ON CONFLICT DO UPDATE`, check **the update branch of the upsert as well**: a unique conflict must never become a backdoor to update someone else's object.

## 18. DELETE and Soft Delete: Actions Distinct from Read

`document.read` does not grant `document.softDelete`, and `softDelete` differs from `purge` or `restore`.

~~~sql
-- $1 tenantId, $2 actorId, $3 docId, $4 expectedVersion
UPDATE documents AS d
SET deleted_at = CURRENT_TIMESTAMP,
    deleted_by = $2,
    version = d.version + 1
WHERE d.tenant_id = $1
  AND d.id = $3
  AND d.owner_id = $2
  AND d.locked = FALSE
  AND d.status <> 'retained'
  AND d.deleted_at IS NULL
  AND d.version = $4
RETURNING d.id, d.version;
~~~

A document under retention/legal hold may not be deletable even by its owner. Actions such as:

~~~text
document.softDelete
document.restore
document.purge
document.changeRetention
document.exportBeforeDelete
~~~

should each have proper action policies and transactions.

Beware of RLS behavior: `TRUNCATE` is not row-filtered like `DELETE`; never grant `TRUNCATE` to the runtime app merely because a `DELETE` policy exists.

## 19. Field-Level Read/Write and DTO Mapping

A profile has:

~~~text
id
displayName
email
salary
mfaRecoveryCodes
internalFraudNotes
~~~

Permissions differ per field:

| Field | Regular User | HR | Security |
|---|---|---|---|
| `displayName` | Read/edit per policy | Read | Read |
| `email` | Read, change via workflow | Read | Per policy |
| `salary` | Per defined HR/owner rights | Read/edit | Not automatically readable |
| `mfaRecoveryCodes` | Never returned raw after save | No | Never read raw |
| `internalFraudNotes` | No | Not by default | Dedicated permission |

Use:

- `SELECT id, display_name` projection or ORM `select` allowlist.
- Views/column privileges for appropriate query layers.
- Secrets in separate tables/services, avoiding `SELECT *` into responses.
- Separate permissions `profile.readSalary` and `profile.updateSalary`.
- Strict DTOs and **explicit mapping** for writable fields.
- Tests covering serializers, GraphQL field resolvers, exports, CSVs, and error messages.

~~~ts
const parsed = parseUpdateProfileDto(req.body);
if (!parsed.ok) return http(400);

await profileRepo.updateDisplayNameIfAuthorized({
  actorId: authenticatedActor.id,
  tenantId: trustedTenantId,
  profileId: req.params.id,
  displayName: parsed.value.displayName
});
~~~

Data-type validation does not replace field-level authorization. Never use `Object.assign(profile, req.body)` assuming the client sent only valid fields.

## 20. Repository APIs That Make Forgetting Scope Hard

Dangerous repository:

~~~ts
getById(id: string)
update(id: string, patch: Record<string, unknown>)
listAll()
~~~

Replace with permission-aware APIs:

~~~ts
type AccessContext = {
  actorId: string;
  tenantId: string;
  action: "document.read" | "document.updateTitle";
  policyVersion: string;
};

type ReadDocumentRequest = {
  documentId: string;
  access: AccessContext;
};

type UpdateTitleRequest = {
  documentId: string;
  newTitle: string;
  expectedVersion: number;
  access: AccessContext;
};

// Methods carrying explicit intent:
findReadableDocument(req: ReadDocumentRequest)
listReadableDocuments(access: AccessContext, filters: Filters)
updateTitleIfAuthorized(req: UpdateTitleRequest)
softDeleteIfAuthorized(req: DeleteRequest)
~~~

`AccessContext` must be built by server adapters from authentication/PIP, never from a self-declared client JSON `{"actorId":"admin"}`. TypeScript types **are not cryptographic proof**, and an object of matching shape can still be constructed in code; across service trust boundaries, require verified tokens/claims or re-evaluation.

## 21. Transactions and TOCTOU on Changing Permissions

A race:

~~~text
T0: Controller reads doc42: owner=u17, draft.
T1: PDP PERMITs u17 updateTitle.
T2: Admin transfers ownership to u20 and locks the document.
T3: u17 runs UPDATE documents SET title=... WHERE id=doc42.
T4: Data is modified even though prior authority no longer holds.
~~~

Defenses:

1. Guarded UPDATE including tenant/owner/state/version.
2. Optimistic concurrency `expectedVersion`, rejecting stale writes.
3. Across multiple related rows, transactions and `SELECT ... FOR UPDATE` where appropriate.
4. Check isolation levels: do not assume `READ COMMITTED` automatically protects all cross-table invariants.
5. Re-check role/membership when permissions may change concurrently.
6. Record audit/outbox inside the same transaction when synchronization is required.
7. With off-DB PDPs, define snapshot/revision and staleness handling policies.
8. Never rely on long-cached PERMITs to authorize fresh writes.

A single atomic `UPDATE` protects only the predicates inside that query. It does not prove external MFA/approval remains valid unless verified appropriately.

## 22. Audit Decisions Differ from Enforcement Outcomes

A PDP may return `PERMIT`, yet the repository updates zero rows due to a version conflict or RLS:

~~~text
PDP = PERMIT
DB affectedRows = 0
Repository = CONFLICT/NOT_APPLIED
Audit outcome = NOT_APPLIED
~~~

Audit example:

~~~json
{
  "eventType": "authorization.data_layer_write",
  "requestId": "req-title-42",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.updateTitle",
  "resourceId": "doc42",
  "decision": "PERMIT",
  "policyVersion": "documents-v4",
  "expectedVersion": 8,
  "enforcementResult": "CONFLICT",
  "affectedRows": 0
}
~~~

If commit succeeds, audit reflects `APPLIED`, the new version, correlation ID, and action. Significant events/outboxes should be recorded in the matching transaction with idempotent consumers, and never log secrets/tokens/sensitive contents.

**PERMIT is a decision; APPLIED is an execution outcome.** Never report update success when `RETURNING` is empty.

## 23. Database Roles and Unexpected Bypasses

RLS must be deployed alongside least-privilege database roles:

- Runtime roles are not superusers and lack `BYPASSRLS`.
- Migration roles are separated from request handlers.
- Runtime cannot arbitrarily `ALTER`/`DROP` policies or schemas.
- Restrict `SELECT/INSERT/UPDATE/DELETE` per service/real permissions.
- Do not grant `TRUNCATE` to runtime unless needed.
- Restrict access to secrets/credentials and audit tables.
- Review views, functions, triggers, foreign tables, and materialized views.
- Distinguish DB owner vs. caller privileges in `SECURITY DEFINER` functions.

### SECURITY DEFINER

A function executing under definer privileges can exceed the caller's permissions depending on configuration. When using it:

1. Specify owner and allowed scope explicitly.
2. Verify actor/tenant from trusted sources.
3. Use a safe `search_path` and schema-qualified names where needed.
4. Avoid dynamic SQL injection.
5. Restrict `EXECUTE` privileges.
6. Check interactions with RLS and table ownership.
7. Test using the actual **runtime DB role**, not just superuser.

Never assume a broad-privilege stored procedure is automatically safe just because queries sit behind a function call.

## 24. Batches, Bulk Updates, and Exports: Never Apply One PERMIT to an Entire List

An API receives a list:

~~~json
{
  "documentIds": ["doc42", "doc43", "doc44"],
  "operation": "archive"
}
~~~

The three documents may differ in tenant, owner, project, classification, and state. Never check `doc42` and reuse that decision to update the whole list.

A guarded bulk query might look like:

~~~sql
-- $1 tenantId, $2 actorId, $3 documentIds::uuid[]
UPDATE documents AS d
SET status = 'archived',
    version = d.version + 1
WHERE d.tenant_id = $1
  AND d.id = ANY($3::uuid[])
  AND d.owner_id = $2
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND d.deleted_at IS NULL
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $2
      AND m.active = TRUE
  )
RETURNING d.id;
~~~

This illustrates an owner-only policy. The system must choose a contract:

- **All-or-nothing:** if `RETURNING` differs from the valid requested IDs, roll back everything. Handle duplicate and non-existent IDs per contract.
- **Per-item:** process only permitted items; response never leaks out-of-scope IDs.
- **Batch query authorized scope:** every row obeys the full conditions, not just the first row.

An `UPDATE ... WHERE tenant_id=$1` is insufficient when each object has its own owner/ACL.

**Data export** is more sensitive than ordinary reads. Permission to view one document does not allow downloading all tenant documents as CSV. Exports need a dedicated permission, row/field policies, quotas, auditing, protected file storage, and download link TTLs.

## 25. The Data Layer Also Includes Search, Caches, File Storage, and Warehouses

Real applications store the same data across multiple places:

~~~text
PostgreSQL: document and permission metadata
Redis: cached rows, lists, permission decisions
Search index: title, snippet, and autocomplete
Object storage: file bytes, attachments
CDN: cached downloads
Data warehouse: reporting/aggregates
~~~

**Authorization boundaries must follow data into derived systems.**

### Search Index

If a search index stores the title of restricted `doc43`, returning a snippet of `doc43` to `u18` still leaks data even if the file-download API blocks it. Search must enforce tenant/object permissions or re-check every hit on the backend before returning sensitive information.

Search metadata such as `totalHits`, autocomplete, and facets can also disclose resource existence.

### Cache

Wrong cache keys:

~~~text
documents[docId] = entireDocument
isAllowed[userId] = true
~~~

A sound key accounts for tenant, resource, actor/scope, action, fields, policy/ACL revision, and relevant context. Still, **even a proper key does not guarantee invalidation** when owners, group memberships, ACLs, or policies change.

If immediate revocation is required, never serve expired cached final PERMITs. Use revision-aware checks or appropriate consistency mechanisms.

### File Storage and Signed URLs

A flow:

~~~text
request download doc42
 -> PEP/PDP checks file.read, tenant, object, and classification
 -> backend resolves storage key from trusted source
 -> generates short-TTL signed URL for exact object
 -> audits URL issuance/download where feasible
~~~

A signed URL is a **bearer capability**. If a user obtained the URL before permission was revoked, the URL may keep working until expiry unless storage supports invalidation. Revocation SLAs must account for this.

Never let public object keys or static URLs bypass query permissions. Never assume PostgreSQL RLS protects Redis, search indexes, warehouses, or object storage.

### Analytics/Warehouses

A warehouse fed via service identities may hold data across all tenants. End users must only query datasets governed by row/column policies or pre-authorized results; never let a shared BI service account act as the sole security boundary.

## 26. Workers, Cron Jobs, and Service Accounts

An error-prone flow:

~~~text
HTTP controller checks permission -> enqueues job
Worker runs 10 minutes later using strong DB role
Owner/membership changed yet job still updates row
~~~

**Internal queues do not prove authorization.** This can create a *confused deputy*: a privileged service tricked by a lower-privileged actor.

Workers should receive:

~~~text
authenticated original actor or authorized service identity
tenant scope with provenance
requested business action
validated resource IDs and field changes
policyVersion/authorization context
job/request correlation ID
idempotency metadata
~~~

And must:

1. Re-check permission/tenant/object/state at execution time per policy.
2. Define when committed delegations apply and how revocation works.
3. Use least-privilege DB runtime roles.
4. Set tenant context per individual transaction.
5. Never use client-supplied `actorId` or `tenantId` as authority.
6. Guard queries / optimistic versions at write time.
7. Audit decisions and enforcement outcomes.
8. Protect retries, DLQs, and duplicate jobs.
9. Never use wildcard tenants in normal jobs.

### System Actions

Retention cleanup cron jobs do not always have an end-user actor; they need a **service principal** and dedicated action:

~~~text
subject = service:retention-worker
action = document.expireByRetentionPolicy
resource = matching documents within approved tenant scope
context = approvedJobId, policyVersion, scheduledTime
~~~

Never cite "cron is internal" to skip all data-layer controls.

## 27. Fail Closed and Bypass Paths to Review

| Scenario | Requirement |
|---|---|
| PDP timeout/ERROR | Never turn errors into PERMIT |
| PIP fails to load role/tenant | Never fall back to broad queries |
| Missing RLS context | Grant no default access |
| Runtime DB role has BYPASSRLS | Fix privilege configuration |
| Permissive RLS policies OR'd wrongly | Fix composition and add regression tests |
| GraphQL resolver uses bare `findById` | Apply scope/service PEP |
| Worker lacks actor/tenant provenance | Do not execute |
| Stale search index permissions | Recheck before returning sensitive data |
| Cached PERMIT after revoke | Must not exceed consistency target |
| DB affectedRows=0 | Never report mutation success |
| Signed URL outlives revocation | Explicit TTL/revocation design |
| Privileged stored procedure | Review `SECURITY DEFINER` and EXECUTE rights |
| Data repair script uses DB owner | Requires approval/audit/migration policy |
| SQL injection | Parameterization and never trust custom GUCs alone |

An unsafe query:

~~~ts
// WRONG: concatenating user input directly into SQL.
const sql = "SELECT * FROM documents WHERE id = '" +
  request.params.id + "'";
~~~

Parameterize values, allowlist column names/sort keys, and never accept raw SQL from requests.

**Deny by default** applies to system failures too. A system may return 403 or 503 depending on cause, yet must never release unauthorized data.

## 28. Data-Layer Enforcement Test Matrix

| Test | Expected Outcome |
|---|---|
| Owner u17 reads doc42 t1 | Only permitted rows/fields |
| Viewer u18 reads doc42 t1 | Viewer permissions only |
| Member u20 reads doc42 without ACL | Document not returned |
| u18 guesses doc44 t2 | Data not returned |
| Client modifies tenantId in URL/body | Does not elevate privileges |
| Colliding projectId in t1/t2 | JOIN never mixes metadata |
| Nested ORM include comments/shares | No tenant/field leaks |
| List documents in t1 | Only visible set |
| Count and aggregates | Computed over authorized set |
| Search title of restricted doc43 | No snippet/count leaks |
| Pagination filters after LIMIT | Test detects bug |
| Read permission without update | Guarded UPDATE affects 0 rows |
| updateTitle includes ownerId in body | Rejected, owner unchanged |
| Draft resource becomes locked | No stale write |
| Version changed before update | CONFLICT/0 rows |
| Delete retained document | DENY |
| Insert into project lacking create permission | Not created |
| Insert body declares different owner | Owner comes from server policy |
| Upsert collides with another owner's row | No unauthorized update |
| Bulk of 3 IDs, one out of scope | All-or-nothing rollback or accurate per-item |
| Export with read but no export permission | DENY |
| RLS without tenant setting | 0 rows or fail-closed error |
| RLS tenant=t1 querying t2 row | 0 rows |
| UPDATE tenant_id to t2 | Blocked by WITH CHECK |
| Accidental permissive RLS OR | Caught by regression test |
| Runtime DB role holds BYPASSRLS | Configuration test fails |
| Runtime attempts TRUNCATE | Permission denied |
| Connection pool t1 then t2 | No context leak |
| Transaction rollback then connection reused | Old context not retained |
| SECURITY DEFINER function drops tenant guard | Caught by test |
| GraphQL calls raw findUnique | Cannot bypass PEP |
| Worker runs after actor loses permission | No unauthorized write |
| Stale cached PERMIT after revoke | Meets consistency SLA |
| Object storage URL after ACL revoke | Matches revoke/TTL contract |
| PDP/PIP failure | Never fails open |
| Audit PERMIT while DB affects 0 rows | NOT_APPLIED/CONFLICT |
| SQL input with special characters | Does not alter predicate |

### Example Integration Tests

~~~ts
describe("server-side data-layer guard", () => {
  it("does not read out-of-tenant document", async () => {
    const response = await requestAs("u18", "t1")
      .get("/tenants/t1/documents/doc44");

    expect([403, 404]).toContain(response.status);
    expect(JSON.stringify(response.body))
      .not.toContain("doc44-private-title");
  });

  it("cannot change owner via updateTitle", async () => {
    const before = await loadTrustedDocument("doc42");
    const response = await requestAs("u17", "t1")
      .patch("/tenants/t1/documents/doc42/title")
      .send({
        title: "New title",
        ownerId: "attacker-chosen"
      });

    expect([400, 403]).toContain(response.status);
    const after = await loadTrustedDocument("doc42");
    expect(after.ownerId).toBe(before.ownerId);
  });

  it("does not write when optimistic version is stale", async () => {
    const response = await requestAs("u17", "t1")
      .patch("/tenants/t1/documents/doc42/title")
      .send({ title: "Stale", expectedVersion: 1 });

    expect([403, 409]).toContain(response.status);
  });
});
~~~

Helper functions in the test are pseudocode. API contracts may choose to reject extra fields or ignore them, yet the **unchanged owner** invariant remains mandatory. Run integration tests using the **actual `app_runtime` DB role**, not solely mocked repositories or superusers.

## 29. Practice Exercises

Assume:

~~~text
Tenant t1:
  u17 owner doc42, member t1
  u18 viewer doc42, member t1
  u20 member t1 without share on doc42

Tenant t2:
  u30 owner doc44, member t2

Documents:
  doc42: t1, owner=u17, draft, unlocked, version=8
  doc43: t1, owner=u20, restricted, version=3
  doc44: t2, owner=u30, draft, version=5

DB:
  runtime role app_runtime, RLS tenant guard enabled
  tenant context set via set_config inside transaction
~~~

**Questions:**

1. Why is `WHERE tenant_id=t1` insufficient to let u18 read every document?
2. Does viewer u18 have permission to update doc42's title?
3. Can u17, who is allowed to update title, change `ownerId` via that same endpoint?
4. If u20 guesses doc42's ID, what should the repository return?
5. When joining project while `p1` exists in both t1 and t2, what condition is required?
6. Do counts, search snippets, and aggregates require authorization?
7. Should results be filtered in memory after `LIMIT 20`?
8. How do `USING` and `WITH CHECK` differ in RLS?
9. Why does `FORCE RLS` not protect when the runtime role is a superuser?
10. What happens if permissive tenant and owner policies are combined wrongly?
11. What problem does `set_config(..., true)` solve under connection pooling?
12. Why must setting context and running queries share the same transaction?
13. Can a client declare `app.tenant_id=t2` as evidence?
14. Does custom-GUC-based RLS prevent all SQL injection?
15. If an actor's role is revoked after a PDP PERMIT, how should it be handled?
16. If a guarded UPDATE returns 0 rows, should success be reported?
17. How should a batch update containing one row from another tenant be handled?
18. Should the runtime role hold `TRUNCATE` privileges?
19. Why does export require a different permission from read?
20. Is an already-issued signed URL immediately revoked when ACL changes?
21. What is wrong with a worker trusting a queue message's client-supplied `tenantId`?
22. When the PDP fails, may the system fall back to `SELECT *`?
23. Is testing RLS only as a superuser sufficient?
24. How does an audit `PERMIT` differ from `APPLIED`?

### Suggested Answers

1. Tenant membership is not automatically an ACL for every object.
2. **No**, under a viewer-only policy.
3. **No**, owner transfer is a separate action.
4. Do not return the document; 404/403 per existence policy.
5. Join on both `tenant_id` and `project_id` or composite keys.
6. Yes, all of them can leak data or metadata.
7. No, because pagination breaks and forbidden rows were already loaded.
8. `USING` filters existing rows; `WITH CHECK` validates new rows after writes.
9. Superusers can bypass RLS; least-privilege runtime roles are required.
10. `OR` may grant access via `tenant OR owner` instead of `AND`.
11. Transaction-local context does not leak across requests.
12. So the policy applies to the exact connection and clears on commit/rollback.
13. No, tenant must be server-verified.
14. No, an attacker with arbitrary SQL execution can try altering the GUC.
15. Re-check/guard/isolate per consistency requirements and risk.
16. No, that is `NOT_APPLIED`/`CONFLICT`/`NOT_FOUND` per contract.
17. Check each item, rolling back or returning proper per-item outcomes.
18. No, RLS does not row-filter `TRUNCATE` like `DELETE`.
19. Exports increase bulk-leak risk; separate scope/fields/auditing are needed.
20. Not automatically; depends on TTL/storage revocation mechanisms.
21. Confused deputy and cross-tenant mutations.
22. No, fail closed.
23. No, test with the real runtime role and app pool.
24. `PERMIT` is a policy decision; `APPLIED` is a committed side effect.

## 30. Enforce at the Data Layer Checklist

- [ ] Every data access has explicit subject, action, resource, tenant, and context.
- [ ] PEP/PDP is invoked on the server before accessing or writing data.
- [ ] Repositories expose `findReadable`/`updateIfAuthorized` instead of broad `findById`.
- [ ] `SELECT` queries constrain tenant, object, and ACL/owner/role per action.
- [ ] Tenant membership is never conflated with read access to all objects.
- [ ] JOINs and foreign keys enforce composite tenant scope where needed.
- [ ] List/search/count/aggregate/pagination operate on the authorized dataset.
- [ ] Bulk/export operations have dedicated permissions and check every resource.
- [ ] `INSERT` sets owner/tenant from the server, never trusting the body.
- [ ] `UPDATE`/`DELETE` include guards, state, version, allowlisted fields, and `RETURNING`.
- [ ] Soft delete, restore, purge, and retention are separate actions.
- [ ] Field-level reads/writes are enforced in queries/projections/DTOs/serializers.
- [ ] RLS, if used, has proper `USING`/`WITH CHECK` and an appropriate runtime role.
- [ ] Permissive/restrictive policy composition is reviewed, never widened by accidental `OR`.
- [ ] Runtime is not a superuser and holds no `BYPASSRLS` or dangerous schema privileges.
- [ ] Table owner, `FORCE RLS`, and `SECURITY DEFINER` are reviewed.
- [ ] DB tenant context comes from the server, is bound to the transaction/connection, and never leaks across pools.
- [ ] SQL is parameterized; dynamic identifiers use allowlists.
- [ ] Transactions/locking/revisions protect against TOCTOU and concurrency races.
- [ ] Search indexes, caches, object storage, signed URLs, and warehouses preserve data scope.
- [ ] Workers/cron jobs have identity, tenant/action scope, and audits, never trusting arbitrary payloads.
- [ ] PDP/PIP errors or missing context fail closed.
- [ ] Audits distinguish decision, `affectedRows`, enforcement outcome, and outbox events.
- [ ] Tests cover two tenants, colliding IDs, raw SQL, RLS runtime role, GraphQL, and workers.
- [ ] Schema/policy migrations are reviewed so no unguarded access paths emerge.
- [ ] Broad DB privileges are never used as a workaround when enforcement errors occur.

**Key takeaway:** **Enforcing at the data layer means constraining permissions right along data read and write paths**, rather than only checking login or hiding buttons at controllers. A single PERMIT applies only to the **exact actor, action, resource, and context**; repositories, guarded SQL, RLS, DB privileges, transactions, and output filtering must protect queries, lists, exports, caches, and workers alike. **RLS is defense in depth, never a replacement for object-level policy or least-privilege design.**
