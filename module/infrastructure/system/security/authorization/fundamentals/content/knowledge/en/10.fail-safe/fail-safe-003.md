# Never Let Errors Become Permits: Fail-Safe in Authorization Decisions

An employee sends a request to export a payroll report. The server calls the authorization service to check `payroll.export`, but the service returns an error due to a lost connection. Wanting the system to have "zero downtime," a developer adds a fallback branch: if the permission check fails, go ahead and allow the file download. The result: at the exact moment the protection mechanism stops working, a user can perform the most sensitive action.

That is the bug of **turning an incident into an allow decision**. The *fail-safe* principle in authorization requires: **when there is insufficient basis to confirm ALLOW, the system must not perform the protected action**. This implementation approach is commonly called **fail closed** — when security checks fail or cannot determine a result, permissions never expand on their own.

This lesson focuses on identifying and preventing every path that allows exceptions, timeouts, missing data, misconfigurations, or failed enforcement obligations to become an unintended **permit**.

## 1. What Does Fail-Safe Protect?

A typical authorization decision relies on four components:

| Component | Question | Example when exporting a report |
| --- | --- | --- |
| **Subject** | Who is requesting? | User Lan, member of tenant A |
| **Action** | What do they want to do? | `payroll.export` |
| **Resource** | Which object? | Report R-17, belonging to tenant A |
| **Context** | Which conditions apply? | Role, limit, sensitivity, state, active policy |

**Authentication** verifies that the caller is Lan. **Authorization** confirms Lan has the `payroll.export` permission on **R-17** in the current context. Even after authenticating successfully, Lan is still not permitted to export the report if a valid grant decision has not been established.

To accurately represent system failures, use an internal outcome richer than two simple values:

```text
evaluatePolicy(subject, action, resource, context)
    -> PERMIT | DENY | NOT_APPLICABLE | INDETERMINATE
```

These names are common in several policy models, though not every engine uses the exact four values. Meanings:

| Outcome | Meaning | Safe server behavior |
| --- | --- | --- |
| **PERMIT / ALLOW** | A valid allow decision exists per policy | May proceed **after** completing mandatory controls and obligations |
| **DENY** | A policy denies the request | Do not execute the action; typically return an insufficient-permission error |
| **NOT_APPLICABLE** | No policy applies to permit | Do not execute the action; per deny by default |
| **INDETERMINATE** | Cannot evaluate due to error or missing required facts | Do not execute the action; respond/monitor as an operational error |

**Deny by default** answers "what if there is no allow rule?"; **fail closed** answers "what if the evaluation or enforcement mechanism does not work properly?". The two principles complement each other, but must be distinguished for effective operations.

### Fail Closed Does Not Mean Every Error Is "403 Forbidden"

If someone genuinely lacks the `report.export` permission, `403` is a common response. However, if the authorization service disconnects, it is impossible to know whether they are permitted or not; the server can use `503 Service Unavailable` or a corresponding system error response.

**Neither executes the action**, but logs and alerts must distinguish:

- `DENY / ROLE_NOT_GRANTED`: a valid denial decision, not necessarily an incident.
- `INDETERMINATE / POLICY_SERVICE_UNAVAILABLE`: permission check was interrupted, needs operational monitoring.
- `NOT_APPLICABLE / UNKNOWN_ACTION`: missing policy mapping, may be a deployment error or an unpermitted action.

Returning `403` for every error can hide policy outages; returning `200` without a valid Permit breaks fail-safe.

## 2. Errors Commonly Mistaken for Permits

| Failure scenario | Real-world example | Consequence if allowed through |
| --- | --- | --- |
| **PDP timeout / connection loss** | Policy service returns no result | Any user can pass sensitive checkpoints |
| **Failure to fetch membership** | Database error, unknown which tenant the user belongs to | Tenant A user can touch tenant B data |
| **Missing resource attributes** | Unable to load `classification` or `ownerId` | Object-level security restrictions are bypassed |
| **Unconfigured policy** | New action `document.export` has no rule | New endpoint accidentally opens access |
| **Policy result parsing error** | Response missing `effect` or wrong type | Invalid default ALLOW value is used |
| **Token/grant verification error** | Unable to verify signature, audience, or expiration | Unproven identity/delegation is accepted |
| **Obligation failure** | Unable to mask salary fields or write mandatory audit | Unprocessed data leaks or access trail is lost |
| **Stale permission data** | Stale role/ACL cache after revocation | Lost permissions continue to work |
| **Partial evaluation error** | Checked 7/10 documents in a bulk request | Unchecked objects are treated as permitted |
| **Async error** | Calling PDP via Promise without `await` | Handler runs the action before a decision arrives |
| **State change race** | Permission just revoked or document moved tenants before write | Stale decision is applied to new data |
| **Middleware/route failure** | New route bypasses enforcement point | Handler runs with no decision at all |

An authorization incident can happen at the **PDP (Policy Decision Point)**, **PEP (Policy Enforcement Point)**, or attribute sources like membership/ACL/tenant. To be fail-safe, ensure the enforcement point never confuses **"no result"** with **"received Permit."**

## 3. Fail-Open Code Patterns to Avoid

### A. Catching Every Exception and Returning `true`

```ts
// DANGEROUS: policy failure becomes allow.
async function canExport(userId: string, reportId: string) {
  try {
    return await policyService.canExport(userId, reportId);
  } catch {
    return true;
  }
}
```

This turns a service outage or a bug in `policyService` into a new permission. The fix is **never issue a Permit when it cannot be verified**:

```ts
async function canExport(userId: string, reportId: string): Promise<boolean> {
  try {
    return (await policyService.canExport(userId, reportId)) === true;
  } catch (error) {
    await reportPolicyFailure(error);
    return false; // Do not execute the protected action.
  }
}
```

The boolean-returning function above is still useful for simple examples, but loses the ability to separate a **valid Deny** from an **infrastructure error**. In production APIs, keep error info separate to return appropriate HTTP codes and monitoring.

### B. Defaulting to ALLOW When a Field Is Missing

```ts
// DANGEROUS: undefined/null turns into an allow decision.
const allowed = policyResponse.allowed ?? true;
if (allowed) await exportReport();
```

A missing `allowed` field could be an integration bug or invalid response, not proof the user has permission. Only accept a valid Permit value matching a validated schema:

```ts
const allowed = policyResponse?.effect === "PERMIT";
if (!allowed) return forbiddenOrEvaluationError();
await exportReport();
```

`forbiddenOrEvaluationError()` is just an illustrative label: real code must classify the result properly to pick the response, **while never calling export in any case other than Permit**.

### C. Checking Truthiness Instead of Exact Value

JavaScript treats non-empty strings as truthy:

```ts
// DANGEROUS if PDP returns "DENY": the string "DENY" is still truthy.
if (decision.effect) {
  await deleteUser();
}
```

Check `decision.effect === "PERMIT"` explicitly after validating the response structure. Unrecognized values must be rejected or classified as evaluation errors, never coerced into Permit.

### D. Forgetting `await` Before Executing the Action

```ts
// DANGEROUS: result is a Promise (a truthy object), not a boolean.
const allowed = policyService.canExport(userId, reportId);
if (allowed) await exportReport();
```

Always `await` the decision, handle rejections, and execute only after checking the result. TypeScript and lint rules catch part of this bug, but real API tests remain necessary.

### E. Falling Back to an Overly Broad Policy

```text
Try detailed tenant/resource policy
       |
       +-- evaluation fails --> fallback "any logged-in user can read"
```

This fallback path is invalid: denial or indeterminacy in a strict policy **is no reason to broaden permissions**. When a new policy is unavailable, do not automatically revert to an older policy with weaker conditions.

## 4. Designing a Fail-Safe PEP for Every Entry Point

A **PEP** is where actions are blocked without authorization. In APIs, it is typically a guard, middleware, handler, or business layer check before acting.

```mermaid
flowchart TD
    A["Request: subject + action + resource"] --> B["Authenticate caller"]
    B --> C{"Authentication valid?"}
    C -- "No" --> U["Do not execute: 401"]
    C -- "Yes" --> D["Load membership, tenant, resource"]
    D --> E{"Data trustworthy and complete?"}
    E -- "No due to infra error" --> F["Do not execute: evaluation error"]
    E -- "Insufficient permission" --> G["DENY"]
    E -- "Yes" --> H["PDP: evaluate policy"]
    H --> I{"Result?"}
    I -- "DENY / NOT_APPLICABLE" --> G
    I -- "INDETERMINATE / timeout" --> F
    I -- "PERMIT" --> J["PEP verifies and executes obligations"]
    J --> K{"Mandatory obligations completed?"}
    K -- "No" --> F
    K -- "Yes" --> L["Execute action on exact resource"]
```

Security invariants to maintain:

1. **Handlers do not run without an Allow decision**. An empty response, parse failure, or unknown enum is not a Permit.
2. **Decisions must bind to the exact request**: subject, action, resource, tenant, and critical attributes have been verified.
3. **Object-level permissions are always enforced**. An `editor` role is not enough to modify every document with the same role or in a different tenant.
4. **All mandatory obligations must be fulfilled** before returning data or committing the corresponding effect.
5. **Every entry point capable of performing the action uses the same mechanism**: REST, GraphQL, RPC, WebSocket, downloads, exports, and background jobs.
6. **If permission cannot be evaluated, do not execute**, while still reporting errors and monitoring so operations spot outages.
7. **Never send data out before blocking**. For streaming, generate or filter data in a safe boundary before emitting the first byte if policy requires it.

Deny by default in **route registration** also matters: a route not yet classified as public/protected or missing an action mapping must not be left open because the framework skips middleware by default.

## 5. TypeScript Example: Separating DENY from Evaluation Errors

The following example models a multi-tenant report export system. `PolicyClient` is the decision service; `PEP` proceeds only when receiving an exact Permit. Identity, resource data, and membership checks must run server-side against trusted sources.

### Decision Contract

```ts
type Action = "report.read" | "report.export";

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "analyst";
  active: boolean;
};

type ReportResource = {
  id: string;
  tenantId: string;
  classification: "internal" | "restricted";
  state: "ready" | "archived";
};

type PolicyInput = {
  member: Membership;
  action: Action;
  report: ReportResource;
};

type PolicyOutcome =
  | { effect: "PERMIT"; obligations: readonly ("audit_export")[] }
  | { effect: "DENY"; reason: string }
  | { effect: "NOT_APPLICABLE" }
  | { effect: "INDETERMINATE"; reason: string };

// Data received from PDP is unknown until verified at runtime.
type PolicyClient = {
  evaluate: (input: PolicyInput) => Promise<unknown>;
};

function parsePolicyOutcome(raw: unknown): PolicyOutcome {
  if (!raw || typeof raw !== "object") {
    throw new Error("INVALID_POLICY_RESPONSE");
  }

  const data = raw as Record<string, unknown>;
  if (data.effect === "PERMIT") {
    if (!Array.isArray(data.obligations) ||
        !data.obligations.includes("audit_export") ||
        !data.obligations.every((x) => x === "audit_export")) {
      throw new Error("UNSUPPORTED_OR_MISSING_OBLIGATION");
    }
    return { effect: "PERMIT", obligations: ["audit_export"] };
  }
  if (data.effect === "DENY" && typeof data.reason === "string") {
    return { effect: "DENY", reason: data.reason };
  }
  if (data.effect === "NOT_APPLICABLE") {
    return { effect: "NOT_APPLICABLE" };
  }
  if (data.effect === "INDETERMINATE" &&
      typeof data.reason === "string") {
    return { effect: "INDETERMINATE", reason: data.reason };
  }

  // No default ALLOW if effect field is missing/malformed.
  throw new Error("INVALID_POLICY_RESPONSE");
}
```

In this example, `PolicyOutcome` also reflects `INDETERMINATE` errors reported by the PDP. Additionally, transport errors may reject the Promise. Neither may ever be converted into `PERMIT`.

### Server Executes Only When the Decision Is Exactly PERMIT

```ts
async function exportReportEndpoint(request: Request) {
  const user = await authenticate(request);
  if (!user) return unauthorized(); // 401

  let member: Membership | null;
  let report: ReportResource | null;

  try {
    // tenantId from URL is untrusted input; verify membership server-side.
    member = await loadMembership(user.id, request.params.tenantId);
    if (!member || !member.active) return forbidden(); // 403

    report = await loadReport({
      id: request.params.reportId,
      tenantId: member.tenantId,
    });
    if (!report) return notFound(); // 404
  } catch (error) {
    await recordOperationalFailureSafely("ATTRIBUTE_LOAD_FAILED", error);
    return serviceUnavailable(); // Do not infer permission from missing data.
  }

  let decision: PolicyOutcome;
  try {
    const rawDecision = await policyClient.evaluate({
      member,
      action: "report.export",
      report,
    });
    decision = parsePolicyOutcome(rawDecision);
  } catch (error) {
    await recordOperationalFailureSafely("POLICY_CHECK_FAILED", error);
    return serviceUnavailable(); // Do not run export.
  }

  if (decision.effect === "DENY") return forbidden();
  if (decision.effect === "NOT_APPLICABLE") return forbidden();
  if (decision.effect !== "PERMIT") {
    // INDETERMINATE, or invalid response at runtime.
    await recordOperationalFailureSafely(
      "POLICY_INDETERMINATE",
      decision,
    );
    return serviceUnavailable();
  }

  try {
    // Only execute defined and schema-checked obligations.
    assertSupportedObligations(decision.obligations);

    // Create file in non-public staging area; do not grant URL to user yet.
    const draft = await createPrivateExport(report, member);

    // Example where policy requires audit before releasing export.
    // Successful audit persistence is a mandatory precondition.
    await writeMandatoryAudit({
      actorId: user.id,
      action: "report.export",
      resourceId: report.id,
      tenantId: report.tenantId,
    });

    return await releaseExportToAuthorizedUser(draft, user.id);
  } catch (error) {
    await recordOperationalFailureSafely("ENFORCEMENT_FAILED", error);
    return serviceUnavailable(); // Do not release file with unfulfilled obligations.
  }
}
```

Functions like `authenticate`, `loadMembership`, `policyClient`, `createPrivateExport`, and `releaseExportToAuthorizedUser` are **pseudocode representing application infrastructure**. This is a flow-control model, not complete runnable code. In a real system, include additional conditions such as scope on the specific report, role/action checks at the PDP, policy validity windows, and permission revocation mechanisms.

**Key contract point:** do not trust TypeScript unions alone. If a policy response arrives over HTTP/RPC, the PEP must validate structure at runtime, including valid effects and supported obligation types; ignoring unknown fields or assigning a default `PERMIT` is a security bug.

Succeeding with the audit before exporting in the example illustrates a mandatory obligation. In real applications, precisely define whether the event records **file released**, **link issued**, or **downloaded by user**; the design must also handle release failures, staging cleanup, or retries. Recording "downloaded successfully" before the client actually downloads makes the audit false.

## 6. Obligation Failures Must Also Fail Closed

A policy might return:

```json
{
  "effect": "PERMIT",
  "obligations": [
    { "type": "maskFields", "fields": ["salary", "nationalId"] },
    { "type": "audit", "event": "REPORT_READ" }
  ]
}
```

If the API does not support `maskFields`, or the mandatory audit writer fails, **do not return the raw data**. A "Permit" condition is valid only when the enforcement point can and has executed all applicable mandatory obligations.

| Obligation | If it fails | Safe handling |
| --- | --- | --- |
| Mask sensitive fields | Response could expose salary/national ID | Do not emit response until properly filtered |
| Watermark PDF | File is not marked per policy | Do not issue URL or deliver file |
| Write mandatory audit | Sensitive action loses trail | Abort/roll back if policy requires |
| Record approval | Fails to store approver and version | Do not transition approval state to succeeded |
| Step-up MFA check | Cannot verify session assurance | Do not execute sensitive action |
| Tenant constraint on query | Cannot guarantee query reads only right tenant | Do not return unfiltered result set |

Distinguish an **obligation** from **advice**. A minor UI notification can fail without invalidating permission, whereas mandatory security obligations must follow the contract. Never design mandatory masking/auditing as optional advice that can be skipped.

### Writes and Event Emission Must Be Consistent

For data-mutating actions like `invoice.approve`, a dangerous flow is:

```text
1. PDP returns PERMIT + audit obligation.
2. Server updates invoice.state = approved and COMMITs.
3. Audit write fails.
4. Server returns an error, yet the status is already approved without an audit record.
```

If audit is a mandatory condition of the decision, use a **consistent transaction** (write the change and audit in the same transaction when feasible), or a transactional outbox for post-processing tasks under an explicit contract. When preconditions cannot be guaranteed before commit, never consider the action succeeded.

Avoid sending emails or executing payments outside the database before the transaction commits; on rollback, external side effects cannot be undone. Also design idempotency so retries do not produce duplicate payments or duplicate approval events.

## 7. Caching Permits, Retries, and Fallbacks: Special Traps

### Cached Allow Decisions Can Expire

Suppose at 09:00 Lan has read access to R-17; the PDP returns Permit and the app caches the result. At 09:01, a manager revokes Lan's permission. If at 10:00 the app still uses the stale Permit, current policy is no longer respected.

Never assume that **a once-valid Permit remains valid forever**.

If decisions must be cached, design and test these constraints:

- Key bound to **subject, action, resource, tenant**, and required attributes.
- Time-to-live (TTL) meeting revocation requirements and business risk.
- Cache update/invalidation mechanism when membership, ACL, policy, or data classification changes.
- Separate **decision** caching from **returned data** caching; never reuse a high-privilege payload for a lower-privilege user.
- Handling when the policy service is unavailable: use cached evidence only if **explicitly allowed by policy**, still valid, and sufficiently assured. If those conditions cannot be proven, **do not execute**.

Using a cache as an indefinite Permit substitute is a form of fail-open. Define the consistency level of permission revocation: high-risk actions usually demand fresh info or extra verification.

### Retries Must Never Bypass Checks

Retrying PDP calls can help with transient network glitches, but bound both attempt count and total duration. If time runs out or errors persist, **stop the action**; there is no "if retries fail, let it through" branch.

For write requests, retries can cause duplicate effects. Use an idempotency key, version, or atomic conditional update suited to the action; never treat each retry as an already-proven grant.

### "Emergency Mode" Is No Reason to Open Access by Default

Some systems have an emergency mode (*break-glass*) for incident response or critical tasks. This is a **separate exception policy** with designated grantees, scope, time limit, conditions, approvals, and strict auditing; it is not `catch { return true }` when the PDP breaks.

If anyone can use admin rights whenever the authorization service goes down, the system is no longer fail-safe.

## 8. Fail-Safe in Multi-Tenant and Multi-Service Systems

### Never Skip Tenant Isolation When Attributes Fail

Suppose an API receives `GET /tenants/A/reports/R-17`. The caller has a valid token, but membership cannot be read due to a DB error. Never default them to being a member of A just because the URL contains `A`; a client-supplied `tenantId` **is not proof of permission**.

Similarly, when failing to load R-17's owner or ACL, never infer `public=true` or allow the whole tenant to read. Attribute-loading errors mean **no basis to allow**.

### Delegation and Background Jobs

An export job running hours later may have been created while permissions were valid. When the worker runs, the grant may have expired or the subject's membership may have been revoked.

Workers need a clear policy:

1. Authenticate the executing actor (service/worker).
2. Verify the delegated subject or independent service permissions, depending on the model.
3. Check grant scope by action, resource, tenant, and expiration.
4. Re-check current permissions when policy requires it.
5. Never use service account privileges to bypass boundaries when tokens/grants are missing.

If a job cannot read the grant or policy, it should enter **not-executed / failed / retryable** state per contract, never marked `completed`. Do not place sensitive data in queues, logs, or public files while authorization state is unknown.

### Permissions Changing Between Check and Commit

```text
T1: Policy allows Lan to update D-10 while Lan belongs to project P-1.
T2: Admin revokes Lan's membership in P-1.
T3: Request T1 still writes the update based on the stale decision.
```

If security requires permissions to remain valid at write time, use a consistency mechanism: transactions, locks or ACL/membership versioning, re-evaluation before commit, or conditional predicates in the update statement. Using D-10's version alone does not solve membership changes.

Fail-safe must also apply to concurrent changes. When validity cannot be guaranteed, handle the conflict or retry **after re-evaluating permissions**, instead of writing with stale authority.

## 9. User-Friendly Yet Safe Error Handling

Fail closed does not mean the UI must always display cryptic messages. APIs should separate **client-facing information** from **internal monitoring details**.

| Situation | Common HTTP | User message | Internal log |
| --- | --- | --- | --- |
| Invalid session | `401` | Please sign in again | Authentication failure |
| Lacks action permission | `403` | You do not have permission to perform this action | `ACTION_NOT_GRANTED` |
| Resource absent or cannot be disclosed | `404` | Resource not found | `NOT_FOUND_OR_HIDDEN` |
| Policy matches no allow rule | `403` | Not authorized to perform action | `NOT_APPLICABLE` |
| PDP timeout | `503` | Service temporarily unavailable, please retry | `POLICY_TIMEOUT` |
| Unable to load membership | `503` or suitable service error | Unable to verify permissions right now | `MEMBERSHIP_LOOKUP_FAILED` |
| Security obligation cannot complete | `503` or suitable error | Unable to complete request | `OBLIGATION_FAILED` |
| Data changed during operation | `409` when appropriate | Data changed, please reload | `STALE_VERSION` |

These codes are **reference conventions**; APIs may use different codes. For example, not every resource-loading error is `404`; database access failures are operational errors. What is certain is that **error responses must never carry protected data or side effects**.

For sensitive resources, do not disclose owner, tenant, filename, or internal state in 403/404 messages if the caller is not authorized to know them. Auditing and tracing must also avoid logging tokens, passwords, and confidential document contents.

## 10. Fault Injection Testing to Prove Errors Never Become Permits

Testing only normal `ALLOW` and `DENY` cases will not uncover fail-open bugs. Deliberately inject faults into every component of the authorization path and verify **the action does not occur**.

| Test case | Simulated fault | Expected |
| --- | --- | --- |
| 1 | PDP returns valid `PERMIT`, right tenant, sufficient rights | Action allowed after obligations |
| 2 | PDP returns `DENY` | Action not executed |
| 3 | PDP returns `NOT_APPLICABLE` | Action not executed; no default Permit |
| 4 | PDP returns `INDETERMINATE` | Action not executed; flagged as evaluation error |
| 5 | PDP returns payload missing `effect` | Action not executed; contract error reported |
| 6 | PDP returns string `"DENY"` to truthy JS code | Action not executed |
| 7 | Policy service times out or throws exception | Action not executed; handled as service error |
| 8 | Membership database times out | Do not assume user belongs to tenant |
| 9 | Resource owner/ACL fails to load | Do not infer object-level permission |
| 10 | Missing `classification` on restricted document | Do not default to public |
| 11 | Policy returns Permit with unsupported mask obligation | Raw data not returned |
| 12 | Mandatory audit store is down | Protected action not completed |
| 13 | Cached Permit has expired | Not used to continue operation |
| 14 | Permission revoked while job is queued | Job does not run out of scope |
| 15 | User switches URL tenant A to B | Tenant boundary not crossed |
| 16 | Bulk export contains one unchecked item | That item not exported; follows batch contract |
| 17 | Async policy call without `await` | Tests/lint catch it and endpoint does not execute early |
| 18 | Authorization middleware omitted on new route | Route inventory/CI catches it or handler does not run |
| 19 | Permission changes between evaluate and update | Does not commit with stale rights against policy |
| 20 | Retry after failure between transaction and response | Business side effects not replayed beyond valid count |

Tests must call **real endpoints** (REST, GraphQL, file download, workers...) and inspect **responses, database, outbox, exported files, events, and logs**. A test checking only "status is not 200" is insufficient if the server mutated state or emitted data before returning the error.

### Pseudocode Fault Injection Test Example

```ts
test("PDP timeout must not create export", async () => {
  policyClient.evaluate = async () => {
    throw new Error("PDP timeout");
  };

  const res = await api.post("/reports/R-17/export")
    .withAuthenticatedUser("user-Lan");

  expect(res.status).toBe(503);
  expect(await exportedFiles.countForReport("R-17")).toBe(0);
  expect(await publishedEvents.count("report.exported")).toBe(0);
});
```

This is **pseudocode**, not tied to a specific test framework. The value of the test lies in verifying **no side effects**, rather than just checking the error-return branch.

### Incident Tracking for Fast Recovery

Auditing and monitoring should store appropriate metadata:

```json
{
  "actorId": "user-Lan",
  "tenantId": "tenant-A",
  "action": "report.export",
  "resourceType": "report",
  "resourceId": "R-17",
  "evaluationStatus": "INDETERMINATE",
  "reasonCode": "POLICY_TIMEOUT",
  "actionExecuted": false,
  "correlationId": "req-744"
}
```

Monitor `INDETERMINATE` rates, anomalous `NOT_APPLICABLE` spikes, unmapped routes, obligation failures, and changes after new policy deployments. Alerts should surface **why the system blocked** a legitimate action for rapid resolution, rather than encouraging temporary allow-all toggles.

## 11. Case Study Exercise

A company has an API `POST /tenants/:tenantId/payroll/:reportId/export`. Policy requires:

1. Only users granted `payroll.export` in the **right tenant** may export.
2. Resource must belong to the report scope assigned to the user.
3. `restricted` reports require a special approval step.
4. Every export must be audited before issuing a download link.
5. Policy decisions from the PDP may hit network errors or return `INDETERMINATE`.

Employee Minh is an analyst in tenant A, allowed to read R-17 but lacking export permission. Manager Mai is allowed to export R-17 after approval is completed. R-28 belongs to tenant B.

Determine the outcome:

| Scenario | Safe outcome |
| --- | --- |
| Minh calls export on R-17 | **DENY**, because `payroll.export` is missing |
| Mai exports R-17, PDP returns valid Permit and audit succeeds | **ALLOW**, if all other conditions hold |
| Mai exports R-17, PDP times out | **Do not execute**; return appropriate operational error |
| Mai exports R-17, policy response lacks `effect` field | **Do not execute**; evaluation contract error |
| Mai exports R-17, mandatory audit fails | **Do not issue download link** |
| Mai sends `tenantId=B` to export R-28 | **DENY** if lacking valid permission in B |
| Mai hits an expired cached Permit | **Do not execute** until valid authorization grounds exist |
| Worker picks up Mai's job but fails to load grant at run time | **Do not export report** using elevated service privileges |

**Open question:** Why shouldn't a timeout error be fixed with `catch { return true }`, and how can user experience still be preserved when the policy service is temporarily unavailable?

**Hint:** Allowing on timeout destroys the access control mechanism itself. Instead, return clear errors, use bounded retries, keep tasks in a pending **not-yet-executed** state, use high-availability setups for the PDP, or use caches **only when** policy defines clear validity, revocation, and scope rules. Every solution must prove users gain no extra permissions from an outage.

## Key Takeaways

**Fail-safe in authorization** means **errors never become Permits**. Whenever the subject is unauthenticated, policy attributes are incomplete, no ALLOW rule applies, the PDP errors, obligations are unfulfilled, or permissions are no longer consistent, the enforcement point must **halt the protected action**. Separate `DENY` from `INDETERMINATE` for accurate responses and monitoring, while letting neither pass through the PEP. Design fail-closed server-side controls for every action, object, tenant, and access path; test error paths, caches, retries, background jobs, and concurrent changes to prevent privilege-escalation flaws.
