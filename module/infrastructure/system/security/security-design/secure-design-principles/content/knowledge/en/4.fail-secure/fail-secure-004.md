# Handling Authorization Errors with Fail Secure

In a system with access control, **authorization** answers the question: *is the authenticated subject permitted to perform this action on this resource in the current context?* The harder question surfaces when the policy service fails to respond, role data is missing, the permission cache is stale, or the policy is undefined.

The **fail secure** principle requires the system **not to execute a protected operation without a valid allow decision**. This applies *secure defaults* (deny by default), *least privilege*, *defense in depth*, trust boundary definition, and protective error handling within the **Secure Design Principles** module, under the **Fail secure** chapter.

This lesson focuses on designing authorization behavior when failures occur, distinguishing result types, preventing privilege-bypass paths, safely maintaining availability, and proving the design through testing.

## 1. Distinguishing authentication, authorization, and authorization evaluation errors

- **Authentication:** proving who the caller is; for example, a valid session bound to account `u123`.
- **Authorization:** checking an authenticated identity's permission for a specific action and resource; for example, whether `u123` may approve expense report `e456`.
- **Authentication failure:** caller identity could not be verified.
- **Authorization denial:** permission check succeeded and concluded the caller is **not permitted**.
- **Authorization evaluation failure:** the system **cannot determine** whether the caller is permitted due to service errors, missing attributes, or policy errors.

Signing in successfully does not grant permission to read all documents, access all organizations, or perform admin actions. Conversely, inability to evaluate permissions **does not mean** permission is granted.

| Result | Meaning | Safe PEP behavior |
| --- | --- | --- |
| `Permit` | Policy returned a valid allow decision for subject, action, resource, and context | Proceed **strictly within** granted scope |
| `Deny` | Policy explicitly denies | Do not execute |
| `NotApplicable` | No granting rule applies | Do not execute by default |
| `Indeterminate` | Insufficient data or evaluation error; no reliable decision | Do not execute; record incident |
| Timeout, network failure, format error, or exception | No trustworthy result | Do not execute; handle as verification failure |

State names vary by system; some PDPs use more complex policy-combining algorithms. At the **policy enforcement point**, the invariant remains: **permit only upon a valid `Permit` decision in the right context**. Never treat `null`, `undefined`, unrecognized strings, or arbitrary objects as `Permit`.

## 2. Invariants to preserve across all failure paths

1. **No valid permit, no execution:** authorization failures must never become new privileges.
2. **No broad defaults:** missing `role`, `tenantId`, action scope, or resource attributes never mean "all roles / all organizations."
3. **Never trust the client:** fields like `isAdmin`, `permissions`, `approved=true`, or `X-Tenant-Id` sent by the caller are not proof of authorization.
4. **Policies bind to exact resources:** a `Permit` for invoice A and action `read` must never apply to invoice B or `delete`.
5. **Errors leak no data:** responses must not expose tokens, internal policy rules, resource contents, or stack traces.
6. **No control bypasses via side paths:** APIs, workers, queues, SDKs, and admin tools must enforce appropriate permission checks at execution time.
7. **Decision timing matters:** revoked permissions, policy changes, or resource state transitions can invalidate earlier decisions.

These invariants should be written as testable security requirements, for example: *"When the authorization service fails to return a valid decision, the payment approval API makes no state changes to the payment."*

## 3. Control placement and trust boundaries

An authorization architecture typically includes:

| Component | Role | Typical failure |
| --- | --- | --- |
| **PEP (Policy Enforcement Point)** | Intercepts requests and enforces decisions, usually at the API/service | Route forgets to check or treats errors as allowed |
| **PDP (Policy Decision Point)** | Evaluates rules and returns permission outcomes | Timeout, 5xx, wrong policy version |
| **PIP (Policy Information Point)** | Supplies role, tenant, group, and resource state attributes | Missing, stale, or inconsistent data |
| **Resource store** | Stores data / executes actions | Direct access path bypassing PEP |

```mermaid
flowchart TD
    C["Client (untrusted)"] --> G["API / PEP"]
    G --> I["Verify session and fetch trusted attributes"]
    I --> P["PDP: evaluate policy"]
    P -->|"Valid Permit"| A["Execute within scope"]
    P -->|"Deny / NotApplicable"| X["Reject"]
    P -->|"Indeterminate / error / timeout"| Y["Pause or reject, log event"]
    A --> DB[("Resource store")]
```

Backend enforcement is essential. Hiding a "Delete" or "Approve" button in the UI only improves UX; it never prevents users from calling the API directly. If a centralized PDP fails, **the PEP must still block the action**. A worker reading jobs from a queue also must not skip permission checks merely because the original request passed through the UI.

## 4. Identifying common failure modes

### 4.1. Infrastructure failures

PDP is unreachable, DNS fails, TLS verification fails, timeouts occur, service is overloaded, or request/response versions mismatch. For these errors, the PEP must reject or pause the operation and record the error category. **Bounded** retries may apply when appropriate, yet failed retries never turn into permission.

### 4.2. Missing or inconsistent attributes

User lacks a verified tenant, service fails to load roles, resource lacks security classification, or multiple sources conflict. Never auto-fill `admin`, `all`, or a privileged default group. For attributes critical to the decision, missing data must lead to failing eligibility to allow.

### 4.3. Stale caches and permission changes

Caches retain `Permit` after an admin revokes access; a resource moves to a higher sensitivity level; or policies change while the PEP still uses an old policy. Design cache lifetimes, context-bound keys, invalidation mechanisms, policy versioning, and behavior when permission freshness cannot be checked.

### 4.4. Implementation or configuration bugs

A common dangerous bug is `catch { return true; }` or checking a result object via `if (decision)` when `{ kind: "deny" }` is still truthy. New routes may lack middleware, or policies may fail to match action names, causing handlers to fall into broad fallbacks.

Solution: explicit result types, default-deny branches, forced-fault testing, and pre-release policy configuration validation.

## 5. Authorization error-handling workflow

1. **Authenticate identity.** Without a valid session, stop; never "guess" identity from request inputs.
2. **Bind context.** Determine subject, action, resource, tenant, and required attributes from verified sources.
3. **Evaluate policy.** Call the PDP with an explicit result contract and timeout; handle dependency errors separately.
4. **Accept only valid Permit.** On `Deny` and `NotApplicable`: reject. On `Indeterminate`, unknown values, and exceptions: do not execute, record the error.
5. **Execute within permitted scope.** Data-query layers still filter by tenant/resource; async tasks must preserve this scope.
6. **Log events and respond.** Messages help users act, while investigative details live in protected internal logs.

### TypeScript pseudocode: reading a document within a tenant

```ts
type AuthzDecision =
  | { kind: "permit"; policyVersion: string }
  | { kind: "deny"; reasonCode: string }
  | { kind: "not_applicable" }
  | { kind: "indeterminate"; errorCode: string };

// Pseudocode: helper functions must be implemented and tested separately.
async function readDocument(request: Request, documentId: string) {
  const principal = await requireVerifiedSession(request);
  if (!principal) {
    return response(401, { code: "AUTHENTICATION_REQUIRED" });
  }

  const metadata = await documents.findMetadataWithinTenant(
    documentId, principal.tenantId
  );
  if (!metadata) {
    return response(404, { code: "NOT_FOUND" });
  }

  let decision: AuthzDecision;
  try {
    decision = await policy.evaluateWithTimeout({
      subjectId: principal.id,
      tenantId: principal.tenantId,
      action: "document.read",
      resourceId: metadata.id,
      classification: metadata.classification
    });
  } catch (error) {
    await auditAuthzUnavailable(request.id, "document.read");
    return response(503, { code: "AUTHORIZATION_UNAVAILABLE" });
  }

  switch (decision?.kind) {
    case "permit":
      // Continue scoping data by tenant and resource.
      return response(200, await documents.readScoped(
        principal.tenantId, metadata.id
      ));
    case "deny":
    case "not_applicable":
      return response(404, { code: "NOT_FOUND" });
    case "indeterminate":
    default:
      await auditAuthzUnavailable(request.id, "document.read");
      return response(503, { code: "AUTHORIZATION_UNAVAILABLE" });
  }
}
```

In this example, `404` limits exposing the existence of unauthorized documents. Another application might use `403` depending on policy. The pseudocode illustrates **authorization decisions**, omitting full database error handling, logging, transactions, or caching; in production, those dependencies must be handled consistently without leaking data.

### Two anti-patterns to avoid

```ts
// WRONG: fails open when the policy service errors out.
async function canApprove(userId: string, expenseId: string) {
  try {
    return await policy.canApprove(userId, expenseId);
  } catch {
    return true;
  }
}
```

```ts
// WRONG: { kind: "deny" } is still a truthy object.
const decision = await policy.evaluate(context);
if (decision) {
  await approveExpense(expenseId);
}
```

The safe approach requires checking **specifically for the `Permit` type and its scope**. Never infer permission from "having a response" or "no exception thrown."

## 6. User-facing responses and HTTP status codes

Common baseline: **never execute an operation while permission is unverified**, yet phrasing should be differentiated to assist legitimate users and operations teams.

| Scenario | Common HTTP code | Response approach |
| --- | --- | --- |
| No valid authenticated identity | `401 Unauthorized` | Prompt sign-in/re-authentication; include challenge if protocol requires |
| Authenticated user lacks grant | `403 Forbidden` | Deny; guide on requesting access if appropriate |
| Need to hide resource existence | `404 Not Found` | Provide no sensitive information about the denied resource |
| Authorization verification service unavailable | `503 Service Unavailable` or appropriate server error | Do not execute; report transient error with safe retry path |
| Policy returns valid `Deny` | `403` or `404` per API contract | Distinguish from technical outages in logs and metrics |

Not every system uses HTTP. For gRPC, GraphQL, queues, or batch jobs, define equivalent error states without **altering authorization conditions**.

Example message to users when a dependency is unavailable:

> Unable to verify access permissions right now. Please try again later. If the error persists, contact support with your request ID.

Never return stack traces, internal PDP addresses, policy expressions, tokens, or others' authorization details. Likewise, do not collapse every policy failure into `403`: doing so prevents operators from spotting a broken PDP and misleads valid users into thinking their permissions were revoked. For data whose existence must stay hidden, design consistent error responses and paths to resist inference via status, timing, or response bodies.

## 7. Permission caching and fallback options

When the authorization service fails, using "the latest `Permit` decision" can improve availability, yet carries risks: permission just revoked, user changed groups, resource changed ownership, or a new policy took effect.

| Mechanism | Risk | Design conditions to examine |
| --- | --- | --- |
| Caching `Permit` decisions | Reusing wrong subject/action/tenant or post-revocation permissions | Full-context cache keys, bounded TTL, invalidation, policy versioning |
| Caching user roles/groups | Roles changed while attributes stayed stale | Trusted attribute source, refresh policy, acceptable staleness bound |
| Caching policy at PEP | Config has not received new policy | Signature/publisher checks where appropriate, versioning, lifetime limits |
| Caching `Deny` | Newly granted users stay blocked | Clear expiration and refresh mechanism to avoid prolonged disruption |

**There is no guarantee that a past `Permit` remains valid now.** Especially for admin rights, sensitive data, finance, deletions, or hard-to-reverse actions, never use expired or unvalidated decisions as an implicit fallback.

If the business requires operating while disconnected, design an **explicit offline policy** with bounded action scope, explicit time limits, decision source protection and verification, sync/revocation mechanisms, risk assessment, and acceptance criteria. That is an independent architectural decision, not `catch { return true; }`.

Ways to improve availability **without widening permissions** include: deploying redundant PDPs, distributing verified policies, optimizing dependency paths, explicit timeouts, circuit breakers, and alert-backed operations. A circuit breaker prevents cascading overload, yet **never grants permissions while open**.

### Distinguishing permission-checked actions from public data

A page holding truly public data under an approved policy can have a dedicated serving path requiring no per-user PDP check. By contrast, "view internal document" does not become public simply because the PDP failed. Designs must classify assets and trust boundaries **before** deciding operational behavior under lost dependencies.

## 8. TOCTOU and permissions in asynchronous work

**TOCTOU (time of check to time of use)** is the gap between checking permissions and actually using them. A decision valid at request start can become invalid if resource ownership changes, amounts change, or user permissions are revoked right before writing data.

Report export job example:

1. User holds permission to create an export job at time T1.
2. System enqueues the job; a worker will run later.
3. At T2, an administrator revokes permission or raises the report's sensitivity classification.
4. At T3, the worker picks up the job and uses a broad-privilege service account to read the report.

If the worker trusts only `jobId` and exports data, the queue becomes a **PEP bypass**.

Required design decisions:

- Bind the job to server-verified subject, action, tenant, resource, and scope; never take permissions from arbitrary client data.
- Specify whether permissions must be **re-checked at execution time** or locked as a bounded short-lived authorization; account for revocation scenarios.
- Restrict the worker service account via least privilege and protect data-store access paths.
- If conditions cannot be verified at the required check time, transition the job to an error/pending state; never generate or release sensitive data.
- Verify access permissions on the **output file**; permission to create a job does not grant perpetual access to a download URL.

For state-updating transactions, keep verification and write steps close together, apply corresponding query/transaction guards, and enforce resource version checks to avoid writing against changed permissions or data. Checking at request start **does not automatically** prove safety at commit time.

## 9. Logging, monitoring, and recovery

Fail secure can lock out valid users when the PDP breaks, so the system needs adequate telemetry to **detect incidents and recover without lowering security**.

| Observable data | Purpose | Notes |
| --- | --- | --- |
| Request ID, service, action, endpoint name | Correlate requests to incidents | Never log raw tokens or sensitive data |
| `Permit/Deny/Indeterminate` counts | Distinguish legitimate denials from decision failures | Do not expose internal policy rationale to callers |
| Internal error codes, timeouts, PDP/PIP latency | Detect dependency overload or unavailability | Standardize error codes, restrict log access |
| Policy version and update timestamp | Pinpoint bugs after a deployment | Avoid storing unnecessary policy secrets |
| Halted job counts, unexecuted actions | Confirm fail secure and measure impact | Check data state, not just HTTP status |

For instance, alert when `Indeterminate` or timeout rates spike, and check whether a new policy rolled out. A spike in `Deny` may signal anomalous access or a rule change; never loosen the policy under pressure to restore service.

Logging failures are no excuse to grant access. If business rules require audit evidence for every sensitive transaction, decide upfront whether to block the transaction when audit writes fail or use suitable durable logging. Never place `allow` logic inside an audit error handler.

## 10. Test suite for authorization error paths

Testing authorized and unauthorized users alone is insufficient. Use **fault injection** to intentionally break PDP/PIP or policy data, then inspect both responses and **side effects on data**.

| Scenario | Expected outcome | What to verify |
| --- | --- | --- |
| PDP returns scoped `Permit` | Granted operation executes | Correct data/resource/tenant |
| PDP returns `Deny` | Denied | No data changes or leaks |
| No applicable policy | Denied by default | No permissive fallback branch |
| PDP times out, disconnects, returns 5xx | Not executed; handleable error response | Data unchanged, incident recorded |
| PDP returns `null`, unknown status, or invalid JSON | Not executed | Safe default branch |
| Missing role, tenant, or classification | No broad default permission filled in | Test missing and conflicting fields |
| Permission revoked while cache holds old `Permit` | Complies with revocation/cache contract | Test invalidation, TTL, policy version |
| Client tampers with `role=admin` or `tenantId` | No privilege escalation | Request spoofing tests |
| API called via alternate route/SDK | Permission still enforced | No PEP bypass paths |
| Job executes after permission changed | Complies with execution-time policy | No unauthorized file released |
| Audit write fails | Behavior matches defined policy | No self-granted access, alerts emitted |

### Example test for operations with side effects

```ts
// Pseudocode test; actual APIs may return different codes per contract.
test("do not approve expense when PDP times out", async () => {
  policy.stubTimeout();
  const before = await repository.get(expenseId);

  const result = await api.approveExpense(manager, expenseId);

  expect(result.status).toBe(503);
  expect(await repository.get(expenseId)).toEqual(before);
  expect(audit.count("authz_unavailable")).toBeGreaterThan(0);
});

test("do not allow when policy returns unknown state", async () => {
  policy.stubRawDecision({ kind: "unexpected" });

  const result = await api.readDocument(user, documentId);

  expect(result.status).not.toBe(200);
  expect(result.body).not.toContain(sensitiveContent);
});
```

For payments, record deletions, or report exports, verify no **side effects** occur before returning the error: no funds transferred, no records deleted, no sensitive files exported, and no notifications carrying protected data sent. Checking HTTP status codes alone is not enough.

## 11. Pre-deployment architecture review checklist

1. At which **trusted enforcement point** is authorization verified? Are any routes, workers, or internal commands skipping it?
2. Is `Permit` bound properly to subject, action, resource, tenant, timestamp, and authentication strength?
3. What branch handles missing policies/attributes, an unavailable PDP, or unexpected states?
4. Do permission caches have lifetimes and revocation handling proportional to risk?
5. What happens when permissions change between check and commit, or when a job executes minutes later?
6. Which errors return `401/403/404/503` or equivalents? Could any inadvertently reveal resource existence?
7. Do logs, metrics, and alerts distinguish legitimate denials from infrastructure errors? Could they accidentally log tokens or sensitive info?
8. Have timeouts, missing data, unknown outcomes, stale caches, forged requests, and side effects been tested?

If any question cannot be answered, the design must be updated with explicit decisions before considering the feature compliant with fail secure.

## 12. Practice exercise: expense report approval

**Context:** An expense app exposes `POST /expenses/{id}/approve`. The permission service validates role, department, and approval limits. While the PDP is broken, an engineer proposes `catch { return { kind: "permit" }; }` to keep users uninterrupted.

**Tasks:**

1. Explain why that fallback branch is dangerous and give at least two privilege-escalation scenarios that could happen.
2. Write three **testable security requirements**, covering approval conditions, denial conditions, and unverifiable permission cases.
3. Propose a `Permit/Deny/Indeterminate` model with API behavior for each outcome.
4. Identify two trust boundaries and data that must come from verified sources; distinguish them from client-supplied values.
5. Specify tests for timeouts, missing policies, stale permission caches, duplicate approvals, and queued approvals.
6. Propose a measure to raise PDP availability while preserving the invariant against self-granting access on failure.

**Evaluation hints:** Approve only upon a valid decision for the **exact user, expense, department, limit, and current state**. `Deny` must be rejected; `Indeterminate` leaves the report unchanged and is logged as an incident. Privileges must never be inferred from a client-asserted `role` field. Prevent duplicate approvals, re-evaluate permissions at commit time, and prove the report remains in its initial state whenever the PDP cannot return a permit.

## Remember

**Fail secure in authorization error handling** means **without a valid allow decision, the protected operation does not run**. Denials due to missing permissions and errors preventing verification must be distinguished operationally, yet **neither grants additional access**. Good design places enforcement at trust boundaries, bounds scope, handles caching and async work properly, supplies appropriate responses, and tests failure paths where dependencies break.
