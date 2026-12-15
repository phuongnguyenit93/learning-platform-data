# Priority Rules: Precedence Rules in Authorization Policy Languages

## 1. What Are Priority Rules and What Problem Do They Solve?

In the **Policy language** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, a **priority rule** is a mechanism that determines **which authorization rule is evaluated or selected first** when multiple rules are relevant to a single request. This mechanism must be defined with **explicit, testable semantics**, rather than relying on accidental file ordering, SQL statement order, or loop iteration order.

An authorization decision is evaluated over **subject – action – resource – context**. Example:

~~~text
subject:  alice, role=FinanceExporter, tenant=A
action:   report:export
resource: report R17, tenant=A, classification=restricted
context:  session assurance=standard, time=10:00
~~~

The system has two rules:

- **Rule A:** FinanceExporter may export reports shared with them.
- **Rule B:** Restricted reports may only be exported when the session has completed strong authentication.

If the evaluator picks Rule A first and stops with PERMIT, Alice can export the report without stepping up. If Rule B is a mandatory blocking condition, it must apply even if Rule A looks more specific or appears earlier in a file.

**Priority rules** provide a way to model precedence among potentially conflicting rules. However, priority levels only carry meaning **within a specified combining algorithm**: the exact same rule set can produce different results under *first applicable*, *deny overrides*, and *highest priority wins*. There is no single default priority system shared by every PDP or policy language.

### Target Outcomes

After this lesson, learners can:

1. Describe the structure of a rule, condition, effect, priority, and applicability scope.
2. Distinguish **priority**, **specificity**, **evaluation order**, **deny precedence**, and **policy combining algorithms**.
3. Design handling for when two rules match simultaneously, have equal priority, or have undetermined attributes.
4. Protect tenant boundaries, ACL/ownership, and mandatory guardrails against high-priority PERMITs.
5. Write a rule evaluator with deterministic semantics, default deny, and fail-closed behavior.
6. Test precedence, RBAC/ABAC, scope conflicts, policy versioning, caching, and server-side bypasses.

## 2. Minimal Model of a Rule

A policy rule typically has these components:

| Component | Role | Example |
| --- | --- | --- |
| **ruleId** | Unique identifier for auditing and governance | report-export-stepup |
| **target/selector** | Identifies the action/resource/subject group the rule cares about | action=report:export, resourceType=report |
| **condition** | RBAC, ABAC, ACL, tenant, and context expression | resource.classification=restricted and insufficient assurance |
| **effect** | Result when the rule matches | PERMIT or DENY |
| **priority** | Value used to select which group of rules is considered first | 900 |
| **scope** | Data limits when PERMIT | department D1 only, hide customerEmail |
| **obligations** | Actions the PEP must perform before/during processing | audit, step-up, approval |
| **policyVersion** | Version of the rule set used for evaluation | report-v12 |

Not every policy language supports all these fields. Some languages use **policy sets**, **combining algorithms**, or **relation/attribute** mechanisms instead of numeric priorities; some use obligation-fulfillment conditions rather than a CHALLENGE effect. This lesson uses an **illustrative DSL** to explain design choices, without claiming it is the syntax of a specific product.

### Conceptual Rule Form

~~~yaml
id: deny-restricted-export-without-strong-session
target:
  action: report:export
  resourceType: report
effect: DENY
priority: 900
when:
  all:
    - resource.classification == restricted
    - context.assuranceLevel != strong
reasonCode: STEP_UP_REQUIRED_FOR_RESTRICTED_EXPORT
~~~

This rule matches only when the action and resource type match, and both the report classification and authentication assurance conditions have been verified. If the required `assuranceLevel` attribute is missing, the engine must not default the condition to false and fall through to a weaker PERMIT rule.

**Setting priority to 900 does not automatically make a rule an absolute guardrail.** If the policy evaluator uses first-applicable in another order, or allows a higher-priority PERMIT, protection can still be bypassed. For unbreakable invariants such as tenant isolation, design an **independent mandatory guardrail layer** or a combining algorithm with equivalent guarantees.

## 3. Priority vs. Specificity, Deny Precedence, and Evaluation Order

Concepts that are frequently confused:

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Priority** | Which rule ranks higher by convention? | priority=900 > priority=500 |
| **Specificity** | Which condition covers a narrower set of requests? | rule for report R17 is narrower than rule for all reports |
| **Evaluation order** | Which rule is computed first at runtime? | iterate by index after sorting |
| **Deny precedence** | When Permit and Deny conflict, which wins? | deny-overrides |
| **Policy combining** | How are all rule outcomes aggregated? | first-applicable, deny-overrides, priority-first |
| **Mandatory guardrail** | Which conditions cannot be overridden by a normal Permit rule? | tenant isolation, revocation invariant |

**Specificity is not implicitly priority.** A narrower rule does not automatically beat a broader rule unless the engine defines it that way. Example:

~~~text
Rule 1: PERMIT report:export if subject.id == alice  (very specific)
Rule 2: DENY report:export if resource.tenantId != subject.tenantId
~~~

If the "most specific" rule won, Alice could cross tenant boundaries, which is completely unacceptable. Isolate tenant boundaries into a guardrail or apply proven deny precedence at the aggregation layer.

**Evaluation order is not enough:** running a rule early only matters if the algorithm stops or decides based on position. If the evaluator collects all matches and then applies deny-overrides, evaluation order does not necessarily change the result (aside from error behavior/side effects that must be designed separately).

## 4. Three Common Rule-Combining Strategies

To avoid misinterpreting priority, compare intentional semantics:

### 4.1. First Applicable

Evaluates rules in a meaningful order; the first **applicable** rule is chosen. If the same rule set is sorted by descending priority, this is a **priority-first applicable** variant.

~~~text
policy:
  R1: priority=900, DENY if restricted and session not strong
  R2: priority=500, PERMIT if FinanceExporter and has ACL
  R3: priority=0,   DENY all remaining report:export
~~~

For Alice with a restricted report and standard session: R1 matches ⇒ DENY. With a strong session, R1 does not match, so R2 can PERMIT if ACL and tenant are valid.

**Weakness:** if someone adds R0 PERMIT priority=1000 for the Admin role, R1 may never be evaluated. The earlier deny rule is then no longer "unoverridable." Mandatory protections must sit outside ordinary rules or have separate precedence rules.

### 4.2. Deny Overrides

If at least one applicable rule returns DENY, the system returns DENY per defined semantics. PERMIT takes effect only when no winning DENY exists and evaluation information is sufficiently deterministic. **Numeric priority may serve only for optimization, display, or not be used by the engine for the final decision at all.**

Benefit: a mandatory blocking rule protects against broad PERMITs. Drawback: an overly broad DENY can invalidate many legitimate PERMITs, causing availability issues. You must also specify how the engine combines INDETERMINATE states.

### 4.3. Priority-First with Explicit Tie Rules

Evaluates by **descending priority groups**. The first group with an applicable outcome decides:

1. If the group has a valid DENY ⇒ DENY.
2. If no DENY exists, but a relevant rule cannot be evaluated ⇒ INDETERMINATE; never fall through to lower-priority PERMITs.
3. If there is exactly one valid PERMIT ⇒ PERMIT along with its scope/obligations.
4. If multiple PERMITs conflict in scope/obligations ⇒ reject configuration at load time or return INDETERMINATE; never auto-merge to expand permissions.
5. If no rule applies ⇒ move to the next lower priority group.
6. No group decides ⇒ default deny.

This is an **illustrative recommended algorithm** for this lesson, not a universal rule across all policy languages. Other policy engines may use deny-overrides across all priorities, permit-overrides, only-one-applicable, or custom algorithms.

### Result Comparison Table

Assume both rules match and no separate guardrail applies:

| Rule A | Rule B | First-applicable (A first) | Deny-overrides | Priority-first (B higher priority) |
| --- | --- | --- | --- | --- |
| PERMIT priority 500 | DENY priority 900 | PERMIT | DENY | DENY |
| DENY priority 500 | PERMIT priority 900 | DENY | DENY | PERMIT |
| PERMIT priority 800 | PERMIT priority 800, different scope | PERMIT by order | PERMIT, scope per engine | Ambiguous ⇒ deny/INDETERMINATE |

The second row highlights a hazard: if DENY 500 is a mandatory protection, a priority-first strategy can fail when Permit 900 wins. **You must decide which system properties are overridable and which conditions must never be overridden.**

## 5. Priority Conventions: Ordering, Domain, and Tie Handling

Before writing rules, the language must answer these questions:

1. Does a **higher** number mean higher priority or the opposite?
2. Are duplicate priorities allowed? If so, how do same-priority rules combine?
3. Do rules with the same priority but different targets conflict?
4. Does priority apply **within one policy set** or across all policies/tenants?
5. Is there a hierarchy level that child priorities cannot override?
6. If the priority field is omitted, what default applies? Is omission allowed?
7. Can a rule change priority without creating a new version?
8. When priority is updated, are cached decisions invalidated?

**Illustrative convention in this lesson:** priority is an integer in 0–1000, **higher values are evaluated first**; duplicate priorities are evaluated as a group where DENY wins within the group, UNKNOWN blocks PERMIT, and multiple conflicting PERMITs are treated as invalid configuration. Foundational guardrails sit outside this priority order.

The value range should be bounded and validated. Do not accept strings, NaN, infinity, decimals, or overflows and let sorting deal with them; cross-language or type differences can yield unpredictable results.

### Never Use File Order as an Implicit Tie-Breaker

Two rules with the same priority—one DENY and one PERMIT—can swap order when loaded from a database or sorted by a YAML formatter. If the engine depends on that order, access rights change without any meaningful policy edit. Either **prohibit unhandled conflicts** or define deterministic, tested tie resolution.

**Do not pick rules by lexicographically smallest ruleId as a "security resolution"** unless that is an explicitly designed and approved semantic; lexicographic order rarely reflects risk. IDs should only order deterministic logging after a safe outcome is already decided.

## 6. Three Predicate States: True, False, Unknown

Many priority bugs stem from code treating every attribute-lookup error as false:

~~~text
R1: priority 900, DENY if session.assurance != strong
R2: priority 500, PERMIT if role=FinanceExporter
~~~

If `session.assurance` **is missing because the attribute provider failed**, we cannot conclude R1 didn't match and let R2 PERMIT. Depending on semantics:

- **MATCH:** target/condition has sufficient data and the rule applies.
- **NO_MATCH:** there is sufficient trusted data to conclude the rule does not apply.
- **UNKNOWN:** data is missing, mistyped, provider failed, or predicate cannot be evaluated.

When a high-priority rule that could block access is UNKNOWN, the engine must **fail closed** instead of jumping down to a lower-priority PERMIT. For rules whose action/resource selector is clearly unrelated, they can be skipped without querying expensive attributes; however, if the selector itself is undetermined, never assume NO_MATCH arbitrarily.

### RBAC Example: Missing Role vs. Not Holding Role

If the authorization authority returns a complete, verified role list, "Alice does not have FinanceExporter" is **false**. If the role store times out so the list cannot load, that is **UNKNOWN**, not false. Distinguishing the two prevents fail-open bugs and avoids misreporting denials in logs.

### Understanding NOT_APPLICABLE and INDETERMINATE

Under four-valued decision semantics:

- **PERMIT:** access granted with defined scope/obligations.
- **DENY:** at least one valid rule/guard denies.
- **NOT_APPLICABLE:** no rule applies (PEP defaults to deny).
- **INDETERMINATE:** unable to decide reliably, e.g., missing attribute or malformed rule (PEP fails closed).

Never turn INDETERMINATE into NOT_APPLICABLE just to continue to another Permit. In particular, stale cached PDP responses must never serve as a fallback PERMIT when current priority evaluation fails, unless a dedicated policy defines clear stale-permission bounds.

## 7. Mandatory Guardrails: What Priority Must Not Override

A safe design separates two layers:

1. **Mandatory invariant layer:** principal/tenant authentication, tenant isolation, resource visibility, revocation policies, platform-level denies, and system-wide mandatory conditions.
2. **Prioritized policy rule layer:** choosing PERMIT/DENY among valid cases within verified boundaries.

~~~mermaid
flowchart TD
    A[Request subject/action/resource/context] --> B[Authenticate principal]
    B --> C{Authentication valid?}
    C -- No --> D[Stop: authentication failure]
    C -- Yes --> E[Resolve trusted tenant/resource]
    E --> F{Mandatory guardrails satisfied?}
    F -- No --> G[DENY: scope or invariant violation]
    F -- Unknown --> H[INDETERMINATE: fail closed]
    F -- Yes --> I[Evaluate priority groups]
    I --> J{Decision + obligations}
    J -- PERMIT --> K[PEP validates obligations and enforces scope]
    J -- DENY or unknown --> L[No protected execution]
    K --> M[Execute and audit]
~~~

Guardrails may include:

- **Tenant isolation:** a principal in tenant A must not modify or read tenant B's resources without explicit platform-level authorization.
- **Resource visibility:** do not look up or expose cross-tenant metadata just to evaluate a PERMIT rule.
- **Revoked/disabled principal:** revoked sessions or grants cannot ground access.
- **Separation of duties:** a requester must not self-approve when policy requires independence.
- **Sensitive export/step-up:** never bypass strong authentication merely because a role holds a broad Permit.
- **Fail-closed:** policy engine errors, missing required data, or unverified policies never yield default access.

A **platform administrator** may be designed to operate across tenants, but that must be a **dedicated, authenticated, and audited policy and grant flow**, not "set Permit priority 9999 to beat every Deny."

### Avoiding False-Positive Guardrails

Not every resource belongs to a single tenant. For example, platform-wide shared resources may be intentionally shared. Guardrails should express the **resource ownership model and valid delegation scopes**, rather than rigid conditions incompatible with the product. What matters is that cross-tenant exception rules are explicitly defined, independently verified, and never bypassed by an arbitrary Permit.

## 8. Priority Rules in RBAC: Overlapping Roles

RBAC often assigns multiple roles to a user. For example:

- Alice holds **Analyst** and **ExternalContractor** roles.
- Analyst can view reports.
- ExternalContractor must not export sensitive data.
- Tenant A must not let contractor roles exceed their assigned data classification.

Under a simple union of permissions, one role may grant access while another restricts it. Strategies include:

1. **Deny overrides:** any applicable deny rule beats Permit within the policy set.
2. **Priority-first:** contractor deny rules carry higher priority than analyst Permits.
3. **Mandatory ABAC constraints:** roles grant functional capabilities, while classification/contract status bounds scope in the guardrail layer.

In systems requiring unoverridable boundaries, the third option or explicit deny-overrides is generally easier to govern than relying on manually entered priority numbers.

| Rule | Priority | Target/Condition | Effect |
| --- | ---: | --- | --- |
| R1 | 850 | report:export and subject.contractType=external | DENY |
| R2 | 500 | report:export and subject has FinanceExporter | PERMIT with data scope |
| R3 | 400 | report:view and subject has Analyst | PERMIT with data scope |
| R4 | 0 | fallback | DENY |

If Alice is both external and FinanceExporter, R1 wins under the priority-first example. However, if another policy adds a PERMIT priority=950, that logic can break. Mandatory restrictions on external users must be protected by policy structure and approval workflows, not merely a "big enough number."

### Role Hierarchy

When the Admin role inherits Editor permissions, never automatically let Admin bypass all explicit denies or tenant constraints. Role hierarchies generate candidate permissions; **they do not eliminate ABAC, ACLs, obligations, or guardrails**. A user holding multiple roles still cannot touch out-of-scope resources without a valid special rule.

## 9. Priority Rules in ABAC: Context and Condition Ordering

ABAC evaluates attributes of subject, resource, action, and environment. Example:

~~~text
subject.department == resource.department
resource.classification <= subject.clearance
context.devicePosture == compliant
context.time within approvedWindow
context.authAssurance == strong
~~~

Priority can handle permitted exceptions, but **unoverridable constraints** must be clearly defined. Example:

~~~text
R1 priority 900 DENY if report.state == archived
R2 priority 800 DENY if report.classification == restricted
                    and context.assurance != strong
R3 priority 600 PERMIT if subject.role == FinanceExporter
                    and resource.ACL contains subject
                    with scope limited to granted department
~~~

If the report is archived, R1 DENYs. If assurance is not strong, R2 DENYs. If neither R1 nor R2 applies, R3 permits only when ACL and department scope are valid. If `context.assurance` fails to load, never skip R2 to evaluate R3.

### Time and Ordering

An "allow during business hours" rule is sound only if the PDP uses a trusted timestamp and cached Permits carry an **expiry no later than the context transition point**. A lower-priority rule must not rescue a stale Permit after business hours end.

### Attribute Provider Errors

If classification fails to load, the policy must not treat the resource as public. If `purposeOfUse` is unknown, never infer "valid." **UNKNOWN** must enter an explicit algorithm and fail closed at the PEP.

## 10. Priority for ACLs, Ownership, and Object-Level Permissions

IDOR/BOLA bugs frequently occur when an API checks only functional permissions:

~~~text
PERMIT: subject.role == Editor => document:edit
~~~

when objects may only be edited by owners or users granted edit access. Priority can help coordinate rules, but must never eliminate **object-level authorization**:

~~~text
Mandatory:
  target document must belong to valid tenant/scope

Priority 800:
  DENY if document.status == sealed

Priority 500:
  PERMIT document:edit if subject is owner

Priority 400:
  PERMIT document:edit if edit ACL granted to subject

Default:
  DENY
~~~

**Having the Editor role does not mean a user can edit every document.** A role-based PERMIT rule is safe only when the policy intentionally defines that role as sufficient for that object scope and no guardrail is violated. If a PERMIT's data scope specifies allowed fields, the PEP must enforce that exact constraint on updates.

### Multiple Actions on the Same Resource

`document:view`, `document:edit`, `document:delete`, `document:share`, and `document:export` can belong to distinct policy rules. Never reuse a high-priority view Permit to imply edit or export access. Action must be a first-class part of rule targets and cache keys.

## 11. Designing a Policy DSL with Explicit Priority

To build intuition, suppose a system uses a **custom-built DSL** with the YAML syntax below. This is an **educational example**, not official syntax of XACML, OPA/Rego, Cedar, Casbin, or any specific framework.

~~~yaml
policyId: report-access
version: 12
scope:
  resourceType: report
  tenant: current

combiningAlgorithm: highest-priority-deny-on-tie
priorityDirection: higher-number-first
defaultDecision: DENY

mandatoryGuardrails:
  - id: trusted-principal
    check: principal.isAuthenticated
  - id: tenant-scope
    check: resource.tenantId == subject.activeTenantId
  - id: principal-enabled
    check: subject.isEnabled

rules:
  - id: deny-archived-export
    priority: 900
    target: { action: "report:export" }
    effect: DENY
    when: "resource.status == archived"
    reasonCode: ARCHIVED_RESOURCE_RESTRICTED

  - id: deny-export-without-stepup
    priority: 800
    target: { action: "report:export" }
    effect: DENY
    when: "resource.classification == restricted && context.assurance != strong"
    reasonCode: STRONG_AUTHENTICATION_REQUIRED

  - id: permit-finance-export
    priority: 500
    target: { action: "report:export" }
    effect: PERMIT
    when: "subject.hasRole(FinanceExporter) && resource.canExport(subject)"
    scope:
      departments: "intersection(subject.allowedDepartments, resource.departments)"
      fields: ["reportId", "date", "total"]
    obligations:
      - AUDIT_EXPORT
    reasonCode: FINANCE_EXPORT_GRANTED

  - id: permit-report-owner-view
    priority: 400
    target: { action: "report:view" }
    effect: PERMIT
    when: "resource.ownerId == subject.id"
    scope:
      departments: "subject.allowedDepartments"
      fields: ["reportId", "date", "total"]
    obligations:
      - AUDIT_SENSITIVE_READ
    reasonCode: OWNER_VIEW_GRANTED
~~~

**Mandatory semantics that must be specified separately:** selector checks action before predicate, higher priority numbers evaluate first, conditions return MATCH/NO_MATCH/UNKNOWN, same-priority DENY wins, PERMIT cannot apply if UNKNOWN could affect the selected group, default deny applies, and `mandatoryGuardrails` run **before** rules.

Never take a *when* string from a file and execute it arbitrarily via a language's `eval` function. Policy loaders need a **parser, type checker, attribute/function allowlist, expression bounds, and publishing access controls**, or should rely on a vetted policy engine. Custom predicate functions must have no unauthorized side effects and must enforce reasonable execution resource limits.

### Simulated DSL Results

| Case | Guardrails | Selected Priority Group | Result |
| --- | --- | --- | --- |
| FinanceExporter, R17 restricted, standard assurance | Valid | 800 (DENY) | DENY, step-up required per policy |
| FinanceExporter, R17 restricted, strong assurance, has ACL | Valid | 500 (PERMIT) | PERMIT, scope and audit |
| Owner views R17 in same tenant | Valid | 400 (PERMIT) | PERMIT, scope and audit |
| Tenant B FinanceExporter accesses A's R17 | Fails tenant-scope | Rule layer skipped | DENY/not visible |
| Resource classification unknown due to error | Valid on known parts | Group 800 UNKNOWN | INDETERMINATE, fail closed |
| Viewer lacks matching role/ACL | Valid | No applicable Permit | Default DENY |

In particular, if a policy permits a platform role to cross tenants, guardrails must define an **explicit cross-tenant delegation** with clear scope, rather than replacing tenant checks with a high-priority Permit.

## 12. Safe Priority-First Algorithm in TypeScript

The example below illustrates an engine **with pre-decided semantics**; never copy it straight into production without equivalence verification, parsing, input protection, policy signatures, versioning, and consistency controls.

~~~typescript
type Effect = "PERMIT" | "DENY";
type MatchResult = "MATCH" | "NO_MATCH" | "UNKNOWN";

type RequestInput = {
  actorId: string;
  activeTenantId: string | null;
  action: string;
  resource: {
    id: string;
    type: string;
    tenantId: string | null;
    status: string | null;
  };
  context: {
    assuranceLevel: "standard" | "strong" | null;
  };
};

type DataScope = {
  departmentIds: string[];
  visibleFields: string[];
};

type Rule = {
  id: string;
  priority: number;
  action: string;
  effect: Effect;
  match: (input: RequestInput) => MatchResult;
  // Used only with PERMIT rules; scope must come from policy
  // and verified attributes, never from the client.
  permittedScope?: (input: RequestInput) => DataScope | null;
  obligations?: string[];
};

type Decision =
  | {
      kind: "PERMIT";
      selectedRuleId: string;
      priority: number;
      scope: DataScope;
      obligations: string[];
      policyVersion: string;
    }
  | {
      kind: "DENY";
      reasonCode: string;
      selectedRuleId?: string;
      policyVersion: string;
    }
  | {
      kind: "INDETERMINATE";
      reasonCode: string;
      policyVersion: string;
    };

function mandatoryGuardrails(input: RequestInput):
  "PROCEED" | "DENY" | "INDETERMINATE" {
  if (!input.actorId || !input.activeTenantId ||
      !input.resource.tenantId) {
    return "INDETERMINATE";
  }

  // Simplified: this system does not support cross-tenant access.
  if (input.resource.tenantId !== input.activeTenantId) {
    return "DENY";
  }

  return "PROCEED";
}

function evaluatePriorityPolicy(
  input: RequestInput,
  rules: Rule[],
  policyVersion: string
): Decision {
  // validatePolicyAtLoad must also execute when the policy is loaded.
  // This function is called on an artifact with verified provenance and version.
  validatePolicyAtLoad(rules);

  const guard = mandatoryGuardrails(input);
  if (guard === "DENY") {
    return {
      kind: "DENY",
      reasonCode: "TENANT_SCOPE_VIOLATION",
      policyVersion
    };
  }
  if (guard === "INDETERMINATE") {
    return {
      kind: "INDETERMINATE",
      reasonCode: "REQUIRED_TRUSTED_INPUT_UNAVAILABLE",
      policyVersion
    };
  }

  const relevant = rules.filter(r => r.action === input.action);
  const priorities = [...new Set(relevant.map(r => r.priority))]
    .sort((a, b) => b - a);

  for (const priority of priorities) {
    const group = relevant.filter(r => r.priority === priority);
    const matchedDeny: Rule[] = [];
    const matchedPermit: Rule[] = [];
    let hasUnknown = false;

    for (const rule of group) {
      let outcome: MatchResult;
      try {
        outcome = rule.match(input);
      } catch {
        outcome = "UNKNOWN";
      }

      if (outcome === "UNKNOWN") {
        hasUnknown = true;
      } else if (outcome === "MATCH") {
        if (rule.effect === "DENY") matchedDeny.push(rule);
        else matchedPermit.push(rule);
      }
      // NO_MATCH does not contribute to the decision.
    }

    // Tie rule: DENY wins within the same priority.
    if (matchedDeny.length > 0) {
      return {
        kind: "DENY",
        reasonCode: "MATCHED_PRIORITY_DENY_RULE",
        selectedRuleId: matchedDeny[0].id,
        policyVersion
      };
    }

    // Do not assume an errored rule is equivalent to NO_MATCH.
    if (hasUnknown) {
      return {
        kind: "INDETERMINATE",
        reasonCode: "HIGHER_PRIORITY_RULE_UNDETERMINED",
        policyVersion
      };
    }

    if (matchedPermit.length > 1) {
      return {
        kind: "INDETERMINATE",
        reasonCode: "AMBIGUOUS_SAME_PRIORITY_PERMITS",
        policyVersion
      };
    }

    if (matchedPermit.length === 1) {
      const permit = matchedPermit[0];
      let scope: DataScope | null = null;
      try {
        scope = permit.permittedScope?.(input) ?? null;
      } catch {
        scope = null;
      }
      if (!scope || !isValidatedScope(scope, input)) {
        return {
          kind: "INDETERMINATE",
          reasonCode: "PERMIT_SCOPE_INVALID",
          policyVersion
        };
      }

      return {
        kind: "PERMIT",
        selectedRuleId: permit.id,
        priority,
        scope,
        obligations: permit.obligations ?? [],
        policyVersion
      };
    }
  }

  return {
    kind: "DENY",
    reasonCode: "NO_APPLICABLE_PERMIT_RULE",
    policyVersion
  };
}
~~~

### How to Read the Algorithm

- **Guardrails run first**: missing trusted tenant yields INDETERMINATE; tenant mismatch in a model without cross-tenant support yields DENY.
- **Priority groups** are evaluated in descending numerical order. Conflicts never depend on accidental array positions.
- Within the same priority, **DENY wins**; if no Deny exists yet UNKNOWN occurs, PERMIT is blocked; if multiple conflicting PERMITs match, block instead of auto-merging.
- **Scope is mandatory** for PERMIT; without a valid scope, no permission is granted.
- If no Permit exists, **default DENY**. An explicit implementation may return NOT_APPLICABLE from the PDP, while the PEP must still block.

### Important Limitations

1. **The code is pseudocode.** `validatePolicyAtLoad` and `isValidatedScope` are undefined because they depend on each system's schema and policies. Validate enums, rule IDs, integer priorities, ranges, scopes, and predicate safety at load time.
2. **Context completeness** matters more than order: role/ACL/resource attributes must be verified; UNKNOWN results must never silently turn into NO_MATCH.
3. **Never accept `rule.match` closures from untrusted users.** Rules should be parsed/compiled from a safe DSL or executed inside a bounded policy engine, never executing arbitrary tenant-uploaded code.
4. Illustrative guardrails omit role revocation, platform scope, resource visibility, MFA, and policy provenance; these must be added per real design.
5. If a high-priority rule returns PERMIT, the engine may skip lower-group DENYs by definition of **priority-first**. Absolute DENYs must sit in a higher guardrail/combining layer, or switch to deny-overrides.
6. **Concurrency and TOCTOU:** a point-in-time PERMIT is insufficient for sensitive transactions if permissions/resources change before commit; check versions and re-evaluate within a consistency boundary.
7. Enforce time and resource limits during evaluation to guard against expensive predicates or loops. Timeouts must never yield PERMIT.

### Why Not Simply Sort and Return Immediately?

An error-prone code pattern:

~~~typescript
// WRONG if the system has not defined ties, UNKNOWN, and guardrails.
const sorted = rules.sort((a, b) => b.priority - a.priority);
for (const rule of sorted) {
  if (rule.match(input)) {
    return rule.effect;
  }
}
return "PERMIT"; // WRONG: fail open.
~~~

That pattern can bypass tenant boundaries, coerce UNKNOWN to false, resolve same-priority rules by array order, drop scopes/obligations, and PERMIT when no rule applies. **Precedence order alone is not enough to define a secure authorization engine.**

## 13. Linting and Static Analysis of Priority Rules

A policy editor should catch conflicts **before publish**. Important checks:

| Check | Issue Detected |
| --- | --- |
| Duplicate rule ID | Logs/audits cannot distinguish rules |
| Missing, non-integer, out-of-range priority | Non-deterministic evaluation order |
| Mistyped condition | Comparing subjectId to number or nonexistent field |
| Unreachable condition | Rule never evaluated because another always matches earlier |
| Permit shadows sensitive Deny | High-priority rule opens guardrail bypass |
| Deny shadows all Permits | Policy causes outage or always denies |
| Same-priority overlapping Permits | Conflicting or unclear scope/obligation merging |
| Permits missing data scope | Risk of overly broad queries |
| Permit action wildcard | Role granted unintended actions |
| Missing tenant/owner/ACL constraint | Cross-tenant, object-level bypass |
| Missing default deny | System falls into fail-open |
| Rule relies on attribute lacking authority | Evaluation UNKNOWN or accepts client data |
| Time-bound context rule with unbounded cache TTL | Stale Permit past policy cutoff |

### Detecting Shadowing

Example:

~~~text
R1 priority 900: PERMIT report:view for all authenticated users
R2 priority 500: DENY report:view if resource.classification=restricted
~~~

Under first-applicable, R2 can be completely shadowed. A linter can warn that **R1's match set subsumes R2's** with higher priority. However, for complex ABAC expressions, proving subsumption can be hard or undecidable in general; combine linting, static analysis, property-based tests, and human review.

### Evaluating Conflicts with a Decision Table

| R1 | R2 | Result under Priority-First | Questions for Reviewers |
| --- | --- | --- | --- |
| PERMIT 500 | DENY 900 | DENY | Should Deny be a permanent guardrail? |
| DENY 500 | PERMIT 900 | PERMIT | Is overriding the lower Deny acceptable? |
| PERMIT 500 scope D1 | PERMIT 500 scope D2 | Ambiguous, blocked | Should scopes intersect, union, or forbid conflict? |
| UNKNOWN 900 | PERMIT 500 | INDETERMINATE | Which attribute is missing and from which authority? |
| NO_MATCH 900 | PERMIT 500 | PERMIT | Were inputs fully checked for NO_MATCH? |
| No rule matches | Fallback | DENY | Is there no unintended default allow path? |

Expressions that directly or indirectly create a **broader PERMIT** after changing priorities must be treated as high-risk policy changes undergoing review/approval and testing.

## 14. Combining Multiple PERMITs: Scopes and Obligations Cannot Be Arbitrarily Merged

Two rules of the same priority may both return PERMIT yet differ in data:

~~~text
R1: PERMIT report:view, scope={departments:[D1]}, fields:[date,total]
R2: PERMIT report:view, scope={departments:[D2]}, fields:[date,customerEmail]
~~~

If the engine automatically **unions** scopes into D1+D2 plus `customerEmail`, the user receives broader access than either individual rule intended. If the engine automatically **intersects**, access may become empty or cause business failures. Therefore:

- In **first-applicable** engines, only the chosen rule's scope applies, but order/ties must be defined.
- In **combining-permits** engines, define scope union/intersection via specification and security tests.
- In engines **forbidding ambiguous permits**, return INDETERMINATE or block publishing when overlaps lack a defined resolution.

**Obligations must also have combining semantics.** One Permit requires AUDIT; another requires STEP_UP. Never choose the Permit with fewer obligations just because priorities tie or array order is convenient. If policy mandates global obligations, preserve them when selecting any rule. **A PERMIT is not enforced** until the PEP guarantees all necessary obligations for the current request.

### Row-Level and Field-Level Authorization Example

A finance user may view totals for D1 without seeing contact details. If the high-priority rule returns scope D1 and total fields, the PEP must push that scope into the query or serializer:

~~~sql
SELECT report_id, report_date, total_amount
FROM report_rows
WHERE tenant_id = $1
  AND report_id = $2
  AND department_id = ANY($3);
~~~

`tenantId` and the department list must come from the **verified principal/scope and PDP**, never directly from the request body as authorization grounds. If scope cannot be applied because the query builder fails, do not execute a broader query; fail closed.

## 15. Multi-Layer Priority: Platform, Tenant, and Policy Groups

Multi-tenant systems often have hierarchical policies:

~~~text
Platform guardrails
    -> Organization/tenant policy
        -> Service/action policy
            -> Resource-level ACL/ownership
                -> Context and obligations
~~~

This is **not simply an ordering achieved by assigning numbers from 1000 down to 100**. Each layer has a distinct role:

- Platform defines non-negotiable boundaries, e.g., never leaking another tenant's data.
- Tenant defines roles/groups and permissions permitted for delegation by the platform.
- Service/action policy checks specific functional permissions.
- Resource-level policy/ACL checks the target object and row/column scope.
- Context and obligations impose limits on time, device, approvals, and auditing.

A **tenant-local priority=1000** must not override a **platform deny** merely because its number is larger. Establish **explicit scopes and trust domains**, tested combining algorithms across policy sets, and restricted edit rights per layer.

### Delegated Policy Administration

Tenant Admin A may edit rules within tenant A's namespace, but must not:

- Alter global combining algorithms or disable mandatory guardrails.
- Grant themselves platform-level `policy:approve/publish`.
- Add wildcards affecting tenant B.
- Use a high priority to bypass separation-of-duties controls.

Permission to **edit priority** is itself a sensitive policy administration privilege. It must be authorized and audited just like editing effects or conditions, because changing priorities can alter large numbers of decisions without adding a new rule.

## 16. Caching, Versioning, and When Priorities Change

When an active rule's priority changes from 500 to 950, the policy **has new semantics** even though targets, predicates, and effects are unchanged. All cached PDP decisions based on the old policy must be invalidated via a trusted version/epoch.

~~~text
T0: policy v12
    R1 DENY priority 900
    R2 PERMIT priority 500
    Decision: DENY

T1: policy v13
    R1 DENY priority 900
    R2 PERMIT priority 950
    Decision under priority-first: PERMIT
~~~

If the PEP keeps using cached responses from policy v12 or vice versa, the system produces inconsistent results. Required practices:

1. **Version policy artifacts** together with combining algorithms and priority values.
2. Store **policyVersion, selectedRuleId, selectedPriority** with decisions for auditing.
3. Include policy version/epoch in cache keys or verify the current version before use.
4. Define activation timestamps and revocation SLAs across multi-instance/multi-region systems.
5. For sensitive actions, verify active policy and permissions at commit time rather than trusting stale cached PERMITs.

Cache poisoning, cache keys missing tenant or action, and delayed invalidation can silently invert priority outcomes. **A sound policy language cannot save a PEP using outdated decisions.**

### Policy Rollouts and Mixed Versions

PDP instance A may run v13 while instance B still runs v12. Before declaring a rollout complete, the system must know which instances loaded which version and whether they are permitted to serve old decisions for high-risk actions. Canary or shadow evaluation can compare outcomes, but unapproved candidates must never directly grant production access.

## 17. Auditing and Explainability of Priority Rule Decisions

When investigating an authorization incident, logging "PERMIT" or "DENY" alone is usually insufficient. You need **which policy version**, **which combining algorithm**, **which rule decided**, **what priority**, and **why mandatory bounds remained intact**.

A safe event might contain:

~~~json
{
  "eventType": "AUTHORIZATION_DECISION",
  "schemaVersion": 1,
  "eventId": "evt-pr-102",
  "decisionId": "dec-pr-210",
  "requestId": "req-991",
  "actorId": "user-alice",
  "tenantId": "tenant-a",
  "action": "report:export",
  "resourceType": "report",
  "resourceRef": "R17",
  "decision": "DENY",
  "reasonCode": "STRONG_AUTHENTICATION_REQUIRED",
  "policyId": "report-access",
  "policyVersion": "v12",
  "combiningAlgorithm": "highest-priority-deny-on-tie",
  "selectedRuleId": "deny-export-without-stepup",
  "selectedPriority": 800,
  "decisionSource": "PDP",
  "guardrailStatus": "PASSED"
}
~~~

`selectedRuleId` may be absent if the outcome came from a mandatory guardrail prior to rule evaluation; in that case log `evaluationStage=TENANT_GUARDRAIL` or an equivalent reason. With multi-layered policies, record which policy set was selected, not only the rule's numeric priority inside.

### Never Dump Full Policy Traces into General Logs

An internal trace can contain role lists, ACLs, employee attributes, classifications, device info, sensitive rules, and other tenants' metadata. Instead, record:

- Stable decision / primary `reasonCode`.
- Policy ID/version, combining algorithm/version, selected rule ID/priority, and correlation IDs.
- Reference/fingerprint of effective data scope, status of mandatory obligations if relevant.
- Cache hit/miss info and executed policy version.
- Timestamp, service/PEP/PDP, and separate business outcome status.

When full debugging is needed, use access-restricted, time-bounded diagnostic traces with secret scrubbing. Never log bearer tokens, cookies, OTPs, secrets, full principals, or report contents in audits. **Auditing and audit access** must also obey RBAC/ABAC/tenant isolation; a tenant B user must never download tenant A's policy traces.

### Separating Decision from Outcome

A PERMIT from a priority=500 rule does not guarantee the report exported successfully. Correlate:

~~~text
AUTHORIZATION_DECISION: PERMIT, selectedRule=R3, priority=500
EXPORT_JOB_CREATED: operation=export-18
EXPORT_JOB_FAILED: reason=DATA_SOURCE_TIMEOUT
~~~

If data querying or obligation validation fails, never overwrite the decision log with a fake DENY. Emit separate outcome events linked by `requestId`/`operationId` for traceability.

## 18. Anti-Patterns When Using Priority Rules

### 18.1. Using Priority Instead of Security Invariants

Setting cross-tenant DENY priority=999 and assuming it can never be bypassed. When someone adds PERMIT priority=1000, the boundary breaks. Fix: mandatory guardrails or a combining layer that local Permits cannot override.

### 18.2. Treating Larger Priority as Higher Privilege

Priority describes rule ordering, **not user trustworthiness**. An Admin role does not automatically bypass ACLs, tenants, data classifications, or resource states just because its rule has high priority.

### 18.3. Leaving Ties Undefined

Two rules share a priority, one DENY and one PERMIT; the engine picks by file order. Results change when a YAML formatter sorts keys. Fix: explicit tie rules or rejecting conflicting configs at publish time.

### 18.4. Treating UNKNOWN as False

An attribute provider fails so a DENY rule does not match, and the engine falls through to PERMIT. Fix: three-valued predicates, INDETERMINATE, and fail closed, paired with proper exception handling.

### 18.5. Letting Priority Beat Explicit Deny Without Review

A PERMIT priority=950 added after a cursory review disables a DENY priority=900. Fix: semantic diffing, shadowing checks, and approvals proportional to the actual permission shift.

### 18.6. Merging Two Permits into a Wider Scope

Two separate rules for D1 and D2 are automatically unioned despite no merging policy. Fix: defined and tested merge semantics; block ambiguous scopes by default.

### 18.7. Dropping Obligations When Picking a High-Priority Rule

PERMIT requires auditing and step-up, yet the PEP checks only `decision=true`. Fix: decisions include scope/obligations, and the PEP enforces them on the server for the current request.

### 18.8. Letting Tenants Edit Platform-Level Policies

A Tenant Admin adds a Permit in tenant policy with a higher priority than a global Deny. Fix: scope policy edit rights by namespace/trust domain; isolate combining across layers.

### 18.9. Failing to Version Priorities

A rule changes priority while cached PDP responses still hold the old Permit. Fix: every semantic change produces a policy revision; caches and audits bind to policy version.

### 18.10. Using Feature Flags or Frontend Instead of Enforcement

The Export button appears only for the right role, but the API skips policy checks; direct requests still export. Fix: server-side PEP checking action/resource and scope across all endpoints/jobs.

### 18.11. Unstable Sorting or Wrong Data Types

Priorities as strings `"100"` and `"20"` get sorted lexicographically or coerced inconsistently. Fix: integer schema types, deterministic comparators, boundary tests, and no ambiguous defaults.

### 18.12. Treating Simulation Output as Live Decisions

An unreviewed candidate policy runs in shadow mode and its PERMIT reaches the PEP. Fix: strictly separate **shadow-only** evaluation from active policies; only approved/activated policy versions are enforced.

## 19. Hands-on Scenario: Designing Priority Rules for a Multi-Tenant SaaS

Suppose the system has:

| Component | Description |
| --- | --- |
| Tenants A and B | Two data-isolated organizations |
| Alice | FinanceExporter in A, has ACL for R17, scope D1, standard session |
| Bob | FinanceExporter in A, no ACL on R17 |
| Carol | FinanceExporter in B, report rights in tenant B, no rights in A |
| Dave | Tenant Admin in A, requesting `report:delete` on R17 |
| R17 | Restricted report in A, status=active, contains D1/D2 |
| R18 | Restricted report in A, status=archived |
| Policy v12 | Highest-priority first, DENY wins on tie, mandatory tenant guardrail |

Active rules:

| Rule | Priority | Condition | Effect |
| --- | ---: | --- | --- |
| G1 | Outside priority | Resource must belong to principal's valid tenant | Guardrail DENY/INDETERMINATE |
| R1 | 900 | report:export and report archived | DENY |
| R2 | 800 | report:export restricted and assurance not strong | DENY |
| R3 | 500 | report:export, FinanceExporter, and valid ACL | PERMIT granted scope, audit |
| R4 | 400 | report:view, owner or read ACL | PERMIT granted scope |
| R5 | 0 | No other rule matches | DENY |

### Questions

1. Alice uses a standard session to export R17. What is the outcome and which rule decides?
2. Alice completes step-up to strong assurance and still has the R17 ACL. Can she export all of D1 and D2?
3. Bob has the FinanceExporter role but no ACL. May he export R17?
4. Carol swaps the resource ID in the URL to request A's R17. Even though R3 has priority 500, what happens?
5. Alice uses a strong session to export archived R18. Which rule wins?
6. A PERMIT priority 950 is added letting TenantAdmin export all reports. Could it nullify R1/R2?
7. `context.assurance` fails to load due to an attribute provider error. Can R2 be skipped to evaluate R3?
8. Another PERMIT priority 500 is added for Alice with scope D2, while R3 already PERMITs D1. If both match, how is it handled?
9. Dave is Tenant Admin; the frontend hides `report:delete`, but the API defaults to Permit on no match. What is the vulnerability?
10. Only R2's priority changes from 800 to 100. Are policy approval, a new version, and cache invalidation required?
11. Policy v13 is released, yet a PEP still serves a cached Permit from v12. How should this be handled?
12. R3 returns PERMIT for export, but the mandatory audit sink cannot record the event. Should it commit?

### Reference Answers

1. **DENY** by R2 priority 800 because restricted export lacks sufficient assurance. Never fall through to R3.
2. Permitted under R3 if all other conditions hold, **but only within effective scope D1**; step-up does not widen data scope.
3. **No**, functional role does not replace object ACL. Without a valid Permit rule, default DENY applies.
4. **DENY/not visible from G1** before priority evaluation; roles in B cannot read A's resources.
5. **DENY from R1 priority 900** due to archived state, even after step-up.
6. **Yes, there is risk**, because priority-first can select Permit 950 ahead of Deny 900/800. If mandatory, those conditions must reside in guardrails or combining semantics forbidding overrides.
7. **No.** This is UNKNOWN/INDETERMINATE and must fail closed instead of assuming the rule did not match.
8. Per the illustrative algorithm, two Permits with the same priority and differing scopes are ambiguous; return INDETERMINATE or block publish until vetted merge semantics exist.
9. **Fail-open and missing server enforcement.** Unmatched requests must default deny; hiding a button does not establish authorization.
10. **Yes.** Changing only the priority number can alter semantics, requiring review, testing, versioning, and cache invalidation.
11. Stale cache must be invalidated or rejected if its version fails current policy requirements. Sensitive actions may need fresh evaluation.
12. If organizational policy requires durable auditing before commit for sensitive exports, **do not commit** when the audit condition fails; use transactions/outbox or an equivalent protocol.

## 20. Priority Rule Test Matrix

Testing should cover **evaluator unit tests**, **policy integration tests**, and **API/PEP end-to-end tests**. Authorization results in logs are only part of the picture; verify actual returned data and side effects do not exceed permissions.

| Scenario | Expected Result |
| --- | --- |
| High-priority PERMIT, low-priority DENY under priority-first | PERMIT if no guardrail violated |
| High-priority DENY, low-priority PERMIT | DENY |
| DENY and PERMIT at same priority | DENY per defined tie rule |
| Two PERMITs at same priority, differing scopes | Reject policy or INDETERMINATE; never union arbitrarily |
| No rule matches | DENY via default deny |
| High-priority rule missing required attribute | INDETERMINATE; never use lower Permit |
| Condition returns wrong type/exception | INDETERMINATE and fail closed |
| Negative, NaN, string, or out-of-range priority | Policy load rejected |
| Duplicate rule ID | Policy publish blocked |
| Same target, two rules swapped in file order | Result unchanged thanks to tie semantics |
| Narrow rule with lower priority than broad Permit | Linter/impact review flags dangerous shadowing |
| Tenant B subject requests tenant A resource | Guardrail blocks before priority |
| Same role, different ACLs | Never reuse another user's Permit |
| Role hierarchy with broad role | Never bypasses mandatory Deny/tenant |
| Resource state archived | Blocking rule or guardrail blocks per policy |
| Time window/assurance changes | Fresh evaluation reflects context; never use stale cached Permit |
| PEP receives Permit with scope D1 | Query never returns D2; hidden fields never leak |
| PEP receives Permit with step-up/audit obligations | Does not execute when obligations unmet |
| Policy change alters only priority | New version, review, cache invalidation |
| Multiple platform/tenant policy sets | Tenant-local Permit never overrides platform guardrail |
| PDP error or attribute store timeout | Fail closed and log INDETERMINATE |
| Cache hit from old policy version | Never used for requests no longer valid |
| Concurrent revocation and admin operation | Verify permissions and version at commit boundary |
| CLI/job/background endpoint bypassing frontend | Still enforces PEP/authorization |
| Request contains client-claimed tenantId/role | Backend uses verified principal/resource |
| Audit of policy change | Records version, rule priority, author, approval, and publish result |

### TypeScript Test Examples

~~~typescript
describe("priority policy evaluator", () => {
  it("denies when a higher-priority DENY matches", () => {
    const decision = evaluatePriorityPolicy(
      fixture.request({
        action: "report:export",
        tenantId: "tenant-a",
        assuranceLevel: "standard"
      }),
      fixture.reportPriorityRules(),
      "policy-v12"
    );
    expect(decision.kind).toBe("DENY");
    if (decision.kind === "DENY") {
      expect(decision.selectedRuleId)
        .toBe("deny-export-without-stepup");
    }
  });

  it("does not use a lower PERMIT when upper rule is unknown", () => {
    const decision = evaluatePriorityPolicy(
      fixture.request({
        action: "report:export",
        tenantId: "tenant-a",
        assuranceLevel: null
      }),
      fixture.reportPriorityRules(),
      "policy-v12"
    );
    expect(decision.kind).toBe("INDETERMINATE");
  });

  it("never crosses tenant even if a PERMIT has maximum priority", () => {
    const decision = evaluatePriorityPolicy(
      fixture.request({
        action: "report:export",
        actorTenant: "tenant-b",
        resourceTenant: "tenant-a"
      }),
      fixture.permitAllRuleAtPriority(1000),
      "policy-v12"
    );
    expect(decision.kind).toBe("DENY");
  });

  it("does not change result when same-priority rules are reordered", () => {
    const input = fixture.request({
      action: "report:export",
      tenantId: "tenant-a"
    });
    const rules = fixture.conflictingRulesWithSamePriority();
    const first = evaluatePriorityPolicy(input, rules, "policy-v12");
    const second = evaluatePriorityPolicy(
      input,
      [...rules].reverse(),
      "policy-v12"
    );
    expect(first.kind).toBe(second.kind);
    expect(first.kind).toBe("DENY");
  });
});
~~~

The tests above are **illustrative code** depending on project-implemented fixtures. In practice, add integration tests verifying actual HTTP responses and live data; you cannot rely solely on an evaluator returning DENY if a repository still returns another tenant's resource. Never put sensitive data from policy engine traces into public assertion outputs.

### Property-Based Testing

Beyond case-by-case tests, properties can be expressed:

- Any two principals in different tenants must never gain permissions over each other's objects without a verified platform exception.
- Given the same policy version and trusted inputs, a pure evaluator must always return the same result.
- Reordering rules of **the same priority** must never alter the decision if tie semantics are order-independent.
- Removing a permission from a subject must never accidentally widen PERMIT scope unless the policy intentionally defines an inverse condition that was reviewed.
- Any UNKNOWN required context value affecting a blocking rule must never fall through to a lower PERMIT.
- When the policy version changes, cached decisions from older versions must not apply if no longer valid.

Property-based tests do not replace understanding policy semantics. If a property like "fewer roles ⇒ never more permissions" does not hold in the domain (e.g., conflicting SoD roles), write accurate conditional invariants rather than forcing the engine to satisfy a false assumption.

## 21. Checklist for Designing and Governing Priority Rules

- [ ] Clearly define whether higher or lower priority numbers take precedence, value range, and defaults.
- [ ] Define the combining algorithm: first-applicable, deny-overrides, or priority-first, and its applicability limits.
- [ ] Specify clear semantics for equal priority, rule conflicts, scope merging, and obligations.
- [ ] Distinguish MATCH, NO_MATCH, and UNKNOWN; never treat attribute errors as false.
- [ ] Enforce default deny and fail closed when policy lacks sufficient info to grant access.
- [ ] Place tenant/resource visibility, revocation, and mandatory denies in guardrails or mechanisms unoverridable by arbitrary Permits.
- [ ] Never substitute roles or priorities for ACL/ownership, data scope, and specific action checks.
- [ ] Draw rule targets/conditions from server-trusted subject/resource/context data.
- [ ] Ensure the policy DSL has schema/type validation, safe parsing, resource limits, and unique rule IDs.
- [ ] Lint for shadowing, overlaps, overly broad Permits, dead Denies, and risky semantic shifts.
- [ ] Require independent review/approval for priority changes, especially when widening permissions, dropping step-up, or crossing tenants.
- [ ] Version policies including priorities, combining algorithms, scopes, obligations, and guardrails.
- [ ] Enforce policy version/epoch strategies and revocation SLAs across PDP caches, multi-instance rollouts, and PEPs.
- [ ] Have the PEP still enforce scope, obligations, auditing, and near-commit checks for sensitive actions.
- [ ] Log `selectedRuleId`, `selectedPriority`, `reasonCode`, `policyVersion`, and decision without exposing tokens or sensitive data.
- [ ] Test DENY/PERMIT/tie/UNKNOWN, cross-tenant, cross-object, context boundaries, stale caches, concurrent revocations, and API/job bypasses.

**Key takeaway:** Priority rules are safe only when **precedence is transparently defined, the combining algorithm has deterministic semantics, missing data never yields Permit, and mandatory security boundaries cannot be overridden by an arbitrary high-priority rule**. Priority is a policy-expression tool; actual permissions must still be evaluated by subject, action, resource, and context, then enforced at the PEP with the right tenant, data scope, obligations, and policy version.
