# Policy cache during outage: maintaining safe authorization when policy services are disrupted

## Lesson objectives

In the **Availability** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson addresses scenarios where a component used to **evaluate or distribute authorization policies** suffers an *outage*. The system must preserve security boundaries across **subject, action, resource, and context**, while avoiding unnecessary disruption to functions that can still be served safely.

Learners will connect RBAC, ABAC, object-level, and tenant-level permissions to the **PEP/PDP/PIP** architecture, policy caching, permission versioning, auditing, and fault-injection tests.

After this lesson, you will be able to:

- Distinguish **policy cache**, **ALLOW/DENY decision cache**, and **permission attribute cache**, since each carries different risks when connectivity is lost.
- Describe how enforcement points behave when the **Policy Decision Point (PDP)**, **Policy Information Point (PIP)**, policy store, Redis, or event bus fails.
- Design **local policy evaluation from verified bundles** with explicit freshness bounds, without turning a "cache hit" into permanent access.
- Choose **fail closed**, controlled degradation, and risk-tiered handling of privileged operations instead of defaulting to "ALLOW everything to preserve uptime."
- Define versions, expiration bounds, invalidation, recovery, auditing, alerting, and chaos/fault-injection test cases.
- Verify that revoked permissions, tenant changes, or ACL updates are not resurrected by stale caches beyond committed boundaries.

## 1. The problem: losing the PDP does not mean skipping authorization

Suppose an Invoice Service calls a centralized PDP:

```text
authorize(
  subject = user:alice,
  action = "invoice:read",
  resource = { type: "invoice", id: "INV-42", tenant: "tenant-a" },
  context = { membership, owner, classification, policy_version }
) -> ALLOW | DENY | INDETERMINATE
```

Alice validly reads an invoice at 09:00. At 09:02, the network path to the PDP fails. If application code falls back to:

```typescript
// ANTI-PATTERN: never turn a PDP error into granted access.
try {
  return await pdp.authorize(request);
} catch {
  return "ALLOW";
}
```

then any caller can gain access without satisfying tenant, object ACL, role, or ABAC constraints. **API availability was prioritized by breaking authorization**, risking cross-tenant data leaks or unauthorized state mutations.

Conversely, rejecting all requests on PDP disconnect may halt operations that do not require remote policy checks. The design challenge is deciding **which execution paths can still evaluate permissions reliably within allowed bounds, and which must reject or pause**.

A common approach is keeping a **trusted policy copy at each service** to evaluate locally during PDP/Policy Service outages. However, a cached policy is only **one input**: the service must still authenticate identity, obtain current resource and permission attributes, run accurate evaluation semantics, and enforce version bounds.

## 2. Three distinct cache layers

| Cache layer | Stored value | How can it be used during an outage? | Risk |
| --- | --- | --- | --- |
| **Policy bundle cache** | Versioned rules/policies, metadata, signature or digest, validity window | Can **re-evaluate** against trustworthy context if the bundle is within bounds | Stale policy missing a newly added DENY rule |
| **Authorization decision cache** | ALLOW/DENY for a specific request | Reusable only when all inputs and freshness remain equivalent | Alice's ALLOW applied to Bob, or pre-revocation ALLOW lingering |
| **PIP/attribute cache** | Membership, roles, ACLs, owner, device/risk state, tenant | Usable only if policy permits data age and revocation semantics align | Attributes no longer accurate even though the policy bundle is still valid |

This is the key insight of the lesson: **having local policies does not mean having fresh local decision data**.

For example, bundle v12 states "users with `invoice:read:own` may only read invoices they own." To decide on `INV-42`, the service still needs to know who **currently owns** the invoice and whether Alice's role/membership is **currently active**. If ownership just transferred to Bob or Alice left the tenant, policy v12 remains valid, yet stale cached attributes can yield an erroneous `ALLOW`.

### Scenarios that must not be confused

- **Policy distribution outage:** services cannot fetch new bundles; older bundles may remain usable within a defined window.
- **PDP evaluation outage:** the decision service stops responding; local evaluation may run if engine, policy, and valid attributes exist.
- **PIP outage:** current membership/ACLs cannot be read; a local bundle cannot answer on its own.
- **Session/revocation store outage:** unsure whether credentials remain active; do not treat a validly signed JWT as sufficient if revocation checks are required.
- **Cache backend outage:** Redis cache is unavailable; if PDP/PIP remain healthy, call them directly while throttling load.

## 3. Defining a safety and availability contract

Before optimizing caches, engineering teams must specify **under what conditions a decision remains valid** and **what staleness window is acceptable**.

### 3.1. Requirements that must be separated

| Property | Design question |
| --- | --- |
| **Security invariant** | A request executes only when policy yields `ALLOW` for the exact subject, action, resource, and context |
| **Policy freshness** | How old may an approved bundle be for this action type? |
| **Grant/ACL freshness** | Must role removal, tenant membership, and owner transfers take effect on the next request or within an SLA? |
| **Credential freshness** | Upon logout/token revocation, must every PEP verify session state? |
| **Availability target** | When the Policy Service fails, which functions may continue via local evaluation? |
| **Risk when undecided** | Return an operational error, deny the mutation, or serve only public data? |
| **Evidence** | Can policy version, decision source, fallback reason, and audit events be recorded? |

An example requirement might state: "`invoice:read:own` may continue only if the service holds a verified, unexpired bundle and sufficiently fresh membership/ownership; `invoice:export` or `role:assign` must reject if the permission source requiring execution-time verification cannot be queried."

### 3.2. Fail closed does not necessarily mean HTTP 403

During a PDP outage, **not knowing whether a request is permitted** differs from **determining the user lacks permission**:

- **DENY:** policy determined the request is unauthorized; typically `403` or concealing `404`.
- **INDETERMINATE/UNAVAILABLE:** the system cannot evaluate safely; do not execute the operation, though returning `503 Service Unavailable` or an appropriate operational error is valid.
- **Unauthenticated:** missing/invalid credentials; typically `401`.

All of these prevent **unauthorized resource access**, yet auditing and operational response differ. Never log `DENY_NO_PERMISSION` when the actual cause was a network outage to the PDP.

### 3.3. Never use unconditional "fail open"

Some organizations adopt a **bounded stale-data mode** for low-sensitivity operations with formal risk sign-off—such as **publicly published** content requiring no user-specific authorization. For private data access, writes, exports, privilege grants, or cross-tenant operations, reusing `ALLOW` without freshness guarantees is unsafe.

If an exception is approved, it must have **explicit scope, time limit, target audience, monitoring, a risk owner, and a kill switch**. Never configure `failOpenOnError=true` as an application-wide default.

## 4. Decision matrix by outage type

The illustrative policy below takes a **conservative** stance. Real products must set expiration windows and permitted actions according to their own sensitivity tiers.

| State | Private read | Bulk export | Role assignment/admin | Notes |
| --- | --- | --- | --- | --- |
| PDP healthy, permission sources healthy | Normal evaluation | Normal evaluation | Normal evaluation | Check all context dimensions |
| PDP down, valid local bundle and fresh PIP/identity | May evaluate locally | Only if policy permits fallback and sensitive sources are verified | Typically requires fresh online checks/high assurance; no default fallback |
| PDP down, bundle past freshness limit | Do not grant | Do not execute | Do not execute | Return appropriate operational error |
| Bundle tampered or invalid signature | Do not load/use that bundle | Do not execute | Do not execute | Trigger integrity alert |
| PIP membership/ACL unavailable | Do not grant if required conditions cannot be verified | Do not execute | Do not execute | May serve public content needing no PIP |
| Cache backend down, PDP healthy | Call PDP with load controls | Direct evaluation | Direct evaluation | Circuit breakers / rate limits |
| Permission recently revoked, cache stale | No stale ALLOW beyond SLA | Do not use stale ALLOW | Do not use stale ALLOW | Revision/epoch and invalidation |
| New tightening policy not yet on all services | Enforce policy freshness bounds and emergency deny channel | Prefer halting sensitive functions if version uncertain | Halt if valid policy cannot be proved | Signature does not prove latest version |

**Safety rule:** a request failing due to inability to decide must **not read or modify data**, even if the client asserts seemingly valid roles, tenants, or ownership.

## 5. Designing a trustworthy policy bundle cache

A locally cached policy bundle should carry enough metadata so a service knows **which version this is, where it applies, whether it is trustworthy, and whether it is still valid**.

```json
{
  "bundle_id": "invoice-authz",
  "bundle_revision": 128,
  "schema_version": 3,
  "policy_engine_version": "engine-v4",
  "tenant_scope": "tenant-a",
  "generated_at": "2026-11-28T09:00:00Z",
  "not_before": "2026-11-28T09:00:00Z",
  "expires_at": "2026-11-28T09:05:00Z",
  "digest": "sha256:<illustrative-digest>",
  "signature_key_id": "policy-signing-key-2",
  "signature": "<illustrative-signature>",
  "rules_ref": "invoice-read-rules-v128"
}
```

**Note:** this is an illustrative schema. In real implementations, signatures must verify **the entire canonicalized payload** using trusted algorithms and public keys; digests and signatures must never be arbitrary strings. Only admit a bundle into the cache after downloading and verifying it successfully.

### Necessary constraints

1. **Exact scoping:** service, environment, tenant/scope, and policy ID must be explicit; never reuse tenant A's bundle for tenant B.
2. **Integrity/source authenticity:** signatures or authenticated distribution channels, digests, and cache write protection. Block policy injection/poisoning via request payloads.
3. **Versioning and compatibility:** compatible policy schema/engine versions; unknown rules must never default to ALLOW.
4. **Time bounds:** `not_before`, `expires_at`, and product-defined `max_stale_age` limits.
5. **Atomic activation:** download/verify/test the new bundle before swapping the active bundle pointer; partial downloads must not corrupt the active version.
6. **Controlled rollback:** rollbacks must go through versioned, approved release procedures; never silently accept overly stale bundles just to boost uptime.
7. **Emergency revocation:** for critical tightening policies, maintain an emergency deny/epoch channel and appropriate freshness checks; define behavior if that channel also fails.

### Signatures do not prove a policy is current

Bundle v128 carries a valid signature, yet v129 was just approved to **block exports** following an incident. If a service loses connectivity and keeps using v128, the signature only proves v128 was legitimately issued—**not that v128 is still acceptable**. Therefore you need:

- Maximum bundle validity windows, never infinite.
- Policy epochs / minimum acceptable revisions or emergency block channels when risk requires.
- Action-based limits: high-privilege operations can require the latest revision and **halt if unverifiable**.
- Alerts when PEPs run divergent bundles outside rollout windows.

## 6. Local evaluation architecture during disconnection

```mermaid
flowchart TD
    U[Client or service] --> PEP[Resource Service / PEP]
    PEP --> AUTH[Authentication and session validation]
    AUTH --> CTX[Verified tenant, resource, and attribute context]
    CTX --> REM{Remote PDP healthy?}
    REM -- Yes --> PDP[Remote PDP evaluates policy]
    REM -- No --> CACHE{Signed bundle valid and within bounds?}
    CACHE -- Yes --> LOCAL[Local PDP evaluates same policy]
    CACHE -- No --> STOP[Do not authorize / 503]
    PDP --> DEC{Decision outcome?}
    LOCAL --> DEC
    DEC -- ALLOW --> DATA[Scoped data access]
    DEC -- DENY --> BLOCK[Deny per policy]
    DEC -- INDETERMINATE --> STOP
    PEP --> LOG[(Audit and telemetry)]
    DEC --> LOG
```

The diagram intentionally places **authentication and context verification before fallback**. A local PDP is safe only when:

- It runs identical semantics for the versioned policy.
- It possesses authoritative attributes meeting freshness requirements.
- It never skips tenant/object-level constraints when calling repositories, search, or exports.
- It never misuses cached decisions from another principal or action.
- It logs both the decision outcome and the reason local fallback occurred.

### Components and responsibilities

| Component | Responsibility during outage |
| --- | --- |
| **PEP** (Policy Enforcement Point) | Blocks requests lacking valid ALLOW decisions; scopes queries/commits to resources |
| **PDP** (Policy Decision Point) | Returns ALLOW/DENY/INDETERMINATE per policy and context |
| **PIP** (Policy Information Point) | Supplies membership, ACLs, owner, classification, roles, and relevant state |
| **Policy distributor** | Provides versioned, authenticated bundles and signals policy changes |
| **Session/identity store** | Ensures principals, tokens, and sessions remain valid per threat model |
| **Cache layer** | Preserves subject/tenant/action/resource/version isolation; enforces TTL/invalidation |
| **Audit/telemetry** | Records decision source, version, fallback usage, errors, and recovery lag |

A remote PDP timeout is a trigger to attempt local evaluation **only if prerequisites are met**, not a reason to return ALLOW. If the local engine also fails, return a non-granting result.

## 7. TypeScript example: policy cache with freshness verification

The snippet below models the decision component inside a service. It is **not** production-ready: `verifySignedBundle`, `loadVerifiedContext`, `remotePdpEvaluate`, and `localEvaluate` must be backed by trusted sources, cryptographic verification, and consistent policy semantics.

```typescript
type Decision = "ALLOW" | "DENY" | "INDETERMINATE";
type Action = "invoice:read" | "invoice:export" | "role:assign";

type VerifiedContext = {
  actorId: string;
  effectiveSubjectId: string;
  tenantId: string;
  resourceType: string;
  resourceId: string;
  action: Action;
  // Built after credential/session authentication at the PEP.
  // true means required attributes have been verified
  // and are fresh enough under the current action's SLA.
  requiredAttributesFresh: boolean;
};

type PolicyBundle = {
  id: string;
  revision: number;
  service: string;
  tenantId: string;
  validFromMs: number;
  validUntilMs: number;
  signature: string;
  signedPayload: Uint8Array;
};

type DecisionResult = {
  decision: Decision;
  source: "remote-pdp" | "local-policy" | "unavailable";
  policyRevision: number | null;
  reason: string;
};

function mayUseBundle(
  bundle: PolicyBundle,
  ctx: VerifiedContext,
  nowMs: number,
  minimumRevision: number,
  signatureVerified: boolean
): boolean {
  if (!signatureVerified) return false;
  if (bundle.service !== "invoice-service") return false;
  if (bundle.tenantId !== ctx.tenantId) return false;
  if (bundle.revision < minimumRevision) return false;
  if (nowMs < bundle.validFromMs || nowMs >= bundle.validUntilMs) {
    return false;
  }
  return true;
}

async function authorizeWithFallback(
  ctx: VerifiedContext,
  deps: {
    remotePdpEvaluate: (ctx: VerifiedContext) => Promise<Decision>;
    readCachedBundle: (tenantId: string) => Promise<PolicyBundle | null>;
    verifySignedBundle: (bundle: PolicyBundle) => Promise<boolean>;
    minimumAcceptedRevision: (tenantId: string) => Promise<number>;
    localEvaluate: (
      bundle: PolicyBundle, ctx: VerifiedContext
    ) => Promise<Decision>;
  },
  nowMs: number
): Promise<DecisionResult> {
  // PEP must authenticate credentials/session before calling this function.
  if (!ctx.requiredAttributesFresh) {
    return {
      decision: "INDETERMINATE",
      source: "unavailable",
      policyRevision: null,
      reason: "REQUIRED_ATTRIBUTES_NOT_VERIFIABLE"
    };
  }

  try {
    const decision = await deps.remotePdpEvaluate(ctx);
    // Even INDETERMINATE from the PDP must not be converted
    // into ALLOW via local fallback.
    return {
      decision,
      source: "remote-pdp",
      policyRevision: null, // In practice: read version from PDP response.
      reason: decision === "INDETERMINATE"
        ? "REMOTE_INDETERMINATE" : "REMOTE_DECISION"
    };
  } catch {
    // Assumes remotePdpEvaluate ONLY throws on timeout/connectivity loss.
    // Policy errors must return INDETERMINATE, never trigger fallback.
  }

  // Product example: sensitive actions require online PDP.
  if (ctx.action !== "invoice:read") {
    return {
      decision: "INDETERMINATE",
      source: "unavailable",
      policyRevision: null,
      reason: "HIGH_RISK_ONLINE_POLICY_REQUIRED"
    };
  }

  try {
    const bundle = await deps.readCachedBundle(ctx.tenantId);
    if (!bundle) throw new Error("BUNDLE_MISSING");

    // The minimumRevision source must also be trustworthy and fresh;
    // if unverifiable, the exception results in denying access.
    const minimum = await deps.minimumAcceptedRevision(ctx.tenantId);
    const verified = await deps.verifySignedBundle(bundle);
    if (!mayUseBundle(bundle, ctx, nowMs, minimum, verified)) {
      throw new Error("BUNDLE_INVALID_OR_STALE");
    }

    const decision = await deps.localEvaluate(bundle, ctx);
    return {
      decision,
      source: "local-policy",
      policyRevision: bundle.revision,
      reason: "LOCAL_FALLBACK_EVALUATION"
    };
  } catch {
    return {
      decision: "INDETERMINATE",
      source: "unavailable",
      policyRevision: null,
      reason: "CANNOT_SAFELY_EVALUATE"
    };
  }
}

// PEP: proceed only on ALLOW. Neither DENY nor INDETERMINATE
// may access data; response codes follow the API contract.
async function enforceDecision(result: DecisionResult): Promise<void> {
  if (result.decision === "ALLOW") return;
  if (result.decision === "DENY") throw new ForbiddenError();
  throw new ServiceUnavailableError();
}
```

### Important limitations of the example

- The PEP must validate credentials and session state **before constructing** `VerifiedContext`; unauthenticated requests must receive an appropriate auth error and never attempt fallback.
- `remotePdpEvaluate` in the example throws only for infrastructure faults like timeouts/disconnects; an `INDETERMINATE` PDP response must not be treated as an outage to try another policy.
- `requiredAttributesFresh` must never come from a client-supplied boolean. It must derive from authoritative data checks tied to action type, timestamps, revisions, and revocation state.
- `minimumAcceptedRevision` is invoked during fallback. If the system mandates **online minimum-version verification** and that service is also down, fallback will not proceed—an intentional security trade-off. If a local revision snapshot is used, define explicitly **how stale it may be** and do not label it "latest."
- `verifySignedBundle` must validate the immutable payload using real cryptography; prevent tampering, invalid replay, and tenant/service confusion rather than merely checking that a `signature` field exists.
- `localEvaluate` must enforce exact owner, ACL, tenant, membership, role, and ABAC conditions. If any attribute is missing, return `INDETERMINATE` or deny; never fabricate defaults.
- Allowing fallback "only for `invoice:read`" is a **risk-classification example**, not a universal rule. For sensitive data or immediate-revocation mandates, even `read` may need to stop during outages.
- Policy revision in the remote result should come from the actual PDP response in real integrations. Monitoring must track the active policy revision even when fallback is not triggered.

**Essential invariant:** a valid policy bundle enables **re-evaluation**, not **reusing an ALLOW decision from another subject**.

## 8. TTL, revision, and invalidation: three moments to distinguish

Suppose:

```text
10:00  Policy bundle v12 published, TTL until 10:05.
10:01  Alice holds billing-reader in tenant A: invoice:read ALLOW.
10:02  PDP suffers network failure; PEP holds verified bundle v12.
10:03  Admin revokes Alice's billing-reader role.
10:04  Alice requests to read an invoice; PDP is still down.
10:05  Bundle v12 expires.
```

At 10:04, if the server knows the new membership revision and sees the role was revoked, local evaluation must return **DENY**, even though bundle v12 is still within its validity window. If the server holds only an older role snapshot and business rules mandate immediate revocation, it **must not reuse ALLOW**.

At 10:05, the bundle exceeds its freshness limit; local evaluation is no longer a valid fallback even if Alice's role never changed.

### Three independent bounds

1. **Policy TTL:** acceptance lifetime for rules inside a bundle.
2. **Attribute/grant TTL:** freshness of membership, roles, ACLs, owners, sessions, token revocation, and ABAC context.
3. **Decision TTL:** reuse window for ALLOW/DENY on an identical subject–action–resource–context tuple.

**A cache entry's effective TTL cannot exceed the earliest bound of any contributing input.** If a permission change requires immediate effect, a 30-second TTL still violates that requirement; revisions, invalidation, or synchronous checks are required instead.

### Decision keys must reflect full context

```text
decision_cache_key = HMAC(
  actor, effective_subject, caller_workload, delegation,
  tenant, action, resource_type, resource_id,
  policy_revision, membership_revision, resource_acl_revision,
  relevant_abac_context
)
```

This is a conceptual tuple. Include only **authenticated** attributes sufficient for the policy; never hash raw headers and trust them. Whenever a dimension cannot be normalized or updated safely, **bypass the decision cache** rather than using an under-specified key.

### Recovery after an outage

When the Policy Service/PDP comes back online:

- Fetch current policy versions, verify bundles, and activate atomically.
- Reconcile tenant, role, membership, and ACL revisions; never unconditionally honor old cached ALLOWs.
- Process missed invalidation events, measure lag, and purge/correct stale cache entries.
- Reconcile requests served via fallback against policy versions to assess risk exposure.
- Inspect queued sensitive tasks; **never bulk-replay them** while skipping authorization checks at recovery time.

## 9. Cache and PIP outages: it is not only the PDP

### 9.1. Redis or cache backend outage

If the cache stops responding, services can call the PDP directly **while the PDP is healthy**, but concurrent traffic can trigger a *thundering herd*. Mitigations:

- Reasonable timeouts, circuit breakers, bulkheads, and concurrency limits.
- Request coalescing/singleflight for truly equivalent keys.
- Bounded retries with backoff and jitter to avoid thousands of synchronized retries.
- Prioritize critical functions per SLO; for undecidable operations, return operational errors rather than bypassing checks.

**Never serve stale ALLOWs by default just because Redis failed.** A performance outage does not relax security policy.

### 9.2. Attribute source outage

If `resource.owner_id` or tenant membership cannot be fetched, the local policy engine cannot verify `read:own`. The safe decision is **not to grant access** unless an attribute snapshot explicitly permitted under that action's freshness contract is available.

For example, for the same `billing-viewer`:

- Low-risk internal invoice reads might be approved by the organization to use a very short-lived membership snapshot under strict constraints.
- Customer data exports, admin role grants, or confidential resource access may demand a **live authoritative source** with zero fallback.

Even when using a snapshot, enforce **tenant, resource, owner/ACL**, and revocation rules. Never substitute `owner=caller` for a missing `owner_id` to mask errors.

### 9.3. Unverifiable identity/session and credentials

Never substitute cached authorization results for authentication. If the system requires confirming a session is neither logged out nor revoked and the session store is unavailable, never assume the session is active merely because a bearer token carries previously valid claims. Define which credentials can be verified offline and which require online revocation checks.

## 10. Multi-tenant, microservices, background jobs, and side effects

A design can still fail even with properly signed policy bundles:

| Access path | Outage risk | Defense |
| --- | --- | --- |
| **Tenant A/B** | Sharing bundles or decisions across distinct scopes | Explicit tenant namespacing; verify scope on bundles, context, and queries |
| **Object-level API** | Valid role but stale owner/ACL | Load authoritative resource metadata; enforce PEP in the data-owning service |
| **Service-to-service** | Trusting workload privileges while ignoring effective user | Evaluate caller service plus delegation and effective subject |
| **Search/list** | Returning rows before filtering, leaking counts | Apply authorization predicates before query/pagination; never export forbidden data |
| **Background export** | Queued job runs with elevated privileges during PDP outage | Define authorization check timing; typically re-evaluate before read/export |
| **WebSocket/subscription** | Session/ACL changes while connection stays open streaming data | Re-evaluate periodically or close when authorization can no longer be assured |
| **Mutation/role assignment** | Checked at request start, invalidated before commit | Transactions, locking/revision checks, or synchronous write preconditions |

For write operations:

```sql
-- Defensive example: update scoped by tenant, owner, and revision.
-- Still requires an UPDATE permission check prior to execution.
UPDATE invoices
SET status = $1, revision = revision + 1
WHERE id = $2
  AND tenant_id = $3
  AND owner_id = $4
  AND revision = $5
RETURNING id;
```

Scoped queries reduce cross-owner/cross-tenant modification risks and race conditions; **they do not replace authorization decisions** for `invoice:update`. If the PDP is down and this action requires online policy verification, do not execute the UPDATE even with an owner predicate.

## 11. Operations, observability, and auditing fallback mode

Serving from local policies without telemetry leaves operators blind to how many decisions relied on stale bundles. Track and record:

| Signal | Purpose |
| --- | --- |
| `pdp_availability`, timeout/error rate | Detect remote outages |
| `policy_bundle_age_seconds`, `policy_bundle_revision` | Measure bundle staleness and version per service/tenant |
| `fallback_decision_count{action,decision}` | Track local engine ALLOW/DENY counts |
| `policy_signature_validation_failure` | Alert on bundle integrity violations |
| `attribute_freshness_violation` | Identify why safe decisions could not be made |
| `invalidation_lag_seconds` | Measure propagation lag for role, membership, and ACL revocations |
| `authorization_indeterminate_count` | Track availability impact of failing closed |
| `outage_recovery_time` | Measure recovery duration and backlog processing |

Avoid placing emails, tokens, or sensitive raw resource IDs into high-cardinality metric labels. Use aggregate labels like service, action class, policy revision, and tenant class where appropriate; keep detailed records inside access-controlled audit logs.

### Example audit event

```json
{
  "event_type": "authorization.decision",
  "request_id": "req-901",
  "actor": { "kind": "user", "id": "usr-alice" },
  "effective_subject": { "kind": "user", "id": "usr-alice" },
  "action": "invoice:read",
  "resource": { "type": "invoice", "requested_id": "INV-42" },
  "tenant_id": "tenant-a",
  "decision": "DENY",
  "decision_source": "local-policy",
  "policy_revision": 128,
  "reason_code": "ROLE_NOT_ACTIVE",
  "fallback_reason": "REMOTE_PDP_TIMEOUT",
  "context_freshness": "VERIFIED",
  "enforcement_point": "invoice-service"
}
```

When evaluation cannot complete, events must record `decision=INDETERMINATE` or an equivalent status—**never record DENY due to missing permissions**. Local-policy decisions must still record the policy revision and fallback reason; logs must never include raw access tokens, refresh tokens, cookies, or unnecessary personal data.

If the audit sink is unavailable, provide controlled durable buffering/queuing with bounded backlogs and a clear policy when mandatory events cannot be persisted. For operations requiring durable auditing, do not return success without the ability to record contract-mandated evidence.

### Outage runbook

1. Identify the failing component: PDP, policy distributor, PIP, session store, or cache.
2. Check bundle version/freshness/signature across clusters and tenants.
3. Verify which action groups **are using fallback** and which **are safely blocked**.
4. Confirm invalidation lag, role removals, and emergency denies remain enforced as required.
5. Halt high-risk operations when freshness cannot be guaranteed; never turn on global fail-open.
6. Upon recovery, reconcile bundles/revisions, drain backlogs safely, run deny tests, and audit fallback decisions.
7. Write a postmortem covering root cause, blast radius, decision outage duration, security impact, and recurrence prevention.

## 12. Testing outages with fault injection and chaos

Tests must verify more than HTTP status codes; inspect **policy decisions, returned data, DB/queue side effects, versions, and audits**.

Set up two tenants A/B, Alice with `invoice:read:own` in A, Bob owning another invoice in A, Carol in B, an admin with `role:assign`, and a Report Service acting on Alice's behalf. Prepare signed policy bundle v128, tightening bundle v129, and fixtures for role/ACL state changes.

| ID | Fault scenario | Verification criteria |
| --- | --- | --- |
| O1 | PDP disconnected, valid bundle version, fresh PIP, Alice reads her invoice | Local engine may return ALLOW per policy; records fallback source |
| O2 | PDP disconnected, Alice reads Bob's invoice | Local engine returns DENY/concealing 404; no Bob data returned |
| O3 | PDP down, Alice reads tenant B's invoice | DENY; never applies tenant A's policy or context to B |
| O4 | Bundle past `expires_at` | Expired bundle never grants ALLOW; returns error per contract |
| O5 | Bundle invalid signature/digest | Bundle rejected; alert raised; checks are never skipped |
| O6 | Bundle for wrong service/tenant scope | Cross-scope policy never reused |
| O7 | PDP down, PIP membership unavailable | Never assumes Alice keeps her role; fails closed when freshness required |
| O8 | Admin revokes role during outage | Requests post-effective-time receive no stale ALLOW; revision/invalidation verified |
| O9 | Owner/ACL transfers from Alice to Bob | Local policy observes new resource state or refuses access |
| O10 | JWT session revoked during outage | Old requests blocked per revocation guarantee; decision cache never bypasses authentication |
| O11 | PDP down, viewer requests `invoice:export` | Never escalates privileges; typically halts if online check required |
| O12 | PDP down, user requests `role:assign` | Never creates role assignments without valid evaluation conditions |
| O13 | Redis cache down, PDP healthy | Controlled direct fallback; never returns arbitrary ALLOW |
| O14 | Local engine throws exception | INDETERMINATE, zero side effects |
| O15 | Bundles v128/v129 distributed out of order | Never activates older version against rules; records exact policy revision |
| O16 | Invalidation event delayed or dropped | Measure stale window; verify SLA compliance or block sensitive actions |
| O17 | Report Service has scopes, but Alice's delegation expired | Never substitutes workload privilege for user privilege |
| O18 | Export job enqueued before outage | Worker re-evaluates at execution time and never exports unauthorized data |
| O19 | Audit collector fails during fallback | Mandatory events durably stored; never falsely records COMMITTED |
| O20 | PDP returns to normal | Service upgrades policy/revision, exits fallback, never replays unauthorized tasks |

### Integration test pseudocode

```typescript
describe("policy cache during outage", () => {
  it("does not turn PDP timeout into ALLOW for another owner's object", async () => {
    const fx = await createAuthzFixture({
      policyBundleRevision: 128,
      signedBundleValid: true
    });
    await fx.simulatePdpTimeout();

    const response = await fx.asUser("alice")
      .get("/tenants/A/invoices/INV-A2"); // INV-A2 belongs to Bob

    expect(await fx.adminDb.invoiceExists("INV-A2", "A")).toBe(true);
    expect(response.status).toBe(404); // Per concealing contract.
    expect(response.body).not.toHaveProperty("amount");

    const event = await fx.audit.lastDecision();
    expect(event.decision).toBe("DENY");
    expect(event.decision_source).toBe("local-policy");
    expect(event.policy_revision).toBe(128);
  });

  it("does not allow access using an expired bundle", async () => {
    const fx = await createAuthzFixture({
      policyBundleRevision: 128,
      signedBundleValid: true,
      bundleExpired: true
    });
    await fx.simulatePdpTimeout();

    const response = await fx.asUser("alice")
      .get("/tenants/A/invoices/INV-A1");

    expect(response.status).toBe(503);
    expect(await fx.audit.lastDecision()).toMatchObject({
      decision: "INDETERMINATE",
      decision_source: "unavailable"
    });
  });
});
```

This is **pseudocode**; `createAuthzFixture` and helpers must be implemented in the product's test harness. Instead of `sleep`, use fake clocks and fault controllers to deterministically set bundle expiration, role revocation commits, and invalidation visibility.

### Evaluating real fault tolerance

- Include **positive control** tests when all components are healthy to ensure legitimate functionality works.
- Include **negative control** tests where policy returns DENY while PDP is healthy, distinguishing rule bugs from outages.
- Run fault injection against every component, including **PIP** and **session store**, not only Redis/PDP.
- Verify cross-tenant boundaries, object ownership, ABAC, service delegation, token revocation, and write side effects.
- Measure p95/p99 latency and error rates to ensure fallback does not overload other services or trigger cascading failures.
- Track both **security SLOs** (revocation enforcement latency) and **availability SLOs** (ability to serve legitimate requests).

## 13. Scenario exercise

A sales SaaS serves three tenants. The Policy Service distributes RBAC/ABAC bundles; the Invoice Service has a local policy cache with a 10-minute TTL and a decision cache with a 5-minute TTL. The `billing-viewer` role grants read access to invoices owned by that user. Access JWTs live for 15 minutes, and a Report Worker holds a service identity allowed to call the Invoice Service.

At 10:00 Alice reads her invoice `INV-1`, caching ALLOW. At 10:01 the PDP suffers an outage. At 10:02 an administrator revokes Alice's tenant membership; at 10:03 ownership of `INV-1` transfers to Bob. At 10:04 Alice continues reading using her unexpired JWT, while a queued report job attempts to export multiple invoices.

Solve the following:

1. Distinguish the **policy cache**, **decision cache**, and **membership/ACL cache** in this scenario; which ones contain stale data?
2. If the policy bundle still has a valid signature and has not expired, does the Invoice Service have sufficient conditions to ALLOW Alice at 10:04? Which additional attribute sources are required?
3. Write a decision table for `invoice:read`, `invoice:export`, and `role:assign` as PDP, PIP, and session store disconnect one by one.
4. Propose constraints for cache keys, policy/grant revisions, TTLs, invalidation, and SLA-aligned revocation enforcement.
5. For the Report Worker, explain why workload privileges do not replace Alice's privileges, and when permissions must be re-checked before export.
6. Design at least eight fault tests involving Alice/Bob/other tenants, expired bundles, invalid signatures, policy rollbacks, ownership transfers, and audit sink failures.
7. List metrics, audit events, alerts, and recovery steps proving the system maintained **authorization boundaries** rather than just HTTP 200 rates.

**Self-assessment:** a strong solution explains **which policies remain trustworthy, which attributes are sufficiently fresh, which actions can evaluate locally, and which must halt**, and proves via tests that unauthorized requests cause zero data exposure or side effects.

## Key takeaways

**Policy caching during outages** is not the technique of "remembering the most recent ALLOW." It is the capability to **re-evaluate requests using a verified policy copy within freshness bounds and backed by trustworthy permission data** while centralized components are disrupted. Achieving both safety and availability requires separating policy, decision, and attribute caches; enforcing subject–action–resource–context, tenant, and object bindings; managing versions, TTLs, and revocations; defaulting to fail closed when undecidable; and maintaining auditing, monitoring, runbooks, and realistic outage testing.
