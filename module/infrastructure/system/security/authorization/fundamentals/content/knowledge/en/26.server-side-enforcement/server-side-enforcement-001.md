# Do Not Trust Client-Side Checks — Authorization Must Be Enforced on the Server

## Learning Objectives

After this lesson, learners can:

1. Explain why **hiding buttons, disabling forms, blocking navigation, or checking roles with JavaScript on the client is not trustworthy authorization**.
2. Identify the **trust boundary** between browser/mobile client, network, API, service, database, and worker; distinguish **authentication** (who is calling) from **authorization** (what actions are allowed on which object).
3. Design a **server-side PEP** to check **subject – action – resource – context**, including RBAC, ABAC, ownership, tenant, field, and business state.
4. Prevent **Broken Function Level Authorization (BFLA)**, **Broken Object Level Authorization (BOLA/IDOR)**, mass assignment, forged requests, bypasses via GraphQL/bulk/worker, and TOCTOU bugs.
5. Write policies, handlers, SQL conditional updates, and security tests following the **deny by default / fail closed** principle, without treating the UI or an HTTP response as sufficient proof of correctness.

## 1. Core Rule: The Client Can Be Controlled by the Caller

In web/mobile systems, the UI runs on the user's device. Users can inspect, modify, or craft requests to send to the server **without clicking the intended button on the UI**.

Therefore:

> **Client-side authorization checks only support user experience; permission to execute an action must be decided and enforced by the server.**

A browser may not display the **Delete document** button, but if the `DELETE /documents/D-101` endpoint accepts a request from an unauthorized user, the system still has a vulnerability.

### An Illustrative Example

Suppose:

- Minh is a `viewer` in tenant `T-A`, with permission to view document `D-A1`.
- Lan is an `editor` and the owner of `D-A1`.
- Document `D-B9` belongs to tenant `T-B`.
- The UI only shows the **Edit** button to Lan.

If Minh directly sends the request:

~~~http
PATCH /api/documents/D-A1 HTTP/1.1
Content-Type: application/json
Cookie: session=<valid-session-cookie>

{"title":"Unauthorized edit"}
~~~

The server must check role, resource, tenant, owner, and status, and **must not execute the PATCH** when Minh does not have a Permit. Hiding a button in the UI cannot intercept this crafted request.

Similarly, if Minh knows the ID `D-B9` and tries:

~~~http
GET /api/documents/D-B9 HTTP/1.1
Cookie: session=<valid-session-cookie>
~~~

the server must restrict retrieval according to **tenant and object-level policy**, rather than only verifying that the session is valid.

## 2. Authentication Is Not Authorization

| Control | Question Answered | Example | Why Is It Not Enough? |
| --- | --- | --- | --- |
| **Authentication** | Who is calling? | Session proves the actor is Minh | Minh may not be allowed to edit the document |
| **Function-level authorization** | Can they invoke this action? | Role `editor` has `document.update` | An editor is not necessarily allowed to edit every document |
| **Object-level authorization** | Do they have permission on this exact object? | Owner or valid project grant | Does not automatically allow editing every field/status |
| **Tenant isolation** | Which organization owns the resource? | Document belongs to `T-A` | A role in `T-B` does not transfer to `T-A` |
| **Field-level authorization** | Which fields can be read/edited? | `title` is readable, `riskNote` is restricted | A Permit to read a document does not open every column |
| **Context/ABAC** | Are current conditions met? | Draft, step-up, purpose, case | A prior Permit may have already expired |
| **Enforcement** | What does the server actually do? | Does not run UPDATE without Permit | The UI cannot protect the database |

A user identifier in a valid token does not mean the user owns every resource whose ID is placed in the URL.

### A More Complete Check

~~~text
PERMIT document.update IF
  authenticated(subject)
  AND activeMembership(subject, document.tenantId)
  AND verifiedTenantContext == document.tenantId
  AND roleGrants(subject, document.tenantId, document.update)
  AND document.ownerId == subject.id
  AND document.status == draft
  AND mandatoryObligationsSatisfied

ELSE: do not execute.
~~~

This is an **illustrative policy** for learning. Another product might allow editors to edit via a project relation instead of ownership, or require separate approval; what is mandatory is that the server enforces the **actual policy**, not a decision supplied by the client.

## 3. Trust Boundary: Which Data Is Untrusted?

**Client → network → edge/API → service → database/queue** is a processing chain with multiple trust boundaries. A client can be:

- A browser SPA or server-rendered UI with JavaScript.
- A mobile, desktop, extension, or command-line client application.
- A partner integration calling HTTP/gRPC.
- A script issuing requests directly with an HTTP tool.
- A lost device, a malware-infected machine, or a hijacked session.

**Every client-controlled value is input to be verified, never authorization evidence on its own.**

| Value | Where Can It Come From? | How the Server Should Handle It |
| --- | --- | --- |
| `userId` | JSON body, query, header | Derive the real actor from verified session/token |
| `role` / `isAdmin` | UI state, localStorage, form | Load effective roles/permissions from a trusted IAM source |
| `tenantId` | Path, subdomain, header | Treat as candidate; verify membership and actual resource tenant |
| `resourceId` | URL, GraphQL argument | Resolve scoped resource and evaluate object-level policy |
| `ownerId` | Hidden form field | Read from the authoritative resource record |
| `status` | Body/state control | Check active workflow; block unauthorized state transitions |
| `allowedFields` | UI schema, body | Server builds allowlist from policy itself |
| `purpose` / `caseId` | Sent by browser | Verify real case/purpose, matching actor, resource, tenant, and TTL |
| `approved` / `stepUpVerified` | Arbitrary toggle or header | Trust only verified workflow/identity service |
| `permissionDecision` | Claim from request body | Server/PDP evaluates; do not trust `{"allow":true}` |

**Controlled exception:** A token/claim whose signature and audience have been verified can serve as a **contractually trusted input** up to a point. However, an old `role=editor` claim may still fail to reflect current membership or object permissions; freshness/revocation must be designed and claims must never automatically open all resources.

### Do Not Misplace Trust in an "Internal Client"

A frontend built by the company's engineering team does not guarantee requests always follow the UI flow. Even for a signed mobile app, source code can be analyzed; users can use proxies, custom scripts, or modified devices. **App attestation, TLS, CORS, or JavaScript checksums do not replace server-side object authorization.**

## 4. Client-Side Checks That Are Useful but Insufficient

### 4.1. Hiding Buttons by Role

~~~tsx
// Useful for UX, NOT enforcement.
function DocumentToolbar({ canUpdate }: { canUpdate: boolean }) {
  return (
    <div>
      {canUpdate && <button>Edit document</button>}
    </div>
  );
}
~~~

If a user directly sends `PATCH /documents/:id`, this component does not run. The backend must still check `document.update`.

### 4.2. Route Guards in an SPA

~~~ts
// UX guard: blocks UI navigation, does not block the API.
if (!uiState.permissions.includes("admin.settings.update")) {
  navigate("/forbidden");
}
~~~

A user can still call the admin endpoint via another request. Route guards are useful for organizing navigation and reducing user mistakes, but they **do not protect command handlers or the database**.

### 4.3. Disabled Inputs and Hidden Fields

~~~html
<input name="ownerId" value="user-minh" disabled>
<input type="hidden" name="tenantId" value="T-A">
~~~

An HTTP request can contain arbitrary `ownerId` and `tenantId`, even if the form does not allow editing them. The server must use a **schema allowlist** and reject permission-controlling fields if they do not match the action. `disabled` and `hidden` only govern how a standard browser displays or submits the form.

### 4.4. Validation Checks in the Browser

~~~ts
// Useful for early error feedback to users.
if (amount <= 1_000_000) {
  enableSubmitButton();
}
~~~

Monetary limits, approval permissions, and separation of duties must be computed on the server from the **actual amount, currency, approver, and resource**. Never accept a client-supplied amount or a "limit checked" flag as the decision.

### 4.5. Reading Permissions from `localStorage`

~~~ts
const isAdmin = localStorage.getItem("role") === "admin";
~~~

Users can modify `localStorage`. This value may help decide how to present the UI **after permission data has been fetched from the server**, but it must never be sent to the server as authorization authority.

## 5. Typical Bypass Patterns

| Vulnerability | Scenario | What the Server Must Check |
| --- | --- | --- |
| **BFLA** | Viewer directly calls a hidden admin endpoint | Permission for the action/function |
| **BOLA/IDOR** | User replaces `D-A1` with `D-B1` | Object ownership/relation + tenant |
| **Mass assignment** | Body adds `ownerId`, `role`, `status` | Field allowlist and separate actions |
| **Horizontal privilege escalation** | Editor reads same-tenant document outside project/owner | Object-level scope |
| **Vertical privilege escalation** | Viewer invokes an admin function | Role/permission + SoD |
| **Cross-tenant access** | `T-A` token requests `T-B` resource | Resource's tenant and actual membership |
| **Field exposure** | API returns full ORM entity even though UI hides salary | Server-side field projection |
| **Workflow bypass** | Calls `approve` without going through review screen | Server-side status/approval/SoD |
| **Bulk bypass** | One valid item causes the entire batch to be processed | Per-item policy |
| **Worker bypass** | Export job runs with a full-privilege service account | Propagate actor scope and revalidate |
| **Cache bypass** | Reuses admin response for viewer | Cache keyed by authz context, invalidation |
| **CSRF** | Browser automatically sends cookie-bearing request in malicious context | CSRF protections and authorization coexist |

Specifically, **CORS is not authorization**. CORS governs which browsers allow JavaScript from another origin to read cross-origin responses under certain conditions; it does not block non-browser clients or verify roles, owners, or tenants. **CSRF protection** mitigates a class of cookie/session-based request forgery, but passing a CSRF check does not allow skipping authorization checks.

## 6. Server-Side Enforcement Architecture Diagram

~~~mermaid
flowchart TD
    C["Browser / Mobile / Script"] -->|"Request: id, action, payload"| G["Gateway / API"]
    G --> A["Authentication: verify caller"]
    A --> E["PEP: determine canonical action"]
    E --> R["Resolve resource from DB"]
    E --> I["PIP: roles/membership/relations/context"]
    R --> D["PDP: evaluate policy"]
    I --> D
    D --> Q{"Final Permit in scope?"}
    Q -->|"No"| X["Deny; no side effect"]
    Q -->|"Yes"| O["Enforce obligations + payload allowlist"]
    O --> W["Business service / conditional transaction"]
    W --> S["Authorized response DTO + audit"]
~~~

A **PEP (Policy Enforcement Point)** must sit on action execution paths; the PDP (Policy Decision Point) computes the decision; the PIP (Policy Information Point) supplies data needed to compute permissions; the PAP (Policy Administration Point) manages policies and versions.

Do not place a PEP only on a UI-facing route, because a service method may be called directly from a worker, GraphQL, cron, or another endpoint.

### Common PEP Locations

| Location | Useful For | Limitations |
| --- | --- | --- |
| API gateway | Authentication, rate limit, coarse route permissions | Often lacks detailed owner/resource/status |
| HTTP route middleware | Auth verification, tenant context, action mapping | Easy to bypass via other handlers or direct service calls |
| Business service | Understands domain commands and object constraints | Must receive principal/context from a trusted source |
| Database conditional DML/RLS | Row/tenant/state defense at the point of persistence | Does not understand all business rules, step-up, cases |
| Worker/job handler | Protects non-HTTP actions | Must load/revalidate subject and policy, not borrow service privilege |
| Frontend UI | UX, navigation, hiding inapplicable buttons | **Not a security boundary** |

Architectural recommendation: **enforce permissions at both API boundaries and sensitive business operations**, protect mutable conditions at the write point, and use the DB layer to mitigate mistakes. Do not turn disorganized duplicate checks into a source of inconsistency; share a unified policy and canonical action mapping.

## 7. Selecting the Canonical Action on the Server

The client should request a specific endpoint/command; the server determines the corresponding action.

~~~text
GET    /documents/:id             -> document.read
PATCH  /documents/:id/content     -> document.updateContent
POST   /documents/:id/approve     -> document.approve
POST   /documents/:id/export      -> document.export
POST   /documents/:id/transfer    -> document.transferOwnership
~~~

Do not let the client send `{"action":"document.read"}` to an endpoint with an approve side effect and have the PDP evaluate the self-declared action. Actions must be mapped **from the route/operation/domain command on the server**.

### Function and Object Are Not Interchangeable

For example, the `approver` role has the `document.approve` permission. Yet a document might:

- Not belong to the same tenant.
- Have been created by the approver themselves, violating SoD.
- Not yet be in `pending` status.
- Belong to a project outside the approver's scope.
- Have an expired approval case or a newer policy.

**A Permit for a function is not a Permit for every object.** When the PEP checks an action, it must identify the **specific resource** and context, rather than using `if (isApprover) approve(id)`.

## 8. The Server Must Obtain Authorization Facts from Trusted Sources

Suppose a handler receives:

~~~json
{
  "documentId": "D-A1",
  "tenantId": "T-A",
  "ownerId": "user-minh",
  "role": "editor",
  "approved": true,
  "title": "Updated copy"
}
~~~

Instead of trusting every field:

1. Actor ID comes from a session/token verified for signature, audience, issuer, expiry, and appropriate CSRF/session protections.
2. The document is loaded from the database by ID within the verified tenant scope.
3. `ownerId`, `createdBy`, `status`, `tenantId`, and version come from the actual record.
4. Membership and roles/permissions come from the IAM/DB/PIP for the right tenant.
5. Approval/case/step-up comes from the workflow/identity service, not from `approved=true`.
6. `title` is content input **to be validated**, not authority.
7. The PDP evaluates the policy based on verified facts.
8. The PEP writes only allowlisted fields that are Permitted.

### Selected Tenant Can Be Requested by the Client — but Must Be Verified

A user may be a member of multiple tenants. The UI lets them pick `T-A` or `T-B`, but the tenant choice is a **candidate**. The server must verify that the user has active membership in the selected tenant and that the **target resource's tenant** also matches, unless a dedicated cross-tenant grant policy applies.

### Token Data Is a Snapshot

A token may carry roles signed at T1 that were revoked at T2. Freshness policies must specify how versions, TTL, introspection, or session revocation are checked. For high-risk actions (role grants, fund transfers, approvals), checking current authority close to execution time is usually necessary.

## 9. Designing a Pure Policy Decision Function in TypeScript

Below is a **framework-agnostic learning example**. It assumes the input objects have been loaded/validated by a trusted server component.

### Modeling Actor, Membership, Document, and Context

~~~ts
type Action =
  | "document.read"
  | "document.updateContent"
  | "document.approve"
  | "document.export";

type Role = "viewer" | "editor" | "approver";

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
  createdBy: string;
  title: string;
  status: "draft" | "pending" | "approved";
  classification: "normal" | "restricted";
  version: number;
  // Internal field not exposed directly to views.
  riskNote: string | null;
};

type VerifiedContext = {
  tenantId: string;
  stepUpVerified: boolean;
  mandatoryAuditAvailable: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const ROLE_PERMISSIONS: Readonly<Record<Role, readonly Action[]>> = {
  viewer: ["document.read"],
  editor: ["document.read", "document.updateContent"],
  approver: ["document.read", "document.approve"]
};
~~~

### Deny-by-Default Policy

~~~ts
function decideDocumentAccess(input: {
  actor: Actor;
  action: string;
  membership: Membership | null;
  document: DocumentRecord;
  context: VerifiedContext;
}): Decision {
  const { actor, action, membership, document, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny",
    reasonCode
  });

  if (!actor.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      membership.userId !== actor.id ||
      membership.tenantId !== document.tenantId ||
      membership.status !== "active" ||
      context.tenantId !== document.tenantId) {
    return deny("TENANT_OR_MEMBERSHIP_MISMATCH");
  }

  if (action !== "document.read" &&
      action !== "document.updateContent" &&
      action !== "document.approve") {
    // Export and any action without an explicit Allow are blocked.
    return deny("NO_EXPLICIT_ALLOW_FOR_ACTION");
  }

  const hasFunctionPermission = membership.roles.some(role =>
    ROLE_PERMISSIONS[role]?.includes(action) === true
  );
  if (!hasFunctionPermission) return deny("MISSING_FUNCTION_PERMISSION");

  if (action === "document.read") {
    if (document.classification === "restricted" &&
        (document.ownerId !== actor.id || !context.stepUpVerified)) {
      return deny("RESTRICTED_READ_NOT_ALLOWED");
    }
    return { effect: "Permit", ruleId: "document-read.v1" };
  }

  if (action === "document.updateContent") {
    if (document.ownerId !== actor.id) return deny("NOT_OWNER");
    if (document.status !== "draft") return deny("NOT_DRAFT");
    return { effect: "Permit", ruleId: "update-owned-draft.v1" };
  }

  if (action === "document.approve") {
    if (document.status !== "pending") return deny("NOT_PENDING");
    if (document.createdBy === actor.id) return deny("SELF_APPROVAL");
    if (!context.stepUpVerified) return deny("STEP_UP_REQUIRED");
    if (!context.mandatoryAuditAvailable) {
      return deny("MANDATORY_AUDIT_UNAVAILABLE");
    }
    return { effect: "Permit", ruleId: "approve-independent.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Limitations of the sample code:**

- `context.tenantId` must be a **server-verified tenant context**, not an unverified client header.
- `membership.roles` must be active roles with trusted scope and version, not `localStorage`.
- `document` must be loaded from the repository, not constructed from the request body.
- Role permissions here are a static mapping for explanation; real systems may use a versioned catalog/PAP.
- The restricted read rule in this simple example only checks owner + step-up; real products must add appropriate purpose/case/field policies.
- `mandatoryAuditAvailable` only represents a decision condition; **the PEP must still fulfill the audit obligation**—a `true` flag is insufficient if the audit write fails.
- A Permit at evaluation time **does not replace transaction/commit-time conditions** if the resource or permissions can change.

### Policy Is a Conditional Function, Not a Client-Editable Boolean

Do not design a backend like this:

~~~ts
// UNSAFE: the caller declares the authorization check result.
if (request.body.canEdit === true) {
  await repository.updateDocument(request.params.id, request.body);
}
~~~

Instead, obtain the actor and resource from trusted sources, call `decideDocumentAccess` or a trusted PDP, and execute **only the permitted changes**.

## 10. PEP in an HTTP Handler

A handler should:

1. Authenticate the actor.
2. Resolve the verified tenant context.
3. Look up the resource by tenant/ID from the repository.
4. Load membership, roles, relations/owner, and trusted context.
5. Call the PDP/policy with the **canonical action**.
6. If Permit, validate the payload and enforce obligations.
7. Write using a transaction/conditional update; return an authorized DTO.
8. Audit the decision and execution outcome, handling errors without failing open.

### Document Read Example

~~~ts
async function getDocument(request: Request, documentId: string) {
  // The auth/db/pip/response components here are illustrative APIs.
  const actor = await requireAuthenticatedActor(request);
  const tenantId = await resolveVerifiedTenantContext(actor, request);

  let document: DocumentRecord | null;
  let membership: Membership | null;
  try {
    document = await db.findDocumentInTenant(documentId, tenantId);
    if (!document) return notFound();
    membership = await pip.loadMembership(actor.id, tenantId);
  } catch {
    return serviceUnavailable(); // No Permit when facts are missing.
  }

  const decision = decideDocumentAccess({
    actor: { id: actor.id, authenticated: true },
    action: "document.read",
    membership,
    document,
    context: {
      tenantId,
      stepUpVerified: actor.verifiedFreshStepUp,
      mandatoryAuditAvailable: true
    }
  });

  if (decision.effect !== "Permit") {
    await auditDeniedAttemptBestEffort({
      actorId: actor.id,
      action: "document.read",
      tenantId,
      resourceId: documentId,
      reasonCode: decision.reasonCode
    });
    return notFoundOrForbidden();
  }

  return ok(toAuthorizedDocumentView(document));
}

function toAuthorizedDocumentView(document: DocumentRecord) {
  return {
    id: document.id,
    title: document.title,
    status: document.status
  };
}
~~~

With sensitive field lists, projection/DTOs must follow field-level policy rather than assuming a single generic DTO suffices. `riskNote` is intentionally **excluded from the response** to illustrate an allowlist. In a real product, the policy may return additional per-field masking/audit obligations.

### Why Look Up Documents by Tenant?

`db.findDocumentInTenant(id, tenantId)` must actually query **both ID and tenant** (rather than fetching by ID and serializing the object before evaluating permissions). This reduces the risk of inadvertently viewing another tenant's data and helps limit object existence disclosure.

**Do not return raw exceptions or secret metadata** to the caller when an object does not exist or is unauthorized. Choose `403` or `404` per the API contract, as long as nothing outside permitted scope is disclosed.

## 11. Payload Validation and Preventing Mass Assignment

Even when an actor has the `document.updateContent` permission, they **do not automatically have the right** to change `ownerId`, `tenantId`, `status`, or `riskNote`.

### Illustrative Malicious Input

~~~json
{
  "title": "New title",
  "ownerId": "user-attacker",
  "tenantId": "T-B",
  "status": "approved",
  "riskNote": "delete internal warning"
}
~~~

**Unsafe:**

~~~ts
// ORM update with every body key creates a mass assignment vulnerability.
await db.document.update({
  where: { id: params.id },
  data: request.body
});
~~~

### Allow Only Editable Content Fields

~~~ts
type EditableDocumentPatch = {
  title: string;
};

function parseEditableDocumentPatch(body: unknown): EditableDocumentPatch {
  if (typeof body !== "object" || body === null ||
      Array.isArray(body)) {
    throw new Error("INVALID_BODY");
  }

  const record = body as Record<string, unknown>;
  const keys = Object.keys(record);
  if (keys.length !== 1 || keys[0] !== "title") {
    throw new Error("UNSUPPORTED_FIELDS");
  }
  if (typeof record.title !== "string" ||
      record.title.trim().length === 0 ||
      record.title.length > 200) {
    throw new Error("INVALID_TITLE");
  }
  return { title: record.title.trim() };
}
~~~

**Type validation and permission checking are two different things.** This function rejects unsupported fields, but **does not prove** the actor is allowed to edit the title. Call the repository only after the server evaluates the policy for the real actor and resource.

A `document.approve` endpoint should accept a dedicated payload (e.g., a bounded reason) and execute a state transition with SoD; do not use a generic content PATCH to accept `{"status":"approved"}`.

## 12. SQL: Constraining Tenant and Role at the Point of Write

A minimal PostgreSQL schema example:

~~~sql
CREATE TABLE tenant_memberships (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    created_by TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft','pending','approved')),
    classification TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE tenant_role_assignments (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    role_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'revoked')),
    PRIMARY KEY (tenant_id, user_id, role_id),
    FOREIGN KEY (tenant_id, user_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL,
    permission_id TEXT NOT NULL,
    PRIMARY KEY (role_id, permission_id)
);
~~~

### Do Not Use an ID-Only Update

~~~sql
-- WRONG: does not constrain tenant, owner, role, status, or version.
UPDATE documents SET title = :title
WHERE id = :document_id;
~~~

A better conditional update:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS a
      ON a.tenant_id = m.tenant_id
     AND a.user_id = m.user_id
    JOIN role_permissions AS rp
      ON rp.role_id = a.role_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
      AND a.status = 'active'
      AND rp.permission_id = 'document.updateContent'
  )
RETURNING d.tenant_id, d.id, d.version;
~~~

All parameters must be passed via **parameterized queries**, never by concatenating SQL strings from the request body. `:verified_tenant_id` comes from the verified context, `:authenticated_actor_id` from the authenticated principal, and `:validated_title` from schema validation.

**If UPDATE returns 0 rows, do not report success.** The resource may not exist, may not belong to the tenant, permissions may have been revoked, or owner/status/version may no longer match; how `403`/`404`/`409` is represented must follow an anti-information-disclosure policy.

### Not Every Race Is Solved by a Single WHERE Clause

Conditional DML mitigates TOCTOU, but when membership or roles change in a **concurrent transaction**, the isolation level, locking, or version policy still determines how long permissions can be stale. If revoking a permission must take effect before commit, you must design how permission changes are serialized with the corresponding action.

In particular, role conditions in SQL **do not automatically enforce** off-database constraints such as step-up, case, device trust, or external approvals; these must be verified using transactions/protocols consistent with the risk.

## 13. Approval Is a Separate Action, Not Free-Form Field Editing

Suppose the `approver` role is permitted to approve a `pending` document as long as they are not its creator.

~~~sql
UPDATE documents AS d
SET status = 'approved',
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.status = 'pending'
  AND d.created_by <> :authenticated_actor_id
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS a
      ON a.tenant_id = m.tenant_id
     AND a.user_id = m.user_id
    JOIN role_permissions AS rp
      ON rp.role_id = a.role_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
      AND a.status = 'active'
      AND rp.permission_id = 'document.approve'
  )
RETURNING d.id, d.status, d.version;
~~~

This statement shows that **SoD, status, role, and tenant** must be constrained at the write point. It **does not replace** checks for step-up, project relationship, document classification, approval case, or the real policy's audit obligations.

Do not use `document.updateContent` to directly edit the status to `approved`; that is **Broken Function Level Authorization** if the action requires a separate permission.

## 14. PEP for Write Commands: Decision and Execution Must Be Bound Together

~~~ts
async function patchDocumentTitle(request: Request, documentId: string) {
  const actor = await requireAuthenticatedActor(request);
  const tenantId = await resolveVerifiedTenantContext(actor, request);

  let doc: DocumentRecord | null;
  let membership: Membership | null;
  try {
    doc = await db.findDocumentInTenant(documentId, tenantId);
    if (!doc) return notFound();
    membership = await pip.loadMembership(actor.id, tenantId);
  } catch {
    return serviceUnavailable();
  }

  const decision = decideDocumentAccess({
    actor: { id: actor.id, authenticated: true },
    action: "document.updateContent",
    membership,
    document: doc,
    context: {
      tenantId,
      stepUpVerified: false,
      mandatoryAuditAvailable: true
    }
  });
  if (decision.effect !== "Permit") return forbidden();

  const patch = parseEditableDocumentPatch(await request.json());
  const updated = await db.updateDocumentTitleConditionally({
    tenantId,
    documentId: doc.id,
    actorId: actor.id,
    expectedVersion: doc.version,
    title: patch.title
  });
  if (!updated) return conflictOrNotFound();

  return ok(toAuthorizedDocumentView(updated));
}
~~~

This is **illustrative pseudocode**, not standalone runnable code: auth, DB, PIP, and response helpers must be implemented in the project. `updateDocumentTitleConditionally` must enforce the right conditions in SQL or equivalent and ensure no other code path writes bypassing authorization.

**Important:** A `Permit` is an authorization result at a point in time; `updated` is the commit result. Audit must not record "updated successfully" if the conditional update returned 0 rows or the transaction rolled back.

## 15. Return Responses via an Allowlist, Do Not Serialize ORM Entities

Even after the PEP permits reading a document, the response must still obey **field-level authorization**.

~~~ts
// UNSAFE if the entity contains sensitive data.
return res.json({ ...documentFromDatabase });

// BETTER: server constructs DTO per policy.
return res.json({
  id: documentFromDatabase.id,
  title: documentFromDatabase.title,
  status: documentFromDatabase.status
});
~~~

For example, the database has `riskNote`, `bankAccount`, or `privateMetadata`. Just because a UI does not display them **does not mean** those fields are safe to send to the browser. Users can open the Network tab, read the JSON, client memory, or cache.

### When Adding a New Field

If a developer adds `secretKeyReference` to the entity, a handler returning `{...entity}` can accidentally leak that field on deployment day. **Default-deny projection** prevents leaking new fields: the DTO must be updated and the policy reviewed before the new field appears.

### Masking Is Not Full Reading

If the UI only displays the last four digits of an account, the server must perform projection/masking before returning the response. Do not send the full account to the client and use CSS/JavaScript to render `*` characters. Any masking and field selection can be **obligations** to enforce at the PEP.

## 16. Do Not "Fail Open" When Authorization Checks Fail

An anti-pattern:

~~~ts
// UNSAFE: if PDP errors, let it pass.
let allowed = true;
try {
  allowed = await authorizationService.canUpdate(actor, document);
} catch (err) {
  log.warn(err);
}
if (allowed) await updateDocument();
~~~

When the PDP times out, `allowed` remains `true`. This is **fail-open**.

### Use an Explicit Permit Result

~~~ts
type RemoteDecision =
  | { effect: "Permit"; policyVersion: string }
  | { effect: "Deny"; reasonCode: string }
  | { effect: "NotApplicable" }
  | { effect: "Indeterminate" };

async function requirePermitForOperation(
  requestContext: TrustedRequestContext,
  action: string,
  resourceId: string
): Promise<void> {
  let decision: RemoteDecision;
  try {
    decision = await pdp.evaluate({
      principal: requestContext.principal,
      action,
      resourceId,
      tenantId: requestContext.verifiedTenantId
    });
  } catch {
    throw new AuthorizationUnavailableError();
  }

  if (decision.effect !== "Permit") {
    throw new AccessDeniedError();
  }
}
~~~

`TrustedRequestContext` and the exceptions here are illustrative interfaces, not a ready-made SDK. In a real system, the PEP must also verify **decision binding**: the Permit is signed/authenticated or received over a trusted channel, matches the exact actor, action, resource, tenant, context, policy version, and validity window—not an object `{"effect":"Permit"}` sent by the client.

### Error and Behavior Matrix

| Case | Safe Decision | Notes |
| --- | --- | --- |
| Not logged in | Do not execute, usually `401` | Do not infer actor from body |
| Role lacks permission | Do not execute, usually `403` | May use `404` to limit object disclosure |
| Object outside tenant | Do not execute | Do not disclose other owner/tenant |
| PDP returns `Deny` | Do not execute | May audit internal reasonCode |
| PDP returns `NotApplicable` | Do not execute | No Allow rule exists |
| PDP returns `Indeterminate` | Do not execute | No trustworthy decision |
| PDP/PIP timeout | Do not execute, possibly `503` | Never default to Permit |
| Audit/masking obligation fails | Do not execute obligation-dependent part | Permit conditions unmet |
| Permit but UPDATE affects 0 rows | Do not report success | Possible conflict/revoked permission |
| Commit succeeded but response lost | Needs idempotency/reconciliation | Do not infer DB rollback from HTTP timeout |

**Fail closed does not mean always returning HTTP 403 for every error.** Response codes may distinguish system outages from lack of permission, but **never execute an action without a trustworthy Permit**.

## 17. CORS, CSRF, TLS, and Tokens: Supporting Controls, Not Replacements for Authorization

### CORS

**Cross-Origin Resource Sharing** is primarily a browser mechanism controlling whether JavaScript on one origin can access responses from another origin. A CLI script, service, or custom client is not required to behave like a browser. Properly configured CORS **does not stop** a viewer from calling the legitimate API with valid credentials while lacking permission.

### CSRF

When APIs rely on cookies/sessions automatically sent by browsers, CSRF can cause an untrusted page to trigger requests on a user's behalf. Controls such as `SameSite`, CSRF tokens, `Origin` checks, proper method design, and session handling can be critical. **A request that passes a CSRF check still needs object/function authorization**; conversely, checking roles does not solve all CSRF risks.

### TLS/mTLS

TLS protects confidentiality and integrity in transit when properly configured. mTLS can authenticate one service calling another. However, **authenticating service A does not automatically allow service A to edit every resource**; business permissions or the delegation scope of the actor the service represents must still be evaluated.

### JWT or Access Token

A validly signed token may contain:

~~~json
{
  "sub": "user-minh",
  "aud": "document-api",
  "tenantId": "T-A",
  "roles": ["viewer"]
}
~~~

The server must verify signature, issuer, audience, algorithm, expiration, and constraints per design. Afterward, policy is still required:

~~~text
Token authenticated("user-minh") = true
       DOES NOT IMPLY
Permit(document.update, D-A1) = true
~~~

Token roles can be a snapshot. Role grants in another tenant, suspended memberships, or document status changes must be reflected through appropriate policy freshness/revocation mechanisms.

### Rate Limiting

Rate limiting reduces abuse, brute force, and cost, but it is not authorization. **A single unauthorized request** can still cause severe data exposure if an endpoint lacks a PEP.

## 18. How Do Frontend and Server Cooperate?

Just because client-side checks are untrusted does not mean all UI checks should be removed. **The two layers serve different purposes**:

| Client/UI | Server/API |
| --- | --- |
| Hide buttons, explain why the user cannot perform an action | Final decision for the actual request |
| Disable form when input data is missing | Independently validate the request body |
| Compute permission previews for display | Load roles/membership/resource from trusted sources |
| Show notification when roles change | Re-evaluate permissions on every required operation |
| Navigate to the appropriate page | Protect every endpoint and service action |
| Report errors before sending request | Do not write to DB or cause side effects on Deny |

### A "Capabilities" Endpoint for the UI

A server might return:

~~~json
{
  "documentId": "D-A1",
  "capabilities": {
    "canRead": true,
    "canUpdate": false,
    "canApprove": false
  }
}
~~~

The UI uses this data to decide which buttons to display. However, the response **can become stale immediately after being fetched**: roles are revoked, the document changes owner, or status changes. When the user actually clicks the action, the server **must re-evaluate permissions**.

### UX When Roles Change

Do not promise that the UI will always be instantaneously synchronized with policy. Handle Deny/Conflict responses cleanly:

- Display a safe reason without leaking data from other tenants.
- Refresh capabilities/resources if needed.
- Do not infinitely auto-retry a Denied action.
- Do not assume a hidden button proves no endpoint exists.

## 19. How Much Can an API Gateway Protect?

A gateway usually knows:

- Whether the caller is authenticated.
- Which token/scopes were presented.
- Which route/method was requested.
- Routing-level tenant/path, sometimes from verified token context.

However, the gateway may **not know**:

- Who `D-A1.ownerId` actually is.
- Whether the document has changed tenant or status.
- Whether the approval case is still valid.
- Whether a parent folder has broken inheritance.
- Whether the `salary` field is restricted by purpose.

Therefore, the gateway can act as a **first-layer PEP**, but domain services or the data-access layer still need object/context-aware enforcement.

### Anti-Gateway-Bypass Rule

Do not protect only public routes if the service still exposes internal endpoints called directly:

~~~text
Client -> API Gateway (authn + coarse authz) -> Document Service
Internal Worker ------------------------------> Document Service
Admin Job -------------------------------------> Document Service
~~~

If workers and admin jobs bypass the gateway, the document service must enforce **trusted service identity + effective actor/context + domain authorization** accordingly. Do not rely on an "internal" label to turn a service into a superuser across all tenants.

## 20. GraphQL and Nested Field Resolvers

GraphQL lets clients choose which fields to retrieve. A root resolver may Permit an object while nested fields still need separate checks:

~~~graphql
query {
  document(id: "D-A1") {
    id
    title
    riskNote
    owner {
      personalEmail
    }
  }
}
~~~

If the `document` resolver only checks `document.read` and returns an ORM entity, `riskNote` or `owner.personalEmail` may leak even if the default UI does not select those fields.

### Check at the Right Resolver/Domain Layer

~~~ts
const resolvers = {
  Document: {
    riskNote: async (document: DocumentRecord, _: unknown, ctx: ApiContext) => {
      const decision = await ctx.authz.evaluate({
        actor: ctx.actor,
        action: "document.riskNote.read",
        resourceId: document.id,
        tenantId: document.tenantId
      });
      if (decision.effect !== "Permit") return null;
      return ctx.db.loadAuthorizedRiskNote(document.id, document.tenantId);
    }
  }
};
~~~

`ApiContext` is an illustrative type and must be constructed on the **server** after authentication. Returning `null` for a Denied field is only appropriate when the GraphQL schema and information-leakage policy permit it; a system may choose field-level errors or omit sensitive fields from general queries. Do not treat `null` as always equivalent to "Denied."

### Commonly Missed GraphQL Vectors

- Aliases and fragments can request the same field under multiple names.
- Nested resolvers can return data from another tenant.
- Batching/DataLoader can cache an object fetched for a high-privilege actor and reuse it for a lower-privilege actor.
- Mutations invoking commands similar to REST still require `document.approve`.
- Introspection/schema visibility does not replace value-level checks.
- GraphQL subscriptions also have long-lived delivery streams and must handle revocation.

**Do not check roles only on the root query or block operation names only in the UI.** Check domain actions and fields on the actual object.

## 21. REST, gRPC, WebSocket, and Other Entry Points

| Channel | Potential Bypass Path | How to Enforce |
| --- | --- | --- |
| REST | Calling admin routes directly, changing ID, changing method | Authn + canonical action + object/tenant |
| GraphQL | Mutations, nested resolvers, fragments | Policy at resolver/domain layer |
| gRPC | Methods called by other services | Service principal + effective actor + action |
| WebSocket | Successful handshake followed by unauthorized commands | Check every message/command with side effects |
| Server-Sent Events | Initial subscription valid, role later revoked | Scope and re-check permissions/freshness |
| Background job | Worker uses strong service credential | Actor/resource scope from trusted source, revalidate |
| CLI/batch import | Bypasses browser UI | Use the same canonical policy |
| Admin console | Admin UI hidden from viewer but API left open | Admin action PEP + tenant/SoD |
| Object storage | File URLs guessable or overly broad | File authorization before issuing URL, TTL |
| Internal event consumer | Receives forged "approve" event or integrity error | Authenticate producer, validate event, enforce command |

### WebSockets Must Not Check Only at Handshake

A user connects while holding `chat.room.write`, and later has the role revoked. If the server keeps the socket open indefinitely and trusts an `authorized=true` flag from the handshake, the user can keep sending messages. For side-effecting commands or sensitive data, revalidation/expiry/subscription invalidation policies are needed, especially when membership and tenant change.

~~~text
WebSocket connection authenticated -> enough to know initial actor.
Message: updateDocument(D-A1)      -> requires document.updateContent authorization.
Message: approveDocument(D-A1)     -> requires document.approve + SoD.
Message: joinTenant(T-B)           -> requires tenant membership/scope.
~~~

### Server-Rendered UI and BFF

Server-Side Rendering or a Backend-for-Frontend can **withhold information from the client** if policies are applied properly before rendering. However, if the domain API has another unguarded route, SSR **cannot protect that route**. Decisions must live on every effective backend operation.

## 22. List/Search/Count/Bulk: Check **Per Data Set**

### Lists

~~~sql
-- RISK: returning all documents in the DB for the client to filter.
SELECT * FROM documents;
~~~

The client must not receive the system-wide dataset and pick valid tenants itself. Instead, query by verified tenant and object scope **before returning the response**.

~~~sql
SELECT d.tenant_id, d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :authenticated_actor_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND d.classification = 'normal'
ORDER BY d.id
LIMIT :page_size OFFSET :offset;
~~~

This query only expresses tenant/membership/classification, which is **not sufficient for complex object-level policies** (owner, project relation, explicit deny). All conditions must be combined, or an equivalent permission-filtering mechanism applied before counting, paginating, and exposing metadata.

### Count, Filter, Autocomplete, Sort

An API may withhold `T-B` documents, yet `/search?owner=...`, counts, or facets can still disclose the number of documents in `T-B`. **Inference through aggregate results can also be a leak.** Permission conditions must apply to the full row set used for counts, sorting, filtering, and snippets.

### Bulk Operations

~~~json
{
  "documentIds": ["D-A1", "D-A2", "D-B9"],
  "operation": "archive"
}
~~~

If `D-A1` is valid, do not use a single Permit for `D-A1` to process both `D-A2` and `D-B9`.

Two common contracts exist:

- **All-or-nothing:** check every element; if any is Denied, roll back or execute none of the batch.
- **Partial result:** execute only items with individual Permits and return per-item statuses, without leaking details of out-of-scope resources in the response.

Define the contract explicitly; both still require **per-object/action** checks, TOCTOU protection, and side-effect checks.

## 23. Workers, Queues, and Scheduled Tasks

Background workers typically hold broader technical privileges than an ordinary user. This creates a **confused deputy** risk.

### Failure Scenario

~~~text
1. Lan can only read D-A1 in tenant T-A.
2. Lan clicks Export in the UI (UI may be buggy/tampered).
3. API enqueues job { tenantId: "T-A", all: true }.
4. Worker uses a service account with SELECT across the entire database.
5. CSV file contains data from tenants T-A and T-B.
~~~

Checking the Export button in the browser is pointless if the API and worker do not evaluate `document.export` and its scope.

### Secure Job Design

~~~json
{
  "jobId": "job-501",
  "requestedByActorId": "user-lan",
  "verifiedTenantId": "T-A",
  "canonicalAction": "document.export",
  "resourceIds": ["D-A1"],
  "policyVersion": "authz-v4",
  "createdAt": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-11-28T10:15:00Z"
}
~~~

This is **server-created job metadata written via a trusted queue**, not something the browser self-labeled `verified`. The worker must:

1. Authenticate the event/job source and verify integrity.
2. Load the actor/effective subject and tenant scope from a trusted source.
3. Verify export permission and the resource/field set under execution-time policy.
4. Never treat service credentials as Lan's business permission.
5. Never create/upload files exceeding tenant/field scope; store files with appropriate ACLs and TTL.
6. Audit enqueue, execution, download, and failures.

If roles are revoked after job creation, there must be an **authorization freshness** rule: re-evaluate at run time, lock permissions at creation time with a specific scope/TTL, or cancel. For sensitive data, never assume permissions persist indefinitely after enqueueing.

### Scheduled Tasks Without a Direct User

A cron job may run under a **service principal** and independent policy—for example, `service:retention-cleanup` deleting only expired resources within the right tenant/retention scope. Never impersonate a human admin by setting `actorId="system"` and skipping all checks.

## 24. File Downloads, Signed URLs, and Object Storage

Hiding the Download button in the UI does not protect a file if the direct URL remains accessible.

~~~text
GET /api/documents/D-A1/attachments/F-8/download
~~~

The server must:

- Authenticate the actor and canonical action `attachment.download`.
- Resolve attachment `F-8`, its parent document, and the real tenant.
- Check whether the actor has permission on both attachment and document per policy.
- Check classification/field/retention and obligations.
- Only after Permit return the content or issue a short-lived signed URL.

**A storage key or tenant-prefixed path is not a policy by itself.** If the bucket is public or the signed URL is overly broad, users can bypass the API on subsequent downloads. Issued URLs may remain usable until expiry if storage does not support instant revocation; choose TTL, scope, and revocation strategy appropriately.

### Avoiding Parent–Child Boundary Mistakes

Do not trust:

~~~json
{
  "documentId": "D-A1",
  "attachmentId": "F-B9",
  "tenantId": "T-A"
}
~~~

The server must verify that `F-B9` actually belongs to `D-A1` and the same tenant; otherwise, an attachment from `T-B` could be downloaded via a `T-A` document URL.

## 25. Caching and Authorization Freshness

A cache key based only on path:

~~~text
cache key: /api/documents/D-A1
value: response containing restricted fields seen by an auditor
~~~

can cause **field-level disclosure** if reused for a viewer. Another cache could hold an old `Permit` after a role is revoked or a document changes owner/tenant.

### Factors That Commonly Affect Decisions

~~~text
actor / effective subject
action
tenant
resource ID / owner / status / ancestry
membership and role assignment version
field visibility
policy version
context: step-up, case, purpose, device
grant/delegation status and expiry
~~~

You do not necessarily pack every field into one cache key. You can use **version stamps, invalidation, short TTLs, or avoid caching** sensitive decisions. What matters is that policy defines when a cache is trusted and how it is invalidated.

### Response Cache vs. Decision Cache

| Cache | Contents | Risk |
| --- | --- | --- |
| **Response cache** | Actual JSON/file | Plaintext leak across users/tenants/roles |
| **Decision cache** | Permit/Deny for actor+resource+action | Stale Permit after revoke/move/status |
| **PIP cache** | Roles, membership, ownership, graph | Policy evaluated on stale attributes |
| **Frontend capabilities cache** | Buttons allowed to render | Outdated UI; must not grant server authority |

Frontend caches may cause stale UX, but **must never affect the correctness of the server PEP**.

## 26. TOCTOU: Permissions Can Change Between Check and Commit

**Time-of-check/time-of-use** is the gap between **verifying permissions** and **executing the action**.

~~~text
T1: Lan is an active editor, owner of D-A1, status=draft.
T2: Lan sends PATCH D-A1; PDP returns Permit.
T3: Admin transfers D-A1 owner to Minh or revokes editor role.
T4: Lan's PATCH still performs an unconditional UPDATE.

=> Checking only at T2 can result in an unauthorized write at T4.
~~~

### Appropriate Defenses

- **Conditional update:** WHERE tenant, owner, status, version, and membership/permission if stored in the DB.
- **Optimistic locking:** compare resource version, return conflict if version changed.
- **Transaction/row lock:** read/write related facts within a designed isolation scope.
- **Permission/grant version:** check that permission data was not revoked between check and use.
- **Atomic business transition:** do not split approval into "check, then ID-only UPDATE status" in two places.
- **Idempotency key:** prevent retrying side-effecting actions multiple times when responses are lost.

**No single SQL statement guarantees against all races in all architectures.** If roles reside in an external IAM, consistency between the permission service and DB must be decided—using versions, TTLs, distributed protocols, or accepting a risk-assessed revocation window.

### Reads Also Need Freshness

When a document leaves a project that Lan was allowed to read mid-request, policy may require re-checking or a consistent snapshot before serving data. Not every read in every system must be serializable, but **consistency must be defined** according to sensitivity rather than silently using indefinitely stale Permits.

### Events After Commit

Do not emit an "Approved" webhook/email/report export before the transaction actually commits. A **transactional outbox** or equivalent links DB changes and events, though idempotent/retry-safe consumers and accurate execution-outcome auditing are still needed.

## 27. Audit: Authorization Decisions and Execution Outcomes

A standardized event may contain:

~~~json
{
  "event": "authorization.decision",
  "requestId": "req-901",
  "actorId": "user-minh",
  "effectiveSubjectId": "user-minh",
  "action": "document.updateContent",
  "resourceId": "D-A1",
  "tenantId": "T-A",
  "policyId": "update-owned-draft.v1",
  "effect": "Deny",
  "reasonCode": "MISSING_FUNCTION_PERMISSION",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Audits should record the **real actor**, tenant, canonical action, resource, policy source/version, effect, obligations, and execution outcome. If delegation/impersonation occurred, record the issuer/delegator and effective subject accurately.

### Do Not Log Secrets

Avoid logging:

- Full access tokens, session cookies, API keys, passwords.
- `riskNote`, bank account numbers, restricted payloads.
- Full request/response bodies containing sensitive fields.
- SQL parameters containing unnecessary personal data.

Instead, use structured events with **redaction/data minimization**. Detailed Deny reasons may belong only in internal logs; the client does not necessarily need to learn the tenant/owner/resource of a Denied object.

### Mandatory Audit as an Obligation

For sensitive actions like granting roles, transferring funds, or deleting data, architecture may require **reliable audit recording** before or atomically with commit. A frontend flag `auditEnabled=true` does not satisfy this obligation. If the audit sink cannot meet the required guarantee, the PEP must not proceed per policy.

### Operational Observability

- Deny counts by action, rule, and tenant at safe aggregation levels.
- PDP/PIP timeout errors and fail-closed request counts.
- HTTP 2xx responses when conditional UPDATE affected 0 rows — target **0**.
- Exceptions swallowed by middleware where the command still continued — target **0**.
- Endpoints/consumers missing PEP per instrumentation/coverage.
- Cross-tenant accesses or field leaks detected by tests.
- **Zero side effects without a final Permit**.

## 28. Unit Testing Policy with `node:test`

Assume `Actor`, `Membership`, `DocumentRecord`, `VerifiedContext`, `decideDocumentAccess`, and `parseEditableDocumentPatch` are imported from the corresponding policy module:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const minh: Actor = { id: "minh", authenticated: true };
const viewerA: Membership = {
  userId: "minh",
  tenantId: "T-A",
  status: "active",
  roles: ["viewer"]
};
const editorA: Membership = {
  ...viewerA,
  roles: ["editor"]
};
const approverA: Membership = {
  ...viewerA,
  roles: ["approver"]
};
const draftOwned: DocumentRecord = {
  id: "D-A1",
  tenantId: "T-A",
  ownerId: "minh",
  createdBy: "lan",
  title: "Document A1",
  status: "draft",
  classification: "normal",
  version: 1,
  riskNote: "internal"
};
const context: VerifiedContext = {
  tenantId: "T-A",
  stepUpVerified: false,
  mandatoryAuditAvailable: true
};

function decide(overrides: {
  actor?: Actor;
  action?: string;
  membership?: Membership | null;
  document?: DocumentRecord;
  context?: VerifiedContext;
} = {}): Decision {
  return decideDocumentAccess({
    actor: overrides.actor ?? minh,
    action: overrides.action ?? "document.updateContent",
    membership: overrides.membership === undefined
      ? viewerA : overrides.membership,
    document: overrides.document ?? draftOwned,
    context: overrides.context ?? context
  });
}

test("viewer cannot update even if UI shows button", () => {
  assert.equal(decide().effect, "Deny");
});

test("editor owner can update when draft", () => {
  assert.equal(decide({ membership: editorA }).effect, "Permit");
});

test("same-tenant editor who is not owner is Denied", () => {
  assert.equal(decide({
    membership: editorA,
    document: { ...draftOwned, ownerId: "someone-else" }
  }).effect, "Deny");
});

test("editor owner when document is already approved is Denied", () => {
  assert.equal(decide({
    membership: editorA,
    document: { ...draftOwned, status: "approved" }
  }).effect, "Deny");
});

test("resource in another tenant cannot use T-A role", () => {
  assert.equal(decide({
    membership: editorA,
    document: { ...draftOwned, tenantId: "T-B" }
  }).effect, "Deny");
});

test("suspended membership or mismatched subject is Denied", () => {
  assert.equal(decide({
    membership: { ...editorA, status: "suspended" }
  }).effect, "Deny");
  assert.equal(decide({
    membership: { ...editorA, userId: "attacker" }
  }).effect, "Deny");
});

test("unauthenticated or null membership has no Permit", () => {
  assert.equal(decide({
    actor: { ...minh, authenticated: false },
    membership: editorA
  }).effect, "Deny");
  assert.equal(decide({ membership: null }).effect, "Deny");
});

test("read restricted requires direct owner and step-up", () => {
  const restricted = {
    ...draftOwned, classification: "restricted" as const
  };
  assert.equal(decide({
    action: "document.read",
    document: restricted
  }).effect, "Deny");
  assert.equal(decide({
    action: "document.read",
    document: restricted,
    context: { ...context, stepUpVerified: true }
  }).effect, "Permit");
});

test("approver can only approve pending non-self-created document", () => {
  const pending = {
    ...draftOwned, status: "pending" as const
  };
  assert.equal(decide({
    action: "document.approve",
    membership: approverA,
    document: pending,
    context: { ...context, stepUpVerified: true }
  }).effect, "Permit");

  assert.equal(decide({
    action: "document.approve",
    membership: approverA,
    document: { ...pending, createdBy: "minh" },
    context: { ...context, stepUpVerified: true }
  }).effect, "Deny");
});

test("approve when audit obligation is unavailable is Denied", () => {
  assert.equal(decide({
    action: "document.approve",
    membership: approverA,
    document: { ...draftOwned, status: "pending" },
    context: {
      ...context,
      stepUpVerified: true,
      mandatoryAuditAvailable: false
    }
  }).effect, "Deny");
});

test("export and actions without Allow are blocked", () => {
  assert.equal(decide({
    action: "document.export",
    membership: editorA
  }).effect, "Deny");
  assert.equal(decide({
    action: "admin.deleteAll",
    membership: editorA
  }).effect, "Deny");
});

test("PATCH rejects owner, tenant, status, and secret field", () => {
  for (const key of ["ownerId", "tenantId", "status", "riskNote"]) {
    assert.throws(() =>
      parseEditableDocumentPatch({
        title: "Valid",
        [key]: "attacker-value"
      })
    );
  }
});

test("PATCH accepts valid title and trims whitespace", () => {
  assert.deepEqual(
    parseEditableDocumentPatch({ title: "  New  " }),
    { title: "New" }
  );
});
~~~

These unit tests verify some **logic branches of the policy**, not that every server entry point invokes it. In real code, build fixtures and trusted PIP mocks, and also test decision binding, exception handling, and side-effect timing.

## 29. Integration Tests: Proving the Server Does Not Trust the Client

A good test suite must **send real requests to the API**, not only render the UI or check `disabled` attributes.

### Request Matrix

Suppose:

- Minh is an active viewer in `T-A`.
- Lan is an active editor in `T-A`, owner of `D-A1`.
- Ha is an active approver in `T-A`.
- Hoa is an active editor in `T-B`.
- `D-A1`: tenant `T-A`, owner Lan, draft.
- `D-A2`: tenant `T-A`, owner Minh, restricted.
- `D-B1`: tenant `T-B`, owner Hoa.

| Request | Expected | What to Verify |
| --- | --- | --- |
| Minh calls PATCH `D-A1` even though UI hides Edit | **Deny** | No DB change |
| Minh edits localStorage to admin and sends PATCH | **Deny** | Role comes from PIP, not client storage |
| Minh adds `"role":"editor"` to body | **Deny** | Do not trust client role |
| Minh sends GET `D-B1` with real ID | **Deny/404** | Do not return `T-B` tenant data |
| Minh PATCHes `ownerId` on `D-A2` | **Deny field** | Ownership unchanged |
| Lan PATCHes `title` of `D-A1` | **Permit** if role/owner/draft match | Only title/version updated |
| Lan PATCHes `status=approved` via content endpoint | **Reject** | Do not bypass approve workflow |
| Hoa uses `T-B` editor role to edit `D-A1` | **Deny** | Role scope does not cross tenants |
| Ha approves a document Ha created | **Deny** | SoD forbids self-approval |
| Ha approves pending document with permission and step-up | **May Permit** | Still verify object/case/obligations |
| Ha approves when mandatory audit fails | **No commit** | No false "Succeeded" |
| Viewer queries GraphQL nested `riskNote` | **Deny field** | No JSON leak |
| Viewer calls export instead of read | **Deny** | Separate export action |
| Bulk containing IDs from `T-A` and `T-B` | **Do not update cross-tenant items** | Test per element |
| Service worker runs job with forged scope | **Deny/do not export** | Do not trust client metadata |
| Editor cached response reused for viewer | **No leak** | Key/context and invalidation |
| PDP/PIP timeout or malformed decision | **Do not execute** | Fail closed |
| Role/owner changes between check and commit | **No unauthorized commit** | TOCTOU |

### Bypass Test via Direct HTTP Request

A safe lab test in an authorized local/test environment:

~~~http
PATCH /api/documents/D-A1/content HTTP/1.1
Cookie: session=<test-viewer-session>
Content-Type: application/json

{
  "title": "Bypass UI?",
  "isAdmin": true,
  "ownerId": "test-viewer"
}
~~~

The expectation is that the server **does not update** (lacks permission and payload contains disallowed fields), even though the test bypassed the entire UI. Do not use real user credentials or attack unauthorized systems; the purpose is testing APIs under your own control.

### Necessary Assertions

~~~text
HTTP:
  no erroneous 2xx success;
  no out-of-scope resource body/metadata returned.

Database:
  title/status/ownerId/tenantId/version unchanged on Deny.

Audit:
  accurately records actor/action/resource/decision/outcome;
  logs no secrets.

Queue/Side effects:
  no unauthorized events, emails, webhooks, or files emitted.

Cache:
  no sensitive responses written/read across different users/tenants.
~~~

**An endpoint returning 403 after an UPDATE that failed to roll back** or after sending an email/event before returning the error is still an authorization vulnerability.

## 30. Testing Failures, Concurrency, and Revocation

### Fault Injection

Intentionally simulate:

1. PIP membership returning timeout.
2. PDP unavailable or returning a structure missing `effect`.
3. Decision with Permit but wrong action/resource/tenant binding.
4. Audit sink failing to meet a mandatory obligation.
5. Database transaction deadlock or conditional UPDATE affecting 0 rows.
6. Session/role revoked immediately before request.
7. Resource ownership/tenant transferred immediately before commit.
8. Queue receiving a job missing actor scope or with forged tenant.
9. Redis cache holding a Permit from an older policy version.
10. GraphQL subscription retaining access after member suspension.

**Expected:** zero unauthorized data or side effects. Responses may be 401/403/404/409/503 depending on the case, but never synthesize a Permit.

### Testing TOCTOU with a Barrier

~~~text
1. Create D-A1, owner Lan, status draft, version 7.
2. Lan's R1 evaluates document.updateContent -> Permit.
3. Pause R1 before UPDATE.
4. R2 transfers D-A1 owner to Minh or revokes Lan's role.
5. Resume R1.
6. Check system transaction/policy:
   R1 does not commit unauthorized write if current authority is required.
7. Verify audit separates Permit-at-check and execution=Conflict.
~~~

You do not need to guess request ordering with `setTimeout`. A barrier in an integration test reproduces the race deterministically.

### Regression Tests When Adding New APIs

Whenever a developer adds a route such as `/documents/:id/duplicate`, `/transfer`, or `/export`:

- Is the action in the permission catalog?
- Does a PEP cover this route?
- Are source/target resources resolved within the right tenant?
- What field/object-level and SoD requirements apply?
- Are Deny tests in place for viewer, cross-tenant, non-owner, and PDP failure?

A new route must never be accessible by default merely because the UI has no button linking to it.

## 31. Case Study: Multi-Tenant Document Management Board

The `SECURITY_AUTHORIZATION_FUNDAMENTALS` application assumes:

~~~text
Tenant T-A:
  Minh: viewer
  Lan: editor
  Ha: approver

Tenant T-B:
  Hoa: editor

Documents:
  D-A1 — T-A, owner Lan, draft, normal
  D-A2 — T-A, owner Minh, pending, restricted
  D-B1 — T-B, owner Hoa, draft, normal
~~~

The frontend uses:

~~~ts
const canEdit =
  currentUser.role === "editor" &&
  currentDocument.ownerId === currentUser.id;
~~~

The Edit button is shown only when `canEdit` is true. However, the backend has this handler:

~~~ts
// Vulnerable:
async function insecurePatch(req: any, res: any) {
  const doc = await database.findById(req.params.id);
  const updated = await database.update(doc.id, req.body);
  res.json(updated);
}
~~~

### Questions

1. Why does hiding the Edit button not protect the `insecurePatch` endpoint?
2. What can Minh do if he knows ID `D-A1` and the PATCH endpoint?
3. Can Hoa use her `T-B` editor role to edit `D-A1` in `T-A`? Why or why not?
4. Which inputs could lead to mass assignment if the handler writes the entire body?
5. If Lan has the editor role and owns `D-A1`, can she self-approve the document simply by PATCHing `status`?
6. Which facts must the server obtain from session/DB/PIP instead of the JSON request?
7. Draw the PEP/PDP/PIP flow and write the policy for `document.updateContent`.
8. Write a SQL UPDATE constraining tenant, owner, role, draft, and version.
9. If Lan's role is revoked right before commit, how do you prevent an unauthorized update?
10. What scope must an export worker running with a DB-wide service account use?
11. Why do CORS and a JWT signature not replace object-level authorization?
12. Write at least 10 negative tests proving UI bypass never leads to side effects.

### Solution Hints

**1–3.** UI checks only govern display. Minh lacks `document.updateContent`; Hoa has no membership/permissions in `T-A`. The server must Deny whether the request comes from a browser, CLI, or script.

**4.** Fields like `tenantId`, `ownerId`, `status`, `riskNote`, `roles`, `isAdmin` in the body must never pass straight into an ORM update. A content API should only accept an allowlist such as `title`.

**5.** No. `document.approve` is a separate action with its own permission, status, and SoD; editing title does not equate to approval.

**6–8.** The server authenticates the actor, resolves the real resource, loads tenant-scoped roles, checks owner/status, picks the canonical action `document.updateContent`, and executes a conditional write as in Section 12.

**9.** Clear consistency/revocation requirements are needed; re-check permissions inside the transaction, use versions/locks, or an equivalent mechanism. Never use an unexpiring cached Permit.

**10.** The worker must use verified effective actor, tenant, resource/action/field scope and revalidate against policy; never use superuser privilege in place of user permissions.

**11.** CORS is a browser mechanism; a JWT signature proves claim provenance/values after verification, not permission on a specific object.

**12.** Test forged roles from body/localStorage, IDOR, cross-tenant, mass assignment, revoked role, different owner, approved status, approve action via PATCH, PDP failure, cache leak, GraphQL nested fields, worker/bulk, and TOCTOU.

### Practical Exercise

Refactor `insecurePatch` into **two layers**:

1. An API PEP that receives the request, authenticates the principal, obtains the verified tenant, and evaluates the policy for `document.updateContent`.
2. A service/repository using conditional UPDATE and payload allowlisting, auditing decision + execution outcome.

Create an integration test suite sending PATCH requests **bypassing the UI**, including requests with `{"isAdmin":true}`, a document ID from another tenant, and simultaneous owner change. **Acceptance criterion**: zero database updates/queue events/files when a Permit is absent.

## 32. Code Review Checklist for Server-Side Enforcement

- [ ] UI guards are treated as UX, not authorization evidence.
- [ ] Every operation with side effects or sensitive data reads has a server-side PEP.
- [ ] The server authenticates principal/session/token; never trusts client-supplied `userId` or roles.
- [ ] Canonical action is derived from route/domain command, not an arbitrary `action` field from the caller.
- [ ] Object/resource/tenant/owner/status/version are resolved from authoritative sources.
- [ ] Membership and permissions are checked **for the resource's tenant**, not via global roles.
- [ ] A function-level Permit does not automatically open every object; owner/relation/ABAC are still evaluated.
- [ ] Reading an object does not expose all fields; response DTO allowlisting/masking occurs on the server.
- [ ] PATCH/PUT/mutations use a schema allowlist rather than spreading request body into the ORM.
- [ ] Approval, transferOwnership, grantRole, delete, and export are separate actions where business rules require.
- [ ] The PEP accepts PDP results properly bound to actor/action/resource/tenant/context and still valid.
- [ ] `Deny`, `NotApplicable`, `Indeterminate`, or PDP/PIP errors do not execute.
- [ ] Obligations (audit, masking, step-up, approval) are enforced, not merely flagged.
- [ ] Database queries have tenant/object scope; no ID-only updates.
- [ ] Conditional DML/transactions re-verify mutable conditions at commit time.
- [ ] Role/ownership/policy/grant caches have appropriate freshness, revocation, and versioning.
- [ ] The gateway is not the sole PEP when services/workers can be called directly.
- [ ] REST, GraphQL, gRPC, WebSockets, list/search, bulk, export, and background jobs are all checked.
- [ ] Object storage/file downloads check parent/tenant and permissions before issuing URLs.
- [ ] CORS/CSRF/TLS/tokens/rate limits are deployed for their intended roles, not in place of authorization.
- [ ] Audits distinguish decisions from executions; no tokens/secrets logged to telemetry.
- [ ] Negative tests send direct requests bypassing the UI, checking database, queue, cache, and files.
- [ ] Tests cover different roles/tenants/owners, forbidden fields, revoked sessions, and PDP/PIP failures.
- [ ] New endpoints get policies/tests before deployment; unknown actions default-deny.
- [ ] No unauthorized responses or side effects occur without a final trustworthy Permit.

## 33. Key Takeaways

**Do not trust client-side checks** means all security permissions must be decided and enforced on the **server**, regardless of whether the UI hides buttons, locks inputs, blocks routes, or displays permissions from tokens/`localStorage`. Clients can bypass the UI, alter requests, and call APIs directly; hence authentication is only the first step, while authorization must evaluate **subject – action – resource – context**, roles/RBAC, tenant, owner/ReBAC, fields, ABAC, and obligations. **PEPs** must guard all entry points, **PDP/PIP** must rely on authoritative facts; payloads must be written only via allowlists, resources filtered by tenant/object, and write transactions protected against TOCTOU. CORS, CSRF protection, TLS, frontend guards, and JWTs each play their own role but **never replace object/function authorization**. Without a properly scoped final Permit or when evaluation fails, the server must **deny by default / fail closed**, ensuring **no unauthorized data or side effects ever occur**.
