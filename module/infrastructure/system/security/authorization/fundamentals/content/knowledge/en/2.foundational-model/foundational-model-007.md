# Decision — Authorization Decisions in Access Control Models

> **Chapter:** Foundational Model  
> **Module:** SECURITY_AUTHORIZATION_FUNDAMENTALS  
> **Focus:** The system answers an access request with an **allow** or **deny** decision, based on a trusted subject, action, resource, and context.

In application security, a *decision* is not merely a `true`/`false` boolean. It is a **justified conclusion derived from an authorization policy**, applied before the system allows reading data or mutating state. A signed-in user might be allowed to read a document yet forbidden from updating it; they might also be an administrator of tenant A while holding zero permissions in tenant B.

This lesson focuses on the **authorization decision**: how a decision is produced, who is responsible for enforcing it, how to handle missing data or conflicting policies, and how to prove the system actually obeys that outcome. This material forms the foundation for practicing RBAC, ABAC, object-level permissions, tenant isolation, policy management, auditing, and access-control testing.

## 1. Where Does Decision Sit in an Access Request?

A typical request can be represented as follows:

~~~text
Authenticated user u17
  -> requests document.update on document d42 in tenant t1
  -> system retrieves authoritative attributes of u17 and d42
  -> evaluates policy
  -> Decision: ALLOW or DENY
  -> enforces outcome at API/server
~~~

Here:

- **Authentication** identifies who is sending the request: for example, a valid session belonging to user `u17`.
- **Authorization** determines whether that user **is allowed to perform a specific action**.
- **Decision** is the outcome of evaluating policy for **a specific request at a specific point in time**.
- **Enforcement** is the act of blocking or continuing execution based on the outcome. A correct decision that an endpoint ignores still creates a vulnerability.

Conceptual formula:

~~~text
Decision = evaluate(Subject, Action, Resource, Context, Policy)
~~~

For example, `ALLOW` for `document.read` on document `d42` **does not imply** `ALLOW` for `document.delete` on that same document, let alone permission to read `d99` in another tenant.

## 2. Inputs to a Decision

| Component | Question | Example | Trusted Source |
|---|---|---|---|
| **Subject** | Who is making the request? | `u17`, account active | Identity from authentication middleware, server-side account record |
| **Action** | What do they want to do? | `document.read`, `document.update`, `document.delete` | Server-defined mapping from business/API operation |
| **Resource** | Which specific resource? | `d42` with `tenantId=t1`, `ownerId=u17`, `locked=false` | Record loaded from a trusted data store |
| **Context** | What are the current conditions? | Active tenant membership, timestamp, approval status | Server-verified membership/policy/context |
| **Policy** | Which rules apply? | Editors may update only unlocked documents they own | Version-controlled configuration/policy |

A request may carry `documentId` and `tenantId` to **indicate the target object**, but those values are merely client claims. The server must verify which tenant the object actually belongs to and whether the caller actually holds permissions in that tenant. Never use client-submitted `role`, `ownerId`, `isAdmin`, or `locked` as authorization grounds.

**A decision must be sufficiently specific.** Evaluating `user.role === "editor"` answers only part of the problem: which role, **in which tenant**, on **which record**, under **which conditions**? Without these dimensions, systems easily fall prey to BOLA/IDOR — accessing someone else's object simply by swapping an ID.

## 3. Decision Outcomes: Simple at the Boundary, Rich During Evaluation

For the server enforcement point, the safest contract is: **proceed only upon receiving an explicit `ALLOW`**. Every other outcome must prevent executing the protected action.

In multi-policy systems, an internal evaluator may also distinguish:

| Evaluation Outcome | Meaning | Safe Handling at Enforcement Point |
|---|---|---|
| `ALLOW` | An allow rule matched and all required conditions are satisfied | Action may proceed; any attached obligations must still be enforced |
| `DENY` | A deny rule matched or a required condition failed | Block the request |
| `NOT_APPLICABLE` | The rule under consideration does not apply to this request | Continue combining with other rules; **never treat as allow** |
| `INDETERMINATE` | Unable to evaluate reliably due to error/missing attribute, unavailable policy source, etc. | Deny access; handle error per API contract |

`NOT_APPLICABLE` and `INDETERMINATE` are **internal states depending on the policy engine**, not HTTP status codes, and need not appear in every system's API. After policy combination, the PEP should receive one clear final decision: `ALLOW` or deny. A **deny-by-default** policy specifies that if no allow rule is found, access is not granted.

A decision may carry **metadata for enforcement and auditing**, though not all of it should be sent to the client:

~~~json
{
  "effect": "DENY",
  "reasonCode": "DOCUMENT_LOCKED",
  "matchedPolicy": "document.update.ownership",
  "policyVersion": "documents.v3",
  "evaluationId": "eval-8af2",
  "obligations": []
}
~~~

`reasonCode` and `matchedPolicy` aid operational investigation. Never return sensitive details such as “document belongs to secret tenant t2” to callers who are not authorized to know the document exists.

## 4. Components That Produce and Enforce Decisions

A common architecture separates **evaluation** from **enforcement**:

~~~mermaid
flowchart TD
    A[Client requests operation] --> B[Authentication identifies subject]
    B --> C[PEP intercepts at API or service]
    C --> D[PDP evaluates policy]
    E[PAP manages versions and rules] --> D
    F[PIP provides membership and trusted attributes] --> D
    D --> G{Final decision}
    G -- ALLOW --> H[PEP enforces obligations and operation]
    G -- DENY or error --> I[PEP denies]
    H --> J[Audit as needed]
    I --> J
~~~

- **PEP — Policy Enforcement Point**: interception point at the controller, service, gateway, or data layer. The PEP ensures an action does not run without authorization.
- **PDP — Policy Decision Point**: component evaluating policies and returning decisions; can be a library function or a dedicated service.
- **PIP — Policy Information Point**: supplies trusted attributes such as membership status, ownership, and document state.
- **PAP — Policy Administration Point**: manages, reviews, and deploys rules/policies.

These names describe **logical responsibilities**, not a mandate to deploy four separate microservices. A small application can implement its PDP as a `decide()` function in the backend, yet the PEP must still invoke it on every protected access flow.

Generating a correct decision only to **hide a button in the UI** is insufficient: users can still call the API directly. Access control must be enforced server-side, including requests from mobile apps, background jobs, GraphQL, WebSockets, or internal APIs.

## 5. Designing Rules: Baseline Permissions, Object Conditions, and Tenant Boundaries

Consider a multi-organization document management app:

- Each document belongs to **exactly one tenant**.
- A user may hold different roles across different tenants.
- `viewer` may read; `editor` may read and update **documents they own**; `admin` may read, update, and delete documents within the tenant.
- Locked documents cannot be updated or deleted by any of those roles.
- Suspended accounts, inactive memberships, and cross-tenant accesses are all denied.

This is an example of **combining models**. RBAC determines which roles may request an action; ABAC checks attributes such as `locked`, `ownerId`, and `active`; **object-level** control checks the specific document; and tenant boundaries keep every permission confined to its organization. An app supporting per-user document sharing can additionally incorporate ACLs or ReBAC relationships into its read policy.

### Example Decision Matrix

| Subject and Resource | Action | Decision | Reason |
|---|---|---|---|
| `viewer` in `t1`, `t1` document | Read | `ALLOW` | Valid membership and read permission |
| `viewer` in `t1`, `t1` document | Update | `DENY` | Role does not permit updating |
| `editor` in `t1`, owns unlocked document | Update | `ALLOW` | Matching owner and state |
| `editor` in `t1`, colleague's document | Update | `DENY` | Not the owner |
| `editor` in `t1`, own locked document | Update | `DENY` | Locked state is a blocking condition |
| `admin` in `t1`, unlocked document in `t2` | Delete | `DENY` | Admin role does not cross tenant boundaries |
| `admin` in `t1`, locked `t1` document | Delete | `DENY` | Policy forbids deleting locked documents |
| Revoked member | Read | `DENY` | Membership no longer active |

The absence of an `ALLOW` row for a scenario **never means allow can be inferred**. Without an explicit rule, the system denies by default. That is why specific business actions such as `document.share`, `document.export`, or `membership.changeRole` must each have their own rules if supported.

## 6. When Multiple Policies Apply: How to Combine Decisions?

A single request can simultaneously satisfy a general rule for reading documents and violate a tenant protection rule. You must therefore define **policy combining** explicitly rather than relying on incidental `if`-statement order.

Example policies:

~~~text
P1: If subject is suspended                      -> DENY
P2: If no valid membership exists                -> DENY
P3: If document.tenantId differs from req tenant -> DENY
P4: If document.locked and action is update      -> DENY
P5: If editor is owner and action is update      -> ALLOW
P6: If admin and action is update                -> ALLOW
Default:                                         -> DENY
~~~

If **P5 returns `ALLOW`** while **P4 returns `DENY`**, the final outcome must be **`DENY`** under the locked-document protection policy.

There are several combining strategies:

| Strategy | Meaning | Considerations When Applying |
|---|---|---|
| **Deny-overrides** | Any effective deny rule blocks access | Easy to express hard guardrails; must define each rule's scope clearly |
| **Permit-overrides** | An allow rule can override a deny rule | Dangerous with tenant/suspended/locked rules; use only with deliberate policy design |
| **First-applicable** | Takes the outcome of the first matching rule | Rule order affects outcome; must version, review, and test ordering |
| **Only-one-applicable** | Valid only when exactly one rule applies | Helps detect overlapping policies; requires consistent error handling |

There is no universal default across **all** policy engines; the design team must specify the algorithm explicitly. For this lesson's example, tenant, account, membership, and document-lock checks are **mandatory prerequisites** that cannot be bypassed by a later allow rule.

If the evaluation engine errors on a critical condition, **never assume that condition passed**. You may return a distinct service error or record an evaluation failure, but the PEP must block the operation.

## 7. Implementing a Testable `decide()` Function

The following TypeScript example demonstrates a **side-effect-free** decision function. It receives server-verified inputs and returns an explicit outcome, allowing unit tests across all permission combinations without standing up a live API.

~~~ts
type Action = "document.read" | "document.update" | "document.delete";
type Effect = "ALLOW" | "DENY";
type Role = "viewer" | "editor" | "admin";

type Subject = {
  id: string;
  status: "active" | "suspended";
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  ownerId: string;
  locked: boolean;
};

type AuthorizationInput = {
  subject: Subject;
  action: Action;
  resource: DocumentResource;
  context: {
    requestedTenantId: string;
    membership: Membership | null;
  };
};

type Decision = {
  effect: Effect;
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "documents.v1";

function allow(reasonCode: string): Decision {
  return { effect: "ALLOW", reasonCode, policyVersion: POLICY_VERSION };
}

function deny(reasonCode: string): Decision {
  return { effect: "DENY", reasonCode, policyVersion: POLICY_VERSION };
}

function decide(input: AuthorizationInput): Decision {
  const { subject, action, resource, context } = input;
  const m = context.membership;

  // Check all mandatory blocking conditions before allowing.
  if (subject.status !== "active") return deny("ACCOUNT_INACTIVE");
  if (!m?.active || m.userId !== subject.id) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (m.tenantId !== context.requestedTenantId) {
    return deny("MEMBERSHIP_TENANT_MISMATCH");
  }
  if (resource.tenantId !== context.requestedTenantId) {
    return deny("RESOURCE_TENANT_MISMATCH");
  }

  // Per sample policy: all valid members may read within their tenant.
  if (action === "document.read") return allow("TENANT_READ");

  // Lock blocks both updating and deleting.
  if (resource.locked) return deny("DOCUMENT_LOCKED");

  if (action === "document.update") {
    if (m.role === "admin") return allow("ADMIN_UPDATE");
    if (m.role === "editor" && resource.ownerId === subject.id) {
      return allow("OWNER_EDITOR_UPDATE");
    }
    return deny("UPDATE_NOT_GRANTED");
  }

  if (action === "document.delete") {
    return m.role === "admin"
      ? allow("ADMIN_DELETE")
      : deny("DELETE_NOT_GRANTED");
  }

  // Guard against receiving an action outside the declared set at runtime.
  return deny("UNKNOWN_ACTION");
}
~~~

Key characteristics:

1. **Roles are bound to tenant memberships**, not attached globally to every action of an account.
2. **There is no grant path before the tenant check.** Thus an `admin` of tenant A cannot bypass it.
3. **Only enumerated cases return `ALLOW`**; all other cases are denied.
4. **`reasonCode` is an internal detail**, suitable for audit logs while choosing safe messages for user-facing responses.
5. TypeScript types check at compile time, **not runtime data validation**. Inputs must be loaded and verified server-side; never cast an unvalidated request body into `AuthorizationInput` and trust it.

The function above applies to the sample policy. Real systems may add project conditions, per-object sharing, data classifications, or MFA requirements for sensitive operations.

## 8. Using Decisions in APIs: Checking at the Right Place and Time

Suppose an API receives a document update request. The flow must:

1. Authenticate the subject from a verified session/token.
2. Load the subject's active membership for the requested tenant.
3. Look up the document within the verified tenant scope, **without querying and returning another tenant's data**.
4. Call the PDP with server-supplied data.
5. Mutate state only after receiving `ALLOW`, with write-time protective conditions.

Pseudocode example:

~~~ts
async function updateDocument(request: Request) {
  const subject = request.authenticatedSubject;
  if (!subject) return http(401);

  const { tenantId, documentId } = request.params;

  const membership = await membershipRepo.findForUser(
    subject.id,
    tenantId
  );

  // Pin tenant at resource load time.
  const resource = await documentRepo.findByIdAndTenant(
    documentId,
    tenantId
  );

  if (!resource || !membership) {
    return http(404); // Under a non-disclosure resource policy.
  }

  const decision = decide({
    subject,
    action: "document.update",
    resource,
    context: { requestedTenantId: tenantId, membership }
  });

  auditDecision(subject.id, resource.id, decision);

  if (decision.effect !== "ALLOW") {
    return http(403);
  }

  const newTitle = validateNewTitle(request.body.title);
  const changed = await documentRepo.updateTitleIfStillAuthorized({
    documentId,
    tenantId,
    actorId: subject.id,
    newTitle
  });

  return changed ? http(204) : http(409);
}
~~~

**Note:** `updateTitleIfStillAuthorized` is a descriptive name; the repository implementation must re-check **conditions that could change right inside the transaction/write statement** (such as document unlocked, owner, active membership, tenant, role permissions). If the initial check returned `ALLOW` but the document was locked or permissions were revoked before the write, the write must not proceed merely on the stale decision. This is a **TOCTOU — time of check to time of use** scenario.

To mitigate this risk, use transactions with appropriate locking, conditional `WHERE` updates, database row-level security, or equivalent mechanisms. Whether the final response status is `403`, `404`, `409`, or a service error depends on the API contract, yet **unauthorized writes or disclosures must never occur**.

### Decision and HTTP Status Are Not the Same Concept

| Scenario | Common HTTP Handling |
|---|---|
| Not validly authenticated | `401 Unauthorized` |
| Authenticated but PDP denies | `403 Forbidden` |
| Object does not exist or existence must not be disclosed | `404 Not Found` |
| Authorized at check time but write condition changed | May be `409 Conflict`, `403`, or another contractual status |
| PDP cannot evaluate due to infrastructure failure | Appropriate service error; **never allow on error** |

Do not assume `DENY` must map to `403` on every endpoint. APIs must balance business contracts with avoiding resource existence disclosure.

## 9. Decisions Can Carry Obligations

Some advanced policies allow an `ALLOW` decision to carry **mandatory requirements to execute** (*obligations*):

~~~json
{
  "effect": "ALLOW",
  "reasonCode": "AUDITOR_READ",
  "policyVersion": "documents.v4",
  "obligations": [
    { "type": "AUDIT_ACCESS" },
    { "type": "MASK_FIELDS", "fields": ["personalId"] }
  ]
}
~~~

For instance, an auditor may view a record provided personally identifiable fields are masked. If the PEP ignores `MASK_FIELDS` and returns the raw document, the decision was enforced **beyond permitted scope** even though the effect was `ALLOW`. Hence, when a policy attaches a mandatory obligation, the PEP must fulfill it or **withhold the data**.

Distinguish **obligations** from **advice**. Advice is merely optional guidance (such as displaying a reminder); an obligation is a requirement that must be executed. Never use advice to represent a critical security constraint.

## 10. Decision Freshness: Caching, Revocation, and Asynchrony

A decision reflects only the attributes and policies used at evaluation time. Afterward, the user's permissions may be revoked, document ownership may change, or a new policy may take effect.

If decision caching is needed, consider:

- **Sufficiently keyed caches**: include at minimum subject, action, resource, tenant, and influencing conditions; never key solely on `userId` and `role`.
- **Versioning and validity lifetimes**: policy, membership, or object-state changes can invalidate old decisions; use cache invalidation or risk-aligned TTLs.
- **Sensitive requests**: deletions, permission changes, data exports, and critical state transitions typically require re-checking close to execution.
- **Authorization data in distributed systems**: if the PDP reads replicas or cached attributes, define acceptable revocation propagation lag; never rely on a “revoked” claim while the decision source still sees stale grants.
- **Background jobs**: a decision at queue-submission time does not grant indefinite authority. Delayed tasks must explicitly specify “acting on whose authority”, which tenant, and when re-evaluation is required.

Key point: **a decision is not a permanent license**. Audit logs and enforcement components should capture which policy and attributes were used within traceable bounds.

## 11. Auditing Decisions Without Leaking Information

Structured logs help investigate “why was this action allowed/denied?” without copying secrets. Useful fields include:

~~~json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-92b8",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "d42",
  "effect": "DENY",
  "reasonCode": "DOCUMENT_LOCKED",
  "policyVersion": "documents.v1"
}
~~~

Operational notes:

- Log **permission changes**, notable denials, and high-sensitivity operations; log volume and detail depend on operational requirements.
- Avoid logging access tokens, session cookies, passwords, document payloads, or sensitive attribute values.
- Apply access controls, retention limits, and visibility restrictions to logs; logs may contain user and resource identifiers.
- When responding to clients, expose only information appropriate to the caller's permissions. Detailed `reasonCode` values should remain internal if they risk information disclosure.

For frequently updated policies, logging `policyVersion` and an evaluation ID links each decision to the rule version that ran. Log formats and reason codes should remain stable to support alerting and incident investigation.

## 12. Testing Decisions: Correct When Allowed and When Attempting Bypass

Tests should be split into two layers:

**Unit tests for the PDP:** supply fixed input objects to `decide()`, asserting effect and reason. These catch missing rules or policy conflicts.

**Integration/API tests for the PEP:** send real requests to endpoints, verifying the server loads authoritative memberships/resources, invokes the PDP, and neither returns nor modifies data on `DENY`. These catch “policy written but endpoint forgot to enforce it” bugs.

| Test | Expected Decision | What to Verify |
|---|---|---|
| Viewer reads own-tenant document | `ALLOW` | Scoped data returned |
| Viewer attempts to edit document | `DENY` | No record modified |
| Editor updates own unlocked document | `ALLOW` | Only permitted fields change |
| Editor updates someone else's document | `DENY` | Swapping resource ID does not escalate access |
| Tenant A admin accesses tenant B document ID | `DENY` | No content or existence leak per API contract |
| Suspended account or revoked membership | `DENY` | Even a still-valid token grants nothing |
| Locked document | `DENY` for update/delete | Lock rule holds mandatory precedence |
| Client sends `role=admin`, `ownerId`, or another `tenantId` | `DENY` if actual rights are insufficient | Decision ignores client-asserted fields |
| PDP error or missing required data | No `ALLOW` | API does not proceed via exception or fallback |
| Document locked or membership revoked right before write | No unauthorized write performed | TOCTOU protection at the data layer |

Simple unit test example:

~~~ts
const result = decide({
  subject: { id: "u17", status: "active" },
  action: "document.update",
  resource: {
    id: "d42",
    tenantId: "t1",
    ownerId: "u17",
    locked: true
  },
  context: {
    requestedTenantId: "t1",
    membership: {
      userId: "u17",
      tenantId: "t1",
      role: "editor",
      active: true
    }
  }
});

expect(result.effect).toBe("DENY");
expect(result.reasonCode).toBe("DOCUMENT_LOCKED");
~~~

Unit-testing `decide()` alone does not prove all endpoints are protected. The highest-value security tests **swap resource IDs, swap tenants, call high-role APIs with low roles, mutate state between check and write, and simulate PDP failures**.

## 13. Exercise: Make the Decision Yourself

Using the example policy in this lesson, decide `ALLOW` or `DENY` and name the governing rule:

1. `u17` is an `editor` in tenant `t1`, owns unlocked document `d42`; requests `document.update`.
2. `u17` is still an `editor` in `t1`, owns `d42`, but the document is locked; requests `document.update`.
3. `u18` is an `admin` in `t2` and knows ID `d42` belonging to `t1`; requests `document.read`.
4. `u19` is a `viewer` in `t1`; sends `role="admin"` in the request body and calls `document.delete` on an unlocked document.
5. `u20` used to be an `admin` in `t1` but membership was revoked; the access token has not expired yet.
6. PDP returns `INDETERMINATE` because membership status cannot be fetched while the client requests updating a document.
7. PDP returned `ALLOW` for an editor to update their document; right before the DB write, the document transitions to locked.

**Answers:**

1. **`ALLOW`**: matching tenant, role, and owner; document unlocked.
2. **`DENY`**: lock condition blocks update.
3. **`DENY`**: permissions in `t2` do not apply to `t1`.
4. **`DENY`**: `role` in the request body carries no authorization weight; actual membership is `viewer`.
5. **`DENY`**: active membership is invalid even though the auth token is still valid.
6. **Do not allow access**: no trusted `ALLOW` decision; PEP handles the error and blocks the action.
7. **Do not write data**: conditions must still hold at write time to prevent TOCTOU.

### Self-Check Questions

**Can one decision be reused across all documents of the same user?** No. Permissions depend on action, resource, tenant, and context; two documents with different owners or states can yield different decisions.

**Does PDP returning `ALLOW` mean the client automatically receives the entire document?** No. The PEP may return only the data and execute only the action permitted, including obligations such as field masking, auditing, or data scoping.

**If no applicable policy is found, what is the outcome?** Deny by default. Missing policy is never implicit access.

**What if authorization is checked only in the frontend?** Users can call APIs directly. A server-side PEP must still enforce the decision.

**Key takeaway:** A decision is **the outcome of a policy evaluated against a specific request**, not a permanent privilege attached to an account. A secure system requires trusted inputs, transparent combining rules, explicit `ALLOW`, server-side enforcement, re-verification where needed, and full testability and traceability of every decision.
