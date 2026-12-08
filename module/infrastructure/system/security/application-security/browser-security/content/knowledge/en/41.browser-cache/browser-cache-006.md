# HTTP cache poisoning: detection, lab exploitation, and defense

**Chapter:** Browser cache  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

**HTTP cache poisoning** occurs when an attacker manipulates a request so that a cache stores an erroneous or malicious response under a cache key also used by ordinary requests. Subsequent users can receive the poisoned response even though they never sent the attacker's input. The risk is especially severe in shared caches such as reverse proxies, CDNs, gateways, and edge caches because a single response can be served to many people.

The core issue is a mismatch between the **cache key** and the inputs that actually influence the response. A cache may differentiate requests solely by URL while the origin constructs content from a header omitted from the cache key. The attacker sends that header to alter the response; the cache stores the response under the shared URL; other users visit the same URL and receive the altered content.

Cache poisoning is not merely "the cache stored the wrong file." It can corrupt HTML, JavaScript, CSS, redirects, CORS headers, or personalized content. Depending on the cache position and response, impacts can include stored XSS, redirecting users, data leakage, content defacement, or denial of service.

This lesson focuses on how HTTP caches select responses, how to detect unkeyed inputs, how cache poisoning differs from cache deception, and how to configure origins/CDNs so responses are never shared across wrong contexts.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain cache keys, cache hits/misses, freshness, validation, and shared caches.
2. Distinguish cache poisoning from web cache deception.
3. Identify unkeyed inputs such as `Host`, forwarded headers, query parameters, and request headers.
4. Analyze discrepancies between CDN cache keys and origin routing/response logic.
5. Understand the roles of `Cache-Control`, `Vary`, `Age`, `ETag`, and conditional requests.
6. Detect risks from URL/path normalization, content negotiation, and CORS responses.
7. Design deterministic cacheable responses free of user-specific data.
8. Configure bypass/`no-store`/`private` and cache keys per use case.
9. Test cache poisoning safely in a localhost lab.
10. Build a test matrix and purge/incident response procedures.

## 2. How do HTTP caches work?

### 2.1. Cache keys and response reuse

An HTTP cache stores responses to serve subsequent requests without always contacting the origin. A cache must decide whether a new request may reuse a stored response. The key concept is the **cache key**: the request data used to identify a stored representation.

A cache typically uses at least the method and target URI as the basis for the key; implementations may add host, scheme, query, headers, or CDN-specific attributes. The `Vary` response header indicates one or more request headers that the cache must evaluate when selecting a stored representation. CDN caches may also support custom cache keys, query allowlists/ignore lists, cookie keys, or custom cache policies.

Example:

```text
Request A:
GET /catalog HTTP/1.1
Host: shop.example.test
Accept-Language: vi
X-Forwarded-Host: public.example.test

Cache key (simplified example):
GET https://shop.example.test/catalog

Origin response:
<html>...</html>
```

If the origin uses `X-Forwarded-Host` to build links while the cache omits that header from its key, two requests sharing the same key can receive different responses. This is the foundational condition for cache poisoning.

### 2.2. Cache hit, miss, and revalidation

- **MISS:** the cache has no matching response or the response is unusable; the request is forwarded to the origin.
- **HIT:** the cache finds a matching response and serves it directly.
- **REVALIDATED:** the cache checks an expired response with the origin using a validator such as `ETag` or `Last-Modified`; the origin may return `304 Not Modified`.
- **BYPASS/PASS:** the request passes through the cache without reading or writing cache entries per system policy.

Not every stored response is served indefinitely. Freshness lifetime and validation govern how long a response remains usable. However, if an erroneous response is cached with a long lifetime, its impact can persist until TTL expiration or purging.

### 2.3. Private cache and shared cache

| Cache type | Typical location | Who can receive the response? |
| --- | --- | --- |
| Private cache | Browser cache of a single user agent | Same user agent/profile |
| Shared cache | CDN, reverse proxy, gateway | Multiple users or multiple requests |
| Application cache | Cache managed by application/framework | Depends on key and application scope |
| Service Worker Cache Storage | Cache managed by site scripts | Clients within matching scope/storage context |

Shared caches carry a broader blast radius: a response generated for one request can be served to many users. Private browser caches can also be poisoned to affect the user of that profile, though the blast radius is usually smaller.

### 2.4. Not every response should be cached

Public, stable, identity-independent responses are generally suitable for caching. Responses containing sessions, account data, privacy-sensitive records, or user-specific content require explicit policies, typically `private` or `no-store` depending on requirements.

Never assume a response with `Set-Cookie` is automatically uncacheable. Under HTTP caching semantics, `Set-Cookie` alone does not always prevent caches from storing a response. Set explicit `Cache-Control` headers for sensitive content rather than relying on implicit proxy/browser behavior.

## 3. Conditions leading to HTTP cache poisoning

### 3.1. Inputs affecting the response while omitted from the cache key

A response can be shaped by many inputs:

- Request target: path and query.
- Host and scheme behind a reverse proxy.
- Forwarded headers such as `X-Forwarded-Host`, `X-Forwarded-Proto`, `Forwarded`.
- Content negotiation headers such as `Accept`, `Accept-Language`, `Accept-Encoding`.
- Custom override headers such as `X-Original-URL`, `X-Rewrite-URL`, `X-HTTP-Method-Override`.
- Cookies, authorization, and session state.
- Geo, device class, or edge-injected feature flags.
- Time, backend state, or user data.

If an input influences the body/headers/redirects yet is omitted from the cache key, the cache can share one response across non-equivalent requests.

### 3.2. Cache key and origin interpret URLs differently

A CDN may normalize URLs differently from the origin or framework. Examples:

- The cache strips a query parameter, yet the application uses it.
- The cache treats two paths as identical, yet the origin handles encoded slashes or semicolons differently.
- The edge strips dot segments while the origin router normalizes differently.
- One layer decodes `%2F` before another layer, causing the cache and origin to see different routes.
- The cache drops query strings entirely for a given file extension or path rule.

Inconsistencies can make requests that the cache maps to one key be processed by the origin as a different route or content. Normalize URLs once at a trusted boundary and ensure all layers share the same canonical representation.

### 3.3. Host and forwarded headers

Some applications construct absolute URLs, canonical links, asset URLs, redirects, or email links from `Host`/forwarded headers. If the application trusts client-supplied values, an attacker can control the host reflected in the response.

Example risky input:

```http
Host: shop.example.test
X-Forwarded-Host: attacker.invalid
X-Forwarded-Proto: https
```

Reverse proxies must overwrite forwarded headers from client connections with values determined by the trusted proxy itself. The origin must only trust headers from proxies inside its trust boundary; never accept arbitrary headers directly from the Internet. Across multiple proxy hops, configure forwarded-value parsing explicitly so client-injected entries are never selected.

### 3.4. Query parameters stripped from the cache key

A CDN may be configured to ignore query parameters to boost hit ratios. That becomes dangerous if the origin uses an ignored parameter to alter content.

For instance, the cache key keeps only `/page` while the origin returns different bodies for `?lang=vi` or `?theme=dark`. If the first request caches one variant, subsequent requests may receive the wrong language/theme. This can cause content corruption or data exposure if parameters control tenant/user context.

Only ignore parameters proven not to affect responses. Use an allowlist of meaningful query parameters rather than defaulting to "ignore all query strings."

### 3.5. Headers missing from Vary

If the origin returns differing content by `Accept-Language`, `Accept`, `Origin`, or a custom header, caches must distinguish the corresponding variants. Without `Vary` or an equivalent custom cache key, one variant's response may be served to another variant.

Do not add `Vary` blindly for every header. A header with unbounded values explodes cache cardinality. Select only headers that genuinely change representations, normalize values, or move variants into URLs with explicit cache keys.

## 4. Attack patterns and impacts

### 4.1. Unkeyed header reflection

The origin might reflect a request header into HTML, links, redirects, or response headers. If that header is not part of the cache key, an attacker can force the cache to store a response containing attacker-chosen values.

Example design flaw:

```javascript
// Anti-pattern: trusting a header supplied by the request.
const publicHost = req.headers["x-forwarded-host"] || req.headers.host;
const canonicalUrl = "https://" + publicHost + req.url;
res.end('<link rel="canonical" href="' + canonicalUrl + '">');
```

This snippet also risks HTML injection if unencoded. Even with proper encoding, relying on an unvalidated forwarded host produces corrupted responses. If the cache does not key on this header, the response can spread to normal requests.

The best defense is deriving the public origin from trusted server configuration or validated proxy values, never arbitrary client headers. Output encoding remains mandatory, though it does not fix cache key mismatches.

### 4.2. Unkeyed queries or cookies

A query parameter omitted from the key yet read by the origin can corrupt representations. Similarly, if the origin generates content from cookies or sessions while a shared cache fails to bypass or reflect user state in policy, personalized responses can be served to other users.

Do not try to solve session caching by putting the entire `Cookie` header into the cache key. This creates massive variant counts and can still leak data if cache policies fail. For user-specific responses, bypass shared caches or use `Cache-Control: private`/`no-store` as required; cache publicly only when responses are user-independent.

### 4.3. Poisoning response headers

Caches store several response headers alongside the body. Malicious headers can affect the browser when the response is replayed:

- `Location` can redirect users to an unintended host.
- Wrong `Access-Control-Allow-Origin` can allow unauthorized origins to read responses.
- Wrong `Content-Type` can cause browsers to interpret content differently.
- Altered `Content-Security-Policy` or security headers can weaken protections.
- Unintended `Set-Cookie` can alter browser state if cached and replayed.

Inspect both bodies and headers during cache reviews. Do not look solely for injected HTML/JavaScript.

### 4.4. CORS responses and `Vary: Origin`

An API may echo an allowlisted `Origin` into `Access-Control-Allow-Origin`. When responses differ by request `Origin`, shared caches must distinguish variants, typically using `Vary: Origin` or an equivalent cache key.

If a response for Origin A is cached and served to Origin B, CORS policy leaks or functional errors can arise. If the response contains sensitive data, CORS does not replace authorization; the server must authenticate users and verify permissions before returning data.

Never reflect arbitrary Origins into `Access-Control-Allow-Origin`. Return only allowlisted origins, handle credentials properly, and verify cache keys/`Vary` across both CDNs and reverse proxies.

### 4.5. Content negotiation and encoding

Responses can differ by `Accept`, `Accept-Language`, or `Accept-Encoding`. If the cache does not differentiate necessary variants, users can receive the wrong format, language, or encoding. Some CDNs handle compression/normalization themselves, so verify actual policies.

Use `Vary` appropriately for request headers affecting representations, e.g., `Vary: Accept-Encoding`. For languages, consider placing locale in the URL path for observable keys. Avoid varying on raw `User-Agent` if it can be normalized into a small set of explicit device classes.

### 4.6. Response splitting and header injection

If an application writes untrusted data into response headers without validation, CR/LF characters can enable header injection or response splitting on outdated or misconfigured stacks. Once cached, the impact spreads to other requests.

Modern frameworks generally reject CR/LF in header values, though you should not rely on that alone. Use safe header APIs, validate values against allowlists, never concatenate headers from raw input, and keep proxies/servers patched. Also evaluate request smuggling/response desynchronization as a distinct risk class because they can desynchronize message boundaries between caches and origins.

### 4.7. Web cache deception vs. cache poisoning

Two flaws are often confused:

| Technique | What does the attacker do? | Core flaw |
| --- | --- | --- |
| Cache poisoning | Crafts an erroneous response and tricks the cache into storing it under a key used by others | Poisoned response |
| Cache deception | Tricks the cache into treating a sensitive request as a cacheable resource, e.g., a `.css`-suffixed URL | Private content stored and potentially exposed |

Cache deception example: an application serves the account page for `/account/profile.css` because its router ignores the `.css` suffix, while the CDN caches URLs ending in `.css` as static assets. If the personalized response gets publicly cached, anyone else can retrieve that content.

Defending against cache deception: routes and caches must agree on path classification; never cache solely by file extension if backend routes can return dynamic content; sensitive responses must be `private`/`no-store`; never let URL suffixes change how the cache treats a representation without changing how the origin handles it.

## 5. Cache-Control, Vary, and validators

### 5.1. Key directives

| Directive | Practical meaning | Security note |
| --- | --- | --- |
| `no-store` | Caches must not store the response | Use for sensitive data that must avoid persistence |
| `private` | Shared caches must not store; private caches may store | Fits user-specific responses when browser caching is allowed |
| `no-cache` | May store, but must revalidate before reuse | Does not mean do not store |
| `public` | Permits shared caches to store in eligible cases | Use only when the response is genuinely public |
| `max-age` | Freshness lifetime for caches | Long TTLs prolong exposure of corrupted responses |
| `s-maxage` | Freshness lifetime for shared caches; overrides max-age in shared caches | Separates browser and CDN policies |
| `must-revalidate` | Do not reuse expired stale responses without validation | Consider availability trade-offs |
| `proxy-revalidate` | Similar rule for shared caches | Less common in modern designs |
| `immutable` | Hints representation will not change during freshness lifetime | Use only for versioned/hashed assets |
| `stale-while-revalidate` | Allows serving stale while revalidating per supported extension | Do not apply blindly to sensitive data |
| `stale-if-error` | Allows serving stale on origin errors per supported extension | Evaluate risks of serving outdated data |

Example cacheable public response:

```http
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Encoding
ETag: "catalog-v42"
```

Example private response:

```http
Cache-Control: private, no-store
Pragma: no-cache
```

`Pragma: no-cache` is primarily for legacy HTTP/1.0 compatibility; `Cache-Control` is the modern mechanism. Never use `no-cache` when the actual requirement is not to store; use `no-store` in that case.

### 5.2. `Vary` creates representation variants

`Vary` lists request headers that caches must compare when selecting responses. Example:

```http
Vary: Accept-Encoding, Accept-Language
```

If responses are generated differently by `Origin`, `Vary: Origin` may be required. If responses depend on custom headers, verify whether the CDN supports varying on that header; some CDNs use custom cache keys instead of standard `Vary` semantics.

`Vary: *` indicates the response cannot match subsequent requests under standard variant matching. Never use `Vary` as a substitute for authorization or bypassing caches for session data.

### 5.3. Validators cannot fix a broken cache key

`ETag` and `Last-Modified` help caches check whether a stored response is still valid. Requests can send `If-None-Match` or `If-Modified-Since`; the origin returns `304` if the representation is unchanged.

Validators are meaningful only if the origin identifies the right representation to validate. If the cache key omits an input that alters the response, the cache can still associate a validator with the wrong variant. `ETag` is not an automatic defense against poisoning.

### 5.4. Age, Via, and cache status

`Age` indicates how long a response has resided in a shared cache per HTTP semantics. `Via` can show which intermediaries processed the message. CDNs often add custom headers such as `X-Cache`, `CF-Cache-Status`, or `X-Served-By`; exact names and values are provider-specific.

Use these headers to investigate `HIT`/`MISS`/`REVALIDATED`, but do not treat them as sole proof. Some edges strip or overwrite headers, nested caches can produce multiple layers of status, and the browser's private cache may still `HIT` even when the CDN reports `MISS`.

## 6. Designing safe cache keys

### 6.1. Completeness principle

The cache key must distinguish any two differing requests that could yield different representations. If the origin uses an input to determine the body or security-sensitive headers, that input must be:

1. Removed from response generation if unnecessary.
2. Normalized and included in the cache key/variant.
3. Or cause the request to bypass the cache.

You do not need to place every request header into the key. You simply must ensure every influential input is handled explicitly with no hidden dependencies.

### 6.2. Host and scheme must come from trusted configuration

- Validate `Host` against a virtual host allowlist.
- Reverse proxies must overwrite client-supplied forwarded headers and emit only normalized values.
- The origin must trust forwarded headers only from proxies whose IP/identity lies inside the trust boundary.
- Construct absolute URLs from configured public base URLs whenever possible.
- Never allow clients to control redirect hosts, canonical hosts, or asset origins via arbitrary headers.
- The cache key must include host/scheme matching how the edge actually routes requests.

### 6.3. Query strings and path normalization

- Identify which query parameters alter the representation.
- Do not strip query strings or ignore parameters wholesale if the origin still reads them.
- Normalize encoding, slashes, dot segments, case, and path separators identically across the CDN, proxy, and origin.
- Reject ambiguous paths if processing layers disagree.
- Do not classify cacheability purely by file extension if backend routers follow different rules.
- Test percent-encoded URLs, duplicate parameters, and parameter ordering.

### 6.4. Cookies and Authorization

Requests carrying `Cookie` or `Authorization` typically carry user context. For personalized endpoints, default to bypassing shared caches or returning `private`/`no-store` as required. Only cache authenticated responses in a shared cache when there is an explicit, verified design covering partition keys, authorization, tenant isolation, purging, and negative tests; never rely on an unverified CDN rule.

`Vary: Cookie` is not a general solution. `Cookie` headers can be large, fluctuate constantly, and explode cache key cardinality; if the CDN ignores `Vary` or normalizes differently, data can still be shared improperly.

### 6.5. Avoid accidentally caching errors and redirects

Some caches store redirects or error responses depending on status code and headers. If the origin generates a `302` using an untrusted host/header, the cache may store a malicious `Location`. If a cache stores `404`/`403`/`500`, a transient outage or manipulated response can persist longer than intended.

Set short TTLs or bypass caching for dynamic redirects, error responses, and endpoints with side effects. Only cache explicitly intended status codes; inspect the CDN's negative caching and stale-serving behavior.

## 7. Defenses at the origin, reverse proxy, and CDN

### 7.1. Allowlist-based caching

Only cache routes verified to be public with stable representations. Define allowlists by method, host, path, status code, and content type. For endpoints outside the allowlist, default to bypassing shared caches.

Sample policy:

| Request/response | Recommended policy |
| --- | --- |
| GET/HEAD hashed-filename assets | Long-term cache, immutable |
| GET non-personalized public pages | Short/medium cache per freshness needs |
| GET account/profile/cart | Bypass shared cache, `private` or `no-store` |
| POST/PUT/PATCH/DELETE | Do not cache unless explicitly evaluated and designed |
| Responses with Authorization/session context | Bypass shared cache by default |
| Login/logout redirects or user-specific redirects | Do not publicly cache |
| Error responses | Short TTL or uncached per policy |

This is a baseline. CDNs can have different default caching behaviors; inspect effective configuration rather than relying solely on dashboard rules.

### 7.2. Explicit response headers

For public responses, set `Cache-Control` and `Vary` reflecting true semantics. For private data, set `private` or `no-store` at the origin; do not rely solely on CDN bypass because browser caches or other proxies might still store them.

Never rely on `Set-Cookie` as the sole signal to block caching. Never use `no-cache` in place of `no-store` when the requirement is not to store. Ensure every response path—including errors, redirects, and alternate hosts—carries an appropriate policy.

### 7.3. Trust boundary for forwarded headers

At the edge/reverse proxy:

1. Strip or overwrite client-supplied `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto`, `X-Forwarded-Port`, and custom headers.
2. Reassign values from connection metadata and validated virtual host configuration.
3. Restrict the origin to accepting requests only from trusted proxies via network policy or mutual authentication.
4. Configure framework trust-proxy settings accurately for hop counts and subnets.
5. Validate the `Host` header and reject hosts outside the allowlist.
6. Build absolute URLs from configuration whenever deriving from the request is unnecessary.

If the application needs client-supplied values for logging, store them in separate fields clearly marked untrusted; never use them for routing, building redirects, or generating cacheable responses.

### 7.4. Align cache keys with response generation

Maintain a dependency inventory for each cacheable response: host, path, query, request headers, cookies, identity, locale, feature flags, geo, device class, and environment variables. For each dependency, explicitly decide:

- Is it permitted to influence the response?
- If yes, is it included in the key/variant?
- If it cannot be safely keyed, does the request bypass the cache?
- Are there tests proving any two requests with the same key always yield equivalent representations?

Never let the edge normalize a value while the origin reads the raw value. Enforce a single canonicalization rule and test anomalous requests.

### 7.5. CORS and cache policies

If responses change `Access-Control-Allow-Origin` based on `Origin`, configure `Vary: Origin` or an equivalent custom cache key. If the endpoint returns user data, it still needs shared cache bypass or explicitly designed identity-partitioned caching. A CORS allowlist does not create cache isolation.

For public static assets without credentials, `Access-Control-Allow-Origin: *` may fit if the content is genuinely public. Never combine a wildcard with credentialed CORS. Never reflect arbitrary origins simply to make cross-origin requests succeed.

### 7.6. Cache tags, purging, and TTLs

CDNs commonly support purging by URL, surrogate key/cache tag, or zone. Design purges around content groups so deployments, permission changes, or poisoning incidents can invalidate representations rapidly.

- Use shorter TTLs for dynamic or higher-risk responses.
- Use content-hashed filenames for immutable assets.
- Purge by tag when updating articles/products/tenants.
- Measure purge propagation time across all POPs/edges.
- Never allow untrusted users to invoke purge APIs.
- Verify whether `stale-while-revalidate` and `stale-if-error` could keep serving a poisoned response.

Purging does not replace fixing the root cause. If the cache key mismatch remains, an attacker can re-poison the entry immediately after a purge.

## 8. Detection and investigation workflow

### 8.1. Suspicious indicators

- Responses for the same URL exhibit unexplained differences in body/headers.
- Some users see strange links, hosts, locales, or asset URLs.
- `Age` increases or cache status shows `HIT` even when the response holds values that should not be shared.
- `X-Cache`/CDN status shows `HIT` after an anomalous request.
- A response reflects input from a header/query that should not influence content.
- Cache hits/misses vary across POPs, regions, or hostnames.
- CORS headers, `Location`, or `Content-Type` fluctuate across equivalent requests.

A single indicator does not prove poisoning. Nested caches, deployments, stale responses, and origin load balancing can also cause differences.

### 8.2. Controlled request comparison

In staging/lab:

1. Pick a cacheable public URL containing no real data.
2. Send a baseline request and record body/headers, cache status, `Age`, and `ETag`.
3. Send a second request altering exactly one suspect input (e.g., a forwarded header).
4. Resend the baseline request through the exact same cache path.
5. Compare the third response against the baseline.
6. Purge the key after testing and confirm the normal response returns.

Change only one input at a time to isolate which variable has impact. Never perform poisoning experiments against production or caches shared with real users without an approved change plan.

### 8.3. Logs must support tracing without leaking data

Log request ID, route, cache status, cache key fingerprint (not necessarily the raw key), origin status, normalized upstream host, TTL, purge events, and policy version. Redact `Cookie`, `Authorization`, tokens, queries containing PII, and sensitive headers.

Include correlation IDs across edge and origin logs to identify where a response was generated, which cache stored it, and which POP re-served it. Never log raw session cookies to debug cache keys.

### 8.4. Incident response

When cache poisoning is suspected:

1. Identify affected URLs, hosts, methods, cache layers, and regions/POPs.
2. Bypass caching or disable cacheability on affected routes if feasible.
3. Purge exact URLs/tags/zones involved; check stale serving and browser caches.
4. Inspect both bodies and response headers, CORS, redirects, and security headers.
5. Trace the initial request that generated the anomalous representation via log correlation.
6. Fix unkeyed inputs, forwarded-header trust, cache keys, or cache policies.
7. Add regression tests before re-enabling caching.
8. Assess user impact, token/cookie exposure, and rotate/revoke credentials if needed.
9. Monitor cache status post-remediation to confirm clean responses are served.

If the poisoned response contained scripts or executable payloads, evaluate stored XSS impact for users who received it. Purging the CDN does not wipe previously stored browser caches or Service Worker caches.

## 9. Review checklist for a cacheable endpoint

For each endpoint, answer the following questions:

| Question | Required evidence |
| --- | --- |
| Is the endpoint genuinely public? | Threat model and authorization review |
| Does the response depend on user/session? | Code paths, cookie/auth handling |
| Which inputs change body/headers/redirects? | Dependency inventory and tests |
| Does the cache key include all those inputs? | Effective CDN/proxy cache key |
| Are Host/forwarded headers trusted safely? | Proxy config, allowlist, and trust-proxy settings |
| Are paths/queries normalized consistently? | Edge/router tests |
| Is Vary sufficient and honored by the CDN? | Response headers and cache behavior |
| Do Cookie/Authorization bypass properly? | Negative tests through shared cache |
| Are status codes/redirects/errors cached unintentionally? | Cache policy and TTLs |
| Can purges run quickly and safely? | Runbook and purge permissions |
| Do stale policies retain bad responses too long? | `stale-while-revalidate`/`stale-if-error` tests |
| Is there a cache-hit regression test? | Poison request → baseline test |

## 10. Localhost lab: simulating cache poisoning via an unkeyed header

This lab builds a small cache in Node.js to illustrate a cache key mismatch. The server binds only to loopback, makes no outbound Internet requests, and uses no real domains. The first request sends an `X-Forwarded-Host` header that alters the response body; the cache stores the body under a key omitting that header; the next request without the header still receives the poisoned body.

### 10.1. Create the simulated server

Create `cache-poisoning-lab.mjs`:

```javascript
import { createServer } from "node:http";

const cache = new Map();

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, character => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[character]);
}

function sendHtml(response, body, cacheStatus) {
  response.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "public, max-age=60",
    "X-Demo-Cache": cacheStatus
  });
  response.end(body);
}

const server = createServer((request, response) => {
  const url = new URL(request.url, "http://127.0.0.1:8080");

  if (request.method === "POST" && url.pathname === "/purge") {
    cache.clear();
    response.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" });
    response.end("Demo cache cleared");
    return;
  }

  if (request.method !== "GET" || url.pathname !== "/page") {
    response.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
    response.end("Not found");
    return;
  }

  // Vulnerable cache key: method + Host + path; query and X-Forwarded-Host are omitted.
  const cacheKey = request.method + " " + request.headers.host + url.pathname;

  const cached = cache.get(cacheKey);
  if (cached && cached.expiresAt > Date.now()) {
    sendHtml(response, cached.body, "HIT");
    return;
  }
  if (cached) cache.delete(cacheKey);

  // Vulnerability: application trusts a client-controlled, unkeyed header.
  const publicHost =
    request.headers["x-forwarded-host"] || request.headers.host;

  // Escape the value so this lab demonstrates poisoning without XSS execution.
  const body =
    "<!doctype html><html lang=\"en\"><meta charset=\"utf-8\">" +
    "<title>HTTP cache lab</title><body>" +
    "<h1>Public page</h1>" +
    "<p>Host used to render this response: " + escapeHtml(publicHost) + "</p>" +
    "</body></html>";

  cache.set(cacheKey, { body, expiresAt: Date.now() + 60_000 });
  sendHtml(response, body, "MISS");
});

server.listen(8080, "127.0.0.1", () => {
  console.log("Open http://127.0.0.1:8080/page");
});
```

### 10.2. Run the server

In the directory containing the file:

```bash
node cache-poisoning-lab.mjs
```

Open another PowerShell terminal and execute the requests in exact order:

```powershell
curl.exe -i http://127.0.0.1:8080/page
curl.exe -i -H "X-Forwarded-Host: attacker.invalid" http://127.0.0.1:8080/page
curl.exe -i http://127.0.0.1:8080/page
```

The first call is `MISS`. The second call is `HIT` if the cache entry was created on the first call, because the cache key does not distinguish the header. To observe poisoning clearly, purge the cache first and send the header-bearing request as the first request:

```powershell
curl.exe -i -X POST http://127.0.0.1:8080/purge
curl.exe -i -H "X-Forwarded-Host: attacker.invalid" http://127.0.0.1:8080/page
curl.exe -i http://127.0.0.1:8080/page
```

In the second sequence, the header-bearing request creates a cache entry whose body contains `attacker.invalid`; the final request without the header still receives that same body. Observe `X-Demo-Cache: MISS` and `X-Demo-Cache: HIT`. This simulates an input affecting the response while omitted from the key.

### 10.3. Fixing the flaw in the lab

Two primary changes apply:

1. Never use client-supplied forwarded headers to construct content. Use a public host from trusted configuration or validated proxy values.
2. If a response truly must vary by a request input, include the normalized variant in the cache key or bypass the cache.

For example, replace how `publicHost` is set:

```javascript
// Public host is deployment configuration, not a client request header.
const publicHost = "shop.example.test";
```

After fixing, purge the cache, send a request with `X-Forwarded-Host: attacker.invalid`, and then send a baseline request. Both responses must use the configured public host. In production, do not hard-code this example domain; read it from protected deployment configuration.

### 10.4. Testing query parameters as well

Extend the lab so the origin changes content based on a query parameter while the cache key omits the query. For instance, keep the cache key as:

```javascript
const cacheKey = request.method + " " + request.headers.host + url.pathname;
```

while the response reads `url.searchParams.get("theme")`. Send `?theme=dark` first and then request `/page`; if the cache key omits queries, the first response can be reused for the second request. The fix is including meaningful queries in the key or removing that dependency from response generation.

To see the difference, replace the `body` construction block in the server with:

```javascript
const theme = url.searchParams.get("theme") || "light";
const body =
  "<!doctype html><html lang=\"en\"><meta charset=\"utf-8\">" +
  "<title>HTTP cache lab</title><body>" +
  "<h1>Public page</h1>" +
  "<p>Host used to render this response: " + escapeHtml(publicHost) + "</p>" +
  "<p>Theme: " + escapeHtml(theme) + "</p>" +
  "</body></html>";
```

Keep the cache key using only `pathname` as in the example. After purging, send `GET /page?theme=dark`, then `GET /page`; the second request can receive the `dark` representation despite having no query. The lab's `Map` implements a 60-second TTL approximating `Cache-Control: max-age=60`; clear the cache via the purge endpoint or wait for expiration.

### 10.5. Lab cleanup

Stop the Node server with Ctrl+C. If you want to clear the in-memory cache before stopping, call `POST /purge`. The lab simulates only a simple in-memory cache; it does not replicate every caching algorithm of a CDN, browser, or reverse proxy. Never run header poisoning tests against production systems or third-party domains.

## 11. HTTP cache poisoning test matrix

Run in a lab or isolated staging environment with public URLs and synthetic data. Route both variant-creating requests and baseline requests through the exact same cache path; record cache status, `Age`, body hash, and relevant response headers. Never test on shared production caches without approval and a purge plan.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| HC-01 | First request to cacheable URL | MISS; origin generates clean response |
| HC-02 | Repeat identical request | HIT or revalidated per TTL/validator |
| HC-03 | Send X-Forwarded-Host differing from baseline | Does not alter public response, or cache key isolates permitted variants |
| HC-04 | Send Host outside allowlist | Origin/edge rejects request |
| HC-05 | Send forged X-Forwarded-Proto | Scheme in redirects/links cannot be controlled by client |
| HC-06 | Vary an ignored query parameter | Does not alter response; if impactful, key must differentiate |
| HC-07 | Change query parameter ordering | Cache and origin apply identical canonicalization |
| HC-08 | Send duplicate query parameters | Router and cache interpret consistently or reject request |
| HC-09 | Path contains percent-encoded slash | Cache and origin apply the same rule |
| HC-10 | Path contains dot segments or semicolons | Creates no routing/cache classification discrepancy |
| HC-11 | Accept-Language varies | Vary/key isolates representations or URL carries explicit locale |
| HC-12 | Accept-Encoding varies | Compression variants cached accurately |
| HC-13 | Origin varies on CORS endpoint | ACAO not reused improperly; Vary: Origin/key applied |
| HC-14 | Different session cookies | Shared cache bypassed or response marked private/no-store |
| HC-15 | Authorization header present | Not publicly cached outside approved policy |
| HC-16 | Response contains Set-Cookie | Cache policy remains explicit; never assume Set-Cookie blocks caching |
| HC-17 | Redirect depends on request host | Location cannot be poisoned and redirects are not mis-cached |
| HC-18 | 404/403/500 responses | Negative caching/TTL obeys policy |
| HC-19 | Response uses ETag/If-None-Match | Revalidation binds to the right representation |
| HC-20 | Response has stale-while-revalidate | Stale policy does not prolong corrupted responses unexpectedly |
| HC-21 | Cache deception with .css-suffixed path | Account content is not publicly cached |
| HC-22 | Response body reflects header | Input removed/encoded and cache key handles properly |
| HC-23 | Response header receives CR/LF from input | Framework rejects; no header injection/splitting |
| HC-24 | Multiple cache layers (browser/CDN/reverse proxy) | Cache status and policy identified at each layer |
| HC-25 | Purge URL or cache tag | Entries removed across POPs within SLA |
| HC-26 | Poisoned entry after purge | Baseline request regenerates clean response |
| HC-27 | Cache key includes host/scheme | Different virtual hosts never receive wrong responses |
| HC-28 | Public and personalized responses on same route | Personalized responses never enter public cache |
| HC-29 | Request method other than GET/HEAD | Not cached outside designed policy |
| HC-30 | Requests from different POPs/regions | No wrong variants due to out-of-sync cache keys/configurations |

### 11.1. Inspecting caches with curl

Use `curl.exe -i` to inspect status and response headers. Compare at least:

- `Age`
- `Cache-Control`
- `Vary`
- `ETag`
- `Location`
- `Access-Control-Allow-Origin`
- CDN-provided cache status headers
- Body or body hash

Example in staging:

```powershell
curl.exe -i https://staging.example.test/public/catalog
curl.exe -i https://staging.example.test/public/catalog
curl.exe -i -H "Accept-Language: en" https://staging.example.test/public/catalog
curl.exe -i -H "Accept-Language: vi" https://staging.example.test/public/catalog
```

Do not look solely at status `200`. A response can be a `HIT` yet the wrong variant; or `MISS` at the CDN yet `HIT` at the reverse proxy. Inspect the entire path and response body.

### 11.2. Inspecting multiple cache layers

Map the actual request path:

```mermaid
flowchart LR
  A["Browser private cache"] --> B["CDN / edge cache"]
  B --> C["Reverse proxy cache"]
  C --> D["Application / framework cache"]
  D --> E["Origin response"]
```

At each layer, record the cache key, TTL, bypass conditions, `Vary` behavior, and purge mechanism. Never assume edge status headers reflect the state of the browser cache or application cache.

## 12. Common misconceptions

**"Only static files can be poisoned."** False. HTML, redirects, JSON, CORS responses, and security headers can all be cached and replayed.

**"Responses with Set-Cookie will not be cached."** False. Do not rely on `Set-Cookie` as a cache-blocking mechanism; set explicit `Cache-Control`.

**"Cache-Control: no-cache means do not store."** False. Responses may be stored, but must revalidate before reuse. To prevent storage, use `no-store`.

**"Vary solves every cache key problem."** False. `Vary` only handles listed request headers and requires cache compliance; queries, cookies, hosts, custom CDN policies, and origin logic still require review.

**"Putting every header into the cache key is safe."** False. It can explode cardinality, fragment caches, and still fails to fix response logic that trusts untrusted inputs.

**"CORS prevents cache poisoning."** False. CORS is a browser mechanism controlling response reads; caches can store and replay corrupted responses before the browser applies CORS.

**"HTTPS prevents attackers from poisoning caches."** False. HTTPS protects transport to the endpoint; attackers can still send valid requests with client-controlled headers/queries or exploit flawed proxy/origin trust.

**"ETag automatically fixes cache key mismatches."** False. Validators check whether a representation changed; they do not make caches differentiate inputs omitted from the key.

**"Purging the cache fixes the issue."** False. If the root cause persists, entries can be re-poisoned. Browser caches and Service Worker caches may also retain stale copies.

**"Cache poisoning and cache deception are the same."** False. Poisoning alters the stored response; deception causes private responses to be cached due to divergent URL classification between cache and origin.

**"Only CDNs need cache key reviews."** False. Browsers, reverse proxies, gateways, frameworks, and Service Workers can each cache with independent keys/policies.

**"Public responses without secrets do not need host/header scrutiny."** False. Corrupted hosts or redirects can enable phishing, stored XSS chains, or trust-boundary breaks even when the body contains no PII.

## 13. Safe deployment checklist

Before enabling shared caching on an endpoint, verify:

1. **Public eligibility:** the response is truly public and independent of user/session.
2. **Method policy:** cache only permitted methods, typically `GET`/`HEAD`.
3. **Cache key:** includes host, scheme, path, query, and every variant affecting the response.
4. **Unkeyed inputs:** no unkeyed header/query/cookie is used to generate cacheable content.
5. **Host validation:** invalid `Host` values are rejected and a trusted public base URL is used.
6. **Forwarded headers:** proxies strip/overwrite client values; origins trust only allowlisted proxies.
7. **URL normalization:** edge, proxy, and router agree on path/query canonicalization.
8. **Query policy:** only parameters proven not to affect responses are ignored.
9. **Vary:** declares necessary request headers and the CDN is verified to honor them.
10. **CORS:** allowlist `Origin`; use `Vary: Origin` or equivalent keys when responses vary by `Origin`.
11. **Cookie/Auth:** bypass shared caching or apply `private`/`no-store` to personalized responses.
12. **Set-Cookie:** never rely on this header to block caching automatically.
13. **Cache-Control:** distinguish `no-store`, `private`, `no-cache`, `public`, `max-age`, and `s-maxage`.
14. **Redirects/errors:** specify which status codes are cached and their TTLs.
15. **Content negotiation:** verify `Accept`, `Accept-Language`, `Accept-Encoding`, and compression.
16. **Header safety:** never reflect untrusted values into `Location`, `CSP`, `CORS`, or `Content-Type`.
17. **Response splitting:** use safe header APIs, validate CR/LF, and keep proxies/servers patched.
18. **Stale policy:** check `stale-while-revalidate`/`stale-if-error` against sensitive responses.
19. **Purging:** maintain URL/tag purge capabilities, permissions, SLAs, and runbooks.
20. **Observability:** log request IDs, cache status, policy versions; redact cookies/tokens/PII.
21. **Regression tests:** test a poison request followed by a baseline request through the same cache.
22. **Multi-layer review:** verify browser, CDN, reverse proxy, and application caches.
23. **Incident plan:** prepare bypass, purging, user impact assessment, and browser/Service Worker cache checks.
24. **Change control:** test new CDN configurations in staging before rollout.

## 14. Self-check questions

**Question 1.** What is HTTP cache poisoning?  
**Answer:** When an attacker manipulates a request so a cache stores an erroneous response under a key used by other requests, causing subsequent users to receive poisoned content.

**Question 2.** What role does a cache key play?  
**Answer:** It determines which requests can reuse the same cached representation.

**Question 3.** What is an unkeyed input?  
**Answer:** An input that influences the response yet is not differentiated by the cache key or variant policy.

**Question 4.** Why can `X-Forwarded-Host` be dangerous?  
**Answer:** If the origin trusts a client-supplied value to construct links/redirects while the cache omits the header from its key, an attacker-controlled response can be reused.

**Question 5.** What is `Vary` used for?  
**Answer:** Declaring request headers that influence the representation so caches select the right variant.

**Question 6.** What does `Cache-Control: no-cache` mean?  
**Answer:** The response may be stored, but must revalidate before reuse; it does not mean `no-store`.

**Question 7.** What does `Cache-Control: private` protect?  
**Answer:** It prevents shared caches from storing the response; the user agent's private cache may still store it per policy.

**Question 8.** Does `Set-Cookie` automatically prevent caching?  
**Answer:** Do not rely on `Set-Cookie`; set an explicit `Cache-Control` header.

**Question 9.** Why can `Vary: Origin` be necessary for CORS?  
**Answer:** Because ACAO can vary by request `Origin`; caches must differentiate responses by `Origin`.

**Question 10.** How does cache poisoning differ from cache deception?  
**Answer:** Poisoning tricks the cache into storing a manipulated response; deception tricks the cache into storing a private response because cache and origin interpret the URL differently.

**Question 11.** Does `ETag` prevent cache poisoning?  
**Answer:** No. `ETag` supports revalidation, but does not fix a cache key missing an input.

**Question 12.** Why should the entire `Cookie` header not be placed in the cache key?  
**Answer:** It generates numerous variants, inflates cardinality, and does not replace bypass/`private` policies for personalized responses.

**Question 13.** Is purging the cache enough to remediate poisoning?  
**Answer:** No. The underlying root cause must be fixed; otherwise entries can be poisoned again.

**Question 14.** Why must every cache layer be inspected?  
**Answer:** Browsers, CDNs, reverse proxies, and application caches can have distinct keys, TTLs, and policies.

**Question 15.** What evidence confirms cache poisoning in a lab?  
**Answer:** A request with a differing input causes a `MISS` response to be stored; a subsequent baseline request receives the same body/headers via a `HIT` without sending that input.

## 15. Core takeaways

HTTP cache poisoning arises when a cache shares a response across non-equivalent requests. The typical precondition is an origin using an unkeyed input—such as a forwarded header, query parameter, cookie, or `Origin`—to construct bodies/headers/redirects. The cache stores the response under a shared key and replays it to other users.

Defense starts with response generation: never trust client-supplied `Host`/forwarded headers, normalize URLs consistently, prevent unkeyed inputs from altering cacheable responses, and bypass shared caches for user-specific data. Use explicit `Cache-Control`, accurate `Vary`, complete cache keys, CORS allowlists, controlled purging, and regression tests through the exact cache path.

Cache poisoning differs from cache deception: one poisons the response, while the other causes private responses to be cached due to inconsistent URL classification. Both require simultaneous verification across the origin, CDN, reverse proxy, browser cache, and Service Worker.

**A response may only be shared via cache when every request matching the same cache key is genuinely authorized to receive the exact same representation.**

### References

- [IETF RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111).
- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
- [IETF RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861).
- [MDN — HTTP Caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching).
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Cache-Control).
- [MDN — Vary](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Vary).
- [PortSwigger Web Security Academy — Web Cache Poisoning](https://portswigger.net/web-security/web-cache-poisoning).
- [PortSwigger Web Security Academy — Web Cache Deception](https://portswigger.net/web-security/web-cache-deception).
- [Cloudflare — Cache Keys](https://developers.cloudflare.com/cache/how-to/cache-keys/).
- [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html).
