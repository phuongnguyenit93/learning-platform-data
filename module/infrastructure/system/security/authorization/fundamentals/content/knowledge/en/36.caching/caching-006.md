# Do Not Cache Sensitive Decisions for Too Long

## Learning Objectives

After this lesson, you can:

- Explain why an authorization decision that was once true can become wrong when roles, ownership, policies, or context change.
- Distinguish cacheable data from **access allow or deny decisions**; identify actions that should not reuse stale decisions.
- Design lifetimes (TTL), cache keys, invalidation mechanisms, and version checks aligned with risk.
- Test permission revocation, tenant isolation, and behavior when the cache or authorization service fails.

## 1. What is an authorization decision cache?

In a system, **authentication** determines who a subject is; **authorization** decides whether that subject is permitted to perform an action on a specific resource, in the current context. An authorization request can be described as:

> **Decision = f(subject, action, resource, context, current policy).**

For example, when employee An reads report `report-42` belonging to tenant `org-a`, the server can check roles, membership, report-level permissions, and resource state and return `ALLOW`. To reduce query and policy evaluation costs, the system can cache this result and reuse it for similar requests.

The problem arises when **a condition underlying the result has changed** while the cache still returns `ALLOW`. The cache then becomes a bypass around the latest authorization decision, even though the initial evaluation was completely accurate.

### Scenario: permission revoked while the old result remains

Suppose the server caches an `ALLOW` decision for a data export operation for 30 minutes:

| Time | Event | Result if cache is reused unchecked |
| --- | --- | --- |
| 09:00 | An still has `report:export` and exports report; `ALLOW` is stored | Validly allowed |
| 09:02 | Administrator revokes the role granting export permission | Actual permissions changed |
| 09:03 | An calls the export API again | Cache keeps returning `ALLOW`; data is still exported |
| 09:30 | Cache entry expires; server re-checks | Only now returns `DENY` |

The lag between **permission revocation** and **actually stopping access** is called the *stale authorization window*. A 30-minute TTL allows this window to stretch for nearly 30 minutes if the system does not invalidate the cache on time.

Remember: **an unexpired JWT, an active login session, or a past `ALLOW` result does not mean current permissions remain valid.**

## 2. Why do sensitive decisions quickly become stale?

An authorization decision depends on many pieces of data that can mutate independently:

| Changing factor | Example | Risk when caching old `ALLOW` |
| --- | --- | --- |
| Subject's role or permissions | Remove `user:delete`, lock account, leave organization | Continues performing revoked actions |
| Tenant relationship | Transfer employee out of `org-a` | Continues viewing or editing old tenant's data |
| Object-level permissions | Revoke document share, change owner | Accesses documents no longer within allowed scope |
| Authorization policy | Deploy policy requiring two-person approval | Bypasses newly active rule |
| Resource state | Record moves to `approved`, invoice locked | Continues editing/deleting closed resources |
| Request context | MFA just expired, high-risk session, untrusted device | Uses permission granted under old context |

A `DENY` cache can also become stale when permissions are newly granted, causing false denials and disrupting work. However, from a security standpoint, **stale `ALLOW` is more dangerous**, as it can open unauthorized access.

### Distinguishing three types of caches

1. **Public or low-sensitivity data cache:** can be optimized by TTL and business consistency needs; still must check permissions before returning protected data.
2. **Cache of data used to evaluate permissions:** e.g., role lists or subject–tenant relationships. This data can be conditionally cached, but must be refreshed/invalidated when permission sources change.
3. **Cache of final `ALLOW`/`DENY` results:** carries direct risk because the result can be reused as a finished verdict. Requires strict control over cache keys, TTL, and validity of input data.

Placing the cache in an API gateway, middleware, service, or Redis **does not shift** responsibility: the server executing the action must ensure the decision used remains valid.

## 3. Choosing a caching strategy by risk level

No single universal TTL is safe for all decisions. Classify by the damage possible if a stale decision is reused.

| Action category | Examples | Handling approach |
| --- | --- | --- |
| **Highly sensitive** | Delete account, change admin roles, transfer funds, bulk data export, secret access, transfer ownership | **Do not cache `ALLOW` decisions**; check latest permissions right before execution, near or inside the update transaction |
| **Frequent permission changes** | Edit shared documents, approve requests, operate in tenants with changing memberships | Prefer direct evaluation; if caching is mandatory, use short TTL, invalidation mechanisms, and proven revocation delay bounds |
| **Low risk, stable context** | Read low-sensitivity metadata under stable policies | Can cache short-term when keys cover full context and permission refresh exists |

Values like 3–5 seconds for certain low-risk reads are only **examples for experimentation**, not default security thresholds. Systems must define concrete revocation latency goals, measure them in operations, and design TTLs and invalidation to meet them.

A useful calculation: without active invalidation, a TTL of `T` creates a **maximum window of approximately `T`** after the latest cache write. In distributed systems, replication lag or event delivery failures can lengthen this time; never treat TTL as an immediate revocation guarantee.

**Rule of practice:** if business requirements demand that revoked permissions stop taking effect immediately, evaluate permissions directly at the execution point using sufficiently consistent data. That requirement cannot be met with a short TTL alone.

## 4. Cache keys must accurately represent a single decision

A key based solely on URL, `role`, `userId`, or `resourceId` is insufficient.

Bad key examples:

~~~text
authz:GET:/reports/42
authz:editor:report-42
~~~

Two people accessing the same path may have different permissions; the same resource ID may appear in different tenants; a role may be constrained by resource or context.

Cache keys for low-risk decisions typically need to bind all dimensions affecting the outcome:

~~~text
authz:<tenant-id>:<subject-id>:<action>:<resource-id>:
      <membership-version>:<policy-version>:<resource-acl-version>
~~~

Where:

- `tenant-id`, `subject-id`, `action`, `resource-id` are identifiers **verified on the server side**.
- `membership-version` changes when relevant roles, groups, or memberships change.
- `policy-version` changes when applicable policies are modified or deployed.
- `resource-acl-version` changes when owner, ACL, sharing relationships, or critical authorization attributes of the resource change.

This is an illustrative model. In practice, if permissions also depend on resource status, delegation scope, location, timestamp, or authentication assurance level, those factors **must also be accounted for**. For rapidly changing context or context hard to represent fully in a key, the safe choice is **not to cache the decision**.

Never trust client-sent versions, roles, or tenants. Versions must come from a trusted source and refresh when permissions change; embedding a stale version into the key still yields wrong results.

## 5. TTL and invalidation must work together

TTL helps bound an entry's lifetime, but **does not replace invalidation when permissions are revoked**.

A controlled design typically combines:

1. **Update the permission authority first:** when changing roles, tenant memberships, ACLs, or policies, persist changes to the authoritative data source.
2. **Increment relevant authorization versions:** e.g., increment membership or ACL version within the same update flow, ensuring ordering and consistency.
3. **Invalidate affected cache entries:** delete corresponding keys or change versions so old keys can no longer be found.
4. **Cap TTL even with events:** helps clean up old data and limits impact if an invalidation mechanism fails.
5. **Observe and test actual revocation latency:** confirm requests after revocation do not keep using stale `ALLOW`.

Events from a message broker or pub/sub can clear caches faster, but events can arrive late, duplicate, drop, or fail on an instance. For sensitive operations, never stake safety entirely on every instance having received cache deletion events.

In distributed caches, also consider race conditions: one instance may just compute `ALLOW` on stale data and write it back to cache right as another instance revokes the permission. Using **trusted versions in the key** ensures old entries no longer match after the version increments; for ultra-sensitive actions, direct checks right near data-write time are still necessary.

### "Optimizations" that easily cause bugs

- **Stale-while-revalidate for `ALLOW`:** allows operations based on an old decision while updating permissions in the background.
- **Extending TTL on every cache hit:** an old `ALLOW` can survive indefinitely if requests arrive frequently.
- **Using permissions inside long-lived JWTs as current permissions:** a valid signature does not prove a role hasn't been revoked.
- **Clearing cache on only one machine:** other instances keep returning the stale decision.
- **Caching results by route:** accidentally shares results of another user or tenant.

These techniques are acceptable only if proven suitable for specific business requirements; for sensitive decisions, avoid them.

## 6. Server-tier design example

The following TypeScript snippet illustrates **bypassing cache for sensitive actions or volatile context**, while using permission versions for a low-risk read group. This is architectural illustrative code, not a complete library:

~~~ts
type Decision = "ALLOW" | "DENY";
type Risk = "low" | "medium" | "high";

type AuthzInput = {
  subjectId: string;
  tenantId: string;
  action: string;
  resourceId: string;
  risk: Risk;                // Server-classified, not taken from client
  hasVolatileContext: boolean;
};

async function authorize(input: AuthzInput): Promise<Decision> {
  // evaluateFresh must check role, tenant, ACL, resource state,
  // and current conditions against a sufficiently consistent data source.
  const evaluateFresh = () => policyEngine.evaluateFresh(input);

  // Example: only consider caching for low-risk operations,
  // independent of recent MFA, time of day, device posture, etc.
  if (input.risk !== "low" || input.hasVolatileContext) {
    return evaluateFresh();
  }

  let versions;
  try {
    // Trusted version source; must not return stale versions
    // after permission revocation has completed.
    versions = await authorizationVersions.getCurrent(input);
  } catch {
    return evaluateFresh(); // Do not trust cache when versions cannot be checked
  }

  const key = JSON.stringify([
    "authz-v1",
    input.tenantId,
    input.subjectId,
    input.action,
    input.resourceId,
    versions.membership,
    versions.policy,
    versions.resourceAcl
  ]);

  // On cache error: re-evaluate permissions; do not use stale ALLOW.
  const cached = await decisionCache.get(key).catch(() => null);
  if (cached === "ALLOW" || cached === "DENY") return cached;

  const decision = await evaluateFresh();
  // 5 seconds is only an illustrative TTL for the cache-approved group.
  await decisionCache.set(key, decision, 5).catch(() => undefined);
  return decision;
}
~~~

Critical assumptions of the example: permission versions cover **all actual policy dependencies**, are read from a sufficiently strongly consistent source, and are updated promptly. If those assumptions are unmet, evaluate permissions directly. Systems must also handle policy service failures with the **fail closed** principle: never turn errors or timeouts into `ALLOW`.

In action-executing APIs, enforce results on the **server**, not relying on the UI hiding buttons. For permission changes, large data exports, transaction approvals, or resource deletions, re-check permissions right before execution; if permissions depend on concurrently mutable state, place check and update inside a single transaction or suitable synchronization mechanism to prevent *time-of-check to time-of-use (TOCTOU)* bugs.

### API application example

Suppose `POST /tenants/{tenantId}/reports/{reportId}/export` is a sensitive data export operation:

1. Server authenticates caller and determines subject and tenant from trusted sources.
2. Server loads the report in the right tenant and its current state.
3. Server freshly evaluates `report:export` permission on the **specific report** and checks mandatory conditions (e.g., valid MFA, quota, approval).
4. If `DENY` or missing conditions, server rejects before enqueueing the export job.
5. If the job runs asynchronously, the executing worker must ensure permission remains valid at processing time or use a delegation/grant mechanism with clearly defined scope, lifetime, and revocation policy.

Permission to read a report list may have a different caching policy from full data export permission. Never infer `report:export` permission from a cached `report:read` decision.

## 7. What needs to be tested?

Critical tests must simulate **permission changes after a cache hit has occurred**. Only testing one allow and one deny misses this bug.

| Test scenario | Expected result |
| --- | --- |
| Produce `ALLOW`, then revoke related role and call again | Sensitive task is immediately denied per published consistency requirements |
| Produce `ALLOW`, then remove user from tenant | Cannot continue accessing old tenant resources |
| Produce `ALLOW`, then change object owner or ACL | New decision reflects current owner/ACL |
| Same resource ID but different tenant or subject | Decision is not wrongly shared across users/tenants |
| Policy updated from `ALLOW` to `DENY` | Does not continue using old policy version |
| Status changes from `draft` to `approved` | Cannot use edit permission from `draft` state |
| Redis cache errors, cache deletion event lost or delayed | Does not auto-allow; takes fresh evaluation path or safe denial |
| Permission re-granted after prior `DENY` | Not denied past allowed deadline due to stale `DENY` cache |
| Permission revoked concurrently with multiple instances reading/writing cache | Old decision is not written back as a usable result |

In operations, monitor cache hit rate, policy evaluation latency, cache invalidation counts, and especially **the time from successful permission revocation until all enforcement points stop granting access**. Optimizing hit rate must never trade away committed permission revocation goals.

In audit logs, record subject, tenant, action, resource, decision, policy version (if available), and decision source (`cache` or `fresh`). Avoid logging tokens, secrets, or unnecessary sensitive attributes. A cache hit can be logged for traceability, but does not replace permission checks when policy requires fresh evaluation.

## 8. Case study exercise

A document management system uses key `can-edit:{userId}:{documentId}` with a 15-minute TTL. When a manager revokes sharing permissions, the system only deletes the cache on the API instance that received the request. Remaining instances can still return `ALLOW`.

Identify:

1. Why can the cache still allow editing the document after permission has been revoked?
2. Which information is the cache key missing if documents span multiple tenants and ACLs can change?
3. How should the revocation workflow, invalidation, and cache failure handling be changed?
4. If "permission revocation must take effect immediately" is a mandatory requirement, should `document:edit` decisions continue to be cached?

**Self-check hints:** A 15-minute TTL and local cache deletion do not guarantee permission revocation; tenant, action, membership/policy/ACL versions, and cross-instance invalidation should be included. If immediate effect is needed, perform fresh checks on sufficiently consistent data at the document-edit point, while controlling concurrent permission updates alongside edit requests.

## 9. Key takeaways

**Cache speed is valuable only when the reused decision remains correct.** For authorization, the key question is not just "how long ago was this decision computed?" but also "are the conditions that produced that decision still valid?"

When decisions involve sensitive data, permission changes, tenants, ownership, or authentication context, prioritize fresh server-side evaluation. Cache only with clear justification, full-context keys, risk-aligned TTLs, verified revocation mechanisms, and failure behavior that never expands access permissions.
