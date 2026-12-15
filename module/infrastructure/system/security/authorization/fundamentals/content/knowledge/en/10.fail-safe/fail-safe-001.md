# Fail Closed: Denying Safely When Access Cannot Be Confirmed

## Learning Objectives

In an authorization system, a request is handled safely when the system can prove that the subject is **allowed** to perform a specific action on a specific resource within the current context. But what happens if the policy evaluation service does not respond, role information fails to load, configuration is corrupted, or the decision outcome is indeterminate?

**Fail closed** is the principle that **when a valid allow decision cannot be established, the system must not automatically grant access**. For authorization, this means the enforcement point must deny or defer the protected operation whenever there is no trustworthy basis to allow it, while returning an appropriate error and recording the incident state.

This lesson focuses on fail closed in the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module: access is evaluated by **subject, action, resource, context**, via RBAC/ABAC, object-level and tenant boundaries, policy administration, server-side enforcement, auditing, and failure-scenario testing.

After this lesson, you will be able to:

1. Distinguish **fail closed**, **fail open**, **deny by default**, and standard authorization decisions.
2. Identify how failure states in PDP/PIP/PAP, sessions, tokens, policy caches, and data sources affect permissions.
3. Design a PEP that only allows requests through upon receiving a **valid and qualified Permit**, properly handling `Deny`, `NotApplicable`, `Indeterminate`, and technical errors.
4. Preserve action, object, and tenant boundaries even during system degradation or asynchronous operation.
5. Distinguish HTTP error responses from security decisions, and test that denied access **produces no side effects**.

## 1. The Problem: Should Unverifiable Access Be Allowed Through?

Suppose instructor An has logged into tenant A and sends a request to update a submission:

```http
PATCH /api/submissions/sub-42/grade
Content-Type: application/json

{"score": 8.5}
```

According to policy, An may only grade submissions belonging to a course An is assigned to, within a tenant where An holds a valid membership, and while the submission is in a gradable state. The server must evaluate:

```text
authorize(
  subject  = An (authenticated, belongs to tenant A),
  action   = submission:grade,
  resource = sub-42 (course, tenant, actual status),
  context  = timestamp, assignment state, active policy
)
-> Permit or Deny
```

If the result is `Permit` and the enforcement point preserves the constraints on write, the request can proceed. If `Deny`, it must stop. However, if the membership database times out and the server **does not know** whether An is assigned to grade this course, allowing the update "to avoid impacting the user" turns an infrastructure incident into an authorization bypass path.

Two ways to handle this:

| Strategy | When membership cannot be verified | Consequence |
| --- | --- | --- |
| **Fail open** | Skip the check and allow grading | Increases short-term availability but risks unauthorized grade writes |
| **Fail closed** | Do not perform grading; return an error and monitor the incident | Reduces unauthorized access risk; may disrupt legitimate functionality |

**Fail closed does not mean every request is denied all the time.** When policy and data are complete, the system still grants access for valid actions. The principle only requires that **a permission verification failure never automatically turns into an allow decision**.

## 2. Distinguishing Fail Closed from Related Principles

| Concept | Meaning | Example |
| --- | --- | --- |
| **Fail closed** | On error or inability to prove access, do not let the protected operation continue | PDP times out, API does not send the update command |
| **Fail open** | When the check fails, continue as if permitted | `catch { return true; }` inside an authorization function |
| **Deny by default** | When no allow rule applies, deny by default | A new action is not yet in policy, PDP does not return `Permit` |
| **Least privilege** | Grant only permissions needed by duty, resource, tenant, and duration | A teaching assistant only has grading permission in one course |
| **Complete mediation** | Every sensitive access path must pass through effective enforcement | REST, GraphQL, and workers all enforce policy |
| **Defense in depth** | Multiple protection layers reinforce each other when one layer fails | Service-layer policy combined with tenant constraints at the database |

**Deny by default** is the rule for handling situations where **there is no valid allow in policy**. **Fail closed** also encompasses the system's safe response when **it is unable to evaluate or enforce a decision**, such as network failures, corrupted policies, missing attributes, or invalid caches.

Both aim at one thing: **grant access only on a verified basis and within the proper scope**. However, a technical PDP failure can be reported as a service error rather than telling the user they have no permission at all.

## 3. Roles of PEP, PDP, PAP, and PIP During Failures

Four components in an authorization architecture typically have these responsibilities:

- **PEP — Policy Enforcement Point:** blocks or allows operations according to the decision, at the API, service, worker, gateway, or database.
- **PDP — Policy Decision Point:** evaluates policy with `subject, action, resource, context` to return a decision.
- **PAP — Policy Administration Point:** manages versioning, approval, and distribution of policies.
- **PIP — Policy Information Point:** provides role, tenant, owner, status, assignment, and other attributes needed to make a decision.

Safe flow:

```mermaid
flowchart TD
    A[Client sends request] --> B[Authenticate subject or identify anonymous]
    B --> C[PEP normalizes action and resource]
    C --> D[Fetch trusted attributes from PIP]
    D --> E[PDP evaluates policy managed by PAP]
    E -->|Valid Permit| F[PEP checks obligations and scope]
    F --> G[Execute guarded operation]
    E -->|Deny| H[PEP denies]
    E -->|Not applicable or indeterminate| H
    D -->|Error/missing essential data| I[PEP does not execute operation]
    E -->|Timeout or error| I
    F -->|Cannot fulfill obligations| I
    H --> J[Safe response, appropriate audit]
    I --> J
    G --> K[Record execution outcome, audit]
```

A PEP **must not interpret** "PDP did not return Deny" as permitted. It must receive a valid `Permit` decision that applies to the exact action, subject, object, tenant, policy, and accompanying constraints.

### If the PDP Returns Multiple States

Depending on the policy engine, decisions may include:

| Result | Meaning | Behavior at PEP |
| --- | --- | --- |
| `Permit` | A valid policy permits the action | Allow continuation after verifying required scope/obligations |
| `Deny` | Policy determines the action is not allowed | Stop the operation |
| `NotApplicable` | No policy matches the request | Do not open access automatically; handle via combining/default rules |
| `Indeterminate` | Cannot evaluate reliably due to error or missing data | Do not execute operation without a trustworthy Permit |
| No response / timeout | No valid decision received | Refuse execution, return appropriate service error |

Different policy engines may use different terminology or combining algorithms. Configure **decision combining rules** and the final state at the PEP boundary explicitly. For protected actions, an indeterminate result must never silently become `Permit`.

## 4. Failure Modes Requiring Fail-Closed Handling

An authorization policy depends on many components. Below are real-world scenarios:

| Failure point | What is no longer trustworthy? | Safe handling |
| --- | --- | --- |
| Corrupted, invalid-signature, or expired credential | Subject identity | Do not build a privileged principal; login-required endpoints usually return `401` |
| Membership/role lookup from PIP times out | Subject permissions within tenant | Do not assume a role; stop actions requiring membership |
| Unable to load resource | Owner, tenant, object status | Do not grant access based on unknown attributes |
| Invalid policy bundle | Applicable rules | Do not use broken policy to return Permit; use fallback version **only when verified and approved for use** |
| PDP timeout or malformed response | Authorization decision | Block operation; return service error, monitor incident |
| Decision cache expired | Current validity of grant or policy | Do not treat stale `Permit` as valid indefinitely |
| Unable to apply filter or field mask | Scope of data allowed to be read | Do not return raw unfiltered data |
| Unable to check write guards | Permission at the moment of data mutation | Do not commit updates that might bypass policy |
| Mandatory audit cannot be guaranteed | Audit condition of a sensitive action | Do not execute if policy requires audit as a mandatory obligation |
| Worker cannot verify delegation | Who is allowed to run the job and in which tenant | Defer/cancel job per policy; do not use service role as a bypass |

"No longer trustworthy" **does not mean the data is definitely wrong**. But when the system cannot verify a condition required by policy, there is no safe basis to allow.

### Missing Critical Attributes Differ from False Attribute Values

For example, `resource.ownerId = null` may be valid data for an ownerless resource type, or it may be an input error. Schema and policy must be defined clearly. Avoid ambiguous checks like `if (!ownerId) allow`. If an attribute required to determine access is missing, the request must not be allowed by default.

## 5. Security "Deny" Does Not Necessarily Mean HTTP 403

Fail closed is about **not performing unauthorized access**, not forcing every failure to return one HTTP code.

| Scenario | Reference response | Rule to uphold |
| --- | --- | --- |
| Unauthenticated at a login-required endpoint | `401 Unauthorized` | Do not allow operations without establishing a valid identity |
| Authenticated but lacking permission | `403 Forbidden` | Do not read/write unauthorized data |
| Cross-tenant resource or existence must be hidden | `404 Not Found` | Do not disclose existence or content |
| PDP/PIP unavailable | `503 Service Unavailable` or appropriate server error | Do not auto-Allow |
| Internal config/policy error | `500`/`503` depending on system | Do not bypass authorization |
| Resource or role changed before write | `409 Conflict` or cause-specific denial | Do not write against policy |
| Invalid request | `400 Bad Request` | Do not evaluate based on invalid data |

For example, if the permission service is timing out: returning `403` might mislead the user into thinking their role was permanently revoked. Returning `503` is more appropriate for a temporary failure. Regardless of the status code chosen, **never execute the operation before returning the error**.

For sensitive GET requests, hiding resources with `404` requires consistency in error body and headers, and avoiding data leaks via side channels where possible.

## 6. Policy Model with Action, Object, and Tenant

To implement fail closed properly, allow policies must be specific. For example, a course platform specifies:

- Everyone, including anonymous users, can read **published and public** documents of the served tenant.
- Tenant members with role `viewer` or `editor` may read internal documents of the right tenant if policy permits.
- `editor` may only edit drafts they own within the right tenant.
- Other actions or requests missing required data are denied.

Example decisions:

| Subject | Action | Resource | Result |
| --- | --- | --- | --- |
| Anonymous | `document:read` | Published/public in website tenant | `Permit` per public rule |
| Anonymous | `document:update` | Any | `Deny` |
| Tenant A editor | `document:update` | Draft A, matching owner | `Permit` |
| Tenant A editor | `document:update` | Draft A, different owner | `Deny` |
| Tenant A editor | `document:update` | Tenant B draft | `Deny` |
| Tenant A editor, membership failed to load | `document:update` | Draft A | Do not allow update because permission is unverified |
| Tenant A viewer | `document:read` | Tenant A internal | May be `Permit` per policy |
| Tenant A viewer | `document:read` | Tenant B internal | `Deny` |

**A public resource is not a "skip all checks" exception.** It is an explicit `Permit` decision for the public action and public conditions. If `public/published` status cannot be verified due to a PIP error, the system must not assume every document is public.

### Both RBAC and ABAC Must Fail Closed

With **RBAC**, failing to find a matching role does not mean falling back to a stronger default role. With **ABAC**, attributes such as owner, tenant, status, MFA, expiration, and context must have trustworthy values. If an essential attribute cannot be loaded, policy must deny safely instead of skipping that condition.

Object-level permissions (ACL/owner/sharing) may have multiple sources. Ensure that failing to find an ACL **is not misinterpreted** as a "public for everyone" ACL, and cached results from another document are never misapplied by ID.

## 7. TypeScript Example: PEP Denies When PDP Fails

The snippet below separates **permission evaluation** from **execution**. The example uses an abstract policy engine to illustrate cases where the PDP returns an indeterminate result or raises an error.

### 7.1. Data Types and Decision Contract

```ts
type Subject =
  | { kind: "anonymous" }
  | {
      kind: "authenticated";
      userId: string;
      tenantId: string;             // Membership verified by backend.
      roles: ReadonlySet<"viewer" | "editor">;
    };

type Action = "document:read" | "document:update";

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published";
  visibility: "public" | "tenant";
  version: number;
};

type AuthzRequest = {
  subject: Subject;
  action: Action;
  resource: Document;
  requestedTenantId: string;        // Verified tenant context.
};

type Decision =
  | { effect: "Permit" }
  | { effect: "Deny" }
  | { effect: "NotApplicable" }
  | { effect: "Indeterminate" };

// Illustrative PDP for the policy in this lesson.
function evaluatePolicy(req: AuthzRequest): Decision {
  const { subject, action, resource, requestedTenantId } = req;

  if (resource.tenantId !== requestedTenantId) {
    return { effect: "Deny" };
  }

  if (
    action === "document:read" &&
    resource.visibility === "public" &&
    resource.status === "published"
  ) {
    return { effect: "Permit" };
  }

  if (subject.kind === "anonymous") return { effect: "Deny" };
  if (subject.tenantId !== resource.tenantId) {
    return { effect: "Deny" };
  }

  if (action === "document:read") {
    const roleAllowsRead =
      subject.roles.has("viewer") || subject.roles.has("editor");
    return {
      effect: roleAllowsRead && resource.visibility === "tenant"
        ? "Permit" : "Deny",
    };
  }

  if (action === "document:update") {
    const allowed =
      subject.roles.has("editor") &&
      subject.userId === resource.ownerId &&
      resource.status === "draft";
    return { effect: allowed ? "Permit" : "Deny" };
  }

  return { effect: "NotApplicable" };
}
```

In the illustrative snippet, `Document`, membership, and attributes are **already verified data**. If the actual service fails to load owner, tenant, or status, the request preparation layer must not construct a fake object with default values that could lead to `Permit`.

Code note: the `Action` type restricts valid actions at the TypeScript level; at the HTTP boundary you must still validate the action and input data at runtime, because network requests do not obey static types.

### 7.2. Safe Result Checking at the PEP

```ts
type EvaluationResult =
  | { kind: "valid"; decision: Decision }
  | { kind: "unavailable" };

async function evaluateSafely(
  request: AuthzRequest,
): Promise<EvaluationResult> {
  try {
    // Assumes replacement with policyClient.evaluate(request).
    const decision = await policyClient.evaluate(request);

    // Do not trust a response missing effect or having an unexpected format.
    if (!decision || !["Permit", "Deny", "NotApplicable", "Indeterminate"]
      .includes(decision.effect)) {
      return { kind: "unavailable" };
    }

    return { kind: "valid", decision };
  } catch {
    // Timeout, network error, policy engine error, etc.
    return { kind: "unavailable" };
  }
}

async function updateDocument(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject: Subject = req.authenticatedOrAnonymousSubject;
  const tenantId = req.trustedTenantContext.tenantId;
  const document = await documentRepository.findInTenant(
    req.params.documentId,
    tenantId,
  );

  // Resource loading errors must be handled at the data-access boundary:
  // do not turn a database error into a "default document".
  if (!document) return res.sendStatus(404);

  const evaluation = await evaluateSafely({
    subject,
    action: "document:update",      // Server determines the action.
    resource: document,
    requestedTenantId: tenantId,
  });

  if (evaluation.kind === "unavailable") {
    await recordAuthzFailureSafely(req, "PDP_UNAVAILABLE");
    return res.sendStatus(503);      // Do not write data.
  }

  if (evaluation.decision.effect !== "Permit") {
    await recordAuthzDenialSafely(req, evaluation.decision.effect);
    return res.sendStatus(403);      // Do not write data.
  }

  const patch = validateEditableFields(req.body);

  // Repository MUST re-check role/tenant/owner/status/version
  // inside a transaction or trustworthy guarded write mechanism.
  const outcome = await documentRepository.updateWithGuards({
    actor: subject,
    tenantId,
    documentId: document.id,
    expectedVersion: document.version,
    action: "document:update",
    patch,
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);

  await recordAuthzAppliedSafely(req, "document:update", document.id);
  return res.sendStatus(204);
}
```

Functions `policyClient.evaluate`, `recordAuthzFailureSafely`, `documentRepository.updateWithGuards`, and request/response types are **illustrative interfaces**. In a real implementation, database errors, validation, logging, and responses must also be handled deliberately. `updateWithGuards` is only safe when it actually enforces business conditions at the write point.

With a remote policy engine, beyond the `effect` structure you must ensure the returned decision **matches the exact request and a trusted source** (subject/action/resource/tenant, policy version, transport integrity). A `Permit` for a tenant A document must never be reused for a tenant B document.

### 7.3. Common Dangerous Code Patterns

```ts
// Wrong: PDP failure becomes permitted.
const allowed = await authorize(request).catch(() => true);
if (allowed) await documentRepository.update(...);

// Wrong: only denies explicit Deny; error or undefined becomes Permit.
if (decision?.effect !== "Deny") {
  await documentRepository.update(...);
}

// Wrong: declares a strong default role when data is missing.
const role = databaseRole ?? "tenant_admin";

// Wrong: treats a resource without an ACL as public.
const canRead = acl ? checkAcl(acl, subject) : true;
```

The safe mindset is: **proceed only upon receiving a valid `Permit` with the exact right scope**, and when mandatory preconditions for execution are guaranteed. Every place capable of mutating data or disclosing information needs this guardrail.

## 8. Fail Closed Right at the Write Operation: Avoiding TOCTOU

Even a valid `Permit` result only reflects state at evaluation time. Suppose:

```text
t0: Editor An owns doc-42, doc-42 is in draft status.
t1: PDP returns Permit for document:update.
t2: Admin revokes editor role or someone else publishes doc-42.
t3: Original API executes UPDATE based on the stale decision.
```

Without a guard, the change at `t2` is not honored and data is modified outside permission. This is the **time-of-check/time-of-use** problem.

Partial SQL guard:

```sql
UPDATE documents
SET title = :title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'draft'
  AND version = :expected_version;
```

This SQL statement **is not sufficient** to check role and owner. The system must combine owner/membership conditions or check within the same transaction using appropriate locking/version control. If conditions cannot be verified at write time, do not commit the change.

If policy requires permission revocation to take effect immediately, the design must specify how role/grant updates synchronize with in-flight writes. Simply adding a PDP call before a transaction does not solve race conditions by itself.

### Restricting Modifiable Fields

Fail closed also applies when the **allowed scope** cannot be enforced. `document:update` may only permit editing `title` and `description`. If the payload contains `ownerId`, `tenantId`, `role`, or `status` without a separate action, the server must deliberately strip them or reject according to the API contract. Never use an arbitrary update helper that defeats the meaning of the evaluated permission.

## 9. Fail Closed for Lists, Data Filters, and Report Exports

A PDP may permit `document:list`, but that does not mean returning the entire database. The PEP must apply tenant, object, and field filters before returning data.

For example, a tenant A member may list public documents in the tenant and documents they own:

```sql
SELECT id, title, status
FROM documents
WHERE tenant_id = :trusted_tenant_id
  AND (
    visibility = 'tenant_public'
    OR owner_id = :authenticated_user_id
  )
ORDER BY id
LIMIT :page_size;
```

If the permission-filter builder service does not respond, the safe behavior is **not running `SELECT * FROM documents` to return full results**. Likewise, if the system cannot apply a field whitelist, it must not return the full object containing private notes, emails, or confidential data.

For aggregated results (dashboards/reports), missing a tenant filter can leak data through totals, pagination, charts, or CSV files. A feature-level `Permit` decision must never become access to every record.

### Decisions with Obligations or Scope

Some policy engines return accompanying conditions:

```json
{
  "effect": "Permit",
  "resourceScope": { "tenantId": "tenant-A" },
  "allowedFields": ["id", "title"],
  "obligations": ["audit_sensitive_read"]
}
```

This is an illustrative structure, not a universal schema for all engines. If the PEP **does not understand or cannot enforce** a mandatory obligation, it must not ignore the obligation and continue. In some designs, failing to record audit for a sensitive operation is a reason to abort; a transactional outbox or reliable audit pipeline can balance safety and availability.

## 10. Caching, Fallback, and Availability

Fail closed can cause disruptions when PDP/PIP is unavailable. That does not mean the system must call a remote PDP for every request or suffer unbounded latency. You can design to stay safe while reducing operational risk:

### 10.1. Cache Decisions Only While Still Valid

A cached `Permit` decision should be bound to:

- Subject and affecting memberships/roles.
- Action, resource ID/type, tenant, and context.
- Policy version and relevant attributes.
- An appropriately short TTL and revocation/invalidation mechanism when permissions, owner, or status change.

If the cache has expired or is missing a critical part of the key, **do not automatically use a stale `Permit`** when the PDP is failing. An overly broad cache or one without revocation management can become an access backdoor.

### 10.2. Using a Valid Fallback Policy Differs from Bypassing Policy

A system can deploy a **pre-verified and pre-approved policy snapshot** to maintain service when the remote policy store temporarily loses connectivity. Decisions are still evaluated against a defined, valid policy with appropriate version and constraints; it is not a default Allow.

Clearly define the fallback's validity window, how dangerous policies are revoked, and behavior when the fallback policy no longer meets current requirements. Never write code saying "if policy fails to load, let all admin actions pass."

### 10.3. Timeouts and Recovery Mechanisms

Techniques such as bounded timeouts, circuit breakers, PDP health checks, multi-replica deployments, pre-release policy verification, and decision latency monitoring help prevent hangs. When no trustworthy decision is available, the execution path must still stop safely.

### 10.4. Infrastructure Incidents Must Not Create Arbitrary "Emergency Admin Paths"

A system may need a **break-glass** mechanism in emergencies. This must be a **pre-designed special authorization procedure**: accountable person, strong authentication, narrow scope, time limit, justification, and independent audit. A valid break-glass mechanism is not equivalent to "turn off authorization when the PDP breaks."

Systems with special availability requirements need risk analysis and clear policies per function. The fail-closed principle is about not granting access without valid grounds; it does not prohibit designing a strictly authorized recovery path.

## 11. Anonymous Subjects and Public Data During Failures

A website may let anonymous users view published, public courses. If an endpoint contains truly public content, allowing anonymous access based on a **successfully evaluated public policy** is normal.

For example:

```text
Permit anonymous course:read if:
  course.status == published
  AND course.visibility == public
  AND course.tenantId == requestedTenantId
```

However, if the PIP fails to return `visibility`, the server must not default to `public`. If `published` status is unknown, it must not return drafts. If the tenant boundary is missing, it must not query "all public courses" when business rules only allow viewing the served tenant's courses.

Similarly, **no credential** on an endpoint supporting anonymous access differs from **a credential sent that is invalid**. With invalid/expired credentials, the server must handle authentication properly, typically `401`. Never synthesize an authenticated principal, and never downgrade a broken token to anonymous in flows where downgrading could leak data or hide errors.

## 12. Background Jobs, Message Queues, and Service Accounts

A PEP at the API is insufficient if operations continue in an asynchronous worker.

For example, a tenant A analyst requests a report export. The API verifies `report:export` and enqueues a job. Later, the analyst's permission is revoked; the worker runs 10 minutes later using a service account with read access across all tenants.

The system needs one of these safe models, depending on requirements:

1. **Re-evaluate at the worker:** verify actor, action, tenant, dataset, and grant validity when starting or processing sensitive steps.
2. **Time-bounded scoped delegation:** pass integrity-protected authorization evidence with clear scope and TTL; the worker executes strictly within that scope.
3. **Cancel/revoke jobs:** when operations must be prevented after revocation, stop pending jobs or revoke result retrieval per policy.
4. **Preserve data boundaries:** all queries still filter by tenant, object, and rows/columns, even though the service account has broad infrastructure privileges.
5. **Protect output files:** when downloading generated files, check the `report:download` action, owner/tenant/capability, and appropriate TTL.

Do not trust the payload:

```json
{
  "actorId": "u-17",
  "tenantId": "tenant-A",
  "action": "report:export",
  "isAuthorized": true
}
```

An `isAuthorized` field does not prove the decision is still valid or the message was not tampered with. The worker must verify the delegation source and permission state according to the chosen model. Otherwise, a high-privilege service account can be exploited as a **confused deputy**.

For unverifiable messages, fail closed can mean not executing and routing to an error/investigation queue, rather than silently dropping all traces. Record the reason so operations can investigate without opening access.

## 13. Policy, Audit, and Monitoring Fail-Closed Errors

A safe system needs to know why a request was blocked and be able to explain it to the operations team without leaking sensitive information to the caller.

Audit example:

```json
{
  "timestamp": "2026-11-28T09:00:00Z",
  "actorId": "u-17",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-42",
  "authorizationOutcome": "unavailable",
  "reasonCode": "PDP_TIMEOUT",
  "executionOutcome": "not_executed",
  "policyVersion": "v12",
  "traceId": "req-abc123"
}
```

This is illustrative data. Distinguish **authorization decision**, **technical error**, and **execution outcome**. An `authorizationOutcome=unavailable` field describes that the system could not evaluate access; do not misrecord it as "user lacks role."

Depending on risk and design, monitor:

- Rates and latencies of `Permit`, `Deny`, `NotApplicable`, and `Indeterminate`.
- PDP timeouts/connection errors and PIP attribute lookup failures.
- Sensitive requests blocked due to missing policy/attributes.
- Detection of corrupted policies, version mismatches, or policy update failures.
- Expired decision caches, invalidation failures, and time-to-effect for permission revocation.
- Data-mutating actions occurring after `Deny`/authorization errors, if detected by tests or monitoring.
- Rate of jobs rejected/canceled due to invalid delegation.

Sensitive systems may require mandatory audit to be reliably recorded before allowing privileged operations. If audit is a policy obligation, audit failures must be handled via durable writes or denial, not merely logging a warning and continuing.

**Limit information in client responses:** do not return stack traces, internal roles, policy contents, resource IDs from other tenants, or credentials. The system may return a generic error code and trace ID so operations can look up detailed audit logs.

## 14. Testing Fail Closed via Deliberate Faults

Fail closed must be verified at the **enforcement point**. A unit test asserting only that the PDP returns `Indeterminate` is insufficient if the API ignores the result and writes data anyway.

### 14.1. Test Matrix

| Scenario | Decision / state | What must be verified |
| --- | --- | --- |
| Valid editor edits own draft | `Permit` | Only allowed fields are updated |
| Editor edits another tenant's document | `Deny` | Cross-tenant document is unchanged |
| Viewer requests update | `Deny` | No data written, no event emitted |
| Action has no policy yet | `NotApplicable` | Not auto-Allowed |
| PIP disconnects, cannot load role | Missing essential attribute | No permission granted from default role |
| PDP timeout or 500 | No valid decision | Not executed, appropriate service error returned |
| PDP returns malformed-schema JSON | Untrustworthy result | `undefined` is not treated as Permit |
| Cached Permit has expired | Decision no longer valid | Stale Permit not used to bypass PDP |
| Role revoked before write | Permission state changed | Transaction/guard does not commit against policy |
| Resource transitions from draft to published | Resource state changed | Update blocked after transition |
| Cannot apply tenant filter to list | Obligation/filter failed | Entire dataset not returned |
| Anonymous reads public document | Explicit `Permit` | Only verified public information returned |
| Anonymous, failed to load visibility | Missing public info | Document not assumed public |
| Worker receives job missing delegation evidence | Untrustworthy scope | Does not read/export data with broad service account |

### 14.2. Unit Tests for Decision Logic

Test `subject–action–resource–context` tuples with complete data and with critical attributes missing. If PDP results contain multiple states, write tests asserting that **only a valid `Permit`** proceeds to execution. Also test non-applicable policies and fallback/priority rules.

Pseudocode example:

```text
expect(canPass({effect: "Permit"})).toBe(true)
expect(canPass({effect: "Deny"})).toBe(false)
expect(canPass({effect: "NotApplicable"})).toBe(false)
expect(canPass({effect: "Indeterminate"})).toBe(false)
expect(canPass(undefined)).toBe(false)
```

In systems with obligations, `canPass(Permit)` also depends on verifying scope and being able to enforce mandatory obligations, so a simple boolean function should not be used for all complex cases.

### 14.3. Integration Tests and Fault Injection for PEP

Send real requests through the API and sequentially simulate PDP timeout, PIP error response, slow database, missing policy, or expired cache. For each case:

- Verify the API responds according to the error contract.
- **Re-read the database:** no record was updated/deleted outside permission.
- Verify **no unauthorized job, email, event, file, or side effect** was created.
- Verify no private or cross-tenant data is in the response.
- Verify audit/tracing can distinguish technical failures from business `Deny`.

Specification example:

```text
Given: An is editor of tenant A, doc-42 is An's draft
And:   PDP is temporarily unresponsive
When:  An PATCH /api/documents/doc-42
Then:  API returns appropriate service error (e.g., 503)
And:   doc-42 is unchanged
And:   no DocumentUpdated event is emitted

Given: An lost editor role but cache still holds stale Permit
When:  An calls update API after committed revocation time
Then:  PEP does not use the expired permission
And:   data remains intact

Given: Tenant A viewer is allowed to call document:list
And:   tenant filter cannot be constructed
When:  Viewer calls list API
Then:  API does not return system-wide list
And:   log indicates enforcement failure without leaking internal details

Given: Export job for tenant A lacks valid delegation
When:  Worker picks up job
Then:  does not run sensitive data query using service account
And:   job status reflects blocked/routed for investigation
```

### 14.4. Testing Behavior During Prolonged Outages

Beyond single-request tests, test **prolonged incidents**: long PDP disconnection, multiple instances holding caches with different expirations, automatic retries, growing worker backlogs, an old policy version remaining in one deployment region, and recently revoked permissions.

The goal is to ensure the system **never lowers protection levels to recover throughput**. Also measure availability impact and prepare alerts, timeout budgets, manual handling workflows, valid policy rollback capability, and recovery plans.

## 15. Hands-On Exercise

A training platform has three tenants A, B, and C. User Mai is `editor` of A, `viewer` of B, and has no membership in C. An API supports:

- `document:read` for public or permitted internal documents.
- `document:update` for drafts owned by the appropriate owner.
- `report:export` to create tenant-scoped report jobs.
- `report:download` to download generated files, with owner and tenant checks.

Complete four tasks:

1. Write a **policy by subject–action–resource–context** for each action, specifying RBAC, ABAC, and tenant/object scope conditions.
2. Distinguish **truly lacking permission** from **unable to verify permission**: Mai edits a B document; A's PIP times out; Mai's token expires; document A's status fails to load; PDP returns `NotApplicable`.
3. Choose PEP locations at HTTP API, service, report export worker, database, and download gateway. Specify write guards and how to deny when data filters cannot be applied.
4. Write at least eight tests covering PDP timeout, malformed decision schema, stale cache, tampered tenant ID, document transitioning draft→published, anonymous user unable to load visibility, worker with revoked permission, and job with fake `isAuthorized=true`.

A submission meets requirements when it proves **every execution path** proceeds only after a valid decision and preserves data scope, rather than just returning a right error code.

## Key Takeaways

**Fail closed in authorization means that when permission cannot be verified, access is not granted and the protected operation is not executed.** The system only lets requests through upon a valid `Permit` matching the exact subject, action, resource, and context, while the PEP can enforce all tenant, object, field, and mandatory obligation constraints. Failures in authentication, PIP/PDP, policy, tokens, caches, transactions, or workers must never turn into an allow shortcut. Good design combines **deny by default**, **least privilege**, **complete mediation**, clear root-cause auditing, and fault testing against the real API to guarantee safe decisions are still enforced when the system fails.
