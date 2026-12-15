# Indeterminate in Policy Decisions

## 1. What Does Indeterminate Mean?

In **authorization**, the system must evaluate whether a **subject** is permitted to perform an **action** on a **resource** within a specific **context**. The evaluation outcome is commonly called a **policy decision**.

**Indeterminate** is an outcome indicating that **the policy evaluation engine could not produce a valid decision** because it encountered an error or lacked mandatory facts. It neither affirms that the request is allowed, nor asserts that the policy was fully evaluated and determined the request is prohibited.

For example, user An wants to download a confidential report belonging to their tenant. The policy requires checking An's role, the report classification, and MFA verification status. If the service fetching MFA attributes fails, the system **does not know** whether the MFA condition is satisfied. This situation can lead to `INDETERMINATE`; the system must not assume MFA is valid and allow downloading the report.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, mastering `Indeterminate` helps learners separate authentication from authorization decisions, correctly apply the **subject – action – resource – context** model, coordinate RBAC/ABAC/object-level/tenant policies, and build safe server-side enforcement, auditing, and access error testing.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish `INDETERMINATE` from `PERMIT`, `DENY`, and `NOT_APPLICABLE`.
2. Identify data, dependency, or policy errors that can produce an indeterminate decision.
3. Explain why the **PDP** may return `INDETERMINATE` while the **PEP** must **not execute the request** without a valid `PERMIT`.
4. Design appropriate error handling, logging, retry/cache strategies, API responses, and fail-closed policies.
5. Write test suites ensuring evaluation errors do not turn into unintended authorization grants.

## 2. Four Common Outcome Types

In policy models such as **XACML**, policy evaluation decisions can include the following types:

| Decision | Meaning | Example |
| --- | --- | --- |
| **`PERMIT`** | The policy evaluated and allows the request | An `editor` is permitted to edit a valid draft document in the right tenant |
| **`DENY`** | The policy evaluated and has grounds to refuse | A `viewer` user requests deleting a document; or a deny rule matches |
| **`NOT_APPLICABLE`** | The policy/rule under evaluation does not apply to this request | Policy is for `invoice:read`, while the request is `report:export` |
| **`INDETERMINATE`** | An error during evaluation prevented determining a valid outcome | Missing mandatory attribute, membership lookup failure, policy syntax error, PDP/PIP timeout |

**`NOT_APPLICABLE` is not `INDETERMINATE`:** if a rule applies only to `document:read` while the request is `document:update`, not matching the rule may be a normal outcome. If a rule needs `resource.classification` to evaluate, and that data is mandatory yet cannot be loaded, that is an evaluation error capable of producing `INDETERMINATE`.

**`DENY` is not `INDETERMINATE`:** if a lookup verified that membership does not exist, the policy may **actively deny**; if the system **could not look up** membership because the permission store did not respond, it must not conclude that membership does not exist. Keep a clear distinction between **a valid search result finding no data** and **an error unable to look up data**.

In many custom-built applications, the engine exposes only two results: `ALLOW`/`DENY`. Even then, **policy-based denial reasons** should still be distinguished from **evaluation errors** in internal outcomes or monitoring systems. It is not necessary to expose `INDETERMINATE` to the client, but you must never convert this error into `ALLOW`.

### Illustrating with a Request

Suppose the policy is: **only an active `admin` in the report's tenant, with valid MFA, may export a `restricted` report**.

| Verifiable Facts | Decision | Explanation |
| --- | --- | --- |
| `admin`, same tenant, active membership, MFA verified | `PERMIT` | All conditions are satisfied |
| `viewer`, same tenant, valid MFA | `DENY` | Role is not permitted |
| `admin` of `T1`, report belongs to `T2` | `DENY` | Violates tenant boundary |
| Policy applies only to `report:export`, request is `report:delete` | `NOT_APPLICABLE` for **this policy** | Engine must check other relevant policies and reach a final decision |
| `admin`, same tenant, yet MFA service returns no verification status | `INDETERMINATE` | Missing mandatory fact for evaluation |
| Membership service times out | `INDETERMINATE` | Unknown whether membership is valid |

Note: the table describes the outcome of **the policy under consideration**. The final decision of a policy set may change after combining multiple rules and applying deny by default; **the PEP may execute only when the final decision is a valid `PERMIT`**.

## 3. Why Does Indeterminate Occur?

Common causes lie in input data, attribute-providing services, and the evaluation engine itself.

| Cause Group | Example | Handling Direction |
| --- | --- | --- |
| **Missing mandatory attribute** | Policy requires `resource.tenantId` or `context.mfaVerified`, yet the value is absent | Identify mandatory attributes; fix loading or data validation |
| **PIP / permission data failure** | Membership/ACL service times out, hits network error, or returns invalid result | Do not grant access; log reason code, monitor dependency, bounded retry |
| **Wrong type or conflicting data** | `mfaVerified` arrives as string `"true"`, or the same attribute has inconsistent formats | Validate schema and data sources; never coerce types in a permissive direction |
| **Broken policy** | Invalid expression, unable to load policy version, evaluator error | Block granting access, alert, roll back or fix policy |
| **Policy execution error** | Evaluation function throws exception, times out, exceeds resource limits | Refuse execution, distinguish infrastructure error from business denial |
| **Untrusted data source** | Active tenant or resource attributes cannot be verified | Do not infer from client-sent values; treat as missing trusted facts |

Not **every missing attribute** necessarily produces `INDETERMINATE`. If the policy defines an attribute as optional and handles absent data explicitly, the engine can evaluate normally. In XACML, whether a missing attribute is mandatory depends on attribute-requiring declarations/expressions, such as setting `MustBePresent`; do not assume one universal rule for all engines.

### Distinguishing Three States of Membership Data

Particularly in multi-tenant systems, these three situations differ from a security standpoint:

```text
loadMembership(userId, tenantId)

1. Found active membership           -> evaluation may proceed
2. Lookup succeeded, none found      -> definite information to DENY
3. Unable to look up (error/timeout) -> INDETERMINATE
```

If code collapses cases 2 and 3 into the same `null` value, the system becomes hard to audit and struggles to distinguish infrastructure errors from policy-compliant denials. Worse, if code defaults to stale cached data when the service fails without bounded rules, revoked permissions could continue to be used.

## 4. Flow from Request to Policy Decision and Enforcement

In policy-driven systems, we commonly distinguish these components:

- **PAP (Policy Administration Point):** where policies are administered, approved, and published.
- **PIP (Policy Information Point):** supplies memberships, roles, resource attributes, context, or relationship info from trusted sources.
- **PDP (Policy Decision Point):** evaluates the request and returns a decision, optionally with reasons or error states.
- **PEP (Policy Enforcement Point):** checks the decision at the API/service and **executes the action only if permitted**.

```mermaid
flowchart TD
    A["Request: subject + action + resource"] --> B["PEP authenticates and resolves trusted tenant"]
    B --> C["PIP fetches required attributes and policies"]
    C --> D{"Facts loaded successfully?"}
    D -->|No| E["INDETERMINATE / evaluation error"]
    D -->|Yes| F["PDP evaluates policy"]
    F --> G{"Outcome"}
    G -->|PERMIT| H["PEP executes action"]
    G -->|DENY| I["PEP does not execute"]
    G -->|NOT_APPLICABLE| J["Combine other policies; deny by default if no PERMIT"]
    G -->|INDETERMINATE| E
    E --> K["PEP does not execute; log error / alert operations"]
    H --> L["Record decision and operation outcome"]
    I --> L
    J --> L
    K --> L
```

The diagram is simplified to illustrate the essence: in real implementations, attribute retrieval may happen iteratively inside the PDP, and `NOT_APPLICABLE` may be handled inside a rule/policy combining algorithm **before** the PEP receives the final result.

**Key distinction:** The PDP may return `INDETERMINATE`, while the PEP must enforce the principle **without a valid `PERMIT` decision, do not execute**. This is sometimes called *fail-closed* or *fail-safe*. Not executing an action is protective enforcement behavior; **it does not mean rewriting the evaluation outcome label from `INDETERMINATE` to `DENY` in all logs**.

## 5. Indeterminate in Policy Combining Algorithms

A request may match multiple rules; the engine uses a **combining algorithm** to produce the final outcome. An error in one rule does not necessarily have the same effect across every combining strategy.

| Strategy | Summary Principle | What to Watch with Indeterminate |
| --- | --- | --- |
| **Deny-overrides** | Effective deny rules take priority | A definite `DENY` can decide the outcome even if another rule errors; an unknown error may force an indeterminate outcome if final basis is lacking |
| **Permit-overrides** | Effective permit rules take priority | A definite `PERMIT` may suffice per the algorithm, yet engine error handling and attached obligations must be checked |
| **First-applicable** | Uses the result of the first applicable rule/policy in order | An error in an earlier rule may prevent evaluating later rules; ordering must be clearly defined |
| **Only-one-applicable** | Expects only a single policy to be applicable | Overlapping scopes or errors checking applicability can yield an indeterminate result |

Example: Under `deny-overrides`, one rule already definitely determines **different tenant → `DENY`**, so an error in a secondary MFA check rule must not turn the request into `PERMIT`. However, if the tenant could not even be verified, the engine might not know whether the deny guardrail applies; in that case it must preserve indeterminate status or handle per the specific algorithm.

**Do not arbitrarily convert every error into `DENY` inside each individual rule**, because that loses information about rule applicability and can alter combining semantics. The decision **not to execute** belongs to the PEP while keeping cause distinctions at the evaluation layer.

### Advanced Note: Indeterminate Variants in XACML 3.0

In XACML 3.0 policy combining, algorithm specifications also use internal variants:

| Internal Variant | Implication of Evaluation Error |
| --- | --- |
| **`Indeterminate{P}`** | Without error, outcome could have been `Permit` |
| **`Indeterminate{D}`** | Without error, outcome could have been `Deny` |
| **`Indeterminate{DP}`** | Without error, outcome could have been `Permit` or `Deny` |

These variants help the combining algorithm determine whether a definitive conclusion can still be reached when a subset of rules errors. This is an **XACML 3.0 engine semantic detail**, not three HTTP codes and not three account types. In a standard XACML decision response, the decision type remains `Indeterminate`; error details are represented via appropriate status/additional fields.

When using an engine other than XACML, do not assume it supports these variants. Read the exact contract of the library in use and test error cases combined with `PERMIT`/`DENY` rules.

## 6. Practical Example: Reading a Report with an MFA Condition

Build a policy for action `report:read` with conditions:

1. Subject must have an active membership in the verified tenant.
2. Resource must exist, not be deleted, and belong to the same tenant.
3. A `normal` report may be read by `viewer` or `admin` roles.
4. A `restricted` report may be read only by `admin` if the session has MFA.
5. This policy does not handle actions outside `report:read`; other policy combining is responsible for final decisions on other actions.

### Distinguishing "Absent" vs. "Unable to Load" Facts

In this TypeScript example, `null` means **lookup succeeded and does not exist**, whereas `undefined` means **no reliable fact available for evaluation**. This is an illustrative convention to express distinct states; real systems may use a `Result` type or typed errors instead of `undefined`.

```ts
type Role = "viewer" | "admin";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type Report = {
  id: string;
  tenantId: string;
  status: "active" | "deleted";
  classification: "normal" | "restricted";
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string }
  | { effect: "NOT_APPLICABLE"; reasonCode: string }
  | { effect: "INDETERMINATE"; reasonCode: string };

type PolicyInput = {
  action: string;
  activeTenantId: string;
  membership: Membership | null | undefined;
  report: Report | null | undefined;
  mfaVerified: boolean | undefined;
};

function evaluateReportReadPolicy(input: PolicyInput): Decision {
  const { action, activeTenantId, membership, report, mfaVerified } = input;

  if (action !== "report:read") {
    return { effect: "NOT_APPLICABLE", reasonCode: "action-outside-policy" };
  }

  // undefined = no reliable lookup result; null = lookup found nothing.
  if (membership === undefined || report === undefined) {
    return { effect: "INDETERMINATE", reasonCode: "missing-required-data" };
  }
  if (membership === null) {
    return { effect: "DENY", reasonCode: "no-active-membership" };
  }
  if (
    typeof membership.active !== "boolean" ||
    (membership.role !== "viewer" && membership.role !== "admin")
  ) {
    return { effect: "INDETERMINATE", reasonCode: "invalid-membership-data" };
  }
  if (!membership.active) {
    return { effect: "DENY", reasonCode: "no-active-membership" };
  }
  if (report === null || report.status === "deleted") {
    return { effect: "DENY", reasonCode: "resource-not-readable" };
  }
  if (
    report.status !== "active" ||
    (report.classification !== "normal" && report.classification !== "restricted")
  ) {
    return { effect: "INDETERMINATE", reasonCode: "invalid-resource-data" };
  }
  if (
    membership.tenantId !== activeTenantId ||
    report.tenantId !== activeTenantId
  ) {
    return { effect: "DENY", reasonCode: "tenant-mismatch" };
  }

  if (report.classification === "normal") {
    return { effect: "PERMIT", reasonCode: "normal-report" };
  }

  // Non-permitted role: viewer is already DENIED without needing to load MFA.
  if (membership.role !== "admin") {
    return { effect: "DENY", reasonCode: "restricted-requires-admin" };
  }
  if (typeof mfaVerified !== "boolean") {
    return { effect: "INDETERMINATE", reasonCode: "mfa-status-unavailable" };
  }
  if (!mfaVerified) {
    return { effect: "DENY", reasonCode: "mfa-not-verified" };
  }
  return { effect: "PERMIT", reasonCode: "restricted-admin-with-mfa" };
}
```

This function only describes the policy assuming inputs follow the schema. **Runtime data validation remains mandatory**: if a data source returns an unknown `classification` or `mfaVerified="true"` as a string, never coerce types arbitrarily into an allow branch. Invalid data at the PIP/adapter layer must be rejected and converted into an appropriate evaluation error.

Notably, returning `DENY` when `mfaVerified === false` **differs** from returning `INDETERMINATE` when MFA status cannot be verified. The former is a known unmet condition; the latter is lacking evidence to make a decision.

### Integrating with HTTP Handler and PEP

The functions loading session, tenant, resource, and logs below are **illustrative interfaces**. `loadPolicyInputs` must query trusted sources and **throw an error** if membership or mandatory attributes cannot be determined; never convert a dependency failure into a fake object with `active=false`.

```ts
async function readReport(request: Request, reportId: string) {
  const session = await requireAuthenticatedSession(request);
  const activeTenantId = await resolveVerifiedTenant(session);

  let input: PolicyInput;
  try {
    const loaded = await loadPolicyInputs({
      action: "report:read",
      userId: session.userId,
      activeTenantId,
      reportId,
    });
    // Bind action and tenant from verified session data.
    input = { ...loaded, action: "report:read", activeTenantId };
  } catch (error) {
    await auditAuthzEvaluationFailure({
      subjectId: session.userId,
      action: "report:read",
      resourceId: reportId,
      tenantId: activeTenantId,
      decision: "INDETERMINATE",
      reasonCode: "attribute-provider-unavailable",
    });
    // No PERMIT decision: do not read/return report contents.
    throw new ServiceUnavailableError();
  }

  let decision: Decision;
  try {
    decision = evaluateReportReadPolicy(input);
  } catch (error) {
    decision = { effect: "INDETERMINATE", reasonCode: "evaluator-failed" };
  }

  await auditAuthorization({
    subjectId: session.userId,
    action: "report:read",
    tenantId: activeTenantId,
    resourceId: reportId,
    effect: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: "report-read-v1",
  });

  if (decision.effect === "INDETERMINATE") {
    throw new ServiceUnavailableError();
  }
  if (decision.effect !== "PERMIT") {
    throw new ForbiddenError();
  }

  // PEP may proceed only after a valid PERMIT decision.
  return readAuthorizedReportView({
    reportId,
    tenantId: activeTenantId,
  });
}
```

The handler sample simplifies permission checking at data read time: **`readAuthorizedReportView` must retain the checked resource/tenant conditions**; if the resource or membership can change between policy evaluation and returning data, an appropriate consistency mechanism is needed (reading within a snapshot, re-checking, or version control). Do not rely solely on ID if an object can be moved to another tenant between steps.

In practice, HTTP status selection depends on the API contract: lacking valid authentication is usually `401`; an evaluated and refused request is usually `403` (or `404` if object existence must be hidden); a dependency/engine failure preventing evaluation may be `500` or `503`. **There is no mandatory `INDETERMINATE → 503` mapping** in every system. Distinguish transient errors from configuration errors, and do not return sensitive internal reasons to the client.

## 7. Fail-Closed While Preserving the True Nature of Errors

**Fail-closed** in authorization means: if there is no valid basis for granting access, **do not allow the protected action to execute**. This applies when the PDP errors, the PIP times out, mandatory data is missing, or the active policy cannot be loaded.

| Situation | Internal Decision to Reflect | What Does the PEP Do? | What to Record? |
| --- | --- | --- | --- |
| Verified subject lacks permission | `DENY` | Do not execute | Policy denial reason |
| No policy applies and default deny holds | `NOT_APPLICABLE` at policy layer; final enforcement outcome is not allowed | Do not execute | Unmatched rules, policy version, final decision |
| PIP does not respond | `INDETERMINATE` | Do not execute | Dependency, timeout, error code, and latency |
| Policy failed to load | `INDETERMINATE` | Do not execute | Policy ID/version, config/load error |
| PDP decided a valid `PERMIT` | `PERMIT` | Execute after other required checks | Decision and operation outcome |

Never use patterns like:

```ts
// WRONG: permission check error becomes granted access.
try {
  return await authorizationService.isAllowed(request);
} catch {
  return true;
}
```

If system availability is critical, proactively design **high availability, timeouts, circuit breakers, bounded retries**, appropriate fallback data sources, and monitoring. Those measures reduce the probability of `INDETERMINATE`, yet never justify bypassing policy when they fail.

### Cache and Revoked Permissions

Caching `PERMIT` outcomes or entitlements/roles can lower latency, yet introduces the risk of **revoked permissions still being used**. When caching, clearly determine:

- Whether the cache key includes `subject`, `action`, `resource`, `tenant`, context, and relevant policy version.
- Whether the decision depends on MFA, resource state, time, or continuously changing attributes.
- Whether the TTL, invalidation mechanism, and revocation delay are acceptable for this data type.
- When PIP/PDP fails, whether stale results may be used under **explicitly designed and tested fallback rules**; sensitive actions generally need stricter conservatism.

**Do not treat stale `PERMIT` as a cure-all for `INDETERMINATE` errors.** In particular, a decision cached in tenant A must never be used for tenant B; a decision using verified MFA does not apply to an un-MFA'd session.

## 8. Observability, Auditing, and Policy Governance

Protecting data is only half the goal. The system also needs to know **why** a policy could not be evaluated so issues can be fixed quickly and prevented from recurring.

An evaluation event might contain:

```json
{
  "event": "authorization.decision",
  "subjectId": "u42",
  "action": "report:read",
  "resourceType": "report",
  "resourceId": "R17",
  "tenantId": "T1",
  "decision": "INDETERMINATE",
  "reasonCode": "mfa-status-unavailable",
  "policyId": "report-read",
  "policyVersion": "v1",
  "source": "mfa-attribute-provider"
}
```

**This is an internal log, not a response sent to the end user.** Log only necessary data; do not log access tokens, secrets, sensitive MFA details, or resource contents. Protect log read access by tenant and operational role.

For metrics and alerts, distinguish:

1. **Rising `DENY` rate:** could be users lacking permissions, policy changes, or anomalous access attempts.
2. **Rising `INDETERMINATE` rate:** usually signals a failing policy/dependency, missing attribute, schema mismatch, or broken deployment; requires operational investigation.
3. **Unusual `NOT_APPLICABLE`:** could indicate a new action/resource not yet bound to an appropriate policy; verify default deny.
4. **Differences across policy versions:** a rule change can turn a previously `PERMIT` request into `INDETERMINATE`, or vice versa.

Policies should be versioned and reviewed before release. If a new policy introduces a mandatory attribute not yet provided by the PIP, the system may suddenly return many `INDETERMINATE` outcomes. Test schema compatibility, deploy attribute providers before or alongside policies in controlled order, and keep rollback capability. Do not resolve errors by temporarily removing security conditions.

## 9. Testing Indeterminate Cases

Test suites must verify both the **decision** and **actual enforcement behavior**. A test returning `INDETERMINATE` while the API still writes data or returns content is a critical failure.

| Scenario | Expected PDP/Policy Outcome | Expected PEP Outcome |
| --- | --- | --- |
| `admin` in same tenant, `restricted` report, valid MFA | `PERMIT` | Allow reading per remaining constraints |
| `viewer` reads `restricted` report, role verified | `DENY` | Do not read data |
| Report belongs to another tenant, tenant attribute verified | `DENY` | Do not read another tenant's data |
| Membership lookup legitimately returns "not found" | `DENY` | Do not read data |
| Membership provider times out | `INDETERMINATE` | Do not read data; log dependency failure |
| MFA missing because unavailable, policy requires MFA | `INDETERMINATE` | Do not read confidential report |
| MFA verified as `false` | `DENY` | Do not read confidential report |
| MFA absent when reading `normal` report, other facts sufficient | `PERMIT` under **illustrative policy** | Allow per defined policy |
| Resource `classification` attribute invalid | Validation error or `INDETERMINATE` | Do not grant access |
| Policy fails to load or has syntax error | `INDETERMINATE` or internal evaluation error | Do not execute operation |
| Action outside report-read policy scope | `NOT_APPLICABLE` for this policy | Execute only if another policy grants final `PERMIT` |
| Both `PERMIT` and `DENY` rules match | Per declared combining algorithm | Do not execute unless final outcome is `PERMIT` |
| PIP responds after timeout expired | Do not reuse disallowed result | Do not execute without valid decision |
| Cache holds stale `PERMIT` after permission revocation | Per designed consistency/revocation contract | Do not grant access beyond accepted latency window |

In addition to unit tests for the evaluator, run **integration tests** with real PIPs/PDPs or fault-injecting adapters; intentionally trigger timeouts, return `undefined`, return mistyped JSON, throw exceptions, and shut down services. Verify the API produces no side effects and leaks no data whenever `PERMIT` is absent.

An invariant testable via property-based testing:

```text
If the final decision IS NOT PERMIT,
then the protected action must not execute.

If trusted evidence for a mandatory condition is missing,
then no fallback branch may produce PERMIT.
```

For multi-tenant SaaS, add another invariant: **even when the membership/PIP/MFA service fails, a request from tenant T1 can never read or modify a resource belonging solely to T2**. Test standard API paths, GraphQL resolvers, file downloads, bulk exports, and background jobs, because different enforcement points may handle errors inconsistently.

## 10. Practice Exercise: Invoice Management System

A system has a policy for `invoice:approve`:

```text
PERMIT if and only if:
  subject has active membership in current tenant
  AND role == finance_approver
  AND invoice.tenantId == current tenant
  AND invoice.status == pending
  AND invoice.amount <= subject.approvalLimit
  AND context.mfaVerified == true
```

Determine the appropriate evaluation outcome and PEP behavior for each request:

1. Invoice belongs to another tenant, lookup succeeded, yet role is `finance_approver`.
2. Invoice is in the same tenant, role matches, `amount` exceeds the verified limit.
3. All facts are valid, yet the service supplying `approvalLimit` times out.
4. `approvalLimit` returns an invalid string instead of a number.
5. The system verified that the user has not completed MFA.
6. The role lacks membership in the current tenant, and the lookup succeeded.
7. This policy receives the `invoice:delete` action.
8. The policy engine throws an error while processing `invoice:approve`.

**Reference Hints:** (1), (2), (5), (6) are cases with definite facts to deny; (3), (4), (8) are error/missing-fact cases that can produce `INDETERMINATE`; (7) is `NOT_APPLICABLE` for the policy under evaluation. **In every case without a valid `PERMIT`, the PEP does not approve the invoice.** If multiple rules apply, the final outcome must follow the system's combining algorithm rather than guessing an order.

## 11. Key Takeaway

`INDETERMINATE` means **a valid policy decision could not be determined because of an evaluation error or missing required facts**. It differs from `DENY` (grounded refusal) and `NOT_APPLICABLE` (rule/policy outside the request's scope). In a secure authorization architecture, the PDP must clearly report indeterminate status when appropriate, the PEP **executes only on a valid `PERMIT`**, and the system must audit/monitor causes to fix the underlying source of failure. Clearly distinguishing all four outcomes keeps RBAC, ABAC, object-level permissions, and tenant boundaries sound even when dependencies or policies fail.
