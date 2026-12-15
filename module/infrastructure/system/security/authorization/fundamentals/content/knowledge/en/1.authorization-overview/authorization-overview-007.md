# Resources That Need Protection

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what a **resource** is in authorization and distinguish a resource from a URL, a database record, or a user role.
2. List the resources that need protection in a system, including derived data, attachments, sensitive fields, and collection operations.
3. Define ownership boundaries, organization/tenant boundaries, parent–child relationships, and the required granularity of control for each resource.
4. Describe how the server uses **subject, action, resource, and context** to make authorization decisions.
5. Identify and test for cross-object access, cross-tenant access, and data leaks via lists, exports, and related APIs.

## 1. What Is a Resource in Authorization?

A **resource** is an object, collection of objects, piece of data, or capability to which the system must control access. A resource answers the question: **"What is the subject trying to act upon?"** A request is authorized when policy allows the subject to perform a **specific action** on a **specific resource**, in a **specific context**.

Example in a multi-tenant document management application:

- **Subject:** employee Minh, authenticated and a member of tenant `T-A`.
- **Action:** `document.read`.
- **Resource:** document `doc-481` belonging to `project-12`, tenant `T-A`.
- **Context:** valid login session, active membership, document not locked by a business workflow.

The fact that Minh **authenticated** successfully only proves the system knows who Minh is. It does not prove Minh is allowed to read `doc-481`. **Authorization** must verify the relationship between Minh, read permission, the target document, and the context. This is the recurring foundation when studying RBAC (role-based), ABAC (attribute-based), object-level and tenant-level permissions, auditing, and access testing.

### How Does a Resource Differ from a URL, ID, and Permission?

| Concept | Role | Example |
| --- | --- | --- |
| **Resource** | What is being protected; can be an object, field, collection, or business operation | Document `doc-481` and its attachments |
| **Resource ID** | Identifier key the system uses to look up the object | `doc-481` or a UUID |
| **URL/API route** | Access path to the resource; multiple routes can point to the same resource | `GET /documents/doc-481`, `GET /projects/12/documents/481` |
| **Action/permission** | What the subject wants to do with the resource | `document.read`, `document.update`, `document.share` |
| **Subject** | User, service, or process making the request | `user-7`, sync service account |
| **Context** | Conditions at authorization evaluation time | Active tenant, timestamp, record state |

A URL does **not automatically** map one-to-one to a single resource: `GET /invoices` touches a **collection of invoices**, whereas `GET /invoices/42` touches **invoice number 42**. Conversely, a single document may surface through a detail API, a file download API, a search API, and an export job. Every access path must preserve the same authorization boundaries.

**Never treat an unguessable ID as an access permission.** UUIDs, long slugs, share links, or file keys are merely locators, unless the system explicitly designs a capability token with its own scope, expiration, and verification mechanism. A user knowing a document's ID does not mean they are allowed to view it.

## 2. Types of Resources Often Overlooked

The most obvious parts of an application are primary records like users, projects, and orders. However, the boundary needing protection is broader.

| Resource to protect | Actions requiring authorization | Risk if only checking authentication |
| --- | --- | --- |
| Individual objects: documents, invoices, tickets | Read, update, delete, approve, transition status | Accessing someone else's record by ID (IDOR/BOLA) |
| Collections: invoice lists, search results | List, filter, count, aggregate | Another tenant's data appearing in lists or aggregate metrics |
| Relationships: project members, share recipients | Add, remove, change role, grant share | Self-granting permissions or pulling external-tenant users into a project |
| Sensitive fields: salary, payment info, tokens | Read field, edit field, export field | API returning the whole object even though only some fields are viewable |
| Files and copies: images, PDF contracts, thumbnails, backups | Upload, read, download, delete | Direct file URLs or storage paths bypassing the main API |
| Derived resources: reports, CSV exports, previews | Create, fetch result, download | Jobs/download paths leaking data beyond the original request's permissions |
| Background jobs and status: export jobs, import jobs | Create, check status, cancel, fetch result | Reading another user's job output by knowing `jobId` |
| Privileged functions: lock account, approve, refund | Execute operation | An "admin-only" endpoint missing object-scope checks |

Beyond persistent data, the system must also protect **the capability to perform actions**. For example, `payment.refund` must be evaluated against the specific transaction, amount, state, and processing scope, even though the action does not create a new user-visible resource.

### Parent Resources, Child Resources, and Dependencies

Consider this business hierarchy:

~~~text
Tenant T-A
└── Project P-12
    ├── Document D-481
    │   └── Attachment F-9
    └── Export Job J-4
Tenant T-B
└── Project P-87
    └── Document D-900
~~~

A request `GET /tenants/T-A/projects/P-12/documents/D-481/attachments/F-9` must verify **actual relationships on the server**, not merely that those IDs appear next to each other in the path:

1. Does the requester hold an active membership in `T-A`?
2. Does `P-12` actually belong to `T-A`?
3. Does `D-481` actually belong to `P-12`?
4. Does `F-9` actually belong to `D-481`?
5. Is the subject permitted to **download the file** (distinct from merely viewing metadata)?

If the client swaps only `F-9` for a file ID belonging to tenant `T-B` and the server still returns the content, the system has an object-level authorization flaw. **Permissions on a parent resource should not be extrapolated to all child resources when business rules have exceptions.** For example, someone allowed to view a project might not be allowed to view payroll contracts inside that project.

## 3. Defining Authorization Boundaries and Granularity

Before writing policies, build a "resource map" for each business flow. For every resource, answer at least:

| Design question | Information to determine |
| --- | --- |
| What is the actual resource? | `document`, `document.attachment`, `invoice`, `export_job`, query result set... |
| Where is the canonical identifier? | Server ID looked up from DB; parent and tenant IDs linked via trusted data |
| Who owns or manages it? | `owner_id`, shared members, project admins, tenant admins |
| What scope does the resource belong to? | Tenant, organization, workspace, project, group; is cross-scope allowed? |
| Which actions are distinct? | `read`, `create`, `update`, `delete`, `approve`, `share`, `download` |
| Which fields/states change permissions? | `classification`, `status`, lock flag, approver |
| Through which channels does the resource appear? | REST, GraphQL, search, export, WebSocket, background jobs, object storage |
| What audit trail is required? | Who did what to which resource, in which tenant, decided by which policy |

Granularity should track business rules. **Route-level RBAC** (for example, only users with role `editor` may call `PATCH /documents/:id`) may be necessary, but it is **insufficient**: two editors in the same tenant may only be allowed to edit documents they own. That is where the decision must also consider `owner_id`, sharing relationships, or document state (ABAC / object-level permissions).

Distinguishing examples:

| Decision scope | Example | Why it is needed |
| --- | --- | --- |
| Function level | Role `editor` may request document updates | Blocks action types outside the function's role |
| Tenant level | User must be an active member of the document's tenant | Blocks cross-company access |
| Object level | Editor only edits documents they own or are assigned | Blocks horizontal access |
| Field level | Only finance staff may view `bank_account` | Blocks sensitive data leaks when reading the same resource |
| State/context level | Approved documents cannot be edited unless unlocked via workflow | Protects business rules |

**Not all permissions are inherited.** Being allowed to read `project` does not automatically grant `document.delete`, `attachment.download`, or `membership.grant`. Establish explicit inheritance rules and define exceptions at the right level.

## 4. Trust Only Resources Resolved from Server-Side Data

Clients can send `documentId`, `tenantId`, `ownerId`, and `projectId`, but these values are **untrusted input**. The server must use the authenticated identity and stored data to determine the true resource and relationships.

Example request:

~~~http
GET /api/tenants/T-A/documents/D-481
Authorization: Bearer <access-token>
~~~

Access cannot be granted merely because the token is valid or the URL contains `T-A`. You must verify that the subject is a valid member of the tenant **that actually owns `D-481`** and has `document.read` permission under policy. A client-selected tenant is only a request parameter, not proof of permission.

### Server-Side Verification Pattern

The TypeScript example illustrates a minimal policy: active tenant members may **read** normal documents; only an `editor` who owns the document may **edit** it.

~~~ts
type Subject = { userId: string };
type Membership = {
  tenantId: string;
  role: "viewer" | "editor" | "admin";
  status: "active" | "suspended";
};
type Document = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerId: string;
  classification: "normal" | "restricted";
  status: "draft" | "approved";
};

function canReadDocument(
  subject: Subject,
  membership: Membership | null,
  document: Document
): boolean {
  return membership !== null
    && membership.status === "active"
    && membership.tenantId === document.tenantId
    && (document.classification === "normal"
      || document.ownerId === subject.userId);
}

function canUpdateDocument(
  subject: Subject,
  membership: Membership | null,
  document: Document
): boolean {
  return membership !== null
    && membership.status === "active"
    && membership.tenantId === document.tenantId
    && membership.role === "editor"
    && document.ownerId === subject.userId
    && document.status === "draft";
}

async function getDocument(request: Request, documentId: string) {
  const subject = await requireAuthenticatedSubject(request);
  const document = await repository.findDocumentById(documentId);
  if (!document) return notFound();

  // Load membership from server using the document's actual tenant.
  const membership = await repository.findMembership(
    subject.userId,
    document.tenantId
  );
  if (!canReadDocument(subject, membership, document)) return notFound();

  // Return only fields permitted to be displayed.
  return ok(toAuthorizedDocumentView(document, subject, membership));
}
~~~

`requireAuthenticatedSubject`, `repository`, and the response helpers here are **illustrative** components, not an existing library. A real policy must be tailored to business rules: for instance, whether an `admin` can read restricted documents, whether sharing permissions exist, and how edit permissions for non-owners are defined.

The key point in the example is that membership is looked up using `document.tenantId` **from the real record**. The server must never accept a client-supplied `ownerId` and trust it as the document owner.

### Enforcement at Data Queries

For lists, scope filtering must be applied **before** pagination, counting, or aggregation:

~~~sql
SELECT d.id, d.title, d.project_id
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
WHERE m.user_id = :authenticated_user_id
  AND m.status = 'active'
  AND d.tenant_id = :authorized_tenant_id
ORDER BY d.created_at DESC
LIMIT :page_size OFFSET :offset;
~~~

This query illustrates only the **tenant** filtering layer. The system must still add conditions for role, sharing, classification, or object-level policy where applicable. Avoid fetching all data and filtering in the browser or after computing totals and pagination: results could leak counts, leak records, or break pagination.

For updates, binding object constraints directly in the write operation reduces the risk of data changing between check and execution:

~~~sql
UPDATE documents
SET status = 'approved'
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND owner_id = :authenticated_user_id
  AND status = 'draft'
RETURNING id;
~~~

This is only an example where **business rules allow the owner to approve a document**. If approval must be performed by someone else, the policy and SQL conditions must reflect that rule. When a decision spans multiple records or steps, keep checks and mutations inside the same transaction or apply appropriate synchronization mechanisms to avoid *time-of-check/time-of-use* (TOCTOU) flaws.

## 5. Common Pathways That Leak Resources

### 5.1. Horizontal Object Access and Cross-Tenant Access

A user in tenant `T-A` tries changing a document ID from `D-481` to `D-900`, which belongs to `T-B`. If the server only verifies "is logged in" or "has role editor" and returns `D-900`, this is **Broken Object Level Authorization (BOLA)**, often manifested as **Insecure Direct Object Reference (IDOR)**. Using hard-to-guess UUIDs only reduces ID guessing; it does not fix broken authorization decisions.

The same flaw occurs **within the same tenant** when policy allows only the document owner to edit, yet editor A swaps the ID to editor B's document and succeeds in editing it.

### 5.2. Lists, Statistics, and Filters

`GET /documents?tenantId=T-B` must not trust the caller-selected tenant. It must filter by tenants the subject has access to, along with per-resource conditions. Count APIs, dashboards, and autocomplete endpoints are also data-read surfaces: returning `count=87` confidential documents can still leak information even without returning details.

Also audit **search**, **sort/filter**, **pagination cursors**, **GraphQL resolvers**, and **bulk endpoints**. For bulk updates, the server must verify every single object or run a query constrained to the full authorized scope, and clearly define behavior when part of the batch is unauthorized.

### 5.3. Attachments, Download Links, and CDNs

The document-read API may enforce permissions, while direct URLs to object storage remain public. When issuing a signed URL, the server must verify **download** permission on the actual file, verify which document/tenant the file belongs to, and bound the URL's lifetime and scope. Never sign an arbitrary `storageKey` sent by the client. Access rules at CDNs, caches, and thumbnail variants must match the source resource.

### 5.4. Exports, Background Jobs, and Asynchronous Notifications

Examine both moments: **creating** a report and **downloading** its output. Creating job `J-4` does not mean anyone else knowing `J-4` may download the result. A worker running under a service account with broad data access must carry or reconstruct the requester's **authorized scope**; avoid exporting an entire tenant's data merely because the worker holds technical privileges. When permissions are revoked, the design must specify whether previously generated outputs remain downloadable.

WebSocket/subscription streams, events, webhooks, and notifications can also carry resource data; channel subscriptions and emitted payloads must be checked against authorized scope.

### 5.5. Metadata, Errors, and Caches

HTTP responses can inadvertently confirm that "document `D-900` exists" through differing error messages. Depending on product requirements, the server can return **404** for objects that do not exist or whose existence the caller is not permitted to know, and **403** when the caller knows the resource but is denied access. Pick a consistent convention and avoid putting sensitive names, owners, or tenants in error responses.

Caches must also be keyed by the appropriate scope (such as resource, tenant, user, permissions, or policy version) and invalidated when permissions change. A response authorized for A must never be reused for B simply because the URL matches.

## 6. Process for Determining and Enforcing Resource Permissions

~~~mermaid
flowchart TD
    A["Request: subject + action + resourceId"] --> B["Authenticate subject"]
    B --> C["Resolve real resource from server"]
    C --> D["Load tenant, owner, relationships, state"]
    D --> E["Evaluate policy with subject/action/context"]
    E --> F{"Allowed?"}
    F -->|No| G["Deny without leaking data"]
    F -->|Yes| H["Operate within exact scope"]
    H --> I["Restrict fields/results & record audit"]
    G --> J["Record appropriate denial audit"]
~~~

In implementation, policy evaluation can be centralized in a shared function or policy engine, but **enforcement points** must remain on the server across every access path. Global role-checking middleware solves only one layer; handlers, services, or the data layer must still constrain the actual resource.

Design principles:

1. **Deny by default:** if no policy matches a subject–action–resource tuple, deny access.
2. **Bind to canonical data:** resolve owner, tenant, and parent–child relationships from trusted data; never use client claims as proof of permission.
3. **Least privilege:** define `read`, `download`, `share`, `approve`, and `delete` separately whenever their risks differ.
4. **Enforce before access or write:** evaluate policy before disclosing content and bind constraints into update queries to reduce race conditions.
5. **Do not skip secondary paths:** apply the same boundaries to lists, search, exports, jobs, files, caches, and events.
6. **Useful auditing:** log subject, action, resource type/ID, tenant, timestamp, allow/deny outcome, and reason/policy code at an appropriate level; avoid logging sensitive content or tokens.

### Distinguishing Policy from Data Labeling

Storing `owner_id`, `tenant_id`, `classification`, or `role` in the database is **not yet** access control. Those attributes become protective boundaries only when backed by a correct policy and when **every access** goes through that policy. A table with a `tenant_id` column queried without a tenant filter can still leak all data.

## 7. Scenario Exercises and Testing

Suppose a product has the following policy:

- Any **active member** of a tenant may read `normal` documents in that tenant.
- `restricted` documents may only be read by the document owner.
- Only an **active editor** may edit **documents they own**, and only when the document is in `draft` status.
- No one may access another tenant's documents without an active membership in the tenant owning that document.

Sample data:

| Object | Tenant | Owner | Classification | Status |
| --- | --- | --- | --- | --- |
| `D-1` | `T-A` | Minh | `normal` | `draft` |
| `D-2` | `T-A` | Lan | `restricted` | `draft` |
| `D-3` | `T-B` | Hoa | `normal` | `draft` |
| `D-4` | `T-A` | Minh | `normal` | `approved` |

Minh has role `editor` in `T-A`; Lan has role `viewer` in `T-A`; Hoa has role `editor` in `T-B`. All three memberships are `active`.

| Request | Expected outcome | Reason |
| --- | --- | --- |
| Minh reads `D-1` | Allow | Same tenant, normal document |
| Minh reads `D-2` | Deny | Restricted, not owner |
| Lan reads `D-1` | Allow | Active viewer in same tenant, normal document |
| Minh edits `D-1` | Allow | Editor, owner, draft |
| Minh edits `D-2` | Deny | Not owner |
| Lan edits `D-2` | Deny | Viewer has no edit permission even as owner |
| Minh edits `D-4` | Deny | Document is already approved |
| Hoa reads `D-1` | Deny | No membership in `T-A` |

**Hands-on exercise:** Design `GET /documents`, `GET /documents/:id`, `PATCH /documents/:id`, and `GET /documents/:id/attachments/:fileId` according to the policy above. Address explicitly:

1. On the list endpoint, where do you filter resources by tenant, classification, and membership so records, total counts, and pagination metadata are not leaked?
2. If a user replaces `fileId` with a file belonging to another document, which relationships must the server verify?
3. If Minh's membership is changed to `suspended` while the login session is still valid, how do request outcomes change?
4. If a CSV export API exists, at which points must permissions to create the job and download the result file be checked?

**Reference guidance:** the list must return only the subset the subject is allowed to read and apply permission filters before pagination/counting; the file must actually belong to the document and the subject must have download permission; a `suspended` membership denies all described operations even while the session remains valid; both export creation and result retrieval must enforce appropriate policy, including cases where permissions have since changed.

When writing automated tests, combine checks for **horizontal access** (same tenant, different owner), **vertical access** (viewer calling editor/admin actions), **cross-tenant access**, **mismatched parent–child relationships**, **state transitions**, **permission revocation**, **sensitive fields**, **list/aggregate/bulk**, and **file download paths**. Always include both allowed and denied cases; tests checking only "succeeds with a token" do not prove authorization is correct.

## Takeaways

A resource needing protection is defined by **object identity, ownership/tenant scope, relationships, actions, and exposable data**, not merely by a route or ID. Authentication tells us **who is calling**; authorization must decide **what that caller can do with this specific resource, in the current context**. To prevent BOLA/IDOR and tenant data leaks, resolve resources on the server, enforce policy at the proper granularity across all access paths, and test denied cases as well.
