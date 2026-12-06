# Private Cache and Shared Cache

A browser has loaded User A's order page. On the next view, the browser **may** use the previously stored HTTP response without sending a new request. But if a CDN keeps that exact response and returns it to User B, that can be a **serious data leak**. The difference does not lie merely in where the cache sits: it lies in **who is permitted to reuse the response, under what conditions, and for which requests**.

This lesson belongs to the **Caching** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Along the HTTP request–response journey from URL, method, status code, headers, and body to HTTP/1.1, HTTP/2, HTTP/3, and connections, a cache can terminate a request early at the browser or at a proxy/CDN. We focus on **private cache and shared cache**, accurately understanding `Cache-Control: private`, `public`, `no-store`, `no-cache`, the difference between `max-age` and `s-maxage`, the role of `Authorization`/`Cookie`, `Vary`/validators, and how to avoid accidentally sharing information across users.

**Goal after this lesson:** be able to read a response and explain **whether the browser cache is allowed to store it**, **whether a CDN/shared proxy cache is allowed to store it**, **when each side may reuse it**, **when it must revalidate**, and **what to observe/test before enabling production caching**.

## 1. Private and shared describe reuse scope, not disk type

An HTTP cache stores **responses and metadata** so a subsequent request can be satisfied without fetching the full representation from upstream again. Two important cache types:

- **Private cache:** a cache dedicated to a single user or private usage context, such as a **browser's HTTP cache**. It must not be used arbitrarily to satisfy other users' requests.
- **Shared cache:** a cache designed to serve **multiple users/clients**, such as a **CDN edge**, an organization's forward caching proxy, or a caching reverse proxy.

“Private” **does not mean the data is definitely encrypted**, and “shared” **does not mean every response in it is shared unconditionally**. Both must obey rules on cacheability, freshness, validation, request matching, and relevant security policies.

### 1.1. Position in the request journey

```mermaid
flowchart LR
    U["User A"] --> BA["Browser A / private HTTP cache"]
    V["User B"] --> BB["Browser B / private HTTP cache"]
    BA -->|"MISS or needs revalidate"| CDN["CDN edge / shared HTTP cache"]
    BB -->|"MISS or needs revalidate"| CDN
    CDN -->|"MISS or revalidate"| O["Origin application"]
    O --> DB[("Database")]
    BA -. "Local fresh HIT" .-> U
    BB -. "Local fresh HIT" .-> V
    CDN -. "Shared fresh HIT" .-> BA
    CDN -. "Shared fresh HIT" .-> BB
```

From the diagram:

1. Browser A can keep data matching A's context in its private cache.
2. Browser B has a different private cache; a response stored at A **does not magically appear** at B.
3. The CDN uses a shared cache to return matching **public representations** to A and B.
4. If the CDN has a fresh HIT, it **does not need to call the origin** for that exchange, yet it still has to send an HTTP response back to the browser.
5. If the browser has a fresh local HIT, it **may not need any network HTTP request** for that resource.
6. If a private endpoint disallows shared caching, the CDN must respect that policy even if shared storage would save more load.

Some browsers partition their HTTP cache by top-level site, network isolation key, or other privacy factors. Partitioning details depend on the product/version and **do not alter** the standard meaning of `private`/`public`. Likewise, a CDN may have multiple edge locations, multiple tiers, or separate cache partitions.

### 1.2. High-level comparison

| Question | Private HTTP cache | Shared HTTP cache |
| --- | --- | --- |
| Example | Browser memory/disk HTTP cache | CDN, caching forward/reverse proxy |
| Who does it serve? | One user/private context per cache model | Multiple matching clients/users |
| Allowed to store a `Cache-Control: private` response? | **May**, if no other condition forbids storing | **Must not** store the private response under applicable rules |
| Allowed to store `Cache-Control: no-store`? | No | No |
| Can store public assets? | Yes, if cacheable | Yes, if cacheable |
| Uses `max-age`? | Yes, if directive applies | Yes, unless `s-maxage` takes precedence in shared cache |
| Uses `s-maxage`? | Does not use it to set private cache's own freshness | Yes, when conditions apply |
| Saves network RTT? | Local fresh HIT can avoid network for the resource | Shared HIT avoids upstream RTT; client–edge network still occurs |
| Characteristic risks | Local cache on shared machine, data lingering after logout, stale UI | Cross-user/tenant response leak, cache poisoning, wrong cache key |
| Observation | Browser DevTools/cache diagnostics | CDN/proxy `Cache-Status`, access logs, origin logs |

**Cacheability** (whether it may be stored) differs from **reusability** (when a stored response may be returned). For example, `no-cache` usually allows storage, yet requires **successful validation before reuse**.

### 1.3. An HTTP cache is not every form of caching

| Mechanism | What it stores | Automatically skips origin request? |
| --- | --- | --- |
| Browser HTTP cache | HTTP responses, headers, validators | Can skip network request on local HIT |
| CDN/reverse-proxy HTTP cache | HTTP responses and cache metadata | Can skip upstream origin request |
| Service Worker Cache API | Request/Response objects per service worker logic | Can, yet **is not the same automatic mechanism** as the HTTP cache |
| Redis/in-memory application cache | Domain data, query results | HTTP requests usually still reach the app |
| Database buffer cache | Internal DB pages/indexes | Does not prevent HTTP requests by itself |

**Connection reuse is also not response caching:** HTTP/2/HTTP/3 can carry many requests over one connection without a new TLS handshake, yet the server still receives and processes HTTP requests unless a cache responds instead.

## 2. Reading request–response in two decision loops

For `GET https://api.example.com/v1/catalog`, a browser cache and a CDN may both inspect the response. At **each cache**, separate two questions:

1. **May it be stored?** Do method/status/directives/authentication/policy allow the cache to store the response?
2. **May it be used right now for this request?** Is there a matching entry, are freshness/validation valid, does `Vary` match, and are there security constraints?

```mermaid
flowchart TD
    R["Receive new GET"] --> M{"Stored response matching URL/method/Vary?"}
    M -- "No" --> U["MISS: call upstream hop"]
    U --> S{"New response permitted to store in this cache type?"}
    S -- "Yes" --> STORE["Store response + metadata"]
    S -- "No" --> DIRECT["Forward response to client only"]
    STORE --> RETURN["Return response"]
    DIRECT --> RETURN
    M -- "Yes" --> F{"Response fresh enough and no validation required?"}
    F -- "Yes" --> H["HIT: use stored representation"]
    F -- "No" --> V["Revalidate if validator / policy allows"]
    V --> X{"What did upstream return?"}
    X -- "304" --> Y["Use old body + update metadata"]
    X -- "New response" --> Z["Process new representation/status"]
```

**Permission to store does not mean permission to return immediately:** a response can be stored with `no-cache` yet must validate every time. A `private` response can be stored in the browser, yet **a shared cache must not treat it as a public HIT**. Even a public cacheable response must still match URI, method, variants, authorization/policy, and freshness.

### 2.1. An example of two requests with the same URL

**Public catalog**:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=300
Content-Type: application/json
Vary: Accept-Language
ETag: "catalog-vi-v12"

{"version":12,"items":[]}
```

When all other conditions permit caching:

- **Browser/private cache** uses `max-age=60` to evaluate freshness.
- **CDN/shared cache** uses `s-maxage=300` to evaluate freshness of the shared entry.
- If A and B both send `Accept-Language: vi`, the shared CDN can serve the same representation because this is public data.
- If B sends `Accept-Language: en`, the cached Vietnamese variant does not match by default due to `Vary`.

**User profile**:

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer <demo-token>

```

Response:

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=30
Content-Type: application/json

{"displayName":"Người dùng A"}
```

The browser cache can store the response if no other condition forbids it; a shared cache **must not store** a private response. Still, the browser must manage sign-out, account switching on one device, and how requests are matched. For truly sensitive data, **`no-store` is usually more appropriate than `private, max-age=30`**.

## 3. What do Cache-Control directives mean for each cache type?

### 3.1. Decision table

| Response directive | Browser/private cache | CDN/shared cache | Takeaway |
| --- | --- | --- | --- |
| `public` | May store/reuse if eligible | May store/reuse if eligible | Does not guarantee content is safe to expose publicly; issuer must judge correctly. |
| `private` | May store if not otherwise forbidden | **Must not store** private response | Does not replace TLS, auth, or clearing caches on logout. |
| `no-store` | Do not store response in HTTP cache | Do not store response in HTTP cache | Not a guarantee that all logs/local storage are wiped. |
| `no-cache` | May store, must validate before reuse | May store, must validate before reuse | “Must validate,” **not** “do not store.” |
| `max-age=60` | 60-second freshness per age calculation | Applies when no shared-specific directive takes precedence | Response age/`Age` can leave less than 60 remaining. |
| `s-maxage=300` | Does not set freshness for private cache | 300-second shared freshness when applicable | Can differ from browser TTL. |
| `must-revalidate` | Restricts using stale if validation fails | Same per applicable scope | Does not force validation of an entry **while fresh**. |
| `proxy-revalidate` | Does not apply to private cache | Restricts using stale in shared cache | Use with clear policy. |
| `immutable` | Hint that fresh representation does not change | Depends on support/policy | Commonly paired with content-hashed assets. |
| `stale-while-revalidate=30` | If supported and not forbidden by policy | If supported and not forbidden by policy | Allows bounded stale serving, not infinite. |

Several directives are extensions and are supported inconsistently across browsers/CDNs. **Do not just read a table and assume a specific CDN behaves identically**; verify your platform, configuration rules, and other HTTP conditions.

### 3.2. `private` is not `no-store`

This is the distinction most likely to cause incidents.

```http
Cache-Control: private, max-age=120
```

This means the response is not for shared caches, **yet a private cache is permitted to store it** if other conditions are met. A browser can reuse the representation while fresh without asking the origin.

```http
Cache-Control: no-store
```

This means a compliant HTTP cache must not store the response for reuse. This is the choice to consider for tokens, sensitive balances, or responses where retaining a copy even on the user's device is inappropriate.

**No directive automatically encrypts data, revokes access, or forces malicious software to obey it.** Browser history, applications writing their own files, logs, backups, and other tools sit outside the data-deletion guarantees of HTTP caching directives.

### 3.3. `no-cache` differs from `no-store`, regardless of private/shared

A response with:

```http
Cache-Control: private, no-cache
ETag: "profile-v5"
```

A private cache **may store** the body and ETag, yet must ask the server using the validator before using the stored representation. If the response is `304 Not Modified`, it uses the old body. A shared cache **still must not store it** because of `private`.

A response with:

```http
Cache-Control: no-store, max-age=3600
```

Do not interpret “fresh for one hour” to ignore `no-store`. Emitting conflicting directives is bad design; `no-store` prohibits storage in HTTP caches within its scope.

### 3.4. `public` does not make secret data safe

```http
Cache-Control: public, s-maxage=600
```

This may be appropriate for a public catalog. But if the body contains private orders, balances, emails, or bearer-token-dependent content, attaching `public` can allow shared caching under conditions the developer **did not intend**.

**Rule:** only use `public` when the representation **can genuinely be shared** across all matching requests per cache key, `Vary`, and authorization rules. Never add it solely to increase hit ratio.

### 3.5. `s-maxage` is not a mandatory TTL for browsers

```http
Cache-Control: public, max-age=30, s-maxage=600
```

A common choice: the browser keeps it fresh for around **30 seconds**, while the shared CDN can keep it fresh for **600 seconds**. When the browser needs a network request after 30 seconds, the CDN can still return a fresh HIT from its own entry without calling the origin. Both lifetimes are evaluated against **response age** at each cache, rather than simply “restarting the clock every time a party receives the body.”

### 3.6. Qualified `private` field names: know them to avoid mistakes

HTTP defines a `private="field-name"` form restricting **specific header fields** from being retained by a shared cache, with strict rules. However, **do not rely on this capability without verifying the cache implementation**, because support may be incomplete. In most APIs returning per-user data, a clearer and safer choice is `private` for the entire response or `no-store` depending on sensitivity.

## 4. Authentication and Cookie: never share responses by mistake

### 4.1. `Authorization` affects shared caching

A client calls:

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-user-a

```

HTTP caching places **special restrictions** on shared caches when a request carries `Authorization`. A cache must not arbitrarily reuse that stored response just because the method is GET and status is `200`; caching conditions, including response directives permitting shared caching in appropriate cases, must be satisfied.

- `Cache-Control: private` **prevents a shared cache from storing** the response.
- `Cache-Control: no-store` **prevents HTTP caches from storing** at both browser and CDN.
- `Cache-Control: public` or certain other response directives can permit shared caching per HTTP rules; use only when the representation is **truly permitted to be shared**.
- `Authorization` is not an **automatic and trustworthy** cache key partition or access-control mechanism in every CDN.
- A response allowed to be cached per protocol may still be unsafe to share per business rules or tenant boundaries.

Without a verified design, endpoints like `/v1/me`, `/v1/orders`, and `/account/balance` should avoid shared caching.

### 4.2. Cookie and Set-Cookie do not automatically dictate cache policy

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: session=demo-a

```

The response may vary by session. If a proxy caches by URL and ignores user identity, User B may see User A's dashboard.

**There is no universal HTTP rule saying “whenever Cookie is present, every cache automatically refuses to store” or “Cookie is automatically added to every cache key.”** Explicit `private`/`no-store`, proper CDN/reverse-proxy policy, and verification that data is not shared across users are required.

Similarly, `Set-Cookie` in a response **does not automatically** forbid every standard-compliant HTTP cache from storing. Some implementations avoid caching responses containing `Set-Cookie` by default, yet that is not a protocol security guarantee. For personalized HTML/JSON, mark the policy explicitly; do not trust vendor defaults alone.

### 4.3. `Vary: Cookie` does not replace authorization

A seemingly convenient idea is:

```http
Cache-Control: public, max-age=300
Vary: Cookie
```

On a personal page, this is **not a safe default measure**:

- Cookies can contain session tokens and create a huge number of hard-to-manage variants.
- Some proxies/CDNs have custom cache-key rules that do not behave as assumed from `Vary`.
- The response may also depend on auth headers, tenant identity, or other data.
- Authentication/authorization must be enforced properly, not based on cache header-string matching.

`Vary` helps select a matching representation in a cache **already permitted to store/reuse**; it does not turn personal content into public data.

### 4.4. Logout and account switching on the same browser

Suppose Browser A receives:

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=600
Content-Type: application/json

{"displayName":"User A"}
```

User A logs out, and User B uses the same browser profile. **`private` does not guarantee the browser deletes old data on logout.** You need to manage:

1. Sensitive data should use `no-store` when private caching is inappropriate.
2. SPA state, service worker Cache API, and local/session storage are separate layers that must be managed.
3. Test account switching, Back/Forward, reload, offline, and browser cache partitioning.
4. Do not rely on changing cookies to conclude User A's representation can no longer appear at any layer.

`Clear-Site-Data` or browser-specific storage-clearing mechanisms have their own scope and support; they are not a substitute for cache/access-control design.

### 4.5. A private cache is not a private data store

An API might emit `private` so the CDN does not store the response, while the application itself uses a wrong Redis key and leaks tenant data. HTTP response caching does not automatically protect **application caches**, logs, or object storage. Nor can `private` substitute for TLS, authentication, and authorization.

## 5. Cache key, Vary, and distinguishing representations

### 5.1. Do not look only at path

```text
GET https://api.example.com/catalog?page=1
GET https://api.example.com/catalog?page=2
```

Two requests can return different content. A cache must distinguish **method, target URI, and request headers named by `Vary`**, then verify applicable policy/credentials/partition. Never drop queries, hostnames, or request fields affecting the response just to boost hit ratio.

### 5.2. `Vary` serves content negotiation

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Language
Content-Language: vi
Content-Type: application/json

{"title":"Danh mục"}
```

An English request `Accept-Language: en` does not automatically get to use the vi copy.

| Request field | Variant to distinguish when used by origin |
| --- | --- |
| `Accept-Language` | Language content vi/en/fr |
| `Accept-Encoding` | gzip/br/identity |
| `Accept` | JSON/HTML/XML |
| Custom field per contract | Different representation; needs appropriate `Vary` and cache-key policy |

**`Vary: *` does not mean “cache every variant”**; it prevents selecting a stored response by matching specific fields under HTTP rules.

`Content-Encoding: gzip` compresses the response body. HTTP/2 HPACK and HTTP/3 QPACK compress **headers on the wire**, do not share the same meaning as content coding, and do not replace `Vary: Accept-Encoding`.

### 5.3. Multi-tenant shared caches need verified boundaries

In a SaaS where `GET /api/settings` varies by tenant, a shared cache keyed only by URL can cause Tenant A to receive B's config. Determine:

- Does the Tenant ID come from a validated token/certificate/host or a self-asserted header?
- Is there a valid business reason to share responses across tenants?
- If not, should you use a tenant-isolated application cache instead of a shared HTTP response cache?
- If yes, do keys, authentication, invalidation, and negative tests prove the boundary holds?

**Do not log or place raw bearer tokens arbitrarily into cache keys or logs**, and do not treat a request header string as a verified security identity.

## 6. Freshness, Age, and conditional requests across layers

### 6.1. Two different freshness lifetimes do not mean two different representations

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v12"
Content-Type: application/json

{"version":12}
```

The browser evaluates freshness per `max-age=60`, and the shared cache per `s-maxage=300`, when eligible. If the CDN returns a response already bearing:

```http
Age: 90
```

the browser must not treat it as a brand-new representation starting a 60-second TTL. `Age`, `Date`, and transfer/residence time participate in computing **current age**. `Age` is not database query duration and is not absolute proof of a cache HIT.

### 6.2. Browser stale while CDN still fresh

```mermaid
sequenceDiagram
    participant B as Browser / private cache
    participant E as CDN / shared cache
    participant O as Origin
    B->>E: GET /catalog + If-None-Match: "catalog-v12"
    E->>E: Stored representation still fresh enough per shared policy
    E-->>B: 304 Not Modified when condition matches
    B->>B: Use old body + new metadata
    Note over E,O: Origin request not necessarily needed this time
```

The CDN can answer a conditional GET from its stored response when eligible. When the CDN is also stale, it can forward validation to the origin. **Do not assume the origin ran solely because the browser sent `If-None-Match`.**

### 6.3. `304` is validation, with no body

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v12"

```

Response if the representation still matches:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v12"
Cache-Control: public, max-age=60, s-maxage=300
Date: Sun, 29 Nov 2026 09:01:00 GMT

```

`304` **carries no content**; the cache must hold the corresponding stored body and update metadata per rules. A CDN receiving `304` from the origin can return `200` with the cached body to a browser **that has no prior representation**. Statuses at two different hops belong to two different HTTP exchanges.

`Last-Modified`/`If-Modified-Since` also support revalidation. `ETag` has strong (e.g., `"v12"`) and weak (e.g., `W/"v12"`) semantics; conditional comparisons must follow the standard. Never use a weak ETag as proof of byte identity in Range/resume use cases.

### 6.4. Request `no-cache` differs from response `no-cache`

- **Response `Cache-Control: private, no-cache`:** private cache may keep the body yet **must validate before reuse**; shared cache does not store because of `private`.
- **Request `Cache-Control: no-cache`:** client tells caches not to use a stored response without successful validation for that request, **not a purge command** for all stored entries.
- **Request `Cache-Control: max-age=0`:** interacts with stored response age; do not treat it as always identical to `no-cache` in every implementation detail.

### 6.5. Invalidation does not automatically propagate from CDN to browser

A CDN purges an entry when the origin changes, yet a browser may still have a fresh private entry. If the URL stays the same and `max-age=31536000` was emitted for an immutable static asset, purging the CDN **does not force every browser to re-fetch**. For immutable assets, **URL versioning/content hashing** is the right update strategy.

## 7. Practical policies by endpoint group

No single cache header fits an entire system. Start by asking: **Who is allowed to see the representation? How often does content change? What happens if a client uses an old copy?**

### 7.1. Static asset with content-hashed URL

```http
GET /assets/app.9f3c21.js HTTP/1.1
Host: static.example.com

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=31536000, immutable
ETag: "app-9f3c21"
Vary: Accept-Encoding

...JavaScript bytes...
```

**Reason:** the file is built with a content hash; changing bytes produces a **new URL**. Both browser and CDN can reuse it long-term without asking the origin. `immutable` support varies across clients; ensure the app never alters the body at an old URL.

Never set `max-age=31536000` on a constant path `/app.js` if deployments frequently overwrite content at that path without valid invalidation/versioning.

### 7.2. Public catalog: short browser, longer CDN

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=300
Vary: Accept-Language, Accept-Encoding
ETag: "catalog-vi-v42"
Content-Type: application/json

{"version":42,"items":[]}
```

Provided the response is cacheable and the caches support it:

- The browser can consider it fresh for up to ~30 seconds per current age.
- The shared CDN can consider it fresh for up to ~300 seconds.
- Once the browser is no longer fresh, a new network request can be answered by the CDN from its **still-fresh** entry.
- `Vary` separates language and content coding when the server actually selects by those fields.
- `ETag` helps conditional requests avoid transferring the body if the representation has not changed.

**Trade-off:** catalog content can change at the origin before caches expire freshness; users will continue seeing the old copy within policy bounds. If final pricing must be exact at checkout, the server must re-verify prices during the business operation, **never treating a cached catalog as payment truth**.

### 7.3. Low-sensitivity user profile: private cache per contract

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=30
Content-Type: application/json
ETag: "profile-v15"

{"displayName":"User A"}
```

This option can be reasonable for private yet low-sensitivity data, provided the app **controls** account switching/logout/local state. The shared CDN must not store private responses. The browser can keep the response fresh to reduce network requests.

If the app needs the latest copy immediately after a user edits their own name, invalidation/versioning/revalidation or a client-state update mechanism is required. **`private` does not guarantee read-your-writes.**

### 7.4. Balances, payment info, or tokens: no-store

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"balance":"105000","currency":"VND"}
```

When sensitivity is high or exact fresh data is required, prevent browser/shared HTTP caches from storing the response. HTTPS, authentication, authorization, logging hygiene, and application storage protections are still required. **Do not treat `no-store` as a guarantee that data never appears in logs or runtime memory.**

### 7.5. Login/logout pages and responses with session cookies

A login endpoint may set a session cookie via `Set-Cookie`. That does not mean a shared cache automatically forbids storing the entire response; a safe policy should be declared explicitly, for example:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Set-Cookie: session=<demo>; HttpOnly; Secure; SameSite=Lax
Content-Type: application/json

{"authenticated":true}
```

The placeholder in `Set-Cookie` is illustrative only. Never put real tokens in docs or logs. CSRF protection is needed when using cookies per web model, and cache headers never replace session security mechanisms.

### 7.6. Public HTML shell + private data APIs

A useful architecture: HTML/CSS/JS shell is public/immutable content, while `GET /api/me` and `GET /api/orders` are private/no-store. This lets the CDN cache **shared resources** without storing personal info.

**Condition:** the HTML shell truly contains no personal info, per-tenant feature flags, or auth data uncontrolled by the cache key. If server-side rendering injects the username directly into HTML, the shell is no longer public in that sense.

### 7.7. Quick selection table

| Resource | Reference policy | Browser | Shared CDN | Prerequisites |
| --- | --- | --- | --- | --- |
| Hashed URL asset | `public, max-age=31536000, immutable` | Long store | Long store | URL changes when bytes change |
| Public catalog | `public, max-age=30, s-maxage=300` | Short fresh | Longer fresh | No per-user data; proper `Vary` |
| Low-sensitivity profile | `private, max-age=30` | May store | Do not store | Account switch/logout controlled |
| Profile requiring revalidation | `private, no-cache` + validator | May store, must validate | Do not store | Correct validator; data not overly sensitive |
| Balances/credentials | `no-store` | No HTTP-cache | No HTTP-cache | TLS/auth still mandatory |
| Login/session exchange | `no-store` | No HTTP-cache | No HTTP-cache | Do not emit public response containing personal cookies |
| Per-user job status | `no-store` or `private, no-cache` | Per contract | Do not store if private | Do not let stale look like “job finished” |
| Long-lived public redirect | Deliberate freshness | May store | May store | Verified target, rollback plan |

These are **design patterns**, not mandatory rules for every API. Before adopting, review sensitivity, consistency SLA, and actual intermediary configuration.

## 8. Performance benefits at the right hop: private HIT vs. shared HIT

### 8.1. What does a private cache HIT eliminate?

Suppose the browser already stored fresh CSS. When another page references that CSS, the browser can use the file from disk/memory:

```mermaid
sequenceDiagram
    participant U as Browser / User
    participant E as CDN edge
    participant O as Origin
    U->>U: Lookup private HTTP cache
    U->>U: Fresh HIT, use stored CSS
    Note over U,E: Potentially zero new network HTTP request
    Note over E,O: No upstream request for this use
```

The browser still has to parse CSS and render UI, yet it can avoid a network round trip, TLS connection acquisition, and downloading bytes for this resource. If the response is `no-cache` or stale, it may still need to send a conditional request.

### 8.2. What does a shared cache HIT eliminate?

```mermaid
sequenceDiagram
    participant U as Browser / User
    participant E as CDN edge
    participant O as Origin
    U->>E: GET /assets/logo.svg
    E->>E: Shared fresh HIT
    E-->>U: 200 OK + stored content
    Note over E,O: No new origin request
```

The client still pays **client–CDN network** and must receive the body (barring another local/browser cache). The CDN helps reduce origin RTT, origin request rate, DB/serialization work where applicable, and upstream egress.

### 8.3. Two-tier cache quantitative model

Suppose there are **10,000 GET requests for a public resource** in an interval:

- Browser/private caches satisfy **80%** right on the device.
- Of the **2,000 requests still sent to the CDN**, the CDN shared cache satisfies **75%** from fresh entries.
- The rest must call the origin (ignoring retries/prefetch/revalidation for illustration).

```text
Total resource needs:          10,000
Browser HIT (80%):              8,000
Requests to CDN:                2,000
CDN HIT (75% of 2,000):         1,500
Requests to origin:               500

Origin request ratio ≈ 500 / 10,000 = 5%
```

In this model, private caching avoids 8,000 client–CDN requests; shared caching avoids another 1,500 CDN–origin requests. **If the endpoint holds private data that the CDN cannot cache**, the CDN HIT ratio in this model must be **0 for that response type**; you cannot apply 75% as for public resources.

These figures are **assumptions to separate cache roles**, not empirical benchmarks. Revalidation, background refresh, CDN request collapsing, redirects, retries, and eviction can alter actual origin load.

### 8.4. Request hit ratio and byte hit ratio

900 2 KB icons all HIT, yet 100 20 MB reports all MISS:

- Request hit ratio: 900/1,000 = **90%**.
- Origin bytes still come overwhelmingly from the 100 large reports.
- A shared HIT of a 100 MB file still has **100 MB of client–edge transfer**, only avoiding 100 MB upstream.

Measure **request HIT, byte HIT, origin request/byte offload, and TTFB/total latency p50/p95/p99**, broken down by path, user geography, and cache tier. A cache can improve p50 while p99 stays slow if the tail consists of cache MISSes or large downloads.

### 8.5. Caching has overhead and consistency risks

Caching is not always faster:

- A MISS still incurs lookup/routing/buffering at the proxy.
- Stale revalidation still has an upstream RTT.
- A cache with an overly broad `Vary` can have a low hit ratio.
- Entries can be evicted due to capacity even while TTL remains.
- A proxy can slow responses due to compression/disk I/O.
- Stale content can violate business requirements even while lowering TTFB.

**Cache success = reducing repeated work within the limits of data allowed to be shared, not chasing hit ratio at all costs.**

## 9. Stale, invalidation, and cache ownership

### 9.1. Invalidating shared cache is not invalidating private cache

An operator calls the CDN's purge API after a deploy. The CDN edge deletes its entry, yet users' browsers still hold a private response with `max-age=600`. As long as the browser sends no network request, the CDN purge has no immediate effect on the browser's stored copy.

Options:

- **Versioned URL/content hash** for immutable assets.
- **Short TTL** for dynamic responses.
- **ETag/Last-Modified** and revalidation.
- **Purge** for shared CDN/proxy when needed and supported.
- **Client-state invalidation** for SPA/data fetching layers when the user mutates data.

Each strategy acts on one **cache type and one scope**. Never promise “purging the CDN makes every client see the new version right away.”

### 9.2. Stale-while-revalidate and stale-if-error

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

A supporting cache can serve stale within the permitted window while revalidating in the background, if not forbidden by other directives/policies. `stale-if-error` can permit stale responses on upstream errors within declared limits.

**Do not use stale policies for sensitive resources or transaction statuses requiring accuracy** if that conflicts with the business contract. With shared caches, evaluate the security of old content; with private caches, evaluate logout/account switching.

### 9.3. Cache stampede and cache tiering

A hot public catalog expires its TTL and thousands of clients request it together. A shared CDN can apply request collapsing/refresh locking or `stale-while-revalidate` to curb the upstream burst. Yet if many browser caches expire freshness simultaneously, the CDN still has to serve many client requests even if it only calls the origin once.

Mitigations:

- Request collapsing/coalescing for the same cache key.
- TTL jitter for different keys per platform capability.
- Background refresh/prefetch when contract and resources permit.
- Rate limits/bulkheads at the origin for MISS bursts.
- Monitoring revalidation rate and origin requests around expiry.

### 9.4. Distributed caches across multiple regions

A purge may be replicated to multiple CDN edges without completing instantaneously everywhere. If data requires strong synchronization, a distributed shared cache system with asynchronous TTL/purge should not be the sole source of truth. Business consistency rules, operation/version IDs, and verification on writes are required.

## 10. Security risks of private and shared caching

### 10.1. Shared-cache leak: User B sees User A's data

A gateway/CDN is configured to cache every HTTP `200` by URL. User A calls:

```text
GET /v1/me + Authorization: Bearer demo-a
→ 200 {"user":"A","email":"a@example.test"}
```

User B calls the same URL, and the CDN returns A's stored response. This is a **data leak**, even though the HTTP status is `200` and TTFB is very low.

Measures:

1. Origin emits `private` or `no-store` appropriately for per-user responses.
2. CDN respects directives and **has no dangerous cache-everything overrides**.
3. Enforce authentication/authorization; do not assume the response key automatically includes user identity.
4. Test two different users/tenants on the same URL and inspect responses, cache status, and logs.
5. Have a runbook to disable the cached route, purge, and investigate blast radius when misconfigured.

### 10.2. Cache poisoning and cache deception

**Cache poisoning** happens when a stored response is influenced by an input that cache key/validation fails to distinguish properly, causing subsequent requests to receive wrong content. For instance, the app generates absolute URLs from an untrusted `X-Forwarded-Host` while the proxy caches by a different host. Validate authority, only trust forwarded headers from trusted proxies, and align cache keys with representations.

**Cache deception** can occur when a CDN treats a URL ending in `.css` as static/public, yet that application route actually returns personalized HTML/JSON. Never use file extensions or simple path regexes in place of understanding **content type and access rights**.

### 10.3. Browser private cache still has risks

A private HTTP cache is not “an encrypted vault readable only by the logged-in user.” On shared devices, data can remain in the browser profile or other storage after logout. When avoiding storage of sensitive data, use `no-store`, manage app state, and test the **A → logout → B**, Back/Forward, and offline flows.

`private` and `no-store` also do not replace HTTPS, authentication, authorization, logging restrictions, or keeping secrets out of analytics/crash reports.

### 10.4. Security boundary table

| Mechanism | What it protects | What it does not protect by itself |
| --- | --- | --- |
| HTTPS/TLS | Bytes on the connection are protected | A cache already permitted to read HTTP issuing the wrong response |
| Authentication | Who is calling | Cache key and stored data matching the user |
| Authorization | Who is allowed to read the resource | Caches outside the app enforcing permissions |
| `private` | Prevents shared HTTP caches from storing the response | Browser deleting entries after logout |
| `no-store` | Prevents HTTP caches from storing responses per semantics | Logs, app state, OS storage outside HTTP cache |
| `Vary` | Selects the right variant by request fields | Identity or access-control proof |
| CDN Purge | Removes entries within CDN scope | Every browser local cache automatically clearing |

## 11. HTTP method, status, and version do not erase private/shared boundaries

### 11.1. GET/HEAD vs. mutation methods

- **GET** is the most common case for storing cached responses.
- **HEAD** can update metadata for a stored response per rules.
- **POST** is not automatically cacheable like GET in every case; caching POST requires explicit HTTP conditions.
- **PUT/DELETE** can invalidate related cached responses when traversing a cache per semantics; never use a stored GET to pretend a mutation succeeded.
- **PATCH** does not become GET merely because the server returns `200`.

Check **method, status, cache directives, request credentials, and policy**. Do not enable shared caching across an entire API based on status `200`.

### 11.2. Easily misunderstood statuses

| Status | Point to note |
| --- | --- |
| `200 OK` | Can come from origin, browser, or CDN; does not prove HIT. |
| `204 No Content` | Has no response content; caching semantics depend on conditions. |
| `206 Partial Content` | Range caching must ensure `Content-Range` and validators match, without mixing versions. |
| `301`/`308` | Redirects can be cached per policy, causing stale redirects if the target changes. |
| `304 Not Modified` | Revalidation result with no new body; can update metadata. |
| `404 Not Found` | Can be negatively cached; newly created resources may still see old 404s. |
| `401`/`403` | Auth/permission-related responses; avoid uncontrolled shared caching. |
| `5xx` | Do not cache arbitrarily; `stale-if-error` only when policy/support allows. |

### 11.3. HTTP/1.1, HTTP/2, and HTTP/3 preserve meaning

HTTP/1.1 sends text headers, HTTP/2 sends HEADERS/DATA over TCP/TLS, HTTP/3 sends over QUIC streams on UDP. **`private` still forbids shared cache storage**, `s-maxage` still targets shared caches, `304` still carries no body. A CDN can speak HTTP/3 to the browser and HTTP/2 to the origin; cache lookup/response eligibility does not change just because ALPN differs.

**Connection reuse differs from response reuse:** two GETs on the same h2 connection can still hit the origin twice; a browser local HIT might create zero network h2/h3 streams.

### 11.4. Content negotiation and redirects

If the origin selects responses by `Accept-Language`, `Accept`, or `Accept-Encoding`, `Vary` helps the cache distinguish variants. `Content-Encoding: gzip` compresses the body, unlike HTTP/2 HPACK or HTTP/3 QPACK compressing headers.

A `308 + Location` can be cached, yet following `Location` is a **new request** to the target URL. The target's domain/credentials/cache policy must be evaluated separately; a stale cached redirect can linger after the origin updates routes.

## 12. Observing and diagnosing the right cache tier

### 12.1. Signals in the response

| Signal | Valid interpretation | What must not be concluded |
| --- | --- | --- |
| DevTools “memory/disk cache” | Browser likely used local stored response | CDN HIT on that request |
| `Cache-Control: private` | Shared HTTP cache must not store response | Browser definitely cached it |
| `Cache-Control: public` | Shared caching may be valid when eligible | Data is definitely safe to share |
| `Age: 45` | Response has an estimated age | DB query took 45 ms or cache HIT is proven |
| `Cache-Status` | A cache may report hit/forward/ttl if implemented | Every proxy reports uniformly |
| `Via` | Forwarding trace through certain HTTP proxies | Certain shared cache HIT |
| `X-Cache: HIT` | Vendor reports status per its own rules | Standard/identical header across all providers |
| `304` | Conditional validation | Browser/CDN automatically persisted the body this time |
| GET absent from origin logs | Possibly browser or CDN HIT | Cannot be WAF block/other route/log sampling |

`Cache-Status` is a structured header for cache diagnostics when implemented; vendor headers like `CF-Cache-Status` or `X-Cache` should not be assumed to be a universal standard with identical content.

### 12.2. Symptom table

| Symptom | Causes to consider | What to check |
| --- | --- | --- |
| Browser has no local HIT | `no-store`, `no-cache`, hard reload, eviction, Disable cache | DevTools request/response headers |
| CDN always MISSes | `private`, credentials, policy, `Set-Cookie` vendor defaults, too many variants | CDN cache rule logs, `Cache-Control`, `Vary` |
| Public GET returns wrong language | Missing `Vary: Accept-Language` or bad custom key | Request headers and CDN key |
| Browser logged out yet still shows profile | Local HTTP/application cache or bfcache state | Logout flow, `no-store`, client state |
| Different user gets same private response | Shared cache leak or app cache tenant bug | Disable cached route, compare across identities |
| Origin changed yet old body served | TTL, cached redirect, slow purge, unchanged validator | ETag/Age/Date, CDN and browser state |
| High p99 despite many CDN HITs | MISS spikes, large files, cache stampede | Group by HIT/MISS and bytes |
| `304` response fails JSON parser | Client reading body from `304` instead of stored representation | Conditional flow |

### 12.3. Do not measure only one hit ratio

A good report separates **local browser hit ratio**, **CDN hit ratio over requests reaching CDN**, **origin request offload**, **byte hit ratio**, p50/p95/p99 latency, and upstream revalidations. For a private `no-store` endpoint, **0 shared HITs is the correct behavior**, not an optimization failure.

## 13. Hands-on with curl and Browser DevTools

The following checks help **read caching policy and observe cache traces**. Ordinary `curl` **does not persist an HTTP response cache across runs**: a `304` from manually sending `If-None-Match` is not proof of a CDN or browser HIT.

### 13.1. Reading public headers

**Linux/macOS:**

```bash
curl -i https://example.com/
curl -I https://example.com/
curl -sS -o /dev/null \
  -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -i "https://example.com/"
curl.exe -I "https://example.com/"
curl.exe -sS -o NUL -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' "https://example.com/"
```

`-I` makes a **HEAD request**, not a GET with hidden body. `example.com` is a documentation domain and may not emit the cache headers you expect; use endpoints you are authorized to test. Look for `Cache-Control`, `ETag`, `Age`, `Vary`, `Cache-Status`, and `Via` if present.

### 13.2. Revalidation is not purge

```bash
# Once you know the actual ETag of an authorized test endpoint
curl -i -H 'If-None-Match: "catalog-vi-v1"' \
  http://127.0.0.1:8092/catalog

# Request no-cache asks for validation before using a stored response
curl -i -H 'Cache-Control: no-cache' \
  http://127.0.0.1:8092/catalog
```

If `304` returns, the server is confirming the conditional request. `304` carries no content; a compliant caching client reuses the previous stored body. Request `Cache-Control: no-cache` **does not permanently delete entries from the CDN** and does not guarantee the client itself sees `304`.

### 13.3. Distinguishing browser and CDN

In Browser DevTools → Network:

1. Uncheck **Disable cache** to observe normal browser caching.
2. Load a public asset the first time; record status/headers/transfer bytes/timing.
3. Visit again while fresh; check “from memory cache” or “from disk cache” per browser UI.
4. Inspect a case where the browser still sends a request while the CDN reports `Cache-Status` or vendor HIT metadata.
5. Compare `private` and `no-store` endpoints; never use real sensitive accounts/data when recording or sharing logs.
6. Check reload, hard reload, cache partitioning/service worker, and connection reuse so all latency reduction is not wrongly credited to HTTP caching.

**No single header proves every cache hop HIT.** Origin access logs, CDN hit/miss logs, and browser Network diagnostics must be read at each position.

## 14. Java Lab: origin emitting public, private, and no-store

The lab creates a **localhost HTTP server**, with no CDN/cache proxy. It illustrates an origin sending three policies for three endpoints, plus `ETag/304` for the public response.

- `GET /catalog`: `public, max-age=60, s-maxage=300`, `Vary: Accept-Language`, and ETag.
- `GET /profile`: demo data per `Authorization: Bearer lab-a` or `lab-b` header, `private, max-age=30`, `Vary: Authorization`.
- `GET /wallet`: sensitive simulated data, `no-store`.

**Warning:** the Bearer header in the lab is a **simulated identity, not secure authentication**. The server has no TLS, database, rate limits, or production auth. Only bind `127.0.0.1` and do not use real data.

### 14.1. Create `PrivateSharedCacheLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;

public class PrivateSharedCacheLab {
    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8092), 0);
        server.createContext("/", PrivateSharedCacheLab::handle);
        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Lab: http://127.0.0.1:8092");
    }

    static void handle(HttpExchange x) throws IOException {
        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set("Cache-Control", "no-store");
                send(x, 405, "{\"error\":\"use_get\"}");
                return;
            }
            String path = x.getRequestURI().getPath();
            switch (path) {
                case "/catalog": catalog(x); break;
                case "/profile": user(x, false); break;
                case "/wallet": user(x, true); break;
                default:
                    x.getResponseHeaders().set("Cache-Control", "no-store");
                    send(x, 404, "{\"error\":\"not_found\"}");
            }
        } finally {
            x.close();
        }
    }

    static void catalog(HttpExchange x) throws IOException {
        String accept = x.getRequestHeaders()
                .getFirst("Accept-Language");
        boolean vi = accept != null
                && accept.toLowerCase().startsWith("vi");
        String etag = vi
                ? "\"catalog-vi-v1\"" : "\"catalog-en-v1\"";
        String body = vi
                ? "{\"title\":\"Danh muc\",\"items\":[]}"
                : "{\"title\":\"Catalog\",\"items\":[]}";

        x.getResponseHeaders().set(
                "Cache-Control", "public, max-age=60, s-maxage=300");
        x.getResponseHeaders().set("Vary", "Accept-Language");
        x.getResponseHeaders().set("ETag", etag);

        String condition = x.getRequestHeaders()
                .getFirst("If-None-Match");
        if (etag.equals(condition)) {
            // Simulates a single validator; not a full RFC parser.
            x.sendResponseHeaders(304, -1);
            return;
        }
        send(x, 200, body);
    }

    static void user(HttpExchange x, boolean sensitive)
            throws IOException {
        String auth = x.getRequestHeaders()
                .getFirst("Authorization");
        String identity;
        if ("Bearer lab-a".equals(auth)) identity = "A";
        else if ("Bearer lab-b".equals(auth)) identity = "B";
        else {
            x.getResponseHeaders().set("Cache-Control", "no-store");
            send(x, 401, "{\"error\":\"demo_auth_required\"}");
            return;
        }

        if (sensitive) {
            x.getResponseHeaders().set("Cache-Control", "no-store");
            send(x, 200,
                    "{\"user\":\"" + identity + "\",\"balance\":\"100\"}");
        } else {
            x.getResponseHeaders().set(
                    "Cache-Control", "private, max-age=30");
            x.getResponseHeaders().set("Vary", "Authorization");
            send(x, 200,
                    "{\"user\":\"" + identity + "\",\"name\":\"Demo "
                            + identity + "\"}");
        }
    }

    static void send(HttpExchange x, int code, String json)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.sendResponseHeaders(code, bytes.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(bytes);
        }
    }
}
```

Run with JDK 11+:

```bash
javac PrivateSharedCacheLab.java
java PrivateSharedCacheLab
```

If a modular environment requires it, add `--add-modules jdk.httpserver` when compiling/running. If port 8092 is busy, change it in the code and test URLs.

### 14.2. Checking response policies

**Linux/macOS:**

```bash
curl -i -H 'Accept-Language: vi' \
  http://127.0.0.1:8092/catalog

curl -i -H 'Authorization: Bearer lab-a' \
  http://127.0.0.1:8092/profile

curl -i -H 'Authorization: Bearer lab-b' \
  http://127.0.0.1:8092/profile

curl -i -H 'Authorization: Bearer lab-a' \
  http://127.0.0.1:8092/wallet
```

**Windows PowerShell:**

```powershell
curl.exe -i -H "Accept-Language: vi" "http://127.0.0.1:8092/catalog"
curl.exe -i -H "Authorization: Bearer lab-a" "http://127.0.0.1:8092/profile"
curl.exe -i -H "Authorization: Bearer lab-b" "http://127.0.0.1:8092/profile"
curl.exe -i -H "Authorization: Bearer lab-a" "http://127.0.0.1:8092/wallet"
```

| Test | Response headers | Meaning |
| --- | --- | --- |
| `/catalog` | `public, max-age=60, s-maxage=300` | Can be stored in private/shared if eligible |
| `/profile` user A | `private, max-age=30` | Must not be stored in shared; simulated body A |
| `/profile` user B | `private, max-age=30` | Must not be stored in shared; simulated body B |
| `/wallet` | `no-store` | HTTP caches must not store |
| Missing demo bearer | `401` + `no-store` | Do not treat error as public cacheable copy |

**Note:** All requests in the table **go straight to the lab origin**. Headers merely express policy; there is no shared HIT in the lab. Never use `Vary: Authorization` as an excuse to enable public caching for real profiles.

### 14.3. Public ETag and `304` response

```bash
curl -i -H 'Accept-Language: vi' \
  -H 'If-None-Match: "catalog-vi-v1"' \
  http://127.0.0.1:8092/catalog
```

The server returns `304` with no body when the ETag matches. If sending `Accept-Language: en` with the vi ETag, the lab server returns `200` with the en variant. Comparing a single exact ETag is for learning only; a production parser needs validator lists, weak matching, wildcard `*`, conditional precedence, and other HTTP rules.

**To observe an actual CDN/shared HIT**, place a proper caching proxy in front of the lab and inspect that proxy's metrics/config. Do not conclude `curl` cached anything when the server only handled a conditional GET.

## 15. Case studies: what happens when using the wrong cache type?

### 15.1. Catalog HIT at CDN, no origin request

Browser A has no stored response for `GET /catalog`. The CDN has a fresh public response and returns `200` right away.

**Analysis:** This can be a **shared HIT**, not a browser local HIT. The browser still sends an HTTP request and receives content over the network; the origin avoids that exchange. Check edge cache status/logs if you need to prove no upstream request occurred.

### 15.2. `/v1/me` served to the wrong person

A caching proxy has a rule ignoring `private` responses and caching by path. Client B receives User A's info from a shared stored response.

**Analysis:** This is a severe cache policy/implementation bug. Disable shared caching on the route, purge, investigate impact, review auth, and add two-identity regression tests. **`private` must never be overridden just to get a high hit ratio.**

### 15.3. Profile page with `private` still appears after logout

User A uses a browser profile and stores a `private, max-age=600` response. After logout, the app fails to clear local state, and User B may see A's name when navigating back.

**Analysis:** `private` means do not store in a shared cache, **not a guarantee the browser deletes content upon logout**. Use `no-store` for sensitive information, manage browser state, and test logout/Back/Forward/account switching.

### 15.4. CDN gets no HIT even though origin emits `public`

Origin returns `Cache-Control: public, max-age=60`, yet the CDN continually MISSes. The response also carries `Set-Cookie`, and the CDN configuration defaults to not caching responses bearing that field.

**Analysis:** Some implementations block by their own policy, even though `Set-Cookie` does not forbid caching by default in HTTP semantics. Check vendor rules, authentication, `Vary`, cache key, status, and request directives. **Do not delete `Set-Cookie` arbitrarily** if it serves a necessary security/session function.

### 15.5. Using `Vary: Cookie` to shared-cache a private page

A team boosts HITs with `Cache-Control: public, Vary: Cookie` for a dashboard. Some proxies apply keys differently or lose variants; data leak risk remains.

**Analysis:** `Vary` is matching metadata, **not an authorization policy**. Auth-gated pages should avoid shared caching unless a full isolation design is proven and tested.

### 15.6. Browser loses freshness while CDN remains fresh

Origin emits `max-age=30, s-maxage=300`. After 90 seconds, the browser must go to the network or revalidate, yet the CDN still has an entry fresh enough under shared policy.

**Analysis:** No contradiction. Browser/private and CDN/shared have different freshness directives. `Age` and `Date` must be considered; the CDN can handle conditional requests if eligible without calling the origin.

### 15.7. Origin returns `304`, client receives `200`

A stale CDN sends `If-None-Match` to the origin; origin confirms `304`. The CDN uses its stored representation and returns `200` with a body to a browser lacking an old copy.

**Analysis:** `304` upstream and `200` downstream are **two different HTTP exchanges**. Do not parse JSON from a `304` body because the response has no content.

### 15.8. Newly created resource still returns `404`

A URL `/reports/42` did not exist at the first GET; the shared cache stores `404` per policy. After a job creates the file, the CDN keeps returning the cached `404` during freshness.

**Analysis:** Negative caching may suit certain URLs, yet causes stale “does not exist” when a resource is being generated. Use a status resource, appropriate cache policy/TTL for the creation phase, and invalidation once the file is ready.

### 15.9. CDN purged yet browser did not update the logo image

A logo had `public, max-age=31536000` at URL `/logo.png`, and its bytes were replaced without changing the URL. The CDN was purged, yet the browser still has a fresh private entry.

**Analysis:** CDN purging does not force browsers' local caches to re-download. Use URL versioning/content hashing like `/logo.a83c.png`, or avoid emitting long immutable TTLs for URLs whose content changes.

### 15.10. Cache reduces TTFB yet a file still takes minutes

CDN HIT on a 500 MB file; client TTFB is 25 ms, yet the mobile network downloads slowly.

**Analysis:** A shared HIT eliminates origin RTT/egress, yet **does not avoid client–CDN bytes**. Measure response size, throughput, and total time; consider Range requests/resume with proper `206`/`Content-Range`/validators instead of only tuning cache HITs.

## 16. Self-check questions

### Q1. Does `private` mean the response must not be stored in any cache?

**False.** Shared caches must not store private responses, yet a private cache like a browser **may** store it if otherwise eligible. `no-store` is what instructs HTTP caches not to store.

### Q2. Does `public` mean the content has been verified free of private information?

**False.** It is a cache directive about shared caching eligibility; the response issuer must ensure correct scope and authorization. Wrong `public` can cause data leaks.

### Q3. Does `max-age=30, s-maxage=300` mean 30 seconds at CDN and 300 seconds at browser?

**False.** `max-age` applies to private caches; `s-maxage` governs freshness of **shared caches** when applicable. This example usually means 30 seconds browser, 300 seconds CDN by current age.

### Q4. Is `Cache-Control: no-cache` synonymous with `no-store`?

**False.** `no-cache` allows storage but requires revalidation before reuse; `no-store` forbids HTTP caches from storing.

### Q5. Does `private` guarantee the browser deletes account JSON on logout?

**False.** Browser cache, SPA state, service workers, and bfcache have their own lifecycles. Appropriate data storage policies and logout handling are required.

### Q6. If a response has `Set-Cookie`, will every CDN definitely refuse to store it?

**False.** HTTP has no absolute blanket prohibition solely for `Set-Cookie`. Vendor defaults may avoid caching; check actual policy and protect per-user content.

### Q7. Is adding `Vary: Authorization` alone enough to shared-cache every profile?

**False.** `Vary` supports variant matching; it does not enforce identity/authorization or handle sensitive data across all contexts.

### Q8. Is `Authorization` treated like an ordinary request header by HTTP caching?

**Not entirely.** Shared caching of exchanges carrying `Authorization` is specially restricted and requires appropriate conditions/response directives; caching by URL must not be opened automatically.

### Q9. Do both browser local HIT and CDN shared HIT avoid network requests?

**False.** A browser HIT may make no network HTTP request, whereas a CDN HIT still involves client–CDN HTTP traffic while usually skipping the origin hop.

### Q10. If the browser's `max-age` expires while the CDN is still within `s-maxage`, must the client call the origin?

**Not necessarily.** The CDN can return a fresh response or handle an appropriate conditional GET without calling the origin.

### Q11. Does `304 Not Modified` contain the new JSON representation?

**False.** `304` has no response content. The cache uses its old stored body after successful validation.

### Q12. Does `Age: 90` mean the client's request took 90 ms?

**False.** `Age` is in seconds, expressing the cache's estimated response age, not latency.

### Q13. Can `?page=2` be dropped from the cache key to increase HITs?

**No**, if the query affects the representation. A cache key missing variants returns wrong data.

### Q14. Does `HTTP/3` automatically make shared caches safer than HTTP/1.1?

**No.** HTTP/3 differs in transport/framing; cache eligibility, authorization, and `private`/`public` remain HTTP semantics and policy.

### Q15. Do HTTP `200` and a fast TTFB prove a CDN HIT?

**No.** It could be a fast origin, connection reuse, browser cache, or CDN HIT. Telemetry at the exact tier is required.

### Q16. With an 80% browser HIT rate and 75% CDN HIT rate on the remainder, does the origin receive 25% of total traffic?

**False under that model.** 20% reach the CDN, and 25% of those MISS, so the origin receives about `0.20 × 0.25 = 0.05`, or **5%** of total traffic, ignoring other accesses like revalidations/prefetch/retries.

### Q17. Does `no-store` replace TLS, authentication, and authorization?

**No.** It only instructs HTTP caches not to store the response. Network, permissions, and other storage must be protected separately.

### Q18. Does purging the CDN force browsers to delete their local fresh cache?

**No.** Each cache tier has its own lifecycle. Immutable assets should use content hashes/versioned URLs.

## 17. Private/shared caching design checklist

### 17.1. Before emitting a response

1. **Audience:** is the response public for all users or scoped to an identity/tenant/session?
2. **Sensitivity:** which data must not sit in the browser HTTP cache? Is `no-store` needed?
3. **Cache tier:** browser/private, CDN/shared, service worker, or application data cache?
4. **Method/status:** do GET/HEAD/response status have appropriate cache semantics?
5. **Directives:** are `public`, `private`, `no-cache`, `no-store`, `max-age`, `s-maxage` chosen properly?
6. **Credentials:** does the request have `Authorization`/`Cookie`; does the response have `Set-Cookie` or private data?
7. **Cache key/Vary:** have method, URI/query, language, encoding, auth/tenant scope, and custom CDN rules been evaluated?
8. **Freshness:** how long is stale acceptable for each data type?
9. **Validators:** do ETag/Last-Modified update properly when the representation changes?
10. **Invalidation:** browser, CDN, regions, versioned asset URLs, logout, and write flows?
11. **Security tests:** user A/B, tenant A/B, logout, host/forwarded inputs, and cache key conflicts?
12. **Observability:** local HIT vs. shared HIT, bytes, TTFB, origin offload, stale revalidation, and errors?

### 17.2. When investigating a shared cache that seems inactive

Read response `Cache-Control`/`Vary`, request credentials, and cache key rules. Check `Set-Cookie` vendor defaults, TTL/current age, origin `ETag`, edge logs, and `Cache-Status` if available. **Never expand shared caching to private data just to cure a MISS rate.**

### 17.3. When investigating a potential data leak

First stop/restrict the cached route and purge within the right scope, locate the leaking stored response/key, compare two identities, verify auth/tenant boundaries, `Vary` rules, and response `Cache-Control`. After fixing, create tests across multiple users and variants instead of testing only one account.

## 18. Key points to remember

- **Private cache** is for one user/private context; **shared cache** can serve stored responses to multiple clients.
- **`private` forbids shared HTTP caches from storing, yet allows browser caches to store**; `no-store` forbids HTTP cache storage of both types.
- **`no-cache` is not `no-store`**: it generally allows storage but requires validation before reuse.
- **`public` is appropriate only when a representation is truly permitted to be shared**, not when the backend wants higher hit ratio regardless of per-user data.
- **`max-age` and `s-maxage` separate browser/shared freshness**; response age must account for `Age`/`Date` rather than resetting at every hop.
- **`Authorization`/`Cookie`/`Set-Cookie` require explicit policies**; do not assume caches automatically partition credentials or that `Vary` alone suffices for security.
- **Browser HIT and CDN HIT save different legs**: browser can skip network requests, while CDN skips upstream origin requests.
- **`Vary`/cache keys and `ETag/304` revalidation help select and verify the right representation**; `304` carries no new JSON body.
- **Purging a CDN does not mean every browser has cleared its cache**, and HTTP/2/3 do not change private/shared semantics.
- **Correctness, permission boundaries, and recoverability must take priority over hit ratio.**

When designing a response, answer in order: **“Who is allowed to reuse it?”, “Which cache is allowed to store it?”, “How long may it be used without revalidating?”, and “Does this request match the stored representation?”**. Those four questions are the foundation for leveraging both private and shared HTTP caches **while reducing latency, reducing load, and preserving accurate client–server semantics**.
