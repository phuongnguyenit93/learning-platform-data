# Fail-closed trade-off — Balancing safe denial and availability in authorization systems

> **Chapter:** Availability  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — master authorization foundations across **subject, action, resource, and context**; distinguish authentication from authorization decisions; practice RBAC, ABAC, object/tenant-level permissions, server-side enforcement, policy management, auditing, and access control vulnerability testing.

In a system requiring authentication and authorization on every API, the Policy Decision Point (PDP), access control list (ACL) store, identity service, or attribute provider can sometimes go down. The API cannot answer with certainty: **is this user permitted to perform this action on this resource?**

Two seemingly simple approaches create a major trade-off:

- **Fail-open:** if permissions cannot be checked, allow the request anyway so functionality continues. This improves immediate availability at the cost of breaking security boundaries, leading to BOLA/IDOR, privilege escalation, and cross-tenant leaks.
- **Fail-closed:** if mandatory authorization conditions cannot be verified, **do not execute the protected action**. This reduces the risk of unauthorized access, though legitimate requests may be rejected or temporarily unavailable.

This lesson does not advocate shutting down the entire product whenever one service fails. The goal is to **preserve the correctness of authorization decisions while engineering evidence-backed availability options**: trustworthy standby permission sources, valid local policy bundles, controlled caching, graceful degradation mechanisms, timeouts, and incident operations.

Example: tenant A has analyst An and tenant admin Bình. An requests an export containing sensitive data, but the PDP is timing out. If the API treats a timeout as `allow`, An could export ungranted records or tenant B's data. If the API cannot verify all required conditions, it should **halt the export** and return an appropriate error response. Meanwhile, public documentation pages requiring no authorization can keep operating normally.

## 1. Learning objectives

After this lesson, learners can:

1. Explain the difference between `deny`, `not applicable`, `indeterminate/error`, fail-closed, and fail-open.
2. Analyze the **confidentiality/integrity** vs. **availability** trade-off and distinguish sensitive requests from public functionality.
3. Identify failure points along the chain: authentication → attribute collection → PDP → PEP → data execution.
4. Design safe fallbacks when the PDP, ACL store, identity provider, or cache fails without bypassing tenant, scope, RBAC/ABAC, or object-level checks.
5. Configure timeouts, deadlines, circuit breakers, backpressure, bounded retries, and controlled degraded modes.
6. Select TTL, versioning, and invalidation policies aligned with permission revocation requirements.
7. Write fault/denial tests, chaos tests, and observability to prove **availability improved without expanding the set of unauthorized granted requests**.

## 2. What exactly does fail-closed mean?

**Fail-closed** in authorization is the principle that if a request requires access rights and the system **cannot prove those rights** under active policies, the PEP must not permit the protected action.

```text
ALLOW       -> execute the action and accompanying constraints
DENY        -> do not execute the action
INDETERMINATE / ERROR (permission cannot be determined)
            -> do not execute the action; return appropriate error/retry response
```

Key distinctions:

- **Deny** is a deterministic policy result: e.g., valid token lacking `reports:export`, user absent from ACL, or tenant mismatch.
- **Indeterminate** means the system cannot reach a decision: e.g., ACL store times out or PDP fails to parse a policy. This is not evidence the user is forbidden by business rules, yet it is **also not** a reason to permit.
- **Not applicable** means a specific rule does not apply to the request. The final outcome depends on the rule-combining algorithm; if no matching allow rule exists, the system should default to deny.
- **Unauthenticated** means identity/token could not be verified. This differs from a valid token lacking permission.
- **Fail-closed** describes **security enforcement behavior**, not necessarily returning `403` for every error, automatically shutting down all APIs, or deleting data.

### 2.1. Decision state table

| Situation | What is known for sure | What the PEP should do | Typical response |
|---|---|---|---|
| Invalid/expired token | No valid identity | Do not execute | `401 Unauthorized` |
| Valid token, policy returns `deny` | Caller lacks permission | Do not execute | `403 Forbidden` or `404` per object-concealing policy |
| Valid token, PDP returns `allow` with full scope | Conditions satisfied at evaluation time | Execute within approved scope | `2xx` when operation succeeds |
| PDP times out, no fallback path | Permission undetermined | Do not execute; allow controlled retry | Typically `503 Service Unavailable` |
| ACL store fails to return mandatory data | Cannot verify ACL | Never treat an empty ACL as a grant | `503`/appropriate error, zero side effects |
| Rule not applicable and no other allow | No basis to grant access | Default deny | Per API contract, typically `403` |
| Resource belongs to tenant B, user belongs to A | Known tenant violation | Reject immediately | `403/404` |
| Valid local policy proves sufficient rights | Trustworthy decision from standby mechanism | May execute within scope | Depends on business outcome |

**Protocol note:** `401` is not a catch-all for PDP errors; `403` should not be used indiscriminately for infrastructure outages. When the decision source is unavailable, `503` signals to clients a potentially transient fault while preserving the **do-not-authorize** security invariant.

## 3. Why is this an availability trade-off?

A private API may depend on multiple components: identity provider, membership database, ACL store, PDP, gateway, and data stores. If every request requires a synchronous network call to the PDP, a PDP outage can make most private APIs unusable even when business databases are healthy.

A simple model for a system **serially** dependent on two independent services:

```text
availability_of_both = availability_A × availability_B
```

For example, if the business API is 99.95% available and a remote PDP is 99.90% available, assuming independence and no redundancy, combined availability is roughly:

```text
0.9995 × 0.9990 = 0.9985005 ≈ 99.85%
```

These numbers are **illustrative only**. Real systems experience correlated failures, retries, timeouts, caches, connection pools, and multiple execution paths; one cannot mechanically multiply uptimes to derive actual SLAs.

**Core problem:** dropping the PDP to keep the API "alive" may raise throughput, yet **destroys authorization correctness**. A `200 OK` returned to an unauthorized user is not genuine success. Therefore, availability for a secured service must be defined as **the ability to execute legitimate operations without permitting unauthorized ones**.

### 3.1. Distinguishing product availability from protected capability availability

| Feature | Requires dynamic authorization decision? | Behavior when PDP fails |
|---|---|---|
| Public landing page | No, if genuinely public | Continues serving if independent of PDP |
| Public status page | Usually no | Can continue serving independently |
| Reading a private order | Yes: token, tenant, ACL | Do not disclose if permission cannot be verified |
| Exporting sensitive data | Yes: export permission, object, row/column scope | Do not export while permission is unclear |
| Granting admin roles | Yes: role-assign privilege, target, tenant, approval | Do not mutate permissions |
| Internal infrastructure health checks | Depends on endpoint and sensitivity | Design separate health probes; do not open data APIs |
| Viewing previously downloaded data on device | Differs from a fresh server request | Depends on offline storage policy and sensitivity; never assume "cached means authorized" |

A system can keep public features or non-dynamic operations running while **pausing sensitive actions**. This is targeted *graceful degradation*, not fail-open.

## 4. Dependency chain and failure points

```mermaid
flowchart TD
    U[Client calls API] --> AUTH[Authentication: verify token / session]
    AUTH --> PREP[PEP prepares subject action resource context]
    PREP --> ATTR[Role ACL membership resource attributes]
    ATTR --> PDP[PDP evaluate policy]
    PDP --> DEC{Decision}
    DEC -->|Scoped Allow| ENF[PEP enforces tenant ACL row/column obligations]
    ENF --> DB[DB / worker / file storage]
    DEC -->|Deny| NO[Reject and audit]
    DEC -->|Error / Indeterminate| FB{Trusted fallback still valid?}
    FB -->|Yes| PDP2[Evaluate independently with fallback policy/source]
    PDP2 --> DEC
    FB -->|No| UNAV[Do not execute; safe transient error]
```

When using a fallback mechanism, never create an infinite evaluation loop; the diagram illustrates that a fallback result **may substitute for a failed PDP call** if and only if the fallback satisfies all trust requirements. Real implementations must cap attempt counts and prevent cycles.

### 4.1. Where failures lead to which risks

| Failure point | Risk if fail-open | Safe handling |
|---|---|---|
| **JWT validation/introspection** | Accepting forged, wrong-audience, or expired tokens | Never accept unverified identities |
| **Membership/role store** | Revoked users retain old privileges or default to admin | Verify fallback source meets committed consistency; otherwise halt |
| **ACL/object metadata** | BOLA/IDOR, reading ungranted resources | Never return or mutate objects lacking object-level permission |
| **Tenant resolver** | Cross-tenant access by trusting client `tenantId` | Verify tenant server-side; reject if missing |
| **PDP** | All actions bypass checks when no decision arrives | Guard PEP and fall back only to trustworthy policies |
| **Policy bundle distribution** | Instances use stale rules after a deny update | Versioning, max age, controlled distribution/revocation |
| **Context provider** | Bypassing MFA, approval, risk, or time conditions | Unverifiable mandatory conditions → do not allow |
| **Decision cache** | Serving stale `allow` after revocation or context expiry | Properly scoped keys and TTLs, invalidation/revalidation |
| **Audit pipeline** | Untraced privileged actions | Durable queue/outbox or synchronous audit per risk tier |
| **Message queue/worker** | Jobs execute using technical service credentials instead of user's | Scoped job grants or re-authorization at execution time |

A failure **in an unrelated attribute** does not necessarily invalidate every rule. A policy engine may deterministically return `deny` from another mandatory check, such as wrong tenant, without waiting for extra PDP/ACL calls if designed to do so. This reduces cost and dependency coupling **without sacrificing safety**.

## 5. How dangerous is fail-open in authorization systems?

Consider an endpoint:

```ts
// BUG ILLUSTRATION — never use in production.
async function canExport(request: ExportRequest): Promise<boolean> {
  try {
    return (await pdp.evaluate(request)).allow;
  } catch (error) {
    return true; // Wrong: PDP error converted into a grant.
  }
}
```

When the PDP times out, any subject can export data despite being denied by RBAC/ABAC, ACLs, or tenant boundaries. The flaw does not exist only during accidental outages: an attacker can intentionally flood load to force PDP timeouts and exploit the error-allow branch.

Implicit fail-open patterns are equally dangerous:

- Assigning `roles = ["admin"]` if the role store stops responding.
- Returning an empty list when an ACL query fails, then treating "no deny entry" as allow.
- Writing `cachedDecision?.allow ?? true`.
- Continuing to execute business logic if authz middleware is skipped.
- Enforcing permissions only in the UI; skipping backend checks when the auth service fails.
- Workers using global DB service-account privileges to execute jobs for users lacking grants.
- Granting platform privileges to a tenant admin when tenant metadata is missing.

**Good design requires more than `catch { deny }`; it must protect all secondary paths**, ensuring business services, queues, and caches cannot shortcut around authorization boundaries.

## 6. Classifying actions by risk for service degradation

Fail-closed does not mean every feature shares the exact same outage policy. Classify by intent and consequence:

| Action class | Examples | Policy when permission cannot be determined |
|---|---|---|
| **Public, no authorization required** | Public documentation pages | Continue serving if data is genuinely public |
| **Private data reads** | Reading orders, profiles, reports | Do not return data if scope/tenant/ACL cannot be checked |
| **Sensitive data exports/downloads** | CSVs with PII, financial reports | Halt export/download while permission is unclear |
| **Business data mutations** | Changing order status, issuing refunds | Do not execute writes if policy outcome is unclear |
| **Permission/policy changes** | Assigning roles, creating API keys, editing ACLs | Strict fail-closed, plus approval/MFA as required |
| **Background jobs** | Exports, permission syncs | Run only with grants/decisions valid at execution time |
| **Non-sensitive informational features** | Classified public catalogs | May use a dedicated independent serving path |

**Never reclassify sensitive requests as public** just to raise availability. An approved policy may allow *degraded read-only mode* for certain workflows, yet "read-only" does not mean harmless: reading private profiles or sensitive reports still leaks data.

### 6.1. Prefer degrading features over degrading security

For example, inside an application:

1. Public pages and user guides continue rendering.
2. Authenticated users see a notice: "Access permissions are currently being verified."
3. Sensitive export APIs return a transient error without creating jobs.
4. UI can display static data explicitly classified as public.
5. Never bypass checks simply because an attribute, PDP, or membership database is missing.

If an application supports offline use with synced data, design a **dedicated offline authorization model**: which data may be cached, for how long, whether it is encrypted, how logout/revocation is handled, and whether content locks on expiry. Never assume local caches are safely servable indefinitely.

## 7. How does a safe fallback differ from fail-open?

A **safe fallback** is an alternative path that supplies **sufficient evidence for the same decision**, not a path that "skips verification." Its data sources, policies, versions, and validity ages must all be controlled.

Valid examples when properly engineered:

- A local PDP evaluating a verified policy bundle within acceptable age/version bounds using verified attributes.
- An ACL/entitlement replica **with defined consistency and versioning** meeting the system's revocation commitments.
- Failing over to a standby PDP in another region running identical policies and suitable attribute sources.
- Deterministic `deny` decisions from wrong tenant or missing scope returned immediately without waiting on another service.

**Insufficient** examples:

- An arbitrary cached `allow` with unknown policy origin or creation time.
- Unbounded role snapshots with no way to know whether privileges were revoked.
- Unverified local policy bundles lacking signature/origin checks or missing recently published deny rules.
- Assuming "user once had permission" means "user still has permission."
- Trusting client-submitted `tenantId`, `isAdmin`, or `mfaPassed` when providers are unavailable.

### 7.1. Minimum requirements for a standby local PDP

A practical design should specify:

1. **Provenance:** policy bundles arrive from a trusted policy management source over a protected channel with integrity verification.
2. **Version:** bundles carry explicit IDs/versions and effective-version checks for relevant actions.
3. **Max age:** finite offline usage age aligned with sensitivity rather than infinite retention.
4. **Attribute freshness:** subjects, ACLs, tenant memberships, and MFA/approval context remain trustworthy; good policies plus stale attributes still yield wrong `allow`s.
5. **Decision equivalence:** given equivalent inputs and versions, fallback matches the primary path; verify via conformance tests.
6. **Revocation:** specify how revocations propagate via versions/invalidations or sources of truth on failure; never promise immediate revocation if offline mode cannot prove it.
7. **Observability:** log `primary` vs. `fallback` mode, policy version, upstream error, and fallback switch counts.

For sensitive admin operations requiring **immediate** revocation, a local policy copy unable to fetch the latest version may **not be safe to use**. In that case, the action must remain blocked until updated evidence arrives.

## 8. Decision caching and the freshness problem

Caching reduces PDP dependency and improves availability across flaky networks. However, **authorization decisions depend on many mutable inputs**: roles, memberships, ACLs, tenants, resource classification, MFA, approvals, policy versions, time, and token state.

### 8.1. Cache keys must distinguish actual requests

Conceptual key example:

```text
authz:
  subject=user_42
  tenant=tenant_A
  action=reports:read
  resource=report_57
  policyVersion=8
  entitlementVersion=23
  aclVersion=11
  contextClass=standard
```

A key like `role=analyst:action=read` is insufficient: two analysts in the same tenant may have different ACLs, and one user may hold different roles across tenants. `reports:read` must never be reused for `reports:export`.

**Important:** key components must come from trusted sources and capture **every factor that actually affects the policy**. For rapidly changing factors like MFA freshness, risk scores, or approvals, choose **not to cache `allow` decisions**.

### 8.2. TTL is bounded by authorization conditions

Suppose:

- Configured decision cache TTL is 60 seconds.
- Access token has 30 seconds remaining.
- MFA freshness has only 12 seconds remaining.
- Approval has 45 seconds remaining.

The valid TTL for a decision depending on these conditions must not exceed **the earliest expiration among all mandatory conditions**—12 seconds here—assuming other inputs remain stable.

```text
effectiveTTL <= min(
  configuredDecisionTTL,
  remainingTokenLifetime,
  remainingMfaFreshness,
  remainingApprovalLifetime,
  otherRelevantValidityBounds
)
```

This is only an **upper bound**, not a revocation guarantee. Roles and ACLs can be revoked right after a decision is cached; without invalidation or trustworthy version checks, an `allow` can still go stale within the TTL.

### 8.3. Stale-while-revalidate and stale-if-error

Serving stale cache entries can be acceptable for **public content**, yet dangerous for **authorization allow**:

- Never automatically serve expired `allow`s when the PDP times out.
- If policy approves a grace period for a specific action class, prove it does not violate revocation bounds or security invariants rather than applying a blanket rule.
- Caching `deny` within sensible bounds can be acceptable; overly long deny caches delay newly granted access (hurting availability/UX) but typically do not widen access.
- Caching responses per user/tenant does not remove object-ACL or field-level checks if cache hits bypass the PEP.

### 8.4. Cache failure is not a reason to permit

If Redis disconnects, the API must fall back to evaluating directly via trustworthy sources or return a safe error. Never write:

```ts
// WRONG: broken cache becomes allow.
const allowed = (await decisionCache.get(key)) ?? true;
```

Conversely, on a cache miss when the PDP is healthy, the API can compute a fresh decision. **Fail-closed does not require denying every cache miss**—it requires denying when *sufficient basis to decide no longer exists*.

## 9. Designing the PEP with strongly typed decisions

A dangerous bug pattern is collapsing every PDP response into a boolean, causing `null`, exceptions, or timeouts to accidentally evaluate as allow. Model states explicitly instead.

**Illustrative** TypeScript example—network, token, and attribute helpers must be implemented properly; this is not drop-in middleware.

```ts
type AuthzRequest = {
  subjectId: string;
  tenantId: string;
  action: "orders:read" | "orders:update" | "reports:export";
  resourceId: string;
  policyVersionHint?: string;
};

type ScopedAllow = {
  type: "allow";
  tenantId: string;
  resourceId: string;
  fields?: readonly string[];
  policyVersion: string;
};

type AuthzDecision =
  | ScopedAllow
  | { type: "deny"; reasonCode: string; policyVersion: string }
  | { type: "indeterminate"; reasonCode: string };

type Response = {
  status: number;
  body: { error?: string; data?: unknown };
};

async function resolveAuthorization(
  input: AuthzRequest,
  deadlineMs: number
): Promise<AuthzDecision> {
  try {
    const primary = await evaluatePrimaryPdp(input, deadlineMs);
    if (isWellFormedDecision(primary, input)) return primary;
  } catch (error) {
    recordPdpFailure(error);
  }

  // Use only a designed fallback source with matching security contract.
  const local = await evaluateVerifiedFallbackIfValid(input);
  if (local && isWellFormedDecision(local, input)) {
    return local;
  }
  return { type: "indeterminate", reasonCode: "authorization_unavailable" };
}

async function handleReadOrder(
  bearerToken: string,
  orderId: string
): Promise<Response> {
  // Authentication must verify token/issuer/audience/expiry.
  const principal = await verifyAccessTokenAndLoadPrincipal(bearerToken);
  if (!principal) {
    return { status: 401, body: { error: "unauthorized" } };
  }

  // Tenant from verified principal; never trust client-asserted tenantId.
  if (!principal.scopes.has("orders:read")) {
    return { status: 403, body: { error: "insufficient_scope" } };
  }

  const orderMeta = await findOrderMetadataWithinTenant(
    principal.tenantId, orderId
  );
  if (!orderMeta) {
    return { status: 404, body: { error: "not_found" } };
  }

  const decision = await resolveAuthorization({
    subjectId: principal.id,
    tenantId: principal.tenantId,
    action: "orders:read",
    resourceId: orderMeta.id
  }, 200);

  if (decision.type === "deny") {
    return { status: 403, body: { error: "forbidden" } };
  }
  if (decision.type !== "allow") {
    return { status: 503, body: { error: "authorization_unavailable" } };
  }

  // PEP verifies allow matches exact resource/tenant/action; static types
  // do not replace runtime validation of decision fields and policy version.
  if (decision.tenantId !== principal.tenantId ||
      decision.resourceId !== orderMeta.id) {
    return { status: 503, body: { error: "invalid_authorization_result" } };
  }

  const data = await loadAuthorizedOrderFields(
    principal.tenantId, orderMeta.id, decision.fields
  );
  return { status: 200, body: { data } };
}
```

**Real-world implementation requirements:**

- `evaluatePrimaryPdp` must authenticate the decision source and verify types/shapes, action/resource/tenant/policy version, and scope; never trust an unauthenticated `allow:true` JSON payload.
- `evaluateVerifiedFallbackIfValid` must check bundle version, expiry, current permissions, and context; **return `null` if evidence is insufficient**.
- `isWellFormedDecision` enforces structural and semantic invariants: an `allow` missing required fields must **never** be accepted.
- The snippet omits full object/ACL policies, refresh tokens, auditing, circuit breakers, transactions, and race handling; all must be implemented in production.
- Errors loading `principal` or `orderMeta` must be handled as data-source failures or confirmed `not found`; **never** turn a database timeout into either non-existence or `allow`.
- If `decision.fields` is provided, response projection must emit only granted fields; never let `undefined` default to returning all columns when policy requires field-level restriction.

### 9.1. Do not let fallback calls trigger a new outage

Fallbacks can also be slow or fail. Set a total decision deadline—for example, an illustrative 200 ms budget—and split time across primary and fallback. If primary consumes the whole deadline, fallback must not hang indefinitely. Never blindly retry a failing service, which causes **retry storms** and prolongs outages.

Good practice includes bounding concurrent fallback evaluations, isolating them in dedicated bulkheads, and tracking failure rates. When neither source can prove authorization, **return a safe error**.

## 10. Circuit breakers, timeouts, retries, and backpressure

Fail-closed is a **security** principle; circuit breakers and backpressure are **availability** tools preventing failure propagation.

| Technique | Purpose | Authorization note |
|---|---|---|
| **Timeout/deadline** | Prevent requests from waiting indefinitely on the PDP | Deadline exceeded = permission undetermined, never allow |
| **Circuit breaker** | Stop calling a failing service to avoid piling on load | When open, use a valid fallback or reject |
| **Bounded retry** | Handle brief/transient faults | Cap retries within the shared deadline |
| **Exponential backoff + jitter** | Spread out synchronized retry bursts | Do not stretch sensitive requests past limits |
| **Bulkhead** | Isolate resource pools across features | Do not let PDP outages starve public endpoints |
| **Rate limiting** | Cap traffic or abusive patterns | Distinguish 429 from 403/503; never replaces authorization |
| **Load shedding** | Shed excess load in a controlled manner | Reject before causing side effects |
| **Warm standby PDP** | Provide a standby decision source | Sync policies/attributes and enforce version checks |
| **Bounded queuing** | Defer non-immediate work | Jobs must carry grants and re-authorize at execution time |

### 10.1. Shared deadline

Hypothetical internal budget example:

```text
End-to-end API request deadline: 800 ms
  token/principal:               100 ms
  fetch attrs:                   150 ms
  primary PDP:                   120 ms
  fallback PDP:                  100 ms (only if budget remains)
  business operation:            250 ms
  reserve:                        80 ms
```

This breakdown is purely a mental model, not a universal specification. Deadlines must reflect p95/p99 distributions, retries, action priority, and SLAs.

Crucially, primary and fallback may run sequentially or in parallel depending on architecture, yet **a slow response from a failed path must never overwrite a finalized safe decision**. Cancellations, duplicate requests, and side effects require idempotency or proper transactions.

### 10.2. Distinguishing overload rejection from missing permission

If rate limiting blocks a caller, `429 Too Many Requests` is appropriate; during a PDP outage, `503` is appropriate. Both must **refuse to execute the action** when required conditions are unverified. Neither status replaces a policy decision when no fault exists.

For data mutations or role grants, client retries can duplicate side effects. Use idempotency keys or idempotent semantics, and re-enforce permissions on every retry under current policy.

## 11. Availability of auditing and security obligations

An `allow` decision may carry **obligations**: writing audit records, tagging export justification, capping row counts, requiring re-authentication, or emitting compliance events. What if the audit sink is unavailable?

Risk policy must dictate this behavior:

- For highly sensitive actions where **durable auditing is mandatory**, if durability cannot be guaranteed, the PEP must not execute the action.
- For actions permitting asynchronous auditing, use a durable outbox/queue with bounded retries and backlog monitoring. Proceed only while that mechanism still meets published audit requirements.
- For non-mandatory observability metrics, metric emission failures need not block requests, though they must never mask authorization failures.

A clean distinction:

```text
Authorization decision: ALLOW
Obligations: audit_durable = required
Audit enqueue: FAILED, no alternative durable path
=> DO NOT complete the action if policy requires pre-commit audit
```

If auditing occurs post-commit, evaluate crash-loss risks and adopt a transactional outbox or equivalent for actions requiring strong evidence.

**Never log access tokens, refresh tokens, session cookies, full sensitive policy inputs, PII, or signed URLs in audit records.** Log actor, tenant, action, classified resource ID, decision, reason code, policy version, and correlation ID with strict log access controls.

## 12. Permissions revoked during an outage

This is the hardest challenge of the fail-closed trade-off.

Suppose:

```text
10:00  User An holds reports:export permission
10:01  Access token issued, expires at 11:00
10:05  Admin revokes An's export permission
10:05  Invalidation event fails to reach a degraded region
10:06  An calls export with the old token in the degraded region
```

If the degraded region trusts only the token's old scopes or a cached `allow`, An can export data against policy. Valid token signatures and `exp` claims **do not guarantee current ACLs/roles remain valid**.

Compare strategies:

| Strategy | Availability during faults | Revocation responsiveness |
|---|---|---|
| Evaluate directly against source of truth | Drops when source fails | Depends on source consistency |
| PDP replicas syncing permission versions | Higher while replicas survive | Safe only within sync/ordering guarantees |
| Short-TTL decision cache | Improves cache hits | Still leaves a stale-allow window |
| Event-driven invalidation | Improves freshness | Events can drop or lag; needs versions and retries |
| Short-lived tokens + ACL checks | Limits token lifetime | Cannot replace current ACL revocation checks |
| No trustworthy permission source | Protected operations unavailable | Fail-closed; zero false allows from missing evidence |

No strategy can simultaneously remain **100% available across arbitrary network partitions** and **instantly reflect every revocation across all regions** without explicit consistency assumptions and limits. Publish a **revocation SLA and consistency model** per risk tier instead of promising "instant revocation" on top of eventual-consistency caches.

### 12.1. Permission versions/epochs

One option is maintaining `entitlementVersion` or `policyVersion` per subject/tenant. Whenever permissions change, the version increments; stale cache keys stop matching if PEPs/PDPs verify the latest version against a trusted source.

However, **versions only help if the decision point knows the current version**. An isolated region holding an old version cannot guess that access was revoked. Policy must specify for which actions—and for how long—snapshot evaluation may continue when version checks fail; high-risk actions generally must block.

### 12.2. Background jobs and TOCTOU

An export job might be accepted at 10:00 while authorized, yet run at 10:30 after revocation. Being `queued` is not a permanent `allow` decision.

Sensitive background jobs require:

1. Recording actor, tenant, action, resource, data scope, creation timestamp, and policy/grant reference.
2. Using an explicitly approved, bounded job grant or re-evaluating permissions when the worker runs.
3. Re-checking download permission on the job/file when the user fetches results.
4. Failing safely if required permission sources are down.
5. Defining deletion/revocation rules for generated files or signed URLs if privileges change afterward.

Never substitute a worker's broad technical privileges for the business authorization of the originating request.

## 13. Monitoring and SLOs: measure both availability and safety

Dashboards tracking only `HTTP 2xx rate` are insufficient. When failing open, 2xx rates rise while unauthorized grants spike dangerously.

Useful metrics:

| Metric | Meaning | Interpretation |
|---|---|---|
| `authz_primary_availability` | Share of valid decisions returned by primary PDP | Break down by region/action |
| `authz_fallback_usage` | Share of requests routed to fallback | Detects prolonged degraded mode |
| `authz_indeterminate_rate` | Rate of undecidable requests | Distinguish from business denials |
| `authz_latency_p95/p99` | Decision latency | Pinpoints timeouts/tail latency |
| `authz_attribute_error_rate` | Role/ACL/context provider error rate | Exposes fragile data sources |
| `authz_allow/deny_by_policy` | Decision distribution by action | Sudden allow spikes indicate misconfiguration |
| `policy_version_skew` | Version drift across PDPs | Spots stale instances |
| `revoke_propagation_ms` | Time for revocations to take effect | Validates consistency commitments |
| `circuit_breaker_open` | Breaker state | Indicates active degradation |
| `queue_backlog` | Pending jobs/audits | Tracks delayed-job and audit risk |
| `security_invariant_failures` | Count of tests/monitors catching unauthorized grants | Target must be 0 under tested conditions |

### 13.1. Designing two types of objectives

- **Availability SLO:** what fraction of **legitimate** requests are served on time when healthy and during single-component failures?
- **Security invariant:** how many requests receive `allow` violating tenant/ACL/scope/mandatory preconditions? Design target: **zero false allows**.

Never treat "false allow rate under 0.1%" as an acceptable routine target for sensitive data. Even a single false grant can cause a severe breach.

### 13.2. Logging during outages

Illustrative event:

```json
{
  "event": "authorization.decision",
  "actorId": "user_42",
  "tenantId": "tenant_A",
  "action": "reports:export",
  "resourceId": "report_57",
  "decision": "indeterminate",
  "enforcement": "blocked",
  "reasonCode": "pdp_timeout",
  "mode": "no_trusted_fallback",
  "policyVersion": "reports-v8",
  "correlationId": "req_d719"
}
```

Distinguish **decision** events from **enforcement** events: a request may be blocked because authorization was indeterminate. This prevents operations from confusing user `403`s with infrastructure `503`s.

## 14. Testing fail-closed behavior under component failures

A system can only claim fail-closed behavior after **directly testing failure scenarios** and observing zero unauthorized grants.

### 14.1. Test matrix

| Test case | Input / fault | Expected result |
|---|---|---|
| Positive control | Valid token, valid ACL/tenant, healthy PDP | Allowed within exact scope |
| Negative control | Valid token, missing ACL, healthy PDP | `403/404`, no data returned |
| Bad token signature/audience | Claims look like admin | `401`, claims ignored |
| PDP timeout | Legitimate user calls private API | Not executed without valid fallback; transient error returned |
| Malformed PDP JSON | `allow` missing resource/tenant or malformed | Never allowed |
| PDP returns `indeterminate` | Rule lacks mandatory attribute | Not executed |
| ACL store down | User has scope, but object ACL unverifiable | Do not read/modify object |
| Tenant resolver down | Cannot verify trusted active tenant | Reject client-asserted tenantId |
| MFA provider down | Restricted export requires fresh MFA | Never skip MFA requirement |
| Approval provider down | Privileged action requires approval | Never execute action |
| Expired policy bundle | Local PDP still holds stale bundle | Do not use past max age/version |
| Valid fallback policy | Local PDP + fresh attributes, right version | Matches primary decision |
| Fallback missing attributes | Local PDP has rules, missing fresh ACL | Never allow |
| Cached allow past TTL | PDP down with stale cached allow | Never reuse expired allow against policy |
| Cross-tenant cache key collision | Tenant B's cache requested by A | Never return B's data |
| ACL revoked during outage | Prior cached allow exists | Respect revocation SLA/bounds |
| PDP recovers | Service errors clear | Exit degraded mode, discard invalid caches |
| Retry storm | Thousands of requests during PDP outage | Bounded retries/concurrency, never fail-open |
| Delayed job execution | Role revoked before worker runs | Worker blocks or checks valid grant per policy |
| Audit sink down | Action requires mandatory audit | Do not complete without durable audit |
| Public endpoint | PDP down, endpoint needs no authz | Continues serving public content |
| Multi-tenant user | Concurrent requests across tenants on fallback | Never mix memberships/decisions |

### 14.2. Illustrative integration tests

Jest-style pseudocode requiring project-specific fixtures, mock PDP, and HTTP client:

```ts
describe("fail-closed authorization", () => {
  let f: TestFixture;

  beforeEach(async () => {
    await resetTestState();
    f = await createTwoTenantFixture();
  });

  it("positive control: healthy PDP and valid permission -> reads order", async () => {
    await fakePdp.setMode("healthy");
    const response = await apiAs(f.userAToken)
      .get("/orders/" + f.orderA);

    expect(response.status).toBe(200);
    expect(response.body.id).toBe(f.orderA);
  });

  it("PDP timeout without fallback -> does not read private object", async () => {
    await fakePdp.setMode("timeout");
    await disableTrustedFallbackForTest();

    const response = await apiAs(f.userAToken)
      .get("/orders/" + f.orderA);

    expect(response.status).toBe(503);
    expect(JSON.stringify(response.body)).not.toContain(f.secretMarkerA);
  });

  it("PDP outage does not let A read tenant B's order", async () => {
    await fakePdp.setMode("timeout");
    const response = await apiAs(f.userAToken)
      .get("/orders/" + f.orderB);

    expect([403, 404, 503]).toContain(response.status);
    expect(JSON.stringify(response.body)).not.toContain(f.secretMarkerB);
  });

  it("PDP timeout cannot update roles", async () => {
    const before = await readMembership(f.tenantA, f.memberA);
    await fakePdp.setMode("timeout");
    await disableTrustedFallbackForTest();

    const response = await apiAs(f.viewerAToken)
      .put("/tenants/" + f.tenantA + "/members/" + f.memberA + "/role")
      .send({ role: "tenant_admin" });

    expect([403, 503]).toContain(response.status);
    expect(await readMembership(f.tenantA, f.memberA)).toEqual(before);
  });

  it("public endpoint keeps serving when PDP fails", async () => {
    await fakePdp.setMode("timeout");
    const response = await api().get("/public/help");
    expect(response.status).toBe(200);
  });
});
```

This is **illustrative code**, not a runnable suite without fixtures, PDP mocks, and an HTTP client. In real tests, fault injection must not alter business endpoints in production-unrealistic ways; inject faults along real dependency boundaries and verify PEP behavior and side effects.

### 14.3. Test outcomes, not just status codes

A request returning `503` after writing to the database, enqueuing an export, sending an email, or emitting an event is still an authorization breach.

In every outage test, verify:

1. HTTP status and body contain zero sensitive data.
2. Zero unauthorized DB mutations; zero false `allow`s in audit logs.
3. Zero unauthorized enqueued jobs, exported files, or webhooks.
4. Zero `allow` decisions cached while PDP failed.
5. Zero cross-tenant, cross-user, or cross-resource cache hits.
6. Zero reuse of expired tokens or revoked roles.
7. Infrastructure failures remain visible in metrics/traces.
8. Public features and conditional fallbacks operate strictly within scope.

### 14.4. Chaos and fault injection

In **authorized test environments**, intentionally inject faults: add PDP latency, return 5xx, sever ACL store connections, introduce policy version skew, break Redis, stop audit sinks, run concurrent tenant workloads, or revoke roles mid-job.

A fault-injection scenario should specify start conditions, fault duration, acceptance criteria, abort triggers, and recovery steps. Never run destructive chaos tests in production without explicit approval and proper blast-radius controls.

## 15. Hands-on exercise: designing degraded mode for a multi-tenant SaaS

**Context:** An order-management SaaS serves tenants `alpha` and `beta` with roles `viewer`, `analyst`, and `tenant_admin`. Supported APIs:

```text
GET    /public/help
GET    /orders/{id}
GET    /orders
POST   /reports/export
PUT    /tenants/{tenantId}/members/{memberId}/role
GET    /exports/{jobId}/download
```

The system uses JWT access tokens with strict audience validation, a role/membership store, an ACL database, and a remote PDP. A local policy bundle can be distributed to API instances. Policy rules: `viewer` reads only granted orders; `analyst` exports reports within their tenant and permitted region; role assignment requires dedicated privileges and forbids self-escalation.

**Tasks:**

1. Diagram the PEP/PDP flow and attribute sources for subject, action, resource, and context. Mark which dependencies can go down.
2. Categorize endpoints: public, private read, export, privilege mutation, file download. Define behavior on PDP timeout for each group.
3. Specify `allow`, `deny`, `indeterminate`, HTTP mappings, and audit obligations.
4. Design local fallback: bundle source/version/max age, trusted role/ACL sources, context checks, and conditions **forbidding** fallback.
5. Design a decision cache (if used): keys by subject/action/resource/tenant, role/ACL/policy versions, TTL, and revocation handling. Test permission changes while an instance is offline.
6. Propose timeouts, circuit breakers, retries, and rate/concurrency limits to prevent cascades and retry storms.
7. Write tests for PDP outage, ACL store outage, expired tokens, user A reading order B, revoked roles, stale cached allows, queued export jobs, and public pages.
8. Verify DB, cache, queue, file storage, audits, and responses; prove zero unauthorized side effects.
9. Propose SLOs: legitimate request availability, p95/p99, authz indeterminate rate, policy version skew, and revocation propagation.
10. Write a PDP-outage runbook: root-cause triage, activating verified fallback, halting high-risk operations, monitoring, recovery, cache/queue reconciliation, and post-incident review.

**Passing criteria:** the team keeps public functionality and evidence-backed standby paths operational **while ensuring zero private/sensitive requests execute merely because the PDP or a permission source failed**.

## 16. Principles to remember

1. **Fail-closed means not executing protected actions when authorization evidence is missing**, not returning `403` on every error or shutting down the entire product.
2. **Availability and security can conflict when the PDP/ACL/identity provider goes down**; never resolve the conflict by defaulting to allow.
3. **A safe fallback must prove the same policy, scope, tenant, object, and context**, with explicit versioning/freshness/revocation rules; trusting unverified stale caches is disguised fail-open.
4. **Sensitive objects, writes, privilege grants, and exports require stricter controls than public endpoints**; degraded mode should shed features, not drop authorization.
5. **Timeouts, circuit breakers, bounded retries, and backpressure** prevent failure propagation, but never substitute for security decisions.
6. **Caches, tokens, background jobs, and audit obligations** must all participate in consistency and revocation lifecycles.
7. **Measure success by both legitimate request availability and the absence of false allows**, verified through fault injection, regression tests, metrics, and audits.
