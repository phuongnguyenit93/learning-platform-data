# Authorization decision cache: Authorization Decision Cache

In an application with many APIs, each request may need to answer the question: **is this subject allowed to perform this action on this resource, in the current context?** If the decision relies on multiple role tables, object-level permissions, tenant relationships, and ABAC policies, repeated computation can create high latency and load. An **authorization decision cache** temporarily stores an authorization evaluation result for reuse under equivalent conditions.

This lesson belongs to the **Caching** chapter of `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Within the **subject – action – resource – context** authorization module, the content connects RBAC, ABAC, object/tenant-level permissions, server-side enforcement, policy management, auditing, and access vulnerability testing.

The core point: an `allow` result can only be reused when **all facts that could change the decision remain true**. Caching speeds up a check; it does not replace the source of truth for permissions and does not make permissions valid on its own.

## Learning Objectives

After this lesson, learners can:

1. Distinguish an authorization decision cache from an authentication session cache, effective permissions cache, and resource data cache.
2. Identify all factors that make up a safe cache key for RBAC, ABAC, object-level permissions, and multi-tenant systems.
3. Choose when to cache, TTL duration, and invalidation strategy based on the system's consistency requirements.
4. Design a server-side check flow capable of handling cache misses, permission changes, cache failures, and high-sensitivity requests.
5. Test for common bugs such as cross-tenant access, BOLA/IDOR, revoked permissions still allowed by cache, and cache poisoning.

## 1. What does the cache decide and where?

The authorization function conceptually takes the form:

```text
authorize(subject, action, resource, context, policyState)
  -> ALLOW | DENY
```

Example:

```text
subject    = user:u_42 (tenant=t_alpha)
action     = document:update
resource   = document:doc_17 (tenant=t_alpha, owner=u_42)
context    = MFA verified, business hours, document status=draft
policy     = version v12
decision   = ALLOW
```

If user `u_42` sends a second request under the same conditions, reusing `ALLOW` can be considered. However, if the document transitions to `locked`, the account has a role revoked, or the time moves outside business hours, the old result may be wrong.

| Cache type | Stored data | Question to pay attention to |
| --- | --- | --- |
| Authentication/session cache | Verified identity or login session | Is the session still valid? Has the token been revoked? |
| Role/membership cache | List of roles, groups, permissions attached to a subject | Have memberships or permission scopes changed? |
| Resource data cache | Owner, tenant, status, parent-child relationships | Has metadata affecting the policy changed? |
| **Authorization decision cache** | `allow/deny` result for a set of inputs | **Are all facts used to make the decision still equivalent?** |

It must not be inferred that **authenticated** means **authorized**. A cache of `GET /documents/doc_17` also does not by itself prove the API caller is allowed to view the content: the server must still enforce authorization policies.

### 1.1. Common cache layers

- **Within a single request (request-scoped memoization):** reuses a decision when the same operation is checked multiple times during processing of one request. Short-lived scope, easy to control; must still ensure facts are not mutated between uses.
- **Within a single process (in-memory cache):** saves round-trips, but each instance has its own cache. When permissions change, invalidating across all instances is a distributed problem.
- **Shared cache (Redis or equivalent system):** shared by multiple instances, convenient for TTL and coordinating invalidation; must still handle network errors, race conditions, and consistency policies.
- **Cache at gateway/edge:** only suitable when the gateway has sufficient trusted information and shares the same policy as the server. Do not use a public HTTP response cache to store personalized decisions without controlling keys, headers, and user scope.

A standard flow:

```mermaid
flowchart TD
    A[Request arrives at server] --> B[Authenticate session and determine trusted tenant]
    B --> C[Load authorization facts and relevant revisions]
    C --> D{Inputs safe to cache?}
    D -- No --> E[Policy engine evaluates directly]
    D -- Yes --> F[Build full cache key]
    F --> G{Cache hit still valid?}
    G -- Yes --> H[Apply cached decision]
    G -- No --> E
    E --> I[Apply decision]
    I --> J{Result eligible to store?}
    J -- Yes --> K[Store short-term with appropriate TTL]
    J -- No --> L[Do not cache]
```

## 2. What makes a decision reusable?

The result does not depend only on the user's role. The decision can be viewed as:

```text
D = f(principal, action, resource, tenant, scope,
      memberships, roleBindings, resourceAttributes,
      environment, policyVersion, authenticationContext)
```

For a cache hit to be accurate, every component that `f` actually uses must remain **meaningfully unchanged**. This has two sides:

- **Must not be misused for another entity:** `allow` for `u_42` must not be granted to `u_43`; permissions in `t_alpha` must not be used in `t_beta`.
- **Must not be used after dependent facts change:** when a role is revoked, a document owner changes, a policy is updated, or an ABAC condition expires, the old decision must be re-evaluated according to consistency requirements.

For example, `project_editor` is allowed `document:update` **only when** the document belongs to a project where that person is granted the role and `status=draft`. Caching by `(userId, action)` would allow editing any document, because it ignores `projectId`, `documentId`, and `status`. Caching by `(userId, roleId)` even omits the action.

### 2.1. Choosing fields for the cache key

| Group | Fields to distinguish in the key or cache condition | Bug if omitted |
| --- | --- | --- |
| Subject | `principalId`, principal type, tenant, delegation info if any | Permissions of one user/service applied to another |
| Action | Normalized `action` (e.g., `document:read`, `document:update`) | Read permission used for edit/delete |
| Resource | Resource type, internal identifier ID, tenant, relevant scope/hierarchy | BOLA/IDOR: permission for object A used for B |
| Policy | Corresponding version or revision of policy/role definition | Allowing based on old policy after policy changes |
| Permission assignment | Trusted revision of role membership, group, or ACL | Permission revoked but cache still holds `ALLOW` |
| Resource attributes | Revision of owner, status, classification, project membership... | Document locked/owner changed yet editing still allowed |
| Dynamic context | MFA, network zone, device trust, time, session state... if affecting policy | Cache reused when ABAC conditions are no longer met |

**Not every policy can be cached** with a fixed key. Missing even one critical dependency is reason enough to evaluate directly.

An *unsafe* key:

```text
authz:user:u_42:document:update  # Missing tenant and resource
```

Example of a better key structure for a policy using roles, tenant, and resource state revision:

```json
{
  "schema": 3,
  "tenantId": "t_alpha",
  "principalType": "user",
  "principalId": "u_42",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc_17",
  "scopeId": "project_9",
  "principalAuthorizationRevision": 81,
  "resourceAuthorizationRevision": 24,
  "policyRevision": "v12",
  "authContext": { "assurance": "mfa_verified" }
}
```

In practice, canonicalize the structure (stable field ordering) and hash the key, such as `authz:v3:<sha256(canonical-json)>`, to bound length and avoid exposing IDs in key names. Hashing only helps identify/obscure data in the key; **it does not replace cache read/write access control**. Do not put passwords, access tokens, JWTs, session cookies, or secrets directly into the key.

If the policy relies on network zone, time, risk level, data label, or access count, include that condition in the key or **do not cache**. With `time < 18:00`, recording only `hour=17` can still become wrong the moment the clock hits 18:00; the TTL must end before the policy time boundary.

### 2.2. Decisions more complex than `true/false`

A policy engine may return:

```json
{
  "effect": "allow",
  "reason": "project_editor_can_update_draft",
  "policyRevision": "v12",
  "obligations": [],
  "validUntil": "2026-11-28T11:00:00Z",
  "cacheable": true
}
```

`obligations` are actions that must be performed alongside the decision: requiring additional strong authentication, masking certain fields, limiting data export, recording approval, etc. If the application only caches `allow=true` and ignores obligations, it can bypass the policy. The conservative approach is **not to cache decisions that have obligations or depend on side effects**, unless the cache mechanism stores and faithfully executes all obligations on every use.

## 3. TTL, versioning, and cache invalidation mechanisms

**TTL (time to live)** is the maximum duration an entry is kept, not a guarantee that the decision remains valid until the end of the TTL. If the policy requires permission revocation to take effect immediately, a TTL of a few seconds can still cause a violation.

### 3.1. Events that must trigger invalidation consideration

- Granting, revoking, or modifying a **role assignment** for a user, group, or service account.
- Changing a **role definition**, permissions within a role, RBAC/ABAC policies, or delegation constraints.
- Moving a user between tenants, changing membership/groups, or disabling an account/session.
- Changing tenant/scope, owner, classification, resource status, or project/parent-object relationships.
- Changing context used by the policy: MFA expiration, device trust level, network zone, start/end times of temporary grants.

In a design using **revisions**, every change affecting permissions increments the corresponding version number. A cache key with an old revision will no longer match requests using the new revision. Deleting old keys to free memory can be combined with TTL for garbage collection.

**Critical condition:** the revision must be obtained from a trusted source with sufficient consistency relative to the permission-changing operation. If an instance reads an old revision from a lagging replica or receives invalidation events late, the system can still encounter a stale `ALLOW`. Merely using a revision in the key **does not by itself guarantee** immediate revocation.

### 3.2. Common strategies

| Strategy | How it works | Limitations |
| --- | --- | --- |
| Short TTL | Entry expires automatically after a preset time | Within the TTL window, stale grants can occur when permissions change |
| Event-driven eviction | When role/ACL/policy changes, emit an event to delete related keys | Events delayed, lost, or out of order; hard to know all dependent keys |
| Versioned key | Include revisions of principal, resource, and policy in the key | Every check must obtain a trusted, sufficiently fresh revision |
| Do not cache sensitive operations | Always query the permission authority when granting roles, bulk deleting, or accessing critical data | Higher latency, but reduces risk of stale `ALLOW` |
| Request-scoped memoization | Store only within the current request | Does not reduce cost across multiple requests |

In typical systems, **short TTL + invalidation + revision** can be combined. In systems requiring **immediate revocation**, the decision path needs to read permission state with sufficient consistency at request time, or use a reliable revision verification mechanism on every cache hit. Strong consistency cannot be promised solely via pub/sub or TTL.

**Risk window example:** An API caches `ALLOW` for 60 seconds at 10:00:00. An admin revokes the role at 10:00:10. Without reliable invalidation, the user may continue accessing until nearly 10:01:00. For sensitive data, this behavior may be unacceptable.

### 3.3. When not to cache?

Compute directly if the decision depends on continuously changing data such as balance, limits, quota, object lock state, one-time approvals, real-time device trust, or rapidly changing risk conditions. Similarly, prefer direct checks for privileged actions: `role_assignment.grant`, `role_assignment.revoke`, policy changes, tenant admin permission changes, sensitive data exports, and high-impact operations.

`DENY` results can also become stale: after an admin grants a role, a user remains denied because a negative cache has not expired. Therefore, **caching both allow and deny requires invalidation consideration**. Do not cache technical errors (policy engine timeout, DB unreachable) as a `DENY` that looks like a policy decision; return a system error or handle according to a fail-closed policy, while monitoring errors.

## 4. Server-side implementation flow

The following TypeScript snippet is **illustrative code** for server-side permission checking. Data loading, policy, and cache functions depend on the actual stack:

```ts
type Effect = "allow" | "deny";
type Decision = {
  effect: Effect;
  cacheable: boolean;
  obligations: string[];
  validUntilMs: number;
};

async function authorize(
  authenticated: AuthenticatedContext,
  action: string,
  ref: ResourceRef
): Promise<Decision> {
  // Already authenticated before using cache; do not trust client-supplied tenant.
  const input = await loadTrustedAuthzInput(authenticated, action, ref);
  // The function above verifies resource/tenant/scope, fetches data and revisions
  // sufficiently consistent for the operation's requirements. Does not return cross-tenant data.

  if (input.requiresFreshDecision || !input.dependenciesKnown) {
    return policyEngine.evaluate(input);
  }

  const keyMaterial = {
    keySchema: 3,
    tenantId: input.tenantId,
    principalId: input.principalId,
    principalType: input.principalType,
    action: input.action,
    resourceType: input.resource.type,
    resourceId: input.resource.id,
    scope: input.resource.scope,
    principalAuthzRevision: input.principalAuthzRevision,
    resourceAuthzRevision: input.resourceAuthzRevision,
    policyRevision: input.policyRevision,
    decisionContext: input.relevantContext, // Canonicalized, contains no secrets.
  };
  const key = "authz:v3:" + sha256(canonicalJson(keyMaterial));
  const now = Date.now();

  // On cache error, evaluate directly; do not default to ALLOW.
  let hit: { decision: Decision; expiresAtMs: number } | null = null;
  try {
    hit = await cache.get(key);
  } catch (error) {
    metrics.increment("authz_cache_read_error");
  }
  if (hit && hit.expiresAtMs > now) {
    return hit.decision;
  }

  const decision = await policyEngine.evaluate(input);
  const maxTtlMs = 3_000; // Illustrative value; choose based on policy/risk.
  const ttlMs = Math.min(maxTtlMs, decision.validUntilMs - Date.now());

  if (decision.cacheable && decision.obligations.length === 0 && ttlMs > 0) {
    try {
      await cache.set(
        key,
        { decision, expiresAtMs: Date.now() + ttlMs },
        { ttlMs }
      );
    } catch (error) {
      metrics.increment("authz_cache_write_error");
      // Policy engine already made the decision; ignore cache error.
    }
  }

  return decision;
}
```

The code above assumes `loadTrustedAuthzInput` has solved the core problem: verifying principal and resource belong to the same tenant, loading all ABAC attributes, and obtaining revisions with the required consistency level. If the revision is fetched from a snapshot out of sync with the data evaluated by the policy engine, the key may represent the **wrong version**. In systems with strong requirements, use a valid snapshot/transaction or bypass the cache for that operation.

Enforcement rules:

1. **Authenticate on every request** before looking up the cache; do not use cache to skip checking expired sessions, revoked tokens, or current tenant.
2. **Build trusted inputs on the server**; do not let clients supply `policyRevision`, `isAdmin`, `resourceOwner`, or pre-signed cache keys as proof of authorization.
3. **Isolate tenant and resource** both in metadata queries and cache keys; before returning the actual resource, it must still pass the authorization decision.
4. **Have a fallback policy:** if the cache is unavailable, evaluate directly when the permission authority is operational; if a reliable decision cannot be made, deny or return an error per policy, never default to allow.
5. **Do not omit policy obligations:** conditional `allow` may require checking MFA, rate limits, or filtering data on each request.
6. **Keep auditing independent:** logs/cache metrics should record cache hit/miss with `request_id`; administrative events granting/revoking roles must be audited at the source of change, not skipped due to caching.

### 4.1. Consistency during permission changes

Suppose an administrator revokes `u_42`'s `project_editor`:

```text
T0: authorize(u_42, update, doc_17) -> ALLOW (revision=81)
T1: Admin revokes role (commit; principalAuthzRevision increments to 82)
T2: authorize(u_42, update, doc_17)
    -> reads revision 82 from a sufficiently fresh source
    -> new cache key, miss
    -> policy evaluates DENY
T3: worker gradually deletes revision 81 keys / TTL expires naturally
```

If `T2` still reads revision 81, a cache hit can cause unauthorized access. For sensitive permissions, the revision check requirement must be defined as part of the consistency guarantee and verified directly against the authoritative source when needed.

For event-based invalidation, emit events after the role/ACL/policy change transaction has committed, for example from a transactional outbox. Consumers must handle duplicates idempotently; if ordering is not guaranteed, use monotonically increasing revisions to avoid overwriting a newer version with stale information. Monitor backlog, dead-letter queues, and event delivery latency; losing invalidation signals is a security issue, not merely a performance issue.

### 4.2. Performance and reliability

A decision cache is only beneficial when the gain outweighs the cost of **loading dependencies, building keys, reading cache, and maintaining consistency**. If all roles/ACLs/resources must be read from the DB every time to compute revisions, the cache path may cost nearly as much as calling the policy engine. In that case consider:

- Caching role/membership or resource metadata using an appropriate versioning mechanism.
- Batching multiple permission checks into a single query/batch evaluation.
- Using request-scoped memoization or deploying the policy engine close to the data.
- Limiting TTL and cache size, and mitigating cache stampede on hot keys.
- Disabling cache on endpoints prone to permission confusion or with rapidly changing policies.

When bounding cache capacity, early eviction only causes additional cache misses; **eviction must never be treated as a permission enforcement mechanism**. Control access to the cache store, encrypt transport, and isolate tenant/application namespaces appropriately.

## 5. Common security pitfalls

| Pitfall | Scenario | Prevention |
| --- | --- | --- |
| Key missing tenant | Users share the same local ID across two tenants, decision shared | Trusted tenant must always be part of the key and check facts |
| Key missing resource | User allowed to edit doc A then unauthorizedly edits doc B | Distinguish resource, scope, and object-level relationships |
| Key missing action | `document:read` reused for `document:delete` | Normalized action must be in the key |
| Caching roles long after revoke | Permission revoked yet `allow` decision remains active | Revision/invalidation, risk-based TTL, consistent check path |
| Caching ABAC without context | MFA expired or document transitioned to `locked` | Include dependency in key/revision or do not cache |
| Caching error results | Timeout mistaken for policy `deny` or `allow` | Distinguish technical errors, fail closed per policy |
| Skipping server enforcement | UI hides button yet API accepts request | Server always checks permissions before executing action |
| Ignoring obligations | Policy requires extra verification step, cached `allow` skips it | Do not cache or faithfully re-execute all obligations |
| Cache poisoning | Client controls role, tenant, or key in input | Load attributes and revisions from trusted sources, canonicalize key |

## 6. Testing authorization decision cache

Both **permission outcomes** and **cache state** must be tested, especially grant/revoke transitions. Suggested table for integration and security tests:

| Scenario | Expected result |
| --- | --- |
| Same principal/action/resource/scope and unchanged policy | Second request may cache hit and keep the exact decision |
| Same principal but different resource | Does not misuse `allow` from the first object |
| Different tenant, same local ID | No cross-tenant cache hit or cross-tenant metadata query |
| Role revoked | Requests after revocation takes effect per consistency SLA must `deny`, even if previously hitting `allow` |
| Role newly granted | Does not remain `deny` past committed time/conditions |
| Policy or role definition changed | New revision forces re-evaluation |
| Resource changes owner/status/classification | Old decision is not wrongly reused |
| MFA expired or session invalidated | Cache does not bypass authentication checks and ABAC conditions |
| Permission change concurrent with cache hit/miss | Does not expose stale `allow` beyond the designed consistency level |
| Redis/cache connection lost | If policy engine is operational, evaluate directly; do not default to `allow` |
| Invalidation event delayed, duplicated, out of order | Revision/TTL/fallback still protects consistency requirements |
| Policy returns `allow` with obligations | All obligations are still enforced or decision is not cached |

In tests, use realistic data with multi-level users, tenants, resources, and policies; verify both the API response and whether the resource was actually modified/viewed unauthorizedly. Do not only assert that a mock cache was called. Key attack variants include **BOLA/IDOR**, bypassing tenant boundaries, modifying action, updating owner between two requests, attempting self-role assignment, and calling endpoints directly when the UI hides the action.

### 6.1. Operational monitoring

Recommended metrics: `hit_rate`, `miss_rate`, `authorize` latency (p50/p95/p99), policy evaluation count, `cache_read_error`, `cache_write_error`, invalidation latency, and count of decisions detected as stale during sample verification. Selective monitoring can be done by re-evaluating decisions in shadow/observation mode to compare against cache, while controlling cost and log data.

For incident investigation, correlate `request_id`, `tenant_id`, `policyRevision`, and decision source (`cache_hit` or `policy_evaluation`) in appropriate logs. Avoid logging raw tokens, secrets, and unnecessary personal data. When a key or invalidation bug is detected, there should be a safe way to invalidate the entire decision cache or bump the namespace version by affected scope.

## 7. Practical exercise

Suppose a SaaS application has two tenants `t_alpha`, `t_beta`. In `t_alpha`, `u_21` has role `project_editor` on `p_5`; document `doc_A` belongs to `p_5` and is `draft`. `doc_B` belongs to `p_9` and `doc_C` belongs to `t_beta`.

Policy: `document:update` is `allow` when the user is an editor of the project containing the document, the document is `draft`, and the authentication session is valid.

Consider the sequence of events:

1. `u_21` edits `doc_A` twice in the same state.
2. `u_21` tries to edit `doc_B`, then tries to edit `doc_C`.
3. Admin revokes `u_21`'s `project_editor` on `p_5`.
4. User continues trying to edit `doc_A`; then admin re-grants the role, but `doc_A` has already changed to `locked`.

Determine the decision at each step, propose a corresponding key and invalidation approach, and list three mandatory tests.

**Suggested answer:** Step 1 can `allow` and cache hit the second time if inputs stay unchanged. Step 2 must `deny` due to different scope or tenant, even with a prior cached `allow` for `doc_A`. Step 3 increments the role assignment revision and emits invalidation after commit. In step 4, per the system's revocation guarantee, the new request must `deny`; after re-granting the role, the `locked` status must also lead to `deny`. Key tests: cross-tenant; revoke while cached `allow` exists; changing resource status right before a cache hit.

## 8. Key takeaways

An authorization decision cache must maintain the exact same **subject, action, resource, context, and tenant boundaries** as the policy engine. The cache key must represent the dependencies that actually affect the decision; TTL only bounds data lifetime; revisions and invalidation are effective when they provide freshness matching business requirements. For sensitive permissions or continuously changing conditions, direct server-side evaluation is usually the safer choice. Caching is an optimization applied only after proving **the right permissions**, **at the right time**, and **within the right scope**.
