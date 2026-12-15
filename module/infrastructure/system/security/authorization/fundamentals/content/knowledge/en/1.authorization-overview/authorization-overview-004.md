# Authorization vs. Permission

In systems security, **permission** and **authorization** (the process of making access control decisions) are closely related but not synonymous. A user having the `document:read` permission does not mean they are allowed to read *every* document. The system must still examine which document is being requested, which tenant it belongs to, who owns it, its current state, and other policies. **Authorization** is the step of making a decision for a *specific access request* based on that information.

This lesson belongs to the **What Is Authorization** section of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Its focus is the foundation of authorization by **subject – action – resource – context**, clarifying the difference between authentication and authorization while connecting permission representation with RBAC, ABAC, object-level and tenant-level permissions, server-side checks, policy governance, auditing, and access vulnerability testing.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **authentication**, **permission**, and **authorization** using concrete terminology and examples.
2. Model an access request by **subject, action, resource, context** and explain what role permissions play in the decision.
3. Recognize why checking permissions or roles alone easily misses record-level and tenant-level access controls.
4. Design server-side permission checkpoints and test cases for both allowed and denied cases.

## 2. Three Commonly Confused Concepts

Suppose a document management application receives a request: "User An wants to edit document `DOC-42`". The following three questions are distinct:

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Authentication** | **Who** is sending the request, and has that identity been verified? | A valid session token indicates the user is An. |
| **Permission** | Does the subject have the **capability/granted action** under the permission model? | An's `editor` role is assigned the `document:update` permission. |
| **Authorization** | **In the current request**, is An allowed to edit **the specific document `DOC-42`**? | Only allow if An has edit permission, belongs to the right tenant, satisfies ownership rules, and the document is not locked. |

**Authentication verifies identity; authorization decides whether to allow or deny an action.** Permission is one of the inputs or conditions used to make an authorization decision. Some systems represent permissions very specifically, such as "allowed to read record `DOC-42`"; yet even then, executing a request still requires verifying that the permission is active, its scope applies, and related conditions hold.

### What Is a Permission?

A permission is typically a **named** entitlement, such as:

- `document:read`: read a document.
- `document:update`: update a document.
- `invoice:approve`: approve an invoice.
- `user:invite`: invite a user into the system.

Permissions can be granted directly to a user or indirectly via **roles**, groups, **ACLs** (access control lists), or policies. Each system must clearly specify whether a permission applies globally, per tenant, per resource type, or to a specific object. The string `document:read` by itself **does not express** tenant, owner, or validity period unless the system attaches scope and conditions.

### What Is Authorization?

Authorization evaluates an access request at an **enforcement point** (e.g., an API server) to answer allow or deny. Conceptually:

```text
authorize(subject, action, resource, context, policy) -> ALLOW | DENY
```

Where:

| Component | Meaning | Example |
| --- | --- | --- |
| **Subject** | Who or which service is acting? | `userId=an`, `role=editor`, `tenantId=T1` |
| **Action** | Action intended to be performed? | `document:update` |
| **Resource** | Which object is targeted? | `DOC-42`, `tenantId=T1`, `ownerId=binh` |
| **Context** | Which conditions affect the decision? | Document locked, account active, access time |
| **Policy** | Which rules apply to the information above? | "Editors may only edit documents they own that are unlocked." |

Because the decision depends on both the object and context, **the same permission can lead to different outcomes across two requests**.

## 3. How Does a Permission Participate in an Authorization Decision?

Suppose a system has two tenants: `T1` and `T2`. The `editor` role carries the `document:read` and `document:update` permissions. An additional policy requires the user to belong to the same tenant as the document; private documents may only be read by the owner or a tenant admin; editing is restricted to the owner or a tenant admin, and the document must not be locked.

| Scenario | Has corresponding permission? | Object/context conditions | Decision |
| --- | --- | --- | --- |
| An is an `editor` in `T1`, editing an unlocked document An owns in `T1` | Yes | Met | **ALLOW** |
| An is an `editor` in `T1`, editing a document owned by Binh in `T1` | Yes | Not the owner | **DENY** |
| An is an `editor` in `T1`, reading a document shared internally within tenant `T1` | Yes | Met | **ALLOW** |
| An is an `editor` in `T1`, reading Binh's private document in `T1` | Yes | Not shared with An | **DENY** |
| An is an `editor` in `T1`, reading a document in `T2` | Yes | Wrong tenant | **DENY** |
| An is an `editor` in `T1`, editing An's own document while locked | Yes | Document is locked | **DENY** |
| Mai is a `viewer` in `T1`, editing Mai's own document in `T1` | No | Even as owner, lacks edit permission | **DENY** |

Here, the permission is a **necessary condition** of the illustrative policy, but not a sufficient condition. In other models, a policy might not use a static permission list at all, deriving rights entirely from attributes; even then, authorization remains the process of evaluating policy on the current request.

```mermaid
flowchart TD
    A[Request: subject + action + resource] --> B[Authentication: verify identity]
    B --> C[Authorization: evaluate policy]
    P[Permission from role / ACL / grant] --> C
    R[Object attributes, owner, tenant] --> C
    K[Context: status, timestamp...] --> C
    C --> D{Allowed?}
    D -->|ALLOW| E[Server executes action]
    D -->|DENY| F[Server denies and records event]
```

In practice, the processing flow may also decide not to reveal whether a resource exists. The diagram illustrates the **business decision**, and does not mandate that all denial cases return the same HTTP status code.

## 4. Permission Models: RBAC, ABAC, and Object-Level Permissions

### RBAC: Permissions Attached to Roles

In **Role-Based Access Control (RBAC)**, the system assigns permissions to roles and then assigns roles to users. For example:

| Role | Permission |
| --- | --- |
| `viewer` | `document:read` |
| `editor` | `document:read`, `document:update` |
| `tenant_admin` | `document:read`, `document:update`, `member:manage` |

RBAC is easy to understand and manage when job duties are relatively stable. However, merely writing `user.role === 'editor'` does not tell you **which documents** the editor may edit. The `tenant_admin` role in the example is also only effective **within the assigned tenant**, not implicitly a system-wide administrator.

### ABAC: Attribute-Based Policies

**Attribute-Based Access Control (ABAC)** evaluates attributes of the subject, action, resource, and context. Example:

```text
ALLOW document:update WHEN
    subject.active = true
    AND subject.tenantId = resource.tenantId
    AND subject.role IN {editor, tenant_admin}
    AND (resource.ownerId = subject.id OR subject.role = tenant_admin)
    AND resource.locked = false
```

ABAC expresses dynamic conditions more clearly than pure RBAC, but requires consistent policy management and thorough boundary testing. Real-world systems commonly **combine RBAC and ABAC**: RBAC establishes the baseline permission set; ABAC conditions narrow the applicable scope.

### Object-Level and Tenant-Level Permissions

Two people with the same role can still see different data. This can be implemented via **object-level authorization** (checks on individual records), ACLs, or ownership/membership relationships. For multi-tenant systems, `tenantId` is a critical authorization boundary: every read, edit, delete, or list operation must ensure the subject does not cross outside permitted tenants.

Example of **IDOR/BOLA** (Insecure Direct Object Reference / Broken Object Level Authorization): endpoint `GET /documents/DOC-42` only authenticates the user and returns the document looked up by `id`. An attacker replaces `DOC-42` with `DOC-43` and reads someone else's data if the server skips resource checks. Hiding buttons or routes in the UI does not prevent this attack.

## 5. TypeScript Example: Permissions Combined with Server-Side Policy

The following example illustrates a pure decision function, independent of UI. `role` is the user's role **in the current tenant**, confirmed by the server from a trusted source. The policy uses `deny by default`: returning `true` only when every relevant condition passes.

```ts
type Role = "viewer" | "editor" | "tenant_admin";
type Action = "document:read" | "document:update";

type Principal = {
  id: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  locked: boolean;
};

const rolePermissions: Record<Role, readonly Action[]> = {
  viewer: ["document:read"],
  editor: ["document:read", "document:update"],
  tenant_admin: ["document:read", "document:update"],
};

function authorize(
  subject: Principal | null,
  action: Action,
  resource: Document,
): boolean {
  if (!subject || !subject.active) return false;
  if (!rolePermissions[subject.role]?.includes(action)) return false;
  if (subject.tenantId !== resource.tenantId) return false;

  if (action === "document:read") {
    return (
      resource.visibility === "tenant" ||
      resource.ownerId === subject.id ||
      subject.role === "tenant_admin"
    );
  }

  if (action === "document:update") {
    return (
      !resource.locked &&
      (resource.ownerId === subject.id || subject.role === "tenant_admin")
    );
  }

  return false; // Any undefined action is denied.
}
```

Example invocations:

```ts
const an: Principal = {
  id: "an", tenantId: "T1", role: "editor", active: true,
};

const doc: Document = {
  id: "DOC-42",
  tenantId: "T1",
  ownerId: "binh",
  visibility: "private",
  locked: false,
};

authorize(an, "document:read", doc);   // false: Binh's private document
authorize(an, "document:update", doc); // false: An is not the owner
```

In this example, `rolePermissions` answers the question **"does the role have permission to perform this type of action?"**, while `authorize` answers **"is the request for this specific object allowed to execute?"**. If the API supports multiple roles across multiple tenants, the server must verify membership and role **for the right tenant** before calling the function. Fields `tenantId`, `ownerId`, and `locked` must be retrieved from trusted records, never trusting client-declared values.

### Attaching Checks to an Endpoint

A document-reading endpoint can be organized as follows (pseudocode similar to Express; middleware and query function names depend on the project):

```ts
app.get("/documents/:id", requireAuthentication, async (req, res) => {
  const subject = req.auth.principal; // Verified on the server side

  const document = await repository.findDocument({
    id: req.params.id,
    tenantId: subject.tenantId, // Scope query from the start
  });

  if (!document) return res.sendStatus(404);
  if (!authorize(subject, "document:read", document)) {
    return res.sendStatus(403);
  }

  return res.json(toPublicDocument(document));
});
```

In this example, middleware has already handled **unauthenticated** cases with `401 Unauthorized` before entering the handler. `403 Forbidden` indicates the user is authenticated but denied the action. `404 Not Found` is used when no document is found in the permitted tenant; depending on anti-enumeration policies, the API may return `404` for certain denied cases even if the object exists. Choosing an HTTP status code must not alter the **permission check decision**.

For write actions, permission checks and document updates must account for **concurrency**: a document could be locked, change status, or change tenant/ownership between read and update. Transactions, conditions directly in the update statement, or versioning mechanisms may be needed to avoid **time-of-check to time-of-use (TOCTOU)** bugs.

## 6. Confusions Leading to Real-World Vulnerabilities

| Confusion | Consequence | Proper handling |
| --- | --- | --- |
| "Logged in means allowed to view" | Data exposure across users | After authentication, still run authorization for every operation. |
| "Having `document:read` means reading every ID" | IDOR/BOLA, private data exposure | Check owner, sharing relationships, and resource scope. |
| "Tenant admin is system-wide admin" | Cross-tenant access | Bind roles/permissions to tenants and enforce boundaries on the server. |
| "Hiding the Edit button blocks editing" | Users call API directly | Server always checks before executing and writing data. |
| "Token carries role so role cannot change" | Revoked permissions remain usable | Define token expiration strategy, re-check permissions, and invalidate sessions when needed. |
| "Default to allow if no rule found" | New actions are accidentally exposed | **Deny by default** and define explicit policies. |

In API design, place **server-side** permission enforcement points on every path to sensitive operations: single-item endpoints, list queries, batch jobs, file downloads, exports, and calls made by other services. Tenant filters in queries help constrain data scope, yet object- and action-level rules still must be checked. If multiple endpoints share logic, centralize policies into reusable, independently testable components to avoid drift across endpoints.

## 7. Managing and Auditing Permissions/Policies

A permission is not a string scattered and hardcoded indefinitely. When building a system, define:

1. **Source of truth:** where roles, permissions, tenant memberships, ACLs, and resource states live, and who manages them.
2. **Scope and lifecycle:** at what level permissions are granted, whether they expire, and how they are revoked upon role changes or tenant departure.
3. **Explainable policies:** why a request was allowed or denied and which policy version was applied.
4. **Appropriate auditing:** record subject, action, resource identifier, tenant, outcome, timestamp, and reason at an appropriate level; avoid logging tokens, passwords, or unnecessary sensitive data.

Example audit record (illustrative):

```json
{
  "subjectId": "an",
  "tenantId": "T1",
  "action": "document:update",
  "resourceId": "DOC-42",
  "decision": "DENY",
  "reason": "NOT_OWNER",
  "policyVersion": "v3"
}
```

Auditing aids investigation and detecting anomalous access, yet **does not substitute** for blocking unauthorized requests at execution time.

## 8. Testing: Right Permission Is Not Enough, the Decision Must Be Right

For the `authorize` function above, build at least the following cases:

| Test case | Key inputs | Expected result |
| --- | --- | --- |
| Basic allow | `editor`, own document, same tenant, unlocked | `ALLOW` for `document:update` |
| Missing permission | `viewer` wants to edit own document | `DENY` |
| Wrong tenant | `tenant_admin` of `T2` reads `T1` document | `DENY` |
| Wrong object | `editor` reads another user's `private` document | `DENY` |
| Shared document | `viewer` reads `tenant` document in same tenant | `ALLOW` |
| Locked document | `editor` owner wants to edit `locked=true` document | `DENY` |
| Disabled account | `active=false`, even if owner | `DENY` |
| Unauthenticated | `subject=null` | `DENY`; API layer returns `401` |
| ID tampering in API | Call with ID of a record belonging to another user/tenant | Server does not return unauthorized data |
| Permission revocation | Change role from `editor` to `viewer`, refresh effective permission source | Subsequent edit requests are denied |

Beyond unit tests for the policy function, include **integration tests** calling real APIs to confirm middleware, data queries, and all processing paths apply the decision. Specifically, test tampering with `id`, `tenantId`, or `ownerId` fields in requests; the system must never trust client-supplied data to determine ownership or tenant boundaries.

### Self-Check Exercise

A user has the `editor` role and `document:update` permission. Document `A` belongs to the user's tenant but is owned by a colleague, document `B` is owned by the user but is locked, and document `C` is owned by the user and unlocked. Under the example policy in the lesson, which documents can they edit?

**Answer:** Only document `C`. All three requests involve the same permission, yet authorization returns different results because ownership and resource state differ.

## 9. Takeaways

- **Permission** describes a granted right or capability within a specific scope; it may be assigned via roles, ACLs, or policies.
- **Authorization** is the process of making a decision for **a specific request**, based on subject, action, resource, context, and relevant rules.
- **Authentication** only verifies identity; a valid identity does not equate to access permission.
- **RBAC** is useful for managing baseline permission sets; **ABAC** and object/tenant checks determine the actual allowed scope.
- Decisions must be enforced on the **server**, favor **deny by default**, include tests for denied access cases, and support auditing.
