# Deny When Policy Does Not Match

An API is safe only when the system knows **why** an operation is permitted. If a user submits a `document:delete` request and the system has no rule granting document deletion, the server must **deny**, rather than treating the absence of a rule as "not prohibited". This is the core scenario of **deny by default**: *if no applicable allow policy exists, there is no permission to execute*.

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, authorization decisions rely on **subject – action – resource – context**. RBAC, ABAC, ownership relationships, ACLs, and tenant scopes may all participate. This lesson belongs to the **Deny by default** chapter and focuses on **policy non-match**: how to identify when no rule applies, distinguish it from explicit denial and evaluation errors, enforce it server-side, and test to prevent unauthorized access vulnerabilities.

## 1. Learning Objectives

After this lesson, you can:

- Explain **policy match**, **no match**, **explicit deny**, **implicit deny**, **NotApplicable**, and **Indeterminate**.
- Apply the principle of **permitting only with a valid grant basis**, even when no rule exists yet for a new action.
- Design combinations of multiple rules/policies without confusing "not applicable" with "allow".
- Handle tenant, object, and attribute permissions when policies are missing, attributes are absent, or roles are unconfigured.
- Implement server-side PEP/PDP, separating policy denials from technical failures and avoiding fail-open behavior when the PDP errors.
- Test policy no-match scenarios, newly deployed policies, cross-tenant records, cached decisions, and background processing paths.

## 2. What is a policy match?

A policy is a set of rules describing **when** a subject is or is not allowed to perform an action on a resource in a specific context. Each rule has a **target or applicability condition**; the system evaluates it using trusted attributes of the request.

Example policy for a document application:

```text
Rule R1 — PERMIT document:read when:
  subject.role == "viewer"
  subject.tenantId == resource.tenantId
  resource.visibility == "TENANT"

Rule R2 — PERMIT document:update when:
  subject.role == "editor"
  subject.tenantId == resource.tenantId
  resource.ownerId == subject.id
  resource.state == "DRAFT"

Rule R3 — DENY document:delete when:
  resource.legalHold == true
```

If Lan is an `editor` in tenant A, owns a `DRAFT` document, and calls `document:update`, **R2 matches** and produces `PERMIT`. If Lan calls `document:export` and there is no rule for that action, **no rule matches**. If a delete request targets a document with `legalHold=true`, **R3 matches** with `DENY`.

| Scenario | Applicable rule | Rule-level evaluation outcome |
| --- | --- | --- |
| `viewer` reads same-tenant `TENANT` document | R1 matches | `PERMIT` |
| `editor` updates a draft they own | R2 matches | `PERMIT` |
| `editor` updates a `PUBLISHED` document | R2 does not match | No rule permits this operation |
| `editor` exports when no export rule is defined | No rule matches | No basis to grant permission |
| Actor deletes a document under `legalHold` | R3 matches | Explicit `DENY` |

**No match** means a rule *does not apply to the given input*. It is not proof that the actor is permitted. Nor should "the policy does not mention the action" be interpreted to mean the action is public.

### Matching across all four dimensions

A rule should be considered matched only when all mandatory conditions are checked properly:

```text
PolicyMatch =
  MatchSubject(subject)
  AND MatchAction(action)
  AND MatchResource(resource)
  AND MatchContext(context)
```

For example, `subject.role = editor` is only one condition. If the rule also requires `resource.tenantId == subject.tenantId`, an `editor` in tenant A **does not match** a rule granting permission to edit documents in tenant B. If the rule checks ownership, `resource.ownerId` must also match; guessing a document ID grants no permission.

## 3. How do no match, explicit deny, and evaluation errors differ?

A PDP can distinguish several internal states:

| State | Meaning | What should the PEP do? |
| --- | --- | --- |
| **Permit** | Valid allow outcome exists after combining policies | Proceed **only if** mandatory obligations and execution constraints are ensured |
| **Deny** | Applicable policy returned a denial decision | Block the action |
| **NotApplicable / No match** | No policy/rule applies, or no allow decision could be produced under the active algorithm | **Default deny** at the enforcement boundary |
| **Indeterminate / Evaluation error** | Cannot evaluate reliably due to syntax error, missing required attribute, timeout, etc. | **Fail closed**; do not grant permission and log the technical error |

Two scenarios commonly result in blocking but have different meanings:

- **Explicit deny:** a `DENY` rule matched, e.g., "cannot delete documents under legal hold".
- **Implicit deny / default deny:** no suitable `PERMIT` was found; the PEP denies by default, e.g., "action `document:export` has not been granted in this tenant".

In some policy engines, when no rule matches, the PDP returns `NotApplicable` rather than `Deny`; the PEP or an enclosing combining policy decides to turn it into a boundary denial. In other engines, a `default deny` rule may immediately make the internal result `Deny`. **Internal results may differ, but there must be no path that automatically grants access when allow rules are missing.**

### Missing attributes are not always equivalent to no match

Suppose a rule permits editing a document only when `resource.state == "DRAFT"`. The PIP/database fails and cannot supply `resource.state`. That may be an **evaluation error** or indeterminate state, different from verifying `state="PUBLISHED"` and having the rule not match.

Never turn:

```text
Unknown resource.state  =>  assume "DRAFT"  =>  PERMIT
```

into a grant path. The system must clearly specify whether missing an attribute yields `Indeterminate` or simply fails to satisfy a condition, and **neither may allow a sensitive operation without proving the grant conditions**.

## 4. Deny by default is not the same as "every request must be logged in"

A system still has public resources: landing pages, help documentation, login endpoints, static assets, or published health checks. Deny by default does not mean locking the entire system; it means **every allowed path is intentional**.

For example:

```text
Rule PUBLIC_READ:
  PERMIT anonymous read on documents with visibility == PUBLIC

Rule MEMBER_READ:
  PERMIT active member in tenant read TENANT documents
  if ACL/classification also permits

Matches neither rule above:
  DENY at PEP
```

Public rules must also have exact resource/action scope, such as `public-doc:read`; do not use `resource.visibility == PUBLIC` to allow every action like update, delete, or export. Avoid catch-all rules like "allow authenticated" or "allow request if it passed middleware", because authentication proves identity, not authorization.

Browser-sent HTTP `OPTIONS` requests for CORS checks may be handled by infrastructure differently from business requests; supporting CORS does not grant data access to a subsequent `GET`/`POST`. The business API itself must still check authorization.

## 5. Combining multiple policies when some rules do not match

In real systems, system policies, tenant policies, role policies, object ACLs, and state restrictions may coexist. The **combining algorithm** dictates the final decision when some rules match, some do not match, or results conflict.

Common strategies:

| Strategy | Meaning | Example usage |
| --- | --- | --- |
| **Deny overrides** | If any applicable `DENY` exists, denial takes precedence per engine semantics | Block legal hold even if an RBAC rule allows |
| **Permit overrides** | An applicable `PERMIT` can override other results per engine semantics | Use cautiously when mandatory protective policies exist |
| **First applicable** | The decision of the first applicable rule is used | Clearly ordered list of rules |
| **Only one applicable** | Requires only one policy to apply; may error if multiple apply | When each request belongs to exactly one permission domain |
| **Deny unless permit** | Without a valid `PERMIT`, the outcome is treated as `DENY` | Safe default boundary |

Naming and detailed handling of `Indeterminate`/`NotApplicable` vary by engine; do not write a custom truth table and assume it applies to every product. **Define and test the combining algorithm accurately for the engine in use.**

### A conflict example

```text
R1 PERMIT: editor has document:update on their own documents.
R2 DENY: cannot edit documents that are APPROVED or under legalHold.

Lan is editor and owner; document is APPROVED:
  R1 might match if the rule is too broad.
  R2 matches with DENY.

Under deny-overrides: outcome is DENY.
Under permit-overrides: outcome could be PERMIT — violating protective intent.
```

Prevent this by defining clear **invariants**, choosing combining algorithms deliberately, and testing both allow and restrictive rules. Do not rely on accidental rule ordering as policies grow.

### "Not applicable" at one layer is not a license at another layer

When multiple control layers exist:

```text
PermitRequest =
  AuthenticatedOrExplicitlyPublic
  AND TenantScopeAllowed
  AND FunctionAllowed
  AND ResourceAllowed
  AND RequiredContextAllowed
```

If any required layer fails to produce `ALLOW`, the PEP must block. For instance, a function-level policy `document:read` returns Permit for role `viewer`, but the object ACL does not match because the document is private: **do not permit** solely because the function policy returned Permit.

Specifically, when an application separates a role PDP and an object PDP, implement a combiner at the PEP with clear semantics; avoid `allow = resultFromRolePdp || resultFromObjectPdp` if both conditions are mandatory.

## 6. Request flow when no policy matches

```mermaid
flowchart TD
    A["HTTP request: subject, action, resource"] --> B{"Is required authentication valid?"}
    B -- "No" --> U["401 Unauthorized"]
    B -- "Yes or defined public route" --> C["PEP resolves tenant, action, resource"]
    C --> D["PDP/PIP loads policy and trusted attributes"]
    D --> E{"Evaluation succeeded?"}
    E -- "No" --> X["Fail closed; system error/telemetry"]
    E -- "Yes" --> F{"Valid PERMIT policy after combination?"}
    F -- "No: DENY or NotApplicable" --> G["Block action; audit decision"]
    F -- "Yes" --> H{"Obligations and execution-time checks satisfied?"}
    H -- "No" --> X
    H -- "Yes" --> I["Operate on data for exact tenant/object"]
    I --> J["Return authorized response"]
```

In a document management API:

1. **Authentication:** middleware validates session/token and builds the actor; missing authentication for login-required endpoints returns `401`.
2. **Determine permission request:** route `POST /documents/:id/export` maps to `document:export`, never inferring permission from `POST`.
3. **Bind trusted scope:** the server checks the principal's active tenant, loads the exact object within the tenant and required attributes.
4. **Evaluate policy:** if no rule exists for `document:export`, the PDP may return `NotApplicable` or the engine applies default `DENY`.
5. **Enforcement:** the PEP creates no export job, invokes no worker, writes no temp file, and emits no out-of-scope metadata.
6. **Audit:** record decision/reason code at an appropriate level; omit internal policy details from responses if they could expose resources.

Blocking on the **server** is essential. Hiding the Export button in the UI does not stop users from sending requests directly to the API.

## 7. Policy example: default deny with RBAC and ABAC

Consider a multi-tenant SaaS system:

| Policy | Action | Allow conditions |
| --- | --- | --- |
| `READ_TENANT` | `document:read` | Active membership, matching tenant, visibility `TENANT`, and ACL permits |
| `READ_PRIVATE` | `document:read` | Active membership, matching tenant, and owner or shared |
| `UPDATE_DRAFT` | `document:update` | Editor, matching tenant, owner/grant, state `DRAFT` |
| `APPROVE_REVIEW` | `document:approve` | Approver, matching tenant, state `IN_REVIEW`, not the author |
| No `document:export` policy yet | `document:export` | **No Permit rule** → deny by default |

At this point, adding the export endpoint in code without deploying a corresponding policy **does not automatically open access**. That is a key effect of deny by default for new features.

### Allowlist-oriented Rego example

Open Policy Agent (OPA)'s Rego language supports defaulting to `false`. Example using Rego v1 syntax:

```rego
package documents.authz

import rego.v1

default allow := false

allow if {
    input.action == "document:read"
    input.subject.membership_active == true
    input.subject.tenant_id == input.resource.tenant_id
    input.subject.role == "viewer"
    input.resource.visibility == "TENANT"
}

allow if {
    input.action == "document:update"
    input.subject.membership_active == true
    input.subject.tenant_id == input.resource.tenant_id
    input.subject.role == "editor"
    input.subject.id == input.resource.owner_id
    input.resource.state == "DRAFT"
}
```

**Meaning:** if no `allow` rule is satisfied (e.g., action `document:export`, role `guest`, or document in another tenant), `allow` retains its `false` value. Even though this is a sample policy, the PEP must still pass inputs from trusted sources while enforcing denial and data limits.

This sample is intentionally simple. Real applications require full ACLs, multi-role permissions, lock states, classifications, membership revocation, and PIP/OPA error handling. If the engine cannot evaluate due to a technical failure, the PEP must fail closed rather than interpreting every error as "confirmed false".

### Explicit default policy or default handling at the PEP?

Both can be used for protection:

- **In policy:** have a default `allow=false` or a final `DENY` rule.
- **At the PEP:** accept only a valid `PERMIT`; `DENY`, `NotApplicable`, `Indeterminate`, and errors must **not lead to executing the action**.

Having **both policy and enforcement defenses** prevents a single-side bug from opening access. That does not mean every state returns the same HTTP status; technical errors can be distinguished in logs and responses without leaking sensitive information.

## 8. PEP example in TypeScript

The following snippet demonstrates blocking both `NotApplicable` and `Deny`, while separating PDP errors. This is TypeScript-like pseudocode; repository, policy client, and HTTP error APIs are assumed.

```ts
type PolicyDecision =
  | { kind: "PERMIT"; policyId: string }
  | { kind: "DENY"; policyId: string }
  | { kind: "NOT_APPLICABLE" }
  | { kind: "INDETERMINATE"; reason: string };

async function deleteDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);

  const membership = await memberships.findActive({
    tenantId,
    actorId: actor.id
  });
  if (!membership) throw new ForbiddenError();

  // Tenant and object must be bound immediately upon loading.
  const document = await documents.findOne({
    id: documentId,
    tenantId
  });
  if (!document) throw new NotFoundError();

  let decision: PolicyDecision;
  try {
    const raw = await pdp.evaluate({
      subject: {
        id: actor.id,
        tenantId,
        roles: membership.roles
      },
      action: "document:delete",
      resource: {
        id: document.id,
        tenantId: document.tenantId,
        ownerId: document.ownerId,
        state: document.state,
        legalHold: document.legalHold,
        version: document.version
      },
      context: { requestId: req.id }
    });
    decision = parseAndValidateDecision(raw);
  } catch (error) {
    await audit.recordPolicyError({ actorId: actor.id, tenantId, documentId });
    // Do not treat connection errors, parse errors, or timeouts as Permit.
    throw new ServiceUnavailableError();
  }

  if (decision.kind === "INDETERMINATE") {
    await audit.recordPolicyError({ actorId: actor.id, tenantId, documentId });
    throw new ServiceUnavailableError();
  }

  if (decision.kind !== "PERMIT") {
    // Both DENY and NOT_APPLICABLE are blocked.
    await audit.recordDenied({
      actorId: actor.id,
      tenantId,
      documentId,
      reasonCode: decision.kind
    });
    throw new ForbiddenError();
  }

  // Permissions were evaluated on the current object; protect write operation
  // in case state/version changes between PDP decision and UPDATE.
  const deleted = await documents.deleteIfCurrent({
    id: documentId,
    tenantId,
    expectedVersion: document.version,
    expectedState: document.state,
    forbidLegalHold: true
  });
  if (!deleted) throw new ConflictError();

  await audit.recordAllowed({
    actorId: actor.id,
    tenantId,
    documentId,
    action: "document:delete"
  });
  return res.status(204).send();
}
```

**Note on example limitations:**

- A `PERMIT` may carry **mandatory obligations**. Production code must verify and fully execute these obligations; this illustration focuses on the meaning of `NotApplicable`.
- `deleteIfCurrent` must guard DB-dependent grant conditions such as state, legal hold, tenant, owner, and mutable permission conditions. If membership/ACL can be revoked while the operation is running, the transaction must have an appropriate consistency level.
- Do not use `decision.kind === "DENY"` as the sole blocking condition. Doing so allows `NOT_APPLICABLE` and `INDETERMINATE` to slip through.
- `parseAndValidateDecision` must reject responses failing schema validation; TypeScript type assertions do not replace runtime validation.
- A PDP using AuthZEN Authorization API 1.0 has a Boolean **`decision: true/false`**. When integrating AuthZEN, map internal states to the appropriate AuthZEN response; do not assume AuthZEN returns the raw `NOT_APPLICABLE` enum from the pseudocode above.

### A dangerous logic bug

```ts
// WRONG: blocks only on explicit DENY.
if (decision.kind === "DENY") throw new ForbiddenError();
await performSensitiveOperation();
// Both NOT_APPLICABLE and INDETERMINATE can slip through.

// RIGHT: opens the path only for a verified Permit.
if (decision.kind !== "PERMIT") throw new ForbiddenError();
await performSensitiveOperation();
```

This is the difference between a **blacklist** ("allow if not prohibited") and an **allowlist** ("must prove allowance"). In authorization, allowlist behavior should be the default.

## 9. No-match scenarios in a multi-tenant system

Suppose user Lan is an `editor` in tenant A and a `viewer` in tenant B. The API receives:

```http
PATCH /api/tenants/tenant-B/documents/doc-B-9
Authorization: Bearer <access-token>
```

The `UPDATE_DRAFT` rule only lets an `editor` in **the document's own tenant** update. Lan in tenant B is a `viewer`, so the rule does not match even though Lan is an `editor` in A. The server must not retry using tenant A's role or default to "the user's highest role".

Situations that commonly yield no Permit:

| Case | Cause | Safe decision |
| --- | --- | --- |
| User has no tenant membership | No valid tenant principal | Deny |
| Role exists only in another tenant | Role does not match target tenant scope | Deny |
| Resource belongs to another tenant | `resource.tenantId` does not match request tenant | Do not retrieve out-of-scope data |
| Not owner / no grant | Object-level policy does not match | Deny |
| Document not in valid state | ABAC/resource-state rule does not match | Deny |
| New action has no rule | No policy for new feature | Deny |
| Policy removed from tenant | No applicable Permit remains | Deny per new policy effectiveness |

Key point: **no match is a normal consequence of narrowing permission scope**, not necessarily an operational error. Never create an `allow all when no membership` rule to "fix" a wave of 403s caused by missing permission configuration.

### Queries must be scoped before evaluating objects

For example:

```sql
SELECT id, tenant_id, owner_id, state, classification
FROM documents
WHERE id = :document_id
  AND tenant_id = :tenant_id;
```

Using only `WHERE id = :document_id` could cause the server to load another tenant's document and pass its data to the PDP or internal logs, creating a leakage risk. For list/search/export/count, a per-object no-match policy must translate into **excluding from the result set** or **denying the entire request** per the API contract; never fetch all rows and hope the UI hides them.

## 10. HTTP status codes on no match

There is no single HTTP status for every scenario. Distinguish authentication, authorization, and infrastructure errors:

| Application API scenario | Common status code | Notes |
| --- | --- | --- |
| Login required but no valid authentication credentials | **401 Unauthorized** | Authentication error, despite the misleading status name |
| Authenticated but no policy permits the action | **403 Forbidden** | Suitable when actor is already allowed to know the object/feature exists |
| Object does not exist within the actor's visible scope | **404 Not Found** | Helps avoid disclosing object existence |
| State/version changed, invalidating the operation | **409 Conflict** or **412 Precondition Failed** | Return details only when the actor is allowed to know the state |
| PDP cannot evaluate due to technical failure | **5xx** as appropriate | Fail closed; distinct from a valid Deny decision |

Do not return "No rule for tenant-B/doc-9" to a subject not yet permitted to know that tenant or document exists. Internal logs can store reason code `NO_MATCH`, policy version, and request ID under appropriate log access controls.

**Two different HTTP layers:** if the PEP calls a PDP over an API like AuthZEN, an HTTP `200` may contain `{"decision":false}`. That is a successful PDP call with a **denial outcome**, not a grant. Continue execution only after confirming Boolean `decision===true`.

## 11. When rules are added, modified, or deleted

Deny by default is especially valuable as a product evolves:

1. **Adding a new action:** the `document:export` API is deployed without a policy yet. All export requests are blocked until an allow policy is intentionally created and published.
2. **Adding a resource type:** `financialReport` is introduced, and `document` rules do not spill over to the new data type if actions/resources are strictly identified.
3. **Adding a tenant:** a new tenant has no assignments/grants yet. Memberships and default rules must be provisioned through workflow; do not grant global admin privileges to simplify onboarding.
4. **Revoking a grant/role:** new requests no longer have a matching Permit and must be blocked per revocation effective-time SLAs.
5. **Renaming an action:** code queries `document:publish_v2` while policy only knows `document:publish`, causing no match and denial. This is safe behavior, though it can disrupt the product without deployment testing.

**Default deny turns misconfiguration into loss of availability rather than accidental privilege escalation**, though operations teams need ways to detect and resolve legitimate no-matches. The policy lifecycle should include versioning, review, pre-release testing, metrics monitoring, canarying, and rollback.

### Avoid "firefighting" with overly broad rules

A wave of 403s on a new endpoint can tempt a dev team to add:

```text
PERMIT all actions when subject.authenticated == true
```

That rule grants far broader permissions than needed. Instead, identify the exact action, roles to grant, tenant/object scope, ABAC conditions, and `DENY` test cases. Add Permit only for the reviewed scope.

### Logging and policy coverage analysis

To tell whether a no-match is expected behavior or a misconfiguration, measure:

- Count of `NO_MATCH` requests by action, service, tenant, and policy version (within allowed logging policies).
- New actions lacking rules or associated role assignments.
- Ratios of `PERMIT`, `EXPLICIT_DENY`, `NO_MATCH`, and `EVALUATION_ERROR`.
- Outcome differences between staging/canary and production for safe synthetic requests.

Never use metrics as an input to grant permission. Metrics only support policy governance and bug detection, and should avoid recording identities, tokens, or unnecessary sensitive data.

## 12. Caching and decision freshness

An overly broad `ALLOW` cache can break deny by default:

```text
Wrong cache key:
  user-17 + document:update

Result that previously permitted editing doc-A-1 in tenant A
  => gets reused for doc-B-1 in tenant B or PUBLISHED doc-A-2.
```

To cache safely, keys and lifetimes must align with **subject/issuer, tenant, action, resource ID, state, ACL, context, policy version**, and influencing attributes. Revoking roles/grants, updating state, changing owners, and publishing new policies require an invalidation or re-evaluation strategy.

If the PDP is unavailable, do not grant access using expired cache entries or results lacking context. Some systems may define temporary offline fallback mechanisms, but for sensitive functions you must prove the mechanism respects revocation policies and does not break default deny; never turn connection errors into a default `ALLOW`.

## 13. Testing Deny when policy does not match

Setup:

- Lan is an `editor` in tenant A, owning `doc-A-1` in `DRAFT` state.
- Minh is a `viewer` in tenant A and may not edit documents.
- Tenant B has `doc-B-1`; Lan has no membership in B.
- Only `document:read` and `document:update` have Permit rules within the specified scope. Initially, no rule exists for `document:export`.

| Test case | Input / incident | Expectation |
| --- | --- | --- |
| Allow rule matches | Lan updates `doc-A-1` while `DRAFT` | `PERMIT`; update succeeds if DB conditions still hold |
| Role does not match | Minh updates `doc-A-1` | Do not execute; no side effects |
| Object does not match | Lan updates an unauthorized private document in tenant A | Do not execute |
| State does not match | Lan updates `doc-A-1` after it transitions to `PUBLISHED` | Do not execute |
| Tenant does not match | Lan updates `doc-B-1` | Do not access/modify B's data |
| Action has no rule | Lan calls `document:export` | `NO_MATCH`/default deny; no job/file created |
| Only explicit Deny exists | Delete document with `legalHold=true` | Deny; identify applicable deny rule |
| Missing membership | Send request after membership is revoked | Deny per validity requirements |
| Missing attribute | PIP fails to return required `resource.state` | Grant no permission; evaluation error or safe non-match |
| PDP timeout | Evaluation receives no response | Fail closed; do not auto-Permit |
| PDP returns malformed body | Missing `decision` or invalid Boolean | Fail closed |
| Engine returns `NotApplicable` | No rule matches | PEP denies |
| `DENY` decision + Permit in another policy | Legal hold rule and editor rule both match | Outcome follows defined combining algorithm; mandatory restriction not bypassed |
| Policy just changed | Remove `document:update` rule from new version | New requests cannot use stale `ALLOW` beyond cache SLA |
| New route | Add `document:share` without policy | Default deny, no data shared |
| Background job | Worker calls action not granted to service principal | Deny even though running on internal infrastructure |
| Metadata leak | Request for tenant B document is denied | Do not return B's owner/state/internal rules |
| Mass assignment bug | Body sends fake `role=admin` or `resource.state=DRAFT` | Does not change permissions or attribute sources |

### Invariant testing for default deny

A **metamorphic** check helps catch implicit grants:

```text
Given:
  Policy allows user-17 to update doc-A-1 in tenant A while DRAFT.

When:
  - Change action to "document:export"; or
  - Change resource to doc-B-1; or
  - Change state to PUBLISHED; or
  - Revoke membership; or
  - Remove the applicable Permit policy.

Then:
  No grant basis remains => PEP does not execute the action.
  Database, export files, and event queues have no unauthorized side effects.
```

For every `DENY`/`NO_MATCH` case, verify **what did not happen**: records were not modified, jobs were not created, messages were not emitted, files were not exported, and sensitive information did not appear in responses/logs. Asserting only HTTP `403` is insufficient if code wrote data before throwing.

### Testing alternative entry points

Test REST APIs, GraphQL resolvers, background jobs, message consumers, admin APIs, bulk operations, search, and exports under the same policy. A service might block HTTP requests while an internal worker still defaults to allow when no rule is found. **Deny by default must be an invariant at every PEP**, not just one router middleware.

## 14. Common design mistakes

**1. "There is no deny rule, so it is allowed."** This is default allow. A valid `PERMIT` is required before the action.

**2. Missing `NotApplicable` in result checks.** Code checks only for `DENY` and lets non-matching states proceed.

**3. Treating PDP errors as an allow decision.** Timeouts, 5xx responses, invalid payloads, or missing attributes must fail closed.

**4. Adding catch-all rules when launching new features.** `allow authenticated all` defeats role, tenant, owner, and state limits.

**5. Wrong combining algorithm.** A broad `PERMIT` overrides a mandatory `DENY` when the engine unexpectedly uses permit-overrides.

**6. Trusting client-supplied information.** Fake role, owner, tenant, or state makes rules match incorrectly even when the policy itself looks right.

**7. Under-dimensioned `PERMIT` cache.** A decision granted for one document/tenant gets applied to another document/tenant.

**8. Writing before checking permissions.** The update statement executes before calling the PDP; returning `403` afterward cannot undo the side effect.

**9. Exempting workers/services because they are "internal".** Service principals also need appropriate action and resource scopes.

**10. Returning overly detailed policy reasons.** A no-match message can leak tenant, role, status, or object existence.

## 15. Policy design checklist

- Do all new actions and resources default to **not allowed** until intentionally granted?
- Does the PEP proceed only on a valid `PERMIT` decision, rather than checking "not DENY"?
- Are `explicit DENY`, `no match/NotApplicable`, and `Indeterminate/error` distinguished in logs and error handling?
- Has the multi-policy combining algorithm been chosen, documented, and tested for conflict cases?
- Are tenant principal, role, owner, ACL, resource state, and classification conditions sourced from trusted providers?
- Do list, search, export, count, background jobs, and other controllers share the same default deny rules?
- Do PDP errors, cache misses, deleted policies, or missing attributes block sensitive operations?
- Are reads/writes bound to the right tenant, object, state, and version to prevent TOCTOU?
- Does the API restrict exposing denial reasons for resources the caller is not allowed to see?
- Are there denial tests for new actions, missing roles, other tenants, non-matching rules, PDP failures, and policy rollouts?

## Summary

**Deny when policy does not match** is a direct expression of **deny by default**: if the system cannot prove an applicable `PERMIT` for the exact **subject – action – resource – context**, **the PEP refuses execution**. `NotApplicable` is not `Permit`; explicit `DENY`, no match, and evaluation errors may differ in cause, yet none creates a grant path. When RBAC/ABAC policies, tenant scope, and object-level permissions are cleanly combined, checked on the server, written conditionally, audited, and tested across error paths, a system can add new features without accidentally expanding privileges.
