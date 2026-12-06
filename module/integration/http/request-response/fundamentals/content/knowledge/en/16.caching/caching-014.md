# Query Parameters, Cookies, and Intermediary Caching Policies

When a client sends `GET /products?category=book&page=2`, the browser may retrieve a stored response, or forward the request through a proxy/CDN before reaching the origin server. If the same URL is requested by two users, the intermediary may **reuse a single response** to reduce latency and backend load. That is valid only when the response is genuinely equivalent for both requests.

Two common sources of confusion:

- **Query strings** hold parameters that produce different content, yet can also hold parameters used solely for campaign tracking. Mistakenly omitting a meaningful parameter from the **cache key** can return wrong data; keeping every insignificant parameter lowers cache hit ratios.
- **Cookies** may hold low-impact preferences, yet can also identify login sessions, shopping carts, pricing tiers, or tenants. If a CDN shares a cookie-dependent response without distinguishing users, the consequence can be **personal data exposure**.

This lesson sits within the **Caching** topic of the HTTP request–response journey. Its goal is to read URLs, request headers, and response headers accurately, understand which caches are permitted to store responses, how intermediaries choose responses to reuse, and how to self-diagnose freshness, correctness, and privacy bugs.

## 1. Three Independent Decisions of an HTTP Cache

When a request passes through a proxy or CDN, the intermediary typically resolves three distinct questions:

1. **Can the response be stored?** Based on HTTP semantics, method, status, headers such as `Cache-Control`, and the intermediary's enforced policy.
2. **Which request does a stored response match?** Based on the cache key: normally method and target URI; for content variants, potentially adding selection dimensions specified by `Vary` and CDN policy.
3. **Is the stored response still usable?** Based on *freshness*, `Age`, `max-age`, `s-maxage`, or revalidation via `ETag`/`Last-Modified`.

```mermaid
flowchart TD
    A["Client GET /products?category=book&page=2<br/>Cookie: session=..."] --> B["Browser HTTP cache"]
    B -->|"Stored entry unusable"| C["Proxy / CDN"]
    C --> D{"Can a stored<br/>response be used?"}
    D -->|"Cache hit, still fresh"| E["Return response from CDN"]
    D -->|"Miss / needs revalidation"| F["Origin application"]
    F --> G["Read data, build HTTP response"]
    G --> C
    E --> B
    C --> B
    B --> H["Client receives response"]
```

A CDN **cache hit** does not guarantee correct data. If the key fails to distinguish a parameter that affects the body, or if account A's response is treated as public, the cache may reply fast yet reply **wrong**.

Conversely, a cache miss is not a bug: for private data or rapidly changing data, intentionally skipping the shared cache is the right decision.

## 2. How Do Query Strings Identify Resources?

The target URI consists of the path and the query string after `?`. Under HTTP caching semantics, the cache key is normally based on **request method and target URI**; the query is part of the URI. CDNs can offer configuration to normalize or select parameters to build custom cache keys, so actual behavior must be verified.

Example:

```http
GET /products?category=book&page=1 HTTP/1.1
Host: shop.example.com
Accept: application/json
```

and

```http
GET /products?category=book&page=2 HTTP/1.1
Host: shop.example.com
Accept: application/json
```

These are two distinct target URIs. If `page` determines the product list, `page` must remain in the content-distinction logic. A `page=1` response cannot substitute for `page=2`.

### Classifying Parameters by Impact on Response

| Example Parameter | Can Change Response? | Cache Key Implication |
|---|---|---|
| `category=book` | Yes: filters category. | Must distinguish by value if response depends on it. |
| `page=2`, `limit=20` | Yes: pagination. | Must distinguish; bound maximum values to avoid unbounded variants. |
| `sort=price_asc` | Yes: changes order. | Must distinguish if server applies sort. |
| `lang=vi`, `currency=VND` | Yes: translation and currency. | Must distinguish or put these dimensions into URL/path by design. |
| `utm_source=email` | Usually only for analytics. | *May* omit from key if verified not to affect status, body, or important headers. |
| `ref=partnerA` | Might be analytics only, or could change commission/content. | Do not assume it can be omitted; check business logic. |
| `coupon=SAVE20` | May affect pricing or discount eligibility. | Must not omit if response depends on coupon; consider avoiding shared caching for personalized content. |
| `token=...`, `signature=...` | May be access credentials or signed URLs. | Requires access boundaries and tailored cache policies, avoiding leaks via logs/cache. |

There is no universal rule saying "cache all queries" or "never cache URLs with queries." Modern HTTP caching **does not forbid storing a response merely because the URL contains `?`**.

### URLs That Look Similar Are Not Necessarily Equivalent

Consider:

```text
/products?page=1&sort=price
/products?sort=price&page=1
/products?page=01&sort=price
/products?page=1&page=2
/products?page=1&sort=Price
/products?page=1&sort=price&utm_source=mail
```

At the application layer, the first two lines *might* be processed identically if the parser treats parameter order as irrelevant. However, query order, capitalization, duplicate parameters, empty values, percent-encoding, and decoding rules can all influence how a server interprets the URL.

**Never normalize or strip parameters on intuition alone.** Sorting queries, removing extra delimiters, normalizing `01` to `1`, or picking the first/last value of a duplicate parameter is safe only when the origin and cache **interpret them identically**.

Especially dangerous is when a CDN picks the first `page` parameter for the cache key while the application picks the last `page` parameter to generate content. An attacker could produce a response mismatched with the meaning the cache assigns to the URL.

### Controlled Query Normalization

A stable strategy for a public catalog API could be:

1. Explicitly define the set of parameters affecting data: `category`, `page`, `sort`, `lang`.
2. Normalize values using a **unified rule at both CDN and origin**: e.g., `page` as a positive integer, `sort` restricted to an allowlist.
3. Exclude from the cache key analytics parameters verified not to alter content, status, or response policy.
4. Ensure missing queries, invalid values, and duplicate parameters are handled identically across layers.
5. Test boundary cases and compare real responses before enabling on the CDN.

**Illustrative** configuration example (not syntax specific to any single CDN):

```text
Route: GET /products
Eligible for shared cache: valid public responses
Cache key:
  scheme + host + path
  + category (after normalization)
  + page     (after normalization)
  + sort     (after normalization)
  + lang     (after normalization)
Ignored for key:
  utm_source, utm_medium
Bypass cache:
  authorization or personalized content
```

Do not strip `utm_source` if the origin actually changes banners, redirects, `Set-Cookie`, or headers based on it; in that case the two responses are no longer reliably equivalent.

## 3. How Do Cookies Affect Content and Cache Keys?

HTTP cookies are issued by the server via `Set-Cookie` and sent back in the `Cookie` header when browser conditions match. For example:

```http
GET /home HTTP/1.1
Host: shop.example.com
Cookie: session=s_alice; locale=vi; experiment=B
```

The response of `GET /home` may depend on:

- `session`: displaying Alice's name, cart, or login state.
- `locale`: switching interface language.
- `experiment`: selecting A/B variant.
- Analytics cookies: may leave returned HTML unchanged.

If a CDN shares a `/home` response between Alice and Bob while the body contains Alice's name or details, that is a **severe** cache design flaw.

### Key Points About Cookie and Set-Cookie Headers

- **Having a `Cookie` header in the request does not automatically forbid an HTTP cache from storing or reusing a response.** The decision still depends on response headers and cache policies.
- **Having `Set-Cookie` in the response does not automatically make the response uncacheable under HTTP semantics.** Many CDNs have vendor defaults or specific settings for `Set-Cookie`, yet you should not rely on a blanket assumption.
- `HttpOnly` and `Secure` protect cookies for their intended purposes; they **do not replace anti-shared-cache policies for personal data**.
- `SameSite` governs certain browser conditions for sending cookies on cross-site interactions; it **does not decide** whether a CDN caches the response.
- Cookies are one way of carrying state; responses can also be personalized by `Authorization`, queries, host, custom headers, or data inferred from the request.

### Four Practical Policies for Cookies

| Pattern | When Usable | Risks / Checks Required |
|---|---|---|
| **Bypass shared cache when auth cookie is present** | Personal pages, cart, profile API. | Match exact session cookie names; do not let a stray cookie alter policy without understanding traffic. |
| **Cache public content, ignore unrelated cookies** | CSS, images, session-independent catalog pages. | Origin must genuinely return identical content regardless of ignored cookies; never accidentally cache a user's `Set-Cookie`. |
| **Vary by a single non-sensitive cookie** | Language UI `locale` or public A/B test. | Key only valid values; bound cardinality and exclude personally identifiable info. |
| **Vary on entire Cookie header** | Only under very strict control with a specific reason. | Cookies change frequently, easily exploding variant count and cutting cache hits; not a security guarantee for personal content. |

You may encounter:

```http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=60
Vary: Cookie
Content-Type: text/html
```

`Vary: Cookie` instructs HTTP caches to consider the matching request's `Cookie` header when selecting a response. However, **this should not be treated as a substitute for `private` or `no-store`** on account data. CDN configurations might ignore or handle `Vary` specially, and the full Cookie string can create countless useless cache keys. For private responses, preventing shared caches from storing them upfront is clearer and safer.

If a catalog page only changes language, you can standardize on a `lang=vi` query or a header with `Vary: Accept-Language`; always match how the origin actually selects the language. Never put all cookies into the key when a small, bounded variant suffices.

## 4. Intermediary Caching Policies

Distinguish the **browser** (private HTTP cache) from the **CDN/proxy** (shared HTTP cache). A directive may allow browser storage while forbidding CDN storage.

| Response Header | Meaning for HTTP Cache | Common Recommendation |
|---|---|---|
| `Cache-Control: public, max-age=60` | Allows compliant caches to store the public response and consider it fresh for 60 seconds. | Public data, content independent of accounts. |
| `Cache-Control: public, max-age=30, s-maxage=120` | Shared caches apply 120 seconds per `s-maxage`; private caches apply `max-age=30`. | When CDN should cache longer than browsers. |
| `Cache-Control: private` | Shared caches must not store; private caches may store if not further restricted. | User-owned response permitted to cache in browser. |
| `Cache-Control: no-store` | Compliant caches must not store request/response for reuse. | Login, account data, or sensitive responses. |
| `Cache-Control: no-cache` | May store, but must revalidate before reusing the stored response. | When version verification at origin is needed; differs from `no-store`. |
| `Cache-Control: must-revalidate` | Cache must not arbitrarily reuse a stale response without revalidating as required by the directive. | When freshness expires and strict stale handling is required. |
| `Vary: Accept-Language` | Distinguishes responses by the `Accept-Language` request header. | Responses genuinely having language variants. |
| `ETag: "v7"` | Validator for revalidation; client/cache can send `If-None-Match`. | Resources with identifiable representation versions. |

**Three configuration layers must be cross-checked:** headers sent by the origin, CDN policy governing cache/bypass/key decisions, and final headers seen by the client. An edge cache rule can be configured differently from what the origin response intends; know exactly which policies your CDN obeys or overrides.

### Public and Private Response Examples

Public catalog:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120
ETag: "catalog-book-page2-v18"

{"category":"book","page":2,"items":[{"id":42,"name":"HTTP Fundamentals"}]}
```

Account data:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"accountId":"alice","orders":[{"id":"o-183"}]}
```

If endpoint `/account` depends on a session cookie, **do not configure public edge caching by URL `/account`**. Merely putting `session` into the cache key remains a weak workaround because it can inadvertently place session data into keys/logs, is hard to revoke, and leaks if edge and origin diverge.

For requests carrying `Authorization`, shared caches are also subject to specific HTTP caching restrictions; explicit permissive directives like `public` or `s-maxage` can alter those conditions. For personal data, proactively set non-shared-cache policies rather than relying passively on the presence of an auth header.

### When Origin Headers and CDN Policy Conflict

Suppose the origin returns `Cache-Control: private` for `/account`, yet a CDN rule is configured to force caching of all `200` responses matching `/api/*`. Treat this as a **configuration hazard** that must be verified and fixed: edge policy can undermine privacy goals.

Conversely, suppose the origin returns `Cache-Control: public, max-age=3600` for products, yet the CDN bypasses cache whenever any cookie is present. Logged-in users can hurt cache hit rates even though product JSON is completely public. Measure hits/misses and check whether that cookie actually affects the response before tuning.

## 5. Cache Key Differs from Cache Eligibility

A common CDN rule looks like:

```text
IF method == GET
AND path starts_with "/products"
THEN cache by URL, ignore all query parameters
```

This rule is **wrong** if `/products?page=1` and `/products?page=2` return different data. Although the response is cacheable, the cache key collapsed two resources into one.

Another mistake:

```text
IF path == "/dashboard"
THEN cache response by full URL, TTL = 10 min
```

Even with all query parameters included in the key, `/dashboard` content depends on each user's session cookie. Here **shared-cache eligibility** itself is wrong. These two failure modes have different fixes:

- **Wrong key:** retain all input dimensions determining the response or split resources; normalize consistently with the origin.
- **Wrong storage scope:** forbid shared caching on private responses; use `private`/`no-store` and configure safe bypasses at the CDN.

### Example: Same URL, Different Cookies

Suppose:

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: session=alice
```

The origin returns:

```http
HTTP/1.1 200 OK
Content-Type: text/html
Cache-Control: private

<h1>Hello Alice</h1>
```

A shared HTTP cache obeying `private` must not store this response. If the edge ignores the directive and caches under `GET https://app.example.com/dashboard`, Bob's request can receive Alice's content. Merely adding `Vary: Cookie` does not make the system safe; the wrong caching policy at the edge must be fixed directly.

### Example: Only Part of the Query Affects Content

```text
Request A: /products?category=book&page=2&utm_source=email
Request B: /products?category=book&page=2&utm_source=social
```

These two requests **can** share a response if the origin returns no different content or headers for `utm_source`. In contrast:

```text
Request C: /products?category=book&page=1
Request D: /products?category=book&page=2
```

Normally they cannot share a response if `page` paginates results. Selective cache keys can raise hit rates, yet must be verified against real requests.

## 6. Cache Poisoning and Data Leaks from Overlooked Inputs

**Cache poisoning** occurs when an external party manipulates an input used by the origin to generate a response, while the cache **fails to include that input in response differentiation**. An unexpectedly altered response can then be stored and served to subsequent users.

Scenarios to guard against:

1. **Ignoring a meaningful query parameter:** CDN ignores `lang` while origin returns Vietnamese/English HTML depending on `lang`.
2. **Ignoring content-altering headers:** origin constructs absolute links from a client-supplied header while CDN neither keys on nor sanitizes that input.
3. **Query parsing mismatches:** CDN uses the first parameter value while origin uses the last; requests with duplicate parameters create a mismatch between key and body.
4. **Ignoring tenant or session:** same `/reports` URL serves data belonging to different organizations/users.
5. **Collapsing non-equivalent methods or hosts:** custom cache keys fail to properly separate host/scheme or method as required.

Not every cache-key bug gets exploited, yet these examples show that cache keys are a **correctness and security boundary**, not just a performance trick.

**Engineering safeguards:**

- Build cache keys from the inputs that actually determine the representation, with compatible parsers/canonicalization between edge and origin.
- Never shared-cache personal or access-restricted responses; guard cookies, `Authorization`, tenants, and sessions.
- Verify whether the origin emits varying responses based on unkeyed headers; apply `Vary` aligned with true variants.
- Never blindly reflect unvalidated user input into shared-cached headers/bodies; validate host, query, redirect targets, and dynamic values.
- For endpoints whose policies changed, purge cached entries that might have been stored under wrong keys.
- Write integration tests with pairs of requests differing by one parameter/cookie to verify when responses must match or differ.

**Note:** *cache deception* techniques can also cause private responses to be stored when paths are interpreted differently between origin and CDN (e.g., a URL looking like a static file while a dynamic route returns personal data). Beyond queries and cookies, routing/path consistency and content classification matter too.

## 7. CORS, Vary, and Multi-Variant Responses at a CDN

An API may return `Access-Control-Allow-Origin` based on the request `Origin`:

```http
GET /public-data?lang=vi HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
```

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json
Cache-Control: public, max-age=60

{"message":"Hello"}
```

`Vary: Origin` informs caches that response headers change depending on request origin. If the CDN omits `Origin` from its key while response headers vary, it can return the wrong `Access-Control-Allow-Origin` to another site. This illustrates that **headers are also part of a response that must be cached accurately**, even when bodies are identical.

However, `Vary: Origin` **does not protect Cookie-scoped private data**. For credentialed cross-origin responses, `Access-Control-Allow-Origin: *` does not allow JavaScript to read content with credentials; the server must configure origins and credentials appropriately. CORS governs which sites JavaScript can read responses from—it **does not replace shared-caching eligibility decisions**.

Similarly, `Vary: Accept-Language` helps for localized bodies, and `Vary: Accept-Encoding` applies to compressed representations. Declare the exact variance dimensions and avoid unnecessary `Vary` headers that fragment the cache.

## 8. Token URLs, Signed URLs, and Sensitive Queries

Some applications place access credentials into URLs:

```text
/download/report.pdf?token=opaque-token
/media/image.jpg?expires=...&signature=...
/callback?code=one-time-code
```

The concern extends beyond cache keys. Query strings can appear in browser history, proxy logs, observability tools, CDN records, or anywhere URLs are shared. Long-lived session tokens or sensitive personal info should not be placed in URLs if a better design is available.

For **signed URLs**, the CDN typically needs to validate signatures and expiration via a supported workflow, enforcing access scope before serving cached content. If the cache key ignores `signature` or `expires`, safety depends heavily on **independent access checks before every cache hit**; never assume the cache verifies permissions by itself.

For genuinely private content such as bank statements or account reports, prefer `Cache-Control: private` or `no-store` depending on functional and security requirements; avoid caching at shared edges unless an authorization mechanism is specifically designed and verified. Once a token expires or is revoked, a fresh cached copy at an intermediary becomes a vulnerability if permission checks do not run at access time.

## 9. Reading Request–Response Traces Through a CDN

Imagine three requests arriving at a public catalog API:

```text
T0  Alice  GET /products?category=book&page=1&utm_source=email
    CDN: MISS -> Origin returns 200; public, s-maxage=120
    CDN stores under key: /products?category=book&page=1

T1  Bob    GET /products?category=book&page=1&utm_source=social
    CDN: HIT -> reuses stored copy if utm_source does not affect response

T2  Carol  GET /products?category=book&page=2
    CDN: MISS -> needs a different response if page determines content
```

If T2 instead results in a HIT for `page=1`, inspect the **cache key** immediately. If T1 receives a promotional banner specific to `email`, revisit the assumption that `utm_source` does not affect the response.

Another trace, involving a session cookie:

```text
T0  Alice  GET /account
    Cookie: session=alice
    Origin: 200; Cache-Control: no-store

T1  Bob    GET /account
    Cookie: session=bob
    Shared CDN must not return Alice's body from cache
```

In the second trace, the goal is not raising hit rates; the goal is **never storing or sharing sensitive responses**.

### Clues to Look for in Network Tabs and Logs

| Signal | Careful Interpretation |
|---|---|
| `Age: 47` | Cache reports estimated response age in seconds; useful for judging how long the entry has existed. |
| `Cache-Status` | Standardized header recording cache status when supported; inspect each component's details. |
| `X-Cache: HIT`, `CF-Cache-Status`, or custom headers | Provider-dependent headers; check documentation for the specific CDN in use. |
| `Cache-Control`, `Vary` | Expresses response caching/variant intent; still verify actual CDN edge policy. |
| `Set-Cookie` | Indicates the response may manipulate cookies; alone does not prove whether it was cached. |
| `304 Not Modified` | Revalidation response; carries no new resource body. |
| No logs at origin | Could be a CDN HTTP cache hit, or an instrumentation/routing issue; correlate with request IDs and timestamps. |

Inspecting with `curl`:

```bash
# Check public response and cache headers.
curl -i 'https://shop.example.com/products?category=book&page=1'

# Change a parameter affecting content.
curl -i 'https://shop.example.com/products?category=book&page=2'

# Change a parameter assumed to be analytics-only.
curl -i 'https://shop.example.com/products?category=book&page=1&utm_source=email'

# Send a cookie to check whether the edge differentiates responses.
curl -i -H 'Cookie: locale=vi' \
  'https://shop.example.com/products?category=book&page=1'

# Ask HTTP caches to revalidate before using stored entries.
curl -i -H 'Cache-Control: no-cache' \
  'https://shop.example.com/products?category=book&page=1'
```

By default, `curl` does not operate a browser HTTP cache across commands. However, requests can traverse a **CDN**, so you may still observe cached responses or an `Age` header. Sending `Cache-Control: no-cache` on a request does not force application-code/Redis caches to refresh and does not substitute for inspecting CDN cache policy.

For sensitive endpoints, never paste real session cookies or signed URLs into examples, logs, or public tools.

## 10. Workflow for Designing and Testing CDN Policies

Before enabling shared caching on a route, check in this order:

1. **Describe the response.** Which URL parameters, headers, cookies, tenants, and states does it depend on? Is any content user-specific?
2. **Decide storage eligibility.** Only shared responses suit shared caches. Authenticated/personalized content needs `private`/`no-store` or a specialized verified design.
3. **Design the cache key.** Include every dimension altering the response; normalize queries consistently; ignore only parameters proven unrelated; avoid excessive cardinality.
4. **Choose TTL and revalidation.** Set `max-age`, `s-maxage`, and `ETag`/`Last-Modified` where appropriate; specify how to purge/invalidate if data changes before TTL expires.
5. **Reconcile origin headers and edge policy.** Check how the CDN handles `Cookie`, `Set-Cookie`, `Authorization`, `Vary`, and cache directives.
6. **Test request pairs.** Compare different users, two pages, two locales, with/without cookies, valid/expired tokens, duplicate parameters, and reordered queries.
7. **Observe after deployment.** Monitor hit rate, `Age`, stale ratio, variant mismatches, origin request rate, and accurate purge scope.

### Illustrative Test Matrix

| Request A and B Differ In… | Expected Outcome for Described Endpoint Design | What to Verify |
|---|---|---|
| `utm_source` on a catalog page that **does not alter content** | Can share the response. | Status, headers, and body truly match; no unintended `Set-Cookie`. |
| `page=1` and `page=2` | Must not share if lists differ. | Cache key includes `page` and hits return accurate data. |
| `lang=vi` and `lang=en` | Must not mix variants. | Query/header variant, `Vary`, and edge policy align. |
| Session cookies for Alice and Bob on `/account` | Never shared-cached. | `private`/`no-store` headers and zero shared CDN entries. |
| Analytics cookie on public static asset | Can share the response. | Origin does not alter asset, sensitive headers, or cookies per request. |
| Valid vs. expired `token` on signed URL | Access follows current permission rules. | Signature/expiry verified even on CDN hits. |
| Query with duplicate parameters | No interpretation discrepancy between CDN and origin. | Unified parser and normalization, or reject invalid input. |

## 11. Exercises in Reasoning from HTTP Messages

**Exercise 1 — Ignoring all query parameters.** A CDN caches `GET /items` by path without including query parameters in the key. The origin returns different lists for `?page=1` and `?page=2`. Users receive wrong data pages. **Fix:** include `page` in the cache key; then purge entries stored under the old key and test requests across multiple pages.

**Exercise 2 — Ignoring session cookies.** A CDN shares `GET /profile` even though the origin returns name/account info based on a cookie. **Fix:** respond with `Cache-Control: no-store` (or `private` when private caching is truly appropriate), configure the edge never to shared-cache this route, and invalidate wrongly cached entries. Adding `Vary: Cookie` alone does not fully resolve the design risk.

**Exercise 3 — Optimizing analytics parameters.** `/products?category=book&utm_campaign=A` and `utm_campaign=B` produce identical responses because the origin uses only `category`. **Solution:** normalize the key to ignore `utm_campaign`, once verified against real responses and confirmed that no code path depends on that parameter.

**Exercise 4 — Two requests with different Origin headers.** A public API returns `Access-Control-Allow-Origin` for allowed origins; the CDN caches identical bodies while CORS headers differ. **Solution:** use `Vary: Origin` or an equivalent edge rule to separate response headers accurately, while enforcing an origin allowlist at the origin.

**Exercise 5 — Data changed yet response stays stale.** The origin updated the product and Redis expired, yet the CDN holds a fresh response under `s-maxage=300`. **Solution:** fix TTL/purge strategy or use versioned URLs; clearing Redis does not automatically purge responses inside a CDN or browser.

A disciplined way to read request–response exchanges involving caches is to follow the chain: **What do the URL/query say? Who and what state do Cookie/Authorization identify? Can the response be shared? Does the cache key cover all variant dimensions? Is the response still fresh or does it need revalidation?** Answering each question separately improves performance while preserving accurate HTTP semantics and user data boundaries.
