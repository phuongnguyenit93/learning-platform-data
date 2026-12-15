# Decision Cache — Caching Authorization Decision Outcomes

In the **Policy decision** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, the system continuously answers one question: **is the subject permitted to perform the action on the resource in the current context?** An application handling thousands of requests per second may have to evaluate the same policy repeatedly—loading roles/memberships, ownership relationships, ACLs, and resource attributes. A **decision cache** reduces repeated computation by temporarily storing **authorization evaluation outcomes**.

However, authorization decisions have **data-dependent validity lifetimes**. A `Permit` outcome computed while Alice was still a member of tenant A can immediately become wrong once her permission is revoked or the document moves to another tenant. Therefore, caching decisions is safe only when **key scope, data provenance, expiration, revocation, and consistency** are properly designed. This sits at the intersection of performance and security across RBAC, ABAC, object-level permissions, and multi-tenant systems.

## 1. What Is a Decision Cache?

A **decision cache** is temporary storage for the outcome of a permission check so it can be reused **when all inputs affecting the outcome remain equivalent and the decision is still valid**.

Model:

```text
decision = evaluate(
  subject,
  action,
  resource,
  context,
  policy
)

cache[decisionKey] = {
  decision,
  expiresAt,
  metadataForValidation
}
```

An outcome may be `Permit` or `Deny`; some PDPs (Policy Decision Points) also use `NotApplicable` and `Indeterminate`. **Never convert** the latter two into `Permit` by default. If the cache lacks a matching record or cannot prove the cached decision remains valid, the system must **re-evaluate or deny safely**.

### What Is Cached vs. What Must Not Be Inferred

| Data | Is It a Decision Cache? | Notes |
| --- | --- | --- |
| `Permit` for `user:42` reading `doc:17` | Yes | Reusable only while all underlying decision conditions remain valid |
| `Deny` for `user:42` updating `doc:17` | Can be | Use an appropriate TTL; permissions may be newly granted |
| User's membership in tenant A | No; **attribute/relationship cache** | May be used by PDP, yet has its own lifecycle |
| Policy's role → permission list | No; **policy cache** | Policy updates require version management |
| Auth session, public key/JWKS, or token | No; **authentication-related cache** | Does not replace object-level authorization decisions |
| Previously read document contents | No; **data/response cache** | Must verify permissions when serving data from cache |

A common mistake is concluding "the user has a valid token" or "they were allowed once earlier" means subsequent requests are also allowed. **Identity authentication** only establishes a trusted principal; **authorization** still depends on the current action, object, tenant, relationships, and context.

## 2. Why Is Caching Decisions Harder Than Normal Data Caching?

Suppose Alice is an `editor` in tenant A, document `doc_17` belongs to A, and policy permits Alice to read the document. At 10:00, the PDP returns `Permit` and the PEP caches it. At 10:01, an administrator revokes Alice's membership. If the PEP reuses `Permit` until 10:15 without checking validity, Alice can still read the document despite losing access.

Beyond role revocation, a decision can change due to:

- **Subject:** account locked; role or group changed; session expired; multi-factor authentication status no longer satisfied.
- **Action:** `read` differs from `update`, `delete`, `export`, or `share`. Never reuse one action's outcome for another action.
- **Resource:** owner, tenant, ACL, classification, `archived` status, or parent–child relationships changed.
- **Context:** timestamp, IP, risk level, authentication method, device posture, or business limits changed.
- **Policy:** rule versions and allow/deny combining strategies were updated.

For RBAC, the cache must reflect **scoped** role assignments. For ABAC, attributes shaping decisions may change frequently. For object-level permissions, `resourceId` and relationships like `ownerId` or ACLs are essential. In multi-tenant SaaS, a cross-tenant cache hit is a severe data isolation failure.

> **Core principle:** Use a cache hit only when the PEP/PDP can prove it represents **the exact same authorization request over the exact same policy and relevant data state**.

## 3. Where Does the Decision Cache Live in PDP/PEP Architecture?

| Component | Role | Cache Considerations |
| --- | --- | --- |
| **PEP — Policy Enforcement Point** | Blocks or allows at API/service | Never skip permission checks just because data/response is already cached |
| **PDP — Policy Decision Point** | Evaluates policies | May cache decisions once inputs and freshness are verified |
| **PIP — Policy Information Point** | Supplies attributes and relationships | May cache attributes separately, yet must ensure proper versions/TTLs |
| **PAP — Policy Administration Point** | Manages policies | When publishing a new policy, increment version and invalidate old decisions |

One integration approach:

```mermaid
flowchart TD
    A[API request] --> B[PEP authenticates request]
    B -->|Invalid| X[401]
    B --> C[Load trusted inputs and versions]
    C --> D[Build decision cache key]
    D --> E{Cache hit and still valid?}
    E -->|Yes| F[Read cached decision]
    E -->|No| G[PDP evaluates policy]
    G --> H[Store decision if cacheable]
    H --> I[PEP enforces decision]
    F --> I
    I -->|Permit| J[Protected operation]
    I -->|Deny or uncertain| K[Deny safely]
```

The cache may reside inside the PDP, near the PEP, or in a shared service. **Placement does not guarantee safety**: whichever component reuses the cache must still know which inputs the key represents, which policy version produced it, and when re-evaluation is required.

### Two Typical Deployment Topologies

1. **Local cache per service/instance:** fast access, minimal network dependency; conversely, permission revocations and policy updates must propagate to every instance or be bounded by short TTLs.
2. **Shared/distributed cache:** multiple PEPs/PDPs share records, making centralized invalidation easier; however, network failures, write races, data versions, key partitioning, and cache access controls must be handled.

If a cache fails to reflect revocations within the system's required deadline, proximity and low latency do not compensate for the security risk.

## 4. Designing Cache Keys from Subject–Action–Resource–Context

A sound cache key must distinguish **every input that alters the decision**. The exact field set depends on the policy, yet at minimum consider:

| Group | Commonly Needed Key Components | Risk If Omitted |
| --- | --- | --- |
| **Subject** | Stable internal ID; principal type; version of account/role/membership state | Reusing another user's or revoked permissions |
| **Action** | Exact action code, such as `document:read` | Using `Permit read` to edit/delete/share |
| **Resource** | Resource type and ID; owning tenant; version of permission attributes or ACL | Decision on document A reused for document B |
| **Context** | Attributes affecting the decision: auth level, delegation scope, risk tier, time bucket... | Applying old-context permission after conditions changed |
| **Policy** | Policy ID and version or fingerprint of the policy set | Using stale results after new rules rolled out |
| **Namespace** | Key format version, environment/app if infrastructure is shared | Key collisions or reuse across incompatible environments |

A conceptual key:

```text
authz:v2 |
subject=user:42; subjectAuthzVersion=18 |
action=document:read |
resource=doc:17; resourceAuthzVersion=7 |
tenant=org_a |
policy=documents-read@2026-11-28.3 |
contextAuthnVersion=5
```

That is an **illustrative representation**, not a literal string to dump into logs. In real implementations, use structured serialization preventing delimiter ambiguity, and consider hashing keys to avoid exposing identifiers operationally.

### Flawed Key Examples and Consequences

```ts
// WRONG: same resourceId shared across all users, actions, and tenants.
const key = document.id;

// STILL INSUFFICIENT if policy also depends on role, ACL, context, and version.
const key2 = `${principal.id}:${document.id}`;
```

If Alice reads `doc_17` and receives `Permit`, and Bob requests the same ID, a cache keyed solely on `document.id` can serve Alice's `Permit` to Bob. If the same ID can appear across different tenants, omitting `tenantId` creates cross-tenant risk. Keying by subject and resource **remains insufficient** if permissions or policies change unbeknownst to the cache.

### Time-Dependent Context Needs Special Handling

A policy like "reports may only be exported from 09:00 to 17:00" has a continuous time input. You cannot omit time from the key and reuse `Permit` into the evening. You can use a **time bucket** proven to align with policy boundaries, cap TTL at 17:00, or skip caching such decisions. Similarly, when MFA must be valid within 5 minutes, a `Permit`'s TTL must end **no later than when MFA expires**.

Putting an exact per-request timestamp into the key makes the cache never hit. Bucketing time is safe only when no bucket spans a permission transition.

## 5. TTL, Invalidation, and Decision Lifecycle

**TTL (time to live)** is the maximum duration an entry may survive. TTL **is not a promise that permissions will not change during that window**. A permission can be revoked immediately after a cache write.

Strategies are often combined:

| Mechanism | Idea | Pros | Limitations |
| --- | --- | --- | --- |
| **Short TTL** | Entry expires after a small interval | Easy to implement, bounds stale window | May still honor stale `Permit` until TTL expires |
| **Versioned key** | Include policy/membership/resource versions in key | Never hits old entry once version changes | Must read sufficiently fresh versions and bump version atomically with permission changes |
| **Event-driven invalidation** | Role/ACL/policy change emits key-deletion events | Fast reaction when events arrive reliably | Delayed, dropped, or out-of-order events create inconsistency windows |
| **Pre-use revalidation** | Verify metadata/version at authoritative source | Reduces stale-state decisions | Incurs lookup cost and requires source consistency |
| **No caching** | Evaluate fresh on every request | Fits especially sensitive actions | Higher PDP/PIP resource cost |

Typically, **TTL + versioned key + invalidation** are combined, yet each mechanism is safe only when matched to revocation SLAs and data sensitivity.

### Events That Must Trigger Invalidation Consideration

- Principal locked, membership revoked, role/group changed.
- ACL/grant added, edited, or deleted; resource owner or tenant changed.
- Resource moved between folders/projects, classification changed, state transitioned, or expired.
- New policy published, rolled back, or rule combining changed.
- Delegation expired, step-up/MFA session no longer meets conditions, context shifted.

**Versions must carry specific security meaning.** If `resourceAuthzVersion` increments only when document text changes and not when ACLs change, that version cannot protect a decision cache. If updating a role and bumping `membershipAuthzVersion` are two independent non-atomic operations, a window for reading stale permissions remains.

### TTL for Permit vs. Deny

Stale `Permit` results risk unauthorized access when permissions are revoked; choose TTLs and invalidation according to sensitivity. Stale `Deny` does not usually open access, yet can lock out a newly authorized user. Some applications set shorter TTLs for `Deny` or skip negative caching, especially when newly granted access must take effect quickly.

There is no universal "standard" TTL number. Validity lifetimes must be decided from **business requirements, security risk, revocation latency, event reliability, and source freshness**. Even a 10-second TTL is too long if immediate revocation is required; a 1-hour TTL might be acceptable for unchanging public data yet inappropriate for confidential documents.

## 6. TypeScript Example: Versioned and Time-Bounded Cache

Suppose a document management app has an **illustrative** policy:

1. User is authenticated and account is `active`; the server loads current membership in the document's tenant.
2. Document must be `active`. Roles `viewer`, `editor`, and `tenant_admin` may read `internal` documents in that tenant.
3. For `restricted` documents, only the owner or an `editor`/`tenant_admin` in the tenant may read, **and MFA must be verified within 5 minutes**.
4. Missing any condition returns `Deny`.
5. Every effective permission change **must increment the appropriate version**. Subject/resource/version are loaded server-side before checking cache.

These are rules of a hypothetical product, not default role meanings or MFA standards for all applications.

### Data Types and Policy Function

```ts
type Role = "viewer" | "editor" | "tenant_admin";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
  authzVersion: number;
  expiresAtMs: number | null;
};

type Subject = {
  id: string; // from server-authenticated and mapped principal
  active: boolean;
  authzVersion: number; // incremented when relevant account/grant changes
  mfaVerifiedAtMs: number | null; // server-verified MFA evidence
  memberships: readonly Membership[];
};

type DocumentResource = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "internal" | "restricted";
  state: "active" | "archived";
  authzVersion: number; // incremented when ACL, owner, tenant, state... change
};

type Decision =
  | { allow: true; reason: "READ_ALLOWED" }
  | {
      allow: false;
      reason: "INACTIVE" | "NO_MEMBERSHIP" | "ROLE_DENIED" | "MFA_REQUIRED";
    };

const MFA_MAX_AGE_MS = 5 * 60 * 1000;

function evaluateRead(
  subject: Subject,
  document: DocumentResource,
  membership: Membership | undefined,
  nowMs: number
): Decision {
  if (!subject.active || document.state !== "active") {
    return { allow: false, reason: "INACTIVE" };
  }
  if (
    !membership ||
    !membership.active ||
    membership.tenantId !== document.tenantId ||
    (membership.expiresAtMs !== null && nowMs >= membership.expiresAtMs)
  ) {
    return { allow: false, reason: "NO_MEMBERSHIP" };
  }

  if (document.classification === "restricted") {
    const hasRestrictedRole =
      subject.id === document.ownerId ||
      membership.role === "editor" ||
      membership.role === "tenant_admin";
    if (!hasRestrictedRole) return { allow: false, reason: "ROLE_DENIED" };

    const mfaAt = subject.mfaVerifiedAtMs;
    if (
      mfaAt === null ||
      !Number.isFinite(mfaAt) ||
      mfaAt > nowMs ||
      nowMs - mfaAt >= MFA_MAX_AGE_MS
    ) {
      return { allow: false, reason: "MFA_REQUIRED" };
    }
  }

  return { allow: true, reason: "READ_ALLOWED" };
}
```

To illustrate caching, an abstract interface is used below. `get` and `set` are assumed to handle entry expiration, while versions are always fetched from authoritative sources. For systems allowing multiple memberships/roles in one tenant, an explicit permission-merging rule is needed; this example assumes **at most one active membership** per subject–tenant.

```ts
type CachedDecision = {
  value: Decision;
  expiresAtMs: number;
};

interface DecisionCache {
  get(key: string): Promise<CachedDecision | undefined>;
  set(key: string, item: CachedDecision, ttlMs: number): Promise<void>;
}

type ReadInput = {
  subject: Subject;
  document: DocumentResource;
  policyVersion: string;
  nowMs: number; // server clock
};

async function readWithDecisionCache(
  cache: DecisionCache,
  { subject, document, policyVersion, nowMs }: ReadInput
): Promise<Decision> {
  const membership = subject.memberships.find(
    (m) => m.tenantId === document.tenantId && m.active
  );

  // Array with fixed field order avoids manual string-concatenation ambiguity.
  // Valid ONLY for this policy: no unrepresented context attributes exist.
  const cacheKey = JSON.stringify([
    "authz:v1",
    "document:read",
    subject.id,
    subject.active,
    subject.authzVersion,
    subject.mfaVerifiedAtMs,
    document.tenantId,
    document.id,
    document.ownerId,
    document.classification,
    document.state,
    document.authzVersion,
    membership?.role ?? null,
    membership?.active ?? null,
    membership?.authzVersion ?? null,
    membership?.expiresAtMs ?? null,
    policyVersion,
  ]);

  const hit = await cache.get(cacheKey);
  if (hit && hit.expiresAtMs > nowMs) return hit.value;

  const decision = evaluateRead(subject, document, membership, nowMs);
  const baseTtlMs = decision.allow ? 15_000 : 3_000; // example values only

  // Never keep Permit past membership expiration or MFA validity.
  const membershipRemaining =
    membership?.expiresAtMs === null || membership === undefined
      ? Number.POSITIVE_INFINITY
      : membership.expiresAtMs - nowMs;
  const mfaRemaining =
    decision.allow && document.classification === "restricted"
      ? (subject.mfaVerifiedAtMs ?? 0) + MFA_MAX_AGE_MS - nowMs
      : Number.POSITIVE_INFINITY;

  const ttlMs = Math.max(
    0,
    Math.min(baseTtlMs, membershipRemaining, mfaRemaining)
  );
  if (ttlMs > 0) {
    await cache.set(
      cacheKey,
      { value: decision, expiresAtMs: nowMs + ttlMs },
      ttlMs
    );
  }
  return decision;
}
```

**Why does the example put these fields in the key?** `subject.id` prevents reusing another user's decision; `action` is fixed per function; `document.id` and `tenantId` prevent reusing results across objects; role, membership/version, owner, classification, and state affect the policy; `policyVersion` ensures policy updates rotate keys; `mfaVerifiedAtMs` separates pre/post re-authentication contexts. `Permit` TTL is further capped by membership expiration and MFA expiration.

### Conditions for the Example to Be Truly Safe

- **Each new request must be authenticated.** `subject`, `document`, and versions are read from trusted sources with proper freshness **before** reading the cache. Reading every attribute reduces cache gains; in practice lightweight metadata or version stores can be used, yet correctness must never be sacrificed.
- **Versions must change whenever permissions change** and be read consistently. If an ACL changes without incrementing `document.authzVersion` or invalidating cache, the key can still return a stale `Permit`. Account/membership and resource data require clear version-update rules.
- **Define all policy dependencies.** Adding `ipRiskLevel`, `projectId`, `delegationScope`, or scheduled time windows to the decision requires updating cache keys/TTL/invalidation or **disabling caching**. The code is valid strictly for the published illustrative policy.
- **Protect cache entries.** Cache namespaces must be access-controlled so clients cannot write fake `Permit` values; shared multi-app/multi-tenant caches must isolate read/write access and data formats.
- **Do not rely on cache for sensitive transactions** if immediate revocation is required or state can change between check and execution. Checks inside DB transactions or conditional updates may be needed.
- **Handle cache errors safely.** If the cache fails, re-evaluate from trusted permission sources or return an error/denial. Never use an expired `Permit` entry as a "fallback" for protected resources.

The code focuses on illustrating the right model; it omits repositories, cache adapters, retries, instrumentation, and exception handling. Never copy the snippet into production without meeting the conditions above.

## 7. How Caching Impacts RBAC, ABAC, ReBAC, and Multi-Tenancy

| Model | Data Causing Decisions to Change | Mechanisms to Watch |
| --- | --- | --- |
| **RBAC** | New/revoked roles; role scope by tenant/project | Assignment and policy versions; never cache roles as global attributes |
| **ABAC** | Changes in department, classification, account status, auth assurance, timestamp | Exact attributes used by policy; TTL bounded by expiration |
| **Object-level permissions** | Owner, ACL, grant, resource state changes | Resource/ACL version and invalidation when relationships change |
| **ReBAC** | `viewer`/`editor` edges, group memberships, parent–child links added/removed | Graph/namespace/version changes; revoke permissions along all valid paths |
| **Multi-tenant** | Subject switches tenant, resource moves tenant, cross-tenant sharing | Real owning tenant and approved share policies must be in decision and cache scope |

ReBAC example: Bob can read a document because he has `viewer` on the parent folder. The owner moves the document into a restricted folder. Even if the document's direct ACL did not change, **the permission derivation path changed**, so any `Permit` cached from the old folder must be invalidated or old keys must stop matching. A version tied solely to the document's direct ACL will miss this.

For intentional cross-tenant sharing, policy may examine both source and target tenants. Both scopes must be included if they affect the decision; never infer from client-sent `tenantId` or reuse outcomes from an earlier share request.

## 8. Caching Decisions on Read vs. Write Endpoints

**Read APIs** often repeat identical permission checks, making decision caching helpful. However, the API must still check permissions **before returning data**, even when content already sits in a response/data cache or CDN. For private data, CDNs must configure caching properly per identity/permission; if that cannot be guaranteed, avoid shared response caching.

**Write APIs**, such as `document:update`, `invoice:approve`, `share:create`, and `share:revoke`, also need to control **state at write time**. A previously cached `Permit` does not prove an invoice is still pending approval or that the approver still has sufficient limit when the transaction commits.

Safe flow example for `share:create`:

```text
1. Authenticate actor and load resource, recipient, and active membership
2. Evaluate share policy (typically without long-lived Permit caching)
3. Inside a transaction or guarded update mechanism:
   - confirm actor still holds permission under mandatory constraints
   - confirm resource and recipient remain valid
   - persist grant, new version, and audit
4. Invalidate decisions potentially affected by the new grant
```

If permission checks sit far from the write step, concurrent mutations can create **TOCTOU (time of check to time of use)** bugs. Decision caches do not solve TOCTOU; they can sometimes increase the chance of using stale decisions. For sensitive workflows, use locking/transactions or consistent condition checks right at enforcement time.

## 9. Failures and Safe Error-Handling Modes

| Incident | Risky Behavior | Designed Behavior to Implement |
| --- | --- | --- |
| Cache unreachable | Auto-allow to preserve performance | Call PDP/trusted permission source; if impossible, deny or return safe error |
| PDP error/`Indeterminate` | Use stale `Permit` regardless of TTL or version | Never grant access without proving a valid decision |
| Unable to read policy version | Default to old version | Bypass cache / re-evaluate with trusted policy or deny |
| Invalidation event lost | Instances keep `Permit` after revocation | Bounded version revalidation/TTL and event recovery plan |
| Cache flushed en masse | Latency spikes abruptly | Rate-limit PDP load, build capacity headroom, yet never skip authorization |
| Race among many cache misses | Repeated PDP calls and high load | Use single-flight or appropriate batching without altering permission semantics |
| Clock skew across instances | Entry used past expiration | Cache-managed relative TTL, trusted clocks, conservative bounds |

**Fail closed** means never allowing a protected operation when valid permission cannot be confirmed. Not every error must return the exact same HTTP code: `401` is an authentication issue, `403` is insufficient permission, and infrastructure dependency errors may return `503`. The invariant is **never turn errors into Permit**.

## 10. Auditing, Observability, and Governing Cached Decisions

Decision caches improve performance yet can hide some PDP calls from visibility. If audit requirements mandate logging **every access**, the PEP must still record accesses even when decisions come from cache.

Useful metrics:

- `cache_hit`, `cache_miss`, `cache_expired` by action, resource group, and decision group (do not attach raw user IDs directly to metrics).
- `Permit`/`Deny` ratios, PDP/PIP latency, cache read latency.
- Latency **from permission revocation until cache stops serving Permit**, across different instances.
- Invalidation counts, event delivery errors, version mismatches, and entries rejected for staleness.
- Cache usage frequency on sensitive actions, bypasses, and failures reading policy/attribute versions.

Audit records can include `subjectId`, `action`, `resourceId`, `tenantId`, decision, reason, policy version, timestamp, and `fromCache` flag. **Never log tokens, secrets, document contents, or full cache keys containing sensitive data**. For large systems, a stable hash of the key may be used for diagnostics under appropriate data-protection policies.

In policy governance, the PAP must publish verifiable policy versions and maintain invalidation/impact-assessment procedures for deployments or rollbacks. Sensitive permission revocation needs a **measurable revocation latency target**, rather than relying on an arbitrarily picked TTL.

## 11. Decision Cache Test Matrix

Do not test only whether "cache hits are faster". The most important tests must prove the cache **never changes whether a decision is allow or deny**.

| Scenario | Expectation |
| --- | --- |
| Alice reads document A twice, all inputs unchanged | Second call may hit; outcome matches PDP |
| Bob reads the same document A | Does not use Alice's `Permit`; evaluates for Bob |
| Alice requests `document:update` after getting `document:read` | Does not use `Permit read` to grant update |
| Alice has role in tenant A, document B belongs to another tenant | Does not reuse A's result; evaluates B under its real tenant |
| Alice's role/membership is revoked | Beyond committed revocation SLA, cache returns no stale `Permit` |
| Document ACL/owner changes | Key or invalidation reflects change; does not serve old permission |
| Document moves to a new folder/project | Inherited permissions re-evaluated, even if direct ACL is unchanged |
| New policy forbids exporting reports | `Permit` computed under old policy version is no longer valid |
| MFA just expired after 5 minutes | Does not hit MFA-requiring `Permit` past expiration |
| Risk/IP context changes and policy depends on it | Key or bypass reflects new context |
| Recipient granted permission after cached `Deny` | `Deny` does not persist beyond acceptable grant-propagation delay |
| Cache backend/PDP/version store fails | Never returns unverified stale `Permit`; handles error safely |
| Two threads concurrently alter permissions and access | No grant window exceeding committed consistency guarantees |
| Multi-instance deployment, one instance gets delayed invalidation | Revocation obeys latency target or instance safely denies |
| Client sends spoofed `isAdmin=true` or fake `tenantId` | Does not affect trusted cache key or permission outcome |

### A Critical Regression Test

Create this scenario:

1. Bob has `viewer` in tenant A; calls API to read `doc_17` and gets `Permit` (cache is warmed).
2. Administrator revokes Bob's permission or moves `doc_17` to tenant B.
3. Before and after the committed revocation deadline, Bob repeats **the exact same API, same token, same resource ID**.
4. Verify no `Permit` remains past the guaranteed deadline, including across multiple instances and when invalidation events are delayed.

This test closely models real-world risk: an API still "checks permissions" in code yet returns **stale outcomes** after authorization data changed.

### Self-Assessment Questions

**Question 1.** Cache key uses only `userId + resourceId`. After the user's role is revoked, the API still allows reading because `Permit` remains cached. What should be fixed?

**Answer:** Include factors affecting authorization in the key/validation model—such as action, tenant, policy version, membership/ACL version—or reliable invalidation mechanisms; ensure appropriate revocation latency.

**Question 2.** An invoice approval API received a cached `Permit` 30 minutes ago. The invoice is now `approved` and the approver's limit was lowered. Can that `Permit` be reused to update again?

**Answer:** No. State and limit are decision inputs that changed. Re-evaluate and enforce consistency directly inside the write transaction.

**Question 3.** `Deny` was cached because Alice lacked membership. Shortly afterward, Alice is invited to the project. Why might the API keep denying?

**Answer:** The cached `Deny` became stale. Use versioning/invalidation or short TTLs so newly granted permissions take effect within desired bounds.

**Question 4.** Why is putting `policyVersion` in the cache key still insufficient against stale decisions?

**Answer:** Because roles, ACLs, owners, tenants, and context can change **while the policy itself stays unchanged**. Keys/versions or invalidation must also cover policy input data.

## 12. Key Takeaways

**A decision cache optimizes authorization evaluation, never acting as an independent source of permissions.** A cache hit is valid only when bound to the **exact subject, action, resource, context, and policy** over a still-valid data state.

To implement safely, identify every decision dependency; design tenant-scoped, versioned cache keys; cap TTLs to expiration boundaries; plan invalidation whenever roles, ACLs, relationships, or policies change; handle errors by re-evaluating or denying safely; and test revocation after caches are warmed. For actions changing permissions, approvals, or sensitive data, prefer fresh decisions paired with consistency checks directly at the server and write transaction.
