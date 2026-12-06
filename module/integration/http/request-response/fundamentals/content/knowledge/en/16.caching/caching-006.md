# Cache-Control: public, private, and Allowed Storage Scope

A user calls `GET /v1/me` and receives JSON containing their own name, email, and account details. If the server returns `Cache-Control: public, max-age=300`, a **shared cache** (CDN or reverse proxy) may be permitted to store the response to serve multiple clients under HTTP caching rules. Yet **being permitted to store under the protocol does not mean the content is permitted to be shared under business rules**. If the cache key or authorization is misconfigured, another user can see the first user's information.

With this response:

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
Content-Type: application/json

{"displayName":"User A"}
```

a browser/private HTTP cache **may** store the response when other conditions allow, whereas a shared cache **must not store the entire private response**. If the server wants to prevent even the browser HTTP cache from storing that data, the right directive is `no-store`, not `private`.

Core point: **`public` and `private` specify the allowed storage scope across HTTP cache types; they do not prove the data is genuinely public, do not enforce authorization by themselves, and do not replace response reuse conditions.**

This lesson belongs to the **Caching** chapter in module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` — the HTTP request–response journey through URL, method, status code, headers, body, protocol versions, and connections; practicing caching, redirects, content negotiation, and transport error handling with accurate client–server semantics. Direct topic: **“Cache-Control: public, private, and allowed storage scope.”**

After this lesson, you will:

1. Distinguish a **private cache** (e.g., browser HTTP cache) from a **shared cache** (e.g., CDN/reverse proxy).
2. Explain accurately that `Cache-Control: public` and `private` are **response directives**, who may store them, and their limits.
3. Know when to pick `no-store` or `no-cache` instead of `private`; distinguish **store**, **reuse**, freshness, and validation.
4. Understand special restrictions on requests carrying `Authorization`, `Cookie`/`Set-Cookie` scenarios, per-user/tenant data, and logout.
5. Read combinations of `public`/`private` with `max-age`, `s-maxage`, `Vary`, `ETag`, and `304` properly.
6. Analyze qualified `private="field-name"` without confusing it with the privacy scope of the response body.
7. Test headers using `curl`, Java HttpServer, and Browser DevTools; distinguish **eligible to be stored** from **actually HIT**.
8. Design caching policies that reduce origin load while preventing data leaks.

## 1. HTTP caches are classified by recipient scope

### 1.1. Private cache and shared cache

```mermaid
flowchart LR
    U1["User A / browser A"] --> B1["Private HTTP cache A"]
    U2["User B / browser B"] --> B2["Private HTTP cache B"]
    B1 --> C["CDN / shared HTTP cache"]
    B2 --> C
    C --> O["Origin HTTP server"]
    O --> D[("Business data")]
```

| Concept | Private HTTP cache | Shared HTTP cache |
| --- | --- | --- |
| Examples | Browser disk/memory HTTP cache; private intermediary dedicated to one user | CDN edge, caching reverse proxy, multi-client forward proxy |
| Audience served | One user/private context per cache model | Can serve **multiple clients** |
| Response `Cache-Control: public` | May store if other conditions hold | May store if other conditions hold |
| Response `Cache-Control: private` | May store if other conditions hold | **Must not store full response** in ordinary `private` form |
| Response `Cache-Control: no-store` | Must not store in HTTP cache | Must not store in HTTP cache |
| Consequence if wrongly served | Old user sees data after logout, stale local data | User/tenant A's data served to B — **cross-user leak** |
| What a HIT can save | Browser skips network request to CDN/origin | CDN skips upstream origin request; still sends response to browser |

This distinction is based on **cache semantics**, not only where the cache physically lives: a proxy whose cache serves a single user can have different semantics from a multi-user proxy; a browser HTTP cache within one shared profile also should not be treated as a permissioned vault across users logging in sequentially.

### 1.2. Three independent decisions

For any HTTP exchange, never ask only “is the response cacheable?”; separate:

1. **Storage eligibility:** Is this cache permitted to **store** the request/response given method, status, response/request directives, `Authorization`, and other conditions?
2. **Stored response selection:** If a stored entry exists, does it **match** method + target URI + request headers named in `Vary` and the right cache partition?
3. **Reuse eligibility:** Is the selected entry **fresh** per `Age`/`max-age`/`s-maxage` or properly revalidated? Are there directives forcing validation or forbidding reuse?

```mermaid
flowchart TD
    A["New origin response"] --> B{"May this cache STORE?"}
    B -- "No" --> X["Forward response, do not store in this cache"]
    B -- "Yes" --> S["May store body + status + metadata"]
    S --> R["New request"]
    R --> M{"Method, URI, Vary, scope match?"}
    M -- "No" --> MISS["MISS: needs upstream"]
    M -- "Yes" --> F{"Fresh and not forced to validate?"}
    F -- "Yes" --> HIT["Reuse valid stored response"]
    F -- "No" --> V["Revalidate or fetch anew"]
    V --> N{"304 validation matches entry?"}
    N -- "Yes" --> U["Update metadata, keep stored body"]
    N -- "No" --> T["Process upstream response, re-evaluate storing"]
```

**`public` and `private` primarily govern step 1 — which cache type may store the response.** They do not guarantee steps 2 and 3. A public response can still have the wrong language, expire freshness, or require revalidation.

### 1.3. HTTP caching differs from connection reuse and application data caching

- HTTP/1.1 has persistent TCP connections; HTTP/2 multiplexes streams over TCP/TLS; HTTP/3 uses QUIC/UDP. These cut connection/transport cost without **altering `public`/`private` semantics**.
- `java.net.http.HttpClient` can reuse connections across GETs without automatically creating a browser-like HTTP response cache.
- Redis or an in-process application cache sits **behind the HTTP handler**: even when an HTTP response carries `no-store`, the app can still proactively use Redis for business data; both layers have separate scopes and risks.
- Service worker Cache API, SPA query caches, localStorage, and browser back-forward caches are also distinct from HTTP response caches governed by `Cache-Control`.

Distinguishing cache tiers clarifies **who holds the data and who is permitted to reuse it**.

## 2. What does `Cache-Control: public` mean?

### 2.1. Syntax and effect

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Content-Type: application/json

{"items":[{"id":42}]}
```

`public` is a **response directive** expressing that a shared cache **may** store the response, even in certain cases where a response would not normally be shared-cacheable, provided **all other HTTP caching conditions remain satisfied**.

Read accurately:

- “A shared cache is **permitted to consider storing** this response when valid.”
- Not “the CDN **must** store it” or “every future request will HIT.”
- Not “the server verified the JSON contains no PII.”
- Not “any client has **authorization** to read the resource.”
- Not “the response lasts forever” — freshness/revalidation still follow metadata.
- Not “an HTTP cache may ignore `no-store`, wrong methods, `Vary`, or authentication policies.”

### 2.2. `public` does not have to appear on every public response

HTTP permits caching for certain method/status combinations even when the response **lacks** `public`, provided other cacheability conditions hold. Hence **lacking `public` does not necessarily mean uncacheable**.

Still, for static assets or public GET APIs with explicit freshness, `Cache-Control: public, max-age=...` communicates intent more clearly and works smoothly across caches. Treat `public` as a **shared-cache eligibility signal**, not a business “public data classification” flag.

### 2.3. Public-safe example: content-hashed assets

```http
GET /assets/app.a71d2.js HTTP/1.1
Host: static.example.com

```

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=31536000, immutable
Vary: Accept-Encoding
ETag: "app-a71d2-gzip"

...JavaScript bytes...
```

This is a good candidate for shared caching if:

- The asset **contains no per-user/tenant information**.
- The URL **changes when bytes change**, instead of overwriting content at the old URL.
- `Accept-Encoding` variants are handled accurately (gzip/br/identity).
- The CDN stores per exact URI/`Vary` and TTL without bypassing response policy.
- Other access controls cannot be bypassed via the cache.

`immutable` does not create a TTL itself; `max-age` sets the freshness lifetime. A CDN HIT still sends the body down to the browser; only a browser local HIT avoids a network request.

### 2.4. Public APIs are not necessarily identical across every field

For instance, `GET /catalog` may be public regarding **the product list**, yet the origin varies output by `Accept-Language`, `Accept`, geography, or feature flags. When permitted to cache:

```http
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Language, Accept-Encoding
Content-Language: vi
```

A shared cache must select the right variant, rather than looking solely at URL and `public`. For sensitive tenant/experiment content, sometimes it is better **not to shared-cache** even though it is accessed via GET.

## 3. What does `Cache-Control: private` mean?

### 3.1. `private` is not synonymous with “forbid browser from storing”

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
Content-Type: application/json

{"displayName":"User A"}
```

With the ordinary **unqualified `private`** form:

- **Shared cache:** must not store the full private response for potential reuse across clients.
- **Private cache:** **may** store if method/status, request directives, storage policy, and other conditions allow.
- **Freshness:** `max-age=60` allows the browser to reuse the stored response within the eligible age window when the request matches.
- **Revalidation:** after becoming stale or forced to validate, the browser evaluates `ETag`/`Last-Modified`, `304`, or a new fetch.

**Never infer from `private` that the browser stores nothing, wipes data on logout, or encrypts data on disk.**

### 3.2. `private` is not a user identity partition

Suppose User A uses a browser profile, logs out, and User B logs into **the same browser profile**. A `private, max-age=600` response may still sit in the browser's HTTP cache within the active profile/partition. Depending on URL, request headers, browser behavior, and client app state, old data may still surface if mishandled.

To be safe, evaluate:

1. Is the content sensitive enough to warrant `no-store`?
2. Does logout clear **application state**, service worker caches, and session-scoped local data?
3. Do APIs always verify authentication/authorization on network requests?
4. Does the client handle user switching, Back/Forward, offline, and navigation history safely?
5. Do response `Vary`/request contexts avoid accidental reuse inside the private cache?

`private` is a **no-sharing rule for HTTP caches**, not a session revocation mechanism or a full browser-data wipe.

### 3.3. `private` does not mean the origin cannot use Redis

A controller can emit:

```http
Cache-Control: private, max-age=30
```

while the app itself fetches product/user data from Redis. `private` does not forbid Redis from caching **application objects**; those objects must be isolated by tenant/user and enforce separate authorization. A Redis key bug omitting tenant ID can still serve User A's data to User B **even though the HTTP response correctly carried `private`**.

### 3.4. Qualified `private="field-name"`: a specialized exception

HTTP also has a qualified syntax:

```http
Cache-Control: private="Set-Cookie"
```

The standard intent is that a shared cache **must not store the listed response header fields**, while potentially storing the rest of the response if all other conditions permit. This is **not** syntax for saying “only one JSON field is private” or “only the body containing PII is private”!

Distinguish:

- Unqualified `private`: shared cache **must not store the entire response**.
- Qualified `private="Set-Cookie"`: carries semantics excluding the named field, **if the cache implements the rule accurately**, and only when the remainder is truly shareable.
- Caching implementations vary in support for the qualified form. **Never rely on it without thoroughly verifying CDN/proxy behavior.**
- Never use qualified `private` to hide a sensitive attribute in a JSON body: **a response body is not a response header field**, so user data could still be shared.

For most personalized APIs, the clearer and safer choice is **`private` for the entire response** or **`no-store`** depending on sensitivity.

## 4. Comparing `public`, `private`, `no-store`, and `no-cache`

All four appear in `Cache-Control`, yet they answer **different questions**:

| Response directive | Private HTTP cache | Shared HTTP cache | Reusable immediately once stored? |
| --- | --- | --- | --- |
| `public` | May store when eligible | May store when eligible | Only if matching, fresh, and no validation constraint |
| `private` | May store when eligible | **Must not store full response** in unqualified form | Private cache must still match/be fresh/validated |
| `no-store` | **Must not store response** per semantics | **Must not store response** | No valid stored response to reuse |
| `no-cache` | May store if eligible | May store if eligible | **No** before successful validation |
| `public, max-age=60` | May store, fresh up to ~60s age | May store, fresh up to ~60s age | Can HIT within freshness window |
| `private, no-cache` | May store, must validate before reuse | Must not store full response | May reuse old body after valid `304` |
| `public, s-maxage=300` | Does not use s-maxage as private freshness lifetime | 300s shared freshness lifetime | Must still consider age, key, and constraints |
| `no-store, public` | Must not store | Must not store | Conflicting directives; `public` does not validate storage |
| `private, s-maxage=300` | May follow other private policy/freshness | Unqualified `private` still blocks shared storage | Emits conflicting intent; fix policy |

This describes **HTTP eligibility**, not a guarantee every cache implementation stores the response. A CDN may decline to store due to quota, method/status, request credentials, `Vary`, vendor config, or response size even when `public` is present.

### 4.1. `no-store`: forbid HTTP caches from storing

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"accessToken":"<demo-only>"}
```

Under HTTP semantics, `no-store` in a response **forbids caches from storing the response**. For sensitive data, this is usually preferable to `private` because `private` still allows browser storage.

Yet `no-store` does not mean:

- Data **can never appear** in logs, server memory, crash reports, screenshots, browser JavaScript state, or non-HTTP-cache storage.
- The response is encrypted in transit; that is HTTPS/TLS.
- The server verified authentication/authorization.
- The client cannot intentionally copy bytes elsewhere.
- The browser wipes historical data from responses received before the policy changed.

**`no-store` is an HTTP cache storage policy, not a comprehensive security suite.**

### 4.2. `no-cache`: storable, yet reuse requires validation

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "profile-v8"
Content-Type: application/json

{"displayName":"User A"}
```

The browser can store the response/ETag, yet whenever it wants to reuse it, it must revalidate per HTTP rules, e.g.:

```http
GET /profile HTTP/1.1
Host: api.example.com
If-None-Match: "profile-v8"

```

If validation succeeds and origin/upstream returns `304 Not Modified`, the browser can reuse the stored body without re-downloading the full JSON. **Shared caches still must not store it** because of `private`.

If a profile is highly sensitive and should not sit in the browser HTTP cache, **`no-cache` is insufficient**: evaluate `no-store`.

### 4.3. `max-age`/`s-maxage` do not make data public

```http
Cache-Control: private, max-age=30
```

Under eligible conditions, the browser can consider the response fresh up to 30 seconds of age; the CDN must not store it because of `private`.

```http
Cache-Control: public, max-age=30, s-maxage=300
```

The browser can consider it fresh ~30 seconds, the shared cache ~300 seconds per `current_age`. **Yet the shared cache may store/reuse only if the data is genuinely fit for sharing**, and method/status, auth constraints, and cache-key/`Vary` allow it.

### 4.4. `must-revalidate` is a reuse constraint, not `private`

```http
Cache-Control: public, max-age=60, must-revalidate
```

Once stale, the cache must not reuse without successful validation per rules. It does **not** mean “only browsers may store”; `must-revalidate` has its own semantics and even interacts with shared caching for `Authorization` requests under HTTP caching rules.

Never use `must-revalidate` instead of `private` to block shared caching; never use `private` instead of `must-revalidate` to demand validation when stale. The two directives carry different responsibilities.

### 4.5. Request `no-store` and response `no-store` act in different directions

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-store

```

This is a **request directive** telling caches not to store that exchange's request/response per semantics. It **does not force the origin to change its response `Cache-Control`**, is not a purge of all stored entries, and does not define whether the resource is private or public.

Conversely:

```http
HTTP/1.1 200 OK
Cache-Control: no-store

...
```

is a **response directive** preventing HTTP caches from storing the response. When debugging cache issues, read **both request and response headers**.

## 5. `Authorization`: special restrictions on shared caching

### 5.1. Responses to authenticated requests are not public-safe by default

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-a

```

Suppose the server returns:

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=30
Content-Type: application/json

{"user":"A","plan":"premium"}
```

Shared caches **must not store** the full private response. This is an understandable policy for user-protected resources.

HTTP caching also places **special restrictions** on responses to requests carrying `Authorization`: a shared cache must not arbitrarily reuse that exchange's stored response unless the response includes directives permitting shared caching under relevant HTTP conditions.

Directives that can play that permitting role in spec-defined cases include **`public`**, **`s-maxage`**, and **`must-revalidate`**. **Having one of those directives does not certify the body is safe to share.** That remains the responsibility of application/security design.

### 5.2. Mistake: adding `public` to cure CDN MISSes on `/me`

Dangerous config:

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-a

HTTP/1.1 200 OK
Cache-Control: public, s-maxage=300

{"user":"A","email":"a@example.test"}
```

If the CDN accepts storage and keys solely by method + URI without protecting auth/identity scope, a subsequent request from User B can receive User A's response. **This is a cross-user data leak, not a minor performance hiccup.**

Never excuse it by saying “the CDN only keeps it 10 seconds so it's safe”: **cross-user leaks happen even with tiny TTLs**.

### 5.3. Can a request carry Authorization while its response is shared-cached?

Yes, if the resource is genuinely **public and shared**, even though the client sends a token because an SDK attaches the header by default:

```http
GET /public/regions HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-a

HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Content-Type: application/json

{"regions":["north","south"]}
```

A shared caching design **can** be valid if:

1. The representation **does not depend on user, token, tenant, private permissions, or secret feature flags**.
2. Any client allowed to fetch the resource receives the exact same response per selected variants.
3. Cache configuration, keys, `Vary`, credential handling, and invalidation follow rules.
4. The endpoint emits no personalized response headers like sensitive session cookies.
5. Tests cover multiple identities, authenticated/unauthenticated requests, and the real shared cache.

In practice, **separating public resources from authenticated personalized APIs** makes caching easier to verify and far safer.

### 5.4. Distinguish omitting Authorization from sending a token

Two requests:

```http
GET /public/catalog HTTP/1.1
Host: api.example.com

```

and:

```http
GET /public/catalog HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-b

```

may be handled differently by the origin (member pricing, feature flags, per-tenant catalogs). If so, you **cannot treat them as the same public representation** while ignoring credential differences.

`Vary: Authorization` can participate in secondary matching of a storable response, yet **does not replace** `Authorization` shared-caching rules, access control, or deciding whether per-user content should be shared-cached at all.

### 5.5. User identity is not a trustworthy cache key just because a client sends a header

Never rely on client-asserted `X-User-Id: A` or `X-Tenant: 42` headers to share content across users. If tenant/user genuinely alters the representation and a scoped caching strategy exists, identity must be **authenticated at the trust boundary** before serving as a cache partition. Still, for most personal data, **`private` or `no-store`** is simpler and safer.

Never store raw bearer tokens or session cookies into cache keys that can surface in diagnostics/logs. Use authenticated, opaque/redacted identifiers per security policy if a specialized design strictly requires partitioning.

## 6. Cookie, Set-Cookie, and session-dependent content

### 6.1. Cookie can change responses without automatically forbidding caching

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: session=demo-a

```

Origin returns HTML containing User A's name. A CDN keying by URL while ignoring Cookie can return A's stored response to Client B if accidentally public-cached.

**There is no universal HTTP rule saying every request with a Cookie is automatically forbidden from all shared caches.** Some browsers/CDNs/proxies have their own defaults, yet never rely on them as an authorization guarantee. For session-dependent HTML/JSON, emit **appropriate `private` or `no-store`** and check edge policy.

### 6.2. `Set-Cookie` in a response is not an implicit `no-store`

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Set-Cookie: experiment=demo; Secure; HttpOnly; SameSite=Lax
Content-Type: text/html

<html>...</html>
```

Under HTTP caching semantics, the mere presence of `Set-Cookie` **does not create a universal storage ban** like `Cache-Control: no-store`. Some CDN vendors avoid caching responses with `Set-Cookie` by default for safety; that is a **vendor policy**, not guaranteed across every implementation.

If a response carries a user-bound session cookie, **never let a shared cache accidentally replay that field to someone else**. Evaluate body, headers, cookie semantics, cache config, and access control. Many systems should separate public static shells from session-setting responses.

### 6.3. Why is `Vary: Cookie` not the default answer?

```http
Cache-Control: public, max-age=300
Vary: Cookie
```

On a session-based page, this setup carries multiple risks:

- `Cookie` can hold huge numbers of unique values, exploding cache variants.
- Frequently changing cookies cause MISSes/evictions and can create cache keys holding sensitive data.
- Some CDN custom key rules or transformations do not honor `Vary` the way teams assume.
- The server may also depend on bearer tokens, tenants, authorization state, or data outside Cookie.
- On logout/revocation, stored personalized content can still linger in shared storage.

**`Vary` only assists variant matching inside a cache already permitted to store the response; it does not verify recipient permissions.** For personal pages, prefer `private`/`no-store` over trying to turn Cookie into a shared cache key.

### 6.4. CORS, Origin, and session information

If a server emits `Access-Control-Allow-Origin` varying by request `Origin`, a cacheable response usually needs `Vary: Origin` to avoid serving the wrong CORS headers across different websites. Yet **CORS is not authorization**: letting a browser origin read a response does not mean the API checked whether the user is authorized to view the data.

A resource containing per-user data still needs an appropriate caching policy even when CORS is handled properly. Never let `Access-Control-Allow-Credentials` or `Vary: Origin` become an excuse to mark a profile `public`.

## 7. `public`/`private` do not bypass other HTTP storage rules

A cache must not merely scan a response for the string “public” or “private” and decide everything from that. HTTP caching also depends on **method**, **status**, request/response directives, credentials, resource permissions, and cache implementation capabilities.

### 7.1. Request method

| Method | What the cache must understand |
| --- | --- |
| **GET** | Most common retrieval; response can be stored and reused per conditions |
| **HEAD** | Has semantics to use/update stored GET metadata under eligible conditions; never send GET body as HEAD body |
| **POST** | Special caching rules; **never cache every POST like GET by default** just because response carries `public` |
| **PUT/DELETE** | Unsafe methods tied to invalidation semantics when traversing a cache; never serve cached GET body to fake a mutation |
| **PATCH** | Update semantics; never treat `200` + `public` as an order to shared-cache a mutation |
| Other/extension methods | Cache must understand semantics; never assume arbitrary methods are always cacheable |

If a user sends `DELETE /orders/42`, a shared cache must not pull the old body of `GET /orders/42` and pretend the DELETE succeeded. HTTP response caching does not replace POST **idempotency keys** or server-side transaction handling.

### 7.2. Response status

Several status responses have standard caching semantics, not just `200 OK`:

| Status | Lesson related to `public`/`private` |
| --- | --- |
| `200 OK` | Cacheable per conditions; still must match permissions/representation |
| `203` / `204` | Has caching semantics when eligible; `204` has no response content |
| `206 Partial Content` | Caches partial representations under strict rules; never splice ranges from different versions |
| `301` / `308` | Redirect responses can be stored; stale caches send clients to old `Location` |
| `304 Not Modified` | Validation response **with no content**; updates matching stored entry, not a new JSON document |
| `404 Not Found` | Can be negatively cached; newly created resources may still receive cached 404 |
| `401 Unauthorized` / `403 Forbidden` | Responses/metadata can be per-user permission; avoid uncontrolled shared caching |
| `5xx` | Error handling, stale exceptions, and caching policy require separate review; never allow arbitrary stale |

`1xx` informational responses such as `100 Continue`/`103 Early Hints` **are not final response representations** to store and reuse instead of a subsequent `200`.

A status being conditionally cacheable in HTTP **does not mean every response with that status is fresh or public**.

### 7.3. Response `private` even when status is normally cacheable

```http
HTTP/1.1 404 Not Found
Cache-Control: private, max-age=30
Content-Type: application/problem+json

{"title":"Not found in your account"}
```

If a `404` error contains per-account info, `private` blocks shared HTTP caching of the full response even though `404` can have heuristic/explicit caching semantics in other cases. The browser can store if eligible; another user must not receive Account A's error from the CDN.

### 7.4. A cache does not necessarily retain a response despite `public`

Valid reasons `public` still MISSes/bypasses:

- `no-store` in request or response.
- Method/status/response fails other caching conditions.
- CDN does not support caching by size, status, method, or custom policy.
- `Set-Cookie`, Authorization, or query variations trigger vendor bypass rules (verify).
- Cache-key/`Vary` spawns many variants; entry evicted or still cold.
- Operators intentionally disabled route caching due to rapidly changing data or security risk.
- New request carries `Cache-Control: no-cache`, forcing validation before reuse.

**“Cacheable” means eligible for storage consideration, not a certificate saying “stored and guaranteed to HIT.”**

### 7.5. Never emit conflicting directives

Avoid:

```http
Cache-Control: public, private, max-age=600
```

Such a design communicates two contradictory intents about shared caching. Never rely on ordering or assume a vendor guesses your team's intent. Use one clear policy: `public` for representations allowed to be shared; `private` for responses restricted to private caches; `no-store` for data that should stay out of HTTP caches.

Similarly:

```http
Cache-Control: public, no-store
```

`no-store` prevents storage; `public` must not be used to override that ban. Emitting two conflicting directives should be treated as a configuration bug to fix.

## 8. Once stored, cache key, freshness, and validation still must match

### 8.1. `Vary` does not turn a private response into public

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi

HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Vary: Accept-Language
Content-Language: vi

{"title":"Danh mục"}
```

An `Accept-Language: en` request does not get to use the stored Vietnamese representation when `Vary` requires differentiation. A **shared cache permitted to store** still must **pick the right variant**. Likewise with `Vary: Accept-Encoding` to avoid returning gzip/br bytes to a client not accepting that content coding.

`Content-Encoding: gzip` describes body coding; HTTP/2 HPACK and HTTP/3 QPACK compress header blocks, **never replacing `Vary: Accept-Encoding`**.

### 8.2. Primary identity includes method and target URI

Two requests:

```text
GET https://api.example.com/catalog?page=1
GET https://api.example.com/catalog?page=2
```

can return different data; caches must not collapse by path if query affects the resource. Likewise, authority/host, scheme, port, and method can define identity. `#fragment` does not enter the HTTP request target as seen by the app/server.

A CDN can customize cache keys to drop tracking params, yet **only when those params do not affect body, status, redirects, authorization, or important response metadata**. Signed URLs require special care.

### 8.3. `max-age` and `s-maxage`: freshness across two cache tiers

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Age: 90
ETag: "catalog-v12"
Content-Type: application/json

{"version":12}
```

- Browser/private cache uses `max-age=60` under freshness rules; with `Age: 90`, the response is **not fresh** at the browser on receipt.
- Shared CDN cache uses `s-maxage=300` when applicable; the response **can still be fresh** at the CDN.
- `Age` is **estimated age in seconds**, not 90 ms latency or DB query time.
- Downstream caches do not reset age to 0 just because they just received the response from upstream.
- `Date`, `Age`, response/request timings, and residence time contribute to `current_age`.

A browser already holding a stale body can send a conditional request to the CDN, while the CDN remains fresh and can handle it from its cached representation if conditions allow, **not always needing to call the origin**.

### 8.4. `private, max-age=60` does not mean “keep on disk for only 60 seconds”

Freshness lifetime differs from **storage retention**. A browser can delete an entry early due to quota; it can also keep the body after turning stale for conditional validation. Therefore:

- An entry still on disk **is not guaranteed immediately reusable**.
- An entry that turned stale **is not guaranteed deleted**.
- `private` specifies only the shared-cache storage restriction, not a TTL.
- `max-age` sets freshness lifetime, not session/token lifetime.

### 8.5. `ETag`, `If-None-Match`, and `304`

A browser stored a private response:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "profile-v5"
Content-Type: application/json

{"displayName":"User A"}
```

When wanting to reuse it, the browser can send:

```http
GET /profile HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-a
If-None-Match: "profile-v5"

```

If the selected representation is unchanged, the origin can send:

```http
HTTP/1.1 304 Not Modified
ETag: "profile-v5"
Cache-Control: private, no-cache
Date: Sun, 29 Nov 2026 09:01:00 GMT

```

`304` **carries no response content**. The private cache must have the matching stored body to apply validation metadata and reuse. If user/session changes, client/cache must never apply A's old ETag to validate B's representation without accurate selection/auth context.

### 8.6. `private` does not prevent reusing stale data

If User A updates their profile while the browser still holds a fresh cached response `private, max-age=600`, the user can see the old name for up to the applicable freshness duration unless the client invalidates/revalidates.

If the business requires **read-your-writes**, design client-state updates, revalidation, invalidation, versioning, or `no-store`/`no-cache` per contract. **`private` does not mean “always latest.”**

### 8.7. Shared HIT differs from browser HIT

```mermaid
sequenceDiagram
    participant A as Browser A
    participant C as CDN shared cache
    participant O as Origin
    A->>C: GET public /catalog
    C->>O: Cache MISS → GET upstream
    O-->>C: 200 public + body
    C-->>A: 200 public + body
    Note over C: Stored response fresh
    A->>C: GET public /catalog (after browser MISS)
    C-->>A: 200 cached body (shared HIT)
    Note over C,O: No origin call on second request
    Note over A: If browser local fresh HIT, may create zero network requests
```

Relying solely on status `200` cannot tell whether a response came from origin or cache. DevTools (local HIT), CDN cache logs, or `Cache-Status`/vendor metadata in deployment are needed.

## 9. Policy patterns by endpoint category

Choose a policy by asking: **who is permitted to view the representation, and how stale can it safely be?** Never pick headers solely for hit ratio.

### 9.1. Public static asset with immutable URL

```http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=31536000, immutable
Vary: Accept-Encoding

/* ... CSS bytes ... */
```

Use for public resources with content-hashed URLs like `/assets/main.6a39.css`. When bytes change, **change the URL**. A CDN purge does not force browser local caches to immediately forget a fresh response.

### 9.2. Public catalog with variants

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=300
Vary: Accept-Language, Accept-Encoding
ETag: "catalog-vi-v12"
Content-Type: application/json

{"title":"Danh mục"}
```

Allows short browser freshness and longer CDN freshness. Yet origin/edge must return exact language/content coding, revalidation must use the right variant ETag, and final checkout prices must be verified at the backend during checkout.

### 9.3. Public HTML shell and private API

A commonly useful design:

- `GET /assets/app.123.js`: `public`, content-hashed URL, long TTL.
- `GET /index.html`: public if the HTML shell **embeds no per-user info**; TTL/versioning aligned with rollout.
- `GET /api/me`: `private` or `no-store` depending on sensitivity and logout needs.
- `GET /api/orders`: typically `private/no-store`, avoiding shared caching without a provably safe architecture.

If server-side rendering injects the username or tenant config into the HTML shell, **that HTML is no longer public-identical** just because the path is named `index.html`.

### 9.4. Low-sensitivity profile for private caching

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=30
Content-Type: application/json
ETag: "profile-user-a-v2"

{"displayName":"Demo A"}
```

Browser can reuse fresh responses within age, yet must verify user switching/logout/client state. The user-tagged ETag name is illustrative only; **never put PII or secret tokens into validators/logs**. If data is more sensitive, `no-store` may be appropriate.

### 9.5. Profile requiring revalidation every time

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "profile-v2"
Content-Type: application/json

{"displayName":"Demo A"}
```

Private cache can store the body, yet must revalidate before reuse. Shared cache must not store the full private response. Handle `304` properly without parsing an empty body or mixing identities.

### 9.6. Balances, tokens, financial/sensitive data

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"balance":"105000","currency":"VND"}
```

Prevent HTTP caches from storing the body. Still requires HTTPS, authorization, logging hygiene, CSRF/cookie security per app, and protection of application data stores. **`no-store` does not replace other security measures.**

### 9.7. Login/logout and session-setting responses

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Set-Cookie: session=<demo>; HttpOnly; Secure; SameSite=Lax
Content-Type: application/json

{"authenticated":true}
```

This is a reference policy to prevent HTTP caches from storing session-sensitive responses; cookie value is placeholder only. In real systems, the server must also handle CSRF/session rotation/logout, cookie attributes, and proper authentication security.

### 9.8. Quick decision table

| Resource | Suggested policy | Browser/private | CDN/shared | Accompanying conditions |
| --- | --- | --- | --- | --- |
| Hashed JS/CSS in URL | `public, max-age=31536000, immutable` | May store | May store | New URL when bytes change |
| Public catalog | `public, max-age=30, s-maxage=300` | May store | May store | Proper `Vary`/validators/displayed price |
| Infrequently changing public article | `public, max-age=60, s-maxage=600` | May store | May store | Needs update/invalidation policy |
| Low-sensitivity profile | `private, max-age=30` | May store | Must not store full response | Proper logout/user switch/TTL |
| Profile always requiring validation | `private, no-cache` + ETag | May store, validate | Must not store full response | Correct conditional semantics |
| Balances/credentials | `no-store` | Do not store in HTTP cache | Do not store in HTTP cache | Independent authentication/security |
| Login/session exchange | `no-store` | Do not store | Do not store | Prevent cookie/session leaks |
| Personalized SSR HTML | `private` or `no-store` | Depends on sensitivity | Do not store if private/no-store | Never treat `.html` suffix as public |
| Public redirect | Deliberate freshness | May store | May store | Safe target/rollback |
| Per-account `404` | `private/no-store` depending on data | Per policy | Do not store full private response | Prevent negative cache leaks |

These are **selection patterns**, not a mandate for every API to copy the exact illustrative TTL numbers. Business tolerance, sensitivity, permissions, and architecture decide the final settings.

## 10. When shared wrongly: cache leaks, poisoning, and invalidation

### 10.1. Cross-user cache leak

A shared CDN is configured to “cache all `200`s by URL,” ignoring response `private`. User A calls:

```text
GET /v1/me
Authorization: Bearer demo-a

→ 200 {"user":"A","email":"a@example.test"}
```

Then User B calls the same URL. If the CDN returns A's stored body, this is a **cross-user data leak**, not just “an un-fresh response.” It can happen when:

- The shared cache **stored** a response that should not have been stored.
- Key/matching ignored tenant/user context and authorization constraints.
- Origin emitted `public` for a personalized response.
- Overly broad CDN custom “cache everything” overrides were active.
- HTML/JSON responses were actually session-based yet treated by the team as static/public.

Priority response: **bypass/disable the risky cached route, purge under controlled scope, investigate affected keys and users**, fix response/cache policies, and add multi-identity tests. Never wait for TTL expiration on an obvious incident.

### 10.2. Cache poisoning from unkeyed inputs

Suppose the origin uses a client-supplied `X-Forwarded-Host` to build links in HTML. The CDN shared-caches the page under the real authority while **omitting that input from the key**. A request with an untrusted header value can produce a corrupted body stored for other users.

Mitigations:

1. Trust `Forwarded`/`X-Forwarded-*` only from trusted reverse proxies.
2. Validate `Host`/`:authority` and fields influencing the response.
3. Ensure shared cache keys/`Vary` distinguish key inputs or **do not cache** responses affected by untrusted inputs.
4. Normalize URL/path/query consistently between edge and app.
5. Add tests verifying whether the same key can generate two differing responses.

`Cache-Control: public` must not be used to overlook these risks. A poisoned public body can be served to vast numbers of clients.

### 10.3. Cache deception from wrong URL classification

A CDN rule caches all URLs ending in `.css` or `.png` as public static files. Yet a dynamic application route can return **personal data** at a static-looking URL due to rewrites or path normalization.

**A file extension does not prove a resource is public.** The edge must respect route/response scope rather than turning `private` into `public` due to a suffix; test encoded paths, rewrites, and real routing.

### 10.4. Cached `404`s and non-sensitive redirects also carry correctness risks

- A `404` cached too long can mask a newly created resource.
- A cached `301`/`308` can keep redirecting to an old URL after routing changes.
- `206 Partial Content` splicing ranges with mismatched ETags/versions can corrupt files.
- Public `200` for a catalog with an old price can skew buying decisions if business logic fails to re-verify at checkout.

These are freshness/representation bugs, **not necessarily cross-user leaks**, yet still require proper TTLs/invalidation and validation.

### 10.5. CDN purge does not force browsers to wipe private entries

Suppose origin switches from `Cache-Control: private, max-age=600` to `no-store`. Browsers that stored the response **before the policy change** may still keep their stored copies; a CDN purge cannot reach into every browser to delete them.

Plan for local application state, browser behavior, session logout, and versioning. HTTP cache headers are policy for exchanges and stored responses per rules, **not an absolute remote deletion API**.

### 10.6. Shared caches can still legally offload without storing private data

A clean design:

```text
GET /assets/app.8e3c.js     → public + immutable
GET /catalog?lang=vi       → public + appropriate Vary/TTL
GET /api/me                → private or no-store
GET /api/orders            → private or no-store
POST /checkout             → business operation, never replaced by cached GET
```

By caching **genuinely shareable responses**, the CDN lowers origin load without holding tokens or user data. If per-user computations need caching, consider an origin-side application cache keyed by **authenticated identity** with proper access control, rather than trying to shared-cache a personalized HTTP response.

## 11. Observing accurately: `public`/`private` are policy, not hit indicators

### 11.1. Headers that aid diagnosis

| Signal | Valid inference | What it does **not** prove |
| --- | --- | --- |
| `Cache-Control: public` | Shared cache may store when eligible | CDN already stored it or data is public-authorized |
| `Cache-Control: private` | Shared cache must not store full response | Browser definitely got a local HIT |
| `Cache-Control: no-store` | HTTP caches must not store response | Logs/app memory contain no data |
| `Cache-Control: no-cache` | Revalidation needed before reusing stored response | Not storable |
| `Age: 45` | Estimated response age, seconds | Server took 45 ms or guaranteed HIT |
| `Date` | Response time metadata | Body from latest DB |
| `Vary` | Secondary matching by request headers | User is authorized |
| `ETag` | Selected representation validator | TTL or HIT |
| `304 Not Modified` | Conditional validation with no body | Downstream cache tier also returned 304 |
| `Cache-Status` | A cache may report hit/forward/TTL if implemented | Every cache tier emits this field |
| `Via` | HTTP proxy forwarding trace when present | Definite shared HIT |
| `X-Cache` / `CF-Cache-Status` | Vendor-specific diagnostics | Universal standard with identical meaning across vendors |
| Browser DevTools “memory/disk cache” | Local/private HTTP cache likely served response | CDN HIT during that off-network access |

**`Age` is not request duration.** When a CDN answers from a stored response, the browser still pays RTT and download from the edge; only on a fresh local browser HIT might there be zero HTTP network requests.

### 11.2. Real-world scenario table

| Symptom | Possible causes | First verification step |
| --- | --- | --- |
| CDN MISSes continuously despite `public` response | `Set-Cookie` vendor policy, overly broad key, `Vary`, auth, request `no-store`, quota | CDN rule logs, request/response headers |
| CDN HITs on `/me` | Shared cache bad policy or response wrongly emitted `public` | **Security priority:** disable route, compare across users |
| Browser still shows old profile after logout | Private HTTP cache, SPA state, service worker, or bfcache | Test user switch, cache policy, and client cleanup |
| Response has `private` yet edge seems to store | Vendor rule override, telemetry measuring wrong hop, separate app cache | Check edge storage evidence and HTTP policy |
| User gets wrong language/encoding | Wrong `Vary`/cache key/transformations | Compare request headers and response `Vary` |
| `304` fails client JSON parse | Reading body from validation response | Reuse prior matching stored body |
| CDN purged yet browser shows old version | Fresh local browser entry or app state | Check DevTools response source |
| High HIT yet poor p99 | Large-body MISS, stampede, client network | Group latency by HIT/MISS and bytes |
| Public article stays stale long | Wrong TTL/Expires/validator, slow purge | `Age`/`Date`, direct origin vs. edge |
| Private response logged in analytics | `no-store` applies only to HTTP caches, logging still active | Audit logging, redaction, authorization |

### 11.3. Request HIT ratio and byte HIT ratio

Suppose 10,000 requests access a public asset:

- Browser private caches satisfy 80% (**8,000 local HITs**, never hitting CDN).
- Of 2,000 requests reaching CDN, shared cache HITs 75% (**1,500 edge HITs**).
- Around 500 requests still query upstream in this simple model.

```text
Total uses of public asset:         10,000
Browser local HIT:                   8,000
Requests to CDN:                     2,000
CDN shared fresh HIT:                1,500
Remaining requests to origin:          500
Origin request ratio / total ≈ 5%
```

These numbers are **assumptions for learning** and ignore prefetching/revalidation/retries/request collapsing. Crucially: for `GET /api/me` emitting `no-store`, **0 shared cache HITs is the right behavior**, not a ratio to push up to 75%.

Request hit ratio hides byte offload: 900 2 KB icon HITs while 100 20 MB report MISSes can leave upstream egress huge. Measure **origin requests, origin bytes, response sizes, and p50/p95/p99 latency** by cache tier.

### 11.4. Separate HTTP caching from TLS/QUIC routes

A CDN may talk HTTP/3 to browsers while talking HTTP/2 or HTTP/1.1 to the origin. Cache directives share the same semantics across all three; `public` does not become “safer” over QUIC. **Connection reuse**/TLS session reuse lowers latency without permitting stale reuse or making `private` shared-cacheable.

### 11.5. Distinguishing `304` at origin from `200` at browser

```mermaid
sequenceDiagram
    participant B as Browser lacking stored body
    participant E as CDN holding stale public body
    participant O as Origin
    B->>E: GET /catalog
    E->>O: GET + If-None-Match: "catalog-v12"
    O-->>E: 304 Not Modified
    E->>E: Update metadata, keep stored body
    E-->>B: 200 OK + cached JSON body
```

There is no contradiction when origin logs `304` while the browser sees `200`. These are **two distinct HTTP exchanges**. For a private response, a compliant shared cache **must not hold a full private body to perform this kind of reuse**.

## 12. Hands-on curl and Browser DevTools

### 12.1. Reading response Cache-Control

**Linux/macOS:**

```bash
# GET to view response headers and body.
curl -i https://example.com/

# Real HEAD request, not GET hiding the body.
curl -I https://example.com/

# Measure status, version, time to first byte, total, and bytes.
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

`example.com` is an illustrative domain with no guarantee of specific cache headers. To examine topic-relevant policies, use an authorized test API/public asset or the local Java lab in the next section.

**`curl -I` sends HEAD**, so HEAD can receive different treatment from GET; never take a HEAD response as proof of a GET cache HIT.

### 12.2. Sending request `no-cache` is not a purge command

```bash
curl -i -H 'Cache-Control: no-cache' https://example.com/
```

This is a **request directive** asking caches not to serve a stored response before successful validation. It does not force the origin to emit `Cache-Control: no-cache` in its response, nor does it delete all entries.

To verify store/reuse eligibility, you need response `public/private/no-store`, matching key/`Vary`, and actual cache tier state. A request may still be handled from scratch by the origin if no cached entry exists.

### 12.3. Manually sending ETag does not prove curl caches

If an endpoint returns ETag `"catalog-v12"`, a client can try:

```bash
curl -i -H 'If-None-Match: "catalog-v12"' \
  https://example.com/catalog
```

The server may return `304` if the selected representation is unchanged. Yet ordinary `curl` **does not maintain a persistent HTTP response cache across invocations**. Sending ETag manually only tests conditional request protocol, not browser/CDN HITs; `304` carries no JSON body.

### 12.4. Observing private cache in the browser

1. Choose a public asset and a private endpoint **with mock data only**.
2. Open DevTools → Network, making sure **Disable cache** is off to observe normal local caching.
3. Load the public asset the first time; record `Cache-Control`, `Age`, `ETag`, `Vary`, and transferred bytes.
4. Reload while fresh; observe “memory cache/disk cache” or network requests.
5. Check CDN status via `Cache-Status`/vendor headers if available, **only for requests that reached the CDN**.
6. For private endpoints, verify the shared cache shows no storage/HIT in telemetry; do not rely solely on response headers.
7. Test logout, user A→B in the same browser profile, and Back/Forward; check whether browser/app/service worker state keeps stale data.
8. Cross-check origin logs to verify whether GET actually reached the backend.

A bfcache snapshot or SPA state is not necessarily the HTTP response cache. Separate them before concluding `private`/`no-store` was respected or violated.

### 12.5. You cannot make a response public via a request header

```bash
curl -i -H 'Cache-Control: public, max-age=3600' \
  https://example.com/
```

This is a **request header**, not an origin-issued response directive; it does not force the CDN to treat the origin body as public-cacheable. A client cannot authoritatively define response scope simply by adding a header to its request.

## 13. Java Lab: one origin, four distinct storage policies

The lab runs an **HTTP origin server** on `127.0.0.1:8096` using JDK 11+ `com.sun.net.httpserver.HttpServer`. The goal is to emit and inspect suitable response headers for each cache scope. **The lab does not implement a CDN, browser HTTP cache, or caching proxy itself.**

Illustrative endpoints:

| Route | Policy | What to observe |
| --- | --- | --- |
| `GET /public` | `public, max-age=30, s-maxage=120`, `Vary: Accept-Language`, ETag | Storable in private/shared; distinguishes language |
| `GET /public-with-auth` | `public, max-age=30, s-maxage=120` | Public body, identical regardless of demo token; **no** user data |
| `GET /profile` | `private, max-age=30`, `Vary: Authorization` | Private cache may store; shared cache must not |
| `GET /profile-validate` | `private, no-cache`, ETag per demo user | Private may store yet must validate before reuse |
| `GET /sensitive` | `no-store` | HTTP caches must not store |
| Unauthorized/unknown/other method | `401`/`404`/`405` + `no-store` | Never auto-cache private errors/logins |

**Warning:** `Bearer demo-a`/`demo-b` are **test strings only**, not real authentication; the server has no TLS, production authorization, session security, rate limits, full input validation, or persistence. Run only on loopback. Never use real user data or deploy to the Internet.

### 13.1. Create `PublicPrivateCacheLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public class PublicPrivateCacheLab {
    private static final AtomicInteger RECEIVED = new AtomicInteger();

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8096), 0);
        server.createContext("/", PublicPrivateCacheLab::handle);
        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Lab: http://127.0.0.1:8096");
    }

    private static void handle(HttpExchange x) throws IOException {
        int number = RECEIVED.incrementAndGet();
        x.getResponseHeaders().set(
                "X-Lab-Origin-Request-Count",
                Integer.toString(number));

        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set("Cache-Control", "no-store");
                sendJson(x, 405, "{\"error\":\"get_only\"}");
                return;
            }

            String path = x.getRequestURI().getPath();
            switch (path) {
                case "/public":
                    publicCatalog(x);
                    break;
                case "/public-with-auth":
                    x.getResponseHeaders().set(
                            "Cache-Control",
                            "public, max-age=30, s-maxage=120");
                    sendJson(x, 200,
                            "{\"category\":\"public-demo\",\"id\":42}");
                    break;
                case "/profile":
                    profile(x, false);
                    break;
                case "/profile-validate":
                    profile(x, true);
                    break;
                case "/sensitive":
                    sensitive(x);
                    break;
                default:
                    x.getResponseHeaders().set(
                            "Cache-Control", "no-store");
                    sendJson(x, 404, "{\"error\":\"not_found\"}");
            }
        } finally {
            x.close();
        }
    }

    private static void publicCatalog(HttpExchange x)
            throws IOException {
        String acceptLanguage = x.getRequestHeaders()
                .getFirst("Accept-Language");
        boolean vi = acceptLanguage != null
                && acceptLanguage.toLowerCase(Locale.ROOT)
                        .startsWith("vi");

        String etag = vi ? "\"catalog-vi-v1\""
                         : "\"catalog-en-v1\"";
        x.getResponseHeaders().set(
                "Cache-Control", "public, max-age=30, s-maxage=120");
        x.getResponseHeaders().set("Vary", "Accept-Language");
        x.getResponseHeaders().set("ETag", etag);
        x.getResponseHeaders().set(
                "Content-Language", vi ? "vi" : "en");

        if (etag.equals(x.getRequestHeaders()
                .getFirst("If-None-Match"))) {
            // Demo compares one ETag only, not a full HTTP parser.
            x.sendResponseHeaders(304, -1);
            return;
        }

        String json = vi
                ? "{\"title\":\"Danh muc\",\"version\":1}"
                : "{\"title\":\"Catalog\",\"version\":1}";
        sendJson(x, 200, json);
    }

    private static void profile(HttpExchange x, boolean validate)
            throws IOException {
        String token = x.getRequestHeaders()
                .getFirst("Authorization");
        String user;

        if ("Bearer demo-a".equals(token)) {
            user = "A";
        } else if ("Bearer demo-b".equals(token)) {
            user = "B";
        } else {
            x.getResponseHeaders().set("Cache-Control", "no-store");
            sendJson(x, 401, "{\"error\":\"demo_auth_required\"}");
            return;
        }

        x.getResponseHeaders().set("Vary", "Authorization");

        if (validate) {
            String etag = "\"profile-" + user + "-v1\"";
            x.getResponseHeaders().set(
                    "Cache-Control", "private, no-cache");
            x.getResponseHeaders().set("ETag", etag);

            if (etag.equals(x.getRequestHeaders()
                    .getFirst("If-None-Match"))) {
                x.sendResponseHeaders(304, -1);
                return;
            }
        } else {
            x.getResponseHeaders().set(
                    "Cache-Control", "private, max-age=30");
        }

        sendJson(x, 200,
                "{\"user\":\"" + user + "\",\"profile\":\"demo\"}");
    }

    private static void sensitive(HttpExchange x)
            throws IOException {
        String token = x.getRequestHeaders()
                .getFirst("Authorization");

        if (!"Bearer demo-a".equals(token)
                && !"Bearer demo-b".equals(token)) {
            x.getResponseHeaders().set("Cache-Control", "no-store");
            sendJson(x, 401, "{\"error\":\"demo_auth_required\"}");
            return;
        }

        x.getResponseHeaders().set("Cache-Control", "no-store");
        sendJson(x, 200, "{\"balance\":\"demo-only\"}");
    }

    private static void sendJson(
            HttpExchange x, int status, String json)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = x.getResponseBody()) {
            output.write(bytes);
        }
    }
}
```

### 13.2. Compile and start

Save the source as `PublicPrivateCacheLab.java` in **your own exercise folder** and run:

```bash
javac PublicPrivateCacheLab.java
java PublicPrivateCacheLab
```

JDK 11+ requires the `jdk.httpserver` module; in strict modular setups you may need `--add-modules jdk.httpserver` when compiling/running. If port 8096 is in use by another process, update the port in source and test URLs. Open a second terminal to run curl.

### 13.3. Meaning of `X-Lab-Origin-Request-Count`

Every request **reaching the Java lab origin** increments the counter and returns `X-Lab-Origin-Request-Count`.

- Running curl directly twice increments the counter because both requests reach the origin; **there is no HTTP response cache in between**.
- If a proper caching proxy sits in front of `/public`, the proxy can return the stored response on a HIT; the origin receives no second request. Yet the cached response may carry **the counter value saved from the first request**, rather than incrementing on cache HITs.
- The counter is a **custom diagnostic header for observation only**, not an HTTP cache diagnostic standard.
- For `/profile`/`/sensitive`, a compliant shared cache must not store, so there should be no shared cache HITs.
- Never use the counter as standalone proof of security; inspect actual proxy config, cache status/logs, and auth behavior.

### 13.4. Protocol and production limits of this code

- Demo tokens use exact string comparison; **not a production auth mechanism**.
- `/public-with-auth` returns the **exact same public body despite having a token**, illustrating that data publicity decisions and HTTP authorization constraints are separate layers. Never copy this pattern to real endpoints if output varies by user.
- `If-None-Match` checks only **a single exact strong ETag string**. Production must handle weak comparisons, ETag lists, wildcard `*`, conditional priority, and other HTTP methods.
- `Vary: Authorization` on private endpoints illustrates variant matching inside caches permitted to store; **it does not make profiles shared-cacheable**.
- `Date` may be added by the HTTP server/framework; do not use an arbitrary timestamp in place of the cache age algorithm.
- `304` uses the no-content path and writes no JSON body.
- Body `Content-Length` is computed from **UTF-8 byte count**, not character count.
- There is no caching proxy, disk storage, key lookup, invalidation, freshness calculation, or production hardening in this program.
- `Executors.newCachedThreadPool()` is for simple lab use only, not production server resource control.

## 14. Hands-on on the lab: distinguishing public, private, and no-store

### 14.1. Public GET by language

**Linux/macOS:**

```bash
curl -i -H 'Accept-Language: vi' \
  http://127.0.0.1:8096/public

curl -i -H 'Accept-Language: en' \
  http://127.0.0.1:8096/public
```

**Windows PowerShell:**

```powershell
curl.exe -i -H "Accept-Language: vi" "http://127.0.0.1:8096/public"
curl.exe -i -H "Accept-Language: en" "http://127.0.0.1:8096/public"
```

Expect two `200` responses containing:

```http
Cache-Control: public, max-age=30, s-maxage=120
Vary: Accept-Language
```

Body and `ETag` differ between vi and en. A caching proxy placed in front of the origin **may** store both variants if eligible, yet must not return the vi body for an en request just because the URI matches.

### 14.2. Public body on a request carrying Authorization

```bash
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8096/public-with-auth

curl -i -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8096/public-with-auth
```

This demo endpoint's body is **identical by design**, containing no per-user data. The response has `Cache-Control: public, max-age=30, s-maxage=120`.

**Right interpretation:** HTTP defines conditions allowing shared caching of exchanges containing `Authorization` when response directives permit it. In production, you must prove the representation is **genuinely shareable**; some CDN defaults still bypass requests carrying Authorization. The lab has no CDN, so **both commands still hit the origin handler**.

**Never infer:** “With `Authorization`, just add `public` and every API caches safely.”

### 14.3. Profiles A and B are private

```bash
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8096/profile

curl -i -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8096/profile

curl -i http://127.0.0.1:8096/profile
```

Expected results:

| Request | Status | Cache-Control | Body |
| --- | --- | --- | --- |
| Bearer demo-a | `200` | `private, max-age=30` | User A JSON |
| Bearer demo-b | `200` | `private, max-age=30` | User B JSON |
| No bearer | `401` | `no-store` | Error JSON |

The first two GETs share the **same URI yet differ in identity**. `private` blocks shared caches from storing the full response, while the browser must manage local cache state per user. If a shared proxy returns A's body to B, that is a **critical bug**.

### 14.4. `private, no-cache` and `304`

```bash
# First response 200, ETag scoped to user A.
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8096/profile-validate

# Send validator A yourself: gets 304 no-content in lab.
curl -i -H 'Authorization: Bearer demo-a' \
  -H 'If-None-Match: "profile-A-v1"' \
  http://127.0.0.1:8096/profile-validate

# Use A's ETag with user B: selected representation differs.
curl -i -H 'Authorization: Bearer demo-b' \
  -H 'If-None-Match: "profile-A-v1"' \
  http://127.0.0.1:8096/profile-validate
```

Expected:

- First: `200`, `Cache-Control: private, no-cache`, and `ETag: "profile-A-v1"`.
- A with matching ETag: `304` with no content.
- B with A's ETag: `200` with B's body and `ETag: "profile-B-v1"` in the lab's simple parser.

**`304` contains no JSON**; a real private cache needs **the matching stored body for A** to combine with the validation result. Never serve A's body to User B.

### 14.5. `no-store` endpoint

```bash
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8096/sensitive

curl -i -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8096/sensitive
```

The response has `Cache-Control: no-store`. Even though the lab returns `"demo-only"` with no real balance, the policy meaning is **HTTP caches must not store the response**. `no-store` does not erase data if the app deliberately writes to logs or JavaScript state.

### 14.6. PowerShell commands for per-user tests

```powershell
curl.exe -i -H "Authorization: Bearer demo-a" "http://127.0.0.1:8096/profile"
curl.exe -i -H "Authorization: Bearer demo-b" "http://127.0.0.1:8096/profile"
curl.exe -i -H "Authorization: Bearer demo-a" -H 'If-None-Match: "profile-A-v1"' "http://127.0.0.1:8096/profile-validate"
curl.exe -i -H "Authorization: Bearer demo-a" "http://127.0.0.1:8096/sensitive"
```

Use only the demo tokens in the source; never swap in real tokens when recording or sharing terminal output.

### 14.7. Request `no-cache`/`no-store` do not rewrite origin policy

```bash
# Request directive requiring validation before reusing stored response.
curl -i -H 'Cache-Control: no-cache' \
  http://127.0.0.1:8096/public

# Request directive forbidding caches from storing this exchange.
curl -i -H 'Cache-Control: no-store' \
  http://127.0.0.1:8096/public
```

**The Java origin is not a cache**, so it still returns `public, max-age=30, s-maxage=120`. Request directives do not force the origin to modify response headers. Intermediary caches are where lookup/store/reuse rules apply.

### 14.8. Origin request counter and HIT

```bash
curl -sS -D - -o /dev/null \
  http://127.0.0.1:8096/public
curl -sS -D - -o /dev/null \
  http://127.0.0.1:8096/public
```

`X-Lab-Origin-Request-Count` increments because **the origin received two requests**. No cache HIT happened in between.

To verify real shared HITs, place an authorized test staging caching proxy in front of the lab obeying origin directives, then observe:

1. The first public GET can MISS and hit the origin.
2. A subsequent public GET for the same variant, while fresh, can HIT and **not increment the origin counter**.
3. Private/no-store endpoints have **no shared storage/HIT**.
4. Token A/B and language vi/en never mix bodies.
5. Revalidation/conditional requests are handled properly.
6. Origin logs and proxy cache telemetry confirm it, rather than looking solely at response bodies.

A proxy can replay `X-Lab-Origin-Request-Count` straight from a stored response, so **an unchanged counter is only a clue, not complete proof**. Cross-check with actual cache logs.

## 15. Java HttpClient: connection reuse does not mean cached responses

JDK `java.net.http.HttpClient` can reuse connections, yet calling `send(...)` **does not automatically create a persistent browser-like HTTP response cache**. To demonstrate four routes emitting four policies, use the program below.

Create `PublicPrivateClient.java` in your practice directory:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class PublicPrivateClient {
    private static final String BASE = "http://127.0.0.1:8096";

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        fetch(client, "/public", null);
        fetch(client, "/profile", "Bearer demo-a");
        fetch(client, "/profile", "Bearer demo-b");
        fetch(client, "/sensitive", "Bearer demo-a");
    }

    private static void fetch(
            HttpClient client, String path, String demoToken)
            throws Exception {
        HttpRequest.Builder builder = HttpRequest.newBuilder(
                URI.create(BASE + path))
                .timeout(Duration.ofSeconds(5))
                .GET();

        if (demoToken != null) {
            builder.header("Authorization", demoToken);
        }

        HttpResponse<String> response = client.send(
                builder.build(), HttpResponse.BodyHandlers.ofString());

        System.out.println("URI: " + path);
        System.out.println("Status: " + response.statusCode());
        System.out.println("Cache-Control: " +
                response.headers().firstValue("Cache-Control")
                        .orElse("(absent)"));
        System.out.println("Vary: " +
                response.headers().firstValue("Vary")
                        .orElse("(absent)"));
        System.out.println("Origin counter: " +
                response.headers()
                        .firstValue("X-Lab-Origin-Request-Count")
                        .orElse("(absent)"));
        System.out.println("Body: " + response.body());
        System.out.println("---");
    }
}
```

Run after `PublicPrivateCacheLab` is up:

```bash
javac PublicPrivateClient.java
java PublicPrivateClient
```

Requests go to the **Java origin server**; no shared/private HTTP cache is implemented in the lab. Connections may be reused, yet that is strictly transport optimization.

**Never log tokens/bodies like this demo with real data.** This exercise uses fake credentials and fake JSON only.

A production HTTP cache also needs store eligibility, method/URI/`Vary` matching, freshness, `Date`/`Age`, `ETag`/`304`, `Authorization`, `Range`/`206`, private/shared scope, eviction, concurrency, and data safety. Never turn a simple `Map<URI, String>` into a shared multi-user cache.

## 16. Case studies: what happens when using the wrong storage scope?

### 16.1. CDN HIT on `GET /v1/me`

A shared cache had a cache-everything rule and returned User A's data to B.

**Analysis:** Not a cache performance win. This is a storage/reuse eligibility and authentication boundary failure. Halt shared caching on the route, purge, investigate blast radius, fix `private`/`no-store` responses and CDN rules; test two users.

### 16.2. Server emits `private` yet browser still caches profile

A `GET /profile` returns `Cache-Control: private, max-age=300` and the browser shows “from disk cache” on reuse.

**Analysis:** Valid when other conditions hold. `private` **does not forbid a private HTTP cache from storing**, only prevents shared caches from storing full responses. If the data is too sensitive to keep on disk, consider `no-store`.

### 16.3. Profile still appears after logout

User A logs out, B uses the same browser profile; UI still displays old data.

**Analysis:** Could come from browser HTTP cache, SPA state, service worker, or bfcache. `private` does not guarantee clearing on logout. Test identity transitions and design proper cleanup/`no-store`.

### 16.4. Response has `Set-Cookie` yet CDN HITs

A public landing page includes `Set-Cookie: experiment=...`. CDN config allows storage.

**Analysis:** HTTP has no blanket prohibition on caching solely due to `Set-Cookie`; vendor defaults vary. Check whether the cookie creates a session/personalization or gets replayed to another user. If sensitive, do not shared-cache that response.

### 16.5. CDN MISSes on a public asset carrying `public`

Origin emits `public, max-age=3600`, yet the CDN reports MISS for every request.

**Analysis:** Check storage eligibility, `Vary`/cache-key cardinality, `Set-Cookie` vendor bypasses, Authorization, TTL, status/size, capacity, request directives, and edge logs. `public` does not force a cache to store.

### 16.6. `Vary: Authorization` treated as a way to secure profiles

Team emits `Cache-Control: public, Vary: Authorization` for `/account` containing balances.

**Analysis:** `Vary` is secondary matching, **not authorization**. Shared caching of sensitive data requires proven end-to-end isolation; defaulting to `private`/`no-store` is safer. Never put raw tokens into keys/logs uncontrolled.

### 16.7. Public status page becomes personalized after deploy

Initially `/status` always returned identical public content and the CDN cached it for 10 minutes. A new release injects tenant name or feature flags per request.

**Analysis:** The representation contract changed while the old cache rule stayed shared. Review data classification, key/`Vary`/auth, purge, and rollout tests before allowing the response to stay public-cacheable.

### 16.8. Internal Redis data leaked despite accurate HTTP `private`

CDN does not cache profiles, yet the app uses Redis key `profile:42` missing tenant ID; another tenant also has user ID 42.

**Analysis:** `private` controls only HTTP response caches, not app caching bugs. Redis must key by authenticated tenant/scope and enforce permissions.

### 16.9. Qualified `private="Set-Cookie"` mistaken for blocking body

Origin emits qualified `private` on a page with user info JSON; team assumes the shared cache will not store the private body portion.

**Analysis:** The qualified form refers to **listed header fields**, not automatic redaction of a JSON body. Shared caches can store the remainder if eligible. Never use it for personalized bodies; use unqualified `private` or `no-store`.

### 16.10. Origin emits `public, no-store`

A response carries both directives.

**Analysis:** `no-store` forbids storage; `public` does not override that prohibition. The policy sends conflicting signals and should be fixed to avoid confusion across teams/caches.

### 16.11. Cached `404` leaks whether an account resource exists

A `404` on `/account/reports/42` varies by user, yet a proxy shared-caches it like a public 404.

**Analysis:** Negative responses can still be sensitive or part of authorization boundaries. Set appropriate `private`/`no-store`; evaluate error statuses/bodies, not just `200`.

### 16.12. Browser receives Vietnamese catalog despite requesting English

CDN stores public catalog yet omits `Vary: Accept-Language`.

**Analysis:** Storage may be valid, yet **variant selection/reuse failed**. Fix `Vary`/cache key, purge wrong variants, and verify origin content negotiation.

### 16.13. User gets `Age: 90` with browser `max-age=60`

CDN shared entry is fresh per `s-maxage=300`, yet browser receives a response already 90 seconds old.

**Analysis:** Browser does not reset a 60s TTL upon receipt from the CDN. Freshness is reuse permission at each cache tier, not “fresh starting from download time.”

### 16.14. CDN purged yet browser still shows old asset

Asset has `public, max-age=31536000, immutable` at an unchanged URL despite updated bytes.

**Analysis:** Purging the CDN does not wipe fresh browser local entries. Use content-hashed URLs and update references on deploy.

### 16.15. Origin sends `304` while browser sees `200`

CDN stored a public body, revalidated with origin, and received `304`; browser lacked the body so CDN returned `200` with the old body.

**Analysis:** Two different HTTP exchanges, no contradiction. `304` contains no new JSON content; the cache updates metadata per rules and uses its matching stored representation.

### 16.16. User thinks HTTP/3 automatically secures shared caches

Client connects via QUIC/HTTP/3 and HTTPS; CDN serves a `public` response holding user data.

**Analysis:** TLS/QUIC protect transport, **never stop a cache from selecting the wrong user's response**. `public`/`private`/`no-store` keep the exact same semantics in HTTP/1.1, HTTP/2, and HTTP/3.

### 16.17. `public` shared cache creates stale redirect

Origin `308 Location: /new` had a long TTL; after rollback back to `/old`, the CDN still holds the stored redirect.

**Analysis:** Redirect responses carry caching semantics, and following them creates a new request to the target URL. A TTL/purge/rollback policy is needed; never treat `public` as infinite reuse permission.

### 16.18. CDN HIT on big file yet user still downloads slowly

Shared cache HITs a 500 MB file with great TTFB, yet client connection is very slow.

**Analysis:** CDN saves origin hop/upstream bytes, not edge download. Measure TTFB/total time/bytes; support Range/`206` per semantics where appropriate.

### 16.19. User B sees A's name while app never violated HTTP cache

SPA holds User A's info in global state after logout; the `no-store` API behaved correctly.

**Analysis:** Do not blame the HTTP cache automatically; check client state and service workers. `no-store` does not clear JavaScript application RAM.

### 16.20. Shared cache policy changed yet old entries still exist

CDN held a stored public response before backend switched to `private`/`no-store`. Backend changed response headers at origin without purging old entries.

**Analysis:** Cache can keep serving the **stored response under old metadata** while fresh until revalidation/new fetch or purge. When switching from public to private due to sensitive data discovery, **bypass/purge urgently** per runbook rather than only changing origin headers.

## 17. Self-check questions

### Q1. Does `Cache-Control: public` mean everyone is authorized to read the data?

**No.** It is a response directive about conditional shared-cache eligibility, not authorization or data classification. The server must ensure body and headers are truly suitable for sharing.

### Q2. Does `Cache-Control: private` forbid browsers from storing the response?

**No.** Private HTTP caches may store when eligible. Unqualified `private` prevents **shared caches** from storing the full response.

### Q3. To keep sensitive info out of both browser HTTP cache and CDN, what should you pick?

Usually **`Cache-Control: no-store`**. TLS/auth, logging hygiene, and protection of other storage are still required.

### Q4. Is `no-cache` synonymous with `no-store`?

**No.** `no-cache` may allow storage yet forces successful validation before reuse; `no-store` forbids HTTP caches from storing the response.

### Q5. Does `public` guarantee the CDN must produce a HIT?

**No.** Method/status, `Authorization`, cache key, `Vary`, storage quota, vendor policies, and freshness still govern behavior. A cache may also choose not to store.

### Q6. Can a CDN store a `private, max-age=60` response?

**It must not store the full private response** under unqualified `private`. The browser can apply 60s freshness if cacheable at the private tier.

### Q7. Is `Vary: Cookie` an authorization mechanism for shared caches?

**No.** `Vary` assists variant matching in caches permitted to store; it does not verify identity or access control.

### Q8. Request has `Authorization`, response has `public`: is shared caching always safe?

**No.** HTTP has special rules for authorized requests and permitting directives, yet the application must prove the body is truly shareable. Never apply mechanically to personal profiles/balances.

### Q9. Can `s-maxage` affect shared caching of responses carrying Authorization?

**Yes**, under HTTP-defined conditions. That is why you should never casually attach `s-maxage` to personalized responses just to boost edge HITs.

### Q10. If a response has `Set-Cookie`, will every compliant CDN strictly refuse to cache it?

**There is no universal HTTP rule banning all caching solely due to `Set-Cookie`.** Vendor defaults may avoid caching. Emit explicit policy and verify session safety.

### Q11. How does unqualified `private` differ from `private="Set-Cookie"`?

Unqualified `private` forbids shared caches from storing the full response. The qualified form restricts storing **specific response header fields** in caches implementing those semantics properly; **it does not protect private fields inside a JSON body**.

### Q12. Does `private` wipe old HTTP caches when a user logs out?

**No.** Browser local caches and app state must be managed per session/user; the `private` directive is not a remote delete command.

### Q13. Does `Cache-Control: no-store` guarantee secrets stay out of logs?

**No.** HTTP cache policies do not govern application logs, memory, backups, or analytics.

### Q14. Do `public, max-age=60, s-maxage=300` give browser and CDN different freshness windows?

**Yes, potentially.** Browser/private cache uses `max-age=60`; shared cache uses `s-maxage=300` under eligible conditions, evaluated against `current_age`.

### Q15. Can a still-fresh public entry be used if `Vary: Accept-Language` mismatches?

**No.** Freshness does not turn a Vietnamese copy into a valid representation for an English request.

### Q16. Does `304 Not Modified` contain the full JSON body?

**No.** `304` is a validation response with no content; the cache needs a stored body matching the validator and request context.

### Q17. Is it necessarily an error when origin returns `304` yet browser receives `200`?

**No.** The CDN can revalidate upstream, keep the stored body, and return `200` with content downstream. They are two separate HTTP exchanges.

### Q18. Can a public cached response be a `404` or a redirect?

**Yes**, under HTTP caching rules. `404` can be negatively cached and `301/308` can create stale redirects; proper TTL/invalidation is needed.

### Q19. Does setting a 10-second TTL on a personalized public response eliminate cross-user leaks?

**No.** If a shared cache serves User A's data to B, the incident happens even within 10 seconds. Protect storage scope, auth, and cache keys.

### Q20. Does a new HTTP/3 connection change the meaning of `private`?

**No.** HTTP/1.1, HTTP/2, and HTTP/3 differ in framing/transport, yet cache directives keep identical HTTP semantics.

### Q21. Does a CDN cache HIT mean the browser uses no network?

**No.** The browser still receives the response from the CDN over the network; only a browser local HIT avoids network requests for that resource.

### Q22. Does `Age: 90` mean the origin took 90 ms to process?

**No.** `Age` is in seconds, describing the cache-estimated age of the response, not latency.

### Q23. Can a `public, no-store` response be cached because `public` comes first?

**No.** `no-store` forbids storage; ordering does not make the response cacheable. Fix the contradictory config.

### Q24. Can a cache genuinely storing no profile still return stale data from Redis?

**Yes.** HTTP caching and application data caching are separate. Redis needs isolation by authenticated scope and its own invalidation.

## 18. Design, testing, and response checklist

### 18.1. Before emitting `public`

1. **Data classification:** are body and response headers genuinely identical across users/tenants?
2. **Credentials:** does the request have `Authorization`/`Cookie`; does the origin vary output by them?
3. **Session:** does the response contain `Set-Cookie` or session-establishing info?
4. **Audience:** are other users permitted to receive the exact same representation under authorization rules?
5. **Method/status:** does the response have appropriate method/status cacheability?
6. **Cache key:** are method, target URI, host, query, `Vary`, and trusted partitions accurate?
7. **Freshness:** do `max-age`/`s-maxage` match business stale tolerance?
8. **Validator:** do `ETag`/`Last-Modified` update whenever the representation changes?
9. **Security:** have cache poisoning/deception, CORS, and forwarded headers been verified?
10. **Operational:** are logs, cache status, purge/rollback, and two-user/two-tenant tests in place?

### 18.2. Before emitting `private`

1. Do we **genuinely want the browser permitted to store the response**, or should we use `no-store`?
2. Is the data sensitive? Any secrets, balances, or access decisions?
3. Could user logout/account switching still expose old local responses?
4. Do request headers/URI/`Vary` isolate identity where needed inside the private cache?
5. Do `max-age`/`no-cache` match read-your-writes and data freshness expectations?
6. Do CDNs/reverse proxies respect unqualified `private`, or are cache-everything overrides active?
7. Have application state, service workers, bfcache, and local storage cleanup been tested?
8. If shared caching is misconfigured, is there a runbook to bypass and purge?

### 18.3. Before choosing `no-store`

1. Must HTTP caching genuinely be forbidden in **both private and shared caches**?
2. Which sensitivity level or consistency requirement drives this decision?
3. Can the system tolerate higher network/origin load compared to `private`/`no-cache`?
4. Does the backend have validators/caching in other application data layers, and do they enforce authorization properly?
5. Do logging, telemetry, error reporting, or browser state still persist the data?
6. Should HTTP security headers/cookie attributes and CSRF protections be added per app?
7. Have both direct origin and CDN-forwarded responses been tested?
8. Is there any secondary endpoint exposing the same data without `no-store`?

### 18.4. Quick selection table

| If the question is... | Answer/cache policy to evaluate |
| --- | --- |
| “Can every client share this response?” | `public` if truly public-safe and eligible for store/reuse |
| “May only the user's browser/private context store it?” | `private`, while also testing logout/user switch |
| “Want no HTTP cache at all to store it?” | `no-store` |
| “Okay to keep body yet must check before reusing?” | `no-cache` + appropriate validator |
| “Browser and CDN need different freshness?” | `max-age` for private, `s-maxage` for shared, if public-safe |
| “Multiple languages/content codings exist?” | Proper `Vary`/cache key, not just `public` |
| “Request carries Authorization?” | Apply shared caching constraints, auth, and data classification; never open public blindly |
| “Unexpected CDN HIT on a profile?” | Security priority: bypass/purge and investigate blast radius |
| “Browser still shows profile after logout?” | Inspect HTTP private cache, bfcache, service worker, and app state |
| “CDN not HITting despite public?” | Inspect storage policy, key, variants, credentials, vendor rules, and quota |
| “Newly created resource still 404?” | Negative caching, TTL, validation/invalidation |
| “Origin returns 304 yet client sees 200?” | Separate upstream/downstream exchanges and stored body |

### 18.5. Investigating a shared cache leak incident

If User/Tenant A's response could appear for B:

1. **Protect data first:** per runbook, temporarily bypass/disable shared caching on the affected route.
2. Purge exact keys/variants/regions per platform capability and monitor propagation.
3. Scope timeframe, URLs, response types, and affected identities/tenants.
4. Compare origin responses, edge responses, stored key/`Vary`, and request credentials.
5. Check `Cache-Control` on **previously stored responses**, not only headers of the current origin build.
6. Check CDN overrides, signed URLs, host forwarding, response `Set-Cookie`, and Authorization constraints.
7. Verify backend authorization and application data caches lack similar bugs.
8. Fix policy and add regression tests across multiple users/tenants/languages/status codes.
9. Maintain observability while **never putting PII/tokens into diagnostic logs**.
10. Follow organizational incident reporting/review procedures.

### 18.6. Measuring success without sacrificing correctness

Metrics should separate **private browser HIT**, **shared CDN HIT**, **upstream 304 revalidation**, **origin MISS**, request offload, byte offload, and p50/p95/p99 latency. For `no-store` or `private` endpoints carrying user data, **0 shared HITs** is usually the right behavior. Never use a blanket hit-ratio target to force every route into `public`.

## 19. Key points to remember

- **`public` is a signal permitting shared caching when eligible, not access permission or a data-safety certificate.**
- **Unqualified `private` prevents shared caches from storing full responses**, yet private/browser HTTP caches may store if other constraints hold.
- **`no-store` forbids HTTP caches from storing responses; `no-cache` allows storage yet requires validation before reuse.**
- **`Authorization` carries special shared-caching rules**; `public`/`s-maxage`/`must-revalidate` participate in standard-defined permitting cases, yet never prove the body is share-safe.
- **Cookie and Set-Cookie do not create a blanket universal cache ban**; explicit response policy and vendor config review are required.
- **`Vary` only helps select the right representation; it does not perform authorization.**
- **Qualified `private="field-name"` applies to header fields, not protecting fields inside a JSON body.**
- **Freshness, ETag/`304`, cache keys, and request directives still apply**, even once a response is permitted to be stored.
- **Browser HIT, CDN HIT, upstream `304`, and connection reuse are distinct mechanisms** for network/origin offload.
- **HTTP/1.1, HTTP/2, and HTTP/3 do not change caching semantics;** switching transport does not fix broken policies.
- **`private` does not wipe data on logout; `no-store` does not block logging or application state.**
- **Correctness and security outweigh HIT ratio**, especially cross-user/tenant leaks.

Ask three questions in strict order: **“Who is allowed to view this representation?”, “Which HTTP cache type is allowed to store it?”, and “Is the stored response allowed to be reused for this specific request?”**. Answering all three clearly lets you use `public` to offload genuinely public resources and `private`/`no-store` to keep personal data within proper bounds across the HTTP request–response journey.
