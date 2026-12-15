# Resource collections in authorization

A document management application exposes the **GET /api/documents** API to return a list of documents. An is validly logged in and permitted to read her own documents as well as some documents shared by colleagues. When An calls the list API, which documents should the system return?

The answer does not depend solely on whether An is allowed to call the API. The server must also determine **which member resources are permitted to appear in the result**, along with derived information such as total record counts, search suggestions, filters, page counts, and bulk export data. This is the central problem of **resource collections** in authorization.

In the **Resource (Supplement 2)** chapter, this lesson focuses on how to identify, protect, and query collections of resources. The overarching principle across the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module remains: **subject – action – resource – context**; authenticate identity first, then decide permissions using policies enforced on the server.

## 1. Learning objectives

After this lesson, you can:

1. Explain **resource collection** and distinguish a collection, a resource instance, a resource type, and a query result.
2. Distinguish **permission to perform an action on a collection** from **permission to view or operate on individual elements**.
3. Design list queries constrained by tenant, owner, sharing relationships, and resource attributes based on RBAC, ABAC, or object-level relationships.
4. Apply the same authorization scope across list, search, COUNT, pagination, aggregation, statistics, export, and bulk operations.
5. Identify vulnerabilities involving IDOR/BOLA, metadata leakage, overly broad queries, caching, search indexes, and post-pagination filtering.
6. Write test cases verifying access control over collections and each returned resource.

## 2. What is a resource collection?

A **resource collection** is a group of resources considered together under a scoping rule or a business operation. For example:

- The list of all documents belonging to a project.
- The list of customer orders within a tenant.
- Invoices awaiting approval that an employee is permitted to process.
- Document search results matching a title.
- A set of 100 records a user requests to export as CSV.
- A subset of resources selected for bulk deletion.

A collection may be represented by an endpoint, a database query, a search engine result, or a set of IDs. It does **not necessarily** have to be a separate object stored in the database.

| Concept | Example | Meaning for authorization |
|---|---|---|
| **Resource type** | Document | Object type and corresponding action catalog |
| **Resource instance** | Document D-101 | Specific object requiring owner, tenant, state, and permission checks |
| **Collection** | Documents in Project P-10 | Group of resources subject to a list/search/export/bulk operation |
| **Collection endpoint** | GET /api/projects/P-10/documents | API entry point; does not by itself prove permission on every element |
| **Collection result** | Page containing D-101, D-108 | Result **after applying** permitted scope, filter, sort, pagination |
| **Collection metadata** | total=8, nextCursor, status facets | Information that can also disclose resource existence |

There are two important perspectives:

1. **A collection is the target of an action**, such as **documents:list**, **invoices:export**, or **tasks:bulk_update**.
2. **Elements within the collection also have individual permissions**, such as **document:read:own**, **document:read:shared**, or **invoice:approve:tenant**.

Permission to call a list API does not implicitly mean permission to view every document. Similarly, having read access to D-101 does not automatically allow exporting the entire tenant into a ZIP file. System policies must clearly define both levels.

### A collection differs from an ordinary data array

A data array merely represents how results are formatted. A collection in authorization is bound to **scope and policy**: who may request which type of data, which elements are valid, which fields may be displayed, and which operations may be performed.

For instance, given the same data store, three users have three different visible collections:

- Regular user: documents they own or that are shared with them.
- Project administrator: documents belonging to managed projects, within specific permission bounds.
- Tenant administrator: documents within their tenant, subject to policy exceptions.

Calling the same **GET /api/documents**, results can differ because **subject and context differ**, even when the client sends identical filters.

## 3. A two-gate authorization decision problem

Suppose An (U-17) belongs to tenant **T-ALPHA**, holding **documents:list** and **document:read:own**. Additionally, An is shared certain documents via **document:read:shared**.

A policy can establish two gates:

**Gate 1 – Permission on the collection:** Is An permitted to use the document listing feature? This gate evaluates **action=documents:list**, collection type, and tenant scope.

**Gate 2 – Permission on each element:** For each Document D, is An permitted to read the information the endpoint will display? This gate evaluates **action=document:read**, owner/tenant/sharing, and attributes of D.

| State | List permission | Permission to read D-101 | Outcome |
|---|---|---|---|
| A | No | Yes | List endpoint is denied per policy |
| B | Yes | Yes | D-101 can appear in the collection |
| C | Yes | No | D-101 does not appear in results or data is restricted per policy |
| D | No | No | Endpoint is denied |

In some products, permission to view a **summary** and permission to view **full content** are separated. In that case, a list endpoint might allow showing the public title of a document whose full content is still blocked by the detail endpoint. This is an **intentional policy** (e.g., **document:preview**) rather than an implicit exception. Clearly document which fields may be displayed and to whom.

### Set-based representation

Let:

- **D** be the set of all documents.
- **s** be the caller's authenticated principal.
- **c** be the access context (tenant, environment, active permissions).
- **P(s, read, d, c)** be the decision “s is allowed to read d in c”.
- **F(d, q)** be the valid search filter condition requested by the user.

The listable set of documents can be written as:

\[
C_{\mathrm{visible}}(s,c,q)
=
\{d \in D \mid
\operatorname{TenantAllowed}(s,d,c)
\land P(s,\mathrm{read},d,c)
\land F(d,q)
\}
\]

The prerequisite is that policy already permits **s** to perform the **list** action. Otherwise, the API rejects the request rather than returning a default list.

Only after determining **C_visible** does the system sort, paginate, and compute metadata for that result set.

**Correct logical order:**

> Authenticate → check collection action permission → establish permitted resource scope → apply filters → compute permitted results → sort/paginate → filter fields and return response.

Steps may be optimized or executed together inside the database, but **authorization semantics must remain equivalent**.

## 4. Multi-tenant example: the visible set

A system has two tenants **T-ALPHA** and **T-BETA**. Documents are as follows:

| Document | Tenant | Owner | Project | Visibility | Status |
|---|---|---|---|---|---|
| D-101 | T-ALPHA | An (U-17) | P-10 | private | draft |
| D-102 | T-ALPHA | Binh (U-29) | P-10 | private | approved |
| D-103 | T-ALPHA | Binh (U-29) | P-10 | project | draft |
| D-104 | T-ALPHA | Chi (U-34) | P-20 | private | draft |
| D-201 | T-BETA | Dung (U-70) | P-90 | project | approved |

Assumptions:

- An belongs to T-ALPHA and is a member of Project P-10.
- An holds **documents:list**, **document:read:own**, **document:read:project**, and **document:read:shared**.
- D-102 is shared directly with An; D-103 is readable by P-10 members.
- D-104 is not shared with An and resides in another project.
- All permissions above apply only within T-ALPHA.

When An calls **GET /api/documents**, the visible document set under the example policy is:

| Document | Included in collection? | Reason |
|---|---|---|
| D-101 | Yes | An is owner, holds read:own |
| D-102 | Yes | Directly shared and holds read:shared |
| D-103 | Yes | An is a P-10 member, document allows project reads |
| D-104 | No | Not owned, not shared, insufficient project access |
| D-201 | No | Belongs to another tenant |

Thus, An's logical collection has three documents: **D-101, D-102, D-103**. If the client filters **status=draft**, the result narrows to **D-101 and D-103**. If a page has **pageSize=1**, the API returns one document per page, while the **visible total** for the current filter remains two.

This highlights the distinction between:

- **Permitted collection:** three documents before applying business filters.
- **Filter-matched collection:** two draft documents.
- **Result page:** one document per sort order and page limit.

**Do not use** the total count of the entire tenant or entire database as metadata for An's page, unless the product has an explicit policy permitting disclosure of that number.

## 5. Resource collections under RBAC, ABAC, and relationships

Multiple authorization mechanisms can combine to construct the permitted set.

| Mechanism | Inputs | Example impact on collection |
|---|---|---|
| **RBAC** | Subject's roles/permissions | Holds **documents:list**; holds **document:read:own**, **read:tenant** |
| **ABAC** | Subject, resource, action, context attributes | Sees only **classification=internal** documents when eligible |
| **Relationship checks** | Owner, project membership, shares | Sees owned or shared documents |
| **Tenant scoping** | Subject's and resource's tenants | Never returns documents from other tenants |
| **Action-specific policy** | List, search, export, delete, approve | Having list permission does not imply bulk delete/export permission |

For large datasets, avoid solving this by fetching all records and calling **canReadDocument** one by one to discard unauthorized rows in application code. That approach wastes resources and breaks pagination. Instead, policy conditions can be **translated into query predicates** on the server while preserving identical semantics to detail-API permission checks.

A vital principle: **every attribute source used for authorization decisions must be trusted**. `tenantId`, `ownerId`, membership, classification, and permissions must never be taken unchecked from request bodies or headers. Clients may only propose business filters within already-permitted scope.

## 6. Secure collection API flow

~~~mermaid
flowchart TD
    A["GET /api/documents?status=draft"] --> B{"AuthN: valid token/session?"}
    B -- "No" --> C["401: authentication required"]
    B -- "Yes" --> D["Build verified principal and tenant"]
    D --> E{"Has documents:list permission?"}
    E -- "No" --> F["403: collection denied"]
    E -- "Yes" --> G["Normalize filter, sort, limit/cursor"]
    G --> H["Query data with tenant + per-item policy"]
    H --> I["Apply business filters"]
    I --> J["Sort and paginate within permitted set"]
    J --> K["Filter sensitive fields per policy"]
    K --> L["Return items, nextCursor, and permitted metadata"]
~~~

**There is no single implementation pattern.** In practice, tenant conditions, item policies, filters, and sorting are often combined into one SQL query or search query. What is mandatory is **never including any unauthorized record in results or exposed metadata**.

Two policy groups can be separated:

1. **Collection operation policy:** is the list/search/export/bulk action permitted?
2. **Item visibility/action policy:** can each element be read, edited, or exported?

Depending on business rules, a list API may use **document:preview** rather than **document:read**. If using a preview permission, explicitly define allowed returned fields, detail access behavior, and effects on count/search.

## 7. Pushing authorization conditions down to database queries

Suppose the server has authenticated An's principal and verified active tenant standing. Query variables such as **:tenant_id**, **:user_id**, **:can_read_own**, **:can_read_shared**, **:can_read_project**, and **:can_read_tenant** are derived by the server from principal and policy; clients must never supply these permission variables.

### 7.1. Illustrative SQL

~~~sql
-- The documents:list permission is checked on the server before invoking SQL.
-- This is PostgreSQL-style SQL using safe bound parameters.
WITH visible_documents AS (
  SELECT d.id, d.tenant_id, d.project_id, d.owner_id,
         d.title, d.status, d.created_at
  FROM documents AS d
  WHERE d.tenant_id = :tenant_id
    AND d.deleted_at IS NULL
    AND (
      :can_read_tenant = TRUE
      OR (:can_read_own = TRUE AND d.owner_id = :user_id)
      OR (
        :can_read_shared = TRUE
        AND EXISTS (
          SELECT 1
          FROM document_shares AS s
          WHERE s.tenant_id = d.tenant_id
            AND s.document_id = d.id
            AND s.user_id = :user_id
            AND s.can_read = TRUE
        )
      )
      OR (
        :can_read_project = TRUE
        AND d.visibility = 'project'
        AND EXISTS (
          SELECT 1
          FROM project_members AS m
          WHERE m.tenant_id = d.tenant_id
            AND m.project_id = d.project_id
            AND m.user_id = :user_id
            AND m.active = TRUE
        )
      )
    )
),
filtered_documents AS (
  SELECT *
  FROM visible_documents
  WHERE (:status_filter IS NULL OR status = :status_filter)
    AND (:project_filter IS NULL OR project_id = :project_filter)
)
SELECT id, title, status, created_at
FROM filtered_documents
ORDER BY created_at DESC, id DESC
LIMIT :page_limit;
~~~

Key points to note:

- **`tenant_id` is constrained before the OR branches**, preventing a sharing or tenant-permission branch from accidentally reading data from another organization.
- Each permission branch has complete conditions; for instance, **read:shared** requires an active share record.
- **EXISTS** is used for relationship checks, avoiding duplicating document rows when multiple membership/share rows exist.
- **:status_filter** and **:project_filter** are merely additional filters and cannot “expand” the authorized set.
- **ORDER BY** adds ID as a tie-breaker so ordering stays deterministic when `created_at` values match.
- Select only the fields needed for return. If returning confidential fields, enforce appropriate field-level policies.
- For large collections, **LIMIT** should pair with pagination/cursors and a server-enforced page size cap.

This is SQL illustrating the authorization mechanism, **not a complete policy specification**. If the system includes classified documents, inherited rights, project states, or expired shares, add corresponding conditions from authoritative policy data sources. Checks across detail and collection APIs must agree.

### 7.2. Count must also use the exact same permitted set

If the API returns total counts, COUNT must apply **the exact same `visible_documents` and filters**:

~~~sql
WITH visible_documents AS (
  SELECT d.id, d.status
  FROM documents AS d
  WHERE d.tenant_id = :tenant_id
    AND d.deleted_at IS NULL
    AND (
      :can_read_tenant = TRUE
      OR (:can_read_own = TRUE AND d.owner_id = :user_id)
      OR (
        :can_read_shared = TRUE
        AND EXISTS (
          SELECT 1
          FROM document_shares AS s
          WHERE s.tenant_id = d.tenant_id
            AND s.document_id = d.id
            AND s.user_id = :user_id
            AND s.can_read = TRUE
        )
      )
      OR (
        :can_read_project = TRUE
        AND d.visibility = 'project'
        AND EXISTS (
          SELECT 1
          FROM project_members AS m
          WHERE m.tenant_id = d.tenant_id
            AND m.project_id = d.project_id
            AND m.user_id = :user_id
            AND m.active = TRUE
        )
      )
    )
)
SELECT COUNT(*) AS visible_total
FROM visible_documents
WHERE (:status_filter IS NULL OR status = :status_filter);
~~~

The COUNT example repeats the tenant scope and permission branches of the list example; in production, **use a shared query expression or predicate builder helper** to avoid duplicating and drifting between **list**, **count**, and other filters. If the list API also accepts `project_filter`, COUNT must apply that filter as well.

When two queries run at different times, the total and page items may briefly diverge because documents or permissions changed. If strong consistency is needed, consider running within the same appropriate snapshot/transaction; otherwise, document the API's consistency guarantees. **Never resolve discrepancies by falling back to an unfiltered COUNT.**

### 7.3. Avoid building SQL strings from client input

Search, sort, and filter values may contain special characters or unsupported field names. Use **parameterized queries** and **allowlists** for sort/filter fields. Column names and sort directions typically cannot be bound like scalar values, so they must be mapped from permitted choices rather than concatenated directly from client input.

Example:

~~~ts
const allowedSorts = {
  newest: "created_at DESC, id DESC",
  oldest: "created_at ASC, id ASC",
  title: "title ASC, id ASC",
} as const;

type SortKey = keyof typeof allowedSorts;

function parseSort(raw: unknown): SortKey {
  if (raw === "oldest" || raw === "title") return raw;
  return "newest";
}

// Only interpolate an allowlisted constant; all filter values
// still enter the query via DB library bindings.
const orderBySql = allowedSorts[parseSort(req.query.sort)];
~~~

Allowing sorting on a sensitive field the user is not permitted to know can also leak information via result ordering. Evaluate policies **for fields used in search, sort, and filter**, not only returned fields.

## 8. TypeScript API example: safe list

The following example assumes:

- **requireAuthentication** has validated the token/session and built a trusted principal.
- **activeTenantId** has had membership verified by the server.
- The repository receives a **visible scope** from the server and applies policy to the actual query. Operations like **findVisibleDocuments** are descriptive interfaces that must be implemented consistently with the SQL above.
- **documents:list** is the functional permission to list, while read permissions determine which records may appear.

~~~ts
type DocumentPrincipal = {
  userId: string;
  activeTenantId: string;
  permissions: ReadonlySet<string>;
};

type DocumentListItem = {
  id: string;
  title: string;
  status: string;
  createdAt: string;
};

type VisibleScope = {
  userId: string;
  tenantId: string;
  readOwn: boolean;
  readShared: boolean;
  readProject: boolean;
  readTenant: boolean;
};

function visibleScopeFor(subject: DocumentPrincipal): VisibleScope {
  return {
    userId: subject.userId,
    tenantId: subject.activeTenantId,
    readOwn: subject.permissions.has("document:read:own"),
    readShared: subject.permissions.has("document:read:shared"),
    readProject: subject.permissions.has("document:read:project"),
    readTenant: subject.permissions.has("document:read:tenant"),
  };
}

app.get("/api/documents", requireAuthentication, async (req, res) => {
  const subject = req.principal as DocumentPrincipal;

  // First gate: is the list operation permitted?
  if (!subject.permissions.has("documents:list")) {
    return res.sendStatus(403);
  }

  // Accept only filters defined in the API specification.
  const status = req.query.status;
  if (
    status !== undefined &&
    status !== "draft" &&
    status !== "approved"
  ) {
    return res.status(400).json({ error: "Invalid status filter" });
  }

  const rawLimit = Number(req.query.limit ?? 20);
  if (!Number.isInteger(rawLimit) || rawLimit < 1 || rawLimit > 100) {
    return res.status(400).json({ error: "Invalid page size" });
  }

  // Second gate: repository must filter by item-level permissions
  // BEFORE sorting and paginating.
  const page = await documentsRepository.findVisibleDocuments({
    scope: visibleScopeFor(subject),
    statusFilter: status as "draft" | "approved" | undefined,
    limit: rawLimit,
    cursor: validateAndBindCursor(req.query.cursor, subject),
  });

  // DTO includes only fields permitted to be disclosed in list.
  const items: DocumentListItem[] = page.rows.map((doc) => ({
    id: doc.id,
    title: doc.title,
    status: doc.status,
    createdAt: doc.createdAt,
  }));

  return res.json({
    items,
    nextCursor: page.nextCursor,
  });
});
~~~

**Note:** **validateAndBindCursor** is a conceptual function: a real implementation must validate format and, if the cursor contains sensitive/privileged info or state, protect integrity and bind it to the appropriate principal/tenant/filter. **A cursor is not an access grant**; the repository must still evaluate current policy on every request.

If the API includes total count, add **visibleTotal** computed on **the exact same scope and filters**. If field-level controls are needed, such as hiding titles when confidential, the DTO and query predicates must enforce that field's policy.

### Why is filtering after pagination error-prone?

Suppose a chronologically ordered table has 10 documents; An is permitted to view only the 3rd and 9th documents. If the system:

1. Fetches the first 5 documents using **LIMIT 5**.
2. Discards unauthorized documents afterward.

The first page ends up with only one document; the second page might also contain only one. Totals, page counts, and cursors will not represent the set An is permitted to view. Worse, the server may leak **the number of filtered records** via messages or metadata.

Better yet, **construct the permitted set first**, then paginate over that set. For search engines or policy services that cannot push every condition into one query, design a consistent filtering/cursor mechanism and limit metadata exposure instead of returning unchecked page metadata.

## 9. Search, statistics, and pagination are also governed by policy

A list API has auxiliary features, each of which can become an **information leakage channel**.

### 9.1. Search and autocomplete

Search results often include **snippets**, **highlights**, titles, URLs, tags, and descriptions. These fields may contain sensitive data. Search indexes must be filtered by policies equivalent to the primary data source; never return suggestions for documents in other tenants or unshared documents.

If permissions or ownership change while the search index lags behind, revoked documents may still appear. The system should re-verify permissions against trusted sources before disclosing sensitive data or employ appropriate synchronization/blocking mechanisms.

### 9.2. COUNT, facets, and summary charts

Metadata such as **total=125**, **draft=27**, and **classification=secret: 4** can reveal the existence or distribution of documents a user has no right to view. Counts, facets, groupings, and charts must come from **the authorized set**.

If a product allows aggregate statistics beyond row-level read rights, define a dedicated **analytics permission** and policies governing granularity, minimum display thresholds, or appropriate disclosure-reduction techniques. Never treat statistics as public data by default.

### 9.3. Offset and cursor pagination

| Pagination method | Strengths | Authorization considerations |
|---|---|---|
| Offset + LIMIT | Simple for small pages | Pages can shift as data changes; filter permissions before OFFSET |
| Cursor/keyset | Usually efficient for large datasets and stable ordering | Cursor must be bound to scope; never replaces current permission checks |
| Snapshot-based | Provides consistent lists over a data snapshot | Must define behavior when permissions are revoked between pages |

**Cursors must not contain readable sensitive data** if responses or public URLs can be shared. Signing a cursor against tampering is not encryption; encrypt when contents require confidentiality. Even with a signed cursor, subsequent requests must still authenticate and authorize.

### 9.4. Sort, filter, and resource existence

Even when columns like **salary** or **confidentialityLevel** are omitted from output, allowing sorting or filtering by those columns can reveal correlations or existence of data. Expose only filters/sorts explicitly defined for the role and collection type. When filtering by resource IDs, check permissions on matched objects and avoid differing error responses that enable probing out-of-scope IDs.

### 9.5. Caching and derived data

Keying a response cache solely by **/api/documents?status=draft** can cause An's results to be served to Binh. Caches must be partitioned by **principal, tenant, permission scope, and filter**, or designed to ensure users never receive each other's data. Account for invalidation when membership/permissions change, and never let internal caches bypass authorization checks.

Search indexes, materialized views, aggregated reports, and CDNs are also **derived data sources**. These copies must preserve tenant boundaries and permission policies, especially when permission updates lag behind content updates.

## 10. Exports and bulk operations: acting on a collection

Not only **GET** requires authorization. Collections also appear in exports, imports, bulk approvals, bulk deletions, and conditional operations.

### 10.1. Export is an action with its own permission

**GET /api/documents** displays a list, whereas **POST /api/documents/export** may generate a file containing thousands of rows and additional columns. Evaluate all of the following together:

- Does the caller hold the **documents:export** permission?
- Which set of documents may be exported? Is it the readable set or a stricter subset?
- Which fields may be exported?
- Are there constraints by tenant, project, time range, or sensitivity?
- Does a background job continue enforcing policy if permissions or membership change?
- Where is the export file stored, who may download it, and how long does the download link live?

Never reuse an **all_documents** query for export simply because the list endpoint is filtered. Export workers must also be authorized per job, tenant, and permitted document set.

### 10.2. Bulk update/delete: check every item

Suppose a client sends:

~~~json
{
  "documentIds": ["D-101", "D-102", "D-201"],
  "action": "archive"
}
~~~

The server must:

1. Authenticate the subject and verify the **documents:bulk_archive** permission.
2. Look up the IDs within the verified tenant scope; never trust a client-supplied `tenantId`.
3. Evaluate **document:archive** permission on **each document**, considering status and ownership relationships.
4. Determine business semantics: **all-or-nothing** (reject the entire batch if one item is invalid) or **partial success** (process only permitted items).
5. Avoid detailed error messages that leak the existence of out-of-scope documents; record sufficient audit entries for traceability within protected bounds.

For sensitive operations, an **all-or-nothing** model inside a transaction is often easier to reason about and prevents partial updates, though not always suitable. Whichever model is chosen, the final outcome must never modify or export unauthorized data.

### 10.3. State and concurrency conditions

A bulk task can take time. During processing, ownership, permissions, or resource states may change. Checking at listing time and executing later without re-evaluating can cause **TOCTOU**.

When writing data, check essential conditions close to the update (within a transaction or an UPDATE statement constrained by permission/state). For async jobs, define policies at job creation time and execution time; never let a worker's valid service token substitute for the job's business authorization.

## 11. Policy architecture for collections

A small system may enforce permissions using service functions. Larger systems may use a policy engine or database-layer permissions. All choices must maintain consistent semantics.

| Enforcement point | Role | Risk if poorly designed |
|---|---|---|
| Middleware/API | Authenticate, check list/export permissions, validate parameters | Blocks one endpoint while leaking via another API path |
| Application service | Parse action, construct permission scope, evaluate policy | Services duplicate predicates and gradually drift apart |
| Query/repository | Inject tenant, owner, relationship, ABAC filters into queries | Forgetting conditions in a count/export/search query |
| Database Row-Level Security (RLS) | Can add a row-level protection layer | Wrong session context or RLS bypass leads to wrong scope |
| Search/index/cache | Return evaluated results or re-check permissions | Stale data/permissions still leak through index or cache |
| Background worker | Execute export/bulk per authorized job | Worker holds broad credentials and accepts arbitrary IDs |

**RLS** (when supported by the DBMS) can reinforce row-level protection, but requires careful design for passing principal/tenant into session context, assigning database roles, and handling paths that might bypass it. RLS does not by itself resolve full business policies, field-level permissions, tokens, or API-level authorization.

If using the **PEP/PDP** model:

- **PEP (Policy Enforcement Point)** ensures queries/APIs execute only what is permitted.
- **PDP (Policy Decision Point)** decides allow/deny and may return a **data scope/filter** to apply to the collection.
- **Policy/attribute source** stores roles, permissions, memberships, sharing relations, and relevant attributes.

A PDP returning merely **“allow documents:list”** is insufficient when the caller may view only a subset. The system must enforce **item visibility** per resource or an **equivalent predicate** at the query layer.

## 12. Common mistakes to spot

### Mistake A: Allowing list means allowing reading everything

~~~ts
// WRONG: Checks list permission but returns all tenant documents.
if (subject.permissions.has("documents:list")) {
  return res.json(await db.documents.findMany({
    where: { tenantId: subject.activeTenantId }
  }));
}
~~~

Someone permitted to list their own documents can view colleagues' documents. **documents:list** is only a functional gate; the document set must be filtered according to appropriate read policies.

### Mistake B: Protecting detail while forgetting list and count

**GET /documents/D-102** returns 403, yet **GET /documents** still returns D-102 or **GET /documents/count** exposes the existence of D-102. Different endpoints must share the same visibility scope.

### Mistake C: Filtering permissions on the frontend

The server returns all data to the client, and the frontend hides unauthorized rows. Users can still inspect the data in the network tab, devtools, or by calling the API directly. **Authorization must be enforced on the server.**

### Mistake D: Filtering after LIMIT/OFFSET

Selecting a page from an unauthorized set and removing unauthorized rows leads to inconsistent empty pages, broken cursors, skewed counts, and metadata leakage risks. Apply policy semantically prior to pagination.

### Mistake E: Mixing tenants inside an OR clause

~~~sql
-- WRONG: second OR branch is not constrained by tenant.
WHERE (d.tenant_id = :tenant_id AND d.owner_id = :user_id)
   OR d.visibility = 'project'
~~~

The tenant condition must apply to **all granting branches**, such as wrapping the entire OR expression or placing the tenant constraint outside it.

### Mistake F: Counting everything while the list is filtered

The API returns the right **items**, yet **total** equals all tenant records and facets show “secret: 3” for documents the user has no right to read. Metadata is also sensitive data and needs corresponding policies.

### Mistake G: Caching without identity scope

If a response cache is shared across all callers of the same URL, another tenant or user may receive data filtered for a previous subject's permissions. Verify cache partitioning, permission validity, and invalidation when policies change.

### Mistake H: Expanding the set from client-sent filters

The client appends **tenantId=T-BETA**, **includeArchived=true**, **ownerId=U-29**, or **includeAll=true**. These are filter requests, not authorization evidence. The server must constrain by principal and policy, ignoring or rejecting invalid parameters.

## 13. Testing collections across subject, action, resource, and context

Use the example data from section 4. Tests should create fixtures with **two users in the same tenant, one user in another tenant, multiple owners, sharing relationships, different roles, and varying resource states**.

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Calling GET /documents without session/token | Authentication rejected, typically 401 |
| 2 | An has read:own but lacks documents:list | List endpoint denied |
| 3 | An has documents:list + read:own | Only documents owned by An appear if no other grants exist |
| 4 | An has shared permission and D-102 is shared | D-102 appears in collection |
| 5 | Revoke share on D-102 | D-102 disappears per permission-validity policy |
| 6 | An has read:project and active P-10 membership | Project-visible documents of P-10 can appear |
| 7 | Remove P-10 membership | No longer sees documents relying solely on project access |
| 8 | An tries to retrieve D-201 of T-BETA | Unauthorized data/metadata is not visible |
| 9 | Admin of T-ALPHA with read:tenant | Only documents in T-ALPHA per policy |
| 10 | An filters status=draft | Only draft documents An is allowed to read |
| 11 | An filters project=P-20 | D-104 is absent if An lacks read permission on it |
| 12 | Search by title matching hidden document | Does not return forbidden title, snippet, or suggestion |
| 13 | COUNT / facets | Counts only permitted set and matching filters |
| 14 | Sort by unauthorized field | Rejected or unsupported; does not leak sensitive ordering |
| 15 | pageSize=1 with multiple hidden records | Every page/cursor traverses permitted set, skipping hidden records |
| 16 | Cursor taken from another tenant/user | Does not expand rights or return others' data |
| 17 | Permissions change between two pages | Next page obeys current permissions or designed snapshot contract |
| 18 | Two users call same URL with caching enabled | Results are never mixed across principals/tenants |
| 19 | GET detail using an ID from list | Content read permission aligns with defined list/preview permission type |
| 20 | Sensitive fields in collection | Only permitted fields appear in items/snippets |
| 21 | An has list permission but lacks export permission | Export denied |
| 22 | Export permitted, includes out-of-tenant ID | Export file contains no out-of-scope data |
| 23 | Bulk archive containing D-101 and D-201 | D-201 is not updated; outcome matches atomic/partial model |
| 24 | Bulk operation when status or owner changes | Does not write based on stale permissions/states |
| 25 | REST list is safe while GraphQL/search index lacks filtering | Alternative access paths must enforce the same scope |
| 26 | Permission/membership revoked | Queries, caches, and workers stop exposing unauthorized data |

Tests should verify **HTTP status codes, payloads, counts, ordering, fields, export files, database state, and audit logs**. An API returning 403 after already writing changes or exporting data before blocking is still a bug.

### Decision-table test example

~~~text
principal      action           scope        expected visible IDs
U-17           documents:list   own only     [D-101]
U-17           documents:list   own+shared   [D-101, D-102]
U-17           documents:list   +project     [D-101, D-102, D-103]
U-17           documents:list   tenant T-B   []
admin-T-ALPHA  documents:list   tenant       [D-101, D-102, D-103, D-104]
~~~

This is an example in a hypothetical model, not a default role configuration. For each row, add tests for **COUNT, search, page/cursor, export, and detail** to catch discrepancies across access paths.

## 14. Auditing and observing collection decisions

For collections, logging every single element can be expensive or leak object identities. Design auditing according to action sensitivity and investigation needs.

Useful audit information typically includes:

- **Subject/principal:** authenticated user or workload.
- **Action:** documents:list, documents:search, documents:export, or documents:bulk_delete.
- **Resource scope:** collection type, tenant, normalized project/filters; never trust raw input.
- **Decision:** allow/deny and appropriate reason or policyVersion.
- **Result summary:** number of returned or affected elements when appropriate; avoid logging confidential data contents.
- **Request ID / job ID:** correlates API queries, workers, storage, and auditing systems.

Example:

~~~json
{
  "principalId": "U-17",
  "action": "documents:list",
  "resourceType": "DocumentCollection",
  "tenantId": "T-ALPHA",
  "filter": { "status": "draft" },
  "decision": "ALLOW",
  "returnedItems": 2,
  "policyVersion": "v7",
  "requestId": "req-21c"
}
~~~

Auditing **does not replace** server-side filtering and blocking. Logs also require their own read permissions and retention policies; do not log access tokens, passwords, or unnecessary document contents.

## 15. Scenario exercise

A company builds an “All documents I can view” page. The backend implements:

1. Authenticate the user.
2. Query **SELECT * FROM documents WHERE tenant_id = :tenantId ORDER BY created_at DESC LIMIT 20**.
3. Call **canReadDocument** on the 20 selected rows, discarding unauthorized rows.
4. Return **total** equal to the tenant's total document count.
5. Allow CSV download from another endpoint using the query in step 2 directly without **LIMIT**.

**Task:** Identify at least five bugs or risks and propose fixes.

**Suggested answers:**

1. Missing separate check for **documents:list** permission if required by policy.
2. Filtering permissions after LIMIT produces underfilled pages and cursors/offsets that do not reflect the permitted collection.
3. Tenant-wide COUNT can expose the scale of documents the user cannot view.
4. CSV export fails to enforce export permission or per-document permissions.
5. **SELECT \*** may fetch and inadvertently return/log sensitive fields.
6. If `tenantId` comes directly from the client, cross-tenant access is possible.
7. Search/sort/cache across the app may repeat the bug if they do not share a common data scope.

**Remediation:** Authenticate and check collection permission; construct a **visibility predicate** from trusted principal and policy; query the exact tenant and per-document permissions; apply filters, sort, pagination, and count over the authorized set; filter response fields; protect exports with dedicated policy; run decision-table tests and verify actual data.

## 16. Checklist for implementing resource collections

- [ ] Define collection actions (list/search/export/bulk), resource type, and tenant scope.
- [ ] Distinguish collection invocation permission from per-element view/operation permissions.
- [ ] Use principal, membership, owner, and policies solely from server-verified sources.
- [ ] Ensure every visibility OR/EXISTS branch preserves the tenant boundary.
- [ ] Apply policy filtering semantically before sort/pagination.
- [ ] Ensure COUNT, facets, search, sort, autocomplete, and exports obey the proper scope.
- [ ] Hide sensitive fields so they do not leak via snippets or metadata.
- [ ] Ensure caches, indexes, background jobs, and alternative APIs do not broaden permissions.
- [ ] Verify each resource in bulk operations and handle concurrent mutations.
- [ ] Include tests for same-tenant users, cross-tenant users, different roles, revoked rights, and metadata cases.
- [ ] Ensure audits support investigation without logging sensitive contents/credentials.

## Key takeaways

**A resource collection is a group of resources acted upon by an operation such as list, search, export, or bulk update.** Collection authorization has **two layers**: checking permission to perform the action on the set, and constraining **each member resource** by subject, action, tenant, relationships, and context. This scope must be enforced on the server consistently across **items, count, search, filter, sort, pagination, export, cache, and background jobs**. An authenticated endpoint or having **list** permission does not mean the user may view every element in the collection.
