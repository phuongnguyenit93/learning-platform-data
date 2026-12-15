# Deny on Policy Error: Protecting Resources When Permissions Cannot Be Decided

A contract management application calls the authorization service to check whether An is allowed to download `CONTRACT-42`. At that exact moment, the policy service fails to respond. If the backend interprets the error as "no deny rule found, therefore allow", a routine infrastructure failure can expose private data. For protected resources, the system must **not execute the operation until it receives a valid allow decision**.

That is the core scenario of **deny on policy error**: when the rule set, required evaluation data, or evaluation component encounters an error, the server preserves the authorization boundary and handles the incident explicitly. The outcome returned to the user may be `403 Forbidden`, `404 Not Found`, or `503 Service Unavailable` depending on the root cause and API contract; the invariant is that **no access is granted simply because the policy failed**.

This lesson belongs to the **Deny by default** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We use the **subject – action – resource – context** model, distinguish identity authentication from authorization decisions, combine RBAC/ABAC, object-level and tenant-level permissions, server-side enforcement, policy management, auditing, and access failure testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **DENY due to policy rejection** from **inability to evaluate the policy** due to an error or missing data.
2. Explain the difference between **deny by default** and **fail closed**, as well as how the PEP handles results from the PDP.
3. Identify common failures across **policy**, **PAP**, **PIP**, **PDP**, caches, and application integration.
4. Design safe error handling for APIs, background jobs, and sensitive operations while preserving system observability and recoverability.
5. Write authorization examples and test suites proving that evaluation errors **cannot expand permissions**.

## 2. How Are Deny by Default and Fail Closed Related?

**Deny by default** means a request is not permitted unless a valid grant basis is found. **Fail closed** means that if the security check encounters an error or lacks sufficient information to decide, the system **does not proceed with executing the protected action**.

| Scenario | Principle Applied | Safe Behavior |
| --- | --- | --- |
| User lacks the `document:export` permission | Deny by default | Reject due to missing grant |
| No rule applies to a new action | Deny by default | Do not automatically allow the new action |
| Policy file has invalid syntax and cannot be loaded | Fail closed | Do not grant permissions based on a broken policy |
| PIP fails to return `tenantId` or account status | Fail closed | Do not guess values to allow access |
| PDP times out or connection breaks | Fail closed | PEP does not execute the operation |
| `PERMIT` result returned, but a mandatory obligation cannot be fulfilled | Fail closed at PEP | Do not execute the action under that obligation |

The two principles complement each other. A system can be configured to default to `DENY` yet still be vulnerable if a `catch` branch turns a PDP error into `ALLOW`. Conversely, a proper timeout handling branch is insufficient if the system automatically grants every undeclared action during normal operation.

**Do not confuse deny with availability:** rejecting an operation when the policy fails may cause service disruption, but that is intentional behavior to protect data. Operations must restore the system, provide appropriate error responses, and monitor root causes; you cannot "quick-fix" the outage by allowing every request.

### 2.1. Authentication Remains a Separate Step

A user holding a valid login token does not automatically gain permission to read the requested record. Authentication verifies identity; authorization must evaluate **subject, action, resource, context, and policy**. If the policy cannot be evaluated, being authenticated does not create a fallback permission.

```text
Valid token?                 YES
Tenant-scoped permission?    UNDETERMINED (PIP failure)
Object-level permission?     UNDETERMINED
Authorization decision?      NO VALID PERMIT
Server-side action?          NOT EXECUTED
```

## 3. Distinguishing DENY, NOT_APPLICABLE, and INDETERMINATE

Some PDPs (Policy Decision Points) have a richer result model than `ALLOW`/`DENY`. For example, a common model in policy systems such as XACML defines the results `Permit`, `Deny`, `NotApplicable`, and `Indeterminate`.

| PDP Result | Meaning | PEP Action on Protected Resource |
| --- | --- | --- |
| **PERMIT** | An applicable policy exists and allow conditions are met | Proceed only if the result is trusted, still valid, and mandatory obligations are fulfilled |
| **DENY** | An applicable policy evaluated and decided to deny | Do not execute |
| **NOT_APPLICABLE** | No rule or policy applies | Do not auto-allow; typically deny under the enclosing policy |
| **INDETERMINATE** | Unable to determine a decision due to an error, missing data, or an indeterminate condition | Do not execute; handle as an evaluation error or deny appropriately |
| **No result** | Timeout, lost connection, or unresponsive PDP | Do not execute; may return a service error |

Not every engine defines these four values identically. However, **never equate `NOT_APPLICABLE`, `INDETERMINATE`, or a timeout with `PERMIT`**.

An explicit `DENY` further indicates that the policy was applied and concluded the subject lacked sufficient permission. `INDETERMINATE` indicates the system **is uncertain**. Distinguishing them in logs/metrics helps incident response: administrators need to know whether a user lacks permission or the PIP is down.

### 3.1. HTTP 401, 403, 404, or 503?

- `401 Unauthorized`: the request requires authentication but lacks valid authentication credentials (depending on the HTTP/API scheme).
- `403 Forbidden`: the subject is authenticated but not permitted by the authorization decision.
- `404 Not Found`: can be used when the resource is not found within the permitted scope, or intentionally to avoid disclosing the existence of a resource.
- `503 Service Unavailable`: appropriate when authorization evaluation is interrupted by a dependency failure, if the API chooses to report a temporary error.

Choosing the status code belongs to the API contract and does not alter the security decision. **Every response in these branches must halt before reading/returning confidential data or writing sensitive changes.** Avoid returning internal policy names, unverified claims, or information that could enable data enumeration to the client.

## 4. Where Do Errors Occur in the PEP–PDP–PAP–PIP Architecture?

| Component | Responsibility | Error Examples |
| --- | --- | --- |
| **PEP – Policy Enforcement Point** | Intercepts requests and enforces decisions | API forgets to call PDP, catches error and continues, skips obligation |
| **PDP – Policy Decision Point** | Evaluates policies and combines results | Engine crash, timeout, combining algorithm bug, invalid policy version |
| **PAP – Policy Administration Point** | Authors, validates, approves, and publishes policies | Publishes policy missing rules, malformed format, invalid signature/version |
| **PIP – Policy Information Point** | Supplies trusted attributes | Membership/ACL query fails, stale data, missing owner/tenant/MFA |

```mermaid
flowchart TD
    A[Client requests access] --> B[PEP at API/worker]
    B --> C[Authenticate and identify action]
    C --> D[PDP evaluates policy]
    P[PAP publishes validated policy] --> D
    I[PIP supplies trusted attributes] --> D
    D --> E{Valid PERMIT?}
    E -->|Yes| F{Mandatory obligations completed?}
    F -->|Yes| G[PEP executes within permitted scope]
    F -->|No| H[Do not execute]
    E -->|DENY / UNKNOWN / error / timeout| H
    H --> J[Audit event and monitor]
    G --> J
```

**The PDP only returns decisions; the PEP is responsible for enforcement.** A correct PDP cannot protect an endpoint if the handler bypasses it. Likewise, a sound PEP cannot safely allow access when the policy or critical attributes have not been verified.

### 4.1. Specific Error Classification

| Error Category | Example | Risk if Mishandled | Safe Handling |
| --- | --- | --- | --- |
| **Policy syntax/schema error** | Rule file missing the `effect` field | Engine skips deny rule and allows access | Validate before publishing; never evaluate a broken version |
| **Missing or unpublished policy** | New resource/action has no policy | Endpoint unintentionally becomes public | No valid permit → block |
| **Conflicting policies** | One rule allows, another denies | Arbitrarily picks allow rule across tenant boundaries | Define explicit combining algorithm and test |
| **PIP failure** | Unable to fetch `T1` membership | Uses role from client header or defaults to `viewer/admin` | Return error/`INDETERMINATE`, PEP blocks |
| **Invalid attribute data** | `resource.tenantId = null`, invalid MFA timestamp | Skips critical condition | Validate data, do not infer safe defaults |
| **PDP timeout** | Remote policy service does not respond | `catch { allow(); }` | Bounded timeout, block, report service error |
| **Stale policy cache** | Role revoked while permit cache is still live | Continues granting unauthorized access | Appropriate TTL/invalidation and freshness checks |
| **Obligation failure** | Export requires mandatory audit, but audit write fails | Export still runs without meeting prerequisites | Do not execute until obligations complete |
| **Partial rollout** | Service A uses new policy, service B uses old policy | Inconsistent permissions across APIs | Version pinning, consistent rollout, drift monitoring |

## 5. Example: Role or Tenant Check Errors Must Never Become Permissions

Suppose a multi-tenant system has a document read policy:

```text
ALLOW document:read WHEN
    subject.authenticated = true
    AND subject.active = true
    AND subject.membership(resource.tenantId).active = true
    AND subject.hasPermission(document:read, resource.tenantId)
    AND (
      resource.visibility = tenant
      OR resource.ownerId = subject.id
    )

OTHERWISE DENY
```

Permissions come from RBAC (`viewer`, `editor`); reading private documents is restricted by **object-level authorization**; `tenantId` prevents cross-tenant access. If the PIP fails to load membership or the database fails to return `resource.tenantId`, the PDP lacks sufficient information to prove the conditions above.

| Scenario | Appropriate Evaluation Result | Enforcement Decision |
| --- | --- | --- |
| An has role `viewer` in `T1`, document is shared internally in `T1` | `PERMIT` | May allow reading |
| An belongs to `T1`, requests to read Binh's private document | `DENY` | Do not return content |
| An belongs to `T1`, requests to read a document belonging to `T2` | `DENY` | Do not cross tenant boundary |
| PIP confirms An has **no** membership in `T2` | `DENY` | Do not return content |
| PIP **cannot determine** membership due to database error | `INDETERMINATE` | Do not return content; report technical incident |
| Policy `document:read` fails to load because file is corrupted | `INDETERMINATE`/policy error | Do not return content |
| Action `document:download-raw` is not yet defined | `NOT_APPLICABLE` or `DENY` | Do not auto-grant permission |

Distinguishing **"known not to have permission"** from **"unknown whether permission exists"** keeps auditing accurate, yet both states are **not PERMIT**.

### 5.1. Dangerous Code Snippets

```ts
// UNSAFE: defaults to allowing when the PDP errors.
let allowed = true;
try {
  allowed = await pdp.isAllowed(query);
} catch (error) {
  logger.warn(error);
}
if (allowed) await exportPrivateData();

// UNSAFE: treats missing information as having no constraint.
if (!resource.tenantId || subject.tenantId === resource.tenantId) {
  await updateDocument();
}
```

The first snippet keeps `allowed=true` when an error occurs. The second snippet skips the tenant boundary when the resource's `tenantId` is missing. Either case can turn an ordinary data bug into an authorization vulnerability.

## 6. TypeScript Example: PDP Represents Errors Explicitly, PEP Enforces Safely

In this example, the policy source, membership, and resource each have two states: **verified** or **retrieval error**. This lets the code distinguish `null` meaning "confirmed non-existent membership/resource" from **unable to retrieve data**. The `decide` function contains the evaluation logic; input data is assumed to have passed source and schema validation in its respective layer.

```ts
type Action = "document:read" | "document:update";
type Role = "viewer" | "editor";
type Effect = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type Loaded<T> =
  | { state: "ok"; value: T }
  | { state: "error"; code: "UNAVAILABLE" | "INVALID_DATA" };

type Subject = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
}>;

type Membership = Readonly<{
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  locked: boolean;
}>;

type Policy = Readonly<{
  version: string;
  roleActions: Readonly<Record<Role, readonly Action[]>>;
}>;

type Query = Readonly<{
  subject: Subject | null;
  action: Action;
  membership: Loaded<Membership | null>;
  resource: Loaded<Document | null>;
  policy: Loaded<Policy>;
}>;

type Decision = Readonly<{
  effect: Effect;
  reason: string;
  policyVersion: string | null;
}>;

function decide(query: Query): Decision {
  const result = (effect: Effect, reason: string, version: string | null): Decision =>
    ({ effect, reason, policyVersion: version });

  if (!query.subject?.authenticated || !query.subject.active) {
    return result("DENY", "UNAUTHENTICATED_OR_INACTIVE", null);
  }

  if (query.policy.state !== "ok") {
    return result("INDETERMINATE", "POLICY_LOAD_ERROR", null);
  }
  const policy = query.policy.value;
  if (!policy.version.trim() ||
      !Array.isArray(policy.roleActions.viewer) ||
      !Array.isArray(policy.roleActions.editor)) {
    return result("INDETERMINATE", "INVALID_POLICY", null);
  }

  // If the PIP fails to return data, never treat it as the user having no membership.
  if (query.membership.state !== "ok") {
    return result("INDETERMINATE", "MEMBERSHIP_LOOKUP_ERROR", policy.version);
  }
  if (query.resource.state !== "ok") {
    return result("INDETERMINATE", "RESOURCE_LOOKUP_ERROR", policy.version);
  }

  const member = query.membership.value;
  const doc = query.resource.value;
  if (!member || !member.active) return result("DENY", "NO_ACTIVE_MEMBERSHIP", policy.version);
  if (!doc) return result("DENY", "RESOURCE_NOT_FOUND", policy.version);
  if (member.userId !== query.subject.id || member.tenantId !== doc.tenantId) {
    return result("DENY", "TENANT_OR_SUBJECT_MISMATCH", policy.version);
  }

  // Actions not declared at runtime must be rejected.
  if (query.action !== "document:read" && query.action !== "document:update") {
    return result("NOT_APPLICABLE", "UNKNOWN_ACTION", policy.version);
  }

  const grantedActions = policy.roleActions[member.role];
  if (!grantedActions?.includes(query.action)) {
    return result("DENY", "ACTION_NOT_GRANTED", policy.version);
  }

  const readable = doc.visibility === "tenant" || doc.ownerId === query.subject.id;
  if (!readable) return result("DENY", "OBJECT_ACCESS_DENIED", policy.version);
  if (query.action === "document:read") return result("PERMIT", "READ_ALLOWED", policy.version);

  if (doc.ownerId !== query.subject.id) {
    return result("DENY", "NOT_OWNER", policy.version);
  }
  if (doc.locked) return result("DENY", "DOCUMENT_LOCKED", policy.version);
  return result("PERMIT", "UPDATE_ALLOWED", policy.version);
}
```

The key point is the three distinct data cases:

1. `membership: { state: "ok", value: null }`: PIP checked and **did not find** a membership → `DENY`.
2. `membership: { state: "error", code: "UNAVAILABLE" }`: PIP **could not verify** membership → `INDETERMINATE`.
3. `policy: { state: "error", code: "INVALID_DATA" }`: cannot trust the policy → `INDETERMINATE`.

**Production note:** checking `roleActions` and `version` above is illustrative only. The policy loader must verify the full schema/semantics, action names, roles, combining algorithm, source, and version/signature where applicable; you cannot consider a JSON object valid merely because it contains two arrays. Attributes `tenantId`, `ownerId`, `role`, and `active` must also be validated at the runtime boundary. `Query` and TypeScript types **do not by themselves prove** external data is trustworthy.

### 6.1. PEP: Only a Valid `PERMIT` Executes

The PEP does not just handle `DENY`; it must also reject timeouts, exceptions, unexpected results, and unfulfilled obligations. TypeScript pseudocode example:

```ts
async function enforceProtectedOperation(
  query: Query,
  execute: () => Promise<void>,
): Promise<{ status: number; executed: boolean }> {
  let decision: Decision;

  try {
    // The real PDP call layer must use a timeout and an authenticated channel.
    decision = await pdp.evaluate(query);
  } catch (error) {
    recordPdpFailure(error); // Do not log tokens or secrets.
    return { status: 503, executed: false };
  }

  if (!decision || decision.effect !== "PERMIT") {
    auditDeniedOrUnresolved(query, decision);
    return {
      status: decision?.effect === "DENY" ? 403 : 503,
      executed: false,
    };
  }

  // Additionally verify response schema, policy version/expiry, and obligations
  // in the real system before calling execute().
  if (!isTrustedCurrentPermit(decision)) {
    return { status: 503, executed: false };
  }

  await execute(); // Execute within the decided scope.
  return { status: 200, executed: true };
}
```

`pdp.evaluate`, `recordPdpFailure`, `auditDeniedOrUnresolved`, and `isTrustedCurrentPermit` are **illustrative interfaces** without standalone implementations here. In production, `isTrustedCurrentPermit` must verify decision validity per contract (trusted PDP source, valid version, still-valid supporting data, and mandatory obligations); it must never be a stub that always returns `true`. Obligations such as mandatory auditing before exporting data must be enforced and confirmed successful by the PEP; if they fail, the operation must be blocked.

### 6.2. Block Even When the Resource Changes After the Decision

Suppose the PEP passes a `document:update` check at time `t1`, but before writing data at `t2`, the document is locked or the user's permission is revoked. That is a **time-of-check to time-of-use (TOCTOU)** issue. For write operations, combine transactions, conditional updates, version checks, or appropriate re-verification at commit time. A prior `PERMIT` does not automatically guarantee the write remains valid.

If an endpoint creates a background job or export file, preserve the tenant, action, resource scope, and authorization expiration; the worker must enforce policy at execution time or rely on a well-designed, scoped authorization proof. Never pass an `isAllowed=true` boolean from an HTTP request into a queue and honor it indefinitely.

## 7. Recovering From Policy Errors Without Opening Access

Fail closed should be paired with operational practices to avoid prolonged outages. The following measures can be combined:

### 7.1. Validate Policies Before Publishing

The PAP should validate syntax, schema, role/action/resource references, combining algorithms, rule completeness, and mandatory test cases (including deny tests) **before publishing**. New policies must go through review and have an owner, version, history, and rollback capability.

**Never apply a policy that failed parsing** by skipping broken rules. If multiple services receive policies via a rollout process, ensure consistent distribution and detect any service running an outdated version.

### 7.2. Last-Known-Good Policy Only Under Explicit Conditions

When a new policy version is broken, keeping a **previously validated and published version** (*last-known-good*) may be considered to preserve service availability, but this is **not an unconditionally safe fallback**:

- The old version may still permit access that was recently revoked.
- A new policy may be an emergency patch blocking unauthorized access, so reverting to the old version reopens the vulnerability.
- The old version should only be used if **operational policy explicitly allows it**, expiration and revocation status are controlled, integrity/version are verified, and the risk is acceptable.

If you cannot prove the fallback version is permitted for use at the current time, **do not serve `PERMIT` from an old policy**. Incident monitoring, controlled rollback, or pausing sensitive operations are more appropriate choices.

### 7.3. Timeouts, Circuit Breakers, Retries, and Caching

- **Bounded timeouts:** prevent requests from hanging indefinitely; if the timeout expires without a permit, abort the protected operation.
- **Circuit breaker:** shed load from a failing PDP; an open circuit state must fail/block, never allow by default.
- **Controlled retries:** transient errors may be retried within bounds; if time or retry limits are exceeded, still block. Do not retry side-effecting write operations when it is unknown whether the previous attempt executed.
- **Decision caching:** if needed, cache keys must account for subject, action, resource, tenant, policy version, ACLs, and relevant context; TTL and invalidation must satisfy revocation requirements. Never use an expired `PERMIT` to "rescue" the system when the PDP fails.
- **Monitoring:** distinguish policy-driven `DENY` rates from `INDETERMINATE` and infrastructure errors; alert on spikes in policy error rates.

### 7.4. Preserving Explicitly Public Functionality

Some systems have public endpoints that do not require login. Public access must be **explicitly designed and declared** in the router/policy; a failure in private policies **must never turn** a protected endpoint into a public one. If health check routes are allowed to operate independently of the PDP, restrict them to non-sensitive operational information and separate them from privileged resources.

## 8. Auditing and Observing Policy Errors

To investigate incidents, log **what could not be evaluated** without exposing authentication secrets. Example internal audit/telemetry record:

```json
{
  "requestId": "req_7b9",
  "subjectId": "usr_an",
  "tenantId": "T1",
  "action": "document:read",
  "resourceId": "DOC-42",
  "decision": "INDETERMINATE",
  "reason": "MEMBERSHIP_LOOKUP_ERROR",
  "policyVersion": "documents-v6",
  "enforcement": "BLOCKED",
  "dependency": "membership-pip"
}
```

A solid record can include subject, action, resource, tenant, timestamp, policy version, evaluation result, enforcement outcome, reason code, and correlation ID. Do not log access tokens, cookies, secrets, document contents, or full sensitive attributes. Ensure appropriate read permissions and retention periods for logs.

Distinguish two metric classes: **policy denials** may reflect normal security enforcement; **evaluation errors** usually indicate reliability or configuration quality issues that need fixing. If all failures are logged generically as `403` without internal reason codes, operations teams will struggle to distinguish attacks from PDP/PIP outages.

## 9. Test Matrix for Deny on Policy Error

The test suite must prove that **no error branch falls through to ALLOW**. Combine unit tests for the evaluator with integration tests for the API/PEP, PDP, and real or fault-injected dependencies.

| Test Case | Condition | Expected Result |
| --- | --- | --- |
| Normal and authorized | Active user, right tenant, object permission, valid policy | `PERMIT`; PEP executes |
| Missing permission | `viewer` user requests `document:update` | `DENY`; no update |
| Not a tenant member | PIP confirms membership is `null` | `DENY`; no data returned |
| PIP unresponsive | Membership lookup times out | `INDETERMINATE`/error; PEP blocks |
| Missing resource attribute | Invalid `tenantId` or `ownerId` | No permit granted; data error reported |
| Policy syntax error | Parser cannot read policy | Broken policy not applied; PEP blocks |
| Policy missing action rule | `document:publish` not registered | `NOT_APPLICABLE`/`DENY`; PEP blocks |
| Conflicting combined policies | Role allow rule, different-tenant deny rule | Tenant boundary wins; no permit |
| PDP timeout | Remote PDP returns no response | PEP fails closed, does not execute |
| PDP returns unknown effect | Response `effect="UNKNOWN"` | Validation fails; PEP blocks |
| PDP returns `PERMIT` with wrong version | PEP requires updated policy | Rejects stale permit violating contract |
| Obligation failure | `PERMIT` requires mandatory audit, audit write fails | Operation is not executed |
| Cached revoked permit | Grant/ACL/tenant membership changed | Does not use stale cache violating policy |
| Wrong tenant | `T1` user requests `T2` document, even if role has `read` | `DENY`; `T2` content not disclosed |
| Document ID tampering | User changes ID to another person's private record | Does not bypass object-level authorization |
| Background job | Permission revoked before worker runs | Worker does not unconditionally reuse old permit |
| API route skips PDP | A route or file download endpoint does not call PEP | Integration test detects and blocks bypass path |
| Old version rollback | New policy revoked permission, old policy still allowed it | Does not fall back to old permit unless policy allows |

### 9.1. Fault Injection Testing and Invariant Verification

Beyond individual cases, you can test a simple invariant:

```text
Every request to a protected resource:
    If there is no valid PERMIT
    or mandatory obligations cannot be fulfilled
    => number of sensitive operations executed must equal 0.
```

When simulating timeouts, exceptions, `null` data, corrupted policies, or invalid decisions, directly assert that **no records were modified, no files were exported, and no private data was returned**. Asserting only HTTP `403`/`503` can miss a bug where the handler writes data **before** returning the error.

### Scenario Exercise

Lan is an `editor` in tenant `T1` and wants to update document `DOC-12`. Three requests occur:

1. The PDP returns `DENY` because `DOC-12` belongs to someone else.
2. The PDP does not respond due to a timeout; membership and owner have not been fully verified.
3. The PDP returns `PERMIT` from old policy version `v4`, whereas the current version `v5` revoked Lan's edit permission.

**Question:** What must the PEP do in each request? Should a cached permit be used during the PDP timeout to reduce disruption?

**Answer:** (1) Do not update because the PDP denied it. (2) Do not update because **there is no valid permit**; you may return a service error so the client can safely retry. (3) Do not accept the old `PERMIT` if the current contract requires `v5`; evaluate with the correct policy version. A cache may only be used when there is proof the decision remains valid under policy, never unconditionally to bypass outages or permission revocations.

## 10. Key Takeaways

- **Deny by default**: without a valid grant basis, deny access. **Fail closed**: if the policy, attributes, or PDP fails, do not proceed with the protected operation.
- **DENY** differs from **INDETERMINATE** and **NOT_APPLICABLE** in reason, yet all three are **not PERMIT**. The PEP executes only with a trusted permit and fulfilled mandatory obligations.
- Policy errors can originate from **PAP, PIP, PDP, caches, or PEP integration**. Never turn missing data, timeouts, stale versions, or `catch` blocks into `ALLOW`.
- **RBAC, ABAC, object-level, and tenant permissions** must all be evaluated against trusted server-side data; a valid login token does not replace an authorization decision.
- Timeouts, circuit breakers, monitoring, and controlled rollbacks help restore service, but **never default to allowing access** when the authorization system fails.
- Tests must prove **no sensitive reads or writes occur** across any failure branch, and audits must separate business denials from policy evaluation errors.
