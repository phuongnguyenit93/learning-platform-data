# Policy Conflict: Resolving Conflicts Between Authorization Policies

In systems with multiple roles, user groups, organizations (tenants), and access conditions, a single request may match **multiple policies** simultaneously. A role-based policy allows reading a document, while a data security policy forbids reading that very same document. **Policy conflict** is the situation where rules applicable to the same request yield incompatible outcomes or enforcement obligations. The system must have clear combining rules to produce **one final decision** that the server can enforce and audit.

This lesson belongs to the **Policy decision** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. The focus is making authorization decisions from **subject, action, resource, and context**; distinguishing an authenticated user from whether they are permitted to perform a specific action. The scenarios below combine RBAC, ABAC, object-level and tenant permissions, server-side decision enforcement, auditing, and access error testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize when multiple policies apply simultaneously and distinguish a **true conflict** from a policy simply not applying.
2. Distinguish intermediate decisions `Allow`, `Deny`, `NotApplicable`, and `Indeterminate` from the final decision at the enforcement point.
3. Choose, describe, and consistently apply policy combining algorithms, especially **deny-overrides** and **default deny**.
4. Design precedence for tenant boundaries, account state, roles, resource attributes, and controlled exceptions.
5. Test overlapping policies, evaluation errors, and risks of unauthorized access (IDOR/BOLA, cross-tenant bypass).

## 2. Where Do Conflicts Arise?

Example: Alice is validly logged in, holds the `analyst` role in tenant `A`, and requests action `report:read` on report `R-42` belonging to tenant `A`. The report is marked `restricted` and Alice does not have the corresponding data clearance level.

| Policy | Scope and Condition | Outcome for Request |
|---|---|---|
| `P-RBAC-READ` | Role `analyst` may read reports belonging to their tenant | `Allow` |
| `P-CLASSIFICATION` | `restricted` reports may only be read with matching access clearance | `Deny` |
| `P-TENANT` | Forbids accessing resources outside the verified tenant | `NotApplicable` (because same tenant) |

If the system checks only the role and stops at the first `Allow` outcome, Alice will read data that the classification policy requires protecting. Successful login only proves identity via the authentication mechanism; **it does not resolve authorization conflicts**.

Common types of conflicts:

- **RBAC vs. ABAC:** role permits the operation, yet resource attributes (sensitivity level, lock state, business hours) require denial.
- **Object-level permission vs. system-wide rule:** owner is allowed to edit a document, yet the document is finalized or the account has been disabled.
- **In-tenant permission vs. tenant boundary:** administrative permission in tenant `A` does not imply permission to operate on objects in tenant `B`.
- **Inherited policy and exceptions:** parent group allows, child group denies, or an exception for a special role seeks to alter the outcome.
- **Incompatible obligations:** two policies both allow yet impose conflicting handling instructions, such as one requiring sensitive fields to be masked while another assumes full data is returned. This is an enforcement-level conflict even though both returned `Allow`.

Two rules matching simultaneously is not always a conflict: two `Allow` results with compatible conditions can still combine; `NotApplicable` is not an active refusal.

## 3. Four Evaluation Outcomes and the Final Decision

Inside a Policy Decision Point (**PDP**), each policy may return an intermediate outcome:

| Outcome | Meaning | What to Avoid |
|---|---|---|
| `Allow` | Policy applies and approves the request | Do not treat a single `Allow` as the overall decision before evaluating relevant policies. |
| `Deny` | Policy applies and **actively refuses** | Do not equate with `NotApplicable`. |
| `NotApplicable` | Applicability conditions did not match; policy offers no opinion | Do not convert into `Allow`. |
| `Indeterminate` | Cannot evaluate reliably due to error or missing required info | Do not ignore errors to grant access. |

After combining, the server-side **Policy Enforcement Point (PEP)** receives the final enforcement decision: allow or deny. In this lesson's conservative design, `Indeterminate` results in denial (**fail closed**), and if no applicable granting policy exists, that also results in denial (**default deny**).

Important example: being in the same tenant caused `P-TENANT` above to return `NotApplicable`, which does not mean the resource is allowed to be accessed. It merely means the *forbid cross-tenant* condition was not triggered. Another policy must still grant a valid `Allow`.

Decision flow model:

```mermaid
flowchart TD
    A[Request: subject, action, resource, context] --> B[PEP verifies trusted context and calls PDP]
    B --> C[Evaluate applicable policies]
    C --> D{Any Deny or Indeterminate?}
    D -- Yes --> E[Deny]
    D -- No --> F{At least one Allow?}
    F -- Yes --> G[Allow]
    F -- No --> E
    E --> H[PEP blocks action and writes audit]
    G --> I[PEP enforces mandatory obligations then proceeds]
```

The diagram depicts **the combining rule chosen for the example**, not a rule that every PDP product uses the same algorithm.

## 4. Policy Combining Algorithms

When building a system, clearly define which algorithm applies to each policy set, where it is configured, and how it can change across versions. Common choices include:

| Algorithm | Core Rule | When Appropriate / Risks |
|---|---|---|
| **Deny-overrides** | Any explicit deny makes the overall result deny. If no deny or error exists, at least one `Allow` is needed. | Fits many data-protecting APIs; one prohibitive policy blocks broad allow grants. |
| **Permit-overrides / allow-overrides** | An allow result can override deny results depending on implementation semantics. | Use only when specification intent is clear; easily leaks data when allow policies are overly broad. |
| **First-applicable** | Uses the outcome of the first applicable rule in a defined order. | Suits clearly prioritized rule lists; reordering changes permissions. |
| **Only-one-applicable** | Accepts only when exactly one policy applies; multiple applying policies create a case requiring special handling. | Useful when scopes are designed not to overlap; requires safe handling for errors or ambiguity. |
| **Most-specific / priority-based** | More specific or higher-priority rule decides, per published criteria. | Suits inherited permissions and exceptions; specificity, order, and exception limits must be defined. |

Standards-based systems like XACML may define finer `Indeterminate` handling; an algorithm name alone does not guarantee fail closed. Read the semantics of your chosen engine and test the exact deployed version.

### How Does Deny-Overrides Differ from Default Deny?

- **Deny-overrides** answers *"If there are both an allow grant and a deny rule, which side wins?"* — `Deny` wins.
- **Default deny** answers *"What if no rule grants permission?"* — deny.
- **Fail closed** answers *"What if a required policy cannot be evaluated?"* — deny rather than guessing allowed.

These three principles address **three different situations** and should be defined separately. An `Allow` rule for all tenant resources cannot override a `Deny` for sensitive documents if deny-overrides is chosen.

### Defining Precedence and Exceptions

An easily controllable organization is:

1. **Protective invariants:** the object must belong to a valid tenant; subject must be active; access scope verified by the server. Violations yield mandatory `Deny`.
2. **Attribute-based prohibitions:** restricted data, locked resources, actions prohibited in specific contexts yield `Deny`.
3. **Grants:** roles (RBAC), ownership relationships, object permissions (ACL), or ABAC conditions may yield `Allow`.
4. **Default:** if there is no valid `Allow`, deny.

When administrators need emergency access (**break-glass**), create a separate exception policy with transparent conditions (e.g., approved emergency session, MFA, short expiration, audit logging), specifying **precisely** which rules are waived and which limits remain mandatory. Never use a global `Allow` to bypass tenant boundaries or all deny rules. Under deny-overrides, exceptions must be modeled **within the deny policy's conditions or in an explicitly designed combining layer**; simply adding an `Allow` is not enough to beat an existing `Deny`.

## 5. Server-Side Implementation Example in TypeScript

This is a small self-contained example using **deny-overrides + default deny + fail closed**. All data in `subject`, tenant memberships, and `resource` attributes must be retrieved or verified on the server before constructing the evaluation request; never directly trust client-declared values.

```ts
type Effect = "Allow" | "Deny" | "NotApplicable" | "Indeterminate";
type Action = "report:read" | "report:update";

type AccessRequest = {
  subject: {
    id: string;
    tenantId: string; // active tenant, membership already verified
    active: boolean;
    roles: string[];
    clearance: "standard" | "restricted";
  };
  action: Action;
  resource: {
    id: string;
    tenantId: string; // taken from server resource record
    ownerId: string;
    classification: "public" | "restricted";
    locked: boolean;
  };
};

type Policy = {
  id: string;
  evaluate: (request: AccessRequest) => Effect;
};

const policies: Policy[] = [
  {
    id: "tenant-boundary",
    evaluate: ({ subject, resource }) =>
      subject.tenantId !== resource.tenantId ? "Deny" : "NotApplicable",
  },
  {
    id: "inactive-account",
    evaluate: ({ subject }) => (subject.active ? "NotApplicable" : "Deny"),
  },
  {
    id: "restricted-report",
    evaluate: ({ action, resource, subject }) =>
      action === "report:read" &&
      resource.classification === "restricted" &&
      subject.clearance !== "restricted"
        ? "Deny"
        : "NotApplicable",
  },
  {
    id: "locked-report",
    evaluate: ({ action, resource }) =>
      action === "report:update" && resource.locked ? "Deny" : "NotApplicable",
  },
  {
    id: "analyst-can-read",
    evaluate: ({ action, subject }) =>
      action === "report:read" && subject.roles.includes("analyst")
        ? "Allow"
        : "NotApplicable",
  },
  {
    id: "owner-can-update",
    evaluate: ({ action, subject, resource }) =>
      action === "report:update" && resource.ownerId === subject.id
        ? "Allow"
        : "NotApplicable",
  },
];

type FinalDecision = {
  allowed: boolean;
  reason: "explicit_deny" | "evaluation_error" | "grant" | "no_grant";
  matchedPolicyIds: string[];
};

function decide(request: AccessRequest, rules = policies): FinalDecision {
  const results = rules.map(({ id, evaluate }) => {
    try {
      return { id, effect: evaluate(request) };
    } catch {
      // Evaluation error must not become NotApplicable/Allow.
      return { id, effect: "Indeterminate" as Effect };
    }
  });

  const matching = (effect: Effect) =>
    results.filter((r) => r.effect === effect).map((r) => r.id);

  const denies = matching("Deny");
  if (denies.length > 0) {
    return { allowed: false, reason: "explicit_deny", matchedPolicyIds: denies };
  }

  const errors = matching("Indeterminate");
  if (errors.length > 0) {
    return { allowed: false, reason: "evaluation_error", matchedPolicyIds: errors };
  }

  const grants = matching("Allow");
  if (grants.length > 0) {
    return { allowed: true, reason: "grant", matchedPolicyIds: grants };
  }

  return { allowed: false, reason: "no_grant", matchedPolicyIds: [] };
}
```

**Explanation:**

- `tenant-boundary`, `inactive-account`, `restricted-report`, and `locked-report` can refuse even when a role or ownership relationship permits.
- Each rule returns `NotApplicable` when the request is outside its scope. This reduces confusion between "not granted yet" and "actively prohibited".
- The PDP evaluates **all** rules in this example, then checks `Deny` first, evaluation errors next, and `Allow` last. Permissions never depend on array element order.
- `matchedPolicyIds` supports auditing and internal explanation. Do not return policy condition contents or sensitive info directly to the client.
- This is a learning model: production implementations still need input schema validation, fetching attributes from trusted sources, policy version control, obligation management, and preventing resource changes between check and write time.

### Integrating into the API

The PEP sits on the server, close to the protected data operation:

```ts
// Handler pseudocode; functions depend on specific framework and data layer.
async function updateReport(req: Request, reportId: string) {
  const subject = await loadAuthenticatedSubject(req); // identity + tenant membership
  const report = await loadReportById(reportId);        // true attributes from DB
  if (!report) return responseNotFound();

  const decision = decide({
    subject,
    action: "report:update",
    resource: report,
  });

  await writeAuthorizationAudit({ subject, reportId, decision });
  if (!decision.allowed) return responseForbidden();

  // Check/write consistently in a transaction if report state can change.
  return persistReportUpdate(req, report);
}
```

`Request`, `loadAuthenticatedSubject`, `loadReportById`, and `response...` here are illustrative interfaces, not standalone runnable snippets. For update endpoints, constraints on resource version/lock state should be confirmed right at write time (e.g., inside a transaction) to avoid **TOCTOU**: the resource changing state to `locked` after being checked. For sensitive or multi-tenant resources, data queries should constrain verified tenant permissions and carefully distinguish `403`/`404` to limit leaking object existence.

## 6. Analyzing Outcomes on Concrete Cases

Assume the resource is a report in tenant `A`, and the policies from the code snippet above apply:

| Scenario | Rule Producing `Allow` | Rule Producing `Deny` | Final Outcome |
|---|---|---|---|
| Alice: tenant `A`, `analyst`, reads `public` report | `analyst-can-read` | None | **Allow** |
| Alice: tenant `A`, `analyst`, reads `restricted` report, clearance `standard` | `analyst-can-read` | `restricted-report` | **Deny** |
| Bob: tenant `B`, `analyst`, reads tenant `A` report | `analyst-can-read` | `tenant-boundary` | **Deny** |
| Carol: tenant `A`, report owner, updates while `locked = true` | `owner-can-update` | `locked-report` | **Deny** |
| Dave: tenant `A`, account `active = false`, owns report and wants to update | `owner-can-update` | `inactive-account` | **Deny** |
| Erin: tenant `A`, valid account, no matching role or permission | None | None | **Deny** due to `no_grant` |
| PDP errors reading policy attribute, another rule allows | May have `Allow` | Has `Indeterminate` | **Deny** due to `evaluation_error`, if no explicit `Deny` |

In Bob's case, `analyst-can-read` returning `Allow` does not erase the tenant boundary. Each policy speaks only for its own scope; **the combining rule** determines whether that permission is sufficient for execution.

## 7. Design Traps to Recognize

### 7.1. "First Allow Wins and Done"

```ts
// Wrong if deny-overrides is required:
for (const policy of policies) {
  if (policy.evaluate(request) === "Allow") return true;
}
```

This snippet ignores `Deny` appearing later and turns declaration order into an unintended priority rule. If a system intentionally uses **first-applicable**, the order must be documented, fixed, and tested; never accidentally exhibit that behavior in a system committed to deny-overrides.

### 7.2. Turning Attribute Errors into Access Grants

If the document classification label fails to load and defaults to `public`, the `restricted-report` policy will fail to block the request. Missing or erroneous data from the attribute source (Policy Information Point, **PIP**) must be treated as insufficient basis to grant permission. Distinguish **"condition not met"** from **"condition could not be determined"**.

### 7.3. Confusing Administrative Roles with Global Permissions

The `tenant_admin` role of tenant `A` has no automatic meaning for objects in tenant `B`. Scope decisions to the `(subject.tenantId, resource.tenantId)` pair retrieved from trusted sources; if the application allows one user to belong to multiple tenants, the active tenant must be verified and consistently bound to the request.

### 7.4. Silent Exceptions Breaking Protective Rules

An object-level ACL granting `Allow` can overlap with a `Deny` caused by account status or data sensitivity. A "most-specific permission always wins" design can accidentally bypass system-wide safety rules. Exceptions must explicitly specify waiver conditions, waived scope, approver/approval mechanism, and audit trail.

### 7.5. Blocking Only in the UI

Hiding the "Edit report" button in the UI does not resolve conflicts if the API still allows direct calls using another report's ID. The PEP must be enforced on the server-side data access path for **each action and object**. This is especially important to prevent IDOR/BOLA.

### 7.6. Unenforced Additional Conditions

If a granting policy carries an obligation such as "must confirm MFA" or "must mask sensitive fields", `Allow` cannot be considered complete until the PEP executes the mandatory obligation. When obligations conflict or cannot be enforced, choose denial or a specified, tested resolution mechanism; never silently drop protective obligations.

## 8. Testing Policy Conflicts Systematically

Design test suites around **overlapping rule pairs** and access boundaries, rather than testing each role in isolation.

| Test Group | Required Case | Expected Outcome Under Lesson Algorithm |
|---|---|---|
| Single allow | Valid role, same tenant, unrestricted | `Allow` |
| Allow + deny | `analyst` reads `restricted` without clearance | `Deny` |
| Object permission + deny | Owner updates a locked report | `Deny` |
| Cross-tenant | Valid role but resource belongs to another tenant | `Deny` |
| No granting policy | Valid subject without action permission | `Deny` |
| Disabled account | ACL or role grants permission yet `active = false` | `Deny` |
| Policy evaluation error | One rule throws exception, another returns `Allow` | `Deny` |
| Reordered policies | Reversing rule order under deny-overrides | Decision **unchanged** |
| Policy version change | Changing rules/policies in a new version | Permission shifts caught by regression tests |

Test assertions can be expressed as:

```ts
// Fixtures create AccessRequest matching the schema defined above.
expect(decide(aliceReadsRestricted()).allowed).toBe(false);
expect(decide(bobReadsAnotherTenant()).allowed).toBe(false);
expect(decide(carolUpdatesLockedReport()).allowed).toBe(false);
expect(decide(aliceReadsPublic()).allowed).toBe(true);
expect(decide(aliceReadsRestricted(), [...policies].reverse()).allowed).toBe(false);
expect(decide(aliceReadsPublic(), [
  ...policies,
  { id: "broken-policy", evaluate: () => { throw new Error("PIP offline"); } },
]).allowed).toBe(false);
```

These fixtures and `expect` calls illustrate testing ideas, not a complete declared test suite. In real systems, add tests for switching tenants mid-session, nonexistent resources, inherited policies, concurrency handling, consistency across APIs, and context (MFA, time, network, account state).

During security reviews, build a **subject × action × resource × context matrix** and select boundary combinations: granted role permission yet wrong tenant; owner yet locked; permitted by ACL yet account expired. These combinations often expose flaws that "user with permission succeeds" tests miss.

## 9. Operations, Auditing, and Policy Governance

A correct denial that is hard to explain still causes friction during support and investigations. Therefore, the system should store **structured audit records** containing timestamp, request/correlation ID, subject identity or internal identifier, tenant, action, resource ID, policy set version, final outcome, and related rule IDs. Do not log sensitive data, tokens, document contents, or full unnecessary attributes.

Govern policies through a controlled process: accountable owners, version history, review when changing priorities/exceptions, regression tests, and rollout or rollback mechanisms. If multiple services participate in authorization, clarify which PDP is the source of truth and how versions synchronize so each service does not interpret conflicts differently.

When monitoring production, watch `evaluation_error` rates, unusual spikes in denials, break-glass activations, and pairs of `Allow`/`Deny` rules that frequently conflict. These signals help detect misconfigurations, unstable attribute providers, and overly broad grants.

## 10. Summary and Self-Check

An authorization system may simultaneously have **multiple grounds to allow** and **multiple reasons to deny**. Accurate decisions depend on evaluating all applicable policies, distinguishing `Deny` from `NotApplicable`, handling errors safely, and combining outcomes per the published algorithm. Under this lesson's deny-overrides model: `Deny` beats `Allow`; evaluation errors result in denial; absence of `Allow` also denies. Decisions must be enforced on the server for the exact resource and tenant, with audit trails and tests covering overlapping cases.

**Self-Check Questions:**

1. A user holds the `editor` role, yet the document is locked. Why is `Allow` from RBAC not enough to permit editing the document?
2. Given `NotApplicable` from every policy, what must the final decision be under a default deny design?
3. An application uses deny-overrides, yet returns `Allow` as soon as it encounters the first allowing policy. Where exactly is the bug?
4. How can emergency access be modeled so it does not accidentally bypass mandatory tenant restrictions?
5. Which test datasets would you choose to prove an API suffers from neither cross-tenant bypass nor policy evaluation errors granting access?
