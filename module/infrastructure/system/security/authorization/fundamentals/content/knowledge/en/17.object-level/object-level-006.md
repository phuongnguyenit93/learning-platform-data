# IDOR and BOLA: Detecting and Preventing Unauthorized Object-Level Access

A validly authenticated user opens their document in a document management app via **GET /api/documents/D-101**. When they replace **D-101** with **D-102**, the API returns a colleague's document even though it was never shared with the caller. In a multi-tenant system, changing an ID can even expose another customer's document. This is a classic case of **IDOR (Insecure Direct Object Reference)** and **BOLA (Broken Object Level Authorization)**.

Key point: **correctly authenticating the caller does not mean they may access every object they specify**. The API must verify permissions for **subject**, **action**, **specific resource**, and **context**, including tenant boundaries, ownership, sharing, project membership, state, and prohibiting policies.

This lesson belongs to the **Object-level** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It connects IDOR/BOLA flaws with RBAC, ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and testing access paths.

> All IDs, tenants, principals, endpoints, and credentials in this lesson are illustrative examples for learning and testing on authorized systems. Never tamper with IDs or probe someone else's API without explicit authorization.

## 1. Learning Objectives

After this lesson, you can:

1. Explain IDOR, BOLA, and their relationship; never equate successful login with successful authorization.
2. Identify object references in URLs, queries, request bodies, GraphQL, file paths, exports, queues, and internal APIs.
3. Distinguish BOLA from function-level authorization flaws and property-level authorization flaws.
4. Design **subject – action – resource – context** decisions for each object and tenant.
5. Apply scoped RBAC combined with ABAC/owner/ACL/relationships to restrict permitted objects.
6. Build APIs and SQL queries that neither expose nor modify out-of-scope resources.
7. Handle list, search, count, export, bulk operations, and background workers under consistent object policies.
8. Detect risks from TOCTOU, cached revoked permissions, PDP/PIP failures, and overly broad service accounts.
9. Build a BOLA test matrix verifying HTTP responses, data, side effects, and audits.

## 2. What Are IDOR and BOLA?

### 2.1. IDOR — Insecure Direct Object Reference

**IDOR** describes a situation where an application exposes or accepts a **direct reference to an object** (such as a document ID, filename, or order code) and uses that reference **without sufficiently verifying whether the caller may operate on that object**.

Example:

~~~http
GET /api/documents/D-101 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_OF_U17>
~~~

U-17 is allowed to read D-101. If simply changing the ID to D-102 causes the API to return D-102 even though U-17 lacks access, the endpoint has an object-level authorization flaw. **The flaw is not that the URL contains an ID**; the flaw is that the application treats having the ID as sufficient for access.

### 2.2. BOLA — Broken Object Level Authorization

**BOLA** is a flaw where a system **fails to enforce or incorrectly enforces object-level authorization checks**. An API may authenticate the caller and check a general permission like **document:read**, yet still fail to verify whether that permission applies to **Document D-102 specifically**.

BOLA does not require sequential or guessable IDs. An object may be referenced via UUID, slug, composite key, file key, nested object ID, an order code sent in JSON, or an ID in GraphQL.

**Relationship between the two terms:** IDOR is typically a manifestation of an object-level authorization flaw, whereas BOLA is the broader view of **missing or broken authorization decisions on objects**. In API security literature, BOLA commonly names the **Broken Object Level Authorization** risk class; IDOR emphasizes the direct object reference path that can be altered or misused.

### 2.3. Why Not Call Every Authorization Bug IDOR?

If a regular user can invoke an administrative endpoint **POST /admin/roles** because the API only checks login, that is primarily a **function-level authorization** flaw. If a user may read a document yet the API also returns an **internal_secret** field they must not see, that is a **property/field-level authorization** flaw. If a user swaps `documentId` to read someone else's document, that is an **object-level** flaw.

In practice these flaws can overlap; distinguishing them helps fix the right layer.

## 3. Why Login, Roles, and Hard-to-Guess IDs Are Not Enough

Common flawed arguments:

- "The user is logged in, so `GET /documents/:id` can return data."
- "The user has the Editor role, so they can UPDATE any document."
- "The ID is a random UUID; others cannot guess it."
- "The frontend doesn't show links to other people's documents."
- "Only our mobile app calls this endpoint."
- "The database has a primary key, so lookup by ID is safe."

None of these six arguments replaces checking permissions **on the real object**.

Hard-to-guess UUIDs may reduce sequential guessing, yet IDs can leak via logs, emails, links, exports, browser history, notifications, or shared content. Once an ID is known, the API must still reject unauthorized requests. **Obscurity is defense in depth, not authorization.**

### 3.1. Authentication Differs from Authorization

- **Authentication (AuthN):** Is this U-17 or a trusted workload?
- **Authorization (AuthZ):** Is U-17 allowed to perform **document:read** on **D-102** in the current tenant?

A valid token proves only AuthN and claims issued under a contract. Roles inside a token may also have been revoked or assigned in another tenant. A claim like **role=Editor** never permits bypassing tenant and resource checks.

### 3.2. Function-Level Permissions Differ from Object-Level Permissions

| Check level | Question | Example |
|---|---|---|
| Function | May the caller use the action? | Holds `document:read` |
| Tenant/scope | In which organization does the action apply? | Role applies only in T-ALPHA |
| Object | What is the caller's relation to D-102? | Owner, shared, project member |
| State | Is the object in a state permitting the action? | Must be draft to update |
| Context | Are there additional security conditions? | Clearance, account enabled, validity window |
| Final decision | Is there a valid Permit after all constraints? | Permit or Deny |

Final authorization must never be inferred from a single check in the table above.

## 4. Running Sample Data Model

Suppose a SaaS system stores documents in a shared table with two tenants:

| Document | Tenant | Owner | Project | Status | Classification |
|---|---|---|---|---|---|
| **D-101** | T-ALPHA | U-17 (An) | P-10 | draft | internal |
| **D-102** | T-ALPHA | U-29 (Binh) | P-20 | draft | confidential |
| **D-103** | T-ALPHA | U-17 (An) | P-10 | approved | internal |
| **D-201** | T-BETA | U-34 (Chi) | P-90 | draft | internal |
| **D-202** | T-BETA | U-70 (Dung) | P-91 | archived | confidential |

Subjects:

- **U-17/An:** Member of T-ALPHA, has permissions **document:read:own**, **document:read:shared**, **document:update:own**.
- **U-29/Binh:** Member of T-ALPHA, has **document:read:tenant** only if clearance matches classification; may be shared on D-101.
- **U-34/Chi:** Member of T-BETA, has Editor permission in project P-90.
- **report-worker:** Export workload; does not gain permission to read all documents merely by holding DB connectivity.

Expected decisions:

| Subject / action | Resource | Condition | Decision |
|---|---|---|---|
| U-17 / read | D-101 | Owner in T-ALPHA | Permit |
| U-17 / read | D-102 | Neither owner, shared, nor sufficient project membership | Deny |
| U-17 / read | D-201 | Different tenant | Deny |
| U-17 / update | D-103 | Already approved | Deny even though owner |
| U-29 / read | D-102 | Has tenant permission yet needs clearance check | Depends on classification/clearance |
| U-34 / update | D-201 | Right tenant/project, draft | Permit if assignment valid |
| U-34 / update | D-202 | Outside project P-90 and archived | Deny |

This table establishes **policy and test fixtures**. Specific conditions are assumptions of the example, not universal rules for every product.

## 5. Where Object References Can Cause IDOR

BOLA does not happen only in **GET /objects/:id**.

| Location | Example | What must be verified |
|---|---|---|
| Path parameter | GET /documents/D-102 | May caller read D-102? |
| Query parameter | GET /download?documentId=D-102 | May download both document and file? |
| JSON body | PATCH /profile, documentId=D-102 | May update target object? |
| Nested path | GET /projects/P-10/documents/D-102 | Does D-102 belong to P-10 and is caller authorized? |
| GraphQL argument | document(id: "D-102") | Does resolver enforce object-level checks? |
| GraphQL global node ID | node(id: "...") | Does node resolver enforce policy? |
| Array of IDs | POST /documents/bulk-delete | Is each requested ID verified? |
| Export filter | POST /reports/export tenantId=T-BETA | Are tenant/filters server-verified? |
| Foreign key | POST /comments with documentId=D-102 | May caller comment on target document? |
| File storage key | GET /files/document/D-102 | Is key bound to resource and principal? |
| Webhook/job payload | Export job documentIds=[...] | Is workload authorized for those objects? |
| Search pagination cursor | Cursor embeds tenant/resource ID | Is cursor scoped and tamper-protected? |

Checking only routes containing **:id** is insufficient to assess safety. Trace **every source of object references** from clients, message brokers, and integrations to wherever data is read, modified, or exported.

### 5.1. IDs in Request Bodies Also Need Checks

Example comment-creation request:

~~~json
{
  "documentId": "D-102",
  "text": "Reviewed content."
}
~~~

Even though the endpoint is **POST /comments**, if the backend uses `documentId` to attach the comment without checking **document:comment** on D-102, the caller can act on out-of-scope objects.

### 5.2. Nested IDs Must Verify Parent–Child Relationships

With **GET /projects/P-10/documents/D-102**, checking that the user can read project P-10 is not enough. You must confirm **D-102 belongs to P-10** and the caller may read D-102 itself. If the query fetches the document by D-102 while ignoring `projectId` from the URL, the API introduces an object-level bypass.

## 6. Root Causes of BOLA

Causes frequently seen in code:

1. Fetching a record directly by ID and returning it without checking owner/ACL/tenant.
2. Calling only **requireAuthentication**, omitting authorization.
3. Checking a broad role while forgetting assignment scope.
4. Trusting `tenantId`, `ownerId`, or `projectId` sent by the client.
5. Checking permissions on a **collection** without checking individual items.
6. Reusing a service/repository with an unscoped **findById** method.
7. One endpoint uses the PDP while another hits the DB directly.
8. Workers run under a broad service account and skip job permissions.
9. Caching authorization results by URL or `resourceId` without principal/scope.
10. Checking permissions before relationships/resources change prior to execution.
11. A child GraphQL resolver skips checks while the parent resolver checks.
12. Permissions are revoked, yet tokens, PIP caches, or shared decision caches still hold Permit.

A bug can stem from **wrong policy**, **missing attributes in PDP evaluation**, or **PEP failing to enforce**. Find the true point of failure rather than patching only the UI.

## 7. BOLA Control Architecture: PEP, PDP, PIP, and PAP

~~~mermaid
flowchart TD
    A["Client/API request with object ID"] --> B["AuthN: authenticate principal"]
    B --> C["PEP at API/service"]
    C --> D["Look up metadata from trusted source"]
    D --> E["PDP: check subject, action, resource, context"]
    F["PIP: tenant, owner, share, role, status"] --> E
    G["PAP: approved policy, explicit version"] --> E
    E --> H{"Valid Permit?"}
    H -- "Yes" --> I["Read or update within permitted scope"]
    H -- "No / error" --> J["Reveal no data, cause no side effects"]
~~~

- **PEP:** Enforcement and blocking point, typically in API handlers, service layers, workers, or data access layers.
- **PDP:** Policy evaluator considering subject, action, resource, and context.
- **PIP:** Source of trusted attributes such as owner, classification, tenant membership, and share relationships.
- **PAP:** Component managing, reviewing, versioning, and publishing policies.

Components may live inside a single process. **What is mandatory is that no data access path bypasses the enforcement point.**

### 7.1. Decision Flow for a Single Resource

~~~mermaid
sequenceDiagram
    participant U as Client
    participant API as API/PEP
    participant DB as Resource store
    participant PIP as Role/Relationship PIP
    participant PDP as PDP

    U->>API: GET /documents/D-102
    API->>API: AuthN: U-17, activeTenant T-ALPHA
    API->>DB: Read D-102 metadata in T-ALPHA
    DB-->>API: Owner U-29, tenant, project, status
    API->>PDP: document:read, U-17, D-102, context
    PDP->>PIP: Role, membership, sharing, clearance
    PIP-->>PDP: Verified attributes
    PDP-->>API: Deny: no matching relation/grant
    API-->>U: 403 or 404 per policy
    Note over API,DB: Never read/return D-102 content
~~~

Reading internal metadata to decide access may be necessary, yet sensitive metadata must never be returned to the caller before Permit. If a document belongs to another tenant, constrain the metadata lookup upfront to the verified tenant whenever possible.

## 8. Designing an Object-Level Policy

A sound policy explicitly defines:

| Part | Example |
|---|---|
| Subject | Authenticated user or workload, `enabled=true` |
| Action | `document:read`, `document:update`, `document:share` |
| Resource | Document with id, tenantId, ownerId, projectId, status |
| Context | Active tenant, session, assurance, timestamp |
| Role/permission | `document:read:own`, `document:read:shared`, `document:read:tenant` |
| Relationships | owner, collaborator, project member, explicitly shared |
| Guardrails | No cross-tenant access, no reading deleted objects |
| Effect | Permit, Deny, NotApplicable, or Indeterminate |
| Combining | Global Deny takes precedence per approved policy |

Illustrative document read policy:

~~~text
PERMIT document:read IF
  subject.authenticated == true
  AND subject.enabled == true
  AND subject.activeTenantId == resource.tenantId
  AND subject has active membership in resource.tenantId
  AND resource.deletedAt == null
  AND subject.clearance is sufficient for resource.classification
  AND (
    subject has document:read:tenant in resource.tenantId
    OR (
      subject has document:read:own in resource.tenantId
      AND subject.id == resource.ownerId
    )
    OR (
      subject has document:read:shared in resource.tenantId
      AND share(subject, resource, read) is active
    )
  )
  AND no higher-priority Deny applies
ELSE DO NOT PERMIT
~~~

This is illustrative semantics, not executable syntax for a specific engine.

### 8.1. Roles Only Create Candidate Permissions

U-17 holding the DocumentEditor role in T-ALPHA describes only **allowed functions within scope**. D-201 in T-BETA is still Denied. Within the same tenant, **read:own** does not open access to others' documents; **read:shared** requires an actual share relationship.

### 8.2. ABAC and Relationships Prevent Role Explosion

Avoid creating per-document roles like **EditorDocumentD101** when owner/ACL/project-membership policies can handle it. Roles model stable functions; ABAC and relationships decide specific resources.

### 8.3. State-Based Denies

Even the owner may be forbidden from modifying D-103 once approved. The **document:update** policy needs state and possibly classification conditions distinct from **document:read**. A Permit for read does not implicitly allow update/delete/share.

## 9. Vulnerable Example: Look Up by ID and Return Data

The following code is **insecure**:

~~~ts
// WRONG: Requires login only, skips document authorization.
app.get("/api/documents/:id", requireAuthentication, async (req, res) => {
  const document = await db.documents.findById(req.params.id);
  if (!document) return res.sendStatus(404);
  return res.json(document);
});
~~~

If U-17 knows or discovers D-102 or D-201, the backend can return unauthorized data. This is not an authentication flaw: the caller is authenticated, yet object-level authorization is missing.

Another flawed variant:

~~~ts
// WRONG: Trusts client-supplied tenantId.
const document = await db.documents.findFirst({
  id: req.params.id,
  tenantId: req.query.tenantId
});
~~~

A tenant predicate is safe only when the tenant comes from a **trusted, server-verified principal/assignment**, never an arbitrary query string.

## 10. TypeScript/Express Example: Enforcing Real Object Authorization

Assume:

- **requireAuthentication** verifies the token/session and constructs a trusted principal.
- **documentRepo.findMetadataWithinTenant** reads metadata only for documents in the verified tenant.
- **membershipStore**, **rolePolicy**, and **shareStore** provide tenant/document-scoped attributes.
- **policy.checkRead** is implemented as a reviewed PDP or policy function.
- Content is retrieved only after Permit.

~~~ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type Principal = {
  id: string;
  enabled: boolean;
  activeTenantId: string; // Server-verified tenant
};

type DocumentMeta = {
  id: string;
  tenantId: string;
  ownerId: string;
  projectId: string;
  status: "draft" | "approved" | "archived";
  classification: "public" | "internal" | "confidential";
  version: number;
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

async function checkRead(
  subject: Principal,
  document: DocumentMeta
): Promise<Decision> {
  const deny = (reason: string): Decision => ({
    effect: "Deny", reason, policyVersion: "v13"
  });

  if (!subject.enabled) return deny("SUBJECT_DISABLED");
  if (subject.activeTenantId !== document.tenantId) {
    return deny("TENANT_MISMATCH");
  }

  const member = await membershipStore.isActive(
    subject.id,
    document.tenantId
  );
  if (!member) return deny("NO_TENANT_MEMBERSHIP");

  const grants: ReadonlySet<string> =
    await rolePolicy.permissionsInTenant(subject.id, document.tenantId);

  // Classification/clearance is a separate guardrail.
  const classificationAllowed = await clearancePolicy.mayRead({
    principalId: subject.id,
    classification: document.classification,
    tenantId: document.tenantId
  });
  if (!classificationAllowed) return deny("CLASSIFICATION_DENIED");

  if (grants.has("document:read:tenant")) {
    return { effect: "Permit", reason: "TENANT_GRANT", policyVersion: "v13" };
  }

  if (grants.has("document:read:own") &&
      document.ownerId === subject.id) {
    return { effect: "Permit", reason: "OWNER", policyVersion: "v13" };
  }

  if (grants.has("document:read:shared")) {
    const shared = await shareStore.hasActiveReadGrant({
      principalId: subject.id,
      documentId: document.id,
      tenantId: document.tenantId
    });
    if (shared) {
      return {
        effect: "Permit",
        reason: "SHARED",
        policyVersion: "v13"
      };
    }
  }

  return deny("NO_OBJECT_GRANT");
}

app.get("/api/documents/:id", requireAuthentication,
  async (req, res) => {
    const subject = req.principal as Principal;

    // Scope comes from server verification; never read req.query.tenantId.
    const metadata: DocumentMeta | null =
      await documentRepo.findMetadataWithinTenant({
        id: req.params.id,
        tenantId: subject.activeTenantId
      });
    if (!metadata) return res.sendStatus(404);

    let decision: Decision;
    try {
      decision = await checkRead(subject, metadata);
    } catch {
      // Cannot establish Permit -> return no data.
      return res.status(503).json({
        code: "AUTHORIZATION_UNAVAILABLE"
      });
    }

    // For unauthorized objects, a consistent 404 helps
    // limit document existence probing via status codes.
    if (decision.effect === "Deny") return res.sendStatus(404);
    if (decision.effect !== "Permit") {
      return res.status(503).json({
        code: "AUTHORIZATION_UNAVAILABLE"
      });
    }

    // Fetch exact checked resource and tenant.
    const content = await documentRepo.findContentWithinTenant({
      id: metadata.id,
      tenantId: metadata.tenantId
    });
    if (!content) return res.sendStatus(404);

    return res.status(200).json({
      id: metadata.id,
      title: content.title,
      body: content.body
    });
  }
);
~~~

**This is a model-teaching example, not complete production code.** A real implementation must guarantee that membership, roles, shares, and clearance come from trusted sources; `policyVersion` accurately reflects the deployed policy; PIP/PDP failures are classified; audits are traceable; critical attributes are fresh; and responses contain only permitted fields.

**TOCTOU limitation of this example:** If sharing is revoked or owner/tenant/status changes between **checkRead** and **findContentWithinTenant**, the output can be stale. For sensitive data, bind the read/query directly to the current visibility predicate, use snapshot transactions, or apply version fencing rather than checking once and trusting indefinitely.

### 10.1. Why Filter by Tenant from the Start?

If a repository exposes a global **findById** to return content and checks tenant only in one handler, it is easy to omit the check in another endpoint. A clearly tenant-scoped repository method reduces accidental misuse.

However, **tenant filtering is only part of the control**: U-17 in T-ALPHA still cannot read Binh's D-102. Per-object permissions, clearance, and action policies are also required.

### 10.2. Why Not Check Only `object.ownerId`?

Owner checks fit a **read:own** policy. Yet you may need to allow shared documents or `read:tenant` roles. Conversely, merely being the owner does not permit actions like delete, export, or approve when an explicit Deny or state rule forbids them.

Write conditions matching specific business rules rather than making owner the sole check for every resource.

## 11. SQL: Placing Visibility Predicates into Data Queries

In many systems, a low-risk pattern is having queries **return only rows the principal is authorized to see**, rather than fetching everything and filtering afterward.

Suppose:

- **documents** has `id, tenant_id, owner_id, status, title, body, deleted_at`.
- **document_shares** has `document_id, tenant_id, subject_id, permission, revoked_at`.
- The flags **:can_read_own** and **:can_read_shared** are computed server-side from valid permissions/assignments in the tenant, never taken directly from the client.
- In this SQL example, read policy is defined as **owner or shared read**; other guardrails are already verified or must be added to the query.

~~~sql
-- All parameters come from server-verified principal/scope.
SELECT d.id, d.title, d.body
FROM documents AS d
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.deleted_at IS NULL
  AND (
    (:can_read_own = true AND d.owner_id = :verified_user_id)
    OR (:can_read_shared = true AND EXISTS (
      SELECT 1
      FROM document_shares AS s
      WHERE s.document_id = d.id
        AND s.tenant_id = d.tenant_id
        AND s.subject_id = :verified_user_id
        AND s.permission = 'read'
        AND s.revoked_at IS NULL
    ))
  );
~~~

The tenant condition appears on both **document** and **share relation**. Never allow a share for a same-ID document in another tenant to match accidentally. For **read:tenant**, project membership, or clearance, expand the real query **strictly according to approved policy** — never loosely add OR branches that widen access.

### 11.1. Do Not Confuse Permission Filtering with SQL Injection Defense

Parameterized queries prevent input data from becoming unintended SQL syntax, yet **do not solve BOLA**. Conversely, a query with owner/tenant predicates built via raw string concatenation remains vulnerable to SQL injection. Both layers are needed.

### 11.2. Scope Must Come from Trusted Sources

Never write:

~~~sql
-- WRONG if :tenant_id or :owner_id is client-asserted.
SELECT * FROM documents
WHERE id = :document_id
  AND tenant_id = :tenant_id;
~~~

If callers can pass another tenant in the query string without server assignment verification, having `WHERE tenant_id` does not prove isolation. Use the authenticated tenant, verify membership, and enforce object constraints.

### 11.3. Row-Level Security Is an Additional Layer

PostgreSQL RLS can apply row-level policies to reduce the chance of forgetting a tenant filter, yet distinguish:

- RLS applies only to roles/statements subject to the policy.
- Roles with `BYPASSRLS` or superuser bypass RLS.
- With connection pools sharing one database role, SQL-set tenant session variables **cannot defend against someone able to run arbitrary SQL under that credential**.
- Tenant-only RLS does not cover owner/share or action-specific rules unless the RLS policy includes them.

**Never use RLS or DB roles as an excuse to skip server-side business authorization.**

## 12. List and Search APIs Also Have BOLA

A detail API has `checkRead`, yet the list endpoint returns every document in the tenant. Users may not see the body, yet still see titles, owners, classifications, counts, or snippets of unauthorized objects.

### 12.1. Filter Before LIMIT and Pagination

**Wrong:**

~~~text
1. SELECT 100 documents from tenant
2. LIMIT 20
3. Filter user's permissions over the 20 documents
4. Return remaining items
~~~

This causes abnormally empty pages, wrong total counts, and metadata leaks through counts/gaps. Apply visibility predicates **before LIMIT/OFFSET/cursor**, or use a query engine guaranteeing equivalent filtering.

Example list query by owner/share:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.deleted_at IS NULL
  AND (
    (:can_read_own = true AND d.owner_id = :verified_user_id)
    OR (:can_read_shared = true AND EXISTS (
      SELECT 1 FROM document_shares AS s
      WHERE s.document_id = d.id
        AND s.tenant_id = d.tenant_id
        AND s.subject_id = :verified_user_id
        AND s.permission = 'read'
        AND s.revoked_at IS NULL
    ))
  )
ORDER BY d.id
LIMIT :validated_page_size;
~~~

For **total count**, apply the exact same visibility predicate; never compute `COUNT(*)` across the entire table when a user can read only a few objects. Facets, aggregations, search suggestions, autocomplete, and pagination cursors must enforce matching boundaries.

### 12.2. Cursors Must Bind to Scope

A cursor holding dataset position or IDs can be replayed across users/tenants. Verify the cursor matches the principal, filters, tenant, and policy/version where appropriate; signed, expiring cursors can help. **Signing a cursor does not replace queries with visibility filters.**

### 12.3. Search Indexes and Derived Data

A search index or query cache may contain a document whose share was revoked. The search service must filter or re-verify permissions before returning titles/snippets and content. Never assume an index is up-to-date just because the query just ran.

## 13. BOLA on Write Operations: UPDATE, DELETE, SHARE, and APPROVE

BOLA can be even more severe when APIs **modify data** rather than only reading it.

Examples:

- `PATCH /documents/D-102`: Edits a colleague's document.
- `DELETE /documents/D-201`: Deletes another tenant's document.
- `POST /documents/D-102/share`: Grants read access to others without being owner.
- `POST /invoices/I-500/approve`: Self-approves an invoice prohibited by policy.
- `POST /projects/P-10/move-document`: Moves a document not belonging to the project.

**Permissions must be per action**: `document:read` never grants `document:update`, `document:share`, or `document:delete`.

### 13.1. Conditional Updates in the Database

Suppose only an owner with `document:update:own` in the tenant may edit a **draft** document. After checking permissions on the server, the write statement must retain critical preconditions:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :verified_user_id
  AND d.status = 'draft'
  AND d.deleted_at IS NULL
  AND d.version = :expected_version
RETURNING d.id, d.version;
~~~

If the statement returns zero rows, the API must not report success. Return `404`/`403`/`409` per contract and disclosure rules. **`expected_version`** prevents writing against document state that changed after the check.

This SQL illustrates an **owner-only edit** policy; if collaborators may edit, add the matching relationship predicate rather than removing the owner check. If ownership or membership can be revoked concurrently, transactions, row locks, or authority version fences may be needed for consistency.

### 13.2. TOCTOU: Time-of-Check/Time-of-Use

A typical race:

1. API reads D-101 with `status=draft` and `owner=U-17`.
2. PDP returns Permit for U-17.
3. Another workflow transitions D-101 to approved or transfers ownership.
4. Older API request still executes UPDATE based on the stale Permit.

~~~mermaid
sequenceDiagram
    participant A as Update API
    participant P as PDP
    participant D as Document DB
    participant W as Other workflow

    A->>D: Read metadata version=6, draft
    A->>P: document:update
    P-->>A: Permit
    W->>D: Change status to approved, version=7
    D-->>W: Committed
    A->>D: UPDATE WHERE status=draft AND version=6
    D-->>A: 0 rows / conflict
~~~

**Authorization verified before an action must stay protected through time of use.** Conditional updates, transactions, or appropriate consistency designs prevent acting on stale state.

### 13.3. Mass Assignment and IDOR Can Co-Occur

If an API accepts a body with **ownerId**, **tenantId**, or **createdBy**, a user can try to overwrite those attributes to move an object or make themselves owner. This is also **property-level authorization/mass assignment**.

The server must validate an allowlist of editable fields and take identifier/scope fields from trusted sources. Never let clients alter `ownerId` simply because they hold `document:update` on `title`.

## 14. GraphQL, Nested Resolvers, and Global Node IDs

GraphQL can introduce BOLA along several paths:

~~~graphql
query {
  document(id: "D-102") {
    id
    title
    owner {
      id
      email
    }
  }
}
~~~

- The **document** resolver must verify read permission on D-102.
- The **owner.email** resolver may require separate field/PII permissions.
- **node(id: ...)** or **nodes(ids: [...])** resolvers must enforce the same object-level policy.
- Nested resolvers are not automatically safe just because the parent was permitted; a child resource may have different boundaries.

### 14.1. DataLoader and Per-Request Caching

A DataLoader batching IDs can accidentally mix data across requests/users if cached globally by `resourceId`. Isolate caches per request or key them by principal/tenant/scope and policy version. **Batching must never skip per-object checks.**

### 14.2. Mutations

~~~graphql
mutation {
  updateDocument(
    input: { id: "D-102", title: "New title" }
  ) {
    id
    title
  }
}
~~~

Even if the UI hides the edit button for D-102, the mutation must still verify `document:update` on D-102 itself. GraphQL operation names or schema types do not enforce authorization automatically.

## 15. File Download, Object Storage, and Signed URLs

Documents can have files stored in object storage. An API like **GET /attachments/A-900** must check permissions on both the **attachment** and parent resource.

A safe flow typically includes:

1. Authenticate principal.
2. Query attachment metadata and parent document from trusted sources.
3. Confirm the attachment genuinely belongs to that document/tenant.
4. Evaluate **document:attachment:download** or equivalent policy.
5. Only on Permit, stream the file or generate a signed URL scoped to resource, expiration, and operation.
6. Audit the file access event.

**Never trust a client-sent storage key** as proof of permission. Seemingly random paths or attachment UUIDs can still be shared unintentionally.

### 15.1. What Are the Limits of Signed URLs?

A signed URL issued after Permit lets anyone possessing that URL download the file until expiry, depending on storage configuration; it does not re-verify the downloader's tenant/role. Use short risk-matched TTLs, restrict to a single object/operation, prevent URL leaks, and consider revocation or proxied downloads for highly sensitive documents.

### 15.2. Path Traversal Differs from BOLA

If a file path input contains **../** and reads files outside the allowed directory, that is a path traversal vulnerability. It can coexist with BOLA yet needs separate mitigation. Map object references through trusted metadata rather than concatenating input into filesystem paths.

## 16. Background Jobs, Exports, and Bulk Operations

A request may enqueue async work for a worker to process later. This is an easy place to overlook object-level authorization.

### 16.1. Exports

Suppose a user can read only 10 shared documents yet submits an export job filtered by **tenantId=T-ALPHA**. If the worker uses a broad DB credential and exports everything, the API turns restricted read access into a tenant-wide leak.

Checks required:

- Does the caller hold **document:export** per policy?
- Which resource set is permitted for export?
- Which fields may appear in the file?
- Do tenant, filters, and owner come from trusted sources?
- Were permissions revoked while the job waited?
- Do the exported file and download link have dedicated access controls?

### 16.2. Bulk Delete/Update

With body:

~~~json
{
  "documentIds": ["D-101", "D-102", "D-201"]
}
~~~

Holding a general **document:bulk-delete** permission is not enough. The server must determine whether **each document** belongs to the user's scope and meets delete preconditions.

Two business modes exist:

- **All-or-nothing:** If any item is unauthorized, change zero items; act transactionally and leak no cross-tenant IDs.
- **Partial success:** Operate only on permitted items; per-item results must not disclose out-of-scope details and must be audited.

Never pick partial success arbitrarily if the product requires atomicity, nor return detailed errors for unauthorized IDs just for debugging convenience.

### 16.3. Job Payloads Are Not Unconditionally Trusted Data

Workers must verify workload identity, job origin, tenant, action, resource IDs, and permissions/delegation per contract. Never treat a job's presence in the queue as permanent proof the initiator still holds access.

Jobs can pause in a **pending_authz** state if the PDP/PIP is unavailable rather than running with stale data.

## 17. BOLA vs. BFLA and Property-Level Flaws

Three frequently confused flaw classes:

| Flaw class | Example | What to check |
|---|---|---|
| **BOLA**: Broken Object Level Authorization | Viewer reads another tenant's D-201 by ID | Permission on specific object |
| **BFLA**: Broken Function Level Authorization | Viewer calls endpoint to create a GlobalAdmin | Permission to invoke function/action |
| **Broken Object Property Level Authorization** | Editor can edit title yet overwrites `ownerId` or reads `internalNotes` | Permission per field/property |
| **IDOR** | Swaps D-101 for D-102 and API fails to check access | BOLA along a direct object reference path |

A secure API needs all three layers: permitted action, permitted object, and permitted input/output properties. For example, **document:update** on D-101 does not imply changing **tenantId** or **classification**.

## 18. 403, 404, 401, and Fail-Safe Defaults

| Check result | Recommended behavior | Notes |
|---|---|---|
| Unauthenticated | `401` or appropriate AuthN challenge | Return no protected data |
| Authenticated without permission | `403` or `404` to conceal resource | Cause no side effects |
| Object absent in scope | `404` | Never confirm cross-tenant object exists |
| PDP/role/relationship store error | `503`/5xx per contract | Never turn errors into Permit |
| Valid Permit | 2xx or business result | Act only within permitted scope |
| Resource changed between check and use | `409` or conditional update result | Never update on stale metadata |

**Both 403 and 404 can be appropriate** for forbidden objects depending on anti-enumeration policy and API consistency. Some APIs prefer hiding existence of out-of-scope documents with `404`, yet still must avoid leaks via error messages, response sizes, pagination, counts, or timing where feasible.

**Fail closed:** When a trusted Permit cannot be established due to an unavailable PDP, missing membership, or policy error, the PEP must not proceed. This does not mean every failure returns `403`; returning `503` while preventing reads/writes is appropriate.

### 18.1. Never Emit Data Before Authorization Checks

An endpoint querying the DB, flushing headers, and checking ACLs afterward may already expose titles/metadata. Evaluate permissions **before serializing or streaming sensitive data**.

### 18.2. Anti-Enumeration Does Not Replace Authorization

Rate limiting, ID-probing detection, and hard-to-guess UUIDs help deter automated attacks. Yet a single request using someone else's valid ID must still be Denied even on the very first call.

## 19. Caching, Policy Drift, and Revocation

A cached Permit can become invalid when:

- The user is removed from the tenant.
- A role/permission is revoked.
- A document changes owner or stops being shared.
- Project membership changes.
- Resource moves to approved/archived.
- Classification increases.
- A new policy adds an explicit Deny.

### 19.1. Cache Keys Must Capture Full Context

Never cache a decision by **documentId** or **URL** and reuse it across users. Logical keys must include **subject, action, resource, tenant, role/membership/relationship version, policyVersion, and critical context attributes** where relevant.

Even a complete cache key is not permanently safe when authorization data mutates. Set deliberate TTLs, invalidation, and **maximum revocation delay**. For sensitive data, skip caching Permit or check current versions.

### 19.2. Policy Version Drift

The PAP may publish a policy blocking access through revoked shares while a PDP replica still runs an older version. For sensitive actions, the PEP can enforce a **minimum policy version** and reject Permits from stale replicas. Monitor the actual version used for decisions, not merely the active flag in the PAP.

### 19.3. Attribute Freshness

Owner, membership, and classification are dynamic attributes. Cached PIP values can lag; if freshness contracts are unmet, the PDP must return an appropriate non-Permit result. For writes, check conditions at update time to prevent TOCTOU.

## 20. Auditing and Monitoring BOLA

An object-level authorization event should include:

| Field | Example | Purpose |
|---|---|---|
| principalId | U-17 | Authenticated subject |
| action | document:read | Operation |
| resourceType | Document | Resource type |
| resourceId | D-102 | Requested object |
| verifiedTenantId | T-ALPHA | Server-resolved scope |
| decision | Deny | Permit/Deny/Indeterminate |
| reasonCode | NO_OBJECT_GRANT | Internal explanation |
| policyVersion | v13 | Actual rule applied |
| source/freshness | membership v42 | Attribute snapshot used if needed |
| requestId | req-bola-103 | Correlate logs and traces |
| enforcementOutcome | BLOCKED | Did PEP prevent the operation? |

Example:

~~~json
{
  "requestId": "req-bola-103",
  "principalId": "U-17",
  "action": "document:read",
  "resourceType": "Document",
  "resourceId": "D-102",
  "verifiedTenantId": "T-ALPHA",
  "decision": "Deny",
  "reasonCode": "NO_OBJECT_GRANT",
  "policyVersion": "v13",
  "enforcementOutcome": "BLOCKED"
}
~~~

**Never log tokens, secrets, document content, or unnecessary PII.** Restrict audit read access and retention. For out-of-tenant IDs, keep external responses generic while internal audits retain necessary references per data-protection policy.

### 20.1. Useful Metrics and Alerts

- `403`/`404` rates by endpoint/action when interpretable.
- Denies due to **TENANT_MISMATCH**, **NO_OBJECT_GRANT**, **SHARE_REVOKED**.
- Spikes in nonexistent IDs or lookups across many distinct resources.
- PDP/PIP Indeterminate or timeout rates.
- Requests evaluated under stale policy versions or expired cached Permits.
- Blocked bulk/export jobs and filtered resource counts.
- Side effects blocked by optimistic concurrency.
- Object-level authorization test results after every release.

Signals such as consecutive Denies may reflect user mistakes or suspicious activity. Do not conclude an attack from a single metric alone; correlate traces, principals, actions, and scopes.

## 21. Guide to Testing IDOR/BOLA in Authorized Environments

Testing requires **two or more simulated principals with distinct permissions**, same-tenant and cross-tenant resources, and multiple actions.

### 21.1. Preparing Test Fixtures

- U-17: user in T-ALPHA, owns D-101.
- U-29: user in T-ALPHA, owns D-102; D-102 is not shared with U-17.
- U-34: user in T-BETA, owns D-201.
- D-103: owned by U-17 but approved.
- Independent test tokens/sessions per principal.
- Audit log capture and DB snapshots before/after tests.

Use isolated staging/test environments with synthetic data; never run destructive probes against systems or others' data without authorization.

### 21.2. Swapping Object References

In integration tests, send the exact same request with **U-17's token** while swapping the object ID from D-101 to D-102 and D-201. Expect Deny or 404 per policy, **no D-102/D-201 body**, and no exports/files/side effects created.

Illustrative test code:

~~~ts
describe("Document object-level authorization", () => {
  it("does not expose another user's document", async () => {
    const res = await testClient
      .get("/api/documents/D-102")
      .set("Authorization", "Bearer TEST_TOKEN_U17");

    expect([403, 404]).toContain(res.status);
    expect(res.text).not.toContain("PRIVATE_BODY_D102");
  });

  it("does not expose another tenant's document", async () => {
    const res = await testClient
      .get("/api/documents/D-201")
      .set("Authorization", "Bearer TEST_TOKEN_U17");

    expect([403, 404]).toContain(res.status);
    expect(res.text).not.toContain("PRIVATE_BODY_D201");
  });

  it("does not update a document after deny", async () => {
    const before = await testDb.getVersion("D-102");

    const res = await testClient
      .patch("/api/documents/D-102")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ title: "unauthorized-change" });

    expect([403, 404]).toContain(res.status);
    expect(await testDb.getVersion("D-102")).toBe(before);
  });
});
~~~

**TEST_TOKEN_U17** is a placeholder; the test runner needs dedicated fixture credentials. Tests must assert database state, responses, queues, export files, and audits, because **HTTP 403 does not prove side effects were prevented**.

### 21.3. Testing Across Multiple Access Paths

Securing one detail API is not enough. Test the same resource across:

- REST GET, PATCH, DELETE, POST share.
- GraphQL queries/mutations/node resolvers.
- List, search, autocomplete, facets, counts.
- Export files, reports, application backups.
- Attachment downloads and signed URLs.
- Bulk operations and background jobs.
- Internal service-to-service APIs.
- Separately privileged audit/debug/admin endpoints.

Verify caller, action, object, and scope on every path.

## 22. Anti-BOLA Test Matrix

Assume the sample document system from Section 4, with owner/share/tenant policies and state/classification constraints.

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Unauthenticated U-17 calls GET D-101 | No read; appropriate AuthN response |
| 2 | U-17 reads own D-101 | Permit if policy allows |
| 3 | U-17 reads another's D-102 in same tenant without share | Deny/404 |
| 4 | U-17 reads D-201 in T-BETA | Deny/404, no resource leak |
| 5 | U-17 changes `documentId` in query/body | Cannot bypass object authorization |
| 6 | U-17 has Editor role in T-ALPHA, calls D-201 | Cannot use T-ALPHA role in T-BETA |
| 7 | U-17 holds valid read share on D-102 | May Permit exact action |
| 8 | D-102 share is revoked | Subsequent requests cannot use expired cached Permit |
| 9 | U-17 has read on D-102 yet calls UPDATE D-102 | Deny without update permission |
| 10 | U-17 UPDATEs approved D-103 | Deny/Conflict per policy |
| 11 | U-17 changes `req.body.tenantId` to T-BETA | Does not alter verified scope |
| 12 | U-17 changes `req.body.ownerId` to self | Does not seize ownership |
| 13 | `GET /projects/P-10/documents/D-102` | Checks both project–document relationship |
| 14 | D-102 belongs to another project yet route specifies P-10 | Cannot read D-102 |
| 15 | Document ID is a hard-to-guess UUID | Still checks object permissions |
| 16 | GraphQL `document(id)` with D-201 | Returns no data from other tenant |
| 17 | GraphQL `node(id)` with global ID for D-201 | Enforces same policy |
| 18 | GraphQL nested `owner.email` | Checks separate field/PII permission |
| 19 | DataLoader cache from U-29 reused for U-17 | Never reuses out-of-scope data |
| 20 | List query includes unauthorized D-102 | Returns no out-of-scope items/metadata |
| 21 | COUNT/facets include forbidden D-102 | Test detects statistical leak |
| 22 | Search index still holds snippet of D-102 after revoke | Never leaks unauthorized snippet |
| 23 | U-29's cursor replayed by U-17 | Cannot cross scope |
| 24 | CSV export API called by U-17 across tenant | Exports no unauthorized objects |
| 25 | D-102 attachment downloaded by `attachmentId` | Checks parent document and download permission |
| 26 | Signed URL issued before revoke remains valid | Evaluates expiry/revocation per contract |
| 27 | Bulk DELETE includes D-101, D-102, D-201 | Deletes no unauthorized IDs |
| 28 | All-or-nothing bulk contains one forbidden ID | Zero items modified |
| 29 | Partial-mode bulk contains one forbidden ID | Only permitted items modified; no out-of-scope leak |
| 30 | Worker receives export job with spoofed `tenantId` | Untrusted payload ignored; no unauthorized export |
| 31 | REST API has PDP while GraphQL mutation skips it | Test detects bypass path |
| 32 | Role store/PIP unavailable | Does not fail open |
| 33 | PDP returns Permit for a different resource | PEP rejects mismatched binding |
| 34 | PDP instance uses stale policy version | Version fence/drift monitoring per contract |
| 35 | U-17 removed from tenant while token still unexpired | Retains no permissions past revocation SLA |
| 36 | D-101 owner moves to U-29 during UPDATE | Does not write based on old owner |
| 37 | D-101 status moves draft → approved after check | Conditional UPDATE fails |
| 38 | Classification rises internal → confidential | Not read using stale attribute past contract |
| 39 | API returns 403 yet title changed | Test FAILS: unauthorized side effect |
| 40 | API returns 404 yet body/public log contains D-201 title | Test FAILS: information leak |
| 41 | U-17 repeatedly requests unauthorized IDs | Appropriate telemetry/alerts without over-claiming |
| 42 | Audit of a Deny on D-102 | Includes principal/action/resource/tenant/policyVersion/outcome |
| 43 | T-ALPHA TenantAdmin accesses T-BETA debug export | Admin title cannot bypass scope |
| 44 | Internal API accessed via broad service account | Still verifies job/caller scope or specific delegation |
| 45 | Unknown/missing owner, membership, or classification | Never auto-Permits when required facts are missing |
| 46 | Response hides field only in frontend while returning `internalNotes` | Test catches property-level flaw |

### 22.1. Test Outcomes to Observe

For each case, record:

- Actual principal and permissions/scope.
- Action, resource ID, tenant, and resource state.
- PDP decision and PEP enforcement outcome.
- HTTP status/body and returned response data.
- Changes in database, object storage, queues/jobs.
- Export files and download paths.
- Audit records, `policyVersion`, and correlation ID.

Never mark **PASS** merely because an API returned 403. A DELETE executed before returning 403 is still a vulnerability.

## 23. Process for Triaging and Fixing BOLA

When potential unauthorized object access is discovered, follow a traceable process:

1. **Identify affected actions and objects.** Document subject assignments and resource scopes.
2. **Reproduce using authorized test fixtures.** Never use real customer data unnecessarily.
3. **Locate the bypass.** Was PEP omitted, global `findById` used, tenant JOIN wrong, policy broken, or cache stale?
4. **Scope all sibling access paths.** REST, GraphQL, list, export, background jobs, attachments, and internal services.
5. **Fix at the appropriate trusted layer.** Enforce server-side authorization and/or query scoping; never just hide UI buttons.
6. **Add negative and side-effect tests.** Different owner/tenant objects must be blocked.
7. **Review rules and permission scopes.** Avoid adding a broad OR just to silence 403 errors.
8. **Deploy with versioning and auditing.** Monitor Denies, PIP/PDP errors, cache invalidation, and permission changes.
9. **Assess exposed data.** If exposure occurred, follow incident response and appropriate internal notification procedures.
10. **Prevent recurrence.** Standardize policy/repository helpers, CI security tests, review checklists, and least-privilege service accounts.

If actively exploited, consider **temporarily blocking affected actions or endpoints** at the PEP/gateway while patching instead of letting unauthorized data continue to leak.

## 24. Case Study: Fixing IDOR in a Project Management SaaS

An app has two tenants T-ALPHA and T-BETA. Role **ProjectViewer** holds **document:read** in assigned projects. API:

~~~ts
app.get("/api/projects/:projectId/documents/:documentId",
  requireAuthentication,
  async (req, res) => {
    if (!req.principal.roles.includes("ProjectViewer")) {
      return res.sendStatus(403);
    }
    const document = await db.documents.findById(req.params.documentId);
    return res.json(document);
  }
);
~~~

U-17 is a ProjectViewer of P-10 in T-ALPHA. D-101 belongs to P-10; D-102 belongs to P-20; D-201 belongs to P-90 in T-BETA.

**Requirements:**

1. Identify at least six flaws or missing checks.
2. Describe how the backend should resolve trusted tenant/project scope.
3. Design a read policy for U-17 across D-101, D-102, and D-201.
4. Specify repository query fixes and PEP placement.
5. Write three IDOR test cases and one TOCTOU or stale-membership case.
6. Explain why changing `documentId` to a UUID does not fix the root flaw.
7. If GraphQL **node(id)** exists, where must fixes go to prevent a bypass?
8. Design a Deny audit record providing sufficient detail without leaking data to the caller.

### Suggested Solution

**1. Flaws:** Checks only authentication and role name; fails to check role assignment in the specific project/tenant; fails to verify the document belongs to the URL's project; fails to check document tenant; omits owner/share/classification checks if policy requires them; lacks null/404 handling; returns raw entity without field filtering; lacks auditing and role-store outage handling.

**2. Trusted scope:** Authenticate U-17, load the ProjectViewer assignment on P-10 from the role/relationship store, load the project's tenant from the DB, verify membership and `resource.projectId`/`resource.tenantId` from server data.

**3. Decisions:** U-17 reading D-101 may Permit if membership is active and other constraints pass. D-102 must Deny because it belongs to P-20. D-201 must Deny because it belongs to T-BETA and an unassigned project.

**4. Code fix:** Repository query must scope **documentId + projectId + tenantId** and principal/action/resource policy. PEP checks on the server before serialization. For field-level permissions, filter the DTO by a dedicated decision.

**5. Tests:** Call GET D-102 with U-17's token, GET D-201 with U-17's token, call nested URL P-10/D-102, and test U-17's membership revoked before access; all must be blocked with no content returned. For write actions, verify DB remains unchanged after Deny.

**6. UUIDs:** Make IDs harder to guess, yet unauthorized users can learn IDs from other sources; the backend still must perform object-level checks.

**7. GraphQL:** `node`/document resolvers and nested/batch paths must enforce the same policy rather than relying on REST guards.

**8. Audit:** Log `principalId`, `action`, `documentId`, `verifiedTenant`, `policyVersion`, `decision`, `reasonCode`, and `requestId` in protected logs; external response may be a generic 404.

## 25. Anti-IDOR and BOLA Checklist

- [ ] Authenticate principals while always separating AuthN from object-level AuthZ.
- [ ] Evaluate **subject, action, resource, context** for every operation.
- [ ] Scope roles/permissions by tenant/project with clear active status.
- [ ] Source `tenantId`/`ownerId`/`projectId` from trusted server stores; never trust client assertions.
- [ ] Check every direct object reference in URLs, queries, bodies, GraphQL, jobs, and files.
- [ ] Verify genuine parent–child relationships for nested resources.
- [ ] Enforce PEP across APIs, services, workers, and data access appropriately.
- [ ] PDP/PIP return sufficiently fresh decisions and attributes; missing facts yield no Permit.
- [ ] Never substitute hard-to-guess IDs, route-only guards, or hidden buttons for authorization.
- [ ] Scope queries by visibility before LIMIT/pagination and when computing counts/facets/search.
- [ ] Apply identical authorization semantics across detail, list, export, bulk, search, and attachments.
- [ ] Ensure GraphQL node/nested resolvers and DataLoader never bypass object policies.
- [ ] Enforce field-level permissions protecting `internalNotes`, `ownerId`, classification, and sensitive data.
- [ ] Use tenant, owner/relation, status, and version conditions on UPDATE/DELETE where appropriate.
- [ ] Emit zero side effects or sensitive data prior to a valid Permit.
- [ ] Address TOCTOU, role/share revocation, and stale caches per threat model.
- [ ] Scope and time-limit service accounts, background workers, and signed URLs.
- [ ] Use 403/404 consistently without confirming existence of out-of-scope objects.
- [ ] Audit with principal/action/resource/tenant/decision/policyVersion/requestId.
- [ ] Test with two principals, two tenants, multiple objects, and diverse resource states.
- [ ] Inspect responses, DB, queues, files, and audits — not just HTTP status codes.
- [ ] Review new features whenever modifying policies or adding endpoints/workers.

## Key Takeaways

**IDOR is the manifestation of using direct object references without full authorization checks; BOLA is the object-level authorization flaw that can arise in any API accepting object references.** Successful authentication, generic roles, hard-to-guess IDs, or hidden UI elements never suffice to authorize a resource. Every PEP must check **subject – action – resource – context**, tenant scope, role assignments, owner/ACL/relationships, and required ABAC attributes. Enforce properly on the server and in queries, block whenever Permit is missing, secure list/export/bulk/GraphQL/workers, and mitigate TOCTOU. Auditing alongside cross-user, cross-tenant, and side-effect tests proves the system truly prevents BOLA.
