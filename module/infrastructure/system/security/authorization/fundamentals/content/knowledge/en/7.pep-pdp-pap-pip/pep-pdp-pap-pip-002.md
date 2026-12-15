# Policy Decision Point (PDP): Where Authorization Policies Are Evaluated

An authenticated user with the `editor` role sends a request to modify document `DOC-42`. The system still needs to answer: is that role valid within the **tenant** containing the document, does the user have edit rights on that document, is the document locked, and what does the current policy stipulate? The component responsible for **evaluating these conditions to produce a decision** is called the **Policy Decision Point (PDP)**.

**PDP decides whether a request is permitted or denied according to policy; blocking or executing the request is the responsibility of the Policy Enforcement Point (PEP).** This separation helps applications apply consistent policies across many APIs, simplifies testing, and explains why an operation was allowed or denied.

The **Policy Decision Point** lesson belongs to the **PEP PDP PAP PIP** chapter in the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Its content builds on the **subject – action – resource – context** model, distinguishing authentication from authorization, combining RBAC/ABAC, checking per-object and tenant permissions, policy governance, auditing, and testing access vulnerabilities.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the responsibilities of PDP and distinguish it from **PEP, PAP, and PIP**.
2. Describe a complete **authorization request** and the trustworthy attribute sources PDP needs.
3. Distinguish **PERMIT, DENY, NOT_APPLICABLE, and INDETERMINATE** outcomes along with safe handling at PEP.
4. Model decisions using RBAC, ABAC, object-level permissions, tenant boundaries, and environmental conditions.
5. Propose implementation, versioning, caching, auditing, and testing approaches for PDP decisions in server applications.

## 2. Where Does PDP Sit in an Authorization Architecture?

In an architecture separating policy decisions from enforcement, four components serve distinct roles:

| Component | Core Role | Example in a Document Application |
| --- | --- | --- |
| **PEP – Policy Enforcement Point** | Intercepts requests, requests decisions, and **enforces** results | Middleware/handler checking before returning a document or updating the database |
| **PDP – Policy Decision Point** | **Evaluates policies** on request data and returns a decision | `decide({subject, action, resource, context})` |
| **PAP – Policy Administration Point** | Authors, reviews, publishes, and manages the **policy** lifecycle | Rule set management, policy versions, review workflow |
| **PIP – Policy Information Point** | Supplies attributes/information needed for evaluation | Source of memberships, tenant roles, owner, document state, MFA timestamp |

```mermaid
flowchart TD
    C[Client sends request] --> A[PEP at API server]
    A --> B[Verify identity and normalize action]
    B --> D[PDP evaluates policy]
    E[PAP manages and publishes policies] --> D
    F[PIP supplies trusted attributes] --> D
    D --> G{Evaluation result}
    G -->|PERMIT| H[PEP fulfills obligations and operation]
    G -->|DENY / error / not applicable| I[PEP denies per safe policy]
    H --> J[Audit outcome]
    I --> J
```

This diagram is conceptual. PIP may be called directly by PDP, or PEP may gather attributes first and pass them to PDP. PDP can also run in-process with the API or as a separate service. **The boundary of responsibility is what matters:** a `PERMIT` evaluation is only useful when PEP actually enforces the accompanying limits.

### 2.1. How Does PDP Differ from Authentication?

- **Authentication** verifies which user or workload is calling the API. The result is typically a trustworthy principal/subject.
- **PDP** uses the verified subject, requested action, resource, and context to decide whether that action may be performed **on that specific object**.
- **PEP** blocks the operation until a valid permit decision exists; if unauthenticated, the API layer usually returns `401`, whereas authenticated but unauthorized requests typically return `403` or `404` depending on information-disclosure policy.

For example, a valid token only states that An is authenticated. The token **does not by itself prove** An may update `DOC-42`, especially when roles, tenant memberships, or document permissions may have changed.

## 3. Inputs and Outputs of a PDP

### 3.1. What Comprises an Authorization Request?

An evaluation interface can be envisioned as:

```text
decision = PDP.evaluate(subject, action, resource, environment, policy)
```

| Data Group | Contents | Appropriate Trustworthy Source |
| --- | --- | --- |
| **Subject** | User/service ID, account status, tenant-scoped role/membership | Authentication middleware, verified account and membership stores |
| **Action** | `document:read`, `document:update`, `document:export` | Fixed mapping from endpoint/job to business action |
| **Resource** | ID, tenant, owner, visibility, classification, lock status | Server-side database/repository |
| **Environment** | Current timestamp, session assurance level, MFA timestamp, access channel | Server clock, verified IdP/session, trusted gateway |
| **Policy** | Rules, combining algorithm, published version | Policy configuration managed by PAP and reliably loaded by PDP |

**Do not trust `role=admin`, `tenantId=T1`, `ownerId=an`, or `mfaFresh=true` sent directly by the client.** Clients specify the target of access, while data used to *grant* access must be verified against authoritative sources. For instance, `tenantId` in a URL is the requested tenant; it does not prove the subject is a member of that tenant.

### 3.2. Outputs Must Be Clear Enough for PEP Handling

A simple model returns `ALLOW` or `DENY`. For PDPs supporting rule sets or multiple data sources, the evaluation model can express richer results:

| Outcome | Meaning at Evaluation Layer | How PEP Should Handle Protected Resources |
| --- | --- | --- |
| **PERMIT** | Policy applies and allows; conditions satisfied | Execute only while the result remains valid and all mandatory **obligations** are fulfilled |
| **DENY** | Policy applies and denies | Do not execute |
| **NOT_APPLICABLE** | No policy/rule matches the request | Do not allow by default; typically deny per overall policy |
| **INDETERMINATE** | Cannot evaluate conclusively due to missing attributes, policy/PIP/PDP error, or undefined state | Do not execute; return a service error or appropriate denial response |

The names `Permit`, `Deny`, `NotApplicable`, and `Indeterminate` are common in policy evaluation models such as XACML; **not every PDP needs to implement these exact four values**. The critical point is **never turning "no matching rule" or "unable to evaluate" into a permit**.

Beyond the decision effect, a PDP may return:

- **Internal reason code:** `TENANT_MISMATCH`, `NOT_OWNER`, `MFA_REQUIRED`, `POLICY_DATA_UNAVAILABLE`.
- **Policy ID/version:** for investigation and reproducing decisions.
- **Obligation:** an action PEP **must** complete when enforcing a decision, such as mandatory audit logging before allowing an export.
- **Advice:** optional non-mandatory recommendations, such as suggesting UI messaging or asking the user to re-authenticate.

Avoid returning full internal reasons or sensitive attributes to clients if doing so could assist in probing resources or policies.

## 4. How Does a PDP Evaluate Policies?

A typical evaluation pipeline:

1. **Receive normalized request:** authenticated subject, allowlisted action, identified resource, and clearly sourced context.
2. **Select applicable policies:** by resource type, action, tenant, environment, or business configuration.
3. **Fetch or verify required attributes:** optionally call PIP; handle missing, stale, or erroneous data.
4. **Evaluate rules:** role/permission, owner, status, tenant, time/MFA conditions, and other constraints.
5. **Combine results:** if multiple policies apply, use the defined combining algorithm.
6. **Return result and metadata:** effect, reason, obligations, and policy version to PEP.

### 4.1. Multi-Source Rules and Combining Algorithms

Suppose `document:export` is governed by three policies:

```text
P1 – Role/permission: does subject have document:export in tenant?
P2 – Object/tenant: matching tenant, allowed to read document?
P3 – Data protection: is export prohibited for restricted documents?
```

A common design requires all mandatory conditions to pass; if any effective **DENY** exists, the operation is blocked. However, different PDPs may support **deny-overrides**, **permit-overrides**, **first-applicable**, or expression-based combining. Choosing an algorithm is an **important security decision**, not something inferred from role names alone.

| Rule Outcomes | Under "All Conditions Must Pass" | Explanation |
| --- | --- | --- |
| Role permits; owner and tenant match; document not restricted | **PERMIT** | All mandatory conditions satisfied |
| Role permits; owner matches; different tenant | **DENY** | Cannot cross tenant boundary |
| Role permits; tenant matches; document restricted | **DENY** | Data protection policy blocks export |
| No rule for new action `document:publish` | **DENY** at PEP | No valid grant exists for the new action |
| PIP fails to return data classification state | **INDETERMINATE** at evaluation; PEP blocks | Cannot infer "standard" classification when data is missing |

**Caution when using `permit-overrides`:** if a rule "role is editor → PERMIT" suffices to override a rule "wrong tenant → DENY", cross-tenant access may occur. Mandatory security boundaries such as tenant isolation, ownership, and account status should be guaranteed by explicit combining policies and tested as non-bypassable conditions.

### 4.2. Deny by Default and Fail Closed

**Deny by default** means actions lacking a valid permitting rule are denied. **Fail closed** means when required data or the PDP is unavailable, PEP **must not** execute protected operations merely because permission checks failed.

Incorrect example:

```ts
// UNSAFE: PDP call failure gets turned into permit.
try {
  return await remotePdp.evaluate(query);
} catch {
  return { effect: "PERMIT" };
}
```

The system may return `503 Service Unavailable` on PDP errors, or an equivalent denial state per API design. Different HTTP codes do not alter the principle: **do not execute an action without a valid PERMIT**.

## 5. Business Example: Decisions for Read, Update, and Export

Suppose a multi-tenant system has these roles:

| Tenant Role | Base Permissions |
| --- | --- |
| `viewer` | `document:read` |
| `editor` | `document:read`, `document:update` |
| `publisher` | `document:read`, `document:export` |
| `tenant_admin` | `document:read`, `document:update`, `document:export` |

Additional policy rules:

- The subject must have an active account and **an active membership in the document's tenant**.
- Reading `private` documents is limited to **the owner or tenant admin**; `tenant` documents can be read by members holding the corresponding permission.
- Updating requires `document:update`, being **the owner or tenant admin**, and the document being unlocked.
- Exporting requires `document:export`, object read permission, the document not having `restricted` classification, and a session that completed **MFA within the last 10 minutes**.
- All operations are denied if the document is `archived` in this illustrative policy.

| Scenario | Base Permission | Object/Context | PDP Outcome |
| --- | --- | --- | --- |
| An is `editor` in `T1`, updates own unlocked document in `T1` | Yes | Passes | **PERMIT** |
| An is `editor` in `T1`, updates Binh's private document in `T1` | Yes | Not owner | **DENY** |
| An is `editor` in `T1`, reads internal document of tenant `T2` | Role in `T1` does not apply | Tenant mismatch | **DENY** |
| An is `publisher` in `T1`, exports readable document classified `restricted` | Yes | Classification prohibits export | **DENY** |
| An is `publisher` in `T1`, exports `standard` document, MFA 3 minutes ago | Yes | Passes | **PERMIT** with audit obligation |
| An is `publisher` in `T1`, exports `standard` document, MFA timestamp unknown | Yes | Missing required attribute | **INDETERMINATE** / PEP blocks |

Here, RBAC supplies **base permissions**; ABAC, object-level authorization, and tenant boundaries further constrain the decision. **PDP evaluates the entire combination**, instead of returning `PERMIT` merely because the role name matches.

## 6. Designing a PDP in TypeScript

The following code illustrates a **pure-function PDP**: inputs have already been constructed by PEP/PIP from trustworthy data, and outputs consist strictly of decisions and metadata, with no database writes or HTTP responses. This example is for learning; production deployments also need policy governance/revocation capabilities and corresponding execution-path protection.

```ts
type Action = "document:read" | "document:update" | "document:export";
type Role = "viewer" | "editor" | "publisher" | "tenant_admin";

type Membership = Readonly<{
  tenantId: string;
  role: Role;
  active: boolean;
}>;

type Subject = Readonly<{
  id: string;
  active: boolean;
  membership: Membership | null; // For the tenant under evaluation
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  classification: "standard" | "restricted";
  locked: boolean;
  archived: boolean;
}>;

type Environment = Readonly<{
  nowEpochMs: number; // Trusted server clock
  mfaAtEpochMs: number | null; // Verified by session/IdP
}>;

type AuthorizationQuery = Readonly<{
  subject: Subject | null;
  action: Action;
  resource: Document | null;
  environment: Environment;
  policyVersion: string;
}>;

type Decision = Readonly<{
  effect: "PERMIT" | "DENY" | "INDETERMINATE";
  reason: string;
  policyVersion: string;
  obligations?: readonly "AUDIT_EXPORT"[];
}>;

const roleActions: Record<Role, readonly Action[]> = {
  viewer: ["document:read"],
  editor: ["document:read", "document:update"],
  publisher: ["document:read", "document:export"],
  tenant_admin: ["document:read", "document:update", "document:export"],
};

function decide(query: AuthorizationQuery): Decision {
  const result = (
    effect: Decision["effect"],
    reason: string,
    obligations?: Decision["obligations"],
  ): Decision => ({ effect, reason, policyVersion: query.policyVersion, obligations });

  const subject = query.subject;
  const document = query.resource;
  const env = query.environment;

  if (!subject || !subject.active) return result("DENY", "INVALID_SUBJECT");
  if (!document) return result("INDETERMINATE", "RESOURCE_UNAVAILABLE");

  const membership = subject.membership;
  if (!membership || !membership.active) return result("DENY", "NO_MEMBERSHIP");
  if (membership.tenantId !== document.tenantId) {
    return result("DENY", "TENANT_MISMATCH");
  }

  const actions = roleActions[membership.role];
  if (!actions) return result("INDETERMINATE", "UNKNOWN_ROLE");
  if (!actions.includes(query.action)) return result("DENY", "ACTION_NOT_GRANTED");
  if (document.archived) return result("DENY", "DOCUMENT_ARCHIVED");

  const isOwnerOrAdmin = document.ownerId === subject.id ||
    membership.role === "tenant_admin";
  const canRead = document.visibility === "tenant" || isOwnerOrAdmin;
  if (!canRead) return result("DENY", "OBJECT_ACCESS_DENIED");

  if (query.action === "document:read") {
    return result("PERMIT", "READ_ALLOWED");
  }

  if (query.action === "document:update") {
    if (!isOwnerOrAdmin) return result("DENY", "NOT_OWNER_OR_ADMIN");
    if (document.locked) return result("DENY", "DOCUMENT_LOCKED");
    return result("PERMIT", "UPDATE_ALLOWED");
  }

  if (query.action === "document:export") {
    if (document.classification === "restricted") {
      return result("DENY", "RESTRICTED_EXPORT");
    }

    const now = env.nowEpochMs;
    const mfaAt = env.mfaAtEpochMs;
    if (!Number.isFinite(now)) return result("INDETERMINATE", "CLOCK_UNAVAILABLE");
    if (mfaAt === null || !Number.isFinite(mfaAt)) {
      return result("INDETERMINATE", "MFA_EVIDENCE_UNAVAILABLE");
    }

    const elapsedMs = now - mfaAt;
    if (elapsedMs < 0 || elapsedMs > 10 * 60_000) {
      return result("DENY", "MFA_NOT_FRESH");
    }
    return result("PERMIT", "EXPORT_ALLOWED", ["AUDIT_EXPORT"]);
  }

  // Block out-of-catalog actions if invalid data appears at runtime.
  return result("DENY", "UNKNOWN_ACTION");
}
```

A sample decision:

```ts
const decision = decide({
  subject: {
    id: "an",
    active: true,
    membership: { tenantId: "T1", role: "publisher", active: true },
  },
  action: "document:export",
  resource: {
    id: "DOC-42", tenantId: "T1", ownerId: "an",
    visibility: "private", classification: "standard",
    locked: false, archived: false,
  },
  environment: {
    nowEpochMs: Date.parse("2026-11-24T03:30:00Z"),
    mfaAtEpochMs: Date.parse("2026-11-24T03:27:00Z"),
  },
  policyVersion: "documents-v4",
});

// { effect: "PERMIT", reason: "EXPORT_ALLOWED",
//   policyVersion: "documents-v4", obligations: ["AUDIT_EXPORT"] }
```

**Assumptions to understand:** `roleActions` is a sample policy set controlled by the system, and `membership` belongs strictly to the evaluated tenant and comes from a trusted source. In production, if required fields such as `visibility`, `classification`, tenant, or owner are **missing or fail schema validation**, reject or return `INDETERMINATE` before evaluation, even if TypeScript declares them required. **TypeScript types are not a runtime data validation mechanism.**

### 6.1. PDP Does Not Enforce Obligations Itself

In the example, `AUDIT_EXPORT` is an **obligation**. PDP only states "export is permitted only if the mandatory audit obligation is fulfilled"; PEP must enforce that condition. If the mandatory audit cannot be recorded per policy, PEP must **not** serve the file.

```text
PDP returns PERMIT + AUDIT_EXPORT
          |
          v
PEP completes mandatory audit successfully?
    No  -> DO NOT export
    Yes -> proceed with export under active security protections
```

Not every system requires synchronous auditing before execution. If auditing is strictly optional telemetry, model it appropriately rather than misclassifying it as an access-blocking obligation. This is a policy and reliability choice per business domain.

### 6.2. Connecting PDP with PEP/PIP/PAP in an API

Pseudocode example illustrating the enforcement point. Interfaces such as `pip`, `policyProvider`, `exportService`, and `writeRequiredAudit` must be backed by real services:

```ts
app.post("/tenants/:tenantId/documents/:id/export", requireAuth,
  async (req, res) => {
    // 1. PEP uses only the principal verified by auth middleware.
    const principal = req.auth.principal;
    const tenantId = req.params.tenantId;

    // 2. PIP returns server-side membership/attributes, not from request body.
    const subject = await pip.loadSubjectForTenant(principal, tenantId);
    const document = await documents.findWithinTenant(tenantId, req.params.id);
    if (!document) return res.sendStatus(404);
    const environment = await pip.loadVerifiedEnvironment(req.auth);

    // 3. PAP has published the policy; PDP receives the exact applicable version.
    const policyVersion = await policyProvider.currentVersion("documents");
    const decision = decide({
      subject,
      action: "document:export", // Fixed action for the endpoint
      resource: document,
      environment,
      policyVersion,
    });

    // 4. PEP proceeds only with a valid PERMIT.
    if (decision.effect !== "PERMIT") {
      await auditDecision(principal, document.id, decision);
      return res.sendStatus(403); // 503 may be used for PDP/PIP failures.
    }

    if (decision.obligations?.includes("AUDIT_EXPORT")) {
      const recorded = await writeRequiredAudit(principal, document.id, decision);
      if (!recorded) return res.sendStatus(503);
    }

    // Must apply additional protection against data/permission changes during export creation.
    return exportService.queueAuthorizedExport(principal, document, res);
  });
```

This snippet illustrates responsibilities, **not a standalone runnable application**. In real systems, PEP must handle PIP/PDP errors fail closed, never use unverified body/header fields as principals, and avoid returning sensitive internal reasons to clients. If the export job runs later, it must re-verify data scope and permissions per policy at execution time or use bounded, time-limited, and scoped authorization evidence.

## 7. Embedded vs. Dedicated Service PDP

| Option | Advantages | Limitations / Controls Needed |
| --- | --- | --- |
| **Embedded/local PDP** in API | Low latency, few network dependencies, easy pure-function testing | Multiple services must stay updated on policies; risk of version drift or skipped checkpoints |
| **Remote/central PDP** via internal API | Single consistent decision point, centralized policy management and evaluation audit | Higher latency/availability dependency; needs timeouts, service-to-service auth, load limits, and fail closed |
| **PDP sidecar or agent** | Policy evaluator close to workload, centrally updatable | Needs secure policy distribution, stale-policy handling, sync monitoring, and operational resources |

No single option fits all scales. Systems with few APIs can use a shared library with policy versioning. Larger systems may choose a PDP service/sidecar to keep different teams from defining diverging rules. **Wherever PDP runs, PEP must still be present on every sensitive execution path**, including batch jobs, file downloads, background workers, and internal APIs.

### 7.1. Caching PDP Decisions

Caching reduces latency but can retain a `PERMIT` after permissions are revoked or resources move tenants. If caching is used, the cache key must distinguish at least:

- Verified subject, tenant/membership, and relevant grant factors.
- Action and exact resource (including policy-relevant attributes).
- Policy version, ACL state/version, or related records.
- Environmental conditions altering outcomes, such as MFA level, time, and device posture.

Do not cache indefinitely a `PERMIT` conditioned on 10-minute MFA freshness. TTL must **not exceed** the effective validity of volatile conditions, and invalidation is needed when roles, memberships, ACLs, or policies change. In high-risk scenarios, re-evaluating at execution time is preferable.

### 7.2. Attribute Freshness and Concurrent Changes

A decision at time \(t_1\) may no longer hold at \(t_2\): the document becomes locked, the owner changes, or membership is revoked. For updates/deletes, PEP needs transactions, conditional updates, or version checks to prevent **time-of-check to time-of-use (TOCTOU)** bugs. A pure-function PDP cannot resolve database race conditions by itself.

For list queries, search, or multi-record exports, PDP/PEP must verify the exact **resource set** or apply trustworthy permission filters. Permission to read **one** document cannot substitute for checks across the entire returned result set.

## 8. Policies, Versioning, and Explainability

PAP manages policies; PDP must know **which version** it is evaluating. A basic lifecycle:

```text
Author policy -> Review -> Test -> Approve -> Publish version
       -> PDP loads published policy -> Evaluate -> Audit
       -> Monitor and roll back when needed
```

To keep decisions auditable and reproducible, capture:

1. **Policy ID/version:** the policy version active for the request.
2. **Combining algorithm:** how conflicting rules and policies are resolved.
3. **Attribute source/version:** where membership, owner, ACL, and environment came from and how fresh they are.
4. **Stable reason codes:** explanation at an appropriate level without leaking secrets.
5. **Obligations/advice:** which duties PEP must enforce and which policies are merely advisory.

Example audit event:

```json
{
  "requestId": "req_781",
  "subjectId": "an",
  "tenantId": "T1",
  "resourceId": "DOC-42",
  "action": "document:export",
  "decision": "DENY",
  "reason": "RESTRICTED_EXPORT",
  "policyId": "document-policy",
  "policyVersion": "documents-v4",
  "decisionPoint": "documents-pdp"
}
```

Audits help detect anomalous decisions, privilege-expanding policy edits, or cross-tenant access attempts. Avoid logging raw tokens, cookies, sensitive document contents, or unnecessary personal data. If PDP and PEP log separately, a correlation/request ID is required to link each decision to the executed operation.

## 9. Vulnerabilities from Poor PDP Design or Integration

| Common Mistake | Consequence | Prevention |
| --- | --- | --- |
| PEP skips PDP on an endpoint | Direct API calls bypass UI checks | Route all sensitive paths through PEP and integration tests |
| PDP checks only role | IDOR/BOLA, editing other users' documents | Check object-level, owner, and resource attributes |
| Tenant `T1` role applied to `T2` | Cross-tenant access | Bind roles/permissions to the resource's tenant membership |
| PDP trusts client-claimed attributes | Spoofed role, owner, MFA, or tenant | PIP/PEP constructs from trusted sources, validates schema |
| PDP fails and PEP allows | Open access when security service is down | Fail closed, timeouts, and monitoring |
| Unmatched rule treated as permit | New actions accidentally gain access | Deny by default for `NOT_APPLICABLE` |
| `permit-overrides` bypasses mandatory deny rules | Data protection boundaries bypassed | Design/test combining algorithms properly |
| Stale cached `PERMIT` | Revoked permissions stay effective | TTL, invalidation, policy/ACL versioning, and rechecks |
| PEP ignores obligations | Export occurs without fulfilling mandatory requirements | PEP confirms obligations before executing |
| Data changes after check, before write | TOCTOU, resource state violation | Transactions/conditional updates and appropriate rechecks |

**A correct PDP does not guarantee system security if PEP invokes it improperly or ignores the decision.** Conversely, PEP simply calling `isAuthenticated()` does not replace policy-based authorization.

## 10. PDP and Integration Test Matrix

Test both **decision logic** and **execution paths** against real APIs:

| Scenario | Expected Evaluation Result | Expected Behavior at PEP/API |
| --- | --- | --- |
| Same-tenant `editor` updates own unlocked document | `PERMIT` | Operation executes |
| `viewer` requests `document:update` | `DENY: ACTION_NOT_GRANTED` | Data is not modified |
| `editor` updates someone else's document | `DENY: OBJECT_ACCESS_DENIED` or `NOT_OWNER_OR_ADMIN` | Data is not modified |
| Subject holds role in `T1`, document in `T2` | `DENY: TENANT_MISMATCH` | `T2` data is not leaked |
| Disabled account | `DENY: INVALID_SUBJECT` | Not executed |
| Archived document | `DENY: DOCUMENT_ARCHIVED` | Not executed |
| Publisher exports `restricted` document | `DENY: RESTRICTED_EXPORT` | File is not created |
| Publisher exports standard document, MFA 3 minutes ago | `PERMIT` with `AUDIT_EXPORT` | Export created only if mandatory audit succeeds |
| MFA older than 10 minutes | `DENY: MFA_NOT_FRESH` | Data is not exported |
| Missing trusted MFA attribute | `INDETERMINATE` | Data is not exported |
| PIP unresponsive | `INDETERMINATE` or evaluation error | PEP does not grant access |
| New action not yet granted in policy | `DENY`/`NOT_APPLICABLE` | PEP denies |
| Remote PDP times out | No valid `PERMIT` received | API fails closed |
| Client modifies token/header `role=tenant_admin` | Real identity/role still applies | No bypass |
| Membership revoked after `PERMIT` cached | New requests denied once revocation takes effect | Cache does not serve stale permissions against policy |
| Route omits permission check | PDP unit tests may still pass | Integration test must detect bypass |
| Bulk export contains one unauthorized resource | Full unfiltered dataset must not be permitted | Unauthorized data is not returned |

**Unit tests** should evaluate policies against fixed inputs, covering time boundaries, `null`, `INDETERMINATE` outcomes, policy versions, and combining algorithms. **Integration tests** must call real endpoints/workers to verify principal verification, trusted PIP data, PEP handling of every effect and obligation, and absence of bypass shortcuts.

### Case Study Exercise

In tenant `T1`, Lan holds role `publisher` and permission `document:export`. Document `A` is `standard`, Lan may read it, and her MFA session is 4 minutes old; document `B` is `restricted`; document `C` is `standard` but in tenant `T2`. On another call, PIP cannot retrieve Lan's MFA timestamp.

**Question:** How should PDP and PEP handle exporting `A`, `B`, `C`, and the request missing MFA data?

**Answer:** `A` can receive **PERMIT** if all other conditions pass, with an audit obligation; PEP must fulfill the obligation before exporting. `B` receives **DENY** due to its `restricted` classification. `C` receives **DENY** because `T1` membership/roles do not apply in `T2`. Without mandatory MFA evidence, PDP may return **INDETERMINATE**; PEP **must not export** the document. Valid identity and base permissions do not override these conditions.

## 11. Key Takeaways

- **PDP (Policy Decision Point)** is the component that **evaluates policies** and returns a decision for a specific request. **PEP** is where the action is blocked or enforced.
- **PAP** manages policies and versions; **PIP** supplies trusted attributes. PDP combines **subject, action, resource, and environment** according to policy.
- RBAC provides base permissions; ABAC, object-level permissions, tenant boundaries, and context determine effective permissions **on real data**.
- `PERMIT` may carry **obligations** that PEP must execute. `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`, or PDP errors **must never become permits**.
- Apply **deny by default**, fail closed, policy versioning, cache and freshness controls, and protect writes against race conditions.
- Test **both PDP logic and PEP enforcement points**, and maintain appropriate audit logs to catch IDOR/BOLA, cross-tenant access, revoked permissions, and unguarded API paths.
