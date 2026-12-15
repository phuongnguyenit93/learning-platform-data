# Policy Explanation: Explaining Authorization Decisions

## Learning Objectives

After this lesson, learners can:

1. Explain what **policy explanation** is and why an `ALLOW` or `DENY` decision needs explanation.
2. Distinguish **matching rules**, **facts used for evaluation**, **denial reasons**, **evaluation errors**, and **server-side enforcement outcomes**.
3. Design explanations traceable by **subject, action, resource, and context**, aligned with RBAC, ABAC, object-level ACLs, and tenants.
4. Produce structured explanations bound to policy version and evidence, controlling what is shown to end users, administrators, and audit systems.
5. Test consistency across authorization decisions, explanation reasons, request-time context, and enforcement-point behavior.

## 1. What Is Policy Explanation?

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, **authentication** answers "who is the subject?", while **authorization** answers "may that subject perform this action on this resource in the current context?". A policy evaluator (Policy Decision Point, **PDP**) can return `ALLOW` or `DENY`. **Policy explanation** clarifies **why** the evaluator reached that outcome.

For example, user `alice` with role `billing.viewer` in tenant A tries to download an invoice from tenant B. Looking only at `403 Forbidden` or a `DENY` log line, support cannot tell whether the denial happened because of a missing role, wrong tenant, locked invoice, or policy error. A good explanation can identify:

- Actual decision: `DENY`.
- Applicable rule: `invoice.read.same-tenant`, requiring reader and invoice to belong to the same tenant.
- Facts checked: subject belongs to tenant A; invoice belongs to tenant B (server-verified data).
- Unsatisfied condition: tenant boundary.
- Active policy and data at evaluation time: `billing.invoice-access@v5`, corresponding membership/resource version or snapshot.
- Enforcement point: API denied access and returned no invoice content.

However, **this is an internal explanation**. A direct response to an unauthorized caller may only need to say "Access denied" or return `404` under a resource-existence concealment policy; never expose another party's tenant, owner, or confidential roles.

| Concept | Question Answered | Example |
|---|---|---|
| Decision | Is it permitted? | `DENY` |
| Explanation | Which rules and facts led to the outcome? | "Role valid, but resource belongs to another tenant" |
| Policy trace | How were rules/expressions evaluated? | `rule_id`, order, condition outcomes |
| Audit record | Can we prove what happened? | Timestamp, request ID, policy version, decision, enforcement |
| User-facing message | What is the caller allowed to know? | "You cannot access this resource" |

**The goal of explanation** is to support troubleshooting permission bugs, policy reviews, audits, regression tests, and legitimate support inquiries. It is never a "guess" reconstructed from HTTP status codes or application logs after the PDP has finished.

## 2. Components of a Trustworthy Explanation

A structured explanation record typically needs these groups of information:

| Group | Example Fields | Purpose |
|---|---|---|
| Request identity | `request_id`, `subject_id`, `action` | Links to the processed request |
| Object and scope | `resource_type`, protected ID, `tenant_id` | Identifies decision scope |
| Decision | `decision`, `effect`, `reason_codes` | Official outcome and reasons |
| Rule source | `policy_id`, `policy_revision`, `matched_rule_ids` | Traces applied policies |
| Evaluation facts | List of attributes and provenance/versions | Reconstructs point-in-time context |
| Data trustworthiness | Were required claims/ACLs/attributes complete? | Separates missing permissions from missing data |
| Enforcement | `enforcement_result`, PEP point, side effects | Verifies API/worker actually blocked |
| Timing and cache | `evaluated_at`, grant version, cache hit/version | Investigates stale decisions after permission changes |

Example of a **simulated internal record**, containing no tokens or invoice contents:

```json
{
  "request_id": "req-84d2",
  "evaluated_at": "2026-11-28T08:30:00Z",
  "subject_id": "user-42",
  "action": "invoice.read",
  "resource_type": "invoice",
  "resource_ref": "invoice-opaque-218",
  "decision": "DENY",
  "reason_codes": ["TENANT_MISMATCH"],
  "matched_rule_ids": [],
  "evaluated_rule_ids": ["invoice.read.same-tenant"],
  "policy_id": "billing.invoice-access",
  "policy_revision": "v5",
  "facts": {
    "subject_tenant": "tenant-a",
    "resource_tenant": "tenant-b",
    "role_check": "PASS"
  },
  "enforcement_result": "REJECTED"
}
```

This is an **illustrative schema**, not a mandatory format of any policy language. In practice, you do not need to log every `facts` field; retain only minimal facts consistent with log access permissions and data protection policies.

### Fact Sources Must Be Trustworthy

Explanations become wrong if built on untrusted facts:

- `subject` and tenant membership must be verified by identity/entitlement systems, not taken solely from client-sent request fields.
- `resource.owner_id`, `resource.tenant_id`, and object state must come from server data or authoritative sources.
- Roles, ACLs, grants, ABAC attributes, and policies can change between requests. Explaining a **past** decision must rely on facts and policies **from that moment**; never recompute using today's data and claim "this was the original reason."
- When caching is used, attach versions/validity timestamps. A cached `ALLOW` from v3 cannot be explained as a fresh v5 decision.

## 3. Properly Interpreting ALLOW, DENY, and Evaluation Errors

**A DENY decision does not necessarily imply an explicit DENY rule.** Many policies use **default deny**: when no ALLOW rule matches, the result is DENY. Additionally, some engines produce outcomes like **not applicable** or **indeterminate**; applications can translate those into PEP denials per error policy.

| Case | Mechanism | Accurate Explanation |
|---|---|---|
| ALLOW rule matches | Granting conditions are all true | `ALLOW_MATCHED_RULE` with rule ID and facts |
| No ALLOW rule matches | Default deny | `NO_APPLICABLE_ALLOW`; never fabricate a "matched deny rule" |
| Explicit DENY rule | Explicit deny takes effect per combining algorithm | `EXPLICIT_DENY` and rule ID |
| Missing required attribute | Cannot fully evaluate conditions | `MISSING_ATTRIBUTE` or indeterminate outcome per engine |
| Engine/PIP error | Timeout, policy parse/load error, unable to fetch facts | `EVALUATION_ERROR`; PEP follows fail policy |
| Token/session invalid | Authentication/session check failed | `INVALID_CREDENTIAL` or `SESSION_REVOKED`; do not disguise as missing role |
| PDP ALLOW yet PEP blocks | PEP has extra checks or execution failed | Must log PDP decision and enforcement result as two distinct facts |

When a system uses combining rules like **deny-overrides**, a matching ALLOW rule does not imply ALLOW if a higher-precedence DENY rule also exists. Conversely, under **first-applicable**, ordering can decide the outcome. Explanations must follow the **actual semantics of the policy engine** and configured combining algorithm.

**Critical for security:** if the evaluator cannot produce a trustworthy decision, the PEP must have specified failure behavior; for sensitive resources, that is usually a safe denial. Never return `ALLOW` just because the explanation pipeline errored.

## 4. Reading Explanations Across Authorization Models

### RBAC: What Permissions Did the Role Provide?

With role-based access control (RBAC), the explanation path is typically:

```text
subject=user-42
  -> membership: role=billing.viewer (tenant-a)
  -> role permission: invoice.read
  -> action requested: invoice.read
  -> check tenant/resource constraints
  -> ALLOW or DENY
```

Do not log merely "user is admin"; capture **in which scope the role was assigned**, which action it implies, whether direct permissions apply, and which tenant permits using the role. Permissions inherited via groups or role hierarchies should trace the inheritance path.

### ABAC: Which Attributes and Conditions Decided?

With attribute-based access control (ABAC), reasons depend on context, such as `resource.classification == "internal"`, `subject.department == "finance"`, `request.time < grant.valid_until`. Explanations should cite **the deciding conditions and attribute provenance**, avoiding generic messages like "policy denied."

If a grant has expired today, today's state cannot explain a valid ALLOW decision from yesterday. You need snapshots or references to historical fact versions.

### ACLs and Object-Level Permissions

A user might read `doc-17` because it was shared directly, yet be denied `doc-18` despite the same role. Explanations should identify `resource_id`, the ACL entry or ownership relation, scope, and grant timestamp—not merely a generic role.

### Multi-Tenant Boundaries

For tenants, outcomes must reflect verified tenant membership and the resource's **actual tenant**. When cross-tenant support access exists, explanations should capture the valid exception: who approved it, action/resource scope, target tenant, expiration, and status. Never treat a "support role" as a blank check across all tenants.

```mermaid
flowchart TD
    A["Authenticated request"] --> B["Load trusted subject, action, resource, and context"]
    B --> C["Verify token / session / membership"]
    C --> D["Evaluate versioned policy"]
    D --> E["Decision + rule/fact references"]
    E --> F["PEP blocks or allows"]
    F --> G["Audit explanation by request ID"]
    G --> H["Display reason per viewer's permissions"]
```

This flow emphasizes: **a single evaluation must be the source of truth for both enforcement and explanation**. Splitting off a separate "explain" function that guesses afterward from a changing database can generate explanations contradicting the decision actually enforced.

## 5. Policy Language Example and Reading Decisions

The example below uses **Rego v1** to describe invoice-reading rights in a multi-tenant SaaS. The `billing.viewer` role may read invoices in the same tenant only when the account is authenticated and active.

```rego
package billing.authz

import rego.v1

default allow := false

allow if {
    input.subject.authenticated == true
    input.subject.active == true
    input.action == "invoice.read"
    input.resource.type == "invoice"
    is_string(input.subject.tenant_id)
    input.subject.tenant_id != ""
    input.subject.tenant_id == input.resource.tenant_id
    "billing.viewer" in input.subject.roles
}
```

Example input constructed by the **server**, rejecting client-claimed tenants or roles:

```json
{
  "subject": {
    "id": "user-42",
    "authenticated": true,
    "active": true,
    "tenant_id": "tenant-a",
    "roles": ["billing.viewer"]
  },
  "action": "invoice.read",
  "resource": {
    "id": "invoice-218",
    "type": "invoice",
    "tenant_id": "tenant-b"
  }
}
```

In this case, the `allow` rule **does not match** because the tenants differ. `allow` evaluates to `false` due to `default allow := false`. To explain accurately, record `TENANT_MISMATCH` from the relevant condition; never log that an "explicit DENY rule" matched, because this policy **defines no** explicit DENY rule.

| Input Facts | Rule Satisfied? | Decision | Internal Reason Displayable |
|---|---|---|---|
| Tenant A viewer, reads tenant A invoice, active account | Yes | ALLOW | `MATCHED_INVOICE_READ` |
| Tenant A viewer, reads tenant B invoice | No | DENY | `TENANT_MISMATCH` |
| Tenant A user without viewer role, reads invoice A | No | DENY | `ROLE_NOT_GRANTED` |
| Disabled viewer A, reads invoice A | No | DENY | `SUBJECT_INACTIVE` |
| Viewer A, resource missing tenant | No | DENY | `MISSING_RESOURCE_TENANT` |
| Viewer A, action `invoice.export` | No | DENY | `ACTION_NOT_GRANTED` |

**Note on semantics:** reason codes in the final column are an **application convention**; they do not magically appear from evaluating a Rego snippet that returns only a Boolean. To produce structured reasons, the system must design an explanation path genuinely tied to that evaluation—for instance, policy outputs returning both decision and reason codes, or normalized traces from the same evaluation pass. Never derive reason codes via duplicated logic without testing consistency.

### Multiple Failing Conditions at Once

Suppose an account is simultaneously locked, accessing another tenant, and missing the required role. At least three conditions fail. The explanation design must specify:

- **All reasons:** useful for privileged audits and debugging, though potentially sensitive.
- **Prioritized reason:** e.g., `SUBJECT_INACTIVE` returned first, avoiding leaking other details when the session is already locked.
- **Generic reason:** appropriate for public APIs, e.g., `ACCESS_DENIED`.

No universal priority order applies across all engines. Ordering must align with policy semantics and information-disclosure rules, especially when outcomes involve explicit denies, deny-overrides, or prioritized conditional logic.

## 6. Generating Explanations Without Diverging from Decisions

The implementation flow should treat evaluation output as a **single object** containing the decision, applicable rules, and explanation references; the PEP enforces using that exact decision.

TypeScript example as **design pseudocode**; `policyEngine.evaluateWithExplanation` and `loadTrustedAttributes` are project adapters, not standard Rego/OPA APIs:

```ts
type Effect = "ALLOW" | "DENY" | "INDETERMINATE";

type EngineDecision = {
  effect: Effect;
  reasonCodes: string[];
  matchedRuleIds: string[];
  policyId: string;
  policyRevision: string;
  factsRevision?: string;
};

async function handleInvoiceRead(request: Request) {
  // Verify identity and load resource/permissions from trusted server sources.
  const input = await loadTrustedAttributes(request);

  // Decision + explanation originate from the exact same evaluation.
  const evaluation: EngineDecision =
    await policyEngine.evaluateWithExplanation(input);

  await auditRecorder.record({
    requestId: request.id,
    subjectId: input.subject.id,
    action: "invoice.read",
    resourceRef: input.resource.auditRef,
    effect: evaluation.effect,
    reasonCodes: evaluation.reasonCodes,
    matchedRuleIds: evaluation.matchedRuleIds,
    policyRevision: evaluation.policyRevision,
    factsRevision: evaluation.factsRevision,
  });

  // Never fetch resource content before ALLOW.
  if (evaluation.effect !== "ALLOW") {
    // Public response must not reflect internal reasons.
    throw new AccessDeniedError("Access denied");
  }

  return invoiceRepository.getAuthorizedContent(input.resource.id);
}
```

Because extra business checks or execution errors can still occur at the PEP, real systems must also record the **enforcement outcome** after the response or side effect completes—not solely the PDP's prediction. The snippet above focuses on avoiding generating decisions and explanations from **two separate copies of logic**.

If a policy tool supports only Booleans, you can:

1. Split conditions into sub-rules with stable codes and design explanatory policy outputs; test every branch.
2. Collect evaluation traces in a privileged environment and normalize them into rule/condition-linked evidence; never dump raw traces to clients.
3. Compile rules/decision tables from a single source into a unified evaluator and explainer to avoid manual condition duplication.

Each approach must verify that `reason_codes` describe the **conditions that actually determined the result**. A `TENANT_MISMATCH` log emitted by querying tenant state **after** PDP evaluation might be true at log time yet false for the original request.

### A Good Explanation Must Be Stable Enough to Audit

Prefer **reason codes and rule IDs** over hard-coded prose:

```json
{
  "effect": "DENY",
  "reason_codes": ["TENANT_MISMATCH"],
  "matched_rule_ids": [],
  "evaluated_rule_ids": ["invoice.read.same-tenant"],
  "policy_revision": "v5"
}
```

In this schema, `matched_rule_ids` is empty when no ALLOW rule matched, while `evaluated_rule_ids` indicates which rules were inspected. The two fields have different meanings; never conflate "evaluated rule" with "matched rule." Whether to log `evaluated_rule_ids` depends on engine capabilities and audit requirements.

Codes like `TENANT_MISMATCH` can be localized in appropriate UI layers, but their meanings must not shift across versions without compatibility tracking.

## 7. Information Security in Policy Explanations

Overly detailed explanations can become a **data-leakage channel**. For example, "Invoice INV-993 belongs to company X and owner Y; you lack permission" inadvertently reveals the invoice's existence, customer, and owner to an outsider.

| Audience | Appropriate Detail Level | Example |
|---|---|---|
| End user | Generic message, revealing nothing about unauthorized resources | "Access denied" |
| Resource manager | Error codes and remediation within the scope they manage | "You need the exporter role for the selected tenant" |
| Authorized support team | Reason code, policy ID, request ID, necessary scope | "Request req-84d2: TENANT_MISMATCH" |
| Security / audit | Snapshot or evidence reference, policy revision, enforcement state | Data matching access permissions and retention policy |
| Authorized policy developer | Trace/debug with log restrictions and redaction | Rule IDs and relevant conditions |

For APIs, choose consistent response codes:

- `401` when unauthenticated or token/session is invalid; never disguise as a missing role.
- `403` when identity is valid yet policy forbids the action.
- `404` may be used under a resource-existence concealment policy, provided response bodies and timing do not leak.
- `5xx` for infrastructure/evaluation errors that cannot complete per contract, while the PEP **never grants access** merely because the engine failed.

Never return raw evaluation traces, JWT contents, confidential role lists, another user's ACLs, tenant names, or tokens in responses. Never write access tokens, refresh tokens, session secrets, or unnecessary personal data into audit logs. Enforce read access controls on explanations, scrub/redact sensitive facts, and restrict queries and retention per policy.

### "Why Not?" vs. "What Would Permit?"

Users may ask "Why couldn't I do this?" or "What permissions do I need?". These two questions are different:

- **Why not:** explains unsatisfied conditions in the **request that occurred**, under that exact request's policy version and facts.
- **What would permit:** simulates changes to roles/attributes/resources/context, often called **counterfactual** or **what-if**. This is a hypothetical evaluation, not a newly granted permission.

For instance, "adding the exporter role will allow this" may still be wrong if the tenant condition fails or the invoice is unapproved. A what-if tool must evaluate the **entire policy**, including explicit denies and other conditions, before suggesting a valid access-request workflow. Never provide hints for bypassing policies or reveal resource existence to unauthorized users.

## 8. Caching, Policy Versions, and Explaining Past Decisions

Explanation is part of the authorization decision lifecycle. When caching is involved:

```text
10:00:00  Policy v4 + membership m12 -> ALLOW(invoice.read)
10:03:00  User loses permission / policy moves to v5
10:03:05  API reuses cached v4 ALLOW (stale)
10:03:06  Explainer queries v5, logs "DENY due to missing role"
```

At 10:03:05, **the server actually ALLOWED**, yet the post-hoc explanation computed from v5 claims **DENY**: this is a severe contradiction. For accurate investigations, records must bind to the result **actually enforced at the PEP**, actual policy revision, fact source version, and cache provenance. Never fabricate a log "matching the new policy" to hide an old decision.

With decision caching, cache **both the decision and explanation metadata** tagged with revision/epoch, and invalidate whenever rules, grants, ACLs, tenants, or relevant context change. For time-dependent attributes, never cache ALLOW past `valid_until`. Sensitive privilege-restricting changes generally require tight propagation bounds or online freshness checks.

In multi-instance deployments, log `instance_id`, `policy_revision`, and `cache_hit` (if applicable) to detect node A running v5 while node B still serves v4. A registry update timestamp does not prove every PEP already blocks revoked access; test the actual runtime path.

## 9. Testing Policy Explanations

Tests must verify that **decision, reason, and enforcement** form a consistent triad. For each case, prepare authoritative facts, invoke the policy and live API, and compare expected outcomes and enforcement logs.

| ID | Scenario | Expected Decision | Minimum Explanation |
|---|---|---|---|
| PE-01 | Viewer reads same-tenant invoice | ALLOW | Matching grant rule, right policy version |
| PE-02 | Viewer reads different-tenant invoice | DENY | Internal `TENANT_MISMATCH` code; tenant not exposed to client |
| PE-03 | User lacks viewer role | DENY | Appropriate `ROLE_NOT_GRANTED` or `NO_APPLICABLE_ALLOW` |
| PE-04 | Revoked session | Rejected | Distinguishes auth/session failure from authorization failure |
| PE-05 | Resource tenant attribute missing | DENY or indeterminate handled safely | `MISSING_ATTRIBUTE`; two empty tenants never match |
| PE-06 | Both ALLOW and explicit DENY match under deny-overrides | DENY | Logs effective DENY rule; never reports only ALLOW |
| PE-07 | ACL valid for object A, invalid for object B | ALLOW for A, DENY for B | Explains by specific resource/ACL |
| PE-08 | ABAC or policy changes over time | Follows active snapshot | Revision/facts match request timestamp |
| PE-09 | New policy revokes permission while stale ALLOW cached | Must DENY after effective cutoff | Never logs DENY reason for a request that actually ALLOWED |
| PE-10 | PDP timeout or attribute error | No access granted per fail policy | Reason `EVALUATION_ERROR`, distinct from no-match |
| PE-11 | Out-of-tenant user calls API | DENY/404 per policy | Response reveals no resource/tenant; internal log sufficient to investigate |
| PE-12 | PDP ALLOWs yet PEP misses check or returns data early | Security test FAILS | Audit reflects both decision and enforcement, with zero unauthorized side effects |

Conceptual test example in TypeScript/Vitest (`fixture`, `api`, and `audit` adapters are project-specific):

```ts
import { expect, it } from "vitest";

it("DENYs cross-tenant and accurately explains the enforced decision", async () => {
  const { viewer, invoiceB } = await fixture.viewerFromAInvoiceFromB();

  const response = await api.readInvoice(viewer, invoiceB.id);
  expect([403, 404]).toContain(response.status);
  expect(response.body).not.toContain(invoiceB.privateContent);

  const event = await audit.byRequestId(response.requestId);
  expect(event.decision).toBe("DENY");
  expect(event.reasonCodes).toContain("TENANT_MISMATCH");
  expect(event.policyRevision).toBe(await fixture.activePolicyRevision());
  expect(event.enforcementResult).toBe("REJECTED");

  // Public response must not disclose internal reason or tenant B.
  expect(response.body).not.toContain("TENANT_MISMATCH");
  expect(response.body).not.toContain(invoiceB.tenantId);
});
```

Another test must warm the cache with ALLOW, then revoke the role or update the policy, and verify all replicas **past the effective cutoff**. If the response still ALLOWs, the log must faithfully record the old ALLOW and old policy/cache version as investigative evidence—never recompute and claim DENY as if access were blocked.

### Quality Criteria for Explanations

1. **Consistent with decision:** reasons reflect the logic and facts actually used, including rule precedence.
2. **Reproducible:** links request, policy revision, grant/ACL/context, and timestamp.
3. **Actionable:** distinguishes missing role, wrong tenant, expiration, missing facts, and engine errors.
4. **Safe to disclose:** viewers see only what they are authorized to know; no resource data leaks.
5. **Tested:** covers ALLOW, DENY, errors, multiple rules, stale caches, tenant/object boundaries, and side effects.

## 10. Hands-on Exercise: "I Have the Role, Yet Was Denied"

In a multi-tenant document management system, user `linh` has the `document.editor` role in tenant `alpha`. Linh sends a request to update `doc-17`. The audit records:

```json
{
  "request_id": "req-772",
  "action": "document.update",
  "subject_tenant": "alpha",
  "resource_tenant": "beta",
  "subject_roles": ["document.editor"],
  "resource_locked": true,
  "decision": "DENY",
  "policy_revision": "v8"
}
```

Policy v8 permits updates when the subject holds the editor role **in the document's tenant** and the document is unlocked; the policy uses default deny. The user asks: "I have the editor role—why am I blocked?".

**Tasks:**

1. Identify at least two unsatisfied conditions and explain why the role alone is insufficient.
2. Write a structured explanation for the audit log, including the exact policy revision and request ID.
3. Write a safe response to the user when they are not permitted to know which tenant owns the document.
4. If the next day the document is moved to tenant `alpha` and unlocked, can the next day's facts explain `req-772`? Why or why not?

**Reference answers:**

- There are two internal reasons: `TENANT_MISMATCH` and `RESOURCE_LOCKED`. Role-granted rights remain constrained by tenant and resource state.
- The record includes `request_id=req-772`, `decision=DENY`, `policy_revision=v8`, `reason_codes=[TENANT_MISMATCH, RESOURCE_LOCKED]`, attribute sources, timestamp, and PEP outcome. If policy defines reason precedence, store them in that designed order.
- The user response need only say "You do not have permission to edit this document" or return `404` if policy hides existence; never disclose tenant `beta` or the lock state without permission.
- **No.** Next-day facts describe a different context. Reconstructing `req-772` requires the snapshot or fact versions active when the request occurred.

## 11. Production Implementation Checklist

- Define policy semantics (default deny, explicit deny, rule combining, error/not-applicable handling).
- Produce decision outputs and reason codes from **a single evaluation pass**; avoid two diverging copies of logic.
- Source subject, action, resource, and context from trusted providers; bind policy and fact revisions where needed.
- Ensure RBAC, ABAC, ACLs, tenants, and tokens/sessions are checked within the right scopes.
- Disclose explanation details strictly according to viewer permissions; keep public responses minimal and leak-free.
- Record both PDP decision **and** PEP enforcement, including side effects; include request ID and timestamp in audits.
- Test missing facts, rule conflicts, stale permissions, rollbacks, caches, multi-instance rollouts, and PDP errors.

**Key takeaway:** A useful policy explanation must **match the enforced decision**, **rely on the policy and facts active at request time**, **be traceable**, and **never disclose unauthorized information**. A plausible-sounding explanation means nothing if the server still grants unauthorized access or the log reports a decision different from what actually occurred.
