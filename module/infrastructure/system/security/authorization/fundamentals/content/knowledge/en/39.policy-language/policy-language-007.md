# Combining Algorithms — Combining Authorization Decisions

## Learning Objectives

After this lesson, you can:

- Explain why multiple rules and policies can return different outcomes for **the same access request**.
- Distinguish the four outcomes `PERMIT`, `DENY`, `NOT_APPLICABLE`, and `INDETERMINATE` before combining.
- Compare **deny-overrides**, **permit-overrides**, **first-applicable**, **only-one-applicable**, and common variants.
- Select a combining algorithm when coordinating RBAC, ABAC, object-level permissions, and tenants; establish deny-by-default on the server.
- Design tests for policy conflicts, evaluation errors, rule-ordering differences, and behavior when policies change.

## 1. The Problem: Multiple Policies Evaluating One Request

In an authorization system, a **policy** can contain multiple **rules**, and a **policy set** can contain multiple policies or child policy sets. Rules do not necessarily return the same decision.

For example, an employee with the `editor` role requests to edit report `report-42`:

| Rule | Condition | Result |
| --- | --- | --- |
| R1: role-based permission (RBAC) | User has `editor` role | `PERMIT` |
| R2: tenant isolation | Report does not belong to a tenant the user may access | `DENY` |
| R3: resource state (ABAC) | Report is locked | `DENY` |
| R4: ownership permission | User is the report owner | `PERMIT` or `NOT_APPLICABLE` |

If R1 returns `PERMIT` while R2 returns `DENY`, the system must produce **a single final decision**. The rule specifying how to merge these results is called a **combining algorithm** (decision combining algorithm).

This algorithm is part of the **security semantics**, not merely an implementation detail. Switching from `deny-overrides` to `permit-overrides` can turn a previously denied request into an allowed one without editing a single rule.

### Position in the Authorization Flow

~~~mermaid
flowchart TD
    A["Request: subject, action, resource, context"] --> B["Fetch attributes and active policies"]
    B --> C["Evaluate target/condition of each rule and policy"]
    C --> D["PERMIT / DENY / NOT_APPLICABLE / INDETERMINATE"]
    D --> E["Combining algorithm"]
    E --> F["Combined decision and attached obligations"]
    F --> G{"Does PEP allow?"}
    G -->|PERMIT and conditions satisfied| H["Execute action"]
    G -->|DENY / error / not applicable| I["Deny safely"]
~~~

The **PDP** (*Policy Decision Point*) evaluates policies and returns a decision; the **PEP** (*Policy Enforcement Point*) enforces that decision on the server side. The frontend may hide buttons by permission to improve UX, but must never be the sole enforcement point.

## 2. Four Decision States That Must Be Clearly Distinguished

Before studying combining algorithms, understand what results a rule or policy can produce.

| Result | Meaning | Example |
| --- | --- | --- |
| `PERMIT` | Policy applies and allows the action | Same-tenant member with `report:read` |
| `DENY` | Policy applies and denies the action | Resource in another tenant or locked |
| `NOT_APPLICABLE` | Policy does not apply to the request | Invoice policy encountering a profile-read request |
| `INDETERMINATE` | Unable to evaluate reliably due to error or missing required data | Unable to read account status or evaluation function errors |

The easiest mistake is equating `NOT_APPLICABLE` with `DENY`. An unrelated rule can be skipped so other rules continue evaluating. Conversely, `INDETERMINATE` signals a problem while determining permissions and must be handled cautiously.

For instance, a rule "only administrators may delete members" returns `NOT_APPLICABLE` for a `report:read` request. When encountering `member:delete` while failing to retrieve role data from a trusted source, the rule may return `INDETERMINATE`. Never interpret a role-lookup failure as "the user definitely lacks the role" and proceed to grant access via another path if doing so bypasses security constraints.

### Target, Condition, and Effect

A rule can be described as:

~~~text
Rule
  target: action = report:export
  condition: subject has exporter role
             AND subject's tenant = report's tenant
             AND MFA was recently verified
  effect: PERMIT
~~~

If `target` does not match, the result is usually `NOT_APPLICABLE`. If target matches and condition is valid and true, the rule returns its declared effect. If a required attribute is missing or evaluation fails, the result can be `INDETERMINATE`. Exact semantics depend on the policy language/engine in use; never assume all tools handle errors identically.

**Final rule:** an enforcement point may allow an operation only upon receiving a **valid** `PERMIT` decision with all mandatory conditions satisfied. `DENY`, `NOT_APPLICABLE`, and `INDETERMINATE` must never default to access.

## 3. Common Combining Algorithms

### 3.1. Deny-Overrides — Deny Takes Precedence

If any applicable rule/policy returns `DENY`, the combined result is `DENY`, even if other rules return `PERMIT`.

~~~text
rule A (editor role)             → PERMIT
rule B (different tenant)        → DENY
rule C (resource not locked)     → NOT_APPLICABLE
                                   --------
deny-overrides                   → DENY
~~~

This is typically the right choice for rule sets containing **mandatory safety constraints**: locked accounts, tenant mismatches, frozen resources, missing MFA on high-risk actions, or separation-of-duties conflicts.

However, `deny-overrides` protects properly only when deny rules are actually evaluated. If the tenant input is missing and a rule that should return `DENY` accidentally returns `NOT_APPLICABLE`, another `PERMIT` could slip through. Treat security-data errors as `INDETERMINATE` and deny at the enforcement point, or enforce independent constraint checks on the server.

### 3.2. Permit-Overrides — Permit Takes Precedence

If at least one `PERMIT` exists, this algorithm can return `PERMIT` even if another rule returns `DENY`. It fits when **multiple independent grant mechanisms** can allow the same operation and all mandatory constraints are enforced separately.

~~~text
rule A (directly shared)         → PERMIT
rule B (no editor role)          → DENY
                                   --------
permit-overrides                 → PERMIT
~~~

Example: a system accepts **permission granted via group** *or* **directly shared by the owner**. Granting conditions can then combine with "or" logic. If a representation uses `DENY` to express "lacks role," think carefully about semantics: it is usually cleaner for role policies to return `NOT_APPLICABLE` when not granting, while a separate layer checks actual prohibitions.

**Never use `permit-overrides` wrapped around a `DENY` rule meant to block cross-tenant access.** Any `PERMIT` could override that constraint depending on engine semantics.

### 3.3. First-Applicable — First Matching Rule Decides

Rules/policies are evaluated in a **deterministic order**. The outcome of the first applicable entry becomes the combined result; later entries have no chance to alter the decision.

~~~text
Order A:
  1. DENY if account is locked
  2. PERMIT if admin role
  3. DENY if resource is locked

Admin using an active account, editing a locked resource:
  Entry 1 → NOT_APPLICABLE
  Entry 2 → PERMIT              (stop)
  Entry 3 → not evaluated
=> PERMIT, potentially violating policy
~~~

`first-applicable` is useful when a policy is genuinely an **intentional priority list** (for instance, prioritizing an approved exception ahead of general rules). However, reordering rules, prepending a rule, or placing an overly broad `PERMIT` changes behavior. Do not use this algorithm if every mandatory `DENY` rule must always be evaluated regardless of order.

Depending on the standard and engine, `INDETERMINATE` on the first non-`NOT_APPLICABLE` entry can turn the entire combination into `INDETERMINATE`. Therefore, never simply "skip an errored rule to look for a permitting rule later."

### 3.4. Only-One-Applicable — Exactly One Policy Applies

This algorithm suits policies with **mutually exclusive scopes**. If exactly one policy applies, return its decision; if none apply, return `NOT_APPLICABLE`; if multiple policies apply contrary to design, return an error or `INDETERMINATE` per the engine.

Example:

- Policy A applies to `invoice` resources.
- Policy B applies to `deployment` resources.
- Policy C applies to `customer-profile` resources.

A request on a resource type must match exactly one policy. If a resource is assigned two types so both A and B apply, the system must detect **overlapping configuration** rather than arbitrarily picking the more permissive policy.

Note: determining "applicable" may rely on the **policy's target** rather than just final rule outcomes. Follow your policy engine's exact semantics, especially when child rules inside a policy return `NOT_APPLICABLE`.

### 3.5. Variants and Default Algorithms

| Algorithm | Core Idea | Risk / Usage |
| --- | --- | --- |
| **Deny-overrides** | `DENY` takes precedence over `PERMIT` | Suits safety constraints if errors/missing attributes are handled properly |
| **Permit-overrides** | `PERMIT` takes precedence over `DENY` | Use only across grant paths that cannot override mandatory constraints |
| **First-applicable** | Uses the first applicable entry's result | Rule order becomes part of the security policy |
| **Only-one-applicable** | Expects exactly one matching policy | Detects overlapping policy configuration |
| **Deny-unless-permit** | Only `PERMIT` is allowed; everything else becomes `DENY` | Easily enforces deny-by-default; log evaluation errors separately for investigation |
| **Permit-unless-deny** | Only `DENY` blocks; everything else becomes `PERMIT` | Very dangerous for sensitive actions/resources when rules are inapplicable or error |

Some systems provide **ordered-deny-overrides**, **ordered-permit-overrides**, or custom algorithms. Names alone do not guarantee how errors, evaluation order, obligations, or advice behave. Read the official specification and test the running engine version.

## 4. Result Comparison Table

The table below illustrates basic results **when no evaluation errors occur**. Cells for `first-applicable` assume left-to-right order.

| Rule/Policy Inputs | Deny-overrides | Permit-overrides | First-applicable | Only-one-applicable* |
| --- | --- | --- | --- | --- |
| `PERMIT`, `DENY` | `DENY` | `PERMIT` | `PERMIT` | `INDETERMINATE` |
| `DENY`, `PERMIT` | `DENY` | `PERMIT` | `DENY` | `INDETERMINATE` |
| `PERMIT`, `NOT_APPLICABLE` | `PERMIT` | `PERMIT` | `PERMIT` | `PERMIT` |
| `DENY`, `NOT_APPLICABLE` | `DENY` | `DENY` | `DENY` | `DENY` |
| `NOT_APPLICABLE`, `PERMIT` | `PERMIT` | `PERMIT` | `PERMIT` | `PERMIT` |
| `NOT_APPLICABLE`, `NOT_APPLICABLE` | `NOT_APPLICABLE` | `NOT_APPLICABLE` | `NOT_APPLICABLE` | `NOT_APPLICABLE` |
| `PERMIT`, `PERMIT` | `PERMIT` | `PERMIT` | `PERMIT` | `INDETERMINATE` |

*In the `only-one-applicable` column, the table uses a simplified interpretation: each result other than `NOT_APPLICABLE` represents an applicable policy. In engines with policy targets and nested policy sets, test against the engine's actual definition of "applicable."*

### When `INDETERMINATE` Errors Occur

This is where engines diverge most easily. In **XACML 3.0**, for instance, `Indeterminate` also tracks whether the error could have produced `Deny`, `Permit`, or both. Standard algorithms handle these states via explicit truth tables; never replace all forms of `Indeterminate` with an arbitrary value inside a PDP.

A simplified internal design may choose a **conservative** approach: explicit `DENY` takes priority; if no `DENY` exists but a required evaluation error occurred, return `INDETERMINATE`; return `PERMIT` only when no error affects the outcome. This is **one design choice**, not the full XACML truth table.

Regardless of what the engine returns, **the PEP must never turn `INDETERMINATE` or `NOT_APPLICABLE` into `PERMIT`**. Policy errors can be separated from normal denials in logs and properly designed response codes so users do not receive sensitive internal details.

## 5. Combining RBAC, ABAC, ACL, and Tenants Correctly

### 5.1. Separating "Granted" from "Prohibited"

Suppose business rules permit editing a report when:

1. The user is active and a member of the tenant owning the report.
2. The report is unlocked and no mandatory deny rule applies.
3. The user has the `editor` role **or** is the owner permitted to edit.

Logical expression:

~~~text
canEdit =
  accountActive
  AND sameTenant
  AND tenantMembershipActive
  AND NOT reportLocked
  AND (roleEditor OR approvedOwnerPermission)
~~~

The `roleEditor OR approvedOwnerPermission` part represents **alternative grant paths**. The remaining conditions are **mandatory constraints**. Putting every rule into a single `permit-overrides` set and letting the owner rule return `PERMIT` would let the owner bypass tenant or resource-lock constraints.

Safe design:

- Enforce mandatory constraints on the server or in a higher-level policy set with tested **deny-overrides** semantics.
- Alternative grant rules should return `PERMIT` or `NOT_APPLICABLE`; do not arbitrarily return `DENY` merely because one grant path did not match.
- The final outcome must be an explicit `PERMIT`; absence of a granting rule means denial at the PEP.

### 5.2. Nested Policy Sets

Conceptually, this structure can be expressed as:

~~~text
PolicySet: AccessToReport
  combining: deny-overrides

  Policy: MandatoryRestrictions
    - DENY if account is locked
    - DENY if different tenant or inactive membership
    - DENY if report is locked and action = edit
    - DENY if export requires MFA and MFA is insufficient

  PolicySet: GrantPaths
    combining: permit-overrides (or OR of Permits)
    - PERMIT if role allows action
    - PERMIT if shared by owner and matching action
~~~

`permit-overrides` in the child policy set governs only **how access can be granted**. `deny-overrides` at the parent level ensures mandatory constraints cannot be overridden by an alternative grant path.

Test ordering and inheritance between **parent/child policy sets**. If the parent also uses `permit-overrides` alongside a broad policy, deny constraints can lose effect. An engine may also treat `rule combining` differently from `policy combining`.

## 6. TypeScript Example: Combining Decisions and Enforcing

The example below illustrates a small evaluator for a reports API. The code is independent of any specific policy language; functions loading facts from trusted sources are omitted to focus on the algorithm.

~~~ts
type Decision =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type Action = "report:read" | "report:edit" | "report:export";

type RequestFacts = {
  // Built from authenticated identity and authoritative server sources.
  factsLoaded: boolean;
  subject: {
    id: string;
    active: boolean;
    memberships: ReadonlySet<string>;
    rolesInTenant: ReadonlySet<string>;
  };
  action: Action;
  tenantId: string;
  report: {
    id: string;
    tenantId: string;
    ownerId: string;
    locked: boolean;
  };
  nowMs: number;
  mfaVerifiedAtMs?: number;
};

// Conservative deny-overrides pattern, simplified for teaching.
// Not a full implementation of XACML's Indeterminate truth table.
function combineDenyOverrides(results: Decision[]): Decision {
  if (results.includes("DENY")) return "DENY";
  if (results.includes("INDETERMINATE")) return "INDETERMINATE";
  if (results.includes("PERMIT")) return "PERMIT";
  return "NOT_APPLICABLE";
}

function evaluateReportAccess(facts: RequestFacts): Decision {
  if (!facts.factsLoaded) return "INDETERMINATE";

  const { subject, action, report, tenantId } = facts;
  const rules: Decision[] = [];

  // Guardrails that must not be bypassed even for high-privilege roles.
  rules.push(subject.active ? "NOT_APPLICABLE" : "DENY");
  rules.push(
    report.tenantId === tenantId && subject.memberships.has(tenantId)
      ? "NOT_APPLICABLE"
      : "DENY"
  );
  rules.push(
    action === "report:edit" && report.locked
      ? "DENY"
      : "NOT_APPLICABLE"
  );

  if (action === "report:export") {
    const mfaTime = facts.mfaVerifiedAtMs;
    const recentMfa =
      mfaTime !== undefined &&
      mfaTime <= facts.nowMs &&
      facts.nowMs - mfaTime <= 5 * 60_000;
    rules.push(recentMfa ? "NOT_APPLICABLE" : "DENY");
  }

  // Alternative grant paths: lacking the role yields NA.
  const roles = subject.rolesInTenant;
  const roleAllows =
    (action === "report:read" &&
      (roles.has("viewer") || roles.has("editor"))) ||
    (action === "report:edit" && roles.has("editor")) ||
    (action === "report:export" && roles.has("exporter"));
  rules.push(roleAllows ? "PERMIT" : "NOT_APPLICABLE");

  // Example ownership rule allowing only read/edit.
  const ownerAllows =
    report.ownerId === subject.id &&
    (action === "report:read" || action === "report:edit");
  rules.push(ownerAllows ? "PERMIT" : "NOT_APPLICABLE");

  return combineDenyOverrides(rules);
}

async function handleReportRequest(rawRequest: unknown) {
  // This function must authenticate and load current server facts,
  // never trusting client-asserted role/tenant/owner.
  const facts: RequestFacts = await loadTrustedAuthzFacts(rawRequest);
  const decision = evaluateReportAccess(facts);

  if (decision !== "PERMIT") {
    // Log safely; treat INDETERMINATE as an evaluation error
    // and never grant access.
    await auditDeniedAccess(facts, decision);
    throw new AccessDeniedError();
  }

  // Server execution must still protect against TOCTOU when
  // data or permissions can change concurrently.
  return executeAuthorizedReportAction(facts);
}
~~~

Assumptions of this example: `loadTrustedAuthzFacts` returns data with sufficient consistency for the request, role/membership sources are trusted, and all required attributes are provided. If data loading, account checks, policy loading, or tenant checks fail, the handler must fail safely / deny. For sensitive operations, re-evaluate or lock data appropriately at execution time to mitigate *time-of-check to time-of-use* (TOCTOU).

The example also uses only `viewer`, `editor`, `exporter` roles and owner access for illustration; it cannot substitute for real policies covering role administration, field-level permissions, role inheritance, resource sharing, or separation of duties.

### Example Outcomes in Practice

| User / Resource | Action | Representative Rules | Outcome |
| --- | --- | --- | --- |
| Viewer in right tenant, unlocked report | `report:read` | Role `PERMIT`, guards NA | `PERMIT` |
| Editor in right tenant, locked report | `report:edit` | Role `PERMIT`, lock `DENY` | `DENY` |
| Owner in another tenant | `report:edit` | Owner `PERMIT`, tenant `DENY` | `DENY` |
| Exporter without recent MFA | `report:export` | Role `PERMIT`, MFA `DENY` | `DENY` |
| User with no role and not owner | `report:read` | All grant rules `NOT_APPLICABLE` | `NOT_APPLICABLE` → PEP denies |
| Permission data fails to load | `report:read` | Cannot verify completely | `INDETERMINATE` → PEP denies |

## 7. Obligations, Advice, and Decision Scope

Some policy languages return not only `PERMIT` or `DENY` but also **obligations** (mandatory duties) or **advice** (advisory information).

Example:

~~~text
Policy A:
  PERMIT report:read
  obligation: return only non-sensitive fields

Policy B:
  PERMIT report:read
  obligation: record audit event

PEP:
  receives PERMIT with retained obligations from the engine
  → must mask sensitive fields and record audit before/when returning data
~~~

**If the PEP cannot fulfill a mandatory obligation, `PERMIT` must not be treated as unconditional access.** Exact rules for which obligations are retained when multiple rules/policies combine depend on the combining algorithm and engine. Verify both the decision outcome and its obligations, not just the `PERMIT`/`DENY` string.

Likewise, a `PERMIT` for `report:read` does not implicitly grant `report:export`. Cache keys, evaluator inputs, and policy targets must cover subject, action, resource, tenant, context, and relevant policy version.

## 8. Common Design Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Using `permit-overrides` across both grant rules and cross-tenant blocks | A `PERMIT` overrides a mandatory `DENY` | Enforce safety constraints in an unbypassable layer, or use tested `deny-overrides` |
| Returning `DENY` when one grant source doesn't match | Blocks access granted via another source | Return `NOT_APPLICABLE` for non-matching grant rules |
| Treating `NOT_APPLICABLE` as `PERMIT` | Permits access when no policy applies | Default deny at PEP |
| Ignoring `INDETERMINATE` and picking another `PERMIT` | Data failures become bypasses | Fail closed, monitor evaluator errors |
| Using `first-applicable` without managing order | Adding/reordering rules alters permissions | Test order and precedence, review as security changes |
| Applying `only-one-applicable` to overlapping policies | Unexpected application errors, outages | Design disjoint targets or choose another algorithm |
| Testing individual rules without testing policy sets | Aggregate-level conflicts go undetected | Test full policy tree and combining algorithm |
| Caching results without policy version/tenant | Reuses `PERMIT` after policy/permission changes | Partition keys and invalidate; re-evaluate fresh when needed |
| Ignoring obligations attached to `PERMIT` | Returns unmasked data or skips mandatory audits | Enforce all applicable obligations in the PEP |
| Letting admins bypass all rules | Bypasses tenant, MFA, SoD, or resource state | Admins remain bound by invariant constraints |

## 9. Testing Combining Algorithms as Part of Policy

Tests should cover **rule conflicts**, precedence order, missing attributes, nested policy sets, and server execution paths.

### Minimum Test Matrix

1. **Permit + Deny:** role rule permits, tenant rule denies. Under `deny-overrides`, the outcome must be `DENY`.
2. **Two grant paths:** role rule not applicable, owner rule permits. Final outcome is `PERMIT` if all guards pass.
3. **No rule applies:** receive `NOT_APPLICABLE` from PDP and deny at PEP.
4. **Attribute lookup error:** tenant/role source fails while request awaits evaluation; never grant via guesses or untrusted stale caches.
5. **Reordering:** swap two conflicting rules under `first-applicable`; assert the outcome shifts as designed, while verifying mandatory guards cannot sit below an early grant path.
6. **Overlapping policies:** two policies have targets matching simultaneously under `only-one-applicable`; treat as invalid configuration.
7. **MFA/SoD:** holding the permitting role without MFA or being the creator of an approval-required request; final outcome must deny.
8. **Cross-tenant:** identical resource ID in a different tenant; never reuse `PERMIT` across tenants.
9. **Nested policy sets:** vary combining at child and parent levels, ensuring aggregate results never bypass mandatory constraints.
10. **Obligations:** `PERMIT` carries masking/audit obligations; PEP must not return sensitive data if a mandatory obligation fails.
11. **Live policy changes:** roll back or publish a new version; never serve a cached `PERMIT` from an old policy violating current rules.
12. **Concurrency:** permission revoked between PDP check and API write; use transactions or appropriate controls.

### Comparing Multiple Policy Versions

A useful technique is running a **decision diff** across representative scenarios:

~~~text
Request: subject=u42, action=report:edit, resource=report42
Context: tenant=org-a, report.locked=true

Policy v12 (deny-overrides)    → DENY
Policy v13 (permit-overrides)  → PERMIT

DIFF: DENY → PERMIT
RISK: opens editing of locked reports
ACTION: block release and review combining algorithm
~~~

When reviewing policy changes, document **the algorithm at each level**, active rules, expected outcomes, mandatory obligations, and justification for any `DENY` → `PERMIT` transitions. What matters is not "how many tests pass," but whether invariants like **never reading another tenant's data** and **never granting without required conditions** are upheld.

## 10. Scenario Exercise

A multi-tenant contract management app has these rules:

| Rule | Condition | Result on Match |
| --- | --- | --- |
| A | User has `contract-editor` role | `PERMIT` for `contract:update` |
| B | Contract does not belong to user's tenant | `DENY` |
| C | Contract is already signed | `DENY` |
| D | User is the contract owner | `PERMIT` for `contract:update` |
| E | Viewing contract only, not updating | `NOT_APPLICABLE` |

Request: user `alice` is a `contract-editor` in `org-a` and tries to edit a signed contract belonging to `org-b`. Rules A and D might return `PERMIT` if modeled too broadly; B and C return `DENY`.

Answer:

1. What is the final result under `deny-overrides`? What about under `permit-overrides`?
2. Under `first-applicable`, what happens if A comes before B and C?
3. How can role/ownership rules still grant valid permissions without bypassing tenant and contract state?
4. If the contract's tenant cannot be retrieved, which state is appropriate to report an evaluation error and what must the PEP do?
5. Which test cases would you add when migrating a policy from `deny-overrides` to `permit-overrides`?

**Reference answers:** given the facts, `deny-overrides` returns `DENY`; `permit-overrides` could dangerously return `PERMIT`; `first-applicable` could mis-grant if it hits rule A first. Keep tenant and signed-contract constraints in an unbypassable deny layer, return `NOT_APPLICABLE` for non-matching grant paths, treat missing required data as `INDETERMINATE`, and deny execution on the server.

## 11. Key Takeaways

**The combining algorithm defines how policies interact with one another.** Two systems with identical rules can still return different permissions purely because their combining algorithm or evaluation order differs.

In authorization, establish the **unbypassable constraints** first, then choose how to merge grant paths. Distinguish `DENY`, `NOT_APPLICABLE`, and `INDETERMINATE`; enforce default deny on the server, test the entire policy tree, and monitor the impact when updating algorithms in production.
