# Resource in Authorization Models

In an authorization system, a **resource** is **the object on which a subject wants to perform an action**. A resource can be a database record, file, project, organization, business function, or dataset. When a user sends a request to “view document D-101”, the system must not only know who the user is and whether they have general read permissions, but also answer: **is this specific document D-101 within the scope this user is permitted to read?**

Resource is one of the four core elements of authorization: **subject, action, resource, context**. Authentication only establishes identity; an authorization decision needs to know the **target object** and its constraints. This lesson focuses on how to define, identify, model, and protect resources to implement RBAC, ABAC, object-level authorization, tenant isolation, and server-side auditing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a resource is and distinguish **resource type**, **resource instance**, and **resource collection** from API paths.
2. Identify resource attributes critical to authorization decisions: ID, tenant, owner, status, relationships, and sensitivity level.
3. Design permission scopes by object, tenant, and resource hierarchy; recognize when permissions can or cannot be inherited.
4. Explain how RBAC, ABAC, and relationship-based controls use resource data.
5. Implement server-side resource retrieval and checks following **deny by default**, reducing IDOR/BOLA risks and leaks through list APIs.
6. Build a test matrix covering legitimate access, horizontal privilege escalation, vertical privilege escalation, and cross-tenant access.

## 2. What Is a Resource?

Consider a work-management platform shared by multiple businesses. We have the following resource types:

| Resource Type | Resource Instance | Actions That May Be Controlled |
|---|---|---|
| Organization/Tenant | Organization T-ALPHA | View settings, invite members, manage roles |
| Project | Project P-10 in T-ALPHA | View, edit, archive, add members |
| Document | Document D-101 in P-10 | Read, edit, download, share, delete |
| Invoice | Invoice I-500 in T-ALPHA | View, issue, void, export PDF |
| User profile | Profile U-25 | Read, edit, hide sensitive fields |
| Report collection | List of reports in a tenant | List, filter, export data |

A resource is **something that must be protected according to system policy**. It does not necessarily map 1:1 to a database table: an operation like “export all reports for a tenant” also requires an authorization decision even if the result aggregates data from multiple tables.

Distinguish three levels:

- **Resource type:** class of objects, such as Document. Commonly used to name permissions like **document:read**.
- **Resource instance:** a specific object, such as Document D-101. This is where owner, tenant, status, share list, and object-specific constraints are checked.
- **Resource collection:** a set of objects, such as “all documents I can view”. Listing permission must be paired with **data filtering**, rather than inferring permission to view every item.

**Example:** An has the **document:read:own** permission (read documents she owns). That does not mean An can read every Document; the decision on D-101 is **allow** only if D-101 truly belongs to An's scope and meets all other conditions.

### A Resource Is Not Identical to a URL

The path **GET /api/documents/D-101** is one way to **reference** a resource over an API. The resource being authorized is **document D-101**, not the URL string itself.

A document may be accessible through multiple paths:

- Detail API: **GET /api/documents/D-101**.
- Project-scoped API: **GET /api/projects/P-10/documents/D-101**.
- GraphQL query fetching a node or related field.
- Background job exporting PDFs or sending notifications with document attachments.

If you protect only one path, other access paths can bypass controls. Therefore, the rule is that **every path capable of reading or modifying the same resource must enforce the same appropriate policy**, typically consolidated in a shared service or policy layer.

## 3. Resource in the Subject – Action – Resource – Context Quad

An authorization request can be represented as:

**Permit(subject, action, resource, context) → Allow or Deny**

Example of a single request:

| Component | Value | Trusted Source to Use |
|---|---|---|
| Subject | User U-17, member of tenant T-ALPHA, holds document:read:own | Principal authenticated by server; permissions/membership verified by server |
| Action | document:read | Operation determined by server from API/use case |
| Resource | Document D-101, ownerId=U-17, tenantId=T-ALPHA | Data fetched from trusted storage |
| Context | Working tenant T-ALPHA; document not locked; access timestamp | Context controlled or verified by server |

An owner-read policy can be stated as:

> Allow when the subject has permission to read their own documents, the subject and resource belong to the same tenant, and resource.ownerId equals subject.userId. Otherwise deny.

A small change in the resource changes the decision:

- Changing **resource.ownerId** from U-17 to U-29 → U-17 no longer meets the “own” condition.
- Changing **resource.tenantId** to T-BETA → an administrator of T-ALPHA is still not implicitly permitted access.
- Changing **resource.status** to “locked” → editing may be blocked even if the user retains read permission.

Thus, **roles and permissions are not the entire decision**. Policies must inspect the target resource and resource-related data.

## 4. Identifiers and Boundaries of a Resource

To implement object-level permissions, design resources with sufficient clarity around the following aspects.

### 4.1. Resource ID: Knowing Exactly Which Object Is Requested

Each object should have a stable identifier within its defined scope, such as **D-101** or a UUID. Identifiers may be unique only within a single tenant, in which case the logical key can be the **(tenantId, documentId)** pair.

An ID is an **input to look up an object**, not **proof of access permission**. Changing an ID from D-101 to D-102 in a URL must not let a user view someone else's document. Hard-to-guess UUIDs do not replace authorization checks.

When an endpoint accepts multiple IDs (such as a bulk operation), it must check the **entire set of resources**; checking only the first ID or checking general endpoint permission is insufficient.

### 4.2. Tenant ID: Isolation Boundary Between Organizations/Customers

In multi-tenant applications, **tenantId** specifies which data space a resource belongs to. A user with the Admin role in T-ALPHA usually has privileges **only inside T-ALPHA**; they do not automatically gain access to D-900 in T-BETA.

A client-proposed active tenant must be **verified by the server** via membership or an appropriate authorization mechanism. Do not treat an **X-Tenant-ID** header, request body field, or query parameter sent by the client as sufficient basis to grant access.

If a resource is shared across tenants for business reasons, design dedicated sharing mechanisms and permissions with auditing instead of removing tenant-isolation checks altogether.

### 4.3. Owner and Relationships to the Subject

The **ownerId** attribute helps express rules like “only the owner may edit”. However, the “owner” is not always the resource creator: ownership can be transferred, whereas createdBy is historical metadata.

Beyond ownership, permissions can rely on relationships:

- User is a member of the project containing the document.
- User has been shared read or edit access on the document.
- User manages a group authorized to approve invoices.
- Service account is delegated to run a workflow on a specific resource.

All such relationships must be managed in a trusted source and checked at the appropriate time, avoiding reading allowed-user lists from a caller-supplied payload.

### 4.4. State and Business Attributes

Resources can carry attributes such as **status, classification, departmentId, createdAt, visibility**. Policies based on these attributes are a form of ABAC.

Example: Editors may update a document only when **status=draft**. Once status transitions to **approved**, the same subject may have read-only access. Similarly, data classified as “confidential” may require additional permissions or conditions before download.

Distinguish attributes **used to authorize access** from attributes **editable by the client**. If a client sends status=draft to pass a check, the policy can be bypassed. During updates, the server must rely on trusted state, protect fields such as ownerId/tenantId, and re-verify conditions before writing.

## 5. Resources Can Form Trees or Graphs

In real systems, resources often have hierarchical relationships:

~~~mermaid
flowchart TD
    T["Tenant T-ALPHA"] --> P["Project P-10"]
    P --> D1["Document D-101"]
    P --> D2["Document D-102"]
    T --> B["Billing"]
    B --> I["Invoice I-500"]
~~~

This tree helps answer: which project does a document belong to, which tenant owns the project, and whether parent-level permissions affect children.

**Do not assume parent permissions automatically inherit down to all children.** Inheritance rules must be explicitly specified per action type. For example:

| Parent-Level Permission | How Might It Affect Children? | What Must Be Specified |
|---|---|---|
| project:read | May allow viewing project overview info | Does it automatically allow reading all documents, including private ones? |
| project:manage_members | Allows changing project members | Does it automatically allow reading confidential content of other members? |
| tenant:billing_admin | Can manage invoices within the tenant | Does it grant access to project documents? Usually no |
| tenant:admin | May include administrative permissions over some resources | Scope, exceptions, and sensitive data must be clearly documented |

If policy states that members of Project P-10 can view Document D-101, the check must verify that **D-101 actually belongs to P-10**. A path like **/projects/P-10/documents/D-101** supplied by the client does not prove parent–child membership; the server must verify the true data.

For resources with multiple parents or sharing links, the structure becomes a **relationship graph** rather than a tree. In that case, a relationship-based authorization model (often called ReBAC) may fit better than relying solely on a single ownerId.

## 6. Designing Resource Granularity

Choosing the wrong granularity introduces vulnerabilities or makes policies unmanageable.

| Control Level | Question to Resolve | Risk if Omitted |
|---|---|---|
| **Function/API** | Is the subject allowed to perform action DELETE? | Read-only user invokes delete endpoint (BFLA) |
| **Resource type** | Does the subject have permission document:read? | General permission gets interpreted as full access to every document |
| **Specific object** | Can the subject read Document D-101? | Swapping IDs reveals others' records (IDOR/BOLA) |
| **Resource collection** | Which documents may appear in lists/aggregations? | List, search, or export APIs leak out-of-scope objects |
| **Data field** | May the subject see ownerEmail, salary, secretNotes? | Returning entire objects when permission only allows basic data |
| **Relationship/tenant** | Which tenant and project does the resource belong to? | Permissions from one tenant accidentally affect another tenant |

**Data fields may require separate permissions.** For instance, a user may read customer info but not national IDs or payment history. In that case, checking **customer:read** is not enough; response serialization must enforce field-level policy or return a filtered DTO.

**Aggregation actions also require authorization.** Computing total revenue, counting documents, or exporting CSVs can leak information even when the API does not return individual resource details. Query scope and aggregated outputs must obey the defined policy.

## 7. How Do RBAC, ABAC, and Object-Level Permissions Use Resources?

All three control types can combine in a single request:

| Model | Primary Basis | Example with Document D-101 |
|---|---|---|
| **RBAC (Role-Based Access Control)** | Roles and assigned permissions | Editor has permission document:edit |
| **ABAC (Attribute-Based Access Control)** | Attributes of subject, resource, action, environment | Edit only if document status=draft and belongs to permitted department |
| **Relationship/object-level** | Relationship to the specific resource | Only owner or user granted shared edit access may edit |

A policy can combine them:

**Allow edit(D) if:**

1. Subject is authenticated and belongs to the tenant containing D.
2. Subject has permission **document:edit:own** and is owner of D, **or** has permission **document:edit:tenant** in that tenant.
3. D is in **draft** status and not locked.
4. No higher-priority blocking rule applies to D.

For example, an Editor in T-ALPHA cannot edit a document in T-BETA; an Editor with “own” edit permission also cannot edit a colleague's document. Having edit permission does not implicitly grant **share**, **approve**, or **delete**; those are distinct actions that may have separate policies.

For exception rules, define **precedence order** explicitly. A common design is **deny by default** and deny when any required condition fails. If explicit deny rules exist, how they interact with allow rules must also be consistently specified.

## 8. Server-Side Resource Authorization Enforcement

General flow for reading a private document:

~~~mermaid
flowchart TD
    A["Request GET /documents/:id"] --> B{"Valid authentication?"}
    B -- "No" --> C["401: authentication required"]
    B -- "Yes" --> D["Determine principal, tenant, action"]
    D --> E["Query resource in verified tenant"]
    E --> F{"Resource exists in scope?"}
    F -- "No" --> G["404: not found"]
    F -- "Yes" --> H{"Policy allows reading this resource?"}
    H -- "No" --> I["403: forbidden"]
    H -- "Yes" --> J["Filter fields by permission"]
    J --> K["Return data and record appropriate audit"]
~~~

The diagram illustrates a common response policy. Some systems return 404 instead of 403 to conceal the existence of unauthorized resources. Apply this consistently per API design; **never let error codes or error messages leak out-of-scope data**.

### 8.1. TypeScript Example: Load Resource Then Evaluate Policy

Assume authentication middleware has already verified the session/token, verified active tenant membership, and populated **req.principal** from trusted data. The repository retrieves resources by ID + tenant key; the example below focuses on the authorization decision.

~~~ts
type Permission =
  | "document:read:own"
  | "document:read:shared"
  | "document:read:tenant";

type Principal = {
  userId: string;
  activeTenantId: string; // Membership verified by server
  permissions: ReadonlySet<Permission>;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  sharedReaderIds: readonly string[];
  status: "draft" | "approved" | "archived";
  title: string;
  body: string;
};

function canReadDocument(subject: Principal, doc: Document): boolean {
  // Prevent permissions in one tenant from being used in another.
  if (subject.activeTenantId !== doc.tenantId) return false;

  const readTenant = subject.permissions.has("document:read:tenant");
  const readOwn =
    subject.permissions.has("document:read:own") &&
    subject.userId === doc.ownerId;
  const readShared =
    subject.permissions.has("document:read:shared") &&
    doc.sharedReaderIds.includes(subject.userId);

  return readTenant || readOwn || readShared;
}

app.get("/api/documents/:id", requireAuthentication, async (req, res) => {
  const subject = req.principal as Principal;

  // tenantId comes from the verified principal, not from the request.
  const doc = await documents.findByIdAndTenant(
    req.params.id,
    subject.activeTenantId
  );
  if (!doc) return res.sendStatus(404);
  if (!canReadDocument(subject, doc)) return res.sendStatus(403);

  // Return only fields allowed by the API and policy.
  return res.status(200).json({
    id: doc.id,
    title: doc.title,
    body: doc.body,
    status: doc.status,
  });
});
~~~

Permissions **document:read:tenant**, **document:read:own**, and **document:read:shared** must be assigned according to the system's own policy. Having a user's ID in sharedReaderIds allows reading only when they also hold **document:read:shared** and belong to the same tenant in this model; cross-tenant sharing models must be designed separately.

**Key takeaways from the code:**

- **Authentication** creates a trusted principal; it does not implicitly allow reading every document.
- **Resource lookup** uses the verified tenant, preventing arbitrary lookups outside the tenant; objects not found in scope return 404.
- **Policy** inspects the exact retrieved object. Having read permission on the Document type is insufficient if the subject does not satisfy owner/shared/tenant relationships.
- **Response DTO** returns only intended fields; if certain fields are sensitive, add field-level checks before including them in the response.
- Create, update, delete, approve, or share APIs must have **separate authorization decisions per action**.

### 8.2. List Queries Must Filter at the Data Source

A classic bug occurs when a detail endpoint checks the owner, yet **GET /documents** returns all documents in the tenant. Permission rules must apply to **every row** in search results.

Illustrative SQL example, with parameters safely bound from the principal and server policy:

~~~sql
SELECT d.id, d.tenant_id, d.owner_id, d.title, d.status
FROM documents AS d
WHERE d.tenant_id = :active_tenant_id
  AND (
    :can_read_tenant = TRUE
    OR (:can_read_own = TRUE AND d.owner_id = :user_id)
    OR (
      :can_read_shared = TRUE
      AND EXISTS (
        SELECT 1
        FROM document_readers AS dr
        WHERE dr.document_id = d.id
          AND dr.tenant_id = d.tenant_id
          AND dr.user_id = :user_id
      )
    )
  );
~~~

Ensure pagination, **COUNT**, search, exports, and statistics apply the **same scope**. Do not paginate over the entire table and filter afterward on the client: that both leaks data and produces incorrect page counts/totals. When a document type has additional conditions (e.g., classification), add those constraints to both queries and detail policies.

### 8.3. Resource Updates and Concurrent Changes

For write operations, checking a loaded record and waiting before writing can introduce **TOCTOU** (time-of-check to time-of-use) bugs. In the meantime, ownership or document status might change.

One approach is to execute conditional updates inside a transaction:

~~~sql
UPDATE documents
SET title = :new_title, version = version + 1
WHERE id = :document_id
  AND tenant_id = :active_tenant_id
  AND owner_id = :user_id
  AND status = 'draft'
  AND version = :expected_version;
~~~

This statement only illustrates the **owner may edit draft** policy, assuming functional edit permission was previously verified by the server. The application must inspect the updated row count; **0 rows** can mean the resource does not exist, permissions no longer suffice, state changed, or a version conflict occurred. Never automatically treat 0 rows as success.

If policy allows administrators to edit documents they do not own, include a controlled branch or permission expression accordingly. For multi-table operations, use transactions and re-verify critical conditions against current data to avoid partial writes after permissions have changed.

## 9. Common Mistakes When Modeling Resources

### Mistake 1: Assuming Knowing an ID Means Having Permission

~~~ts
// WRONG: Successful login does not prove permission on documentId.
app.get("/api/documents/:id", requireAuthentication, async (req, res) => {
  return res.json(await documents.findById(req.params.id));
});
~~~

Users can change the ID to access someone else's document. This is a manifestation of **IDOR (Insecure Direct Object Reference)**, often categorized under **BOLA (Broken Object Level Authorization)** in API security. Using hard-to-guess UUIDs only reduces ID predictability; it does not fix the policy flaw.

### Mistake 2: Trusting Client-Supplied Tenant or Owner

~~~ts
// WRONG: Client-sent tenantId is not proof of membership.
const doc = await documents.findByIdAndTenant(
  req.params.id,
  req.headers["x-tenant-id"]
);
~~~

Derive the active tenant from server-verified information. When a user belongs to multiple tenants, tenant selection must be paired with membership and permission verification.

### Mistake 3: Checking Permissions Only on Parent Resource or in UI

A user permitted to view Project P-10 is not necessarily permitted to read Document D-101 if that document is private. Similarly, hiding a “Delete” button in the UI does not block a direct DELETE request. Permission inheritance must follow explicit rules, and decisions must be enforced on the server against the target object.

### Mistake 4: Protecting Detail Endpoints While Forgetting List, Search, Export, Bulk Actions

List APIs, search results, and summary reports can return data from out-of-scope resources. Bulk action APIs can accidentally check one item while modifying the whole batch. Every item must be evaluated against policy; for bulk actions, predefine **all-or-nothing** versus **partial success** behavior along with safe response payloads.

### Mistake 5: Evaluating Permissions with Stale Attributes

Permissions can be revoked, owners changed, resources transitioned, or members removed from a tenant. Caching can improve performance, but it must have expiration and invalidation strategies suited to sensitivity. For critical changes, evaluate policy against the latest state before executing side effects.

## 10. How Should Resource Policies Be Managed and Audited?

A useful resource specification for development and security teams should state:

- **Resource type and ID:** object name, identifying key, uniqueness scope within each tenant.
- **Boundaries and relationships:** tenantId, parentId, owner, sharing, project/group roles.
- **Sensitive actions:** read, create, update, delete, approve, share, export, or domain-specific actions.
- **Applicable policy:** required roles/permissions, attribute conditions, inheritance rules, and exceptions.
- **Trusted data sources:** which attributes come from DB or policy service; which attributes are mutable and how they are verified.
- **Deny behavior:** status code, response body, and whether resource existence is concealed.
- **Audit:** who requested which action on which resource type/ID, which tenant, timestamp, allow/deny result, policy version or reason.

In separated architectures, the **PEP (Policy Enforcement Point)** enforces allow/block decisions (e.g., the service), while the **PDP (Policy Decision Point)** computes the decision (a policy function or policy engine). Whether split into separate systems or not, all access paths to a resource should share the same permission semantics and trusted attribute sources.

Minimal audit record example:

~~~json
{
  "subjectId": "U-17",
  "action": "document:read",
  "resourceType": "Document",
  "resourceId": "D-102",
  "tenantId": "T-ALPHA",
  "decision": "DENY",
  "reason": "NOT_OWNER_OR_SHARED",
  "policyVersion": "v4"
}
~~~

Record only data needed for traceability; **do not log access tokens, passwords, or sensitive resource contents**. For write actions, retain an appropriate trail of changes and actors.

## 11. Resource Authorization Test Matrix

Assume:

- An (U-17) belongs to T-ALPHA, holding **document:read:own** and **document:edit:own**.
- Binh (U-29) belongs to T-ALPHA, owning D-102.
- Chi (U-80) belongs to T-BETA, owning D-900.
- D-101 is owned by An in draft status; D-102 is owned by Binh; D-900 is in another tenant.
- T-ALPHA Admin can read all documents in T-ALPHA but has no system-wide permissions.

| Test Case | Action/Resource | Expected |
|---|---|---|
| 1. Unauthenticated | No session, read D-101 | 401 for resources requiring authentication |
| 2. Valid owner | An reads D-101 | Allow |
| 3. Different owner | An reads D-102 | Deny (e.g., 403) |
| 4. Different tenant | An reads D-900 | Deny; may return 404 to hide existence |
| 5. Scoped admin permission | T-ALPHA Admin reads D-102 | Allow |
| 6. Cross-tenant admin | T-ALPHA Admin reads D-900 | Deny |
| 7. Shared permission missing | An is shared D-102 without document:read:shared | Deny under illustrative policy |
| 8. Valid shared permission | An has document:read:shared and is shared D-102 | Allow |
| 9. Parent route swap | Access D-900 via /projects/P-10/documents/D-900 | Must not bypass D-900's actual boundaries |
| 10. Status-based edit block | An edits D-101 after transition to approved | Deny |
| 11. List query | An lists/searches/exports documents | Return only permitted resources; counts also scoped |
| 12. Bulk operation | An submits edits for both D-101 and D-102 | Must not edit D-102; partial/atomic behavior matches spec |
| 13. Request tenant tamper | Client swaps header tenantId=T-BETA | Must not select tenant without server-verified membership |
| 14. Field-level permission | An can read document but lacks permission for sensitive notes | Do not return sensitive fields |
| 15. Concurrent owner change | D-101 owner changes right before An writes | Must not write based on old owner if policy requires current owner |
| 16. Multiple access paths | Read D-102 via REST, GraphQL, export, or background job | Equivalent decision under same policy and appropriate principal |

When writing automated tests, build fixtures with **at least two users in the same tenant, one user in another tenant, resources with different owners, varying roles/permissions, and multiple resource states**. Verify not only HTTP status codes but also **payloads, record counts, appropriate log records, and actual side effects**.

Crucially, a denied request that still mutated the database or included sensitive data in the response remains an authorization bug.

## 12. Scenario Exercise

An API serves **GET /api/projects/P-10/documents**. The server checks that An is a member of P-10 and fetches all documents with projectId=P-10. Among them are D-101 public to project members, D-102 restricted to owner Binh, and D-103 marked confidential.

**Questions:**

1. What is the resource collection and what are the resource instances?
2. Why does checking view permission on Project P-10 alone not prove read permission for D-101, D-102, and D-103?
3. What should the API do to avoid leaking D-102 and D-103 through lists, COUNT, search, and exports?
4. If the client passes a different projectId in the URL, which relationships must the backend verify for each document?
5. If An has permission to read D-101's content but not the secretNotes field, at what level must permission be enforced?

**Suggested Answers:**

1. The list of documents under P-10 is the collection; D-101, D-102, and D-103 are instances.
2. Project view permission does not automatically imply permission to view every document; per-document privacy and classification policies still apply.
3. Apply policy per document and filter at the data source; all list/search/count/export APIs must share the same scope.
4. Verify that the document actually belongs to P-10 and that P-10 belongs to an authorized tenant; do not trust client-combined IDs.
5. Enforce field/attribute-level controls and filter the DTO before returning the response.

## Key Takeaways

**A resource is the actual object affected by an action and must be authorized by its exact identity, scope, and current state.** Model resources by **type, instance, collection, parent–child relationships, tenant, owner, and attributes**; then enforce policies consistently on the server across every action, access path, and result set. A valid session, a broad role, a matching URL, or an unguessable ID **never replaces** an authorization decision on the specific resource.