# Caching Personal Data and the Boundary Between Shared and Private Caches

## 1. A Fast Response Can Become a Data-Leak Incident

An e-commerce application provides two APIs:

```http
GET /v1/catalog/products?category=books HTTP/1.1
Host: api.example.test
Accept: application/json
```

and:

```http
GET /v1/me/orders?limit=10 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token_of_user_17>
Accept: application/json
```

For the public catalog, many users receive the same product list. Placing that response in a CDN cache for reuse lowers latency and backend load. By contrast, an order list carries **buyer details, delivery addresses, transaction amounts, and account-specific states**. If a CDN stores and serves this response to another user based on a cache key lacking identity, a performance tweak turns into a severe security incident.

Suppose:

```text
User A sends GET /v1/me/orders
→ CDN caches A's orders under cache key "/v1/me/orders"

User B sends GET /v1/me/orders
→ CDN sees matching URI, returns A's stored copy without calling origin

Result: B reads A's data even though both logged in validly.
```

The bug **is not cache speed**, but **data-sharing boundaries and proof of authorization**. Shared caches must obey HTTP semantics and permission policies; private caches also need protection against subsequent users on the same device or app session.

This lesson, **"Caching Personal Data and the Boundary Between Shared and Private Caches"**, belongs to the **Performance, Caching, and Resource Utilization** chapter of `INTEGRATION_API_FUNDAMENTALS`. The module establishes API design as a **communication contract between systems**, spanning request–response, exchanged data, and HTTP through errors, versioning, compatibility, security, reliability, and performance. Here, HTTP headers, cache keys, retention windows, permissions, and logout cleanup are all part of that contract.

**After this lesson**, learners can:

1. Distinguish **private caches**, **shared caches**, and internal application-managed caches.
2. Choose `Cache-Control` appropriately for public data, low-sensitivity personal data, and highly sensitive data.
3. Explain why `Authorization`, cookies, `Set-Cookie`, `Vary`, `ETag`, and `304` do not automatically replace authorization.
4. Design cache isolation across **tenant, user, app, permission, and representation** at every layer.
5. Handle logout, permission revocation, data edits/deletions, stale caches, and signed download URLs.
6. Test scenarios where CDNs/caches return wrong data across sessions, tenants, tokens, or devices.

## 2. Caches Are Copies of Data, Not Authoritative Sources

A cache stores previously computed outputs for reuse rather than recomputing or refetching everything. Caches can live in browsers, mobile apps, service workers, proxies, CDNs, gateways, API services, or internal data layers.

### Commonly Confused Tiers

| Tier | Example | Who May Reuse the Copy? | Risk with Personal Data |
|---|---|---|---|
| **Browser HTTP cache** | Browser cache on a device | Typically one profile/browsing context, yet others may share the profile/device | Data lingers on disk after logout or under local machine access |
| **Mobile app cache** | Local database, memory, file cache | The app and accounts used on that device | Wrong account after switching users; unencrypted backups of sensitive data |
| **Service worker / app cache** | Cache Storage or state managers | Application JavaScript logic | Can violate `no-store` if custom-saved carelessly; wrong user partitioning |
| **Forward / corporate proxy** | Intermediate HTTP-caching proxy | May serve multiple users | Cache key missing identity or response treated as public |
| **CDN / reverse proxy / API gateway** | Shared HTTP cache near clients | Many customers, tenants, and apps | Wide PII exposure on shared URIs/keys |
| **Application data cache** | Backend Redis/Memcached | Many requests, services, and instances | Cache hits bypass authorization; keys omit tenant/user |
| **Database/query cache** | Cached query outputs or materialized read models | Multiple handlers | Cross-tenant bleed or stale results after role changes |

An internal server cache **is not automatically a private HTTP cache in protocol terms**. If multiple callers share it, the application must implement partitioning, authorization, and invalidation—never label Redis "private" and skip permission checks.

### HTTP Definitions

Under RFC 9111:

- A **private cache** is an HTTP cache dedicated to a single user agent/user, such as a user's browser cache.
- A **shared cache** stores responses usable across multiple users, such as a CDN or shared proxy.

A CDN bucket labeled "private" can still act as a **shared HTTP cache** if the infrastructure serves multiple users. Marketing names or bucket labels never alter the semantics of the `private` directive.

## 3. Classify Data Before Picking a Cache Policy

Not every response to a signed-in user is personal data; conversely, an unauthenticated endpoint can still leak private data if badly designed. Evaluate **the representation itself and its intended audience**.

| Data Class | Examples | Sharing Condition | Typical Policy Options |
|---|---|---|---|
| **Public, uniform** | Public product catalog, guides, public metadata | Everyone gets the same data per variant | Often `public, max-age` and `s-maxage` |
| **Public with variants** | Catalog by language, currency, or valid region | Shareable across requests matching that variant | Shared cache with accurate key/`Vary` |
| **Account-private, low sensitivity** | UI sort preferences, personal filters | Permitted user/account only | Bounded private cache with revalidation where fitting |
| **Account-private, sensitive** | Orders, addresses, payment details, documents | Never shared with other users | `no-store` or tightly controlled policy |
| **Tenant/organization-private** | Warehouse reports, revenue, staff rosters | Depends on membership, role, and object permissions | No public sharing; strict partitioning/authz |
| **Capability-linked resources** | Report files via signed URLs | Only capability holder within validity/conditions | Control TTL, cache keys, authorization, logs, revocation |

### Masked Data Can Still Be Personal Data

Example:

```json
{
  "customerId": "cust_91",
  "recipientDisplayName": "Nguyễn A.",
  "lastOrderAt": "2026-11-27T08:00:00Z"
}
```

Omitting phone numbers or full street addresses **does not make a representation safe for public caching**. Identifiers, abbreviated names, transactions, and metadata can still link to an individual.

**The decisive question is not "does the payload contain the word `password`?", but "are two distinct callers truly permitted to receive the exact same bytes and meaning?"**

## 4. When May an HTTP Response Cache Reuse an Entry?

"GET is cacheable" is incomplete. For a shared HTTP cache to store and reuse a response, it must obey **HTTP caching rules**, eligible methods/statuses, directives, request context, `Vary` matching, and RFC 9111 constraints.

### A Cache Hit Does Not Prove Sharing Is Permitted

A shared cache might hold an entry for:

```text
GET https://api.example.test/v1/me/profile
```

yet users A and B hitting the same URI **must not** share it. `Authorization`, cookies, tenant, locale, permissions, cache config, and `Cache-Control` semantics all apply.

### Questions Before Allowing Reuse

1. Is the response **permitted to be stored** in this cache type?
2. Do URI and method uniquely identify **the exact same representation**?
3. Do all `Vary`-listed request headers match?
4. Is the cached entry **fresh**, or does it require revalidation?
5. Does the incoming request mandate revalidation?
6. Is the caller still authorized for the cached data?
7. Do application privacy/security rules impose stricter limits than HTTP caching?

For APIs carrying personal data, question 6 is never solved automatically by questions 1–5.

## 5. `Cache-Control`: The Most Commonly Misunderstood Directives

| Response Directive | Essential Meaning | Must Not Infer |
|---|---|---|
| `private` | **Shared HTTP caches must not store** the response; private caches may if other rules permit | "Not stored anywhere" |
| `no-store` | Compliant HTTP caches must not store any part of the request/response per rules | Data vanishes from app DBs, logs, or older copies |
| `no-cache` | Caches may store, yet **must verify with origin before reuse** | Caching is completely disabled |
| `public` | Allows shared storage in circumstances normally restricted by HTTP rules | PII becomes safe to share |
| `max-age=N` | Freshness lifetime in seconds | Access rights remain valid for N seconds |
| `s-maxage=N` | Freshness lifetime for **shared caches**, with special interaction on authorized requests | TTL alone isolates users |
| `must-revalidate` | Once stale, caches must not skip revalidation where directive applies | Nobody can store it or permissions revoke instantly |
| `no-transform` | Prohibits intermediaries from altering representation bytes | Prohibits storage or replaces authorization |
| `stale-while-revalidate=N` | Allows serving stale under RFC 5861 conditions | Permitted to return PII to another caller or skip auth |
| `stale-if-error=N` | Allows serving stale on eligible errors | Permitted to serve revoked data |

**Never add `public` to "fix" a CDN refusing to cache a private endpoint.** Shared-cache hit rates never override data classification.

### 5.1. `private` Does Not Mean `no-store`

```http
Cache-Control: private, max-age=60
```

A private HTTP cache can store and reuse the response while fresh within its bounds. If the user logs out right after receiving it, the copy can stay on the device for that window—apps must account for that.

### 5.2. `no-cache` Does Not Mean "Do Not Store"

```http
Cache-Control: private, no-cache
ETag: "opaque-user-version-v3"
```

Private caches can store the representation, yet must revalidate per semantics before reuse. Meanwhile, a copy still resides on the device. When data is too sensitive to reside on disk, **`no-store` fits better than `no-cache`**.

### 5.3. `max-age=0` Does Not Equal `no-store`

`max-age=0` marks the response immediately stale under freshness rules; it does not bar storage. Stale entries remain subject to revalidation or other cache directives. Never use `max-age=0` thinking it means "store nothing."

## 6. Safe Default for Sensitive Personal Data

Suppose `GET /v1/me/orders` returns orders, shipping addresses, and totals. Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept
X-Content-Type-Options: nosniff

{
  "items": [
    {
      "id": "ord_901",
      "recipientName": "Illustrative customer",
      "deliveryAddress": "Address permitted for this account",
      "totalAmountMinor": 250000,
      "currency": "VND"
    }
  ]
}
```

Here:

- `private` clarifies the response is not for shared HTTP caches.
- `no-store` goes further: compliant HTTP caches must store neither request nor response.
- `Vary: Accept` handles media-type negotiation if multiple exist; **it never partitions users**.
- The API still enforces **authorization on every request**, even if an app cache holds prior entries.

Combining `private, no-store` is valid, with `no-store` imposing the stricter storage ban. Teams must also verify gateway and CDN configs match rather than assuming headers alone suffice.

### 6.1. You Cannot "Recall Bytes Already Delivered to Users"

Even with `no-store`, users or client apps can **save/record authorized data** into files, screenshots, logs, or external tools. Headers govern **compliant HTTP caches**, not every copy anywhere.

### 6.2. `Cache-Control` Is One Safeguard, Not Encryption

Sensitive data still requires HTTPS, app-level authorization, storage governance, log/telemetry redaction, retention, and privacy controls. `no-store` neither encrypts payloads, protects leaked tokens, nor replaces authentication.

## 7. When May Private Caches Store Low-Sensitivity Personal Data?

Not all personal data needs an absolute ban on every device. Low-sensitivity UI preferences, after risk review, might cache privately for speed:

```http
GET /v1/me/ui-preferences HTTP/1.1
Host: api.example.test
Authorization: Bearer <valid_access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "prefs-version-14"

{
  "defaultWarehouseView": "COMPACT",
  "colorMode": "DARK"
}
```

This makes sense only when:

- Content is genuinely low-sensitivity, safe for private browser/app cache retention.
- Storage/reuse stays isolated to the **authorized account context**.
- The contract accepts **bounded staleness** and never mistakes the response for current authorization state.
- Account switching, logout, revocation, and preference updates are handled cleanly.
- The CDN cannot override it into a shared cache via a "cache everything" rule.

### 7.1. Private Caches Are Per User Agent, Not Necessarily Per Login Account

Multiple people can take turns on one browser profile. RFC 9111 `private` targets the **private cache** (browser/user agent), without automatically clearing app state when user A logs out and user B logs in on that same profile.

Therefore, browser/mobile application-level caches must namespace by account, tenant, and session/auth context per policy, and purge cleanly on account switch. For sensitive content, avoid saving locally or use secure device storage governed by data policy.

### 7.2. When Every Reuse Must Revalidate

```http
Cache-Control: private, no-cache
ETag: "prefs-version-14"
```

The cache may retain a copy to save bytes via `304`, yet must contact origin to validate before reuse. This fits when storage is permitted while freshness/permission changes need frequent checks.

**If an offline device loses permissions**, conditional HTTP requests cannot revoke its locally stored copy. Define separate offline access policies per risk.

## 8. Shared Caches Fit When All Callers Receive Identical Content

Example public product catalog, independent of caller identity:

```http
GET /v1/public/catalog?locale=vi-VN HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi-VN
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Language
ETag: "catalog-vi-v17"

{
  "items": [
    {"sku":"sku_19","displayName":"Hộp đựng A"},
    {"sku":"sku_31","displayName":"Thùng B"}
  ]
}
```

Here:

- Only public, shareable data is returned.
- `max-age=60` publishes general freshness; `s-maxage=300` targets shared caches per RFC 9111.
- `Vary: Accept-Language` applies if the server reads that header. If locale is strictly driven by the `locale` query param, it's already in the URI—avoid contradictory dual mechanisms.
- `ETag` supports revalidation when stale.
- Changing one customer's permissions **does not alter the public catalog**, making shared caching effective.

**Never copy this policy onto `/v1/me/orders`** just because both are GETs returning JSON.

### 8.1. Is Tenant-Wide Data "Public"?

An internal price sheet or employee directory for tenant A **is not "public" in the sense of safely shareable across all tenants**. Caching tenant-restricted data at a shared tier requires verified authorization and partitioning meeting strict shared-cache limits—otherwise keep it out of shared HTTP caches and optimize safely in the backend.

## 9. `Authorization`: Access Tokens Are Not Secure Cache Keys

When a request carries:

```http
Authorization: Bearer <token>
```

RFC 9111 applies a special rule: a shared cache **must not reuse** a stored response for a request carrying `Authorization` unless the response includes directives explicitly permitting reuse under RFC conditions—e.g., `public`, `s-maxage`, or `must-revalidate`.

**This is a protocol rule, not proof that every authenticated response is automatically safe:**

- If origin mistakenly tags personal data `public`, it can allow unintended shared caching.
- If a CDN strips headers or overrides cache policies, leaks occur.
- If authentication uses cookies rather than `Authorization`, this special rule does not apply identically.
- If an API ignores `Authorization` yet personalizes via another header, callers get mismatched representations.

### 9.1. Never "Fix Caching" with `public`

Dangerous:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Content-Type: application/json

{"userId":"user_17","orders":[{"id":"ord_901"}]}
```

`public` here declares caching intent incompatible with private data. **Never add `public` to override shared-cache protections on authenticated requests.**

### 9.2. New Token Does Not Equal New User

Access tokens refresh/rotate within the same user session. Keying application caches by raw token duplicates entries and drives up costs; keying by endpoint alone mixes users. Key by **verified identity scope and permission scope** per backend policy—never use raw bearer tokens as permission keys or log data.

### 9.3. Shared Edge Caching for Protected Data Is a Hard Exception

Some architectures implement edge authorization and strict partitioning to reuse authorized representations within identical groups. Even then you must address:

- Origin-emitted HTTP caching rules.
- Authentication and authorization before serving every hit.
- Tenant/user/role scopes and permission versions.
- Keys, TTLs, invalidations, key poisoning, and logs.
- Proving zero bypass paths in CDN configuration.

**This should not be the default for sensitive personal data.** Even a per-user partition in a shared CDN must never ignore origin `private` or `no-store`.

## 10. Cookies, `Set-Cookie`, and Shared Caches: Dangerous Assumptions

Many web apps authenticate via cookies:

```http
GET /v1/me/profile HTTP/1.1
Host: api.example.test
Cookie: session=<session_credential>
```

A common myth is "any response with `Set-Cookie` is uncacheable in HTTP." Under HTTP caching, `Set-Cookie` **does not automatically forbid** storing the response; explicit cache directives and security rules are still required. Similarly, `Cookie` on a request does not carry the full special-case shared-cache restriction of `Authorization`.

### Risky Configuration Example

```http
HTTP/1.1 200 OK
Set-Cookie: session=<new_value>; Secure; HttpOnly; SameSite=Lax
Cache-Control: public, max-age=600
Content-Type: text/html

<html>Personal profile page...</html>
```

This is an **example of what NOT to do for private pages**, not an implementation guide. A misconfigured shared cache can distribute personal HTML or session-setting headers across users.

### 10.1. `Vary: Cookie` Is No Silver Bullet

```http
Vary: Cookie
```

merely signals that responses vary by the `Cookie` request header for HTTP variant selection. It is **not an authorization check**, and introduces problems:

- Unrelated cookies inflate cache-key cardinality.
- Session rotation triggers cache misses; logout/expiry is hard to sync.
- CDNs may strip or normalize cookies inconsistently.
- Sensitive data still sits on shared infrastructure.
- Object permissions can change between requests even while the cookie stays unchanged.

For private responses, emit `private` or `no-store`; never rely on `Vary: Cookie` alone to stop cross-user leaks.

### 10.2. Cookie Flags Protect Different Concerns

`Secure`, `HttpOnly`, and `SameSite` protect cookie transport and browser script/cross-site access; **they do not replace HTTP caching policies**. A properly flagged cookie can still ride alongside an improperly cached personal response.

## 11. `Vary` Separates Variants, Not Permissions

`Vary` tells caches to match stored entries by **request header values** that shape representations.

Example:

```http
Vary: Accept-Language, Accept-Encoding
```

A shared cache separates language and compression variants properly.

### What `Vary` Does Not Do

- Does not check whether the current user may read an order.
- Does not force origin to re-verify tenant membership.
- Does not stop clients from forging `X-Tenant-Id`.
- Does not protect responses if a CDN ignores that header.
- Does not replace `Cache-Control: private` / `no-store`.

### 11.1. `Vary: Authorization` Separates Tokens, Yet Isn't Enough

Some suggest:

```http
Vary: Authorization
```

While this separates entries per token string **when caches honor semantics**, it still fails because:

- It does not authorize shared caches to ignore `private`/`no-store`.
- It does not recheck roles/permissions before serving cached hits.
- Token rotation duplicates storage, while leaked, expired, or revoked tokens cause edge cases.
- RFC 9111 special rules for authorized requests still apply.
- CDN configs may ignore `Authorization` in cache variations.

**Never rely on `Vary: Authorization` as your sole defense for PII.**

### 11.2. URI Queries Also Create Variants

`GET /orders?status=READY` and `GET /orders?status=SHIPPED` produce distinct representations. Caches must include query parameters accurately; never normalize away `tenantId`, `fields`, or `cursor` in ways that collapse distinct queries into one key.

## 12. Application-Layer Cache Keys: Minimum Trust Boundaries

Developers construct Redis or in-process keys explicitly. If a key is only:

```text
orders:list:READY:limit20
```

two tenants running the same filter collide.

An illustrative design:

```text
namespace = {
  dataClass: "user-order-summary",
  authenticatedTenantId: tenant_9,
  authenticatedUserId: user_17,
  authorizationScopeVersion: 12,
  representationVersion: "v3"
}

queryIdentity = {
  status: "READY",
  sort: "createdAt_desc_id_desc",
  cursor: "...",
  limit: 20,
  fields: ["id", "status", "createdAt"]
}

cacheKey = HMAC_or_safe_encode(namespace, queryIdentity)
```

This is conceptual pseudocode. HMAC is not mandatory for every key; what matters is **unambiguous encoding of namespace and semantic fields without leaking secrets**.

### 12.1. Components to Consider

| Component | Why Needed |
|---|---|
| Verified Tenant ID | Prevents serving tenant A's data to tenant B |
| Subject/User ID (when personal) | Prevents sharing representations across users |
| Application/client ID (if app scopes differ) | Prevents mixing app permissions |
| Role/permission version or policy scope | Prevents serving stale outputs after role changes |
| Endpoint/operation | Prevents mixing outputs of distinct features |
| Filter/sort/cursor/page | Prevents mixing distinct collection queries |
| Projection/fields/include/locale | Prevents mixing distinct shapes |
| Resource and dependency versions | Supports invalidation on data changes |
| Purpose/data classification | Prevents confusing sensitive snapshots with public data |

**Not every field must sit inside every key.** If a cache stores neutral permission-independent entities and filters permissions **after retrieval**, keys can identify the resource—provided the boundary and post-read authorization sequence are airtight. If caching **pre-filtered per-user responses**, keys must bind the user's scope.

### 12.2. Never Trust Path Tenant IDs Alone

`GET /v1/tenants/tenant_9/orders` only expresses what the caller requested; the server must validate against authenticated identity and tenant membership before querying or caching. Never build cache keys from unverified client `tenantId` inputs and treat a hit as authorization.

### 12.3. Keys Never Replace Authorization

Even with tenant/user-scoped keys, never return cached entries to unauthenticated callers just because hashes match. Always establish identity and enforce authorization per policy, including on cache hits.

## 13. Safe Cache Traversal in an Authorized API

Conceptual pipeline:

```mermaid
flowchart TD
    A[Receive authenticated GET] --> B{Valid token/session?}
    B -- No --> X[401 or layer auth error]
    B -- Yes --> C[Resolve trusted user/app + tenant]
    C --> D[Check operation & scope permissions]
    D --> E{Permitted to access resource?}
    E -- No --> Y[403/404 per policy]
    E -- Yes --> F[Build cache key from verified scope + query]
    F --> G{Valid usable cache entry?}
    G -- Yes --> H[Check object/field permissions as needed]
    G -- No --> I[Read authoritative source per policy]
    I --> J[Apply authz/object filtering and projection]
    J --> K[Cache permitted copy if policy allows]
    K --> L[Return scoped representation]
    H --> L
```

This illustrates a common design. Some systems **check object authorization before lookup**, while others cache neutral objects and filter afterward; exact ordering can vary, yet you must always prove:

- Zero cross-tenant data bleed.
- Cache hits never skip active permissions.
- Private data never enters shared HTTP caches against directives.
- Users barred from sensitive fields cannot obtain them via `fields` or `include`.
- Cache invalidation/revocation lag is known and acceptable for the risk profile.

**Protecting cache misses alone is wrong.** Many breaches happen because the initial miss checked permissions, while subsequent cache hits bypassed caller evaluation.

## 14. HTTP `ETag`: Content Revalidation vs. Identity Verification

`ETag` validates **selected representations**. It lets caches/clients check whether content changed, yet **never grants access**.

Low-sensitivity endpoint permitted in private cache:

```http
GET /v1/me/ui-preferences HTTP/1.1
Host: api.example.test
Authorization: Bearer <valid_access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "prefs-v14"

{"defaultView":"COMPACT"}
```

Subsequent request:

```http
GET /v1/me/ui-preferences HTTP/1.1
Host: api.example.test
Authorization: Bearer <valid_access_token>
If-None-Match: "prefs-v14"
```

If **the current request remains authorized** and unchanged, return:

```http
HTTP/1.1 304 Not Modified
ETag: "prefs-v14"
Cache-Control: private, no-cache
```

`304` sends no new body; the cache reuses its stored copy per rules. This saves bytes, **not HTTP request count**.

### 14.1. Dangerous Bug: Checking `ETag` Before Authorization

```text
Wrong:
  if If-None-Match matches cached ETag:
      return 304
  authenticate + authorize

Right objective:
  authenticate + authorize selected resource/representation
  pick user/tenant variant
  evaluate conditional validators
  return 304 only when both condition and permissions hold
```

If a user loses permissions after caching a copy, returning `304` lets the client keep reusing data it may no longer view. Evaluate permissions before conditional responses, and address client-retained copies when access changes.

### 14.2. ETags Must Match Exact Representations

Same URI with different users, field projections, locales, or scopes can produce **different representations**. Never issue one global ETag across distinct meanings/scopes.

### 14.3. ETags Are Not Secrets

Validators can expose update cadence or create tracking vectors if carelessly constructed. Use opaque identifiers where sensible; never embed emails, phone numbers, or internal tokens in ETags.

### 14.4. Under `no-store`, `304` Usually Offers No HTTP Cache Gain

If clients obey `Cache-Control: no-store` and store nothing, they have no HTTP cached body to reuse on `304`. ETags may still serve `If-Match` concurrency control, yet never add `304` to "optimize PII" while policy forbids storage.

## 15. Permission Revocation and Membership Changes: TTL Is Not an ACL

Employee `user_17` can view `tenant_9` reports at 09:00; backend caches results in Redis for 15 minutes. At 09:03, `user_17` transfers departments and loses access. At 09:04, a read request can still hit the stale cache.

Relying on `TTL unexpired` **fails to enforce the new permission**.

### Controls

- Authenticate callers and evaluate active policies before serving sensitive data.
- Bind cache entries to `authorizationScopeVersion` or permission revisions where suitable.
- Invalidate relevant caches on membership/role mutations.
- For highly sensitive data, avoid caching reusable pre-authorized copies without reauthorization.
- Keep TTLs short as a **secondary safeguard**, never as a substitute for revocation/revalidation.
- Fail closed when policy sources are unavailable, especially for high-risk data.

### 15.1. Cached Permission Snapshots Can Go Stale

Caching `canViewAllOrders=true` for hours can be riskier than caching business data. Permission mutations need dedicated propagation/revalidation aligned with risk.

### 15.2. Users May Still Hold Old Copies

On revocation, the backend blocks **new accesses**, yet no simple protocol mechanism erases bytes legitimately downloaded earlier. Address this via data classification, watermarking, export policies, and device controls if required.

## 16. Logout and Account Switching: Private Caches Can Still Leak

Two shift staff share one tablet:

```text
08:00: user_17 logs in → views /me/orders
12:00: user_17 logs out
12:05: user_28 logs in on same browser/profile
12:06: app displays user_17's cached list before new request finishes
```

Even with airtight API origin authorization, **frontend state caches** can display the wrong user's data.

### 16.1. State Layers to Audit

- Browser HTTP cache.
- Framework data caches (client query stores / in-memory state).
- App-managed Service Worker Cache Storage or IndexedDB.
- `localStorage`/`sessionStorage` or local app databases.
- Page/UI navigation snapshots, bfcache, and platform offline modes.
- Downloaded/temp files, previews, and opened reports.
- Other open tabs in the same browser profile.

### 16.2. Logout Behavior to Specify

- Cancel or ignore in-flight requests from the old session so they never populate the new session's UI.
- Clear/invalidate **application-managed sensitive caches** scoped to the account/tenant.
- Reset UI state so views never display prior session data after switching.
- Wipe tokens/credentials per secure storage rules.
- Never share local cache namespaces across different user accounts.
- Clear/lock offline caches on logout.
- Evaluate navigation/bfcache screen restoration across supported browsers/platforms.

`Cache-Control: no-store` prevents compliant HTTP caches from storing new responses, yet **cannot wipe custom JavaScript caches or pre-existing local data**. Navigation/bfcache specifics vary by browser and version; test directly rather than assuming every browser clears screens on logout.

## 17. Service Workers and Custom Caches: Control Rests in App Code

Service Workers can use Cache Storage/IndexedDB for offline support. This is an **application-managed cache** that will not follow HTTP cache rules automatically if app code manually stores `Response` objects.

Risky example:

```javascript
// Deliberately illustrating UNSAFE personal-data caching code.
const cache = await caches.open("api-data");
const cached = await cache.match("/v1/me/orders");
if (cached) {
  return cached; // Ignores current user, tenant, and session.
}
```

This can serve the previous account's orders. Renaming the bucket to `private-cache` fixes nothing.

### Rules If Personal Offline Caching Is Genuinely Needed

1. Store only data explicitly **approved for offline retention**.
2. Namespace by account, tenant, and schema/format version.
3. Protect device-level storage with encryption/key management where required.
4. Re-check permissions on sync; define behavior when permissions change while offline.
5. Wipe/invalidate on logout, account switch, and retention expiry.
6. Never place tokens or PII into loggable cache keys, and never persist long-lived signed URLs.
7. Define handling for stale data, conflicts, and partial syncs.

An offline cache without connectivity **cannot immediately detect revoked permissions**. If instant revocation is mandatory, do not allow offline caching for that data.

## 18. Redis / App-Server Caches: Always Re-Verify Authorization

A backend might cache:

```text
GET /v1/tenants/tenant_9/orders?status=READY
→ Redis key: tenant_9:orders:READY
```

If keyed only by tenant while contents are **filtered by user/team**, another user in the same tenant gets wrong results. Clarify whether Redis holds **unfiltered source entities** or **permission-filtered representations**.

### Model A: Cache Source Entities, Filter Permissions After

```text
Cache: base order entities with version and tenant
Request:
  authenticate identity/tenant
  fetch candidate records
  evaluate active object/field authorization
  filter/project
  return accurate data
```

Pros: source entities can be shared among permitted callers within controlled backend boundaries. Risk: **never skip the post-read permission filter** and never pull out-of-scope records accidentally.

### Model B: Cache Pre-Filtered Per-User Responses

```text
Cache key:
  tenant_9:user_17:orders:READY:policy-v12

Cached value:
  list/projection user_17 is authorized to view
```

Pros: fast hits for that exact user/scope. Risk: higher cardinality and invalidation complexity when roles, assignments, orders, statuses, or policies change.

### Do Not Treat Both Models as Equivalent

When source data is highly sensitive, storing all records in a shared Redis cluster still demands **storage access controls, encryption, TTLs, and workload isolation**—never let every service read raw PII from Redis merely because filtering happens later.

### What to Monitor

- Scoped cache hit rates and blocked cross-scope attempts.
- Permission version mismatches and invalidation lag.
- PII copy counts, byte footprint, and cache retention.
- Frequency of stale responses and `403`s following permission edits.
- Key cardinality/evictions and fallback behavior when Redis fails.

## 19. Invalidation: Data Changes and Permission Changes Are Separate Triggers

A cache entry that is fresh regarding data content does not prove the caller still holds access. Separate:

| Event | Issue to Handle | Control |
|---|---|---|
| User changes display name | Cached content outdated | Invalidate/version resource or revalidate |
| Order changes status | Summaries and details go stale | Event-driven invalidation, TTL, and write-time recheck |
| User leaves tenant | Caller loses access to all tenant resources | Cut API access, invalidate by auth scope; prevent stale client/edge reuse |
| Staff removed from team | Subset of order list becomes unauthorized | Permission revision, object-level auth checks |
| Owner requests data deletion | Must stop serving deleted PII | Purge app caches/queues/indices per policy; respect retention rules |
| Malicious uploaded file detected | Previously published link must be blocked | Revoke link, purge caches, storage/version policy |
| JSON schema changes | Old cached response breaks new clients | Cache namespace/representation versioning and migration |
| Revoked API key | Credential no longer accepted | Authenticate new requests; never treat cache keys as credentials |

### 19.1. TTL and Event Invalidation Complement Each Other

Short TTLs cap stale lifetimes; event-driven invalidation speeds propagation on changes. Yet **events can lag, drop, or replay**, so never rely on invalidation events as your **sole authorization mechanism**.

For sensitive data, enforce permissions on the serving path. For public catalogs, a 5-minute TTL plus CDN purges on update may suffice when freshness tolerances allow.

### 19.2. Dependency-Based Invalidation

An order status change can affect:

- `GET /v1/orders/{id}`.
- `GET /v1/orders?status=READY` and `status=PACKING`.
- `GET /v1/warehouse-dashboard`.
- `GET /v1/warehouse-metrics`.
- Exports/read models built from orders in that period.

Deleting one detail key does not refresh aggregates or collections. Use dependency tracking, versioned keys, tight TTLs, or read models with documented lag.

### 19.3. Access Revocation Does Not Erase Business Ledgers

When a user loses access, stop letting them download orders even though the business ledger retains records per policy. Access protection and business retention are distinct decisions.

## 20. Stale Caching: `stale-while-revalidate` and `stale-if-error` Must Be Bounded

For public data, serving stale briefly during revalidation improves reliability. Extensions like `stale-while-revalidate` and `stale-if-error` (RFC 5861) are widely supported.

Public catalog example:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, stale-while-revalidate=30
Content-Type: application/json
ETag: "catalog-v17"

{"items":[{"sku":"sku_19","name":"Hộp đựng A"}]}
```

Depending on cache support and rules, after 60 seconds the cache can serve stale within the permitted window while refreshing. **Never assume every HTTP cache supports these extensions.**

### 20.1. For PII, Stale Can Mean Revoked Access

Suppose an HR report is revoked at 09:03, yet a CDN holds a `stale-if-error` entry and origin errors at 09:05. Serving the stale copy exposes data to an unauthorized caller.

For sensitive content:

- Never attach `stale-if-error` casually to boost availability.
- Never let stale copies bypass authorization when origin/policy services fail.
- When storage is prohibited, use `no-store` and audit app caches too.
- When permissions cannot be verified, prefer failing closed per sensitivity.
- Never treat stale reads as sufficient proof for writes.

### 20.2. Freshness and Correctness Are Distinct Axes

An entry can be **TTL-fresh** yet business-stale because origin mutated; or **HTTP-stale** yet still matching current source content. Define acceptable freshness per task instead of just saying "cache for 300 seconds."

## 21. `401`/`403`/`404` and Negative Caching Can Leak Information

Error responses can also be stored/reused depending on status, directives, and HTTP caching rules. In particular, `404 Not Found` is **heuristically cacheable** under certain HTTP conditions.

Suppose:

```text
User A calls GET /v1/attachments/att_901
→ Server returns 404 to conceal that A lacks permission

User B (owner) calls the same URI next
→ A misconfigured shared cache returns A's cached 404
```

Even without leaking attachment bytes, wrong caching denies access to authorized users. Conversely, shared-caching a `403` containing sensitive metadata causes **existence leaks** or error disclosure.

### Private Error Example

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/not-found",
  "title": "Resource not found",
  "status": 404
}
```

`Cache-Control: no-store` actively prevents storing caller-dependent permission outcomes.

### 21.1. Never Let Cache Decide `404` Instead of Authorization

The same ID may be "not found or undisclosed" to caller A, yet real and authorized for caller B. Backend negative caches must scope keys by tenant/principal/permissions—or use `no-store` and skip shared negative caching.

### 21.2. Never Mis-Cache Login Errors

`401 Unauthorized` often carries `WWW-Authenticate` matching the auth challenge. Never return another user's challenge, cookies, or account hints from cache. For personal errors, `no-store` is the safe default.

## 22. Personal Files and Signed URLs: Cache Keys Can Become Security Bypasses

An app generates a PDF report for tenant A. The download API issues a signed link:

```json
{
  "downloadUrl": "https://downloads.example.test/reports/exp_901.pdf?sig=opaque-example",
  "expiresAt": "2026-11-27T09:15:00Z"
}
```

This URL is illustrative. It can act as a **capability**: anyone holding a valid URL can download the file under signed constraints. Protect it like a scoped, time-limited credential.

### 22.1. Risk of Stripping Signature Queries from Cache Keys

If an edge cache uses:

```text
Cache key = scheme + host + path
(stripping ?sig=...)
```

and **fails to verify signatures before serving cache hits**, anyone guessing the path downloads bytes from cache without a valid signature. A presigned URL "secure at origin" cannot rescue an edge cache bypassing verification upfront.

### 22.2. Boundaries to Document and Enforce

- Authenticate and authorize before **issuing signed URLs**.
- Bind signatures to object/version, method, TTL, and provider constraints.
- Never let CDN cache hits skip signature/authorization checks.
- Cache rules must never strip authorization-bearing request components.
- Never expose full signed URLs in logs, analytics, unsecured emails, or uncontrolled `Referer` headers.
- Provide revocation/expiry handling for links and cached responses when permissions change or files expire.
- For PII downloads, consider `Cache-Control: private, no-store` and explicit CDN bypasses.

### 22.3. Signed URL Expiry Differs from File Expiry

A URL might expire after 5 minutes while the file remains valid for 24 hours; clients fetch a new URL if **still authorized**. Never treat an existing cache entry or old link as proof access remains permitted.

## 23. Downloads, `Range`, and Partial Caching

Large PDF reports can use HTTP byte ranges to resume:

```http
GET /v1/reports/exp_901/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Range: bytes=100000-
If-Range: "report-v3"
```

When valid and supported, the server returns `206 Partial Content` with `Content-Range`. This carries **partial byte representation** semantics—not "partial authorization" or JSON pagination.

For files containing PII:

- Authorize **before returning any byte range**.
- Never let cached fragments from user A be spliced/served to user B.
- Bind ETags/versions accurately to published bytes.
- Block serving stale copies once a file is revoked per policy.
- Apply `Content-Disposition`/`Content-Type` and appropriate cache policies.
- Switching from full GET to `Range` must never weaken authorization checks.
- Never allow `HEAD`, thumbnails, previews, or redirects to bypass full-download permissions.

**`Content-Disposition: attachment`** hints browsers to save the file, yet does not stop caching or sharing. Files saved locally still fall under organizational data-handling rules outside HTTP.

## 24. Composites, Pagination, and Per-User Caching

A dashboard screen aggregates multiple sources:

```text
GET /v1/my-dashboard
  ├── Placed orders
  ├── Pending support tickets
  ├── Personal promotions
  └── Current action permissions
```

Although it is one HTTP request, the response mixes **sections with differing sensitivity and freshness**. Never slap `public, s-maxage=600` onto the whole dashboard merely because public promos cache well.

### 24.1. Split Public and Private Fragments When Helpful

One design separates:

```text
GET /v1/public/promotions
GET /v1/me/dashboard
```

Public promotions leverage the CDN; the private dashboard uses `private`/`no-store` per data sensitivity. That means **two requests instead of one**, yet cuts public-data cost without putting PII into shared caches.

Alternatively, a BFF composes data on the backend and emits the response with **the strictest cache policy required by any contained section**.

### 24.2. Filters, Sorts, Fields, Cursors, and Pages Are Part of Representations

```text
GET /v1/me/orders?status=READY&fields=id,status&cursor=A
GET /v1/me/orders?status=READY&fields=id,status&cursor=B
GET /v1/me/orders?status=SHIPPED&fields=id,total&cursor=A
```

These three requests return different datasets. Application cache keys must include filter, projection, and cursor—not merely `me-orders`.

### 24.3. Authorization Must Run Before Pagination/Counts

Never cache a system-wide page and hide fields in the frontend. Tenant/object permissions must run before computing `items`, `hasMore`, and `totalCount`, or metadata, ordering, and counts leak unauthorized existence.

### 24.4. Write Operations Must Re-Check Authoritative State

A cached order list might display `READY` after another worker already claimed it. When a client sends `POST /orders/{id}/start-packing`, the authoritative backend must re-verify status, version, and permissions. **Read caches are never concurrency locks.**

## 25. Cache Poisoning, Ambiguous Variants, and Other Design Flaws

**Cache poisoning** occurs when an attacker forces a cache to store an incorrect response served to future callers. On personalized APIs, this typically combines missing identity bounds, URI normalization mismatches, or unkeyed headers.

Pitfalls to guard against:

| Flaw | Scenario | Consequence |
|---|---|---|
| Dropping critical query params from keys | `?fields=public` and `?fields=private` share an entry | Returns wrong fields, potentially leaking PII |
| Trusting unverified tenant headers | Unchecked `X-Tenant-Id: tenant_9` | Serves wrong tenant's data |
| Keying URI before authz | Anyone knowing the URL gets the stored copy | BOLA / cross-user leak |
| Setting `public` on cookie-auth data | Personal HTML stored in shared cache | Session/profile exposure |
| Ignoring content negotiation | JSON/XML/language variants mixed | Wrong representation, unsafe rendering |
| Shared-caching permission-based 404s | Legitimate user hits someone else's cached 404 | Denial of service and existence confusion |
| Stale admin permissions | Role removed yet cached capability stays true | Privilege escalation |
| Sharing ETags across principals | Returns `304` before checking auth | Reuses stale personal copies |
| CDN skips signature check on hit | Cached report downloads without valid signed URL | File leak |
| Service Worker uses static `/me` key | Account B sees account A's orders | Cross-account leak on shared device |

### Do Not Fix This by "Putting Full Tokens in Cache Keys"

That may reduce collisions yet leaks credentials into keys/logs, explodes cache churn on token rotation, and still fails when permissions revoke. **Partitioning and authorization must rely on trusted identity and policy—never raw credentials treated like ordinary cache data.**

### CORS Is Not a Cache Barrier

`Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials` control browser cross-origin script reads under CORS. They **do not replace authentication, authorization, or `Cache-Control`**. If CORS headers vary by `Origin`, emit `Vary: Origin` properly—yet compliant CORS still never makes PII safe for public caching.

## 26. CDN/Gateway Configuration Must Map the Real Request Path

Many systems follow paths like:

```mermaid
flowchart LR
    C[Browser / mobile client] --> D[CDN or Edge]
    D --> G[API Gateway]
    G --> A[API Service]
    A --> R[(Application Cache)]
    A --> DB[(Authoritative Database)]
    D -. Shared HTTP cache .-> D
    C -. Private HTTP/app cache .-> C
```

Separate **whether a CDN *can* cache** from **whether a CDN *is permitted* to cache a specific endpoint**.

### Critical Configuration Contract Items

- Which routes are **public** vs. **authenticated/private**?
- Does the CDN honor origin `Cache-Control: private`/`no-store`?
- Do any "cache everything" rules override origin headers?
- How are requests with `Authorization` and `Cookie` handled, forwarded, and keyed?
- Do cache keys preserve host, path, queries, and critical request headers?
- Do edge workers verify authorization **before cache hits**?
- When origin returns `304`, does the CDN serve the matching representation variant?
- How are TTLs, stale rules, purges, and cache tags configured?
- Are `401`/`403`/`404` responses ever cached unintentionally?
- Do new deployment regions or fallback paths omit protective configs?

**Never assume every CDN shares the same defaults.** Proxy/vendor rules vary by product, rulesets, and routing paths. Test through **the exact deployed CDN/gateway**, not solely against origin directly.

### 26.1. HTTPS Connections and Trusted Proxies

HTTPS secures individual links, yet CDNs/gateways **terminate TLS and open new upstream connections** by design. Those privileged tiers must guard logs, cache storage, keys, and internal links. HTTPS alone cannot stop a misconfigured shared cache from serving another user's data.

## 27. Cache Policy Matrix by Resource Type

This table gives **risk-analysis design guidance**, not a mandatory header set for every app.

| Resource | Shared Cache Eligible? | Private Cache | Illustrative Header |
|---|---|---|---|
| Public, unpersonalized catalog | Yes | Yes | `public, max-age=60, s-maxage=300` |
| Versioned public documentation | Yes | Yes | `public, max-age=3600` |
| Low-sensitivity personal UI prefs | No | Allowed per policy | `private, max-age=30` |
| Private config needing constant validation | No | Conditional retention | `private, no-cache` |
| User profile containing PII | No | Usually avoid storing if sensitive | `private, no-store` |
| Orders / addresses / payments | No | Usually avoid storing if sensitive | `private, no-store` |
| Internal reports containing PII | No public sharing | Controlled policy only | `no-store` |
| Tenant employee directory | No public sharing | Restricted; per sensitivity | `private, no-store` or custom policy |
| Signed file links containing PII | Not by default | Per expiry; usually avoid storing | `private, no-store` on download API |
| Operation status carrying user data | No public sharing | Depends on sensitivity/churn | `private, no-cache` or `no-store` |
| `403`/`404` hiding private resources | No | Usually avoid storing | `no-store` |

To decide, answer: **sensitivity level**, **who may reuse**, **freshness requirement**, **revocation needs**, **device sharing model**, and **ability to verify cache configs**.

### 27.1. Never Infer Policy from GET or `Content-Type`

A `GET` returning `application/json` could be a public catalog or a private medical/financial statement. Neither `Content-Type` nor HTTP method determines privacy policy.

## 28. OpenAPI 3.1 Sample: Publishing Response Caching by Data Class

OpenAPI documents **response headers** and helps clients understand expected policies, though it cannot prove CDNs, browsers, and apps comply at runtime.

```yaml
openapi: 3.1.0
info:
  title: Personal Data & Public Catalog API
  version: 1.0.0
paths:
  /v1/public/catalog:
    get:
      summary: Public catalog, shared caching allowed
      responses:
        "200":
          description: Public catalog
          headers:
            Cache-Control:
              description: Public and shared-cache freshness policy
              schema:
                type: string
                example: "public, max-age=60, s-maxage=300"
            ETag:
              description: Validator for the selected representation
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                properties:
                  items:
                    type: array
                    items:
                      type: object
  /v1/me/profile:
    get:
      summary: Private profile of authenticated user
      security:
        - bearerAuth: []
      responses:
        "200":
          description: Profile containing personal data
          headers:
            Cache-Control:
              description: Must not be stored by HTTP caches
              schema:
                type: string
                example: "private, no-store"
          content:
            application/json:
              schema:
                type: object
                properties:
                  id:
                    type: string
                  displayName:
                    type: string
        "401":
          description: Authentication required
        "403":
          description: Access denied
  /v1/me/ui-preferences:
    get:
      summary: Private preferences permitted in private cache
      security:
        - bearerAuth: []
      responses:
        "200":
          description: Personal preferences, revalidation required
          headers:
            Cache-Control:
              schema:
                type: string
                example: "private, no-cache"
            ETag:
              schema:
                type: string
        "304":
          description: Not modified for the authorized caller's selected representation
          headers:
            ETag:
              schema:
                type: string
            Cache-Control:
              schema:
                type: string
                example: "private, no-cache"
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

This is an **abbreviated training schema**; production needs detailed security schemes/permissions, full schemas, error responses, `Vary`, invalidation, field-level auth, `429`, and data-classification docs.

### What Must Be Documented Outside OpenAPI

1. Which endpoints return genuinely public representations.
2. Which responses depend on user, tenant, role, or cookies.
3. Which data private caches may retain and for how long.
4. Whether shared caches bypass all authenticated endpoints.
5. Every component of cache keys and `Vary`.
6. Cache actions required on permission changes and logout.
7. Order of permission checks vs. `If-None-Match` evaluation.
8. Behavior during offline states, edge outages, stale caches, and data deletion.
9. Cross-tenant leak testing and monitoring procedures.

## 29. Pseudocode for an Authorized Internal Cache

Reference model for an API handler:

```text
handleGetOrder(request, orderId):
    principal = authenticate(request)
    if principal is invalid:
        return 401 with Cache-Control: no-store

    resource = locateResourceAuthority(orderId)

    if resource not visible to principal:
        return 403/404 with Cache-Control: no-store

    scope = deriveTrustedScope(
        tenantId = principal.authorizedTenant,
        userId = principal.subject,
        permissionVersion = currentPolicyRevision(principal)
    )

    variant = deriveVariant(request, fields, include, locale, apiVersion)

    cacheKey = encode(
        "order-detail",
        scope,
        orderId,
        variant
    )

    entry = privateApplicationCache.get(cacheKey)

    if entry is valid under current policy and resource version:
        authorizedRepresentation = entry
    else:
        currentData = authoritativeRead(orderId)
        authorizedRepresentation = filterFieldsAndRelations(currentData, principal)
        privateApplicationCache.put(cacheKey, authorizedRepresentation, boundedTTL)

    if current request is an allowed conditional GET:
        compare validator of authorizedRepresentation
        if not modified:
            return 304 with correct Cache-Control/ETag

    return 200 authorizedRepresentation with Cache-Control: no-store
```

**Pseudocode illustrates security boundaries only.** You may optimize metadata/resource lookup before caching without dropping any security checks. `Cache-Control: no-store` in the HTTP response governs client/intermediary **HTTP caches**; internal application caches still require their own approved security and privacy policies.

### 29.1. Even a Cache Hit Has an Authorization Cost

Cache hits need not eliminate all DB reads. Sensitive resources may still look up a lightweight permission revision/policy faster than loading full objects. If that lookup feels costly, optimize policy indexing—**never switch to "cache hit → allow."**

### 29.2. Never Store Raw `Authorization` in Keys or Logs

Use verified principals and stable namespaces; never write bearer tokens, cookies, or raw signed URLs into Redis keys. Overly long keys bloat storage and risk log/monitoring exposure; encode or hash safely per threat model.

## 30. HTTP Cache, CDN, and Application Test Matrix

Proper tests run through real cache layers using **two distinct users and two tenants with distinct data**. Checking only `Cache-Control: private` in unit tests does not prove the CDN actually bypassed caching.

| Scenario | Expected Outcome |
|---|---|
| Public catalog GET twice | Shared cache reuses matching variant while fresh |
| Catalog switches `Accept-Language` | Cache selects matching language; zero variant mixing |
| Profile GET with `private, no-store` | Compliant shared and private HTTP caches store nothing |
| User A GETs `/me/orders`, then user B same URI | B sees only B's permitted orders regardless of cache warmth |
| Two users share token scope yet differ in subject | No cross-user leak from keys missing user ID |
| Two tenants use identical filters/cursors | Never share query or aggregate results |
| Same user changes role or membership | New permissions apply per policy; stale private data never violates access |
| User logs out, another logs into same browser profile | Never displays prior user's cached app state |
| Two browser tabs switch accounts asynchronously | Old session's in-flight responses never overwrite new UI |
| Service Worker caches `/me` offline | Never serves wrong account; blocks offline if policy forbids |
| Cookie-authenticated profile + `Set-Cookie` | Never stored/shared by CDN due to bad cache rule |
| `Vary: Cookie` on private response | Still emits `private`/`no-store`; `Vary` never treated as auth |
| `Vary: Authorization` across token refreshes | No leaks, raw tokens never relied on as policy, no unbounded churn |
| User A's `If-None-Match` sent with user B's token | Never returns `304` reusing A's copy; verifies permissions and variant |
| User loses permissions after `200` GET | Subsequent conditional GET never returns `304` bypassing auth |
| `no-store` data saved by SDK into custom cache | Separate tests verify app storage and logout cleanup |
| `404` masking unauthorized ID | Never negative-cached for authorized callers |
| `403` containing PII in error payload | Never cached or leaked |
| CDN strips a critical query parameter | Variant-collision test fails and rejects config |
| `fields`/`include` with differing permissions | Accurate cache keys, projections, and field auth |
| Signed report URL expired yet cached on CDN | Download blocked past expiry/signature validity |
| Missing/bad signature hitting cached path | Edge/origin still rejects unauthenticated request |
| `Range` file downloads | Never reuses fragments across permissions or versions |
| Role service temporary outage | Never serves stale PII by failing open |
| `stale-if-error` on public catalog | Serves stale within contract bounds |
| `stale-if-error` on sensitive profile | Disabled so permissions/retention aren't bypassed |
| Purge after data deletion request | System caches stop serving deleted data per policy |
| CDN vs. origin `Cache-Control` mismatch | Audited actual client headers and overrides |
| Shared cache warmed by tenant A | Tenant B never sees A's data |
| HTTP `304` across schema/version change | Validators never match outdated representations |
| Cache full or Redis outage | API degrades safely without skipping authentication/authorization |
| Browser bfcache page after logout | UI re-verifies session before showing sensitive views per platform |
| Tokens/`Set-Cookie`/PII in cache logs | Zero secrets/PII retained beyond policy |

### 30.1. Verifying Headers with `curl`

```bash
# Test token for user A
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_token_user_A>' \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/me/orders?limit=10'

# Test token for user B, identical URL
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_token_user_B>' \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/me/orders?limit=10'
```

Compare **resource IDs, tenants, field projections, cache status, and actual bodies**—never stop at seeing `200` on both. `example.test` is illustrative; never put production bearer tokens into logged commands.

### 30.2. Testing Conditional GETs

```bash
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_token_user_A>' \
  -H 'If-None-Match: "prefs-v14"' \
  'https://api.example.test/v1/me/ui-preferences'
```

Then repeat the same ETag under another user or after revoking permissions, verifying the server **never treats validators as proof of access**. Test both edge cache hits and origin misses.

### 30.3. Simulated Clocks and Policy Sources

Use controllable test clocks to cross `max-age`, `s-maxage`, signed-URL TTLs, and retention windows; mock policy sources to simulate revoked roles, changed issuers, and authz outages. Verify guarantees against documented contracts without equating TTL expiration with permission revocation.

## 31. Case Exercise: Order Leak After Enabling CDN

A team runs a multi-tenant retail system:

- `GET /v1/public/catalog` returns the same catalog to everyone except language.
- `GET /v1/me/orders` returns the signed-in user's orders via bearer token or cookie across two client types.
- `GET /v1/tenants/{tenantId}/orders` returns lists by membership/team.
- `GET /v1/me/ui-preferences` returns low-sensitivity UI settings.
- A CDN enables "cache GET 5 minutes" across all of `api.example.test`.
- CDN cache key uses only host + path, stripping queries and ignoring `Authorization`/`Cookie`.
- Backend returns `Cache-Control: public, max-age=300` on every GET to cut load.
- Frontend Service Worker saves `/v1/me/orders` into a cache named `api-data`.
- User A logs out; user B logs into the same browser profile and sees old orders from app cache.
- When a user switches teams, Redis keeps the old team's order list for 15 minutes.
- Download API issues signed report URLs; CDN strips the signature query parameter from its key.
- A user sends a stale profile ETag after losing access, and the server returns `304` before checking authorization.
- Operations argues `Vary: Authorization` suffices and wants to keep `public` everywhere.

### Questions

1. Identify at least **eight security risks** across shared caches, app caches, identity, query keys, and file downloads.
2. Classify the four endpoints across `public`/`private`/`no-store` and explain their sensitivity.
3. Design `Cache-Control`/`Vary` headers for the public catalog and personal profiles/orders.
4. Why is `public` on every GET wrong when responses hold PII?
5. Why doesn't `Vary: Authorization` replace authorization or solve cookie-authenticated traffic?
6. Which routes must the CDN bypass, and what cache-key rules must be fixed before re-enabling?
7. Distinguish browser private HTTP caches from Service Worker Cache Storage.
8. On logout and subsequent login on the same browser, which caches/states must be handled?
9. When a user switches teams, why isn't an unexpired Redis TTL valid justification to return old team data?
10. Why can a signed URL secure at origin still be bypassed at the edge if query signatures go unchecked?
11. Why must `304 Not Modified` be evaluated only after authorization?
12. Propose **at least 12 contract tests** covering two users/tenants, permission changes, token rotation, CDN hits, negative caching, and signed URLs.
13. Outline an incident remediation plan once evidence shows user B saw user A's data.

### Guided Solutions

- **(1)** Risks: public PII, keys omitting user/tenant/query, unpartitioned cookies, unpurged Service Worker, stale Redis roles, pre-auth `304`, signed-URL edge bypass, negative caching, and URL/PII logging.
- **(2)** Public catalog may shared-cache; orders/profiles should use `no-store` if sensitive; low-sensitivity preferences may private-cache per policy; tenant orders must never be shared publicly.
- **(3)** Catalog can use `public, max-age=60, s-maxage=300` and `Vary: Accept-Language` if language varies by header. Private data uses `private, no-store`; never `public`.
- **(4)** `public` invites shared caching per RFC, leaking data whenever keys lack isolation.
- **(5)** `Vary` only selects representations by header without rechecking permissions; cookies work differently and CDNs may ignore header variants.
- **(6)** Bypass all authenticated/private routes; fix query/host/header keying for public caching; check authz before cache hits; never publish private data outside policy.
- **(7)** Private HTTP caches follow HTTP caching semantics; Service Workers use app-written JavaScript managing Cache Storage and namespaces directly.
- **(8)** Clear/invalidate app query caches, Service Worker/offline entries, UI state, in-flight requests, and credentials; test browser navigation/bfcache per platform.
- **(9)** TTL tracks data freshness, not permissions; enforce reauthorization/revisions and invalidate on policy shifts.
- **(10)** Edge cache hits skipping signature checks and stripping query security params serve stored files to unauthorized callers.
- **(11)** Because `304` authorizes reusing a cached body; emitting it pre-auth re-enables revoked data.
- **(12)** Test HTTP headers, origin/CDN hits, two tenants, cookie/bearer auth, ETag/`304`, `404`/`403`, logout, role revocation, signed URLs, stale data, and app-level storage.
- **(13)** Disable caching on sensitive routes, purge/revoke exposed entries and URLs, confirm root cause, audit logs without spreading PII, fix auth/keying, and execute incident notifications per org policy.

**Extension exercise:** Diagram the path browser cache → CDN → gateway → backend Redis. For each tier, fill in: *allowed data, cache key composition, eligible callers, authorization checkpoint, TTL, and invalidation trigger*. Then compare two designs: **(A)** no HTTP caching for PII; **(B)** private client caching for low-sensitivity UI preferences. Compare cost and risk to justify your choice.

## 32. Pre-Release Checklist for APIs Using Caching

- [ ] Classified every representation: public, private, sensitive, tenant-wide, signed capability.
- [ ] Mapped caches in browsers, apps, Service Workers, CDNs, proxies, gateways, Redis, and DBs.
- [ ] `private`/`no-store`/`no-cache` follow exact RFC 9111 semantics.
- [ ] Never placed `public`/`s-maxage` carelessly on PII responses.
- [ ] Responses with `Authorization` obey special shared-cache rules.
- [ ] Cookies/`Set-Cookie` never mistaken for automatic cache bans.
- [ ] `Vary` used for representation variants, never instead of authorization.
- [ ] Public cache keys distinguish host/path/queries and content-affecting headers.
- [ ] Private/application cache keys or policies isolate tenant, user, app, role, and projection.
- [ ] Raw tokens, cookies, and sensitive signed URLs excluded from keys and logs.
- [ ] Cache hits still pass active permission and policy checks.
- [ ] Conditional GET/`304` applies only when caller remains authorized for that representation.
- [ ] ETags never shared across scopes or embedded with sensitive PII.
- [ ] Permission, membership, role changes, and data deletions trigger proper invalidation/revocation.
- [ ] TTL never treated as an ACL or proof of active permissions.
- [ ] Logout/account switch cleans app-managed caches and blocks old-session responses.
- [ ] Offline caching approved per data classification with revocation rules.
- [ ] `stale-if-error`/`stale-while-revalidate` never bypass PII permissions.
- [ ] Personal `401`/`403`/`404` errors have policies preventing cross-user negative caching.
- [ ] Signed URLs/`Range`/downloads never bypass capability/auth checks on CDN cache hits.
- [ ] Composites, batches, and pagination authorize before storing or selecting representations.
- [ ] CDN has no override rules breaking origin security directives.
- [ ] CORS and cookie flags not confused with HTTP cache directives.
- [ ] HTTP `no-store` not mistaken for wiping app databases, logs, or older copies.
- [ ] End-to-end CDN tests cover at least two users, two tenants, and distinct sessions.
- [ ] Monitoring tracks cache hits, stale ratios, invalidation lag, and cross-scope anomalies.
- [ ] Incident response runbook exists for accidental PII caching/sharing.

## 33. Key Takeaways

**Shared caches and private caches have distinct security boundaries.** A shared HTTP cache like a CDN serves many callers; `Cache-Control: private` bars shared caches per semantics yet allows private storage. `Cache-Control: no-store` bars HTTP storage; `no-cache` allows storage yet requires revalidation before reuse. `public` and `s-maxage` intentionally enable sharing—never apply them casually to personal data.

**`Authorization`, `Cookie`, `Vary`, and `ETag` never replace authorization.** `Vary` separates representation variants; `ETag` and `304` optimize content validation; cache keys partition entries. **Active permissions must still be verified**, especially when users switch tenants, lose roles, or share devices. For sensitive data, prefer avoiding HTTP cache storage; where private/offline caching is justified, enforce namespaces, encryption, retention, logout cleanup, and revocation policies.

**Good optimization speeds up delivery without expanding who can read data.** Public catalogs thrive on CDN shared caches; personal orders, profiles, reports, and files require end-to-end protection across browsers, Service Workers, gateways, edges, app caches, and storage. Test cache hits across distinct identities, permission changes, conditional `304`s, signed-URL expiries, and stale windows—not merely `200` statuses or header presence.

**References:**

- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): private/shared caches, `Cache-Control`, freshness, `Vary`, authorized requests, and reuse.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET/HEAD, `ETag`, `If-None-Match`, `304`, `206`, `401`/`403`/`404`, and representations.
- [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861): `stale-while-revalidate`, `stale-if-error`.
- [RFC 6266 — Content-Disposition in HTTP](https://www.rfc-editor.org/rfc/rfc6266): download filenames and disposition.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured errors.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): response headers and API contracts.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): Broken Object Level Authorization and resource consumption risks.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): testing web security, caching, and session behaviors by risk.
