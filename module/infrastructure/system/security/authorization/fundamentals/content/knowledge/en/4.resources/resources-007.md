# Resource relationship in authorization

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization decisions are typically represented by the four-tuple **subject – action – resource – context**. When a resource stands alone, permission checks can be fairly simple. However, real-world systems typically have **resources linked to other resources**: a document belongs to a folder, a folder belongs to a project, a project belongs to a tenant; an invoice belongs to an order; a report aggregates data from multiple sources.

These links are called **resource relationships**. Understanding and properly verifying relationships is essential for implementing object-level permissions, scoped RBAC, ABAC, Relationship-Based Access Control (ReBAC), and multi-tenant access control. A single flaw in relationship verification can turn a valid request for resource A into unauthorized access to resource B.

## 1. What is a resource relationship?

A **resource relationship** is a typed, meaningful link between two or more resources. For example:

- Document `doc_17` **resides in** folder `folder_7`.
- Folder `folder_7` **belongs to** project `project_3`.
- Project `project_3` **belongs to** tenant `org_a`.
- Invoice `invoice_8` is **derived from** order `order_12`.
- Dashboard `dashboard_5` **references** data source `dataset_2`.

A relationship is often modeled as a tuple:

```text
(sourceResource, relation, targetResource)

(document:doc_17, parent, folder:folder_7)
(folder:folder_7, project, project:project_3)
(project:project_3, tenant, tenant:org_a)
```

Each relationship states **a structural fact about resources**, but does not by itself state that a subject may read, edit, delete, or share a resource. The **authorization policy** decides which relationships are used to derive permissions and for which actions.

For example, a document having a `parent` relationship with a folder does not mean everyone allowed to read the folder can read confidential documents. The system must explicitly specify which documents inherit permissions, whether the relationship is trusted, and any exception conditions.

## 2. Common types of resource relationships

| Relationship | Illustration | Business meaning | Authorization considerations |
| --- | --- | --- | --- |
| **Structural ownership** (`belongs_to`, `tenant`) | Project belongs to tenant | Administrative scope and data isolation | Do not apply tenant A roles to tenant B resources |
| **Parent – child** (`parent`, `contains`) | Folder contains document | Forms a hierarchy tree | Inheritance exists only if defined by policy |
| **Reference** (`references`, `linked_to`) | Report uses dataset | Data dependency or business link | Permission to view the report does not implicitly grant permission to view the source dataset |
| **Provenance** (`derived_from`) | Invoice generated from order | Workflow link, consistency check | May require checking operation rights on both if business logic demands |
| **Component** (`part_of`) | Line item belongs to invoice | Child object lifecycle bound to parent object | Must verify the child ID actually belongs to the requested parent |
| **Share link** (`shared_with`) | Document shared with another project | Access through an authorized mechanism | Requires an approved cross-scope sharing workflow |

Use **explicit, meaningful relationship names** rather than a generic attribute like `relatedId`, because two link types can lead to completely different policies. A `references` relationship typically expresses only dependency; a `parent` relationship may serve permission inference within a controlled scope.

### Resource–resource vs. subject–resource relationships

In relationship-based authorization systems (**ReBAC**), two groups of links must be distinguished:

1. **Resource–resource:** `doc_17 parent folder_7`, `folder_7 project project_3`. These links define the structure or scope of resources.
2. **Subject–resource:** `usr_42 owner doc_17`, `usr_51 viewer folder_7`, `group_finance editor project_3`. These links express a subject's standing relative to a resource.

When combining links using **policy rules**, the system can infer permissions on an object. However, the mere existence of a path in the graph is **not enough** to conclude access is permitted; only paths and inferences recognized by policy take effect.

## 3. Modeling relationships as trees and graphs

Suppose a document management application has the following structure:

```mermaid
flowchart TD
    T[Tenant org_a] --> P[Project project_3]
    P --> F[Folder folder_7]
    F --> D1[Document doc_17 - internal]
    F --> D2[Document doc_18 - restricted]
    U[User usr_51] -->|viewer on folder_7| F
    O[User usr_42] -->|owner of doc_18| D2
```

The graph shows that both documents belong to the same resource branch. If policy allows folder viewers to inherit read access for regular documents, `usr_51` can read `doc_17`. But if `restricted` documents **do not** inherit view permissions from folders, `usr_51` cannot read `doc_18` solely via the `viewer` relation on `folder_7`.

In tree-structured data, an object can have a single direct parent. In graph-structured data, a resource may relate to multiple parents or multiple collections. When **multiple link paths** exist, policy must clearly define how permissions are combined, whether multiple parents are allowed, how cyclic relationships are handled, and whether a weak link could accidentally broaden permissions.

### Do not confuse relationship existence with inherited permission

For example, `dataset_2` belongs to tenant A, while `dashboard_5` in tenant B references published aggregated outputs from that dataset. This **does not mean** tenant B members can call an API to read `dataset_2` directly. Dashboard view access may apply only to **approved published data**. If policy intends to support source sharing, an explicit, properly verified workflow is required.

## 4. How relationships affect RBAC, ABAC, and ReBAC

### RBAC: roles must be assigned to the proper resource scope

In RBAC, a subject is assigned roles such as `project_viewer`, `editor`, or `tenant_admin`. If a role is project-scoped, the system must determine whether the resource belongs to that project:

```text
allow read(document) when
    principal has role project_viewer at project_3
    AND document.parent.projectId == project_3
    AND document.tenantId == project_3.tenantId
```

The `project_viewer` role at `project_3` does not automatically grant permissions on other projects. A tenant-level role may apply to multiple child resources **if the policy explicitly defines that scope**.

### ABAC: relationships as a source of resource attributes

In ABAC, relationships can determine attributes used for comparison:

```text
allow document:read when
    subject.tenantMembership(resource.tenantId).active
    AND resource.projectId is in subject.allowedProjectIds
    AND resource.classification <= subject.clearance
```

If `projectId` is resolved through a parent folder, the server must ensure the link genuinely exists and the attribute cannot be altered by the client. A `tenantId` value in a query parameter only indicates the **requested** resource; it does not prove relationship or permission.

### ReBAC: permissions from policy-approved relationship paths

In ReBAC, policies can define `viewer`, `editor`, `owner` relations and how permissions are derived from parent resources. A conceptual representation:

```text
document.can_read = document.owner
                  OR document.direct_viewer
                  OR (document.inherit_read AND document.parent.can_read)

folder.can_read   = folder.direct_viewer
                  OR folder.direct_editor
```

This is **pseudocode**, not syntax for a specific engine. The `document.parent` relationship yields inherited permission only when the document enables `inherit_read` and policy recognizes that branch. The system still needs to verify tenant scope, sharing status, and other mandatory conditions at the PEP.

ReBAC can be implemented using database relationship tables, a dedicated relationship engine, or policy code. Tool choice does not replace the responsibility of defining **the semantics of each edge and allowed traversal paths**.

## 5. Inheriting permissions from a parent resource: when is it safe?

File storage systems often allow folders to grant partial permissions to child documents. However, inheritance requires **explicitly documented rules**:

| Scenario | Illustrative rule | Outcome |
| --- | --- | --- |
| `internal` document with `inheritRead = true` | `viewer` on parent folder can read | Permitted if all other conditions are valid |
| `restricted` document with `inheritRead = false` | Only `owner` or `direct_viewer` can read | Do not infer permission merely from viewing the folder |
| User has `folder:read` permission | Permission to view **folder metadata** | Does not necessarily grant permission to view every child document |
| User has `folder:manage` permission | Folder management | Whether child document ACLs can be modified must be decided by a separate policy |
| Document moved to another folder | Parent relationship changes | Must re-evaluate inherited permissions and tenant boundaries |

If the application supports **explicit deny**, precedence between `deny` and `allow` must be defined when permissions combine across multiple levels. For instance, if a document has a direct `deny` for a sensitive group, policy may require deny to override inherited read permission, though one should never assume every system uses the same resolution algorithm.

For resources with multiple parents, choices such as **allow if any parent allows**, **deny if any parent denies**, or **require permission across all parents** produce very different security guarantees. Aggregation rules must reside in governed policies and be tested with multi-parent cases.

## 6. Verifying tenant boundaries across relationship chains

In multi-tenant SaaS applications, resource relationships often determine the tenant owning a resource. Example:

```text
doc_17 --parent--> folder_7 --project--> project_3 --tenant--> org_a
```

The server must ensure the link chain is **continuous and consistent**. Checks may include:

- `document.folderId === folder.id`.
- `folder.projectId === project.id`.
- `document.tenantId`, `folder.tenantId`, and `project.tenantId` match (if the system stores these fields).
- The subject has an active membership or granting relationship in the **actual tenant** owning the resource.
- No relationship/parent mutation can move the resource to another tenant against policy.

Why compare multiple fields? Because relationships can be miswritten due to application bugs, legacy data, or actors deliberately altering `folderId`/`projectId`. If policy checks only a single tenant ID from the request, the risk of reading or updating the wrong object rises.

For intentionally designed cross-tenant sharing links, use an **explicit sharing mechanism** with a granting principal, scope, recipient, expiration, and revocation capability. Never treat an arbitrary `linked_to` edge as proof of data sharing.

## 7. TypeScript example: checking folder – document – project relationships

Suppose an API supports `document:read`. Illustrative business policy:

1. The subject is an authenticated user with an active membership in the document's tenant.
2. The document must belong to a folder and project with a **valid, same-tenant** relationship.
3. The `owner` or users added to the document's `directReaderIds` list can read the document.
4. For `internal` documents with `inheritRead` enabled, users with the `viewer` relation on the parent folder inherit read access.
5. For `restricted` documents, this example **forbids folder inheritance** even if `inheritRead` were misconfigured; direct permission is required.
6. If none of the conditions hold, deny by default. The rules above are **assumptions of the example**, not default permissions for every product.

```ts
type UserSubject = {
  id: string;
  activeTenantIds: readonly string[]; // loaded from server after authentication
};

type Project = {
  id: string;
  tenantId: string;
};

type Folder = {
  id: string;
  projectId: string;
  tenantId: string;
  viewerIds: readonly string[]; // trusted ACL source
};

type Document = {
  id: string;
  folderId: string;
  tenantId: string;
  classification: "internal" | "restricted";
  inheritRead: boolean;
  ownerId: string;
  directReaderIds: readonly string[];
};

type Decision =
  | { allow: true; reason: "OWNER" | "DIRECT_READER" | "INHERITED_FOLDER" }
  | {
      allow: false;
      reason:
        | "BROKEN_RELATIONSHIP"
        | "NO_TENANT_MEMBERSHIP"
        | "NO_READ_PERMISSION";
    };

function canReadDocument(
  subject: UserSubject,
  document: Document,
  folder: Folder,
  project: Project
): Decision {
  // Verify link chain on server-loaded data.
  if (
    document.folderId !== folder.id ||
    folder.projectId !== project.id ||
    document.tenantId !== folder.tenantId ||
    folder.tenantId !== project.tenantId
  ) {
    return { allow: false, reason: "BROKEN_RELATIONSHIP" };
  }

  if (!subject.activeTenantIds.includes(project.tenantId)) {
    return { allow: false, reason: "NO_TENANT_MEMBERSHIP" };
  }

  if (document.ownerId === subject.id) {
    return { allow: true, reason: "OWNER" };
  }
  if (document.directReaderIds.includes(subject.id)) {
    return { allow: true, reason: "DIRECT_READER" };
  }

  // Only internal documents with inheritance enabled use folder permissions.
  if (
    document.classification === "internal" &&
    document.inheritRead &&
    folder.viewerIds.includes(subject.id)
  ) {
    return { allow: true, reason: "INHERITED_FOLDER" };
  }

  return { allow: false, reason: "NO_READ_PERMISSION" };
}
```

The example represents ACLs as ID arrays to make the check path clear. In a production system, relationships may be stored in dedicated tables or a permissions service supporting groups, delegation, scoped roles, and expiration checks. Documents may also have states like `deleted`, `suspended`, or `archived`; production policies must handle those states whenever they affect access rights.

### From policy to server endpoint

Pseudocode flow for `GET /documents/:documentId`:

```ts
const subject = await requireAuthenticatedSubject(request);
if (!subject) return reply.status(401).send({ error: "UNAUTHENTICATED" });

const document = await db.documents.findById(request.params.documentId);
if (!document) return reply.status(404).send({ error: "NOT_FOUND" });

const folder = await db.folders.findById(document.folderId);
const project = folder ? await db.projects.findById(folder.projectId) : null;
if (!folder || !project) {
  await recordInvalidResourceRelationship(document.id);
  return reply.status(403).send({ error: "ACCESS_DENIED" });
}

const decision = canReadDocument(subject, document, folder, project);
await auditAuthorization({
  subjectId: subject.id,
  action: "document:read",
  documentId: document.id,
  decision: decision.allow ? "Permit" : "Deny",
  reason: decision.reason,
});

if (!decision.allow) {
  return reply.status(403).send({ error: "ACCESS_DENIED" });
}

return reply.status(200).send({ document: projectPublicDocument(document) });
```

Functions `requireAuthenticatedSubject`, `db.*`, `recordInvalidResourceRelationship`, `auditAuthorization`, and `projectPublicDocument` are **illustrative integration points**, not built-in functions. Production APIs should maintain a consistent `403`/`404` response strategy to avoid leaking cross-tenant or private resource existence. In particular, never return resource or relationship details to the client **before** the authorization decision completes.

If an operation **mutates data** (moving a document, changing ACLs, updating child resources), guard against *time-of-check to time-of-use* (TOCTOU) errors: relationships may change after policy evaluation and before the write. Use transactions, conditional updates checking version/tenant, or appropriate consistency mechanisms to protect execution.

## 8. Relationship mutations that must be treated as sensitive operations

Resource relationships are not merely **read** during authorization; many APIs also allow **modifying links**. This is frequently where access vulnerabilities arise:

| Operation | Risk | Required checks |
| --- | --- | --- |
| Moving a document to a new folder | Receiving unexpected inherited permissions; crossing tenants | Move permission, target folder access, tenant rules, post-move consistency |
| Adding viewer/editor relationship | Self-granting or expanding rights via groups | Who can share, what permissions, to whom, in what scope |
| Editing `tenantId` or `projectId` | Resource misassigned to another tenant, cross-tenant access | Block direct edits unless an authorized tenant-transfer workflow exists |
| Linking a report to another dataset | Probing or using out-of-scope datasets | Check source read rights and target configuration rights |
| Deleting a parent folder | Orphaned child resources, ambiguous inherited permissions | Cascade/reparent policy and disable inheritance when parent cannot be resolved |
| Sharing a resource outside the tenant | Metadata or data leakage | Explicit grant mechanism, check grantor and recipient, audit and revocation |

Especially for **reparenting** (changing parent), clear answers are required: Are direct object ACLs preserved? When are permissions inherited from the old parent revoked? Can a confidential document be moved into a public folder? Policies must validate both the **before and after states** of the relationship.

## 9. Ensuring consistency and performance of relationship graphs

Permission graphs can become very large. Evaluating permissions across relationship chains must balance correctness and performance:

- **Data constraints:** use foreign keys, indexes, unique constraints, or domain checks to prevent edges pointing to non-existent resources; design tenant checks when writing links.
- **Prevent cycles:** if policy expects a tree structure, disallow `folder_A parent folder_B` simultaneously with `folder_B parent folder_A`. If graph traversal is permitted, maintain a visited set, depth limits, and cycle handling to avoid infinite loops.
- **Managing multiple parents:** if a resource has multiple inheritance paths, define how outcomes combine. Never use a “first allow wins” algorithm when policy requires deny precedence.
- **Caching with revocation rules:** a `Permit` decision or ancestor traversal result can become stale after moving a resource, changing membership, or revoking a share. Caches must key properly on principal, action, resource, context, and relevant time/version, with appropriate invalidation mechanisms.
- **Observability:** log reason codes, policy version, and evaluated relationship IDs when needed and safe. Never log document contents or tokens just to explain a permission decision.
- **Deny by default:** missing, conflicting, unloadable, or ambiguous relationships must be handled safely; never infer “if the parent does not exist, anyone can read”.

In centralized authorization architectures, a **PIP (Policy Information Point)** can supply relationship data from data stores; a **PDP (Policy Decision Point)** applies the policy; a **PEP (Policy Enforcement Point)** at the API enforces the outcome. A **PAP (Policy Administration Point)** manages policy changes. Separating components does not reduce the obligation to verify the provenance of relationship data and handle mutations per policy.

## 10. Common vulnerabilities related to resource relationships

### 10.1. Broken Object Level Authorization (BOLA/IDOR)

An API returns document details simply via `GET /documents/{id}`, relying on authentication without checking which tenant/project/owner owns the resource. Attackers guess or swap `id` to access others' documents. **Mitigation:** evaluate permissions against the **actual loaded resource**, including parent relationships and tenant.

### 10.2. Spoofing parent relationships

An API accepts `documentId` and `folderId` from the request, checks only that the user has permission on the client-supplied `folderId`, and then reads an arbitrary `documentId`. Callers can pair a tenant B document with an authorized folder in tenant A. **Mitigation:** load the real `folderId` from the document in the DB and verify `document.folderId === folder.id`.

### 10.3. Overly broad permission inheritance

A rule like “if you can view the folder, you can view every child” exposes higher-classification documents or sharing exceptions. **Mitigation:** model `inheritRead`, document classification, explicit deny, and inheritance policies; test every case.

### 10.4. Data leakage via reference relationships

An application allows viewing a public dashboard and inadvertently returns IDs, names, paths, or contents of private referenced datasets. **Mitigation:** define which published data may be exposed; check permissions on source resources if the API actually accesses the source.

### 10.5. Stale permissions after moving objects

A document is moved out of folder A, yet read permissions derived from A linger in cache. **Mitigation:** invalidate old inherited permissions and decision caches upon relationship-change events, with consistency aligned to data sensitivity.

## 11. Resource relationship test matrix

Testing should combine allowed cases, denied cases, and **relationship mutations**:

| Scenario | Expected |
| --- | --- |
| Subject is owner of document in own tenant, valid relationship chain | `Permit` for read under example policy |
| `viewer` on folder, `internal` document with inheritance enabled | `Permit` if tenant membership is active |
| `viewer` on folder, `internal` document with inheritance disabled | `Deny` if no direct permission exists |
| `viewer` on folder, `restricted` document | `Deny` if no direct permission exists |
| `directReader` of `restricted` document, same tenant | `Permit` per example, no inheritance needed |
| Subject authorized in tenant A requests tenant B document | `Deny`, no leakage of tenant B metadata |
| Client sends forged `folderId` in request | Server uses only real DB relationships, never grants via forged ID |
| Document points to non-existent folder | Deny, log server-side data anomaly |
| Folder points to project in a different tenant | Deny due to inconsistent relationship |
| Move document from folder A to B | Inherited rights from A expire per policy; re-evaluated under B |
| Create a cycle or excessively deep parent chain | Traversal does not loop infinitely; do not grant when evaluation is uncertain |
| Revoke membership/ACL after a cached `Permit` | Subsequent requests do not keep using stale rights beyond designed revocation bounds |
| Link dashboard to private dataset in another tenant | Does not automatically grant direct read access to dataset |
| Data update operation while relationships change concurrently | Consistency check enforced; do not write based on stale relationships |

A valuable testing technique is **keeping subject and action fixed while changing only the resource ID or a single relationship edge**. For instance, swap `doc_17` for another document in the same folder, a different folder, a different project, or a different tenant. If an API checks only a broad role or trusts a client-asserted path, these cases quickly expose flaws.

### Self-assessment questions

**Question 1.** `usr_51` has permission to view folder `folder_7`, which contains a `restricted` document with inheritance disabled. Can `usr_51` read the document?

**Answer:** No, unless this person holds a direct granting relationship or another policy branch permits it. Folder view permission does not automatically override the document's classification restriction.

**Question 2.** The client passes a `folderId` belonging to tenant A and a `documentId` belonging to tenant B. If the user has the `editor` role in A, are they allowed to read the document in B?

**Answer:** No. The server must load the actual relationships from the document, verify tenant consistency across the entire chain, and evaluate the user's permissions within the document's own tenant.

**Question 3.** A public dashboard links to a private dataset. Are dashboard viewers allowed by default to view the dataset directly?

**Answer:** No. A reference relationship describes data lineage, not an automatic grant to read the source resource. The dataset API requires an independent authorization decision or an approved sharing mechanism.

**Question 4.** A document is moved from a folder with a broad ACL to a restricted folder, but the permission cache has not updated yet. What must be considered?

**Answer:** The timing of revoking inheritance from the old parent, consistency of the reparenting operation, and invalidation of cached permissions/decisions must be evaluated. For sensitive operations, the window during which stale rights might still be accepted must be controlled.

## 12. Key principles to remember

**Resource relationships describe connections between resources; access rights arise when policies apply security semantics to those relationships.** Never equate `parent`, `references`, `belongs_to`, or `shared_with` with read or write permissions without an explicit policy.

In a secure authorization system, verify relationship chains using **server-managed** data, bind permissions to the **actual tenant and object**, define inheritance rules and deny precedence, and protect relationship-mutation operations against privilege escalation. Default to deny when relationships are missing or inconsistent; audit decisions and test scenarios involving swapped resource IDs, reparenting, permission revocation, and cross-tenant access.
