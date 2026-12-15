# Cache TTL — Cache Time-to-Live in Authorization Systems

> **Chapter:** Caching  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — foundations of authorization by subject, action, resource, and context; distinguishing authentication from authorization decisions; applying RBAC, ABAC, object- and tenant-level permissions on the server, along with policy management, auditing, and access testing.

**TTL (Time To Live)** is the duration a cache entry is allowed to exist before being considered expired. TTL helps bound the age of cached data, but **does not by itself guarantee that data is still accurate, that an authorization decision is still valid, or that a newly revoked permission takes effect immediately**. When a cache stores access permissions, choosing a TTL becomes a security decision: it must balance latency, load capacity, sensitivity level, and acceptable permission revocation delay.

Suppose An is an employee of tenant A, allowed to read financial report `report_57`. At 09:00, the application computes an `allow` decision and caches it for 10 minutes. At 09:01, an administrator revokes An's permission. If the API continues trusting the cached `allow` until 09:10, An can view the report for nearly nine more minutes. For public reports or low-sensitivity data, a synchronization delay may be acceptable per organizational policy; for sensitive data, such behavior may violate permission revocation requirements.

This lesson explains how to understand, calculate, design, implement, and test TTL for **data caches**, **authorization decision caches**, **attribute caches used in RBAC/ABAC**, and **HTTP/CDN caches**.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish TTL, absolute expiration, idle expiration, HTTP cache freshness lifetime, and validity periods of authorization information.
2. Explain why TTL does not replace permission checks based on **subject, action, resource, context**.
3. Choose TTLs based on data classification, likelihood of permission changes, revocation latency limits, and risk of stale data usage.
4. Design cache keys, versioning, invalidation, and permission re-evaluation mechanisms for multi-tenant systems.
5. Identify risks from sliding TTL, stale-while-revalidate, multi-tier caching, race conditions, and cached `allow` after permission revocation.
6. Implement and test cache expiration using realistic scenarios, including cache hits, cache misses, and infrastructure failures.

## 2. What TTL is and what it is not

Each cache entry typically consists of a key, a value, and an expiration timestamp.

```text
key        = authz:tenantA:user42:read:report57:policy8:acl12
value      = {"allow":true}
createdAt  = 09:00:00
ttl        = 30 seconds
expiresAt  = 09:00:30
```

At or after the expiration time, the cache should not return that value as a valid result. The system must fetch fresh data, recompute, or deny the request depending on the nature of the data. Note the distinctions:

| Concept | Meaning | Example |
|---|---|---|
| **Fixed TTL (absolute expiration)** | Expires after a fixed interval from write/cache time | Cache `allow` for at most 30 seconds |
| **Sliding/idle expiration** | Each access can extend the lifetime | Cache entry stays alive if continuously accessed |
| **Hard TTL** | Past this point stale data must not be used | Expired authorization decision must be re-evaluated |
| **Soft TTL / refresh-ahead** | Refresh before expiration or accept stale data within controlled bounds | Used for low-sensitivity product catalogs |
| **HTTP freshness lifetime** | Interval during which an HTTP cache considers a response fresh | `Cache-Control: max-age=60` |
| **Token/session expiration** | Duration a credential/session is accepted | Access token expires at 09:05 |
| **Policy/ACL validity** | Scope and conditions under which an authorization decision remains true | ACL modified at 09:01 |

These boundaries are **not equivalent**. A valid login session does not mean all of a user's access permissions remain valid; an HTTP response that is still "fresh" does not mean the user is still permitted to view it.

### 2.1. How TTL affects cache hits and cache misses

- **Cache hit, TTL not expired:** cached value can be used **provided** the required security conditions are still guaranteed.
- **Cache miss or TTL expired:** reload source data or recompute the decision; do not automatically turn into `allow`.
- **Cache has data but permissions changed:** invalidation, a new permission version, or re-checking permissions is required; never infer "cache hit means valid."
- **Cache/PDP failure:** technical errors do not grant extra permissions. If a decision cannot be verified, apply fail-closed on the authorization path.

In many caches, entries can be evicted before TTL due to memory limits. Thus TTL is a **configured upper age limit** for cached data under normal conditions, not a guarantee that an entry will survive the full duration.

## 3. TTL in the authorization model

An access grant decision is determined by four core components:

| Component | Example | What can change before TTL expires? |
|---|---|---|
| **Subject** | `user_42`, role `analyst`, tenant A, account status | Role revoked, user locked, groups changed |
| **Action** | `orders:read`, `orders:export`, `report:download` | Policy may require stricter checks depending on action |
| **Resource** | `report_57`, owner, tenant, ACL, sensitivity level | Owner changes, resource moves tenant, ACL modified |
| **Context** | MFA, time, IP, usage purpose, risk level | MFA expires, risk context changes |
| **Policy** | RBAC/ABAC, version `policy-v8` | New rules deployed, data limits narrowed |

Therefore, a decision cache key must at minimum distinguish **subject, action, resource, tenant**, and attributes/context that actually affect the policy. If ACL/role/policy versions are used to distinguish results, those versions must be obtained from a trusted source and updated fast enough for security requirements.

An **unsafe** example:

```text
permission:user42 = true
TTL = 10 minutes
```

This key does not know whether the user is reading or deleting, which report is being accessed, which tenant, or which policy. Even a short TTL cannot rescue a flaw that shares one decision across multiple actions and resources.

A more suitable structure example:

```text
authz:v1:
  tenant_A:user_42:reports.read:report_57:
  entitlement_v23:acl_v12:policy_v8:context_mfa_fresh
TTL = 20 seconds
```

This is only an **illustrative format**: a cache key is not an authorization enforcement mechanism, and `context_mfa_fresh` is only valid while the MFA state is genuinely fresh. Rapidly changing context factors may make a decision **unsuitable for caching**.

### 3.1. Data TTL differs from decision TTL

There are two separate questions:

1. **Is the data still fresh?** E.g., invoice amount after an update, username, report content.
2. **Does the requester still have permission to view that data?** E.g., employee just had a role revoked or report ACL just changed.

An object can be cached per tenant for 5 minutes to reduce database load, while **checking fresh permissions on every request** before using that object. Conversely, caching `allow` for 5 minutes while data updates every 1 second does not solve permission revocation.

| Cache type | TTL question to answer | Core risk |
|---|---|---|
| Raw data cache on server | How often does the data change? | Serving stale data or mis-partitioning tenants |
| Response cache by user/scope | How long does the response stay valid for the access scope? | Returning data to an unauthorized user/tenant |
| Decision cache `allow` | At most how long can an old decision be trusted? | Granting access after revocation |
| Decision cache `deny` | At most how long is a stale denial acceptable? | Newly granted permissions not yet taking effect |
| Role/attribute cache | How long can a role/group/attribute be stale? | Computing permissions from stale source data |
| CDN/browser cache | Are personalized responses allowed to be stored off-server? | Leaks via shared devices or public caches |

## 4. Choosing TTL according to security requirements

There is no single system-wide TTL right for every case. TTL must derive from consistency/revocation policy, data type, and risk, and only then be balanced against system load.

Ask questions in order:

1. **Does this access path require immediate revocation?** If yes, you cannot rely on an `allow` cache without validity checks. An adequately consistent permission state source and an enforcement point on the processing path are needed.
2. **What is the maximum acceptable delay after a permission change?** That is a limit to design and measure, not simply set equal to TTL.
3. **Which sources does the cached value depend on?** Roles, ACLs, policies, MFA status, token/session, tenant, source data, and auxiliary caches.
4. **Are there reliable invalidation events or versioning?** If not, choose a more conservative TTL or skip decision caching.
5. **Is the action high-consequence?** E.g., `delete-tenant`, `approve-payment`, `export-sensitive-data`, or granting admin permissions require fresh evaluation at action time.

A hypothetical table for policy discussion, **not mandatory standard TTLs**:

| Scenario | Design direction | Notes |
|---|---|---|
| Public info, user-independent | Can cache longer per data policy | Do not turn private data public via cache |
| Tenant-private data | Cache data; PEP checks permissions per request | Needs tenant partitioning and row/column scope protection |
| Read decision for low-sensitivity internal data | Can cache briefly with versioning/invalidation | Accepts clearly defined revocation delay |
| Download decision for sensitive data | Prefer re-authorizing at download time | Small `allow` TTL does not replace permission checks |
| Role change or admin permission grant | Re-evaluate against trusted source | Prioritize correctness and auditability |
| Newly verified MFA state | TTL must not exceed remaining MFA validity | Context may expire before default TTL |
| Data with rapid change schedule | Short TTL or event-driven invalidation | Do not rely on TTL to guarantee absolute consistency |

### 4.1. Effective TTL must not exceed an earlier-expiring condition

Suppose policy allows caching a decision for up to 30 seconds, but MFA is only valid for 12 more seconds and a time-bounded grant has only 18 seconds left. The effective TTL of `allow` must not exceed the earliest deadline:

\[
T_{\text{effective}} =
\max\left(0,\min(T_{\text{policy}},T_{\text{MFA remaining}},T_{\text{grant remaining}},T_{\text{other constraints}})\right)
\]

Per the example, the maximum TTL can be **12 seconds** if all other conditions fit. When a timestamp boundary cannot be proven, do not cache `allow` or re-evaluate that condition on cache use.

If a role/ACL can be revoked at any time, **no positive TTL alone guarantees immediate revocation**. Versioning, invalidation, and re-checking fresh permission state are necessary to meet that requirement.

### 4.2. Maximum revocation delay across multiple cache layers

Suppose role state is cached for 60 seconds, while the `allow` result from the PDP is cached for 30 seconds. Role revocation can occur right after the role cache is populated.

```text
t=0s       Old role cached (TTL 60s)
t=1s       Role revoked at data source
t=59s      PDP still reads old role then caches allow for another 30s
t=89s      Allow decision finally expires
```

In this dependency chain, the delay can approach **60 + 30 = 90 seconds**, not counting synchronization/replica lag and other conditions. This example illustrates how TTLs across layers can compound; it is not a universal formula for every architecture.

A theoretical bounding model, when layers have hard limits, do not extend indefinitely, and the source becomes consistent within a committed time:

\[
T_{\text{stale,max}} \;\lesssim\;
T_{\text{upstream stale}} + T_{\text{decision cache}} +
T_{\text{propagation}}
\]

To make firm guarantees, you must specify exactly how each layer obtains versions and gets updated, plus the effects of concurrent requests, TTL refreshes, and failovers. **Never claim "max 30-second revocation" simply because the decision cache has a 30s TTL** if the role cache and synchronization pipeline can stay stale longer.

## 5. Fixed TTL, sliding TTL, and prolonged stale permissions

### Fixed TTL

Lifetime is anchored to when the cache entry was created. Reading the cache does not reset expiration. For `allow` decisions, this is usually the easier option for bounding decision age.

```text
09:00  Cache allow with 30-second TTL
09:10  Irrelevant: entry has expired and needs re-evaluation
```

### Sliding TTL

Each read resets a new TTL. With frequent reads, an entry may **never expire** unless there is an absolute cap.

```text
09:00:00  allow TTL 30s
09:00:25  cache hit, extended to 09:00:55
09:00:50  cache hit, extended to 09:01:20
...
```

If sliding TTL is used for `allow` without re-checking roles/ACLs, a user who lost permission can retain old access by continuing to call the API. Pure sliding TTL must not be applied to authorization decision caches. If an application genuinely needs this mechanism, it must have a **non-extendable hard upper bound** and verify permission validity at required points.

### Stale-while-revalidate

Stale-while-revalidate returns stale data immediately and refreshes in the background. This is helpful for public avatars or low-sensitivity data; for **authorization decisions**, returning a stale `allow` before revalidating can violate newly revoked permissions.

**Principle:** do not use stale `allow` on the authorization decision path without an explicit policy permitting that staleness window and sufficient security constraints to enforce it. When a decision expires, re-evaluate or safely deny. Refresh-ahead can be used to proactively refresh before TTL, but never unconditionally extend permissions when refresh fails.

## 6. Combining TTL with invalidation and versioning

TTL is an age-limiting layer; invalidation and versioning are two other mechanisms that help block cache use after access conditions change.

### 6.1. Event-driven invalidation

When an admin revokes a role or modifies an ACL:

1. Write the change to the authoritative source and record an audit event.
2. Emit the permission change notification reliably.
3. Delete or invalidate relevant cache keys.
4. Require recovery mechanisms when events arrive late, duplicate, or get lost.

Events can be delayed; **emitting an event** is not enough to guarantee the next request sees the new permission. If the system requires revocation immediately after an admin operation succeeds, the permission read path and invalidation must have appropriate consistency before confirming completion.

### 6.2. Versioned cache keys

Include entitlement/ACL/policy versions in the key so after a change, requests move to a new key:

```text
Before: authz:tenant_A:user_42:read:report_57:role_v4:acl_v10:policy_v7
After:  authz:tenant_A:user_42:read:report_57:role_v5:acl_v10:policy_v7
```

Old keys may remain in Redis until TTL or eviction, but the read path **must stop looking them up** once the new version is known. The risk is that *the current version itself can be cached*: if a user still receives `role_v4` from a slow replica, key versioning does not solve wrong grants.

Version validity must be checked, especially on sensitive actions and under race conditions. A tenant-wide policy epoch or separate scope versions per object type can be used if the architecture supports it. Avoid deleting all keys of a tenant en masse when only one ACL changed if more granular invalidation can be controlled.

### 6.3. When permissions change between check and use (TOCTOU)

A request may check `allow`, and then the ACL changes before data is returned or an operation is written. For **viewing** data, decide on an acceptable consistency model. For high-impact actions, transactions, version preconditions, or re-evaluation right before commit may be needed.

TTL does not solve TOCTOU race conditions. For example, even with `TTL=0`, checking permissions and updating a resource at two different instants can still have a change interleaved in between.

## 7. Practicing with Redis: EX, PX, TTL, and storing the right version

Redis supports expiration in seconds or milliseconds. Example:

```redis
SET authz:tenant_A:user_42:read:report_57:policy8:acl12 "{\"allow\":true}" EX 20
TTL authz:tenant_A:user_42:read:report_57:policy8:acl12
GET authz:tenant_A:user_42:read:report_57:policy8:acl12
```

In Redis:

- `SET key value EX 20`: sets value and 20-second expiration in one command.
- `SET key value PX 5000`: sets 5000-millisecond expiration.
- `TTL key`: remaining time in seconds; typically returns `-2` if key does not exist, `-1` if key exists with no expiration.
- `PTTL key`: remaining time in milliseconds, with similar negative result meanings.
- `EXPIRE key 20`: sets/changes lifetime of an existing key; does not automatically re-evaluate permissions.

**Specifically:** `TTL = -1` on an `allow` decision that ought to have an expiration signals a configuration bug; never treat it as a permanently valid permission. Always set TTL when writing values and verify cache wrappers do not drop expiration on update branches.

For consistency after ACL changes, simply calling `DEL` on a single key is insufficient if another request is computing against the old ACL and writes that key back after your deletion. Versioning, write-time version checks, or an appropriate race-safe invalidation protocol must be designed. Permissions must not rely on a single unsynchronized cache delete operation.

## 8. TypeScript example: risk-based TTL and permission validity limits

The code below is **typed pseudocode** illustrating a document `read` decision service. Functions `authenticate`, `loadCurrentVersions`, `authorizeFromSource`, and `cache` must be implemented per the real system. The example deliberately uses **absolute TTL**, not auto-extending on every `GET`.

```ts
type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
  sessionExpiresAtMs: number;
  mfaFreshUntilMs?: number;
};

type Resource = {
  id: string;
  tenantId: string;
  aclVersion: number;
  classification: "internal" | "restricted";
};

type Versions = {
  entitlementVersion: number;
  policyVersion: number;
};

type Decision = {
  allow: boolean;
  reason?: string;
  expiresAtMs?: number; // Example: expiry of a specific grant, if any.
};

type CachedDecision = {
  allow: boolean;
  validUntilMs: number;
};

function ttlSecondsFromConstraints(
  subject: Subject,
  resource: Resource,
  decision: Decision,
  now: number
): number {
  const policyMaxMs =
    resource.classification === "restricted" ? 0 : 15_000;

  // Do not cache allow decisions for restricted data class per illustrative policy.
  if (policyMaxMs === 0) return 0;

  const deadlines = [
    now + policyMaxMs,
    subject.sessionExpiresAtMs,
    decision.expiresAtMs ?? Number.POSITIVE_INFINITY
  ];

  if (subject.mfaFreshUntilMs !== undefined) {
    deadlines.push(subject.mfaFreshUntilMs);
  }

  const remainingMs = Math.min(...deadlines) - now;
  return Math.max(0, Math.floor(remainingMs / 1000));
}

async function canReadDocument(
  authenticatedSubjectId: string,
  resourceId: string
): Promise<boolean> {
  const subject = await authenticate(authenticatedSubjectId);
  if (!subject.active || subject.sessionExpiresAtMs <= Date.now()) {
    return false;
  }

  // Ensure every request checks the resource belongs to the authenticated tenant.
  const resource = await loadResourceInTenant(subject.tenantId, resourceId);
  if (!resource) return false;

  // Version source must meet the revocation consistency guarantee.
  const versions: Versions = await loadCurrentVersions(subject.id, resource.id);
  const cacheKey = [
    "authz", "v1", subject.tenantId, subject.id,
    "documents.read", resource.id,
    versions.entitlementVersion,
    resource.aclVersion,
    versions.policyVersion
  ].join(":");

  if (resource.classification !== "restricted") {
    const cached = await cache.getJson<CachedDecision>(cacheKey);
    if (cached && Date.now() < cached.validUntilMs) {
      return cached.allow;
    }
  }

  const decision = await authorizeFromSource({
    subject,
    action: "documents.read",
    resource,
    context: { nowMs: Date.now() }
  });

  // Only cache decision when evaluation is complete, valid, and cacheable.
  // For deny, a separate TTL policy can be used, typically shorter.
  const ttl = ttlSecondsFromConstraints(
    subject, resource, decision, Date.now()
  );
  if (ttl > 0) {
    const validUntilMs = Date.now() + ttl * 1000;
    await cache.setJson(
      cacheKey,
      { allow: decision.allow, validUntilMs },
      { ttlSeconds: ttl }
    );
  }

  return decision.allow;
}
```

### Conditions and limitations of the example

- The server **always authenticates the subject and scopes the tenant before reading the cache**; the client must never determine `tenantId`, role, action, or version.
- The key distinguishes tenant, subject, action, resource, and permission/policy versions. If the policy depends on IP, device, location, MFA, purpose, time, or dynamic ABAC attributes, include that factor in validity checks or **do not cache** the decision.
- The example policy skips caching `restricted` results and caps `internal` at 15 seconds. These numbers are **illustrative assumptions for learning**, not general requirements.
- `validUntilMs` is an additional defensive check; actual expiration is still managed by Redis. Across multiple machines, account for clock skew, time rounding, and processing latency.
- The snippet assumes ACL/role/policy versions are sufficiently fresh. If versions are already stale, even a short TTL can grant unauthorized access.
- Reading versions, reading cache, and computing permissions still have race conditions. For systems requiring strict revocation guarantees, use an appropriate consistency/transaction model and place the PEP at the actual point of operation.
- Infrastructure errors must be handled with a **fail-closed** policy: never automatically return `allow` because the PDP or version source failed. If Redis errors, re-evaluate from the trusted source; if the permission authority is also indeterminable, deny.
- If `deny` decisions are cached, use a dedicated TTL and invalidate on new grants; do not use the default `allow` TTL to delay newly granted permissions for too long.

The example also assumes `authorizeFromSource` does not use stale attributes from another cache. If there is a role or ACL cache underneath, factor in its staleness duration as analyzed in Section 4.

## 9. TTL in HTTP, CDN, and browser caches

TTL in Redis does not govern data lifetime in the browser or CDN. Appropriate policies must be set at **every layer**.

### 9.1. Common headers

```http
Cache-Control: no-store
```

Instructs HTTP-compliant caches not to store the request/response, typically suitable for sensitive data.

```http
Cache-Control: private, max-age=30
```

Allows private caches (such as browsers) to store the response up to a 30-second freshness lifetime, while forbidding shared HTTP caches from storing responses marked `private`. Evaluate risks of shared devices, logout, and account switching before using.

```http
Cache-Control: no-cache
```

Misleading name: `no-cache` **does not mean "do not store"**; rather, it requires the cache to revalidate with the server before reusing a response. For private resources, the server must still check authorization during revalidation, even when returning `304 Not Modified`.

```http
Cache-Control: public, s-maxage=300
```

Should only be used for data genuinely permitted to be cached in shared caches per product policy. Do not apply to responses containing user/tenant-private data without corresponding permission and cache partitioning designs.

### 9.2. Do not use stale responses to bypass permission checks

Mechanisms like `stale-while-revalidate` or `stale-if-error` allow some HTTP caches to serve responses past freshness under certain conditions. **Do not apply them to responses containing sensitive data or authorization results** if serving a stale response could violate current permission decisions.

A CDN may be configured to serve responses directly from the edge before requests reach the application. In that case, authorization middleware in the API may **never run** on a cache hit. Verify the actual CDN/gateway processing path and configure bypass/`no-store` for private data, or have edge auth enforcing the same policy.

`Vary: Authorization` or `Vary: Cookie` affects cache variant selection; they do not by themselves guarantee object-level permissions, tenant permissions, or permission revocation. Tokens exposed in URLs or cache keys can also appear in logs.

### 9.3. Signed URLs and download link TTL

A signed URL typically acts as a bearer capability: anyone holding a valid URL can download according to the permissions allowed by the signature. The signed URL's TTL bounds the usage time of that capability, **different from data TTL and different from the user's permission duration**.

For example, an API checks `reports.download` and issues a URL valid for 2 minutes. If the user's permission is revoked after 10 seconds, the issued URL may continue working for the remaining lifetime, depending on the storage system and revocation mechanism. If immediate revocation is required, use a delivery method that can check permissions at download time, a very short TTL, or appropriate object/signature revocation.

## 10. Common pitfalls when configuring TTL

| Mistake | Consequence | Fix |
|---|---|---|
| Long `allow` cache because policy rarely changes | Continued access after role/ACL revoked | Limit TTL per revocation requirement, combine with versioning/invalidation |
| Sliding TTL for `allow` decisions | Frequent callers continuously extend stale permissions | Fixed TTL/hard deadline and revalidation |
| 30s decision TTL but 5-minute role cache | 30s revocation guarantee is missed | Control the entire dependency chain |
| Sharing one key across multiple tenants | Cross-tenant data leakage | Partition by tenant and enforce tenant checks |
| Key lacks action/resource | Reusing `read=true` for `export` or another resource | Scope keys by subject-action-resource-context |
| No TTL on newly written keys | Decisions can live forever | Set TTL atomically with `SET`; monitor `TTL=-1` |
| Caching `deny` too long | Newly granted permissions are unusable | Separate `deny` TTL, invalidate on grant |
| Serving stale `allow` when PDP fails | Fail-open, granting access when state is unknown | Fail-closed or check from trusted source |
| Public HTTP/CDN TTL for private data | Returning responses to wrong user/tenant | `no-store` or explicit private caching controls |
| Only deleting cache after revocation, ignoring races | In-flight request writes back deleted decision | Versioning/version check on write |
| Using TTL to replace permission checks on download endpoints | Downloading reports after losing permission | Re-authorize before download, including signed URLs |
| Same TTL for all actions | Overly broad caching for sensitive operations | TTL policy tailored by data/action/context |

## 11. Auditing, measuring, and monitoring TTL

Observe **security behavior** alongside cache hit ratio:

- **Age of decisions used:** how many seconds remained on cached entries when returning `allow`.
- **Actual revocation latency:** time from when a permission change takes effect until all relevant access paths properly deny.
- **Version/invalidation failure rate:** delayed or lost events, keys still served after version increment.
- **Keys without TTL:** detect `allow` decisions stored indefinitely due to write bugs.
- **Fail-closed count:** PDP/Redis/ACL source failures where the system safely denied.
- **Cache hit/miss by decision type:** evaluate performance without exposing resource IDs or PII in metrics.
- **Cross-layer discrepancies:** compare application, reverse proxy, CDN, browser, replicas, and background workers.

Audit logs should capture subject, tenant, action, resource (or protected identifier), decision, policy/ACL version, timestamp, correlation ID, and cache hit/miss where appropriate. Do not log access tokens, session cookies, sensitive data payloads, or active signed URLs. Measure and test revocation latency in a multi-instance environment rather than assuming theoretical TTLs suffice.

## 12. Cache TTL and authorization testing matrix

Testing must include both cache-warming requests and repeated requests after permissions change. Actively control time with mocked clocks in unit tests, and use real time when verifying Redis/CDN, replication, or multi-service paths.

| Scenario | How to execute | Expected result |
|---|---|---|
| **Fixed TTL** | Cache `allow`, read repeatedly before and after limit | Hits do not extend TTL; after hard expiry, re-evaluate |
| **Role revoked before TTL** | Cache `allow`, admin revokes role right after | New permission applies within committed revocation bound |
| **Modify ACL of one resource** | Keep role but revoke permission to view report | That resource is denied; others are not unduly affected |
| **Policy change** | Increment policy version while old TTL remains | Decisions from old policy are not served |
| **MFA expires early** | Expected decision TTL 30s, MFA has only 5s left | Do not use `allow` past MFA expiration |
| **Multi-tier role and decision caches** | Role cache 60s, decision cache 30s | Measured latency matches overall guarantee, not just 30s |
| **Sliding TTL regression** | Call multiple times within TTL intervals | `allow` age is not extended indefinitely |
| **Different action** | Cache `read=allow`, request `delete` or `export` | Do not reuse decision for wrong action |
| **Different tenant** | Warm key in tenant A, use same resource ID in tenant B | No cross-tenant access |
| **Different user in same tenant** | User A has permission, user B does not | B does not receive A's data/decision |
| **Cached `deny` after grant** | `deny` cached, admin grants permission | New permission takes effect within committed time |
| **Redis disconnected** | Induce cache error while stale `allow` state exists | Infrastructure error does not turn into permission grant |
| **Permission authority unreachable** | PDP/ACL service errors when cache needs re-evaluation | Fail-closed, log appropriate event |
| **Redis key missing TTL** | Intentionally omit `EX` | Test/monitoring detects key existing without expiration |
| **CDN/HTTP `304`** | User has ETag, then permission is revoked | Server does not use `304` to bypass permission checks |
| **Race during invalidation** | Revoke permission while in-flight request computes `allow` | Old decision is not written back and kept serving |
| **Already-issued signed URL** | Revoke permission before URL expires | Behavior matches published capability revocation model |

### Pseudocode test example with mocked clock

```ts
it("does not extend allow decision via cache hits", async () => {
  clock.set("2026-11-28T09:00:00Z");
  await grant("user_42", "reports.read", "report_57");

  expect(await canRead("user_42", "report_57")).toBe(true);
  clock.advanceSeconds(9);
  expect(await canRead("user_42", "report_57")).toBe(true);

  clock.advanceSeconds(7); // Total 16 seconds > 15-second fixed TTL.
  await revoke("user_42", "reports.read", "report_57");

  expect(await canRead("user_42", "report_57")).toBe(false);
});

it("does not reuse allow across tenants or actions", async () => {
  await grant("user_A", "reports.read", "report_57");
  expect(await canReadAs("tenant_A", "user_A", "report_57")).toBe(true);

  expect(await canReadAs("tenant_B", "user_B", "report_57")).toBe(false);
  expect(await canExportAs("tenant_A", "user_A", "report_57")).toBe(false);
});
```

This is pseudocode requiring appropriate fixtures and clock injection. In the first test, pin the time source wherever the application reads time, ensuring the simulation does not depend on real `Date.now()`. Supplement with real integration tests to verify Redis TTL and invalidation channels, since mocked clocks in unit tests do not verify external system behavior.

## 13. Guided practical exercise

A SaaS system has three layers:

- **Identity Service** caches user roles for 60 seconds.
- **Authorization Service** caches `reports.read=allow` decisions for 30 seconds.
- **API Gateway/CDN** is configured with a 120-second response cache for all `GET /reports/{id}` URLs.

Security goal: a user whose permission was revoked must not view sensitive reports after the revocation operation succeeds; reports may contain different data depending on tenant and assigned region.

Complete the following:

1. Diagram the request flow from user to CDN, API, PDP, Identity Service, and data source; pinpoint where a cache hit could bypass the PEP.
2. List the components in the cache key: tenant, subject, action, resource, context, role/ACL/policy version, and data scope.
3. Identify why the three TTLs of 60/30/120 seconds **fail** the immediate revocation goal, and propose suitable mechanisms for each layer.
4. Design re-authorize on access or a sufficiently strong consistency approach; configure HTTP caching so private responses are never mis-served.
5. Add versioning/invalidation when roles, ACLs, and policies change; define behavior when events are delayed or Redis/PDP fails.
6. Write tests covering cache hits before revocation, revocation while cache is live, different user/tenant, stale role cache, `304`, CDN cache hit, and concurrent requests.

**Assessment hint:** Do not simply propose "reduce all TTLs to 1 second" as an immediate revocation solution. Even a small TTL has a discrepancy window and can mask permission verification bugs; access-point permission checks are needed, ensuring source data and cache layers are consistent as required.

## 14. Things to remember

1. **TTL governs the age of a cache entry, not the validity guarantee of access permissions.**
2. **An `allow` cache must be scoped by subject, action, resource, tenant, and ABAC conditions affecting the decision.**
3. **Permission changes within TTL require re-evaluation, invalidation, versioning, or an appropriate consistency design**; no positive TTL guarantees immediate revocation.
4. **TTLs across multiple layers can compound total revocation latency**. Measure the entire real path, including role cache, PDP, API, CDN, and replicas.
5. **Sliding TTL and stale-while-revalidate are very dangerous for `allow` decisions** if they can serve stale permissions after revocation.
6. **Private data and authorization decisions must be enforced by a server-side PEP**, even on cache hits; cache failures must never turn into default grants.
7. **Tests must warm the cache and then change permissions**, combining time simulation, integration tests, and lost-event/race-condition scenarios.
