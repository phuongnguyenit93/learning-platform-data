# Public response

A **public response** is an HTTP response marked so that shared caches, such as reverse proxies or CDNs, may store and reuse it for multiple eligible requests. The `Cache-Control: public` directive permits shared caches to store the response even in certain situations where responses are normally ineligible for shared caching, such as responses to requests carrying an `Authorization` header.

This is a data-boundary decision. Truly public responses such as logos, CSS, versioned JavaScript, or shared catalogs can be distributed from a CDN to reduce latency and origin load. Responses containing a user's name, email, orders, invoices, balance, permissions, or private content must not be shared across sessions. Marking a personalized response `public` or configuring a CDN to ignore cookies/Authorization can cause the cache to serve User A's data to User B.

`public` does not by itself guarantee a response will be cached; it permits caches to store the response. Freshness lifetime, cache key, `Vary`, validators, and CDN configuration still determine whether a response can be reused in a specific situation. Nor is `Set-Cookie` a substitute for `Cache-Control: private` or `no-store`.

This lesson belongs to the **Browser cache** chapter in the **Browser Security** module (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`). It analyzes boundaries between browser caches, shared caches/CDNs, origins, cookies, and web applications, focusing on public responses, `Cache-Control`, cache keys, personal data, validation, cache poisoning/deception, and verifying cache behavior.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish the browser's private cache from shared caches such as reverse proxies and CDNs.
2. Explain the meaning of response directives `public`, `private`, `no-cache`, and `no-store`.
3. Select freshness policies using `max-age`, `s-maxage`, `Expires`, and `must-revalidate`.
4. Explain how cache keys and `Vary` influence response reuse.
5. Analyze risks when caching responses with `Cookie`, `Set-Cookie`, or `Authorization` requests.
6. Use `ETag`, `Last-Modified`, `If-None-Match`, and `304 Not Modified` for revalidation.
7. Distinguish public representations from personalized responses.
8. Identify cache poisoning, cache deception, and CDN misconfigurations that omit cache key components.
9. Design `Cache-Control` policies for static assets, public APIs, personal pages, and sensitive responses.
10. Test caching with DevTools, curl, and a Node.js lab simulating a shared cache.

## 2. Browser cache and shared cache

HTTP caching allows storing responses for reuse when subsequent requests match. Caches can exist at multiple layers:

~~~text
Browser
  |
  | HTTPS request
  v
CDN / shared edge cache
  |
  v
Reverse proxy / gateway cache
  |
  v
Application origin
  |
  v
Database / service
~~~

### 2.1. Private cache

The browser cache is a private cache tied to a user agent/profile. It serves responses back to the same browser context when policy permits. `Cache-Control: private` still allows private caches to store the response; the directive only prevents shared caches from storing it.

Private caching does not mean data is encrypted or safe from anyone with access to the device. A browser profile may reside on a shared computer; malware, extensions, or other users sharing the same profile may access data according to OS/browser permissions. For highly sensitive data, consider `no-store` and device controls.

### 2.2. Shared cache

Shared caches serve multiple users or clients. Examples:

- CDN edge caches.
- Reverse proxy caches.
- Organization-managed forward proxies.
- Gateways or caching layers placed in front of the origin.

A shared cache can receive User A's request, store the response, and serve that response to User B's request if cache keys and freshness policies permit. This is a huge benefit for public content and a severe risk for personalized content.

### 2.3. A response may traverse multiple caches

A response may be evaluated independently by the browser cache, CDN, and proxies. CDN configurations can include custom cache rules, override headers, or ignore certain request headers. Therefore, do not rely solely on reading origin headers; verify actual behavior across every cache layer.

`Cache-Control` is one part of HTTP policy. A CDN may also support vendor-specific configurations such as cache rules, surrogate keys, purge APIs, or `Surrogate-Control`. These custom mechanisms must be reviewed alongside standard HTTP headers.

## 3. Meaning of Cache-Control: public

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=300
Date: Sun, 22 Nov 2026 05:00:00 GMT

{"items":[{"id":"p-101","name":"Keyboard"}]}
~~~

The `public` response directive indicates that any cache may store the response. This is particularly significant for shared caches in scenarios where caching is normally restricted, such as responses to requests containing `Authorization`.

### 3.1. public does not mean anyone is authorized at the origin

`public` is a cacheability directive, not an authorization policy. It does not grant login access, turn an endpoint into a public API, or replace authorization checks at the origin.

However, once a shared cache stores a `public` response, it can serve that response to matching requests without contacting the origin. If the response contains user-specific data or the cache key fails to isolate representations, data can leak even if the origin authenticated the initial request properly.

### 3.2. public does not set cache duration by itself

`Cache-Control: public` does not specify how long the response stays fresh. Freshness information such as `max-age`, `s-maxage`, or `Expires` is needed, or caches may apply heuristic freshness if eligible.

Example:

~~~http
Cache-Control: public, max-age=300
~~~

Allows caches to store and treat the response as fresh for 300 seconds under HTTP caching age/freshness rules.

### 3.3. public and Authorization requests

Under HTTP caching semantics, a shared cache must not by default reuse a response to a request containing an `Authorization` header for another request, unless the response carries an explicit allowing directive such as `public`, `s-maxage`, or `must-revalidate`.

Example response:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=120
Content-Type: application/json

{"catalogVersion":"2026.11"}
~~~

Only use this pattern when the representation is genuinely identical for all clients that could receive it. Never add `public` merely to boost cache hits on endpoints returning data dependent on a bearer token.

### 3.4. When should public be used?

Appropriate cases typically include:

- Public logos, icons, fonts, images, and static assets.
- Built JavaScript/CSS files with content hashes in their filenames.
- Catalogs, directories, or product listings identical for everyone.
- APIs returning public configuration independent of user/session.
- Public pages explicitly verified to contain no personal information or permission-gated content.

Cases to avoid:

- Account profiles, orders, invoices, balances, or payment information.
- Personal dashboards or tenant-specific content.
- APIs returning data varying by `Cookie`, `Authorization`, or role.
- Responses containing private content even if most of the body looks public.
- Login callbacks, token responses, or responses containing credentials.

## 4. Distinguishing public, private, no-cache, and no-store

These are four frequently confused directives:

| Directive | Shared cache | Private/browser cache | Meaning |
| --- | --- | --- | --- |
| public | May store if other caching conditions allow | May store | Permits shared caches to store response |
| private | Must not store response | May store | Response intended for a single user |
| no-cache | May store, but must validate before reuse | May store, but must validate before reuse | Stored response must not be used without rechecking |
| no-store | Must not store | Must not store in HTTP cache | Do not store request/response under HTTP caching rules |

### 4.1. private

Example:

~~~http
Cache-Control: private, max-age=60
~~~

The browser's private cache may keep the response for 60 seconds, while shared caches must not store it. This directive suits personalized responses if the application accepts the browser retaining data during the freshness window.

`private` does not stop other users accessing the device/profile from reading browser cache data, nor does it erase previously cached data.

### 4.2. no-cache

Example:

~~~http
Cache-Control: private, no-cache
ETag: "profile-v17"
~~~

Caches may store the response, but must ask the origin to verify it before reuse. If the representation is unchanged, the origin can return `304 Not Modified`; if changed, the origin returns the new representation.

The name `no-cache` is misleading: it does not mean "do not store." It means the response must not be reused without revalidation.

### 4.3. no-store

Example:

~~~http
Cache-Control: no-store
~~~

Caches must not store any part of the request/response under HTTP caching rules. This is the right choice for responses containing sensitive data that the application does not want stored in HTTP caches.

`no-store` is not a mechanism for erasing data everywhere. It does not remove logs, analytics, screenshots, JavaScript memory, application databases, or data manually saved by a Service Worker into Cache Storage. Nor does it protect a response once rendered on screen.

### 4.4. Do not combine directives on a whim

Example:

~~~http
Cache-Control: public, no-store
~~~

These two directives convey conflicting intent: `public` permits shared caches to store, whereas `no-store` forbids caching. Avoid ambiguous policies. Pick a single policy that accurately expresses the intent and verify actual cache behavior.

## 5. Freshness: max-age, s-maxage, and Expires

Caches need to know whether a response is fresh or stale.

### 5.1. max-age

`max-age=N` sets the freshness lifetime in seconds for a response. It applies to both private and shared caches unless another directive takes precedence for shared caches.

~~~http
Cache-Control: public, max-age=60
~~~

In this example, caches may consider the response fresh for 60 seconds after computing current age per the HTTP caching algorithm.

### 5.2. s-maxage

`s-maxage=N` applies only to shared caches and overrides `max-age`/`Expires` for shared caches. It also requires shared caches to revalidate stale responses before reuse, equivalent to applying `proxy-revalidate`.

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

| Cache | Freshness lifetime |
| --- | --- |
| Browser private cache | 60 seconds |
| Shared cache/CDN | 300 seconds |

This is how to set a shorter browser TTL than CDN TTL when a representation is public and safe to share.

### 5.3. Expires

`Expires` is an absolute date/time after which the response is no longer fresh. `max-age` takes precedence over `Expires` when both appear.

~~~http
Cache-Control: public
Expires: Sun, 22 Nov 2026 05:05:00 GMT
~~~

Prefer `max-age`/`s-maxage` in new designs because relative TTLs are easier to configure. Ensure system clocks and the `Date` header are handled properly.

### 5.4. Age and Date

- `Date` indicates when the response was generated as an HTTP date.
- `Age` estimates how many seconds the response has existed in caches/proxies.
- `Age` increases as the response is served from cache; exact values depend on the age calculation algorithm.

Example:

~~~http
Date: Sun, 22 Nov 2026 05:00:00 GMT
Age: 45
Cache-Control: public, max-age=60
~~~

The response already has a current age of roughly 45 seconds; do not assume the current request automatically receives another full 60 seconds of freshness.

### 5.5. must-revalidate and proxy-revalidate

`must-revalidate` forbids caches from using a stale response without verifying it with the origin. `proxy-revalidate` applies the same requirement to shared caches.

~~~http
Cache-Control: public, max-age=60, must-revalidate
~~~

Do not rely on `must-revalidate` to protect personalized responses; choose `private` or `no-store` first. This directive governs stale-response handling, not authorization control.

### 5.6. immutable for versioned assets

`immutable` is an extension standardized in RFC 8246. It indicates the response will not change during its freshness lifetime; browsers can skip conditional revalidation when the user reloads during that period.

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Only use long TTLs and `immutable` for versioned/content-hashed URLs, such as:

~~~text
/assets/app.8f31c2a7.js
/assets/styles.4d19b1e0.css
~~~

When content changes, the build generates a new URL. If a fixed URL is used for frequently changing files, browsers/CDNs may keep serving stale versions for a long time.

## 6. Cache keys and Vary

The cache key determines which requests can share a stored response. The basic cache key typically consists of the method and target URI per cache implementation; shared caches may also include host, scheme, path, query, headers, or custom configured components.

If the origin constructs a response based on a request header while the cache key fails to differentiate that header, the response may be served for a request with a different header value.

### 6.1. Vary

The `Vary` response header declares which request headers influence the representation:

~~~http
Vary: Accept-Encoding, Accept-Language
~~~

If Request A has `Accept-Language: vi` and Request B has `Accept-Language: en`, the cache must treat them as distinct variants under `Vary` when determining whether a stored response matches.

### 6.2. Example: Vary: Origin

An API may generate a CORS response based on the request `Origin`:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Cache-Control: public, max-age=60
~~~

If the server reflects an allowlisted origin into `Access-Control-Allow-Origin`, the cache needs to distinguish representations by `Origin`. Without `Vary: Origin`, a response generated for Origin A could be served to a request from Origin B, causing CORS errors or data exposure if the body also differs.

`Vary: Origin` only solves cache variation; the server must still verify `Origin` and enforce CORS. Never reflect arbitrary unverified Origins.

### 6.3. Vary: Cookie is not a default cure for personalized responses

You may encounter:

~~~http
Vary: Cookie
~~~

This instructs caches to inspect the `Cookie` value when matching responses. However, `Cookie` often carries many values, changes constantly, and creates massive cache key cardinality. A CDN may also be configured to ignore cookies or select only specific cookies.

For personalized responses, use `private` or `no-store` first. Only vary cache entries by cookie when representations, cache keys, and behavior across every cache layer are explicitly designed and verified.

### 6.4. Vary: Authorization does not automatically eliminate all risks

`Vary: Authorization` can distinguish representations by the `Authorization` value in some cache implementations, but should not be used casually to make personal APIs shared-cacheable. The `Authorization` header is a credential; cache keys may contain or derive from sensitive values. A CDN's custom cache key may ignore this header.

For user-specific responses, use `private`/`no-store`; if backend caching is desired, design controlled identity-partitioned server-side caches rather than relying on shared HTTP caches.

### 6.5. Vary: *

`Vary: *` means subsequent requests never match a stored response for reuse under standard `Vary` mechanics. It effectively prevents the response from being reused from cache for later requests.

Do not use `Vary: *` in place of `Cache-Control: no-store`; if storage is disallowed, declare `no-store` explicitly.

## 7. Cookie, Set-Cookie, and Authorization

### 7.1. Cookies in requests do not automatically forbid caching

A browser may send `Cookie` in a request:

~~~http
GET /api/profile HTTP/1.1
Host: app.example.com
Cookie: session=opaque-session
~~~

The origin may use the cookie to return a personal profile. If the response is marked `public` or the CDN is configured to ignore `Cookie`, the shared cache risks storing one session's response and serving it to another session.

Do not assume that requests carrying `Cookie` automatically bypass the CDN cache. Check CDN/reverse proxy cache policies and cache keys.

### 7.2. Set-Cookie is not a Cache-Control directive

A response containing:

~~~http
Set-Cookie: session=opaque-session; Secure; HttpOnly; SameSite=Lax
~~~

does not automatically mean the response is uncacheable. Under HTTP caching semantics, caches must not use the mere presence of `Set-Cookie` as the sole criterion for deciding cacheability.

If a response contains `Set-Cookie` while still eligible for shared cache storage, a cache may store/reuse it per policy. This can leak bodies or cause unintended cookie behavior depending on the cache implementation. For responses tied to login sessions or personal data, explicitly set `Cache-Control: private` or `no-store` and verify CDN behavior.

### 7.3. Authorization requests and shared caches

Under RFC 9111, a shared cache must not reuse a response to a request containing `Authorization` for another request unless the response explicitly includes an allowing directive such as `public`, `s-maxage`, or `must-revalidate`.

This means a response with:

~~~http
Cache-Control: public, s-maxage=120
~~~

can be stored by a shared cache even if the original request carried `Authorization`. Only do this when both body and metadata are genuinely independent of the bearer token's identity/permissions.

### 7.4. Policy patterns for user-specific data

Profile response:

~~~http
Cache-Control: private, no-cache
ETag: "profile-user-42-v8"
~~~

The browser can store the response privately and must revalidate before reuse; shared caches must not store it.

Response containing sensitive data:

~~~http
Cache-Control: no-store
~~~

If shared caching must be blocked while short-lived browser storage is desired, `private, max-age=N` may fit after assessing device context and data sensitivity.

## 8. Revalidation: ETag, Last-Modified, and 304

When a response becomes stale or has `no-cache`, the cache can ask the origin whether the representation has changed.

### 8.1. ETag and If-None-Match

The origin returns a validator:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=0, must-revalidate
ETag: "catalog-v12"
Content-Type: application/json

{"version":12,"items":["keyboard","mouse"]}
~~~

Next time, the cache sends:

~~~http
GET /api/catalog HTTP/1.1
If-None-Match: "catalog-v12"
~~~

If the representation has not changed, the origin returns:

~~~http
HTTP/1.1 304 Not Modified
ETag: "catalog-v12"
Cache-Control: public, max-age=0, must-revalidate
~~~

`304` carries no new representation body. The cache uses its stored body and updates metadata from the validation response. If content changed, the origin returns `200` with the new body and new ETag.

### 8.2. Strong and weak ETags

- Strong ETags are generally used to identify a byte-for-byte representation.
- Weak ETags have the `W/` prefix and indicate semantic equivalence, not necessarily identical bytes.

Example:

~~~http
ETag: "asset-a1"
ETag: W/"catalog-semantic-v12"
~~~

Choose validators fitting how the representation is generated. Never share a single ETag across users if bodies or metadata differ.

### 8.3. Last-Modified and If-Modified-Since

The origin may return:

~~~http
Last-Modified: Sun, 22 Nov 2026 04:00:00 GMT
~~~

The cache sends back:

~~~http
GET /api/catalog HTTP/1.1
If-Modified-Since: Sun, 22 Nov 2026 04:00:00 GMT
~~~

If the resource has not changed since that timestamp, the origin can return `304`. `Last-Modified` typically has one-second resolution and can be less precise than `ETag` when multiple changes occur within the same second or when representations vary across variants.

### 8.4. 304 must not cross user boundaries

Validators must be computed for the appropriate representation and identity context. If the origin returns the same ETag for User A and User B while a shared cache mixes responses, a `304` can cause the cache to retain User A's body for User B's request.

For personal data, `private`/`no-store` and accurate cache keys matter more than merely adding an ETag. Revalidation does not replace authorization.

## 9. Designing safe public responses

### 9.1. Separate public endpoints from personal endpoints

| Endpoint | Data | Recommended policy |
| --- | --- | --- |
| /assets/app.<hash>.js | Static asset, identical for everyone | public, max-age=31536000, immutable |
| /api/catalog | Public catalog | public, max-age=60, s-maxage=300 |
| /api/profile | Session-scoped profile | private, no-cache or no-store |
| /api/orders | User's orders | private, no-store |
| /oauth/callback | Temporary authorization code/state | no-store, no-referrer |
| /api/config | Shared config without secrets | public, max-age=300 |

Do not mix public and private data in a single response and mark it `public` just because most of the body is public.

### 9.2. Only cache user-independent representations

Before marking `public`, answer:

- Does the body depend on `Cookie`?
- Does the body depend on `Authorization` or role?
- Does the body depend on tenant, locale, geolocation, or feature flags?
- Do response headers contain `Set-Cookie`, user identifiers, or permissions?
- Does the cache key differentiate every request header/query affecting the representation?
- Does the CDN strip or normalize any queries/headers?
- Does the response contain signed URLs, reset tokens, invite codes, or private data?

If the representation depends on identity, do not use public shared caching unless a safe, explicitly tested partitioning design is in place.

### 9.3. Use versioned assets for long TTLs

~~~http
HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=31536000, immutable
ETag: "app-8f31c2a7"
~~~

Embed a content hash in the URL. When deploying a new version, a new URL is generated; caches do not need immediate purging across all clients.

### 9.4. Public APIs with frequently updated data

~~~http
Cache-Control: public, max-age=30, s-maxage=120, stale-while-revalidate=30
ETag: "catalog-v12"
Vary: Accept-Encoding
~~~

`stale-while-revalidate` is an extension allowing caches to serve a stale response within the specified window while revalidating in the background, if supported by the cache implementation. Use only when update lag is acceptable and the representation is genuinely public.

### 9.5. User-specific data

~~~http
Cache-Control: private, no-cache
Vary: Accept-Encoding
ETag: "profile-v8"
~~~

If the data is sensitive or should not be retained by the browser cache:

~~~http
Cache-Control: no-store
~~~

Do not add `public` or `s-maxage` to this response. Verify that all cache layers obey the headers and do not override them with custom rules.

### 9.6. Invalidation and purging

When a public representation changes, two common approaches exist:

- **URL versioning:** rename assets using a content hash or version. A new URL produces a new cache key; this fits CSS, JavaScript, fonts, and build-time images.
- **Purging/invalidation:** instruct the CDN or reverse proxy to delete entries by URL, cache tag/surrogate key, or provider rules. This helps APIs/catalogs with stable URLs.

Purging at the CDN does not automatically clear browser private caches or Service Worker Cache Storage. If the browser holds a fresh response, it may continue using the old copy until freshness expires or the application changes the URL. For versioned assets, the new HTML must reference the new URL; for stable APIs, select suitable TTLs and revalidation.

Purging can also take time to propagate to every edge node. During that window, some clients may still receive old versions. Do not rely on purging as a remedy for accidentally cached personal data; first stop the shared cache from serving the response, then clean up exposed entries and investigate impact scope.

## 10. Cache poisoning and cache deception

### 10.1. Cache poisoning

Cache poisoning occurs when an attacker causes a cache to store an unintended response under a cache key used by other legitimate requests. The root cause is usually inconsistent handling of request inputs between the origin and the cache.

Example:

1. The origin generates absolute URLs or response bodies based on `X-Forwarded-Host`.
2. The CDN does not include `X-Forwarded-Host` in the cache key.
3. The attacker sends a request with a forged host, causing the malicious response to be cached.
4. Another user requests the same URL and receives the poisoned response.

Inputs to audit:

- `Host` and forwarded host/scheme headers.
- Query parameters used by the origin but omitted from the CDN cache key.
- `Accept`/`Accept-Language`/`Origin` headers.
- `Cookie` or `Authorization`.
- Headers controlling compression, content negotiation, or feature flags.
- Path normalization, encoded slashes, duplicate query keys, and URL rewrites.

Defenses:

- Normalize host and forwarded headers at a trusted proxy.
- Only trust forwarded headers overwritten by a properly configured proxy.
- Align cache keys with every input influencing the representation.
- Never reflect request data into HTML/headers without validation.
- Do not cache responses whose content depends on unkeyed inputs.
- Test caching with varied header/query values and multiple users.

### 10.2. Cache deception

Cache deception occurs when an attacker causes a dynamic/personalized response to be cached under a URL that looks like a static resource, such as:

~~~text
/account/profile.css
/settings/export.js
~~~

If the origin routes those paths to the account page while the CDN applies a rule caching all `.css` or `.js` URLs, personal responses can be stored and shared.

Defenses:

- Never rely solely on URL file extensions to decide whether a response is public.
- Set `Cache-Control: private` or `no-store` on dynamic and sensitive responses.
- Separate static asset paths from application routes.
- Configure CDN caching using reviewed path allowlists.
- Test URLs with path suffixes, encoded paths, and fallback routes.

### 10.3. Cache keys ignoring query parameters

Some CDNs are configured to strip query parameters from the cache key to raise hit ratios. If the origin uses queries to select representations, two URLs can collide:

~~~text
/api/catalog?currency=VND
/api/catalog?currency=USD
~~~

If the cache omits `currency` from the key, users can receive wrong prices or currencies. The same applies to locale, page, version, tenant, or filters. Only ignore query parameters after proving they do not affect the response.

### 10.4. Cache poisoning does not always require a public response

Shared caches can store responses via heuristics or CDN policies even when the origin did not set `public`. Therefore, verify overall cacheability, status codes, freshness heuristics, and custom CDN rules. For dynamic responses that must not be cached, explicitly set `private` or `no-store` and verify in practice.

## 11. Inspecting public responses in DevTools and curl

### 11.1. Network panel

In DevTools → Network:

1. Select the GET request to inspect.
2. Inspect Request URL, `Cookie`, and `Authorization` if present.
3. Inspect response `Cache-Control`, `Vary`, `ETag`, `Last-Modified`, `Date`, `Age`, and `Expires`.
4. Check status, size, and indicators showing whether the response came from memory/disk cache.
5. Reload to observe revalidation or cache hits.
6. Compare requests from two users/sessions in appropriate browser profiles.

Column names and cache source labels vary across browsers. Do not rely solely on `from disk cache`; inspect response headers and CDN/origin behavior.

### 11.2. curl header inspection

Inspect response:

~~~bash
curl -i https://www.example.com/api/catalog
~~~

Send a request with `Authorization`:

~~~bash
curl -i \
  -H 'Authorization: Bearer DEMO-TOKEN' \
  https://www.example.com/api/catalog
~~~

If the response includes `public` or `s-maxage`, carefully verify whether the body is genuinely identical across users.

Send a conditional request:

~~~bash
curl -i \
  -H 'If-None-Match: "catalog-v12"' \
  https://www.example.com/api/catalog
~~~

Observe status `304` or `200` depending on the validator and representation.

### 11.3. Testing two sessions

Send the same URL using two different cookies/sessions and compare:

- Body.
- `Cache-Control`.
- `Age`.
- `ETag`.
- `Vary`.
- CDN cache status headers if available.

If responses differ by user yet the CDN reports `HIT` for the same cache key, halt rollout or purge caches and fix the policy before continuing to serve traffic.

### 11.4. Never use real tokens in commands or screenshots

When testing `Authorization`, use demo tokens or test environments. Shell history, process logs, terminal captures, and screenshots can retain credentials. Redact `Cookie`, `Authorization`, and `Set-Cookie` before sharing results.

## 12. Lab: simulating a shared cache serving the wrong response

This lab uses **Node.js 18 or later**, with no external packages. The server creates an in-memory cache simulating shared cache/CDN behavior:

- `/public/catalog`: public response identical for all users.
- `/unsafe/profile`: response depends on the `X-Demo-User` header, yet the cache key intentionally uses only the path. This is a misconfiguration to observe cross-user leakage.
- `/safe/profile`: personal response with `Cache-Control: private, no-store`, bypassed by the lab cache.
- `/conditional/catalog`: demonstrates `ETag` and `304`.
- `/purge`: clears the simulated cache to repeat experiments.

The lab uses only Alice/Bob names and synthetic data. The in-memory cache is an educational model embedded inside the same Node server, not a production CDN implementation.

### 12.1. Create browser-cache-public-lab.mjs

~~~js
import { createServer } from 'node:http';

const sharedCache = new Map();
const FRESHNESS_MS = 30_000;

function sendJson(response, status, body, headers = {}) {
  response.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    ...headers,
  });
  response.end(JSON.stringify(body));
}

function serveSharedCache(response, key, createRepresentation) {
  const now = Date.now();
  const stored = sharedCache.get(key);

  if (stored && stored.expiresAt > now) {
    const age = Math.floor((now - stored.storedAt) / 1000);
    response.writeHead(200, {
      ...stored.headers,
      Age: String(age),
      'X-Cache': 'HIT',
    });
    response.end(stored.body);
    return;
  }

  const representation = createRepresentation();
  const body = JSON.stringify(representation.body);
  const headers = {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'public, max-age=30, s-maxage=30',
    'X-Cache': 'MISS',
  };

  sharedCache.set(key, {
    body,
    headers,
    storedAt: now,
    expiresAt: now + FRESHNESS_MS,
  });

  response.writeHead(200, headers);
  response.end(body);
}

function callbackPage() {
  return [
    '<!doctype html>',
    '<html lang="en"><head><meta charset="utf-8">',
    '<meta name="viewport" content="width=device-width, initial-scale=1">',
    '<title>Public response cache lab</title>',
    '<style>',
    'body{font:16px system-ui,sans-serif;max-width:850px;margin:32px auto;padding:0 16px}',
    'button,select{padding:8px;margin:4px}',
    'pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f2f2;padding:12px}',
    '</style></head><body>',
    '<h1>Public response and shared cache</h1>',
    '<p>Synthetic data only. Select a user and test the same URL.</p>',
    '<label>User <select id="user"><option>Alice</option><option>Bob</option></select></label>',
    '<p>',
    '<button id="unsafe">Call unsafe profile</button>',
    '<button id="safe">Call safe profile</button>',
    '<button id="catalog">Call public catalog</button>',
    '<button id="conditional">Test ETag</button>',
    '<button id="purge">Purge shared cache</button>',
    '</p>',
    '<pre id="output">No requests yet.</pre>',
    '<script>',
    'const output = document.querySelector("#output");',
    'const user = document.querySelector("#user");',
    'async function call(path, options = {}) {',
    '  const response = await fetch(path, { cache: "no-store", ...options });',
    '  const body = await response.text();',
    '  output.textContent = [',
    '    "status: " + response.status,',
    '    "X-Cache: " + (response.headers.get("x-cache") || "(none)"),',
    '    "Age: " + (response.headers.get("age") || "(none)"),',
    '    "Cache-Control: " + (response.headers.get("cache-control") || "(none)"),',
    '    "ETag: " + (response.headers.get("etag") || "(none)"),',
    '    "body: " + body,',
    '  ].join("\\n");',
    '  return response;',
    '}',
    'document.querySelector("#unsafe").addEventListener("click", () => {',
    '  call("/unsafe/profile", { headers: { "X-Demo-User": user.value } });',
    '});',
    'document.querySelector("#safe").addEventListener("click", () => {',
    '  call("/safe/profile", { headers: { "X-Demo-User": user.value } });',
    '});',
    'document.querySelector("#catalog").addEventListener("click", () => {',
    '  call("/public/catalog");',
    '});',
    'document.querySelector("#conditional").addEventListener("click", async () => {',
    '  const first = await fetch("/conditional/catalog", { cache: "no-store" });',
    '  const etag = first.headers.get("etag");',
    '  const second = await fetch("/conditional/catalog", {',
    '    cache: "no-store",',
    '    headers: { "If-None-Match": etag || "" },',
    '  });',
    '  output.textContent = "first status: " + first.status +',
    '    "\\nETag: " + etag +',
    '    "\\nsecond status: " + second.status +',
    '    "\\nA 304 response has no representation body.";',
    '});',
    'document.querySelector("#purge").addEventListener("click", () => {',
    '  call("/purge", { method: "POST" });',
    '});',
    '</script></body></html>',
  ].join('\n');
}

const server = createServer((request, response) => {
  const url = new URL(request.url, 'http://localhost:3000');

  if (url.pathname === '/') {
    response.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    response.end(callbackPage());
    return;
  }

  if (url.pathname === '/unsafe/profile') {
    const requestedUser = request.headers['x-demo-user'] || 'Anonymous';

    // INTENTIONAL BUG: cache key omits X-Demo-User.
    serveSharedCache(response, url.pathname, () => ({
      body: {
        profile: requestedUser,
        note: 'Personal response marked public and cached by path.',
      },
    }));
    return;
  }

  if (url.pathname === '/safe/profile') {
    const requestedUser = request.headers['x-demo-user'] || 'Anonymous';
    sendJson(response, 200, {
      profile: requestedUser,
      note: 'Personal response not stored by shared cache.',
    }, {
      'Cache-Control': 'private, no-store',
      'X-Cache': 'BYPASS',
    });
    return;
  }

  if (url.pathname === '/public/catalog') {
    serveSharedCache(response, url.pathname, () => ({
      body: {
        items: ['keyboard', 'mouse', 'monitor'],
        visibility: 'public',
      },
    }));
    return;
  }

  if (url.pathname === '/conditional/catalog') {
    const etag = '"catalog-v1"';
    const cacheControl = 'public, max-age=0, must-revalidate';

    if (request.headers['if-none-match'] === etag) {
      response.writeHead(304, {
        ETag: etag,
        'Cache-Control': cacheControl,
      });
      response.end();
      return;
    }

    sendJson(response, 200, {
      version: 1,
      items: ['keyboard', 'mouse'],
    }, {
      ETag: etag,
      'Cache-Control': cacheControl,
    });
    return;
  }

  if (url.pathname === '/purge' && request.method === 'POST') {
    sharedCache.clear();
    sendJson(response, 200, {
      cleared: true,
      entries: sharedCache.size,
    });
    return;
  }

  sendJson(response, 404, { error: 'Not found' });
});

server.listen(3000, () => {
  console.log('Open http://localhost:3000');
});
~~~

### 12.2. Run the lab

~~~bash
node browser-cache-public-lab.mjs
~~~

Open http://localhost:3000.

### 12.3. Observe the public response bug

1. Click Purge shared cache.
2. Select Alice and click Call unsafe profile.
3. The first result returns Alice's profile with `X-Cache: MISS`.
4. Select Bob and click Call unsafe profile again.
5. The URL is still `/unsafe/profile`; the simulated cache key uses only the path.
6. The response may still contain Alice's profile with `X-Cache: HIT`.

This is a data leak caused by marking a personal response `public` and omitting the user-selecting header from the cache key. A real CDN may have different cache keys; verify actual configurations rather than extrapolating from the lab.

### 12.4. Compare with private, no-store

1. Select Alice and click Call safe profile.
2. Select Bob and click again.
3. Each response returns the selected user.
4. Headers show `Cache-Control: private, no-store` and `X-Cache: BYPASS`.

### 12.5. Observe a proper public response

1. Click Purge shared cache.
2. Click Call public catalog.
3. The first request is `MISS`.
4. Click again; the response can be `HIT` with `Age` increasing over time.
5. The catalog is identical for every user, so sharing the representation is appropriate.

### 12.6. Test ETag and 304

Click Test ETag. The lab sends the first request receiving `200` and an `ETag`, then sends `If-None-Match`. The server returns `304` when the validator matches. A `304` response carries no new body; the client can use its stored representation per HTTP cache rules.

### 12.7. Lab limitations

- The shared cache is a `Map` inside a single Node.js process, simulating only part of CDN behavior.
- The unsafe endpoint's cache key is intentionally wrong and uses only the path.
- `fetch` uses `cache: "no-store"` so the browser cache does not obscure simulated server cache behavior.
- The lab does not simulate multiple CDN nodes, purge propagation, `stale-while-revalidate`, or cache collapse.
- Alice/Bob data is synthetic; never use real cookies, tokens, or personal data.
- The lab does not replace testing cache keys and rules on the production CDN.

## 13. Public response review checklist

1. **Classify data:** determine whether the response is public, personal, tenant-specific, or sensitive.
2. **Check identity dependencies:** do bodies/headers depend on `Cookie`, `Authorization`, role, tenant, or user?
3. **Choose directives:** `public` for shared representations; `private` for single-user responses; `no-store` for data that must not persist; `no-cache` when revalidation is needed.
4. **Set freshness:** pick `max-age` for caches in general and `s-maxage` for shared caches.
5. **Design cache keys:** include host, path, query, and every variant affecting the response.
6. **Declare Vary:** for `Accept-Encoding`, `Accept-Language`, `Origin`, or other headers that truly alter the representation.
7. **Do not rely on Set-Cookie to block caching:** set `private`/`no-store` explicitly.
8. **Handle Authorization:** do not let shared caches reuse authenticated responses without an explicit allowing directive and a genuinely public representation.
9. **Use validators properly:** `ETag`/`Last-Modified` must correspond to the representation and identity context.
10. **Prevent cache poisoning:** normalize Host/forwarded headers and do not omit inputs from cache keys if the origin uses them.
11. **Prevent cache deception:** do not cache solely based on extensions/path suffixes; set policies on dynamic responses.
12. **Inspect the CDN:** verify cache rules, query normalization, cookie handling, header forwarding, and purge behavior.
13. **Multi-user testing:** call the same URL using two different sessions and compare body, `Age`, `ETag`, and `X-Cache`.
14. **Inspect Service Workers:** verify the app does not manually store private responses in Cache Storage.
15. **Operational monitoring:** monitor cache hit/miss rates, `Age`, purges, stale responses, and cross-user incidents.

## 14. Misconceptions to avoid

| Misconception | Accurate understanding |
| --- | --- |
| "public means the endpoint needs no authentication." | `public` only permits caches to share responses; origin authorization is separate. |
| "public sets a TTL automatically." | `max-age`, `s-maxage`, `Expires`, or another freshness policy is still required. |
| "private means browsers do not cache." | `private` only forbids shared caches; browser private caches may still store it. |
| "no-cache means do not store." | Caches may store it, but must revalidate before reuse. |
| "no-store deletes all copies of data." | It controls HTTP caches; it does not wipe logs, analytics, app storage, or code-managed Cache Storage. |
| "Set-Cookie makes responses automatically uncacheable." | You cannot rely on `Set-Cookie` to determine cacheability; set explicit `Cache-Control`. |
| "Requests with Authorization are never cached by CDNs." | Shared caches may be permitted to store if the response carries suitable directives like `public` or `s-maxage`. |
| "Vary: Cookie is safe enough for profiles." | Cache keys can be configured to ignore it; user data should use `private`/`no-store`. |
| "ETag replaces authorization." | ETag is only a validator; the origin must still check user and representation. |
| "304 has no body so it cannot leak data." | 304 can make caches reuse an old body; wrong validators/cache keys can still leak data. |
| "CDNs only cache static files." | CDNs can cache HTML/APIs per rules; inspect actual configurations. |
| "Purging the CDN clears every browser cache." | CDN purges do not automatically clear browser caches or Cache Storage. |

## 15. Self-assessment questions

**Question 1.** What does a public response mean?

**Suggested answer:** A response marked so that any cache, including shared caches, may store it if other caching conditions permit.

**Question 2.** Why can a personalized public response cause data leaks?

**Suggested answer:** A shared cache may store User A's response and return it to User B if the cache key fails to differentiate identity or the CDN ignores `Cookie`/`Authorization`.

**Question 3.** How does `private` differ from `no-store`?

**Suggested answer:** `private` forbids shared caches while still allowing private/browser caches to store; `no-store` forbids HTTP caches from storing the request/response.

**Question 4.** What does `no-cache` mean?

**Suggested answer:** The response may be stored, but caches must revalidate with the origin before reusing it.

**Question 5.** Which caches does `s-maxage` apply to?

**Suggested answer:** Shared caches; it overrides `max-age`/`Expires` for shared caches and requires revalidation when stale.

**Question 6.** Why is `Set-Cookie` insufficient to prevent shared caching?

**Suggested answer:** HTTP caching semantics do not treat the presence of `Set-Cookie` as a directive forbidding caching; responses must explicitly include `private`/`no-store` if they must not be shared.

**Question 7.** What does `Vary` do?

**Suggested answer:** It declares request headers that affect the representation so caches distinguish variants when matching responses.

**Question 8.** How do `ETag` and `304` work together?

**Suggested answer:** The cache sends `If-None-Match`; if the representation is unchanged, the origin returns `304` so the cache reuses the stored body and updates metadata.

**Question 9.** How does cache poisoning differ from cache deception?

**Suggested answer:** Poisoning causes caches to store a malicious response under a key used by other requests; deception causes dynamic/personal responses to be cached because their URLs look like static resources.

**Question 10.** What is the most important check before enabling `public` on an API?

**Suggested answer:** Verify the body and headers do not depend on user/session/tenant/`Authorization`, the cache key covers every input affecting the representation, and test the same URL using multiple identities.

## References

- IETF — [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html).
- IETF — [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html).
- IETF — [RFC 8246: HTTP Immutable Responses](https://www.rfc-editor.org/rfc/rfc8246.html).
- IETF — [RFC 5861: HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861.html).
- IETF — [RFC 9211: The Cache-Status HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9211.html).
- MDN — [HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Caching).
- MDN — [Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control).
- MDN — [Vary](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Vary).
- OWASP — [Web Cache Deception Attack](https://owasp.org/www-community/attacks/Web_Cache_Deception).
- OWASP — [Web Cache Poisoning](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/07-Input_Validation_Testing/07-Testing_for_Web_Cache_Poisoning).
