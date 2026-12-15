# Authorization vs. Access Control

## Learning Objectives

In systems security, **authorization** and **access control** are often used almost synonymously. The two terms are closely related, yet distinguishing them helps make system designs easier to verify: **authorization answers whether a request is permitted**, while **access control encompasses the rules, components, and enforcement measures ensuring that actual access complies with that decision**.

After this lesson, you will be able to:

1. Distinguish authentication, authorization, and access control in a specific access request.
2. Describe an authorization decision based on **subject, action, resource, and context**.
3. Identify the roles of policies, decision points, and enforcement points in application architecture.
4. Recognize cases where a system checks permissions yet still leaks data, especially at the object and tenant levels.
5. Design test cases that prove permissions are both checked **and enforced** on the server.

## 1. Starting from an Access Request

Suppose an online learning platform has multiple organizations (tenants). User An is logged into organization A with the `editor` role and sends a request:

```http
PATCH /api/documents/doc-42
Content-Type: application/json

{"title":"Updated version"}
```

The server must answer several different questions:

- **Authentication:** Is the sender truly An? Is the session/token valid?
- **Authorization:** Is An allowed to **edit** document `doc-42` **in the current situation**?
- **Access control:** Does the server actually block the edit operation if An is not permitted, even if An calls the API directly, swaps `documentId`, or bypasses the UI?

Logging in successfully does **not** automatically allow editing every document. The UI not showing an "Edit" button also does **not** prove that the API is protected.

## 2. The Three Concepts and Their Relationships

| Concept | Core question | Typical inputs | Output or responsibility |
| --- | --- | --- | --- |
| **Authentication** | "Who is sending the request?" | Password, passkey, session, token, service credential | Establish a trusted identity at the required level |
| **Authorization** | "Is this subject allowed to perform that action on this resource, in this context?" | Authenticated identity, roles, attributes, relationships, policies | `Permit`/`Deny` decision, potentially accompanied by conditions/obligations |
| **Access control** | "How do we ensure only authorized access can occur?" | Policies, authorization decisions, checkpoints, enforcement mechanisms | Allow or block operations; apply constraints at API, service, database, or other layers |

**A pragmatic view:** authorization is the **decision-making** part within the broader access control process. Access control also involves how policies are described, attributes are collected, checkpoints are placed, decisions are enforced, and activities are monitored. In product documentation or standards, terminology boundaries may vary: sometimes "authorization" is used for the entire access-granting process, while "access control" emphasizes control mechanisms. In technical discussions, specify whether you are referring to **policy**, **decision**, or **enforcement** to avoid misunderstandings.

Examples:

- "An is logged in" is an outcome related to **authentication**.
- "An is an `editor`, owns `doc-42`, and the document is still a draft so editing is allowed" is an **authorization decision**.
- "The API rejects `PATCH` from unauthorized users and does not update data" is **access control being enforced**.

### Authorization Is Not Equivalent to Just Checking a Role

A permission decision typically takes the form:

```text
authorize(subject, action, resource, context) -> decision
```

Where:

| Component | Meaning | Example |
| --- | --- | --- |
| `subject` | User, service account, or process requesting access | An, `userId=u-17`, tenant A member, role `editor` |
| `action` | Action intended to be performed | `document:read`, `document:update`, `course:publish` |
| `resource` | Specific target object affected | Document `doc-42`, belonging to tenant A, owner is An |
| `context` | Conditions meaningful to the policy | Draft status, time, authentication assurance level, access channel |
| `decision` | Policy evaluation result | `Permit` or `Deny` |

With the same subject and role, changing the action from `read` to `update`, changing the owner, changing the tenant, or changing the document status can produce a different outcome. Therefore, merely checking `isAuthenticated === true` or `role === "editor"` is usually insufficient.

In policy engines, additional results such as `NotApplicable` (no matching policy) and `Indeterminate` (insufficient data or evaluation error) may appear. **Do not default these two states to permitted**; the system must have explicit combining rules and error handling, typically denying under the *fail closed* principle.

## 3. A Correct Decision Still Requires Proper Enforcement

A system can compute `Deny` accurately yet still leak data if developers forget to apply the result on an endpoint. The reverse also occurs: an endpoint has middleware and returns `403`, but the policy checks the wrong tenant scope and thus still permits cross-tenant access on other paths.

An architecture typically separates responsibilities as follows:

```mermaid
flowchart TD
    A[Client calls API] --> B[Server verifies session or token]
    B --> C[PEP: access enforcement point]
    C --> D[Collect subject, action, resource, context]
    D --> E[PDP: evaluate authorization policy]
    F[PAP: policy administration] --> E
    G[PIP: trusted attribute source] --> E
    E -->|Permit| H[PEP allows protected operation]
    E -->|Deny or unsafe error| I[PEP denies]
    H --> J[Perform data operation and log audit if appropriate]
    I --> K[Return denial response and log audit if appropriate]
```

Components in the diagram:

- **PDP — Policy Decision Point:** Evaluates policies to produce a decision. Can be a function inside the application or a separate service/policy engine.
- **PEP — Policy Enforcement Point:** Intercepts directly on the execution path; receives the decision and actually allows or denies execution. Examples: API handler layer, service, database row-level security.
- **PAP — Policy Administration Point:** Where policies are declared, approved, versioned, and managed.
- **PIP — Policy Information Point:** Source providing needed attributes, such as tenant-scoped roles, ownership, and resource state. The PIP must return data the system can trust.

Deploying four independent services is not mandatory. For small applications, they can be functions and database tables in the same backend. What matters is **having a decision point, a non-bypassable enforcement point, and a trusted policy data source**.

### A Comparative Scenario

Policy: *Users with the `editor` role may only edit draft documents they own within their own tenant; `tenant_admin` may edit documents belonging to that tenant.*

| Stage | Example with An's request | Primary responsible part |
| --- | --- | --- |
| Authentication | Session indicates subject is `u-17`; system verifies session | Authentication |
| Data loading | Look up `doc-42`; determine tenant, owner, status | Data collection for authorization |
| Evaluation | `editor` + same tenant + matching owner + `draft` ⇒ `Permit` | Authorization / PDP |
| Enforcement | Backend performs update; if `Deny`, rejects before modifying | Access control / PEP |
| Auditing | Record who requested, action, outcome, resource, and trace ID | Monitoring and audit of control system |

Note: **audit does not replace enforcement**. Recording an unauthorized access after data has already been returned is too late.

## 4. Where Do RBAC, ABAC, and Object-Level Permissions Fit?

RBAC, ABAC, and related models help **express rules for making authorization decisions**. They do not by themselves guarantee that permissions are enforced at every access point.

| Approach | Based on what? | Example | Things to watch |
| --- | --- | --- | --- |
| **RBAC** (role-based access control) | Roles and permissions assigned to roles | `viewer` can view documents, `editor` can propose edits | Must define role scope: system-wide or per-tenant; role alone does not prove permission on each object |
| **ABAC** (attribute-based access control) | Attributes of subject, resource, action, and context | Only edit documents with `status=draft` and `classification=internal` | Do not trust sensitive attributes self-declared by the client; must have trusted data sources and clear update rules |
| **ACL** (access control list) | List of which users or groups have permissions on a specific object | Document permits `u-17:read`, `group-reviewers:comment` | Must control inheritance, permission revocation, and manageability when object count is large |
| **Relationship/ownership** | Relationship between subject and resource | Order creator can edit order while still draft | Must fetch owner/relationship from trusted data; do not infer owner solely from URL or submitted parameters |
| **Tenant scoping** | Organizational scope to which subject and resource belong | Tenant A admin cannot edit tenant B documents | `admin` roles are typically still tenant-scoped; must verify both tenant and specific permissions |

A real decision can **combine** the approaches above:

```text
ALLOW update(document) when
    subject.tenantId == document.tenantId
    AND (
        subject.hasRole("tenant_admin")
        OR (
            subject.hasRole("editor")
            AND document.ownerId == subject.id
            AND document.status == "draft"
        )
    )
DENY in all other cases
```

The `hasRole` part is RBAC; conditions on owner, tenant, and status are attribute/relationship checks at the object level. **This is still only a policy/decision** until the backend uses it to protect real operations.

### Tenant Scope and Object-Level Permissions Are Two Separate Layers

Suppose An has `editor` permission in tenant A. An guessing the ID of a document belonging to tenant B does not make An a member of tenant B. Similarly, two documents within the same tenant A can still have different owners and different edit policies.

Therefore, `canUpdate` cannot be simplified to `role === 'editor'`. A valid check at minimum needs to consider **permission for the action**, **the exact resource**, **the exact tenant**, and additional conditions (such as owner, status). If a user belongs to multiple tenants, the active tenant must also be verified against actual membership records; do not trust `X-Tenant-Id` or `tenantId` in the body without verification.

## 5. Server-Side Implementation Example

The TypeScript snippet below illustrates separating the **decision function** and the **enforcement point**. It assumes `principal` has already been verified by authentication middleware, while document data and tenant-scoped roles come from the backend. Repository and validation functions are illustrative interfaces to be implemented as appropriate for the application.

```ts
type Role = "viewer" | "editor" | "tenant_admin";

type Principal = {
  id: string;
  tenantId: string;         // Backend verifies membership in this tenant.
  roles: ReadonlySet<Role>; // Roles loaded from trusted source.
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published";
  version: number;
};

// PDP: computes decision based on subject, resource, and rules.
function canUpdateDocument(p: Principal, d: Document): boolean {
  if (p.tenantId !== d.tenantId) return false;
  if (p.roles.has("tenant_admin")) return true;

  return p.roles.has("editor")
    && d.ownerId === p.id
    && d.status === "draft";
}

// PEP: server handler enforces every PATCH request goes through checks.
async function updateDocumentHandler(req: RequestContext, res: ResponseContext) {
  const p = req.authenticatedPrincipal; // Do not take userId/roles from req.body.
  const document = await repository.findDocument(req.params.documentId);

  // Hide existence of documents outside tenant scope.
  if (!document || document.tenantId !== p.tenantId) {
    return res.sendStatus(404);
  }
  if (!canUpdateDocument(p, document)) {
    await auditAccess(p, "document:update", document.id, "deny");
    return res.sendStatus(403);
  }

  const patch = validateAndPickEditableFields(req.body); // Only title, description...

  // The write must re-verify version and policy conditions in
  // a single operation/transaction, preventing resource state changes between
  // time of check and time of update (time-of-check/time-of-use).
  const updated = await repository.updateDocumentWithGuards({
    documentId: document.id,
    tenantId: p.tenantId,
    expectedVersion: document.version,
    actorId: p.id,
    canActAsTenantAdmin: p.roles.has("tenant_admin"),
    patch,
  });
  if (!updated) return res.sendStatus(409); // e.g., version/condition changed.

  await auditAccess(p, "document:update", document.id, "permit");
  return res.sendStatus(204);
}
```

Meaning of the example:

- `canUpdateDocument` is the **authorization decision**. This function is pure over data and easy to test against a policy table.
- `updateDocumentHandler` is the **access control enforcement point**. It rejects unauthorized requests before writing data.
- Loading the document from the backend enables checking the exact `ownerId`, `status`, and `tenantId` of the **requested object**, rather than trusting values in the request.
- `updateDocumentWithGuards` must preserve tenant, owner, status, and version constraints when performing the update; the call in the example is not yet a complete implementation. If permission/role updates occur concurrently, the system must also determine how to enforce permission revocation within transactions or by policy version.
- `validateAndPickEditableFields` prevents clients from altering `ownerId`, `tenantId`, `status`, or sensitive fields via *mass assignment*.

One point to distinguish: **`403 Forbidden` or `404 Not Found` is how the outcome is expressed in HTTP**, whereas security depends on whether the data or operation is actually blocked. `401 Unauthorized` is typically used when valid authentication credentials are missing; `403` when the subject has been identified but lacks permission; `404` can be used to avoid disclosing out-of-scope resources. Responses should be consistent and avoid leaking information about objects outside the tenant.

## 6. Common Gaps Between Authorization and Access Control

### 6.1. Only Hiding Buttons in the UI

The frontend hides the "Delete" button for `viewer`, but `DELETE /api/documents/:id` does not check roles. Users making direct HTTP calls can still delete. **The UI is only for user experience; the enforcement point must reside on the trusted side**, typically the backend. Defense can be supplemented at the database layer.

### 6.2. Checking Only Function-Level Permissions, Skipping the Object

Middleware confirms the user has `document:read`, then returns any document by ID. An attacker changes `doc-42` to `doc-43` and reads another user's document. This is **Broken Object Level Authorization (BOLA)**, often referred to as IDOR in many contexts. To prevent it, permissions must be bound to **each specific resource**.

### 6.3. Forgetting Tenant Scope Checks

An admin of tenant A calls an API with the ID of a tenant B document. If the handler only checks `isAdmin`, the operation is still allowed even though the document is out of scope. Tenant conditions must be placed on every access path, including lists, exports, batch queries, background jobs, and internal APIs. Database row-level security can increase protection, but still requires proper configuration and testing.

### 6.4. PDP Returns `Deny` but the Result Is Unused

For example, a handler calls `authorize(...)` only to log, then always executes the update command. The policy decision exists in code but **does not form a barrier**. Every path executing sensitive operations must check the decision at a non-bypassable point.

### 6.5. Data or Policy Changed After the Check

At check time, the document was `draft`, but before writing, someone else changed it to `published`. If the update still succeeds without re-checking conditions/version, the policy can be bypassed. Use transactions, guarded `WHERE` clauses, optimistic locking, or equivalent mechanisms. Systems with permission caching must also account for permission revocation and data freshness.

### 6.6. Accepting Authorization Attributes from the Client

For instance, the client sends `{"role":"tenant_admin","tenantId":"B"}` and the backend uses it directly to decide. The client is allowed to **request** an action, not self-certify roles, tenant membership, ownership, or resource status. Those values must be verified from a valid session/token and trusted server data sources.

### 6.7. Inconsistent Application Across Multiple Interfaces

The REST API blocks access, while GraphQL resolvers, export endpoints, uploads, WebSockets, batch jobs, or internal queries bypass it. Centralize authorization logic into reusable services/functions, clearly designate PEPs at every entry point, and add data-layer checks where appropriate.

## 7. Designing Policies for Operability and Auditability

A trustworthy access control system requires additional governance principles:

**Least privilege.** Grant only permissions needed for the task. `viewer` cannot automatically edit, and `tenant_admin` is not automatically a global admin.

**Deny by default.** When permissions are missing, attributes are missing, no policy matches, or the policy engine errors, the system must not accidentally grant permission. Flows requiring "step-up authentication" must be explicitly modeled and enforced, never silently permitted.

**A single verifiable source of rules.** You must know which policy applies to which action, who approves/modifies policies, which version is active, when it takes effect, and how permissions are revoked. Avoid scattering conflicting permission conditions across endpoints.

**Context-rich auditing while protecting sensitive data.** For critical operations, log `actorId`, `tenantId`, `action`, resource type/ID, `decision`, reason/policy code, policy version, timestamp, and request/trace ID. Do not log tokens, passwords, or sensitive document content. Audit logs need view access controls and tamper protection.

**Defense in depth.** Application-level checks are mandatory for business rules, and can be combined with SQL constraints, row-level security, service account privilege limits, and infrastructure access controls. Each layer must be consistent on tenant and action.

## 8. Testing: Proving Both Decision and Enforcement

With the policy in section 4, build the following test table. Assume all subjects are authenticated and role lists are loaded accurately from the backend.

| Subject | Document | Action | Expected Decision |
| --- | --- | --- | --- |
| `editor` tenant A | Tenant A document, owned by self, `draft` | `update` | `Permit` |
| `editor` tenant A | Tenant A document, owned by self, `published` | `update` | `Deny` |
| `editor` tenant A | Tenant A document, owned by someone else, `draft` | `update` | `Deny` |
| `viewer` tenant A | Tenant A document, owned by self, `draft` | `update` | `Deny` |
| `tenant_admin` tenant A | Tenant A document, owned by someone else, `published` | `update` | `Permit` |
| `tenant_admin` tenant A | Tenant B document, any owner/status | `update` | `Deny` |
| User who lost tenant A membership | Tenant A document | `update` | `Deny` |

Testing should have **two levels**:

1. **Unit tests for authorization/PDP:** call `canUpdateDocument` or the policy engine directly with various subject–action–resource–context combinations; check `Permit`, `Deny`, missing-data states, and precedence rules.
2. **Integration/API tests for access control/PEP:** send real requests to endpoints, including tampering with IDs, tenant IDs, or roles in the body/header, or calling without the UI. Verify appropriate responses, **that no records are viewed/edited/deleted unauthorized**, no side effects occur, and audit logs are recorded where required.

Example of two tests for the same scenario:

```text
Unit test:
  canUpdateDocument(editorA, documentOfTenantB) == false

API test:
  PATCH /api/documents/<tenant-B-id> with editorA session
  -> request is denied or resource is hidden
  -> re-read database: tenant B data is unchanged
```

If only the unit test returns `false`, we do not yet know whether the endpoint calls this function. If only HTTP status is checked, we have not yet proven the operation caused no side effects. **Both the decision and the actual outcome must be verified**.

In addition to the cases above, test concurrent access when resources change state, permission revocation, entry via secondary endpoints, multi-resource queries, and policy engine unreachability errors. For list/export, verify that **the entire result set** falls within the permitted scope, not just a single ID.

## 9. Self-Assessment Through Three Scenarios

**Scenario A.** The UI hid the "Export Data" button from `viewer`, yet the export API still returns the student list. Where is the bug? In **access control/enforcement**: UI checks do not protect server endpoints. A PEP must be placed on the export API and data filtered according to actual permissions.

**Scenario B.** The API properly calls `authorize`, receiving `Permit` for a `tenant_admin` A when editing a record belonging to tenant B. Where is the bug? The **authorization/policy** decision is wrong: missing tenant scope, or an untrusted tenant attribute source. The PEP may be accurately enforcing a wrong decision.

**Scenario C.** A user has the `editor` role and is authenticated, but does not own the draft they want to edit. `401`, `403`, or `404`? If the identity is valid, the cause is **insufficient permissions** (`403`). The system may choose `404` to avoid disclosing the existence of out-of-scope resources. Regardless of the return code, the backend must block the edit.

## Conclusion

**Authentication** identifies the subject; **authorization** decides what that subject can do with which resource, under what conditions; **access control** puts policies and decisions into real enforcement checkpoints. RBAC, ABAC, ACL, ownership relationships, and tenant boundaries help express permissions, but are only safe when the backend applies them on every access path and tests prove unauthorized operations cannot occur.

When reviewing a new feature, always ask all four questions: **Who performs it? What action? On which object? In what context?** Then ask the decisive follow-up question: **Where on the server is that decision forced to be executed?**
