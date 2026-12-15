# Cache Stampede in Authorization Systems

**Cache stampede** (also called *thundering herd* or *cache dogpile*) occurs when many requests simultaneously need a piece of data/answer from cache, yet the corresponding entry is missing, just expired, or was just invalidated. Instead of one request computing and sharing the result, hundreds of requests concurrently query the data source or run the same expensive calculation, causing overload and stretching response times.

In module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, this is a **Caching** chapter problem when optimizing authorization decisions by **subject, action, resource, and context**. Decisions may require looking up RBAC, ABAC, object-level permissions, tenants, policies, and authentication info; therefore, a burst of simultaneous cache misses can put heavy load on the policy engine, database, or permission relationship service.

The principle to hold throughout: **mitigating cache stampede is a performance optimization; authorization correctness always takes higher priority.** Specifically, never use a stale `ALLOW` decision to mask a cache incident if a role has been revoked or ABAC context has changed.

## Learning Objectives

After this lesson, learners can:

1. Explain why a hot key that just expired can trigger a surge of authorization decision recomputations.
2. Distinguish cache stampede from cache penetration, hot keys, stale authorization decisions, and cache invalidation bugs.
3. Apply request coalescing/singleflight, distributed locks, TTL jitter, concurrency limits, and overload handling.
4. Design a server-side permission check flow preserving tenant boundaries, scope, role/policy versions, and ABAC conditions during stampede handling.
5. Test concurrency, cache disconnection, permission revocation, and cache correctness after policy changes.

## 1. How does a cache stampede happen?

Suppose a dashboard repeatedly calls:

```text
authorize(user:u_42, action:project:read, resource:project:p_17,
          tenant:t_acme, policyRevision:v12)
```

A previous decision was cached for 20 seconds. Right when the entry expires, 300 requests arrive together. If each request sees `MISS` and independently calls the policy engine, the following occurs:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant Cache as Decision cache
    participant PDP as Policy engine / DB
    A->>Cache: GET key
    B->>Cache: GET key
    C->>Cache: GET key
    Cache-->>A: MISS
    Cache-->>B: MISS
    Cache-->>C: MISS
    A->>PDP: evaluate same decision
    B->>PDP: evaluate same decision
    C->>PDP: evaluate same decision
    PDP-->>A: ALLOW
    PDP-->>B: ALLOW
    PDP-->>C: ALLOW
```

Instead of one permission evaluation, the system runs three in the diagram; in reality with hundreds or thousands of requests, the waste is far larger. A policy often requires multiple reads of role assignments, group memberships, resource ACLs, resource attributes, and policy versions. As the DB slows under rising load, requests pile up further, triggering a cascading failure.

### 1.1. When stampedes commonly appear

- **Cold start:** system just deployed, cache is empty, heavy traffic hits endpoints simultaneously.
- **Synchronized TTL expiration:** many entries created at the same time (e.g., right after deployment) expire together.
- **Widespread invalidation:** admin updates a policy or role definition, forcing bulk decision keys to recompute.
- **Cache node failure or disconnection:** all instances fall back to the permission authority at the same moment.
- **An overly hot key:** many requests repeat the same check, e.g., a shared service principal on a shared resource; one miss causes a traffic spike.
- **List permission queries:** a single request checks permissions across hundreds of resources; parallel requests multiply policy engine calls.

An approximate model: if `N` concurrent requests miss the same key and one evaluation takes `L` milliseconds, a naive implementation can generate **roughly N evaluations** in that window. Request coalescing within *a single process* can reduce that to **one evaluation for the same key at the same moment on that process**, provided shared inputs and conditions are genuinely equivalent.

### 1.2. Distinguishing closely related cache problems

| Phenomenon | Symptom | Primary mitigation |
| --- | --- | --- |
| **Stampede** | Many requests miss the **same key** and recompute concurrently | Singleflight, distributed lease, concurrency limits |
| **Cache penetration** | Many nonexistent or uncacheable keys repeatedly miss | Input validation, query throttling, safe negative caching |
| **Hot key** | One key receives huge request volume, even on cache hit | Read optimization, load distribution, near-app caching |
| **Stale decision** | Cache hit yet `ALLOW/DENY` is no longer accurate | Revisions, invalidation, proper TTL, re-evaluation when needed |
| **Cache avalanche** | Large numbers of distinct keys expire or become unavailable together | TTL jitter, load distribution, controlled recovery |

These issues can occur simultaneously. For example, a policy change invalidates thousands of keys; on each hot key, many parallel requests miss. Both broad load distribution and per-key computation coalescing are needed.

## 2. Security constraints before optimizing

For authorization, a cache key cannot be just `userId` or `roleId`. Results are determined by the set of facts used by the policy:

```text
Decision = evaluate(
  subject, action, resource, tenant, scope,
  roleAssignments, resourceAttributes,
  policyVersion, authenticationContext, environment
)
```

For example, `u_42` holds `project_editor` on `p_17`, not on `p_19`. Coalescing by `(userId, action)` could let a request editing a document in `p_19` erroneously receive `p_17`'s `ALLOW` result. That is a BOLA/IDOR flaw from **wrongly coalescing objects**, worse than a slow system.

| Authorization component | Must be preserved when keying/coalescing requests |
| --- | --- |
| Subject | `principalId`, identity type, auth state, and delegation when policy uses it |
| Action | Normalized action name: `document:read` differs from `document:update` |
| Resource | Resource type, ID, tenant, scope, and required object-level relationships |
| Policy | Policy version, relevant role/permission definition versions |
| Permission state | Trusted revisions of role bindings, ACLs, and group memberships |
| ABAC | Resource attributes, MFA, network zone, time conditions, and other dynamic dependencies |

**Only coalesce requests permitted to share the exact same result at the same point in time.** When policies depend on nonces, quotas, usage counts, anti-fraud state, or one-time operations, results generally should not be shared/cached.

### 2.1. Three distinct sources of truth

1. **Identity:** every request must still authenticate its session/token per system mechanisms; decision caching does not replace this step.
2. **Permission state:** role assignments, ACLs, memberships, attributes, and policies are read from authoritative sources with appropriate consistency.
3. **Ephemeral results:** cached decisions are used only while the source-of-truth versions and context remain valid.

When an actor has `tenant_admin` revoked, an ongoing stampede is no reason to accept a stale `ALLOW`. If permission facts cannot be verified at request time, the system must handle the failure safely per policy—such as returning `503 Service Unavailable` for an infrastructure failure. Never turn infrastructure errors into `403` disguised as an evaluated policy denial.

## 3. Techniques to mitigate stampedes

### 3.1. Singleflight: coalescing concurrent requests within one instance

**Singleflight** or *request coalescing* tracks an in-flight `Promise` per key. The first request computes; subsequent requests for the same key **await the same Promise** instead of calling the policy engine again. Upon completion, the Promise must be removed from the in-flight map, even on failure.

```text
100 same-key requests on one instance
  -> 1 request becomes leader (computes)
  -> 99 follower requests wait for result
  -> 1 policy engine call (if same state)
```

Pros: simple to implement, requires no distributed locks. Limitation: with 8 instances, theoretically up to 8 leaders still run for the same key; meanwhile, authorization inputs must be normalized and tagged with trusted revisions **before** coalescing. If loading ACLs/roles prior to singleflight is the real bottleneck, revisit coalescing scope, batch lookups, or caching dependency data at matching consistency.

### 3.2. Distributed locks: coordinating across multiple instances

When multiple instances share Redis, a short per-key **lease** ensures only one instance recomputes and populates the cache:

```mermaid
flowchart TD
    A[Cache miss] --> B{Acquire lease for key?}
    B -- Yes --> C[Leader re-reads cache]
    C --> D{Valid entry already exists?}
    D -- Yes --> E[Use still-valid entry]
    E --> H
    D -- No --> F[Evaluate policy from trusted source]
    F --> G[Write entry with safe TTL/revision]
    G --> H[Release lease if still owned]
    B -- No --> I[Follower waits with bound + jitter]
    I --> J{Valid entry exists?}
    J -- Yes --> K[Return entry]
    J -- No --> L{Wait deadline reached?}
    L -- No --> I
    L -- Yes --> M[Fallback within load budget, or return temporarily unavailable]
```

With Redis, acquiring a lease typically uses `SET lockKey token NX PX leaseMs`. **The token must be random and unique per owner**; when releasing the lease, use an atomic compare-and-delete command so one instance never deletes another's lease. Leases must have an expiration to avoid deadlocks if a process crashes.

However, a lease expiring while the leader is still running can cause two instances to compute simultaneously; **distributed locks mainly reduce load, not guarantee exactly-once**. For shared state writes needing strong consistency, use versioning/fencing or compare-and-set on write. For authorization decisions, the security decision point remains trusted revisions/context, not whether a lock was won. Followers must never treat holding a lock or seeing a lock expire as proof of `ALLOW`.

Keep wait times bounded. When a leader is slow, do not let all followers fall back to evaluating simultaneously: that triggers a second stampede. Cap total fallback evaluations, return temporary errors, or apply backpressure per API availability requirements.

### 3.3. TTL jitter: preventing simultaneous expiration

If a fixed 60-second TTL is set on thousands of keys created together, they can expire together. TTL jitter randomizes TTL **without exceeding the safe bound**:

```text
maxAllowedTtl = min(configTtl, policyValidUntil - now, contextValidUntil - now)
actualTtl     = randomBetween(0.75 * maxAllowedTtl, maxAllowedTtl)
```

These bounds are illustrative; in real systems, consider permission expiration, authentication session, MFA expiration, and ABAC boundaries (e.g., end of business hours). Jitter spreads out expiration times, yet **does not legitimize stale results** and does not replace invalidation when policies/roles change.

### 3.4. Prewarming and proactive refresh

Popular decisions can be proactively populated after deployment or before peak load **when exact inputs, policy versions, and permission states are known**, avoiding cold starts. Never pre-generate `ALLOW` simply because a user usually has access; prewarming must go through the exact same policy engine and checks as real request paths.

With multi-tenancy, prewarming can create heavy load and leak data if keys are unisolated. Bound key counts, query budgets, and the prewarming process's permissions.

### 3.5. Concurrency limits, queues, and load shedding

Singleflight deduplicates **on the same key**; if 10,000 requests ask 10,000 distinct keys, it barely reduces load. Then you need:

- **Semaphore/concurrency limit** bounding concurrent policy evaluations per instance or system-wide.
- **Bounded-size and bounded-timeout queues** to prevent unbounded memory growth.
- **Rate limiting** by principal, tenant, endpoint, and caller where appropriate, preventing one tenant from starving resources.
- **Batch evaluation** when the policy engine supports checking multiple resources at once while still enforcing per-resource checks.
- **Circuit breaker** for failing permission services, paired with a safe fallback; never default to `ALLOW`.

If processing budgets are exceeded, return `429` when callers exceed limits or `503` when the service lacks capacity. Distinguish these errors from policy-denied `403`.

### 3.6. Should stale-while-revalidate be used?

For ordinary caches, `stale-while-revalidate` returns old data immediately and recomputes in the background, reducing stampedes. **For authorization decisions, this is a high-risk technique.**

If an admin revokes a role at 10:00:05 while a stale `ALLOW` continues being served during revalidation, the user retains unauthorized access. Therefore:

| Result type | When stale | Handling approach |
| --- | --- | --- |
| `ALLOW` for sensitive actions | Could grant revoked permissions | **Do not serve stale; check fresh from trusted source** |
| `ALLOW` for low-sensitivity operations | Still risks wrong scope or context | Consider only if policy explicitly allows bounded staleness and required revisions/context are verified |
| `DENY` | Might deny a newly authorized user | Use only if grant delay is acceptable and policy denials are distinguished from system errors |
| Errors/timeouts | Not an authorization decision | Never cache as `ALLOW`; return error/fallback per policy |

Across most data-write/edit/delete endpoints, role admin operations, and sensitive resource accesses, choose **bounded waiting for fresh results or fail closed** rather than serving stale `ALLOW`.

## 4. Implementing safe singleflight on the server

The following TypeScript example uses `Map<string, Promise<Decision>>` to coalesce in-flight evaluations within one instance. This is **illustrative code**, not a production-ready drop-in library:

```ts
type Decision = {
  effect: "allow" | "deny";
  cacheable: boolean;
  obligations: string[];
  validUntilMs: number;
};

const inFlight = new Map<string, Promise<Decision>>();

async function singleflight(
  key: string,
  work: () => Promise<Decision>
): Promise<Decision> {
  const running = inFlight.get(key);
  if (running) return running;

  const task = work();
  inFlight.set(key, task);
  try {
    return await task;
  } finally {
    if (inFlight.get(key) === task) inFlight.delete(key);
  }
}

async function authorize(
  authenticated: AuthenticatedRequest,
  action: string,
  resourceRef: ResourceRef
): Promise<Decision> {
  // Derive tenant from authenticated identity, read sufficiently fresh policy/revisions;
  // check scope, ABAC, and tenant boundaries before building cache key.
  const facts = await loadTrustedAuthzFacts(authenticated, action, resourceRef);

  if (facts.sensitiveAction || !facts.dependenciesKnown) {
    return policyEngine.evaluate(facts); // Do not cache or use stale ALLOW.
  }

  const key = "authz:v4:" + sha256(canonicalJson({
    tenantId: facts.tenantId,
    principal: facts.principal,
    action: facts.action,
    resource: facts.resourceIdentity,
    scope: facts.scope,
    principalRevision: facts.principalRevision,
    resourceRevision: facts.resourceRevision,
    policyRevision: facts.policyRevision,
    context: facts.policyRelevantContext
  }));

  async function readValidCache(): Promise<Decision | null> {
    try {
      const entry = await cache.get(key);
      if (entry && entry.expiresAtMs > Date.now()) return entry.decision;
    } catch (err) {
      metrics.increment("authz_cache_read_error");
    }
    return null;
  }

  const hit = await readValidCache();
  if (hit) return hit;

  return singleflight(key, async () => {
    // Double-check: another request may have populated the cache.
    const secondHit = await readValidCache();
    if (secondHit) return secondHit;

    // Policy engine errors must propagate as proper system errors,
    // never silently converted into ALLOW.
    const decision = await policyEngine.evaluate(facts);
    const maxTtlMs = 3_000; // Illustrative, not a general recommended TTL.
    const hardExpiryMs = Math.min(
      Date.now() + maxTtlMs,
      decision.validUntilMs,
      facts.contextValidUntilMs
    );
    // Jitter only shortens lifetime; preserves hard expiration bound.
    const ttlMs = Math.floor(
      (hardExpiryMs - Date.now()) * (0.75 + Math.random() * 0.25)
    );

    if (decision.cacheable && decision.obligations.length === 0 &&
        ttlMs > 0) {
      const expiresAtMs = Math.min(hardExpiryMs, Date.now() + ttlMs);
      const writeTtlMs = Math.floor(expiresAtMs - Date.now());
      try {
        if (writeTtlMs > 0) {
          await cache.set(key,
            { decision, expiresAtMs },
            { ttlMs: writeTtlMs }
          );
        }
      } catch (err) {
        metrics.increment("authz_cache_write_error");
      }
    }
    return decision;
  });
}
```

**Understand the limitations of the example:**

1. `loadTrustedAuthzFacts` may itself be an expensive step prior to singleflight. Measure the exact bottleneck; data reads can be batched or coalesced if request equivalence is certain, yet never coalesce blindly before authentication/tenant checks.
2. `Map` lives in process memory: across parallel instances, each instance has its own leader. Track in-flight key counts, bound resources, and consider distributed leases if the policy engine is a scarce resource.
3. Revisions in keys help only if they are **sufficiently fresh**. If a role was revoked yet `facts.principalRevision` is still read from a lagging replica, cache can return a wrong `ALLOW`. For immediate revocation, use consistent snapshots or appropriate direct checks.
4. Cache keys must distinguish context affecting results; time-bounded info must cap `validUntilMs`. Never put tokens, passwords, or raw sensitive data in keys.
5. `ALLOW` with `obligations` (e.g., mandatory re-authentication or approval logging) skips caching in the example to avoid forgetting obligations.
6. Sharing a Promise does not exempt timeouts, cancellation, or follower limits. If the policy engine stops responding, release resources and return an appropriate error.

### 4.1. Variant with distributed lease

A multi-instance implementation approach:

```text
1. GET decisionKey, check TTL + revision.
2. If MISS, attempt SET lockKey randomToken NX PX leaseMs.
3. Leader:
     - GET decisionKey again (double-check).
     - Evaluate against sufficiently fresh facts.
     - Write decision only for matching key/revision, with safe TTL.
     - Release lease via atomic compare-token-and-delete.
4. Follower:
     - Wait briefly with jitter and a deadline.
     - GET decisionKey again and verify revision + expiry.
     - If deadline expires, take bounded fallback or return temporary error.
```

Never use distributed locks as an authorization mechanism: holding a lock **grants no extra permissions**, and followers **must never default to `ALLOW`** just because a leader started computing. If both Redis and the policy engine fail, protect resources by refusing risky operations or returning infrastructure errors.

## 5. When granting or revoking permissions triggers a stampede

Changes to roles, ACLs, group memberships, resource attributes, or policies can invalidate many decision keys. Below is the desired sequence after a **revoke**:

```text
T0: authorize(u_42, document:update, doc_17) = ALLOW
    cache holds key with principalRev=81.

T1: Admin revokes u_42's project_editor on p_17.
    Transaction commits: assignment revoked,
    principalRev increments from 81 to 82; audit/outbox written.

T2: 200 requests to update doc_17 arrive simultaneously.
    Each request authenticates and reads sufficiently fresh revision (=82).
    New key differs from rev=81 key => MISS.

T3: Singleflight/lease lets few requests evaluate new policy.
    New decision = DENY; followers receive valid DENY.

T4: Invalidation event cleans up rev=81 key; TTL also clears old cache.
```

In practice, if revision at `T2` is still read from a lagging replica or invalidation arrives late, anti-stampede mechanisms **cannot fix** stale decision bugs. Define post-revoke consistency guarantees before picking solutions: for high privileges, the check path must ensure revoked `ALLOW`s are never reused.

Conversely, a **grant** can cause a stale `DENY` negative cache to block a newly authorized user. While typically less severe than stale `ALLOW`, it still impacts correctness and user experience. Revisions and invalidation must apply in both directions.

### 5.1. Why you must never turn off permission checks under overload

A common anti-pattern:

```ts
// WRONG: cache/PDP failure is not proof of granted permission.
if (cacheUnavailable || policyTimeout) {
  return { effect: "allow" };
}
```

Proper recovery separates the paths:

- **Cache fails, policy engine healthy:** evaluate directly under bounded concurrency.
- **Cache healthy, entry expired:** never serve stale `ALLOW` for sensitive operations; run a fresh check.
- **Policy engine or permission facts unavailable:** never fabricate an allow decision; return an error or deny per fail-closed policy.
- **Request denied by policy:** return appropriate `403`, logging/auditing the exact denial type.

Slowness is an operational issue; skipping authorization turns a performance incident into a security breach.

## 6. Monitoring and diagnostics

Low `cache_hit_rate` alone does not prove a stampede, since many unique requests also miss. Correlate **same-key misses** with **actual policy evaluations**.

| Metric | Meaning |
| --- | --- |
| `authz_cache_hit_rate`, `authz_cache_miss_rate` | Observe cache health per endpoint/tenant |
| `authz_singleflight_leader_total` | How many times an instance actually recomputed a key |
| `authz_singleflight_join_total` | Number of requests coalesced waiting on a leader |
| `authz_singleflight_wait_ms` | Follower wait duration, especially p95/p99 |
| `authz_policy_eval_total`, `authz_policy_eval_ms` | Load and latency of policy engine/DB |
| `authz_inflight_keys`, `authz_waiters` | Count of keys being computed and waiting followers |
| `authz_lock_acquire_failed_total`, `authz_lease_expired_total` | Contention and distributed lease issues |
| `authz_invalidation_delay_ms`, `authz_stale_decision_detected_total` | Permission state freshness and security risk |
| `authz_overload_reject_total`, `authz_cache_error_total` | Backpressure and cache infrastructure errors |

Example: if 500 requests miss the same key within 100 ms and the policy engine executes 500 identical evaluations, that clearly signals a stampede. If policies still enforce properly yet p99 rises, optimize concurrency. If old decisions continue being served after revoke, that is a **correctness bug taking top priority**.

For logs, correlate `request_id`, `trace_id`, `tenant_id`, action, resource type, revision, and status (`cache_hit`/`singleflight_follower`/`policy_evaluated`). Never log raw JWTs, session tokens, or sensitive payloads; use minimized identifiers/values per logging policy. Audit role grant/revoke operations at the source of change, independent of cache hits/misses.

## 7. Testing strategy

Tests must verify both **efficiency on concurrent misses** and **accurate permission enforcement**:

| Scenario | Expected result |
| --- | --- |
| 100 same-key requests, same permission snapshot, empty cache on one instance | One leader evaluates; followers share result; does not trigger 100 policy engine calls |
| 100 requests differing in user/resource/action/tenant | No cross-key coalescing; per-target results |
| Multiple keys' TTLs expire simultaneously | Recomputation load is spread via jitter/concurrency caps; DB does not crash |
| Leader errors or times out | Waiting requests receive appropriate error; in-flight entry is removed for retry |
| Leader process crashes under distributed lease | Lease expires; followers recover within bounds, no infinite deadlock |
| Lease expires before leader completes | Do not treat lock as exactly-once; cache writes gated by revision/TTL |
| Role revoked while cache holds `ALLOW` | New requests per consistency SLA must `DENY`, even during stampede |
| Role granted while cache holds `DENY` | New permission takes effect within published time bound |
| Resource moves from `draft` to `locked` | Does not coalesce/reuse `ALLOW` under old resource revision |
| Cache disconnected | Policy engine called through limiter; never defaults to `ALLOW` |
| Policy engine also unavailable | Zero unauthorized access; infra errors reported properly |
| ABAC with MFA expiry or time cutoff | Cached entries and singleflight do not exceed condition expiry |

### 7.1. Concurrency test example

Test snippet illustrating a simple `singleflight` mechanism:

```ts
it("coalesces 100 same-key requests into one policy evaluation", async () => {
  let evaluations = 0;
  const gate = deferred<void>(); // Test-controlled Promise.

  const work = async (): Promise<Decision> => {
    evaluations++;
    await gate.promise;
    return {
      effect: "allow",
      cacheable: true,
      obligations: [],
      validUntilMs: Date.now() + 1_000
    };
  };

  const requests = Array.from({ length: 100 }, () =>
    singleflight("tenantA:user42:document17:read:v12", work)
  );

  expect(evaluations).toBe(1);
  gate.resolve();
  const results = await Promise.all(requests);
  expect(results).toHaveLength(100);
  expect(results.every(x => x.effect === "allow")).toBe(true);
});
```

This test illustrates **Promise coalescing**, not endpoint authorization safety. Integration tests must actually create principals, tenants, role assignments, resources, policies, and caches; then fire concurrent requests through the server while changing roles/ACLs between waves to verify **effective permissions**, especially BOLA/IDOR and cross-tenant access.

### 7.2. Case study exercise

A SaaS system has two tenants `t_red` and `t_blue`. User `u_8` has `project_editor` on `t_red/project:p_1`. The system caches `document:update` decisions with a 30-second TTL across 6 API instances and shared Redis.

Scenario:

1. 600 requests to edit `doc_A` arrive right as the cached `ALLOW` expires.
2. Immediately afterward, an admin revokes `project_editor` and emits an invalidation event, yet the event worker lags by 5 seconds.
3. Another request attempts to edit `t_blue`'s `doc_B` using the same local `userId`.
4. Redis loses connectivity for 10 seconds; the policy engine remains up but can safely handle only 50 concurrent evaluations.

**Task:** Propose cache keys, stampede mitigation strategies, and API responses across all four steps. Explain how to prove the system never returns a wrong `ALLOW` after revocation.

**Reference answer:** Keys must distinguish tenant, subject, action, resource, scope, ABAC state, and policy/assignment revisions. Using singleflight per instance reduces evaluations for one key from 600 down to roughly 6 at most during overlap; distributed leases can cut it further. After revocation, old decisions are rejected when the server reads the new revision from a sufficiently consistent source; delayed invalidation events must never justify serving stale `ALLOW`. Requests in `t_blue` must undergo independent tenant checks and be denied if unauthorized. When Redis fails, use a limiter allowing at most 50 concurrent evaluations, while remaining requests wait with a deadline or receive `503`; never return `ALLOW` because the cache is unavailable.

## 8. Key takeaways

**Cache stampedes** generate duplicate evaluations when caches simultaneously miss or get invalidated. Key tools include **singleflight**, **time-bounded distributed leases**, **TTL jitter**, **batch evaluation**, and **load limiting**. In authorization systems, any request coalescing must use keys accurately representing **subject – action – resource – context – tenant – policy/permission versions**. Never serve stale `ALLOW` for sensitive operations, never treat cache errors as access grants, and never let overload protections bypass server-side checks.
