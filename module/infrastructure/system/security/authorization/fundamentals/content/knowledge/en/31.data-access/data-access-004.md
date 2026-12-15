# Query authorization — Enforcing permissions directly within data queries

## Learning objectives

After completing the **Query authorization** lesson in the **Data access** chapter of module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, learners will be able to:

1. Explain why **a syntactically valid query** is not necessarily **a query the caller is permitted to execute**; distinguish input validation, authentication, authorization, and SQL injection prevention.
2. Construct query scopes matching **subject – action – resource – context**, using RBAC, ABAC, ownership/ACL/ReBAC, field-level controls, and tenant isolation.
3. Write SQL or ORM queries with **authorization predicates before reading, counting, aggregating, or paginating**, avoiding BOLA/IDOR and post-filtering after data leaves the trust boundary.
4. Understand the benefits and limits of **PostgreSQL Row-Level Security (RLS)**, `USING`, `WITH CHECK`, transaction-scoped context, `BYPASSRLS` roles, and connection pooling.
5. Protect cross-table queries, lists/searches, counts, facets, cursor pagination, exports, bulk mutations, caching, GraphQL resolvers, and service-to-service access.
6. Design **read and write authorization**, fail-closed behavior, TOCTOU defenses, auditing, and negative/integration test suites proving **no unauthorized row, field, aggregate, or side effect escapes**.

## 1. What is query authorization?

An API exposes:

~~~http
GET /api/documents?status=approved
Authorization: Bearer <access-token>
~~~

The server needs to know who the caller is, yet an even more critical question remains: **Which set of documents is allowed to participate in this query?**

Suppose the database holds:

~~~text
Tenant T-A:
  D-A1 — owner Lan, project P-1, approved
  D-A2 — owner Minh, project P-2, approved

Tenant T-B:
  D-B1 — owner Hoa, project P-9, approved
~~~

Lan is an editor of project P-1 in T-A and holds no grants for P-2 or T-B. A syntactically runnable query:

~~~sql
SELECT id, title
FROM documents
WHERE status = 'approved';
~~~

will return more documents than Lan is authorized to read. **Query authorization** ensures a query executes strictly over **the set of rows and fields permitted by policy for the current subject, action, and context**.

It is not merely appending `WHERE tenant_id = ?` to every SQL statement; the tenant condition is only **one part** of authorization. A single tenant can contain documents restricted by owner, project, workflow, classification, or explicit shares.

### How this differs from a single-ID check

On `GET /documents/D-A1`, the server can resolve the object first and ask the PDP whether Lan may read it. However, `GET /documents?limit=50` has no fixed object ID prior to querying. **The authorized set of objects must be determined**, usually through query predicates, a precomputed authorized set, or an equivalent mechanism.

### Three outputs that must be protected

**Not only the body**:

- **Row set:** which documents appear; does a secret object exist?
- **Field projection:** are only `title` and `status` visible, or `riskNote` and `salary` too?
- **Derived data:** `COUNT`, facets, sums, top owners, sort order, ETags, search snippets, and pagination cursors.

If an API omits unauthorized rows yet returns `total=127` across the whole DB, authorization still leaks information.

## 2. Distinguishing four control layers

| Layer | Question | Example | What it does NOT protect |
| --- | --- | --- | --- |
| **Authentication** | Who is calling? | Verify Lan's session | May Lan read D-A2? |
| **Input validation** | Are query parameters well-formed? | `limit` is an integer 1–100 | May Lan count all rows? |
| **SQL injection prevention** | Are parameters safely bound? | Prepared statements | Will the query return T-B documents? |
| **Query authorization** | Which rows/fields/aggregates may participate and be returned? | Tenant + role + ACL + classification | Does not by itself enforce quotas or rate/consistency |

The following example **prevents SQL injection**, yet **fails authorization**:

~~~sql
SELECT id, title
FROM documents
WHERE id = :untrusted_document_id;
~~~

Prepared parameters stop the client from altering SQL structure; **they do not determine whether the client has permission on the chosen ID**.

Another example:

~~~ts
// UNSAFE: input is valid yet the query exceeds permissions.
const limit = Math.min(Number(req.query.limit) || 20, 100);
const documents = await db.document.findMany({
  take: limit
});
return res.json(documents);
~~~

Validating `limit` is necessary, yet `findMany` lacks tenant/object scope and may serialize sensitive fields.

## 3. Subject – Action – Resource – Context in queries

Model the question as:

~~~text
Subject:
  actorId = user-lan
  membership in tenant T-A = active
  role = editor of project P-1

Action:
  document.list
  or document.read / document.search / document.export

Resources:
  document set by tenant T-A,
  project P-1, object ACL/ownership, field visibility

Context:
  verified tenant = T-A
  valid device/session/purpose
  classification = normal
  document.deletedAt = null
  policy version and query timestamp
~~~

### A Permit on a route does not imply Permit on every row

A user holding `document.list` may be permitted to **call the list endpoint**, yet the endpoint must restrict **which rows that user may view**.

~~~text
routeAllowed(user-lan, document.list) = true

DOES NOT IMPLY:
  canRead(user-lan, everyDocumentInDatabase) = true
~~~

If the list is designed to return only documents the user may read, policy must clearly define the relationship between `document.list` and `document.read` per object rather than conflating them implicitly.

### Authorization is the intersection of mandatory conditions

In the sample policy:

\[
\operatorname{Visible}(u,d,c)
=\operatorname{Authenticated}(u)
\land\operatorname{Member}(u,d.\text{tenant})
\land\operatorname{TenantMatch}(c,d)
\land\operatorname{RoleAllowsRead}(u,d)
\land\operatorname{ObjectAllowsRead}(u,d)
\land\operatorname{ClassificationAllows}(u,d,c)
\land\neg\operatorname{ExplicitDeny}(u,d,c)
\]

Never replace this with:

~~~text
isAdmin OR sameTenant OR knowsDocumentId
~~~

unless that truly reflects an authoritative policy that has undergone risk analysis and documents its **scope and exceptions**. A single `sameTenant` check is usually insufficient for multi-project or private documents.

## 4. Where must query authorization be enforced?

~~~mermaid
flowchart TD
    C["Browser / API client"] --> G["Gateway / Authentication"]
    G --> EP["API endpoint / PEP: canonical action"]
    EP --> PIP["PIP: membership, roles, ACL, resource facts"]
    PIP --> PDP["PDP: policy / authorized query scope"]
    PDP --> Q{"Can construct safe authorized query?"}
    Q -->|"No / unknown / failure"| DENY["Deny / fail closed"]
    Q -->|"Yes"| REPO["Repository: authorized predicates & columns"]
    REPO --> DB["DB: tenant keys, RLS, transaction guards"]
    DB --> DTO["Server projection, count and pagination"]
    DTO --> C
~~~

The **PEP** decides whether to execute and accepts only policy-compliant results. The **PDP** determines action/row/field conditions. The **PIP** supplies membership, ownership, project relations, classification, and explicit denies from trusted sources. The **PAP** manages policy versions and configuration.

In real designs, part of the PDP may run inside database RLS; the repository may construct predicates from policy; or a dedicated service may return authorized resource IDs. What matters is that **no query path bypasses mandatory conditions**.

### Defense in depth instead of a single "magic middleware"

- Gateway authenticates tokens and may enforce coarse-grained API scopes.
- Handler establishes the **canonical action**, verified tenant, and query parameter schema.
- Service/PDP computes the **permitted resource/field set**.
- Repository embeds authorization conditions in queries/transactions.
- Database RLS/constraints can stop bugs at the repository layer.
- Response DTOs include only policy-granted fields.

**Access is never granted merely because a query runs under a powerful DB service account.** Database credentials define the service's technical capabilities; domain authorization must still evaluate the real subject and resource.

## 5. Why client-side or post-query filtering is error-prone

Anti-pattern:

~~~ts
const allDocuments = await db.document.findMany();
return res.json(allDocuments);
// Browser will filter by currentTenant / owner itself.
~~~

Once the server sends the response, the data has left the trust boundary: clients can modify JavaScript, open DevTools, or send requests outside the UI.

Post-query filtering on the backend also has serious flaws:

~~~ts
// Does not protect count, pagination, or memory/log exposure.
const page = await db.document.findMany({ take: 20 });
const visible = page.filter(d => canRead(actor, d));
return res.json(visible);
~~~

Problems:

1. Taking 20 rows across the whole DB first and then filtering can produce **false empty pages** even when valid documents lie beyond the first 20 rows.
2. `total` from the raw query can leak the count of unreadable rows.
3. Sensitive data may already have entered logs, caches, traces, or untrusted code paths.
4. Sorting and pagination based on an unfiltered set can reveal correlations or scramble ordering.
5. One new endpoint forgetting `filter` causes widespread BOLA.

### When might post-filtering appear?

Some complex ABAC policies cannot be expressed purely in SQL. You can run a **safe coarse prefilter** followed by **per-object PDP evaluation** before returning results, provided:

- You never return or report counts/aggregates from the unauthorized set.
- Pagination is computed over the **authorized set** (or uses an explicit paging contract).
- Sensitive fields do not leak through intermediate steps or other services.
- Field-level evaluation is not skipped after filtering.
- Performance cost is acknowledged, and consistency/caching behavior is defined.

**Push as many accurate authorization conditions down to the data source as possible**; do not claim SQL WHERE clauses alone can solve every policy attribute.

## 6. Threat model: how can queries leak data?

| Vulnerability type | Query or application flaw | Consequence |
| --- | --- | --- |
| **BOLA/IDOR** | `WHERE id=:id` without checking owner/tenant | Reading unauthorized objects |
| **Broken function authorization** | Viewer calls `/admin/export` | Invoking unauthorized queries/operations |
| **Cross-tenant access** | `SELECT *` missing tenant predicate | Exposing other customers' data |
| **Field-level leak** | Serializing raw entity after `WHERE` | Leaking `riskNote`, `salary` |
| **Insecure aggregation** | `COUNT(*)` across all tenants | Disclosing scale or business state |
| **JOIN leakage** | Joining child table without tenant binding | Exposing cross-tenant attachments/owners |
| **Search index mismatch** | Index lacks ACLs or is stale | Snippets/candidates/totals leak data |
| **Bulk operation** | One Permit applied to a list of IDs | Modifying/deleting unauthorized records |
| **RLS bypass** | Connection role has `BYPASSRLS` or ownership | Row policies do not apply |
| **Cache leakage** | Caching by query text without actor/tenant | Serving privileged results to a viewer |
| **Stale role/ACL** | Query relies on old decision cache | Reads after revocation |
| **TOCTOU** | Check first, UPDATE by ID later | Unauthorized commit |
| **Query parameter injection** | Caller picks fields/sorts/tables freely | Touching forbidden columns/tables |
| **Timing/existence oracle** | Error or latency differences | Inferring existence of secret objects |

**Multiple controls reinforce one another:** parameter binding stops SQL injection, scoped predicates/RLS stop row leaks, projections stop field leaks, API authorization stops unauthorized functions, and transactions/versions stop unauthorized writes when facts change.

## 7. A SQL example: wrong vs. right

Suppose a document may be read if:

- The actor holds an active membership in the document's tenant.
- The actor holds role `reader` or `editor` in that tenant.
- The document is owned by the actor **or** has an active explicit read grant.
- The document has classification `normal` and is not soft-deleted.

Unsafe:

~~~sql
SELECT id, title, status
FROM documents
WHERE id = :document_id;
~~~

More complete conditions for a single document:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :authenticated_actor_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.deleted_at IS NULL
  AND d.classification = 'normal'
  AND EXISTS (
    SELECT 1
    FROM tenant_role_assignments AS ra
    WHERE ra.tenant_id = d.tenant_id
      AND ra.user_id = :authenticated_actor_id
      AND ra.status = 'active'
      AND ra.role_id IN ('reader', 'editor')
  )
  AND (
    d.owner_id = :authenticated_actor_id
    OR EXISTS (
      SELECT 1
      FROM document_read_grants AS g
      WHERE g.tenant_id = d.tenant_id
        AND g.document_id = d.id
        AND g.user_id = :authenticated_actor_id
        AND g.status = 'active'
    )
  );
~~~

This is an **illustrative policy**. Do not automatically grant every `editor` role access to `restricted` documents. When systems involve project memberships/ReBAC, cases/step-up auth, or explicit denies, add predicates or use an appropriate policy mechanism before returning a response.

### Why use `EXISTS` instead of JOINing all roles/grants?

If a user has multiple roles or grants, direct JOINs can **multiply rows** and corrupt `COUNT` and pagination. `EXISTS` verifies the existence of a permission without multiplying source rows.

### Where do the parameters come from?

`:authenticated_actor_id` must come from an authentication adapter that verified the token/session; `:verified_tenant_id` is context verified against the actor and resource. `:document_id` is untrusted input **used only to select a candidate**, never as authority for permission. Bind parameters through a standard driver—never concatenate SQL strings.

## 8. A sample multi-tenant data-access schema

~~~sql
CREATE TABLE tenant_memberships (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('draft','pending','approved','archived')),
    classification TEXT NOT NULL
      CHECK (classification IN ('normal','restricted')),
    deleted_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE tenant_role_assignments (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    role_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active','revoked')),
    PRIMARY KEY (tenant_id, user_id, role_id),
    FOREIGN KEY (tenant_id, user_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE document_read_grants (
    tenant_id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active','revoked')),
    expires_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, document_id, user_id),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents(tenant_id, id),
    FOREIGN KEY (tenant_id, user_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE document_attachments (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    storage_key TEXT NOT NULL,
    classification TEXT NOT NULL
      CHECK (classification IN ('normal','restricted')),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents(tenant_id, id)
);

CREATE INDEX idx_docs_tenant_project_status
  ON documents(tenant_id, project_id, status, id);
CREATE INDEX idx_doc_read_grants_actor
  ON document_read_grants(tenant_id, user_id, status, document_id);
~~~

### Composite foreign keys matter

`document_attachments(tenant_id, document_id)` references `documents(tenant_id,id)` so a `T-A` attachment cannot attach to a `T-B` document. Even systems with platform-wide unique IDs should verify tenant/resource consistency, especially across JOINs.

### Limitations of the schema

- FKs do not prove an actor has read/edit permission.
- Tenant keys do not by themselves resolve roles, ACLs, or classifications.
- `tenant_role_assignments` is only data; policy must decide which permissions belong to which roles.
- Grant `expires_at` must be checked in queries if present; an active row past expiry **is no longer a valid grant**.
- Explicit denies, inheritance, or contextual grants require additional tables/data sources and rules.

## 9. Building an authorized row set as the foundation for all operations

A helpful mental model is defining an **authorized relation**: the set of documents an actor is allowed to read under current policy.

~~~sql
WITH authorized_documents AS (
  SELECT d.tenant_id, d.id, d.title, d.status, d.project_id
  FROM documents AS d
  JOIN tenant_memberships AS m
    ON m.tenant_id = d.tenant_id
   AND m.user_id = :authenticated_actor_id
   AND m.status = 'active'
  WHERE d.tenant_id = :verified_tenant_id
    AND d.deleted_at IS NULL
    AND d.classification = 'normal'
    AND EXISTS (
      SELECT 1
      FROM tenant_role_assignments AS ra
      WHERE ra.tenant_id = d.tenant_id
        AND ra.user_id = m.user_id
        AND ra.status = 'active'
        AND ra.role_id IN ('reader','editor')
    )
    AND (
      d.owner_id = :authenticated_actor_id
      OR EXISTS (
        SELECT 1
        FROM document_read_grants AS g
        WHERE g.tenant_id = d.tenant_id
          AND g.document_id = d.id
          AND g.user_id = :authenticated_actor_id
          AND g.status = 'active'
          AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
      )
    )
)
SELECT id, title, status
FROM authorized_documents
ORDER BY id
LIMIT :page_size;
~~~

**Semantic note:** The CTE only shows a simple example, and the database optimizer may inline or transform CTEs depending on version. Security comes from **the predicates actually applied to the dataset**, not from treating a CTE as an absolute "security fence."

### A critical invariant

Every output or aggregation step must operate over the **authorized relation matching the action**:

~~~text
authorized_rows = evaluate_policy(actor, action, tenant, context)

rows       = filter(authorized_rows, user_filters)
count      = COUNT(filter(authorized_rows, user_filters))
facets     = GROUP_BY(filter(authorized_rows, user_filters))
page       = paginate(sort(filter(authorized_rows, user_filters)))
field DTO  = project_allowed_fields(page)
~~~

If the page is accurate yet `count` queries all of `documents`, the invariant is broken.

## 10. Database-level RLS: a strong defense layer

PostgreSQL **Row-Level Security (RLS)** can enforce row policies inside the database without relying on every repository remembering the tenant predicate.

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;
~~~

Example SELECT policy using transaction-scoped context set by a trusted application:

~~~sql
CREATE POLICY document_read_policy
ON documents
FOR SELECT
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = documents.tenant_id
      AND m.user_id = NULLIF(current_setting('app.actor_id', true), '')
      AND m.status = 'active'
  )
  AND (
    owner_id = NULLIF(current_setting('app.actor_id', true), '')
    OR EXISTS (
      SELECT 1
      FROM document_read_grants AS g
      WHERE g.tenant_id = documents.tenant_id
        AND g.document_id = documents.id
        AND g.user_id = NULLIF(current_setting('app.actor_id', true), '')
        AND g.status = 'active'
        AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
    )
  )
  AND classification = 'normal'
  AND deleted_at IS NULL
);
~~~

**Important:** This is a **partial policy illustration**. It does not yet wire in the role/permission catalog, explicit denies, step-up auth, project relations, or per-field masking. You must also guard how users can query grant/membership tables via DB privileges/RLS; the app database role should hold only necessary grants. A syntactically valid predicate does not automatically cover every business policy.

### Why `FORCE ROW LEVEL SECURITY`?

In PostgreSQL, a table owner can bypass RLS unless `FORCE ROW LEVEL SECURITY` is set; roles with `BYPASSRLS` or superuser can still bypass it. Therefore:

- The runtime app should use a **non-superuser, non-BYPASSRLS** role.
- Never use the migration/DB admin connection for user runtime queries.
- Audit privileges/ownership of tables, views, and `SECURITY DEFINER` functions.
- Ensure pooled queries run under the right context without mixing users.

### RLS does not replace field-level authorization

RLS restricts **rows**; a user can still read `risk_note` if the DB/SQL layer grants column access and SELECTs it. Use column grants, views, projections, or server-side policies accordingly.

## 11. RLS context, transactions, and connection pooling

A dangerous bug is setting `tenant_id` or `actor_id` at **session level** on a shared connection and returning it to the pool. The next request may receive a connection holding the previous request's context.

### Bind context strictly to the current transaction

~~~sql
BEGIN;

-- set_config(..., true) sets LOCAL scope for the transaction.
-- Parameters must come from authn + verified tenant context.
SELECT set_config('app.actor_id', :authenticated_actor_id, true);
SELECT set_config('app.tenant_id', :verified_tenant_id, true);

SELECT id, title, status
FROM documents
WHERE status = 'approved'
ORDER BY id
LIMIT :page_size;

COMMIT;
~~~

If the transaction rolls back, the local context ends too. Never assume `SET LOCAL` persists across multiple transactions or pooled connections.

### Bug-prone scenario

~~~text
Request A: actor=Lan, tenant=T-A
  connection #3: SET app.tenant_id='T-A'  (session-scope)
  SELECT ...
  return connection to pool

Request B: actor=Hoa, tenant=T-B
  connection #3 still has app.tenant_id='T-A'
  SELECT ...
  => May query under the wrong tenant if not set/reset safely.
~~~

### RLS context checklist

- Use transaction-scoped context, set **before any protected query** in that transaction.
- Take actor/tenant from **verified server context**, never raw client headers/bodies.
- Never share the same transaction/connection carrying user A's context with user B.
- Check connection pooler modes (session/transaction pooling) and statements sent through the pooler.
- Never expose a raw SQL endpoint letting clients run arbitrary `SET app.actor_id`.
- Default to deny when `current_setting(..., true)` lacks a valid value.
- Test with concurrent multi-tenant workloads, rollbacks, retries, and reconnects.

**Critical trust boundary:** PostgreSQL custom settings like `app.actor_id` **are not cryptographically signed or protected from a DB client free to send SQL under the same DB role**. RLS relying on these settings is trustworthy only when the app/DB boundary prevents users from running arbitrary SQL or spoofing settings; architectures allowing untrusted SQL need a different DB identity/security model. RLS is a solid defense layer, **not a cure for SQL injection allowing arbitrary SQL**.

### What else to review beyond RLS policies

Policies may query other tables (memberships/grants). The DB role executing the policy needs appropriate privileges on referenced tables or intentionally designed helpers. **`SECURITY DEFINER`**, owner-executed views, triggers, and functions can expand privileges unintentionally; manage ownership, `search_path`, object grants, and bypass paths separately. With complex RLS, test under the **real runtime role**, not just superuser.

## 12. RLS for UPDATE/INSERT: `USING` and `WITH CHECK`

RLS does not protect only reads. When modifying or creating rows, check both the **existing row** and the **new row**:

- `USING` determines **which rows are eligible to be operated on** (for SELECT/UPDATE/DELETE).
- `WITH CHECK` determines **whether the new row after INSERT/UPDATE is accepted**.

Example UPDATE policy allowing only the owner to edit a document in the right tenant with `draft` status and `normal` classification:

~~~sql
CREATE POLICY document_update_policy
ON documents
FOR UPDATE
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
  AND owner_id = NULLIF(current_setting('app.actor_id', true), '')
  AND status = 'draft'
  AND classification = 'normal'
  AND deleted_at IS NULL
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
  AND owner_id = NULLIF(current_setting('app.actor_id', true), '')
  AND status = 'draft'
  AND classification = 'normal'
  AND deleted_at IS NULL
);
~~~

This is a **minimum object/status guard**, and does not yet verify `document.updateContent`, role membership, or other policy conditions. In addition, SELECT policies/DB privileges can affect UPDATEs in certain SQL statements; test with the real app role and actual queries.

### Why are both needed?

Without `WITH CHECK`/proper write policies, an UPDATE could alter `tenant_id`, `owner_id`, or `status` into an unauthorized state. With only `WITH CHECK` and no guard on existing rows, a caller might act on out-of-scope rows depending on policy.

**RLS does not restrict which columns may be UPDATED.** A policy letting an owner edit `title` can still leave paths to modify `owner_id` or `status` unless app SQL and column privileges restrict them; use **field allowlists**, UPDATE statements targeting only valid columns, and separate commands for transfers/approvals.

### UPDATE differs from DELETE and INSERT

DELETE checks old rows via `USING`; there is no new row for `WITH CHECK`. For INSERT, `WITH CHECK` guards created rows. **Never treat a broad SELECT policy as an implicit write grant.**

### Avoid overtrusting policy combinations

PostgreSQL has permissive and restrictive policies; multiple permissive policies combine with OR. Adding one overly broad permissive policy can allow rows even when a stricter policy fails to match. Understand policy composition, roles, and commands, and test both allow and deny branches. **Naming a policy "strict" does not prove it overrides other allows.**

## 13. Authorization-aware lists and counts

Endpoint:

~~~http
GET /api/documents?status=approved&limit=20&offset=0
~~~

If it returns:

~~~json
{
  "items": [{"id":"D-A1","title":"Lan's Document"}],
  "total": 148
}
~~~

while Lan is only permitted to view one document, `total=148` can leak unauthorized data.

### Count over the same authorized relation

~~~sql
WITH visible AS (
  SELECT d.id, d.title, d.status
  FROM documents AS d
  JOIN tenant_memberships AS m
    ON m.tenant_id = d.tenant_id
   AND m.user_id = :actor_id
   AND m.status = 'active'
  WHERE d.tenant_id = :tenant_id
    AND d.status = :validated_status
    AND d.deleted_at IS NULL
    AND d.classification = 'normal'
    AND (
      d.owner_id = :actor_id
      OR EXISTS (
        SELECT 1
        FROM document_read_grants AS g
        WHERE g.tenant_id = d.tenant_id
          AND g.document_id = d.id
          AND g.user_id = :actor_id
          AND g.status = 'active'
          AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
      )
    )
    AND EXISTS (
      SELECT 1
      FROM tenant_role_assignments AS ra
      WHERE ra.tenant_id = d.tenant_id
        AND ra.user_id = :actor_id
        AND ra.status = 'active'
        AND ra.role_id IN ('reader','editor')
    )
)
SELECT COUNT(*) AS authorized_total
FROM visible;
~~~

**Never count `documents` across the entire DB first and only filter `items` afterward.** `COUNT`, pagination totals, facet counts, "has more," search suggestion counts, and uniqueness hints all require policy enforcement.

### Two independent queries can observe skewed snapshots

Running COUNT and page SELECT separately while ACLs or documents change can cause `total` and `items` to diverge. Use a transaction with appropriate isolation or an explicit **eventually consistent** contract. A mismatched count is not always a leak, yet you must prove both queries enforce **the exact same authorization logic**.

## 14. Aggregation, GROUP BY, and reporting

Aggregate queries can disclose data even without returning source rows:

~~~sql
-- RISK: user learns how many restricted documents exist in T-B.
SELECT tenant_id, status, COUNT(*)
FROM documents
GROUP BY tenant_id, status;
~~~

If a user may only view documents matching their ownership/ACL and role, compute aggregates over that set:

~~~sql
WITH visible AS (
  SELECT d.tenant_id, d.id, d.status
  FROM documents AS d
  WHERE d.tenant_id = :verified_tenant_id
    AND d.deleted_at IS NULL
    AND d.classification = 'normal'
    AND EXISTS (
      SELECT 1 FROM tenant_memberships AS m
      WHERE m.tenant_id = d.tenant_id
        AND m.user_id = :actor_id
        AND m.status = 'active'
    )
    AND EXISTS (
      SELECT 1 FROM tenant_role_assignments AS ra
      WHERE ra.tenant_id = d.tenant_id
        AND ra.user_id = :actor_id
        AND ra.status = 'active'
        AND ra.role_id IN ('reader','editor')
    )
    AND (
      d.owner_id = :actor_id
      OR EXISTS (
        SELECT 1 FROM document_read_grants AS g
        WHERE g.tenant_id = d.tenant_id
          AND g.document_id = d.id
          AND g.user_id = :actor_id
          AND g.status = 'active'
          AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
      )
    )
)
SELECT status, COUNT(*) AS authorized_count
FROM visible
GROUP BY status
ORDER BY status;
~~~

**Never copy an aggregate query with looser policy** and claim it matches the read query. Both must share the same authorization source/predicate contract, including explicit denies and ABAC where applicable.

### Analytics may have a different policy from single-row reads

An organization may allow an analyst to view **aggregated, sufficiently large, privacy-checked figures** without reading individual source rows. That is a **dedicated aggregation permission**, with rules on small cohorts, purpose, and k-anonymity/noise if needed—not skipping row authorization simply because "it only returns COUNT."

**Never assume `report.aggregate` authorizes querying across all tenants.** Every dataset, dimension, time range, bucket, and calculation needs a policy.

## 15. Facets, autocomplete, and search suggestions

A search API typically returns:

~~~json
{
  "items": [{"id":"D-A1","title":"Plan"}],
  "total": 1,
  "facets": {
    "status": [{"value":"approved","count":1}],
    "owner": [{"value":"Lan","count":1}]
  },
  "suggestions": ["Plan"]
}
~~~

**Every one of these fields is output requiring authorization**:

- `items` contains only rows the actor may read.
- `total` counts only the authorized set.
- `facets` and `suggestions` must not draw from the entire index or private documents.
- `snippet` and highlights must not include masked fields.
- `sort` must not allow using restricted field values to leak ordering implicitly.

### Search indexes and DB authorization do not stay in sync automatically

Elasticsearch/OpenSearch or other search engines may hold stale copies of data and ACLs. If the DB revoked access before the index updated, the search API could return revoked `title`/snippets. Options:

1. Embed verified tenant, object scope, and ACL/version filters in the search query.
2. Recheck candidates against the authoritative PDP/DB before returning.
3. Define consistency/revocation SLAs and invalidation/reindexing strategies.
4. Omit restricted fields from the index when unnecessary.
5. Enforce the same policy on highlights, suggestions, aggregations, and counts.

**Rechecking only page candidates after the search engine already computed global totals/facets can still leak data.** When scoped figures cannot be guaranteed, consider omitting `total`/facets or changing the contract.

## 16. JOINs and permissions on parent–child relationships

A document has multiple attachments:

~~~text
T-A:
  D-A1 -> F-A1, F-A2

T-B:
  D-B9 -> F-B1
~~~

An unsafe query:

~~~sql
SELECT d.id, a.id, a.storage_key
FROM documents AS d
JOIN document_attachments AS a
  ON a.document_id = d.id
WHERE d.id = :requested_document_id;
~~~

If IDs are only unique **within a tenant**, a JOIN omitting tenant can match another tenant's attachment. Even when the document is readable, the user is not automatically permitted to see `storage_key` or `restricted` attachments.

### JOIN on tenant, then check attachment permissions

~~~sql
SELECT d.id AS document_id,
       a.id AS attachment_id
FROM documents AS d
JOIN document_attachments AS a
  ON a.tenant_id = d.tenant_id
 AND a.document_id = d.id
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.deleted_at IS NULL
  AND a.classification = 'normal'
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :actor_id
      AND m.status = 'active'
  )
  AND (
    d.owner_id = :actor_id
    OR EXISTS (
      SELECT 1 FROM document_read_grants AS g
      WHERE g.tenant_id = d.tenant_id
        AND g.document_id = d.id
        AND g.user_id = :actor_id
        AND g.status = 'active'
        AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
    )
  )
  AND EXISTS (
    SELECT 1 FROM tenant_role_assignments AS ra
    WHERE ra.tenant_id = d.tenant_id
      AND ra.user_id = :actor_id
      AND ra.status = 'active'
      AND ra.role_id IN ('reader','editor')
  );
~~~

**Note:** This query only checks parent relations and simple classification; if attachments have their own ACLs, legal holds, sharing, or require an `attachment.read` role, add those conditions. `storage_key` is an internal field and should not necessarily be returned to browsers.

### Nested data must not inherit permissions unconditionally

A GraphQL query `document { owner { email }, attachments { downloadUrl } }` may require permissions on:

- The root document.
- The owner's personal contact info.
- Each attachment/field.
- Issuing signed URLs and performing downloads.

Do not let a Permit on the root query allow every nested resolver to return raw data.

## 17. Sorting and pagination must operate over the authorized set

Wrong:

~~~text
1. SELECT first 20 rows from the DB.
2. Strip out-of-scope rows.
3. Return a page of 3 items and the DB-wide total.
~~~

Logically right:

~~~text
1. Authenticate actor and determine canonical list/search action.
2. Build authorized set per current policy.
3. Apply valid business filters to the authorized set.
4. Sort by an authorized column.
5. Apply LIMIT/OFFSET or keyset cursor.
6. Project to field-level DTO and return allowed metadata.
~~~

### Offset pagination

~~~sql
SELECT id, title, status
FROM authorized_document_view
WHERE status = :validated_status
ORDER BY created_at DESC, id DESC
LIMIT :page_size OFFSET :offset;
~~~

`authorized_document_view` is an **illustrative logical name** for an authorized relation backed by RLS/predicates, not a view automatically present from section 8's schema. To implement it, create the corresponding view, CTE, or repository query.

### Keyset/cursor pagination

~~~sql
-- Illustrates keyset pagination; still requires full authorization on the same row set.
SELECT d.id, d.title, d.created_at
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND (d.created_at, d.id) < (:cursor_created_at, :cursor_id)
  AND d.deleted_at IS NULL
  AND EXISTS (
    SELECT 1 FROM document_read_grants AS g
    WHERE g.tenant_id = d.tenant_id
      AND g.document_id = d.id
      AND g.user_id = :authenticated_actor_id
      AND g.status = 'active'
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size;
~~~

**This keyset example covers only explicit grants**, omitting owner/role/expiry/ABAC. It shows cursor placement, not a full policy; production code must reuse the standard authorized predicate.

### Cursors are not authority

If a cursor encodes `lastId`, `tenantId`, `sortKey`, or filters, **never trust the cursor to grant tenant or resource access**. Cursors should have integrity/binding to actor, tenant, action, policy/filter/version, and an appropriate TTL; even with a signed cursor, the server must still check live permissions.

### Ordering can disclose secrets

If a user cannot read `salary` yet can `ORDER BY salary` and observe employee rank, that is a side channel. Allow sorting/filtering only by **fields permitted by policy**; never treat `ORDER BY` as harmless.

## 18. Query parameters must go through allowlists

Data APIs often let clients specify:

~~~http
GET /documents?sort=createdAt&direction=desc&fields=id,title
~~~

If the backend interpolates raw parameters into column, table, or order clauses:

~~~ts
// UNSAFE: SQL identifiers cannot be protected
// by binding an ORDER BY clause like a value parameter.
const sql = "SELECT * FROM documents ORDER BY " + req.query.sort;
~~~

this introduces both SQL injection risk and unauthorized access/sorting on restricted fields.

### Server-side field and sort key mapping

~~~ts
const ALLOWED_SORT_KEYS = {
  createdAt: "d.created_at",
  title: "d.title"
} as const;

type SortKey = keyof typeof ALLOWED_SORT_KEYS;

function getSortKey(value: unknown): SortKey {
  if (value === "createdAt" || value === "title") return value;
  throw new Error("INVALID_SORT_KEY");
}

function getSortDirection(value: unknown): "ASC" | "DESC" {
  if (value === "asc") return "ASC";
  if (value === "desc") return "DESC";
  throw new Error("INVALID_SORT_DIRECTION");
}

function buildOrderBy(key: SortKey, direction: "ASC" | "DESC"): string {
  // Identifiers and keywords are selected strictly from server constants.
  return ALLOWED_SORT_KEYS[key] + " " + direction + ", d.id ASC";
}
~~~

**This builder covers only ORDER BY**, not full query authorization. With complex field-level policies, also verify **the actor is permitted to sort by that key**; a system-wide allowlist alone is not enough.

### Client inputs can only narrow the scope

Suppose a user is authorized to read `project P-1`, and the client requests `project=P-2`:

~~~text
authorized_scope = project P-1
user_filter = project P-2
query_result = intersection(scope, filter) = empty
~~~

**Never** replace the authorized scope with the client's requested filter. User filters are **additional intersections**, never new permissions.

## 19. Combining authorization conditions accurately

Document read access may originate from **ownership**, an **ACL**, a **project relationship**, or a **delegated grant**. In policies with multiple Allow sources, distinguish:

~~~text
Common mandatory gates:
  authenticated
  active tenant membership
  correct tenant
  no explicit deny
  classification/context allows

One of legitimate object grants:
  direct owner
  valid read ACL
  active project membership allowing read
  valid delegation from authorized principal
~~~

Logically sound predicate:

~~~text
CommonGates AND (Owner OR ACL OR ProjectGrant OR Delegation)
~~~

Unsafe:

~~~text
(CommonGates AND Owner) OR ACL OR ProjectGrant
~~~

because the last two branches could bypass tenant, membership, or explicit deny. This is a **missing-parentheses bug in authorization logic** that easily occurs inside SQL or ORM query builders.

### Explicit deny and deny-by-default

When policy includes explicit denies, evaluate them with defined precedence. Never write a rule:

~~~text
owner == user => Permit, regardless of legalHold or explicitDeny
~~~

unless that is genuinely an authoritative exception. With deny precedence, **never treat a PIP failure ("failed to load denies") as "no deny exists."**

### Never confuse owner with writer for every action

A document's owner may read it, yet not automatically approve, delete, export, or change its tenant. **Each canonical action has its own authorized relation/predicate**; never blindly reuse `document.read` for mutations.

## 20. Field-level query authorization and projection

A query returning an authorized row can still leak unauthorized fields:

~~~sql
-- RISK: returns raw entity and restricted columns.
SELECT * FROM documents
WHERE tenant_id = :tenant_id AND id = :document_id;
~~~

Example policy:

| Field | Viewer | Editor owner | Auditor with case |
| --- | --- | --- | --- |
| `id`, `title`, `status` | Yes if object scope passes | Yes | Per case |
| `owner_id` | Per policy | Per policy | May mask |
| `risk_note` | No | Not by default | Only with case/step-up/obligation |
| `bank_account` | No | Not by default | Not automatically |
| `internal_authz_reason` | No | No | Security team only |

### Field projection after row authorization

~~~ts
type NormalDocumentView = {
  id: string;
  title: string;
  status: "draft" | "pending" | "approved" | "archived";
};

function toNormalDocumentView(document: {
  id: string;
  title: string;
  status: NormalDocumentView["status"];
  riskNote?: string | null;
  bankAccount?: string | null;
}): NormalDocumentView {
  return {
    id: document.id,
    title: document.title,
    status: document.status
  };
}
~~~

This projection is **strictly for an actor already Permitted to read the row and these fields**. Never call `toNormalDocumentView` to skip prior checks. For highly sensitive data, prefer `SELECT id,title,status` directly from the database to reduce exposure in memory and logs.

### Filtering/aggregating on forbidden fields is also access

A user barred from reading `risk_note` must not by default be allowed to:

- Run `WHERE risk_note LIKE '%fraud%'` to guess which documents contain that term.
- Run `ORDER BY risk_note` to infer ordering.
- Run `COUNT(*) WHERE bank_account IS NOT NULL`.
- Run `GROUP BY internal_authz_reason`.

Policies must cover **query predicates and sort/group fields** wherever they can disclose data, not just SELECT columns.

## 21. ORM query builders: avoid "scoped" in one place, unscoped in another

In an ORM, two similar calls:

~~~ts
await db.document.findMany({ where: { tenantId } });
await db.document.findUnique({ where: { id } });
~~~

can enforce different rules on the same model. A developer using `findUnique` in a new detail endpoint may omit tenant/owner guards that were placed in `findMany`.

### Repository APIs with explicit authority

Instead of exporting a repository with dozens of raw methods:

~~~ts
const document = await db.document.findUnique({
  where: { id: request.params.id }
});
~~~

encapsulate:

~~~ts
const document = await authorizedDocumentRepository.readOne({
  principal: trustedPrincipal,
  action: "document.read",
  verifiedTenantId: trustedTenantId,
  documentId: request.params.id
});
~~~

**Never rely on the name `authorizedDocumentRepository` for security**: the method must prove it calls PEP/PDP/PIP, constructs query scope from trusted sources, and returns the right field projection. Across multiple repositories, maintain test/policy coverage across every query path.

### ORM filters must not leak into OR branches

Unsafe:

~~~ts
// Wrong: OR allows the owner branch without checking tenant.
const where = {
  OR: [
    { tenantId: verifiedTenantId, readGrantUserId: actor.id },
    { ownerId: actor.id }
  ]
};
~~~

A safer condition takes the form:

~~~ts
const where = {
  tenantId: verifiedTenantId,
  deletedAt: null,
  classification: "normal",
  OR: [
    { ownerId: actor.id },
    { readGrants: { some: {
      userId: actor.id,
      status: "active"
    } } }
  ]
};
~~~

This is **Prisma-like pseudocode**; syntax and schema must match the actual ORM. Beyond tenant/object scope, also check membership, role, expiry, explicit deny, and context per policy. Crucially, **common gates sit outside the OR**.

## 22. TypeScript: modeling trusted data authorization

The next example uses an **illustrative policy** for listing `normal` documents in a tenant: the user holds `reader` or `editor` role and has access via ownership or explicit ACL, with no explicit deny. "Verified" values must come from authentication/PIP, never from the client.

~~~ts
type Role = "reader" | "editor" | "auditor";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerId: string;
  projectId: string;
  title: string;
  status: "draft" | "pending" | "approved" | "archived";
  classification: "normal" | "restricted";
  deletedAt: string | null;
  version: number;
  readGrantUserIds: readonly string[];
  riskNote?: string | null;
};

type VerifiedContext = {
  tenantId: string;
  explicitDeny: boolean | null;
  stepUpVerified: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

type DocumentAction =
  | "document.read"
  | "document.list"
  | "document.updateContent"
  | "document.export";

const READER_ROLES: ReadonlySet<Role> =
  new Set<Role>(["reader", "editor"]);
~~~

### Object-level policy

~~~ts
function decideDocumentRead(input: {
  actor: Actor;
  membership: Membership | null;
  document: DocumentRecord;
  context: VerifiedContext;
}): Decision {
  const { actor, membership, document, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated || !actor.id) {
    return deny("UNAUTHENTICATED");
  }
  if (!membership ||
      membership.userId !== actor.id ||
      membership.tenantId !== document.tenantId ||
      membership.status !== "active" ||
      context.tenantId !== document.tenantId) {
    return deny("TENANT_MEMBERSHIP_MISMATCH");
  }
  if (!membership.roles.some(role => READER_ROLES.has(role))) {
    return deny("READ_PERMISSION_MISSING");
  }
  if (context.explicitDeny !== false) {
    return deny("EXPLICIT_DENY_OR_UNKNOWN");
  }
  if (document.deletedAt !== null) {
    return deny("SOFT_DELETED");
  }
  if (document.classification !== "normal") {
    return deny("CLASSIFICATION_NOT_ALLOWED");
  }
  if (document.ownerId !== actor.id &&
      !document.readGrantUserIds.includes(actor.id)) {
    return deny("OBJECT_RELATION_MISSING");
  }
  return { effect: "Permit", ruleId: "read-normal-doc.v1" };
}
~~~

**This evaluates a single object**, and is not optimal for filtering millions of rows in memory. Lists/searches need an **authorized query plan** with equivalent semantics; complex ABAC cases must be handled by an appropriate policy/engine rather than crafting an "approximate" SQL filter and calling it safe.

### Check function permission before querying

A user with `document.read` does not automatically gain `document.export` or `document.auditTrail.read`. In the example, `reader`/`editor` applies to `document.read`; export needs its own policy, potentially including dataset-level permissions and field obligations.

## 23. TypeScript: building a deny-by-default authorized query plan

Assume the reviewed repository accepts a server-constructed `AuthorizedQueryPlan`. This plan is not a JSON object clients may send to assert access.

~~~ts
type AuthorizedReadPlan = {
  readonly action: "document.read";
  readonly actorId: string;
  readonly tenantId: string;
  readonly classification: "normal";
  readonly requiredRoleSet: readonly Role[];
  readonly relation: "owner-or-active-read-grant";
  readonly policyRuleId: string;
};

type PlanResult =
  | { effect: "Permit"; plan: AuthorizedReadPlan }
  | { effect: "Deny"; reasonCode: string };

function buildAuthorizedReadPlan(input: {
  actor: Actor;
  membership: Membership | null;
  context: VerifiedContext;
}): PlanResult {
  const { actor, membership, context } = input;
  if (!actor.authenticated || !actor.id) {
    return { effect: "Deny", reasonCode: "UNAUTHENTICATED" };
  }
  if (!membership ||
      membership.userId !== actor.id ||
      membership.tenantId !== context.tenantId ||
      membership.status !== "active") {
    return {
      effect: "Deny",
      reasonCode: "TENANT_MEMBERSHIP_INVALID"
    };
  }
  if (!membership.roles.some(role => READER_ROLES.has(role))) {
    return { effect: "Deny", reasonCode: "READ_ROLE_MISSING" };
  }
  if (context.explicitDeny !== false) {
    return { effect: "Deny", reasonCode: "DENY_OR_UNKNOWN" };
  }
  return {
    effect: "Permit",
    plan: {
      action: "document.read",
      actorId: actor.id,
      tenantId: context.tenantId,
      classification: "normal",
      requiredRoleSet: ["reader", "editor"],
      relation: "owner-or-active-read-grant",
      policyRuleId: "read-normal-doc.v1"
    }
  };
}
~~~

**This is an internal "query scope plan" consumed by the repository**, not an authorization token. It expresses conditions that must translate uniformly into SQL/ORM:

~~~text
tenant = verified tenant
active role reader/editor from authoritative store
no explicit deny
classification = normal
deleted_at IS NULL
owner == actor OR active non-expired grant
~~~

If explicit denies depend on individual objects rather than just overall context, the plan must include an **object-level deny predicate**. **Never conclude denies were checked for all rows merely because tenant-level `context.explicitDeny=false`.**

### Ensure clients cannot tamper with the plan

Construct plans strictly on the server after authentication/PIP—never parse raw request bodies into `AuthorizedReadPlan` and pass them straight to the repository. TypeScript static types are **not a runtime security boundary**.

## 24. Repository: one predicate source for list and count

To prevent list and count from drifting onto two different policies, generate one SQL WHERE fragment **from the verified server plan** and reuse it in the same repository:

~~~ts
type DocumentFilters = {
  status?: "draft" | "pending" | "approved" | "archived";
  limit: number;
};

// Pseudocode: db.query supports standard parameter binding.
async function queryAuthorizedDocuments(
  db: TrustedDb,
  plan: AuthorizedReadPlan,
  filters: DocumentFilters
) {
  if (plan.action !== "document.read" ||
      plan.relation !== "owner-or-active-read-grant" ||
      plan.classification !== "normal" ||
      plan.requiredRoleSet.join(",") !== "reader,editor") {
    throw new Error("UNSUPPORTED_AUTHORIZED_PLAN");
  }
  if (!Number.isSafeInteger(filters.limit) ||
      filters.limit < 1 || filters.limit > 100) {
    throw new Error("INVALID_LIMIT");
  }
  const params = {
    tenantId: plan.tenantId,
    actorId: plan.actorId,
    status: filters.status ?? null,
    limit: filters.limit
  };
  // Both count and page share the same authorized_rows CTE.
  const result = await db.query(
    "WITH authorized_rows AS (" +
    " SELECT d.id, d.title, d.status, d.created_at" +
    " FROM documents d" +
    " WHERE d.tenant_id = :tenantId" +
    " AND d.deleted_at IS NULL" +
    " AND d.classification = 'normal'" +
    " AND EXISTS (SELECT 1 FROM tenant_memberships m" +
    "   WHERE m.tenant_id=d.tenant_id AND m.user_id=:actorId" +
    "     AND m.status='active')" +
    " AND EXISTS (SELECT 1 FROM tenant_role_assignments ra" +
    "   WHERE ra.tenant_id=d.tenant_id AND ra.user_id=:actorId" +
    "     AND ra.status='active'" +
    "     AND ra.role_id IN ('reader','editor'))" +
    " AND (d.owner_id=:actorId OR EXISTS (" +
    "   SELECT 1 FROM document_read_grants g" +
    "   WHERE g.tenant_id=d.tenant_id AND g.document_id=d.id" +
    "     AND g.user_id=:actorId AND g.status='active'" +
    "     AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)))" +
    "), filtered AS (" +
    " SELECT * FROM authorized_rows" +
    " WHERE (:status IS NULL OR status=:status)" +
    ")" +
    " SELECT id, title, status, COUNT(*) OVER() AS authorized_total" +
    " FROM filtered ORDER BY created_at DESC, id DESC" +
    " LIMIT :limit",
    params
  );
  return result;
}
~~~

**Architecture-only pseudocode:** `TrustedDb` is a hypothetical abstraction, and named parameter syntax must be supported by the actual driver/adapter. `COUNT(*) OVER()` returns the authorized/filtered total **only when the page has rows**; an empty page yields no total this way. Systems need a separate count query using **the same authorized predicate** or an appropriate response contract for empty pages.

**Important limitation:** This query does not enforce per-object explicit denies if business rules support document-level denies; the adapter/repository must include them in the CTE from a shared policy source. Never ship a query plan unless its predicates demonstrably reflect the full active policy.

### Data minimization in queries

`SELECT id,title,status` instead of `SELECT *`; keep `risk_note` and internal ACL data out of responses. If a DB query uses columns solely for policy evaluation, never serialize them into the DTO.

### An easy-to-miss bug

If other code calls `db.query("SELECT * FROM documents")` directly, the entire repository contract is bypassed. Restrict DB privileges, apply RLS where appropriate, test route/service coverage, review raw queries, and avoid exposing a broad DB client to uncontrolled modules.

## 25. Write query authorization: conditions at the commit point

Accurate reads are not enough: updating or deleting a row requires both **function permission** and **object/tenant/field permission** for that action.

Suppose `document.updateContent` only lets an active tenant editor update the **title** of a document they own while `status` is still `draft`.

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = d.version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.deleted_at IS NULL
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
  )
  AND EXISTS (
    SELECT 1
    FROM tenant_role_assignments AS ra
    WHERE ra.tenant_id = d.tenant_id
      AND ra.user_id = :authenticated_actor_id
      AND ra.status = 'active'
      AND ra.role_id = 'editor'
  )
RETURNING d.tenant_id, d.id, d.version;
~~~

### What is protected

- **Tenant:** never UPDATEs rows outside the verified tenant.
- **Object ownership:** cannot edit someone else's document.
- **Function permission:** `editor` role gates `document.updateContent` per sample policy.
- **Resource status:** cannot edit approved or archived documents.
- **Concurrency:** optimistic version prevents writes based on stale state.
- **Field-level write:** statement modifies only `title` and `version`.

**Execute SQL only after the API authenticated the actor, determined the right action, and evaluated obligations/PDP checks that cannot live in SQL**, such as external explicit denies, step-up auth, or delegated permissions. This is not a query any arbitrary SQL caller should invoke.

### When UPDATE returns 0 rows

Never return `200 OK` with a fake "updated" body. The cause could be a missing resource, deletion, wrong tenant, insufficient permission, or a version conflict. Return `403`/`404`/`409` per privacy/contract rules, **without running extra queries that disclose out-of-scope objects**.

### DELETE and soft delete are separate actions

`DELETE /documents/:id` or `POST /documents/:id/archive` must not reuse the same conditions merely because an editor has `updateContent`. Require `document.delete`/`document.archive`, legal hold, retention, owner, SoD, and dedicated audits; row updates/deletes must carry appropriate predicates.

## 26. INSERT and ownership-transfer UPDATEs

For INSERT:

~~~sql
INSERT INTO documents (
  tenant_id, id, owner_id, project_id,
  title, status, classification
)
SELECT
  :verified_tenant_id,
  :new_document_id,
  :authenticated_actor_id,
  :verified_project_id,
  :validated_title,
  'draft',
  'normal'
WHERE EXISTS (
  SELECT 1 FROM tenant_memberships m
  WHERE m.tenant_id = :verified_tenant_id
    AND m.user_id = :authenticated_actor_id
    AND m.status = 'active'
)
AND EXISTS (
  SELECT 1 FROM tenant_role_assignments ra
  WHERE ra.tenant_id = :verified_tenant_id
    AND ra.user_id = :authenticated_actor_id
    AND ra.status = 'active'
    AND ra.role_id = 'editor'
)
RETURNING tenant_id, id;
~~~

**This query is illustrative only:** `project_id` must be verified as belonging to the tenant and the actor must hold create permission in that project; unmodeled permissions require PEP/PDP checks or additional SQL predicates. Clients must never supply `req.body.ownerId` or `req.body.tenantId` to write directly.

### Ownership transfer is not content editing

Unsafe:

~~~ts
await db.document.update({
  where: { id: params.id },
  data: request.body // may contain ownerId, tenantId, status
});
~~~

Good design separates:

~~~text
document.updateContent        -> only valid title/description
document.transferOwnership    -> old owner, new owner, tenant, approval
document.changeClassification -> classification/security review
document.approve              -> workflow/SoD/status transition
document.moveAcrossTenant     -> very strict cross-tenant policy
~~~

**Field validation does not replace action authorization**, and action authorization does not replace field allowlists. Tenant moves must validate both source and target permissions, FKs, resource hierarchy, and auditing—never an arbitrary UPDATE of `tenant_id`.

## 27. TOCTOU: checking first and querying later creates skew

~~~text
T1: Lan owns D-A1 and is an active editor, status=draft.
T2: API/PDP returns Permit for document.updateContent.
T3: Admin changes owner to Minh or revokes editor role.
T4: Repository runs UPDATE documents SET title=? WHERE id='D-A1'.
~~~

If T4 filters solely by ID, the API can commit outside permissions. This is **time-of-check/time-of-use**.

### Defenses

| Approach | Purpose | Caveat |
| --- | --- | --- |
| **Conditional UPDATE/DELETE** | Recheck tenant/owner/status/version at write time | External policies still need handling |
| **Optimistic concurrency** | Prevent overwriting stale state/version | Version does not replace RBAC |
| **Transactions/row locks** | Hold snapshot / serialize related facts | Does not automatically synchronize external IAM DBs |
| **Permission/version stamps** | Verify role/grant/policy was not revoked | Requires a trusted version source |
| **Idempotency keys** | Retries do not duplicate side effects | Does not grant permissions |
| **Transactional outbox** | Publish events only for committed transactions | Consumers still check provenance/authorization |
| **Reauthorization at use** | Check live authority before sensitive actions | Adds latency and requires clear consistency |

**No single SQL statement guarantees atomic authorization with every external IAM system.** Define a consistency model, maximum acceptable revocation lag, and decision lock point, especially for sensitive data.

### Reads also face TOCTOU

If a query loads a list into memory at T1 and user permissions are revoked at T2 before sending the response, a **live-authority** model may require revalidation or snapshot semantics. For long batch exports, checking only at start rather than at finish/download can leak post-revocation data.

## 28. Bulk queries/mutations and multiple resources

A batch request:

~~~json
{
  "documentIds": ["D-A1", "D-A2", "D-B9"],
  "operation": "archive"
}
~~~

If `D-A1` is Permitted, that does not allow `D-A2` and `D-B9` to be archived. **Each item must be evaluated for action/resource/tenant/context**—never apply one Permit to an entire unverified list.

### Two common contracts

| Model | Behavior | What to protect |
| --- | --- | --- |
| **All-or-nothing** | Commit only when every ID is authorized and conditions still hold | Locks/versions/transactions; disclose no unauthorized IDs |
| **Partial success** | Process only Permitted items and return safe per-item statuses | Do not disclose owner/tenant/existence of Denied items |

### SQL illustrating tenant and owner bounds

~~~sql
UPDATE documents AS d
SET status = 'archived',
    version = d.version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = ANY(:document_ids)
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'approved'
  AND d.deleted_at IS NULL
  AND EXISTS (
    SELECT 1 FROM tenant_memberships m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
  )
RETURNING d.id;
~~~

**Warning:** This SQL does not yet verify `document.archive`, roles, explicit denies/retention, or archive-specific rules, so it **only illustrates predicate placement**; complete it and enforce all-or-nothing or partial semantics. `ANY(:document_ids)` is driver array-parameter syntax, never raw ID string concatenation.

### All-or-nothing is more than matching row counts

If fewer rows are UPDATED than requested, an atomic system must **roll back** and trigger zero side effects. However, duplicate IDs, non-existent IDs, and explicit Denies affect counts; normalize IDs, cap batch size, and ensure error contracts do not create existence oracles.

### Bulk reads/exports

`SELECT ... WHERE id IN (...)` must also filter by tenant/ACL and return data/metadata only for permitted IDs. For exports, consider **failing the entire job** if any ID is invalid to avoid delivering silently truncated files, or choose a transparent partial contract.

## 29. Query authorization across REST, GraphQL, and service boundaries

| Entry point | Common flaw | Protection |
| --- | --- | --- |
| REST list | `GET /documents` authenticates only, omits row filter | Authorized repository query |
| REST item | `GET /documents/:id` checks only `id` | Object + tenant predicates |
| GraphQL root | `documents` returns all records, client picks fields | Domain query scope |
| GraphQL nested | `owner.email`/`attachments` skip separate checks | Field/child authorization |
| gRPC list | Internal service bypasses Gateway | Service + effective actor/domain PEP |
| WebSocket/SSE | Initial subscription valid, stream serves stale access | Revalidation / delivery-time policy |
| Background export | Worker uses broad DB credential | Trusted job scope / revalidation |
| Search/index | Stale ACL index, global facets | Search filters + recheck / output limits |
| BI/report engine | Allows arbitrary raw SQL or full tables | Dataset-level policy / query sandbox |

### GraphQL DataLoader/caching

A DataLoader keyed solely by `documentId` can return an object loaded for an auditor to a viewer in the same or another request if the loader/global cache is shared improperly. **Bind caches to principal/context/permissions or cache only pre-exposure data, always enforcing field policies before returning**. A Permit on `document.read` does not grant access to `riskNote` or nested file URLs.

### Service-to-service queries

When Report Service calls Document Service, distinguish:

- **Workload identity:** which service may call the Document API?
- **Effective actor:** which user's permissions, or an independent service principal?
- **Canonical action:** `document.readForExport` differs from `document.read`.
- **Scope:** exact tenant, resources, fields, TTL, and purpose.

A service token with technical scope to read a topic/DB does not grant permission to export all documents. The callee must verify action and data at **the resource-owning service**, or validate a tightly scoped delegated capability with clear provenance.

## 30. Query caching: right for A can be wrong for B

A dangerous cache:

~~~text
key = "documents:list:status=approved"
value = auditor's rows in T-A containing restricted fields

viewer Lan sends the same query -> receives auditor's cached response.
~~~

**Query caching is not a bypass around authorization.** A cache hit must match **the exact principal, tenant, action, field visibility, policy version, and context** or hold data that the server rechecks before returning.

### Four easily confused cache types

| Cache | What it stores | Risk |
| --- | --- | --- |
| **Response cache** | JSON/list/count/aggregate | Leaks rows/fields/metadata across users/tenants |
| **Decision cache** | Permit/Deny for actor/action/resource | Stale Permits after revocation/ownership transfer |
| **PIP cache** | Memberships, roles, ACLs, classifications | Predicates built from stale facts |
| **Search index cache** | Indexed documents/facets/suggestions | Out-of-scope counts/snippets |

### Safe options

- Key caches by **verified tenant + identity/visibility group + action + filters/fields + policy/resource version**.
- For highly sensitive data, avoid shared caches or store **unauthorized raw data** only in a trusted server cache and recheck before responding.
- Enforce TTLs, invalidation events, membership/ACL versioning, and stale-read defenses.
- Set appropriate `Cache-Control`/private/no-store headers on responses containing personal data.
- Never rely on `Vary: Authorization` alone across all CDN/proxy layers; test real cache behavior.

### Query results and counts must share cache scope

If items were filtered for a viewer while `total` comes from an admin's cache, a leak still occurs. When roles or classifications change, cached `total`, cursors, and facets can become stale or out of scope.

## 31. Fail-closed behavior in the query layer

A common bug:

~~~ts
// UNSAFE
let allowedDocumentIds: string[] | undefined;
try {
  allowedDocumentIds = await policyService.getAllowedIds(actor.id);
} catch {
  logger.warn("PDP unavailable");
}
return db.document.findMany({
  where: allowedDocumentIds
    ? { id: { in: allowedDocumentIds } }
    : {} // BUG: missing scope => queries everything.
});
~~~

**When scope cannot be retrieved, never fall back to a query without authorization WHERE clauses.** A proper approach:

~~~ts
const scopeResult = await policyService
  .getAllowedIds(actor.id)
  .catch(() => ({ effect: "Indeterminate" as const }));

if (!("effect" in scopeResult) ||
    scopeResult.effect !== "Permit") {
  throw new AuthorizationUnavailableOrDeniedError();
}

// If ID list is empty: return [] with total=0; never drop WHERE.
return await queryOnlyAllowedIds(scopeResult.ids);
~~~

**Pseudocode:** `getAllowedIds` should return a consistently shaped discriminated union, not any arbitrary object with an `effect` field. Production code must validate the PDP response schema, binding to actor/action/tenant, and expiration. Never read `ids` from missing or untrusted responses.

### An empty set differs from an unknown set

~~~text
PDP Permit with allowedIds = [] -> authorized over the empty set.
PDP Deny                         -> no Permit to run the action.
PDP Indeterminate/timeout        -> unknown permissions, fail closed.
PDP returns null/unexpected shape -> fail closed.
~~~

**Never treat an empty scope list as "unrestricted."**

### HTTP errors must not leak resources

| Case | Suggested HTTP | Mandatory rule |
| --- | --- | --- |
| Unauthenticated | `401` | Do not query unauthorized data |
| Missing function permission | `403` | Do not execute queries with side effects |
| Cross-tenant / hidden resource | `404` or `403` | Do not confirm existence if privacy requires |
| Malformed query filter | `400/422` | Never skip authorization as a fallback |
| Version conflict | `409` or `412` | Never commit stale writes |
| PIP/PDP/DB unavailable | `503` or suitable code | **Never fail open** |

Status codes are not the sole boundary: **returning HTTP 403 after data was already sent or written is still a failure**.

## 32. Performance and indexing for authorized queries

Authorization predicates make queries more complex. A slow design tempts developers to drop WHERE predicates or share global cached responses, raising security risk.

### Safe optimization principles

- Index `(tenant_id, id)`, `(tenant_id, owner_id)`, and `(tenant_id, project_id, status)`.
- Index grants on `(tenant_id, user_id, status, document_id)`; consider expiry/partitioning/indexing carefully.
- Use `EXISTS` for grant checks to avoid multiplicative JOINs when only existence is needed.
- Cap page sizes, batch sizes, query timeouts, and expensive sorts/searches.
- Never send `SELECT *` when only a few columns are needed.
- Use **version- and freshness-managed** authorized relations/materialized ACLs rather than dropping policy when caching.
- Review query plans across diverse tenant sizes and roles; verify RLS policies do not accidentally cause unworkable full scans.
- When precomputing entitlements, build revocation/update mechanisms and test their semantics.

### Correct permissions matter more than speed at any cost

A DB-wide query that runs faster while leaking data is not an optimization. Optimize via indexes, partitioning, query rewriting, projections, search prefilters, strict policy caching, or data modeling—**never by removing mandatory conditions**.

### Indexes and timing are not "free"

Even when unauthorized rows are withheld, differences in latency, search counts, or unique constraint errors can create existence oracles. For highly sensitive data, evaluate inference channels and normalize responses/behavior where needed. Never promise constant-time across an entire DB; focus on the threat model and metadata-leak tests.

## 33. Auditing query authorization

An authorization/query check event can log:

~~~json
{
  "event": "authorization.query_decision",
  "requestId": "req-701",
  "actorId": "user-lan",
  "callingServiceId": "document-api",
  "action": "document.list",
  "tenantId": "T-A",
  "resourceType": "document",
  "policyId": "read-normal-doc.v1",
  "policyVersion": "v6",
  "queryScope": {
    "classification": "normal",
    "relation": "owner-or-active-read-grant"
  },
  "effect": "Permit",
  "executionOutcome": "Succeeded",
  "returnedRowCount": 2,
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

### What should be audited?

- Verified principal, tenant, client/service, and **canonical action**.
- Policy/authorized-scope version or rule ID, not merely "query succeeded."
- Row/field/aggregate type and returned row count (if log policy permits).
- **Decision** separate from **execution outcome**: Permit followed by query timeout, zero rows, or rollback is not a successful read/write.
- Cross-tenant/owner access attempts, denied fields, and abnormal export/query fanouts.
- Cache hit/freshness metadata if needed to investigate stale permissions.
- Database role/RLS context and correlation IDs to trace call graphs.

### Never log sensitive data

Avoid logging:

- Full SQL bind values containing emails, account numbers, access tokens, or private data.
- Raw DB results, restricted fields, or full query bodies containing secrets.
- Refresh tokens, session cookies, or passwords.
- Full search query text when users search highly sensitive data, unless permitted by policy.

Audit trails require access controls, retention policies, tamper resistance, and multi-tenant isolation.

### Metrics to monitor

- Routes/queries missing verified tenant context or policy metadata.
- RLS failures, missing context, DB role bypasses, and cross-tenant connection leaks.
- Counts, facets, or search suggestions not sharing the authorized scope.
- Cache entries served stale after revocation.
- `UPDATE`/`DELETE` affecting 0 rows while API returned 2xx — target **0**.
- Raw `SELECT *` or unscoped queries flagged in code review or instrumentation.
- PIP/PDP failures and requests handled fail-closed.
- **Unauthorized rows, fields, or aggregates escaping via responses, exports, or caches must be 0 under policy.**

## 34. TypeScript unit tests: policy, plan, and projection

These tests use `node:test`. Assume types and `decideDocumentRead`, `buildAuthorizedReadPlan`, and `toNormalDocumentView` are exported from the policy module in sections 20–23. These are **unit tests for decision logic** with mocked PIP facts; they do not prove real drivers, RLS, or SQL execution.

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const lan: Actor = { id: "lan", authenticated: true };
const member: Membership = {
  userId: "lan",
  tenantId: "T-A",
  status: "active",
  roles: ["reader"]
};
const document: DocumentRecord = {
  id: "D-A1",
  tenantId: "T-A",
  ownerId: "lan",
  projectId: "P-1",
  title: "Plan",
  status: "draft",
  classification: "normal",
  deletedAt: null,
  version: 1,
  readGrantUserIds: [],
  riskNote: "Restricted internal review"
};
const context: VerifiedContext = {
  tenantId: "T-A",
  explicitDeny: false,
  stepUpVerified: false
};

function read(overrides: {
  actor?: Actor;
  membership?: Membership | null;
  document?: DocumentRecord;
  context?: VerifiedContext;
} = {}): Decision {
  return decideDocumentRead({
    actor: overrides.actor ?? lan,
    membership: overrides.membership === undefined
      ? member : overrides.membership,
    document: overrides.document ?? document,
    context: overrides.context ?? context
  });
}

function plan(overrides: {
  actor?: Actor;
  membership?: Membership | null;
  context?: VerifiedContext;
} = {}): PlanResult {
  return buildAuthorizedReadPlan({
    actor: overrides.actor ?? lan,
    membership: overrides.membership === undefined
      ? member : overrides.membership,
    context: overrides.context ?? context
  });
}

test("active owner + reader in same tenant can read normal document", () => {
  assert.equal(read().effect, "Permit");
});

test("unauthenticated request must Deny", () => {
  assert.equal(read({
    actor: { ...lan, authenticated: false }
  }).effect, "Deny");
  assert.equal(plan({
    actor: { ...lan, authenticated: false }
  }).effect, "Deny");
});

test("member of another tenant cannot use role in T-A", () => {
  assert.equal(read({
    membership: { ...member, tenantId: "T-B" }
  }).effect, "Deny");
  assert.equal(read({
    document: { ...document, tenantId: "T-B" }
  }).effect, "Deny");
  assert.equal(plan({
    context: { ...context, tenantId: "T-B" }
  }).effect, "Deny");
});

test("tenant viewer who is neither owner nor on ACL is Denied", () => {
  assert.equal(read({
    document: { ...document, ownerId: "minh" }
  }).effect, "Deny");
});

test("read grant from PIP for right document and actor Permits", () => {
  assert.equal(read({
    document: {
      ...document, ownerId: "minh",
      readGrantUserIds: ["lan"]
    }
  }).effect, "Permit");
});

test("suspended membership or auditor role lacks read policy", () => {
  assert.equal(read({
    membership: { ...member, status: "suspended" }
  }).effect, "Deny");
  assert.equal(plan({
    membership: { ...member, status: "suspended" }
  }).effect, "Deny");
  assert.equal(read({
    membership: { ...member, roles: ["auditor"] }
  }).effect, "Deny");
});

test("mismatched actor membership or null membership => Deny", () => {
  assert.equal(read({
    membership: { ...member, userId: "attacker" }
  }).effect, "Deny");
  assert.equal(plan({ membership: null }).effect, "Deny");
});

test("restricted or deleted document is blocked", () => {
  assert.equal(read({
    document: { ...document, classification: "restricted" }
  }).effect, "Deny");
  assert.equal(read({
    document: {
      ...document, deletedAt: "2026-11-28T10:00:00Z"
    }
  }).effect, "Deny");
});

test("explicit deny and unknown deny state both block", () => {
  assert.equal(read({
    context: { ...context, explicitDeny: true }
  }).effect, "Deny");
  assert.equal(read({
    context: { ...context, explicitDeny: null }
  }).effect, "Deny");
  assert.equal(plan({
    context: { ...context, explicitDeny: null }
  }).effect, "Deny");
});

test("Permitted plan retains accurate actor, tenant, classification", () => {
  const result = plan();
  assert.equal(result.effect, "Permit");
  if (result.effect !== "Permit") return;
  assert.equal(result.plan.actorId, "lan");
  assert.equal(result.plan.tenantId, "T-A");
  assert.equal(result.plan.classification, "normal");
  assert.equal(result.plan.relation, "owner-or-active-read-grant");
});

test("projection omits riskNote even if entity carries it", () => {
  const view = toNormalDocumentView(document);
  assert.deepEqual(view, {
    id: "D-A1", title: "Plan", status: "draft"
  });
  assert.equal(JSON.stringify(view).includes("Restricted"), false);
  assert.equal(JSON.stringify(view).includes("riskNote"), false);
});
~~~

### One thing to test at the repository, not in unit policy tests

`buildAuthorizedReadPlan` may Permit while the SQL implementation forgets `deleted_at IS NULL` or grant expiry. Verify **semantic equivalence** between the reference PDP and SQL predicates rather than testing only the plan builder against fixtures.

## 35. Integration tests: do not test only policy functions

Unit tests do not prove the real API uses the right connection/role, sets RLS context, enforces query authorization, or avoids returning global aggregates.

### Multi-tenant test dataset

~~~text
Tenant T-A:
  Lan: reader, active member
  Minh: editor, active member
  Hà: auditor, no default document.read

Tenant T-B:
  Hoa: editor, active member

Documents:
  D-A1 — T-A, owner Lan, normal, draft
  D-A2 — T-A, owner Minh, normal, approved
  D-A3 — T-A, owner Lan, restricted, draft
  D-A4 — T-A, owner Lan, normal, soft-deleted
  D-B1 — T-B, owner Hoa, normal, approved

Grants:
  Lan has active, unexpired read grant on D-A2
  Lan has no grant on D-B1
  Minh has no grant on D-A1 (unless granted)
~~~

### Query test matrix

| Call | Expected | Also verify |
| --- | --- | --- |
| Lan `GET /documents` in tenant T-A | Only D-A1, D-A2 per policy | No D-A3/D-A4/D-B1 |
| Lan `GET /documents/D-B1` | Deny/404 | Do not leak owner/tenant |
| Lan `GET /documents/D-A3` | Deny per classification | Do not leak `riskNote` |
| Lan filters `status=approved` | Only D-A2 | Count/facets also reflect only D-A2 |
| Lan filters out-of-scope `project=P-9` | Empty; does not widen scope | T-B remains hidden |
| Lan `GET /documents?sort=riskNote` | Reject | No sort side channel |
| Lan `fields=id,title,riskNote` | Reject or mask per contract | Never serialize raw entity |
| Minh has no ACL on D-A1 | Does not see D-A1 | Same tenant is insufficient |
| Hoa in T-B requests T-A | Deny/empty | Membership is not cross-tenant |
| Lan `count` of approved total | Counts authorized only | Never uses global count |
| Lan `facets` by owner | Aggregates authorized only | Do not leak other owners |
| Query with cursor issued for Hoa | Deny/reject | Bind actor/tenant/filter |
| Query with `limit=1000000` | Validation error or clamped per contract | Never drops scope |
| Query with wrong-audience token | Rejected at authentication | No unauthorized DB reads |
| Query during PIP timeout | Fails closed | Never falls back to SELECT all |
| Query with suspended membership | Empty/Deny | Never uses stale role |
| Query with expired grant | Does not see D-A2 | `expires_at` enforced |
| Query with explicit deny on one object | Does not see that object | SQL and PDP semantic equivalence |
| Query after tenant switch | Does not reuse T-A context | Pool/RLS isolation |
| GraphQL nested `riskNote` | Deny/mask | Root read is insufficient |
| Bulk GET with T-A + T-B IDs | Omits unauthorized objects | Never one Permit for all |
| PATCH D-A1 as Lan (reader only) | Deny | DB unchanged |
| PATCH D-A1 as editor owner, draft | Can Permit | Only `title`/`version` change |
| PATCH body with `ownerId/status` | Reject | No mass assignment |
| PATCH when owner changes between check/commit | Does not commit outside policy | TOCTOU |
| Export using broad DB service account | Still enforces user/tenant/field bounds | No confused deputy |

### Assertions required across **multiple outputs**

~~~text
HTTP/GraphQL/gRPC:
  No unauthorized rows, fields, or metadata.
  Status never falsely reports success.

Database:
  No updates/deletes outside tenant and permissions.
  No mass assignment of owner/tenant/status.
  Accurate affected row counts.

Search/Count/Cache:
  Totals, facets, cursors, suggestions, and snippets strictly in scope.
  Never reuse a higher-privilege principal's response.

Background/Export:
  Files/jobs contain no out-of-scope data.
  Never substitute DB service principal for user policy.

Audit:
  Accurate actor, action, tenant, scope, effect, and execution outcome.
  Never log tokens or full sensitive payloads.
~~~

**An API returning `403` after reading/copying restricted data into a file or emitting an event before noticing missing permissions is still an authorization failure.**

## 36. Testing PostgreSQL RLS and connection pooling

RLS tests must use the **production-like runtime DB role**, not just superuser:

~~~sql
-- Illustrative: run under a DB role with SELECT privileges
-- subject to Row-Level Security, without BYPASSRLS.
BEGIN;
SELECT set_config('app.actor_id', 'lan', true);
SELECT set_config('app.tenant_id', 'T-A', true);
SELECT id, title FROM documents ORDER BY id;
COMMIT;

BEGIN;
SELECT set_config('app.actor_id', 'hoa', true);
SELECT set_config('app.tenant_id', 'T-B', true);
SELECT id, title FROM documents ORDER BY id;
COMMIT;
~~~

**Expected:** Lan's query contains zero T-B data; Hoa's query contains zero T-A data. This is only a partial check. Also test:

- Calling `SELECT` **without setting context** must return empty/deny per policy; never accidentally inherit the prior user.
- Trigger transaction rollbacks and retries; local context must not leak to the next request.
- Run many concurrent requests through a small pool (e.g., pool size 1–2) to maximize detection of context leaks.
- Test DB roles as owner, non-owner, `RLS FORCE`, and `BYPASSRLS` to verify documented bypass behavior; **runtime must never use a bypass role**.
- Test `UPDATE` modifies only policy-matching rows and `WITH CHECK` blocks unauthorized tenant/owner moves.
- Test adding a permissive policy that could unexpectedly widen OR; review policy composition.
- Test missing `SELECT` privilege on membership/grant tables for the app role, ensuring no Permit fallback on policy failure.
- Test `SECURITY DEFINER`, views, and functions for `search_path`, ownership, and proper `EXECUTE` grants.

### Never "mock RLS with a WHERE clause"

A unit test mocking `WHERE tenantId=T-A` does not prove PostgreSQL actually enforces policies—especially across views, triggers, migration roles, or connection pools. Run integration tests against **the real database, policy DDL, and runtime role**.

### Verify UPDATE permissions with RETURNING

RLS, columns, and privileges can affect `UPDATE ... RETURNING`. Never run UPDATE tests under an admin role just to make tests "pass easily." For production SQL, test transaction commits, row versions, and response DTOs under real privileges.

## 37. Property-based and semantic-equivalence testing

Manual negative test suites often miss combinations of roles, tenants, owners, grants, statuses, and filters. Use a **reference PDP** to verify queries:

~~~text
For each generated actor and document:
  expectedVisible = decideDocumentRead(actor, doc, context) == Permit

Run repository authorized query for same actor/context:
  actualVisibleIds = returned row IDs

Assert:
  actualVisibleIds == set of documents with expectedVisible
  AND returned fields match field-level policy
  AND authorized count == size of expected set after filters
~~~

### Properties to preserve

1. **Tenant noninterference:** adding rows to tenant T-B never alters query results for a T-A user (aside from accepted system-level performance impact, never data).
2. **Object scope:** transferring D-A1's owner from Lan to Minh and deleting grants removes D-A1 from Lan's results under live-authority semantics.
3. **Monotonic user filters:** adding filter conditions never introduces rows outside the authorized set.
4. **Revocation:** changing membership/grant status to revoked never enlarges the result set.
5. **Permission strictness:** removing the `reader` role never enlarges the result set.
6. **Field noninterference:** changing restricted field values never alters visible responses if policy bars using those fields in filters, sorts, or aggregates.
7. **Count consistency:** counts and facets derive from the same authorized relation.
8. **No cross-action escalation:** holding `document.read` does not suffice to mutate, delete, or export.
9. **Pagination subset:** the union of pages stays within the authorized set; cross-tenant cursors do not grant extra access.
10. **Fail-closed:** PIP/PDP/DB errors never trigger unscoped queries or Permits.

### Metamorphic testing with unauthorized data

~~~text
Baseline:
  Lan sees only D-A1 in T-A -> response [D-A1], total=1.

Mutation test:
  Insert 1000 T-B rows, 10 restricted T-A rows,
  and 5 documents owned by another actor without ACLs.

Expected:
  Lan's response remains [D-A1], total=1;
  facets/cursors/snippets disclose none of the new rows.
~~~

This test easily catches **wrong query counts**, search index leaks, and non-tenant-scoped caching. To test performance, measure latency/quotas separately; never treat timing alone as absolute proof of security.

## 38. Case study: querying documents in a multi-tenant SaaS

A hypothetical SaaS system:

~~~text
Tenant T-A:
  Lan: role reader, owner D-A1
  Minh: role editor, owner D-A2
  Hà: role auditor, audit case A-17

Tenant T-B:
  Hoa: role editor, owner D-B1

Documents:
  D-A1: T-A, owner Lan, project P-1, draft, normal
  D-A2: T-A, owner Minh, project P-2, approved, normal
  D-A3: T-A, owner Lan, project P-1, draft, restricted
  D-A4: T-A, owner Lan, project P-1, approved, soft-deleted
  D-B1: T-B, owner Hoa, project P-9, approved, normal

Grants:
  Lan has an unexpired read ACL on D-A2.
  Hà lacks general document.read despite audit case A-17.
~~~

Exposed endpoints:

~~~text
GET   /documents?status=approved
GET   /documents/:id
GET   /documents/search?q=...
GET   /documents/stats
PATCH /documents/:id/content
POST  /documents/export
~~~

### Unsafe code

~~~ts
async function listDocuments(req: any, res: any) {
  const rows = await db.document.findMany({
    where: { status: req.query.status },
    take: 20
  });
  const visible = rows.filter((d: any) =>
    d.tenantId === req.headers["x-tenant-id"]
  );
  const total = await db.document.count();
  return res.json({ items: visible, total });
}
~~~

**Issues to identify:**

- The tenant header can be chosen arbitrarily by the client; membership is not verified.
- `findMany` queries the DB first and filters on the backend afterward.
- Function permissions, read ACLs, ownership, classification, and `deletedAt` are unchecked.
- `take:20` runs before policy, so pages may miss valid records.
- `count()` counts the entire DB, creating an information leak.
- Raw ORM entities may include sensitive fields.
- Export, search, and stats endpoints may run separate queries lacking unified policies.

### Self-practice questions

1. Which resources may Lan see under the `normal + reader + owner/ACL` policy?
2. May Lan see `D-A3` because she is the owner? Why or why not?
3. May Lan see `D-B1` because the document is `approved`?
4. Lan filters `status=approved`: what are the expected `items` and `total`?
5. Why is `db.document.count()` a leak even when `items` is filtered?
6. If the search engine knows all T-B titles, how must query suggestions be handled?
7. If attachment `F-B1` has `documentId=D-A1` yet `tenant=T-B`, which JOIN must block it?
8. If Lan's role is suspended after the count query yet before the page query, what consistency model is needed?
9. If an admin adds `riskNote` to the default response schema, which control keeps it from leaking automatically?
10. Why does `WHERE id=:id` with prepared parameters still fail to solve BOLA?
11. With PostgreSQL RLS, why is running the service under a `BYPASSRLS` role risky?
12. If a pooled connection retains `app.tenant_id=T-B` from the prior request, how is it detected and prevented?
13. Which conditions must a content UPDATE protect at commit time?
14. Can bulk archive of D-A1, D-A2, and D-B1 reuse D-A1's Permit for the whole batch?
15. If the PIP times out, may `WHERE id IN allowedIds` be dropped to let the query continue?
16. Write tests ensuring **count, facets, snippets, and cursors** leak no unauthorized data.

### Suggested solutions

**1–3.** Lan may read `D-A1` via ownership and `D-A2` via read grant; she cannot read `D-A3` due to restricted classification, `D-A4` due to soft deletion, or `D-B1` due to different tenant.

**4–5.** With `status=approved`, only `D-A2`; `total=1` over the authorized set. Global counts must never be disclosed.

**6–7.** Search/filters must be authorization-aware and return no suggestions from unauthorized rows. Attachment JOINs need both `tenant_id` and `document_id`; if attachments carry their own ACLs/classifications, check those too.

**8–9.** Define snapshot/revalidation or bounded staleness per risk; use authorized DTOs/field allowlists rather than serializing `SELECT *`.

**10–12.** SQL injection prevention does not replace row authorization; bypass roles disable RLS; transaction-local context and concurrent pool tests preserve request isolation.

**13–15.** Conditional UPDATEs require action permission, tenant, owner, status, version, field allowlists, and obligations. Batches require per-object authorization; on PIP failure, **fail closed** rather than running unscoped queries.

**16.** Use explicit permission fixtures and assert across pages, totals, search facets, caches, exports, and revocation effects.

### Lab 1 — Write authorized read queries

Build a repository:

~~~text
listAuthorizedDocuments(actor, verifiedTenant, filters, page)
getAuthorizedDocument(actor, verifiedTenant, documentId)
countAuthorizedDocuments(actor, verifiedTenant, filters)
~~~

**Requirements:**

1. Authenticate actor and verify tenant.
2. Check active role/membership in the same tenant; accept only `document.read`.
3. Enforce owner/active-grant, normal classification, non-deleted, and explicit denies per policy.
4. Apply filters, pagination, and counts over the authorized set without raw entities.
5. Enforce allowlists and field-level policies on filters, sorts, and selected fields.
6. Write tests with at least two tenants, multiple owners, and expired grants.
7. Simulate PIP timeout: return no data and never fall back to unscoped queries.

### Lab 2 — Implement Row-Level Security

Create a test database without real data using the `documents` schema and section 10's `document_read_policy`. Perform:

- Provision a runtime DB role **without** `BYPASSRLS`.
- Use `ENABLE/FORCE RLS` and transaction-local `app.actor_id`, `app.tenant_id`.
- Interleave `T-A` and `T-B` requests through a connection pool.
- Test missing context, missing actor, suspended role, and revoked ACLs.
- Attempt UPDATEs altering owner/tenant to observe `WITH CHECK` and column restrictions.
- Verify views, functions, and runtime roles do not bypass RLS.

**Pass criteria:** No runtime query returns rows outside verified tenant/object bounds, and requests lacking trusted context fail closed. **Test the full policy**, not just one sample WHERE clause.

### Lab 3 — Compare PDP and query results

Implement the reference `decideDocumentRead` policy from section 22 and run it across your entire fixture set. Compare the set of Permitted IDs with the SQL/ORM `listAuthorizedDocuments` results. Vary ownership, grant status, roles, tenants, classification, soft deletion, and expiration; **every discrepancy must be explained or fixed**, never ignored because "the query is faster."

## 39. Query authorization code review checklist

- [ ] Queries receive server-verified principal/tenant, never trusting client-supplied actor/role/tenant.
- [ ] Every operation maps to a canonical action: read, list, search, count, aggregate, export, update, delete, approve.
- [ ] Function/API scope permits invoking the action only; **it does not unlock every row**.
- [ ] Row sets are bounded by tenant, active membership, and object relations/ownership/ACL/ReBAC.
- [ ] ABAC (classification/status/purpose/step-up/time/case) applied accurately per action.
- [ ] Explicit deny / deny precedence evaluated; PIP errors never become "no deny."
- [ ] OR grant branches sit inside **common mandatory gates** so tenant/role cannot be bypassed.
- [ ] No ID-only SELECT/UPDATE/DELETE on multi-tenant tables when policy requires tenant checks.
- [ ] Queries use parameter binding; no raw user values or identifiers concatenated into SQL.
- [ ] Filter, sort, field, and aggregation keys pass allowlists and field-level policies.
- [ ] Client filters only narrow the authorized set, never widen scope.
- [ ] **Authorization runs before count, GROUP BY, facets, search suggestions, snippets, and pagination**.
- [ ] Counts and items use the same authorization source/predicate with a clear consistency contract.
- [ ] No post-filtering in browsers or fetching system-wide pages to filter on the client.
- [ ] If complex backend post-filtering is used, totals/facets/metadata never leak and pagination stays accurate.
- [ ] Child/parent JOINs use composite tenant keys and check child/field permissions when present.
- [ ] No `SELECT *` or raw ORM entity serialization to low-privilege clients/services.
- [ ] New schema fields are not added to DTOs/query responses by default.
- [ ] Query predicates, sorts, and groupings on restricted fields are treated as policy-gated access.
- [ ] Search indexes, caches, and materialized authorized sets enforce TTLs, versions, and revocation invalidation.
- [ ] RLS `ENABLE`/`FORCE` configured properly; runtime role is not superuser or `BYPASSRLS`.
- [ ] RLS `USING` and `WITH CHECK` policies match commands without overly broad permissive ORs.
- [ ] RLS context bound transaction-locally from verified actor/tenant on the exact connection.
- [ ] Pool, retry, rollback, and concurrency tests confirm zero context leaks across users/tenants.
- [ ] Untrusted users cannot run raw SQL / `SET app.actor_id` to spoof policy context.
- [ ] Views, `SECURITY DEFINER`, DB ownership, `EXECUTE` grants, and `search_path` reviewed.
- [ ] UPDATE/DELETE enforce function permissions and conditional tenant/owner/status/version checks.
- [ ] INSERT ignores body owner/tenant/project, enforcing defaults, validation, and policy.
- [ ] Content patches use field allowlists; ownership transfer/approve/delete are separate actions.
- [ ] Bulk queries/mutations check each item individually rather than reusing one Permit per batch.
- [ ] 0 affected rows never falsely report 2xx success; audit outcomes reflect actual transactions.
- [ ] RLS/SQL predicates are not the sole approach when complex external IAM/ABAC applies.
- [ ] Database roles and service accounts are never substituted for user business permissions.
- [ ] REST, GraphQL, gRPC, reports, exports, workers, and internal queries all enforce data access policies.
- [ ] Cursors/pagination tokens are never treated as authority, and carry binding, integrity, and freshness.
- [ ] Query response caches never mix actors, tenants, fields, or policies; sensitive responses protected.
- [ ] PIP/PDP/DB errors, invalid tokens, and missing scopes fail closed rather than querying all rows.
- [ ] Audits log actor, action, tenant, policy, scope, decision, and execution outcome.
- [ ] Raw tokens, secrets, restricted payloads, and sensitive SQL bind values are never logged.
- [ ] Unit tests cover actor, role, tenant, ownership, grants, classification, and explicit denies.
- [ ] Integration tests cover real DB roles/RLS/pools, list/count/facets/search/joins/DTOs.
- [ ] Property-based tests compare query outputs against a reference PDP over diverse fixtures.
- [ ] Negative tests cover cross-tenant access, IDOR, wrong actions, stale grants, caching, and TOCTOU.
- [ ] Assertions inspect **DB, queues, exports, storage, responses, counts, caches, and audits**, not just HTTP status.

## 40. Key takeaways

**Query authorization controls the exact set of rows, fields, and derived results a subject is allowed to query in a specific context.** Authentication verifies the actor, while input validation and prepared statements protect input formats and SQL structure, yet **do not by themselves restrict object read/write access**. Every list, detail, search, count, aggregate, JOIN, pagination, export, and mutation API requires an **authorized relation** grounded in subject–action–resource–context, combining RBAC, ABAC, ownership/ACL/ReBAC, tenant boundaries, field-level rules, and explicit denies. Push **authorization predicates before filtering, pagination, and counting** or use semantically equivalent mechanisms, avoiding UI-only hiding or post-query filtering. PostgreSQL RLS, `USING`/`WITH CHECK`, composite tenant keys, transaction-local context, and conditional DML are vital defense layers, yet remain bounded by DB roles, policy composition, connection pooling, and external authority. Whenever permissions cannot be verified or facts change, **deny by default / fail closed**, defend against TOCTOU, and verify **zero unauthorized rows, fields, aggregates, or side effects escape**.
