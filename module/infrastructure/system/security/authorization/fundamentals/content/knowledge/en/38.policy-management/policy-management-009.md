# Policy conflict (supplement 2): Handling authorization policy conflicts

In real-world authorization systems, a single request may simultaneously fall under multiple policies: RBAC roles granting operation rights, ABAC rules restricting by attributes, per-object ACLs, tenant governance policies, and platform-wide security constraints. **Policy conflict** arises when applicable rules yield incompatible outcomes or enforcement requirements.

For example, a user holding the `project_editor` role should be allowed to edit project documents; however, the document is classified `confidential`, and a security policy forbids edits by users lacking sufficient verification levels. If the system simply takes the first permitting rule, the operation executes erroneously. If it arbitrarily picks whichever rule returns first from storage, behavior can silently change after a deployment.

This **Policy conflict (supplement 2)** lesson belongs to the **Policy management** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Its scope links decision evaluation across **subject – action – resource – context**, differences between authentication and authorization, RBAC, ABAC, object/tenant permissions, server-side enforcement, policy management, auditing, and access vulnerability testing.

**Core principle:** conflicts must be resolved via a **pre-designed, explicit, testable, and auditable combining rule**—never by accidental ordering, code line placement, role names, or client-declared inputs.

## Learning objectives

After this lesson, learners can:

1. Distinguish true `Permit/Deny` conflicts from `NotApplicable`, `Indeterminate`, and conflicting attached obligations.
2. Design precedence hierarchies and policy-combining algorithms aligned with tenant, role, ACL, and ABAC boundaries.
3. Implement server-side authorization checks using trusted data, default-deny results, and auditable explanations.
4. Detect conflicts prior to policy release, manage version transitions, and avoid decisions based on stale caches.
5. Write test matrices covering unauthorized grants, privilege escalation, and cross-tenant discrepancies.

## 1. When does a policy conflict occur?

An authorization request can be represented as:

```text
Request = (
  subject,
  action,
  resource,
  context
)

subject:  user:u_42
action:   document:update
resource: document:doc_17, tenant=t_acme, project=p_9
context:  MFA=verified, clearance=standard, time=10:30Z
```

A policy typically includes an **applicability target**, **conditions**, an **effect**, and optionally **obligations/enforcement conditions**. The policy engine evaluates each matching rule, and a **combining algorithm** produces the combined decision.

| Rule evaluation outcome | Meaning | Implication |
| --- | --- | --- |
| `Permit` | Rule applies and permits | Insufficient for API allowance if a blocking rule or unmet obligation exists |
| `Deny` | Rule applies and denies | Can block the request depending on the combining algorithm |
| `NotApplicable` | Rule does not apply to the request | Must never be interpreted as `Permit` |
| `Indeterminate` | Cannot evaluate reliably (e.g., attribute-source error, invalid policy) | Must be handled intentionally; safe behavior is denying execution and reporting an appropriate error |

Distinguish three situations:

- **Effect conflict:** rule P1 yields `Permit` while rule P2 yields `Deny` on the same request.
- **Obligation conflict:** two rules both yield `Permit`, yet one requires masking fields while another requires returning unmasked originals; or two enforcement constraints cannot both be satisfied simultaneously.
- **Indeterminate:** a rule's condition cannot be evaluated due to missing subject attributes or PDP failure. This is an evaluation error, never an implicit `Permit`.

Having two roles does not automatically create a conflict. For instance, `viewer` granting `document:read` and `editor` granting `document:update` coexist cleanly. Conflict arises only when rules affect the same request yet yield effects or obligations incompatible under the defined policy model.

### 1.1. Example combining RBAC, ABAC, and ACL

A SaaS document application has these policies:

| ID | Applicability scope | Decision |
| --- | --- | --- |
| `RBAC-EDITOR` | User holds `project_editor` in the document's project, action `document:update` | `Permit` |
| `ABAC-LOCKED` | Document has `status=locked`, action `document:update` | `Deny` |
| `ABAC-CLASSIFICATION` | Document `classification=confidential` and user lacks sufficient clearance | `Deny` |
| `ACL-OWNER` | User owns the document in `draft` status, action `document:update` | `Permit` |
| `TENANT-BOUNDARY` | User does not belong to the document's trusted tenant and lacks an authorized cross-tenant relation | `Deny` |

User `u_42` holds `project_editor` in `p_9` and wants to edit `doc_17`, which is `locked`. Outcome:

```text
RBAC-EDITOR     -> Permit
ABAC-LOCKED     -> Deny
ACL-OWNER       -> NotApplicable
TENANT-BOUNDARY -> NotApplicable (same tenant)

Combined result under Deny-overrides: Deny
```

RBAC-granted permission is only one permitting signal. ABAC conditions or tenant boundaries can impose additional restrictions; roles should never override all other policies.

## 2. Why are policy conflicts hard in large systems?

### 2.1. Permissions originate from many sources

A subject can receive rights directly, inherit them from groups, tenant roles, project roles, or object-specific ACLs. Simultaneously, system security restricts certain actions by environment, classification, or risk score.

```mermaid
flowchart TD
    A[Request subject/action/resource/context] --> B[Verify session and trusted tenant]
    B --> C[Gather attributes and consistent policy version]
    C --> D[Evaluate RBAC]
    C --> E[Evaluate ABAC]
    C --> F[Evaluate ACL and scoped roles]
    C --> G[Evaluate platform-wide guardrails]
    D --> H[Combine decisions with explanation]
    E --> H
    F --> H
    G --> H
    H --> I{Permit and obligations satisfiable?}
    I -- Yes --> J[PEP enforces permission on server]
    I -- No --> K[Deny or report evaluation error]
```

Specifically in multi-tenant systems, a tenant's policies **must never automatically relax** platform guardrails or grant access to another tenant's resources. Establish explicit precedence boundaries so a tenant cannot write a `Permit` rule that disables tenant-isolation checks.

### 2.2. One event can change many decisions

Adding a user to `project_editor`, changing a document's owner, updating policies, or adding permissions to a role can change outcomes for the same request even when subject ID and action stay constant. If results are cached without tracking role, policy, ACL, and object-state revisions, the system can retain stale `ALLOW`s after changes.

### 2.3. Ordering and specificity do not automatically confer precedence

A `document:read` rule targeting a specific document might look "more specific" than a tenant-wide rule. Yet **more specific rules do not win by default**. For instance, an organization-wide prohibition on accessing legally held data must always hold, even if the document's ACL states `Permit`. Precedence must be part of the approved and tested policy contract.

## 3. Decision-combining algorithms

A **Policy Decision Point (PDP)** may emit individual decisions per rule. The **Policy Enforcement Point (PEP)** at the API/service executes only the final decision after applying the combining algorithm and obligations.

### 3.1. Deny-overrides

Across applicable rules in a predefined policy set:

- Any `Deny`: combined decision is `Deny`.
- No `Deny`, yet an `Indeterminate` error exists: unless all relevant guardrails can be proven satisfied, handle **fail closed**.
- No `Deny`/error and at least one `Permit`: can yield `Permit` if obligations are consistent and enforceable.
- No rule permits: default `Deny`.

This is a **conservative variant** of deny-overrides where `Indeterminate` also blocks execution; standard policy engines like XACML define finer `Indeterminate` flavors and handling rules. Never confuse an illustrative algorithm with the full semantics of a specific standard.

Suited to systems prioritizing security prohibitions—such as tenant boundaries, classification restrictions, and locked resources. Downside: overly broad `Deny` rules can block legitimate permissions; monitor conflicts and inspect rule scopes.

### 3.2. Permit-overrides

If **any** applicable rule returns `Permit`, the combined outcome is `Permit` (under the simple definition), unless mandatory guardrails are enforced in a separate higher-priority layer. This fits additive grant sources where no security-critical deny rules reside in the same set. **Never use global permit-overrides** if a role's `Permit` could override tenant bans or ABAC conditions.

### 3.3. First-applicable

Evaluates in a **declared fixed order**; returns the outcome of the first rule that actually applies. Useful for sequential rules, yet brittle if ordering shifts during refactors or DB queries missing `ORDER BY`. `NotApplicable` does not stop evaluation; `Indeterminate` handling must be explicitly specified.

### 3.4. Priority-based combining

Each rule carries an administered priority, e.g.:

```text
Priority 1000: Platform tenant boundary, legal hold, emergency security
Priority  700: Tenant security restriction
Priority  500: Resource-specific restriction
Priority  300: Role/ACL grant
Priority  100: General default
```

This is solely an **illustrative priority design**, not a universal standard. Operational policy must define tie-breaking when equal-priority rules conflict (e.g., `Deny` wins, or fail closed and alert on conflict), plus who may create/edit rules at each tier. Tenant admins must never edit platform guardrail priorities.

### 3.5. Only-one-applicable

Requires at most one rule to apply; if multiple rules apply, the system treats it as an invalid configuration, denies, and alerts. Appropriate for policy domains designed to be **mutually exclusive**, yet unsuitable when RBAC, ABAC, and ACL rules must compose simultaneously.

| Algorithm | Rule when `Permit` and `Deny` coexist | Caveat |
| --- | --- | --- |
| Deny-overrides | `Deny` wins | Great for security guardrails; avoid overly broad denies |
| Permit-overrides | `Permit` wins within combinable set | Dangerous if mixed with hard-denies |
| First-applicable | Depends on defined order | Order must stay fixed and errors handled |
| Priority-based | Highest-priority rule wins | Tie-break rules and priority-edit permissions must be explicit |
| Only-one-applicable | Errors if multiple rules apply | Fits only intentionally disjoint rules |

**Practical model selection:** first verify identity, tenant boundaries, and *hard guardrails*; next combine tenant-scoped granting policies via a specified algorithm; finally verify obligations. If mandatory constraints become indeterminate, deny execution. No single algorithm is universally optimal, yet a system needs a **single, consistent combining contract per request category**.

## 4. Designing a layered priority policy tree

An easily governed structure:

```text
Gate 0: Authentication / trusted identity / active session
    => failure: reject

Gate 1: Platform guards
    - tenant isolation
    - disabled account / suspended tenant
    - legal hold / security quarantine
    => violated or unverifiable: reject

Gate 2: Tenant policies
    - tenant-wide restrictions
    - separation of duties
    - applicable group/role restrictions
    => combined per tenant rules, never bypassing Gate 1

Gate 3: Resource permissions
    - RBAC role in scope
    - ACL / ownership
    - ABAC resource state and context
    => evaluate + combine, default deny

Gate 4: Obligations and enforcement
    - step-up authentication
    - field filtering / masking
    - audit requirement
    => execute only if all mandatory obligations can be satisfied
```

This structure is an **architectural pattern**, not implying every rule in Gate 2 must return `Permit` before Gate 3 can `Permit`. Clearly define gate-passing criteria, distinguish restrictive rules from granting rules, and specify how permissions aggregate at the final gate.

For example, a tenant forbids exporting `confidential` data while the `analyst` role permits `report:export`. At Gate 2, the valid restriction must block the request; role grants at Gate 3 cannot override it. Conversely, "only analyst/manager roles may export" is a **permitting condition**; other roles have no `Permit` and are denied by default.

### 4.1. Obligation conflicts

A `Permit` decision can carry:

- Masking the `personal_email` column in returned data.
- Requiring MFA fresher than 10 minutes for data exports.
- Capping exported row counts by role.
- Recording an audit event before or atomically with sensitive operations.
- Permitting encryption only with the corresponding tenant's KMS key.

If one rule requires `mask=email` and another requires `mask=none`, the system needs an **obligation-combining rule**. You may select the stricter option (mask email) if compatible, or evaluate `Indeterminate`/`Deny` if genuinely mutually impossible to satisfy.

Never simply combine `Permit`s while dropping obligations. The PEP must verify obligation satisfiability at operation time and avoid returning data before masking/authorization completes.

### 4.2. Handling indeterminate attributes

Suppose `ABAC-CONFIDENTIAL` needs `resource.classification`, yet the metadata service times out. If the PDP treats it as `NotApplicable` and permits because of the `editor` role, an infrastructure failure becomes an authorization bypass. The safe rule is:

```text
attribute required + unavailable => Indeterminate
Indeterminate affecting mandatory guardrail => DENY/ERROR
never => silent Permit
```

Distinguish responses: if the system has complete data and policy denies access, the API may return `403`; if evaluation fails due to a dependent service outage, return an appropriate error such as `503` (per HTTP contract) while still **not executing the operation**. Avoid logging a 503 outage as a formal policy Deny with inaccurate reasons.

## 5. Code example: Explainable decision combining

The TypeScript snippet below illustrates **never silently swallowing conflicts**. Tenant and input checks execute before combining:

```ts
type RuleEffect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type RuleEvaluation = {
  ruleId: string;
  effect: RuleEffect;
  reasonCode: string;
  obligations: string[];
};

type CombinedDecision = {
  allow: boolean;
  outcome: "PERMIT" | "DENY" | "ERROR";
  matchedRuleIds: string[];
  reasonCodes: string[];
  obligations: string[];
};

// Assumes all rules were selected from the matching tenant/policy snapshot.
function combineDenyOverrides(rules: RuleEvaluation[]): CombinedDecision {
  const applicable = rules.filter(
    (r) => r.effect !== "NotApplicable"
  );
  const evidence = {
    matchedRuleIds: applicable.map((r) => r.ruleId),
    reasonCodes: applicable.map((r) => r.reasonCode),
  };

  if (applicable.some((r) => r.effect === "Deny")) {
    return {
      allow: false, outcome: "DENY", ...evidence, obligations: [],
    };
  }

  // Fail-closed variant: never emit Permit while evaluation errors remain.
  if (applicable.some((r) => r.effect === "Indeterminate")) {
    return {
      allow: false, outcome: "ERROR", ...evidence, obligations: [],
    };
  }

  const permits = applicable.filter((r) => r.effect === "Permit");
  if (permits.length === 0) {
    return {
      allow: false, outcome: "DENY",
      matchedRuleIds: [], reasonCodes: ["NO_APPLICABLE_PERMIT"],
      obligations: [],
    };
  }

  // Simplified string-based obligations example only.
  // Production needs a conflict checker and obligation enforcement mechanism.
  const obligations = [...new Set(permits.flatMap((r) => r.obligations))];
  if (!obligationsAreCompatible(obligations)) {
    return {
      allow: false, outcome: "ERROR",
      ...evidence, obligations: [],
    };
  }

  return {
    allow: true, outcome: "PERMIT", ...evidence, obligations,
  };
}

async function authorizeUpdate(ctx: TrustedAuthContext, docId: string) {
  const doc = await documents.requireInTenant(docId, ctx.tenantId);
  const snapshot = await policyStore.loadConsistentSnapshot({
    tenantId: ctx.tenantId,
    principalId: ctx.subjectId,
    resourceId: doc.id,
  });

  // Platform guardrails and required attributes must be sufficiently fresh.
  const guard = await platformGuardrails.evaluate(ctx, doc, snapshot);
  if (guard !== "Permit") return { allow: false };

  const ruleEvaluations = await policyEngine.evaluateAll({
    subject: ctx.subjectId,
    action: "document:update",
    resource: doc,
    context: ctx,
    policySnapshot: snapshot,
  });
  const decision = combineDenyOverrides(ruleEvaluations);
  await auditAuthzDecision(ctx, doc, snapshot.version, decision);
  return decision; // Caller/PEP must enforce obligations before writing.
}
```

**Limits of the example:** `obligationsAreCompatible`, `loadConsistentSnapshot`, and check functions are illustrative interfaces. `guard` returns `Permit` only after verifying all relevant guardrails; never treat "no applicable deny rule" as `Permit` if mandatory facts remain unread. Services performing updates must call `authorizeUpdate` **on the trusted execution path** and enforce obligations before writing—never relying on hidden UI buttons or client-sent `isAdmin` claims.

When policies rely on dynamic data, obtaining a consistent snapshot requires transactional design, revisions, or commit-time precondition checks to mitigate TOCTOU. Sensitive operations may require re-checking conditions at write time and rolling back if resources or policies changed between decision and execution.

## 6. Detecting conflicts prior to deployment

Relying solely on production logs is too late. A policy management lifecycle can incorporate:

1. **Normalization:** every rule has a unique ID, explicit tenant/scope, normalized action/resource types, owner, effective date, version, and rationale.
2. **Lint/schemas:** catch duplicate rule IDs, nonexistent attribute names, invalid effects, or priorities exceeding the editor's authority.
3. **Overlap analysis:** identify pairs of rules that can match simultaneously yet carry opposing effects or incompatible obligations.
4. **Test cases:** run Permit/Deny/NotApplicable/Indeterminate scenarios across tenants, role shifts, and resource state transitions.
5. **Dry run/preview:** show which sample requests change outcome under the updated policy.
6. **Review and approval:** enforce separation of duties for privileged rules, especially guardrail or high-level permission edits.
7. **Versioned deployment:** use immutable policy revisions, cohort/canary rollouts where appropriate, and controlled rollbacks.
8. **Monitoring:** audit decisions, spikes in conflicts, deny/indeterminate rates, and divergence between old and new policies.

### 6.1. Static overlap cannot always solve everything

For two simple conditions:

```text
P1: role=editor AND status=draft          -> Permit
P2: classification=confidential           -> Deny
```

Both can hold true simultaneously when a document is `draft` and `confidential`. A policy analyzer can generate a test case at the intersection of those two conditions.

However, ABAC may depend on nested groups, network zones, risk scoring services, or runtime-computed attributes. Proving every intersection via static analysis may be intractable. Therefore, combine **static analysis, sample data tests, property-based testing, and runtime telemetry**.

### 6.2. Dry run and differential testing

When preparing to release revision `v13` replacing `v12`, evaluate the same test requests against both versions:

| Request | v12 | v13 | Review focus |
| --- | --- | --- | --- |
| Editor updates normal draft | Permit | Permit | Unchanged |
| Editor updates confidential doc lacking clearance | Permit | Deny | Intentional new restriction or unintended change? |
| Owner updates locked document | Deny | Permit | **Privilege-expansion risk** needing justification |
| Tenant A user reads tenant B document | Deny | Deny | Tenant isolation invariant |
| Missing classification attribute | Error | Permit | **Fail-open risk** that must be blocked |

Comparisons must use matching attribute snapshots and policy versions so differences genuinely reflect policy changes rather than data shifting between runs. Retain `decision diff` outputs and approval rationales in the rollout record.

## 7. Versioning, caching, and policy consistency

In multi-service systems, policy engines, caches, and role stores can update at different times. The same request might be handled by API instance A under `v12` and instance B under `v13`. When adding a `Deny` rule, an access decision cached under `v12` must never be treated as valid under `v13`.

Decision cache keys (when caching is permitted by policy) must distinguish every dependency capable of altering access:

```json
{
  "tenantId": "t_acme",
  "subjectId": "u_42",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc_17",
  "scopeId": "p_9",
  "policyRevision": "v13",
  "roleAssignmentRevision": 55,
  "resourceAuthzRevision": 21,
  "context": { "mfa": "verified", "clearance": "standard" }
}
```

Revision numbers must be read from a **sufficiently fresh source per consistency guarantees**; stale revisions from lagging replicas can cause erroneous `Permit` cache hits. TTLs, pub/sub invalidations, or "versioned cache keys" **do not by themselves guarantee** immediate enforcement of a new policy. When deploying an emergency hard-deny, the safe choice is disabling related decision caches, waiting for confirmed instance adoption, or querying authoritative sources directly for affected endpoints.

Store policy snapshot/revision metadata in audit logs to explain historical decisions. Avoid logging full sensitive attributes, tokens, or resource payloads. If rolling back a policy, model the rollback version as an audited governance event rather than silently overwriting a policy under an old ID.

## 8. Auditing and operating conflict resolution

Whenever a decision is denied or a conflict surfaces, preserve evidence:

| Field | Purpose |
| --- | --- |
| `request_id`, `trace_id`, `decision_id` | Correlate request, policy evaluation, and actual operation |
| `tenant_id`, `subject_id`, `action`, `resource_ref` | Identify exact scope and target object |
| `policy_revision`, `combining_algorithm` | Reconstruct active rule set and combining logic |
| `matched_policy_ids`, `effects` | Explain which rules yielded Permit and which yielded Deny |
| `final_effect`, `reason_code` | Official outcome and cause |
| `obligation_status` | Prove mandatory obligations were executed |
| `evaluated_at`, `enforcement_at` | Investigate latency and potential fact mutations |

Note that audit dashboards can expose cross-tenant metadata or sensitive policies; log viewing privileges must be authorized. For ordinary clients, `403` responses need not disclose internal rules, foreign tenant document names, or guardrail structures. Conflict details serve authorized operations teams accessing audits.

Useful alerts:

- New `Permit` rule flipping decisions from `Deny` to `Permit` on sensitive endpoints.
- Rising `Indeterminate` counts post-policy-deployment, especially from missing attributes.
- Alerts on unauthorized precedence/priority modifications.
- Any cross-tenant request yielding `Permit` in test suites or security monitoring.
- `Permit` applied while an obligation failed to execute.
- Services running stale policy revisions past published synchronization thresholds.

## 9. Testing policy conflicts

Maintain unit tests for combining algorithms and API integration tests verifying **effective permissions** after evaluation—not merely UI button states.

| Case | P1 | P2 | Expected under conservative model |
| --- | --- | --- | --- |
| Editor updates normal draft | Permit | NotApplicable | Permit if guardrails and obligations pass |
| Editor updates locked document | Permit | Deny | Deny |
| Owner lacks clearance for confidential doc | Permit | Deny | Deny |
| No valid role or ACL | NotApplicable | NotApplicable | Default Deny |
| Permitting rule + mandatory metadata fails to load | Permit | Indeterminate | Do not execute; Error/fail closed |
| Two Permits carry incompatible obligations | Permit | Permit | Do not execute until resolved |
| Client swaps tenant in URL/body | Invalid Permit | Tenant guardrail Deny | Deny without leaking target tenant data |
| Two equal-priority rules have opposing effects | Permit | Deny | Follow approved tie-break or fail closed |
| Old policy version permits, new version denies | Permit (v12) | Deny (v13) | Decide per required current snapshot; no stale cache reuse |
| Role changes mid-request | Old Permit | New Deny | Satisfy committed consistency/TOCTOU guarantees |

### 9.1. Invariants to test

Good **security invariants** for property-based and regression tests:

1. **Tenant isolation:** requests lacking valid cross-tenant authorization must never `Permit`, regardless of rule ordering or extra roles.
2. **Hard-deny stability:** adding a regular `Permit` cannot override an applicable hard-deny.
3. **Default deny:** with no matching rule, operations must never execute.
4. **Failure safety:** missing critical attributes, PDP errors, or failed obligations never yield `Permit`.
5. **Determinism:** identical policy snapshots, subjects, actions, resources, and contexts must produce identical outcomes regardless of rule storage order when algorithms are order-independent.
6. **Version consistency:** when policy revisions change, stale decision caches never exceed system consistency limits.
7. **Least privilege:** granting a project-scoped role never opens equivalent permissions across all projects/tenants.

Illustrative pseudo-tests:

```ts
test("Deny beats Permit regardless of ordering", () => {
  const permit: RuleEvaluation = {
    ruleId: "RBAC-EDITOR", effect: "Permit",
    reasonCode: "PROJECT_EDITOR", obligations: []
  };
  const deny: RuleEvaluation = {
    ruleId: "ABAC-LOCKED", effect: "Deny",
    reasonCode: "RESOURCE_LOCKED", obligations: []
  };

  expect(combineDenyOverrides([permit, deny]).allow).toBe(false);
  expect(combineDenyOverrides([deny, permit]).allow).toBe(false);
});

test("Missing security attribute never turns into Permit", () => {
  const result = combineDenyOverrides([
    { ruleId: "RBAC-EDITOR", effect: "Permit",
      reasonCode: "ROLE_OK", obligations: [] },
    { ruleId: "ABAC-CLASSIFICATION", effect: "Indeterminate",
      reasonCode: "ATTRIBUTE_UNAVAILABLE", obligations: [] },
  ]);
  expect(result.allow).toBe(false);
  expect(result.outcome).toBe("ERROR");
});
```

In integration tests, genuinely mutate resource state, roles/ACLs, and policies on the server before re-calling endpoints. Essential scenarios include **BOLA/IDOR**, swapping `resourceId` to target another object, updating one's own roles, crossing tenants, and attempting to craft a `Permit` policy overriding guardrails.

## 10. Scenario exercise

An application has two tenants `t_red` and `t_blue`. In `t_red`, user `u_dev` holds `project_editor` in project `p_1`. Document `doc_A` resides in `p_1`, is in `draft` status, yet classified `confidential`. User `u_dev` has `clearance=standard`; tenant policy requires `clearance=high` to edit confidential documents. User `u_mgr` owns `doc_A` and holds high clearance. Document `doc_B` is in `t_blue`.

Policy:

```text
R1: role=project_editor AND project matches -> Permit update
R2: owner=user AND status=draft           -> Permit update
R3: classification=confidential
    AND clearance!=high                   -> Deny update
R4: status=locked                          -> Deny update
R5: target tenant!=trusted tenant         -> hard Deny
R6: no rule grants permission             -> default Deny
```

Determine the outcome and reason for four scenarios:

1. `u_dev` updates `doc_A` while still `draft`.
2. `u_mgr` updates `doc_A` once it becomes `locked`.
3. `u_dev` changes `resourceId` in the request to `doc_B` in `t_blue`.
4. `classification` metadata is temporarily unreadable while RBAC still returns `Permit`.

**Reference answers:** (1) `Deny` because R3 applies despite R1's `Permit`; (2) `Deny` because R4 applies despite R2's `Permit`; (3) `Deny` from hard tenant guardrail R5—decisions from `t_red` must never be reused; (4) `Indeterminate` affects a mandatory check, so do not execute, return an appropriate error, and log the attribute-source failure. To deploy safely, the team should add tests for both R1/R3 orderings, check policy revisions, and clearly audit rule IDs and decision sources.

## 11. Key takeaways

Policy conflicts cannot be solved by trusting the highest-privileged role or the first rule returned by a query. Consistently define **combining algorithms**, **guardrail boundaries**, **precedence rules**, **evaluation-error handling**, and **execution obligations**. Permissions granted via RBAC/ACL can be constrained by ABAC and tenant isolation; decisions missing critical facts must fail safely. Versioning, matrix testing, conflict monitoring, and explainable audits allow policies to evolve without creating privilege bypass paths.
