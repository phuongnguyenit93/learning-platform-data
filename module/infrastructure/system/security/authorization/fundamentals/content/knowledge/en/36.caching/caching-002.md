# Full-Context Cache Keys in Authorization Systems

## Lesson Objectives

In the **Caching** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson addresses a problem that easily causes data exposure: **two requests that look similar but have different authorization contexts sharing the same cache key**. The lesson scope ties to the **subject, action, resource, and context** authorization model, combining RBAC, ABAC, object- and tenant-level permissions, server-side enforcement, and access bug testing.

After completing this lesson, you will be able to:

- Identify when caching creates **cross-user**, **cross-tenant**, **BOLA/IDOR** risks, or reuses an expired authorization decision.
- Determine the mandatory components of a cache key for an **authorization decision**, distinguishing it from a data/response cache key.
- Canonicalize context that may vary by tenant, actor, action, resource, policy, membership, delegation, and environmental conditions.
- Design a **cache key, TTL, invalidation, and bypass** strategy so that an old `ALLOW` decision does not automatically live forever.
- Write code examples, logging plans, and test suites ensuring caching does not break authorization boundaries.

## 1. Why is a context-deficient cache key dangerous?

Suppose an application has the API:

```http
GET /tenants/t-a/invoices/INV-42
Authorization: Bearer <access-token>
```

Alice is a member of tenant `t-a` and is allowed to view invoice `INV-42`. Bob does not have permission to view this invoice. To optimize, the development team caches the check result using a key with only the ID:

```typescript
// WRONG: Alice's decision is reused for every user.
const key = "invoice:read:" + invoiceId;
const allowed = await authorizationCache.get(key);
if (allowed === true) return repository.findById(invoiceId);
```

If Alice calls first and the `ALLOW` result is stored, Bob can call later, get a cache hit, and read the same record. This mistake can happen **even when the initial permission check was completely accurate**.

A similar bug is using a `userId:resourceId` key while omitting tenant, action, or permission version. When Alice switches tenants, changes roles, has membership revoked, or is only allowed to view certain fields, the old key can still map to the wrong decision.

**Principle:** Two requests **may share an authorization decision cache entry only** when all inputs **that can affect the decision** are identical, or the system has another mechanism ensuring inputs not recorded in the key remain equivalently valid. If that cannot be proven, **do not cache the decision**.

## 2. Distinguishing three types of caches

| Cache type | What does it store? | Bad key example | What must be protected |
| --- | --- | --- | --- |
| **Authorization decision cache** | `ALLOW` / `DENY` result for a specific decision | `authz:INV-42` | Subject, action, resource, tenant, policy, and context affecting the decision |
| **Data/object cache** | Resource data, possibly unpersonalized | `invoice:INV-42` | Must check authorization on every serve; tenant/field data may need separate scoping |
| **HTTP/response cache** | Full status, headers, body returned to caller | `GET:/invoices/INV-42` | Personalized data, user/tenant permissions, field-level, headers, and shared cache policy |

A **shared data cache** can be reasonable if every request undergoes a current permission check **before** fetching data and cached data contains no fields beyond the permitted scope. However, an **authorization decision cache** directly affects allowing/denying, so key mis-sharing can be an immediate authorization flaw.

Do not infer permission merely because "the resource is already in the cache." A cached `200` response is not proof that the current caller is authorized.

## 3. Components of an authorization cache key

A decision is modeled as follows:

```text
decision = authorize(
  subject, action, resource, context, policy
)
```

Therefore, key design must start from **the data the policy actually uses**, not from the list of URL parameters easiest to grab.

| Group | Components that may affect the decision | Example |
| --- | --- | --- |
| **Subject** | Principal type, stable identifier, identity issuer | `user:alice`, `issuer=idp-a` |
| **Actor and delegation** | Who is acting, who is represented, delegation session | Admin Carol impersonates Bob; session `imp-73` |
| **Tenant/scope** | Verified tenant, active organization/group/project | `tenant=t-a`, `project=p-4` |
| **Action** | Exact operation per policy | `invoice:read` differs from `invoice:export` or `invoice:update` |
| **Resource** | Resource type, ID, tenant, owner/ACL scope | `invoice/INV-42` in `t-a` |
| **Subject permission version** | Revision of membership, roles, groups, or direct grants | `subject_authz_rev=108` |
| **Policy and resource attribute version** | Policy revision, ACL/owner/state version | `policy_rev=17`, `resource_authz_rev=9` |
| **Dynamic ABAC conditions** | Purpose, approval step state, network zone, risk level, time | `purpose=support`, `risk=low` |
| **Output parameters if policy depends on them** | Field list, data masking level, export mode | `fields=id,amount` |

This is a **list of potentially necessary dimensions**, not a rule to concatenate all of them into every key. For instance, if viewing invoices does not depend on network zone, network zone is not needed; conversely, if the policy depends on device risk level, omitting it is a security flaw.

### 3.1. Subject and caller are not always the same

In a direct user request, `actor` and `effective_subject` may both be Alice. But when `report-service` calls `invoice-service` on Alice's behalf, the receiving service must check both **the workload's API calling permission** and **Alice's permission on the invoice**. A cache key containing only Alice may skip the calling service's permission; containing only `report-service` skips Alice's permission.

In **impersonation**, actor Carol, effective subject Bob, and delegation session `imp-73` may all affect the decision. If switching to another employee or the impersonation session ends, the old decision must not be reused.

Do not take actor, effective subject, or tenant from client-asserted `X-User-Id` / `X-Tenant-Id`. Keys must only be constructed **after server-side authentication and context normalization**.

### 3.2. Resource must have an identifier within the right scope

If invoice IDs are only unique **within a single tenant**, the key `invoice:INV-42` could point to two different invoices in tenants A and B. Use the tuple `(resource_type, tenant_id, resource_id)` or a globally guaranteed unique ID.

Even with a global ID, the caller's tenant and permissions can still affect the decision. Properly identifying the resource **does not replace** the authorization context.

### 3.3. Policy, roles, and ACLs change over time

Alice has the `billing-reader` role at 09:00 and is removed from the role at 09:05. The key `alice:invoice:INV-42:read` does not change, so a cached `ALLOW` risks remaining valid even though the true policy has shifted to `DENY`.

This can be addressed by one or a combination of:

- **Trusted revision/epoch** of roles/memberships/grants and resource ACL; permission changes must increment the revision and invalidate old entries.
- **Event-driven invalidation** when roles, ownership, groups, tenants, or policies change.
- **Bounded TTL**, accounting for session/token expiration and when ABAC conditions expire.
- **Not caching** decisions when the system cannot determine or maintain context validity.

Revisions are only safe if fetched from an authoritative source and updated consistently. If the revision value itself is cached for too long, adding a revision to the key only creates a **false sense of security**.

## 4. Defining context boundaries through realistic scenarios

Consider the policy:

> Allow reading an invoice when the caller service has `invoice:read`, the user is a tenant member, has `invoice:read:any` or is the owner with `invoice:read:own`; the invoice is not locked by security rules; and any impersonation session (if present) is still valid.

Two requests with the same `invoiceId` differing in any variable below can yield different results:

| A | B | Can they share a decision? |
| --- | --- | --- |
| Alice reads `INV-42` | Bob reads `INV-42` | **No**, different subject |
| Alice reads `INV-42` in tenant A | Alice reads `INV-42` in tenant B | **No**, different tenant; the record may even be different |
| Alice reads | Alice exports | **No**, different action |
| Report Service calls on Alice's behalf | Notification Service calls on Alice's behalf | **No**, workload permissions may differ |
| Alice currently has `billing-admin` | Role was just removed from Alice | **No**, current permissions differ |
| Invoice belongs to Alice | Owner transferred to Bob | **No**, resource attribute changed |
| Alice is in a valid impersonation session | Impersonation session expired | **No**, delegation context differs |
| Same all inputs and same data/policy versions | Same all inputs and same data/policy versions | **Possibly**, if TTL/invalidation are also guaranteed |

For policies depending on **exact time**, IP, location, device posture, or continuously changing risk score, the key does not necessarily have to contain every raw value. **Semantic equivalence** must be established: two contexts may share a cache only if the policy is guaranteed to yield the same result for the entire lifetime of the entry. If this cannot be proven, **bypass the cache** for that type of decision.

**Time-bound example:** permission is only valid until 17:00. An entry created at 16:59 must not have a 10-minute TTL. The TTL must expire at the latest at **17:00**, and when that boundary is uncertain, do not cache.

## 5. Designing structured and canonicalized keys

Avoid free-form string concatenation such as:

```typescript
// Easy to miss dimensions, easy to have ambiguity between parts of values.
const key = userId + ":" + tenantId + ":" + resourceId;
```

If inputs contain delimiters or empty values, two distinct tuples could be interpreted as the same string. Instead:

1. Define a cache **schema version/namespace** (e.g., `authz:v4`), along with environment/application if sharing Redis infrastructure.
2. Create an **object with fixed fields, explicit data types, and consistent ordering** from verified context.
3. Canonicalize values: canonical IDs, known enums, sorted scope/permission lists, explicit representation for absent values.
4. Hash/HMAC the canonicalized payload to bound size and avoid directly exposing sensitive IDs in the key.
5. Combine with **TTL and invalidation**; a valid hash does not prove the context is still valid.

### TypeScript example: building a decision cache key

The example below illustrates only the **key builder**. `VerifiedContext` must be authenticated by middleware, while permission and resource revisions must come from authoritative sources. The function uses a JSON structure with fixed field order; enums/lists are normalized beforehand.

```typescript
import { createHmac } from "node:crypto";

type Principal = {
  kind: "user" | "service";
  issuer: string;
  id: string;
};

type VerifiedContext = {
  actor: Principal;
  effectiveSubject: Principal;
  callerService: Principal | null;
  delegationSessionId: string | null;
  tenantId: string;
  sessionId: string | null;
  verifiedScopes: string[];
};

type AuthzKeyInput = {
  identity: VerifiedContext;
  action: "invoice:read" | "invoice:export" | "invoice:update";
  resourceType: "invoice";
  resourceId: string;
  resourceTenantId: string;
  policyRevision: string;
  subjectGrantsRevision: string;
  resourceAclRevision: string;
  // Pass only verified ABAC conditions that the policy uses.
  riskTier: "low" | "medium" | "high";
};

function normalizePrincipal(principal: Principal | null) {
  return principal === null ? null : {
    kind: principal.kind,
    issuer: principal.issuer,
    id: principal.id
  };
}

function makeAuthzKey(input: AuthzKeyInput, secret: string): string {
  const normalized = {
    format: "authz-decision-key-v4",
    actor: normalizePrincipal(input.identity.actor),
    subject: normalizePrincipal(input.identity.effectiveSubject),
    caller: normalizePrincipal(input.identity.callerService),
    delegation: input.identity.delegationSessionId,
    tenant: input.identity.tenantId,
    session: input.identity.sessionId,
    scopes: [...new Set(input.identity.verifiedScopes)].sort(),
    action: input.action,
    resource: {
      type: input.resourceType,
      id: input.resourceId,
      tenant: input.resourceTenantId,
      aclRevision: input.resourceAclRevision
    },
    policyRevision: input.policyRevision,
    subjectGrantsRevision: input.subjectGrantsRevision,
    riskTier: input.riskTier
  };

  // Server-managed secret. HMAC avoids exposing IDs directly in keys.
  const digest = createHmac("sha256", secret)
    .update(JSON.stringify(normalized), "utf8")
    .digest("hex");
  return ["authz", "v4", digest].join(":");
}
```

The function above **does not by itself guarantee** zero authorization bugs: if the caller passes a wrong `subjectGrantsRevision`, omits an ABAC condition used by the policy, or uses an unverified identity, the key is still wrong. In production, use **a single shared canonical context type** for both the policy engine and key builder, and re-review the key whenever the policy adds inputs.

If HMAC is not desired, a suitable stable hash function can be used to identify the payload. However, plain hashes of guessable IDs can be dictionary-probed if keys are leaked; **HMAC with a server-side secret** reduces this risk. Even so, Redis read access must still be restricted and cache data protected, because ALLOW/DENY decisions are also sensitive.

## 6. A controlled cache read workflow

```mermaid
flowchart TD
    A[Receive request] --> B[Authenticate user or workload]
    B --> C[Verify tenant and delegation]
    C --> D[Fetch trusted revisions and ABAC context]
    D --> E{Context stable enough to cache?}
    E -- No --> P[Evaluate policy directly]
    E -- Yes --> K[Build key from full inputs]
    K --> H{Cache hit still valid?}
    H -- Yes --> R[Read decision]
    H -- No --> P
    P --> F{Policy able to decide?}
    F -- No --> N[Default deny]
    F -- Yes --> T{Context and decision cacheable?}
    T -- No --> R
    T -- Yes --> S[Cache if TTL valid]
    S --> R
    R --> Z{ALLOW?}
    Z -- No --> X[Deny per policy]
    Z -- Yes --> Y[Execute controlled data access]
```

The cache hit path must still execute **after authentication and verification of current context**. Never go straight from a cache hit to data access simply because an ID matched.

Important points during implementation:

- **Do not cache `INDETERMINATE` decisions as `ALLOW`.** When policy or required data is unavailable, deny via *fail closed*.
- **Do not cache indefinitely:** remaining TTL must depend on token/session, expiration of ABAC conditions, and operation risk level.
- **Do not reuse decisions across different actions:** `read`, `update`, `delete`, `export` can have completely different policies.
- **Do not use caller-asserted context** to prove role, tenant, actor, or risk level.
- **Do not treat cache as the authoritative permission database:** if there is no valid decision, evaluate fresh policy; if unable to evaluate, deny.

### TTL and permission validity

Suppose the system allows caching decisions for at most 30 seconds. If the access token/session expires in 9 seconds or the condition "read only before 17:00" expires in 4 seconds, the TTL must not exceed the earliest deadline:

```typescript
const ttlSeconds = Math.floor(
  Math.min(
    30_000,
    tokenExpiresAtMs - Date.now(),
    conditionExpiresAtMs - Date.now()
  ) / 1000
);
if (ttlSeconds > 0 && isCacheableDecision(decision)) {
  await cache.set(key, decision, { ttlSeconds });
}
```

This is an illustrative calculation. Session validity, credentials, policy decisions, delegation relationships, and revision freshness must all be factored in. If there is no reliable bound for a dynamic condition, **do not cache** the corresponding decision.

**A small TTL only bounds maximum staleness duration**; it does not guarantee immediate revocation. For sensitive actions, synchronous invalidation or always checking current policy may be required.

## 7. Cache invalidation when authorization changes

In this module, permission changes can come from:

| Event | Which keys/entries may become invalid? | Handling approach |
| --- | --- | --- |
| Assigning/removing a user's role | Decisions for the subject and applicable role scope | Increment `subject_authz_revision` and invalidate by subject/tenant |
| Tenant membership change | Decisions affected by that tenant | Invalidate tenant membership and subject-scope |
| Changing resource owner or ACL | Decisions on the resource | Increment `resource_authz_revision` and invalidate by resource |
| Changing RBAC/ABAC rules | Decisions affected by the policy | Change `policy_revision` or namespace, discard old entries |
| Ending impersonation session | Decisions of the delegation session | Invalidate by delegation/session; block old keys from hitting |
| Status/risk/device/time change | Decisions depending on dynamic conditions | Invalidate or bypass, TTL must not exceed state-change boundary |
| Token/session revocation | Decisions tied to that session/token | Ensure current session authentication before every cache lookup |

It is not strictly necessary to delete every Redis key immediately if keys have new versions that prevent old entries from being accessed and old entries expire. However, it must be guaranteed that **the next request receives the new revision**. If the system spans multiple regions/replicas and invalidation events arrive late, propagation time and stale risk must be documented.

### Timeline example: role revoked

```text
09:00:00 Alice has invoice:read; policy ALLOW.
         Cache key uses subjectAuthzRevision=41.
09:00:10 Admin revokes Alice's billing-reader role.
         DB commits, subjectAuthzRevision increments to 42.
09:00:11 Alice calls GET /invoices/INV-42 again.
         Server reads revision=42 from trusted source.
         New key differs from key at revision=41 -> cache miss.
         Policy re-evaluates and returns DENY.
```

If the step "server reads revision=42" is not guaranteed, this model still has a vulnerability. For systems mandating immediate revocation, the write path, propagation, and version checks must be designed accordingly, rather than relying solely on asynchronous invalidation events.

## 8. Data and response caches: same principle, different application

### 8.1. Shared data used only after permission check

A repository can cache an `invoice` record to avoid database queries. However, the controller must check read permission **for every request** before returning data to the caller:

```typescript
// Conceptual model:
const decision = await authorizeCurrentRequest(context);
if (decision !== "ALLOW") throw new ForbiddenError();

const invoice = await invoiceCacheOrDb.getByScopedId(
  context.resource.tenantId,
  context.resource.id
);
return projectFieldsAllowedFor(context, invoice);
```

`projectFieldsAllowedFor` must use the appropriate policy and must not filter over data from the wrong tenant. If returned data depends on field-level permissions, the **response cache** needs to include the field/permission context in the key or disable caching. In a consistent architecture, shared data caching and per-request authorization can be combined, provided cached data still undergoes proper scope and freshness checks.

### 8.2. Personalized response cache

Responses of `GET /me` or `GET /invoices?tenant=t-a` typically differ across users, tenants, filters, field projections, and current permissions. Do not share a URL-based key while ignoring identity and context.

For sensitive APIs, set:

```http
Cache-Control: private, no-store
```

When a CDN/reverse proxy or shared cache exists, cache configuration across the entire chain must be controlled. `Vary` is useful for distinguishing certain headers, but **cannot by itself guarantee safety** if policy depends on memberships/ACLs not present in headers; the `Authorization` header also does not replace backend authorization.

### 8.3. Negative cache and 403/404 errors

Caching `DENY` or `404` can also cause bugs:

- Bob is denied at 10:00 and granted permission at 10:01, but the cached `DENY` remains valid until 10:10.
- A hidden record returns `404` to Alice; if 404 is cached by generic resource ID, Bob (the owner) may wrongly receive 404.
- An API returns `403` when a record exists vs. `404` when it does not; response cache and metadata become an existence-probing channel.

If using negative caching, keys must isolate subject/tenant/context just like positive decisions, TTL/invalidation must be appropriate, and public responses must follow resource non-disclosure policies.

## 9. Common anti-patterns

| Anti-pattern | Why it is wrong | How to fix |
| --- | --- | --- |
| Key contains only `resourceId` | Shares decisions across all subjects/actions | Include proper subject, action, tenant, resource, and policy-affecting context |
| Key includes `userId` but omits issuer | IDs can collide across identity providers | Use principal comprising kind, issuer, id |
| Key includes role name but omits version/membership | Removed role or changed grant still gives cache hit | Use trusted revisions and invalidation |
| Key by URL while tenant taken from self-asserted header | Allows spoofing tenant or cache poisoning | Verify tenant scope before building key |
| Key by `serviceId`, omitting effective user | Broadly privileged service helps caller escalate | Bind actor, caller service, effective subject, and delegation |
| Key by user only, missing resource owner/ACL revision | Owner changes yet decision stays ALLOW | Bind resource and current authorization attributes |
| Using `role=admin` as proof | Role name does not prove object scope/permissions | Check policy and current grant source |
| Letting cache hit bypass token authentication | Revoked session can still access | Authenticate/verify session before cache lookup |
| Long caching of sensitive operation decisions | Creates lag window after revocation | Bypass or very short TTL with guaranteed invalidation |
| Hashing while omitting context in payload | Hashing cannot save a key built from wrong data | Audit mapping between policy inputs and key builder |

## 10. Logging and operating authorization cache

Monitor caching to catch post-deployment bugs, while avoiding turning logs into a leak of IDs/secrets. Recommended metrics:

- `authz_cache_hit`, `miss`, `bypass`, `invalidation`, and `expired`, grouped by policy version or service where appropriate.
- Ratio of `ALLOW` / `DENY` served from cache and policy-evaluation fallback rate.
- Revision propagation lag, invalidation queue backlog, lingering stale cache entries, and policy sync errors.
- Permission change events such as role removal, tenant membership change, resource ownership transfer, policy deployment.

Auditing for sensitive operations should retain **actor, effective subject, action, resource reference, tenant, decision, policy version, and decision source (cache or policy engine)**. "CACHE_HIT" is technical metadata, **not a justification to allow**. Do not log raw access tokens, excess personal data, or keys containing sensitive info; use request ID, event ID, and access-controlled IDs for correlation.

If the cache is unavailable, the system can evaluate policies directly. If **permissions cannot be evaluated reliably**, deny by default; never allow simply because the cache backend failed or assume the user was previously ALLOWED.

## 11. Full-context cache key testing matrix

Set up Alice/Bob, tenants A/B, Invoice `INV-42` with colliding IDs in both tenants, two services `report-service`/`notification-service`, and roles `billing-reader`/`billing-admin`.

| Scenario | Expectation |
| --- | --- |
| Alice can read `INV-42` tenant A; Bob cannot | Alice's ALLOW does not make Bob ALLOW when requesting the same ID |
| Alice switches from tenant A to B (colliding ID) | Cache does not return tenant A decision or data for tenant B |
| Alice has `read` but not `export` | ALLOW for `read` does not carry over to `export` |
| Report Service allowed to call API; Notification Service is not | Decision for first service is not used for second service |
| Alice loses `billing-reader` role | Requests after revocation per SLA do not reuse old ALLOW |
| Alice's tenant membership is revoked | Decisions for old tenant scope are not reused |
| Owner of `INV-42` changes from Alice to Bob | Old ACL/owner context is not reused |
| New policy deployed restricting access hours | Pre-deployment decisions do not override new policy |
| Carol's impersonation session expires | Decisions from old session are invalid for new requests |
| Token expired while cache entry still exists | Request rejected at pre-cache authentication step |
| Field-level permissions differ between Alice and Bob | Response cache does not return unauthorized fields |
| `404` for object hidden from Alice | Does not become `404` for authorized Bob, no existence leak via cache |
| Dynamic ABAC context cannot be safely represented in key | Bypass cache and evaluate directly |
| Policy service times out and cache is invalid | DENY/fail closed; do not take stale ALLOW |
| Redis shared between staging and production | Separate namespaces/envs, keys never collide |
| Two scope lists with same values in different order | Canonical keys are equivalent; do not produce different outcomes |

### Principal- and revision-based decision test pseudocode

```typescript
const invoice = { id: "INV-42", tenantId: "t-a" };

const alice = verifiedUser("alice", { tenantId: "t-a" });
const bob = verifiedUser("bob", { tenantId: "t-a" });

expect(await canRead(alice, invoice)).toBe(true);   // warm cache
expect(await canRead(bob, invoice)).toBe(false);    // does not use Alice's key

await revokeRole("alice", "billing-reader", "t-a");
await awaitRevocationVisibleUnderSla();

expect(await canRead(alice, invoice)).toBe(false);
expect(await canExport(alice, invoice)).toBe(false);

// Use colliding tenant and resource ID names to detect collision.
const tenantBInvoice = { id: "INV-42", tenantId: "t-b" };
expect(await canRead(alice, tenantBInvoice)).toBe(false);
```

This is pseudocode: `awaitRevocationVisibleUnderSla` represents the mechanism verifying revision/invalidation took effect in tests, not a default library function. In systems requiring immediate revocation, tests must verify new permissions take effect **on the very next request** per system design, without waiting for an arbitrary sleep.

## 12. Applied exercise

A SaaS system has an `Analytics Service` serving revenue dashboards. Report viewing permissions depend on tenant, project, role, data classification label, and access time. Currently the API uses Redis with the key:

```text
dashboard-access:{userId}:{dashboardId}
```

Mai belongs to tenant A with role `analyst`; Huy belongs to tenant B with a colliding user ID due to two different identity providers. Mai was just removed from project `P-7`; that project also changed to the `confidential` label. A prior cached `ALLOW` still has 15 minutes of TTL left.

Answer the following:

1. Which components related to subject, action, resource, tenant, and context is the current key missing?
2. If adding policy revision and membership revision, who is responsible for updating them and where must the server fetch them from?
3. When should the cache be **bypassed** due to dynamic ABAC conditions or sensitive export operations?
4. Distinguish the design for a **decision cache** and a **response cache** for a dashboard with data fields varying by role.
5. Write at least six tests detecting cache leaks between users/tenants, stale ALLOW after role removal, ownership/classification changes, and expired tokens.

**Key takeaways:** A secure authorization cache must reflect **all decision inputs** or have a proven equivalent mechanism, especially **subject, action, resource, tenant, delegation, and current permission/policy versions**. Proper keys must be paired with **pre-cache authentication, appropriate lifetime, reliable invalidation, server-side permission checks, and cross-tenant/object testing**. When context cannot be safely maintained in cache, evaluate the policy directly.
