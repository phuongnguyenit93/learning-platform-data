# Not Applicable

## Learning Objectives

After this lesson, you will be able to:

- Explain the meaning of the **`NOT_APPLICABLE`** outcome in authorization policy evaluation; clearly distinguish it from **`PERMIT`**, **`DENY`**, and **`INDETERMINATE`**.
- Recognize when a rule is out of scope or when no conditions match, and why that **does not grant permission** to the requester.
- Combine outcomes from multiple rules/policies using a transparent algorithm; handle unmatched rules, missing attributes, and evaluation errors using **deny by default**.
- Bind policy decisions to **subject, action, resource, and context**, including RBAC, ABAC, object-level permissions, and tenants.
- Enforce on the server, log events, and test cases that could lead to privilege escalation or unauthorized access.

## 1. What Does `NOT_APPLICABLE` Mean?

In an authorization system, a **policy** decides whether a subject is permitted to perform an action on a resource within a specific context. **Authentication** only identifies who the subject is; a successfully logged-in user can still be denied an operation.

A rule/policy returns **`NOT_APPLICABLE`** when the current request **does not fall within the scope** it handles, or **no rule branch matches** to produce an allow/deny decision. This is an **internal evaluation state**, not an answer of "permitted to execute".

For example, suppose the system has a rule:

> Allow `invoice:approve` if the user is an `approver` of the tenant owning the invoice, the invoice is `pending`, and the amount is within the approval limit.

When a user requests `invoice:read`, the approval rule is **not applicable** because the action differs. When a `viewer` requests approval, that **allow** rule does not match; if the policy contains only that rule, the policy's outcome may be `NOT_APPLICABLE`. In both cases, the API **must not** treat `NOT_APPLICABLE` as `PERMIT`.

### Four Common Outcomes

Some policy evaluation models, such as the representation commonly seen in XACML, distinguish four outcome types:

| Outcome | Meaning During Evaluation | May the Server Execute the Action? |
| --- | --- | --- |
| **`PERMIT`** | The rule/policy determined the request is allowed under its conditions | Only when this is the **final decision** and the PEP enforces all attached conditions |
| **`DENY`** | A rule/policy explicitly determined denial | **No** |
| **`NOT_APPLICABLE`** | The rule/policy does not apply and grants no permission for this request | **No**, unless a final `PERMIT` decision comes from another policy |
| **`INDETERMINATE`** | Outcome cannot be determined due to an error or missing required data | **No**, under the fail-closed principle |

**Key distinction:** `DENY` is an active **denial decision** from a policy, whereas `NOT_APPLICABLE` means **no allow/deny decision from that specific rule/policy**. At the API boundary, when no valid `PERMIT` is obtained, both result in **not executing the operation**; however, they carry different meanings when combining policies and auditing.

`INDETERMINATE` also differs from `NOT_APPLICABLE`: not matching because the action is out of scope is normal; failing to match because a mandatory attribute is missing or the policy service failed is **a problem that must be handled**. Do not mask an evaluation error by arbitrarily turning it into `NOT_APPLICABLE`.

## 2. Why Does a Rule Return `NOT_APPLICABLE`?

There are two valid groups of reasons:

**A. The rule/policy target does not match.** The target may be the resource type, action, tenant/policy scope, or subject group the policy is intended to handle.

```text
Rule R1:
  target.action = invoice:approve
  target.resourceType = invoice

Request:
  action = document:read
  resourceType = document

R1 -> NOT_APPLICABLE (outside target scope)
```

**B. The target matches, yet the allow/deny conditions do not match.** For example, a `PERMIT` rule only matches the `approver` role in an active tenant. A request sent by a `viewer` may cause that rule to return `NOT_APPLICABLE`; the enclosing policy continues deciding.

However, you must understand the line between **a false condition** and **lacking data to evaluate**:

| Situation | Reasonable Outcome at Illustrative Rule/Policy Level | Reason |
| --- | --- | --- |
| Rule for `invoice:approve` receives `invoice:read` request | `NOT_APPLICABLE` | Action outside scope |
| Rule for `invoice` receives `document` resource type | `NOT_APPLICABLE` | Resource type mismatch |
| Rule for `approver`, verified role is `viewer` | `NOT_APPLICABLE` | Grant condition not met |
| Rule for `pending` invoice, verified status is `approved` | `NOT_APPLICABLE` if no separate deny rule exists | Grant condition not met |
| Role cannot be fetched due to PIP error | `INDETERMINATE` | Missing mandatory data; cannot conclude whether condition is true or false |
| Policy engine times out or encounters processing error | `INDETERMINATE` | No reliable evaluation |
| User attempts to access another tenant's resource | `DENY` at this example's tenant boundary | Violates mandatory security condition |

Exact outcomes depend on **how the policy is written and the evaluation algorithm**. A system may write an explicit `DENY` rule for insufficient roles or non-`pending` resources; then the outcome is `DENY` instead of `NOT_APPLICABLE`. Either way, **without a granting rule, access is not permitted**, regardless of internal representation.

## 3. Rule, Policy, and Final Decision Are Three Distinct Levels

An authorization request may be evaluated across multiple rules and multiple policies:

```mermaid
flowchart TD
    A[Request: subject, action, resource, context] --> B[PEP authenticates and loads trusted attributes]
    B --> C[PDP finds policies with matching target]
    C --> D1[Read rule]
    C --> D2[Approve rule]
    C --> D3[Sensitive-action blocking rule]
    D1 --> E[Combine outcomes]
    D2 --> E
    D3 --> E
    E --> F{Final decision}
    F -->|PERMIT| G[PEP proceeds if obligations are met]
    F -->|DENY / NOT_APPLICABLE / INDETERMINATE| H[PEP does not execute action]
```

### Rule Level

The approval rule may return `NOT_APPLICABLE` for a read request. That **does not prevent** a separate read rule from returning `PERMIT` when the actor has view permission.

### Policy Level

A policy contains rules. It needs a **combining algorithm** to decide an outcome from the matching rules. If **all** rules are `NOT_APPLICABLE`, the policy may return `NOT_APPLICABLE`.

### PEP (Policy Enforcement Point) Level

The API, service, or data access layer must translate the PDP outcome into enforcement behavior. Without a **valid final `PERMIT` decision**, the PEP must block the operation. `NOT_APPLICABLE` is **never** a reason to "skip the permission check" and proceed.

Additional responsibilities:

- **PIP (Policy Information Point):** provides identity, roles, memberships, resource state, owner/ACL, and context attributes from trusted sources.
- **PAP (Policy Administration Point):** administers rules/policies and versions, reviews changes, and prevents gaps when adding new actions or endpoints.
- **PDP (Policy Decision Point):** evaluates rules and combines outcomes; returns the effect along with internal explanatory information.

## 4. Deciding When No Rule Matches

Suppose the invoice service has three rules:

| Rule | Matching Condition | Effect If Matched |
| --- | --- | --- |
| `D1` | Invoice has `frozen=true` and approval is requested | `DENY` |
| `D2` | Approver is the invoice creator | `DENY` |
| `P1` | Role `approver` in the right tenant, invoice `pending`, amount within limit | `PERMIT` |

For an `invoice:approve` request, if the user has the `viewer` role, the invoice is not frozen, and it was not created by them:

- D1: `NOT_APPLICABLE` because the invoice is not frozen.
- D2: `NOT_APPLICABLE` because it is not self-approval.
- P1: `NOT_APPLICABLE` because the role is insufficient.
- Combined: `NOT_APPLICABLE` if no other rule applies.
- **Enforcement:** deny approval due to **no `PERMIT`**.

If the invoice is frozen while the role is `approver` and P1 conditions hold, D1 returns `DENY` while P1 returns `PERMIT`. Under **deny-overrides**, the final outcome is `DENY`.

| Rule Outcomes | Combined under Illustrative **Safe Deny-Overrides** | Action |
| --- | --- | --- |
| `NOT_APPLICABLE`, `NOT_APPLICABLE` | `NOT_APPLICABLE` | Block at PEP |
| `NOT_APPLICABLE`, `PERMIT` | `PERMIT` | May execute if no other constraints apply |
| `NOT_APPLICABLE`, `DENY` | `DENY` | Block |
| `PERMIT`, `DENY` | `DENY` | Block |
| `NOT_APPLICABLE`, `INDETERMINATE` | `INDETERMINATE` | Block and log error |
| `PERMIT`, `INDETERMINATE` | `INDETERMINATE` per illustrative design | Block to avoid ignoring errors |
| `DENY`, `INDETERMINATE` | `DENY` per illustrative design | Block |

**Algorithm note:** The table above defines **a simple illustrative combiner**, not every detail of standard XACML algorithms. Some engines further distinguish `INDETERMINATE` types by a rule's potential effect. `permit-overrides`, `first-applicable`, or different error-handling approaches produce different outcomes; choose an explicit algorithm and test conflicts rather than inferring from policy file ordering.

### Why Is "Not Applicable = Allowed" a Dangerous Bug?

Suppose middleware is implemented incorrectly:

```ts
// WRONG: No applicable rule still lets the request continue.
const evaluation = policyEngine.evaluate(request);
if (evaluation.effect === "DENY") return http(403);
return performSensitiveAction(); // NOT_APPLICABLE and INDETERMINATE slip through!
```

When a new endpoint appears that has not yet been added to policies, all old rules return `NOT_APPLICABLE`. The snippet above will allow the endpoint to run. That is a form of **fail-open**.

The correct enforcement condition is **proceed only on a final `PERMIT`**:

```ts
const evaluation = policyEngine.evaluate(request);
if (evaluation.effect !== "PERMIT") {
  auditDecision(evaluation);
  return http(403);
}
return performSensitiveAction();
```

This is pseudocode; during integration, include authentication, evaluation error handling, transaction protection, and permission checks across all relevant call paths. Missing authentication should be handled separately, usually as HTTP `401`.

## 5. Distinguishing `NOT_APPLICABLE` from Tenant and Object Checks

Do not use `NOT_APPLICABLE` to mask a known security violation. In a multi-tenant system:

- An actor may be an `admin` of tenant A yet only a `viewer` in tenant B.
- Invoice `inv-B42` belongs to B; the actor is requesting under tenant A.
- The server must verify **membership in the target tenant** and the **actual tenant of the invoice** before allowing access.

In the illustrative policy, a **tenant mismatch** or invalid membership produces `DENY` at the input guard step. If a business policy scoped solely to tenant A returns `NOT_APPLICABLE` when examining B's resource, the PEP **must still block** when there is no valid `PERMIT` from a policy explicitly designed for B.

Object-level permissions work similarly: a `document:read` rule for document D1 may not apply to document D2. That does not allow reading D2. The **actual ID**, owner, ACL, group membership, and relationship to the specific object must be checked; otherwise, the API risks **BOLA/IDOR** (swapping IDs to view others' data).

Notes on trusted data:

| Input | How to Use It for Decisions |
| --- | --- |
| Verified JWT/session | Identifies the actor; permission claims must have appropriate provenance and freshness |
| `role` or `groups` in request body | Do not trust as permissions; query membership/role bindings from server-managed sources |
| `tenantId` from URL/header | Represents the selected target context; must verify membership and resource tenant |
| `resource.ownerId`, `resource.tenantId` | Load from DB within scope and verify before use |
| Document state, limits, or ACL | Fetch sufficiently fresh data; failure to load must not imply permission |

A rule returning `NOT_APPLICABLE` due to an **out-of-scope action** is normal. However, a **mandatory attribute that cannot be read, has the wrong type, or is untrusted** must never be interpreted as a "false condition" that accidentally skips a `DENY` rule.

## 6. TypeScript Example: Returning `NOT_APPLICABLE` and Combining Safely

The following example builds a PDP for `invoice:approve`. It distinguishes **outside policy scope** from **insufficient permission** and **unable to evaluate due to missing data**. The code is strictly illustrative for policy evaluation: actor and invoice must be authenticated/loaded by the server from trusted sources before passing in.

```ts
type Effect =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type Role = "viewer" | "approver";
type Membership = {
  tenantId: string;
  active: boolean;
  role: Role;
  approvalLimitCents: number;
};
type Subject = {
  id: string;
  active: boolean;
  membershipByTenant: Record<string, Membership | undefined>;
};
type Invoice = {
  type: "invoice";
  id: string;
  tenantId: string;
  status: "draft" | "pending" | "approved";
  createdBy: string;
  amountCents: number;
  frozen: boolean;
};
type PolicyRequest = {
  subject: Subject | null;
  action: string;
  activeTenantId: string;
  resource: Invoice | { type: string } | null;
};
type RuleResult = { effect: Effect; reason: string; rule?: string };
const result = (
  effect: Effect, reason: string, rule?: string
): RuleResult => ({ effect, reason, rule });

function combineDenyOverrides(evaluations: RuleResult[]): RuleResult {
  const explicitDeny = evaluations.find(x => x.effect === "DENY");
  if (explicitDeny) return explicitDeny;

  const unknown = evaluations.find(x => x.effect === "INDETERMINATE");
  if (unknown) return unknown; // Do not let PERMIT override errors.

  const permit = evaluations.find(x => x.effect === "PERMIT");
  if (permit) return permit;

  return result("NOT_APPLICABLE", "NO_MATCHING_RULE");
}

function evaluateInvoiceApprove(req: PolicyRequest): RuleResult {
  // This policy DOES NOT define other actions or resource types.
  if (req.action !== "invoice:approve" ||
      (req.resource !== null && req.resource.type !== "invoice")) {
    return result("NOT_APPLICABLE", "POLICY_TARGET_MISMATCH");
  }

  if (!req.subject) return result("DENY", "NO_AUTHENTICATED_SUBJECT");
  if (typeof req.subject.id !== "string" ||
      req.subject.id.length === 0 ||
      typeof req.subject.active !== "boolean") {
    return result("INDETERMINATE", "INVALID_SUBJECT_ATTRIBUTES");
  }
  if (!req.subject.active) return result("DENY", "INACTIVE_SUBJECT");
  if (!req.resource || req.resource.type !== "invoice") {
    return result("INDETERMINATE", "RESOURCE_MISSING");
  }

  // Runtime data validation; TypeScript types do not protect JSON inputs.
  const invoice = req.resource as Invoice;
  const tenantId = req.activeTenantId;
  if (typeof tenantId !== "string" || tenantId.length === 0 ||
      typeof invoice.id !== "string" || invoice.id.length === 0 ||
      typeof invoice.tenantId !== "string" ||
      typeof invoice.createdBy !== "string" ||
      invoice.createdBy.length === 0 ||
      typeof invoice.frozen !== "boolean" ||
      !Number.isSafeInteger(invoice.amountCents) ||
      invoice.amountCents < 0) {
    return result("INDETERMINATE", "INVALID_RESOURCE_ATTRIBUTES");
  }

  // Tenant boundary is a mandatory check, not skipped as N/A.
  if (invoice.tenantId !== tenantId) {
    return result("DENY", "TENANT_MISMATCH");
  }
  if (!req.subject.membershipByTenant ||
      typeof req.subject.membershipByTenant !== "object") {
    return result("INDETERMINATE", "MEMBERSHIP_DATA_UNAVAILABLE");
  }
  const member = req.subject.membershipByTenant[tenantId];
  if (!member) {
    return result("DENY", "NO_ACTIVE_TENANT_MEMBERSHIP");
  }
  if (typeof member.active !== "boolean" ||
      typeof member.tenantId !== "string") {
    return result("INDETERMINATE", "INVALID_MEMBERSHIP_ATTRIBUTES");
  }
  if (!member.active || member.tenantId !== tenantId) {
    return result("DENY", "NO_ACTIVE_TENANT_MEMBERSHIP");
  }
  if (!Number.isSafeInteger(member.approvalLimitCents) ||
      member.approvalLimitCents < 0 ||
      (member.role !== "viewer" && member.role !== "approver") ||
      !["draft", "pending", "approved"].includes(invoice.status)) {
    return result("INDETERMINATE", "INVALID_POLICY_ATTRIBUTES");
  }

  // Only truly matching rules produce PERMIT/DENY effects.
  const evaluations: RuleResult[] = [
    invoice.frozen
      ? result("DENY", "FROZEN", "D1")
      : result("NOT_APPLICABLE", "NOT_FROZEN", "D1"),
    invoice.createdBy === req.subject.id
      ? result("DENY", "SELF_APPROVAL", "D2")
      : result("NOT_APPLICABLE", "NOT_CREATOR", "D2"),
    member.role === "approver" &&
    invoice.status === "pending" &&
    invoice.amountCents <= member.approvalLimitCents
      ? result("PERMIT", "APPROVER_WITHIN_LIMIT", "P1")
      : result("NOT_APPLICABLE", "ALLOW_CONDITION_NOT_MET", "P1"),
  ];

  return combineDenyOverrides(evaluations);
}

function evaluateSafely(req: PolicyRequest): RuleResult {
  try {
    return evaluateInvoiceApprove(req);
  } catch {
    // Runtime engine/attribute errors must never produce PERMIT.
    return result("INDETERMINATE", "POLICY_EVALUATION_ERROR");
  }
}

function mayExecute(decision: RuleResult): boolean {
  // This is the PEP rule: ONLY accept a final PERMIT.
  return decision.effect === "PERMIT";
}
```

**Limitations of the example:** Returning `NOT_APPLICABLE` when the action/resource type differs from the target allows the **policy selector** to continue evaluating other policies. `mayExecute` itself must receive the **final decision combined across all authoritative policies**, never a single `PERMIT` that ignores remaining `DENY` rules. Limits and amounts use the smallest currency unit (cents in the illustrative variable names) and safe integers; for VND, a consistent integer unit can be used to avoid floating-point errors.

In real systems, add complete schema validation, PIP/PDP error detection, membership validity periods, attribute provenance, and transactional integrity on updates. A service may manage multiple actions, yet every action must still enforce explicit permission constraints, including export, import, background jobs, and internal APIs.

### How Does the PEP Handle the Outcome?

```ts
// Endpoint pseudocode after authentication and loading trusted resources.
const d = evaluateSafely(facts);
auditAuthorizationDecision({
  subjectId: facts.subject?.id,
  action: facts.action,
  resourceId: facts.resource && "id" in facts.resource
    ? facts.resource.id
    : undefined,
  effect: d.effect,
  reason: d.reason,
  rule: d.rule,
});

if (!mayExecute(d)) {
  return http(403);
}

// If writing is needed, re-guard permissions and state at commit time.
return approveInvoiceWithTransactionGuards(facts);
```

For unauthenticated callers, the API should handle `401` before evaluating the PDP. If the resource does not exist or lies outside the tenant scope, the API may return `404` per information-disclosure policy. `NOT_APPLICABLE` is a **policy evaluation concept**, not an HTTP status code.

## 7. Situations That Easily Turn `NOT_APPLICABLE` into a Vulnerability

| Situation | Technical Cause | Prevention |
| --- | --- | --- |
| API only blocks `DENY`, lets everything else pass | `NOT_APPLICABLE` is implicitly treated as allow | PEP executes only if the final decision is `PERMIT` |
| New endpoint lacks a policy | All old rules do not apply | Deny by default; require registering new actions, testing, and review |
| User role does not match, yet no deny rule exists | Grant rule returns `NOT_APPLICABLE` | Block whenever there is no `PERMIT`, even without an explicit deny |
| Policy scoped to tenant A; request targets tenant B | Relying on one policy's target mismatch to skip tenant check | Enforce tenant membership and resource scope at PEP/service |
| Missing group/permission attribute, engine assumes "false" | Data error converted into non-applicable | Distinguish `INDETERMINATE`, fail closed, and alert |
| Policy for `read` reused to evaluate `update` | Wrong action scope | Map each action to its corresponding policy/permission |
| Multiple independent policies return differing outcomes | Arbitrary combiner, one `PERMIT` hides a `DENY` | Define conflict resolution algorithm and test every pair of outcomes |
| Checks only in UI or API gateway | Direct call path via service/worker has no PEP | Centralize enforcement at an unbypassable control point |

Example of object-level access vulnerability (**BOLA/IDOR**): A user has permission to read `document-10`, swaps the request ID to someone else's `document-11`. A rule granting access only to `document-10` may return `NOT_APPLICABLE` for `document-11`. If the API treats that result as "no check needed", the user will read someone else's document.

## 8. Managing Policies and Handling Changes

To minimize policy gaps, each permission needs a clear catalog of actions, resource types, and scopes. Example:

| Action | Resource Type | Scope to Verify | Applicable Policy |
| --- | --- | --- | --- |
| `invoice:read` | `invoice` | Tenant, object permissions, and field visibility | Read policy |
| `invoice:approve` | `invoice` | Tenant, approver role, state, limit, creator | Approval policy |
| `invoice:export` | `invoice` / collection | Tenant, record scope, export permission | Export policy |
| `invoice:cancel` | `invoice` | Tenant, state, and cancel permission | Cancellation policy |

If a new action lacks a corresponding policy, **no matching rule** is a signal to design authorization, not a reason to enable the feature for every logged-in user.

When changing rules:

1. Specify the new **target**: which action, resource type, tenant, or state is covered.
2. Review **coverage**: do cases that used to be `NOT_APPLICABLE` shift to `PERMIT` or `DENY`?
3. Retest **combining** rules when multiple policies exist, especially explicit denies.
4. Release with **policyVersion**, approver, rollback capability, and metrics on `PERMIT`/`DENY`/`NOT_APPLICABLE`/`INDETERMINATE` rates.
5. Refresh permission caches or configurations when policies change, per revocation requirements.

Evaluation logs may include `timestamp`, `requestId`, `subjectId`, `tenantId`, `action`, `resourceType/resourceId`, `policyVersion`, `effect`, `reason`, `matchedRule`, and **execution outcome**. Logging `NOT_APPLICABLE` helps detect new endpoints or mis-targeted rules; logging `INDETERMINATE` separately helps detect broken PIPs/PDPs. Do not store access tokens, passwords, full payloads, or unnecessary sensitive details. Overly specific reason codes about another tenant's data should stay only in protected internal logs.

## 9. Testing `NOT_APPLICABLE` Systematically

Assume the approval policy from section 6. Lan is an active member of tenant A with role `approver`, limit **25 million**, active account. Invoice `inv-A1` belongs to tenant A, created by Minh, value 18 million, `pending`, `frozen=false`. Test each of the following cases:

| Case | Changed Condition | Illustrative Policy PDP Outcome | May PEP Execute? |
| --- | --- | --- | --- |
| 1 | Request `invoice:approve` for `inv-A1` | `PERMIT` | Yes, if conditions still hold on write |
| 2 | Request `invoice:read` (outside target) | `NOT_APPLICABLE` | Not based on this policy; requires final decision from read policy |
| 3 | Resource type `document`, action `invoice:approve` | `NOT_APPLICABLE` | No, unless another valid policy grants permission |
| 4 | Lan's role changed to `viewer`; no other deny rule matches | `NOT_APPLICABLE` | No |
| 5 | Invoice in `approved` state | `NOT_APPLICABLE` if no other deny rule exists | No |
| 6 | Invoice `frozen=true`, P1 conditions still hold | `DENY` | No |
| 7 | Creator changed to Lan, P1 still holds | `DENY` | No |
| 8 | Invoice 35 million, limit only 25 million | `NOT_APPLICABLE` | No |
| 9 | Invoice belongs to B, yet request sets tenant A | `DENY` | No |
| 10 | Tenant A membership revoked | `DENY` | No |
| 11 | Failed to load resource needed for evaluation | `INDETERMINATE` | No |
| 12 | `amountCents` missing or not a valid integer | `INDETERMINATE` | No |
| 13 | PIP fails, cannot determine role/limits | `INDETERMINATE` under proper error handling | No |
| 14 | New undefined action `invoice:force-approve` | `NOT_APPLICABLE` | No |

**Point to test carefully:** in case 2, the `invoice:approve` policy returning `NOT_APPLICABLE` **does not mean** the user is banned from reading across the whole system; a separate `invoice:read` policy may allow it. Nor does it mean reading is allowed if no read policy is found. Only the **final decision** after properly combining policies determines PEP behavior.

Testing levels should include:

- **PDP unit tests:** build minimal datasets for target mismatch, unmatched conditions, explicit deny, missing inputs, errors, and `PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE` combinations.
- **API/DB integration tests:** call APIs with principals holding the same role yet different tenants or object permissions; try swapping IDs in URL, body, GraphQL, and exports; ensure non-`PERMIT` outcomes perform no unauthorized operations.
- **PEP contract tests:** verify that only a final `PERMIT` passes through; simulate `NOT_APPLICABLE`, `INDETERMINATE`, and policy errors to confirm fail closed.
- **Regression tests when adding actions/policies:** new actions are blocked by default before rules exist, and the combining algorithm does not silently change when adding policies.
- **Cache/concurrency checks:** change roles, revoke ACLs, lock invoices between PDP and commit; verify compliance with the application's revocation contract.

Do not write tests that merely assert "the function returns what was coded". Expected tables must derive from business authorization rules, accompanied by verification that real resources are not unauthorizedly read/modified.

## 10. Practice Exercise

Suppose a system has three policies:

- **`P-READ`:** evaluates only `document:read`; returns `PERMIT` when the user has a document read ACL, otherwise `NOT_APPLICABLE`.
- **`P-UPDATE`:** evaluates only `document:update`; returns `PERMIT` when the user is an editor in the right tenant and allowed to edit unlocked documents, otherwise `NOT_APPLICABLE`.
- **`P-BLOCK`:** returns `DENY` when the document is locked and the action is `document:update`; returns `NOT_APPLICABLE` in all other cases.

Using the deny-overrides combining algorithm from section 4 and deny by default at the PEP, determine the final outcome:

1. A user with a read ACL calls `document:read` on an active document.
2. A user with a read ACL but no update permission calls `document:update`.
3. An editor with update permission calls `document:update` on a locked document.
4. A request calls `document:archive` when no policy exists yet for this action.
5. One policy returns `PERMIT` while another PIP reports `INDETERMINATE` due to a mandatory attribute error.
6. A user in tenant A tries to read a tenant B document without cross-tenant sharing permission.

**Reference Answers:**

| Question | Outcome | Explanation |
| --- | --- | --- |
| 1 | `PERMIT` | `P-READ` matches; remaining policies do not apply |
| 2 | `NOT_APPLICABLE` → block | No policy grants `update`; `read` permission does not substitute |
| 3 | `DENY` | `P-BLOCK` denies and overrides `PERMIT` from `P-UPDATE` |
| 4 | `NOT_APPLICABLE` → block | New action has no policy; default deny applies at PEP |
| 5 | `INDETERMINATE` → block under illustrative combiner | Do not use `PERMIT` to hide a mandatory attribute error |
| 6 | `DENY` at tenant boundary; block | Do not use `NOT_APPLICABLE` to skip tenant/object checks |

## 11. Key Takeaway

**`NOT_APPLICABLE` means "this policy does not issue a decision for the request", not "allowed".** Distinguishing it from `DENY` and `INDETERMINATE` enables systems to combine rules accurately, explain causes, and detect policy gaps. Effective authorization requires trusted **subject/action/resource/context** data, RBAC/ABAC/ACL permissions bound to the right tenant and object, a clearly published combining algorithm, and a PEP that **always executes only when there is a final `PERMIT` decision**. When no rule matches, data is missing, or a policy fails, sensitive actions must be blocked and logged for auditing.
