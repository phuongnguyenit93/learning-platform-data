# Cache-Control

> **Chapter:** Browser cache  
> **Lesson:** Cache-Control — controlling freshness, validation, and storage permissions of the HTTP cache  
> **Module scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyze security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning objectives

After this lesson, you will be able to:

1. Describe the role of the HTTP cache in browsers and shared caches such as proxies/CDNs.
2. Distinguish between freshness, validation, and cache storage.
3. Accurately explain `no-cache`, `no-store`, `private`, `public`, `max-age`, and `s-maxage`.
4. Design policies for HTML, static assets, public APIs, personalized responses, and sensitive data.
5. Use `ETag`, `Last-Modified`, conditional requests, and `304 Not Modified`.
6. Understand `Age`, `Date`, `Expires`, `Vary`, and cache keys.
7. Identify cache poisoning, cache deception, and risks of cross-user response leakage.
8. Distinguish the HTTP cache from Cache Storage, service workers, and the back-forward cache.
9. Inspect cache behavior using DevTools, curl, and response headers.
10. Build caching policies aligned with confidentiality, freshness, and performance.

## 1. What is an HTTP cache?

An HTTP cache stores responses so they can serve subsequent requests without re-downloading the entire content from the origin server. A browser may use a fresh copy, revalidate a stale copy, or download new content depending on the response's metadata and policy.

Caching reduces latency, saves bandwidth, lowers origin load, and improves the experience on slow networks. However, caching also creates a copy of data in another location. If a response contains personal data, account information, or content dependent on cookies/sessions, misconfigured caching can leak data across users or leave sensitive information on a device.

**`Cache-Control` is the primary HTTP response/request header for defining how caches store and reuse responses.** It is part of HTTP caching semantics, not an authorization mechanism.

### 1.1. Common types of caches

| Cache type | Location | Examples |
|---|---|---|
| Private cache | Specific to a single user agent | Browser memory/disk HTTP cache |
| Shared cache | Shared by multiple users | CDN, reverse proxy, forward proxy |
| Application cache | Actively managed by the application | Cache Storage API |
| Page snapshot cache | Saves page state for fast navigation back/forward | Back-forward cache (bfcache) |

A private cache is typically tied to a browser profile. A shared cache can serve multiple users from a single stored response. Therefore, a response that is safe in a private cache is not necessarily safe when stored on a CDN.

### 1.2. Basic cache flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Shared cache/CDN
    participant O as Origin server
    B->>C: GET /assets/app.js
    alt Cached response is fresh
        C-->>B: Cached response
    else Cache miss or stale
        C->>O: GET or conditional GET
        O-->>C: 200 response or 304 Not Modified
        C-->>B: Representation
    end
```

If the response is still fresh, the cache can return it directly. If the response is stale, the cache can send a conditional request to ask the origin whether the representation has changed. The origin can return `304 Not Modified` so the cache reuses the old body, or `200 OK` with the new representation.

### 1.3. A cache is not an authorization boundary

A cache only decides which response can be reused according to HTTP semantics and the cache key. The server must still authenticate sessions and enforce authorization for protected requests.

Never rely on hard-to-guess URLs, cache hits, cookie presence, or a response already sitting in the browser cache as proof that a user is authorized to access it. Cache keys and policies must be designed so that one user cannot receive another user's personalized response.

## 2. Freshness, staleness, and validation

These three concepts are foundational for reading `Cache-Control` correctly.

### 2.1. Fresh response

A response is **fresh** when its age has not exceeded the freshness lifetime calculated by the cache from metadata. The cache may reuse a fresh response without contacting the origin, provided other HTTP caching conditions allow it.

Example:

```http
HTTP/1.1 200 OK
Date: Sun, 22 Nov 2026 08:00:00 GMT
Cache-Control: public, max-age=300
Content-Type: application/json
```

`max-age=300` specifies a freshness lifetime of 300 seconds. The actual remaining time the cache may use the response depends on `Age`, when the response was generated, and the rules for calculating current age.

### 2.2. Stale response

A response becomes **stale** when its current age exceeds the freshness lifetime. Stale does not necessarily mean immediately deleted. A cache may keep the response to revalidate it, or serve the stale response in certain policy-permitted cases such as `stale-while-revalidate` or `stale-if-error` if the cache supports these extensions.

If no extension permits serving stale content and the response requires validation, the cache must obey directives such as `must-revalidate`.

### 2.3. Validation

Validation is the process where a cache asks the origin whether a stored response still matches the current representation. Conditional requests typically use:

- `If-None-Match` with an `ETag` validator.
- `If-Modified-Since` with `Last-Modified`.

If unchanged, the origin returns `304 Not Modified` without resending the body. If changed, the origin returns `200 OK` with the new representation and corresponding metadata.

### 2.4. How is freshness lifetime determined?

A cache can determine freshness from:

1. `s-maxage` for shared caches.
2. `max-age`.
3. `Expires` combined with `Date`.
4. Heuristic freshness if the response provides no explicit freshness and conditions permit.

`s-maxage` takes precedence for shared caches. `max-age` takes precedence over `Expires`. Do not rely on heuristic freshness for sensitive responses or responses requiring timely updates.

### 2.5. Age and Date

- `Date` indicates when the origin generated the response as an HTTP date.
- `Age` indicates the estimated number of seconds the response has been in a cache since it was generated or revalidated.

For example, a response with `max-age=600` and `Age: 250` has already consumed roughly 250 seconds of freshness; the cache must not treat it as freshly received from the origin with a full 600 seconds remaining.

Do not look solely at `max-age` to conclude a response is fresh. Check `Age`, `Date`, request timing, and the specific cache being observed.

## 3. Important Cache-Control directives

`Cache-Control` can appear in both requests and responses. The meaning of certain directives depends on whether a cache is processing a request or a response.

### 3.1. max-age

In a response, `max-age=N` sets a maximum freshness lifetime of N seconds for private caches and also serves as the baseline for shared caches unless overridden by `s-maxage`.

```http
Cache-Control: max-age=300
```

The response can be reused within the freshness window according to current age rules. `max-age=0` makes the response immediately stale in terms of freshness, though it can still be stored and revalidated.

### 3.2. s-maxage

`s-maxage=N` applies to shared caches such as CDNs or proxies. It overrides `max-age` and `Expires` for shared caches and implies `proxy-revalidate`.

```http
Cache-Control: public, max-age=60, s-maxage=300
```

This example gives private caches a 60-second freshness lifetime and shared caches a 300-second freshness lifetime. Use this only when the representation is genuinely safe to share across multiple users.

### 3.3. no-cache

`no-cache` **does not mean do not store**. It allows caches to store the response, but requires revalidation with the origin before reusing the stored response.

```http
Cache-Control: no-cache
```

This directive is useful for an HTML shell or responses that need per-visit updates: the browser can keep the body and use a validator to receive `304`, but must not arbitrarily reuse a stale copy without validation.

### 3.4. no-store

`no-store` instructs caches not to store the current request/response in any HTTP cache.

```http
Cache-Control: no-store
```

Use it for responses containing sensitive information such as authentication data, recovery pages, personal data that should not persist in the HTTP cache, or responses containing temporary credentials.

`no-store` does not erase previously stored copies, does not control screenshots/downloads, and does not protect against malicious scripts or malware on the device. Nor does it automatically clear data written by the application to Cache Storage.

### 3.5. private and public

- `private`: the response is intended for a single user; shared caches must not store it. Private caches such as the browser may still store it if other directives allow.
- `public`: marks the response as storeable by shared caches even in cases where caching might otherwise be restricted.

Example:

```http
Cache-Control: private, max-age=60
```

The browser may store the response in its private cache for 60 seconds, but a CDN shared cache must not store it.

```http
Cache-Control: public, max-age=60, s-maxage=300
```

Only use `public` when the content is identical for every user sharing the same cache key and contains no private data.

### 3.6. must-revalidate and proxy-revalidate

- `must-revalidate`: once the response becomes stale, the cache must revalidate it before reuse; it must not arbitrarily serve stale content simply because the origin is unreachable.
- `proxy-revalidate`: similar requirement, applied to shared caches.

Example:

```http
Cache-Control: public, max-age=60, must-revalidate
```

Do not use these directives as substitutes for `no-store`. They govern the use of stale responses, not whether a response may be stored.

### 3.7. immutable

`immutable` signals that the representation will not change during its freshness lifetime. It fits assets with fingerprinted/hashed URLs, such as `app.4f82c1.js`.

```http
Cache-Control: public, max-age=31536000, immutable
```

When content changes, publish a new URL with a new content hash. Do not overwrite old content at the same URL when using long cache lifetimes.

### 3.8. stale-while-revalidate and stale-if-error

These two extensions allow caches to serve a stale response for a bounded period:

- `stale-while-revalidate=N`: the cache may return a stale response for N seconds while revalidating in the background.
- `stale-if-error=N`: the cache may serve a stale response upon encountering eligible errors from the origin within the allowed window.

Example:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=300
```

Only use these for content where temporary staleness is acceptable, such as public news or non-sensitive catalogs; verify that the deployed cache/CDN supports these extensions. Do not blindly apply them to balances, payment statuses, permissions, or personal data.

### 3.9. no-transform

`no-transform` instructs intermediaries not to alter the representation automatically. It can be helpful when content must preserve its exact format, though it is not a confidentiality or authorization directive.

### 3.10. Request directives

Common directives in requests:

| Request directive | Meaning |
|---|---|
| `no-cache` | Instructs caches to revalidate before using a stored response |
| `no-store` | Instructs caches not to store the associated request/response per directive |
| `max-age=N` | Client does not accept a response older than N seconds |
| `min-fresh=N` | Client requires a response with at least N seconds of freshness remaining |
| `max-stale[=N]` | Client accepts a stale response within the specified limit |
| `only-if-cached` | Only accepts a response already present in a suitable cache |

Request directives cannot be relied upon as a security mechanism to force a malicious intermediary to comply. The server must still send the proper response policy.

## 4. Conditional requests and validators

Caches do not always need to re-download the body. If an old response includes a validator, the cache can ask the origin whether the representation has changed.

### 4.1. ETag

`ETag` is a server-generated validator identifying a specific version of a representation.

Example response:

```http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "profile-v17"
Content-Type: application/json

{"displayName":"Mai"}
```

When the cache needs to revalidate, it sends:

```http
GET /api/profile HTTP/1.1
If-None-Match: "profile-v17"
```

If the representation has not changed, the server returns:

```http
HTTP/1.1 304 Not Modified
Cache-Control: no-cache
ETag: "profile-v17"
```

The cache reuses the stored body and updates metadata from the validation response. If the representation changed, the server returns `200 OK` with the new body and ETag.

### 4.2. Strong and weak ETags

- A strong ETag looks like `"version-1"` and indicates byte-for-byte equivalence under strong comparison.
- A weak ETag has the `W/` prefix, e.g., `W/"version-1"`, allowing semantically equivalent representations to match even if bytes differ.

Example:

```http
ETag: W/"catalog-v8"
```

Do not use a weak ETag when the client needs exact byte identity verification, such as certain range requests or application-layer integrity checks. An ETag is a cache validator, not inherently a cryptographic signature or proof of content authenticity.

### 4.3. Last-Modified and If-Modified-Since

If the server has no ETag, it can use the modification timestamp:

```http
HTTP/1.1 200 OK
Last-Modified: Sat, 21 Nov 2026 10:00:00 GMT
Cache-Control: no-cache
```

The cache sends:

```http
GET /docs/guide.html HTTP/1.1
If-Modified-Since: Sat, 21 Nov 2026 10:00:00 GMT
```

If the resource has not changed since that time, the server can return `304 Not Modified`.

`Last-Modified` typically has one-second resolution and may fail to distinguish multiple updates within the same second. ETag is usually more accurate for frequently changing representations.

### 4.4. Validator precedence

If a request includes both `If-None-Match` and `If-Modified-Since`, `If-None-Match` takes precedence under HTTP semantics. Do not build application logic assuming both validators must always be evaluated independently.

### 4.5. 304 is not a redirect

`304 Not Modified` returns no new body. It simply informs the cache that the stored representation may be used under the validation conditions. The browser renders the body from cache.

Only return `304` when the request includes appropriate conditional headers and the validator matches the current representation. Do not return `304` as a normal response to an unconditional request. Upon receiving `304`, the cache/client uses the stored representation matching that validator.

## 5. Vary and cache keys

A cache needs to know which stored response can be used for a given request. Cache keys are typically based on the method and target URI, plus any request headers listed in `Vary`.

### 5.1. Vary by request header

For example, a server compresses responses depending on `Accept-Encoding`:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=600
Vary: Accept-Encoding
Content-Encoding: br
```

The cache must store variants matching the `Accept-Encoding` request header. Omitting `Vary` when the representation actually differs by header can cause the cache to serve the wrong variant.

### 5.2. Vary: Origin

An API might reflect an allowlisted Origin to generate a CORS response. If the response is cached in a shared cache, consider:

```http
Access-Control-Allow-Origin: https://app.example
Vary: Origin
```

`Vary: Origin` helps caches distinguish responses by request Origin. Credentialed CORS configurations also require an exact allowlist and `Access-Control-Allow-Credentials: true` where appropriate; never use a wildcard with credentialed responses.

`Vary: Origin` does not replace authorization and does not protect user-specific data if the cache key lacks the necessary differentiating factors.

### 5.3. Vary: Cookie and Authorization

You may encounter responses declaring `Vary: Cookie` or `Vary: Authorization`, but these should not be treated as default solutions for caching personalized responses:

- Cookies can contain many changing values, producing a large number of variants.
- Some CDNs have custom cache key configurations and may ignore or normalize headers unexpectedly.
- Splitting variants does not replace authorization checks at the origin.
- A misconfiguration can cause the cache to serve one user's response to a subsequent user.

For responses dependent on session or user, prefer `private` or `no-store` depending on sensitivity. If there is a special need for shared caching, design and test the cache key on the actual CDN/proxy deployed.

### 5.4. Vary: *

`Vary: *` indicates that the response depends on request factors not fully captured by ordinary header fields. A stored response with `Vary: *` cannot be matched for normal reuse by subsequent requests.

Do not use `Vary: *` as a substitute for `Cache-Control: no-store`.

### 5.5. Query strings and cache keys

The query string is part of the request target URI and usually participates in the cache key. However, CDNs may have rules that ignore, sort, normalize, or retain only specific query parameters.

If content depends on query parameters, verify the effective cache key. If a parameter affects the response but is stripped from the cache key, the cache may return wrong responses or leak data across requests.

## 6. Personalized responses, cookies, and shared caches

This is the area requiring the most care when using HTTP caching in authenticated applications.

### 6.1. Do not assume responses with Set-Cookie are uncacheable

`Set-Cookie` does not automatically make a response uncacheable under HTTP caching semantics. Some shared caches/CDNs may still store the response if caching conditions or CDN-specific rules permit.

Therefore, do not treat the presence of `Set-Cookie` as a data protection measure. Send explicit directives on sensitive responses.

### 6.2. The Authorization header and shared caches

HTTP defines rules restricting shared caches from reusing responses to requests carrying `Authorization`. A response must include a directive explicitly permitting shared caching, such as `public`, `s-maxage`, or `must-revalidate`, before a shared cache may reuse it in standard-permitted scenarios.

Do not add these directives to responses containing private data merely to improve hit ratios. Cookie-based authentication does not automatically receive the same protection as the `Authorization` rule; you must explicitly set a safe cache policy.

### 6.3. Policies for APIs containing user data

For endpoints such as `/api/me`, `/account`, `/orders`, or profile data:

```http
Cache-Control: no-store
Content-Type: application/json
```

If the application wants the browser's private cache to keep the representation while revalidating before every reuse, you can use:

```http
Cache-Control: private, no-cache
ETag: "account-view-v12"
```

The choice depends on data sensitivity and whether retaining data in the private cache is acceptable. For sensitive information, `no-store` is usually simpler and safer.

### 6.4. private does not mean the data is encrypted

`private` only prevents shared caches from storing the response. The browser's private cache can still store a copy if policy permits. Anyone with access to the browser profile or device may be able to access cached data via the local environment or appropriate tools.

Do not rely on `private` to protect data against malware, shared-device users, or XSS.

### 6.5. Do not rely on Vary: Cookie to protect sessions

`Vary: Cookie` can create variants per Cookie header, but it does not replace `private` or `no-store`. Cache keys can be customized at the CDN, and caching every cookie variant wastes resources and increases misconfiguration risk.

For session-personalized responses, default to keeping them out of shared caches. Only design shared caching when the representation is truly public and uses a verified cache key.

### 6.6. Example of an unsafe response

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=600
Set-Cookie: session=...
Content-Type: text/html

<h1>Hello, Alice</h1>
<p>Your orders...</p>
```

If a CDN stores this response and serves it to another request, Alice's content can be exposed. `Set-Cookie` is not a barrier preventing caches from reusing the body.

A more appropriate configuration for this page:

```http
Cache-Control: no-store
Content-Type: text/html
```

## 7. Recipes for choosing Cache-Control by resource type

No single policy fits every endpoint. Classify responses by publicity, mutability, and sensitivity.

### 7.1. Content-hashed static assets

For JavaScript, CSS, fonts, or images whose filenames contain a content hash:

```http
Cache-Control: public, max-age=31536000, immutable
```

On a new build, filenames change with their content hashes. HTML references the new filenames so browsers fetch the new assets, while old assets remain safely cached long-term.

Do not use a one-year lifetime for assets with fixed URLs whose content is overwritten frequently.

### 7.2. HTML entry points or app shells

HTML typically points to the latest JS/CSS versions. If HTML is cached for too long, browsers may receive stale HTML and load incompatible assets or logic.

A common choice:

```http
Cache-Control: no-cache
ETag: "index-v42"
```

Browsers can retain the HTML copy and revalidate before use. If the HTML contains personal data or depends on a session, consider `private, no-cache` or `no-store` per security requirements.

### 7.3. Infrequently changing public APIs

For public data identical across all users:

```http
Cache-Control: public, max-age=30, s-maxage=120, stale-while-revalidate=30
```

Private caches get 30 seconds of freshness; shared caches get 120 seconds. Caches can serve stale within the extension window while revalidating if supported by the cache/CDN. Use only when brief staleness is acceptable to the business.

### 7.4. Account-dependent APIs

For profiles, orders, notifications, or personalized dashboards:

```http
Cache-Control: private, no-cache
ETag: "user-view-v7"
```

This configuration allows private caches to retain the representation while forcing revalidation before reuse. If the response contains sensitive data or should not persist in the HTTP cache, use `no-store`.

### 7.5. Authentication, recovery, and sensitive data pages

For login, logout, password reset, recovery, payment details, or responses containing secrets:

```http
Cache-Control: no-store
Referrer-Policy: no-referrer
```

`Cache-Control` controls HTTP caching. `Referrer-Policy` reduces the chance of the source URL being sent in subsequent requests. Both headers address distinct risks.

### 7.6. Selection summary

| Response type | Recommended policy | Rationale |
|---|---|---|
| Content-hashed assets | `public, max-age=31536000, immutable` | URL changes when content changes |
| HTML entry point | `no-cache` | Revalidate to receive new version |
| Public API | `public, max-age=30, s-maxage=120` | Safe to share across users |
| Personalized API, needs revalidation | `private, no-cache` | Private cache keeps copy but must revalidate |
| Sensitive data | `no-store` | Avoid storing in HTTP cache |
| Infrequently changing public resource | `public, max-age=N` | Reuse within chosen freshness window |

These are starting points. Verify policies against your CDN, proxies, browsers, and actual application behavior.

## 8. Cache poisoning and cache deception

Misconfigured caching can turn a routing or header flaw into a security incident affecting many users.

### 8.1. Web cache poisoning

Cache poisoning occurs when an attacker influences the cached response while the cache key fails to distinguish the request that generated it.

For example, an application constructs absolute URLs from an untrusted `X-Forwarded-Host` header. An attacker sends a forged header, the origin produces a response containing malicious links or script URLs, and the CDN caches the response under the normal URL without keying on that header. Other users then receive the poisoned response.

Defenses:

- Only trust forwarded headers from properly configured trusted proxies.
- Do not allow unkeyed headers to alter response content.
- Normalize Host and routes at the edge.
- Never reflect request input into HTML without validation and encoding.
- Verify the actual cache key and cache rules at the CDN.
- Purge affected caches when poisoning is detected.

### 8.2. Web cache deception

Cache deception occurs when an attacker causes a URL serving dynamic or private content to be recognized as a static resource by caching rules.

For example, a profile route handles URLs with image- or CSS-like suffixes. A CDN has a rule caching every URL ending in `.css` or `.jpg`, causing it to store the personalized HTML response.

Defenses:

- Clearly separate API routes from static asset paths.
- Never use URL extensions as proof that a response is public.
- Return accurate `Content-Type` headers.
- Send `private` or `no-store` for personalized responses.
- Ensure the CDN does not override origin policies on sensitive routes.
- Test path, encoding, and suffix variations in staging.

### 8.3. Cache keys must match response content

If a response depends on a factor omitted from the cache key, the cache may return the wrong representation to subsequent requests.

Factors to examine:

- Host and scheme used by the application to generate content.
- Query parameters affecting output.
- Headers used for content negotiation.
- Locale, encoding, or response format.
- Origin when CORS responses vary by Origin.
- Cookies/sessions if the response is personalized.

Do not blindly add all headers to the cache key. Include only necessary factors and avoid shared-caching user-dependent responses.

### 8.4. CDNs can have independent rules

Some CDNs can override `Cache-Control`, strip query parameters, alter cache keys, or cache responses based on custom configuration rules. Therefore, origin response headers alone do not prove the CDN is behaving correctly.

Check:

- Cache status headers provided by the CDN.
- Configured cache keys.
- Bypass rules by path/cookie/header.
- Edge and browser TTLs.
- Purge/invalidation behavior.
- Origin response headers after passing through the proxy.

## 9. HTTP cache vs. Cache Storage and bfcache

All three names contain the word "cache," yet their mechanisms and controls differ.

### 9.1. HTTP cache

The HTTP cache follows HTTP caching semantics such as freshness, validators, `Cache-Control`, `Expires`, `Vary`, and conditional requests. Browsers or intermediaries automatically manage storing and reusing responses.

### 9.2. Cache Storage API

Cache Storage is actively managed by the application/service worker via APIs such as `caches.open()`, `cache.put()`, and `cache.match()`.

The application must manage on its own:

- Cache names and versions.
- Stored URLs/requests.
- Expiration and invalidation.
- Cleanup of old caches.
- Avoiding storage of personalized responses.
- Isolating data upon logout or account switching.

Cache Storage does not automatically enforce full HTTP cache freshness/expiration semantics. Do not assume a response with `Cache-Control: no-store` will automatically prevent application code from calling `cache.put()`, or delete existing entries. Review service worker logic and application caching code.

### 9.3. Service workers can alter request paths

A service worker can intercept fetches and return responses from Cache Storage or synthesize responses. When debugging, requests might never hit the network even when the HTTP cache is not the cause.

In DevTools, check the Size/Transferred column, Service Worker status, and Application → Cache Storage. Temporarily bypass the service worker in test environments to isolate HTTP cache issues from worker routing/caching issues.

### 9.4. Back-forward cache

The back-forward cache (bfcache) saves a snapshot of page state so the browser can restore it quickly during back/forward navigation. It differs from the HTTP cache because it preserves the document and JavaScript runtime state rather than just HTTP responses.

Do not rely on `Cache-Control` as the sole mechanism to control all state retained in the browser. If the application handles sensitive data, handle logout, account switching, and page lifecycle events appropriately; never assume clearing the HTTP cache removes all page snapshots or application storage.

## 10. Inspecting caches with DevTools and command line

You cannot conclude caching works properly merely by reading source code or origin response headers. Observe actual requests, cache statuses, and hops across CDNs/proxies.

### 10.1. Inspecting in browser DevTools

Open DevTools → Network:

1. Toggle Disable cache on and off to compare behavior while DevTools is open.
2. Reload the target URL and select the request to inspect.
3. Inspect Request Headers and Response Headers.
4. Check `Cache-Control`, `ETag`, `Last-Modified`, `Age`, `Date`, `Expires`, and `Vary`.
5. Check the Size/Transferred column to see whether the response came from memory cache, disk cache, or the network when displayed by the browser.
6. Compare normal reload, hard reload, and re-navigation.
7. Repeat both with the service worker controlling the page and with bypass service worker enabled.

Note: Disable cache in DevTools alters browser cache behavior while DevTools is open. It is a diagnostic tool, not an accurate representation of normal user behavior.

### 10.2. Inspecting with curl

Fetch response headers:

```bash
curl -sS -D - -o /dev/null https://app.example/assets/app.4f82c1.js
```

Send a conditional request with an ETag:

```bash
curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "app-v42"' \
  https://app.example/assets/app.js
```

Checking shared caches via a CDN may require sending repeated requests and examining CDN-provided headers such as cache status or Age. Diagnostic header names depend on the provider.

Never put real cookies/sessions/tokens on the command line or in shell history. Use test accounts and test credentials, and redact output before sharing.

### 10.3. Distinguishing cache hit, revalidation, and miss

| Observation | Possible meaning |
|---|---|
| Response served from memory/disk cache | Browser used a stored copy |
| `304 Not Modified` | Cache revalidated successfully and reused the old body |
| `200 OK` after conditional request | New representation or validator no longer matches |
| `Age` increases via CDN | Response is likely being served from a shared cache |
| CDN reports MISS then HIT | First request hit origin; subsequent request used edge cache |
| Service Worker response | Worker may have served response from Cache Storage or custom logic |

A single header does not prove the behavior of the entire cache chain. Inspect the browser, service worker, CDN, and origin together.

## 11. Safe implementation principles

### 11.1. Start with data classification

Before setting a TTL, determine whether the response is public, user-dependent, contains PII, credentials, or transactional data. Sensitivity determines whether caching is permitted; freshness requirements determine how long it stays fresh.

### 11.2. Set policies where responses are generated

The origin should return the right cache policy per route and content. The CDN should be configured to respect or intentionally override policies with review and testing. Never assume origin policies automatically override all edge rules.

### 11.3. Avoid shared-caching session-dependent responses

Do not use shared caches for personalized responses unless a specialized, verified cache key and authorization design is in place. For most web applications, using `private` or `no-store` for cookie/session-dependent responses is the safer choice.

### 11.4. Do not use caching to mask authorization flaws

If an endpoint returns data to an unauthorized user, fix authorization at the origin. Setting `no-store` does not fix the server returning the wrong data; cache policies only limit where responses are stored and reused.

### 11.5. Plan invalidation and deployments

When content changes or an incorrectly cached response is discovered:

- Use new versioned/hashed URLs for static assets.
- Revalidate HTML or APIs using validators.
- Purge the CDN by exact URL/key when needed.
- Verify POPs/edges have updated.
- Check client browser cache behavior.
- Do not rely on deploying a new server to clear all previously distributed caches.

### 11.6. Do not assume no-store deletes old caches

If a response was previously cached under a permissive policy, changing the current response to `no-store` does not automatically delete old copies in every cache. Perform invalidation/purging or change URLs and test the transition path.

## 12. Policy examples by application architecture

### 12.1. Static frontend with fingerprinted filenames

```http
# app.4f82c1.js
Cache-Control: public, max-age=31536000, immutable

# index.html
Cache-Control: no-cache
```

HTML is revalidated to pick up the new asset manifest; fingerprinted assets can be cached long-term.

### 12.2. Public API behind a CDN

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=120, stale-while-revalidate=30
Vary: Accept-Encoding
Content-Type: application/json
```

Use only when the response does not depend on sessions, cookies, or private data. If the response varies by locale or format, add the appropriate factors to Vary/cache keys and verify on the CDN.

### 12.3. Profile API

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "profile-v17"
Vary: Accept-Encoding
Content-Type: application/json
```

Browsers may retain the private response, but must revalidate. If data is sensitive or should not be kept on the device, use `Cache-Control: no-store`.

### 12.4. Login and password recovery

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Referrer-Policy: no-referrer
Content-Type: text/html; charset=utf-8
```

Do not cache forms containing recovery tokens or authentication content. Also avoid loading third-party analytics on pages handling tokens.

## 13. Pitfalls to avoid

### 13.1. no-cache does not mean no-store

`no-cache` allows storing, but requires revalidation before reuse. `no-store` instructs HTTP caches not to store the response.

### 13.2. max-age=0 is not identical to no-store

`max-age=0` makes the response immediately stale, yet still allows storing and revalidation. Use `no-store` when the goal is not to store in the HTTP cache.

### 13.3. private does not mean only authorized users can read it

`private` prevents shared caches from storing the response. It does not authenticate users and does not protect data from XSS, malware, or someone with access to the browser profile.

### 13.4. Set-Cookie does not automatically forbid caching

Do not infer from the presence of `Set-Cookie` that a response will not be cached. Send explicit directives and verify CDN behavior.

### 13.5. CORS does not control whether caches store a response

CORS controls whether JavaScript can read responses cross-origin. HTTP caches follow their own rules. When a CORS response varies by Origin, use `Vary: Origin` appropriately and ensure the cache key is accurate.

### 13.6. no-store does not delete Cache Storage

Cache Storage is application-managed. Service workers can proactively store responses; inspect and clear application-managed cache data via separate logic.

### 13.7. Reload does not always fetch everything from the origin

Browsers may use caches, send conditional requests, or be affected by service workers. Hard reload and Disable cache are debugging tools, not the behavior of normal navigation.

## 14. Lab A — Observing freshness and max-age

Use a public endpoint in staging or a local server.

1. Return a response with `Cache-Control: public, max-age=60`.
2. Load the endpoint initially and record `Date`, `Age` if present, and network status.
3. Reload immediately within the same browser profile.
4. Observe whether the response is served from cache.
5. Wait past the freshness lifetime or alter the request appropriately.
6. Reload and observe whether the cache revalidates or fetches a new response.
7. Replace `max-age=60` with `max-age=0` and compare.

Expected outcome: understand that max-age controls freshness; max-age=0 can still allow storage and revalidation.

## 15. Lab B — Verifying ETag and 304

1. Create an endpoint returning JSON with a fixed ETag while content is unchanged.
2. Set `Cache-Control: no-cache`.
3. Load initially to receive `200 OK`, body, and ETag.
4. Reload and observe the browser sending `If-None-Match`.
5. Have the server return `304 Not Modified` when the ETag matches.
6. Change the content and the ETag.
7. Reload to verify the server returns `200 OK` with the new representation.

Expected outcome: the cache retains the old body and only requires metadata validation when the representation has not changed.

## 16. Lab C — Distinguishing private, public, and no-store

Use two browser profiles or two test accounts, plus a staging CDN if available.

1. Create a public endpoint identical for all users with `public, max-age=60`.
2. Create a personalized endpoint with `private, no-cache`.
3. Create a sensitive data endpoint with `no-store`.
4. Call the endpoints across both profiles/accounts.
5. Inspect browser cache and shared cache statuses.
6. Verify user A's response is never served to user B by the CDN.
7. Try adding `Set-Cookie` to a test response and verify it does not automatically block caching if policy still permits.
8. Check whether the CDN overrides Cache-Control or alters cache keys.

Expected outcome: distinguish private/shared caches and verify personal data is not shared across the edge.

## 17. Lab D — Checking Cache Storage and cache poisoning/deception

In a staging environment you control:

1. Check whether a service worker intercepts API routes or personalized responses.
2. Open Application → Cache Storage and inspect stored caches.
3. Verify responses with `no-store` are not inadvertently saved by application code.
4. Check whether cache keys account for query parameters affecting content.
5. Test a dynamic route with a static-asset-like suffix and verify the CDN does not mis-cache it.
6. Test untrusted headers that could affect response content and inspect the cache key.
7. Clear test caches, log out/switch accounts, and verify the previous user's data is no longer displayed.
8. Document the policies, cache statuses, and test results.

Do not perform cache poisoning or fetch another user's data on production systems. Use synthetic payloads in staging.

## 18. Cache-Control review checklist

| Item | Question to answer |
|---|---|
| Classification | Is the response public, private, or sensitive? |
| Freshness | Does the TTL match how frequently the data changes? |
| no-cache | Should it be stored but revalidated before use? |
| no-store | Must sensitive responses avoid HTTP cache storage? |
| private/public | Are shared caches permitted to store the response? |
| s-maxage | Should edge TTL differ from browser TTL? |
| Validation | Are appropriate ETags or Last-Modified headers present? |
| Age/Date | Has actual response age been inspected? |
| Vary | Which headers cause the response to vary? |
| Cache key | Does the CDN retain queries/headers affecting content? |
| Cookies | Does the response depend on a session or Set-Cookie? |
| Authorization | Does the shared cache handle Authorization requests per standard? |
| CORS | Does dynamic ACAO include an appropriate Vary: Origin? |
| CDN | Do edge rules override origin policies? |
| Static assets | Are fingerprinted filenames and immutable consistent? |
| HTML | Does the entry point revalidate to receive new assets? |
| Service worker | Does Cache Storage have a separate policy and cleanup? |
| Logout | Are user-specific caches handled when switching accounts? |
| Invalidation | Is there a purge/versioning process when content or policy changes? |
| Testing | Have browser, proxy/CDN, and two users/profiles been tested? |
| Logging | Are credentials/PII kept out of URLs and cache diagnostics? |

## 19. Self-check questions

**1.** What is Cache-Control used for?  
**Answer:** Controlling how HTTP caches store, evaluate freshness, validate, and reuse requests/responses.

**2.** What is a fresh response?  
**Answer:** A response whose current age has not exceeded its freshness lifetime and can be reused by a cache according to policy.

**3.** Does no-cache mean do not store?  
**Answer:** No. A cache may store it, but must revalidate before reuse.

**4.** How does no-store differ from no-cache?  
**Answer:** `no-store` instructs HTTP caches not to store the response; `no-cache` allows storing, but requires validation before reuse.

**5.** Does private prevent the browser cache from storing a response?  
**Answer:** No. It prevents shared caches from storing it; private caches may still store it if other directives allow.

**6.** Which cache type does s-maxage apply to?  
**Answer:** Shared caches such as CDNs or proxies, overriding max-age/Expires in shared caches.

**7.** What is ETag used for?  
**Answer:** It is a validator helping caches verify whether a representation has changed.

**8.** Does 304 Not Modified carry a new body?  
**Answer:** No. The cache reuses the stored body and updates metadata.

**9.** What role does Vary play?  
**Answer:** It indicates which request headers affect the representation so caches can distinguish variants.

**10.** Does Set-Cookie automatically forbid shared caches from storing a response?  
**Answer:** No. Appropriate Cache-Control headers must be used and cache configurations verified.

**11.** Why should personal profile responses not be cached in a shared cache?  
**Answer:** It can leak one user's data to another user if the cache key or policy does not isolate them properly.

**12.** Does Cache-Control no-store automatically clear Cache Storage?  
**Answer:** No. Cache Storage is actively managed by the application/service worker.

## Key takeaway

**Cache-Control determines how HTTP caches store, evaluate freshness, and reuse responses.** `max-age` and `s-maxage` set freshness; `no-cache` allows storing while requiring revalidation; `no-store` prohibits storing; `private` prevents shared cache storage; `public` permits shared caching where appropriate.

Use ETag/Last-Modified to reduce transfer when content has not changed, Vary to distinguish representations by request headers, and consistent cache keys at the CDN. Classify responses before assigning TTLs: fingerprinted assets can be cached long-term, HTML typically revalidates, public APIs can have short caches, personalized responses need `private, no-cache` or `no-store`, and sensitive data should avoid storage. Always verify Cache Storage, service workers, shared caches, logging, and authorization; Cache-Control does not replace any application security boundary.
