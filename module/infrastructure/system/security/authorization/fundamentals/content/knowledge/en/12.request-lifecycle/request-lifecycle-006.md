# Policy Evaluation — The Decision Point in the Request Lifecycle

> **Chapter:** Request lifecycle  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** Turning an authenticated request into a **final authorization decision** by evaluating policy against the right subject, action, resource, and context; and using it to allow or block on the server.

In a document-management application, user `u17` sends `PATCH /tenants/t1/documents/doc42` to update the title. Middleware has already authenticated identity `u17`. Yet **successful login is not enough**: the server must still decide whether `u17` is allowed to *edit this document*, in *this tenant*, under *the active policy* and *current document state*.

**Policy evaluation** is the step of converting request facts into a conclusion such as `PERMIT` or `DENY`. It sits between **trusted fact collection** and **action execution**. If this step uses the wrong action type, wrong tenant, spoofed client facts, or treats errors as "no DENY means ALLOW," the entire authorization mechanism can be bypassed.

This lesson examines the **policy evaluation step within a request's lifecycle**, connecting the subject – action – resource – context model with RBAC, ABAC, object- and tenant-level permissions, and bridging decisions to enforcement, auditing, and testing.

After this lesson, learners will be able to:

- Identify where policy evaluation fits and the responsibilities of **PEP, PDP, PIP, and PAP** in the request flow.
- Prepare a normalized **authorization request**: verified identity, server-determined action, resolved resource, and trusted context.
- Write `PERMIT`/`DENY` conditions combining roles, ownership, resource state, ACLs, or tenant conditions.
- Understand how to handle `NOT_APPLICABLE`, `INDETERMINATE`, conflict rules, **policy combining**, and deny by default.
- Enforce decisions safely on the server, guard data at write time, and prevent stale decisions from being misused when state changes.
- Design tests proving both that the policy is right **and** that the enforcement point honors that decision.

## 1. Where Does Policy Evaluation Happen in a Request?

A typical API flow:

~~~mermaid
flowchart TD
    A[Client calls API] --> B[Router and subject authentication]
    B --> C[PEP identifies action and resource ID]
    C --> D[Validate ID, resolve scope and tenant]
    D --> E[PIP loads trusted attributes]
    F[PAP manages policies and versions] --> G[PDP evaluates policy]
    E --> G
    G --> H{Final decision}
    H -- PERMIT --> I[PEP checks obligations and executes]
    H -- DENY or unevaluable --> J[PEP blocks]
    I --> K[Guarded DB/service operation]
    J --> L[Response and audit]
    K --> L
~~~

Responsibilities are divided as follows:

| Component | Responsibility within a request | Must not be confused with |
|---|---|---|
| **Authentication** | Verify session/token and subject identity | Permissions on a specific document |
| **PEP — Policy Enforcement Point** | Intercept at endpoint/service; request decision, enforce `PERMIT` or deny | Merely hiding a button in the frontend |
| **PIP — Policy Information Point** | Supply roles, memberships, owner, state, tenant, and trusted relationships | Unverified self-asserted client claims |
| **PDP — Policy Decision Point** | Evaluate rules against the request and attributes | Actual modification/deletion operations |
| **PAP — Policy Administration Point** | Manage policy definitions, versions, and approvals | Ad hoc decisions dictated by request body |
| **Data layer** | Query within exact scope and guard conditions at time of use | Assuming a permission checked once stays valid forever |

PEP/PDP/PIP/PAP are **logical roles**, not necessarily four separate microservices. A small backend may use a `decide(...)` function and data repositories; a large system may call a dedicated policy service. Either way, evaluation results only matter when **enforced properly across all access paths**.

### Authentication and Authorization Belong to Two Separate Steps

A valid access token answers "who is calling?", not "may that person edit `doc42`?". Moreover, roles embedded in a token may be stale after a user's membership is revoked. Policy evaluation requires attributes suited to **the specific request and acceptable data freshness**.

## 2. Normalizing the Authorization Request Before Evaluation

The PDP's input should follow an explicit contract:

~~~json
{
  "subject": { "id": "u17", "suspended": false },
  "action": "document.updateTitle",
  "resource": {
    "type": "document",
    "id": "doc42",
    "tenantId": "t1",
    "ownerId": "u17",
    "status": "draft",
    "locked": false
  },
  "context": {
    "requestedTenantId": "t1",
    "membershipRole": "editor",
    "membershipActive": true
  }
}
~~~

Fields in this example have **different trust origins**:

| Data | Trusted source | Common misuse |
|---|---|---|
| `subject.id` | Verified session/token authentication middleware | Taking `userId` from body |
| `action` | Route/service mapped to business operation | Letting client declare desired permission |
| `requestedTenantId` | Validated route value, **only the requested tenant** | Treating route tenant as document's real tenant |
| `membershipRole` and `membershipActive` | Membership DB/service by subject and tenant | Trusting `role=admin` in client JSON |
| `resource.ownerId`, `status`, `locked` | Server-side resource record | Trusting client-supplied attributes for access |
| `resource.tenantId` | Authoritative resource record | Copying from URL without cross-checking |
| `policyVersion` | Deployed policy configuration | Letting client pick a favorable version |

**Before evaluating policy**, ensure:

1. The caller is authenticated, or an **explicit** public-access rule covers unauthenticated access.
2. The **real business action** is identified—e.g., `document.updateTitle`, not just "HTTP PATCH".
3. Resource identifiers are parsed/normalized to prevent aliases, paths, or colliding IDs across tenants from being misinterpreted.
4. Resource and membership are queried within proper scope; policy facts never rely on self-asserted info.
5. Missing attributes, conflicting data, or unavailable PIP sources are handled under a fail-safe contract.

**A resource identifier is not proof of permission.** Knowing `doc42` or guessing a UUID only designates the target object; the server still must check permissions on that object.

## 3. Running Scenario: Documents Across Two Tenants

Suppose the platform holds this data:

~~~text
Tenant t1:
  u17: editor, active
  u18: viewer, active
  u19: admin, active

Tenant t2:
  u17: viewer, active
  u20: admin, active

doc42: tenant=t1, owner=u17, visibility=team,    status=draft, locked=false
doc43: tenant=t1, owner=u18, visibility=private, status=draft, locked=false
doc44: tenant=t2, owner=u20, visibility=team,    status=draft, locked=false
doc45: tenant=t1, owner=u17, visibility=team,    status=draft, locked=true
~~~

**Illustrative policy**:

- The caller must have an active account and valid membership in the **resource's tenant**.
- For `document.read`: members may read `team` documents; `private` documents may be read only by the owner or an admin in the same tenant.
- For `document.updateTitle`: t1/t2 admins may update titles of unlocked documents in their tenant; editors may update titles only on documents they own, with `status=draft`, unlocked.
- For `document.delete`: only the tenant's admin may delete unlocked documents.
- If no explicit granting rule applies or required conditions cannot be determined: **disallow**.

| Request | Decision | Reason |
|---|---|---|
| `u17` reads `doc42` in t1 | `PERMIT` | Right tenant, team document |
| `u17` updates title of `doc42` | `PERMIT` | Editor is owner, draft, unlocked |
| `u17` updates title of `doc43` | `DENY` | Editor is not owner |
| `u18` reads `doc43` | `PERMIT` | Owner of private document |
| `u17` updates title of `doc45` | `DENY` | Document is locked |
| `u19` updates title of `doc42` | `PERMIT` | Admin of t1, document unlocked |
| `u19` reads `doc44` | `DENY` | Admin of t1 does not belong to t2 |
| `u17` reads `doc44` | `PERMIT` | Holds viewer membership in t2, team document |
| `u17` updates title of `doc44` | `DENY` | Only viewer in t2 |
| `u17` deletes `doc42` | `DENY` | Editor lacks delete permission |

**Key point:** Policy evaluation must use the exact **role@tenant** and exact **resource attributes**. Never look up "the user's highest role" across all tenants, or check role upfront while forgetting ownership on the specific object.

## 4. From Policy Rules to a Final Decision

A rule might be expressed as:

~~~text
Rule R1:
  Target: action = document.updateTitle
  Condition:
    membership.active
    AND role = editor
    AND membership.tenantId = resource.tenantId
    AND resource.ownerId = subject.id
    AND resource.status = draft
    AND resource.locked = false
  Effect: PERMIT
~~~

Another rule:

~~~text
Rule R2:
  Target: action = document.updateTitle
  Condition: resource.locked = true
  Effect: DENY
~~~

For a locked document, an admin policy might yield `PERMIT` while R2 yields `DENY`. The system needs a **policy-combining algorithm** to compute the **final decision**. **A single rule returning PERMIT does not automatically authorize the PEP to execute.**

Common evaluation states:

| Evaluation state | Meaning | How the PEP should interpret it |
|---|---|---|
| `PERMIT` / `ALLOW` | Rule or policy allows | Execute only when it is the **final** decision and conditions are met |
| `DENY` | Explicit denial rule applies | Block when final decision is DENY |
| `NOT_APPLICABLE` | Rule does not apply to request | Continue combining if other rules exist; never treat as ALLOW by default |
| `INDETERMINATE` | Unable to evaluate cleanly due to error/missing facts | Do not execute without a trustworthy final allow result |

Some engines expose only binary `ALLOW`/`DENY` at the application interface; in that case `NOT_APPLICABLE` and `INDETERMINATE` are mapped to disallow. In engines with complex combining algorithms, explicitly define how intermediate states and errors behave; never assume all engines behave identically.

## 5. Combining Multiple Rules: Permit vs. Deny Conflicts

Common combining algorithms:

| Algorithm | Principle | Watch out for |
|---|---|---|
| **Deny-overrides** | An effective denial takes precedence per engine spec | Good for hard guardrails if target/scope is accurate |
| **Permit-overrides** | An allow result can take precedence | Dangerous when tenant isolation or lock rules are mandatory |
| **First-applicable** | Adopts result of first matching rule | Policy ordering becomes security-critical |
| **Only-one-applicable** | Detects multiple matching rules | Requires explicit conflict handling |

**Wrong example:** policy A lets any admin edit documents, policy B denies editing locked documents; using permit-overrides unconditionally could let an admin edit a locked document.

**Safe design for this lesson's example:**

~~~text
Hard constraints:
  account active
  AND membership active
  AND membership.tenantId = resource.tenantId
  AND resource.locked = false (for update/delete)

Business grants:
  admin can update within tenant
  OR editor can update owned draft

Final PERMIT = hard constraints AND (at least one valid grant)
~~~

Mandatory constraints should be modeled so that **no ALLOW branch can bypass them**. When policies have conflicts, tests must verify the combining algorithm itself, not just individual rules in isolation.

### Rule Ordering Must Never Be Accidental

If an engine uses `first-applicable`, placing "admin allowed" before "locked denied" changes outcomes if reordered. Treat rule order as part of the security policy, subject to code review and regression tests. Mandatory guard conditions can be evaluated independently **before** any granting rule for easier verification.

## 6. Combining RBAC, ABAC, ACLs, and Relationships in One Evaluation

A real-world decision often draws from multiple permission sources:

| Mechanism | Required facts | Example contribution |
|---|---|---|
| **RBAC** | Subject's role in exact tenant | `editor` has capability to edit drafts |
| **ABAC** | Subject/resource/context attributes | `locked=false`, `status=draft` |
| **Object-level** | Owner, share group, or grant on one ID | Editor edits only documents they own |
| **ACL** | Grant bound to exact resource/action/tenant | User has `document.read` on `doc43` |
| **ReBAC** | User–group–project–document relationships | Group member granted access to document |
| **Tenant isolation** | Real tenant of resource and membership | Never apply tenant A role in tenant B |

A `read` ACL on a document does not grant `update`. Ownership does not override a suspended account or a locked document.

**Define combined policies explicitly.** For example, allow reading if same tenant and `visibility=team` **or** a valid `read` ACL exists; still require every branch to pass valid-subject checks and tenant boundaries. If the product needs cross-tenant sharing, that must be an explicit feature and policy, never an accidental bypass around tenant checks.

## 7. TypeScript Example: Pure Policy Evaluation, Deny by Default

This implements the sample policy from Section 3. Format and provenance checks happen **before** calling the function; client data is never passed as permission proof.

~~~ts
type Role = "viewer" | "editor" | "admin";
type Action = "document.read" | "document.updateTitle" | "document.delete";
type Effect = "PERMIT" | "DENY";

type Subject = { id: string; suspended: boolean };
type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "team" | "private";
  status: "draft" | "submitted" | "archived";
  locked: boolean;
};
type AuthzInput = {
  subject: Subject;
  action: Action;
  resource: Document;
  membership: Membership | null;
  requestedTenantId: string;
};
type Decision = {
  effect: Effect;
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "documents.v4";
const permit = (reasonCode: string): Decision => ({
  effect: "PERMIT",
  reasonCode,
  policyVersion: POLICY_VERSION
});
const deny = (reasonCode: string): Decision => ({
  effect: "DENY",
  reasonCode,
  policyVersion: POLICY_VERSION
});

function evaluateDocumentPolicy(input: AuthzInput): Decision {
  const { subject, action, resource: doc, membership: m } = input;

  // Hard constraints precede every PERMIT branch.
  if (subject.suspended) return deny("ACCOUNT_SUSPENDED");
  if (!m?.active || m.userId !== subject.id) {
    return deny("NO_MEMBERSHIP");
  }
  if (m.tenantId !== input.requestedTenantId ||
      doc.tenantId !== input.requestedTenantId) {
    return deny("TENANT_MISMATCH");
  }

  if (action === "document.read") {
    if (doc.visibility === "team") return permit("TEAM_READ");
    if (doc.ownerId === subject.id) return permit("OWNER_READ");
    if (m.role === "admin") return permit("ADMIN_READ");
    return deny("PRIVATE_DOCUMENT");
  }

  // Block all write actions on locked or archived documents.
  if (doc.locked || doc.status === "archived") {
    return deny("RESOURCE_NOT_WRITABLE");
  }

  if (action === "document.updateTitle") {
    if (m.role === "admin") return permit("ADMIN_UPDATE");
    if (m.role === "editor" &&
        doc.ownerId === subject.id &&
        doc.status === "draft") {
      return permit("OWNER_DRAFT_UPDATE");
    }
    return deny("UPDATE_NOT_GRANTED");
  }

  if (action === "document.delete") {
    return m.role === "admin"
      ? permit("ADMIN_DELETE")
      : deny("DELETE_NOT_GRANTED");
  }

  // Defensive fallback if runtime supplies an unknown action outside type/registry.
  return deny("UNKNOWN_ACTION");
}
~~~

**Analysis:**

1. No "default `PERMIT`"; unrecognized actions return `DENY`.
2. Membership and tenant must match **both actor and resource** before evaluating roles.
3. The same role yields different decisions based on `ownerId`, `visibility`, `status`, and `locked`.
4. `read`, `updateTitle`, and `delete` are independent actions—one never implies another.
5. `policyVersion` and `reasonCode` support explainability and auditing.
6. TypeScript does not validate runtime data from databases or external services; adapters/PIPs must verify schemas and enums prior to evaluation.

This sample intentionally omits database queries so the decision function can be **unit tested in isolation**. Integration tests are still required to prove the function receives trusted server data and its decision is enforced.

### Testing Two Decisions on the Same Subject

~~~ts
const user = { id: "u17", suspended: false };
const member = {
  userId: "u17",
  tenantId: "t1",
  role: "editor" as const,
  active: true
};
const doc = {
  id: "doc42", tenantId: "t1", ownerId: "u17",
  visibility: "team" as const,
  status: "draft" as const,
  locked: false
};

const request: AuthzInput = {
  subject: user,
  action: "document.updateTitle",
  resource: doc,
  membership: member,
  requestedTenantId: "t1"
};

expect(evaluateDocumentPolicy(request).effect).toBe("PERMIT");
expect(evaluateDocumentPolicy({
  ...request, resource: { ...doc, ownerId: "u18" }
}).effect).toBe("DENY");
expect(evaluateDocumentPolicy({
  ...request, resource: { ...doc, locked: true }
}).effect).toBe("DENY");
~~~

## 8. How Does the PIP Fetch Attributes for Accurate Evaluation?

Information about subject, tenant, and resource may live in multiple places:

~~~text
Authentication: subject.id = u17
Membership DB : role=editor, active=true, tenant=t1
Document DB   : doc42, tenant=t1, owner=u17, locked=false
Policy store  : documents.v4
~~~

Establish the **authoritative source** for each attribute. Self-asserted `role` in the body or `locked=false` from the client cannot grant permissions. When the PIP returns missing or conflicting data, the PDP must never guess a permissive value.

Example querying membership scoped to exact tenant:

~~~sql
-- $1: subject ID from verified session
-- $2: tenant ID from validated route
SELECT user_id, tenant_id, role, active
FROM memberships
WHERE user_id = $1 AND tenant_id = $2;
~~~

Example querying tenant-scoped resource:

~~~sql
-- $1: document ID, $2: tenant ID
SELECT id, tenant_id, owner_id, visibility, status, locked
FROM documents
WHERE id = $1 AND tenant_id = $2;
~~~

If `documentId` is unique only **within each tenant**, the full key is `(tenantId, documentId)`. Never look up `id=42` alone and hope for the right object. Queries must use parameterized bindings rather than concatenating SQL from client input.

### Attribute Freshness and Consistency

- Membership can be revoked after a token was issued.
- Document ownership and lock state can change between two requests.
- Reading roles from cache while reading the resource from a live DB can produce an inconsistent attribute snapshot.
- Another PDP node might still be running an older policy version.

Fact freshness must match sensitivity. For update/delete/export, check sufficiently close to execution time; for immediate revocation requirements, choose an appropriate consistency, cache-invalidation, or locking strategy. **Never convert a PIP failure into `ALLOW` just to keep the system "always available."**

## 9. Separating Policy Evaluation from Endpoint Enforcement

The endpoint `PATCH /tenants/:tenantId/documents/:documentId/title` typically follows these steps:

~~~ts
async function updateTitle(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  // URL values are only requests; parse and verify them.
  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return http(400);

  const membership = await memberships.findByUserAndTenant(
    actor.id, tenantId
  );
  const document = await documents.findByIdAndTenant(
    documentId, tenantId
  );
  if (!membership || !document) return http(404);

  const decision = evaluateDocumentPolicy({
    subject: actor,
    action: "document.updateTitle",
    resource: document,
    membership,
    requestedTenantId: tenantId
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Accept only the field belonging to updateTitle.
  const title = validateTitle(request.body.title);

  const updated = await documents.updateTitleIfAuthorized({
    actorId: actor.id, tenantId, documentId, title
  });

  return updated ? http(204) : http(409);
}
~~~

This is architectural pseudocode; `Request`, `http`, `parse...`, and repositories are not a specific library API. Production deployments need runtime schema validation, explicit error types, and proper transactions.

### Do Not Reuse a Policy Result for Another Action

A `PERMIT` for `document.read` does **not** allow `document.updateTitle`. A `PERMIT` for `doc42` does **not** allow editing `doc43`. A `PERMIT` for `admin@t1` does **not** allow touching `t2` documents.

If an endpoint uses middleware checking only "logged in" or "has write permission" without specifying action and resource, policy evaluation is incomplete.

## 10. TOCTOU: Evaluated Correctly, Executed After Permissions Changed

Example:

~~~text
T0: PDP evaluates u17 allowed to edit doc42 -> PERMIT.
T1: Workflow locks doc42 or u17's membership is revoked.
T2: API issues UPDATE without re-checking conditions.
T3: Record is modified even though execution-time conditions no longer hold.
~~~

This is a **time-of-check to time-of-use (TOCTOU)** flaw. Protect volatile conditions **right at write time** via conditional queries, transactions, or equivalent mechanisms.

PostgreSQL example matching Section 3's policy:

~~~sql
-- $1: valid title
-- $2: document ID
-- $3: tenant ID
-- $4: actor ID from verified session
UPDATE documents AS d
SET title = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.locked = FALSE
  AND d.status <> 'archived'
  AND EXISTS (
    SELECT 1
    FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.user_id = $4
      AND m.tenant_id = d.tenant_id
      AND m.active = TRUE
      AND u.suspended = FALSE
      AND (
        m.role = 'admin'
        OR (
          m.role = 'editor'
          AND d.owner_id = m.user_id
          AND d.status = 'draft'
        )
      )
  )
RETURNING d.id;
~~~

If no row is updated, the API must treat the operation as unsuccessful. A `PERMIT` at T0 does not prove a successful update at T2. In systems with concurrent transactions and immediate revocation needs, select suitable isolation/locking/synchronization mechanisms; a single conditional query does not by itself guarantee attributes in other tables did not change after a transaction snapshot.

**Policy and data-layer conditions must agree.** If the PDP lets admins edit unowned documents, the SQL must not require admins to be owners. If policy blocks locked documents, the SQL must not omit `locked=false`.

## 11. Evaluation Results May Include Mandatory Obligations

A policy may grant access **subject to execution conditions**. Example:

~~~json
{
  "effect": "PERMIT",
  "policyVersion": "documents.v5",
  "obligations": [
    { "type": "MASK_FIELDS", "fields": ["salary", "personalId"] },
    { "type": "AUDIT_ACCESS" }
  ]
}
~~~

This result permits returning **masked data**, not the raw record. If the PEP cannot fulfill `MASK_FIELDS`, it must fail safely. **Obligations** differ from **advice**: advice is optional guidance, not a mandatory security constraint.

Some systems replace masking obligations with field-level actions/permissions like `employee.readProfile` and `employee.readSalary`. Regardless of model, **policy evaluation and enforcement must agree** on which data may be returned.

For write actions, obligations might include durable auditing or extra approval; policies must clearly define when checks occur and how to react if the obligation mechanism is unavailable.

## 12. Handling Errors and Missing Policy: Fail Closed

Evaluation scenarios should be classified:

| Scenario | Policy state | PEP behavior |
|---|---|---|
| User unauthenticated | No valid authorization request | Reject before or at PEP |
| Role lacks requested action | No granting rule | DENY |
| Unregistered action | Unknown action | DENY or safe input error |
| No membership | Insufficient scoped permissions | DENY/conceal resource |
| PIP timeout or schema mismatch | Cannot evaluate reliably | Do not execute |
| Policy store missing required version | Configuration or availability error | Never auto-ALLOW |
| Two rules conflict | Needs combining algorithm | Apply defined algorithm |
| Granting rule matches, but resource in different tenant | Hard constraint violation | DENY |

**Fail closed** means **without a trustworthy `PERMIT` decision, do not execute the protected action**. Not every error must return `403`: you may return `503` when the policy service is unavailable, yet the operation must still be blocked.

For APIs returning `404` to hide out-of-scope document existence, apply rules consistently across endpoints. Never let an error message like "document exists but you lack permission" leak cross-tenant information.

If the system supports public content, public access must be an **explicit policy**, never a fallback when middleware, PDP, or PIP fails.

## 13. Policy Evaluation in Batch, List, Search, and Background Jobs

One request may touch **multiple resources**:

~~~text
POST /documents/export
resourceIds = [doc42, doc43, doc44]
~~~

You cannot evaluate `doc42` and conclude all three may be exported. Two contract-driven approaches:

1. **All-or-nothing:** all resources must satisfy conditions; if one is unauthorized, reject the entire request.
2. **Filtered result:** return only resources the caller is allowed to export; never leak data or metadata of excluded items.

For **list and search**, permission predicates must be applied in/before pagination, counts, and facets; never fetch everything and leak metadata of unreadable records.

For **GraphQL**, a single HTTP `POST` may invoke many resolvers/fields. Enforce policies for the exact **action and data** of each sensitive field or object, not just a coarse check on `/graphql`.

For **asynchronous jobs**, an `ALLOW` to create a job is not an eternal permission to run it later. Clearly define actor, scope, action, re-evaluation timing, revocation behavior, and permission to download job outputs.

### Decision Caches Must Preserve Exact Scope

A cache key like:

~~~text
userId + ":document.read"
~~~

fails to distinguish documents, tenants, or resource states. An `ALLOW` on `doc42` could be mistakenly reused for `doc43`.

If caching decisions, keys and invalidation must reflect **subject, action, resource, tenant, policy version, and decision-affecting attributes**. For sensitive operations, prefer re-evaluating close to execution time. PIP attribute caches likewise need freshness and revocation strategies; stale roles must not persist indefinitely.

## 14. Audit: Which Policy Allowed or Denied the Request?

For forensics and testing, distinguish the **decision** from the **enforcement result**:

~~~json
{
  "eventType": "authorization.decision",
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-98b4",
  "evaluationId": "eval-0042",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.updateTitle",
  "resourceType": "document",
  "resourceId": "doc45",
  "effect": "DENY",
  "reasonCode": "RESOURCE_NOT_WRITABLE",
  "policyVersion": "documents.v4"
}
~~~

And when the PDP returned `PERMIT` yet the DB did not update because state changed:

~~~json
{
  "eventType": "authorization.enforcement",
  "requestId": "req-98b5",
  "evaluationId": "eval-0043",
  "decisionEffect": "PERMIT",
  "enforcementResult": "CONFLICT",
  "affectedRows": 0
}
~~~

A `PERMIT` **does not prove an action completed**; a `DENY` **does not itself prove the PEP blocked properly** if the endpoint ignored the decision. Where needed, record policy version, attribute sources, or revisions to explain why identical requests yielded different results after a rollout or permission revocation.

Audit logs must be protected: never record tokens, cookies, document contents, or secrets; enforce read access controls and retention policies. Request IDs and evaluation IDs help correlate traces across PIP/PDP/PEP, but never allow unverified client strings to be injected directly into logs.

## 15. Testing Policy Evaluation from Unit to Integration

A policy that "looks right" is not enough. Test **both positive and negative cases**:

| Test case | Expected decision | System behavior to verify |
|---|---|---|
| Editor t1 updates owned draft unlocked `doc42` | `PERMIT` | DB updates only title, in right tenant |
| Editor t1 updates colleague's `doc43` | `DENY` | Document unchanged |
| Editor t1 updates locked `doc45` | `DENY` | Blocking rule enforced |
| Admin t1 reads `doc44` in t2 | `DENY` | No t2 data in response |
| Viewer t2 updates `doc44` | `DENY` | Read permission never implies update |
| Viewer t2 reads team-visible `doc44` | `PERMIT` | Only allowed data returned |
| Unregistered action | No `PERMIT` | Route/service does not default-allow |
| Client self-asserts role/owner/locked | Does not increase privilege | Trusted server data used |
| PIP missing membership or timeout | No `PERMIT` | PEP fails safely |
| New policy version forbids old operation | Per new policy | Outcome and audit record exact version |
| One PERMIT rule and one DENY rule for locked doc | `DENY` per sample algorithm | Combining resolves conflict properly |
| `PERMIT`, then doc locked right before DB update | No unauthorized write | TOCTOU guard holds |
| Batch includes out-of-tenant ID | No data leaked | Each object checked |
| List/search returns counts and snippets | Only authorized data | Query filters before pagination and aggregation |
| Cache holds stale membership | Per revocation policy | Permission not retained past contract |
| `PERMIT` with masking obligation | Only masked data returned | Raw fields never leaked if masking fails |

**PDP unit tests:** use fixed datasets to confirm `evaluateDocumentPolicy(...)` evaluates roles, owners, tenants, locks, and actions accurately.

**PEP/API integration tests:** authenticate as different accounts, swap resource IDs in URLs, send spoofed `ownerId` bodies, swap tenant IDs, and verify both status/body and DB row mutations. Tests must prove **unauthorized actions do not happen**, not just check HTTP status codes.

**Policy conflict tests:** simultaneously satisfy a role-based allow condition and a lock-based deny condition, verifying the combining order/algorithm yields the expected outcome.

### Minimal TypeScript/Jest Tests

~~~ts
const user = { id: "u17", suspended: false };
const member = {
  userId: "u17", tenantId: "t1",
  role: "editor" as const, active: true
};
const resource = {
  id: "doc42", tenantId: "t1", ownerId: "u17",
  visibility: "team" as const,
  status: "draft" as const, locked: false
};
const base: AuthzInput = {
  subject: user, membership: member,
  action: "document.updateTitle",
  resource, requestedTenantId: "t1"
};

expect(evaluateDocumentPolicy(base).effect).toBe("PERMIT");

expect(evaluateDocumentPolicy({
  ...base, resource: { ...resource, ownerId: "u18" }
}).effect).toBe("DENY");

expect(evaluateDocumentPolicy({
  ...base, resource: { ...resource, tenantId: "t2" }
}).effect).toBe("DENY");

expect(evaluateDocumentPolicy({
  ...base, action: "document.delete"
}).effect).toBe("DENY");
~~~

These tests exercise only the **decision function**. Separate tests must prove the repository queries by tenant, the PEP never ignores results, and data stays unchanged when denied.

## 16. Exercise: Walk Through Policy Evaluation Yourself

Given a system under Section 3's policy:

~~~text
u17: editor in t1, viewer in t2
u19: admin in t1

doc42: t1, owner=u17, team, draft, unlocked
doc43: t1, owner=u18, private, draft, unlocked
doc44: t2, owner=u20, team, draft, unlocked
doc45: t1, owner=u17, team, draft, locked
~~~

Determine:

1. `u17` sends `PATCH` to update `doc42`'s title. Which attributes does the PDP need to decide?
2. `u17` sends `PATCH` to update `doc43`'s title, with `ownerId=u17` in the body. What is the result?
3. `u19` is admin of t1 and tries to delete `doc44` in t2. What is the result?
4. `u17` is viewer in t2; may `u17` read `doc44`?
5. `u17` receives `PERMIT` to edit `doc42`; before writing, the document is locked. How must this be handled?
6. A role policy allows editors to update, while another blocks locked documents; combining uses deny-overrides. What is the outcome for `doc45`?
7. PIP times out fetching membership; can execution proceed because the user's token is valid?
8. A list API returns the total document count across the whole tenant, then filters detail records by permission. What is the flaw?
9. The PDP returns `PERMIT` to read a document with an obligation to mask personal fields; the PEP hasn't implemented masking yet. May the original be returned?
10. Exporting three documents, one belonging to someone else's tenant. Can an `ALLOW` on the first document justify exporting all three?

**Suggested answers:**

1. Identity and account status; membership `editor@t1`; action `document.updateTitle`; `doc42`'s tenant; owner, status, and lock state of the document; policy version/relevant context.
2. **`DENY`**. The real server-side owner is `u18`; self-asserted body fields cannot grant access.
3. **`DENY`**. Admin of t1 holds no implicit privileges in t2.
4. **`PERMIT`** under the sample policy: an active viewer in t2 may read team documents.
5. The data layer must prevent the update via write guards or appropriate synchronization; a stale decision cannot authorize writing against current state.
6. **`DENY`** because locked is a mandatory blocking condition.
7. **No.** Without trusted facts, access cannot be granted; handle the failure safely.
8. Counts can leak information too; compute totals over the authorized dataset or follow an explicit statistical disclosure policy.
9. **No.** Unfulfilled mandatory obligations prohibit returning sensitive fields.
10. **No.** Evaluate each object or apply an equivalent authorized query predicate; explicitly define all-or-nothing vs. filtered results.

## 17. Policy Evaluation Checklist Per Request

- [ ] Subject is authenticated or covered by an explicit public rule, never accepting self-asserted identity.
- [ ] Business action is derived from route/service, not broadly inferred from HTTP method.
- [ ] Resource ID is parsed/normalized and resolved with exact type, tenant, and parent/child relationships.
- [ ] PIP supplies roles, owner, state, ACLs/relationships from trusted sources with suitable freshness.
- [ ] Hard constraints like account, tenant, lock, and state are enforced before all grant branches.
- [ ] PDP combines rules consistently and handles `NOT_APPLICABLE` and `INDETERMINATE` safely.
- [ ] Non-applicable policy, unknown action, or data-source errors **never** turn into ALLOW.
- [ ] PEP executes only upon a final `PERMIT` for the exact subject, action, resource, and context.
- [ ] Mandatory obligations are fulfilled before releasing data or side effects.
- [ ] Write operations enforce DB/transaction-level guards to mitigate TOCTOU.
- [ ] List/search/export/batch/GraphQL/background jobs evaluate permissions over exact scopes.
- [ ] Attribute/decision caches preserve tenant/action/resource/policy scope and revocation rules.
- [ ] Audits distinguish decision from enforcement outcome, logging neither tokens nor sensitive data.
- [ ] Tests cover varying roles, different owners, multiple tenants, policy failures, rule conflicts, and bypass paths.

**Key takeaway:** **Policy evaluation is the step in the request lifecycle that decides "who may do what on which object, under what conditions."** It is secure only with trusted inputs, explicit policy combining, default-deny when evidence is lacking, and server-side PEP enforcement—even if data changes after evaluation time.
