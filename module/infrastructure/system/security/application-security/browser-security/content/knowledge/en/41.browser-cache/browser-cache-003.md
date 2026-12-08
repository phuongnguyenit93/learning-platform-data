# Private response

## 1. What is a private response?

A **private response** is an HTTP response containing data intended for a specific user, account, or authenticated session. Examples include personal profiles, order history, account balances, HR records, inbox messages, private search results, or APIs returning permissions and settings for the logged-in user.

Browsers and delivery paths have multiple layers that store responses: the browser's private HTTP cache, shared proxy caches, CDN/reverse proxy caches, Service Worker Cache Storage, and application-managed data stores. If a private response is stored in a shared cache or replayed to another user, data can leak across sessions even when authentication and authorization on the origin server are completely correct.

The HTTP directive **private** means the response may be stored in a private cache (such as a browser cache) but must not be stored in a shared cache under HTTP caching rules. **private** does not mean the content is encrypted, unreadable by anyone else on the device, or automatically deleted upon logout.

When a sensitive response must not be stored in any HTTP cache, use **Cache-Control: no-store**. When you want the browser to retain a private copy while checking with the server before each reuse, use **Cache-Control: private, no-cache**. When private caching for a short period is acceptable, **Cache-Control: private, max-age=...** can be used if the data and business requirements tolerate that staleness.

This lesson examines how to classify responses, select cache policies, prevent data leaks through CDNs/proxies, handle cookies and Authorization headers, work with validators/304 responses, manage Service Workers and the back-forward cache, and verify behavior in practice.

### Learning outcomes

After this lesson, learners can:

1. Distinguish private caches, shared caches, CDN caches, Cache Storage, and browser history/BFCache.
2. Accurately explain `private`, `no-store`, `no-cache`, `max-age`, `s-maxage`, and `public`.
3. Select appropriate policies for profiles, APIs, personalized HTML, file downloads, and error responses.
4. Detect cache keys that fail to distinguish users or cookies.
5. Understand the role and limitations of `Vary`, `ETag`, `Last-Modified`, and `304` responses.
6. Configure origin servers, reverse proxies, and CDNs to bypass personalized responses.
7. Prevent Service Workers from storing private responses in Cache Storage.
8. Handle logout, account switching, and BFCache to avoid displaying stale data.
9. Test cache isolation between two accounts using DevTools.
10. Establish operational and monitoring checklists for private responses.

## 2. Cache layers in browsers and along the delivery path

Not every place that stores a response follows the same rules.

| Storage layer | Scope | Who decides? | Primary risk |
| --- | --- | --- | --- |
| Browser HTTP cache | Typically tied to browser profile/storage partition | HTTP caching directives and browser | Other users sharing the profile, stale data |
| Private proxy cache | Cache dedicated to one user/agent in some systems | Proxy implementation and HTTP policy | Misconfiguration, shared identity |
| Shared proxy cache | Shared across multiple users | HTTP directives and proxy configuration | User A's response served to User B |
| CDN/reverse proxy cache | Multiple requests through edge/origin shield | CDN headers and cache rules | Cache key omits cookies/authorization |
| Service Worker Cache Storage | Browser origin and storage partition | JavaScript in the Service Worker | Code manually saves private responses or serves wrong-account cache |
| IndexedDB/local storage | Origin/storage partition | Application | Personal data persists after logout |
| Back-forward cache (BFCache) | Document snapshot for fast Back/Forward | Browser lifecycle and policy | Old page restored after logout |

### 2.1. Private cache vs. shared cache

A private cache belongs to a single user agent, typically the browser cache in the current profile. A shared cache serves multiple users, such as a CDN or forward proxy. **private** prevents shared caches from storing the response under HTTP caching semantics, while still allowing private caches to store it if fresh.

### 2.2. A CDN is not a browser cache

CDNs can have independent configurations for cache keys, cookie forwarding, query strings, headers, and status codes. A CDN might be configured to ignore or override certain origin headers. Consequently, private responses from the origin must still be verified along the actual delivery path: do edge rules respect the headers, are API routes forced into cache, and do cache keys include all relevant variants?

For endpoints returning personal data, the safe default is usually to disable shared caching at the CDN/reverse proxy for that route and return `Cache-Control: private, no-store` from the origin. Only enable shared caching if the data is genuinely public or explicitly designed as a shared representation containing no personal information.

### 2.3. Cache Storage differs from HTTP cache

The Service Worker Cache API is a script-managed store. It does not automatically enforce full HTTP cache freshness/expiration semantics; the application decides when to put, match, update, and delete entries. Do not assume `Cache-Control: no-store` stops Service Worker code from explicitly calling `cache.put()`.

### 2.4. BFCache is not an HTTP cache

BFCache keeps a snapshot of the document for fast restoration when the user clicks Back/Forward. It can restore the DOM and JavaScript state of the previous page. `Cache-Control: no-store` is not a guaranteed mechanism for purging all snapshots across all browsers/versions. Sensitive pages must handle lifecycle restoration and verify the session before displaying data.

## 3. Choosing Cache-Control for private responses

`Cache-Control` is the primary response header describing how HTTP caches store and reuse responses. Understand the distinct meanings of each directive.

### 3.1. private

```http
Cache-Control: private
```

`private` allows private caches to store the response, while shared caches must not store it. It can be combined with `max-age`, `no-cache`, or other directives to control freshness/revalidation.

Use `private` when a response may be cached in the current user's browser, but must never be shared across a CDN/proxy. For example, an infrequently changing personal page might use `private, max-age=60` if up to that duration of staleness is acceptable.

`private` does not prevent same-origin JavaScript from reading the response, does not stop the user from opening DevTools, does not erase data on a shared machine, and does not protect against XSS.

### 3.2. no-store

```http
Cache-Control: no-store
```

`no-store` instructs both private and shared HTTP caches not to store the corresponding request/response. This is the right choice for sensitive data such as payment information, tokens, profile contents requiring storage restrictions, or responses containing confidential data per policy.

`no-store` is not a secure erase. It cannot delete previously stored copies, screenshots, clipboard data, logs, data written by JavaScript into IndexedDB or Cache Storage, or every browser-managed snapshot. It must be combined with application storage cleanup and log/telemetry controls.

### 3.3. no-cache

```http
Cache-Control: no-cache
```

The directive name is misleading: `no-cache` still allows caches to store the response, but requires revalidation with the server before reusing the stored copy. If the server returns `304 Not Modified`, the cache may use the previously stored body along with updated metadata.

Use `no-cache` when you want the browser to retain a private response copy while verifying permissions and freshness with the server before every reuse. For personal responses, it is commonly combined as `private, no-cache` to prevent shared cache storage.

### 3.4. max-age

```http
Cache-Control: private, max-age=60
```

`max-age` specifies how long the response remains fresh in seconds. During this window, the browser can serve the response from its private cache without contacting the origin. That means if a session is revoked or the user switches accounts, a still-fresh response might continue to be displayed unless the application re-checks state.

Only set `max-age` on private responses after evaluating the consequences of stale data. For permissions, payment statuses, or rapidly changing data, choose a short lifetime or require revalidation.

### 3.5. s-maxage

```http
Cache-Control: s-maxage=300
```

`s-maxage` targets shared caches and overrides `max-age`/`Expires` in shared caches. Do not use it on personal responses merely to boost performance. If a shared cache is permitted to store a response, you must prove the representation is genuinely safe to share across all requests matching the cache key.

Do not combine `private` expecting a shared cache to store under `s-maxage`; `private` explicitly forbids shared caches from storing the response. Design clear policies rather than stacking conflicting directives.

### 3.6. public

```http
Cache-Control: public, max-age=300
```

`public` permits shared caches to store a response even in scenarios where shared caching is normally restricted, such as responses to requests containing `Authorization` under the conditions of the HTTP caching specification. Use only when the representation is truly public and independent of user/session.

Never add `public` to profile responses simply to make the CDN cache faster. Never assume the `Authorization` header automatically creates a safe cache key or always prevents all shared caching.

### 3.7. must-revalidate and max-stale

`must-revalidate` requires caches not to serve a stale response if revalidation fails. This is important for responses where outdated data must not be served when the server is unreachable.

Do not allow stale fallbacks for permissions, account statuses, or data that could cause harm if outdated. Stale-related directives must be chosen based on data classification and threat model.

### 3.8. Quick comparison table

| Directive | May be stored? | May be reused without asking origin? | Shared cache |
| --- | --- | --- | --- |
| private | Private caches may store | If still fresh | Must not store |
| no-store | Must not be stored in HTTP caches | No | No |
| no-cache | May be stored | Must revalidate before reuse | May store unless forbidden by another directive |
| private, no-cache | Private caches may store | Must revalidate | Must not store |
| private, max-age=60 | Private caches may store | Yes, during the 60-second freshness window | Must not store |
| public, max-age=300 | May be stored | Yes, while fresh | May store |
| s-maxage=300 | May be stored if policy allows | Shared caches use this freshness | May store |

### 3.9. Commonly used policies

| Response type | Recommended policy | Rationale |
| --- | --- | --- |
| Sensitive profile/API | private, no-store | Do not want HTTP caches retaining data |
| Cacheable profile requiring per-use session check | private, no-cache | Store privately and revalidate |
| Personal dashboard tolerating brief staleness | private, max-age=30 or suitable duration | Balance performance and freshness |
| Login/callback/token response | no-store | Restrict storing credentials and authentication responses |
| Versioned public static asset | public, max-age=31536000, immutable | Immutable content, safe to share |
| Non-personalized public catalog | public, s-maxage=300 per CDN policy | Allow shared caching |
| Cookie/session-dependent response | private, no-store is usually a safe default | Avoid complex cache key dependencies |

These are starting points; the final policy must match your data classification and the capabilities of your target CDN/browsers.

## 4. Cache keys and cross-user response leakage risks

HTTP caches normally use the request method and target URI as the basis for identifying a response, with `Vary` specifying additional request headers that produce distinct representations. CDNs may add custom rules for cookies, queries, hosts, or headers. If the cache key fails to differentiate two users while the response depends on identity, User B may receive a response generated for User A.

### 4.1. Bug: cache key ignores cookies

Suppose both requests target the same URL:

```http
GET /api/profile HTTP/1.1
Host: app.example.com
Cookie: session=SESSION_ALICE
```

and:

```http
GET /api/profile HTTP/1.1
Host: app.example.com
Cookie: session=SESSION_BOB
```

If the CDN caches by URL while ignoring cookies/sessions, Alice's response may be returned to Bob. Authentication at the origin cannot save the situation when the CDN serves a cache hit without contacting the origin.

### 4.2. Do not rely on Vary: Cookie to fix private cache design

You may see a configuration like:

```http
Vary: Cookie
```

`Vary: Cookie` instructs HTTP caches to differentiate representations by the `Cookie` value. However, cookies are often large, change frequently, and include unrelated cookies; this creates huge numbers of cache variants and is easily bypassed by CDN configurations. Nor does it turn personal data into safe public data.

For session-dependent responses, the simpler and safer option is usually `private, no-store` combined with CDN bypass. If special caching is required, design explicit identity-scoped cache keys, access controls, and end-to-end tests; do not rely on a single `Vary` header.

### 4.3. Vary: Authorization

`Vary: Authorization` can differentiate the `Authorization` request header in Vary-compliant HTTP caches. However, not all CDNs cache or include `Authorization` in cache keys by default. Some systems ignore this header or apply custom cache policies.

Do not use `Vary: Authorization` as the sole mechanism to isolate sensitive responses. For personal APIs, disable shared caching and return `private, no-store`.

### 4.4. Set-Cookie does not automatically forbid caching

A response containing `Set-Cookie` is not automatically barred from being stored by HTTP caches. Never assume a cookie automatically makes a response `private` or `no-store`. Set explicit `Cache-Control` headers on responses containing sessions or personal data, and verify CDN/proxy behavior.

### 4.5. Query strings and cache keys

If personal data is selected via a query parameter, such as `/invoice?id=123`, ensure the cache key preserves all necessary query parameters. CDNs can be configured to strip certain query parameters to increase hit ratios. Never put access tokens, session IDs, or secrets in URLs; URLs can leak into history, `Referer`, logs, and cache keys.

### 4.6. Vary: Origin in dynamic CORS responses

If the server returns `Access-Control-Allow-Origin` based on the request `Origin`, the response must include `Vary: Origin` so caches differentiate variants. However, for private responses, `Vary: Origin` does not replace `private, no-store` or CDN bypass. CORS decides whether the browser exposes a response to scripts; cache isolation is a separate problem.

## 5. The Authorization header and shared cache rules

The HTTP caching specification contains special rules for requests carrying `Authorization`. A shared cache must not reuse a response for such a request unless the response explicitly carries a directive permitting it per the spec, such as `public`, `s-maxage`, or `must-revalidate` under the respective conditions.

This rule is an additional safeguard, not an application cache isolation architecture. CDNs may have custom overrides, and cookie-based session responses do not behave identically to `Authorization`-header responses. Always proactively return `Cache-Control: private, no-store` for user-specific endpoints.

### 5.1. An Authorization request does not automatically make responses private at every layer

The browser's private cache may store responses according to policy. Shared caches must obey HTTP spec constraints, though custom configurations can alter behavior. Never deduce solely from the presence of a Bearer token in a request that the response cannot be cached at the edge.

### 5.2. Do not cache login and token responses

The following endpoints should have explicit policies, typically `Cache-Control: no-store`:

- Token endpoints returning access/refresh/ID tokens.
- Login callbacks containing authorization codes or authentication payloads.
- Session creation/rotation endpoints.
- Logout and revocation responses.
- APIs returning credentials, recovery codes, or secrets.
- Error responses containing personal data or sensitive account state.

Additionally, redact sensitive queries/bodies/headers from access logs, tracing, analytics, and error reporting.

## 6. Cookies, authentication, and private responses

### 6.1. Cookies are not cache directives

Cookies govern how the browser sends session information to the server. Cookie attributes such as `HttpOnly`, `Secure`, `SameSite`, `Path`, and `Domain` do not replace `Cache-Control`.

- `HttpOnly` restricts JavaScript from reading the cookie.
- `Secure` restricts sending the cookie over HTTPS.
- `SameSite` controls certain cross-site cookie sending contexts.
- `Path`/`Domain` determine cookie scope.
- `Cache-Control` determines whether HTTP caches may store/reuse the response.

A cookie-authenticated response can still be cached if headers and cache configuration allow it.

### 6.2. Private responses should declare policy directly at the origin

Profile API example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept-Encoding

{"displayName":"Alice","email":"alice@example.test"}
```

There is no need to add `Vary: Cookie` if the response is not cached. Set the policy directly at the application/origin so intermediate proxies see and obey it; the CDN must still have appropriate bypass rules configured.

### 6.3. 401 and 403 responses also need cache policies

Error responses can leak account info, permissions, tenant details, or denial reasons. Certain statuses can be heuristically cached if no directive forbids it. Set `Cache-Control: no-store` or an appropriate policy on error responses for sensitive routes as well.

### 6.4. Redirects can also be cached

A redirect from a private endpoint to another page may be cached depending on status code and headers. Do not allow session/account-dependent redirects to be shared-cached. Set cache policies on `302`/`303`/`307`/`308` responses in authentication and account flows, and inspect redirect headers rather than only the final response.

## 7. Validators: ETag, Last-Modified, and 304

Validators allow caches to check whether a stored response is still valid. They are useful for reducing data transfer, but for private responses they must be bound to the right user and authenticated before returning `304`.

### 7.1. ETag

The server may return:

```http
HTTP/1.1 200 OK
ETag: "profile-alice-v7"
Cache-Control: private, no-cache
Content-Type: application/json
```

Next time, the browser sends a conditional request:

```http
GET /api/profile HTTP/1.1
If-None-Match: "profile-alice-v7"
Cookie: session=...
```

If the representation is unchanged and the user is still permitted to read it, the server returns:

```http
HTTP/1.1 304 Not Modified
ETag: "profile-alice-v7"
Cache-Control: private, no-cache
```

The browser may use the body stored in its private cache. A `304` response carries no body; it authorizes the cache to reuse the old representation.

### 7.2. Authenticate before returning 304

For private endpoints, the server must authenticate the session and check authorization before deciding to return `304`. If Alice's session was revoked, yet the server only compares the ETag and returns `304`, the browser may keep serving Alice's cached profile body instead of receiving `401`.

The proper order is: authenticate the current principal, verify permissions on the resource, determine the representation/version for that specific principal, and only then evaluate conditional headers to return `304` or `200`. If no longer authorized, return `401`/`403` with an appropriate cache policy; do not return `304`.

### 7.3. Validators must not be mistakenly shared across users

Do not use a global ETag for a resource whose representation depends on the user if the server does not differentiate identity. The ETag must correspond to the representation permitted for the current principal. Do not embed emails, user IDs, or secrets in plain, predictable ETags; validators should be opaque values.

### 7.4. Last-Modified

`Last-Modified` uses modification time as a validator. Its time resolution can be coarse and insufficient to distinguish multiple rapid updates. For private responses, authentication and authorization are still required before returning `304`. Never rely on client timestamps as the source of truth.

### 7.5. 304 does not mean the server can skip permission checks

`304` is an HTTP response issued by the server upon receiving a conditional request. It is not a signal that the browser may bypass authentication. If the server fails to verify the session/permissions during every revalidation, old responses can outlive access rights.

## 8. Service Workers and Cache Storage

### 8.1. The Cache API is an application-controlled store

A Service Worker can actively save any eligible response into Cache Storage using `cache.put()`. Never assume the browser will automatically reject saving a response just because `Cache-Control: private` or `no-store` is present. Worker code must classify requests and responses before storing them.

### 8.2. Bypassing private endpoints

Example Service Worker caching only the app shell/public assets while passing through account endpoints:

```js
const PUBLIC_CACHE = "public-shell-v3";

function isPrivateEndpoint(url) {
  return (
    url.pathname.startsWith("/api/account/") ||
    url.pathname.startsWith("/api/private/") ||
    url.pathname.startsWith("/session/") ||
    url.pathname.startsWith("/auth/")
  );
}

self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method !== "GET" || url.origin !== self.location.origin) {
    return;
  }

  if (isPrivateEndpoint(url)) {
    event.respondWith(fetch(request, { cache: "no-store" }));
    return;
  }

  if (url.pathname.startsWith("/assets/")) {
    event.respondWith((async () => {
      const cache = await caches.open(PUBLIC_CACHE);
      const cached = await cache.match(request);
      if (cached) return cached;

      const response = await fetch(request);
      if (response.ok && response.type === "basic") {
        await cache.put(request, response.clone());
      }
      return response;
    })());
  }
});
```

Route allowlists/denylists must reflect real APIs. Do not rely solely on path prefixes if the application has private endpoints on other paths or query parameters that alter data. When unsure whether a response is public, do not cache it.

### 8.3. Do not put private responses into a shared cache namespace

Do not do the following for user-specific endpoints:

```js
const response = await fetch("/api/account/profile");
const cache = await caches.open("app-cache");
await cache.put("/api/account/profile", response.clone());
```

A fixed cache name can persist after the user logs out or when a different account logs in. If the business genuinely requires offline private data, you must design account namespacing, an encryption/threat model, retention, cleanup, authorization on read, and avoid syncing queues under a different account. That is a dedicated offline data architecture problem, not a reason to cache every response.

### 8.4. fetch cache mode and Cache Storage are distinct

`fetch(request, { cache: "no-store" })` controls the request's interaction with the HTTP cache. It does not automatically remove responses already in Cache Storage, nor does it stop another part of the worker from calling `caches.match()`. Ensure routing for private endpoints neither reads from nor writes to Cache Storage.

## 9. CDNs and reverse proxies: configuring the delivery path

### 9.1. Bypass cache for private routes

For endpoints such as `/api/account/`, `/profile`, `/billing/`, or `/session/`, configure the CDN/reverse proxy not to cache responses. Route names are illustrative; policies should be driven by data classification, not just paths.

Principles:

- Bypass cache for authenticated/private routes.
- Do not ignore `Cache-Control: private` or `no-store` at the edge.
- Do not force caching of `200` responses merely to raise hit ratios.
- Do not strip cookies/`Authorization` from the cache key while still caching personal responses.
- Do not cache sensitive error responses.
- Inspect origin responses and edge responses independently.
- Purge caches if personal data is found to have been cached in error.

### 9.2. Illustrative Nginx reverse proxy configuration

```nginx
location ^~ /api/account/ {
    proxy_pass http://app_upstream;

    proxy_cache off;
    proxy_no_cache 1;
    proxy_cache_bypass 1;

    add_header Cache-Control "private, no-store" always;
}
```

This configuration illustrates bypassing cache in Nginx for a private route. `add_header ... always` ensures the header appears on many error responses as well; coordinate with upstream to avoid duplicate/conflicting `Cache-Control` headers. If Nginx is not the only cache layer, the CDN/edge must still be configured accordingly.

### 9.3. Inspecting CDN responses

Examine headers such as `Age`, `Via`, `X-Cache`, `CF-Cache-Status`, or provider-specific headers where available. They help identify `HIT`/`MISS`/`BYPASS`, though they are not uniform standards. Cross-check response bodies using two test accounts and verify whether requests actually reach the origin.

### 9.4. Do not purge by a single URL if the cache key has variants

If a CDN has cached an erroneous response, purging by URL alone may fail to clear all variants when the cache key includes queries, headers, cookies, or hosts. Follow the provider's purge tools, identify all relevant cache keys, and assess whether data was served to other users. If exposure is suspected, treat it as a security incident and revoke credentials/sessions as needed.

## 10. Header strategy by response type

A consistent policy should derive from data classification and freshness requirements.

| Response | Recommended headers | Notes |
| --- | --- | --- |
| Login page | Cache-Control: no-store | Avoid storing forms, nonces, and auth state |
| OAuth/OIDC callback | Cache-Control: no-store, Referrer-Policy: no-referrer | Do not cache code/state; sanitize URL |
| Token endpoint | Cache-Control: no-store, Pragma: no-cache if legacy compatibility needed | Do not log bodies containing tokens |
| Profile JSON | Cache-Control: private, no-store | Suitable when data is sensitive |
| Personal dashboard needing revalidation | Cache-Control: private, no-cache | Server checks auth before 304 |
| Hashed public JavaScript/CSS | Cache-Control: public, max-age=31536000, immutable | Use only with content-hashed URLs |
| Public image/catalog | Cache-Control: public, s-maxage=300 | Only when non-personalized |
| 401/403 response with account info | Cache-Control: no-store | Avoid storing sensitive errors |
| Private file download | Cache-Control: private, no-store or evaluated custom policy | Control downloads and shared caching |

No single header covers every storage layer. `Cache-Control` applies to HTTP caches; Cache Storage, IndexedDB, BFCache, browser extensions, and logs require separate controls.

## 11. Logout, account switching, and cache lifecycle

### 11.1. Logout does not automatically clear the browser HTTP cache

Revoking the server session and expiring cookies does not necessarily remove cached responses in the browser. For `private, max-age` responses, the browser may still serve fresh copies in some scenarios. For `private, no-cache` responses, the browser must revalidate; the server must reject it if the session is no longer valid.

For especially sensitive data, use `no-store` from the start. Do not wait until logout expecting the browser to wipe every cached copy.

### 11.2. Account switching

If the same browser profile logs in sequentially as Alice and then Bob:

- Clear Alice's user state and local cache namespace.
- Abort in-flight requests/refreshes belonging to Alice.
- Prevent late-arriving responses for Alice from updating the UI after Bob logs in.
- Never share cache keys for private data.
- Revalidate the session before displaying restored page snapshots.
- Never resume Alice's outbox/drafts under Bob's session.

### 11.3. Clear-Site-Data

Some browsers support the `Clear-Site-Data` response header to request clearing specific categories of origin data:

```http
Clear-Site-Data: "cache", "cookies", "storage"
```

This header has a broad scope, can wipe data belonging to other features on the same origin, and differs in browser support. Do not treat it as a per-account erase button; apply it only when its impact, scope, and compatibility are fully understood. It does not replace server-side revocation.

### 11.4. BFCache and page restore

A page can be restored on Back/Forward without issuing a new navigation request. Use `pageshow` to detect restoration and verify the session before rendering sensitive content:

```js
window.addEventListener("pageshow", async event => {
  if (!event.persisted) return;

  const response = await fetch("/session/status", {
    credentials: "same-origin",
    cache: "no-store"
  });

  if (!response.ok) {
    clearPrivateAppState();
    window.location.replace("/login");
  }
});
```

The session status endpoint must return a `no-store` response, validate the current session, and reveal no sensitive data. In real applications, avoid flashing old data before verification completes; hide private content until the session is confirmed.

## 12. Server response configuration examples

### 12.1. Express: uncached private response

```js
app.get("/api/account/profile", requireSession, async (req, res, next) => {
  try {
    const profile = await loadProfileForUser(req.user.id);

    res.set("Cache-Control", "private, no-store");
    res.set("Vary", "Accept-Encoding");
    res.set("Content-Type", "application/json");
    res.json(profile);
  } catch (error) {
    next(error);
  }
});
```

`requireSession` must authenticate the session; `loadProfileForUser` must query using the authenticated principal. Never accept a user ID from query parameters and return a profile without ownership checks.

### 12.2. Express: private response requiring revalidation

```js
app.get("/api/account/summary", requireSession, async (req, res, next) => {
  try {
    const summary = await loadSummaryForUser(req.user.id);
    const etag = createOpaqueUserScopedEtag(req.user.id, summary.version);

    res.set("Cache-Control", "private, no-cache");
    res.set("ETag", etag);

    if (req.fresh) {
      return res.status(304).end();
    }

    res.json(summary);
  } catch (error) {
    next(error);
  }
});
```

This is a conceptual example: middleware/framework settings must be configured to evaluate conditional responses properly and only after authentication/authorization. `createOpaqueUserScopedEtag` represents a helper generating an appropriate validator for the representation and user; do not copy-paste an undefined function into production. For real implementations, use the framework's ETag mechanism and verify middleware ordering.

### 12.3. Error handling with cache policies

```js
function privateApiError(res, status, message) {
  res.set("Cache-Control", "no-store");
  res.status(status).json({ error: message });
}

// Example after middleware has authenticated the request:
app.get("/api/account/private-report", requireSession, async (req, res) => {
  const report = await loadReport(req.user.id);

  if (!report) {
    return privateApiError(res, 404, "Report not found.");
  }

  res.set("Cache-Control", "private, no-store");
  res.json(report);
});
```

Apply cache policies to error paths as well. Never include stack traces, session IDs, or token details in error responses.

## 13. Lab: testing private responses with two accounts

The lab uses a staging/local application with two test accounts. The goal is to verify Alice's response is never served to Bob via the browser cache, Service Worker, or CDN.

### 13.1. Preparation

- Two independent test accounts: Alice and Bob.
- Two separate browser profiles or two independent private windows.
- DevTools Network with Preserve log enabled.
- A profile endpoint returning distinct markers per account.
- A staging CDN/reverse proxy if edge cache verification is needed.
- Never use real data or production tokens.

### 13.2. Checking response headers

Log in as Alice and call the profile endpoint. Check:

1. The response includes `Cache-Control: private, no-store` if policy prohibits storage.
2. No unexpected `public` or `s-maxage` directives appear.
3. The CDN reports `BYPASS`/`DYNAMIC` or no cache hit for the private route.
4. `401`/`403` responses also carry appropriate cache policies.
5. No `Age`/`HIT` indicates a personal response was served by a shared cache.
6. The Service Worker does not call `cache.put()` for private endpoints.

If the policy is `private, no-cache`, verify the browser sends `If-None-Match`/`If-Modified-Since` and the server authenticates before returning `304`.

### 13.3. Checking cache isolation

1. Log in as Alice in profile A and load `/api/account/profile`.
2. Record the response marker, e.g., `user=alice-test`.
3. Log out Alice and log in as Bob on the same endpoint.
4. Verify Bob receives `user=bob-test`, not Alice's body.
5. Test reload, Back/Forward, and opening a new tab.
6. Verify Cache Storage and IndexedDB do not contain Alice's private responses.
7. If a staging CDN cache exists, repeat through the same edge host and verify no cross-account `HIT` occurs.

Do not rely solely on using two different profiles; a shared CDN cache can serve both profiles through the same edge. Test through the CDN path whenever production uses a CDN.

### 13.4. Checking revalidation and 304

For an endpoint using `private, no-cache`:

- Call once to receive `200` and an `ETag`.
- Call a second time so the browser sends conditional headers.
- Verify the server checks session/authorization before returning `304`.
- Revoke Alice's session and resend the conditional request.
- Expected outcome is `401`/`403` with `no-store`, not `304`.
- Log in as Bob and verify ETag/representation does not reuse Alice's body.

### 13.5. Testing misconfigurations in staging

If an authorized test environment is available, create a demo route that intentionally omits cookies from the cache key and enables shared caching. Use two test accounts to observe cross-user response leakage risks, then fix it with bypass + `private, no-store` and purge all variants. Never run this on production or real user data.

## 14. Private response test matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| CACHE-PR-01 | Profile returns private, no-store | Browser/shared HTTP caches do not store response |
| CACHE-PR-02 | Profile returns private, no-cache | Private cache revalidates before reuse |
| CACHE-PR-03 | Profile returns private, max-age=60 | Only private cache reuses within freshness window |
| CACHE-PR-04 | Private response traverses CDN | CDN bypasses/does not store response |
| CACHE-PR-05 | CDN cache key omits cookie | Testing catches issue and configuration is rejected |
| CACHE-PR-06 | User Alice calls profile | Receives only Alice's data |
| CACHE-PR-07 | User Bob calls same URL | Does not receive Alice's response |
| CACHE-PR-08 | Response includes Set-Cookie | Cache policy is still explicitly configured |
| CACHE-PR-09 | Request includes Authorization | Do not rely on this header to assume cache safety |
| CACHE-PR-10 | Response includes Vary: Cookie | Do not treat Vary as a replacement for private/no-store |
| CACHE-PR-11 | CORS origin varies | Dynamic ACAO includes Vary: Origin |
| CACHE-PR-12 | Conditional request with ETag | Server authenticates before returning 304 |
| CACHE-PR-13 | Session revoked then revalidated | Returns 401/403 no-store, not 304 |
| CACHE-PR-14 | ETags across two different users | No validator collision/reuse of wrong representation |
| CACHE-PR-15 | 401/403 responses | Cache policy prevents storing sensitive info |
| CACHE-PR-16 | Private redirect 302/303 | Not stored and replayed cross-user by shared cache |
| CACHE-PR-17 | Service Worker handles private GET | Does not read/write Cache Storage for private routes |
| CACHE-PR-18 | Cache Storage holds public app shell | Public assets remain functional after logout |
| CACHE-PR-19 | Logout then account switch | Old account's local private state is cleared |
| CACHE-PR-20 | BFCache restore after logout | Session verified before displaying data |
| CACHE-PR-21 | Clear-Site-Data | Used only when scope and origin-wide impact are understood |
| CACHE-PR-22 | CDN shows Age/HIT | No cache hit appears for personal responses |
| CACHE-PR-23 | CDN has custom cache rules | Rules do not override private/no-store |
| CACHE-PR-24 | Purge after cache leak incident | All related cache variants are cleared |
| CACHE-PR-25 | Token/login/callback responses | Have no-store and credentials are not logged |
| CACHE-PR-26 | Network offline with private response | Stale data is not shown contrary to policy |
| CACHE-PR-27 | Query string changes representation | Cache key does not strip meaningful queries |
| CACHE-PR-28 | Browser shared profile | Private cache is not treated as a vault across OS users |
| CACHE-PR-29 | Private response stored in IndexedDB | Cleanup/retention follows account policy |
| CACHE-PR-30 | Origin sends correct headers but CDN alters them | Inspecting edge responses catches the discrepancy |

## 15. Common mistakes

| Misconception | Accurate understanding |
| --- | --- |
| private means cannot be cached anywhere | Private caches may still store it; shared caches must not |
| no-cache means do not store | May be stored, but must revalidate before reuse |
| no-store deletes all existing copies | Only instructs caches not to store the current response; not secure erase |
| Set-Cookie automatically prevents caching | Set-Cookie does not replace Cache-Control |
| Requests with Authorization always bypass CDNs | Must understand HTTP rules and actual CDN configuration |
| Vary: Cookie always isolates users | CDNs may ignore cookies; Vary does not replace private policies |
| Vary: Authorization is safe enough | No guarantee the CDN uses Authorization in its cache key |
| CORS prevents shared cache leaks | CORS controls browser response exposure, not cache isolation |
| Deleting cookies removes cached responses | HTTP cache and cookie store are two separate mechanisms |
| Logout clears BFCache automatically | Must handle page restore and verify session |
| Cache API automatically obeys no-store | Service Worker code must actively avoid storing |
| Origin returning private is sufficient | CDNs/reverse proxies may have overriding rules; verify at the edge |
| 304 needs no authentication because it has no body | Browser reuses old body; server must authenticate before returning 304 |
| Error responses need no cache policy | 401/403/redirects can be cached depending on status and headers |
| Private cache is a vault on shared machines | Users sharing the same browser profile can access stored data |

## 16. Implementation checklist

- [ ] Classify public, private, and secret responses.
- [ ] Default to `private, no-store` for APIs/HTML containing sensitive data when caching is unnecessary.
- [ ] Use `private, no-cache` when private caching is needed with mandatory revalidation.
- [ ] Only set `private, max-age` when a specific freshness window is acceptable.
- [ ] Never use `public` or `s-maxage` for personal representations.
- [ ] Set cache policies for `200`, `3xx`, `401`, `403`, and error paths.
- [ ] Never assume `Set-Cookie` automatically prevents caching.
- [ ] Bypass CDN/reverse proxy caching for authenticated routes.
- [ ] Verify the CDN does not ignore `Cache-Control` or key solely on URL.
- [ ] Do not rely on `Vary: Cookie`/`Authorization` to protect private responses.
- [ ] Use `Vary: Origin` when ACAO is dynamically selected, while keeping private policies intact.
- [ ] Authenticate and authorize before returning `304`.
- [ ] Never reuse ETags/bodies across different principals.
- [ ] Ensure Service Workers do not match/put private endpoints in Cache Storage.
- [ ] Clear IndexedDB, Cache Storage, and user state per account upon logout.
- [ ] Check BFCache restoration before displaying sensitive data.
- [ ] Never place tokens/session secrets in URLs, logs, analytics, or cache keys.
- [ ] Test with two accounts through the exact production CDN/reverse proxy path.
- [ ] Have a procedure to purge all cache variants if a cache leak occurs.
- [ ] Never treat `Cache-Control` as a substitute for authentication/authorization.

### Key takeaway

**Private responses must be protected across every layer capable of storing or replaying responses.** `private` blocks shared caches while allowing browser caches to store; `no-cache` requires revalidation; `no-store` prohibits HTTP caches from storing. CDN cache keys, cookies, `Authorization`, `Vary`, and `Set-Cookie` must be evaluated against actual configurations. The server must authenticate before returning `304`; Service Workers must avoid storing private responses; logout must address browser storage and BFCache. Test with two accounts end-to-end from the browser through the CDN to the origin.
