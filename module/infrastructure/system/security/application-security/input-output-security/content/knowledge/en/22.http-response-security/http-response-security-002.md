# Cache-Control for Sensitive Data

## Objectives

HTTP caching reduces latency and load on origin servers by storing responses for reuse. However, responses containing personal profiles, account details, payment data, private search results, or user-scoped content can be exposed if stored in a shared cache or reused across the wrong session. The `Cache-Control` header specifies directives that browser caches and shared caches must follow when storing, revalidating, and reusing responses.

After this lesson, you will be able to:

- Distinguish between `no-store`, `private`, `no-cache`, `max-age`, and `s-maxage`.
- Choose appropriate policies for sensitive responses, personalized responses, and public resources.
- Configure headers consistently across applications, reverse proxies, CDNs, and gateways.
- Identify why `Vary`, `Set-Cookie`, or HTTPS alone is insufficient to protect sensitive data.
- Test both HTTP caches and service workers, application caches, and other storage layers.

## 1. HTTP caching and data exposure risks

HTTP caches can exist in multiple places:

- **Private cache:** typically the browser cache of a single user or a dedicated client.
- **Shared cache:** a cache shared among multiple users, such as a reverse proxy, gateway, or CDN.
- **Intermediate infrastructure caches:** may be managed by a CDN provider, corporate proxy, or network appliance.

A response generated for user A may contain a name, email, account details, or data that user B is not authorized to view. If a shared cache stores that response and serves it to user B's request, data can cross application authorization boundaries.

Example risk flow:

```text
User A logs in
       |
       v
GET /api/account/profile
       |
       v
Origin returns User A's private data
       |
       v
Shared cache stores response with improper policy
       |
       v
User B sends request matching the same cache key
       |
       v
Cache returns User A's response to User B
```

This is a cache isolation failure. Origin-level authorization cannot help if the cache returns a stored response without contacting the origin to verify permissions. Therefore, caching policy is part of access control and data protection.

## 2. Key Cache-Control directives

`Cache-Control` is a header carrying directives for caches. Common directives have distinct meanings:

| Directive | Meaning | Key takeaway |
| --- | --- | --- |
| `no-store` | Caches must not store the response or corresponding request | Use for sensitive data that should never be stored in HTTP caches |
| `private` | Shared caches must not store the response; private caches may store it | Does not prevent the browser cache from storing data on the user's device |
| `no-cache` | May be stored, but must be revalidated with the origin before reuse | Does not mean "do not store" |
| `max-age=N` | Response remains fresh for N seconds for applicable caches | Avoid long TTLs for data that varies by permission or session |
| `s-maxage=N` | Freshness lifetime for shared caches; overrides `max-age` on shared caches | Use only when intentionally designing shared caching |
| `must-revalidate` | Once stale, caches must revalidate before reusing the response | Does not forbid storing the response |
| `proxy-revalidate` | Requires shared caches to revalidate stale responses | Does not replace `private` or `no-store` |

Two common misconceptions:

- `no-cache` is not equivalent to `no-store`. `no-cache` allows storage but requires revalidation before reuse.
- `max-age=0` is not equivalent to `no-store`. The response may be stored in a stale state and require subsequent revalidation.

If sensitive data must not reside in any HTTP cache, use `no-store`. If a response may be stored in the user's own browser cache but must not be shared via CDN/proxy, use `private` with appropriate freshness/revalidation settings. If a response may be stored but must consult the origin on every reuse, use `no-cache` with appropriate validators.

## 3. Choosing policies for sensitive data

### 3.1. `no-store` for sensitive responses

For sensitive data or responses that vary by identity/permissions, the appropriate policy is typically:

```http
Cache-Control: no-store
```

You may use `private, no-store` to explicitly convey both intents: do not store in any HTTP cache and do not allow shared caches to store the response. Semantically, `no-store` is already the stronger directive against storage; adding `private` can clarify intent to configuration readers, though it does not replace `no-store`.

Examples of responses that typically require `no-store`:

- Account profiles, identity details, and personal data.
- Account balances, transactions, invoices, or payment information.
- OTP codes, tokens, password reset links, and verification content.
- Administrative pages or responses dependent on specific access permissions.
- Search results or reports containing user- or tenant-specific data.
- Responses containing secrets or information unsuitable for retention on shared devices.

`no-store` applies to HTTP caching. It does not purge previously cached data, prevent screenshots, clear the DOM from memory, or automatically control `localStorage`, `IndexedDB`, the service worker Cache API, or application-implemented caches.

### 3.2. `private` when allowing browser caching

A personalized response that is not highly sensitive may be permitted in the browser's private cache while forbidden from shared caches:

```http
Cache-Control: private, max-age=60
```

An example could be a personalized UI fragment containing no secrets that is acceptable to display briefly. Evaluate shared devices, logout, account switching, and data sensitivity before permitting browser caching.

`private` does not mean only logged-in users can access the resource. It is a cache-control directive. The server must still authenticate and authorize every request that reaches the origin.

### 3.3. `no-cache` when revalidation is needed

If a response may be stored but its content must be revalidated before every reuse, you can use:

```http
Cache-Control: private, no-cache
ETag: "profile-version-42"
```

The browser may store the response and send conditional requests with `If-None-Match`. The origin verifies the validator and returns `304 Not Modified` if the representation remains valid. If permissions were revoked or data changed, the origin must return a new response or deny access.

For personalized responses, validators must be scoped to the exact representation and user context. Never share an ETag across multiple users if the response differs by identity or permissions. Also check the `304` path, as caches combine the stored body with updated metadata to construct the client response.

If you do not want data stored in cache at all, choose `no-store` instead of relying on `no-cache` or `max-age=0`.

## 4. Shared caches, CDNs, and reverse proxies

### 4.1. Never let shared caches store private responses

Shared caches serve multiple users. For authenticated endpoints or tenant-scoped data, default to disabling caching at CDNs/reverse proxies unless cache keys and access controls are explicitly designed.

Example private API response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, no-store
X-Content-Type-Options: nosniff
```

Do not rely solely on default CDN settings. Audit cache rules across hostnames, paths, methods, status codes, cookies, queries, and headers. A "cache all GETs" rule can inadvertently include endpoints returning private data.

### 4.2. Use `s-maxage` only when shared caching is intended

`s-maxage` sets the freshness lifetime for shared caches. For example:

```http
Cache-Control: public, max-age=60, s-maxage=300
```

This can be a policy for public content that the organization intentionally allows a CDN to cache. Do not use `s-maxage` for personalized responses or sensitive data without strict cache isolation design. Because `s-maxage` grants shared caches their own freshness lifetime, it must be reviewed as a data distribution decision.

### 4.3. `Set-Cookie` does not automatically guarantee no caching

Do not assume that a response containing `Set-Cookie` will automatically bypass caching in all configurations. Caching behavior still depends on directives, cache types, and infrastructure configuration. If a response is sensitive, explicitly set `Cache-Control: no-store` and configure CDN/reverse proxy bypass rules accordingly.

Likewise, the presence of `Cookie` or `Authorization` in a request is not a sufficient isolation mechanism across all systems. HTTP RFCs define rules restricting shared caches from reusing responses for requests carrying `Authorization`, but response directives such as `public`, `s-maxage`, or `must-revalidate` can permit shared caching under specified conditions. Do not rely on the presence of auth headers as your sole safeguard; establish explicit response policies.

## 5. `Vary` does not replace sensitive cache controls

`Vary` informs caches which request headers a representation depends on, for example:

```http
Vary: Accept-Encoding
```

If a response changes based on `Accept-Language`, the server can use `Vary: Accept-Language`. However, `Vary: Cookie` or `Vary: Authorization` is not a default solution for protecting sensitive responses.

Reasons:

- Cache keys can hold many varying values and easily lead to misconfiguration.
- Cookies can carry diverse data; putting the entire cookie into a cache key creates very high cardinality.
- A CDN may have custom rules ignoring or selecting only certain cookies/headers in the cache key.
- `Vary` only differentiates representations by header; it does not perform authorization.
- Cache key configurations can be changed independently of application code.

For sensitive responses, use `no-store`. For personalized content allowed in private caches, use `private` and only add `Vary` when the representation actually depends on the corresponding header. If intentionally shared-caching per-user content, require a dedicated security-reviewed design; never assume adding `Vary: Cookie` suffices.

## 6. Apply headers consistently across all responses

Cache policy must cover both success and error responses. Easily overlooked paths include:

- Login, logout, and verification pages.
- `401`, `403`, `404`, or `500` responses containing session-specific data.
- APIs returning personal data or reports.
- Redirects containing query tokens or sensitive information.
- `304 Not Modified` responses used during revalidation.
- Responses generated by frameworks, reverse proxies, CDNs, or error middleware.

Do not set `Cache-Control` in a single controller and assume every response gets the header. Use middleware or centralized policies for sensitive route groups, and verify headers on actual responses after passing through gateways/CDNs.

Example route-group middleware:

```javascript
function preventSensitiveCaching(req, res, next) {
  res.setHeader("Cache-Control", "private, no-store");
  next();
}

app.use("/api/account", authenticate, preventSensitiveCaching);
app.use("/api/billing", authenticate, preventSensitiveCaching);
```

This is an illustrative example. In a real framework, ensure middleware executes across all response branches, including exception handlers and responses generated before the controller completes. Do not blindly apply the exact same policy to public resources or static files that can be safely cached.

## 7. Caching after logout and account switching

Logging out does not automatically clear all copies of data stored in the browser, service workers, or application. When a user logs out and someone else uses the same device, prior pages may linger in browser history or UI state.

For sensitive data:

- Use `Cache-Control: no-store` for appropriate responses.
- On logout, clear sensitive state from application memory and application-managed client stores.
- Do not store private responses in the service worker Cache API or custom caches.
- When switching accounts, refresh data based on the new session; never reuse state from the previous account.
- APIs must verify sessions and permissions on the server; do not rely on the client having cleared the UI.

HTTP cache and back/forward cache (bfcache) are distinct mechanisms. bfcache behavior can vary by browser and change over time; do not rely on `no-store` as the sole guarantee that all page state is purged from browser memory. If the application has sensitive pages, test Back/Forward navigation flows and clear client-side state appropriately.

## 8. Service workers and application-managed caches

Service workers can store responses in the Cache API using custom logic. `Cache-Control` remains important for HTTP caches, but a service worker can actively cache a response if code calls `cache.put()` or its caching strategy permits it. Therefore:

- Do not include sensitive endpoints in precache or runtime caches.
- Check URL, method, status, and response type before storing.
- Never store responses with cookies/Authorization or personal data in caches shared across accounts.
- On session change or logout, clear application caches containing session-scoped data.
- Add tests verifying that `no-store` responses are not saved by custom service worker logic.

Other storage layers like `localStorage`, `sessionStorage`, `IndexedDB`, state management stores, and native app caches also require separate policies. No HTTP response header automatically controls all of these stores.

## 9. TLS, cookies, and other headers do not replace Cache-Control

Several configurations are commonly confused with cache policies:

| Mechanism | Primary protection | Does not replace |
| --- | --- | --- |
| HTTPS/TLS | Protects data in transit and authenticates the server via TLS | Does not prevent browsers or CDNs from caching responses |
| `HttpOnly` | Restricts JavaScript access to cookies | Does not prevent caches from storing response bodies |
| `Secure` | Sends cookies only over secure channels per cookie rules | Does not control HTTP caching |
| `SameSite` | Restricts sending cookies in certain cross-site contexts | Does not prevent shared caches from mis-storing responses |
| CORS | Controls cross-origin JavaScript reading of responses | Is not authorization or cache isolation |
| Authorization | Decides whether a caller may access data | Does not stop caches from serving stale responses before origin is reached |

These mechanisms complement one another. Endpoints need proper authentication/authorization, TLS transport, and appropriate cache policies.

## 10. Example policies by response type

| Response type | Reference policy | Rationale |
| --- | --- | --- |
| Account profiles, payment data | `Cache-Control: no-store` | Prevent HTTP caches from storing sensitive data |
| Session-based private APIs | `Cache-Control: private, no-store` | Prevent both shared and private caches from storing responses |
| Low-sensitivity personalized content acceptable for brief browser caching | `Cache-Control: private, max-age=60` | Only private caches may store briefly |
| Content allowed to be stored but requiring origin check before reuse | `Cache-Control: private, no-cache` | May be stored and requires revalidation |
| Static assets with version/hash in URL | `Cache-Control: public, max-age=31536000, immutable` | Public content immutable for that URL version |
| Public pages cacheable at CDN | `Cache-Control: public, max-age=60, s-maxage=300` | Shared caches permitted to store for the designed duration |

Durations are examples and should be adjusted to update frequency and operational needs. Never apply public asset policies to endpoints containing personal data simply because both use `GET`.

## 11. Testing Cache-Control

Testing must verify final headers at the client and actual caching behavior across all layers:

| Group | Test case | Expected outcome |
| --- | --- | --- |
| Sensitive response | Profile/account request | Contains `no-store`; CDN and proxy do not store |
| Shared cache | Two different users call the same endpoint | Neither can receive the other's response |
| `private` | Personalized response allowed to cache | Shared cache does not store; private cache follows policy |
| `no-cache` | Response stored then requested again | Cache revalidates before reuse |
| `max-age=0` | Response stale immediately after receipt | Not mistaken for `no-store` |
| `s-maxage` | Public response through CDN | Shared cache applies configured TTL |
| `Set-Cookie` | Response with cookie and sensitive body | Explicit cache directive still present; not relying on Set-Cookie |
| Error response | `401`, `403`, `404`, `500` | Headers are not lost on error branches |
| Conditional request | `ETag`, `If-None-Match`, `304` | Stored representation not served to unauthorized users |
| Logout/account switch | Log out then log in to another account | Prior session's data or client cache not reused |
| Service worker | Sensitive request routed through worker | Not saved in custom Cache API |
| CDN override | Cache rules by path/cookie/query | No rule downgrades or ignores `no-store` |

When testing, use two accounts/tenants with distinct data and inspect bodies, statuses, `Age`, `Via`, CDN headers, or cache hit/miss indicators if provided by infrastructure. Check both the initial request and subsequent requests after caching. Do not inspect only origin headers if a CDN can modify or override them.

## 12. Implementation review checklist

- Do endpoints with personal/sensitive data return `Cache-Control: no-store`?
- Can private responses be stored or reused by shared caches/CDNs?
- Are `no-store`, `private`, `no-cache`, and `max-age` clearly distinguished?
- Is `s-maxage` used only for content permitted to be shared-cached?
- Do we avoid relying on `Set-Cookie`, `Vary: Cookie`, HTTPS, or CORS for cache isolation?
- Are headers preserved consistently across successes, errors, redirects, and `304` responses?
- Do CDNs, reverse proxies, and gateways have appropriate cache rules for sensitive endpoints?
- Do service workers and Cache API logic avoid storing session-scoped responses?
- Are logout, account switching, and Back/Forward flows tested?
- Are multi-user/multi-tenant tests run to detect cache leakage?
- Does the application avoid unnecessarily writing sensitive data to `localStorage` or client caches?

Cache-Control for sensitive data is part of the data protection boundary across users and infrastructure tiers. Use `no-store` when responses must not be stored, `private` when only private caches may store them, and `no-cache` when revalidation is required; concurrently govern CDNs, service workers, and application caches so responses are never reused outside their intended scope.
