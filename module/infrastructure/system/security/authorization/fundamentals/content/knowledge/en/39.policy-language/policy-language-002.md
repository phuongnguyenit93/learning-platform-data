# Permit and Deny Effects in Policy Languages

In an authorization system, a policy can express that **an action is allowed** or that **an action is denied**. The two common rule effects are `Permit` and `Deny`. They may sound like just two Boolean values, but interpreting them becomes complex when no rule applies, multiple rules conflict, attributes needed for evaluation are missing, or the policy service experiences a failure.

This lesson belongs to the **Policy language** chapter of the **`SECURITY_AUTHORIZATION_FUNDAMENTALS`** module. The goal is to understand how to represent and combine `Permit`/`Deny` effects in decisions based on **subject – action – resource – context**, applying them to RBAC, ABAC, object-level permissions, and tenants, server-side enforcement, policy versioning, audit logging, and testing for access vulnerabilities.

Running example: in a multi-tenant document management application, a user with the `editor` role may update eligible documents in their tenant, but **must not update locked documents**. These two rules can produce one `Permit` and one `Deny` for the same request. The system must know which effect wins and ensure the final decision is enforced on the server.

## 1. Permit and Deny Are Rule Effects

An **effect** describes the outcome a rule intends to apply **when the rule's target and condition are satisfied**:

- **`Permit`**: the rule contributes an allow decision. Example: a user with the `editor` role in tenant A is allowed to update an `internal` document belonging to tenant A.
- **`Deny`**: the rule contributes a deny decision. Example: forbid updating a document when `resource.locked = true`, even if the subject holds the `editor` role.

A rule typically contains the following components:

| Component | Meaning | Example |
| --- | --- | --- |
| `id` | Rule identifier for governance and auditing | `deny-update-locked` |
| `target` | Restricts subject/action/resource types or applicability scope | `action = document:update` |
| `condition` | Boolean expression over verified attributes | `resource.locked = true` |
| `effect` | Outcome of the rule when it applies | `Deny` |
| `metadata` | Version, description, source, and governance info | `revision = 12` |

Not every request matches every rule. Therefore, a **`Deny` from a matching rule** differs from **default deny when no allowing rule is found**. This distinction matters for explaining decisions and designing combining algorithms.

In some policy languages, effect names may be `permit`/`deny`, `allow`/`deny`, or an equivalent data type. This lesson uses `Permit` and `Deny` as general concepts; exact syntax depends on the engine.

## 2. Evaluation Outcomes: More Than Two States

When designing a PDP (*Policy Decision Point*), separate the following outcomes:

| Outcome | Meaning | May Execute Action? |
| --- | --- | --- |
| **`Permit`** | Determined that policy allows the request | Yes, provided other mandatory constraints are also met |
| **`Deny`** | An applicable rule denies, or the combined final decision is deny | No |
| **`NotApplicable`** | No rule applies within the evaluated scope | No, when the system uses deny by default |
| **`Indeterminate`** | Unable to determine effect due to missing required data, policy error, or evaluator error | No; must fail safely and log the error |

These four states are an **illustrative evaluation model**. Some standards/engines may subdivide `Indeterminate` or use other outcomes. Nevertheless, three business distinctions must always remain clear:

1. **Rule does not apply:** target does not match, or condition is valid and evaluates to `false` → `NotApplicable`.
2. **Rule denies:** target matches, condition is `true`, and effect is `Deny` → `Deny`.
3. **Unable to evaluate:** condition requires a trusted attribute that the system cannot obtain → `Indeterminate`, never silently converted to `Permit`.

Example with the rule "forbid updating locked documents":

| Request | Rule Evaluation |
| --- | --- |
| Update document with `locked=true` | `Deny` |
| Update document with `locked=false` | `NotApplicable` for this rule alone |
| Read document, not update | `NotApplicable` because the `action` target does not match |
| Update document, but `locked` is unknown due to data loading error | `Indeterminate` |

`NotApplicable` **is not equivalent** to `Permit`. For instance, the rule forbidding updates to locked documents returns `NotApplicable` for unlocked documents; the user still needs a rule permitting updates.

## 3. From Request to Final Decision

```mermaid
flowchart TD
    A[HTTP request] --> B[Authenticate subject]
    B -->|Invalid| X[401 / stop request]
    B -->|Valid| C[Load trusted tenant and resource]
    C -->|Outside visible scope| N[404 per policy]
    C -->|Resource found| D[PEP sends subject + action + resource + context]
    D --> E[PDP selects applicable rule set]
    E --> F[Check targets and conditions]
    F --> G{Combine rule outcomes}
    G -->|Permit| H[PEP executes under controls]
    G -->|Deny| I[PEP blocks and audits]
    G -->|NotApplicable| J[Deny by default]
    G -->|Indeterminate| K[Block and report evaluation error]
    H --> L[Audit business outcome]
```

Here:

- **PEP** (*Policy Enforcement Point*) resides at the executing server/API/service and is responsible for blocking the operation.
- **PDP** (*Policy Decision Point*) evaluates policies; it returns a decision and does not directly modify application data.
- **PIP** (*Policy Information Point*), if the architecture uses this term, supplies attributes from trusted identity, membership, resource, or context sources.
- **Policy repository** stores/versions the rules; the PDP must know which version it is using.

Do not use Boolean `true`/`false` for every step because it makes it easy to confuse "rule did not match" with "rule denied", or confuse an evaluator error with a normal decision. The contract between PDP and PEP should define explicit result types and handling rules for uncertain cases.

## 4. Example Rules with RBAC, ABAC, and Tenant

Suppose tenant A has the following policy:

1. `Deny` when a subject attempts to update a document belonging to another tenant.
2. `Deny` when the document is locked.
3. `Permit` when the subject is an `editor` in the current tenant, the document is unlocked, and it belongs to the same tenant.
4. `Permit` when the subject is the document owner, the document is unlocked, and it belongs to the same tenant.
5. If no `Permit` rule matches, **deny by default**.

An illustrative declarative representation:

```json
{
  "policyId": "document-update",
  "revision": 12,
  "scope": "tenant:A",
  "combiningAlgorithm": "deny-overrides",
  "defaultDecision": "Deny",
  "rules": [
    {
      "id": "deny-cross-tenant",
      "effect": "Deny",
      "target": { "action": "document:update" },
      "when": { "subject.tenantId != resource.tenantId": true }
    },
    {
      "id": "deny-locked",
      "effect": "Deny",
      "target": { "action": "document:update" },
      "when": { "resource.locked": true }
    },
    {
      "id": "permit-editor",
      "effect": "Permit",
      "target": { "action": "document:update" },
      "when": {
        "subject.rolesInTenant contains": "editor",
        "subject.tenantId == resource.tenantId": true,
        "resource.locked": false
      }
    },
    {
      "id": "permit-owner",
      "effect": "Permit",
      "target": { "action": "document:update" },
      "when": {
        "subject.id == resource.ownerId": true,
        "subject.tenantId == resource.tenantId": true,
        "resource.locked": false
      }
    }
  ]
}
```

**Note:** This is **conceptual JSON for illustration**, not the standard syntax of a specific policy engine. Condition keys are written for learner readability; production requires defining schemas, operators, data types, and missing-attribute handling before feeding such documents into an evaluator.

Also note: a tenant-based `Deny` rule is an **additional defense layer**. Services must still enforce tenant boundaries at the resource query layer so metadata of out-of-scope objects is not leaked before the PDP runs.

### Interpretation Examples

| Subject | Resource | Relevant Condition | Final Result with `deny-overrides` |
| --- | --- | --- | --- |
| Editor at A | Document A, unlocked | `permit-editor` matches | `Permit` |
| Editor at A | Document A, locked | `deny-locked` matches | `Deny` |
| Editor at B | Document A | `deny-cross-tenant` matches | `Deny` |
| Viewer at A, not owner | Document A, unlocked | No matching `Permit` | `Deny` by default |
| Owner at A, without editor role | Document A, unlocked | `permit-owner` matches | `Permit` |
| Editor at A | Unable to verify `locked` | Cannot evaluate required condition | `Indeterminate`; PEP stops |

In the table, checking `rolesInTenant` always uses roles from the **verified tenant**, never an aggregated list of the user's roles across all tenants.

## 5. When Multiple Rules Conflict: Combining Algorithms

A single request can match multiple rules simultaneously. For example, an `editor` tries to update a locked document: the role rule says `Permit`, while the lock rule says `Deny`. A **combining algorithm** determines the overall effect of the rule set.

| Algorithm | Interpretation | When to Consider |
| --- | --- | --- |
| **Deny-overrides** | An applicable `Deny` takes precedence over `Permit`; must safely handle `Indeterminate` that could affect the outcome | Policies with mandatory prohibitions, tenant isolation, sensitive data |
| **Permit-overrides** | An applicable `Permit` takes precedence over `Deny` per engine semantics | Tightly designed and risk-assessed exception workflows |
| **First-applicable** | Picks the effect of the first applicable rule in a defined order | Systems where rule order is strictly governed, reviewed, and tested |
| **Only-one-applicable** | Accepts only one applicable rule; multiple applicable rules indicate a conflict to resolve | Preventing overlaps and forcing policy authors to keep conditions disjoint |

No single algorithm is "right for every situation." Each approach must precisely define `NotApplicable` and `Indeterminate`. For example, an evaluator using deny-overrides where a Deny rule hits an evaluation error cannot arbitrarily pick another Permit as the final result; if the errored rule might have denied, safe handling is `Indeterminate` (unless a definite Deny already came from another rule).

### Two Cases to Distinguish

**Case A — definite Deny:** `deny-locked` returns `Deny`, `permit-editor` returns `Permit`. Under deny-overrides, the result is `Deny`.

**Case B — unknown Deny due to error:** failing to load `resource.locked` causes `deny-locked` to return `Indeterminate`, while another Permit rule could match. A cautious combiner must resolve to `Indeterminate` or a safe deny state per specification, never silently returning `Permit`.

Standards such as XACML define more detailed outcome variants and combining algorithms. When using a specific engine, verify the **exact specification and implementation version**, rather than inferring behavior from the algorithm name alone.

## 6. Deny by Default and Explicit Deny

**Deny by default** is the principle that if the system lacks a verified basis to allow a request, the PEP does not execute it. It differs from an **explicit Deny rule**.

- **Explicit Deny:** policy states an explicit prohibition, e.g., "locked documents must not be edited."
- **Implicit/default deny:** no valid Permit exists for that action, e.g., `viewer` has no document-update rule.
- **Indeterminate:** unable to determine authorization due to error; the action must halt, but operational audits need to know this was an evaluation error rather than a valid policy `Deny`.

Deny by default provides safety when adding new resources, endpoints, or roles. If an API does not yet have a rule for `report:export`, it must not allow exports just because the user has `document:read` or a role named "manager."

**"Having one Permit rule" is not enough** if the policy also has an applicable Deny under the combining algorithm, if the context is untrusted, or if the PEP has not performed mandatory checks. The final result must be computed from the entire active rule set in scope and enforced on the server.

## 7. Separating Effects from HTTP and Business Outcomes

`Permit`/`Deny` are authorization outcomes; HTTP status codes are how an API communicates processing results. These two layers should not be conflated:

| Situation | Authorization Decision | Common HTTP Status | Meaning |
| --- | --- | --- | --- |
| Missing or invalid token | Not yet authenticated for evaluation | `401 Unauthorized` | Authentication required |
| Authenticated, rule forbids action | `Deny` | `403 Forbidden` | Insufficient permissions |
| Resource outside visible tenant | Do not reveal resource; may reject before PDP | `404 Not Found` | Conceal existence per policy |
| No rule applies | `NotApplicable` → default deny | `403` or `404` per policy | No basis to grant permission |
| Evaluator/attribute source fails | `Indeterminate` | Standardized `500`/`503` | System error, must not execute |
| Policy `Permit`, DB write fails | `Permit` | `500` or appropriate business error | Authorized, but operation did not succeed |

Note that **`Permit` does not mean data was successfully modified**. A transaction may roll back after the permission check. Auditing should separate the authorization decision from the actual outcome of the action.

## 8. TypeScript Example: Simple Evaluator with Deny-Overrides

The example builds an illustrative evaluator for the `document:update` action. Conditions are declared using **bounded operators**, without running arbitrary code from policies. For brevity, inputs are assumed to be properly typed; production requires schema validation, information-source verification, and policy version checks.

```ts
type Effect = "Permit" | "Deny";
type RuleResult = Effect | "NotApplicable" | "Indeterminate";

type Subject = Readonly<{
  id: string;
  tenantId: string;       // Verified tenant of the request.
  rolesInTenant: readonly string[];
}>;

type Resource = Readonly<{
  id: string;
  type: "document";
  tenantId: string;
  ownerId: string;
  locked: boolean | null; // null: unable to obtain required fact.
}>;

type AuthorizationRequest = Readonly<{
  subject: Subject;
  action: "document:update" | "document:read";
  resource: Resource;
}>;

type Condition =
  | Readonly<{ op: "sameTenant" }>
  | Readonly<{ op: "differentTenant" }>
  | Readonly<{ op: "locked" }>
  | Readonly<{ op: "unlocked" }>
  | Readonly<{ op: "hasRole"; role: string }>
  | Readonly<{ op: "isOwner" }>;

type Rule = Readonly<{
  id: string;
  effect: Effect;
  action: "document:update";
  resourceType: "document";
  all: readonly Condition[]; // AND
}>;

const rules: readonly Rule[] = [
  {
    id: "deny-cross-tenant", effect: "Deny",
    action: "document:update", resourceType: "document",
    all: [{ op: "differentTenant" }]
  },
  {
    id: "deny-locked", effect: "Deny",
    action: "document:update", resourceType: "document",
    all: [{ op: "locked" }]
  },
  {
    id: "permit-editor", effect: "Permit",
    action: "document:update", resourceType: "document",
    all: [
      { op: "sameTenant" },
      { op: "unlocked" },
      { op: "hasRole", role: "editor" }
    ]
  },
  {
    id: "permit-owner", effect: "Permit",
    action: "document:update", resourceType: "document",
    all: [
      { op: "sameTenant" },
      { op: "unlocked" },
      { op: "isOwner" }
    ]
  }
];

function checkCondition(
  condition: Condition,
  req: AuthorizationRequest
): boolean {
  const { subject, resource } = req;

  // A required attribute that cannot be verified is an error.
  if (!subject.tenantId || !resource.tenantId) {
    throw new Error("MISSING_TENANT");
  }

  switch (condition.op) {
    case "sameTenant":
      return subject.tenantId === resource.tenantId;
    case "differentTenant":
      return subject.tenantId !== resource.tenantId;
    case "hasRole":
      return subject.rolesInTenant.includes(condition.role);
    case "isOwner":
      return subject.id === resource.ownerId;
    case "locked":
      if (resource.locked === null) throw new Error("MISSING_LOCKED");
      return resource.locked;
    case "unlocked":
      if (resource.locked === null) throw new Error("MISSING_LOCKED");
      return !resource.locked;
  }
}

function evaluateRule(
  rule: Rule,
  req: AuthorizationRequest
): RuleResult {
  if (
    rule.action !== req.action ||
    rule.resourceType !== req.resource.type
  ) {
    return "NotApplicable";
  }

  try {
    // Evaluate all conditions so attribute errors are not skipped.
    // A false condition => rule is not applicable, provided no error occurred.
    let applies = true;
    for (const condition of rule.all) {
      if (!checkCondition(condition, req)) applies = false;
    }
    return applies ? rule.effect : "NotApplicable";
  } catch {
    return "Indeterminate";
  }
}

type Decision = Readonly<{
  result: RuleResult;
  matchedRuleIds: readonly string[];
}>;

function evaluateDenyOverrides(
  policyRules: readonly Rule[],
  req: AuthorizationRequest
): Decision {
  const permitRuleIds: string[] = [];
  const denyRuleIds: string[] = [];
  let hasIndeterminate = false;

  for (const rule of policyRules) {
    const result = evaluateRule(rule, req);

    if (result === "Deny") denyRuleIds.push(rule.id);
    if (result === "Permit") permitRuleIds.push(rule.id);
    if (result === "Indeterminate") hasIndeterminate = true;
  }

  if (denyRuleIds.length > 0) {
    return { result: "Deny", matchedRuleIds: denyRuleIds };
  }
  // No definite Deny: an error might have masked another Deny.
  if (hasIndeterminate) {
    return { result: "Indeterminate", matchedRuleIds: [] };
  }
  if (permitRuleIds.length > 0) {
    return { result: "Permit", matchedRuleIds: permitRuleIds };
  }
  return { result: "NotApplicable", matchedRuleIds: [] };
}

function mayUpdateDocument(req: AuthorizationRequest): boolean {
  const decision = evaluateDenyOverrides(rules, req);

  // PEP accepts only a definite Permit.
  // Auditing should separately record decision.result and policy revision.
  return decision.result === "Permit";
}
```

This is a **learning model** for a fixed rule set; it does not yet include policy schema validation, attribute provenance, tenant scoping at the repository, audit flows, or handling resource changes between check and write. When used in a real application:

1. **Trusted data:** `subject.id` and `rolesInTenant` come from server-side authentication/membership; `resource.tenantId`, `ownerId`, and `locked` come from the resource-owning service's DB. Do not trust client-claimed `roles`/`tenantId`.
2. **Tenant-scoped queries:** load resources using the verified tenant condition; never emit object information externally before checking permissions.
3. **Errors never become Permit:** `NotApplicable`, `Deny`, and `Indeterminate` all block the operation. However, handlers should distinguish permission denials from infrastructure errors for proper logging, auditing, and HTTP responses.
4. **Policy revision:** decisions should be tied to the active policy version or hash; do not use a wrong-tenant snapshot or one that is too stale for the freshness policy.
5. **Re-check on write:** if `locked`, owner, tenant, or membership can change, the update operation must use a transaction, conditional update, or re-check permissions within a consistency boundary.
6. **DSL restrictions:** production allows only well-defined operators, attribute names, data types, and combinators; never use `eval` on policies loaded from untrusted sources.

### Note on Missing-Data Conditions

In the example, `locked = null` is used to simulate unknown data. Real systems must distinguish between "the document legitimately has a valid `null` value" and "unable to read data due to an error." If `null` is a valid business value, rule semantics must be specified separately.

## 9. Tenant Correctness and Object-Level Permissions

A role-based `Permit` policy is a common source of **BOLA/IDOR** vulnerabilities when unaccompanied by resource conditions. Example:

```text
Wrong:
  Permit if "editor" in subject.allRoles

Better:
  Permit if
    "editor" in subject.rolesFor(activeTenant)
    AND subject.tenantId == resource.tenantId
    AND resource.locked == false
    AND action == "document:update"
```

In the wrong version, an `editor` of tenant B could be granted permission to edit tenant A's document. In the better version, the policy checks the role bound to the active tenant, that the resource belongs to that tenant, and the object's state. The server must also verify tenant membership before building the context.

**Object permissions** can also rely on owner, shared users, projects, or approval states. An owner `Permit` rule does not inherently override a `Deny` rule on locked documents if the combining algorithm is `deny-overrides`.

If an organization allows exceptions, it should define explicit workflows and policies—such as a separate `document:unlock` action granted to administrators—rather than implicitly turning a general Permit rule into an override of all Denies.

## 10. Obligations and Additional Constraints After Permit

Some policy engines can return **obligations** or **advice** alongside a `Permit` decision:

- Require step-up authentication before exporting sensitive data.
- Mandate creating a durable audit record for permission-changing operations.
- Restrict returned fields or require data masking.
- Apply record filters by tenant and object permissions.

Do not treat `Permit` as a license to ignore mandatory obligations. If a result includes a mandatory obligation that the PEP does not support, the policy must specify safe behavior; usually the action must be rejected rather than proceeding.

For example, a `Permit` rule allows exporting a report but requires recent strong authentication. If the system cannot verify strong authentication status, it must not export the report merely because `effect = Permit`.

How obligations are implemented depends on the engine and the protocol between PDP/PEP. In the TypeScript example above, obligations are not modeled; adding them requires extending the decision type and enforcing them properly in the PEP.

## 11. Policy Versioning, Auditing, and Observability

An authorization decision can only be fully explained when you know **which policy version** it used and which attributes were verified at that time. Example internal audit record:

```json
{
  "eventType": "authorization.decision",
  "requestId": "req-38bc",
  "subjectId": "user-42",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-72",
  "policyId": "document-update",
  "policyRevision": 12,
  "combiningAlgorithm": "deny-overrides",
  "decision": "Deny",
  "matchedRuleIds": ["deny-locked"],
  "reasonCode": "RESOURCE_LOCKED"
}
```

The audit above is **server-side** data, not a message returned to the client. In the response, the system may return a public code `ACCESS_DENIED` and `requestId`; there is no need to expose role structures, ABAC conditions, or the rules protecting the resource.

Distinguish auditing the `Permit`/`Deny` decision from auditing **whether the action succeeded or failed**. A `Permit` can still end in a transaction rollback. For a denied request, the enforcement point should leave a sufficient trace for lookup; if the policy engine failed, logs should mark a resolution/evaluation error instead of pretending it was a valid Deny.

Aggregate counts of `Permit`, `Deny`, `NotApplicable`, and `Indeterminate` can be tracked by service, action, and policy version. Do not put tokens, emails, `requestId`, or `resourceId` into high-cardinality metric labels; place lookup values in access-controlled logs.

## 12. Matrix Testing for Permit/Deny

Testing must verify both the **decision outcome** and the **absence of unauthorized side effects**.

| Case | Expected Result | Side Effects |
| --- | --- | --- |
| Editor A updates unlocked document A | `Permit` | Updates only the permitted document |
| Editor A updates locked document A | `Deny` despite editor rule permitting | No data modification |
| Editor B tries to update document A | `Deny` or blocked pre-PDP by tenant | No cross-tenant read/write |
| Viewer A (not owner) updates document A | `NotApplicable` → default deny | No data modification |
| Owner A updates unlocked document A | `Permit` | Can update if all other checks pass |
| Document missing required `locked` state | `Indeterminate` or equivalent safe error | No data modification |
| Policy bundle fails to load | Operational error, fail closed | No execution |
| No rule for `document:read` in update-only policy | `NotApplicable` → default deny | No data returned |
| Both Permit and Deny rules match | `Deny` with `deny-overrides` | No execution |
| Deny rule errors, Permit rule matches | Must not auto-grant Permit | No execution |
| Policy revision revoked or wrong tenant | Do not use out-of-scope policy | No execution |
| Role revoked while token still valid | Decision uses current grant per freshness requirement | Do not continue stale access past allowed window |
| Resource locked between check and commit | Re-check / transaction constraint | Do not write violating condition |
| Forged role/tenant sent from client | Server ignores untrusted evidence | No privilege escalation |
| PEP receives `Permit` with unsupported mandatory obligation | Reject or route to obligation-fulfillment flow | Do not skip obligation |
| Response returns error but DB still changes | Test fails; vulnerability detected | Must roll back or block before effect |

An example evaluator-level test:

```ts
const req: AuthorizationRequest = {
  subject: {
    id: "user-10",
    tenantId: "tenant-A",
    rolesInTenant: ["editor"]
  },
  action: "document:update",
  resource: {
    id: "doc-72",
    type: "document",
    tenantId: "tenant-A",
    ownerId: "user-20",
    locked: true
  }
};

const decision = evaluateDenyOverrides(rules, req);
if (decision.result !== "Deny") {
  throw new Error("Expected Deny for locked document");
}
```

For real systems, add integration tests from request down to service/database and negative BOLA/IDOR tests. Testing that the evaluator returns `Deny` is necessary, but does not prove every endpoint enforces that outcome properly.

## 13. Common Mistakes

- **Treating `NotApplicable` as `Permit`:** no rule applies, yet the API still returns data.
- **Turning every evaluator error into `Deny` in audits:** the action is blocked, but operations cannot distinguish policy denials from system failures.
- **Checking only role and ignoring the resource:** an editor role in one tenant turns into edit access in another tenant.
- **Using the wrong combining algorithm:** letting a Permit rule override a mandatory prohibition due to unintended `permit-overrides`.
- **Relying on unmanaged rule ordering:** putting a new policy at the top changes permissions unexpectedly under `first-applicable`.
- **Having a `Deny` rule but forgetting the PEP:** endpoints/workers still execute because they do not invoke the policy engine.
- **Logging `Permit` as business completion:** misleading logs when the transaction or worker fails.
- **No deny by default:** new actions or resources accidentally open access.
- **Decision cache keys missing subject/action/resource/tenant:** reusing `Permit` for a different request.
- **Letting the evaluator run arbitrary code inside rules:** turns policies into a code execution surface and makes changes hard to govern.

## 14. Hands-on Exercise

An order management application has these requirements:

- The `sales` role in a tenant can view orders of their own tenant.
- The `manager` role in a tenant can update unlocked orders.
- No user may update orders belonging to another tenant.
- Orders marked `archived` must not be updated, even by a manager.
- Any undeclared action is denied.

Design `Permit` and `Deny` rules with clear targets, conditions, and effects, choose a combining algorithm, and justify your choice. Then evaluate these requests: manager updates an unlocked order; manager updates an archived order; manager of tenant B updates an order of tenant A; sales reads an order of their own tenant; and an update request when the `archived` attribute cannot be retrieved.

**Evaluation hints:** With `deny-overrides`, a `Deny` forbidding updates to archived orders must beat the manager role's `Permit`. Same tenant remains a prerequisite, and an unknown `archived` attribute must block the update. Permissions must be enforced on the server and tenant-scoped when loading orders, not merely written down in JSON policy.

## 15. Implementation Checklist

Before releasing a new policy language or modifying existing rules, confirm:

1. Every rule has a clear target, condition, and `Permit`/`Deny` effect using attributes from trusted sources.
2. `NotApplicable` and `Indeterminate` have defined, safe, and tested handling.
3. The combining algorithm is explicitly chosen, especially for Permit/Deny conflicts.
4. Default deny applies when no valid Permit basis exists; mandatory obligations are never skipped.
5. Tenant, object permissions, action, and resource state are all checked on the server, including in workers and internal endpoints.
6. Policy revisions, decision audits, permission-change tests, and rollback procedures are in place for bad releases.
7. Negative tests verify that blocked operations **cause no data modification or resource leakage**.

Understanding `Permit` and `Deny` properly helps developers turn security requirements into readable, evaluable, and testable policies. Security comes from **consistent semantics**, **trusted data**, **well-defined combining algorithms**, and **server-side enforcement** for the right subject, action, resource, and context.
