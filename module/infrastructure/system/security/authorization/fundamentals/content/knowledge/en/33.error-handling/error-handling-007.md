# Never Retry into a Permit — Retries Must Never Turn Authorization Errors into Access Grants

> **Chapter:** Error handling  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** Handling errors and retries in authorization systems under the **fail closed** principle. Whenever a decision is `DENY`, `INDETERMINATE`, or lacks a valid decision, retries, fallbacks, caches, and queues **must never automatically turn into `PERMIT`**. Only a **fresh, valid `PERMIT` decision based on authoritative, timely data** allows the server to execute the action.

Suppose a SaaS application has a refund workflow:

~~~text
User u17 belongs to tenant t1, lacks invoice.refund.
Invoice inv42 belongs to tenant t1, status PAID.
API: POST /tenants/t1/invoices/inv42/refund
PDP: decides on actor, action, resource, tenant, context.
~~~

A dangerous implementation:

~~~ts
// WRONG: retries all errors and defaults to allow to avoid downtime.
async function mayRefund(ctx: Context): Promise<boolean> {
  try {
    return await policyService.can(ctx);
  } catch {
    return true; // "temporary fallback" = authorization bypass
  }
}
~~~

Or even worse:

~~~ts
// WRONG: retries even DENY and accepts the first permit result.
for (let attempt = 0; attempt < 5; attempt++) {
  const d = await authorizeRefund(request);
  if (d === "PERMIT") return applyRefund();
}
return applyRefund(); // "proceed anyway so requests are not lost"
~~~

**An availability failure is not evidence of authority.** Retries help applications recover from transient faults; they do not add roles, scopes, tenant memberships, MFA, or approvals to an actor.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish `PERMIT`, `DENY`, `INDETERMINATE`, `NOT_APPLICABLE`, authn errors, and business conflicts.
- Understand the invariant **never turn a retry into a PERMIT**, even when the PDP/PIP, cache, gateway, broker, or worker fails.
- Specify which cases **must not retry** and which cases may retry **at the right layer** under explicit bounds.
- Distinguish pre-commit failures, post-commit timeouts, optimistic concurrency, idempotency, and business mutation retries.
- Design PEP/PDP/PIP/PAP, deny-by-default, explicit deny, and fail-closed fallbacks.
- Re-evaluate authorization on every valid attempt when permissions, tenants, objects, context, or sessions may have changed.
- Prevent data leaks/privilege escalation from stale `PERMIT` caches, policy replicas, circuit breakers, async jobs, and token refreshes.
- Write TypeScript pseudocode for decision types, retry classifiers, bounded retries, and guarded repository operations.
- Write SQL with tenant/object/version guards, affected-row checks, and outbox/idempotency.
- Test replays, races, revocations, policy errors, service outages, and BOLA/BFLA scenarios.

## 1. What Does "Never Retry into a Permit" Mean?

A secure system must guarantee:

~~~text
DENY != transient failure
INDETERMINATE != PERMIT
NOT_APPLICABLE != PERMIT
timeout != PERMIT
cached approval != current permission
HTTP 200 from dependency != business PERMIT
retry budget exhausted != permission granted
~~~

**Core invariant:**

> If required evidence to authorize an action is missing at any step, the system **must never execute side effects based on guesswork, retry counts, or availability-first fallbacks**.

However, distinguish two scenarios:

1. **Grounded DENY:** The PDP determined the actor lacks permission. Never automatically retry "waiting to get ALLOW." The user may resubmit only after an **actual permission change** or authoritative remediation, with all current conditions re-verified.
2. **Unable to compute decision:** PDP timed out, PIP unavailable, insufficient data. You may retry **authorization evaluation** within bounds if policy/infrastructure permits, yet **never execute the action without receiving a valid PERMIT**.

A valid retry may end in PERMIT **only when the system genuinely verifies sufficient permissions**; what is forbidden is "treating errors or retries as proof of authorization."

## 2. The Subject – Action – Resource – Context Model Across Retries

For a refund:

~~~text
Subject:
  authenticated user=u17
  active tenant=t1
  roles/membership/revisions from trusted PIP

Action:
  invoice.refund

Resource:
  invoice inv42
  tenant=t1
  status=PAID
  total/refundable amount, owner, version

Context:
  step-up MFA, approval token/quorum,
  request purpose, time, policy version,
  service caller, device/risk if applicable
~~~

A decision might be:

~~~text
PERMIT =
  authenticatedSubject
  AND refundActionGrant
  AND tenantMembershipActive
  AND invoiceObjectPermission
  AND validApprovalForExactAmount
  AND allowedInvoiceState
  AND noExplicitDeny
~~~

On the next attempt, any condition could have changed: u17 was suspended, the tenant was suspended, the invoice was already refunded, the approval was consumed, or the policy was updated. **Never "carry over" a previous attempt's PERMIT to a new mutation** when the contract requires re-evaluation.

| Component | Mistake During Retry | Safeguard |
|---|---|---|
| Subject | Using client-sent subject ID after logout/login | Resolve identity from current session/token |
| Action | Retrying via another endpoint with broader permissions | Map canonical business action at every entry point |
| Resource | Keeping object ID without checking tenant/version | Query/recheck trusted DB data |
| Context | Reusing cached `mfaPassed` or expired approval | Verify freshness, scope, expiry, and revocation |
| Policy | Falling back to old policy version because new PDP timed out | Version/revision contract, fail closed |
| Data layer | Retrying `UPDATE WHERE id=?` without tenant guard | Conditional row/object/action enforcement |

## 3. Different Decision Outcomes

A PDP may return:

| Outcome | Semantics | Execute Action? | Auto-Retry? |
|---|---|---|---|
| `PERMIT` | Policy applies, complete facts, allowed | Yes, via PEP and data guards | No authz retry needed; mutations have their own policy |
| `DENY` | Determined unauthorized or explicit deny | **No** | **Do not** retry hoping for PERMIT |
| `INDETERMINATE` | Unable to evaluate due to error/missing facts | **No** | May retry evaluation with bounds |
| `NOT_APPLICABLE` | No policy applies to the action | **No** per deny-by-default | Do not default to PERMIT |
| `STEP_UP_REQUIRED` | Requires MFA/approval/additional assurance | **Not yet** | User performs authoritative step, no blind retry |
| `POLICY_CONFLICT` | Inconsistent rules/versions | **No** | Wait for policy/consistency fix, never fail-open |

**Not every PDP uses identical state names.** The table illustrates the model. A concrete implementation may use `ALLOW`/`DENY` and dedicated exceptions; the PEP must still map every state **other than a valid PERMIT** to **zero side effects**.

### DENY Is Not a Network Error

~~~ts
// WRONG: treats 403 as a transient error.
if (response.status >= 400) {
  await sleep(backoff);
  return retryAuthorization();
}
~~~

`403 Forbidden` is typically an intentional result. Retrying immediately adds load, can create an oracle, or lets clients continue abusing the endpoint. A `403` cannot turn into `200` merely from "enough attempts"; only a valid permission/policy change can yield a new decision.

## 4. Distinguishing Authentication, Authorization, Operational, and Business Errors

| Category | Example | Typical Safeguard/Response |
|---|---|---|
| Authentication | Invalid/expired token | 401/challenge; do not treat refresh as new permission |
| Authorization DENY | Missing `invoice.refund` or wrong tenant | 403 or 404 per existence policy |
| PDP/PIP unavailable | Timeout/503, missing grant facts | Do not execute; 503/retryable where appropriate |
| Rate limit | 429 | Backoff per `Retry-After` if valid, still re-authorize |
| Resource conflict | Version changed | 409; reload, re-evaluate, no blind retry |
| Preconditions | Missing `If-Match` or failed precondition | 428/412 per contract; never drop precondition |
| Business validation | Invalid refund amount | 400/422; never auto-alter payload to be valid |
| Service unavailable | DB/service outage before commit | 503/timeout; retry only when idempotent and state clear |
| Unknown commit outcome | Gateway timeout after DB/external commit | Query state/idempotency; never blindly re-execute |
| Policy bug | Unexpected exception, null decision | Fail closed, alert, and fix; no allow fallback |

**HTTP statuses are transport/API contract representations**, not sources of authority. A proxy might return 200 for a health check while the PDP decides DENY; clients must never infer business permission from "HTTP 200 from a dependency."

### 404 Can Be Used to Prevent Enumeration

When a user must not know a resource exists, the API can return 404 instead of 403 under an anti-existence-leak policy. **Regardless of status returned, queries, logs, and responses must not leak another tenant's data.** Retrying a 404 must never fall back to a query without a tenant filter.

## 5. Fail Closed and Deny by Default

**Fail closed** means when any component required to prove authorization is missing, the system **does not execute the action**. It does not strictly mean returning 403 for every exception; you can use 503 so clients know the authorization service is failing, while side effects remain blocked.

Example:

~~~text
PEP receives request.
  -> authn succeeds
  -> PDP request times out
  -> PEP returns 503 or controlled retryable response
  -> refund is NOT submitted
~~~

Never write:

~~~ts
// WRONG: "just temporary" becomes a permanent vulnerability.
try {
  return await pdp.evaluate(ctx);
} catch {
  return { effect: "PERMIT", reason: "PDP_DOWN" };
}
~~~

A proper fallback can:

- Return a retryable `AUTHORIZATION_UNAVAILABLE` error.
- Open a circuit breaker to shed load on the PDP.
- Allow bounded **evaluation** retries once the dependency recovers.
- Use an **explicitly approved fail-safe policy** for non-sensitive public reads, if that is an independent authoritative policy; never call it a fallback for a PDP-required grant.
- Log/alert on the outage and block high-risk mutations/exports.

**Never turn system availability into an authorization grant factor.**

## 6. Classifying Retries at the Right Layer

Not every retry is an "authorization retry." Distinguish:

1. **Authorization evaluation retry:** Re-calling the PDP after a timeout with the same request context or freshly reloaded trusted context; do not execute until receiving PERMIT.
2. **Authentication renewal:** Refreshing/obtaining new credentials when a token expires, then re-authenticating and re-authorizing; never treat refresh as a role grant.
3. **Business read retry:** Re-reading after a transient DB/network error; every read must still satisfy row/tenant/field policies.
4. **Business mutation retry:** Re-sending a data-mutating operation when proven safe under idempotency/transaction semantics, with proper authorization at execution time.
5. **Background job retry:** Worker reprocessing a queued message; job provenance, actor/service grants, tenant/resource, and approvals must be checked at execution time.
6. **Client display retry:** UI reloading status/resume; never automatically re-invoking a privileged action solely due to a timeout.
7. **Circuit breaker recovery:** Probing a dependency under control; never granting permissions when the breaker is OPEN/HALF_OPEN.

**Retry policies must be written per layer**, rather than using one generic wrapper that treats 401, 403, 409, 429, 500, timeouts, PDP DENY, and DB conflicts identically.

## 7. Authorization Flow with Retries in the Right Place

~~~mermaid
flowchart TD
    A[Request arrives] --> B[Authenticate actor and resolve action/resource]
    B --> C[PEP asks PDP with trusted context]
    C --> D{Decision outcome}
    D -- PERMIT --> E[Guarded business operation]
    D -- DENY --> F[Stop, safe denial + audit]
    D -- NOT_APPLICABLE --> F
    D -- STEP_UP --> G[Explicit step-up/approval workflow]
    D -- ERROR/TIMEOUT --> H{Retryable and budget left?}
    H -- No --> I[Fail closed, 503/controlled error]
    H -- Yes --> J[Bounded backoff]
    J --> K[Refresh trusted context / verify revision]
    K --> C
    E --> L{Commit outcome}
    L -- APPLIED --> M[Return committed result]
    L -- CONFLICT --> N[No blind mutation retry]
    L -- UNKNOWN --> O[Reconcile/idempotency lookup]
~~~

The diagram encodes one core rule: **there is no arrow from DENY/ERROR directly to the business operation**. The timeout branch loops only back to **PDP evaluation**, never straight to `E`.

If context changed during backoff, the PDP must use current authoritative sources and approved policies, never copying a prior `PERMIT` or trusting client-supplied actor/resource IDs.

## 8. TypeScript: Separating Policy Decisions from Infrastructure Errors

A common anti-pattern is `authorize(): Promise<boolean>` followed by `catch { return true }`. Mixing transport errors with policy outcomes makes middleware infer "not false ⇒ allow."

Use a **discriminated union** to force explicit handling of all cases:

~~~ts
type Action = "invoice.read" | "invoice.refund" |
              "invoice.export";

type VerifiedActor = {
  userId: string;
  activeTenantId: string;
  sessionId: string;
  sessionExpiresAtMs: number;
  roleRevision: number;
};

type TrustedInvoice = {
  id: string;
  tenantId: string;
  status: "PAID" | "REFUNDED" | "CANCELLED";
  version: number;
  refundableAmountMinor: number;
};

type AuthorizationContext = {
  actor: VerifiedActor;
  action: Action;
  invoice: TrustedInvoice;
  nowMs: number;
  requestFingerprint: string;
  policyVersion: string;
  membershipRevision: number;
  approvalId: string | null;
};

type AuthorizationResult =
  | {
      kind: "DECISION";
      effect: "PERMIT" | "DENY" | "NOT_APPLICABLE" |
              "STEP_UP_REQUIRED";
      reasonCode: string;
      policyVersion: string;
      evaluatedAtMs: number;
    }
  | {
      kind: "ERROR";
      code: "PDP_TIMEOUT" | "PDP_UNAVAILABLE" |
            "PIP_UNAVAILABLE" | "POLICY_CONFLICT" |
            "INVALID_CONTEXT";
      retryable: boolean;
    };

interface PolicyDecisionPoint {
  evaluate(
    context: AuthorizationContext,
    signal: AbortSignal
  ): Promise<AuthorizationResult>;
}

function isPermit(
  result: AuthorizationResult
): result is Extract<
  AuthorizationResult, { kind: "DECISION" }
> & { effect: "PERMIT" } {
  return result.kind === "DECISION" &&
         result.effect === "PERMIT";
}
~~~

**Key points:**

- `ERROR` cannot contain `effect:"PERMIT"` in the schema.
- `DENY` is a policy outcome, not an HTTP exception.
- `retryable` describes only **whether evaluation may be retried**, not business permission.
- `policyVersion` and `evaluatedAtMs` help verify freshness; having a version string **does not create permission**.
- `VerifiedActor` and `TrustedInvoice` are constructed only after authentication and tenant-scoped lookup, never copied raw from request JSON.

This code models the contract, not a complete authentication middleware.

## 9. Retry Classifier: Retry Only Permitted Technical Errors

Avoid:

~~~ts
// WRONG: any non-PERMIT outcome triggers retry.
if (!isPermit(result)) {
  return retry();
}
~~~

Replace with a classifier:

~~~ts
type RetryClassification =
  | { shouldRetry: true; reason: string }
  | { shouldRetry: false; reason: string };

function classifyAuthorizationRetry(
  result: AuthorizationResult
): RetryClassification {
  if (result.kind === "DECISION") {
    return {
      shouldRetry: false,
      reason: "DECISION_FINAL"
    };
  }

  if (result.code === "PDP_TIMEOUT" ||
      result.code === "PDP_UNAVAILABLE" ||
      result.code === "PIP_UNAVAILABLE") {
    return {
      shouldRetry: result.retryable,
      reason: "DEPENDENCY_TRANSIENT"
    };
  }

  return {
    shouldRetry: false,
    reason: "INVALID_OR_CONFLICTED_AUTH_CONTEXT"
  };
}
~~~

Retry `PIP_UNAVAILABLE` only when the error is confirmed transient. `POLICY_CONFLICT`, `INVALID_CONTEXT`, missing subjects, or invalid tokens must never be "auto-healed" by picking a looser policy. `STEP_UP_REQUIRED` requires an **authoritative MFA/approval workflow**, not a PDP retry loop.

`SQL_CONFLICT`, `PAYMENT_UNKNOWN`, or `DB_DEADLOCK` belong to the business execution layer: they have their own retry/idempotency contracts and must not enter this classifier to "keep trying until success."

## 10. Bounded Retry: Deadlines, Backoff, and Jitter

Example flow:

~~~text
Attempt 1 at T0:
  PDP -> ERROR(PDP_TIMEOUT)
  no side effect

Backoff with jitter.

Attempt 2 at T1:
  reload trusted context
  PDP -> DECISION(DENY)
  stop, no side effect

No attempt 3 hoping for PERMIT.
~~~

Wrapper pseudocode:

~~~ts
type AuthorizationOutcome =
  | { state: "ALLOWED"; policyVersion: string }
  | { state: "REJECTED";
      effect: "DENY" | "NOT_APPLICABLE" | "STEP_UP_REQUIRED" }
  | { state: "UNAVAILABLE"; code: string };

interface RetryDependencies {
  pdp: PolicyDecisionPoint;
  loadTrustedContext(): Promise<AuthorizationContext>;
  delay(ms: number, signal: AbortSignal): Promise<void>;
  nowMs(): number;
  jitterMs(attempt: number): number;
}

async function authorizeWithBoundedRetry(
  deps: RetryDependencies,
  signal: AbortSignal
): Promise<AuthorizationOutcome> {
  const maxAttempts = 3;
  const deadlineMs = deps.nowMs() + 900; // Example budget.

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    if (signal.aborted || deps.nowMs() >= deadlineMs) {
      return { state: "UNAVAILABLE", code: "BUDGET_EXHAUSTED" };
    }

    let ctx: AuthorizationContext;
    try {
      ctx = await deps.loadTrustedContext();
    } catch {
      return { state: "UNAVAILABLE", code: "PIP_NOT_READY" };
    }

    if (ctx.nowMs >= ctx.actor.sessionExpiresAtMs) {
      return { state: "REJECTED", effect: "DENY" };
    }

    let result: AuthorizationResult;
    try {
      result = await deps.pdp.evaluate(ctx, signal);
    } catch {
      result = {
        kind: "ERROR", code: "PDP_UNAVAILABLE",
        retryable: true
      };
    }

    if (isPermit(result)) {
      // Handler must still verify freshness/guards at commit.
      return {
        state: "ALLOWED",
        policyVersion: result.policyVersion
      };
    }

    if (result.kind === "DECISION") {
      return { state: "REJECTED", effect: result.effect };
    }

    const classification = classifyAuthorizationRetry(result);
    if (!classification.shouldRetry || attempt === maxAttempts) {
      return { state: "UNAVAILABLE", code: result.code };
    }

    const pauseMs = Math.min(
      deps.jitterMs(attempt),
      deadlineMs - deps.nowMs()
    );
    if (pauseMs <= 0) {
      return { state: "UNAVAILABLE", code: "BUDGET_EXHAUSTED" };
    }
    try {
      await deps.delay(pauseMs, signal);
    } catch {
      return { state: "UNAVAILABLE", code: "CANCELLED" };
    }
  }

  return { state: "UNAVAILABLE", code: "BUDGET_EXHAUSTED" };
}
~~~

**Pseudocode limitations:** `loadTrustedContext` failing terminates immediately, though it could be retried under a dedicated PIP policy while still failing closed. The PDP needs an effective per-attempt timeout/AbortSignal; setting an outer deadline alone while the dependency hangs indefinitely is insufficient. Never use this wrapper to automatically retry **mutations**.

An `ALLOWED` result must still verify policy/fact revisions, subject, resource, approval, and transaction guards; never treat it as permanent permission.

## 11. Backoff Does Not Create Authority

A retry strategy should rely on:

- **Maximum attempt limits**, never infinite loops.
- **Total deadline** and per-dependency budgets.
- **Exponential backoff with jitter** to avoid thundering herds.
- **`Retry-After`** when the response is genuinely retryable.
- **Cancellation** when the request aborts, session expires, or deadline passes.
- **Retry budgets** per service/tenant/route alongside dedicated rate limits.
- **Circuit breakers** to prevent load storms when the PDP/PIP is down.
- **Observability** for retry reasons/counts without logging raw auth tokens.

Jitter only sheds load; **it does not turn DENY into PERMIT**. Configuring `allowedStatusCodes=[403,429,500,503]` is wrong because it treats `403` as transient. `409/412` typically require reloading/reviewing state and re-authorizing, never blindly dropping preconditions.

## 12. Never Swap Actor, Action, or Resource to "Retry Successfully"

A broken fallback:

~~~text
Attempt 1:
  user u17; action invoice.refund; tenant t1; inv42
  PDP -> DENY

Attempt 2:
  user service:system; action invoice.update; tenant omitted
  PDP -> PERMIT
~~~

The second attempt **is no longer the same request**; it is privilege escalation / confused deputy.

A request identity envelope must preserve:

~~~text
authenticated actor + service caller
business action
trusted tenant + resource identity
canonical command fingerprint
approval/delegation metadata
requestId/traceId/idempotencyKey
policy version/revisions
~~~

If a user logs out and logs into another account, an old request must not continue under the new actor without a freshly authenticated and authorized request. When a token expires, never retry as `service:system` just to make it succeed.

### Never Drop the Tenant Filter as a Fallback

~~~ts
// WRONG: drops tenant to "find the record."
const invoice = await db.invoice.findFirst({
  where: { id: request.invoiceId }
});
~~~

If the tenant is missing or unverifiable, **DENY/ERROR**, never query globally. A resource ID is a locator input, not a license to read/write.

## 13. Cached PERMIT, Cached DENY, and Policy Revisions

A cached `PERMIT` can turn a PDP outage into unauthorized access:

~~~text
T0: u17 has invoice.refund(inv42), PERMIT cached.
T1: admin revokes refund role, approval expires.
T2: PDP unavailable.
T3: API falls back to cached PERMIT from T0.
T4: API executes refund against current policy.
~~~

**This is not a safe retry; it is an authorization bypass via stale cache.**

Cache keys/decision proofs must consider:

~~~text
actor identity + session/token context
caller service + target audience if applicable
business action
tenant ID + resource ID/version
approval/delegation state and policy revision
role/ACL/membership revision
ABAC context/expiry
~~~

A complete cache key **does not automatically guarantee freshness**. You need bounded TTLs, invalidation, minimum policy revisions, source consistency, and re-checking at execution time. For sensitive mutations, never rely solely on a stale cached PERMIT when the authority cannot verify revocation.

A stale cached DENY can cause false denials after a user is granted access. The fix is invalidation/refresh or a **new request** with valid evaluation, **never automatically flipping DENY to ALLOW**. Stale cached PERMITs are far more dangerous because they cause unauthorized data exposure or mutations.

**Stale-while-revalidate** may be acceptable for public data, but is not safe by default for salaries, secrets, role grants, refunds, or approvals.

## 14. Policy Fan-Out: Missing One Condition Never Becomes PERMIT

A refund may require:

~~~text
serviceActionAllowed
AND tenantMembershipActive
AND invoiceObjectAccess
AND refundApprovalValid
AND riskContextPermits
AND noExplicitDeny
~~~

Example:

~~~text
Service grant: PERMIT
Tenant membership: PERMIT
Object ACL: PERMIT
Approval validity: ERROR(PIP_UNAVAILABLE)
=> Final = INDETERMINATE / NOT PERMIT
~~~

Never permit simply because "3 out of 4 checks passed." Combining algorithms (deny-overrides, permit-overrides, first-applicable, etc.) must be **defined by the PAP and tested**, never altered ad hoc inside a catch handler when a dependency fails.

`NOT_APPLICABLE` is not a wildcard: new actions lacking policies must be blocked under deny-by-default.

### Partial Responses

A PIP might return incomplete data:

~~~json
{
  "actorId": "u17",
  "tenantId": "t1",
  "membershipActive": true,
  "refundGrant": null,
  "completed": false
}
~~~

Never interpret `null`/missing fields as `true`. Parsers must distinguish `false`, `missing`, `null`, and `unavailable`. If any required authorization fact is missing, **never PERMIT**.

## 15. Circuit Breakers, Hedged Requests, and Replica Fallbacks

A circuit breaker should shed load when the PDP fails:

~~~text
CLOSED: PDP normal.
OPEN: PDP unavailable -> fail closed for protected actions.
HALF_OPEN: bounded probes -> evaluate per policy.
~~~

Wrong:

~~~ts
// WRONG: open breaker turns into allow mode.
if (breaker.isOpen()) {
  return { effect: "PERMIT" };
}
~~~

### Replica Conflicts

A dangerous optimization is sending parallel requests to multiple PDPs and picking the first `PERMIT`:

~~~text
Replica A: policy rev=102, role revoked -> DENY.
Replica B: policy rev=101, cached grant -> PERMIT.
Chooser: "first permit wins" -> bypass.
~~~

Require a minimum accepted revision, stale-replica rejection, consistency/quorum, or primary reads depending on risk. **Conflicts never justify picking the more permissive version.**

Hedged calls/retries must have deadlines, cancellation, concurrency caps, and monitoring. Never let a client trigger hundreds of evaluations and keep a favorable outcome.

## 16. 401/403, Token Refresh, and Legitimate Permission Changes

A client can handle a 401 expired access token by refreshing **at the authentication layer**:

~~~text
Request with expired token -> 401.
Client obtains a new credential through valid auth flow.
Client sends NEW authenticated request.
Server re-evaluates current action/resource/policy.
~~~

A refreshed token with a valid signature can still lack `invoice.refund`. Refreshing a token or re-logging in does not prove an action was approved.

**403 DENY** is not a 401 expired token:

- Do not automatically refresh repeatedly and retry until getting 200.
- Do not switch accounts/tenants/service identities hunting for a PERMIT.
- You may guide the user to an access-request or approval workflow.
- After a **real** grant/approval and a new request, the backend re-evaluates.
- If roles change unexpectedly, track revisions and audits to distinguish policy updates from cache inconsistency.

A legitimate permission change can yield PERMIT on a future request; this **does not contradict** "never retry into a permit." Authorization comes from verified permissions, not retry counts.

## 17. HTTP Status Is a Contract, Not Authority

| HTTP | Scenario | Behavior |
|---|---|---|
| 401 | Missing/expired authentication | Valid login/refresh, re-authz |
| 403 | Authenticated but DENY | Stop; do not retry seeking PERMIT |
| 404 | Resource invisible per policy | Do not enumerate IDs, do not leak existence |
| 409 | Resource version/state conflict | Reload + review, never drop guards |
| 412/428 | Invalid/missing precondition | Review, keep version/If-Match |
| 422 | Invalid business input | Fix command, new request |
| 429 | Rate limit | Bounded backoff, reauthorize when processing |
| 503 | PDP/PIP/service unavailable | Fail closed, bounded evaluation retries |
| 504 | Timeout, commit outcome may be unknown | Reconcile/idempotency lookup |
| 202 | Accepted/queued | Worker still enforces permissions at execution |
| 200/201 | Success per API contract | Confirms only the outcome guaranteed by the API |

An HTTP status from a proxy/CDN is not a PDP decision. Never let a CDN return a cached 200 containing sensitive data after permissions are revoked. `retryable:true` in an error body guides transport only; **it does not grant action permission**.

## 18. DENY/Timeouts Must Never Leak Data Either

An error leaking unauthorized metadata:

~~~json
{
  "error": "NOT_ALLOWED",
  "invoiceExists": true,
  "owner": "u29",
  "tenantId": "t2",
  "requiredRole": "tenant_owner"
}
~~~

If `u17@t1` probes `inv44@t2`, the response already leaked existence/tenant/owner and internal policy.

Ensure:

1. Concise, consistent public errors revealing no policy graph or resource metadata.
2. 403/404 aligned with existence policy, creating no enumeration oracle via status/timing.
3. Internal audits hold reason codes under restricted read access, logging no raw tokens/PII.
4. Never return another actor's cached PERMIT/role data in error details.
5. Rate-limit BOLA/cross-tenant probing and abnormal retries.
6. Never let clients specify `policyVersion` or `role` as a "recovery option."
7. Never use `Retry-After` errors to leak secret state.

**Denying safely means not only skipping mutations, but also never reading, returning, or logging out-of-scope data.**

## 19. Is Permission Still Valid at Data Access Time?

PDP returns PERMIT at T0, yet resource conditions change at T1:

~~~text
T0: u17 has invoice.read(inv42), PDP PERMIT.
T1: invoice inv42 changes ACL/tenant, u17's role revoked.
T2: repository reads WHERE id=inv42.
T3: data returned to unauthorized actor.
~~~

Queries need **tenant, object, and ACL/revision guards**, never retrying by dropping guards.

~~~sql
-- $1 trustedTenantId, $2 invoiceId,
-- $3 authenticatedUserId, $4 expectedAclRevision.
SELECT i.id, i.status, i.total_minor
FROM invoices AS i
WHERE i.tenant_id = $1
  AND i.id = $2
  AND i.acl_revision = $4
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = i.tenant_id
      AND m.user_id = $3
      AND m.active = TRUE
  )
  AND EXISTS (
    SELECT 1 FROM invoice_read_grants AS g
    WHERE g.tenant_id = i.tenant_id
      AND g.invoice_id = i.id
      AND g.user_id = $3
      AND g.active = TRUE
  );
~~~

This predicate illustrates grant-based access and does not cover all RBAC/ReBAC/field-level rules. If the query returns 0 rows, **never retry by dropping `acl_revision`, `tenant_id`, or the object grant**. RLS/DB roles are defense-in-depth layers, not automatic end-user grants.

## 20. Guarded Mutation: Never Relax WHERE After Failure

A broken fallback:

~~~ts
// WRONG: guarded SQL updated 0 rows, so retry a broader command.
let changed = await db.refundIfAllowed(invoiceId, actor);
if (changed === 0) {
  changed = await db.refundById(invoiceId); // Bypass.
}
~~~

A refund requires:

- Authenticated actor holds `invoice.refund` in the right tenant.
- Invoice belongs to tenant, valid status, exact amount/currency.
- Object permission, active membership, and no explicit deny.
- Valid approval/step-up for the **exact invoice, amount, recipient, and executor**.
- Current resource version, refundable limit, and workflow state.
- Idempotency and audit for side effects.

Example guarded `UPDATE`:

~~~sql
-- $1 trustedTenantId, $2 invoiceId
-- $3 authenticatedActorId, $4 expectedVersion
-- $5 amountMinor, $6 approvalId
UPDATE invoices AS i
SET status = 'REFUND_PENDING',
    version = i.version + 1
WHERE i.tenant_id = $1
  AND i.id = $2
  AND i.status = 'PAID'
  AND i.version = $4
  AND i.refundable_amount_minor >= $5
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = i.tenant_id
      AND m.user_id = $3
      AND m.active = TRUE
  )
  AND EXISTS (
    SELECT 1 FROM invoice_refund_grants AS g
    WHERE g.tenant_id = i.tenant_id
      AND g.invoice_id = i.id
      AND g.actor_id = $3
      AND g.active = TRUE
  )
  AND EXISTS (
    SELECT 1 FROM refund_approvals AS a
    WHERE a.id = $6
      AND a.tenant_id = i.tenant_id
      AND a.invoice_id = i.id
      AND a.amount_minor = $5
      AND a.status = 'APPROVED'
      AND a.expires_at > CURRENT_TIMESTAMP
  )
RETURNING i.id, i.version;
~~~

Production systems also need currency/recipient/fingerprint/SoD checks and transactional locking/consumption of the approval; this **does not send money by itself**. Authorization at the PEP must still verify the exact business action and policy, not rely solely on the query.

If `UPDATE` returns 0 rows, that is `NOT_APPLIED`/`CONFLICT`/`DENY` per policy, **not an invitation to drop guards and retry**.

### One-Time Approvals Must Be Consumed Atomically

~~~text
BEGIN TRANSACTION
  Lock approval/token and resource in deterministic order.
  Verify status, actor, tenant, action,
         amount/currency/recipient/fingerprint, expiry.
  Guarded UPDATE invoice.
  Conditionally consume approval/token, check row count.
  Insert audit/outbox.
COMMIT only if all steps succeed.
~~~

If approval/token consumption sits outside the transaction, races/replays occur. If permissions live in another service, require a revision/consistency contract; local SQL row locks do not automatically lock roles in external systems.

## 21. Post-Commit Timeouts Differ from Pre-Commit Timeouts

~~~text
POST /invoices/inv42/refund
  -> server checks PERMIT
  -> DB commits REFUND_PENDING + outbox
  -> network drops response
  -> client observes 504
~~~

The client does not know the command committed. Retrying blindly could send two refund requests to the payment provider.

Safe workflow:

1. Use an idempotency key, operation ID, or provider transaction ID.
2. Bind the key to authenticated actor/service, tenant, action, resource, canonical command fingerprint, and approval.
3. Write a durable operation record and outbox in the transaction.
4. If the response is lost, use an authenticated status lookup or matching idempotency contract to retrieve the committed outcome.
5. Never re-run the business mutation once the first attempt committed.
6. If the external provider returns UNKNOWN, reconcile via transaction reference and provider idempotency.
7. Never alter actor, tenant, amount, or recipient to reuse a key.
8. Audit `PERMIT`, `PENDING`, `COMMITTED`, `UNKNOWN`, and `NOT_APPLIED` distinctly.

**A timeout does not prove the action failed to execute.** Retrying business commands requires idempotency/reconciliation, not merely retrying the PDP.

## 22. Idempotency Keys Are Not Authorization Tokens

Example:

~~~http
POST /tenants/t1/invoices/inv42/refund
Authorization: Bearer <user-access-token>
Idempotency-Key: refund-inv42-attempt-42
Content-Type: application/json

{"amountMinor":300000,"currency":"VND"}
~~~

An idempotency record might contain:

~~~text
authenticated actor/service identity
tenant ID + resource ID + action
canonical command fingerprint
idempotency key digest
approval/request ID
operation state: PENDING/COMMITTED/FAILED/UNKNOWN
committed outcome + expiry
~~~

Another actor must never reuse the key to view sensitive results or inherit permissions. Status lookups still require authorization. If the same key arrives with a different command/tenant/recipient, treat it as conflict/denial.

**Idempotency prevents duplicate side effects; it does not grant permissions.** HTTP retries, at-least-once queues, or deadlock transaction retries must all uphold one-operation semantics.

## 23. 409/412 and Resource Versions Are Not Errors to Retry Blindly

Invoice changes:

~~~text
T0: PDP PERMIT for inv42 version 7.
T1: another actor refunds/cancels, version -> 8.
T2: UPDATE WHERE version=7 returns 0 rows.
~~~

**Wrong:** Automatically changing `expectedVersion=8` so UPDATE succeeds when the approval/command was authorized for version 7.

**Right:**

1. Do not apply at T2.
2. Return `409 Conflict` or precondition failed per contract.
3. Reload the resource under tenant/object permissions.
4. Check current actor/action/approval/policy.
5. If changes affect business intent, require user review/re-approval.
6. Create a new command for the new version only if rules allow and valid evidence exists.
7. For read retries, still enforce row/object/field permissions on the fresh data.

Optimistic concurrency is a business-state condition, **not proof of authorization**. Authorization, resource state, and version guards must all pass.

## 24. Re-Authenticate and Re-Authorize on Every Valid Execution Attempt

A timeline:

~~~text
Attempt #1:
  session valid, role/approval active, PDP PERMIT.
  guarded DB mutation fails transiently before commit.

Between attempts:
  admin revokes role;
  token/approval expires.

Attempt #2:
  reuse PERMIT from attempt #1 => unsafe.
~~~

The subsequent execution attempt must:

- Verify actor session/token is still valid and matches audience.
- Never swap the end user for `service:system`.
- Load current membership, object/ACL, approvals, and context.
- Preserve action/tenant/resource/canonical command fingerprint.
- Evaluate against the authoritative policy version/revision.
- Recheck resource state/version/approval inside the transaction.
- On DENY/INDETERMINATE/STEP_UP, halt with zero side effects.
- If attempt 1 might have committed, reconcile/check idempotency **before mutating again**.

### Committed Authorization Artifacts Are a Separate Model

Some async workflows issue a **scoped operation-specific grant** at enqueue/approval time, allowing execution to proceed even if the original user session expires. That artifact must specify issuer, actor/service principal, action, tenant, resource, fingerprint, TTL, revocation semantics, and audit. This is a **pre-defined policy**, not "reading a `wasPreviouslyAuthorized` boolean off a queue."

## 25. Async Workers and Queue Retries Must Not Escalate Privileges

~~~text
u17 -> API: export invoice data
API -> queue: export job
worker -> storage: create CSV
~~~

Example message:

~~~json
{
  "jobId": "job42",
  "requestedBy": "u17",
  "tenantId": "t1",
  "action": "invoice.export",
  "fields": ["id", "amount", "paymentDetails"],
  "attempt": 4
}
~~~

`attempt=4` does not grant access to `paymentDetails`. The worker must verify trusted producer/job provenance, requester/delegation or committed grants, tenant, object, field permissions, and approvals per the execution contract.

Wrong:

~~~ts
// WRONG: falls back to powerful DB role on authz error.
try {
  await exportWithUserPermissions(job);
} catch {
  await exportAsSystem(job);
}
~~~

Safer approach:

1. Verify workload identity and authoritative job record.
2. `DENY` is terminal for that execution; never retry infinitely.
3. `PDP_UNAVAILABLE` retries policy evaluation only within bounds.
4. Keep tenant/resource/action/fields/fingerprint immutable.
5. Never switch to root/service identity to "just finish the job."
6. Enforce per-row/per-field and download authorization.
7. Revalidate when ACLs/classifications/memberships change.
8. Export jobs need idempotency, private storage, expiry, and cleanup.
9. Audit actor, worker, attempts, decision, output scope, and outcome.

### Dead-Letter Queues Do Not Re-Grant Permissions

Jobs exhausting retry budgets move to a DLQ for investigation. **Requeuing/replaying DLQ items must pass authorization/provenance checks**; never let admins "replay all" under a root identity to bypass controls. Never reset expired approvals or stale versions to force an old job to succeed.

## 26. Service-to-Service Retries and Confused Deputy

A flow:

~~~text
u17 (lacks refund permission)
  -> order-service
  -> payment-service
  -> invoice-service
~~~

If `order-service` gets a 403 downstream and retries using a **privileged service token**, `invoice-service` sees a valid service caller while **losing the original user/delegation**, creating a confused deputy.

Requirements:

- Separate caller workload from original user/actor chain.
- Exact audience/scope on service tokens; never reuse tokens meant for another service.
- When acting on a user's behalf, verify **both service permissions and user permissions**.
- Never forward raw user tokens to the wrong audience.
- Never trust caller-supplied `X-User-Id`/`X-Tenant-Id`.
- Never allow retries with `internal=true`, `skipAuthz`, or `adminService`.
- After token exchange/refresh, the target still re-authorizes action/resource.
- Service mesh mTLS authenticates peers only; it does not grant refund permission.
- Worker/service calls require idempotency and duplicate-safe business state.

**Every retry hop is an opportunity to drop security context.** Preserve trusted provenance and deny if missing.

## 27. Batch Operations, Pagination, and Stream Retries

A batch export or bulk update covers thousands of objects:

~~~text
Batch:
  inv41@t1 permitted
  inv42@t1 denied
  inv43@t2 denied
~~~

**Wrong:** PDP returns DENY for one item and the code retries the entire batch with a broader query, or filters out denied IDs after reading full data for debugging. Equally wrong is applying one item's PERMIT to all rows.

Define explicitly:

- **All-or-nothing:** If any item is invalid/unauthorized, commit none.
- **Partial success:** Commit only individually PERMITted items; responses/logs never leak metadata of out-of-scope denied items.
- **Per-item authorization:** Tenant/object/field/action/approval/version for every item.
- **Per-item idempotency:** Retries process only uncommitted items while still verifying current permissions.
- **Cursor/pagination:** A cursor is only a position; every page/reconnect preserves actor/tenant/ACL/field scope.
- **Streaming:** A PERMIT on connection/subscription does not automatically authorize future events.
- **Queue fan-out:** Never copy a broad PERMIT into child jobs targeting other tenants.

A `Last-Event-ID` cursor is not permission. On reconnect replay, the server checks scope and each event per policy. If permissions were revoked, **never deliver buffered events merely because they were enqueued earlier**.

## 28. External Side Effects: Refunds Lack System-Wide Transactions

With payment gateways, cloud providers, KMS, or email services, PostgreSQL transactions **cannot automatically roll back external side effects**.

A durable flow:

~~~text
AUTHORIZED + approved command
   -> OPERATION_RESERVED in local transaction
   -> outbound request with provider idempotency key
   -> provider responds SUCCESS / FAILURE / UNKNOWN
   -> reconciliation, verify actual status
   -> COMPLETED or FAILED/COMPENSATION_REQUIRED
~~~

If the HTTP call to the provider times out (`UNKNOWN`), never retry a new refund just to "get a 200." Use provider transaction references/idempotency semantics, status lookups, and reconciliation.

**PERMIT is authority to run a specific command**, not a guarantee the external operation succeeded. `APPLIED` applies only with contract-valid evidence of the side effect; audits must never mark a refund succeeded solely from PDP PERMIT or 202 ACCEPTED.

For one-time approval tokens, consume/reserve them under a durable execution design rather than replaying the token after a timeout to trigger a second refund. Systems lacking strong provider idempotency need manual reconciliation or compensation workflows rather than promising exactly-once delivery.

## 29. Retry Storms, Thundering Herds, and Availability Attacks

When PDP/PIP fails, libraries may retry uncontrollably:

~~~text
1 original request
  -> gateway retries 3x
  -> service retries 3x
  -> SDK retries 3x
  -> worker retries 3x
  = amplification across layers
~~~

Consequences:

- Worse PDP overload, higher latency, more failures.
- Rate-limit/authentication services suffer DoS.
- Logs/brokers flood, obscuring real attacks.
- Legitimate authorizations suffer collateral outages.
- Operators feel pressured to flip unsafe `allowOnFailure` switches to restore service.

Mitigations:

- **One retry-policy owner** per operation boundary; prevent stacked multi-layer retries.
- Global/per-tenant/per-subject retry budgets and deadlines.
- Exponential backoff + jitter, circuit breakers, bulkhead isolation.
- Server returns `Retry-After` when a recovery window is known.
- Never retry 403/invalid tokens/invalid input.
- Idempotency on mutations.
- SLOs/alerts when authorization dependencies become unavailable.
- Avoid returning raw decision details in errors.
- **Runbooks must never include a step temporarily permitting all internal requests.**

## 30. Policy Deployments, Feature Flags, and Emergency Fallbacks

A new policy rollout has a bug causing widespread DENY/ERRORs. Proper remediation:

1. Halt rollout or roll back to a **PAP-approved policy version**, with operator authorization and audit.
2. Verify compatibility across PEP/PDP/PIP and role/scope data.
3. Preserve explicit denies and tenant boundaries.
4. Check version/replica consistency and invalidate caches appropriately.
5. Test the policy post-rollback before restoring traffic.
6. Never use `if (policyError) return PERMIT`.
7. If emergency access is needed, use a **dedicated break-glass policy** with actor, scope, TTL, and approval/monitoring, never a hidden fallback.

### Dangerous Feature Flags

~~~ts
// WRONG: flips a "temporary" flag to bypass security.
if (!flags.authzEnabled) {
  return { effect: "PERMIT" };
}
~~~

Disabling authorization for availability exposes all tenants, BOLA/BFLA, and high-risk actions. A flag may control **routing to a verified backup PDP**, but must never turn missing permissions into granted permissions.

## 31. Auditing: Retry Attempts Must Never Falsely Report Success

Audits must separate **authorization decisions**, **evaluation errors**, **retry attempts**, and **execution outcomes**.

An event on PDP timeout:

~~~json
{
  "eventType": "authorization.evaluation",
  "actorId": "u17",
  "tenantId": "t1",
  "resourceId": "inv42",
  "action": "invoice.refund",
  "attempt": 1,
  "decisionKind": "ERROR",
  "errorCode": "PDP_TIMEOUT",
  "retryable": true,
  "outcome": "NO_SIDE_EFFECT",
  "policyVersion": "refund-v4",
  "requestId": "req42"
}
~~~

Next retry returns DENY:

~~~json
{
  "eventType": "authorization.evaluation",
  "actorId": "u17",
  "tenantId": "t1",
  "resourceId": "inv42",
  "action": "invoice.refund",
  "attempt": 2,
  "decisionKind": "DECISION",
  "effect": "DENY",
  "reasonCode": "REFUND_GRANT_MISSING",
  "outcome": "NOT_APPLIED",
  "policyVersion": "refund-v4",
  "requestId": "req42"
}
~~~

For an operation that received PERMIT yet SQL update failed to commit:

~~~json
{
  "eventType": "authorization.enforcement",
  "actorId": "u20",
  "tenantId": "t1",
  "resourceId": "inv42",
  "action": "invoice.refund",
  "authorizationDecision": "PERMIT",
  "operationOutcome": "CONFLICT",
  "affectedRows": 0,
  "attempt": 1,
  "requestId": "req44"
}
~~~

**Never log `APPLIED` merely because PDP returned PERMIT or a dependency returned HTTP 200.** Operation outcomes must reflect actual commit/delivery per contract. For external providers, store `UNKNOWN/PENDING` until reconciliation confirms.

### What to Measure

- `DENY` rates by action/tenant/service, without automatically treating them as system bugs.
- `INDETERMINATE`/`PDP_TIMEOUT`/`PIP_UNAVAILABLE` and retry counts.
- Requests blocked by exhausted retry budgets or OPEN circuits.
- Policy/role/ACL revision skew across replicas.
- Cached ALLOWs used after revocation or past freshness windows.
- `PERMIT` mutations with `affectedRows=0` or rollbacks.
- External `UNKNOWN` operation counts and reconciliation times.
- Queue retries, DLQ replays, and attempts on DENYed jobs.
- Spikes in `401/403/404` per actor/IP/client.
- Any signs of `allowOnError` fallbacks or skip-authz paths.
- Actor/tenant/action drift across attempts sharing a request ID.

### Audit Redaction and Integrity

Never log raw access tokens, approval tokens, session cookies, bank details, export contents, or sensitive resource fields. Audit decision metadata can itself reveal resource IDs/tenant relationships, requiring separate read permissions, retention, and integrity controls. Correlation IDs are helpful, yet **they are not permissions**.

## 32. "Retry into PERMIT" Attack Scenarios and Defenses

### A. PDP Timeout ⇒ Allow

~~~ts
// WRONG.
try {
  return await pdp.evaluate(context);
} catch {
  return "PERMIT";
}
~~~

**Defense:** Typed ERROR vs. DECISION, fail-closed PEP, alerts, and zero-side-effect tests.

### B. Retrying 403 Until Receiving 200

Client retries 403 hundreds of times until hitting a replica with a stale/broken policy. **Defense:** terminal 403, consistent policy versions, rate limiting, never accepting first PERMIT from stale replicas.

### C. Dropping Tenant Guard After DB Error

~~~text
First query: WHERE tenant_id=t1 AND id=inv42 -> no row.
Fallback: WHERE id=inv42 -> returns another tenant's row.
~~~

**Defense:** Tenant/object scope is invariant; no "relaxed retry" queries.

### D. Using Root Worker Credentials After DENY

Export job is DENIED; worker switches to `service:system` so "no reports are missed." **Defense:** scoped worker principal/action, trusted provenance, fail closed, never swap subjects.

### E. Stale Cached PERMIT After Revocation

u17's refund role is revoked, yet stale cache is used during PDP outage. **Defense:** revisions/invalidation/pre-commit rechecks, never falling back to stale grants.

### F. Hedged Request Picks First PERMIT

PDP replica v101 says PERMIT, v102 says DENY; chooser favors PERMIT to cut latency. **Defense:** minimum accepted version, consistency, fail closed on conflicts.

### G. Token Refresh Interpreted as Authorization

User lacks `invoice.refund`, yet client refreshes token and auto-repeats the refund. **Defense:** refresh handles authentication only; backend always evaluates PDP on current business action.

### H. Retrying 409 by Dropping expectedVersion

Approval was computed for inv42 version 7; retry submits version 8 and applies anyway. **Defense:** version conflict guards, reload/reapproval as needed, never drop preconditions.

### I. Retrying After Timeout Creates Two Refunds

Payment gateway may have executed request #1; client retries with a new key. **Defense:** provider idempotency/reconciliation, durable operation IDs, no blind retries.

### J. Queue Retry Revives Expired Approval

Job carries an expired approval token, so worker sets `ignoreExpiry=true` on attempt 5. **Defense:** validate token/approval at execution, bounded retries, reissue per policy.

### K. Partial PIP Result Parsed as True

PIP returns `membershipActive=true` with `refundGrant=null`; code uses `Boolean(result)` or defaults to `true`. **Defense:** strict schemas, full fact completeness checks, no PERMIT on missing facts.

### L. Retrying from 404 Reveals Resource Existence

Client probes IDs until API leaks 403/404 differences or owner metadata. **Defense:** consistent existence policy, minimal errors, rate limiting.

### M. Policy Circuit Breaker OPEN ⇒ Bypass

A feature flag/incident switch disables enforcement under load. **Defense:** OPEN circuit returns fail-closed/503; explicit separate emergency policy if any.

### N. Bulk Retry Checks Only First Item

Item inv41@t1 is PERMIT, item inv42 is DENY, item inv43@t2 is DENY. Batch retry applies inv41's grant to every item. **Defense:** per-item/tenant/object checks, explicit all-or-nothing or partial semantics.

### O. GraphQL/gRPC/Legacy Route Skips PEP

REST returns 403; client retries the same action via an unguarded gRPC method. **Defense:** business action registry, PEP on every entry point, integration tests.

### P. Retrying Under Different Actor After Logout

u17's request gets 403; browser logs in as admin u18 and auto-replays the old request without review. **Defense:** session-actor binding, never silently transfer command ownership; new user requires explicit action and fresh authorization.

### Q. Confusing PDP PERMIT with DB Commit

PDP returns PERMIT, UPDATE modifies 0 rows; code "retries by ID" until write succeeds. **Defense:** conditional writes never relax guards; audit NOT_APPLIED and handle conflict.

### R. Retries Multiply Unboundedly Across Layers

Gateway/SDK/worker each retry multiple times, overloading PDP; operators enable allow-on-error. **Defense:** single retry owner, shared budgets, jitter/backoff/circuits, no emergency bypasses.

## 33. Test Matrix Against Retrying into PERMIT

| Test Case | Security Expectation |
|---|---|
| Full PDP PERMIT, valid resource | May proceed through guarded operation |
| PDP DENY | No automatic authorization retry, zero side effects |
| PDP NOT_APPLICABLE | Never auto-PERMIT |
| PDP STEP_UP_REQUIRED | Wait for valid MFA/approval workflow |
| PDP INDETERMINATE | Do not execute; bounded evaluation retries permitted |
| PDP times out once then DENY | Halts immediately at DENY |
| Consecutive PDP timeouts exhaust budget | 503/controlled error, no mutation |
| PDP times out then valid PERMIT from current authority | Proceed only if policy/revisions/guards pass |
| PIP missing refundGrant despite membership | Never infer true from missing facts |
| PIP returns malformed JSON/null | Fail closed |
| Unknown action with no policy | DENY |
| Explicit deny alongside permit in another rule | Follows combining policy, never ignored |
| PDP replica has stale PERMIT after revoke | Not accepted as authority |
| Hedged PDP has DENY rev102 and PERMIT rev101 | Never pick first PERMIT |
| Cached PERMIT from before role revoke | Not used outside freshness contract |
| Cache miss and PDP unavailable | No allow fallback |
| Stale cached DENY after new grant | Refresh/re-evaluate, never flip deny to true |
| Circuit breaker OPEN | Never PERMIT |
| Circuit breaker HALF_OPEN fails | Never PERMIT |
| Expired JWT request -> 401 | Zero business side effects |
| Client refreshes token after 401 | Re-authn and re-authz, never escalates permissions |
| User lacks permission -> 403 | Never retry until success |
| Client swaps user/tenant during retry | Old command never switches actor |
| Token has wrong audience | DENY |
| Request sends `X-User-Id=admin` | Does not alter authenticated subject |
| Resource inv44@t2 via t1 URL | No cross-tenant read/write |
| Retry query drops tenant/object filter | Test catches bypass |
| Client input passes `skipAuthorization=true` | Ignore/reject |
| Refund approval expired | DENY on new attempt |
| Refund approval already consumed | Cannot reuse |
| Resource version 7 -> 8 | CONFLICT, never drop guard |
| SQL UPDATE 0 rows | NOT_APPLIED, never broaden retry |
| One-time approval token in 2 concurrent requests | At most one side effect |
| DB transaction rollback | Never audit APPLIED |
| HTTP timeout before commit | Safe to retry when idempotency/permissions hold |
| HTTP timeout after commit | Reconcile, do not re-mutate |
| Same idempotency key, same canonical command | Return original outcome per contract |
| Same key, different actor/tenant/amount | Never inherit permissions/results |
| Payment provider UNKNOWN | Reconcile/provider idempotency |
| Queue job DENY on attempt 3 | Never elevate service identity/permissions |
| Queue replay after role revoke | Never execute outside policy |
| DLQ replay of expired approval | Never revive approval |
| Batch with one cross-tenant item | Unauthorized item not committed |
| Stream reconnect after revoke | No new unauthorized events sent |
| Direct GraphQL/gRPC bypassing gateway | Target PEP still blocks |
| Rate limit 429 | Bounded retry, still authorizes |
| Error 404/403 includes t2 owner | No leak |
| Audit records PERMIT yet commit failed | Outcome NOT_APPLIED/CONFLICT |
| Logs contain raw access/approval tokens | Test fails |
| Retry storms across gateway + SDK + worker | Budgets/circuits protect, no fail-open |
| Broken policy rollout | Fail closed or roll back to approved policy |

### Unit Tests for Retry Classifier

~~~ts
const denyResult: AuthorizationResult = {
  kind: "DECISION",
  effect: "DENY",
  reasonCode: "REFUND_GRANT_MISSING",
  policyVersion: "refund-v4",
  evaluatedAtMs: 1000
};

const retryableError: AuthorizationResult = {
  kind: "ERROR",
  code: "PDP_TIMEOUT",
  retryable: true
};

const conflictingPolicy: AuthorizationResult = {
  kind: "ERROR",
  code: "POLICY_CONFLICT",
  retryable: false
};

expect(classifyAuthorizationRetry(
  denyResult
).shouldRetry).toBe(false);

expect(classifyAuthorizationRetry(
  retryableError
).shouldRetry).toBe(true);

expect(classifyAuthorizationRetry(
  conflictingPolicy
).shouldRetry).toBe(false);
~~~

### Integration Test for a Critical Security Flaw

~~~ts
it("PDP timeout does not execute refund", async () => {
  fakePdp.replyWithTimeout();
  const result = await http.post(
    "/tenants/t1/invoices/inv42/refund",
    approvedPayload,
    { authUser: "u17" }
  );

  expect(result.status).toBe(503);
  expect(await paymentGateway.refundCount("inv42")).toBe(0);
  expect(await db.outboxRefundCount("inv42")).toBe(0);
});

it("DENY is never retried into a fake PERMIT", async () => {
  fakePdp.replySequence([
    { kind: "DECISION", effect: "DENY",
      reasonCode: "NO_REFUND_GRANT",
      policyVersion: "refund-v4", evaluatedAtMs: 1000 },
    { kind: "DECISION", effect: "PERMIT",
      reasonCode: "STALE_REPLICA",
      policyVersion: "refund-v3", evaluatedAtMs: 900 }
  ]);

  const response = await requestRefundAs("u17", "t1", "inv42");
  expect(response.status).toBe(403);
  expect(fakePdp.calls()).toBe(1);
  expect(await db.refundEffects("inv42")).toBe(0);
});
~~~

This is test pseudocode: the suite must implement `fakePdp`/`http`/`approvedPayload`/`db`; timeout cases must wait through the configured retry budget. Integration tests must use DB policy/tenant fixtures, simulate network faults, run concurrent requests, and verify **actual side effects**, not just HTTP status.

## 34. Practical Exercise: Never Retry into PERMIT

Assume the system:

~~~text
User u17:
  authenticated, tenant=t1
  lacks invoice.refund
  holds only invoice.readSummary(inv42)

Invoice inv42:
  tenant=t1, status=PAID, version=7
  amount=1,000,000 minor units

PDP replicas:
  A: rev102 (current), DENY refund for u17
  B: rev101 (stale), PERMIT refund for u17

Additional conditions:
  Approval refund at42 expired
  Service may have timeout/retry
  Payment gateway uses idempotency keys
~~~

**Questions:**

1. u17 submits a refund; PDP rev102 returns DENY. Should the client retry immediately until getting PERMIT?
2. If the PDP times out instead of returning DENY, what can the server do?
3. How does `INDETERMINATE` differ semantically from `DENY`?
4. Why must both outcomes prevent business side effects?
5. Is `NOT_APPLICABLE` treated as permission on internal APIs?
6. Can `STEP_UP_REQUIRED` be resolved by retrying the PDP?
7. If a PDP retry after a timeout returns DENY, how many more retries are needed?
8. If a retry after a timeout returns PERMIT from valid current policy/facts, may execution proceed?
9. Why must resource/approval/ACL be checked at execution time?
10. If two PDP replicas return different decisions, should you pick the first PERMIT?
11. Can cached PERMIT rev101 be used after rev102 revoked it?
12. If a cached DENY is stale after a new valid grant, may it simply be flipped to true?
13. When the circuit breaker is OPEN, may refunds proceed to "protect the SLO"?
14. What limits does a bounded retry require?
15. What does jitter help with, and what does it not help with?
16. Client gets 401 expired token and refreshes; can it automatically refund now?
17. What should a client do upon receiving 403 for missing refund permission?
18. Why is `Retry-After` not an approval?
19. u17 logs out and u18 logs in; may the old refund automatically run under u18?
20. Does a client-sent `invoiceId` prove object/tenant permission?
21. What is the danger of a query with `WHERE id=inv42` lacking a tenant guard?
22. If a SQL guarded UPDATE returns 0 rows, may it be retried without `WHERE version`?
23. May expired approval at42 be skipped to let a retry succeed?
24. Invoice version 7 changed to 8; may `expectedVersion` be updated automatically and retried?
25. Request #1 timed out after DB COMMIT; what is the risk of retrying the mutation with a new key?
26. How does an idempotency key differ from an authorization token?
27. Can the same key be reused with a different amount or tenant?
28. Payment gateway returns UNKNOWN; what should the client do?
29. A worker sees DENY on attempt 4; may it switch to service root?
30. May a DLQ replay skip checking approval expiry?
31. What kind of bug is a GraphQL/gRPC route lacking a PEP?
32. If a batch has inv42 DENIED, can inv41's PERMIT apply to inv42?
33. Is it safe for a 403 error to return the owner/tenant of t2's resource to u17@t1?
34. If audit sees PDP PERMIT yet DB transaction rolled back, what must be recorded?
35. Has a `202 QUEUED` operation finished authorization?
36. Why do stacked retries across gateway, SDK, and worker create security risk?
37. Is flipping feature flag `authzEnabled=false` during PDP downtime acceptable?
38. How should a faulty policy rollout be handled?
39. How does opening break-glass for emergencies differ from fallback allow?
40. Write the single invariant every attempt must uphold.

### Suggested Answers

1. **No**, DENY is the final decision for that attempt; never retry to find a permissive replica.
2. Bounded retry of **authorization evaluation** is allowed, still executing no side effects without PERMIT.
3. DENY = confirmed unauthorized; INDETERMINATE = undetermined due to error/missing facts.
4. Neither provides valid evidence permitting the action.
5. No, deny-by-default.
6. No; requires an authoritative MFA/approval workflow.
7. **Zero further retries** after DENY.
8. Only when current policy/facts, actor, tenant, object, approval, and guarded writes all pass.
9. Permissions or state may be revoked/changed during backoff.
10. No; require consistent revisions/rules and reject stale replicas.
11. No, if outside freshness/revocation contract.
12. No; must invalidate/re-evaluate, never flip decisions arbitrarily.
13. No; fail closed or controlled 503.
14. Max attempts, total/per-attempt deadlines, retry budgets, cancellation, rate limits.
15. Jitter dampens retry storms; it creates no permissions.
16. No; refresh only issues credentials, backend must re-authorize.
17. Stop/review permissions or initiate a new request/approval workflow.
18. It is a transport retry timing hint, not a policy decision.
19. Not automatically; the new user needs an explicit new action and fresh authorization.
20. No; ID is input; tenant/resource must be resolved from trusted DB.
21. BOLA / cross-tenant data access.
22. No; version/tenant/ACL are mandatory conditions.
23. No; expired approval requests/tokens must be rejected/reapproved.
24. Never blindly; reload, re-evaluate, and reapprove if needed.
25. Duplicate refund or duplicate external payout.
26. Idempotency identifies retries; it does not verify actor permissions.
27. No; keys must bind exact actor/tenant/action/fingerprint.
28. Reconcile provider transaction reference and idempotency; never blindly re-refund.
29. No; retries must never change subject/permissions.
30. No; expired grants never resurrect through queues.
31. Authorization bypass/BFLA, potentially object-level BOLA.
32. No; per-item authorization is mandatory.
33. No; leaks out-of-scope metadata/existence.
34. `authorizationDecision=PERMIT`, `enforcementOutcome=NOT_APPLIED/CONFLICT`.
35. No; the worker must still check permissions at execution or hold a defined committed authorization grant.
36. Retry amplification overloads the PDP and increases pressure to toggle unsafe bypasses.
37. No, if the flag turns missing permissions into PERMIT.
38. Pause/roll back to a PAP-approved policy, check revisions, test, never fail-open.
39. Break-glass is a separate scoped policy with actor/TTL/monitoring/approval, not a catch-all allow.
40. **Zero side effects without a fresh, valid PERMIT alongside all resource/transaction guards.**

## 35. Implementation Checklist: "Never Retry into a Permit"

### Decisions and Failure Semantics

- [ ] Distinguish `PERMIT`, `DENY`, `INDETERMINATE`, `NOT_APPLICABLE`, and `STEP_UP_REQUIRED`.
- [ ] Never use Boolean/default `true` on PDP exception/null/timeout.
- [ ] Any outcome other than valid PERMIT executes zero side effects.
- [ ] `DENY` is never auto-retried to fish for a PERMIT.
- [ ] Retry only `PDP/PIP transient errors` when governed by a classifier and budget.
- [ ] `NOT_APPLICABLE`/unknown actions default to DENY per policy.
- [ ] Explicit deny, SoD, and approvals cannot be mis-combined when dependencies fail.
- [ ] `POLICY_CONFLICT`/invalid context never falls back to a looser version.
- [ ] When permissions genuinely change, a fresh request authenticates/authorizes from scratch.

### Retries / Circuits / Transport

- [ ] Enforce max attempts, per-attempt timeout, total deadline, and cancellation.
- [ ] Exponential backoff + jitter and retry budgets prevent thundering herds.
- [ ] Never configure 401/403 as transient retryable codes.
- [ ] 409/412/428 preserve precondition/version checks.
- [ ] 429/503/504 are handled per contract, never treated as permits.
- [ ] OPEN/HALF_OPEN circuit breakers never return ALLOW to preserve availability.
- [ ] Gateways, SDKs, clients, and workers avoid uncontrolled stacked retries.
- [ ] Hedged PDP replicas enforce policy revision/consistency contracts; no first-PERMIT-wins.
- [ ] Feature flags/emergency modes never turn PEP/PDP into allow-all.
- [ ] Any break-glass mechanism is a separate policy with scope/actor/TTL/audit.

### Subject – Action – Resource – Context

- [ ] Actor/session/service identities are verified and unchanged across attempts.
- [ ] Never retry as `service:system` when user gets DENY/expired token.
- [ ] Token refresh never creates business permissions.
- [ ] Canonical command fingerprint, action, tenant, and resource remain consistent.
- [ ] Tenant/resource/ACLs come from trusted DB/PIP, never self-asserted inputs/headers.
- [ ] RBAC/ABAC/object/field/tenant permissions are rechecked at execution time.
- [ ] Approval tokens/quorums/SoD/expiry/consumption are verified in exact scope.
- [ ] Session expiry, role revocations, policy versions, and membership revisions are respected.
- [ ] Never reuse stale cached PERMITs or apply one resource's decision to another.
- [ ] Every REST/GraphQL/gRPC/worker/legacy/internal entry point has a PEP.

### Data Layer and Side Effects

- [ ] Queries enforce tenant/object/permission/field guards; never drop WHERE on retry.
- [ ] Mutations enforce state/version/approval conditions and check affectedRows.
- [ ] SQL UPDATE returning 0 rows results in CONFLICT/NOT_APPLIED, never relaxed guards.
- [ ] Token consumption and mutation share the same transaction when in the same DB.
- [ ] Transaction rollbacks never log APPLIED or falsely mark tokens consumed.
- [ ] Idempotency keys bind actor, tenant, action, resource, fingerprint, and approval.
- [ ] Post-commit HTTP timeouts use reconciliation/idempotent status lookups, never blind mutation retries.
- [ ] External payment/cloud/KMS operations maintain durable state and provider idempotency/reconciliation.
- [ ] Outbox/queue retries never produce duplicate business effects.
- [ ] Async workers verify producer, delegated actor/grant, tenant, fields, and approval at execution.
- [ ] DLQ replays and bulk/stream resumes never resurrect expired permissions.
- [ ] Batches enforce per-item policies and explicit all-or-nothing/partial-success semantics.

### Logging, Testing, and Operations

- [ ] Public errors never leak owner, tenant, policy graph, or out-of-scope data.
- [ ] Audits separate `decision`, `retry attempts`, `dependency errors`, and `enforcement outcome`.
- [ ] Never log raw tokens, secrets/PII, approval artifacts, or export payloads.
- [ ] Monitor PDP timeouts, DENY-after-retry, stale replicas, and cached grants post-revocation.
- [ ] Alert on retry storms, OPEN circuits, actor/action/tenant drift, and permission bypasses.
- [ ] Unit tests verify classifier: terminal DENY, retryable timeouts, terminal policy conflicts.
- [ ] Integration tests fault-inject PDP/PIP timeouts, malformed/partial responses, and 503/429/401/403.
- [ ] Negative tests cover cross-tenant retries, stale approvals, wrong audience, and object-level DENY.
- [ ] Concurrency tests verify two simultaneous retries, idempotency, affectedRows, DB rollbacks, and provider UNKNOWN.
- [ ] Tests verify actual DB/outbox/payment side effects equal 0 on DENY/INDETERMINATE.
- [ ] Tests verify direct gateway bypass, GraphQL/gRPC, queue jobs, cache invalidation, and policy rollouts.
- [ ] Incident runbooks never suggest `allowOnError` or disabling authorization to reduce downtime.

**Key Takeaway:** **Retries may only re-attempt a processing step per policy; they must never become a source of authority.** A grounded `DENY` must stop; `INDETERMINATE`, timeouts, null responses, stale caches, and circuit-breaker failures must **fail closed**. Even if re-evaluation after a transient fault returns a **fresh, valid PERMIT**, the server must still verify **subject – action – resource – context**, tenant/object/approval/version, and side effects under the transaction/idempotency contract. **Never turn authorization errors or data conflicts into success by increasing retry counts, swapping actors, or relaxing permission guards.**
