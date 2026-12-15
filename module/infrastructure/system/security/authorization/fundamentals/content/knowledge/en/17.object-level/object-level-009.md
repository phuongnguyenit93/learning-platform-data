# Object Access via Search — Enforcing Object-Level Permissions in Search

## Learning Objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an authorization system decides based on **principal, action, resource, and context**. **Object access via search**, in the **Object-level** chapter, explains why a search engine must enforce object-level authorization even before the user opens a resource's detail page.

After this lesson, you can:

1. Explain **object-level authorization** in search APIs and the difference between permission to call the search endpoint vs. permission to **see each individual result**.
2. Distinguish layers of defense: checking **search/discover** access, filtering documents prior to searching/counting, checking permissions per hit, and controlling access when opening/downloading resources.
3. Combine RBAC, ABAC, direct ACLs, inherited relationships, tenant, project, and service principals to return only data within valid scope.
4. Spot leaks from **titles, snippets, highlighting, autocomplete, facets, hit counts, scoring, cursors, caches, exports**, and stale index data.
5. Design safe search queries, manage freshness when permissions are revoked or resources move tenants, enforce at PEP/PDP/PIP, and verify with BOLA/IDOR testing.
6. Distinguish illustrative code examples from the additional guarantees needed in real production deployments.

## 1. Search Is Also a Data Access Path

Suppose a SaaS application has two tenants:

- **north** has project **finance**, containing sensitive document **invoice-n-81**.
- **south** has project **legal**, containing internal document **contract-s-99**.
- User **usr-42** may read only certain documents in tenant north's finance project.

A standard API:

~~~http
GET /api/documents/invoice-n-81 HTTP/1.1
Authorization: Bearer <verified-access-token>
~~~

may carefully verify **document.read** before returning content. Yet the application also exposes:

~~~http
GET /api/search?q=contract HTTP/1.1
Authorization: Bearer <verified-access-token>
~~~

If the search engine returns the title **"Unannounced Acquisition Contract"** for contract-s-99, the user has already seen unauthorized information even though the detail API would return 403 or 404.

This is a form of **Broken Object Level Authorization (BOLA)**: the server may allow invoking **search**, yet fail to evaluate permissions on **each matched object**.

**Core principle: permission to call a search endpoint does not mean permission to see every indexed resource.**

### 1.1. What a Search Result Can Reveal

| Field/output | Example | Risk |
| --- | --- | --- |
| **Title/name** | "Q4 Workforce Reduction Plan" | Reveals existence or sensitive subject matter |
| **Snippet/highlight** | Paragraph matching keywords | Can expose restricted content right inside results |
| **Owner/author** | Record owner's name | Reveals organizational relationships and people involved |
| **Path/folder/project** | `/hr/restructuring/` | Reveals internal structure |
| **Tags/labels** | `confidential`, `merger` | Reveals document properties |
| **Hit count** | "12 results" | Reveals how many documents match |
| **Facet/aggregation** | "Legal: 7; M&A: 3" | Reveals classification or volume of hidden info |
| **Autocomplete/suggestion** | Suggests confidential project name | Leaks unpermitted terms or proper nouns |
| **Similarity/vector search** | Suggests semantically close documents | Exposes documents not matching literal keywords |
| **Export/search subscription** | CSV file or automated result alerts | Leaks outside the UI and initial HTTP request |

Never assume **metadata is always harmless**. Some products define **discover** permission (knowing an object exists) separately from **read** permission (viewing content). A product must define explicit rules for every field permitted for display.

## 2. Search Authorization Involves Multiple Distinct Decisions

We can separate four questions:

1. **Who may call the search feature?** E.g., permission **document.search** for a workspace.
2. **Which documents may enter the candidate set?** E.g., documents in discoverable tenants/projects.
3. **Which fields of each document may be displayed?** Title, content snippet, author, attachment, labels, or redacted fields.
4. **May the user perform follow-up actions?** Read, update, download, export, or share.

Permission names must align with business policy:

| Illustrative permission | Meaning |
| --- | --- |
| **document.search** | Permits using the search UI/API within a given scope |
| **document.discover** | Permits knowing a document exists and viewing approved metadata |
| **document.read** | Permits reading document content within scope |
| **document.download** | Permits obtaining the file or download URL |
| **document.export** | Permits batch extraction of potentially sensitive data |
| **document.manage** | Manages document/ACLs within granted scope |

Not every system needs to separate all of these permissions. If a product **lacks an independent discover permission**, a conservative design shows a hit only when current **document.read** permission holds.

### 2.1. One Request, Many Objects

~~~text
GET /search?q=budget

principal: usr-42
action-level: document.search
candidate resources:
  doc-1  (north/project-finance)
  doc-2  (north/project-hr)
  doc-3  (south/project-legal)

evaluate document.discover/read for each hit:
  doc-1 -> PERMIT
  doc-2 -> DENY
  doc-3 -> DENY

Response -> contains only permitted projection of doc-1
~~~

Even if the user has **role=editor**, that role may be assigned only on **project-finance**, not across all projects or tenants.

## 3. Trust Boundaries of a Search Pipeline

Typical architecture:

~~~mermaid
flowchart TD
    C["Client"] --> E["Search API / PEP"]
    E --> U["Authenticate principal and search permission"]
    U --> P["PDP / PIP resolve authoritative scope and attributes"]
    P --> Q["Server builds security predicate"]
    Q --> I["Search index: query + security filter"]
    I --> H["Candidate hit IDs, limited metadata"]
    H --> R["Load current resource and authorize each hit"]
    R --> M["Projection: permitted fields only"]
    M --> O["Safe response/cursor/aggregates"]
    R -->|"Cannot prove PERMIT"| X["Drop hit or deny"]
    O --> A["Audit / metrics"]
    X --> A
~~~

Components:

- **PEP (Policy Enforcement Point):** API/gateway/worker enforcing permissions. Never grant raw search index access to clients if the index contains sensitive data.
- **PDP (Policy Decision Point):** decides permissions by principal, action, resource, context, and policy-combining algorithm.
- **PIP (Policy Information Point):** supplies role bindings, memberships, ACLs, resource owners, classifications, true tenants, document states, and resource-tree relationships.
- **PAP (Policy Administration Point):** manages/publishes rules, scopes, permissions, approvals, and versions; permission changes must affect search results.
- **Search index:** fast lookup structure; **not automatically an authoritative ACL source**.
- **Resource store:** authoritative source to verify latest document state, permissions, and version per contract.

A system may run its PDP in-process as a library or as a standalone service. **Deployment topology does not change responsibility:** the server must hold a valid PERMIT before exposing protected fields to the client.

## 4. Filtering Order Determines Protection Strength

Two commonly confused operations:

- **Prefilter:** the index/search engine restricts the **eligible object set** before ranking, counts, facets, suggestions, or pagination.
- **Postfilter:** the API retrieves a set of hits from the engine and checks permissions per hit before returning.

Postfiltering is a useful **final safety check**, yet **never replaces a sufficiently accurate prefilter**, especially once the search engine computes counts, aggregations, or result pages over unauthorized documents.

### 4.1. Pure Postfilter Example

The index holds 100 documents matching the keyword. The user may read 5. The engine returns the top 10 hits; the API filters them and only 1 permitted hit remains.

Distortions introduced:

1. Search engine returned **totalHits=100**, which the API may leak.
2. Facets such as project/label included unauthorized documents.
3. Pagination ran prior to filtering; pages look sparse or miss valid documents sitting on later pages.
4. Snippets/highlights may have been generated from sensitive content, risking leaks if logs or responses are loosely handled.
5. Response latency, page/cursor counts, and ranking order can leak signals about hidden documents.

If a system only postfilters, **never return raw `total`/facets/counts or cursors** as if they were authorization-safe. Either design a proper solution or drop those features to prevent disclosure.

### 4.2. Multi-Layer Flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant E as Search API / PEP
    participant P as PDP / PIP
    participant S as Search index
    participant R as Resource store

    U->>E: GET /search?q=invoice
    E->>P: Verify search permission + fetch trusted scope
    P-->>E: Authorized filter / permission version
    E->>S: Search with server-attached security filter
    S-->>E: Candidate IDs in filtered scope
    loop Each candidate to be returned
        E->>R: Read current metadata
        R-->>E: Tenant, ACL/version, classification
        E->>P: authorize(discover/read, exact object)
        P-->>E: PERMIT or non-PERMIT
    end
    E->>E: Build safe projection, pagination
    E-->>U: Permitted results only
~~~

**Prerequisite:** If the index security filter **does not reliably exclude** unauthorized documents before aggregations run, simply rechecking each hit does not make counts/facets safe. In that case, disable counts/facets or compute them over the authorized set through a sufficiently trusted mechanism.

### 4.3. Design Comparison

| Approach | Advantage | Risks / conditions |
| --- | --- | --- |
| **Search index with tenant/scope filters** | Narrows candidates, keeps counts/facets accurate when filters are complete and fresh | Stale ACLs, deny rules, or resource moves can make index filters outdated |
| **Per-hit recheck at PDP/server** | Blocks returning records when index metadata is stale | Does not fix counts/facets/ranking/timing computed over hidden docs |
| **Prefilter + recheck combined** | Reduces leaks and stale-permission risk | Must sync policy/versions and manage pagination and aggregations |
| **Direct DB query with permission predicates** | Can share transactional permission consistency where supported | Full-text + complex authz query cost |
| **Per-tenant isolated indexes** | Shrinks search blast radius and missing-tenant-filter errors | Does not replace intra-tenant project/object checks; routing must be trusted |
| **Dedicated index for public documents** | Optimized for public search | Private/public transitions need timely updates/revocation and data checks |

No single option is universally optimal. Assess **sensitivity, scale, permission freshness, statistical accuracy, and revocation SLA** before choosing an architecture.

## 5. Building Security Predicates from Authoritative Data

A security predicate (authorization filter) may include:

~~~text
searchable(resource, principal, context) =
  principal.active
  AND resource.tenantId within verified valid scope
  AND resource.status == active
  AND (
      principal holds role/grant covering resource
      OR direct ACL permits discover/read
      OR dedicated public policy applies
  )
  AND no DENY applies
  AND mandatory ABAC conditions satisfied
~~~

**Note:** This expression is a conceptual model. Which predicates an engine can embed in its index, which fields it filters on, and which require PDP checks after loading resources are architectural choices. Never treat a lone tenant filter as a complete authorization predicate when project/object permissions also apply.

### 5.1. Permission Paths Example

User `usr-42` has:

- **viewer** in `project-finance` of tenant `north`;
- direct **document.read** ACL on `doc-shared-7` in `north`;
- no access in `project-legal` of tenant `south`;
- mandatory rules blocking documents with **legalHold** or certain **classifications**, per product model.

The candidate set can be expressed as:

~~~text
(
  resource.tenantId == north
  AND
  (
    resource.projectId == project-finance
    OR resource.id == doc-shared-7
  )
)
AND resource not excluded by deny/ABAC policy
~~~

With parent-folder ACLs, nested groups, tenant scopes, or multiple sharing levels, predicates must accurately reflect **entitlement provenance** and inheritance semantics. A misplaced OR can drop the tenant constraint:

~~~text
WRONG:
  tenantId == north AND projectId == project-finance
  OR resourceId == doc-shared-7

Safe intent:
  tenantId == north
  AND (projectId == project-finance OR resourceId == doc-shared-7)
~~~

In the first query, if the engine binds **AND** tighter than **OR**, `doc-shared-7` loses its tenant constraint. Always use explicit condition grouping and test against colliding object IDs across tenants.

### 5.2. Direct ACLs, Groups, and Scope

| Permission source | Impact on search |
| --- | --- |
| **Tenant-level role** | May discover all objects in tenant if policy defines it that way |
| **Project-level role** | Searches only project objects and children per inheritance rules |
| **Group membership** | ACLs/roles granted to groups can expand visible objects |
| **Direct ACL** | Individually shared object appears if action/fields permit |
| **Owner rule** | May include owned objects when ownership is a valid PERMIT source |
| **Explicit DENY** | Excludes objects under chosen policy-combining algorithm |
| **ABAC classification** | Excludes restricted objects if attributes/conditions fail |
| **Delegated access** | Only objects/actions within valid delegation for actor/effective user |

Some scoped permissions are **asymmetric**: **project.search** may reveal only that a project exists, while **document.read** is still required per document. Clearly separate container search permissions from item display permissions.

## 6. What Gets Indexed Is Also a Security Decision

Illustrative indexed document:

~~~json
{
  "documentId": "doc-81",
  "tenantId": "north",
  "projectId": "project-finance",
  "folderId": "folder-2",
  "status": "active",
  "visibility": "internal",
  "classification": "confidential",
  "searchableText": "indexed body text",
  "title": "Quarterly Report",
  "resourceVersion": 31,
  "authzIndexVersion": 19
}
~~~

Fields **tenantId, projectId, resourceVersion, visibility, and classification** can act as security filters **only if** pushed into the index by a trusted pipeline and updated/revoked per security requirements.

- Never let clients submit index updates with self-asserted **tenantId** or **visibility** and use them as authoritative facts.
- Never treat **title** or **searchableText** in the index as display-safe without appropriate permission projection.
- When a resource changes parent/tenant, is deleted, unpublished, or changes classification, ACL, or owner, know which index documents must be updated.
- If access depends on time or MFA, a static `isReadable=true` stored in the index becomes wrong when context changes.
- Never store access tokens, secrets, or unnecessary sensitive content in an index solely for search convenience.

### 6.1. ACL Materialization in the Index

One design stores permitted principals/groups in the index:

~~~json
{
  "documentId": "doc-81",
  "tenantId": "north",
  "allowedSubjects": ["group:finance-viewer", "user:usr-42"],
  "deniedSubjects": ["user:usr-99"],
  "aclVersion": 12
}
~~~

This assists filtering yet **is not a complete authorization engine**:

- Group memberships can change without the document index record changing.
- Users can be suspended or grants can expire.
- Deny-overrides needs exact semantics.
- `read`, `discover`, and `download` permissions may differ.
- Time-, MFA-, classification-, or business-based ABAC may not be representable.
- Users may gain access via nested groups, project roles, or resource links.
- ACLs/versions may be out of sync at search time.

Never expose `allowedSubjects` to clients. Search ACL tokens can themselves be sensitive data and need protection like other authorization structures.

## 7. Enforcing Tenant and Object Constraints Across All Search Branches

In a multi-tenant system, input checks like this are **not enough**:

~~~text
GET /api/tenants/north/search?q=payroll
X-Tenant-Id: north

If the server uses client-asserted tenantId without verifying membership,
the caller can switch to /tenants/south/search to probe data.
~~~

The PEP must:

1. Authenticate principal and active session.
2. Check permission to use the search feature in the requested tenant/scope.
3. Verify the selected tenant is one where the principal holds valid membership/delegation.
4. Apply trusted tenant filters to **every query branch**: full-text, vector, suggestions, aggregations, exports.
5. Verify each resource's real tenant when building high-assurance responses.
6. Deny access to cross-tenant objects unless an explicit cross-tenant sharing policy applies.

If a user holds memberships in both `north` and `south`, avoid silently mixing all data into one search when the UI/permission context is scoped to **north**. If the product supports approved **cross-tenant search**, define scope, per-tenant permissions, and disclosure policy independently.

### 7.1. Public Search Is Not System-Wide Access

There may be an index of public articles for anonymous users. Even then, **public** must be a state verified by an authoritative source, with clearly defined actions/fields.

~~~text
PERMIT article.discover IF
  article.visibility == public
  AND article.publicationStatus == published
  AND publicMetadataIsVerified == true
~~~

Results must return only a **public projection**, never raw records containing `internalNotes`, `ownerEmail`, ACLs, or private fields.

If a public article turns private while the index lags, never let data continue leaking beyond the defined and accepted consistency window; for sensitive data, verify current status before display.

## 8. Often-Overlooked Leak Channels

Search is more than the `hits` array. The exact same object-level controls apply to secondary outputs.

| Channel | Potential leak | Control |
| --- | --- | --- |
| **Total hits** | Reveals count of docs containing sensitive keyword | Count over authorized set or omit exact count |
| **Facets/aggregations** | Reveals project, tag, or owner of hidden docs | Compute aggregations after accurate security filters |
| **Autocomplete** | Suggests secret doc, customer, or campaign names | Scope suggestion indexes by permissions or restrict to public corpus |
| **Query suggestions/spellcheck** | Infers secret words present in corpus | Never train/suggest from undiscoverable docs |
| **Snippets/highlights** | Extracts text from forbidden documents | Generate/return only from authorized docs/fields |
| **Ranking/order** | Hidden docs influence ordering of public results | Restrict candidate pool by policy before ranking if needed |
| **Pagination/cursors** | Counts/guesses hidden items or replays cursor across users | Bind cursors to principal/scope/query/version; leak no raw index state |
| **Search cache** | Reuses tenant A results for tenant B | Key and invalidate caches by principal, action, tenant, scope, policy |
| **Saved searches/alerts** | Email alerts deliver snippets after access is revoked | Recheck permissions at send time and per item |
| **Bulk export** | Skips per-object checks and exports out of scope | Enforce server-side export/read permissions across entire set |
| **Vector/semantic search** | Finds semantically similar objects without keyword match | Apply identical security filters and rechecks as full-text |
| **Embeddings** | Representations may encode sensitive content | Protect indexes, query access, and inferred outputs |

**Never take `totalHits` from an un-authorized index query and return it after filtering hits in application code.** When exact counts/facets are required, compute them over the policy-authorized document set with appropriate consistency.

### 8.1. Pagination Cannot Follow a Raw Top-10

A flawed algorithm:

~~~text
1. Search all documents -> fetch top 10.
2. For each hit, call PDP; drop DENY documents.
3. Return 1 result with engine's total=500.
4. Next page uses offset=10 over the raw set.
~~~

Users receive sparse results, empty pages, inconsistent counts, and response signals revealing hidden data. Safer is **filtering with a sufficiently accurate security predicate before pagination**, then verifying each hit and managing cursors under current permissions. If additional candidates are fetched to fill a page after rechecks, impose **round/latency limits and never leak raw totals/cursors**.

There is no "free post-filtering" that guarantees complete results, accurate counts, and zero side channels when an index holds many unauthorized objects. Define disclosure requirements first and pick a fitting architecture.

## 9. Designing an Authorization-Aware Search API Contract

A search API must clearly separate **what the client may request** from **what the server must decide**.

~~~http
GET /api/tenants/north/documents/search?q=budget&pageSize=10 HTTP/1.1
Authorization: Bearer <verified-access-token>
~~~

Clients may supply **keywords**, bounded page size, and business filters such as document type or creation date. Clients **must never supply** security controls like `allowedUsers`, `allowedGroups`, `ignoreAcl`, `includePrivate`, `asAdmin`, `policyVersion`, or authoritative tenant/scope.

Minimal response:

~~~json
{
  "items": [
    {
      "id": "doc-81",
      "title": "Q3 Expense Report",
      "projectId": "project-finance"
    }
  ]
}
~~~

Here, `totalHits`, facets, highlights, and cursors are intentionally **omitted**, because the response guarantees only that displayed items passed authorization, not that index statistics are safe.

Fields in the response must be permitted by **explicitly defined discover/read permissions**. If policy allows knowing a document exists without reading its title, omit `title` too.

### 9.1. Trusted Security Predicate

Illustrative internal PDP contract for someone authorized in `project-finance` or a shared document:

~~~json
{
  "tenantId": "north",
  "resourceType": "document",
  "status": "active",
  "anyAuthorizedScope": [
    {"scopeType": "project", "ids": ["project-finance"]},
    {"scopeType": "document", "ids": ["doc-shared-7"]}
  ],
  "excludedDocumentIds": ["doc-restricted-2"],
  "policyVersion": "policy-v18",
  "authzSnapshotVersion": "authz-epoch-301"
}
~~~

This is **not Elasticsearch/OpenSearch syntax**, but illustrates a **server-generated** policy structure. Never let the frontend alter these fields.

The adapter translating this structure into engine queries must preserve **tenant AND status AND (project OR object) AND NOT denied** across every search branch. If no scope is authorized, the predicate must evaluate to **empty**, never dropping filters to search the whole index.

### 9.2. Guardrails in Query APIs

Test that client-supplied business filters **can never relax** security filters:

~~~typescript
// WRONG: client controls access-control filtering too.
searchEngine.search({
  query: request.body.query,
  securityFilter: request.body.securityFilter
});

// PRINCIPLED: server controls the security filter.
searchEngine.search({
  text: validatedQuery,
  securityFilter: trustedPolicyFilter,
  businessFilters: validatedBusinessFilters
});
~~~

Keep parameters cleanly separated, bound query complexity, and disallow DSL branches that could override mandatory filters. **The search engine must never be queried directly from the browser with full credentials.**

## 10. TypeScript Example: Two-Layer Server-Side Search

The example below assumes a trusted PDP/PIP builds a **security filter** for candidates, and the API then loads current resource metadata and checks each hit before returning it. To focus on data protection, the function returns **a bounded item list** without pagination, counts, or facets.

~~~typescript
type Decision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type Principal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type Document = {
  id: string;
  tenantId: string;
  projectId: string;
  title: string;
  status: "active" | "deleted";
  version: number;
};

type TrustedFilter = {
  tenantId: string;
  projectIds: readonly string[];
  documentIds: readonly string[];
  deniedDocumentIds: readonly string[];
  policyVersion: string;
  authzEpoch: string;
};

type Candidate = {
  id: string;
  tenantId: string;
  indexVersion: number;
};

type SearchItem = {
  id: string;
  title: string;
  projectId: string;
};

interface SearchDependencies {
  canSearch(
    principal: Principal,
    tenantId: string
  ): Promise<Decision>;

  buildFilter(
    principal: Principal,
    tenantId: string,
    action: "document.discover"
  ): Promise<TrustedFilter>;

  // Adapter must enforce security filter INSIDE the engine.
  searchCandidates(input: {
    text: string;
    filter: TrustedFilter;
    limit: number;
  }): Promise<readonly Candidate[]>;

  loadCurrentDocument(id: string): Promise<Document | null>;

  authorizeHit(
    principal: Principal,
    action: "document.discover",
    resource: Document
  ): Promise<Decision>;
}

async function searchVisibleDocuments(
  principal: Principal,
  requestedTenant: string,
  rawQuery: string,
  deps: SearchDependencies
): Promise<readonly SearchItem[]> {
  if (!principal.active) return [];
  if (principal.activeTenantId !== requestedTenant) return [];
  if (await deps.canSearch(principal, requestedTenant) !== "PERMIT") {
    return [];
  }

  const text = rawQuery.trim();
  if (text.length < 2 || text.length > 120) {
    throw new Error("invalid_query");
  }

  const filter = await deps.buildFilter(
    principal, requestedTenant, "document.discover"
  );
  if (filter.tenantId !== requestedTenant) {
    throw new Error("security_filter_tenant_mismatch");
  }

  const candidates = await deps.searchCandidates({
    text, filter, limit: 50
  });

  const result: SearchItem[] = [];
  for (const hit of candidates) {
    if (result.length === 10) break;
    if (hit.tenantId !== requestedTenant) continue;

    const doc = await deps.loadCurrentDocument(hit.id);
    if (doc === null || doc.status !== "active") continue;
    if (doc.id !== hit.id || doc.tenantId !== requestedTenant) continue;

    // Never trust raw titles/snippets or stale ACLs in the index.
    const decision = await deps.authorizeHit(
      principal, "document.discover", doc
    );
    if (decision !== "PERMIT") continue;

    // Projection explicitly defined by the discover policy.
    result.push({
      id: doc.id,
      title: doc.title,
      projectId: doc.projectId
    });
  }
  return result;
}
~~~

**Critical assumptions before production:**

1. **Principal** comes from server authentication, never self-asserted in body/headers.
2. **TrustedFilter** is built by the policy service and the adapter must **fully** implement RBAC/ABAC, ACLs, tenant, state, and deny rules. A simplified filter is insufficient to keep counts/facets accurate.
3. **buildFilter/searchCandidates** must reject when data is missing or the engine cannot represent the policy; never fall back to raw search.
4. **authorizeHit** must check permissions against **current resource metadata**, exact principal, action, tenant, and context, never ignoring `INDETERMINATE`.
5. The example omits **snippets, aggregations, exact counts, pagination, saved searches, and vector results**. Never treat the `result` array as implying those features are already safe.
6. Reading `title` from the resource store is safe only if **discover** permits displaying titles. If titles require `document.read`, require a separate read PERMIT before fetching/returning them.
7. Calling the PDP per hit can be costly; **batch authorization** or tighter predicates may be used when the contract allows, never trading away object checks.
8. The function does not handle transactions/snapshots or races when ACLs mutate right after PERMIT. Define **freshness, revocation effective timing, and TOCTOU** controls based on resource sensitivity.
9. Returning `[]` on denial illustrates fail-closed behavior. Production endpoints may return 403, 404, or 503 per contract, as long as **no protected data is returned**.

## 11. PostgreSQL Example: Full-Text Search Strictly Over Authorized Objects

Smaller systems can combine search and authorization in SQL on the same store. Suppose:

- `documents(id, tenant_id, project_id, title, status, search_tsv)`;
- `tenant_memberships(user_id, tenant_id, active)`;
- `role_bindings(user_id, tenant_id, role_id, scope_type, scope_id, active)`;
- `role_permissions(role_id, resource_type, action)`;
- `document_acl(document_id, tenant_id, principal_id, action, effect, active)`.

**Illustrative** policy: user may discover when holding a role binding covering tenant/project/document or a direct ACL ALLOW, and no direct ACL DENY. Tenant membership is mandatory; explicit deny overrides ALLOW grants.

~~~sql
-- $1: verified_user_id from server session
-- $2: verified_active_tenant_id, never self-asserted
-- $3: validated search text
-- $4: server-capped page size

WITH visible AS (
  SELECT d.id, d.tenant_id, d.project_id, d.title, d.search_tsv
  FROM documents AS d
  WHERE d.tenant_id = $2
    AND d.status = 'active'
    AND EXISTS (
      SELECT 1
      FROM tenant_memberships AS m
      WHERE m.user_id = $1
        AND m.tenant_id = d.tenant_id
        AND m.active = TRUE
    )
    AND NOT EXISTS (
      SELECT 1
      FROM document_acl AS da
      WHERE da.document_id = d.id
        AND da.tenant_id = d.tenant_id
        AND da.principal_id = $1
        AND da.action = 'document.discover'
        AND da.effect = 'DENY'
        AND da.active = TRUE
    )
    AND (
      EXISTS (
        SELECT 1
        FROM role_bindings AS b
        JOIN role_permissions AS p
          ON p.role_id = b.role_id
        WHERE b.user_id = $1
          AND b.tenant_id = d.tenant_id
          AND b.active = TRUE
          AND p.resource_type = 'document'
          AND p.action = 'document.discover'
          AND (
            (b.scope_type = 'tenant' AND b.scope_id = d.tenant_id)
            OR (b.scope_type = 'project' AND b.scope_id = d.project_id)
            OR (b.scope_type = 'document' AND b.scope_id = d.id)
          )
      )
      OR EXISTS (
        SELECT 1
        FROM document_acl AS aa
        WHERE aa.document_id = d.id
          AND aa.tenant_id = d.tenant_id
          AND aa.principal_id = $1
          AND aa.action = 'document.discover'
          AND aa.effect = 'ALLOW'
          AND aa.active = TRUE
      )
    )
)
SELECT id, tenant_id, project_id, title
FROM visible
WHERE search_tsv @@ websearch_to_tsquery('simple', $3)
ORDER BY
  ts_rank(search_tsv, websearch_to_tsquery('simple', $3)) DESC,
  id ASC
LIMIT $4;
~~~

**SQL limitations:** Models only direct role bindings, direct ACLs, and one tenant in a hypothetical schema. Does not handle nested groups, folder hierarchies, role-level denies, ownership, grant expiration, delegated scope, MFA, classification, or dynamic ABAC policies. The `visible` CTE represents only the **permitted set in this sample model**, not every real-world app. Add real-world predicates before use.

`$4` must be bounded, e.g., 1–50, on the server. Parameterized queries prevent injection yet do not replace search cost limits. Filtering tenant and permission rules in SQL prevents returning unauthorized documents before building responses, though appropriate **transactions/isolation** are needed if consistency with concurrent permission changes is required.

### 11.1. Counts and Facets Must Also Use the Authorized Set

To count documents per project, the principle is:

~~~sql
-- SQL PSEUDOCODE: replace CTE with real authorization query.
WITH visible AS (
  /* same authoritative authorization predicate */
),
matched AS (
  SELECT *
  FROM visible
  WHERE search_tsv @@ websearch_to_tsquery('simple', $1)
)
SELECT project_id, COUNT(*) AS visible_count
FROM matched
GROUP BY project_id;
~~~

Never run `COUNT(*)` across the entire index and subtract rejected top-k hits. When the system cannot compute aggregations with sufficient guarantees, **omit exact counts/facets** instead of emitting numbers that reveal unviewable documents.

## 12. Search Indexes and the Revocation Problem

Common scenario:

1. `usr-42` has a grant to view `doc-81`; the index stores valid ACL/visibility at that time.
2. An administrator revokes the grant, or the document switches to `private`.
3. The authoritative policy/DB commits the change.
4. The index sync job lags; the index still holds old permissions.
5. The user searches and a query lacking current-state checks returns unauthorized titles/snippets.

**An index is a lookup replica, not automatically the source of truth for permissions.** Define how freshness is guaranteed.

| Mechanism | Purpose | Limitations |
| --- | --- | --- |
| **Per-hit reauthorization** | Check current permissions before returning item | Does not fix miscomputed raw counts/facets |
| **Authz epoch/version** | Bind permissions to snapshot/policy | PEP must learn new version within SLA |
| **Event invalidation** | Evict cache/update index on ACL/role changes | Can experience delay, lost events, requires retries |
| **Transactional outbox** | Write mutation and event in same source transaction | Index consumer still has lag |
| **Tombstone/soft delete** | Prevent deleted documents from appearing | Insufficient before index receives update |
| **Reconciliation** | Compare index against permission/resource stores | Detects drift post-hoc; does not block in real time |
| **Index per tenant** | Reduces tenant mixing risk | Does not replace intra-tenant project/object rules |

A permission snapshot can also go stale when **group membership** changes while the document index record stays untouched, or when a document moves projects/tenants. On resource moves, update/control inherited permissions and related caches/cursors.

Never claim immediate revocation while still serving cached PERMITs or stale index ACLs across an uncontrolled window. For sensitive data, the conservative choice is **verifying current permissions before returning content**, while omitting counts/facets lacking consistency guarantees.

### 12.1. TOCTOU in Search

A document may pass authorization at t0, yet before the API emits the response at t1, its ACL or classification changes. An earlier PERMIT does not eliminate this race.

Mitigations depend on consistency requirements: versioned read snapshots, authorization epochs, suitable transactions, rechecks close to egress, or synchronous revocation mechanisms. Promising "zero sensitive responses after revocation commits" requires stronger guarantees than an eventually consistent index.

## 13. Cursors, Caches, and Saved Searches with Object Permissions

### 13.1. A Cursor Is Not an Access Pass

A cursor can encode a search position in an index. If a user replays a cursor after losing a role, the server must **re-verify current permissions** or allow only explicitly approved snapshots.

An opaque cursor may need to bind:

- principal/effective principal and tenant;
- normalized query/filters/sort;
- policy/authz epoch, index snapshot/version;
- expiration, signature/integrity, and tamper protection;
- page size limits, replay resistance if required by the system.

Never let a visible cursor expose raw IDs of hidden documents or allow direct out-of-scope index access.

### 13.2. Search Caches Must Never Be Shared Across Users

Wrong:

~~~text
cache["q=salary"] = allTenantsResults
cache["doc-81"] = visible
~~~

Include fields affecting policy:

~~~text
principalId / effectivePrincipalId / delegatedScopes,
action, tenantId, normalizedQuery, validatedFilters,
authzEpoch, policyVersion, indexVersion, contextAttributes,
projectionType, expiry
~~~

Even a full cache key needs **TTLs, invalidation, and rechecks** for changes to grants, groups, tenants, classifications, owners, and resources. If required freshness cannot be confirmed, fail closed.

### 13.3. Saved Searches and Notifications

A user might create a search alert before losing finance permissions. The next day, a scheduled email subscription could still send titles/snippets.

Notification workers must **verify recipient permissions at send time**, matching tenant and every individual item. A worker's service principal can search broadly for operations, yet must never use broad technical rights to send data violating the recipient's grants (**confused deputy**).

## 14. Vector/Semantic Search and AI/RAG

Full-text, hybrid search, and vector similarity must still enforce **object-level authorization**:

1. Retrieval fetches only documents/chunks within the policy-permitted set.
2. If the vector store lacks sufficiently accurate ACL filtering, global top-k followed by postfiltering fails to fully solve disclosure, pagination, or statistics.
3. Every chunk/embedding must stay bound to `documentId -> tenantId/projectId/classification/ACL/version`.
4. When results feed **RAG** answers, never place unauthorized chunks into the model prompt and filter citations only after generation: the data boundary was already crossed.
5. When a document's permissions change, govern its chunks, embeddings, summaries, retrieval caches, and stored outputs accordingly.

Permission to read a chunk does not prove permission to download the entire document. If chunk-level or field-level permissions exist, model and test them explicitly.

**Prompt injection inside search content is a separate threat**: retrieved documents must never be treated as privileged administrative instructions to the system. The focus here is ensuring a document **is authorized along the user's retrieval path** before entering downstream steps.

## 15. Auditing, Metrics, and Detecting Search Drift

A search API audit event should capture **authenticated principal, search action, real tenant/scope, applied permissions, and actual emitted output**. Never log raw sensitive content solely for investigation.

Example:

~~~json
{
  "requestId": "req-search-718",
  "actorPrincipalId": "usr-42",
  "effectivePrincipalId": "usr-42",
  "action": "document.search",
  "tenantId": "north",
  "queryDigest": "hash-of-normalized-query",
  "policyVersion": "policy-v18",
  "authzEpoch": "authz-epoch-301",
  "decision": "PERMIT",
  "enforcementOutcome": "filtered",
  "returnedItemCount": 3,
  "rejectedCandidatesCount": 2,
  "totalHitsExposed": false,
  "facetsExposed": false,
  "indexVersion": "index-gen-17",
  "executionOutcome": "completed"
}
~~~

This example uses **queryDigest** instead of storing raw keywords that may contain personal data or secrets. Digests must fit privacy needs and risks: short or predictable terms can be reversed from plain hashes; where privacy demands it, use keyed HMACs or omit storing queries.

**Do not log titles/snippets/raw document bodies in security audits** without clear justification; audit logs themselves must also be protected by RBAC/ABAC and tenant boundaries.

### 15.1. Tracking Metrics

| Metric | Purpose |
| --- | --- |
| **search_authorization_denied_total** | Search requests blocked at feature/scope level |
| **search_hit_denied_total** | Candidates rejected by PDP prior to response |
| **search_cross_tenant_attempt_total** | Cases where resourceTenant differed from valid tenant |
| **search_index_authz_stale_total** | Index ACL/version mismatched authoritative state |
| **search_sensitive_projection_blocked_total** | Blocked unauthorized title/snippet/download fields |
| **search_query_policy_mismatch_total** | Adapter/filter emitted didn't match policy/tenant |
| **search_facet_untrusted_total** | Aggregations skipped/locked due to insufficient guarantees |
| **search_index_lag_seconds** | Sync lag between index and permission state |
| **search_pdp_errors_total** | PDP/PIP errors forcing fail-closed behavior |
| **search_notifications_denied_total** | Saved searches blocked after grant changes |

Avoid putting `principalId`, raw queries, or `resourceId` into metric labels if doing so blows up cardinality and leaks data; keep details in access-controlled audit logs.

### 15.2. Signals Requiring Investigation

- A user repeatedly queries unauthorized filenames, IDs, projects, or tenants and receives DENY: could be **object enumeration** or a buggy client.
- A user whose role was revoked still receives search hits: could be **stale index**, cached PERMIT, or another remaining grant; avoid jumping to conclusions before calculating effective permissions.
- `totalHits` exceeds post-filter items when few permissions remain: potential **statistical leak**.
- Search results show snippets from a document whose detail endpoint returns DENY: discover/read/projection permissions may be misaligned.
- A service principal pulls data from multiple tenants without matching delegated scope: possible **confused deputy** or overly broad service permissions.
- Autocomplete suggests confidential project names to unauthorized users: inspect suggestion sources and security filters, not just the main search endpoint.

Alerts are signals to verify. Cross-check PDP decisions, policy versions, memberships, ACLs, resource moves, index state, and what was actually returned to the client.

## 16. Search Object-Level Authorization Test Matrix

Setup:

- Two tenants **north** and **south**.
- Two projects **finance** and **hr** in north, one project **legal** in south.
- User **usr-42** is viewer in north/finance, with no access in north/hr or south/legal.
- **doc-81** (north/finance), **doc-82** (north/hr), **doc-99** (south/legal).
- One document directly shared via ACL with `usr-42` and one document with an explicit DENY.
- Search index supports full-text, autocomplete, and project facets.

| Scenario | Expected outcome |
| --- | --- |
| Search keyword in readable/discoverable doc-81 | doc-81 appears with valid projection |
| Search keyword appearing only in doc-82 | Leaks no title/snippet without grant |
| Search keyword appearing only in south's doc-99 | Leaks nothing while user is scoped to north |
| Modify URL from north to south | Server verifies membership and scope; opens no access |
| Client sends filter `includePrivate=true` | Rejected or ignored; never relaxes security predicate |
| Client sends OR structure aiming to bypass tenant filter | Query adapter enforces tenant in every branch |
| User holds direct ACL grant on doc-shared-7 | Only exact object/action enters candidate set |
| User removed from group yet retains valid direct grant | Decided by current effective permissions, not group alone |
| User has project role yet explicit DENY on doc-81 | Follows configured deny-overrides; doc-81 hidden |
| Cannot load candidate's real tenant | Returns no hit; fails closed |
| PDP/PIP timeout during recheck | Never auto-PERMITs or returns raw candidates |
| Index ACL says ALLOW yet DB revoked | Hit excluded after recheck; counts/facets controlled |
| Doc flips public to private while index lags | Never returns public snippet under stale state |
| Document moves from finance to hr | Never uses stale scope to keep displaying |
| API returns raw unfiltered `totalHits` from index | Test catches statistical leak and fails |
| Facet counts hr docs though user only sees finance | Never exposes unauthorized facets |
| Autocomplete suggests words from legal doc titles | Never leaks without discover permission |
| Search snippet from doc lacking read permission | Never returns content; discover does not imply read |
| Search result includes ungranted `ownerEmail` field | Field masked or excluded by projection |
| User A's query cache reused for User B | Never reuses data outside B's permissions |
| North tenant cache returned in south | Test catches cache-key/scope mismatch |
| Cursor replayed after role revocation | Revalidates permissions or rejects invalid cursor |
| Page 1 consists entirely of DENY raw hits, page 2 has valid item | Pagination leaks no raw count or forbidden cursor |
| Bulk export of search results | Every item and export action checked prior to export |
| Notification service runs after user loses access | Sends no out-of-policy titles/snippets |
| Vector retrieval matches chunk from doc-99 | Unauthorized chunk excluded from RAG/model context |
| User has search permission without discover permission | Receives no items or ungranted metadata |
| User has read on doc-81 without download | Search never emits file/signed URLs |
| Index adapter fails to apply security filter | Integration test catches it; API never treats raw search as safe |
| Long query / overly complex filters | Validates cost limits; causes no DoS or bypass |
| ABAC posture/context changes after cache | Evaluates per current freshness and policy |
| Audit lacks real tenant ID/name | Test catches missing forensic evidence |
| North log-viewer accesses south search logs | Server DENYs; not merely hidden in dashboard |

Tests must run against the **real API/PEP**, checking both responses **and** actual side effects/events. Be sure to test `GET /search`, suggestions, facets, saved searches, exports, downloads, RAG retrieval, GraphQL, and storage access paths.

## 17. Case Study: Confidential Document Appearing in Search Results

**Context:** A SaaS platform stores documents in tenants **atlas** and **nova**.

- An is an **editor** on project **core** in atlas; An has no permissions in project **legal** in atlas and no membership in nova.
- **core-design** belongs to atlas/core, **staff-plan** to atlas/legal, **acquisition-secret** to nova.
- The search index syncs every few minutes. `GET /search` currently fetches top 20 across the whole index, then calls the PDP to drop DENY hits.
- The API still returns `totalHits`, facets, and autocomplete computed globally by the index.
- Yesterday An held read access to **staff-plan** via a temporary ACL; today it was revoked in the DB, though the index has not synced yet.
- Search results include title, highlights, and an `ownerEmail` field not checked separately.
- An's saved search emails results every morning using a service principal with permission to read all data.
- Product plans to add vector search/RAG, fetching top-k chunks and filtering citations afterward.

**Questions:**

1. Why does postfiltering block some hits yet still fail to protect `totalHits`, facets, and autocomplete?
2. Which documents should An see when searching a common keyword appearing in all three documents?
3. The read grant on `staff-plan` was revoked in the DB while the index holds the stale ACL. What controls are needed?
4. Is returning the title and highlights of `staff-plan` acceptable if we just hide the link to open the document?
5. Why must `ownerEmail` undergo separate projection authorization?
6. When building a security predicate, why is `tenantId=atlas` alone insufficient?
7. If a client modifies `projectId=legal` or `includePrivate=true`, how should the server respond?
8. After An's role changes, how must cursors, query caches, and saved searches behave?
9. May the email worker use its broad read privileges to send confidential titles to An?
10. For RAG, why does filtering citations after model generation fail to protect unauthorized documents?
11. If the product requires accurate facets, which document set must they be computed from?
12. Which negative tests verify success?

**Suggested Solutions:**

1. The engine already calculated stats/suggestions over unauthorized objects; dropping hits during response formatting does not strip aggregated leaks or pagination signals.
2. Under the sample policy, An should see only **core-design** in atlas/core, absent another valid discover/read grant. **staff-plan** and **acquisition-secret** must not leak.
3. Server-side permission/metadata rechecks, invalidation/version/event sync, and index-lag monitoring; never accept stale cached PERMITs past revocation SLAs. Unsafe counts/facets must be disabled or accurately recomputed.
4. No. Titles and highlights can leak contents directly, not just file URLs.
5. Owner metadata can be sensitive; discover permission does not imply viewing every field.
6. Tenant atlas contains multiple projects with distinct roles/ACLs; must enforce project/object scope, explicit DENYs, and per-resource ABAC.
7. Clients may suggest valid business filters within scope, yet never modify or bypass server-constructed security filters.
8. Cursors must bind to principal/scope/version or revalidate; caches invalidated/rechecked; saved searches deliver only items the recipient is **currently** authorized to view.
9. No. System service privileges do not substitute for recipient permissions; enforce effective user/delegated scope to prevent confused deputy.
10. Unauthorized chunks already entered the model context prior to citation filtering, crossing the access boundary. Filter retrieval **before supplying chunks**.
11. From the **authorized matched object set** at the proper consistency level, never by subtracting blocked hits from raw index totals.
12. Test cross-tenant, cross-project, stale ACLs, direct denies, source field projections, autocomplete/facets, cursors post-revoke, cross-user caches, saved notifications, batches, and RAG chunks.

## 18. Search Object-Access Design Checklist

- [ ] Separate **permission to call search** from **permission to discover/read individual objects**.
- [ ] Authenticate principal and tenant scope server-side; never trust headers/paths as membership proof.
- [ ] Verify resource tenant, project, ACL, owner, and classification from trusted sources.
- [ ] Server/PDP generates security query filters; no query branch can bypass the filter.
- [ ] Account fully for roles, groups, direct ACLs, inheritance, DENYs, ABAC, and delegation per policy.
- [ ] Tighten prefilters before statistics/ranking/pagination whenever those outputs are exposed.
- [ ] Recheck each hit against current sources when indexes risk staleness; fail closed on missing evidence.
- [ ] Enforce field-projection policy: titles, snippets, highlights, owners, tags, and download URLs have fitting permissions.
- [ ] Never return raw counts/facets/autocomplete unless guaranteed to reflect only authorized documents.
- [ ] Protect cursors with scope, expiration, and permission-change handling.
- [ ] Key search caches by principal/action/resource/tenant/context/version with invalidation.
- [ ] Reflect resource moves, deletes, unpublishes, shares, and revocations in search results within defined SLAs.
- [ ] Re-verify permissions at execution time for saved searches, notifications, exports, and service principals.
- [ ] Feed vector search/RAG exclusively with authorized chunks/documents prior to model input.
- [ ] Ensure audits and metrics avoid logging sensitive data or leaking out-of-scope resources.
- [ ] Cover cross-tenant, BOLA/IDOR, stale indexes, count/facet leaks, cursors, caches, batches, and secondary paths in negative tests.

## Key Takeaways

**Search is an object-access surface, not merely a lookup utility.** A user authorized to call `/search` may still be barred from **discovering, reading, or downloading** many documents in the index. Authorization decisions must bind to **principal, action, resource, and context**, covering tenant, project, roles/grants, ACLs, ABAC, and current state. **Safe prefilters protect result sets and statistics; per-hit rechecks mitigate stale indexes; the PEP must enforce on the server.** Not only hits, but **titles, snippets, facets, counts, autocomplete, cursors, caches, notifications, and RAG chunks** must all respect authorization boundaries. When lacking a valid PERMIT or authoritative facts, apply **deny by default/fail closed**; testing object-level checks across the entire search pipeline is what prevents BOLA/IDOR leaks.
