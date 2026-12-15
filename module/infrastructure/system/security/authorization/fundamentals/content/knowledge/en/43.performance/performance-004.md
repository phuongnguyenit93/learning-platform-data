# Local decision cache: Accelerating authorization decisions per application

## 1. What is a local decision cache?

Each time an API receives a request, the system may need to authenticate the subject, fetch membership, roles, ACLs, resource attributes, and policy versions, and evaluate **subject – action – resource – context**. When many identical requests arrive, recomputing everything can increase latency, Policy Decision Point (PDP) call counts, and database load.

A **local decision cache** is a cache placed **directly inside the process (in-process) of an API, worker, or PDP instance**, temporarily storing evaluated authorization decision results—typically `ALLOW` or `DENY`—so equivalent requests can reuse them quickly.

Example:

~~~text
An reads document/41 in tenant Acme.
API-1 queries the PDP and receives ALLOW under policy v12, ACL revision 7.
API-1 caches ALLOW locally for a short duration.

An calls again with the same action, object, and matching context.
API-1 can reuse ALLOW if all dependencies remain valid.

Admin revokes An's read permission on document/41.
ACL revision increments to 8.
API-1 must not use revision 7's ALLOW to permit new access
if the product requires new permissions to take effect after commit.
~~~

This lesson belongs to the **Performance** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Performance optimization **must never trade away least privilege, tenant isolation, server-side enforcement, and auditability**. A cache is a copy of a security decision, not a new source of truth.

After this lesson, learners can:

- Distinguish a local decision cache (L1), distributed cache (L2), permission attribute cache, and single-request memoization.
- Identify cases safe to cache versus cases requiring re-evaluation.
- Design cache keys that never mix subjects, tenants, actions, resources, policies, or contexts.
- Combine TTLs, permission versioning, invalidation, and revocation lag bounds.
- Handle cache, PDP, event bus, multi-instance, concurrency, race, and cache stampede failures.
- Measure performance via hit ratio, p95/p99 latency, and PDP call count without ignoring security metrics.
- Write tests proving the cache creates no bypasses across RBAC, ABAC, ACL, or tenant boundaries.

## 2. Why do authorization decisions take time?

An authorization check typically involves multiple steps:

~~~mermaid
flowchart LR
  A[API request] --> B[PEP]
  B --> C[PDP]
  C --> D[PIP membership/roles]
  C --> E[PIP resource/ACL]
  C --> F[Policy bundle]
  D --> G[Decision]
  E --> G
  F --> G
  G --> B
~~~

Logical example:

~~~text
authorize(
  subject = user-An,
  action = document.read,
  resource = document/41,
  context = {
    tenant: Acme,
    membership: ACTIVE,
    classification: INTERNAL,
    sessionAssurance: NORMAL
  }
) = ALLOW
~~~

Costs can lie in network hops to the PDP, RBAC/ACL queries, directory calls, building policy inputs, evaluating rules, or serialization. If the same document is read repeatedly by the same subject, a valid decision cache can cut these costs.

However, many decisions **look similar without being equivalent**. For instance, user An with `document.read` vs. user Binh with the same action but a different ACL; an object in another tenant sharing the same numeric ID; or a new session with different step-up assurance. Caching must respect every factor that alters the outcome.

## 3. Local decision cache compared to other cache tiers

| Type | Where stored | Contents | Points to watch |
| --- | --- | --- | --- |
| Per-request memoization | Inside a single request context | Repeated computations within that request | Expires when request ends, easiest to bound |
| **L1 local decision cache** | RAM of one API/PDP process | ALLOW/DENY and metadata | Extremely fast, but not shared or auto-invalidated across nodes |
| L2 distributed decision cache | Redis or shared cache service | Computed decisions | Incurs network hop and requires proper keys/invalidation |
| PIP attribute cache | RAM/Redis/DB cache | Roles, membership, ACLs, resource attributes | Stale permission facts can still yield wrong new decisions |
| Policy bundle cache | Local PDP | Policy definitions/versions | Must know when a new version is activated |
| Response/data cache | API/CDN/browser | Permission-filtered data | Risk of leaking data across subjects/tenants even when decision cache is right |

A common pattern:

~~~text
Request -> Authenticate -> Resolve resource/context
        -> L1 decision cache?
             Valid HIT -> Decision
             MISS -> L2/PDP -> Decision -> L1 (if cacheable)
        -> PEP enforces on ALLOW
~~~

Each API instance maintains **its own** cache. Deleting a key in Redis does not guarantee API-1 and API-2 have cleared their L1 copies. Restarting API-1 also does not cause API-2 to flush its cache.

**Do not confuse performance caches with granted permissions.** A past ALLOW result does not automatically remain valid for a new request if the underlying permission facts have changed.

## 4. Conditions for safely reusing a decision

This can be expressed as:

~~~text
D = authorize(S, A, R, C, P, F)

S = authenticated subject
A = specific action
R = specific resource, including tenant/owner/ACL
C = context affecting permissions
P = policy version and evaluation semantics
F = permission facts and relevant revisions
~~~

A cache entry is safe only when the new request uses **the same decision function and equivalent facts** under the system's policy. There are three primary risks:

1. **Collision/scope mixing:** two requests with different permissions generate the same key.
2. **Staleness:** the key used to be right, but roles, ACLs, resource state, or policy have changed.
3. **Enforcement bypass:** the API returns data or performs side effects from cache while skipping authentication, tenant scope, token expiry, or mandatory permission checkpoints.

An important invariant:

~~~text
cacheHitMayBeUsed(request, entry) ONLY IF
  authenticationIsCurrentlyValid(request)
  AND sameVerifiedAuthorizationScope(request, entry)
  AND allDecisionDependenciesStillAcceptablyFresh(entry)
  AND cacheEntryIntegrityAndExpiryAreValid(entry)
  AND actionAllowsCachingUnderSecurityPolicy(request.action)
~~~

If any of these conditions cannot be proven, **treat as a cache miss and re-evaluate**, or block the action if a mandatory permission source is unavailable. Never treat missing verification as ALLOW.

## 5. Designing a cache key with full security dimensions

A logical key can include:

~~~text
authz:l1:v2:
  tenant={verifiedTenantId}:
  subject={authenticatedSubjectId}:
  sessionScope={verifiedSessionOrDelegationRef}:
  action={registeredAction}:
  resourceType={type}:
  resourceId={verifiedResourceId}:
  membershipRev={membershipRevision}:
  policyRev={policyRevision}:
  resourceAuthzRev={resourceAuthorizationRevision}:
  context={contextFingerprint}
~~~

In implementation, a key can be a fingerprint/HMAC of a structured canonical representation rather than long string concatenation. Note:

| Component | Why needed |
| --- | --- |
| Subject ID | An's permissions must not be reused for Binh |
| Verified tenant | An in Acme cannot use Beta's ALLOW |
| Action | `document.read` differs from `document.export` and `document.delete` |
| Resource type and ID | `document/41` differs from `payment/41` |
| Effective membership/role revision | Revoked roles no longer use old permissions |
| Policy version | Changed rules do not reuse decisions from prior policies |
| Resource authorization revision | Changes to ACL, owner, or classification must stale out old entries |
| Context fingerprint | IP, session assurance, risk, purpose, etc. can change outcomes |
| Identity/delegation/session scope if relevant | Decisions for one session/delegation do not apply automatically to another |

**Never take tenant, role, or subject from a client-submitted body** to construct keys. The PEP must obtain them from verified sessions/tokens and trusted permission sources; resource IDs must be resolved within actual tenant/resource scope.

Do not store raw access tokens, cookies, emails, account numbers, or sensitive identities in keys or metrics. When hashing, use canonical encoding, unambiguous field separators, and an appropriate hash function; **hashing does not automatically make data secret** without access controls or an HMAC key when required.

## 6. Examples of weak keys causing severe vulnerabilities

### Only role + action

~~~text
key = "EDITOR:document.read"
~~~

Binh having role EDITOR to read document/41 does not imply An or Binh can read document/42. ACL, owner, classification, and tenant have been dropped from the key.

### Only subject + resource ID

~~~text
key = "user-An:41"
~~~

An ALLOW for `document.read` could be mistakenly reused on `document.delete`. ID `41` might also belong to a different resource type or tenant.

### Only user + action + resource, omitting version

~~~text
key = "user-An:document.read:doc-41"
~~~

An admin revokes the role/ACL, yet the cache continues returning ALLOW until TTL expires. If near-instant or post-commit revocation is required, this key is insufficient.

### Trusting client-supplied context

~~~text
key = req.headers["X-Tenant-Id"] + ":" + req.body.userId
~~~

Clients can alter tenant/user to forge keys or collide with cache scopes. Building the key server-side is **insufficient** if the underlying inputs were never verified.

### Ignoring resource state

~~~text
document/41 is DRAFT -> user allowed to update
document/41 becomes LOCKED -> cached UPDATE decision still ALLOW
~~~

A decision cache must depend on states/conditions that enable the policy. For rapidly changing resources, revisions, very short TTLs, or no caching may be required.

## 7. Choosing which decision types to cache

Many policy engines return `ALLOW`, `DENY`, and `ERROR/INDETERMINATE`.

| Decision | Should it be cached? | Notes |
| --- | --- | --- |
| **ALLOW** | Only if dependencies are stable and meet revocation contract | Highest security risk when stale |
| **DENY** | Possible, if key and freshness are right | Stale DENY hurts usability after permission is granted |
| **ERROR/INDETERMINATE** | Usually **do not** cache as a permission decision | Must distinguish service errors, never turn into persistent ALLOW or DENY |
| **CHALLENGE/STEP_UP_REQUIRED** | Only per explicit contract, usually short or uncached | Session assurance may change immediately after step-up |
| **NOT_APPLICABLE** | Not a permission by itself; must follow combining/default policy | Unmatched cannot be treated as ALLOW |

**Default deny and fail closed:** without a trustworthy ALLOW, the PEP must not execute the action. However, avoid hiding incident data by converting `PDP_TIMEOUT` into `DENY` and caching DENY for several minutes.

Some engines return obligations like redaction, audit requirements, or transaction limits. If ALLOW comes with mandatory obligations, the cache must ensure obligations still apply to that **exact resource/context** and that the PEP enforces them; never cache just the ALLOW bit while dropping field-filtering obligations.

## 8. Not all actions cache the same way

| Action or scenario | Handling guidance |
| --- | --- |
| Reading low-sensitivity data with stable conditions | Can use short L1 TTL and revisions |
| Reading internal documents with ACLs | Cache only if distinguishing object/tenant/ACL revision and meeting revocation |
| Search/list | Caching collection permission alone is insufficient; every hit, count, and facet must obey permissions |
| Export | Check permissions over the entire dataset and at appropriate job/download times |
| Granting/revoking roles, publishing policies | Typically check authoritative source directly, avoid stale ALLOW |
| Money transfer, transaction approval, sensitive deletion | Check permissions and state near commit time; do not rely solely on L1 |
| Decisions depending on IP/risk/step-up/session age | Do not cache, or bind context and very tight expiry |
| Expired resource/share link | Never reuse cached ALLOW past capability/grant expiry |
| Unknown policy or missing required attributes | ERROR/fail closed, never generate default ALLOW |

There is no universal TTL "right for every action." The system must maintain a **cacheability map** by sensitivity and consistency requirements. If all dependencies of an ABAC rule cannot be accurately represented, the safe choice is to **skip caching** for that decision.

## 9. TTL only limits duration, it does not guarantee instant revocation

**Time-To-Live (TTL)** is the maximum configured time an entry may be stored/used. For instance, `TTL=5 seconds` means an ALLOW may be reused for nearly 5 seconds after source facts change if no other invalidation mechanism exists.

Distinguish:

- **Entry expiry:** when the local cache stops using the entry.
- **Role/grant expiry:** when the business permission expires.
- **Access token/session expiry:** when the credential is no longer valid.
- **Policy freshness deadline:** the maximum data age allowed.
- **Revocation commit:** when the permission is revoked at the source of truth.

A time-valid TTL is usually capped by:

~~~text
effectiveTTL = min(
  configuredDecisionTTL,
  tokenExpiresAt - now,
  sessionExpiresAt - now,
  grantExpiresAt - now,
  policyFreshnessDeadline - now,
  relevantContextDeadline - now
)
~~~

This formula applies to applicable bounds; if a mandatory bound is unknown, never assume infinity. Do not cache entries with zero or negative TTL; treat them as a cache miss/uncacheable.

**Important:** shortening TTL only shrinks the risk window; it does not prove every new request after revocation is blocked. For actions requiring post-commit revocation, check revisions/state from a sufficiently consistent source or evaluate directly.

## 10. Versioned decision caches: avoiding stale permission results

One way to control staleness is binding cached decisions to **revisions** that increment when permission facts change.

~~~text
Before An's role is revoked:
  membershipRevision = 7
  policyRevision     = 12
  resourceAclRevision= 3
  key = (An, Acme, document.read, doc-41, m7, p12, acl3)
  value = ALLOW

After role is revoked:
  membershipRevision = 8
  key = (An, Acme, document.read, doc-41, m8, p12, acl3)
  value = DENY
~~~

The `ALLOW(m7)` entry may remain in RAM until TTL/LRU evicts it, yet a new request **reading revision m8 from the authoritative source** will not hit it.

Revisions may include:

| Revision | When does it change? | Scope |
| --- | --- | --- |
| `membership_revision` | User gains/loses role, membership status changes | Subject × tenant |
| `role_definition_revision` | Role -> permission mapping changes | Role/tenant or policy scope |
| `policy_revision` | RBAC/ABAC rules, combining, or defaults change | Tenant/global policy |
| `resource_authz_revision` | ACL, owner, classification, visibility change | Object or object group |
| `group_revision` | Group membership/hierarchy changes | Affected groups and subjects |
| `session_revision` | Session/credential revoked per policy | Session/subject |

It is not necessary to maintain every physical revision separately. A composite **authz epoch** can work if proven to increment on every relevant change. An overly broad epoch causes excessive cache misses; an overly narrow epoch misses events and creates unauthorized grants.

**Warning:** if the revision itself is read from a stale local cache, versioned keys do not solve revocation. Effective security depends on the consistency of the revision source at request time.

## 11. Revocation consistency is a requirement prior to optimization

Explicitly define permission latency SLAs/SLOs:

| Requirement level | Example | Is local cache suitable? |
| --- | --- | --- |
| Current permission at commit point | Granting admin, transferring money, sensitive deletion | Must not rely solely on L1; verify trusted source within transaction boundary |
| New requests right after revocation commit must deny | Accessing highly sensitive data | Requires sufficiently strong revision/authz consistency; local TTL alone fails |
| Short defined stale window acceptable | Certain low-sensitivity read APIs | L1 with short TTL, event invalidation, and lag measurement |
| No authorization facts | Truly public documents | Regular data caching allowed; avoid user-specific decision caching |

"Permission change took effect" usually means **after the permission transaction committed**, not merely when an admin clicked Save or an event hit a queue. Decide how requirements apply to requests started before commit, new requests after commit, active streams, and async jobs.

Never promise **absolute instant revocation** solely via event broadcasts. Event pipelines carry latency and can drop or lag; if strong guarantees are needed, use an authoritative mechanism at request/commit time and define behavior when that mechanism disconnects.

## 12. Event-driven invalidation across multiple processes

In a deployment with multiple API instances:

~~~mermaid
flowchart TD
  A[Admin changes role or ACL] --> B[DB transaction and revision]
  B --> C[Transactional outbox]
  C --> D[Event broker]
  D --> E[API-1 L1 invalidate]
  D --> F[API-2 L1 invalidate]
  D --> G[API-3 L1 invalidate]
  E --> H[Requests on API-1]
  F --> I[Requests on API-2]
  G --> J[Requests on API-3]
~~~

An illustrative event:

~~~json
{
  "event_id": "evt-821",
  "event_type": "authorization.membership_changed",
  "subject_ref": "user-An",
  "tenant_ref": "tenant-Acme",
  "previous_revision": 7,
  "new_revision": 8,
  "committed_at": "2026-11-28T09:02:00Z",
  "change_id": "chg-32"
}
~~~

Do not include raw tokens, full role lists, or sensitive document data in events meant solely for invalidation.

### Common pitfall: message broker consumer groups

In many queue systems, **consumers sharing a consumer group split messages among themselves**. If API-1 receives an event and API-2 does not, API-2's L1 cache stays stale. For every node to receive invalidations, use an appropriate **fan-out/broadcast** mechanism (e.g., per-instance subscription), or have nodes read authoritative revisions directly instead of relying on events. Best-effort pub/sub still does not prove events reliably reach every node.

### Operational requirements

- Events are emitted only after permission changes commit, typically via a transactional outbox.
- Consumers must be **idempotent** because messages can duplicate.
- If event v8 arrives before v7, never downgrade revision from v8 to v7.
- Newly started nodes must initialize revision state reliably rather than assuming they received prior history.
- For offline nodes or disconnected buses, enforce TTL/freshness deadlines or authoritative checks; never serve ALLOW indefinitely.
- Multi-region setups must account for replication lag and cross-region request routing.
- Monitor lag from `committed_at` until nodes stop using old versions.

**Eviction cleans caches and speeds reactions; authoritative revisions enforce correctness.** The two mechanisms usually complement each other.

## 13. Race between cache fill and permission revocation

Consider this sequence:

~~~text
T1  Request A reads membership revision=7 and finds permission granted.
T2  A calls PDP; evaluation takes a long time.
T3  Admin revokes role, commits revision=8.
T4  Consumer clears cache for user-An.
T5  A finally returns ALLOW and writes to local cache.
~~~

If the key lacks a revision, an evicted ALLOW can **reappear** after invalidation. This is a cache-fill race.

Mitigations:

1. **Versioned keys:** results computed on revision 7 are written only under key m7; new requests reading revision 8 will not touch m7.
2. **Fencing/generations:** if the local cache tracks a generation counter, writes succeed only if the generation still matches the start of evaluation.
3. **Recheck revision at store or side-effect time:** needed when stronger consistency is required.
4. **Never overwrite newer revisions with older events:** use compare-and-set or max revision in consumers.
5. **Measure decision age:** events/metrics detect evaluations that took longer than allowed.

Versioned keys **do not automatically cancel Request A that started before the role was revoked**. For sensitive writes, recheck permissions near commit time, or use locks/resource versions to prevent TOCTOU.

## 14. Local caches must never skip access token checks

A severe flaw:

~~~text
09:10 An's token is valid. Cache stores ALLOW with 15-minute TTL.
09:15 Access token expires.
09:17 API returns ALLOW from local cache without verifying current token.
~~~

Here the cache has become an authentication bypass. The right order:

~~~text
Request
  -> Verify token/session, required issuer/audience/expiry/revocation
  -> Verify subject and tenant
  -> Resolve resource and unskippable facts
  -> Check appropriate revision/context
  -> Read local decision cache
  -> On cache miss: evaluate via PDP
  -> PEP executes only on a valid ALLOW decision
~~~

If a JWT contains a revoked role yet has not expired, verifying the JWT alone does not prove the role is still active. Check membership/revisions or enforce revocation per SLA. If using opaque tokens/introspection, caching `active=true` also requires its own lifetime and invalidation policy.

For multi-tenant users, a token scoped to Acme must not allow reading Beta objects; local caches must never erode this boundary.

## 15. Avoid caching rapidly changing ABAC context

RBAC is generally more stable than ABAC conditions such as:

- Time: readable only during business hours.
- IP/network: permitted only from approved networks.
- Device: only from managed devices or with device trust.
- Risk score: risk level shifting mid-session.
- Step-up: sensitive action requiring recent heightened authentication.
- Resource state: payment locked, document classification changed.
- Temporary grant: sharing permission expiring at a specific timestamp.

Example:

~~~text
allowExport =
    roleAllows("report.export")
    AND subject.tenant_id == report.tenant_id
    AND context.device_trust == "MANAGED"
    AND context.risk_level != "HIGH"
    AND now < share.expires_at
~~~

If the cache key has only subject/action/report without device trust, risk, and expiry, an old ALLOW can be misapplied in an unsafe new context.

Handling strategies:

1. **Do not cache** actions with hard-to-model or highly volatile conditions.
2. Use a controlled canonical context fingerprint when decision-affecting attributes remain stable within the TTL.
3. Cap TTL by the shortest remaining lifetime of step-up, grant, policy, and session.
4. When attributes depend on real-time services, use authoritative versions/freshness tokens.
5. Keep "mandatory current" checks in the PEP or at commit for sensitive operations.

Avoid logging or putting plaintext IPs, risk scores, or device identifiers in cache keys/metrics unless necessary.

## 16. Cache keys and unresolved resources

Some requests supply a `documentId` belonging to another tenant or not existing at all. If the cache key uses an unverified ID and L1 returns ALLOW before resolving the resource, an attacker may exploit namespace, owner, tenant, or resource-type confusion.

A safer path:

~~~text
input documentId from client
  -> resolve document under verified tenant/scope
  -> acquire trusted resource id, tenant, authz revision
  -> derive key and evaluate rule
~~~

Depending on the architecture, resource resolution facts may be cached with proper namespace/tenant/version and bounded freshness to optimize performance. However, an `ALLOW` result may only be used for the exact resource valid under protected boundaries. Re-created objects reusing old IDs or transferred tenants/owners must render previous cache entries inapplicable.

For nested routes `/projects/:projectId/tasks/:taskId`, verify the task belongs to the verified project. Never substitute a project ALLOW for permissions on a task with its own ACL.

## 17. Fact consistency before caching

A decision can be wrong at computation time if the PIP reads roles from a lagging replica while reading ACLs from a fresh source. Caching will **amplify** that error for the lifetime of the entry.

Design options:

- Read fact snapshots from sources with consistency matching action requirements.
- If policies/versions have dependencies, specify which revisions form a valid snapshot.
- With multi-store setups, consider version vectors, a composite authz epoch, or conservative rechecks.
- If the PIP cannot supply valid facts, return `ERROR/INDETERMINATE` instead of permitting.
- Record policy version, membership revision, and resource authorization revision with decisions for traceability.
- Avoid updating membership in one transaction and incrementing revision in another; if a crash occurs in between, keys may keep pointing to stale facts.

Updating membership and revision in the same transaction:

~~~sql
BEGIN;

DELETE FROM tenant_user_roles
WHERE tenant_id = :verified_tenant_id
  AND user_id = :target_user_id
  AND role_id = :role_id;

-- In real code, verify affected row count and policy to
-- increment revision only when a real change occurred.
UPDATE tenant_memberships
SET authz_revision = authz_revision + 1
WHERE tenant_id = :verified_tenant_id
  AND user_id = :target_user_id;

INSERT INTO authz_outbox (
  event_id, event_type, tenant_id, subject_id, created_at
) VALUES (
  :event_id,
  'membership.authorization_changed',
  :verified_tenant_id,
  :target_user_id,
  CURRENT_TIMESTAMP
);

COMMIT;
~~~

This SQL only illustrates the atomicity principle. A real system must verify the actor has permission to modify roles, update the right tenant, avoid races, and handle commit conflicts. The outbox emits events post-commit; events sent to other nodes do not replace the requirement for authoritative revisions.

## 18. TypeScript example: a local decision cache

The following pseudocode illustrates separating authentication, reading permission versions, building keys, and caching only valid decisions. Services are application-provided abstractions, not a specific library.

~~~ts
type Decision = "ALLOW" | "DENY" | "ERROR";

type VerifiedRequestContext = {
  subjectId: string;
  verifiedTenantId: string;
  authenticated: true;
  sessionExpiresAtMs: number;
  contextFingerprint: string;
};

type AuthzSnapshot = {
  kind: "OK";
  membershipActive: boolean;
  membershipRevision: number;
  policyRevision: number;
  resourceRevision: number;
  facts: unknown;
  freshnessDeadlineMs: number;
};

type SnapshotResult = AuthzSnapshot | { kind: "UNAVAILABLE" };

type CacheEntry = {
  decision: "ALLOW" | "DENY";
  expiresAtMs: number;
};

const localDecisionCache = new Map<string, CacheEntry>();

function keyOf(parts: {
  tenant: string;
  subject: string;
  action: string;
  resourceType: string;
  resourceId: string;
  membershipRev: number;
  policyRev: number;
  resourceRev: number;
  context: string;
}): string {
  // Demo serialization; production should use canonical encoding,
  // length bounds, fingerprint/HMAC where appropriate, and bounded LRU.
  return JSON.stringify(parts);
}

async function authorizeWithL1(
  ctx: VerifiedRequestContext,
  action: string,
  resourceId: string,
  nowMs: number
): Promise<Decision> {
  // PEP already verified token and ensured ctx is truly trusted.
  // Never cache when session is expired.
  if (!ctx.authenticated || nowMs >= ctx.sessionExpiresAtMs) {
    return "DENY";
  }

  const resource = await resourceRepo.findWithinTenant(
    resourceId,
    ctx.verifiedTenantId
  );
  if (!resource) return "DENY";

  // Snapshot source must satisfy the action's consistency requirement.
  const snapshot: SnapshotResult = await authzSource.readSnapshot({
    subjectId: ctx.subjectId,
    tenantId: ctx.verifiedTenantId,
    resourceId: resource.id,
    action
  });

  if (snapshot.kind === "UNAVAILABLE") return "ERROR";
  if (!snapshot.membershipActive) return "DENY";

  const key = keyOf({
    tenant: ctx.verifiedTenantId,
    subject: ctx.subjectId,
    action,
    resourceType: resource.type,
    resourceId: resource.id,
    membershipRev: snapshot.membershipRevision,
    policyRev: snapshot.policyRevision,
    resourceRev: snapshot.resourceRevision,
    context: ctx.contextFingerprint
  });

  const cached = localDecisionCache.get(key);
  if (cached && cached.expiresAtMs > nowMs) {
    return cached.decision;
  }

  const result: Decision = await policyEvaluator.evaluate({
    subjectId: ctx.subjectId,
    action,
    resource,
    context: ctx,
    verifiedFacts: snapshot.facts,
    policyVersion: snapshot.policyRevision
  });

  const deadlineMs = Math.min(
    nowMs + 3000,
    ctx.sessionExpiresAtMs,
    snapshot.freshnessDeadlineMs
  );

  if (
    (result === "ALLOW" || result === "DENY") &&
    deadlineMs > nowMs &&
    isCacheableAction(action)
  ) {
    localDecisionCache.set(key, {
      decision: result,
      expiresAtMs: deadlineMs
    });
  }

  return result;
}
~~~

Key takeaways:

1. The example assumes `VerifiedRequestContext` was established **after verifying credentials**. Real handlers must distinguish authentication errors (usually 401) from policy DENYs (403/404); `DENY` in this function is an internal decision only.
2. `readSnapshot` must fetch current permissions with the needed consistency. If it merely reads a stale attribute L1, decisions can still be stale.
3. A local `Map` demonstrates the mechanism and is **unsuitable for production** without size bounds, eviction, metrics, and invalidation.
4. `3 seconds` is a hypothetical illustrative TTL, not a default recommendation.
5. If a sensitive action requires commit-time rechecks, this function **does not replace** that step.
6. If the token expires earlier than the session, enforce the token deadline too, or verify tokens on every request before calling this function.
7. Policy ERROR results must never be cached as ALLOW or DENY; cache backend failures need a safe fallback path.

Production designs can use bounded LRU caches with TTLs and concurrency-safe libraries. In multi-threaded runtimes, ensure updates, invalidations, and generation checks have no data races.

## 19. Eviction, memory limits, and cold starts

Local caches are fast but consume RAM in every instance. Performance/operational issues:

- **Unbounded growth:** every user/resource/action combination creates a new entry, risking OOM.
- **High cardinality:** distinct IP/time/risk per request creates unique keys with low hit ratios.
- **Cold start:** newly started/restarted nodes start empty, sending a burst of requests to the PDP.
- **Thundering herd:** when TTL expires, many requests call the PDP simultaneously for the same key.
- **Tenant hot spot:** a noisy tenant can evict entries belonging to other tenants.
- **Garbage collection:** oversized entries and keys increase GC pauses and worsen p99 latency.

Countermeasures:

1. Configure max entry counts/total capacity, favoring LRU/size-aware eviction.
2. Use short TTLs and **never set long TTLs just to boost hit ratio**.
3. Single-flight/request coalescing for the same key and generation to avoid duplicate concurrent PDP evaluations.
4. Add modest expiry jitter to avoid synchronized request storms.
5. Enforce per-tenant limits or reasonable quotas under skewed load.
6. Avoid storing raw policy inputs, tokens, or objects with personal data inside cache entries.
7. Accept misses on node startup; never restore ALLOW decisions from unverified disk state.

**Optimizing hit ratio is less important than preventing stale ALLOWs.** When full, evicting an entry is safe if a miss triggers proper re-evaluation.

## 20. Cache stampedes, single-flight, and timeouts

Suppose 100 identical requests hit API-1 right as an ALLOW TTL expires. If all 100 call the PDP, load spikes even though caching was meant to reduce load.

A **single-flight** mechanism can coalesce requests for the same cache key so only one evaluates while others await the decision. However:

- Never coalesce requests with different subjects, tenants, actions, resources, or contexts.
- Never wait indefinitely; enforce timeouts and waiter limits.
- If permissions change mid-evaluation, bind the result to the proper revision/generation.
- Never let a PDP error be cached permanently and served as a DENY decision.
- Handle cancellation carefully: one client disconnecting must not arbitrarily cancel valid waiting requests.
- For critical actions, skip single-flight or recheck permissions before commit.

Stale-while-revalidate can help **public data**, yet is not inherently safe for **ALLOW** authorization decisions: returning a stale ALLOW during refresh can re-grant revoked access. Never enable stale-while-revalidate for authorization without a formal policy bounding acceptable risk.

## 21. Negative caching and non-existent outcomes

Caching `DENY` can cut load when a user repeatedly makes unauthorized requests. Yet two cases must be distinguished:

1. The resource truly does not exist.
2. The resource exists, but the user lacks permission to know it exists.

If the system returns 404 for both, do not store `NOT_FOUND` under a key **shared across all users**, which could leak the distinction or wrongly block someone newly granted access.

Example:

~~~text
An lacks access to doc-41 -> DENY is cached.
Admin shares doc-41 with An -> grant revision increments.
An reads again with the new revision key -> must re-evaluate, possibly ALLOW.
~~~

If the DENY cache omits grant/ACL revisions, An can remain blocked long after receiving access. This is an operational consistency bug that can break business workflows.

Never cache a `PDP_UNAVAILABLE` as `NOT_FOUND` and pretend the object does not exist. Keep error states separate, emit safe metrics/audits, and retry appropriately.

## 22. Decision cache does not replace field filtering and data cache

An ALLOW for `employee.read` does not mean the user may view `salary`, `bankAccount`, `managerNotes`, or `isAdmin`. Separate:

~~~text
canReadEmployee(subject, employee) -> ALLOW
canReadField(subject, employee, "salary") -> DENY
~~~

If object-level ALLOW is cached and the serializer dumps the full entity, field-level authorization vulnerabilities remain.

For response/data caches:

- Never key private multi-user responses solely by URL.
- Partition by tenant, subject, field permissions, and policy/resource revisions when content depends on them.
- After role/ACL changes, response caches can stay stale even if the decision cache was invalidated.
- Lists, searches, counts, facets, snippets, and exports must filter by permissions **before computing/displaying** derived data.
- Never let an ALLOW for `document.read` authorize `document.export` or `document.delete`.

For highly sensitive data, disabling response caching (e.g., `no-store` policy) can be simpler and safer than complex distributed invalidation. Decision caches and data caches must be reviewed **independently**.

## 23. L1 and L2: hybrid model

Some systems place an L1 local cache in front of L2 Redis, backed by the PDP:

~~~text
1. Authentication/verified context
2. Load authoritative revisions required by action
3. Lookup L1(key)
4. If miss -> lookup L2(key)
5. If miss -> evaluate PDP -> store L2/L1 if allowed
6. PEP executes only on valid ALLOW
~~~

Benefits: L1 avoids Redis network hops; L2 shares results across nodes. Yet this complicates invalidation:

- Deleting L2 does not automatically clear L1.
- L1 can hold wrong entries even after L2 is updated.
- L2 caches can mix tenants if keys lack scope.
- Per-node consumers can drop events.
- Local clocks can drift between nodes, affecting TTL/expiry.
- Replicating L1 across N instances increases total memory N-fold.

If strong revocation guarantees are required and you already must query an authoritative revision source per request, **measure the actual benefit**: checking a lightweight revision vs. full PDP may still pay off, or dropping L1 and optimizing policy/PIP may prove simpler.

## 24. Performance: what should be measured?

Speed metrics:

| Metric | Meaning |
| --- | --- |
| L1 hit ratio | Share of lookups finding a valid entry in local cache |
| L2 hit ratio | Share of lookups resolved by shared cache after L1 miss |
| PDP call rate | Actual evaluations per second |
| Authorization latency p50/p95/p99 | Latency from starting permission check until result |
| Invalidation latency | Time from permission commit until nodes stop using old revision |
| Entry age at hit | Age of reused decisions |
| Cache evictions | Entries removed due to capacity/TTL/revision |
| Memory footprint / GC pause | RAM usage and garbage collection impact |
| Stampede/concurrent misses | Concurrent requests recomputing the same key |
| PDP error rate | Can reveal whether cache is masking outages or causing load spikes on miss |

**Security and correctness** indicators are equally vital:

- Were any ALLOW decisions returned after role/ACL revocation past SLA?
- Did any cross-tenant cache hits occur?
- Were any revision fields or policy versions missing on cache reads?
- Were invalidation events delayed/lost, or did any node stay un-updated?
- Was any sensitive action executed solely on a cached ALLOW?
- Did any audit records omit policy version, decision source, or scope facts?

Never include raw user IDs, tokens, resource IDs, or policies containing secrets in metric labels due to cardinality and privacy. Use action categories, decision outcomes, tenant tiers (if appropriate), and cache statuses.

## 25. Benchmarking a local cache properly

A benchmark should include at least four states:

1. **No cache baseline:** current PDP/PIP, realistic data, and policies.
2. **Warm local cache:** matching eligible request mix with valid entries populated.
3. **Cold/miss-heavy workload:** varied objects/users/actions with low L1 hit ratio.
4. **Invalidation-heavy workload:** continuous role/ACL/policy changes causing frequent misses and events.

Hold workload, node count, query profile, tenant count, permission distribution, and policy complexity constant across runs. Track p50, p95, and p99 instead of averages alone.

Questions to ask:

- Does L1 actually help when the PDP runs in the same process?
- When keys contain multiple revisions, does the hit ratio stay high enough?
- Does fetching revisions every request cost more than running the PDP?
- Does adding RAM cause GC pauses to degrade p99?
- When an admin revokes roles in bulk, do cache misses/PDP calls spike dangerously?
- Does caching `DENY` improve things meaningfully, or only create stale DENYs after new grants?
- When the broker disconnects, does behavior still satisfy the revocation SLA?

**Performance benchmarks do not replace authorization testing.** A cache design is successful only when it improves latency/load **and** preserves expected security behavior.

## 26. Auditing and troubleshooting when decisions come from L1

A cache hit does not waive required auditing. For sensitive operations, the system still needs traceability into who did what, on which resource, under which policy, and with what outcome.

Example internal audit event:

~~~json
{
  "event_type": "authorization.decision",
  "request_id": "req-711",
  "subject_ref": "user-pseudo-An",
  "tenant_ref": "tenant-Acme",
  "action": "document.read",
  "resource_ref": "document-pseudo-41",
  "decision": "ALLOW",
  "decision_source": "LOCAL_L1_CACHE",
  "policy_version": "v12",
  "membership_revision": 8,
  "resource_authz_revision": 3,
  "cache_entry_age_ms": 410,
  "outcome": "served"
}
~~~

Audit logging frequency depends on policy and purpose; every sensitive action may require its own event, whereas low-risk actions might sample performance telemetry. Never **omit mandatory audits** simply because the result came from cache.

For policy DENYs versus permission-source ERRORs, keep distinct reason codes. When returning 404 to hide resource existence, client responses may look identical, yet authorized internal logs still need sufficient investigative detail.

Do not log raw tokens, cookies, document contents, or sensitive full policy inputs. If cache entries contain sensitive data, heap/core dump procedures also require proper access controls and retention.

## 27. Testing local decision cache correctness

Minimum fixture:

~~~text
Tenant Acme:
  An   -> VIEWER, active
  Binh -> EDITOR, active
  doc-41  -> owner=An, classification=INTERNAL
  doc-42  -> owner=Binh, read ACL for Binh only
  doc-43  -> owner=Binh, read ACL for An and Binh

Tenant Beta:
  Dung -> TENANT_ADMIN, active
  doc-51 -> owner=Dung

Infrastructure:
  API-1, API-2 each have separate L1
  Optional Redis L2
  PDP/PIP can return errors
  Event bus can delay, duplicate, reorder
~~~

Test matrix:

| Scenario | Expected outcome |
| --- | --- |
| An reads doc-41 twice on API-1 | Second read may hit L1 and remains authorized |
| Binh calls An's same action/ID | Does not reuse An's ALLOW |
| An reads doc-42 after reading doc-41 | Does not reuse doc-41's ALLOW |
| An reads doc-43 shared via ACL | ALLOW if all other conditions hold |
| An reads doc-51 in Beta | DENY, no cross-tenant access |
| An uses `document.read` first, then `document.delete` | Does not reuse ALLOW for another action |
| An's role revoked after ALLOW cached | New request obeys revocation contract |
| doc-43 ACL revoked | Old revision decision does not grant access |
| Policy v12 changes to v13 | Does not apply v12 decision to v13 rules |
| Document moves DRAFT to LOCKED | Old update decision no longer valid |
| Event v8 arrives before v7 | Consumer does not regress version |
| API-2 consumer offline | No stale ALLOW past freshness deadline |
| Eviction occurs then stale request returns ALLOW | Cache-fill race does not resurrect revoked permission |
| An's JWT expired while L1 still has ALLOW | Must reject credential, never bypass authentication |
| Step-up session expires | Does not use old context fingerprint to approve sensitive action |
| PIP timeout | ERROR/fail closed; no fallback ALLOW |
| PDP timeout on cache miss | Never return stale ALLOW outside policy |
| L1 cache full | Evicts safely, misses re-evaluate |
| Multiple requests miss same key | Single-flight properly scoped, no deadlocks |
| HR response cached, viewer hits same URL | Never serve response/data cache across permissions |
| New role granted while old DENY is cached | Fresh revision triggers re-evaluation and ALLOW when eligible |
| Nested project/task mismatch | No grant based on different parent ID |
| Batch/export includes cross-tenant item | Forbidden item neither leaked nor modified |
| Payment/role.grant action right at revocation | Rechecked at commit as required |
| Newly restarted node with no event history | Still reads valid versions/trusted sources |
| Cache backend or invalidation pipeline fails | Does not fail open; emits appropriate metrics/audits |

## 28. Testing races and consistency with a controlled clock

A useful test can simulate:

~~~text
1. Seed user-An with access to doc-41, membership revision=7.
2. Request R1 reads revision=7 then pauses before writing cache.
3. Admin revokes access: DB commits revision=8.
4. Deliver invalidate event v8 to API-1.
5. Resume R1 and let it attempt to write ALLOW(m7).
6. Request R2 starts after commit; must read revision=8.
7. Assert R2 does not use ALLOW(m7), result follows policy.
8. For sensitive actions, assert transaction does not commit unauthorized changes.
~~~

Other properties to test:

- Exact boundary at TTL expiry: `now >= expiresAt` is a miss.
- Clock skew between API-1 and API-2, token/session/grant expiry boundaries.
- L1 eviction at capacity and absence of memory leaks.
- Races between `get(key)`, `invalidate(key)`, and `set(key)`, avoiding overwriting newer generations.
- Reordered and duplicate events per subject/tenant.
- Failover/rolling deploys with multiple policy versions; decisions record the engine's actual policy version.
- Bulk role definition updates, leaving no inherited role mappings stale.
- Resource growth within the same tenant and multi-tenant ID collisions.

**Never assert solely** that `cache.invalidate` was called. Call the real API or closely simulate the PEP/PDP flow, then prove data is not leaked and side effects do not occur.

## 29. Hands-on exercise: building a security-bounded L1 cache

API design:

~~~text
GET    /documents/:id
PATCH  /documents/:id
POST   /documents/:id/export

Roles: VIEWER, EDITOR
Tenants: Acme, Beta
Resource attributes: owner, ACL, classification, state
Policy: default deny
~~~

Requirements:

1. Implement `authorize(subject, action, resource, context)` for read/update/export; tenant is always mandatory.
2. Choose which decisions can be cached in L1 and which actions require direct checks.
3. Design keys with subject, tenant, action, resource ID/type, policy/membership/ACL revisions, and appropriate context.
4. Use bounded TTL/LRU and never cache ERROR; distinguish ALLOW from DENY.
5. Inside role/ACL change transactions, atomically increment revision and write to outbox.
6. Design invalidation for **every API instance**, not just one consumer in a shared competing group.
7. Verify access token/session before lookup; cap TTL by credential and grant expiry.
8. Write a race test where a stale revision's ALLOW fill arrives after revocation.
9. Write no-cache/cold-cache/warm-cache benchmarks measuring p95/p99, PDP call rate, memory, and event lag.
10. Test cross-tenant, stale DENY after grant, field-level responses, search/export, and side effects on sensitive actions.

### Pre-deployment checklist

- Is L1 understood as a **per-process** cache rather than cluster-wide state?
- Does the cache key cover every dependency that can change the decision?
- Are subject/tenant/resource and versions verified server-side?
- Have revocation consistency requirements and actions forbidding stale ALLOW been defined?
- Is TTL capped by token/session/grant/ABAC expirations?
- Are duplicate, missing, out-of-order events, offline consumers, and new nodes handled?
- Are cache-fill races, request concurrency, and thundering herds mitigated?
- Does the cache have bounded memory and eviction without sacrificing correctness?
- Do PDP/PIP errors return ERROR and fail closed instead of falling back to ALLOW?
- Is cached ALLOW guaranteed not to bypass field filtering, search trimming, or object authorization?
- Do audits and metrics record policy version, decision source, and invalidation lag without leaking tokens?
- Do negative integration tests prove no cross-tenant leaks and no unauthorized commits?

**Remember:** **A local decision cache speeds up a previously computed decision; it does not grant new permissions.** L1 is safe only when keys faithfully represent **subject – action – resource – context**, all relevant policy/role/ACL versions stay fresh to the required consistency level, credentials remain valid, and the PEP executes solely on trustworthy ALLOWs. TTLs, LRU, and broadcast invalidation are performance tools; they do not replace authoritative permission sources, fail-closed handling, auditing, and revocation testing.
