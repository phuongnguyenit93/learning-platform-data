# Decision Reason — The Reason Behind an Authorization Decision

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what a **decision reason** is and distinguish **authorization decision**, **decision reason**, **HTTP status code**, and **business execution outcome**.
2. Design stable, testable reason codes that explain **Permit**, **Deny**, **NotApplicable**, and **Indeterminate** decisions without leaking sensitive data.
3. Trace root causes across RBAC, ABAC, object-level, and tenant policies based on **subject – action – resource – context**.
4. Separate internal explanatory details for auditing and investigation from safe messages returned to API callers.
5. Implement server-side evaluation and reason logging; test accuracy, consistency, and resistance to information disclosure.

## 1. What Is a Decision Reason?

In **authorization**, a **decision reason** is information describing **why** a policy or Policy Decision Point (**PDP**) produced an outcome for a specific request. That request has four components:

| Component | Question | Example |
| --- | --- | --- |
| **Subject** | Who is requesting? | Minh, `user-17`, member of tenant `T-A` |
| **Action** | What do they want to do? | `document.update` |
| **Resource** | Which object do they want to act on? | `D-42`, a document belonging to `T-A` |
| **Context** | Which conditions apply? | Active membership, draft document, valid session |

Suppose policy requires **an active editor to be the owner of a draft document in a tenant they belong to** in order to edit it. Minh is an editor, yet `D-42` belongs to Lan. The PDP returns:

~~~json
{
  "effect": "Deny",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "policyId": "document.update-owned-draft.v1"
}
~~~

In this example, **`Deny` is the decision**, while **`NOT_RESOURCE_OWNER` is the reason**. Reason codes help developers, testers, and policy administrators pinpoint which condition was unmet. However, a reason code itself **is not a permission** and must never substitute for the decision itself.

A request with a valid token can still receive `Deny` due to wrong tenant, wrong role, or disallowed resource state. **Authentication** only proves logged-in identity; **authorization** decides whether that identity has permission to perform the action on the resource in the current context.

### Distinguishing Four Different Pieces of Information

| Information | Example | Meaning |
| --- | --- | --- |
| **Authorization decision** | `Deny` | Whether the operation is permitted |
| **Decision reason** | `NOT_RESOURCE_OWNER` | Why the PDP/PEP reached this outcome |
| **HTTP response** | `404 Not Found` or `403 Forbidden` | How the API responds to the caller; may intentionally conceal resource existence |
| **Execution outcome** | `NotExecuted`, `Conflict`, `Succeeded` | Whether the actual action ran and succeeded |

For instance, an action receives **Permit** yet the update command encounters a version conflict: the **authorization decision** reason remains allow; the **execution outcome** is conflict. Do not log an audit `Deny` merely because the SQL update matched zero rows.

## 2. What Problems Does a Decision Reason Solve?

A system returning only boolean `true`/`false` may satisfy simple access blocking. However, with multiple tenants, roles, attribute-based policies, and ownership relationships, not knowing why a request was denied creates friction:

- **Policy debugging:** separate missing role, locked membership, wrong tenant, and resource no longer in an editable state.
- **Accountability and auditing:** know which policy, which version, and at what time a decision was made.
- **Regression testing:** assert not only `Deny`, but also the exact designed reason, especially as policy conditions evolve.
- **Operations support:** guide troubleshooting through safe channels without exposing someone else's data.
- **Trend analysis:** spot spikes in denials caused by role changes, membership sync issues, or policy updates.

However, reasons must be designed for **the right audience**. Overly detailed internal codes can leak document existence, owner names, tenants, account state, or internal system logic.

### What Properties Make a Good Reason?

1. **Clear meaning:** `MEMBERSHIP_INACTIVE` denotes a defined condition group rather than shifting meaning across endpoints.
2. **Machine-readable stability:** use short codes, naming conventions, and versions for compatibility changes.
3. **Based on verified data:** never take `reasonCode` from a client request body or header.
4. **Separated visibility tiers:** security details live in internal audits; public responses use generic reasons when appropriate.
5. **Aligned with the final decision:** never report "allowed" if another policy Denied or evaluation failed.
6. **Traceable:** linked to policy/rule, request or trace ID, and timestamp; no need to store raw sensitive data.

## 3. Decision Reasons by Outcome Type

Some policy engines, such as ecosystems modeled similarly to XACML, have these outcomes:

| Effect | Meaning | Typical Reason | Safe PEP Behavior |
| --- | --- | --- | --- |
| **Permit** | Effective policy allows the request | `OWNER_CAN_UPDATE_DRAFT` or `ROLE_ALLOWED` | May execute when mandatory obligations are met |
| **Deny** | A policy/condition refuses | `MISSING_REQUIRED_ROLE`, `CROSS_TENANT` | Do not execute |
| **NotApplicable** | No policy applies to the request under evaluation | `NO_APPLICABLE_POLICY` | Do not automatically turn into Permit |
| **Indeterminate** | Cannot evaluate due to missing mandatory data, policy error, or dependency error | `POLICY_EVALUATION_ERROR`, `ATTRIBUTE_UNAVAILABLE` | Deny via *fail closed*, record incident |

Outcome names and counts depend on the policy engine. An application may use only `Permit`/`Deny` with reason codes distinguishing missing rules or infrastructure failures. Regardless of the chosen model, **without an explicit final Permit, do not execute the action**.

**NotApplicable differs from Indeterminate:**

- `NotApplicable`: no rule applies for the subject/action/resource/context tuple after evaluating required conditions.
- `Indeterminate`: unable to decide reliably—for instance, the PIP failed to load membership or a policy expression threw an error.

In many systems, failing to find a real resource is handled by API policy as `Deny` or a `404` response without emitting a `NotApplicable` effect. Do not use `NotApplicable` as a default synonym for every nonexistent resource.

### Decision Reason and Obligations

A Permit outcome may carry **mandatory obligations**: mask a sensitive field, require step-up authentication, return only in-scope rows, or write a legally mandated audit log. A reason can explain why Permit occurred, yet **does not replace enforcing obligations**.

If the PEP cannot fulfill a mandatory obligation, it must not continue returning sensitive data just because `effect = Permit`. That case should be recorded separately as an obligation enforcement failure or unmet prerequisite to complete the action, per the PDP–PEP contract.

## 4. Designing a Structured Reason Code Catalog

Reason codes should reflect **cause categories** rather than free-form sentences. Example in a document application:

| Internal Reason Code | Corresponding Condition | Suggested Effect |
| --- | --- | --- |
| `SUBJECT_UNAUTHENTICATED` | Authenticated identity not established | Deny |
| `MEMBERSHIP_MISSING` | Subject lacks matching membership in the resource's real tenant | Deny |
| `MEMBERSHIP_INACTIVE` | Membership is suspended/disabled | Deny |
| `CROSS_TENANT` | Subject's tenant scope does not match resource | Deny |
| `ROLE_INSUFFICIENT` | Missing required role for the action | Deny |
| `NOT_RESOURCE_OWNER` | Action requires owner, yet subject is not owner | Deny |
| `RESOURCE_STATE_BLOCKED` | Record state disallows this action | Deny |
| `STEP_UP_REQUIRED` | Policy-required additional authentication not yet satisfied | Deny |
| `ACTION_NOT_SUPPORTED` | Action is not in the endpoint's defined permission set | Deny or NotApplicable by design |
| `NO_APPLICABLE_POLICY` | No rule applies in a model supporting NotApplicable | NotApplicable |
| `REQUIRED_ATTRIBUTE_UNAVAILABLE` | Missing mandatory trusted attribute needed for evaluation | Indeterminate |
| `POLICY_DEPENDENCY_ERROR` | Error loading policy/membership or evaluation service | Indeterminate |
| `OWNER_EDITOR_DRAFT_PERMIT` | Owner/editor/draft conditions satisfied | Permit |

This is an **example catalog**, not a mandatory standard across all systems. Prefixes like `AUTHZ_`, numeric codes, `actor/resource/policy` groups, or versioned enums can be used. What matters is clearly defining **the meaning and disclosure boundary** for each code.

### Codes for Machines, Messages for Humans

Do not embed full Vietnamese or English sentences into policy logic:

~~~ts
// Brittle: using a display sentence as a program control key.
if (decision.reason === "You are not the document owner") {
  // ...
}
~~~

Use stable codes in audits/metrics/tests; map messages by locale at the presentation layer. For example, `STEP_UP_REQUIRED` can be displayed as "Please complete additional verification to continue" **only if that is safe information for an authenticated caller authorized to know this workflow**.

Changing UI wording should not break logic or monitoring dashboards. Never let UI messages become the source determining Permit/Deny.

## 5. Primary Decision Reason and Simultaneous Conditions

A request can violate **multiple conditions at once**: Minh lacks the editor role, does not own the document, and has a locked membership. The system must decide:

- Should audits record **one primary reason** or a **list of causes**?
- When multiple rules combine, which reason reflects the **final effect**, rather than just the first rule evaluated?
- Does a dependency error hide a definite Deny outcome from another policy?
- Which support workflows are permitted to view detailed reasons?

Two common approaches exist:

1. **Short-circuit:** evaluate conditions in order, returning the code for the first failing condition. Pros: simple, minimal data gathering; limitation: does not list every cause.
2. **Aggregate reasons:** evaluate relevant rules and collect multiple codes, then apply a combining algorithm to select the final effect and summary reason. Pros: convenient diagnostics; limitation: complex and risks leaking attributes the caller should not know.

There is no universal rule that every reason must appear in the response. For sensitive objects, **a single safe generic code** is usually better than a full list.

### When Multiple Policies Evaluate Together

Example:

- `R1`: active editor in tenant is allowed to request document edits → Permit.
- `R2`: documents in `approved` state are prohibited from editing → Deny.
- `R3`: subjects from another tenant are prohibited from accessing → Deny.

If the system uses **deny-overrides** and the rules yield those results, the final decision is `Deny`. The audit reason should reflect a rule that **actually determined the final decision**, such as `RESOURCE_STATE_BLOCKED` or `CROSS_TENANT`; never log `ROLE_ALLOWED` as the sole explanation for a Deny decision.

`permit-overrides`, `first-applicable`, and `only-one-applicable` each have distinct semantics; handling `Indeterminate` can vary in complexity by engine. When multiple causes compete, establish a **stable, documented, and tested reason precedence convention**. Do not guess combining formulas from an algorithm's name if the engine implements a specific semantic variant.

**Reasons are not proof of access control.** Every execution path must still rely on the final effect together with mandatory obligations; strictly avoid patterns like `if (reasonCode !== "CROSS_TENANT") allow()`.

## 6. Separating Three Information Layers: Decision, Audit, and API Response

A clean design has three layers:

~~~mermaid
flowchart TD
    A["Authenticated request"] --> B["Server resolves action and real resource"]
    B --> C["PIP loads membership, owner, tenant, context"]
    C --> D["PDP evaluates policies and combines rules"]
    D --> E["Effect + internal reason + policyId"]
    E --> F["PEP decides execute or block"]
    F --> G["Internal audit: effect, reason, actor, resource"]
    F --> H["Map to safe public response"]
    H --> I["HTTP + generic message + requestId"]
~~~

The **decision layer** returned by the PDP contains effect, reason code, policy/rule/version, and optionally obligations. The **audit layer** records evidence needed for investigations. The **response layer** exposes only information the caller is entitled to know.

Internal evaluation example:

~~~json
{
  "effect": "Deny",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "policyId": "document.update-owned-draft.v1",
  "requestId": "req-7a3"
}
~~~

Public response for a hidden resource could be:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"RESOURCE_NOT_FOUND","requestId":"req-7a3"}
~~~

Why does the response not say "Document belongs to Lan"? Because that message reveals the **existence and ownership** of an object Minh is not permitted to see. Choosing `403` vs. `404` should follow API conventions and resource-enumeration defenses; not all Denies must return `404`.

### Controlled Public Mapping Table

| Internal Situation | Possible Response | Notes |
| --- | --- | --- |
| Not validly authenticated | `401 Unauthorized` | Do not disclose sensitive account/token info |
| Lacks permission, yet resource existence may be known | `403 Forbidden`, generic message | Do not list role/owner/tenant unless allowed |
| Resource does not exist or must remain unknown | `404 Not Found`, identical message | Avoid enumeration via error codes, body, or metadata |
| Step-up not met in an allowed-to-know flow | Response requesting additional auth per API contract | Do not leak sensitive policy details |
| Error loading attributes/policy | Appropriate transient error response, do not execute | Store internal reason separately, **fail closed** |
| Permit yet state changed on write | `409 Conflict` or appropriate business code | Log execution outcome separately from authorization effect |

**Never include full policy evaluation traces, SQL queries, membership records, tokens, other tenants' data, or confidential rule lists in the response body.** Clients must also never be able to pass a simple `debug=true` parameter to unlock internal explanations. If an operator debug channel exists, it must be independently authenticated, authorized, monitored, and information-scoped.

## 7. Practical Example with RBAC, ABAC, Owner, and Tenant

Suppose a document app has the `document.update` policy:

1. Subject is authenticated.
2. Membership in the **document's real tenant** exists and is `active`.
3. Subject has role `editor` in that tenant (RBAC).
4. Subject is the **current owner** of the document (object-level permission).
5. Document is in `draft` state (ABAC).
6. Session satisfies the step-up requirement defined for editing (context).

### TypeScript: Decision Containing Effect and Reason

The example below is an **illustrative** policy. It evaluates server-verified attributes; it never uses client-declared role, tenant, or owner.

~~~ts
type Action = "document.update";
type Effect = "Permit" | "Deny" | "Indeterminate";
type ReasonCode =
  | "OWNER_EDITOR_DRAFT_PERMIT"
  | "SUBJECT_UNAUTHENTICATED"
  | "MEMBERSHIP_MISSING"
  | "MEMBERSHIP_INACTIVE"
  | "CROSS_TENANT"
  | "ROLE_INSUFFICIENT"
  | "NOT_RESOURCE_OWNER"
  | "RESOURCE_STATE_BLOCKED"
  | "STEP_UP_REQUIRED"
  | "REQUIRED_ATTRIBUTE_UNAVAILABLE";

type Decision = {
  effect: Effect;
  reasonCode: ReasonCode;
  policyId: string;
};

type Subject = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor" | "admin";
  status: "active" | "suspended";
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "archived";
};

type Context = {
  stepUpSatisfied: boolean;
};

function decideUpdate(
  subject: Subject,
  membership: Membership | null,
  document: Document,
  context: Context
): Decision {
  const policyId = "document.update-owned-draft.v1";
  const deny = (reasonCode: ReasonCode): Decision => ({
    effect: "Deny",
    reasonCode,
    policyId
  });

  if (!subject.authenticated) {
    return deny("SUBJECT_UNAUTHENTICATED");
  }
  if (!membership) {
    return deny("MEMBERSHIP_MISSING");
  }
  if (membership.userId !== subject.id ||
      membership.tenantId !== document.tenantId) {
    return deny("CROSS_TENANT");
  }
  if (membership.status !== "active") {
    return deny("MEMBERSHIP_INACTIVE");
  }
  if (membership.role !== "editor") {
    return deny("ROLE_INSUFFICIENT");
  }
  if (document.ownerId !== subject.id) {
    return deny("NOT_RESOURCE_OWNER");
  }
  if (document.status !== "draft") {
    return deny("RESOURCE_STATE_BLOCKED");
  }
  if (!context.stepUpSatisfied) {
    return deny("STEP_UP_REQUIRED");
  }
  return {
    effect: "Permit",
    reasonCode: "OWNER_EDITOR_DRAFT_PERMIT",
    policyId
  };
}
~~~

The function above uses a **fixed short-circuit order**: for example, if a user both lacks the role and is not the owner, the primary reason is `ROLE_INSUFFICIENT`. This is a design choice for consistent results and **does not mean** other causes are absent. `REQUIRED_ATTRIBUTE_UNAVAILABLE` is reserved for failures to fetch mandatory attributes at the data-loading layer; the pure function above expects complete data.

These reasons do not need to be exposed to the client. The handler uses only `decision.effect === "Permit"` to decide whether to proceed.

### Handler: Do Not Turn Reason into Permission

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // Repository, response, and audit functions are illustrative code.
  const actor = await requireAuthenticatedSubject(request);
  const requestId = getTrustedRequestId(request);

  let document: Document | null;
  let membership: Membership | null;
  try {
    document = await repository.findDocumentById(documentId);
    if (!document) {
      // Do not let caller infer whether nearby document IDs exist.
      await auditInternal({
        requestId, actorId: actor.id, action: "document.update",
        resourceId: documentId, effect: "Deny",
        reasonCode: "RESOURCE_NOT_FOUND"
      });
      return notFound({ requestId });
    }

    // Use the resource's real tenant, not a client-declared tenant.
    membership = await repository.findMembership(
      actor.id, document.tenantId
    );
  } catch (error) {
    // PIP/DB failure => fail closed. Write sanitized internal alert.
    await auditDependencyFailure(requestId, actor.id, "document.update");
    return serviceUnavailable({ requestId });
  }

  const context = await trustedStepUpContext(request, actor);
  const decision = decideUpdate(
    { id: actor.id, authenticated: true },
    membership,
    document,
    context
  );

  await auditInternal({
    requestId,
    actorId: actor.id,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId,
    effect: decision.effect,
    reasonCode: decision.reasonCode,
    policyId: decision.policyId
  });

  if (decision.effect !== "Permit") {
    // Do not disclose ownerId, role, tenant, or detailed policy.
    return notFound({ requestId });
  }

  const changes = validateAllowedUpdateFields(request);
  const result = await repository.updateOwnedDraftConditionally({
    documentId: document.id,
    expectedTenantId: document.tenantId,
    expectedOwnerId: actor.id,
    changes
  });
  if (!result) return conflict({ requestId });
  return ok(toAuthorizedDocumentView(result));
}
~~~

The response helpers, `auditInternal`, and repository are **illustrative interfaces**, not ready-made libraries. In production code, failures in `trustedStepUpContext` must also **fail closed**; mandatory audit failure must never allow sensitive operations to continue. If a handler returns `404` for all Denies, ensure this policy aligns with API expectations and carefully consider legitimate user UX exceptions.

At the database layer, `updateOwnedDraftConditionally` must constrain owner/tenant/state and use transactions, versioning, or an appropriate mechanism to mitigate **time-of-check/time-of-use (TOCTOU)** risks. A Permit with a valid reason is still insufficient if document state changes before the write executes.

### Conditional Write Statement Example

~~~sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :authenticated_user_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING id, version;
~~~

This query enforces owner/tenant/status invariants at write time. Role permissions, active membership, and step-up checks must still be handled consistently in the workflow; a single SQL query alone is not the entire policy. If the update affects zero rows, the execution outcome is `Conflict` or condition no longer satisfied; never misrecord it as "Permit and succeeded".

## 8. Reasons in Auditing and Incident Investigation

A useful decision record can include:

~~~json
{
  "event": "authorization.decision",
  "requestId": "req-7a3",
  "timestamp": "2026-11-28T10:00:00Z",
  "actorId": "user-minh",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-42",
  "tenantId": "T-A",
  "effect": "Deny",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "policyId": "document.update-owned-draft.v1",
  "policyVersion": "1"
}
~~~

IDs and timestamps are examples only. For impersonation or delegation, record the **actual actor** and **effective subject** separately; the reason should link to evaluations of both delegation rights and the effective subject's permissions.

A diagnostic audit trail should answer: **who requested which action, on which resource, belonging to which tenant, which policy version returned which effect, and why**. Never log passwords, access tokens, cookies, document contents, secrets, or card details.

### Collect Enough, Avoid Over-Collection

- **Log standard codes:** `effect`, `reasonCode`, `policyId`, `requestId`, actor, action, resource, timestamp.
- **Log selective details:** rule ID or policy version to reproduce the decision; appropriately categorized attribute state codes.
- **Restrict access:** internal reasons can reveal tenant structures or policies, so only authorized personnel may view them.
- **Respect retention periods:** protect logs from unauthorized tampering/deletion and define data lifecycle rules.
- **Link to execution outcome:** log `authorizationEffect` separately from `executionOutcome` to know whether a Permit actually caused a change.

When building analytics, group by code and policy/version to detect shifts. Avoid treating reason codes as the sole indicator of incidents: a spike in `MEMBERSHIP_MISSING` might stem from legitimate users not yet granted access or from a data-sync bug; correlate with operational context.

## 9. Security Boundaries When Explaining Reasons

### 9.1. Do Not Reveal Resources the Caller Is Not Permitted to Know

Suppose An guesses a document ID belonging to another tenant. If the API returns:

~~~json
{
  "error": "CROSS_TENANT",
  "details": "D-987 belongs to tenant T-B and owner is Hoa"
}
~~~

then the response has leaked the tenant and owner. The API can use a generic message such as `Resource not found`, while internal audits still record `CROSS_TENANT` if that fact was verified from trusted sources. Also examine differences in status codes, response timing, result counts, and validation messages to avoid side-channel data leakage.

### 9.2. Do Not Trust Client-Sent Reasons

The client may supply a sanitized/validated correlation ID, yet **must never dictate** `reasonCode` or `policyId`. Values such as `{"reasonCode":"ADMIN_OVERRIDE"}` sent in the body are never valid authorization proof. Reasons must be generated by server-side policy evaluation on trusted subject/action/resource/context.

### 9.3. Do Not Use Reasons to Bypass Checks

Never write:

~~~ts
// Wrong: lacking one Deny code does not mean Permit.
if (decision.reasonCode !== "CROSS_TENANT") {
  executeSensitiveAction();
}

// Right condition: final evaluated and combined effect.
if (decision.effect === "Permit" && obligationsSatisfied) {
  executeSensitiveAction();
}
~~~

If policy evaluation times out, a mandatory attribute is missing, or all rules return `NotApplicable`, the PEP must still deny. Never grant Permit because "no prohibit reason was found".

### 9.4. Do Not Let Reasons Become a Privilege Escalation Bypass

Some applications use reason codes to display remediation guidance, such as "request editor role", "change owner", or "re-verify session". Suggestions should appear only in channels the user is allowed to see and **must never perform permission grants automatically**. Seeing a `ROLE_INSUFFICIENT` error does not mean the user is allowed to call `role.grant` or switch to another tenant.

### 9.5. On Evaluation Failure, Fail Closed

If the PIP or policy service is unavailable, log `Indeterminate`/`POLICY_DEPENDENCY_ERROR` internally, refuse the action, and return an appropriate transient error code. Never guess memberships or assign default roles to "help the request keep running".

## 10. Scenario and Testing Matrix

Suppose the `document.update` policy requires an active editor in the document's tenant, being the owner, a draft document, and a step-up verified session.

**Data:**

- Minh is an active `editor` in `T-A`, step-up verified.
- Lan is an active `viewer` in `T-A`, owner of `D-2`.
- Hoa is an active `editor` in `T-B`.
- `D-1`: tenant `T-A`, owner Minh, draft.
- `D-2`: tenant `T-A`, owner Lan, draft.
- `D-3`: tenant `T-A`, owner Minh, approved.
- `D-4`: tenant `T-B`, owner Hoa, draft.

| Request | Expected Effect | Selectable Internal Reason |
| --- | --- | --- |
| Minh updates `D-1` | Permit | `OWNER_EDITOR_DRAFT_PERMIT` |
| Minh updates `D-2` | Deny | `NOT_RESOURCE_OWNER` |
| Lan updates `D-2` | Deny | `ROLE_INSUFFICIENT` |
| Minh updates `D-3` | Deny | `RESOURCE_STATE_BLOCKED` |
| Hoa updates `D-1` | Deny | `MEMBERSHIP_MISSING` (no membership in `T-A`) |
| Minh updates `D-4` | Deny | `MEMBERSHIP_MISSING` (no membership in `T-B`) |
| Minh updates `D-1` when membership is suspended | Deny | `MEMBERSHIP_INACTIVE` |
| Minh updates `D-1` when step-up is invalid | Deny | `STEP_UP_REQUIRED` |
| Failed to load membership from PIP | Indeterminate | `POLICY_DEPENDENCY_ERROR` |
| Action matches no policy in engine supporting NotApplicable | NotApplicable | `NO_APPLICABLE_POLICY` |

Note: specific reasons depend on **check order and policy combining**. For instance, in the sample code, when no membership exists it returns `MEMBERSHIP_MISSING`, lacking sufficient information to assert `CROSS_TENANT` definitively. Do not attempt to "guess" another user tenant just to produce a more detailed reason.

### Practice Exercises

1. Minh requests to update `D-2`. Why might `NOT_RESOURCE_OWNER` be suitable in audit logs while public API responses should use a generic code?
2. A role policy yields Permit and a state policy returns Deny. Under deny-overrides, which outcome should the final reason represent?
3. An API returns `403` due to insufficient permissions, yet the audit logs `Permit` because an RBAC rule matched. Where is the bug?
4. If a membership query fails due to a database timeout, may the system use `NO_APPLICABLE_POLICY` and continue execution?
5. A user received Permit to update `D-1`, yet the SQL command updated 0 rows because the version changed. Record `Deny` or `Permit + Conflict`?
6. If a list endpoint properly filters documents by permission, yet returns `reasonCode=CROSS_TENANT` for each excluded ID, what leakage can occur?

**Suggested Answers:**

1. Internal codes pinpoint policy causes; the client should not necessarily learn who owns the document or whether it exists.
2. The reason must follow the **final decision** `Deny` and the blocking rule, not the intermediate Permit.
3. Auditing read the outcome from a rule before PDP combining or from a non-final branch; it must record the effect after combining.
4. No. That is an evaluation error (`Indeterminate` or equivalent error code) and must **fail closed**.
5. Record **authorization = Permit** and **execution = Conflict** separately; do not misinterpret it as denied permission.
6. The caller can infer resource existence and tenant scope even though the API did not return document content.

### Implementation Testing Checklist

| Test Group | What to Assert |
| --- | --- |
| **Effect and reason** | Every case has the right effect; reason belongs to the catalog and matches real cause |
| **RBAC / ABAC** | Missing role, disallowed status, unmet step-up produce consistent reasons |
| **Object-level / tenant** | Swapping ID/tenant grants no permission; public reasons do not leak owner or tenant |
| **Combining** | Intermediate Permit never overrides Deny per configured algorithm |
| **NotApplicable / Indeterminate** | Non-applicable policies, missing attributes, and dependency failures never execute |
| **Execution outcome** | Permit with conflict/timeout is logged separately; Deny causes no side effects |
| **Audit** | Contains request ID, actor/effective subject if needed, action, resource, tenant, policy, effect, reason |
| **API response** | `401`/`403`/`404`/`409` align with contract; no sensitive info leaked |
| **List/export/job** | Does not leak filtered resources or detailed reasons for out-of-scope data |
| **Policy changes** | Reason codes follow contract/versioning; tests updated when adding rules or changing combining |

With automated testing, verify **decision, access-controlled audit logs, and execution outcomes**. For example, `Deny` must not modify the database, create an export job, or emit a completion event. An accurate reason code while data is still written erroneously remains a severe authorization bug.

## 11. Key Takeaway

**A decision reason explains an authorization decision, yet is not the granted permission itself.** A request must be evaluated from **subject, action, resource, and context**, properly combining RBAC, ABAC, object-level, and tenant policies. Use the **final effect** to allow or deny, use **stable reason codes** for testing and auditing, and map to **safe public messages**. Never expose owners, tenants, sensitive attributes, or policy internals to unauthorized callers; when data is missing or evaluation fails, **deny by default** and log the incident. Separate **decision reasons** from **execution outcomes** so both the authorization system and business actions remain auditable.
