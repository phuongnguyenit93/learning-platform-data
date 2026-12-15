# Cache Tenant Boundary: Protecting Tenant Boundaries When Using Caches

In a multi-tenant application, two users may request the same URL or the same document ID yet **not be authorized to receive the same data**. If a cache serves data by ID alone, or by a client-asserted tenant, it can erroneously return another organization's content. This is a cross-tenant boundary bypass vulnerability via cache, even when the underlying database query already has proper authorization filters.

**Cache tenant boundary** is the set of rules for key design, permission checking, storage, and cache invalidation ensuring **no data or authorization decision belonging to one tenant/subject is wrongly reused for another tenant/subject**.

This lesson belongs to the **Caching** chapter of module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. We apply the **subject–action–resource–context** authorization model, combining RBAC, ABAC, object-level permissions, tenants, server-side enforcement, and auditing/testing of access vulnerabilities such as IDOR/BOLA.

## 1. Why can caching break authorization?

Suppose a document management system has the endpoint:

~~~http
GET /tenants/tenant-A/documents/doc-21
Authorization: Bearer <access-token>
~~~

The document record has `tenant_id`, `owner_id`, `visibility`, and `status`. The repository already verifies that the caller has an active membership in the corresponding tenant and permission to read that document. After the first query, the server puts the result into Redis to reduce load.

The following implementation is flawed:

~~~typescript
async function getDocument(documentId: string) {
  const key = "document:" + documentId;
  const cached = await cache.get(key);
  if (cached) return cached;

  const document = await repository.findById(documentId);
  await cache.set(key, document);
  return document;
}
~~~

Bugs can happen in several ways:

1. Two tenants use the same auto-incrementing `documentId`; tenant A's data is written to `document:21`, and tenant B reads that key back.
2. `documentId` is globally unique, yet a tenant B user guesses tenant A's document ID; the cache is checked **before the authorization step**, returning data even though the database would deny it.
3. Two people in the same tenant have different permissions: one authorized to view a private document warms the cache, and an unauthorized person receives that result.
4. A user previously had valid permission that was later revoked; the cache still holds an old result or `ALLOW` decision.

**A globally unique ID is not an authorization mechanism.** Adding `tenantId` to the cache key solves some key collisions, but does not by itself enforce object-level permissions, roles, context, and permission changes.

## 2. Where do the boundaries requiring protection lie?

A document read decision must rely on the following components:

| Component | Question | Example |
|---|---|---|
| **Subject** | Which user or service is calling? | `user-17`, valid session, tenant membership |
| **Action** | What operation is being requested? | `document:read`, `document:export` |
| **Resource** | Which document and which tenant does it belong to? | `doc-21`, `tenant-A`, `ownerId=user-9` |
| **Context** | Which conditions affect permissions? | Role, document status, sharing scope, policy version |

A document may be read through multiple actions or representations: summary, full content, download, search result. Those representations can have **different permission rules**. Cache keys and cache usage conditions must reflect the real boundaries.

**Distinguish two types of isolation:**

- **Tenant isolation:** tenant A's data must never be served under tenant B's context.
- **Intra-tenant authorization isolation:** a member of tenant A is not automatically allowed to read all of tenant A's data. Roles, ownership, ACLs, and ABAC can still restrict access.

In other words, `tenantId` is **a necessary condition**, yet sometimes insufficient for reusing a cache entry across multiple people.

## 3. Determining which data is allowed to share a cache

Not every item needs per-user caching. Isolation granularity depends on the **actual access policy**.

| Cached data/value type | Recommended scope | Security notes |
|---|---|---|
| Public catalog identical for all tenants | Global, if proven to contain no tenant data | Protect content management path; distinguish versions |
| Tenant internal config viewable by **all active members** | Per tenant, after authenticating current membership | Never immediately trust client-asserted tenant ID |
| Private documents by owner or ACL | Per tenant **and** subject/permission scope | Still check current permissions before serving |
| Search/list results affected by role, owner, or ACL | Per tenant + principal/authorization scope + filters | Pagination, count, export must follow the same policy |
| PDP `ALLOW`/`DENY` decisions | Full subject–action–resource–context if cacheable | Permission revocation/policy change must invalidate; high-risk actions should evaluate at execution time |
| Personalized API responses | Cache separately per user/session or do not cache | Avoid letting shared proxies/CDNs serve to others |
| 404/403 produced by permission filters | Per exact permission context or do not cache | Do not let person A's "not found" hide person B's valid data |
| Private download/file content | Per object protection scope and verified URL/capability | Control signed URL lifetime, CDN, headers, and revocation |

For example, using key `tenant:A:profile` may be valid for configuration shared with all members; however, using `tenant:A:documents:list` when users can only view their own documents is wrong.

**Scope selection rule:** two requests may share a cache entry only if the policy proves they are authorized to receive **the exact same data representation**, within a still-valid context. When that cannot be proven, scope cache per principal or do not cache.

## 4. Tenant context must come from trusted verification

Fields such as `/tenants/{tenantId}`, `X-Tenant-Id`, or the tenant selected in the UI are **caller inputs**. They express where the user wants to act, not proof the user has permission there.

Proper flow:

1. **Authentication:** verify session/Bearer token, determine `principal.userId`.
2. **Resolve tenant:** read requested tenant, normalize identifier, and verify membership/tenant relationship from server-side data.
3. **Authorization:** check whether the subject has permission to perform the action on the resource and current context.
4. **Cache lookup:** only after obtaining a verified scope, build the cache key and read the matching entry.
5. **Data access:** on cache miss, the database query still enforces tenant scope and permission predicates.
6. **Response:** restrict returned fields; apply appropriate cache headers and record necessary audit trails.

~~~mermaid
flowchart TD
    A[API request: tenant, resource] --> B{Valid authentication?}
    B -->|No| X[401]
    B -->|Yes| C[Resolve tenant + membership on server]
    C --> D{Authorize action / resource / context}
    D -->|Deny| E[403 or 404 per policy]
    D -->|Allow| F[Build key from verified scope]
    F --> G{Cache hit and valid entry scope/version?}
    G -->|Yes| H[Return allowed representation]
    G -->|No| I[Repository queries with tenant/authz scope]
    I --> J[Store valid entry with scope/TTL]
    J --> H
~~~

In some designs, a cache may store internal data and check permissions at the end; this is only safe if **every data-returning branch** is forced through a current PEP, including cache hits, timeout errors, and fallbacks. The diagram above prefers the easier-to-verify order: **authorization before serving a cached response**.

## 5. Designing collision-free, non-leaking cache keys

Cache keys should contain the dimensions needed to distinguish data. A conceptual pattern:

~~~text
<environment>:<service>:<representation-version>:
<tenant-scope>:<principal-or-access-scope>:
<resource-type>:<resource-id>:<resource-version>:
<query-or-representation>
~~~

Components must be **normalized and unambiguously separated**. Avoid naive concatenation like `tenantId + userId + documentId`: `ab+c` and `a+bc` can produce the same string.

Example of a key using a JSON array encoded deterministically in a fixed order:

~~~typescript
function documentCacheKey(args: {
  environment: string;
  verifiedTenantId: string;
  principalId: string;
  documentId: string;
  documentVersion: number;
}): string {
  return JSON.stringify([
    "document-detail",
    "v2",
    args.environment,
    args.verifiedTenantId,
    args.principalId,
    args.documentId,
    args.documentVersion
  ]);
}
~~~

This example deliberately uses **principal scope** to illustrate a safe boundary. For data proven to be shared across all tenant members, principal can be replaced by a **well-defined access scope**, while still checking membership before returning results. Never assume `role=editor` suffices as a key: two editors may have different permissions via ownership, ACLs, or ABAC.

### Factors to consider in keys

- **Verified Tenant ID:** use the tenant's canonical ID, never arbitrarily using a display slug or tenant name that can change/be reused.
- **Principal or access scope:** depending on policy; session ID only when content genuinely depends on the session.
- **Action/representation:** a preview may have different columns from the full version; actions have separate policies.
- **Query:** list/search needs filters, sort, pagination cursor, selected fields, locale, and parameters altering output. Normalize values/defaults before building keys.
- **Resource version:** if using version-immutable data, keys containing version avoid returning stale content.
- **Policy/membership revision:** critical when caching **authorization decisions** or results whose permission scope changes; must have reliable updates and invalidation.

**Never put tokens, passwords, cookies, or secrets in cache keys.** Cache keys can appear in metrics, logs, dashboards, and ops tools. When IDs must be obscured, use controlled internal identifiers or suitable HMAC/tokenization; raw hashes over small-domain IDs can be guessed.

**Prefix/namespace is a data organization measure**, not an authorization boundary. Having Redis keys start with `tenant:A:` does not stop code or broadly privileged Redis accounts from reading `tenant:B:` keys without a PEP and corresponding security configuration.

## 6. TypeScript example: checking permissions before returning a cached response

Let's build a document-detail read endpoint. Assumed policy:

- User must have an active membership in the requested tenant.
- Document belongs to that tenant and is not deleted.
- User is the owner, or holds the admin role in the tenant, or the document is shared tenant-wide.
- Must return the exact current `documentVersion` representation.

The example uses hypothetical interfaces and emphasizes cache boundaries. `authorizeReadAndGetVersion` **must not** merely check a generic `documents:read` permission; it must check the specific document, membership, and policy on the server.

~~~typescript
type Principal = {
  userId: string; // From verified authentication
};

type ReadScope = {
  tenantId: string;
  documentId: string;
  documentVersion: number; // Read from authoritative data
};

type CachedDocument = {
  tenantId: string;
  documentId: string;
  documentVersion: number;
  title: string;
  body: string;
};

interface Authorization {
  authorizeReadAndGetVersion(args: {
    userId: string;
    requestedTenantId: string;
    documentId: string;
  }): Promise<ReadScope | null>;
}

interface DocumentRepository {
  // Re-enforce tenant + authorization scope in the database.
  // Only read the exact version authorized at check time.
  loadReadableAtVersion(args: {
    userId: string;
    tenantId: string;
    documentId: string;
    documentVersion: number;
  }): Promise<CachedDocument | null>;
}

interface Cache {
  get(key: string): Promise<CachedDocument | null>;
  set(key: string, value: CachedDocument, ttlSeconds: number): Promise<void>;
}

async function getDocumentDetail(
  principal: Principal,
  requestedTenantId: string,
  documentId: string,
  authz: Authorization,
  repo: DocumentRepository,
  cache: Cache
): Promise<CachedDocument> {
  const scope = await authz.authorizeReadAndGetVersion({
    userId: principal.userId,
    requestedTenantId,
    documentId
  });

  // Covers: nonexistent, out-of-tenant, or unauthorized.
  if (!scope) throw new NotFoundError();

  // Do not use requestedTenantId as the verified result.
  const key = JSON.stringify([
    "document-detail",
    "v2",
    scope.tenantId,
    principal.userId,
    scope.documentId,
    scope.documentVersion
  ]);

  const cached = await cache.get(key);
  if (cached &&
      cached.tenantId === scope.tenantId &&
      cached.documentId === scope.documentId &&
      cached.documentVersion === scope.documentVersion) {
    return cached;
  }

  const document = await repo.loadReadableAtVersion({
    userId: principal.userId,
    tenantId: scope.tenantId,
    documentId: scope.documentId,
    documentVersion: scope.documentVersion
  });

  // Resource/permission may have changed between verification and load.
  if (!document) throw new ConflictOrNotFoundError();

  await cache.set(key, document, 60);
  return document;
}
~~~

**Main security point:** a cache hit must never bypass `authorizeReadAndGetVersion`. The cache itself holds content, while current permissions are decided from the trusted source. The entry stores tenant/document/version for an extra defensive check after reading; never trust an entry just because the key matched.

At the database level, the load function on cache miss must express permission conditions like this:

~~~sql
SELECT d.id, d.tenant_id, d.version, d.title, d.body
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = $1
 AND m.status = 'active'
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.version = $4
  AND d.deleted_at IS NULL
  AND (
    m.role = 'admin'
    OR d.owner_id = m.user_id
    OR d.visibility = 'tenant'
  );
~~~

Parameter `$1` is the trusted userId, `$2` is documentId, `$3` is the verified tenantId, `$4` is document version. In production, policy may also include groups, ACLs, and ABAC; both `authorizeReadAndGetVersion` and `loadReadableAtVersion` must reflect the same policy. Use a unified policy/query scoping mechanism to prevent the two evaluations from drifting apart.

**Example limitation:** checking permissions at time T cannot prevent concurrent mutations immediately after T without suitable transactions/locks/versions. For **high-risk** operations or immediate revocation requirements, design consistency at the server/database layer rather than relying on cache TTL as an enforcement guarantee.

When the cache is unavailable, you can fall back to database queries **that still carry permission predicates**. If the policy or membership store cannot verify, **fail closed**—never fall back to unverified cache reads.

## 7. Do not cache an ALLOW decision as permanent permission

Storing `canRead(user, doc) = true` can be helpful in high-load systems, but carries risks when permissions change:

~~~text
T0: User is granted permission to read doc-21.
T1: Cache stores ALLOW for 10 minutes.
T2: Admin revokes the user's permission.
T3: User requests doc-21 again.
T4: If server trusts stale ALLOW, data is still leaked.
~~~

For an **authorization decision cache**, clearly define:

| Key / lifecycle component | Why needed |
|---|---|
| Verified actor/subject and tenant | Prevent reusing another person's or organization's decision |
| Specific action | `read` is not equivalent to `delete` |
| Resource ID, type, and relevant attributes | Avoid using object A's decision for B |
| Policy revision / role & membership revision | Detect policy or user permission changes |
| Critical context | Resource status, time, assurance level, ABAC conditions |
| TTL and invalidation | Bound how long stale decisions live |
| Default deny / fail closed | Missing data or untrusted keys must never turn into ALLOW |

A single `policyVersion` may not suffice: a user's permission can be revoked without the policy changing; resource ownership or status can change without roles changing. Track **versions of all data affecting the decision** or re-evaluate from the authoritative source.

Not every context condition can be safely cached under a fixed TTL. For example, policies based on validity windows, location, current authentication level, or frequently changing document states require appropriate TTL/invalidation or skipping decision caching. For deletions, permission grants, asset transfers, and high-risk operations, **checking permissions right at execution time** is usually simpler and more reliable.

### Cache invalidation events

Situations that should trigger invalidation or key version bumps:

- Member removed, locked, role changed, or tenant switched.
- Owner, ACL, group membership, or delegation permission changed.
- Role definition, RBAC/ABAC policy, and tenant config changed.
- Document visibility, classification, or status changed, or document deleted.
- Record sharing scope moved, data modified, or new version published.
- Session/step-up state directly affecting the policy.

Invalidation events can arrive late, be lost, or arrive out of order. If **immediate revocation** is required, current permission checks must not depend on whether listeners have already run. **Short TTLs only narrow the stale window**; they do not prove data is always safe.

## 8. Other cache layers must preserve the same boundaries

A system typically has multiple cache points. Do not check only Redis and assume every other cache is safe.

| Cache layer | Tenant boundary risk | Mitigation |
|---|---|---|
| **In-memory L1** inside service | Global map by ID, missing tenant/user | Scoped keys; per-instance invalidation or TTL |
| **Redis/Memcached L2** | Services sharing namespaces, overly broad Redis permissions | Scoped keys, ACL/network isolation, avoid unauthorized cross-tenant wildcard queries |
| **HTTP reverse proxy** | Caching personalized responses by path | Bypass shared cache or explicitly configure cache key/authorization |
| **CDN** | Tenant A's response stored under tenant B's URL or public path | Do not cache private content at shared edge without verified isolation architecture |
| **Browser / service worker** | Logout or tenant switch leaves previous user's data in client cache | Partition and clear cache per user/tenant, proper storage policies |
| **Object storage / file preview** | Blob or signed URL used outside tenant | Verify permissions when generating URLs; short TTL, consistent scope and cache policy |
| **Background jobs / batch exports** | Worker caches data by job ID, losing tenant context | Pass tenant and authorized service principal, re-check data scope |

For APIs carrying sensitive info, a safe default is usually:

~~~http
Cache-Control: private, no-store
~~~

`private` specifies shared caches must not store the response, while `no-store` instructs caches not to store the response at all. Combining them is useful to express protective intent, even though `no-store` is already the stronger directive. For responses containing personal data or varying by principal, never allow CDN caching by default simply because the URL contains a tenant ID.

**`Vary: Authorization` is not a complete authorization measure.** It only affects HTTP cache variant selection; it does not replace Bearer token/tenant verification or content partitioning and invalidation. Proxy/CDN configurations must be verified in practice; for sensitive data, use bypass or `no-store` until safety is proven.

If using signed URLs to download files, the URL can be viewed as a **bearer capability** during its lifetime. Never put URLs in public logs, avoid overly long TTLs, restrict resource/method, and consider revocation mechanisms; never assume edge caches immediately stop serving when a document ACL changes.

## 9. Lists, search, counts, and negative caching

A cache keyed only by `tenantId + query` is especially dangerous for search: results can differ across users within the same tenant. Fields that typically need consideration include **principal, object permissions, filters, sort, cursor, permission revision, dataset revision**.

Bad example:

~~~typescript
// WRONG if results depend on caller permissions.
const key = "search:" + tenantId + ":" + query;
return cache.get(key);
~~~

Recommended direction:

~~~typescript
const key = JSON.stringify([
  "search-documents",
  "v3",
  verifiedTenantId,
  principal.userId,
  normalizedQuery,
  normalizedSort,
  canonicalCursor,
  effectivePermissionRevision,
  datasetRevision
]);
~~~

`effectivePermissionRevision` must be computed from a server source genuinely reflecting the user's permissions; `datasetRevision` or invalidation must reflect content that could alter results. Without reliable versioning, narrow caching scope or disable caching for sensitive lists, optimizing via queries/indexes first.

**Counts are also data:** if a user is allowed to see 5 documents while the tenant holds 500 total, returning `count=500` from a shared cache leaks information scale beyond permissions. Exports/reports need the exact same permission filters as lists and search.

**Negative caching** (storing not-found results) also requires scoping:

- A `404` because user A lacks permission to read doc-21 must not become a shared `document:21:not_found` for authorized user B.
- A `403` from a role lacking permission must not be cached tenant-wide and then deny a valid admin.
- Newly created documents, newly granted ACLs, or changed memberships can render negative caches stale.
- Avoid distinguishing 404 "nonexistent" from 404 "unauthorized" via responses and public cache metadata, as it can reveal object existence.

For sensitive data, a simple choice is **not caching 403/404 per object**; or caching by principal + tenant + action + resource + context with proper TTL/invalidation and never using them to bypass current policy.

## 10. Updates, deletions, and handling tenant changes

### 10.1. Post-mutation invalidation

When updating a document:

1. Check `document:update` permission on the server with tenant/object scope.
2. Write data in a transaction; increment `documentVersion` or appropriate revision.
3. Write outbox/invalidation event in the same transaction if publishing to other cache systems.
4. After commit, delete old key versions or let them expire by TTL, while preventing stale data from being read back.
5. Subsequent queries use the current version; never serve a stale entry when the version no longer matches.

Do not publish invalidation for uncommitted mutations in a way that causes caches to reload wrong data before the transaction finishes. Across multiple services, handle duplicate and out-of-order events with versions/tombstones; merely "deleting a key" easily hits races when an old request writes stale data back after invalidation.

### 10.2. Switching tenants in the UI

A user may belong to A and B and switch tenants within the same login session. Browser or server caches must not use a global `currentTenant` tied to a user such that requests for A and B race on state. Every request must resolve its own tenant and context, verify membership, and use the matching cache scope.

Never trust a client-stored `X-Tenant-Id` directive and skip verification. When a user leaves A, no cached responses belonging to A may continue to be served to that user, even if they still hold permissions in B.

### 10.3. Tenant deletion, slug change, data migration

If a tenant is deleted or suspended, do not only clear a Redis prefix and assume that suffices: consider L1, CDN, browser, object storage, or export jobs. If a tenant changes its name/slug, use **canonical tenant IDs** to avoid confusing reused names. Moving resources between tenants should be treated as a security boundary change with dual permission checks and invalidation across both source and destination scopes.

## 11. Common pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Cache key contains only documentId | Returns another tenant's or user's document | Keys include appropriate tenant and access scope |
| Key has tenant but cache hit runs before authz | BOLA/IDOR when out-of-tenant user uses cached ID | Enforce current PEP before returning |
| Taking tenant from arbitrary header and treating as verified | User picks another tenant to read cache | Resolve tenant + membership server-side |
| Tenant-wide cache for private documents | Same-tenant members read others' data | Partition by principal or proven permission scope |
| Caching ALLOW decisions without invalidation | Revoked permissions stay usable | Recheck/invalidate on membership, ACL, and policy changes |
| Using TTL to guarantee immediate revocation | Data leak window while TTL remains | Check current permission authority, fail closed |
| Caching lists while count/export queries are broader | Indirect information leakage | Use consistent policy scoping |
| Caching user A's 404 for user B | Hides data that B is allowed to read | Auth-scoped negative cache or do not cache |
| CDN caches private responses by URL | Serves personal data to others | `no-store` / bypass shared cache |
| L1 invalidation on only one instance | Remaining nodes serve stale data | Versioned keys or invalidation reaching all instances |
| Redis cache fallback when PDP fails | Turns infra outage into privilege escalation | Never return data when permissions cannot be verified |
| Unescaped string concatenation for raw keys | Key collisions, cache poisoning | Canonical key encoding, validate inputs |
| Cache entry contains tokens or secrets | Credential leak via cache/logs/ops | Store only necessary data, protect keys/entries |

A high cache hit rate means nothing if keys or policies are wrong. When optimizing, measure hits/misses separately by cache type and policy; avoid putting high-cardinality `userId`/`documentId` labels in metrics. Denied-access auditing must still operate if requests touch caches; never let cache paths bypass logging/authorization enforcement.

## 12. Cache tenant boundary testing matrix

Set up Tenants A and B with colliding document IDs at the data layer, users with different roles, private and tenant-visible documents, and a shared L1/L2 cache across requests. Tests must **warm the cache** with an authorized request first, then try unauthorized requests; testing only cache misses often fails to catch vulnerabilities.

| Scenario | Expected result |
|---|---|
| User A reads doc-21 tenant A, cache miss then hit | Same valid data, authorization outcome unchanged |
| User B reads doc-21 tenant B after A warms cache | Only B's data, never receives A's entry |
| User outside tenant A guesses doc-21 cached in A | 403/404 per policy, never receives A's body |
| Reader A tries reading admin A's private doc after admin warms cache | Denied; does not use admin's entry |
| Editor A and admin A share role but differ in ACL/owner | Each user's permissions are still evaluated |
| User in both A and B rapidly switches tenants in one session | Does not mix keys, responses, or client data |
| Admin A has membership revoked while cache still holds entry | Next request denied per revocation policy |
| Document changes owner or `visibility` from tenant to private | Old cache does not bypass new policy |
| Role/permission granted after a cached 403/404 | Newly authorized user is not blocked by wrong negative cache |
| Document updated and version incremented | Old-version body is not returned when disallowed |
| Two competing requests: update/invalidation vs cache fill | Stale data is not written back as a current entry |
| Search/list same query yet two users see different document sets | Results and counts match each user's permissions |
| Export runs from job with service principal and tenant | Only data in authorized tenant/scope |
| PDP or membership store temporarily fails while cache holds entry | Fail closed, never return entry merely because key exists |
| CDN/reverse proxy holds private response from A | B never receives A's body |
| Cache key contains special characters or ambiguous fields | No collision or cache poisoning |
| Tenant deleted, suspended, slug changed, or resource moved tenant | Responses from old boundary are never reused |
| Cache contains 404 because document was private to user A | Authorized user does not suffer wrong negative result |
| Redis restarted/data lost | Database fallback preserves tenant/authz scoping |
| Logs/caching metrics during unauthorized access | No exposure of tokens, content, or other tenant info |

### Required technical tests

1. **Integration with real cache:** at least one test with Redis or a real adapter, shared keyspace, two tenants, two users, cache miss/hit.
2. **Different permissions within one tenant:** owner, admin, reader, revoked role, and state-based ABAC.
3. **Concurrency:** change role, owner, visibility, documentVersion while requests are in flight; verify published consistency rules.
4. **Cache layers:** verify L1, L2, CDN, HTTP headers, and service worker configs in appropriate environments.
5. **Leak analysis:** status 403/404, counts, pagination, error bodies, cache headers, and audit queries disclose no out-of-scope info.
6. **Zero cache reliance:** when Redis returns errors/timeouts, the access path preserves tenant protection at the database.
7. **Mutation/invalidation:** test delayed events, duplicates, lost events, version changes, and tenant switching.

## 13. Design and operations checklist

- [ ] Classify cached data by **global / tenant / principal / action-resource context** before defining keys.
- [ ] Derive `verifiedTenantId` from checked server context; never trust client-asserted tenants.
- [ ] Mandate authorization **before returning cache hit results**, including RBAC, ABAC, ownership, membership, and tenant.
- [ ] Keys include tenant, subject/access scope, data type, resource, query/representation, and required versions.
- [ ] Cache entries include tenant/resource/version metadata for defensive checks; contain no credentials.
- [ ] Cache misses still query repositories with tenant and permission predicates; fallbacks do the same.
- [ ] Invalidate/version changes to membership, ACL, owner, policy, visibility, and data; never use TTL to promise immediate revocation.
- [ ] Never cache high-risk decisions as long-lived permissions; fail closed if authentication/authorization sources are missing.
- [ ] Inspect shared HTTP caches/CDNs, browsers, L1/L2, background jobs, file previews/downloads.
- [ ] Test **warm cache → change principal/tenant/role/resource state** and concurrent invalidation, including count/search/export.
- [ ] Restrict cache access, keys, logs, and metrics per operational need, preventing caches from becoming data leak stores.

### Self-check

1. Why is `document:{id}` unsafe even when document IDs are globally unique UUIDs?
2. When both An and Binh are in tenant A, yet only An owns a private document, what condition is key `tenant:A:doc:21` missing?
3. Why should the authorization step run before a cache hit even when the key already includes `tenantId`?
4. When an admin revokes a user's permission while an `ALLOW` cache entry still has 10 minutes of TTL left, where does the risk arise?
5. What bug can a `404` cached for an unauthorized user cause when another user is granted permission?
6. Why is a search result with the same query not necessarily shareable between two users?
7. What can be done to prevent private responses from being cached by a CDN under a tenant URL and served to someone else?
8. When invalidation events arrive late or the cache temporarily goes down, which access guarantees must the system preserve?

**Key takeaways:** Caching is a performance optimization layer, yet every entry must obey **tenant boundaries and current authorization decisions**. A tenant ID in the key is only part of the picture: systems must verify principal, action, resource, and context server-side, define clear cache sharing scopes, invalidate when permissions/data change, and test cache hits, misses, retries, and concurrent load.
