# Permit decision — When Is a System Allowed to Grant Access?

> **Chapter:** Policy decision  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** Determining when there is sufficient basis to return **`PERMIT`** (allow), the allowed scope, and the mandatory conditions that must be upheld when enforcing the decision.

A successfully logged-in user wants to read a document belonging to their group. The system checks their identity, role, tenant, object, and policy, and may return **`PERMIT`**. However, when the user switches to the ID of a colleague's private document, the result may be **`DENY`**. The difference lies in the **per-request authorization decision**, not merely in the login state.

In authorization, a **Permit decision** is the substantiated conclusion that **a specific subject is allowed to perform a specific action on a specific resource within a given context**, according to the active policy. This lesson places `PERMIT` within the foundational subject – action – resource – context model, combining RBAC, ABAC, object-level permissions, and tenant boundaries, while showing how to enforce, audit, and test decisions.

After this lesson, you will be able to:

- Distinguish a final `PERMIT` decision from an individual rule returning an allow result.
- Write conditions for granting `PERMIT` based on roles, attributes, ownership relationships, tenant scope, and object state.
- Handle multiple applicable policies, decision obligations, and missing data scenarios.
- Ensure the API server executes only the exact authorized action, scope, and conditions.
- Test flawed permission-granting paths that lead to BOLA/IDOR, privilege escalation, data leakage, or skipped permission checks.

## 1. What Question Does a Permit Decision Answer?

A typical request:

~~~text
Subject  : user u17, active
Action   : document.update
Resource : document doc42 belonging to tenant t1, owner = u17
Context  : u17 is an editor in t1, document is not locked
Policy   : editor may update their own document in the tenant if it is not locked

Decision : PERMIT
~~~

If only `Resource` is changed to `u18`'s document, the same policy may return `DENY`. If the document stays the same but `locked=true`, it may also be denied. Therefore, **`PERMIT` is always bound to a specific request and context**, not a permanent "authorized" badge for all subsequent operations.

| Component | Question to Answer | Example | Attribute Source |
|---|---|---|---|
| **Subject** | Who is making the request? | `u17` | Identity from an authenticated session/token |
| **Action** | What do they want to do? | `document.update` | Business action determined by the server |
| **Resource** | Which record is affected? | `doc42`, `ownerId=u17`, `tenantId=t1` | Record from a trusted data source |
| **Context** | Which conditions are in effect? | Active membership, `locked=false` | Membership, state, and rules verified by the server |
| **Policy** | What is the authorization rule? | Editor updates their own document | Governed, reviewed, and versioned policy |

**Authentication** determines who is calling the API; **authorization** evaluates whether that party is permitted to perform the action. A valid token does not automatically become a `PERMIT` to read, update, or delete every object.

## 2. Permit, Deny, and Intermediate Evaluation Outcomes

At the enforcement boundary, the server usually needs a simple conclusion: **is there an explicit `PERMIT` or not?** Inside policy engines, the evaluation process may also represent the following states:

| Value | Meaning | Safe Handling |
|---|---|---|
| **`PERMIT`** (equivalent to `ALLOW` in some systems) | A policy allows the request | Proceed only if this is the **final decision** and all enforcement conditions are met |
| **`DENY`** | A deny rule applies or a mandatory condition is not met | Block |
| **`NOT_APPLICABLE`** | The rule under evaluation does not apply | Other rules may be evaluated; do not infer permission |
| **`INDETERMINATE`** | Missing attributes or an error prevents reliable evaluation | Do not grant access; handle the error according to the API contract |

`NOT_APPLICABLE` and `INDETERMINATE` are **internal outcomes depending on the policy and policy engine**, not HTTP status codes. The PEP only allows the action when it receives a final qualifying `PERMIT` decision.

**Default deny:** if no granting policy is found, mandatory data is missing, or evaluation is unreliable, **do not infer `PERMIT`**.

Example:

~~~text
Policy A: role=editor and action=document.update -> PERMIT
Policy B: resource.locked=true                  -> DENY
~~~

An editor updating a locked document may match both A and B. If the system defines the locked state as a **mandatory blocking condition**, the final decision must be `DENY`. A single rule returning `PERMIT` does not mean the entire policy set grants access.

## 3. What Conditions Does a Valid Permit Require?

To express this clearly, conditions can be grouped into four categories:

1. **Subject conditions:** authenticated; active account; permission/membership not revoked.
2. **Scope conditions:** the resource belongs to the right tenant, project, or scope the subject is allowed to access.
3. **Action and resource conditions:** appropriate role or granting relationship; object attributes satisfy requirements such as ownership, lock state, and approval status.
4. **Enforcement conditions:** execute only the granted action and return only the granted fields; fulfill mandatory obligations such as masking sensitive fields.

Policy example:

~~~text
PERMIT document.update if:
  subject.active = true
  AND membership.active = true
  AND membership.tenantId = document.tenantId
  AND document.locked = false
  AND document.archived = false
  AND (
        membership.role = admin
        OR (
             membership.role = editor
             AND document.ownerId = subject.id
           )
      )

All other cases: DENY.
~~~

This policy combines **RBAC** (role), **ABAC** (attributes and state), **object-level** permission (owner of the exact document), and **tenant scope**. The `admin` branch still goes through the tenant check: an administrator of one tenant is not automatically an administrator of all tenants.

Do not design an overly broad `PERMIT`. `document.readSummary`, `document.readContent`, `document.update`, `document.delete`, and `document.export` can be separate actions with separate policies. Read permission does not implicitly allow export, and update permission does not implicitly allow deletion.

## 4. Running Scenario: A Two-Tenant Document Platform

Suppose:

~~~text
Tenant t1 (Acme)
  u17: editor
  u18: viewer
  u19: admin

Tenant t2 (Beta)
  u20: admin

doc42: t1, owner=u17, visibility=team,    locked=false
doc43: t1, owner=u18, visibility=private, locked=false
doc44: t2, owner=u20, visibility=team,    locked=false
doc45: t1, owner=u17, visibility=team,    locked=true
~~~

Illustrative policy:

- Every request must have an active account and a valid membership in the **document's tenant**.
- For `document.read`, members can read `team` documents; `private` documents can only be read by the owner or an admin of the same tenant.
- For `document.update`, admins can update documents in the tenant; editors can only update documents they own. `locked` or `archived` documents cannot be updated.
- For `document.delete`, only admins can delete unlocked, non-archived documents in the tenant.
- For `document.export`, only admins can generate exports, and the data inside the export must still be filtered according to policy.
- Other actions not explicitly granted will be denied.

| Request | Decision | Explanation |
|---|---|---|
| `u18` reads `doc42` | **`PERMIT`** | Viewer in t1 reads team document in t1 |
| `u17` reads `doc43` | **`DENY`** | Someone else's private document |
| `u18` reads `doc43` | **`PERMIT`** | Valid owner |
| `u19` reads `doc43` | **`PERMIT`** | Admin of t1 is permitted to read private documents per policy |
| `u17` updates `doc42` | **`PERMIT`** | Editor is the owner, document is unlocked |
| `u17` updates `doc45` | **`DENY`** | Document is locked |
| `u17` deletes `doc42` | **`DENY`** | Editor does not have delete permission |
| `u19` reads `doc44` | **`DENY`** | Admin of t1 has no permission to read t2 documents |
| `u20` reads `doc44` | **`PERMIT`** | Admin in tenant t2 |
| `u17` exports all of t1 | **`DENY`** | Export is granted only to admins |
| `u19` reads `doc42` after membership revocation | **`DENY`** | Identity may still be valid, but permission has ended |

From the table above, having permission for **one action and resource** does not imply permission for another action/resource. `PERMIT` must be granted at the **proper granularity**.

## 5. Sources of Permit: RBAC, ABAC, ACL, and Relationships

| Model | Typical Permit Rule | Evaluation Notes |
|---|---|---|
| **RBAC** | `admin` can `document.delete` | The role must belong to the right tenant and be active |
| **ABAC** | Allow read if `visibility=team` and same tenant | Attributes must come from a trusted source |
| **Object ACL** | `u17` is granted `read` on `doc43` | Must verify the exact ID/tenant and ACL expiration |
| **ReBAC** | Group members shared on a document | User–group–document relationships must be trusted and properly scoped |
| **Context-based** | Appropriate MFA present for sensitive action | Verify MFA status and timestamp per policy |

An action may be permitted by **multiple rules**. However, no `PERMIT` source should arbitrarily override a hard blocking condition such as a suspended account or cross-tenant access. If the product supports cross-tenant sharing, that feature needs an **explicit, separate policy** defining the actor, resource, and scope rather than bypassing tenant checks.

## 6. Multiple Applicable Policies: Only the Final Decision Takes Effect

Suppose three rules exist:

~~~text
P1: role=admin                        -> PERMIT document.update
P2: document.locked=true              -> DENY document.update
P3: membership.active=false           -> DENY all actions
~~~

When an admin updates a locked document, `P1` and `P2` conflict. The design team must define how to combine them:

| Algorithm | How It Decides | Risks or Things to Remember |
|---|---|---|
| **Deny-overrides** | An effective deny outcome wins over allow outcomes in the same scope | Suitable for mandatory blocking conditions if defined properly |
| **Permit-overrides** | A `PERMIT` can beat another `DENY` | Use only when intentionally designed by business rules; avoid breaking protective boundaries |
| **First-applicable** | Takes the result of the first matching rule | Policy ordering becomes part of security |
| **Only-one-applicable** | Accepts only when exactly one rule applies | Must explicitly handle cases where multiple rules match |

There is no single algorithm universally right for every engine. In this lesson's example, account, membership, tenant, lock, and archived conditions are **mandatory**; every granting branch must respect them. A **rule returning `PERMIT`** and the **final `PERMIT` decision** are two distinct concepts.

When a mandatory attribute cannot be evaluated because the policy service or database fails, the enforcement point must **fail closed**: never grant access simply because the system is experiencing an outage.

## 7. Producing and Enforcing Permit: PDP, PEP, PIP, PAP

~~~mermaid
flowchart TD
    A[Client requests action] --> B[Authentication identifies subject]
    B --> C[PEP intercepts at API or service]
    C --> D[PIP provides trusted attributes]
    E[PAP manages policies and versions] --> F[PDP evaluates policies]
    D --> F
    F --> G{Final decision}
    G -- PERMIT --> H[PEP checks obligations and scope]
    G -- DENY or error --> I[PEP denies]
    H --> J[Execute action]
    I --> K[Audit per policy]
    J --> K
~~~

- **PDP (Policy Decision Point):** returns the policy evaluation outcome.
- **PEP (Policy Enforcement Point):** ensures only actions with a `PERMIT` proceed, and strictly within the granted scope.
- **PIP (Policy Information Point):** supplies membership, owner, tenant, lock state, and other trusted attributes.
- **PAP (Policy Administration Point):** manages policies, changes, reviews, and versions.

These are **logical** roles. In a small application, they may reside in the same service; ensuring security does not require four separate microservices.

If the PEP only hides a button on the frontend, a user can still call the API directly. The server must enforce decisions across every data access path: REST, GraphQL, WebSocket, exports, downloads, batch jobs, background jobs, and internal APIs.

## 8. TypeScript Example: Granting Permit Only via Explicit Branches

The function below illustrates the policy in section 4. `Subject`, `Membership`, and `Document` are **loaded from trusted server sources**. The client only provides the ID/action per the API interface and must never self-declare `role`, `ownerId`, or `locked` for the system to rely upon.

~~~ts
type Role = "viewer" | "editor" | "admin";
type Action =
  | "document.read"
  | "document.update"
  | "document.delete"
  | "document.export";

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
  locked: boolean;
  archived: boolean;
};
type AuthzRequest = {
  subject: Subject;
  action: Action;
  resource: Document;
  membership: Membership | null;
  requestedTenantId: string;
};
type Decision = {
  effect: "PERMIT" | "DENY";
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "documents.v1";

function permit(reasonCode: string): Decision {
  return { effect: "PERMIT", reasonCode, policyVersion: POLICY_VERSION };
}
function deny(reasonCode: string): Decision {
  return { effect: "DENY", reasonCode, policyVersion: POLICY_VERSION };
}

function decide(req: AuthzRequest): Decision {
  const { subject: user, action, resource: doc, membership: m } = req;

  // Mandatory protective guards precede Permit branches.
  if (user.suspended) return deny("ACCOUNT_SUSPENDED");
  if (!m?.active || m.userId !== user.id) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (m.tenantId !== req.requestedTenantId) {
    return deny("MEMBERSHIP_TENANT_MISMATCH");
  }
  if (doc.tenantId !== req.requestedTenantId) {
    return deny("RESOURCE_TENANT_MISMATCH");
  }
  if (doc.archived) return deny("RESOURCE_ARCHIVED");

  switch (action) {
    case "document.read":
      if (doc.visibility === "team") return permit("TEAM_READ");
      if (doc.ownerId === user.id) return permit("OWNER_READ");
      if (m.role === "admin") return permit("ADMIN_READ_PRIVATE");
      return deny("PRIVATE_DOCUMENT");

    case "document.update":
      if (doc.locked) return deny("LOCKED_DOCUMENT");
      if (m.role === "admin") return permit("ADMIN_UPDATE");
      if (m.role === "editor" && doc.ownerId === user.id) {
        return permit("OWNER_EDITOR_UPDATE");
      }
      return deny("UPDATE_NOT_GRANTED");

    case "document.delete":
      if (doc.locked) return deny("LOCKED_DOCUMENT");
      return m.role === "admin"
        ? permit("ADMIN_DELETE")
        : deny("DELETE_NOT_GRANTED");

    case "document.export":
      return m.role === "admin"
        ? permit("ADMIN_EXPORT")
        : deny("EXPORT_NOT_GRANTED");

    default:
      return deny("UNKNOWN_ACTION");
  }
}
~~~

Four key points:

1. **`PERMIT` is returned only from specific granting branches**; everything else returns `DENY`.
2. **Tenant and membership are checked before any `PERMIT`**, including admin and owner permissions.
3. Each action has different conditions: read, update, delete, and export are not uniform.
4. `policyVersion` and `reasonCode` support auditing and testing; messages returned to the client may need less detail to avoid information disclosure.

TypeScript types only constrain types at compile time. If runtime data may violate the schema or contain an invalid role, it must be validated before constructing `AuthzRequest`. A client sending `role=admin` must never alter the membership loaded from the database.

### Verifying One Permit and Two Denies

~~~ts
const user = { id: "u17", suspended: false };
const membership = {
  userId: "u17",
  tenantId: "t1",
  role: "editor" as const,
  active: true
};
const doc = {
  id: "doc42", tenantId: "t1", ownerId: "u17",
  visibility: "team" as const, locked: false, archived: false
};

const input = {
  subject: user,
  membership,
  requestedTenantId: "t1",
  action: "document.update" as const,
  resource: doc
};

expect(decide(input).effect).toBe("PERMIT");
expect(decide({
  ...input, resource: { ...doc, ownerId: "u18" }
}).effect).toBe("DENY");
expect(decide({
  ...input, resource: { ...doc, locked: true }
}).effect).toBe("DENY");
~~~

This function demonstrates pure policy testing. **Integration API testing** is still necessary to confirm that the PEP actually invokes the policy and does not omit conditions in data queries.

## 9. What Must the PEP Do After Receiving Permit?

Typical flow at endpoint `PATCH /tenants/:tenantId/documents/:docId`:

1. **Authentication** establishes the user from a valid session.
2. The server validates the tenant/document ID format, then loads the membership and object **within the right tenant**.
3. The **PDP** is called with trusted data and the `document.update` action.
4. The **PEP** blocks if the outcome is not `PERMIT`.
5. The PEP accepts only body fields permitted for modification, then executes within the granted scope.
6. For write operations, the data layer must re-verify conditions that may change concurrently.

Pseudocode example:

~~~ts
async function updateDocument(request: Request) {
  const user = request.authenticatedUser;
  if (!user) return http(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const docId = parseDocumentId(request.params.docId);
  if (!tenantId || !docId) return http(400);

  const membership = await membershipRepo.findForUser(user.id, tenantId);
  const document = await documentRepo.findByIdAndTenant(docId, tenantId);
  if (!membership || !document) return http(404);

  const decision = decide({
    subject: user,
    membership,
    action: "document.update",
    resource: document,
    requestedTenantId: tenantId
  });
  if (decision.effect !== "PERMIT") return http(403);

  const title = validateTitle(request.body.title);
  const updated = await documentRepo.updateTitleWithGuard({
    actorId: user.id, tenantId, docId, title
  });

  return updated ? http(204) : http(409);
}
~~~

`updateTitleWithGuard` must re-enforce the conditions on write. If the PDP returns `PERMIT` and then the user's membership is revoked or the document is locked before the update runs, the write must not proceed based on a stale decision. This is the **time-of-check to time-of-use (TOCTOU)** problem.

PostgreSQL example checking conditions directly inside the update statement (parameterized query):

~~~sql
-- $1: validated new title
-- $2: document ID from route
-- $3: tenant ID from route
-- $4: actor ID from authenticated session
UPDATE documents AS d
SET title = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.locked = FALSE
  AND d.archived = FALSE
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
        OR (m.role = 'editor' AND d.owner_id = m.user_id)
      )
  )
RETURNING d.id;
~~~

A conditional statement protects the operation within a consistent snapshot per DB semantics; if immediate revocation guarantees against concurrent transactions are required, transaction isolation, locking, or synchronization mechanisms must be designed as needed. Do not assume a single query resolves every race condition across transactions.

For **read or export** operations, the PEP must still restrict the set of records and fields allowed to be viewed; a general export `PERMIT` does not mean fetching all data across all tenants.

## 10. Permit with Obligations: Allowed Under Enforcement Conditions

Some PDPs return `PERMIT` along with mandatory **obligations**, such as masking sensitive fields, writing an audit log, or limiting output:

~~~json
{
  "effect": "PERMIT",
  "policyVersion": "documents.v2",
  "reasonCode": "AUDITOR_READ",
  "obligations": [
    { "type": "MASK_FIELDS", "fields": ["personalId", "salary"] },
    { "type": "AUDIT_ACCESS" }
  ]
}
~~~

This result **allows reading a masked version**, not returning raw data. If the PEP has not implemented `MASK_FIELDS`, it must deny or fail safely; it must never ignore the obligation and return the unmasked original.

An **obligation** is an action that must be performed to validly enforce `PERMIT`. **Advice** is a non-mandatory suggestion; do not use advice to enforce critical security restrictions.

In another system, obligations may be replaced by fine-grained permissions such as `employee.readProfile` and `employee.readSalary` with corresponding data projections. Regardless of representation, the authorization decision must be enforced completely, including output restrictions.

## 11. Permit Is Not Eternal: Caching and Revocation

A decision that is valid at time T may be wrong at T+1:

- Membership is revoked or role changes.
- Document is locked, changes owner, changes tenant, or transitions state.
- Account is suspended.
- A new policy is deployed.

Therefore:

- **Do not cache `PERMIT` solely by user/role.** If caching is needed, the cache key must reflect the subject, action, resource, tenant, and contextual factors that determine the outcome; TTL and invalidation are required.
- **Consider action sensitivity:** delete, export, permission transfer, and critical updates need re-verification sufficiently close to execution time.
- **Do not treat role claims in a token as an indefinite guarantee of current permissions**; define the authoritative data source and the acceptable revocation latency policy.
- **Do not transfer Permit across actions or resources.** A Permit to read a document does not authorize issuing an unlimited download link.
- **Delayed background jobs** must establish the actor, tenant, and time of permission re-evaluation. Permission granted at job creation does not implicitly persist indefinitely.

If the server issues a temporarily signed URL to download a file after checking permissions, the signed URL acts as a **capability with its own scope and lifetime**. Role revocation may not invalidate an already issued URL before it expires; sensitive workflows need appropriate TTL, scope, and revocation mechanisms.

## 12. Audit: Was Permit Granted and Did the Action Execute?

A useful audit record:

~~~json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-52a1",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "doc42",
  "effect": "PERMIT",
  "reasonCode": "OWNER_EDITOR_UPDATE",
  "policyVersion": "documents.v1",
  "enforcementResult": "UPDATED"
}
~~~

A **`PERMIT` decision** and **successful execution** are not identical: the PDP may return `PERMIT`, yet the DB does not update because conditions changed, or the PEP fails while enforcing an obligation. When needed, log both `effect` and `enforcementResult` so the actual outcome is never inferred solely from the decision.

Control read access to audit logs, retention periods, and detail levels; do not log tokens, cookies, passwords, or full sensitive document contents. Detailed `reasonCode` values are typically for internal channels and do not necessarily need to be returned to the client.

## 13. Testing Permit: Both Valid Grants and Invalid Grants

| Scenario | Correct Decision | What to Verify |
|---|---|---|
| Editor in t1 updates unlocked document they own | `PERMIT` | Updates only the exact record/fields |
| Editor in t1 updates a colleague's document | `DENY` | Swapping ID does not bypass permissions |
| Viewer in t1 reads a team document | `PERMIT` | Response matches scope, no extra sensitive fields |
| Viewer in t1 reads someone else's private document | `DENY` | No leakage of content or metadata |
| Admin in t1 reads a t2 document | `DENY` | Tenant boundary enforced even for admin |
| Editor in t1 updates a locked document | `DENY` | Blocking condition overrides role permit |
| Editor in t1 calls `document.delete` | `DENY` | Distinct action does not inherit update |
| Editor in t1 exports data | `DENY` | Export has its own policy |
| Client modifies `role` or `ownerId` in body | No privilege increase | Attributes read from server source |
| Membership revoked, token still valid | `DENY` | Current permissions are verified |
| PDP error or missing mandatory attribute | No `PERMIT` | Does not fail open |
| `PERMIT` requires `MASK_FIELDS` | Returns masked data only | PEP does not skip obligations |
| Permissions change right before write | No unauthorized write | Conditions guarded at data layer |
| List/search/export/download | Only authorized data returned | Every read path enforces policy |
| Cached `PERMIT` after revocation | Does not exceed designed permission lifetime | TTL/invalidation/re-evaluation |
| Policy grants Permit while lock rule returns Deny | Final `DENY` | Correct policy combining algorithm |

**Unit tests** for `decide(...)` prove the policy returns the right outcome for given inputs. **Integration/API tests** verify the PEP invokes the policy, queries the right tenant, filters the right fields, and completely blocks unauthorized data. Create at least **two subjects and two tenants**, attempting ID swapping within the same tenant and across tenants to detect **BOLA/IDOR**.

In particular, do not declare a test successful merely upon seeing `403`: verify that **no record was modified**, no file was generated, and no unauthorized data appears in responses, exports, searches, caches, or background jobs.

## 14. Scenario Exercises

Using the policy in section 4, determine `PERMIT` or `DENY` on your own:

1. `u17` editor in t1 updates unlocked `doc42`.
2. `u17` editor in t1 updates locked `doc45`.
3. `u19` admin in t1 reads `doc44` belonging to tenant t2.
4. `u18` viewer in t1 reads private `doc43` that they own.
5. `u17` has had membership revoked, but their authentication token is still valid; wants to read `doc42`.
6. Role policy grants `PERMIT` for update, lock policy returns `DENY`; the system uses `deny-overrides`.
7. PDP returns `PERMIT` to read a document with obligation `MASK_FIELDS`, but the PEP cannot mask the fields.
8. Server grants `PERMIT` for `document.read` and then allows `document.export` without further evaluation.
9. PDP fails to retrieve membership status and the system lets it pass by default.
10. Editor just received `PERMIT` to update `doc42`, then the document is locked before DB write.

**Answers:**

1. **`PERMIT`** — valid owner, role, tenant, and state.
2. **`DENY`** — lock condition blocks it.
3. **`DENY`** — admin of t1 has no permissions in t2.
4. **`PERMIT`** — valid owner is allowed to read private document.
5. **`DENY`** — a still-valid token does not restore an invalid membership.
6. **Final `DENY`** — effective deny beats permit under the chosen algorithm.
7. **Do not return content** — mandatory obligation has not been fulfilled.
8. **Policy violation** — `PERMIT` for read does not grant export permission.
9. **Wrong and dangerous** — missing data must not be converted into `PERMIT`.
10. **No unauthorized write** — guard/transaction must handle state changes occurring after the initial check.

### Self-Check

**Is a single rule returning Permit enough for the API to execute an action?** Not yet. The **final** decision after combining rules and checking mandatory obligations is required.

**Does someone with Permit to read implicitly have Permit to delete?** No. Those are two separate actions with separate policies.

**Why must tenant checks apply even to admins?** Because roles are granted within a scope; an admin of tenant A does not automatically have permissions on tenant B's data.

**Can Permit be granted when the policy engine fails to evaluate?** No. The PEP must handle errors safely.

**Does an audit entry with effect=PERMIT prove the operation succeeded?** No. Decision must be distinguished from enforcement result.

**Key takeaway:** **`PERMIT` is an explicit, bounded, context-dependent authorization outcome.** The system only executes an action when there is a valid final allow decision, for the **right subject, action, resource, and tenant**, with trusted attributes, conditions, and obligations enforced on the server.
