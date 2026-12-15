# Default Decision — Default Decisions in Authorization

## Learning Objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, the system must decide whether a **principal** is permitted to perform an **action** on a **resource** in the current **context**. The **Default decision** lesson, in the **Policy decision** chapter, answers a crucial question: **What must the system do if no granting rule is found or there is insufficient data to evaluate permissions?**

After this lesson, you will be able to:

1. Distinguish `PERMIT`/`ALLOW`, `DENY`, `NOT_APPLICABLE`, and `INDETERMINATE`, as well as the system's final default decision.
2. Explain and apply the two principles **deny by default** and **fail closed** at server-side authorization enforcement points.
3. Design rules combining multiple policies, handling explicit grants, roles, ABAC attributes, objects, and tenants without accidentally creating a default-allow path.
4. Ensure every endpoint, resource, and sensitive action goes through checks, including background jobs, object-level permissions, and service-only APIs.
5. Test, audit, and handle missing policies, untrusted data, decision-system failures, and policy updates.

## 1. What Is a Default Decision?

A **default decision** is the outcome a system uses when no policy condition permits a request, or when the decision process cannot produce a valid allow outcome. For resources requiring protection, the standard safe choice is **deny by default**.

For example, document `doc-601` in tenant `team-a` may only be read by users holding the `document.read` permission in that tenant. User `usr-42` logs in and sends a request:

```http
GET /api/tenants/team-a/documents/doc-601 HTTP/1.1
Authorization: Bearer <access-token>
```

The server may authenticate `usr-42`, yet if no valid read permission on `doc-601` is found, the final decision must be `DENY`. **Being logged in is not an `ALLOW` rule.**

```text
authorize(principal, action, resource, context)
  -> ALLOW | DENY

No reliable ALLOW evidence -> DENY
```

| Component | Example Value | Role in the Decision |
| --- | --- | --- |
| **Principal** | User `usr-42` | Subject being evaluated; identity verified before use |
| **Action** | `document.read` | Specific permission requested |
| **Resource** | `doc-601` | Actual resource, having tenant, owner, and state |
| **Context** | Tenant `team-a`, timestamp, active policy | Conditions that must hold |

The **deny-by-default property** does not depend on whether the API uses `GET`, `POST`, `PUT`, or `DELETE`: actions must be identified by business meaning. For example, `POST /documents/{id}/publish` must check `document.publish` even when the URL contains neither `admin` nor `write`.

## 2. Intermediate Outcomes to Distinguish

A **Policy Decision Point (PDP)** may return several internal outcome types. The four states below form a common mental model; exact names and representations depend on the policy system, and not every library returns these exact four strings verbatim.

| Outcome | Meaning | Safe Handling at Final Enforcement |
| --- | --- | --- |
| **`PERMIT` / `ALLOW`** | An applicable policy confirms the request is permitted | Execute only when the final outcome is valid and all mandatory conditions hold |
| **`DENY`** | An explicit deny rule or combiner decided refusal | Do not execute the action |
| **`NOT_APPLICABLE`** | None of the evaluated rules matched the request | Deny by default if no other policy grants permission |
| **`INDETERMINATE`** | Unable to evaluate reliably due to missing trusted data, parse error, PIP/PDP error, or system error | **Fail closed**: do not grant access without a valid `PERMIT` |

Key point: **`NOT_APPLICABLE` is not `PERMIT`**. A rule applying only to `invoice.read` does not allow `invoice.delete`; you cannot infer deletion is allowed just because "no rule forbidding deletion was found".

Similarly, `INDETERMINATE` is not synonymous with an explicit `DENY` in logs: the two states differ in **cause**, yet the enforcement point must block the action whenever there is no valid allow outcome.

### 2.1. How Do Deny by Default and Fail Closed Differ?

- **Deny by default:** When all rules have been validly evaluated yet no `ALLOW` rule applies, the final decision is `DENY`.
- **Fail closed:** When a decision cannot be safely confirmed—such as a PDP timeout or unreadable permission data—the system must not turn the failure into `ALLOW`.

Example: no role granting `document.delete` is a **deny by default** case. The membership database failing so the server cannot tell whether the user still has permissions is a **fail closed** case.

Do not conflate these two cases at the observability layer. During auditing, distinguishing `policy_no_match` from `policy_evaluation_error` helps detect missing policies, infrastructure outages, and anomalous behavior.

## 3. From HTTP Request to Final Decision

A typical authorization architecture has these components:

- **PEP (Policy Enforcement Point):** blocks and enforces the outcome; typically in route handlers, middleware, the service layer, or data access points.
- **PDP (Policy Decision Point):** receives principal, action, resource, and context, and evaluates rules to reach a decision.
- **PIP (Policy Information Point):** source supplying trusted attributes, relationships, and facts; e.g., tenant memberships, object ACLs, account state.
- **Policy store:** where rules or policy versions used by the PDP reside.

```mermaid
flowchart TD
    A["Client calls API"] --> B["PEP: verify session/token"]
    B -->|Invalid| U["Reject: 401"]
    B -->|Valid| C["PEP identifies action and protected resource"]
    C --> D["PDP evaluates policies"]
    D --> E["PIP: membership, ACL, tenant, attributes"]
    E --> D
    D --> F{"Final decision is valid PERMIT?"}
    F -->|Yes| G["PEP allows action execution"]
    F -->|No / error / no match| H["PEP denies and writes audit"]
```

The PEP must be capable of **not executing** the action when the PDP denies or fails to return a reliable outcome. If the PDP returns `DENY` yet the endpoint still reads the database and sends data, that is a bug in the PEP; policy quality cannot rescue an execution path that skips checks.

**Do not trust self-declared data:** client-supplied `userId`, `role`, `tenantId`, `isAdmin`, `resource.ownerId`, or `visibility` are not valid granting attributes. Identity must be mapped from a verified session/token; membership, actual tenant, ACLs, and resource state must come from authoritative sources.

## 4. Rules for Combining Multiple Policies

A request may match multiple policies: tenant role, direct sharing, owner permission, MFA requirement, and sensitive-data restriction policies. **A default decision is only meaningful when combining rules are clearly defined.**

| Common Combining Strategy | Meaning | Risk If Misused |
| --- | --- | --- |
| **Deny-overrides** | Explicit `DENY` takes precedence when multiple rules apply | If `DENY` scope is imprecise, may over-deny |
| **Permit-overrides** | A `PERMIT` can override other results per specific combiner semantics | Can bypass an important security blocking rule if miscombined |
| **First-applicable** | The first matching rule decides | Policy ordering becomes a security factor; a broad rule can shadow a specific rule |
| **All-of / simultaneous requirement** | Allows only if multiple mandatory conditions hold simultaneously | Must separate mandatory rules from optional rules |

### 4.1. Illustrative Policy: DENY Takes Priority and Deny by Default

To learn how to handle default decisions, this lesson adopts the following **illustrative convention**:

1. If any **explicit, effective** deny rule matches, the final outcome is `DENY`.
2. If evaluating a rule that could affect the outcome hits `INDETERMINATE`, **fail closed**; do not allow until sufficient evidence exists.
3. If there is no `DENY` or error, and at least one matching `PERMIT`, the final decision is `PERMIT`.
4. If all rules are `NOT_APPLICABLE` or no rules are configured, the final outcome is `DENY`.

This is **an illustrative design rule**, not the default behavior of every policy engine. Engines may have different combining algorithms or distinguish multiple `INDETERMINATE` types. When implementing, read the exact semantics of your chosen engine, test them, and pin the combining configuration in the policy version.

| Granting Rule | Restrictive Rule | Evaluation Status | Final Decision of Example Policy |
| --- | --- | --- | --- |
| `PERMIT` | `NOT_APPLICABLE` | Sufficient data | `PERMIT` |
| `PERMIT` | `DENY` | Sufficient data | `DENY` |
| `NOT_APPLICABLE` | `NOT_APPLICABLE` | Sufficient data | Default `DENY` |
| `PERMIT` | `INDETERMINATE` (relevant restrictive rule) | Missing data | `DENY` due to fail closed |
| No rules at all | None | Unconfigured | Default `DENY` |

**Note:** Combining rules run **inside the PDP**; the PEP should only receive the final decision and enforce it. Do not build multiple check layers that each interpret `NOT_APPLICABLE` differently, causing gateway and service outcomes to diverge.

## 5. Default Decisions in RBAC, ABAC, and Object-Level Permissions

### 5.1. RBAC: No Matching Role Means No Permission

Role-based access control maps roles to permissions within a defined scope. Example:

| Role in Tenant | `invoice.read` | `invoice.update` | `invoice.delete` |
| --- | --- | --- | --- |
| `viewer` | `PERMIT` | No `PERMIT` rule | No `PERMIT` rule |
| `editor` | `PERMIT` | `PERMIT` | No `PERMIT` rule |
| `billing_admin` | `PERMIT` | `PERMIT` | `PERMIT`, if other conditions hold |

If a principal is an `editor` yet requests `invoice.delete`, **there is no matching grant**, so the outcome is `DENY`. Do not infer unmapped permissions from role names like `editor` or `supervisor`.

Roles are usually scoped: a user who is `billing_admin` in tenant A is not implicitly permitted to delete invoices in tenant B. If a system stores global roles while data has tenant boundaries, add tenant or membership checks before returning `PERMIT`.

### 5.2. ABAC: Missing Trusted Attributes Never Become Satisfied Conditions

ABAC uses attributes of the principal, action, resource, and context. For example, allow exporting confidential reports only when:

```text
principal.department == "finance"
AND principal.status == "active"
AND resource.classification == "restricted"
AND context.mfaVerified == true
```

If the system fails to load `mfaVerified` or cannot verify its issuer, the condition **must never be treated as `true`**. When data is insufficient to decide, **fail closed**. If the attribute has a definite value that fails the check, the rule may return `DENY` or `NOT_APPLICABLE` by design; either way, there is no valid `PERMIT` to execute.

### 5.3. Object-Level and Tenant Permissions

Access to one object does not mean access to every object of the same type. `invoice.read` granted for `inv-101` does not allow reading `inv-102` without another grant.

A valid decision must examine at minimum:

1. Principal authenticated by an appropriate mechanism; anonymous is allowed only for clearly defined public actions.
2. Principal permitted to operate in the target tenant (excluding explicitly designed public cross-tenant policies).
3. Resource actually belongs to the tenant/object the policy is evaluating.
4. Action granted by an appropriate role, ownership relationship, ACL, or ABAC rule.
5. No blocking condition exists, such as a disabled account, expired grant, or locked resource state.

If a grant is missing or the resource does not belong to the tenant, **there is no default-allow path**. Merely changing a URL from `/tenants/a/...` to `/tenants/b/...` must never cause the system to infer a new `PERMIT`.

## 6. Intentional Exceptions: Public Resources Still Need a `PERMIT` Rule

Not every request requires a logged-in user. Published news articles or documents marked public may allow anonymous reading. **The key point is that public access must be explicitly granted by policy**, never allowed by default simply because the system lacks a rule.

Rule example:

```text
IF action == "article.read"
   AND resource.visibility == "public"
   AND resource.publicationStatus == "published"
THEN PERMIT
ELSE NOT_APPLICABLE
```

In this example, the server must load `visibility` and `publicationStatus` for **the exact article** from a trusted source. If the article switches to `private`, is not yet published, or its status fails to load, the rule produces no valid `PERMIT`. `article.update` and `article.delete` must still be governed by separate policies.

**Preventing public-to-private transition leaks:** when resource state changes, invalidate caches and search indexes per policy. If a cache retains an old `PERMIT` while ignoring state versions, data can leak even though the live PDP would deny.

## 7. TypeScript Example: From Rule Outcome to Default DENY

The snippet below illustrates a simple PDP for internal documents. Conditions applied:

- User must be active and hold membership in the exact tenant. `tenant_admin` can read and edit tenant documents; `editor` can read and edit documents they own; `viewer` can only read tenant documents.
- Deleted or access-locked documents produce an explicit `DENY`.
- Policy returns `NOT_APPLICABLE` when no rule permits the exact action.
- Unverified data, missing data, or permission calculation errors must produce a non-permitting outcome.
- **Delete permission is unimplemented in this example**: `document.delete` will be denied by default until a dedicated rule exists.

```ts
type Action = "document.read" | "document.update" | "document.delete";
type Role = "viewer" | "editor" | "tenant_admin";
type RuleDecision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type Principal = {
  id: string;
  accountActive: boolean;
  activeTenantId: string;
};

type Membership = {
  principalId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerPrincipalId: string;
  deleted: boolean;
  accessLocked: boolean;
};

function evaluateDocumentPolicy(
  principal: Principal,
  membership: Membership | null,
  action: Action,
  document: Document | null
): RuleDecision {
  // Document/membership must be loaded by server from authoritative sources.
  if (document === null) return "INDETERMINATE";
  if (!principal.accountActive) return "DENY";
  if (document.deleted || document.accessLocked) return "DENY";

  // Tenant guardrail applied to ALL actions.
  if (principal.activeTenantId !== document.tenantId) return "DENY";
  if (
    !membership || !membership.active ||
    membership.principalId !== principal.id ||
    membership.tenantId !== document.tenantId
  ) return "DENY";

  if (action === "document.read") {
    return "PERMIT"; // All tenant roles have read access in this example.
  }
  if (action === "document.update") {
    const isTenantAdmin = membership.role === "tenant_admin";
    const isOwnerEditor =
      membership.role === "editor" && document.ownerPrincipalId === principal.id;
    return (isTenantAdmin || isOwnerEditor) ? "PERMIT" : "NOT_APPLICABLE";
  }

  // document.delete has no granting policy yet: NOT_APPLICABLE.
  return "NOT_APPLICABLE";
}

function enforceDefaultDeny(decision: RuleDecision): boolean {
  // Only explicit PERMIT unlocks the action.
  return decision === "PERMIT";
}
```

Example usage in a route handler:

```ts
// Pseudocode: runs only after request authentication.
// principal, membership, and document are all server-verified/fetched.
try {
  const ruleDecision = evaluateDocumentPolicy(
    principal, membership, "document.update", document
  );
  if (!enforceDefaultDeny(ruleDecision)) {
    return denyResponse();
  }
  return await updateDocumentWithConditions(document.id, incomingChanges);
} catch (error) {
  auditPolicyEvaluationError(error); // Never log tokens or sensitive data.
  return denyResponse();            // Fail closed, do not run UPDATE.
}
```

The route snippet uses illustrative functions and must sit inside a system guaranteeing data remains valid at update time (transactions, conditional writes, versioning, or equivalent). Avoid **TOCTOU** bugs when permissions, tenant, or document state change between check and write. Beyond TypeScript compile-time checks, runtime data must validate schemas and trusted provenance; never blindly cast request bodies to build `principal`, `membership`, or `document`.

### 7.1. What About Combining Multiple Rules?

Illustrative example of **deny-overrides and fail-closed** chosen in section 4:

```ts
function combineDecisions(results: readonly RuleDecision[]): RuleDecision {
  if (results.includes("DENY")) return "DENY";
  if (results.includes("INDETERMINATE")) return "INDETERMINATE";
  if (results.includes("PERMIT")) return "PERMIT";
  return "DENY"; // No policy applies.
}

function isAuthorized(results: readonly RuleDecision[]): boolean {
  return combineDecisions(results) === "PERMIT";
}
```

This is a **conservative** combiner: if a relevant rule fails to evaluate, do not allow access merely because another rule returned `PERMIT`. In real systems, determine each rule's **applicability scope** before combining. An error in an unrelated policy does not necessarily have to enter the combined result set. Never feed arbitrary client-supplied results into this function.

## 8. Real-World Risks of "Allow by Default"

Some deceptively simple code patterns create vulnerabilities:

```ts
// UNSAFE: absence of DENY is interpreted as ALLOW.
const allowed = decision !== "DENY";

// UNSAFE: authorization service failure turns into allow.
try {
  return await checkPermission();
} catch {
  return true;
}

// UNSAFE: undeclared permission for a new route allows access.
if (!routePolicy) return next();
```

These mistakes can turn `NOT_APPLICABLE`, `INDETERMINATE`, or an **unregistered new route** into an unauthorized entry point. A safer pattern is defining permissions per action, checking on the server, and proceeding only when the PDP returns a valid `PERMIT`.

| Mistake | Situation | Fix |
| --- | --- | --- |
| **Implicit allow** | Missing policy means "proceed" | Every sensitive route requires a policy; missing policy must deny |
| **Fail open** | PDP times out, code returns `true` | When unable to evaluate, deny and log the error |
| **Unscoped global role** | `admin` in tenant A reads tenant B | Scope memberships/grants by tenant and actual resource |
| **Trusting client role** | Header `X-Role: admin` unlocks permissions | Principal/role must be authenticated and fetched by server |
| **Skipping object-level checks** | Having `invoice.read` reads every invoice | Verify relationship to exact resource, tenant, and scope |
| **New policy shadows restrictive rule** | Broad `PERMIT` overrides sensitive `DENY` | Define precedence/combining and test conflicts |
| **Context-missing `PERMIT` cache** | Grant revoked yet cache still allows | Cache key and invalidation across principal, action, resource, tenant, policy version |
| **UI-only checks** | Delete button hidden yet delete API still works | PEP enforces on backend before every protected operation |

### 8.1. Default Decisions for New Endpoints

When deploying a new API, **the absence of an authorization configuration must be a denied state**. One implementation approach requires routes to register a specific `action` and uses tests to detect routes without policies. Also maintain an explicitly approved list of public endpoints; public exceptions must have appropriate `PERMIT` rules, never relying on "any undeclared route is public".

### 8.2. Default Decisions for Service Principals and Background Jobs

Automated tasks, queue consumers, and service-to-service APIs also need dedicated principals and policies. Never create exceptions like "internal services are always allowed". A worker granted `report.read` does not implicitly have `report.delete`. When a worker acts on behalf of a user, evaluate the service actor's permissions, effective user, and delegated scope to prevent **confused deputy** vulnerabilities.

## 9. Auditing and Explaining Outcomes

A useful audit record distinguishes the **rule evaluation outcome** from the **final decision at the PEP**:

```json
{
  "requestId": "req-2049",
  "principalId": "usr-42",
  "tenantId": "team-a",
  "action": "document.delete",
  "resourceType": "document",
  "resourceId": "doc-601",
  "policyResult": "NOT_APPLICABLE",
  "finalDecision": "DENY",
  "reason": "no_applicable_permit",
  "policyVersion": "v17"
}
```

Include timestamp, actor/effective principal if delegated, and execution outcome if the action was permitted. When PIP/PDP errors occur, record **sanitized** reason codes rather than dumping raw stack traces or access tokens into logs. Denied resources may return `403 Forbidden` or `404 Not Found` depending on existence-hiding policy; internal logs should still support investigating decisions.

**Do not treat `PERMIT` as proof the operation completed.** After granting access, an update can still fail due to version mismatch, data constraints, or system failure. Audits should separate `authorizationDecision` from `executionOutcome`.

## 10. Testing Default Decisions

Prepare at least two principals (`usr-42` and `usr-99`), two tenants (`team-a`, `team-b`), and two documents with different owners. Create policies allowing `viewer` to read documents in their tenant; `editor` to update authorized documents; and no rule granting `document.delete`.

| Scenario | Expected Decision | Reason |
| --- | --- | --- |
| `viewer` reads valid document in allowed tenant | `PERMIT` if other conditions hold | Explicit `ALLOW` rule exists |
| `viewer` calls `document.update` | `DENY` | No `ALLOW` rule for this action |
| `editor` calls `document.delete` before delete policy is declared | `DENY` | `NOT_APPLICABLE` becomes default deny |
| User swaps resource ID to a document in another tenant | `DENY` | Tenant and object permissions mismatch |
| User spoofs `role=admin` in body/header | `DENY` if real grant is missing | Client claims do not decide permissions |
| Role revoked, policy cache updated | `DENY` | No active grant remains |
| PDP times out or PIP fails to load membership | `DENY` at PEP | `INDETERMINATE` must fail closed |
| Two rules simultaneously return `PERMIT` and `DENY` | `DENY` | Under chosen deny-overrides algorithm |
| New route has no policy | Deny | Must not open access by default |
| Anonymous reads published `public` article | `PERMIT` | Explicit public policy exists |
| Anonymous updates `public` article | `DENY` | Public rule only grants `read` |
| Service with `report.read` grant calls `report.delete` | `DENY` | Scope does not allow delete operation |

Tests must execute against the **API/server**, not just UI simulations. Also test list queries, attachment downloads, GraphQL APIs, batch actions, admin endpoints, async jobs, and cross-service access paths. For multi-resource queries, restrict data by permission at retrieval time; never load all records and send them to the client hoping the UI will filter them.

## 11. Practice Scenario: A Missing Policy

**Context:** An invoice management app has tenants `north` and `south`. User Lan is a `viewer` in `north` and an `editor` in `south`. The API currently has an `invoice.read` rule for `viewer` and `editor`, and an `invoice.update` rule for `editor`; there is no `invoice.delete` rule and no public access rule yet. A developer team adds an invoice deletion endpoint implemented as:

```ts
const decision = await policyEngine.evaluate(request);
if (decision !== "DENY") {
  await deleteInvoice(request.params.id);
}
```

Answer the following:

1. Why can the code above delete an invoice even though `invoice.delete` has not been declared?
2. When `evaluate` returns `NOT_APPLICABLE` or `INDETERMINATE`, what must the final decision be?
3. If Lan is an `editor` in `south`, does that role grant deletion permission in `north`?
4. What additional checks are needed before deleting an invoice selected by ID?
5. If an invoice is made public for unauthenticated viewing, does that public permission allow deleting the invoice?
6. What information should audits store to tell whether requests were denied due to missing policy versus system error?

**Suggested Answers:**

1. The condition `decision !== "DENY"` treats `NOT_APPLICABLE`, `INDETERMINATE`, and any other values as allowed. This is an **implicit allow** bug.
2. `DENY` at the PEP; record clearly whether the cause was no applicable rule or inability to evaluate.
3. No. Roles belong to a tenant scope; furthermore, `invoice.delete` is not even granted in the policy.
4. Authenticate the principal, verify membership in the right tenant, load the real resource from the server, check owner/ACL or policy role, state, and business conditions, then execute deletion with concurrency control and auditing.
5. No. Public `invoice.read` permission (if explicitly defined by a rule) applies only to reading under specified conditions and never implicitly grants `invoice.delete`.
6. Record request ID, principal/actor, tenant, action, resource, intermediate result (`NOT_APPLICABLE`/`INDETERMINATE`), final decision, reason code, policy version, and timestamp; avoid leaking sensitive data in logs.

## Key Takeaway

**The safe default decision for protected resources is `DENY`, unless an effective `PERMIT` rule has been fully evaluated.** `NOT_APPLICABLE` does not mean allowed; `INDETERMINATE` must be handled by **failing closed**. Permissions must be decided by **principal, action, resource, and context**, spanning RBAC, ABAC, object-level, and tenant permissions. The server-side PEP must enforce outcomes across every access path, support audits distinguishing missing permissions from evaluation errors, and be tested whenever routes are added, policies change, or grants are revoked.
