# Cache invalidation

> **Chapter:** Browser cache  
> **Topic:** Cache invalidation  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms. Practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish the HTTP cache, Cache Storage, Service Worker caches, CDN caches, and Back/Forward Cache.
2. Explain freshness, validation, conditional requests, and `304 Not Modified` responses.
3. Choose appropriate `Cache-Control`, `ETag`, `Last-Modified`, and `Vary` headers.
4. Design cache invalidation using TTLs, revalidation, URL versioning, and CDN purges.
5. Manage caches when deploying SPAs, static assets, and Service Workers.
6. Prevent personal data or permission-dependent responses from being reused by the wrong user.
7. Diagnose stale content, cache key mismatches, and deployment errors during invalidation.
8. Test cache headers and conditional requests with DevTools and a Node.js lab.

## 1. What is cache invalidation?

Browser caches store responses to reduce load times, save bandwidth, and lower server load. When a resource changes, the application must ensure browsers and intermediary caches do not keep serving old copies longer than permitted.

Cache invalidation is the process of making old cached copies unusable, or forcing caches to recheck with the origin before reuse. It is part of data lifecycle design: you must determine which resources may be cached, for how long, how new versions are detected, and how updates or data revocations are handled during deployment.

Examples:

- Logos and JavaScript files with content hashes in their filenames can be cached long-term because the URL changes whenever content changes.
- SPA HTML typically needs revalidation so browsers pick up the latest manifest and asset versions.
- A catalog API can use `ETag` so browsers ask the origin whether the representation has changed.
- Responses containing account information need distinct policies so they are not reused by shared caches or other browser profiles.
- A Service Worker can return a response from Cache Storage even after the HTTP cache has been updated.

There is no single "clear cache" button covering every layer. The browser HTTP cache, Cache Storage, CDNs, reverse proxies, application caches, and bfcache each have different lifecycles and invalidation mechanisms.

## 2. Distinguishing cache types

| Type | Where stored | How controlled/invalidated |
|---|---|---|
| Browser HTTP cache | Browser-managed cache | `Cache-Control`, `Expires`, validators, URL versioning, browser cache controls |
| Memory cache | Cache area in browser process memory | Browser-managed; typically cleared when process/tab closes |
| Disk cache | Browser persistent storage | HTTP caching rules, browser settings, and eviction |
| Cache Storage | Origin-scoped Storage API, often used with Service Workers | `caches.delete()`, `cache.delete()`, versioned cache names |
| Service Worker response logic | Worker code deciding network vs. cache | Update worker, change cache strategy, clean up old caches |
| CDN/shared cache | Edge nodes or reverse proxies | TTLs, purge/invalidation APIs, surrogate keys/tags, versioned URLs |
| Back/Forward Cache | Document snapshot for fast Back/Forward navigation | Browser lifecycle; not an HTTP cache and not cleared simply by `Cache-Control` |
| Application data cache | State in frameworks, query clients, or JavaScript memory | Invalidate queries/keys, refetch, clear stores per user/session |

### 2.1. HTTP cache and Cache Storage are not the same

The HTTP cache follows HTTP caching semantics: freshness lifetimes, validators, `Cache-Control`, `Expires`, and `Vary`. The browser automatically decides how to store responses under these rules.

Cache Storage is an API actively managed by the application or Service Worker. A response can be saved in Cache Storage via `cache.put()` even when the application applies custom lifetime logic. Changing `Cache-Control` on a response does not automatically delete entries previously stored by a Service Worker.

If a page persistently serves stale data, inspect both the Network panel and Application → Cache Storage along with Service Worker status. Looking solely at origin response headers is insufficient to determine where the rendered response came from.

### 2.2. Back/Forward Cache is a separate mechanism

The Back/Forward Cache (bfcache) stores a document snapshot so the browser can restore it when the user clicks Back or Forward. It can preserve the page's DOM and JavaScript state. This is not a response cache and is not invalidated by `ETag` or CDN purges.

Applications handling sensitive data or session state must handle lifecycle events such as `pageshow`, `pagehide`, and `event.persisted`. When a page is restored, re-verify necessary state before permitting actions. The server must still check authorization on every state-changing request.

## 3. HTTP caching: freshness and validation

HTTP caches typically decide whether to use a response in two ways:

1. **Freshness:** the response is still fresh within its allowed window, so the cache can reuse it without asking the origin.
2. **Validation:** the response is stale or policy requires checking; the cache sends a conditional request so the origin confirms the representation has not changed.

### 3.1. Freshness lifetime

The server can use `Cache-Control: max-age` to specify how long a response is considered fresh:

```http
Cache-Control: public, max-age=3600
```

In this example, caches may reuse the response for one hour without revalidating, subject to other directives and cache behavior. For shared caches/CDNs, `s-maxage` can specify a separate freshness lifetime:

```http
Cache-Control: public, max-age=60, s-maxage=600
```

Private browser caches use `max-age=60`; shared caches can use `s-maxage=600`. `s-maxage` also carries implications regarding shared-cache directives such as `proxy-revalidate`.

`Expires` is an older freshness mechanism using an absolute date/time. When `max-age` is present, `max-age` takes precedence under HTTP caching semantics. In modern applications, `Cache-Control` is preferred for clearer policies.

### 3.2. no-cache, no-store, and max-age=0

These three configurations carry distinct meanings:

| Directive | Meaning |
|---|---|
| `no-cache` | Response may be stored, but must be revalidated before reuse |
| `no-store` | Caches must not store the response under HTTP caching rules |
| `max-age=0` | Response expires freshness immediately; typically triggers validation when a validator exists |

`no-cache` does not mean "do not cache." This is a common misconception. It is useful for HTML/APIs where you want the browser to retain the response while confirming with the origin before reuse.

`no-store` suits sensitive responses or data that should not persist in the HTTP cache. However, it does not delete data already saved by JavaScript in `localStorage`, `IndexedDB`, or Cache Storage, nor does it erase written logs.

Returning a new response with `no-store` is also not a universal purge command for old copies already cached in browsers or CDNs. If the same URL previously served a cacheable response, plan appropriate revalidation, purging, or URL changes; never rely solely on `no-store` to revoke previously stored copies.

### 3.3. private and public

`private` allows only private caches like the browser cache to store the response; shared caches must not store it under this directive:

```http
Cache-Control: private, max-age=60
```

`public` permits shared caches to store the response if other conditions are met:

```http
Cache-Control: public, max-age=300
```

Never use `public` for responses containing user data or depending on cookies/sessions unless cache keys are explicitly designed to separate representations accurately. For sensitive data, prefer `private`, `no-store`, or policies validated against your threat model and HTTP semantics.

### 3.4. Additional directives

| Directive | Purpose |
|---|---|
| `must-revalidate` | Once stale, cache must validate before reuse; never serve stale if origin is unreachable |
| `proxy-revalidate` | Similar rule for shared caches |
| `immutable` | Indicates the representation will not change during its freshness lifetime; fits content-hashed URLs |
| `stale-while-revalidate` | Permits serving a stale response for a window while the cache revalidates in the background |
| `stale-if-error` | Permits serving a stale response for a window when the origin errors, if policy and cache support it |
| `no-transform` | Prevents intermediaries from transforming the representation in applicable cases |

Content-hashed asset example:

```http
Cache-Control: public, max-age=31536000, immutable
```

Use long lifetimes only when URLs change alongside content. Overwriting files at the same URL can cause browsers to keep serving old copies for a long time.

## 4. Validators: ETag and Last-Modified

Validators allow caches to check whether a representation changed without re-downloading the entire body. If unchanged, the origin returns `304 Not Modified` and the cache uses its stored body.

### 4.1. ETag

`ETag` is an origin-generated validator for a representation:

```http
HTTP/1.1 200 OK
ETag: "catalog-v17"
Cache-Control: no-cache
Content-Type: application/json
```

When revalidation is needed, the browser sends:

```http
GET /api/catalog HTTP/1.1
If-None-Match: "catalog-v17"
```

If the representation still matches the validator, the origin returns:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v17"
Cache-Control: no-cache
```

The `304` response has no body; the cache merges updated metadata with the stored body. If the data changed, the origin returns `200 OK`, a new `ETag`, and the new representation.

### 4.2. Strong and weak ETags

A strong ETag typically looks like `"abc123"` and denotes byte-for-byte equivalence under strong comparison. A weak ETag has the `W/` prefix, e.g., `W/"catalog-v17"`, denoting semantic equivalence without guaranteeing identical bytes.

Weak validators can be useful when content is semantically equivalent yet differs in serialization or encoding. For range requests and operations requiring byte identity, strong validators have a specific role.

An ETag need not be a content hash, but it must change whenever the representation must be treated as distinct. If the server keeps the old ETag after content changes, caches may keep serving wrong data.

### 4.3. Last-Modified

The origin can send:

```http
Last-Modified: Sun, 22 Nov 2026 08:00:00 GMT
```

The browser revalidates with:

```http
If-Modified-Since: Sun, 22 Nov 2026 08:00:00 GMT
```

If the resource has not changed since that time, the server can return `304 Not Modified`. `Last-Modified` has one-second resolution and may fail to distinguish multiple updates within the same second, or file timestamps may fail to reflect dynamic content changes. `ETag` is generally more accurate when reliable validators are needed.

### 4.4. Conditional header precedence

When a request carries both `If-None-Match` and `If-Modified-Since`, the server should follow HTTP conditional request precedence: `If-None-Match` takes priority. Never let `Last-Modified` produce an outcome contradicting `ETag`.

`If-None-Match` can also be used on write methods for precondition control, such as `If-None-Match: *` when creating a resource only if it does not yet exist. That is conditional request semantics for mutations, distinct from typical browser cache revalidation.

### 4.5. 304 does not mean the server does nothing

The server must still authenticate the request, identify the representation, and evaluate the validator before returning `304`. Never skip authorization because "it's just a 304." For personal responses, ensure caches never use another user's validator or body.

## 5. Vary and cache keys

The cache key decides which requests can reuse a stored response. For HTTP caches, method and target URI form the core of the key; `Vary` adds request headers on which the representation depends. Caches/CDNs may add host, query normalization, cookies, or custom key fields per configuration.

For example, a server compresses responses differently by `Accept-Encoding`:

```http
Vary: Accept-Encoding
```

If the response also depends on language:

```http
Vary: Accept-Encoding, Accept-Language
```

Caches must isolate corresponding variants. Without `Vary`, a cache could serve a Vietnamese representation to an English request or a compressed response in the wrong encoding.

### 5.1. Vary is not a fix for every cache key

Do not indiscriminately add every request header to `Vary`. Doing so creates numerous variants, lowers cache hit ratios, and complicates operations. Only vary on headers that genuinely alter the representation.

`Vary: *` prevents responses from matching for normal cache reuse. It is not an optimal mechanism for protecting personal data; `private` or `no-store` is more appropriate.

### 5.2. Query strings and URL normalization

URLs with different queries normally map to different cache keys:

- `/api/items?page=1`
- `/api/items?page=2`
- `/api/items?page=1&lang=vi`

CDNs can be configured to strip or sort query parameters. If the cache key strips a parameter that alters content, the cache can return the wrong response. If all tracking parameters are retained, cache hit ratios can plummet.

Normalize queries only against a known schema. Never drop tenant, locale, currency, permission scope, or content-affecting filters from the cache key.

### 5.3. Cookies and Authorization

Shared caches must handle responses dependent on `Cookie` or `Authorization` carefully. Never assume all CDNs automatically split cache keys by every cookie or token. Nor should raw session IDs be placed in cache key logs or casual cache configurations.

For personal responses, use `Cache-Control: private` or `no-store` per requirements and verify CDN configuration. If edge caching is needed, explicitly design cache keys and authorization-aware caching, with tests across two distinct users/tenants.

## 6. Cache invalidation strategies

You do not always need to purge caches. Choose a strategy based on change frequency, data sensitivity, freshness requirements, and URL control.

### 6.1. Short TTLs

Set a short `max-age` for frequently changing data:

```http
Cache-Control: public, max-age=30
```

The advantage is simplicity, as caches expire freshness automatically. The drawback is that data can be stale for up to nearly the TTL, and short TTLs increase revalidation/refetch traffic.

TTLs fit data that tolerates bounded update lag. Never use long TTLs for data requiring emergency revocation without a purge or revalidation path.

### 6.2. Revalidation with ETag

For responses needing local body retention while confirming versions before reuse, use `no-cache` alongside `ETag` or `Last-Modified`. Browsers send conditional requests; if unchanged, the server returns `304`, saving body transfer.

This works well for HTML, JSON catalogs, or metadata requiring high freshness with relatively large bodies. The server must still compute accurate validators and verify access rights before returning `304`.

### 6.3. URL versioning and content hashing

Changing the URL when content changes is a strong strategy for static assets:

```text
/assets/app.4f92c1.js
/assets/styles.81ab02.css
/images/logo.6d03a7.svg
```

Filenames can include a content hash or build ID. Upon deploying a new version, HTML references the new URL; old URLs still point to old bytes and can be cached long-term.

Combine:

- HTML: `no-cache` or short `max-age` so browsers check for new builds.
- Content-hashed assets: `public`, long `max-age`, `immutable`.
- Dynamic APIs: TTLs or validators matching freshness needs.
- Personal responses: `private`/`no-store` per threat model.

Do not use random-timestamp URL versioning on every API request; that destroys cache hits and increases origin load. Versions should change only when representations change.

### 6.4. CDN purge/invalidation

CDNs typically provide purging by URL, prefix, tag, or surrogate key. Tag-based purging deletes a group of related responses—such as all product pages in an updated catalog.

Process considerations:

1. Identify the exact effective cache key at the edge, including host, path, query, and `Vary`.
2. Purge the exact URLs/variants/tags.
3. Verify edge regions have received the invalidation.
4. Verify the origin returns the new version and new validator.
5. Monitor stale responses, cache hit ratios, and origin errors post-purge.

Purges do not necessarily propagate instantaneously to all edges. Some systems experience propagation lag, or in-flight requests can still serve old data. When exact version transitions are required, URL versioning is usually more predictable than purging alone.

### 6.5. Soft purge and stale serving

Some CDNs support soft purges: marking objects stale while retaining old copies to serve during revalidation or origin errors. This boosts availability, though it can return stale content.

Never enable `stale-while-revalidate` or `stale-if-error` on security-sensitive responses or responses requiring immediate revocation without evaluating impact. For low-sensitivity public data, stale serving can be a reasonable trade-off.

## 7. Deploying without stranding users on old assets

A common error is deploying HTML and assets out of sync. New HTML references a JavaScript file not yet uploaded to the CDN, or old HTML still references deleted assets.

### 7.1. Safe deployment order

For content-hashed assets:

1. Upload new assets first while keeping old assets intact.
2. Verify new assets are reachable through the origin/CDN.
3. Deploy new HTML or manifests referencing the new assets.
4. Wait through an appropriate cache/rollout window before deleting old assets.
5. Purge HTML if needed; there is no need to purge old content-hashed assets to publish updates.

Retaining old assets lets open tabs or stale HTML continue loading matching scripts/styles. Deleting old assets immediately can trigger `404` errors for users on the previous version.

### 7.2. HTML usually needs short freshness

HTML is the entry point pointing to asset versions. If HTML is cached too long, users can keep receiving stale asset references. Use `no-cache` or a short TTL so browsers check HTML; keep versioned assets cached long-term.

For server-side rendered HTML containing user data, apply private policies such as `private`/`no-store`; never apply public caching merely because HTML is a document.

### 7.3. Rolling deployments and compatibility

During rolling deployments, some servers run the new version while others still run the old version. APIs and assets must remain compatible across the rollout window. Do not deploy frontend code requiring a new API before the backend supports it, or vice versa, without a compatibility window.

Use manifests/build IDs to diagnose active versions. If a regression occurs, roll back HTML/manifests to a compatible version and preserve required assets during rollback.

## 8. Cache invalidation in Service Workers

A Service Worker can intercept requests and return responses from Cache Storage according to application-programmed strategies. Consequently, HTTP cache headers do not solely determine offline cache behavior.

### 8.1. Versioned cache names

A common pattern:

```js
const CACHE_NAME = 'app-static-v12';
const PRECACHE_URLS = [
  '/',
  '/offline.html',
  '/assets/app.4f92c1.js',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_URLS))
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(
      names
        .filter((name) => name.startsWith('app-static-') && name !== CACHE_NAME)
        .map((name) => caches.delete(name))
    );
    await self.clients.claim();
  })());
});
```

Change the cache name whenever the precache set or semantics change. Cleanup should delete only namespaces owned by the application; never delete caches belonging to other libraries or apps on the same origin without ownership.

### 8.2. Waiting workers and old clients

A new worker can sit in the `waiting` state while clients remain controlled by the old worker. This prevents swapping workers mid-flight on running pages. `skipWaiting()` and `clients.claim()` accelerate activation, yet can also put a new worker in control of clients running old HTML/assets.

Activate a new worker immediately only when compatibility across the worker, caches, and open clients is guaranteed. When prompting "new version available," let the user reload at a safe moment. Never treat `skipWaiting` as a general-purpose purge button.

### 8.3. Deleting specific entries

You can delete a single URL from Cache Storage:

```js
const cache = await caches.open('app-api-v3');
await cache.delete('/api/catalog');
```

Or delete all caches matching a namespace:

```js
const names = await caches.keys();
await Promise.all(
  names
    .filter((name) => name.startsWith('app-api-'))
    .map((name) => caches.delete(name))
);
```

Deleting caches affects only Cache Storage. The browser HTTP cache, CDN cache, and JavaScript state may still retain other copies. If the worker uses cache-first logic, it may re-save old responses if network strategies or version checks are flawed.

### 8.4. Cache strategies and invalidation

| Strategy | Behavior | Best fit |
|---|---|---|
| Cache First | Return cache if present, fallback to network | Versioned assets, offline shell |
| Network First | Try network, fallback to cache | Content needing freshness with offline fallback |
| Stale While Revalidate | Return cache immediately, update cache in background | Public content tolerating brief staleness |
| Network Only | Always use network | Sensitive APIs or data needing per-request permission checks |
| Cache Only | Use cache exclusively | Explicitly versioned precached/offline resources |

Choose strategies by data type. Never apply cache-first to account APIs merely to improve speed.

## 9. Fetch cache modes and application caches

The Fetch API has a `cache` option controlling interaction with the browser's HTTP cache:

| Value | General behavior |
|---|---|
| `default` | Uses HTTP cache per default caching semantics |
| `no-store` | Bypasses HTTP cache and does not store the new response in HTTP cache |
| `reload` | Bypasses existing cache when fetching, but updates cache with received response |
| `no-cache` | Revalidates cached response before use when possible |
| `force-cache` | Uses cached response if present, even if stale; otherwise fetches from network |
| `only-if-cached` | Uses cache only; fails if no matching entry exists; usable only with mode `same-origin` |

Example:

```js
const latest = await fetch('/api/catalog', {
  cache: 'no-cache',
});

const uncached = await fetch('/api/private-summary', {
  cache: 'no-store',
});
```

Fetch cache modes control the browser's HTTP cache; they do not automatically clear Cache Storage, CDN caches, or state held by query libraries. If a Service Worker intercepts requests, the worker can return its own cached copy before the request ever hits the HTTP cache or network.

Do not use `cache: 'no-store'` as a blanket fix for every stale-data bug. Locate the exact cache layer returning stale data and fix policy there.

## 10. Caching and user data security

Caching can cause responses to be reused outside their original time or context. This is especially critical for applications with sessions, tenants, roles, or personal data.

### 10.1. Personal responses

Profile page response example:

```http
Cache-Control: private, no-store
```

If browser storage is needed while requiring revalidation before use, `private, no-cache` with a suitable validator can be used. However, sensitive data might still reside in the browser cache; evaluate against your threat model and data-erasure requirements.

Shared caches must never serve User A's private response to User B. Never assume the presence of `Cookie` or `Authorization` makes a CDN automatically bypass caching; inspect the infrastructure's cache keys and bypass rules.

### 10.2. Logout and account switching

Logout must revoke the server-side session and clear client-side data managed by the application. If browser Back restores a page from bfcache or an SPA store retains data, the next user on the device may see old content.

Upon logout/account switch:

- Revoke sessions/tokens on the server.
- Clear personal data state in application stores.
- Delete Cache Storage namespaces holding personal responses.
- Avoid caching sensitive APIs in the HTTP cache unless clearly required.
- When a page is restored from bfcache, verify the session before displaying sensitive content or permitting sensitive actions.
- Ensure all APIs still enforce server-side authorization.

Cache invalidation is not authorization. Even if the UI still displays old data, the server must reject actions whenever sessions are revoked or permissions change.

### 10.3. Permission revocation and stale data

If a user loses access to a document, purging caches reduces the chance browsers/CDNs display old copies, yet cannot revoke downloaded files, screenshots, exports, or copies. For sensitive data, minimize client-side caching/storage by design and enforce authorization on every access.

Never use `ETag` in place of authorization. `ETag` is only a representation validator; the server must authenticate the user and check permissions before returning `200` or `304`.

### 10.4. Cache poisoning and cache deception

Cache poisoning happens when an attacker causes a cache to store a manipulated response so other requests receive unwanted content. Cache deception can cause dynamic or private responses to be cached under URLs that caches treat as static.

Mitigations:

- Cache keys must include every component affecting the representation.
- Never reflect untrusted `Host`/headers/queries into cacheable responses without strict controls.
- Never store personal responses in shared caches.
- Normalize paths and enforce identical routing across CDNs, proxies, and origins.
- Use accurate `Content-Type`, `X-Content-Type-Options: nosniff`, and explicit cache policies.
- Test dynamic routes with static-file-like suffixes, unusual queries, and content-affecting headers.

## 11. Diagnosing cache invalidation

When users report "deployed yet still seeing old version," inspect layer by layer:

1. Identify the exact URL and expected build/version.
2. Open DevTools → Network to check whether requests hit the network or are served from memory/disk cache.
3. Inspect status `200`/`304`, `Age`, `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, and CDN headers like `X-Cache` or equivalents.
4. Check the response body and validator directly at the origin, not just the edge.
5. Check the Service Worker controller and Application → Cache Storage.
6. Check framework/query caches or JavaScript in-memory state.
7. Try a new tab and hard reload; note that hard reload behavior varies by browser and does not replace purging or fixing policies.
8. If Back/Forward restores old content, inspect bfcache and `pageshow`.

### 11.1. Common symptoms

| Symptom | Possible cause | How to verify |
|---|---|---|
| Old HTML, new assets | HTML freshness too long or edge unpurged | Inspect HTML `Cache-Control`, `Age`, and CDN cache |
| New HTML yet JS 404 | HTML deployed before assets or old assets deleted too soon | Check manifest, asset uploads, and rollout order |
| API always returns 304 despite data changes | ETag unchanged or validator computed wrongly | Compare body against ETag at origin |
| User A sees User B's data | Wrong shared cache key/bypass rule | Test two sessions, check `Cookie`/`Authorization` and cache key |
| Cleared HTTP cache yet old version persists | Service Worker Cache Storage or app state | Bypass worker, check `caches.keys()` and query caches |
| Old page appears only on Back | bfcache restored snapshot | Observe `pageshow` and `event.persisted` |
| Purged CDN yet some regions remain stale | Propagation delay or unpurged variant | Check edge region, host, query, and `Vary` |
| Asset remains old despite reload | Unversioned URL with `immutable`/long `max-age` | Rename URL via content hash or fix TTL |

### 11.2. DevTools

In Chrome/Edge DevTools:

- Network: inspect Size/Transferred, status, request/response headers, and initiator.
- Disable cache: effective only while DevTools is open; mainly useful for diagnosing HTTP cache behavior.
- Application → Service Workers: inspect controller, updates, and bypass for network.
- Application → Cache Storage: inspect cache names and entries.
- Application → Storage: inspect site data and clear by origin.
- Performance/Navigation: inspect navigation and lifecycle events when diagnosing bfcache.

Column names and UI behaviors vary across browsers. Record exact cache sources and response headers rather than merely stating "cleared cache."

## 12. Lab: HTTP cache invalidation with Node.js

This lab simulates a catalog API with `ETag` and `Last-Modified`, an immutable asset, and an endpoint updating data. You will send conditional requests to observe `304`, update the catalog, and then receive `200` with a new validator.

Node `fetch` does not implement an automatic browser HTTP cache; the Node-based verification step sends `If-None-Match` and `If-Modified-Since` manually to verify server-side semantics. Afterward, use browser DevTools to observe real browser caching behavior.

### Step 1 — Create `browser-cache-invalidation-lab.cjs`

```js
const http = require('node:http');
const { createHash } = require('node:crypto');

let catalogVersion = 1;
let catalogUpdatedAt = new Date();

function getCatalog() {
  return {
    version: catalogVersion,
    updatedAt: catalogUpdatedAt.toISOString(),
    items: [
      { id: 'book-1', name: 'Browser Security Basics', price: 120 },
      { id: 'book-2', name: 'HTTP Cache Lab', price: 95 },
    ],
  };
}

function createEtag(body) {
  const hash = createHash('sha256').update(body).digest('hex');
  return '"' + hash + '"';
}

const page = [
  '<!doctype html>',
  '<html lang="en"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>Browser cache invalidation lab</title></head><body>',
  '<h1>Browser cache invalidation lab</h1>',
  '<p>Catalog API uses Cache-Control: no-cache and ETag for revalidation.</p>',
  '<button id="load-default" type="button">Load catalog (default)</button>',
  '<button id="load-revalidate" type="button">Load catalog (no-cache)</button>',
  '<button id="load-no-store" type="button">Load catalog (no-store)</button>',
  '<button id="update" type="button">Update catalog at origin</button>',
  '<button id="private" type="button">Load private sample</button>',
  '<pre id="output"></pre>',
  '<script src="/app.js" defer></script>',
  '</body></html>',
].join('\n');

const appJs = [
  "const output = document.querySelector('#output');",
  'async function loadCatalog(cacheMode) {',
  '  const options = cacheMode ? { cache: cacheMode } : {};',
  '  const response = await fetch("/api/catalog", options);',
  '  const body = await response.json();',
  '  output.textContent = JSON.stringify({',
  '    cacheMode: cacheMode || "default",',
  '    status: response.status,',
  '    etag: response.headers.get("etag"),',
  '    body,',
  '  }, null, 2);',
  '}',
  "document.querySelector('#load-default').addEventListener('click', () => loadCatalog());",
  "document.querySelector('#load-revalidate').addEventListener('click', () => loadCatalog('no-cache'));",
  "document.querySelector('#load-no-store').addEventListener('click', () => loadCatalog('no-store'));",
  "document.querySelector('#update').addEventListener('click', async () => {",
  '  const response = await fetch("/__lab/update", { method: "POST" });',
  '  output.textContent = "Origin update: " + await response.text();',
  '});',
  "document.querySelector('#private').addEventListener('click', async () => {",
  '  const response = await fetch("/api/private");',
  '  output.textContent = "Private sample: " + await response.text();',
  '});',
].join('\n');

function send(res, status, headers, body = '') {
  res.writeHead(status, headers);
  res.end(body);
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3000');

  if (req.method === 'GET' && url.pathname === '/') {
    return send(res, 200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
      'Referrer-Policy': 'no-referrer',
      'Content-Security-Policy': "default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
      'X-Content-Type-Options': 'nosniff',
    }, page);
  }

  if (req.method === 'GET' && url.pathname === '/app.js') {
    return send(res, 200, {
      'Content-Type': 'text/javascript; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
    }, appJs);
  }

  if (req.method === 'GET' && url.pathname === '/api/catalog') {
    const body = JSON.stringify(getCatalog());
    const etag = createEtag(body);
    const lastModified = catalogUpdatedAt.toUTCString();
    const headers = {
      'Cache-Control': 'no-cache',
      'Content-Type': 'application/json; charset=utf-8',
      ETag: etag,
      'Last-Modified': lastModified,
      Vary: 'Accept-Encoding',
    };

    const ifNoneMatch = req.headers['if-none-match'];
    const ifModifiedSince = req.headers['if-modified-since'];
    let notModified = false;

    if (ifNoneMatch) {
      const candidates = ifNoneMatch.split(',').map((value) => value.trim());
      notModified = candidates.some((value) =>
        value === '*' || value.replace(/^W\//, '') === etag
      );
    } else if (ifModifiedSince) {
      const since = Date.parse(ifModifiedSince);
      const modified = Date.parse(lastModified);
      notModified = Number.isFinite(since) && modified <= since;
    }

    if (notModified) {
      console.log('[LAB] catalog conditional hit -> 304', etag);
      return send(res, 304, headers);
    }

    console.log('[LAB] catalog body -> 200', etag);
    return send(res, 200, headers, body);
  }

  if (req.method === 'GET' && url.pathname === '/api/private') {
    return send(res, 200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'private, no-store',
    }, JSON.stringify({ sample: 'synthetic private response', user: 'demo-user' }));
  }

  if (req.method === 'POST' && url.pathname === '/__lab/update') {
    catalogVersion += 1;
    catalogUpdatedAt = new Date();
    console.log('[LAB] catalog updated to version', catalogVersion);
    return send(res, 200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
    }, JSON.stringify({ ok: true, version: catalogVersion }));
  }

  if (req.method === 'GET' && url.pathname === '/assets/app.v1.js') {
    return send(res, 200, {
      'Content-Type': 'text/javascript; charset=utf-8',
      'Cache-Control': 'public, max-age=31536000, immutable',
    }, 'console.log("versioned asset v1");');
  }

  return send(res, 404, {
    'Content-Type': 'text/plain; charset=utf-8',
    'Cache-Control': 'no-store',
  }, 'Not found');
});

server.listen(3000, 'localhost', () => {
  console.log('Open http://localhost:3000');
});
```

### Step 2 — Run the lab

```sh
node browser-cache-invalidation-lab.cjs
```

Open http://localhost:3000. If port 3000 is already in use, change the port in `server.listen()` and the base URL in `new URL()`.

### Step 3 — Observe ETag and 304

1. Open DevTools → Network and enable Preserve log.
2. Click **Load catalog (default)** and observe the `200` response and `ETag`.
3. Click the button again; the browser may use the cache or revalidate depending on freshness and cache mode.
4. Click **Load catalog (no-cache)**. The browser must revalidate the response; if unchanged, the server log records `304` and DevTools may show `304` or a revalidated cached response depending on the browser.
5. Inspect the `If-None-Match` request header and `ETag` response header.

### Step 4 — Mutate the representation

1. Click **Update catalog at origin** to increment the version.
2. Click **Load catalog (no-cache)**.
3. The server returns `200` with the new body and `ETag` because the representation changed.
4. Click again; the server can return `304` for the new validator.

### Step 5 — Compare no-store and immutable assets

1. Click **Load private sample**; verify `Cache-Control: private, no-store`.
2. Open `/assets/app.v1.js` directly in the browser and verify `Cache-Control: public, max-age=31536000, immutable`.
3. Try changing the asset content in the lab while keeping the same URL: the browser may keep serving the old copy during the freshness lifetime.
4. Change the URL to `/assets/app.v2.js` in the route/build to simulate content versioning; a new URL yields a new cache key.

The Node fetch test below verifies response headers and origin conditional semantics. It does not simulate the browser HTTP cache, so DevTools inspection is still required to observe real browser behavior.

### Step 6 — Manual verification with Node

```sh
node -e "const base='http://localhost:3000'; (async()=>{ let r=await fetch(base+'/api/catalog'); const tag=r.headers.get('etag'); console.log('first',r.status,tag); r=await fetch(base+'/api/catalog',{headers:{'If-None-Match':tag}}); console.log('conditional',r.status); await fetch(base+'/__lab/update',{method:'POST'}); r=await fetch(base+'/api/catalog',{headers:{'If-None-Match':tag}}); console.log('after update',r.status,r.headers.get('etag')); })().catch(e=>{console.error(e);process.exitCode=1});"
```

Expected outcome: first request `200`, conditional request while unchanged `304`, conditional request with the old ETag after update returns `200` and a new ETag.

## 13. Cache invalidation implementation checklist

- [ ] Clearly distinguish HTTP cache, Cache Storage, Service Worker, CDN, and application caches.
- [ ] Assign each response type a `Cache-Control` policy matching its sensitivity and freshness needs.
- [ ] Accurately understand `no-cache`, `no-store`, `private`, `public`, `max-age`, and `s-maxage`.
- [ ] Give HTML/manifests short TTLs or revalidation so new builds are detected.
- [ ] Use content-hashed/versioned URLs for static assets before applying long-term `immutable` caching.
- [ ] Ensure `ETag` changes when representations change; `Last-Modified` has suitable precision.
- [ ] Server honors `If-None-Match` precedence over `If-Modified-Since`.
- [ ] `304` responses still go through required authentication and authorization.
- [ ] `Vary` and cache keys include every factor altering the representation.
- [ ] CDN does not share personal responses across users, tenants, or roles.
- [ ] Purges target exact URLs/variants/tags and propagation is verified.
- [ ] Deploy new assets before new HTML and retain old assets across the compatibility window.
- [ ] Service Worker uses versioned cache namespaces and properly scoped cleanup.
- [ ] Use `skipWaiting`/`clients.claim` only when the new worker is compatible with open clients.
- [ ] Logout/account switch clears sensitive application state and Cache Storage.
- [ ] Server still verifies sessions and authorization regardless of what cache/UI displays.
- [ ] Cache poisoning/deception tested with varied `Host`, queries, paths, and headers.
- [ ] DevTools used to identify response sources rather than relying solely on hard reloads.
- [ ] Never treat purges or `no-store` as a way to revoke downloaded/copied data.

## 14. Self-check questions

**1.** What problem does cache invalidation solve?  
**Answer:** Making old cached copies unusable or forcing caches to revalidate before reusing a response.

**2.** How does `no-cache` differ from `no-store`?  
**Answer:** `no-cache` allows storing while requiring revalidation; `no-store` prohibits storing the response in HTTP caches.

**3.** What is `ETag` used for?  
**Answer:** It is a validator representing a representation; browsers send `If-None-Match` so the server confirms whether content still matches.

**4.** Does `304 Not Modified` have a body?  
**Answer:** No. Caches reuse the stored body and update metadata per the `304` response.

**5.** If both `If-None-Match` and `If-Modified-Since` are present, which condition takes precedence on the server?  
**Answer:** `If-None-Match` takes precedence under HTTP conditional request semantics.

**6.** Why is `Vary` needed?  
**Answer:** So caches distinguish representations that depend on request headers such as `Accept-Encoding` or `Accept-Language`.

**7.** Why can content-hashed assets be cached for a year?  
**Answer:** When content changes, a new URL/hash is generated; old URLs continue representing old bytes.

**8.** Does a CDN purge guarantee every edge immediately discards old copies?  
**Answer:** Not necessarily. Invalidation can experience propagation lag and must purge exact variants/cache keys.

**9.** Why does changing `Cache-Control` not clear Service Worker-managed Cache Storage?  
**Answer:** Cache Storage is an application-managed API; entries or cache namespaces must be deleted in worker code.

**10.** Does cache invalidation replace authorization?  
**Answer:** No. The server must verify sessions and permissions on every request; cache purges cannot revoke downloaded or copied data.

## Summary

Cache invalidation must be designed per storage layer. The HTTP cache uses freshness and validators; `ETag`/`Last-Modified` enable revalidation; `Vary` and cache keys ensure the right variant is served; URL versioning keeps immutable assets safe across deployments. CDNs require purging accurate keys/tags, while Service Workers must manually manage versions and Cache Storage. Personal responses need dedicated policies, logout must clean up application state and sensitive caches, and the server must always enforce authorization. When diagnosing stale content, identify whether the response came from the browser HTTP cache, CDN, Service Worker, bfcache, or application state before changing policies.
