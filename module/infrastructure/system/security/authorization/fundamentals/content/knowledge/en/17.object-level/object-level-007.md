# Object Collection Filtering: Filtering Resource Collections by Access Permissions

Suppose Lan is allowed to read 7 documents in a workspace containing 10,000 documents. The `GET /documents` API does not merely need to decide whether Lan may **open the list screen**; it must also ensure every row, total count, ordering, search suggestion, and exported file **never exposes documents Lan is not allowed to know about**. If the server fetches 10,000 documents, paginates 20 rows, and only then removes unauthorized documents, the user can receive abnormally empty pages, incorrect totals, or leaked metadata.

**Object collection filtering** is the technique of determining and returning the **subset of objects a principal is permitted to discover/read in the current context**, while applying authorization predicates *before* presentation operations such as pagination, sorting, counting, or export. It is a vital part of **object-level authorization** and defense against **Broken Object Level Authorization (BOLA)**, especially in multi-tenant systems.

This lesson belongs to the **Object-level** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It applies the **subject – action – resource – context** model, RBAC/ABAC, per-object and per-tenant permissions, server-side enforcement, policy management, auditing, and testing for access flaws.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **collection authorization**, **item-level authorization**, **field-level authorization**, and separate permissions for `list`, `read`, `search`, and `export`.
- Express the authorized result set as the **intersection of business predicates and permission predicates**.
- Design SQL queries that accurately filter tenant, owner, ACL, role, and ABAC attributes prior to `LIMIT/OFFSET` or keyset pagination.
- Avoid **post-filtering after pagination**, count leaks via `COUNT`, facets, search autocomplete, sorting, and aggregations.
- Understand how to use **PostgreSQL Row-Level Security (RLS)** as defense in depth along with its limitations.
- Keep list-endpoint policies consistent with single-object read policies, never treating `document:list` as permission to read every object.
- Protect caches, batch APIs, GraphQL resolvers, export workers, and indirect queries.
- Test BOLA/IDOR, cross-tenant access, stale ACLs, explicit denies, list/search side channels, and TOCTOU at real data scale.

## 2. The Problem: Authorizing One Object Differs from Filtering a Collection

A single-document read endpoint may do:

```text
1. Authenticate actor.
2. Resolve actor's tenant.
3. Load document by tenant and ID.
4. Check document:read on that exact object.
5. Only on PERMIT, return permitted data.
```

For collections, the object set can be huge. You cannot assume a user can read everything simply because they may invoke the route:

```http
GET /api/tenants/tenant-A/documents?pageSize=20
Authorization: Bearer <valid-access-token>
```

Tenant A may contain:

| Object | Attributes | Is Lan allowed to see it? |
| --- | --- | --- |
| `doc-1` | Owner Lan, `INTERNAL` | Yes, if other conditions hold |
| `doc-2` | Owner Minh, `PRIVATE`, no ACL for Lan | No |
| `doc-3` | Owner Minh, `document:read` ACL for Lan | Yes |
| `doc-4` | Tenant B | No, even if ID is guessed |
| `doc-5` | Tenant A, `RESTRICTED`, Lan's clearance too low | No |
| `doc-6` | Tenant A, `TENANT` visibility, Lan holds tenant-wide read | Yes if policy allows |
| `doc-7` | Tenant A, deleted or under legal restriction | Per policy; typically hidden |

Thus, **"Lan holds `document:list`"** may only authorize using the list feature, while which rows are returned still depends on **per-object permissions** and visibility rules.

### Concepts to Distinguish

| Concept | Meaning |
| --- | --- |
| **List authorization** | May the subject invoke the listing operation in this scope? |
| **Collection filtering** | Which specific objects are allowed to appear in the results? |
| **Object read authorization** | May the subject open a specific object and view its contents? |
| **Field-level authorization** | Which fields of an object may be returned? |
| **Query/business filtering** | Which objects match business search criteria, status, or dates? |
| **Aggregation authorization** | Which counts, statistics, facets, and reports may be computed from the permitted set? |

A system may define `list` as viewing select metadata while `read` grants full content. Then the set of **discoverable** objects can differ from the set of **content-readable** objects. The API contract must make this distinction explicit rather than assuming they are identical.

## 3. Security Invariants of Collection Filtering

Let:

```text
AllTenantObjects(T) = set of objects belonging to tenant T
BusinessMatch(q, r) = object r matches business filter q
Discoverable(p, r, c) = policy permits principal p to discover r in context c
Readable(p, r, c) = policy permits p to read content of r in c
```

The list result set can be defined as:

```text
VisibleResults(p, T, q, c) =
  { r ∈ AllTenantObjects(T)
    | BusinessMatch(q, r)
      AND Discoverable(p, r, c) }
```

In apps using the same policy for list and read, `Discoverable` may equal `Readable`; in others, they are independent checks. Either way, **never return an object outside the contracted permitted set**.

Correct pipeline:

```text
tenant scope
  ∩ business predicate
  ∩ policy predicate (subject/action/object/context)
  → authorized set
  → ORDER BY
  → LIMIT / cursor
  → field projection and response
```

Practical note: optimizers rearrange execution plans for `WHERE`, `JOIN`, and `ORDER BY`; the diagram expresses **result-set semantics**: security predicates must shape the paginated set itself, rather than running an ad-hoc application filter after `LIMIT`.

### Four Invariants to Verify

1. **No unauthorized object leaks:** every returned object belongs to the exact tenant and is authorized for display.
2. **No indirect metadata leaks:** `totalCount`, facets, search suggestions, cursors, and aggregates reveal nothing about forbidden objects beyond policy.
3. **No privilege escalation from list to read/export:** appearing in a list does not automatically authorize all fields, attachments, or exports.
4. **No error decisions treated as Permit:** PDP/PIP timeouts, unmatched policies, or missing permission facts never widen the result set.

## 4. Why Filtering After Pagination Is Wrong

A common implementation mistake:

```ts
// WRONG: limits the initial set first, then filters per object.
const page = await documents.findMany({
  where: { tenantId },
  take: 20,
  skip: 40
});
const result = [];
for (const document of page) {
  if (await policy.canRead(principal, document)) {
    result.push(document);
  }
}
return { items: result, totalCount: await documents.count({ tenantId }) };
```

Suppose out of 20 rows in `page`, only 2 are permitted; hundreds of valid rows may sit later in the table, yet the user receives a 2-item page. `totalCount` also reveals the tenant's entire document count instead of permitted items. Consequences include:

- Pages with 0 items even when authorized resources exist on later pages.
- Wrong `hasNextPage` and `totalCount`, or leaking unauthorized data volume.
- Inability to guarantee `pageSize` over the permitted set.
- High latency from thousands of per-object PDP queries (**N+1 authorization**).
- Sorting/searching runs over the unfiltered set, creating side channels via ordering and counts.

**The right goal** is pushing authorization predicates into **the data-source query**, or using a trusted Resource Search / predicate mechanism to compute the authorized set before pagination.

### Is Application-Layer Filtering Ever Acceptable?

In some architectures, policies are too complex to express fully in SQL. Batch evaluation or post-query checks may be necessary, provided you:

- Guarantee **zero objects/metadata are emitted before evaluation**.
- Never compute counts, cursors, facets, or page sizes over the unfiltered set and expose them.
- Implement an **internal cursor-scanning** strategy until enough authorized items are collected or the set finishes, with resource caps and proper partial/timeout handling.
- Avoid claiming exact whole-collection pagination when it cannot be guaranteed.
- Prefer query predicates / authorized IDs from a supported policy engine when feasible.

Post-filtering can only be safe when the entire collection semantics are redesigned around it — never by slapping `.filter()` after `LIMIT`.

## 5. Permission Sources for Building the Authorized Set

Collection filtering need not rely on a single `owner_id` column. Depending on the system, an object can be readable through multiple paths:

| Source | Example | Filtering requirement |
| --- | --- | --- |
| **Tenant membership** | Actor active in tenant A | Never view tenant B objects |
| **Ownership** | `document.owner_principal_id = actor` | Current owner, never client-asserted owner |
| **Object ACL** | `document_acl` grants `document:read` | Active, unexpired, matching object and tenant |
| **Project membership** | Project A1 member reads project docs | Verify active project relationship |
| **RBAC permission** | Role `reader` gives `document:read` in tenant | Active role/assignment, matching scope |
| **ABAC** | `classification <= clearance`; state and retention | Attributes from trusted, fresh sources |
| **Visibility/sharing** | `visibility=TENANT` | Tenant-internal only; never treat as public Internet |
| **Delegation** | User delegated read access for a time window | Validate grant, actor, scope, expiry |
| **Explicit deny / restriction** | Locked object or blocked subject | Apply proper policy precedence |

A decision can combine a **union of granting paths** intersected with **mandatory restrictive conditions**:

```text
AllowedObject =
  TenantOK
  AND PrincipalActive
  AND HasListOrDiscoverActionPermission
  AND DataClassificationOK
  AND ResourceStateOK
  AND (
      IsOwner
      OR HasActiveObjectGrant
      OR HasAuthorizedProjectAccess
      OR HasTenantWideReaderGrant AND VisibilityAllows
  )
  AND NOT ExplicitDeny
```

This is an **illustrative policy** using permit-when-satisfied with deny precedence. A real engine may have different combining semantics; translating to SQL must **preserve exact semantics** of the formal rules. Never take a union of allows while dropping deny rules.

## 6. Multi-Tenant and ACL Schema Example

Suppose the tables are:

```text
tenant_principals(tenant_id, id, account_id, status, clearance_rank)
documents(tenant_id, id, project_id, owner_principal_id,
          classification_rank, visibility, state, deleted_at, created_at)
document_acl(tenant_id, document_id, principal_id,
             permission_code, status, valid_until)
document_denials(tenant_id, document_id, principal_id, action, status)
role_assignments(tenant_id, principal_id, role_id, status)
role_permissions(tenant_id, role_id, permission_code)
```

Lan has `tenantPrincipal=tp-A-17`, `clearance_rank=2` (e.g., `CONFIDENTIAL`), read permission, and some ACLs. Minh has private documents in the same tenant. A correct query cannot be simply:

```sql
SELECT id, title FROM documents WHERE tenant_id = :tenant_id;
```

It must express **exact object-level conditions**; not every member can see every object in the same tenant.

### Schema with Composite Foreign Keys

Condensed PostgreSQL example:

```sql
CREATE TABLE documents (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    project_id UUID NOT NULL,
    owner_principal_id UUID NOT NULL,
    title TEXT NOT NULL,
    classification_rank SMALLINT NOT NULL CHECK (classification_rank BETWEEN 0 AND 3),
    visibility TEXT NOT NULL CHECK (visibility IN ('PRIVATE', 'TENANT')),
    state TEXT NOT NULL CHECK (state IN ('DRAFT', 'IN_REVIEW', 'PUBLISHED', 'ARCHIVED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE document_acl (
    tenant_id UUID NOT NULL,
    document_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    permission_code TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'REVOKED')),
    valid_until TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, document_id, principal_id, permission_code),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents (tenant_id, id)
);

CREATE TABLE document_denials (
    tenant_id UUID NOT NULL,
    document_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    action TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'REVOKED')),
    PRIMARY KEY (tenant_id, document_id, principal_id, action),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents (tenant_id, id)
);
```

These tables are only **part** of the model. Production requires foreign keys constraining principal/project to the same tenant, indexes, membership rules, auditing, role definitions, assignment expirations, and deny policies. Composite `(tenant_id, document_id)` prevents ACLs from pointing across tenants, yet **does not replace read authorization**.

## 7. Pre-Pagination SQL Filtering with Owner, ACL, and Visibility

Inputs `:tenant_id`, `:principal_id`, and `:clearance_rank` must come from an **authenticated principal** and trusted server source, never directly from the request body. Assume `document:list` already passed, membership/role are active, and policy permits reading an object if owner, holding a read ACL, or `TENANT` visibility with a matching tenant-wide grant.

```sql
SELECT
    d.id, d.title, d.state, d.created_at
FROM documents AS d
WHERE d.tenant_id = :tenant_id
  AND d.deleted_at IS NULL
  AND d.classification_rank <= :verified_clearance_rank
  AND d.state <> 'ARCHIVED'
  AND (
    d.owner_principal_id = :principal_id
    OR EXISTS (
      SELECT 1
      FROM document_acl AS a
      WHERE a.tenant_id = d.tenant_id
        AND a.document_id = d.id
        AND a.principal_id = :principal_id
        AND a.permission_code = 'document:read'
        AND a.status = 'ACTIVE'
        AND (a.valid_until IS NULL OR a.valid_until > CURRENT_TIMESTAMP)
    )
    OR (
      d.visibility = 'TENANT'
      AND :has_tenant_wide_read = TRUE
    )
  )
  AND NOT EXISTS (
    SELECT 1
    FROM document_denials AS deny
    WHERE deny.tenant_id = d.tenant_id
      AND deny.document_id = d.id
      AND deny.principal_id = :principal_id
      AND deny.action = 'document:read'
      AND deny.status = 'ACTIVE'
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size;
```

**Important points:**

- `d.tenant_id = :tenant_id` blocks cross-tenant resources.
- `classification_rank` comes from a trusted security source, never client-asserted.
- Owner/ACL/visibility branches encode **the authorized paths** under the sample policy.
- `NOT EXISTS` expresses explicit-deny precedence **if formal policy defines it that way**.
- `ORDER BY ... LIMIT` executes over the set already constrained by permission predicates.
- Select only columns permitted in list metadata; `SELECT *` easily leaks sensitive content.
- `:has_tenant_wide_read` must be computed server-side from valid grants/roles, never read as `true` from the query string.

**Limitations of this query:** it does not cover nested groups, project-inherited permissions, delegated access, role-based denies, legal holds, or complex row-level ABAC. Never treat this SQL as equivalent to another policy engine without proving semantic equivalence.

### Avoiding Duplicate Rows

`EXISTS` is helpful for multi-source permissions because each document appears once regardless of how many ACL grants match. A direct `JOIN` against an ACL table when a document holds multiple grants can create **duplicate rows**, breaking pagination and counts. When `JOIN` is necessary, guarantee uniqueness or use `DISTINCT`/grouping with clear awareness of performance and sorting.

## 8. List Permission and Read Permission Can Differ

A product may define:

- `document:list`: permitted to discover metadata lists in a tenant/project.
- `document:read`: permitted to read a specific document's content.
- `document:download`: permitted to download attachments or originals.
- `document:export`: permitted to export a dataset or search results.

For instance, a reviewer might know **a document awaits review** yet remain barred from reading sensitive data until assigned. In that case:

| Permission | Visible metadata | Visible content |
| --- | --- | --- |
| Scoped `document:list` | Reference ID and policy-permitted status | Not necessarily |
| `document:read` on object | Metadata and permitted fields | Possibly yes, per field policy |
| `document:download` | Metadata needed to generate link | Permitted file if resource/ACL pass |
| `document:export` | Granted set and fields | Export file/job per dedicated policy |

**Never use `canList=true` to infer `canRead=true` for every item**, nor treat reading one object as bulk export authority.

### Two Layers of Verification

```text
May the request invoke the list endpoint?
    -> PEP checks document:list in tenant/project.

May object X appear in the collection?
    -> Policy checks discover/read scope for that exact X.

May field Y of X be returned?
    -> Projection/redaction per field-level policy.
```

If an application designs `list` to include reading certain metadata fields, document **those exact fields** so both queries and serializers comply.

## 9. Proper Pagination Over the Authorized Set

### OFFSET Pagination

With permissions filtered directly in SQL:

```sql
SELECT d.id, d.title
FROM documents d
WHERE d.tenant_id = :tenant_id
  AND /* trusted policy predicate here */
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size OFFSET :offset;
```

The comment `/* trusted policy predicate ... */` is a **placeholder**: never deploy a real query without replacing it with actual authorization predicates. `OFFSET` demonstrates filtering before limit cleanly, yet on large datasets high offsets are costly and sensitive to ordering shifts from inserts/deletes.

### Keyset Pagination

Keyset pagination is generally preferable for large collections. With sort (`created_at DESC, id DESC`):

```sql
SELECT d.id, d.title, d.created_at
FROM documents AS d
WHERE d.tenant_id = :tenant_id
  AND d.deleted_at IS NULL
  AND d.classification_rank <= :clearance_rank
  AND /* full object-level predicate */
  AND (
    :cursor_created_at IS NULL
    OR (d.created_at, d.id) < (:cursor_created_at, :cursor_id)
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :limit_plus_one;
```

Here too the policy predicate must be replaced with real filtering. `<` applies to **descending** sort in this sample. Cursors should carry sort order and stable tie-breaker keys; the server must validate tenant, principal, filters, and allowed limits/sorts.

### Never Trust Client-Crafted Cursors

Cursors can be signed or encrypted/mapped server-side to prevent tampering. Even so, a cursor is **not an authorization ticket**; every subsequent page must still evaluate tenant/principal and active policy.

A cursor might contain:

```json
{
  "tenantId": "tenant-A",
  "principalId": "tp-A-17",
  "sort": "created_at_desc_id_desc",
  "lastCreatedAt": "2026-11-20T09:00:00Z",
  "lastId": "doc-A-19",
  "filterHash": "sha256-of-canonical-filter",
  "expiresAt": "2026-11-28T10:00:00Z"
}
```

This is an **illustrative payload**. Never rely on plain Base64 JSON for integrity; use MAC signatures or opaque server-side tokens, and avoid placing sensitive data inside client-readable cursors. Expiration and filter hashes must be verified during processing.

## 10. COUNT, hasNextPage, Facets, and Aggregations

Collection metadata can also leak information.

### COUNT Must Use the Same Security Predicate

```sql
SELECT COUNT(*)
FROM documents d
WHERE d.tenant_id = :tenant_id
  AND /* same authorized-object predicate as list */
  AND /* same business filters as request */;
```

If the list returns 7 documents while `COUNT(*)` returns 10,000, the system discloses the volume of unauthorized documents. If exact counts cannot be computed reliably under dynamic policies, **omit exact counts** or provide metadata governed by explicit non-disclosing rules.

### `hasNextPage` Must Also Be Computed Over the Permitted Set

One technique is querying `page_size + 1` **over the filtered set**, returning `page_size` items and using the extra row solely to determine `hasNextPage`. Never use "more rows exist after offset in the whole tenant" as proof of a next page for the user.

### Facets, Search Suggestions, and Aggregations

Suppose the UI displays:

```text
Tag "M&A": 26 documents
Owner "CEO": 4 documents
Classification "RESTRICTED": 13 documents
```

Even without seeing document content, those numbers reveal sensitive documents. Compute facets strictly from the **authorized set** per contract. The same applies to:

- Autocomplete for document titles, customer names, owners.
- Search rankings and snippets.
- Dashboard charts, histograms, top categories.
- Total storage size, latest modification timestamps.
- GraphQL `totalCount` and `pageInfo`.
- APIs returning lists of IDs without content.

**Do not protect only returned rows; protect every signal derived from forbidden rows.**

## 11. Combining ABAC with Collection Filtering

ABAC uses attributes of subject/resource/context:

```text
subject:
  tenant_id = tenant-A
  clearance_rank = 2
  project_memberships = [A1]

resource:
  tenant_id = tenant-A
  classification_rank = 3
  project_id = A1
  visibility = PRIVATE

action = document:list
context = authenticated session, policy version, request scope
```

Even though the subject belongs to project A1, the resource has classification rank 3 exceeding clearance 2 and must be excluded from the list if policy requires clearance checks.

Common ABAC predicates come from:

| Condition | Query expression |
| --- | --- |
| Tenant equality | `d.tenant_id = :tenant_id` |
| Clearance | `d.classification_rank <= :verified_clearance` |
| Resource state | `d.state IN ('DRAFT', 'PUBLISHED')` per policy |
| Owner | `d.owner_principal_id = :principal_id` |
| Project member | `EXISTS` against tenant/project membership table |
| Active ACL | `EXISTS` valid grant for exact action |
| Deny | `NOT EXISTS` matching active deny if policy defines deny-override |
| Retention restriction | Appropriate `legal_hold` or compliance state condition |

Not every ABAC rule translates cleanly to simple SQL. **Time windows**, external attributes, or multi-hop relationships may require a trusted predicate builder or a Resource Search service.

### Semantic Drift Between List and Read

A subtle bug:

- The detail read API queries the PDP and enforces current policy.
- The list API uses handwritten SQL, **forgetting a new deny rule** or ignoring ACL expiration.

Result: the list leaks metadata of objects that single-object read Denies. To prevent this:

1. Maintain a **shared policy definition** or a formal compiler/predicate generator.
2. Write **contract tests**: every listed item must satisfy the corresponding discover/read policy.
3. Whenever rules change, audit list/search/count/export endpoints together.
4. Version policies/predicates and monitor rollouts.
5. Never maintain "simplified" permission mirror tables without a sound synchronization/invalidation strategy.

## 12. Using a PDP or Policy Engine to Filter Results

Architecturally, there are three approaches:

| Approach | Advantage | Caveats to address |
| --- | --- | --- |
| **SQL predicates aligned with policy** | Early filtering in DB; strong performance and pagination | Prone to drift if handwritten when policies evolve |
| **Resource Search / predicates from policy engine** | Can keep semantics aligned between PDP and query | Use only if engine/adapter truly supports it; guard compilation, scoping, and query execution |
| **Per-object batch evaluation** | Works with policies not expressible in SQL | Higher cost, hard counts/pagination; needs safe scanning and limits |

Some authorization systems support **resource search**, identifying accessible objects or emitting query predicates. Never assume every PDP, AuthZEN protocol, or library version supports the same query filtering; rely on your stack's verified contract.

### Verifying Policy Equivalence

If the PDP decides:

```text
PERMIT document:read when:
  same_tenant
  AND (owner OR active_acl OR eligible_project_role)
  AND clearance_ok
  AND not_explicitly_denied
```

then the collection filter must reflect **the exact same logic** as the discovery policy. SQL checking only `owner OR active_acl` while omitting `not_explicitly_denied` is incomplete. When policies include request-level conditions (MFA, risk score), the query must also verify **server-verified context** or block listing if un-evaluable.

## 13. PostgreSQL Row-Level Security (RLS)

**RLS** is a PostgreSQL feature restricting which rows a database role can read/write based on DB policies. It is useful as **defense in depth** to reduce forgetting tenant filters, yet **never replaces the application's PEP/PDP or full object-level policy**.

### Tenant-Only Protection Example

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_isolation
ON documents
FOR ALL
TO app_runtime
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

**Tenant isolation only.** Once the app role enters tenant A, this policy **does not check owner, ACL, classification, role, action, or field-level permissions**. Never assume enabling RLS above solves intra-tenant BOLA.

To use session context safely with connection pools:

```sql
BEGIN;
SELECT set_config('app.tenant_id', :verified_tenant_id, true);
-- SELECT/UPDATE run inside the same transaction under DB role app_runtime.
COMMIT;
```

`true` in `set_config` scopes the setting to the transaction; ensure **every protected query runs inside the proper transaction/context** without inheriting leftover session state from an earlier request. Never pass a **client-supplied** tenant ID into RLS without authenticating principal and membership first.

### Caveats When Using RLS

- Table **owners**, superusers, and roles with `BYPASSRLS` may bypass policies unlike `app_runtime`; `FORCE ROW LEVEL SECURITY` covers table owners in many cases yet never overrides superuser/`BYPASSRLS`.
- App runtime must use an appropriately restricted DB role **with no bypass privileges**.
- A tenant RLS policy is one defensive layer; object authorization must still evaluate full permissions and conditions.
- Policies referencing ACL tables can introduce privilege, recursion, or performance pitfalls; design carefully rather than stuffing untested logic into an RLS expression.
- Related tables, views, `SECURITY DEFINER` functions, and replica/analytics read paths require separate review.
- Application-set session context must derive from trusted authentication and tenant membership.

Never use RLS as an excuse to omit checks on `document:export`, ACLs, share links, field-level redaction, or external service calls.

## 14. TypeScript: Handling List Queries with Repository Predicates

An auditable API should separate responsibilities cleanly:

1. Authenticate actor.
2. Resolve active tenant principal.
3. Verify `document:list` on the requested scope.
4. Build query with an **authorized-object predicate** from server facts.
5. Apply validated filter/sort/cursor parameters.
6. Read and serialize only fields belonging to the list contract.

TypeScript repository-pattern example:

```ts
type DocumentListQuery = {
  search?: string;
  projectId?: string;
  pageSize: number;
  cursor?: string;
  sort: "newest" | "oldest";
};

async function listDocuments(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const input: DocumentListQuery = validateListQuery(req.query);

  const principal = await tenantPrincipals.resolveActive({
    actorId: actor.id,
    tenantId
  });
  if (!principal) throw new ForbiddenError();

  const allowedToList = await authorization.canListDocuments({
    principal, tenantId, projectId: input.projectId
  });
  // Must fail closed on PDP error or non-PERMIT.
  if (!allowedToList) throw new ForbiddenError();

  const cursor = input.cursor
    ? await cursors.verifyAndDecode({
        token: input.cursor,
        tenantId,
        principalId: principal.id,
        query: input
      })
    : null;

  const result = await documents.findVisiblePage({
    tenantId,
    principalId: principal.id,
    verifiedClearance: principal.clearanceRank,
    tenantWideRead: principal.canReadTenantVisibleDocuments,
    projectId: input.projectId,
    search: input.search,
    sort: input.sort,
    pageSize: Math.min(input.pageSize, 100),
    cursor,
    policyVersion: authorization.currentPolicyVersion
  });

  // findVisiblePage must filter permissions in the query BEFORE LIMIT/cursor,
  // and return only fields allowed in list responses.
  return res.json({
    items: result.items.map(toAllowedListProjection),
    nextCursor: result.nextCursor
  });
}
```

**This is illustrative code, not a drop-in library API.** Attributes like `principal.canReadTenantVisibleDocuments` and `clearanceRank` must be computed server-side from verified sources with membership status and permission version checks. `findVisiblePage` **must never** be implemented as `findAll → paginate → filter`.

### Never Concatenate SQL from Query Strings

Client-chosen sort/filter parameters must use an **allowlist**; data values must use bind parameters. Insecure example:

```ts
// WRONG: client controls SQL identifiers and predicates.
const sql = "SELECT * FROM documents ORDER BY " + req.query.sort;
```

Safe pattern:

```ts
const SORT_SQL: Record<"newest" | "oldest", string> = {
  newest: "d.created_at DESC, d.id DESC",
  oldest: "d.created_at ASC, d.id ASC"
};

// sort is enum-validated; data values always use bind parameters.
const orderBy = SORT_SQL[input.sort];
```

Never accept raw SQL permission predicates from clients. If dynamic query building is required, use parameterized APIs and ASTs/predicates generated by a trusted policy system.

## 15. GraphQL, DataLoader, and Nested Collections

GraphQL is particularly prone to gaps because one response spans multiple relationship levels:

```graphql
query {
  projects {
    id
    documents {
      edges {
        node {
          id
          title
          owner { email }
        }
      }
      totalCount
    }
  }
}
```

**Do not protect only the root resolver.** Each nested collection requires:

- Permission to list the corresponding project.
- Tenant/project scoping for the `documents` collection.
- Discoverability permission for each individual document.
- Field-level policy on `owner.email` or sensitive fields.
- `totalCount` computed strictly over permitted documents.
- Cursor/pagination bound within the parent scope.

### DataLoader Does Not Remove Authorization

DataLoader batches queries to eliminate N+1 problems, yet its cache key must never leak across users or tenants. Never use a global loader keyed only by `documentId` without tenant/authorization context. If a DataLoader passes unverified objects between resolvers, every resolver must still enforce authorization.

A sound design is a **request-scoped loader** bound to tenant/principal using permission-scoped repositories. Furthermore, when field sensitivity differs across resolvers, apply field-level projection/redaction after verifying field permissions.

## 16. Search, Indexes, and Analytics Systems

Applications may search through Elasticsearch/OpenSearch, vector search, or a dedicated search service. Indexes often store metadata or snippets:

```text
searchIndex:
  docId, tenantId, title, owner, tags, classification, bodySnippet
```

If permissions are applied **only after fetching the top 10** from the index:

- The top 10 may consist entirely of unauthorized documents, hiding valid ones completely.
- Total hits/facets can reveal out-of-scope index counts.
- Snippets may cross networks/logs before being stripped from the response.

Solutions must account for search-engine guarantees:

1. Embed security predicates/tenant filters into the index query where possible, with controlled ACL/attribute synchronization.
2. For complex policies, use authorized-ID filters or a trusted query layer; if index state can lag, recheck sensitive items before emission.
3. Never return raw total hits/facets from an unfiltered set.
4. Have a strategy when ACLs or classifications change before the index catches up.
5. Never treat an index as authoritative for newly revoked permissions if SLAs demand immediate enforcement.

### Vector Search and RAG

RAG retrieves document chunks and inserts them into a language model's context. **Collection filtering must occur before chunks enter prompts, logs, or responses.** Filtering displayed results after the model has already processed confidential chunks is too late. Tenant, ACL, classification, and sharing policies must be enforced across the entire retrieval path.

## 17. Exports, Batch Jobs, and Background Reports

`document:list` or `document:read` does not automatically grant `document:export`. Exports also carry high-volume risk and out-of-band file storage:

```mermaid
flowchart TD
    A["User requests export"] --> B["PEP: authentication + tenant principal"]
    B --> C{"Has document:export on scope?"}
    C -- "No" --> X["DENY; create no job"]
    C -- "Yes" --> D["Create job with scope + initiator + policy/version"]
    D --> E["Worker authenticates service identity and loads trusted job"]
    E --> F["Recheck current permissions of initiator/scope"]
    F --> G{"PERMIT?"}
    G -- "No" --> X2["Emit no artifact; audit"]
    G -- "Yes" --> H["Query permission-filtered collection"]
    H --> I["Filter fields, write file in private storage"]
    I --> J["Control artifact download permissions and link expiry"]
```

Key reminders:

- **Job creation** requires separate authorization for the export action.
- **Workers** have a service principal; never use system privileges to bypass the initiator's permissions.
- Export queries must enforce the same **object scope and field-level policy** — never `SELECT * WHERE tenant_id=?`.
- If permissions are revoked while the job waits, cancel or re-evaluate per revocation SLA.
- **Artifact download** paths require authentication/authorization, TTL, and recipient scoping.
- If a worker created a temporary file yet final checks fail, never publish it; delete/quarantine and audit.

Batch APIs updating multiple objects must also filter/verify **each object** or evaluate the set explicitly. `UPDATE documents SET ... WHERE id IN (...)` using only client-supplied IDs is a BOLA flaw when tenant and permission predicates are missing.

## 18. Field-Level Filtering and Projection

Correct object filtering **does not guarantee** every column is safe to return. An item may be permitted in a list while hiding:

- `owner.email` or HR data.
- `classification`/`confidentiality_notes`.
- Document content, attachment URLs.
- `salary` or `personal_id` fields.
- ACLs and collaborator lists.

### Intentional Column Selection

```sql
SELECT d.id, d.title, d.state, d.created_at
FROM documents d
WHERE d.tenant_id = :tenant_id
  AND /* authorized-object predicate */
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size;
```

SQL examples using placeholder policy predicates **are not safe to execute verbatim**. Even once the query filters objects properly, select fields matching the **list contract** and active policy. With field-level ABAC, serializers or views may need to apply redaction after verifying field permissions.

### Never Send Confidential Data for the Frontend to Hide

`res.json(documents.map(d => d))` can inadvertently leak internal fields that the UI simply hides. Frontend masking does not protect network responses, DevTools, intermediary caches, or logs. Use **allowlist projections** and assert in tests that forbidden fields are absent from JSON.

## 19. Consistency, TOCTOU, and Permissions Changing Mid-Pagination

Suppose:

```text
t1: Lan holds a read ACL on doc-42.
t2: List request begins; predicate finds doc-42 permitted.
t3: Admin revokes Lan's ACL on doc-42.
t4: Server paginates and returns doc-42 from an old snapshot.
```

This is a **time-of-check to time-of-use (TOCTOU)** and consistency problem. Depending on the revocation contract:

- For short requests executing within one consistent DB snapshot, snapshot permission state may be acceptable per system policy.
- If revocation **must take immediate effect before data egress**, implement rechecks/locking/version fencing or enforcement aligned with policy.
- Multi-request pagination does not preserve a single frozen snapshot: permissions change between pages; a cursor is not a long-lived authorization grant.
- Never reuse page 1's cached `PERMIT` for subsequent pages without validating expiry, action, tenant, resource, and policy version.

### Transaction Snapshots Do Not Replace Authorization

`REPEATABLE READ` isolation provides a stable snapshot for **one transaction**, yet does not keep external authorization services synchronized, nor automatically satisfy immediate-revocation rules. Never hold a database transaction open across user page scrolling; that introduces severe performance and resource risks.

### Specifics of Relationship-Based Permissions

Objects can transfer owners, change projects, or have shares granted/revoked continuously. When a write/batch operation depends on this state, use **conditional updates**:

```sql
UPDATE documents AS d
SET state = 'ARCHIVED'
WHERE d.tenant_id = :tenant_id
  AND d.id = :document_id
  AND d.state = 'PUBLISHED'
  AND d.version = :expected_version
  AND /* archive permission valid at commit time */
RETURNING d.id;
```

`/* archive permission ... */` is a placeholder requiring real implementation; this statement emphasizes never trusting an ID list fetched in an earlier request. When permissions reside in other tables, use transactions, locks, or re-evaluation under a consistent design.

## 20. Caching Collection Results and Authorization Data

Caching boosts performance yet can leak objects if keys are too coarse:

```text
Wrong:
  cacheKey = "documents:tenant-A:page1"

Safer design direction:
  cacheKey = principal + tenant + action + filter + sort
             + pagination + policyVersion + attributeVersions
```

Wrong example: Minh populates a cache of 50 documents; Lan requests the same tenant and receives Minh's cached response without holding matching ACLs. A user-filtered response **must never be cached as a shared tenant response**.

Design guidelines:

1. **Complete cache keys** including actor/principal, tenant, scope, action, filter, sort, cursor, and policy/ACL versions as appropriate.
2. Cache **field projections** bound to field-level permissions; not just cached object IDs.
3. Implement **invalidation** for membership, ACL, owner, classification, visibility, or policy changes.
4. Keep TTLs short and aligned with revocation SLAs; never serve stale Allows past validity.
5. Configure `Cache-Control` and CDN rules carefully: prevent public/shared caching of user-specific responses containing sensitive data.
6. On cache miss or invalidation, re-evaluate against trusted permission sources; never fall back to "entire collection."

In complex authorization systems, caching **non-sensitive data and query plans** is often safer than long-lived caching of permitted ID sets without reliable invalidation.

## 21. Responses, Errors, and Non-Disclosure

A list API might return:

```json
{
  "items": [
    {"id": "doc-1", "title": "Draft A", "state": "DRAFT"},
    {"id": "doc-3", "title": "Shared Doc", "state": "PUBLISHED"}
  ],
  "nextCursor": null
}
```

Responses should not expose `deniedCount` or "9,998 documents hidden." If the caller is allowed to list yet zero objects qualify, an empty result **can be completely valid**, provided it is not caused by filtering after pagination.

| Situation | Appropriate behavior |
| --- | --- |
| Unauthenticated on private list | `401` per authentication contract |
| Authenticated yet lacks list permission in tenant | `403` or `404` appropriately |
| Permitted to list, zero eligible objects | `200` with `items=[]`, non-disclosing metadata |
| Filter targets an unauthorized project | Return no project metadata; `403`/`404` per policy |
| PDP/PIP cannot verify mandatory conditions | Fail closed; appropriate `5xx`, never an unfiltered list |
| Bad cursor signature or mismatched scope | Reject cursor; never use it to escalate access |
| Overly broad query | Enforce limits/filters/rate caps; never drop security predicates |

Never return role details, ACLs, or deny reasons referencing secret objects in external errors. Internal audits can store reason codes under restricted access.

## 22. Performance and Scalability

A correct filter that runs too slowly can time out and degrade availability. **Performance optimization must never come at the cost of loosening permissions.**

### Common Techniques

| Technique | Benefit | Conditions |
| --- | --- | --- |
| Index `(tenant_id, created_at DESC, id DESC)` | Supports tenant scoping and keyset sort | Matches real query workload |
| ACL index on `(tenant_id, document_id, principal_id, permission_code)` | Accelerates `EXISTS` object grants | Account for active/expiry and grant volume |
| `EXISTS` queries | Prevents duplicate rows with multiple grants | Preserves policy semantics |
| Batch/compiled predicates | Eliminates N+1 PDP evaluations | Filter preserves formal policy semantics |
| Keyset pagination | Efficient at large scale | Stable sort order and protected cursor |
| Denormalized search index | Fast search | Synchronize ACL/classification, handle stale permissions |
| Materialized authorized sets | Helps specialized workloads | Requires reliable versioning/invalidation/revocation |
| PDP/PIP circuit breakers | Stops request storms on dependency failure | **Fail closed**, never return the full collection |

Metrics to track:

- P95/P99 list latency and scanned row counts per tenant.
- Source rows scanned vs. valid items returned.
- PDP/PIP timeout or predicate compilation error rates.
- Requests rejected due to scope/tenant mismatches.
- Discrepancies between single-object `canRead` and discover/list results for the same object.
- Cache hit/miss ratios and invalidation lag.
- Abnormal partial/empty page rates if queries scan in multiple rounds.

Avoid using `principalId` or `resourceId` as high-cardinality metric labels; rely on access-controlled traces/logs for investigation.

## 23. Auditing Collection Filtering

Collection enforcement should be audited at the **action and scope** level, especially for exports and large queries.

```json
{
  "eventType": "authorized_collection_queried",
  "requestId": "req-87a",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "tenantId": "tenant-A",
  "action": "document:list",
  "resourceType": "document",
  "scope": "project-A1",
  "policyVersion": "documents-policy-v9",
  "filterVersion": "filter-v4",
  "resultCount": 12,
  "enforcementOutcome": "SUCCEEDED"
}
```

This is an **illustrative internal event**. Evaluate whether logging `resultCount`, filters, query text, or titles could expose sensitive data. Never log raw access tokens, entire object lists, document contents, or out-of-scope metadata.

Distinguish:

- **Authorization decision:** was invoking the list/export action allowed?
- **Collection enforcement:** which predicate and scope filtered the query?
- **Result disclosure:** how many objects/fields were actually emitted?
- **Policy changes:** which role, ACL, owner/classification, or policy changes affected filters?

Auditing a `PERMIT` at the list step **does not prove** each object was filtered correctly; verify the result set through testing and observability.

## 24. Common Implementation Mistakes

**1. Checking only role before listing.** An `editor` in tenant A reads private objects without ACLs.

**2. Filtering after `LIMIT/OFFSET`.** Sparse pages, wrong counts and `nextCursor`, plus metadata leaks.

**3. `COUNT(*)` across the entire tenant.** Reveals secret object counts even when items are filtered.

**4. Filtering only tenant, omitting object ACLs.** Tenant members view colleagues' private data.

**5. Omitting explicit deny / ABAC.** Handwritten SQL drifts from the PDP policy used by single-item endpoints.

**6. Incorporating permission flags from request body.** Client sends `hasTenantRead=true` to read all documents.

**7. ACL `JOIN` producing duplicates.** One object appears multiple times, corrupting pagination.

**8. Taking search top-N then checking permissions.** Valid items get missed and raw facets/snippets leak.

**9. RLS bypassed by DB owner/superuser.** Application assumes policies hold while running with a privileged role.

**10. RLS context bleeding across connection pool.** Tenant A set on a session gets reused by request B.

**11. GraphQL nested resolvers skipping object checks.** Root query is guarded while nested collections or owner fields leak data.

**12. Caching user-specific responses under a shared tenant key.** Another user receives out-of-scope results.

**13. Export worker using a global service role.** API filtered properly, yet the export dumps the entire tenant.

**14. Failing to recheck after ACL revocation.** Old cursors/jobs/Permits keep serving data.

**15. Overly wide projections.** Permitted objects still leak sensitive columns via `SELECT *`.

**16. Returning "50 items hidden."** The hidden count itself leaks out-of-scope existence.

**17. Unknown policy/missing PIP defaulting to allow.** Infrastructure failures expose the collection.

**18. Bulk update checking only one object.** First ID passes, then the entire client-supplied list gets updated.

## 25. Object Collection Filtering Test Matrix

Sample dataset:

- Tenant A has Lan (`editor`, clearance `CONFIDENTIAL`), Minh (`viewer`, clearance `INTERNAL`), Hoa (`auditor`).
- Tenant B has different documents, plus one sharing a colliding ID if IDs are only tenant-unique.
- `doc-A-1`: owner Lan, `DRAFT`, `INTERNAL`.
- `doc-A-2`: owner Minh, `PRIVATE`, not shared with Lan.
- `doc-A-3`: owner Minh, active read ACL for Lan.
- `doc-A-4`: classification `RESTRICTED`, higher than Lan's clearance.
- `doc-A-5`: `TENANT` visibility yet Lan lacks tenant-wide read in one test case.
- `doc-A-6`: explicit deny for Lan even though an allow grant also exists.
- 100 unauthorized objects sort ahead of the permitted objects.

| Test case | Condition | Expected |
| --- | --- | --- |
| Owner | Lan lists discoverable documents | `doc-A-1` appears |
| Others' private object | Lan lists `doc-A-2` with no ACL | Absent, no metadata leaked |
| Active ACL | Lan lists `doc-A-3` with read grant | Appears if other conditions hold |
| Expired ACL | `doc-A-3` grant expired | Absent |
| Revoked ACL | Grant revoked before new request | Absent within revocation SLA |
| Explicit deny | `doc-A-6` has both allow and deny | Absent if deny-override is policy |
| High classification | Lan clearance 2, `doc-A-4` rank 3 | Absent |
| Tenant-wide visibility | `TENANT` object yet user lacks tenant-wide read | Absent |
| Cross-tenant ID | Lan requests tenant A with tenant B object ID | Never returns object B |
| Colliding document ID | A and B share identical ID | Returns exact tenant A object |
| Inactive membership | Lan suspended in A | Returns no private collection |
| Role lacks list action | Principal can read one object yet lacks list permission per contract | List route denies; single-object read may still work |
| List role without read | Principal may see metadata only | Returns valid discover projection only |
| Out-of-scope detail read | User guesses ID in URL | Blocked by object-level policy |
| Post-filter pagination | 100 unauthorized objects sort before 7 valid ones | Pages computed over authorized set; no false empty page |
| OFFSET pagination | Enough permitted objects for multiple pages | Page size/offset accurate on authorized set |
| Keyset pagination | Cursor from prior page | No duplicates or skips within stable snapshot |
| Spoofed cursor | Client edits tenant/`lastId`/`pageSize` in cursor | Rejected or validated; never widens access |
| Cross-principal cursor | Minh uses Lan's cursor | Never fetches under Lan's permissions |
| COUNT | 7 visible, 10,000 tenant records | Count reflects visible set or count omitted |
| hasNextPage | Unauthorized objects remain, zero permitted remain | `hasNextPage=false` |
| Facets | Tags exist only on hidden objects | Zero unauthorized tag stats |
| Search autocomplete | Typing secret object name | Never returns unauthorized titles/snippets |
| Search index stale ACL | Index holds old grant post-revoke | Never serves data past SLA |
| Aggregation | Dashboard stats by owner/classification | Computed strictly from permitted set |
| Multi-grant JOIN | One doc has 3 active ACLs | Item not duplicated, count accurate |
| Invalid sort field | Client injects SQL fragment in sort | Rejected, zero SQL injection |
| Scope-breaking filter | Client filters `tenantId=B` on endpoint A | Never crosses tenant A |
| GraphQL nested | Query `projects → documents → owner.email` | Every level/field authorized |
| DataLoader cache | Two requests for different users/tenants on same server | Zero cache leaks across objects |
| RLS tenant scope | Query intentionally omits `WHERE tenant_id` | Runtime DB role blocked outside tenant by RLS |
| RLS bypass | Query path runs as superuser/`BYPASSRLS` | Test catches misconfigured role |
| Connection pool | Request A then B reuse connection | Tenant context never leaks across requests |
| Field-level | Listed object has confidential columns | Returns allowed projection only |
| Export | Worker exports project A1 yet user sees only 7 objects | File contains no unauthorized objects/fields |
| Missing export role | User has list yet lacks export | Creates no job/file |
| Bulk update | Batch mixes permitted and unpermitted items | Unauthorized items unchanged |
| Stale cache | Owner/ACL/classification change after cache | Never uses stale list past SLA |
| PDP timeout | Valid action/scope decision unavailable | Fails closed; never returns unfiltered collection |
| PIP timeout | Cannot load required ACL/classification | Never defaults to public/allow |
| No-match policy | List action has no rule | Deny by default |
| Audit | List, deny, export, timeout | Accurate actor/tenant/action/scope/outcome; no secrets |

### Property-Based Invariants

```text
Invariant 1:
  For each returned item r:
    r.tenant == authorizedTenant
    AND Discoverable(principal, r, context) == true.

Invariant 2:
  Pagination, COUNT, facets, nextCursor, and aggregates
  never draw from objects outside the authorized set.

Invariant 3:
  Missing or failing authorization
  => never emit sensitive objects or metadata.

Invariant 4:
  Permission to read one specific object
  never grants tenant-wide export/list authority.

Invariant 5:
  When ACL/role/policy changes
  => new results obey revocation and consistency SLAs.

Invariant 6:
  REST, GraphQL, search, workers, and batch
  all enforce equivalent permission scopes for the same action.
```

Tests should assert **response bodies, counts, cursors, facets, page ordering, database state, export artifacts, queues, caches, and audits**. Never look only at HTTP status: a `200` response with 7 valid items yet `totalCount=10,000` can still violate security policy.

## 26. Case Study Exercise

A development team builds an endpoint:

```ts
async function listReports(req, res) {
  const tenantId = req.params.tenantId;
  if (!req.user.roles.includes("analyst")) throw new ForbiddenError();
  const page = await reports.findMany({
    where: { tenantId }, take: 50, skip: Number(req.query.offset)
  });
  return res.json({
    items: page.filter(report => report.ownerId === req.user.id),
    totalCount: await reports.count({ tenantId })
  });
}
```

Identify at least six issues:

1. **Role may belong to a different tenant**: must resolve principal/assignments in the requested tenant.
2. **Role alone is insufficient**: must verify `report:list` action and per-report discovery policy.
3. **Owner check after pagination**: can produce false empty pages and missing results.
4. **Tenant-wide count**: leaks count of unauthorized reports.
5. **Ignores ACL/project grants**: validly shared reports get wrongly excluded.
6. **Unverified user/tenant context assumptions**: `req.user.id` and tenant must come from trusted authentication/membership.
7. **Ignores classification and status**: can leak sensitive documents even when owner matches.
8. **Unvalidated offset/page size**: resource abuse or type-handling risks.
9. **No field projection control**: if `page` loads sensitive columns, the serializer may leak them.
10. **No policy/store failure handling**: must fail closed, never falling back to all reports.

Fix direction: resolve the **effective principal in the tenant**, verify permission to use the list function, build a single policy-aligned **authorized-object predicate**, filter at the data source before pagination/counting, allowlist fields and sort keys, validate responses/cursors, audit, and test across multiple tenants.

## 27. Implementation Checklist

- Does the API clearly distinguish **list**, **read**, **search**, **download**, **export**, and field-level projection per contract?
- Do subject and tenant principal derive from authentication and active memberships?
- Do queries enforce tenant, owner/ACL/role/ABAC/deny predicates **before** pagination and counts?
- Do collection predicates share identical semantics with single-object policies?
- Are listed items periodically verified against single-object policies to detect drift?
- Are `COUNT`, facets, search autocomplete, histograms, and `hasNextPage` computed over the authorized set?
- Is keyset/offset pagination used properly, with cursors protected against tampering and cross-scope replay?
- Are client-supplied sort/filter fields allowlisted and values parameterized?
- Are duplicate rows prevented on ACL `JOIN`s and index performance considered?
- Is RLS (if used) properly configured with app role, tenant context, connection pool cleanup, and `BYPASSRLS` restrictions?
- Do GraphQL nested resolvers, DataLoader, search indexes, and RAG retrieval preserve object/tenant/field policies?
- Do exports/batches/workers enforce checks at the right checkpoints without overly broad service principals?
- Do response/predicate caches bind to principal/tenant/action/resource scope with invalidation?
- When ACL, owner, classification, or membership changes, are consistency/revocation SLAs upheld?
- Do PDP/PIP errors, no-match policies, or missing required attributes **fail closed**?
- Do audits log action, scope, policy version, and enforcement outcome without exposing credentials or sensitive objects?
- Does the test suite cover BOLA/IDOR, cross-tenant access, post-filter pagination, count/facet leaks, cursor abuse, stale ACLs, RLS bypass, and exports?

## Summary

**Object collection filtering** guarantees that an API returns **only objects within the scope a principal is permitted to discover or read**, rather than merely checking whether the user can invoke a `list` route. Conditions for **tenant, owner, ACL, RBAC, ABAC, state, and deny rules** must participate in the query forming the result set **before** pagination, counting, searching, aggregation, and exporting. At the same time, separate **object-level** permissions from **field-level** permissions and sensitive `download`/`export` actions; maintain consistency between the PDP and query predicates; protect caches, GraphQL, RLS, workers, and indexes; and handle attributes changing over time. Only by testing indirect leak channels such as `COUNT`, facets, cursors, and artifacts can a system truly satisfy **least privilege, deny by default, and tenant isolation** at collection scale.
