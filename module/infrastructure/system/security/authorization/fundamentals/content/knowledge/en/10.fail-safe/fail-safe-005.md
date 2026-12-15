# Handling PDP Unavailable: Protecting Data When the Authorization Decision System Is Down

An API receives a request to approve an invoice. The caller is logged in and the invoice exists, yet the **Policy Decision Point (PDP)** times out, so the API does not know whether this user has sufficient permissions. If the API skips the check to keep serving requests, an infrastructure failure becomes unauthorized access. Conversely, if every PDP error returns "permission denied," operations will struggle to spot outages and users receive misleading messages.

In authorization, **PDP unavailable** describes situations where the decision component cannot supply a **trustworthy, timely decision**. The foundational safeguard is **only execute sensitive operations after the PEP has received a valid Permit**. When a Permit cannot be established, the system **does not execute** the operation; depending on the cause, it may return a temporary error, evaluate an approved local policy snapshot, or switch to a pre-designed restricted operating mode.

This lesson belongs to the **Fail-safe** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. Its contents connect directly to **subject – action – resource – context**, RBAC, ABAC, object/tenant-level permissions, server-side enforcement, policy management, and access auditing.

## 1. Learning Objectives

After this lesson, you can:

1. Identify forms of PDP unavailability: timeouts, network errors, overload, crashes, invalid policy versions, and dependency failures.
2. Distinguish **policy Deny**, **NotApplicable**, **Indeterminate**, and **no PDP response**.
3. Design **fail closed** behavior at the PEP without conflating system failures with revoked user permissions.
4. Choose and bound availability mechanisms: timeouts, controlled retries, circuit breakers, PDP replicas, local evaluation, and last-known-good policies.
5. Assess risks of using cached Permit results when roles, memberships, owners, resource states, or policies change.
6. Implement API handling so sensitive data is never read/returned and side effects never occur without a valid Permit.
7. Design audits, metrics, alerts, and fault tests proving **security holds when the PDP is unavailable**.

## 2. How Do PDP, PEP, PAP, and PIP Collaborate?

| Component | Responsibility in authorization | During a failure |
|---|---|---|
| **PEP — Policy Enforcement Point** | At the API/service, requests decisions and enforces Permit/Deny | Must block operations lacking a trustworthy Permit |
| **PDP — Policy Decision Point** | Evaluates policies for subject, action, resource, and context | May time out, stop responding, or return Indeterminate |
| **PAP — Policy Administration Point** | Manages, reviews, and publishes policies and versions | May fail to supply new versions; PDP needs safe version handling |
| **PIP — Policy Information Point** | Supplies roles, memberships, owners, tenants, status, or other attributes | If critical attributes cannot be fetched, PDP must not guess Permit |

In small systems, the PDP may be an in-process policy function; in large systems, a dedicated service. **PDP unavailable** therefore goes beyond "an HTTP service lost connectivity." It can also mean policy load failures, result decoding errors, attribute source outages, or missing decision deadlines.

Example **invoice:approve** request:

- **Subject:** User U-17 in tenant T-ALPHA, holding role Approver.
- **Action:** invoice:approve.
- **Resource:** Invoice I-500, tenant T-ALPHA, status pending, creatorId=U-29.
- **Context:** Production environment, server-verified active tenant, timestamp, and policy version.
- **Rule:** Only an approver in the same tenant may approve a pending invoice they did not create themselves.

The PEP may hold complete authentication details for the user, yet still not know whether final policy permits the action. **A valid principal does not replace an authorization decision.**

## 3. Distinguishing "Deny" from "Unable to Decide"

To handle failures properly, separate business denials, authentication failures, and policy component states.

| Outcome | Meaning | What must PEP do? | Common HTTP response |
|---|---|---|---|
| **Authentication failed** | No trusted identity on login-required API | Do not proceed with protected operation | 401 with appropriate auth challenge |
| **Permit** | PDP returned a valid allow decision for current request | Proceed within permitted scope | 2xx or corresponding business result |
| **Deny** | Policy applies and rejects the action | Block operation | 403; sometimes 404 to hide resource existence |
| **NotApplicable** | No applicable rule or matching grant in evaluated scope | Do not treat as Permit; combine per policy then default deny | Usually 403 after final evaluation |
| **Indeterminate** | Cannot evaluate with certainty due to missing attributes, policy error, or dependency failure | Do not execute; log incident | May be 503/500 depending on error source |
| **No PDP response** | Timeout, network error, crash, or connection refused | Infer neither Permit nor Deny; block effects | Usually 503, or error code matching API contract |

Both **valid Deny** and **unavailable** prevent execution, yet carry different operational meanings. If the PDP returns Deny because the user lacks permission, the API may return 403. If the PDP cannot check, returning 503 with a generic error code like **AUTHORIZATION_UNAVAILABLE** helps clients and operations recognize a temporary outage. Not every connection failure should return 403.

Terminology note: some policy engines use **Permit, Deny, NotApplicable, Indeterminate** under a multi-state model; others return only a boolean. Naming matters less than **final decision semantics** and the PEP disallowing execution without a valid Permit.

### 3.1. Do Not Log Timeouts as Policy-Origin Denials

If every timeout is logged as **Deny: INSUFFICIENT_PERMISSION**, metrics will mislead administrators into thinking users lack permissions. Record accurately:

- **Decision outcome:** No valid Permit.
- **Failure class:** PDP_TIMEOUT or PDP_UNAVAILABLE.
- **Response:** Refuse execution and return an appropriate temporary error.
- **Audit:** Link to request, actor, action, and the attempted policy/endpoint.

This distinction does not weaken policy: the request remains blocked while incident diagnosis stays accurate.

## 4. Fail Closed and Fail Open: Practical Meaning

**Fail closed** in authorization means: **when the request cannot be proven authorized, the PEP does not let the protected action happen**. This applies when the PDP is unavailable, no valid policy exists, critical attributes are missing, or result verification fails.

**Fail open** means letting requests continue despite an incomplete authorization step. This poses high risk because attackers can exploit outages or trigger failures to bypass permissions.

~~~mermaid
flowchart TD
    A["Request hits API"] --> B["AuthN and trusted principal"]
    B --> C["PEP calls PDP with deadline"]
    C --> D{"Result valid?"}
    D -- "Permit" --> E["Execute action within verified scope"]
    D -- "Deny" --> F["Do not execute, denial response"]
    D -- "NotApplicable" --> G["No grant: default deny"]
    D -- "Indeterminate" --> H["Do not execute, log policy error"]
    D -- "Timeout / unavailable" --> I["Do not execute, temporary error response"]
~~~

**Key invariant:**

> **Enforce(request) may proceed only when AuthorizationDecision(request) = valid Permit.**

Lacking a valid Permit does not force returning the same status code every time. You can return 403, 404, or 503 depending on failure source and API contract, but **never read/return sensitive data or mutate records**.

### 4.1. Can Any Actions Still Work When the PDP Fails?

Yes, if they were **pre-designed not to depend on authorization decisions from the failing PDP**. Examples:

- A **healthz** endpoint returning only non-sensitive operational info.
- Documentation or guide pages explicitly made public under deployed default policy.
- Purely local computations accessing no protected resources.
- A restricted read flow driven by an **independently evaluated, vetted local policy**, if the organization accepts that mode's risk.

This is pre-outage endpoint protection classification, not an ad-hoc "PDP is down so let everyone browse temporarily." For endpoints requiring dynamic AuthZ by user, tenant, or owner, never turn them into public endpoints on the fly.

### 4.2. Availability Is Also a Goal, Within Limits

Fail closed can disrupt legitimate functionality. Therefore design a **sufficiently available PDP** and pre-planned backups. Balancing availability should never mean returning Permit for every request when the PDP errors.

For specialized systems needing emergency handling, a pre-approved **break-glass** or **emergency policy** may exist with separate identity, narrow scope, expiration, extra authentication, and audit. This is a **well-defined authorization path**, not "fail open." Never activate it on timeout errors without verifying the subject and applicability conditions.

## 5. Causes of PDP Unavailability

| Cause category | Observable symptoms | Appropriate measures |
|---|---|---|
| **Network/connection** | Connection refused, DNS errors, TLS handshake failures | Secure connectivity, reliable service discovery, cross-zone replicas where appropriate |
| **Latency and timeouts** | Decisions fail to arrive before API deadline | Tight deadlines, policy/PIP optimization, time-budget auditing |
| **Overload** | Long request queues, 429/503, CPU spikes | Rate limiting, bulkheads, autoscaling, circuit breakers |
| **PDP process crash/restart** | Liveness/readiness failures, container restarts | Independent replicas, safe rolling updates |
| **Corrupted policy bundle** | Unable to parse/verify new version | Do not activate broken artifact, retain valid verified version per design |
| **PIP dependency failure** | PDP cannot fetch role/owner/membership | Return Indeterminate or equivalent error; do not guess permissions |
| **PEP–PDP authentication failure** | Expired mTLS/certificates, wrong token audience | Check rotation, trust, identity, and PDP call permissions |
| **Environment misconfiguration** | PEP points to staging PDP, policy version mismatch, missing tenant context | Validate configuration, version drift, and canaries |
| **Malformed response data** | Missing decision/effect, invalid version | Treat as no trustworthy Permit; block |
| **Incompatible deployment** | PEP/PDP use mismatched schemas | Version API contracts, compatibility testing, rollbacks |

Availability of the **PDP endpoint** is only part of the picture. If the PDP returns HTTP 200 yet uses an invalid policy, lacks mandatory attributes, or answers for the wrong resource, the PEP must still not treat it as Permit.

## 6. Response Policy by Request Type

Example with an invoicing app:

| Request | PDP unavailable | Safe behavior |
|---|---|---|
| GET user's invoice details | Cannot check object-level/tenant access | Do not return content; return temporary error |
| PATCH invoice amount | No write decision | Do not UPDATE |
| POST approve invoice | Cannot verify role/SoD/status | Do not approve, do not enqueue job |
| GET /invoices list | Cannot determine each viewable item | Do not query everything and return it |
| POST /invoices/export | Cannot verify export/job scope | Do not generate files containing unauthorized data |
| GET public info with clear local policy | Independent of PDP upfront | May serve under fixed public policy |
| Internal workload API | Valid service token without AuthZ | Do not equate machine-to-machine authN with Permit |
| Job queued before outage | Uncertain if permission still valid at runtime | Apply job authorization contract; may defer and retry with limits |

The difference between **read** and **write** can affect backup planning: reads might use snapshots evaluated under explicit policies, while sensitive writes typically require current state checks before updating. Still, **reads can leak data**, so there is no universal rule that "GETs may fail open."

## 7. Designing Timeouts, Retries, and Circuit Breakers

The PEP must avoid waiting indefinitely on the PDP. Requests holding resources too long trigger cascading overload and raise failure rates across the service.

### 7.1. Bounded Deadlines

Set decision deadlines from the API's latency budget and operational targets. Illustrative example: an endpoint with a 500 ms SLO might allocate **150 ms** to the permission check, then block if no decision arrives. That is just a sample number; real limits must reflect measured network, PDP, and PIP latencies.

Setting a promise timeout in the PEP alone may not cancel PDP work. When libraries support it, **propagate AbortSignal/cancellation/deadlines down to the HTTP client** to stop wasted work from consuming resources.

### 7.2. Retries Must Be Bounded

Retries help with transient errors, yet can spark a **retry storm** when many requests retry simultaneously and worsen PDP overload.

A sensible strategy:

- Retry only likely transient errors, such as brief disconnects or 503s.
- Total retry time must fit **within the overall deadline**.
- Use small backoff with jitter where suitable; cap attempts and in-flight requests.
- Never auto-retry application writes when idempotency is unclear; a PDP query checks permission, whereas business writes are a separate operation.
- Never retry just to "find another PDP that might return Permit" and pick the favorable answer if PDPs hold different policies.

**A valid Deny is no reason to retry.** Retrying a Deny until hitting a different policy version or instance returning Allow breaks permission rules.

### 7.3. Circuit Breakers and Bulkheads

When timeout/error rates exceed a threshold, a **circuit breaker** stops the PEP from sending thousands of doomed requests. While open, the PEP returns controlled errors or applies an **approved fallback policy**, never generating Permit on its own.

**Bulkheads** isolate resource budgets for PDP calls so requests waiting on policy do not exhaust the entire API's connection/thread pools. Quotas and concurrency caps keep one broken dependency from taking down everything else.

~~~mermaid
flowchart LR
    C["Client"] --> P["PEP / API"]
    P --> L{"Circuit breaker?"}
    L -- "Closed / half-open" --> D["PDP pool with deadline"]
    L -- "Open" --> X["No Permit: temporary response"]
    D --> Y{"Valid decision?"}
    Y -- "Permit" --> A["Execute action"]
    Y -- "Deny" --> B["Deny"]
    Y -- "Error / timeout" --> X
~~~

**Half-open** should send only a small probe volume; never grant access while path health remains uncertain. Final decisions must still rely on a verified Permit.

## 8. TypeScript Example: Fail Closed on PDP Timeout

Suppose `requireAuthentication` middleware has verified the user and tenant membership, creating `req.principal` from a trusted source. The backend exposes an invoice-approval endpoint that must check `invoice:approve` on the specific invoice. The snippet below illustrates handling a **remote PDP** with timeouts; query, audit, `policyClient`, and conditional update functions are interfaces the real system must implement.

~~~ts
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type Principal = {
  id: string;
  tenantId: string; // Membership verified by server
  permissions: ReadonlySet<string>;
};

type InvoiceMetadata = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "pending" | "approved" | "paid";
  version: number;
};

type PdpDecision = {
  effect: Effect;
  policyVersion: string;
  requestId: string;
};

const acceptedEffects: readonly Effect[] = [
  "Permit",
  "Deny",
  "NotApplicable",
  "Indeterminate",
];

function isDecision(value: unknown): value is PdpDecision {
  if (!value || typeof value !== "object") return false;
  const d = value as Partial<PdpDecision>;
  return (
    acceptedEffects.includes(d.effect as Effect) &&
    typeof d.policyVersion === "string" &&
    d.policyVersion.length > 0 &&
    typeof d.requestId === "string" &&
    d.requestId.length > 0
  );
}

async function checkWithDeadline(
  subject: Principal,
  invoice: InvoiceMetadata,
  requestId: string
): Promise<PdpDecision> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 150);

  try {
    // policyClient is configured with TLS/mTLS or trusted auth mechanism.
    const response: unknown = await policyClient.decide(
      {
        subject: {
          id: subject.id,
          tenantId: subject.tenantId,
        },
        action: "invoice:approve",
        resource: invoice,
        context: { requestId, environment: "production" },
      },
      { signal: controller.signal }
    );

    // Reject decisions not bound to this exact check.
    if (!isDecision(response) || response.requestId !== requestId) {
      throw new Error("INVALID_PDP_RESPONSE");
    }
    return response;
  } finally {
    clearTimeout(timeout);
  }
}

app.post(
  "/api/invoices/:id/approve",
  requireAuthentication,
  async (req, res) => {
    const subject = req.principal as Principal;
    const requestId = req.requestId as string;

    // Fetch only needed metadata within principal's tenant.
    // Never disclose invoice or run UPDATE before receiving Permit.
    const invoice = await invoices.findMetadataByIdAndTenant(
      req.params.id,
      subject.tenantId
    );
    if (!invoice) return res.sendStatus(404);

    let decision: PdpDecision;
    try {
      decision = await checkWithDeadline(subject, invoice, requestId);
    } catch (error) {
      await auditSafely({
        requestId, actorId: subject.id, action: "invoice:approve",
        resourceId: invoice.id, outcome: "UNAVAILABLE",
        reason: "PDP_UNAVAILABLE_OR_INVALID",
      });

      // Never infer Permit from session, role, or PDP failure.
      return res.status(503).json({
        code: "AUTHORIZATION_TEMPORARILY_UNAVAILABLE",
      });
    }

    await auditSafely({
      requestId, actorId: subject.id, action: "invoice:approve",
      resourceId: invoice.id, outcome: decision.effect,
      policyVersion: decision.policyVersion,
    });

    if (decision.effect === "Deny" ||
        decision.effect === "NotApplicable") {
      return res.status(403).json({ code: "ACCESS_DENIED" });
    }

    if (decision.effect !== "Permit") {
      return res.status(503).json({
        code: "AUTHORIZATION_TEMPORARILY_UNAVAILABLE",
      });
    }

    // Permit is bound to the evaluated metadata.
    // Conditional UPDATE avoids double approval, wrong tenant, or stale data.
    const updated = await invoices.approveIfVersionAndStatusMatch({
      invoiceId: invoice.id,
      tenantId: subject.tenantId,
      expectedVersion: invoice.version,
      expectedStatus: "pending",
      actorId: subject.id,
    });
    if (!updated) {
      return res.status(409).json({ code: "INVOICE_STATE_CHANGED" });
    }
    return res.status(200).json({ id: invoice.id, status: "approved" });
  }
);
~~~

**Limitations to keep clear:** This is an illustration, not a complete production system. It assumes `policyClient` returns results from an authenticated PDP; in production, ensure the **response binds to the exact subject/action/resource/request**, the policy version meets validity requirements, and all PDP obligations/constraints are enforced. Middleware must construct a trusted principal; repositories and conditional updates must guard tenant/owner/status.

In the example, `auditSafely` writes audit records without leaking secrets. Systems requiring mandatory audit must define **behavior on audit failure**; if operations cannot run without auditing, audit writes belong inside the transaction or equivalent mechanism.

The code also assumes **`invoice.metadata` suffices for the PDP decision** and subsequent state changes are caught by conditional checks. For dynamic permissions based on relationships/memberships revocable between decision and write, the system needs a permission-versioning strategy or write-time re-check; checking invoice version alone does not address all permission mutations.

### 8.1. Why Never Write `catch { return allow }`?

~~~ts
// WRONG: PDP failure becomes access.
async function canApprove(request: unknown) {
  try {
    return (await policyClient.decide(request)).effect === "Permit";
  } catch {
    return true; // Fail open
  }
}
~~~

Network failures, timeouts, or PIP outages can be triggered right when a caller attempts to bypass controls. Improper handling turns an operational incident into an authorization bypass.

### 8.2. When to Return 503 Instead of 403?

If the PDP returned **Deny**: 403 (or 404 per existence-hiding policy) conveys the caller is unauthorized. If the PDP **failed to produce a trustworthy decision**: 503 conveys a temporary dependency failure. Use generic error codes and avoid disclosing out-of-scope resource details.

Clients may be instructed to perform bounded retries after 503. However, for writes, **idempotency keys** or duplicate-handling rules must be defined, since a 503 from another layer can sometimes happen after work has started. In the example's authz path, the PEP blocks before updating, yet never assume every API 503 guarantees zero side effects.

## 9. Last-Known-Good Policies vs. Cached Decisions

Two mechanisms are often discussed when the PDP is hard to reach, carrying different risks:

| Mechanism | What is retained | Safer usage |
|---|---|---|
| **Last-known-good policy** | Signed or verified ruleset/bundle previously approved | Run a **local PDP** against current attributes, within defined version and age limits |
| **Cached Permit decision** | Prior allow outcome for an old request | Reuse only when policy, principal, action, resource, context, and validity still satisfy cache contract |
| **Cached Deny decision** | Prior denial outcome | May reject users whose rights were just granted; needs TTL/invalidation |
| **Hardcoded PEP fallback rule** | Vetted minimum safeguard policy | Use only for actions and contexts where the rule has enough facts to decide safely |

**Last-known-good policy is not synonymous with cached Permit.** A local policy bundle can still evaluate **new subjects and current resources** if current PIP/attributes are available. A cached Permit only reflects one past check and can go stale rapidly.

### 9.1. Conditions for Using Local Policies

Fall back to a local policy only if:

1. Policy bundle is **approved, integrity-verified, and schema-compatible**.
2. Explicit **maximum age/minimum version** and rules for emergency revocation policies exist.
3. Local PDP has **fresh, trustworthy attributes** to evaluate RBAC/ABAC/object-level/tenant rules.
4. PEP accepts Permit from the local evaluator only when **the system contract allows** fallback.
5. Audit explicitly records **local policy version**, degraded status, and attribute source.
6. When local policy is too stale or critical facts are missing, requests remain blocked.

For example: a public-read rule bundled with the app may continue working when the remote PDP fails. Conversely, using a three-day-old policy to allow Admin role changes or full invoice exports can violate immediate revocation requirements.

### 9.2. Decision Caches Must Bind to Full Context

Caching solely by path **/invoices/500** could hand U-29's prior Permit to U-17. The cache key should include at least:

- Subject/workload identity and relevant permission scope;
- Action;
- Resource ID, resource type, and tenant;
- Critical attributes like owner, status, classification;
- Affecting context such as active tenant, expiration, and assurance;
- Policy version and membership/relationship validity epoch if used.

Even with a complete cache key, permissions, ownership, sharing, or resource states can still change. Hence use **short TTLs, invalidation, revocation events**, or avoid caching Permits on high-risk actions. No single TTL is universally safe for every system.

### 9.3. Never Only Check Token Expiration

A valid JWT establishes identity under issuance conditions, yet permissions or memberships can be revoked before the token expires. When the PDP is unavailable, never conclude **"token is valid so the user must still have permission."** Revocation latency policies must be explicitly designed, especially for admin privileges, tenant memberships, and sensitive data.

## 10. Improving PDP Availability Through Architecture

Staying fail closed prevents bypasses, yet we also want to reduce the likelihood of lacking Permits due to infrastructure faults.

### 10.1. Replicas and Multi-Region

Running multiple PDP replicas across independent failure domains reduces downtime from crashes or rolling deployments. Load balancers should route only to instances **ready to evaluate with valid policies**. Readiness checks should verify policy loading and critical PIP dependencies, not merely that the process is alive.

With multi-region, define **policy consistency** requirements: two regions running different versions can yield different answers. It is especially dangerous if one region still evaluates an older Permit while another just received an explicit Deny protecting data.

### 10.2. Sidecar or Embedded PDPs

One pattern runs the PDP alongside the application or embeds the decision engine in-process, removing per-request network calls to a central PDP. In return, you need:

- Integrity-checked policy bundle distribution;
- Timely updates/revocations for policies and attributes;
- Per-pod/process version monitoring;
- Controls for corrupted or unloaded policies;
- Tests ensuring identical semantics to the central PDP service.

If current owner/status/membership data is missing, a local PDP can still return **Indeterminate**. Localizing the engine does not eliminate all failure sources.

### 10.3. Configuring by Action Risk Level

| Action category | Example | Candidate backup strategy |
|---|---|---|
| Well-defined public | GET non-sensitive public docs | Run independent local rules without needing remote PDP |
| Reading private data | GET private profile/invoice | Require current Permit, or local evaluation under tight contract |
| Mutating business data | UPDATE invoice, DELETE document | Never execute without Permit and state preconditions |
| Administrative privileges | Grant admin, edit policy, change tenant membership | Prioritize live authority, restrict caching and fallbacks |
| Background jobs | Sensitive data export or payment | Hold job pending, enforce deadlines/idempotency and valid delegation |

Which strategy fits depends on the threat model and revocation window. **Read risks** can sometimes outweigh writes, such as returning medical records or secret keys.

## 11. PIP Unavailability, Policy Drift, and Revoked Permissions

Even while the PDP endpoint stays up, it may fail to decide if critical attribute data is missing or stale.

Example: a rule requires **user is a project member at access time**. The membership PIP fails; the PDP might see an Editor role from the token, yet not know whether the user still belongs to the project.

**Safe behavior:** return Indeterminate or an equivalent error; PEP disallows. Never infer current membership from past Editor roles.

### 11.1. Distinguishing Stale Data Types

| Attribute | Risk when stale | Handling |
|---|---|---|
| Permission/role | User keeps using revoked rights | TTL/invalidation and trusted source of truth |
| Tenant membership | Cross-tenant access after removal | Do not trust old claims indefinitely |
| Resource owner | User reads document whose owner changed | Verify against current object |
| Resource status | Allows editing locked/approved data | Check at write point, transaction, or condition |
| Policy version | New Deny not yet active on one PDP | Monitor drift, prioritize rollouts |
| Delegated job authority | Worker runs job no longer permitted | Cancellation/re-check delegation mechanism |

### 11.2. When Permissions Change During a PDP Outage

Suppose U-17 is removed from T-ALPHA, yet a local PDP holds an older policy and cached Permit for U-17. Cached access may no longer be valid. Especially for emergency changes, the system needs a scoped **revoke/kill switch** updating caches and PEPs/PDPs.

If revocation SLAs cannot be satisfied, the safe option for sensitive data is **not using cached Permits**.

## 12. Handling Long-Running Tasks, Queues, and Concurrent Changes

A job may be created while the PDP is healthy and start executing after the PDP disconnects. If the job stores only self-asserted `userId` and `tenantId`, the worker could process data beyond authority.

Safe design must distinguish:

1. **Who created the job?** Did the server authenticate the user and check create/export/approve?
2. **What is the job allowed to do?** Store permitted scope, target IDs, and tenant from trusted sources.
3. **Who executes the job?** Distinct workload identity, scoped to the task.
4. **When to re-check?** Per validity policy, re-authorization may be needed at job start or when rights/attributes change.
5. **If PDP is unavailable?** Job can enter **pending_authz** or **retryable_failure**, never processing unauthorized data.
6. **Are retries safe?** Use idempotency and job state to prevent duplicate execution upon recovery.

~~~mermaid
flowchart TD
    A["Job arrives at worker"] --> B["Authenticate workload and read job"]
    B --> C["Verify job, tenant, and delegation"]
    C --> D{"Valid Permit?"}
    D -- "Yes" --> E["Conditionally reserve job"]
    E --> F["Execute within job scope"]
    D -- "Deny" --> G["Reject/cancel job per policy"]
    D -- "PDP unavailable" --> H["Defer, bounded retry, create no side effects"]
~~~

For writes, avoid **TOCTOU** (time-of-check/time-of-use): resource state can change between PDP reading metadata and UPDATE. Use transactions or conditional update statements for essential attributes, and a live-permission strategy for mutable roles/memberships.

Never retry an entire business action simply because a permission check failed if a previous attempt might have produced side effects. State, idempotency keys, and logs must distinguish **not executed**, **executed**, and **outcome uncertain**.

## 13. Auditing, Observability, and Incident Response

When the PDP is unavailable, logging only "403" masks infrastructure errors. A minimal audit record should clarify:

| Field | Example | Purpose |
|---|---|---|
| principalId / actorType | U-17 / user | Authenticated subject |
| action | invoice:approve | Controlled operation |
| resourceType / resourceId | Invoice / I-500 | Target resource, when safe to log |
| tenantId | T-ALPHA | Verified tenant scope |
| enforcementOutcome | BLOCKED | Whether PEP executed |
| policyOutcome | UNAVAILABLE | What PDP returned, if anything |
| failureReason | PDP_TIMEOUT | Incident classification |
| policyVersion | v13 or unknown | Version used if known |
| fallbackMode | NONE / LOCAL_POLICY | Actual decision path |
| latencyMs, requestId | 151 / req-42c | Trace correlation |

Example audit record:

~~~json
{
  "principalId": "U-17",
  "action": "invoice:approve",
  "resourceType": "Invoice",
  "resourceId": "I-500",
  "tenantId": "T-ALPHA",
  "enforcementOutcome": "BLOCKED",
  "policyOutcome": "UNAVAILABLE",
  "failureReason": "PDP_TIMEOUT",
  "fallbackMode": "NONE",
  "requestId": "req-42c"
}
~~~

Protect logs: never log access tokens, private keys, cookies, passwords, or sensitive data beyond audit needs. If the resource must not be disclosed, keep caller responses generic; internal audits may store necessary references under appropriate read permissions.

### 13.1. Metrics and Alerts to Monitor

- **PDP availability** and success/error/timeout rates.
- P50/P95/P99 **authorization decision latency**.
- Requests **blocked due to unavailable**, broken down by action/endpoint and observable tenant dimensions.
- Count of **Indeterminate** cases from attribute or policy errors.
- Circuit breaker state, retry rate, and queued request depth.
- **Policy version drift** between active PAP and loaded PDPs.
- Policy bundle age and out-of-bounds cached Permit counts.
- Rates of `pending_authz` jobs, retries, and backlogs.
- Requests returning 503 from AuthZ and recovery rate.

Never mix **policy Deny** metrics with **blocked due to unavailable**. Rising Denies may signal ID probing or new policies; rising unavailabilities typically require dependency troubleshooting.

### 13.2. Suggested Incident Response Procedure

1. Verify the PEP is still **blocking all requests lacking a Permit**.
2. Inspect network, TLS, internal tokens, readiness, and PDP/PIP latencies.
3. Verify policy artifacts/loaded versions are valid and replicas are synced.
4. Curb retry storms; tune circuit breakers and capacity per runbook.
5. When using an approved fallback, verify TTL, scope, and policy version; never turn on overly broad temporary access.
6. Restore the PDP and inspect audits, access anomalies, job backlogs, and persisted data.
7. Run a post-incident review, add fault test cases, and strengthen redundancy.

## 14. Common Mistakes

### Mistake A: Returning Permit on Caught Error

~~~ts
// WRONG: Cannot reach PDP, so let it pass.
try {
  return await pdp.check(request);
} catch {
  return { effect: "Permit" };
}
~~~

This allows network or PIP glitches to become policy bypasses.

### Mistake B: Trusting Roles Inside Tokens as Sufficient

Authenticated tokens may carry role claims, yet the resource belongs to another tenant or the user's permission was revoked. PDP unavailability does not erase object-level and tenant boundaries. Never treat a token as a Permit without applicable policy.

### Mistake C: Serving Another User's Cached Permit

Caching solely by **method + URL** can hand U-29's Permit to U-17. Bind keys fully to subject, action, resource, tenant, attributes, and version; better yet, avoid caching sensitive Permits when revocation cannot be managed.

### Mistake D: Using Local Policies Without Age Limits

A newly published rule forbidding cross-tenant admins gets bypassed if last month's local snapshot still allows it. Fallbacks must enforce **max version/age limits and emergency revocation**.

### Mistake E: Letting All GETs Pass When PDP Fails

GET requests can return personal profiles, invoices, confidential documents, or collections containing cross-tenant data. HTTP methods do not decide whether a request needs AuthZ.

### Mistake F: Retrying Denies Until Hitting a Permit

One PDP replica runs v13 Deny while an older replica runs v12 Permit. Picking the favorable result is a policy-consistency flaw. Fix drift instead of "hunting" for Permits.

### Mistake G: Open Circuit Breaker Drops Authorization

A circuit breaker stops network calls; it does not replace permission decisions. When open, block the action or use a separately approved fallback policy.

### Mistake H: API Returns 503 After Already Running UPDATE

Authorization must happen before side effects. Multi-step flows need transactions, idempotency, and clear status when jobs or DB updates have started.

### Mistake I: Assuming Database RLS Automatically Replaces PDP

DB/RLS permissions are a vital defense layer, yet may not check business rules like "no self-approval of invoices" or contextual object permissions. Never assume DB SELECT/UPDATE rights equal a full business Permit.

### Mistake J: Logging Every PDP Error as ACCESS_DENIED

Operations may mistake an outage for users lacking roles. Classify **Deny**, **NotApplicable**, **Indeterminate**, and **Timeout/Unavailable**, with appropriate responses and audits.

## 15. PDP Unavailable Test Matrix

Suppose the app has tenants **T-ALPHA** and **T-BETA**, user U-17 is allowed to read their own invoices and approve assigned invoices; the API uses a remote PDP alongside pre-classified public features.

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Missing or invalid token, PDP healthy | 401 and no sensitive operation invoked |
| 2 | PDP returns valid Permit for authorized invoice | Executes exact action and tenant |
| 3 | PDP returns Deny per policy | 403/404 per contract; no side effects |
| 4 | PDP returns NotApplicable, no other grant | Default deny at PEP |
| 5 | PDP returns Indeterminate due to missing ownerId | Does not execute, logs error |
| 6 | PDP times out at invoice approval | No UPDATE/enqueue; appropriate error response |
| 7 | PDP connection refused or TLS error | No Permit; dependency alert |
| 8 | PDP returns HTTP 200 but body lacks effect | Not treated as Permit |
| 9 | PDP returns decision for different resource/subject | Block; check correlation/binding |
| 10 | PDP reports Permit with expired mandatory policy version | Block or fall back per allowed policy version |
| 11 | PDP replica-1 Denies while replica-2 Permits due to drift | Do not pick favorable one; detect drift |
| 12 | 1000 concurrent timeouts | Circuit breaker/bulkhead keeps stability, never fails open |
| 13 | Retries exceed API deadline | Bounded; does not hang indefinitely |
| 14 | Valid policy Deny rule | Never auto-retried to get Allow |
| 15 | Invoice list API while PDP unavailable | Does not return entire collection |
| 16 | Export job cannot verify scope | Does not create unauthorized data file |
| 17 | Worker holds valid workload token without PDP | Does not grant arbitrary access |
| 18 | Public endpoint with pre-designed local policy | Keeps serving without exposing sensitive resources |
| 19 | Verified, valid local bundle | May evaluate within approved fallback scope |
| 20 | Local bundle lacks valid signature/hash | Not loaded, no Permit issued |
| 21 | Local bundle expired or version revoked | Never used as basis for Permit |
| 22 | Cached Permit for U-17 attempted for U-29 | Not reused out of scope |
| 23 | U-17 just removed from tenant while cached Permit remains | Cache not used past revocation validity policy |
| 24 | Owner/status changed during PDP outage | No write based on stale metadata |
| 25 | PIP unable to return membership though PDP is alive | Indeterminate or blocked per contract |
| 26 | Audit service fails in mandatory-audit flow | Follows published safe-audit policy |
| 27 | User retries POST after 503 | Idempotency prevents duplicate execution |
| 28 | PDP recovers after outage | Jobs resume with permissions re-checked when required |
| 29 | PDP/PIP recovers with policy version differing from active PAP | Monitor and resolve drift |
| 30 | Request blocked due to PDP timeout | Audit shows UNAVAILABLE, requestId, and zero side effects |
| 31 | SQL/RLS blocks cross-tenant while PDP fails | DB layer still limits data; PEP keeps blocking without Permit |
| 32 | Frontend hides approve button during outage | API still enforces fail closed when called directly |

Tests must observe **PEP decisions, status codes, payloads, database state, job queues, export files, and audit logs**. An API returning 503 after creating a file or mutating an invoice **FAILS**.

### 15.1. Controlled Fault Injection

In an isolated test environment, inject faults using a mock/stub PDP:

~~~text
Scenario                       PDP stub response             Expected PEP
healthy_permit                 Permit + valid version        Continue
healthy_deny                   Deny + valid version          Block, 403/404
no_applicable_rule             NotApplicable                 Block
missing_attribute              Indeterminate                 Block, error path
network_timeout                never respond before deadline Block, 503
connection_refused             transport error               Block, 503
invalid_decision               malformed payload             Block, 503/500
stale_local_bundle             outdated policy version       Block
cross_tenant_cached_allow      Permit for another principal  Block
~~~

Create a mock checking **"how many times was `performSensitiveAction` called?"**. For every case except a valid Permit, the count must equal **0**. Tests must also simulate permission/tenant mutations during outages.

## 16. Case Study Exercise

A SaaS platform uses a remote PDP for **GET /documents/:id**, **POST /documents/:id/share**, and **POST /reports/export**. After an upgrade, the PDP fails 50% of requests for 15 minutes. The development team proposes:

1. For GET, temporarily allow if the user is signed in.
2. For POST, return 503 yet still have the worker enqueue the job for later processing.
3. Cache Permits by URL for one hour.
4. Switch to a reviewed local policy bundle, without defining TTL or revocation yet.
5. Run backup PDP replicas, add deadlines/circuit breakers, and separate PDP errors from Denies.

**Question:** Which proposals are safe? What risks remain? How should responses and audits be designed?

**Resolution hints:**

- **1 is unsafe:** GET on private documents still requires object-level/tenant authorization.
- **2 is not safe enough:** Enqueuing a job can be a permissioned side effect; without Permit, a dedicated **pending_authz** design is needed so workers never treat queued jobs as authorized.
- **3 is unsafe:** URL-only caching lacks principal/action/resource scope and can leak another user's data; an arbitrary one-hour TTL can be far too long when permissions are revoked.
- **4 can be safe only after constraints:** The bundle must be verified, within validity bounds, and version-matched; it needs fresh attributes and restricted fallback actions.
- **5 is the primary direction:** Replicas, deadlines, circuit breakers, bounded retries, and metrics increase availability while preserving the rule that PEP executes only upon a valid Permit.

APIs should return **403** for true Denies, **503** or suitable dependency errors when unable to decide, **401** when unauthenticated, and **404** per existence-hiding policy. Audits record **BLOCKED/PDP_UNAVAILABLE**, timestamp, version/fallback, and `requestId` without leaking tokens or sensitive data.

## 17. Fail-Safe PDP Implementation Checklist

- [ ] Identify actions/resources requiring AuthZ decisions, including lists, exports, and workers.
- [ ] PEP executes only on a valid Permit bound to the right subject/action/resource/context.
- [ ] Distinguish Deny, NotApplicable, Indeterminate, timeouts, and network errors.
- [ ] Never fail open when PDP or PIP is unavailable.
- [ ] Design status codes and error bodies that do not leak resource information.
- [ ] Deadlines, cancellation, retries, and circuit breakers are bounded.
- [ ] Replicas/sidecars/local evaluation match risk level and operational budget.
- [ ] Last-known-good policies are verified, have TTL/version/scope, and revocation mechanisms.
- [ ] Cached decisions include full principal, action, resource, tenant, context, and policy version.
- [ ] Never use stale cached Permits after role/membership/owner revocation.
- [ ] APIs/workers never enqueue, export data, or update DB without a Permit.
- [ ] Transactions, optimistic concurrency, and idempotency prevent race/retry bugs.
- [ ] Monitor PDP availability, latency, Indeterminate counts, version drift, and backlogs.
- [ ] Audits accurately reflect unavailable rather than confusing it with valid Deny.
- [ ] Run fault-injection tests and confirm zero side effects on non-Permit cases.
- [ ] Maintain incident runbooks, curb retry storms, verify policies, and recover safely.

## Key Takeaways

**When the PDP is unavailable, lacking a trustworthy Permit decision means the PEP must not execute protected actions.** Fail closed is the execution rule; HTTP codes may be 503 for temporary errors and 403/404 for valid Denies. Improve availability with deadlines, replicas, circuit breakers, local PDPs, or approved bundles, backed by version control and permission revocation. Never turn a valid token, stale cached Permit, or network outage into data access. Audit and test **zero data exports, zero DB updates, and zero job enqueues** whenever a Permit is missing.
