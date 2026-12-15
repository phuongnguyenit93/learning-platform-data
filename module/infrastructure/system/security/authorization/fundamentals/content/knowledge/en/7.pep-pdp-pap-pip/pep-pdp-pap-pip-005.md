# PEP and PDP Separation

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **PEP (Policy Enforcement Point)** and **PDP (Policy Decision Point)** by responsibilities, inputs, outputs, and authority.
2. Explain why **decision making** should be separated from **decision enforcement**, while understanding this is a separation of **responsibilities**, not necessarily deployment as two separate microservices.
3. Design request flows through PEP, PDP, **PIP**, and **PAP**, using trustworthy data for subject, action, resource, and context.
4. Write server-side authorization examples for RBAC/ABAC, object permissions, and multi-tenancy; ensure denials, failures, and concurrent changes do not lead to unauthorized access.
5. Test PDP logic and PEP enforcement capabilities independently; record audit logs sufficient to explain decisions and operation outcomes.

## 1. Two Distinct Questions Within One Request

**Authentication** answers "who is making the request?". **Authorization** answers "is that subject permitted to perform this action on this resource, in this context?". A valid login session does not implicitly grant permission to read, edit, delete, or export data.

In an authorization architecture, answering the access question is split into two responsibilities:

- **PDP** analyzes request information and **policy** to produce a decision, such as `PERMIT` or `DENY`.
- **PEP** sits on the business execution path, **intercepts operations**, requests an authorization decision, and **enforces** the result before data is read or modified.

Example: Lan calls `PATCH /tenants/A/documents/D1` to edit a document. The API's PEP authenticates Lan, loads document D1 along with tenant-scoped permissions, and asks PDP to evaluate `document:update`. PDP returns `PERMIT` if policy allows it. **PEP itself** must block the update if PDP returns `DENY`, errors out, or lacks a valid permit decision.

| Aspect | PEP | PDP |
| --- | --- | --- |
| Question | **Should the request proceed and accompanying conditions be fulfilled?** | **According to policy, is this request permitted or denied?** |
| Logic location | On the actual read/write path: API, service, resolver, data access | Inside policy function/library or policy evaluation service |
| Inputs | Real request, authenticated actor, PDP outcome, and processing state | `subject`, `action`, `resource`, `context`, and required attributes |
| Outputs | Return data, perform write or reject (`401/403/404`...), apply obligations | Decision `PERMIT/DENY`, sometimes `NOT_APPLICABLE/INDETERMINATE`, reason code, and obligations |
| Authority | **Enforces** outcome, applies controls at access points | **Makes** decisions; does not perform business operations itself |
| Key testing | Are unauthorized paths genuinely blocked? | Does policy evaluate every combination of facts accurately? |

If PDP decides properly yet the controller fails to invoke it before writing to the DB, the system still has a vulnerability. If PEP always calls PDP yet passes client-supplied `ownerId` or `role`, decisions can be wrong. **Both parts must be right and connected properly.**

## 2. What Does "Separation" Mean in Design?

**PEP–PDP separation** is the principle of decoupling **policy evaluation** from **operation enforcement**. They can live in the same process via a policy library, or PDP can be separated into a dedicated service. What matters most is the boundary of duties and the invocation contract:

```text
PEP:
  authenticate and validate input
  fetch trustworthy object data
  call PDP with subject, action, resource, context
  execute only when final decision permits
  apply obligations, record actual outcome

PDP:
  select policy matching action/resource
  evaluate role, attributes, ACL/relationships, tenant, context
  combine rules and resolve conflicts
  return explainable/testable result
```

### Benefits of Separating Responsibilities

1. **One policy, multiple callers:** REST APIs, GraphQL, background jobs, or batch exports can share identical authorization semantics, reducing the chance of endpoints writing divergent checks.
2. **Independent testing:** PDP can be tested with input/output matrices; PEP can be tested to verify every non-`PERMIT` result is blocked.
3. **Easier governance and auditing:** Policies have names, versions, and reason codes; it is clear why a request was blocked.
4. **Controlled business evolution:** Move from simple RBAC to ABAC or object permissions without duplicating complex logic across every controller.
5. **Least privilege:** PEP holds authority to act on resources but only as authorized by decisions; PDP needs no permission to mutate resources.

**Does not equate to "a single central policy service is all you need."** A shared PDP solves nothing if an endpoint bypasses PEP. Conversely, local PDPs (sharing the same library and policy version) can lower latency while keeping logic consistent. Choose deployment topology based on trusted data, latency, availability, and policy-sync needs.

### Distinguishing PAP and PIP

PEP and PDP do not operate in a vacuum:

| Component | Full Name | Responsibility |
| --- | --- | --- |
| **PEP** | Policy Enforcement Point | Intercepts requests and applies decisions |
| **PDP** | Policy Decision Point | Evaluates policies and combines rules |
| **PIP** | Policy Information Point | Supplies trustworthy attributes: tenant membership, role, ACL, owner, resource state |
| **PAP** | Policy Administration Point | Authors, reviews, publishes, and versions policies |

A system may have **PEP load attributes from PIP and send them to PDP**, or have PDP query PIP directly through a trusted interface. Either approach requires clear definitions of data sources, cache responsibility, and missing-attribute handling. PAP administers policies; it does not directly authenticate or authorize user requests.

## 3. Request Flow When PEP and PDP Are Separated

```mermaid
sequenceDiagram
    actor U as Client / Lan
    participant PEP as API / PEP
    participant PIP as Identity + DB / PIP
    participant PDP as Policy / PDP
    participant DB as Database
    U->>PEP: PATCH /tenants/A/documents/D1
    PEP->>PEP: Authenticate actor, normalize action
    PEP->>PIP: Read membership and document in exact tenant
    PIP-->>PEP: Verified role, owner, status, ACL
    PEP->>PDP: subject, document:update, D1, context
    PDP-->>PEP: PERMIT or DENY + reason, policyVersion
    alt Final decision PERMIT
        PEP->>DB: Update with permission/state guards
        DB-->>PEP: Committed or conflict
        PEP-->>U: Valid response
    else DENY / error / missing permit decision
        PEP-->>U: Reject per policy
    end
```

To implement this flow securely, specific checkpoints are needed:

**Step 1 – Authenticate the actor.** Only post-verification session/token data may identify the subject. If the session is invalid, PEP typically returns `401` before consulting PDP.

**Step 2 – Identify the business action.** `PATCH` is an HTTP verb; policy should inspect explicit actions such as `document:update`, `document:share`, or `invoice:approve`. Do not let clients send `action=read` to hit an endpoint that actually performs `update`.

**Step 3 – Load resource, membership, and context.** `tenantId` and `resourceId` from the URL merely identify the target resource. The server must check them against the DB and the actor's real permissions; `role`, `isAdmin`, or `ownerId` in the body hold no authorization authority.

**Step 4 – PDP evaluates.** Policy combines tenant-scoped roles, per-record rights, status, action, and contextual constraints. PDP does not need to know what the HTTP response will look like.

**Step 5 – PEP enforces.** Only a valid final `PERMIT` may proceed. If the policy returns field-filtering or mandatory audit requirements, PEP must execute them; if a mandatory obligation is unrecognized, block.

**Step 6 – Hold conditions through read/write time.** For sensitive updates, account for permissions or resource state changing between evaluation and commit. Use transactions, conditional updates, locks, or appropriate re-checks. A prior `PERMIT` **does not prove the write committed**.

**Step 7 – Audit.** Record decision and execution outcome separately, including policy version, actor, tenant, action, resource, and internal reason.

## 4. The PEP ↔ PDP Contract Must Be Explicit

A minimal authorization check contract often looks like:

```json
{
  "request": {
    "subject": { "id": "user:lan", "tenantRole": "editor" },
    "action": "document:update",
    "resource": {
      "type": "document",
      "id": "D1",
      "tenantId": "A",
      "ownerId": "user:lan",
      "status": "active"
    },
    "context": { "activeTenantId": "A" }
  }
}
```

This is an **illustrative shape**. In real internal APIs, ID, role, owner, status, and tenant must be **fetched and verified server-side**, never forwarded verbatim from client JSON. If PDP accepts data from another service, service-to-service authentication is needed along with clear ownership of attribute verification.

The response may look like:

```json
{
  "effect": "PERMIT",
  "reason": "EDITOR_OWNS_ACTIVE_DOCUMENT",
  "policyVersion": "documents-v3",
  "obligations": ["audit_document_change"]
}
```

Some engines also return `NOT_APPLICABLE` (no matching rule) and `INDETERMINATE` (unable to evaluate). PEP must treat anything **other than a valid final `PERMIT`** as unauthorized. `obligations` are protocol-dependent extensions; if a mandatory obligation cannot be fulfilled, the request must not proceed.

### Contract Invariants

| Invariant | Consequence If Ignored |
| --- | --- |
| PEP establishes actual action and actual resource | Clients can swap actions/IDs to gain broader permissions |
| PDP evaluates verified attributes | Spoofed role/owner/tenant can lead to false `PERMIT` |
| Decision binds to current resource ID and tenant | `PERMIT` for document A reused to access document B |
| Deny unless final decision is `PERMIT` | `NOT_APPLICABLE` or system errors turn into fail-open |
| Accompanying obligations are enforced by PEP | Access granted while returned data/logs violate policy |
| Includes policy version and request correlation | Hard to reproduce decisions and analyze permission changes |

## 5. Example Policy: RBAC + ABAC + Object Permissions + Tenant

A multi-tenant document service has these business rules:

1. The actor must be **authenticated**, active, and hold a valid membership in the selected tenant.
2. The target document actually belongs to that tenant; cross-tenant grants require **explicit sharing policies**, never silently skipped checks.
3. `document:read` is allowed if the document is open to the tenant, the actor is owner, explicitly shared, or `admin` of that tenant.
4. `document:update` is allowed only when the document is unlocked, and the actor is tenant `admin` or an `editor` **who also owns** the document.
5. Undeclared actions, insufficient roles, missing memberships, or missing trusted data never produce `PERMIT`.

| Actor / Tenant Role | Document | Action | Expected |
| --- | --- | --- | --- |
| Lan, `editor` in A, owner of D1 | D1 in A, `active` | `document:update` | `PERMIT` |
| Minh, `editor` in A, not owner of D1 | D1 in A, `active` | `document:update` | `DENY` |
| Huong, `viewer` in A | D1 in A, `visibility=tenant` | `document:read` | `PERMIT` |
| Huong, `viewer` in A | D1 `private`, not shared | `document:read` | `DENY` |
| Lan, `admin` in A | D2 in B | `document:read/update` | `DENY` |
| Lan, `admin` in A | D1 in A, `locked` | `document:update` | `DENY` |

In this example, "admin" does not automatically override all conditions: tenant must still match and locked documents cannot be modified. This is a **business policy choice of the example**, not a universal rule for every product.

## 6. TypeScript Example: PDP Only Makes Decisions

This section implements **PDP as a pure function computing outcomes from verified facts**. It knows nothing about HTTP, returns no document content, and performs no DB operations. It can therefore be tested by supplying fact bundles and comparing outcomes.

```ts
type Role = "viewer" | "editor" | "admin";
type Action = "document:read" | "document:update";
type Effect = "PERMIT" | "DENY";

type Principal = {
  id: string;
  active: boolean;
  rolesByTenant: Record<string, Role | undefined>;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "active" | "locked";
  visibility: "private" | "tenant";
  sharedWith: string[];
};

type AuthzFacts = {
  subject: Principal | null;
  action: Action;
  resource: Document;
  context: { activeTenantId: string };
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "documents-v3";
const decide = (effect: Effect, reason: string): Decision => ({
  effect, reason, policyVersion: POLICY_VERSION,
});

function evaluateDocumentPolicy(facts: AuthzFacts): Decision {
  const { subject, action, resource, context } = facts;

  if (!subject || !subject.active) {
    return decide("DENY", "NO_ACTIVE_SUBJECT");
  }
  if (!context.activeTenantId ||
      resource.tenantId !== context.activeTenantId) {
    return decide("DENY", "TENANT_MISMATCH");
  }

  const role = subject.rolesByTenant[context.activeTenantId];
  if (role !== "viewer" && role !== "editor" && role !== "admin") {
    return decide("DENY", "NO_TENANT_ROLE");
  }

  if (action === "document:read") {
    const canRead =
      role === "admin" ||
      resource.ownerId === subject.id ||
      resource.visibility === "tenant" ||
      resource.sharedWith.includes(subject.id);
    return canRead
      ? decide("PERMIT", "READ_POLICY_MATCHED")
      : decide("DENY", "READ_POLICY_NOT_MATCHED");
  }

  if (action === "document:update") {
    if (resource.status !== "active") {
      return decide("DENY", "DOCUMENT_NOT_EDITABLE");
    }
    const canEdit =
      role === "admin" ||
      (role === "editor" && resource.ownerId === subject.id);
    return canEdit
      ? decide("PERMIT", "UPDATE_POLICY_MATCHED")
      : decide("DENY", "UPDATE_POLICY_NOT_MATCHED");
  }

  // Deny by default even if runtime sends an action outside the TypeScript union.
  return decide("DENY", "UNKNOWN_ACTION");
}
```

The code assumes `AuthzFacts` has been schema-validated at a trust boundary: `subject.id`, role, `sharedWith`, status, visibility, and tenant must hold valid types/values. In production, never rely on TypeScript type checking alone to trust JSON payloads. If PIP fails to provide required attributes, PEP/PDP must return an error or deny safely (**fail closed**); never assign default `admin`, owner, or read permissions.

Note on integrating **RBAC/ABAC/ACL**: the example uses roles (RBAC), status/visibility attributes (ABAC), and owner plus `sharedWith` (object permissions). A more complex PDP might read role bindings, group memberships, or versioned policies from PAP. That does not change PEP's role: execute only when authorized.

## 7. TypeScript Example: PEP Enforces at the API

Below is **endpoint pseudocode** showing where enforcement occurs; authentication, data reads, conditional updates, and logging depend on the specific project.

```ts
async function updateDocumentHandler(request) {
  const identity = await verifySession(request);
  if (!identity) return http(401);

  // Do not trust client-supplied subjectId or action in the body.
  const action: Action = "document:update";
  const tenantId = request.params.tenantId;
  const documentId = request.params.documentId;
  const patch = parseAllowedEditableFields(request.body);
  if (!patch.ok) return http(422);

  // PIP: server-sourced data, including role in exact tenant.
  const subject = await loadVerifiedPrincipal(identity.id);
  const doc = await db.documents.findFirst({
    where: { id: documentId, tenantId },
  });
  if (!doc) return http(404);

  // PDP: one query corresponding to exact action and exact resource.
  let decision: Decision;
  try {
    decision = evaluateDocumentPolicy({
      subject,
      action,
      resource: doc,
      context: { activeTenantId: tenantId },
    });
  } catch (error) {
    recordPolicyFailure(error);
    return http(503); // Do not execute operation on policy error.
  }

  auditAuthorizationDecision({
    requestId: request.id,
    subjectId: identity.id,
    action,
    tenantId,
    resourceId: documentId,
    decision,
  });
  if (decision.effect !== "PERMIT") return http(403);

  // On write: re-guard preconditions, permissions, and state
  // via transaction / conditional update depending on DB and revocation contract.
  return updateDocumentWithRevalidatedGuards({
    subjectId: identity.id, tenantId, documentId, patch: patch.value,
  });
}
```

**This is design-oriented pseudocode**, not a standalone runnable endpoint. `updateDocumentWithRevalidatedGuards` must preserve conditions still valid at commit time; e.g., using a transaction that reloads role/owner/status along with conditional updates or version checks. Reading facts and updating later without protecting conditions introduces **TOCTOU** (time of check to time of use) risk.

Do not include security fields like `tenantId`, `ownerId`, `createdBy`, `role`, or `acl` in editable-field lists simply because they appear in the body (**mass assignment**). Separate actions/workflows with dedicated permission checks are needed to change owners or sharing.

### How PEP Handles Each Outcome

| Evaluation Result | PEP Behavior |
| --- | --- |
| Valid final `PERMIT` | Execute while obligations and preconditions remain valid |
| `DENY` | Block; return `403` or `404` per information-disclosure policy |
| `NOT_APPLICABLE` (no rule matched) | Block: no permission granted |
| `INDETERMINATE` (unable to evaluate) | Do not execute; log error and return appropriate code, never fail-open |
| PDP unresponsive/timeout | Do not execute; handle timeout, log/alert, and return appropriate service error |
| Not validly authenticated | Return `401` at authentication step; never treat as `PERMIT` |

PEP must not be written as "deny only when `effect === DENY`"; that logic accidentally allows `NOT_APPLICABLE` and errors through. The safe contract at the enforcement boundary is **allow only upon receiving a valid, authenticated, and verified final `PERMIT`**.

## 8. Deciding Where to Place PEP and PDP

Separation does not force all functions to run on different machines. Options include:

| Model | Deployment Example | Best Fit When | Watch Out For |
| --- | --- | --- | --- |
| **In the same app** | PEP calls PDP function/library in service layer | Compact system needing low latency | Avoid copying policies into controllers; ensure all access paths call it |
| **PDP as shared service** | API PEP calls Policy Service over RPC | Multiple services need shared policies | Service auth, timeouts, availability, policy versioning, protecting attribute data |
| **PDP embedded per service (sidecar/SDK)** | Each PEP calls a nearby engine; policies distributed centrally | Many enforcement points needing lower network hops | Policy version sync, cache/invalidation, and revocation handling |
| **Multi-layer PEP** | Gateway checks coarse scope, service checks object rights, DB adds RLS | Multi-tenant systems with multiple data paths | Define clear non-overlapping duties; services still check business permissions |

**Gateways usually lack object-level context.** They can verify tokens and check coarse scopes, yet rarely know which tenant document D1 belongs to, who owns it, or whether it is locked. Therefore, **PEP in the service or data layer** must check object-level rights before reading/writing.

**A shared PDP is not necessarily the source of truth for all attributes.** Roles/memberships may live in an identity store, resource status in the business DB, ACLs in a permission service. The system needs clear data sources and freshness mechanisms. **Taking roles from a JWT that is stale from a business perspective** can yield wrong `PERMIT`s even while the JWT signature remains valid.

## 9. Common Mistakes When Separating PEP/PDP and Prevention

### 9.1. Missing PEP on an Access Path

An API checks permissions in the HTTP controller, yet an export job, GraphQL resolver, or internal API calls the repository directly. The system now has a bypass route around policy. Place enforcement where **every call to sensitive operations must pass through**, such as a shared service method, while controlling queries and background tasks.

### 9.2. PDP Receives Untrusted Client Data

For example, the body contains `role:"admin"` and `tenantId:"A"`. If PEP passes the raw body to PDP, role-based rules can produce wrong decisions. Authenticate the actor and retrieve roles, memberships, and owner/ACL from server-managed sources.

### 9.3. Reusing a Decision in the Wrong Scope

A cached `PERMIT` for `user:lan, document:read, D1` must not apply to `document:update` or D2. Cache keys must reflect all decision factors: subject, tenant, action, resource, policy version, and influential mutable attributes. For sensitive permissions, disable caching or re-verify upon revocation.

### 9.4. Data Changes Between PDP Query and Execution

After PDP permits, the document may become locked or Lan's permission may be revoked. Transactions/conditional updates must uphold or re-verify critical premises. For async tasks, define clearly whether permissions apply at enqueue time or execution time, avoiding broad service-account privileges bypassing the actor's permissions (**confused deputy**).

### 9.5. PDP Unavailability or Policy Combining Failure

If PDP times out, PIP fails, or a new policy is invalid, PEP must not "temporarily allow through". Design timeouts, service error codes, monitoring, and safe fallbacks. If using a verified fallback policy version, ensure its validity and revocation requirements before use.

### 9.6. Policy Permits, Yet Obligations Are Not Enforced

A system may return `PERMIT` with obligations like "audit", "redact fields", or "require secondary approval". PEP must understand the obligation contract and block if mandatory obligations cannot be fulfilled. Do not treat `obligations` as decorative metadata.

## 10. Auditing Decisions and Execution Outcomes

Separation makes **linking PDP logs with PEP logs** especially vital. PDP knows which rule matched; PEP knows whether the operation actually completed. Those two are not equivalent.

| Log Field | Example | Meaning |
| --- | --- | --- |
| `timestamp`, `requestId` / `decisionId` | Correlation ID | Joins one decision to its request and operation |
| `actorId`, `tenantId` | `user:lan`, `A` | Identifies who requested and within which scope |
| `action`, `resourceType`, `resourceId` | `document:update`, `document`, `D1` | Identifies target object and action |
| `effect`, `reason`, `policyVersion` | `DENY`, `DOCUMENT_NOT_EDITABLE`, `documents-v3` | Explains why policy reached the result |
| `obligationsApplied` | `audit_document_change` | Proves accompanying requirements were fulfilled |
| `executionOutcome` | `blocked`, `committed`, `conflict`, `failed` | Distinguishes granted permission from transaction outcome |

Avoid logging raw access tokens, passwords, document contents, and unnecessary sensitive data. Internal reason codes may leak details about groups, owners, or other tenants; PEP should return client messages per information-disclosure policy while restricting log access and retention.

Monitor signals such as `DENY` spikes, unresponsive PDP, policy version divergence across services, or a new endpoint generating high `NOT_APPLICABLE` counts. These signals help spot rollout bugs or policy gaps before wider incidents occur.

## 11. Systematic Testing of PEP/PDP Separation

Test both **correct decisions** and **effective enforcement**. Using the policy from section 5, start with a matrix:

| Case | Subject / Resource / Action | Expected PDP Outcome | Expected PEP Behavior |
| --- | --- | --- | --- |
| 1 | Lan `editor` A, owner of active D1, `update` | `PERMIT` | Valid update if conditions hold until commit |
| 2 | Minh `editor` A, not owner of D1, `update` | `DENY` | `403`, DB unchanged |
| 3 | `viewer` A, private D1, not shared, `read` | `DENY` | D1 data not returned |
| 4 | `viewer` A, tenant-visible D1, `read` | `PERMIT` | Only permitted fields returned |
| 5 | `admin` A accesses D2 in B | `DENY` | No cross-tenant access; possibly `404` |
| 6 | `admin` A edits locked D1 | `DENY` | No write |
| 7 | Swap D1 ID to another unauthorized document in same tenant | `DENY` | No read/write of other object (**BOLA/IDOR**) |
| 8 | `document:delete` lacks policy | Final `DENY` / `NOT_APPLICABLE` | No deletion |
| 9 | PDP returns `INDETERMINATE` or times out | No valid `PERMIT` | PEP fails closed, no write |
| 10 | PEP receives `PERMIT` with unsupported mandatory obligation | `PERMIT` with obligation | Blocks or does not complete until enforceable |
| 11 | Role revoked between evaluation and commit | Stale decision might be `PERMIT` | Transaction honors revocation contract |
| 12 | Client sends `role=admin` or `ownerId=Lan` in body | Client facts ignored for grant | No escalation; invalid fields rejected |
| 13 | Background job directly updates DB skipping HTTP controller | PDP must be queried via appropriate PEP | No policy-bypass path |

**Three testing layers to distinguish:**

1. **PDP unit tests:** Pass trusted facts, verify outcomes across role, tenant, owner, state, action, and `PERMIT/DENY` combinations. Independent of HTTP, DB, or UI.
2. **PEP–PDP contract tests:** Stub PDP to return `PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`, timeouts, and obligations; verify PEP passes exact action/resource, permits only when qualified, and logs accurately.
3. **Integration/end-to-end tests:** Call APIs and inspect DB/fields; swap IDs, tenants, bodies, export/import routes, or workers; prove PEP cannot be bypassed. Add revocation and race-condition tests.

Testing only the UI (e.g., hiding an "Edit" button) is insufficient: clients can still send direct HTTP requests. Likewise, PDP unit tests returning `DENY` **do not prove** the API blocks requests if PEP is never invoked. Tests must verify both.

## 12. Application Exercise

A service stores documents across two tenants `North` and `South`, with a PDP evaluating `document:update`. An is an `editor` in `North` and owns active document `N-1`. Binh is an `admin` in `South`. The service also exposes a GraphQL endpoint and a background document-update job.

Answer the following scenarios:

1. The REST API's PEP calls PDP with the right subject, action `document:update`, and `N-1`; PDP returns `PERMIT`. What must PEP do next?
2. Binh attempts to edit `N-1` using his `South` admin role. PDP returns `DENY`; how should PEP respond?
3. The REST API has PEP, but the GraphQL resolver updates the DB directly. What needs fixing?
4. PDP does not respond within timeout; the API is handling an update request.
5. PDP returns `PERMIT`, yet before writing, `N-1` transitions to `locked`.
6. A new policy returns `PERMIT` with a mandatory audit obligation; PEP does not support that obligation.

**Reference Answers:**

| Question | Proper Behavior | Explanation |
| --- | --- | --- |
| 1 | Execute server-side guarded check/write and log audit | `PERMIT` is only a decision; PEP must enforce and DB verify preconditions |
| 2 | Block (`403/404` per policy), do not write | Admin role in South does not grant access in North |
| 3 | Place enforcement in a shared service/command or appropriate PEPs for all call paths | Do not allow GraphQL/workers to bypass policy |
| 4 | Do not perform update; return safe error and log alert | Fail closed when no final `PERMIT` decision exists |
| 5 | Block update when lock status is active at commit | Prevent TOCTOU via transaction/appropriate write conditions |
| 6 | Do not let operation complete until mandatory obligations are met | `PERMIT` does not exempt PEP from fulfilling obligations |

## 13. Key Takeaways

**PDP decides, PEP enforces.** This is a separation of **responsibilities** between evaluating policies and letting requests pass actual protection checkpoints. PDP needs trustworthy data on **subject – action – resource – context** supplied by PIP; PAP manages versioned policies. PEP must stand on **every sensitive access path**, execute only upon receiving a **final `PERMIT` decision**, apply all obligations, preserve read/write preconditions through execution time, and maintain audit logs. When both PDP logic and PEP enforcement are tested across RBAC, ABAC, object-level, and tenant boundaries, horizontal, vertical, and cross-tenant privilege bugs are prevented systematically.
