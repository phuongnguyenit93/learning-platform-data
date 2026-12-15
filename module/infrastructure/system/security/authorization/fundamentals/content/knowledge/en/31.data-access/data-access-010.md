# Cache data authorization

> **Chapter:** Data access  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — foundations of authorization by subject, action, resource, and context; distinguishing authentication from authorization decisions, practicing RBAC, ABAC, object/tenant-level permissions, server-side enforcement, policy management, auditing, and testing access vulnerabilities.

Caching helps applications respond quickly by reusing previously computed results or queried data. However, a cached result can be served **after permissions change**, or accidentally returned to **another user or tenant**. Therefore, **caching must sit inside the authorization enforcement boundary**, rather than acting as a shortcut that bypasses permission checks.

For example, a document-management SaaS has two tenants, `acme` and `beta`. Employee An in `acme` requests document `doc_17`. A cache keyed as `document:doc_17` may serve An quickly; yet if the API reuses the same key for another user without server-side permission checks, An's data can leak. Worse, An could lose permissions yet still read the copy sitting in cache.

This lesson focuses on preserving **authorization decisions** and **permitted data scopes** across Redis, in-memory caches, HTTP/CDN caches, service caches, and policy-evaluation result caches.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish data caches, response caches, authorization decision caches, and attribute caches used for policy evaluation.
2. Design cache keys partitioned by tenant and all required authorization scope components.
3. Determine when permissions must be evaluated before reading cache, when previous authorization results can be reused, and what invalidates stale decisions.
4. Handle changes to roles, object-level permissions, resource ownership, policies, and tenant state while cached entries exist.
5. Prevent leaks through CDNs, HTTP `304 Not Modified`, browser caches, APIs, and workers.
6. Write tests for cross-tenant leaks, IDOR/BOLA, permission revocation, and race conditions.

## 2. Why can caching break authorization?

In a normal request, the server identifies the authenticated subject, loads the object, evaluates policy, and returns data within permitted bounds. Caching can introduce three distinct flaws:

- **Returning wrong data:** data generated for tenant or user A is served to tenant or user B.
- **Returning stale unauthorized data:** results generated when the user held permission continue serving after revocation.
- **Reusing a decision out of scope:** an `allow` decision for `read` on object X is reused for `download`, object Y, or a different context.

These bugs happen even when **authentication** succeeds. Valid login proves identity only; **authorization** must confirm the exact action and access scope on every flow.

| Cache type | Example content | Common pitfall |
|---|---|---|
| **Data/object cache** | JSON of `invoice_57`, customer profile | Key uses ID only, omitting tenant and per-object viewing rights |
| **Response cache** | Body returned by `GET /orders` | Sharing one cached response across user-scoped filters |
| **Authorization decision cache** | PDP result: `allow=true` | Reusing decision after role, policy, MFA, or ACL changes |
| **Identity/attribute cache** | Groups, roles, account status, ownership relations | Stale attributes cause policy to grant wrong permissions |
| **CDN/browser cache** | Responses, file downloads, private images/profiles | Resources stored publicly or lingering on shared devices |
| **Computed/report cache** | Aggregated reports, row/column query results | Row/column filters built for one scope reused for a broader scope |

**Central rule:** data retrieved from a cache remains access-controlled data. Whether a result came from Redis, a CDN, or the database does not alter the caller's permissions.

## 3. Binding authorization decisions to cache keys

A complete authorization decision depends on:

| Component | Questions to pin down |
|---|---|
| **Subject** | Who is requesting? User, service account, tenant, role, group, explicit grants? |
| **Action** | `read`, `download`, `export`, `update`, `share`, or another action? |
| **Resource** | Resource type, ID, owning tenant, owner/ACL, data classification? |
| **Context** | Time, account status, MFA, device, purpose, active policy? |
| **Effective scope** | Exactly which records, columns, or objects may be read? |

No single cache key formula fits all data. Keys must match **how authorization and reuse scope work**. If a key conflates requests with different permissions, data must never be shared under that key.

### 3.1. Partitioning by tenant

Wrong example:

```text
cache key = "invoice:57"
```

Tenant A and tenant B may both have ID `57`. In a shared cache, tenant B could receive tenant A's data.

A better key for **an underlying object cache**:

```text
cache key = "invoice:tenant_A:57:v12"
```

Yet **adding tenant to the key does not create authorization by itself**. Another user within tenant A still might not be permitted to view this invoice. The server must check object-level permissions **before returning content**. If the key caches a response already filtered for a specific subject, partition it further by the corresponding scope.

### 3.2. Scoping by user, row, and column

Two analysts in the same tenant may have access to different regions; a summary report for the North region cannot be served whole to someone permitted only the South region.

Common design patterns:

1. **Cache canonical data by tenant/resource**, then **check permissions on every request** and return only the allowed slice. Keep sensitive columns out of responses and ensure cached data never bypasses the PEP.
2. **Cache results by server-normalized effective scope**: tenant + regions/columns/conditions + permission/policy version where appropriate. Scope must be computed by the server—never trust a client-sent `scopeHash`.
3. **Cache per subject** when permissions depend heavily on user, ownership, or ACLs, paired with validity checks whenever permissions can change.

Example scope-partitioned response key:

```text
orders:list:t=tenant_A:s=user_42:scope=HMAC(canonicalScope):policy=8:page=2
```

`canonicalScope` can include regions, columns, filters, pagination, locale, and any parameters **that truly affect the response**. `HMAC` here provides a stable identifier without placing sensitive data directly into the key; authorization is enforced by the PDP/PEP, not by HMAC. `policy=8` is meaningful only if the app obtains the live policy version from a trusted source.

Never put raw access tokens, session cookies, PII, or secrets inside cache keys, because cache keys often appear in monitoring tools and logs.

## 4. Placing permission checks accurately in the cache flow

The diagram below depicts a safe path for a private-resource read API:

```mermaid
flowchart TD
    A[Authenticated request] --> B[Resolve subject and tenant from server]
    B --> C[Load required resource metadata]
    C --> D{PDP allows action on resource?}
    D -->|No| E[Return 403/404, audit decision]
    D -->|Yes| F[Determine effective scope and version]
    F --> G[Build trusted scope-aware cache key]
    G --> H{Cache hit?}
    H -->|Yes| I[Verify cached entry is still valid]
    H -->|No| J[Query data per tenant/ACL]
    I -->|Invalid| J
    I -->|Valid| K[Return only data within approved scope]
    J --> L[Assemble response and cache per policy]
    L --> K
```

The **Policy Enforcement Point (PEP)** lives on the server and covers **both cache hits and cache misses**. Caching data after an initial permission check does not guarantee permission still holds on subsequent requests.

Sometimes a decision cache lets the system skip calling the PDP on every request. This is safe only when policy defines clear **validity windows, complete keys, authoritative version updates, and revocation mechanisms**. Final assurance depends on permission-sync lag and cache invalidation; never promise instant revocation if the system relies solely on TTLs.

### 4.1. Order of operations with a data cache

The data layer may store a complete invoice under `tenantId:invoiceId`, while the API decides who can view it. Proper flow:

1. Authenticate caller, resolve tenant and action.
2. Load needed permission/ACL metadata (from an authoritative source) and evaluate policy.
3. Deny if unauthorized; if permitted, obtain the exact data scope.
4. Read data from cache or database; verify tenant and version if required.
5. Apply approved field/row projection; return only authorized data.

If step 4 loads a raw object containing sensitive fields, ensure it stays inside the trusted server layer and is never leaked by serialization, tracing, debugging, or response caching. In strict systems, query and cache policy-aligned projections rather than holding broad raw objects.

### 4.2. Order of operations with a response cache

A response cache may store ACL-filtered payloads. When keys use only the URL (`/orders?status=open`), two users hitting the same URL receive identical bodies despite different scopes.

For private content, either **avoid shared caches** or partition strictly and enforce authorization at the gateway/API before cache lookup. With CDNs or reverse proxies, configure pre-cache authorization using mechanisms the platform genuinely supports; never assume a CDN understands application policies.

## 5. Caching authorization decisions (PDP decision caching)

A system may query the PDP repeatedly for the same subject/action/resource, especially in list queries. Caching decisions lowers latency, yet easily becomes a source of stale permissions.

**Unsafe** example:

```text
key = "canRead:user_42"
value = true
```

This key drops action, resource, tenant, permission version, and context. Permission to read one record risks turning into permission to read every record.

A more controlled structure includes:

```text
decision:{tenantId}:{subjectId}:{action}:{resourceType}:{resourceId}:
         {subjectEntitlementVersion}:{resourceAclVersion}:{policyVersion}:{contextClass}
```

Use `contextClass` only when context normalizes cleanly into safe buckets. Rapidly changing conditions (such as a transaction crossing a risk threshold, expired MFA, or changed network/IP) can make decision caching unsuitable.

### 5.1. Conditions for caching `allow` decisions

Consider caching only when:

- Every policy-affecting input is part of the key or guaranteed stable for the cache lifetime.
- Mechanisms detect role/ACL/policy changes and invalidate or rotate keys.
- TTLs match data sensitivity and revocation requirements.
- Decisions bind to action, resource, tenant, and subject to prevent cross-reuse.
- Failure behavior is explicitly defined when the authorization service errors.

For low-sensitivity internal `read`s, a short TTL with `aclVersion` may fit organizational risk tolerance. For `approve-payment`, `delete-tenant`, `download-sensitive-export`, or actions requiring fresh MFA, re-evaluate at action time against live authoritative state.

**Never cache `allow` forever.** Caching `deny` also requires bounds: newly granted permissions may fail to take effect until cache expiry. Under default-deny, PDP failures or unavailable permission versions must deny or fail closed—never serve a stale cached `allow` merely because the PDP is temporarily down.

### 5.2. Caching authentication attributes differs from caching permissions

Caching `user.roles`, `user.groups`, or JWT claims does not mean those values remain live. A token can stay unexpired after an admin disables an account. When policy demands rapid revocation, integrate live permission/session versioning, introspection, revocation events, or other controls meeting the target revocation window.

A service account may be authorized to talk to the cache service, yet that **does not** grant business permissions for the user it represents. Downstream services must receive and verify valid delegated user context.

## 6. TypeScript example: protecting cache hits and cache misses

Assume multi-tenant invoices where each invoice has its own ACL and policy may reveal only certain fields. This is **architecture-illustrative pseudocode**; infrastructure helpers must be implemented in the real app.

```ts
type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
};

type InvoiceMeta = {
  id: string;
  tenantId: string;
  aclVersion: number;
  dataVersion: number;
};

type Decision =
  | { allow: false; reason: string }
  | { allow: true; fields: Array<"id" | "amount" | "customerName"> };

type Invoice = {
  id: string;
  tenantId: string;
  amount: number;
  customerName: string;
  internalMemo: string;  // Not part of API-exposed fields
};

function projectInvoice(
  invoice: Invoice,
  allowedFields: Array<"id" | "amount" | "customerName">
): Record<string, string | number> {
  const out: Record<string, string | number> = {};
  for (const field of allowedFields) {
    out[field] = invoice[field];
  }
  return out;
}

async function getInvoice(
  authenticatedUserId: string,
  requestedInvoiceId: string
) {
  const subject: Subject = await loadSubject(authenticatedUserId);
  if (!subject.active) throw new HttpError(403, "Access denied");

  // Lookup scoped by tenant from verified identity, not client input.
  const meta: InvoiceMeta | null = await loadInvoiceMetaWithinTenant(
    subject.tenantId, requestedInvoiceId
  );
  if (!meta) throw new HttpError(404, "Invoice not found");

  // Every request decides access for the exact object and live scope.
  const decision: Decision = await authorize({
    subject,
    action: "invoice:read",
    resource: meta,
    context: { requestTime: new Date() }
  });
  if (!decision.allow) throw new HttpError(403, "Access denied");

  // Shared server-layer data remains partitioned by tenant and version.
  const cacheKey = [
    "invoice", "v1", meta.tenantId, meta.id, meta.dataVersion
  ].join(":");

  let invoice: Invoice | null = await cache.getJson<Invoice>(cacheKey);
  if (!invoice) {
    invoice = await loadInvoiceWithinTenant(meta.tenantId, meta.id);
    if (!invoice) throw new HttpError(404, "Invoice not found");
    await cache.setJson(cacheKey, invoice, { ttlSeconds: 60 });
  }

  // Guard data even if cache key or stored entry had a discrepancy.
  if (invoice.tenantId !== subject.tenantId || invoice.id !== meta.id) {
    throw new HttpError(403, "Access denied");
  }

  return projectInvoice(invoice, decision.fields);
}
```

In this example:

- `loadInvoiceMetaWithinTenant` binds the trusted tenant into the query.
- `authorize` evaluates live ACLs/attributes and returns allowed fields.
- The cache stores invoices in a **private server layer**; raw data is never sent directly to clients.
- The key includes `dataVersion` to separate versions after edits.
- Before returning, it verifies object tenant ownership and projects fields per live permissions.
- `cache.getJson` and `cache.setJson` are hypothetical interfaces, not raw Redis APIs.

**Important limitation:** if the invoice or ACL changes between loading metadata, evaluating permissions, and reading content, an implementation needs suitable consistency controls (transactions/snapshots, ACL versioning, version rechecks, or conservative policy). For high-risk actions, function call order alone cannot eliminate race conditions.

### 6.1. Caching row-scoped lists

For `GET /orders`, policy may return `allowedRegionIds` and `allowedColumns`. Database queries must enforce server-computed scope even on cache misses:

```sql
SELECT order_id, created_at, amount
FROM orders
WHERE tenant_id = $1
  AND region_id = ANY($2::text[])
ORDER BY created_at DESC, order_id DESC
LIMIT $3;
```

Parameters come from the verified tenant, policy-resolved regions, and valid page size. Never treat `allowedRegionIds` from query parameters as user permissions. When caching list results, keys must capture `tenantId`, normalized scope, filters, columns, sort, cursor/pagination, and required versions.

For queries with complex row-by-row rules or database Row-Level Security (RLS), the simplest and safest option is usually keeping PEP/RLS on live reads—or refusing to cache shared results unless identical scope between requests is proven.

## 7. Permission revocation, policy updates, and invalidation

Caching creates a point-in-time copy of data or decisions. Whenever an authorization-affecting attribute changes, related caches must be treated as potentially stale:

| Event | What may need invalidation or re-evaluation |
|---|---|
| User role/permission revoked | Decision cache, per-user response caches, role attributes |
| User changes department or tenant | Department/tenant-scoped lists and per-object permissions |
| Owner, ACL, or document share changed | Object decisions, lists, and permission metadata |
| Policy updated | Version-dependent decisions, visible data projections |
| Data classification raised to `restricted` | Cached responses/projections holding sensitive fields and related decisions |
| Tenant or account suspended | Every private read path must deny even if cache holds data |
| MFA expired or risk context changed | Decisions relying on MFA/context must re-evaluate |

Strategies to combine:

1. **Versioned keys:** increment `entitlementVersion`, `resourceAclVersion`, or `policyVersion` on change. Every request must fetch live versions from a trusted source; if versions themselves stay cached too long, changes will not take effect.
2. **Event-driven invalidation:** permission-change events purge affected keys. Handle delayed, duplicate, or dropped events and retries; TTL acts as a safety net, not an instant-consistency guarantee.
3. **Short TTLs:** shrink how long stale data can serve, without guaranteeing immediate revocation. Pick TTLs based on data classification and maximum acceptable revocation window.
4. **Re-authorize on access:** re-evaluate permissions before returning data even on cache hits. Appropriate for sensitive data and critical actions.
5. **Evict on data mutation:** delete or bump versions on object caches, response caches, and related aggregates when ownership, content, or classification changes.

### TOCTOU scenario

- **10:00:** An is granted read access to `invoice_57`; the system caches decision `allow`.
- **10:01:** An administrator revokes An's access.
- **10:02:** An calls the API again; if the stale `allow` is reused, An keeps reading the document.
- **10:03:** Late invalidation runs or TTL expires, finally blocking access.

If business requirements demand **immediate revocation**, use an authorization check path with strong enough consistency to deny right after the permission commit, while also governing already-issued responses, URLs, or files. Raising TTLs or firing async events alone cannot fulfill an immediate-revocation guarantee.

## 8. HTTP caches, CDNs, and browsers

Caches outside the application must be treated as components with their own trust model.

### 8.1. `Cache-Control` and private data

Sensitive responses commonly choose:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
```

`no-store` instructs compliant HTTP caches not to store the request or response. For less sensitive personal data where performance requires it, `private` allows browser caching while blocking shared HTTP caches; evaluate shared-device risks and post-logout data persistence.

Never treat `Vary: Authorization` or `Vary: Cookie` as an authorization mechanism. `Vary` headers only affect cache key selection and may fail to account for per-object policies, revoked permissions, or custom CDN rules. For sensitive data, verify cache behavior against the actual CDN/gateway deployment.

### 8.2. HTTP 304 and ETags

A client sending `If-None-Match` does not prove it still holds access to the resource. Before returning `304 Not Modified`, the server must run appropriate authorization checks: if a user's access was revoked, never return `304` for a cached private response they may no longer use.

ETags must not encode inferable sensitive info; URLs and status codes can also disclose resource existence. Policies choosing `403` vs. `404` must remain consistent to avoid metadata leaks.

### 8.3. Frontends, service workers, and logout

Local caches, IndexedDB, web storage, or service workers can retain personal data after logout or account/tenant switching. Scope storage by identity/tenant where appropriate, clear sensitive data on logout/account switch, and separate caching strategies for public assets. Never rely solely on browser cleanup to protect downloaded copies; data exported outside the app needs its own retention and sharing controls.

### 8.4. Protecting download URLs and object storage

A signed URL is a time-limited bearer capability; anyone holding a valid URL can download the file within the URL's scope. Signed URLs do not automatically reflect app-level permission revocations. For sensitive data, use short TTLs, private object storage, keep signed URLs out of logs/referrers, and support deleting/revoking objects when needed. When issuing URLs, the API must re-verify permissions on the job/file and tenant.

## 9. Caching in multi-service environments and background jobs

When an API Gateway, data services, and workers share Redis:

- The gateway may authenticate tokens, yet each service must still check permissions for resources it owns; never blindly trust client-spoofable headers like `x-user-id`.
- When forwarding user context across services, use a verified trusted mechanism binding tenant, action, and scope—never use a service account to bypass business permissions.
- Partition caches by tenant and enforce distinct Redis naming/ACLs or backend cache permissions. Key partitioning is helpful hygiene, not a substitute for per-request authorization.
- Workers running exports, reports, or thumbnail generation must evaluate permissions at execution time per job policy. Permissions cached when enqueueing may have expired.
- Regionally replicated cross-service caches can lag. Operations requiring fast revocation must avoid relying on un-synchronized permission replicas.
- Cache failures (misses, timeouts, Redis outages) need clear handling: data cache misses can fall back to the source DB; authorization determination failures must fail closed, never widen access.

Data may be encrypted in cache and cache connections may use TLS, yet encryption **does not fix** returning data to an unauthorized subject. Content protection and authorization decisions are separate layers.

## 10. Auditing and observability

Every authorization check should be traceable to decision, subject, action, resource, and policy version. For caching, add fields that catch misuse of cached outputs:

```json
{
  "event": "authorization.cache_lookup",
  "actorId": "user_42",
  "tenantId": "tenant_A",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceId": "invoice_57",
  "decision": "allow",
  "cacheResult": "hit",
  "policyVersion": "p8",
  "aclVersion": 12,
  "correlationId": "req_82aa",
  "timestamp": "2026-11-28T09:00:00Z"
}
```

This is a logical event example: not every cache hit needs full payload logging. Balance audit needs, cost, and privacy by logging key decision events alongside aggregate hit/miss metrics.

Never log raw tokens, session cookies, sensitive phone numbers/addresses, response bodies, or keys containing PII. Audit log access and retention also require permissions. When a leak occurs, correlation IDs and permission versions pinpoint which policy served which response.

## 11. Cache authorization test matrix

Run tests on **both cache hits and cache misses**; testing only with an empty cache misses the most critical flaws.

| Scenario | Setup | Expected result |
|---|---|---|
| **Cross-tenant data leak** | Tenant A warms the key first; tenant B queries same ID | B never receives A's data |
| **Same-tenant IDOR/BOLA** | User A caches private doc; user B in same tenant guesses ID | B is denied if unauthorized |
| **Role revocation** | User gets `allow`, hits cache, then admin revokes role | New permission takes effect within committed consistency window |
| **Ownership/ACL change** | Object ownership changes after cache hit | Former user can no longer view once access is lost |
| **Data classification change** | A field is marked `restricted` | Stale cached responses do not expose that field |
| **Policy change** | Policy version increments from 8 to 9 | Old decision is not used once invalid |
| **Different action** | Has `read`, lacks `export` or `download` | Does not reuse `read`'s `allow` |
| **Different row/column scope** | Two analysts in same tenant with different regions | Each receives only permitted rows/columns |
| **Shared CDN cache** | Two users hit same URL with different permissions | Shared cache never serves wrong response |
| **ETag after revocation** | User holds old ETag and sends `If-None-Match` post-revocation | Server denies appropriately; never uses `304` to bypass |
| **TTL and delayed events** | Invalidation fails or lags | Revocation lag does not exceed SLA, or system denies safely |
| **PDP/Redis outage** | PDP indeterminate while cache still holds `allow` | Does not grant access from stale cached entry |
| **Browser account switch** | Logout A, login B on same device | A's local data does not appear to B |

Example regression test pseudocode:

```ts
it("does not serve tenant A invoice to tenant B via cache", async () => {
  await seedInvoice({ id: "57", tenantId: "A", amount: 900 });
  await seedInvoice({ id: "57", tenantId: "B", amount: 100 });

  const forA = await getInvoiceAs("user_A", "57");
  expect(forA.amount).toBe(900); // Warm cache for A.

  const forB = await getInvoiceAs("user_B", "57");
  expect(forB.amount).toBe(100); // B sees only tenant B resource.
});

it("does not reuse stale permission after ACL revocation", async () => {
  await grantRead("user_A", "invoice_57");
  await getInvoiceAs("user_A", "invoice_57"); // Cache hit on next call.
  await revokeRead("user_A", "invoice_57");

  // Verify using the system's committed consistency guarantees.
  await expect(getInvoiceAs("user_A", "invoice_57"))
    .rejects.toMatchObject({ status: 403 });
});
```

These two tests assume fixtures seeding users, tenants, permissions, and `getInvoiceAs` matching the concrete application. Add concurrency tests mutating ACLs mid-cache-fill, plus multi-instance tests sharing Redis.

## 12. Hands-on exercise

You are building `GET /v1/reports/{reportId}` on a SaaS platform. Reports belong to a tenant, have group-based read access, and include two column classes: `public` (within tenant) and `restricted`. The system currently caches responses under `report:{reportId}` for 10 minutes. Admins can revoke group permissions while a report remains in cache.

Redesign it:

1. Identify the subject, action, report, tenant, group/ACL, and column classifications to evaluate.
2. Choose between caching underlying data, caching responses per effective scope, or disabling shared caching; explain the conditions for each.
3. Design keys and invalidation when ACLs, roles, policies, report content, or tenants change.
4. Pinpoint exactly where the PEP runs for cache hits, cache misses, and HTTP conditional requests.
5. Select `Cache-Control` headers, describe revocation flows, and handle cache disconnects.
6. Write tests that warm the cache as user A and then probe as user B, another tenant, post-revocation while cache is warm, and across differing column scopes.

**Completion criteria:** no request may receive extra rows, columns, or resources because a cache previously served a broader-privileged subject. Revocation latency must match the design's consistency commitment and be verified by tests.

## 13. Key takeaways

- A cache is not an authorization authority; it stores only data or results subject to **validity conditions**.
- Tenant isolation, object permissions, and row/column bounds must still be enforced on cache hits.
- Keys must reflect reuse scope accurately; a resource ID or URL alone is rarely sufficient.
- Caching `allow` decisions must account for subject, action, resource, context, policy/ACL versions, and revocation.
- TTLs cap cache age, yet **do not guarantee immediate revocation**.
- CDNs, browsers, API Gateways, downstream services, and workers are all enforcement points in the data access model.
- Tests must actively warm caches, mutate permissions, and re-query to catch bugs invisible on empty caches.
