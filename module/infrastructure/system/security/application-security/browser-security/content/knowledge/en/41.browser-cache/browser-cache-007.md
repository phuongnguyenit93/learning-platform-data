# Sensitive response cache

## Lesson objectives

After this lesson, you will be able to:

- Distinguish the browser HTTP cache, shared caches/CDNs, service worker Cache Storage, and page state retained in memory.
- Select appropriate `Cache-Control` policies for responses containing personal information, account data, or session-bound content.
- Understand the differences among `no-store`, `no-cache`, `private`, `public`, `max-age`, `s-maxage`, and `must-revalidate`.
- Identify why `Set-Cookie`, requests with `Authorization`, or CORS do not automatically guarantee safe caching of sensitive responses.
- Prevent User A's data from appearing in User B's session via the browser cache, CDN, Cache API, or service worker.
- Test caching across login, logout, account switching, session expiration, and Back/Forward navigation.

## 1. Why do sensitive responses need dedicated cache policies?

Web applications frequently return responses containing data that only a specific user or privilege group is allowed to see—such as personal profiles, transaction histories, HR records, health data, internal reports, or administrative content. These responses can traverse multiple cache layers before rendering in the browser.

If a cache uses the wrong key or retains a response too long, another user may see stale data after logout, account switching, or sharing a device. A misconfigured CDN can even serve one person's response to another person's request. This flaw usually stems not from missing authorization checks at the endpoint, but from a cache returning a stored response before the request ever reaches the application.

Treat caches as part of the data path:

```mermaid
flowchart LR
  B[Browser] --> SW[Service worker interception]
  SW --> C[Cache Storage]
  SW --> N[Fetch / network]
  N --> H[Browser HTTP cache]
  H --> CDN[CDN / reverse proxy]
  CDN --> API[Application API]
  API --> DB[(Database)]
```

This diagram illustrates common layers; actual ordering varies by architecture. A service worker can intercept a request before it reaches the network, a CDN can sit in front of multiple backend services, and the browser can hold a page in the Back/Forward Cache (BFCache) without issuing a new request.

For sensitive responses, the question is not just "does the server authenticate?" but also "are intermediate layers allowed to store the response, does the cache key properly distinguish users, and when permissions change, can old responses still be served?".

## 2. Cache types to distinguish

| Type | Scope | Primary risk |
| --- | --- | --- |
| Browser HTTP cache | Private HTTP cache of a browser profile; reusable across tabs in the same environment. | Data remains on the device after logout or when switching accounts. |
| Shared cache | Proxy, gateway, or cache shared across multiple users. | Personal responses mistakenly served to other users if configuration and keys are wrong. |
| CDN/reverse proxy cache | Edge cache or cache in front of application servers. | Cache rules may strip cookies, authorization, or headers marking private responses. |
| Cache Storage | Cache store managed by the application/service worker via the Cache API. | Code may store private responses even when HTTP cache headers forbid storage. |
| Framework/application cache | In-process cache, Redis, or application data-layer cache. | Cache key lacks user/tenant/permission context or lacks invalidation on permission changes. |
| Back/Forward Cache (BFCache) | In-memory page snapshot for instant Back/Forward navigation. | Stale page can be restored without re-calling APIs or re-rendering from the server. |

These layers obey different rules. `Cache-Control` is the primary mechanism for HTTP caching, but it does not replace logic controlling Cache Storage written explicitly by JavaScript. Clearing the browser HTTP cache also does not automatically clear Redis, CDNs, or data currently held in page memory.

## 3. HTTP caching and Cache-Control

The server sends `Cache-Control` in the response to instruct caches on how to store and reuse the representation. For sensitive data, understand each directive precisely.

### 3.1. `no-store`

`no-store` instructs caches not to store the associated request/response under HTTP caching rules. This is the right choice for responses containing secrets, sensitive personal data, tokens, payment pages, or responses the organization wants excluded from HTTP caches.

```http
Cache-Control: no-store
```

`no-store` does not mean the data vanishes from memory, the DOM, screenshots, the clipboard, logs, or systems to which the application sends it. Nor does it stop a service worker from calling `cache.put()` to store the response. Therefore, combine HTTP cache configuration with explicit policies in the service worker, CDN, and application.

### 3.2. `no-cache`

`no-cache` permits caches to store the response, but requires revalidation with the server before reusing the stored response for subsequent requests. The directive name is misleading: it does not mean "do not store."

```http
Cache-Control: no-cache
```

When a response has a validator such as `ETag` or `Last-Modified`, the browser can send a conditional request (`If-None-Match` or `If-Modified-Since`). The server returns `304 Not Modified` if the representation remains valid. For sensitive responses, the server must authenticate the session and verify authorization before returning `304`; never validate an old response solely by ETag while ignoring current identity.

### 3.3. `private`

`private` allows the user's private cache (typically the browser cache) to store the response, while instructing shared caches not to store it.

```http
Cache-Control: private, max-age=60
```

This directive fits when a response is personalized yet the product accepts short-lived browser caching. Remember that a browser profile can be used by multiple people on the same device; `private` does not mean only the current user account can access the data. If the user logs out or switches accounts while the response is still fresh, the browser may reuse the stored copy without asking the server.

### 3.4. `public`

`public` permits a response to be stored in shared caches even in scenarios where caching might otherwise be disallowed, such as responses paired with requests carrying `Authorization` under HTTP caching conditions.

```http
Cache-Control: public, max-age=300
```

Never use `public` for personal responses or session-dependent responses merely to improve performance. A CDN could serve the stored copy to many users.

### 3.5. `max-age` and `s-maxage`

- `max-age=N` specifies how long the response is considered fresh in seconds.
- `s-maxage=N` sets the freshness lifetime for shared caches and overrides `max-age` in shared caches.

Example:

```http
Cache-Control: public, max-age=60, s-maxage=300
```

This example fits public content suitable for CDN caching. For sensitive responses, never set `s-maxage` or `public` unless an explicitly permission-aware cache architecture has been designed and its risks accepted.

### 3.6. `must-revalidate`

`must-revalidate` forbids caches from serving a stale response without revalidating with the server. It helps when a response may be stored, yet must never be reused after freshness expires without origin confirmation.

```http
Cache-Control: private, max-age=0, must-revalidate
```

For personal responses, `private, no-cache` usually expresses more clearly that the browser may retain a copy but must revalidate before use. When no HTTP copy should be retained at all, use `no-store`.

## 4. Choosing policies for sensitive responses

Policies should reflect sensitivity and tolerance for stale data.

| Response type | Starting policy | Rationale |
| --- | --- | --- |
| Passwords, tokens, auth data, reset links | `Cache-Control: no-store` | Prevent HTTP caches from retaining credentials or sensitive responses. |
| Personal profiles, financial/medical data, admin content | `Cache-Control: no-store` | Reduce risk of responses lingering in cache after logout or account switch. |
| Less-sensitive personalized APIs needing revalidation | `Cache-Control: private, no-cache` | Browser may store, but must check with server before reuse. |
| Private content reusable for a very short window | `Cache-Control: private, max-age=30` (only if threat model permits) | Avoids shared cache; still creates a stale window in the browser. |
| Public CSS/JS/fonts/icons with versioned URLs | `Cache-Control: public, max-age=31536000, immutable` | Non-personalized static assets can be cached long-term. |
| Public HTML shell | Depends on update cadence; usually revalidate or short lifetime | Prevents browsers from keeping old HTML pointing to deleted assets. |

For sensitive data, prefer `no-store` on API responses and associated HTML. If offline support is required, separately define which data may be stored along with encryption, partitioning, retention, logout cleanup, and authorization rules; never accidentally dump private responses into Cache Storage just to enable offline mode.

Example personal API response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache
Vary: Accept-Encoding

{"accountId":"acct-demo","balance":1250}
```

`Pragma: no-cache` can be added for compatibility with older HTTP/1.0 caches. `Cache-Control` remains the primary mechanism for modern HTTP. Do not add arbitrary `Expires` headers when `no-store` is already applied; if legacy compatibility requires one, use a valid HTTP-date value and verify actual cache behavior.

## 5. Authorization, cookies, and Set-Cookie do not automatically protect caches

Several common assumptions lead to vulnerabilities:

- A request carrying `Authorization` does not mean every cache automatically handles it safely. Shared caches have rules restricting reuse of responses to `Authorization` requests, yet response directives like `public`, `s-maxage`, or `must-revalidate` can permit shared caching under standard conditions. Declare explicit policies instead of relying on defaults.
- Authentication cookies do not automatically make responses uncacheable. Caches/CDNs can be configured to strip cookies or key by URL; if a personal response is stored, data can be served in the wrong context.
- The `Set-Cookie` header is not itself a universal cache-forbidding directive. Responses containing `Set-Cookie` can still be cached under applicable rules and configurations.
- `Vary: Cookie` is not a replacement for `private` or `no-store`. It keys caches on `Cookie` values, causing huge cardinality; CDN rules may also ignore or normalize this header.
- CORS governs which origins' JavaScript may read responses. CORS does not stop browsers, proxies, or CDNs from storing responses improperly.

For endpoints requiring authentication, set `Cache-Control: no-store` or an evaluated private/revalidation policy. Concurrently configure CDNs/reverse proxies not to cache those routes. Never infer automatic cache safety merely because a response sets a cookie or an API uses bearer tokens.

## 6. Vary and cache keys

HTTP caches typically use the method and target URI as the main part of the cache key. `Vary` adds request headers on which the representation depends. Example:

```http
Vary: Accept-Encoding
```

If a response changes by `Origin`, the server typically needs:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

If the cache fails to differentiate origins, a CORS response generated for Origin A may be reused in Origin B's context. `Vary: Origin` helps caches distinguish representations by that header, though the server must still allow only valid origins.

For personal responses, never construct cache keys from client-supplied `userId` or `tenantId` values. If a system has a specific reason to cache personal data in a server-side cache, the key must derive from authenticated identity and include tenant, permission/version, and all factors altering the representation. Invalidation is required whenever permissions, membership, or data change. Standard browser HTTP caches are not an appropriate place to implement complex authorization logic.

## 7. Conditional requests and validators on private data

`ETag` and `Last-Modified` help caches check whether a representation has changed. For personal responses, validators must be bound to the right representation and the right principal/tenant context.

Example:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "account-acct-demo-v12"
Content-Type: application/json
```

When the browser sends:

```http
GET /api/account HTTP/1.1
If-None-Match: "account-acct-demo-v12"
Cookie: __Host-session=...
```

The server must authenticate the session, identify the current user and permissions, and only then decide whether to return `304 Not Modified`. If the user logged out or switched accounts, the server must never return `304` simply because the validator matched the browser's old copy. If representations vary per user, validators must avoid collisions across users and must not leak sensitive info through ETag values.

Never embed emails, account numbers, tokens, or personal data directly in ETags. Use opaque validators and ensure revalidation always passes through authorization checks.

## 8. Caching in the Fetch API

The Fetch API offers `Request.cache` to control a request's interaction with the browser HTTP cache. Common values:

| Value | General behavior |
| --- | --- |
| `default` | Uses cache if response is fresh; if stale, may revalidate and update. |
| `no-store` | Neither reads from nor updates the HTTP cache for this request. |
| `reload` | Does not serve existing cached copy; fetches via network and updates cache per rules. |
| `no-cache` | May read stored entry, but forces revalidation before use. |
| `force-cache` | Prefers cache, even stale entries; hits network only when no matching entry exists. |
| `only-if-cached` | Uses cache only; if no matching entry exists, may fail with gateway timeout. Usable only with `mode: "same-origin"`. |

Example calling a sensitive API:

```js
const response = await fetch("/api/account", {
  method: "GET",
  credentials: "same-origin",
  cache: "no-store",
  headers: {
    Accept: "application/json"
  }
});
```

`cache: "no-store"` is a client-side choice for the browser HTTP cache. The server should still return `Cache-Control: no-store` so intermediate HTTP caches also receive the directive. If a service worker intercepts the request, worker code can still fetch the response and write it into Cache Storage; audit that path separately.

Never use `force-cache` on private APIs just to reduce requests. It can return stale data without checking the current session. `no-cache` is useful when revalidation is desired; `no-store` fits when HTTP caches must not retain the response.

## 9. Cache Storage and Service Workers

The Cache API is an application-managed store. It does not automatically enforce full HTTP caching directives like the browser HTTP cache. A service worker can call `cache.put()` to store a response received by the application, even when that response carries `Cache-Control: no-store`. Therefore, never assume setting a header prevents Cache Storage writes.

Example allowlist policy caching only public static assets:

```js
const STATIC_CACHE = "app-static-v4";
const STATIC_URLS = [
  "/assets/app.4f2a.js",
  "/assets/app.8b31.css",
  "/assets/logo.2c10.svg"
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(STATIC_CACHE);
    await cache.addAll(STATIC_URLS);
  })());
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method !== "GET" || url.origin !== self.location.origin) {
    return;
  }

  if (url.pathname.startsWith("/api/private/")) {
    // Private APIs always go to the network; never call cache.match/put.
    event.respondWith(fetch(request, { cache: "no-store" }));
    return;
  }

  if (STATIC_URLS.includes(url.pathname)) {
    event.respondWith((async () => {
      const cache = await caches.open(STATIC_CACHE);
      return (await cache.match(request)) || fetch(request);
    })());
  }
});
```

This example illustrates an allowlist for static assets and cache bypass for private APIs. Real applications must handle network errors, cache updates, URLs with queries, asset versioning, and service worker scope. Never cache all GET responses under a blanket rule.

If the product requires offline support for personal data, design a dedicated offline store with explicit decisions: which data may be stored, how it is partitioned by account/tenant, retention duration, how account switching and logout are handled, whether at-rest encryption is applied, and how permissions are synced/revoked. Client-side encryption does not protect data from XSS if same-origin malicious scripts can invoke decryption logic or read decrypted data.

## 10. Logout and account switching

Logout does not automatically clear the browser HTTP cache, Cache Storage, IndexedDB, or in-tab state. If private responses were permitted to be cached, data can linger in the browser profile after the session is revoked.

For applications without offline requirements for personal data, a simpler and safer policy is:

1. Server returns `Cache-Control: no-store` on sensitive APIs and HTML.
2. CDN/reverse proxy bypasses caching for authentication endpoints and personal routes.
3. Service worker never stores responses from private APIs in Cache Storage.
4. Logout revokes the server-side session and expires cookies.
5. Frontend clears in-memory state, closes realtime connections, and clears application-created private caches/storage.
6. Other tabs receive the logout signal and call an API to verify the session has ended before displaying data.

Example synchronizing logout across tabs:

```js
const authChannel = new BroadcastChannel("app-auth");

function finishLogout() {
  clearInMemoryUserState();
  clearPrivateApplicationCaches();
  authChannel.postMessage({ type: "logout" });
  window.location.replace("/login");
}

authChannel.addEventListener("message", ({ data }) => {
  if (data?.type !== "logout") return;
  clearInMemoryUserState();
  clearPrivateApplicationCaches();
  window.location.replace("/login");
});
```

Cross-tab messaging only synchronizes the UI. The server must still reject revoked sessions. Never transmit tokens or personal data over `BroadcastChannel`.

## 11. Back/Forward Cache and data remaining in memory

BFCache holds a snapshot of a page so the browser can restore it instantly when the user clicks Back/Forward. Unlike the browser HTTP cache, restoring from BFCache can revive the DOM and JavaScript state without sending a new document fetch.

Consequently, a user may log out in another tab or flow, click Back, and see the previous UI restored. That does not mean the server session is still valid, yet the UI may display stale data until the application re-checks state.

Example check upon page restoration:

```js
window.addEventListener("pageshow", async (event) => {
  if (!event.persisted) return;

  const session = await fetch("/api/session", {
    credentials: "same-origin",
    cache: "no-store"
  });

  if (!session.ok) {
    clearInMemoryUserState();
    window.location.replace("/login");
    return;
  }

  await refreshSensitiveView();
});
```

Adjust this example to your application. The session endpoint must verify the active session; `refreshSensitiveView()` must reload data under current authorization. You can hide or mask sensitive content until verification completes. Never rely on `Cache-Control: no-store` as a universal guarantee that browsers will exclude the page from BFCache; BFCache behavior varies across browsers/versions and exceptions exist.

Even when the HTTP cache stores nothing, data can still remain in memory, the DOM, the JavaScript heap, screenshots, or the clipboard. Cache policies do not replace application data cleanup and shared-device controls.

## 12. Server and CDN configuration

### 12.1. Node.js/Express example

Policies can be applied to sensitive routes via middleware:

```js
function noStoreSensitiveResponse(req, res, next) {
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("Pragma", "no-cache");
  res.setHeader("Expires", "Thu, 01 Jan 1970 00:00:00 GMT");
  next();
}

app.get("/api/account", noStoreSensitiveResponse, authenticateSession,
  async (req, res) => {
    const account = await accountService.getForUser(req.user.id);
    res.json(account);
  }
);
```

Middleware should run for every response on the route, including authorization errors, redirects, and business errors. In practice, apply the policy at the router or reverse proxy so no error branch omits the headers. Never cache error responses containing internal details or user-specific data.

### 12.2. Reverse proxy/CDN

For private routes, configure the CDN/reverse proxy to bypass caching by path and authentication policy. Conceptual example:

```text
/api/private/*   -> bypass cache, respect origin Cache-Control
/account/*       -> bypass shared cache
/assets/*        -> cache public, versioned, immutable
```

Rule names and precedence depend on the CDN provider. Check cache keys, origin response headers, cookie forwarding, `Authorization` handling, stale response policies, and cache purging. Do not rely on a single path rule if personal endpoints can be reached via aliases or alternate routes.

If the CDN uses proprietary headers such as `CDN-Cache-Control` or `Surrogate-Control`, understand the precedence between CDN headers and the `Cache-Control` sent to browsers. CDN rules can override or strip origin directives; verify actual response headers and cache statuses in the deployment environment.

## 13. Testing sensitive response caching

Execute in staging/local with two test accounts A and B. Never use real personal data.

| Scenario | How to test | Expected outcome |
| --- | --- | --- |
| Personal response has no-store | Call account API, inspect response headers, and repeat request. | Response has `Cache-Control: no-store`; not reused from HTTP cache. |
| CDN mis-caches response | Log in as A, call personal endpoint; then call same URL as B. Inspect `Age`, `X-Cache`, or equivalent. | CDN bypasses cache; B never receives A's data. |
| Cookies do not block caching | Inspect responses with `Set-Cookie` and observe cache behavior in lab. | Cache policy is explicitly set via headers/rules, not assumed from Set-Cookie. |
| Authorization responses | Call API with bearer token via test proxy. | Shared cache does not store/reuse sensitive responses per policy. |
| `private` and `no-cache` | Let browser store private response, then re-request after session change. | Browser revalidates; server checks session/authorization before returning 304. |
| Service worker Cache Storage | Call private API, then inspect Application → Cache Storage. | No private responses stored in application-managed caches. |
| Account switch | A views data, logs out, B logs into same browser profile and reopens URL. | None of A's data appears; API returns B's data after session verification. |
| Back/Forward | Open sensitive page, log out in another tab, then click Back. | Application masks old data and verifies session on page restore. |
| Offline | Open personal API, disconnect network, and reload. | Stale personal data is not served from Cache Storage outside approved offline policy. |
| 304 responses | Send request with `If-None-Match` after changing user/session. | Server does not return 304 based on the previous principal's validator. |
| Error/redirect responses | Trigger 401, 403, 302, and server errors on personal routes. | Sensitive responses carry proper cache policies; redirects do not leak data. |

### 13.1. Observing in DevTools

In the Network panel:

1. Toggle "Disable cache" on/off to understand the difference between cached requests and network reloads. This option takes effect only while DevTools is open and does not test production policy.
2. Select responses and inspect `Cache-Control`, `Expires`, `ETag`, `Last-Modified`, `Age`, `Vary`, `Set-Cookie`, and CDN cache headers.
3. Check the Size/Transferred column or notices like "from memory cache"/"from disk cache" when displayed by the browser.
4. Open Application → Cache Storage to inspect caches created by service workers/apps.
5. Open Application → Service Workers and test bypass for network to compare network paths.
6. Use the same browser profile to log in as A and then B to verify no data is reused.
7. Inspect the Network tab after logout and after Back/Forward to confirm whether the page reloads or restores from BFCache.

Do not treat DevTools reporting "from memory cache" as proof that data leaked to someone else; verify the profile and principal context. Conversely, seeing no cache hit on a single attempt does not prove the CDN or browser cannot cache under other conditions.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `no-cache` to mean do not store | Browsers can still store responses and revalidate. | Use `no-store` if HTTP caches must not retain the response. |
| Setting only `private` for highly sensitive data | Browser cache can still hold responses after logout or account switching. | Use `no-store` for sensitive data; if caching is needed, revalidate and assess shared devices. |
| Thinking `Set-Cookie` automatically prevents caching | Shared/private caches may still store per policy. | Set explicit `Cache-Control` and configure the CDN. |
| Thinking `Authorization` requests always bypass all caches | Shared caches have exceptions per response directives and configs. | Return `no-store`/`private` and configure bypass on sensitive endpoints. |
| Using `Vary: Cookie` as an access control mechanism | Cache keys may be misconfigured; cardinality rises and data can still be misused. | Never cache personal responses in shared caches; authenticate and authorize at the server. |
| Setting `Cache-Control` while service worker still calls `cache.put()` | Cache Storage can still retain private responses. | Review fetch handlers and cache only an allowlist of public resources. |
| Deleting only cookies on logout | HTTP cache, Cache Storage, IndexedDB, and BFCache may retain data. | Revoke session, use `no-store`, and clear application-managed state/caches. |
| Assuming `no-store` clears data from memory | DOM, JS heap, screenshots, and clipboard may still retain data. | Mask/reset UI, clear state, and re-verify session upon restore. |
| Returning 304 before checking permissions | Browsers may reuse stale bodies in invalid contexts. | Authenticate session and verify authorization before returning 304. |

## 15. Hands-on exercise

Build an `/api/account` API returning distinct data for two test accounts A and B, alongside a service worker caching static assets.

1. Configure `/api/account` to return `Cache-Control: no-store` and inspect the response in Network.
2. Create a public asset route with a versioned URL and cache it using the service worker.
3. Verify the fetch handler bypasses Cache Storage for `/api/private/*` and never calls `cache.put()` on private responses.
4. Test `cache: "no-store"` in the Fetch API and compare it against server response headers.
5. Test a `private, no-cache` policy with `ETag` in the lab; verify the server checks session and permissions before returning `304`.
6. Log in as A, view data, log out, and log in as B in the same browser profile. Inspect Network, HTTP cache, and Cache Storage.
7. Open a personal page, log out in another tab, and click Back. Handle `pageshow` to verify the session and hide stale data.
8. Configure a staging CDN/reverse proxy to bypass caching for personal routes; verify responses show no unexpected cache hits or `Age`.
9. Document policies for sensitive APIs, account HTML, static assets, and offline data if any.

You complete the exercise when you prove sensitive responses are never stored or reused outside design, Account A's data never appears under Account B, and you can distinguish the HTTP cache from Cache Storage and BFCache.
