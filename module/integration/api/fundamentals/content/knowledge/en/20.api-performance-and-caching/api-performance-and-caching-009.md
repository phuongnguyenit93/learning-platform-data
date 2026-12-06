# Cache Keys, Query Parameters, and the Role of Vary

An API returning filtered, paginated, and localized product lists may handle thousands of requests per minute. When truly equivalent requests are served from cache, the system reduces database queries, saves resources, and improves latency. Yet if a cache accidentally treats **two semantically different requests** as identical, it can return **the wrong page, wrong language, stale prices, or another organization's data**.

For example, these two requests target the same product-list endpoint yet expect different outputs:

~~~http
GET /v1/products?category=books&page=1&sort=price HTTP/1.1
Host: api.example.test
Accept-Language: vi
~~~

~~~http
GET /v1/products?category=books&page=2&sort=price HTTP/1.1
Host: api.example.test
Accept-Language: en
~~~

If a cache layer builds keys using only the path **/v1/products**, both requests collide onto the same entry. If it separates queries yet ignores the language driving the representation, results are still wrong. Conversely, throwing *every* header and parameter into the key splits equivalent requests into separate entries, slashing cache hit ratios and wasting memory.

This lesson belongs to the **Performance, Caching, and Resource Utilization** chapter of **INTEGRATION_API_FUNDAMENTALS**. Designing an API as a communication contract between systems requires understanding **cache keys**, **query parameter** semantics, the **`Vary`** response header, and security, freshness, and compatibility boundaries. The goal is not "cache as much as possible," but **reuse responses only when reuse remains correct**.

## 1. Cache Keys Determine Whether Two Requests Share a Result

A **cache key** is the identifier a cache layer uses to store and look up a response. A cache hit is valid only when the retrieved representation **matches the current request**, satisfies freshness policy, and the caller is permitted to receive it.

In standard-compliant HTTP caches, the primary key usually depends on **request method and target URI**; **`Vary`** adds matching conditions for request headers. CDNs, reverse proxies, and application caches can also apply **custom configured keying rules**, such as query normalization or tenant partitioning. Always distinguish **standard HTTP semantics** from **specific infrastructure settings**.

A mental model:

~~~text
For a cacheable HTTP GET:
primary key   = method + target URI
               (scheme + authority/host + path + query)
secondary key = request headers named in Vary
reuse allowed = storage policy + freshness + permission/scope checks
~~~

This is a **conceptual model**, not a literal string template used identically by every reverse proxy or cache library. Implementations may construct internal keys differently, yet the core invariant holds: **never merge requests whose outputs or permissions differ**.

### 1.1. Caching Spans Multiple Tiers

~~~mermaid
flowchart LR
    U[Client / Browser] --> B[Browser HTTP Cache]
    B --> C[CDN / Shared Cache]
    C --> R[Reverse Proxy]
    R --> A[Application Service]
    A --> K[Application Cache]
    A --> D[(Database)]
~~~

| Cache Tier | Typically Keyed On | Who May Receive Stored Data |
| --- | --- | --- |
| **Browser HTTP cache** | URI, method, `Cache-Control`, `Vary`, and HTTP metadata | Users of that browser profile/cache context, per policy |
| **CDN / shared proxy cache** | HTTP key plus CDN rules on queries, headers, cookies, TTL | Multiple clients sharing the cache; high leak risk if misconfigured |
| **Internal reverse proxy** | Gateway/proxy key and policy configs | Multiple callers/tenants unless partitioned |
| **Application cache** | Code-built keys, e.g., product ID, locale, tenant | Depends on app; ignores HTTP `Vary` unless explicitly coded |
| **Database/query cache** | Queries, parameters, or data-engine mechanisms | Depends on data scope and connection lifecycle |

**`Vary` is an HTTP response header**, not an automatic command configuring Redis keys. If application code keys Redis solely by **`product:123`**, emitting `Vary` on the HTTP response **does not fix that bug**—application key builders still must account for locale, tenant, currency, and any content-shaping factors.

### 1.2. Three Conditions Before Reusing a Response

1. **Request match:** method, URI/query, and relevant request headers match.
2. **Storable and usable:** response is not barred from storage by `Cache-Control` or applicable rules, and is fresh or eligible under stale/revalidation rules.
3. **Zero security or semantic violations:** never served to the wrong identity/tenant, never bypasses authorization, and satisfies freshness required by business logic.

Even a "unique" cache key cannot justify sharing a response that **should never be shared**. Conversely, a public fresh response is still wrong if the key collapses two non-equivalent queries.

## 2. Query Parameters Are Part of the URI, Not Optional Noise

In HTTP GET, **the target URI includes the query string**. Hence these requests have distinct primary keys in standard HTTP caches:

~~~http
GET /v1/orders?status=paid&page=1 HTTP/1.1
Host: api.example.test
~~~

~~~http
GET /v1/orders?status=paid&page=2 HTTP/1.1
Host: api.example.test
~~~

If a CDN is configured to **ignore query strings**, both collide on the same entry despite returning different pages. That is a severe cache-key bug, not a valid "optimization."

### 2.1. Classifying Parameters by Impact on Responses

| Query Parameter | Example | Typical Impact | Safe to Omit from Key? |
| --- | --- | --- | --- |
| **Filters** | `status=paid`, `category=books` | Result record set | **No**, if results change |
| **Pagination** | `page=2`, `limit=50`, `cursor=abc` | Returned slice | **No** |
| **Sorting** | `sort=price`, `order=desc` | Ordering and page contents | **No** |
| **Search** | `q=wireless` | Match set and ranking | **No** |
| **Expansions** | `include=reviews`, `expand=details` | Returned fields/relations | **No** |
| **Field selection** | `fields=id,name` | Representation shape | **No** |
| **Query-selected language** | `lang=vi` | Localized strings | **No** |
| **Query-selected currency** | `currency=VND` | Values or formatting | **No** |
| **Snapshot / point-in-time** | `as_of=2026-11-27` | Requested data state | **No**, if output depends on it |
| **Campaign tracking** | `utm_source=newsletter` | Often analytics-only | **Only** when certain it never alters response, auth, or side effects |
| **Unsupported/unknown params** | `foo=bar` | Depends on server handling | Contract must specify: reject, ignore, or honor |

Never blindly treat **`utm_source`** as safe to strip: if the backend uses it to pick banners, pricing, or promo eligibility, it **shapes content** and must stay in the key. Dropping parameters must rely on the endpoint's real contract, not parameter names alone.

### 2.2. Query Order, Encoding, and Repeated Keys

Two URIs can produce the same dataset in an app:

~~~text
/v1/products?category=books&sort=price
/v1/products?sort=price&category=books
~~~

Yet as raw strings they **differ**, so caches store two entries unless normalized. Canonicalizing into a single form boosts hits **provided the server genuinely treats both forms identically**.

Be extra cautious with:

~~~text
?tag=a&tag=b
?tag=b&tag=a
?tag=a,b
?q=hello+world
?q=hello%20world
?name=Mai&name=Lan
?name=Lan
~~~

In URL queries, parameter order, `+` signs, percent-encoding, and duplicate parameter names **depend on application parsing and contract rules**. One framework takes the first value, another takes the last, and another collects an array. If a CDN normalizes or deduplicates differently from origin, **cache poisoning or wrong outputs** result.

A safe rule is **only canonicalize when proven equivalent across the entire stack**—edge, gateway, router, validator, and app. Never reorder multi-value params if order affects output.

### 2.3. Default Values and Omitted Parameters

Suppose the contract states:

~~~text
GET /v1/products                -> sort=name, limit=25
GET /v1/products?sort=name      -> sort=name, limit=25
GET /v1/products?limit=25       -> sort=name, limit=25
~~~

If all three are truly identical, the server or a coordinated layer can canonicalize them onto one internal key. Watch out for **default values changing across API versions**: if default `limit` changes from 25 to 50, cache keys/invalidation must prevent old copies from serving under the new default.

For unknown parameters, pick an intentional policy:

- **Reject** unsupported parameters—catches client typos early and keeps cache keys clean.
- **Ignore** unsupported parameters per explicit contract, then canonicalize consistently across all tiers.
- **Accept extensible parameters** only with defined keying and permission rules.

Never let a CDN silently strip a parameter that origin actually uses to compute data.

## 3. What Is `Vary`? A Response Header Naming Request Headers to Inspect

**`Vary`** is a response header identifying which **request headers** influenced representation selection besides method and target URI. When a cache holds a response with `Vary`, it can serve subsequent requests only if header-matching conditions hold per HTTP caching semantics.

Example endpoint returning product names in the requested language:

~~~http
GET /v1/products/sku_101 HTTP/1.1
Host: api.example.test
Accept-Language: vi
Accept-Encoding: gzip
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding

<gzip-compressed-json-bytes>
~~~

This example represents **public product data**; body bytes are written symbolically so they aren't confused with plain JSON text. **`Vary`** directs caches to inspect **`Accept-Language`** and **`Accept-Encoding`** on incoming requests. If a later client sends `Accept-Language: en`, the cache cannot serve the Vietnamese entry solely because the URI matches.

### 3.1. `Vary` Lives on Responses and Lists Request Header Names

~~~text
Request to origin: Accept-Language: vi
Origin responds:   Vary: Accept-Language

Cache stores:      URI + request's Accept-Language: vi
Next request:      Accept-Language: en
Outcome:           Misses vi variant; must select/fetch en variant
~~~

**Clients do not send `Vary` to "ask caches to split keys."** The server emits `Vary` to report how it selected the representation, and caches evaluate `Vary` against stored responses.

### 3.2. Headers Commonly Considered for `Vary`

| Request Header Changing Representation | When to Include in `Vary` | Risk If Omitted |
| --- | --- | --- |
| **`Accept-Language`** | Server localizes by language | Serves Vietnamese/English interchangeably |
| **`Accept-Encoding`** | Gzip/br vs. uncompressed variants exist | Sends unreadable compressed bytes to client |
| **`Accept`** | Multiple media types share one URI via content negotiation | Sends JSON to client requesting another format |
| **`Origin`** | CORS `Access-Control-Allow-Origin` adapts per allowed origin | Applies wrong CORS metadata to another origin |
| **Trusted custom header** | Representation genuinely varies by validated/normalized header | Serves wrong variant across contexts |

Never put every client header into `Vary`. **`User-Agent`**, **`X-Request-Id`**, trace IDs, or timestamps should stay out unless they genuinely alter representations; adding them fragments almost every request into its own cache entry and wrecks hit rates.

### 3.3. `Vary` Does Not Cover Query Parameters

Common confusion:

~~~text
GET /v1/products?category=books&page=1
GET /v1/products?category=books&page=2
~~~

These already have **different target URIs due to query strings**. **`Vary` is not a query-keying tool**, and writing **`Vary: page`** does not tell HTTP caches to split by the `page` query parameter. To separate pages, the CDN's primary key config must preserve query parameters accurately.

Likewise, **`Vary: Accept-Language`** cannot rescue a CDN configured to strip `page` from URI keys—fix both **primary keys** and **secondary selection**.

### 3.4. `Vary: *` and Reuse Limits

~~~http
Vary: *
~~~

The asterisk indicates caches cannot determine equivalence from listed headers. Under HTTP caching rules, a stored response with **`Vary: *`** cannot satisfy subsequent requests via normal matching. It is not an optimization trick to "vary on all headers." Use **`Vary: *`** only when selection truly cannot be safely matched by standard criteria—never as a substitute for **`Cache-Control: no-store`** on sensitive content.

### 3.5. `Vary` Describes Variants, Not Authorization

If `/v1/me` returns user-specific data at the same URI, merely adding:

~~~http
Vary: Authorization
~~~

is **not an adequate security strategy**. Shared caches still face RFC rules on `Authorization` requests, config pitfalls, sharing policies, and permission changes. If private data **must not be stored**, emit **`Cache-Control: no-store`**. If **browsers may store privately while shared caches must not**, use **`private`** with bounded lifetimes after risk review. **`Vary` never makes private data public.**

## 4. Combined Example: Query and `Vary` Working Together

A public catalog API supports query filtering/sorting plus request-header language/encoding negotiation:

~~~http
GET /v1/catalog?category=books&sort=price&limit=2 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip
~~~

Origin responds:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding

<gzip-compressed-json-bytes>
~~~

To see how variants match on the same endpoint:

| Request | Query String | `Accept-Language` | `Accept-Encoding` | Can Reuse the `vi`/gzip Entry Above? |
| --- | --- | --- | --- | --- |
| A | `category=books&sort=price&limit=2` | `vi` | `gzip` | **Yes**, if fresh and other cache rules pass |
| B | `category=books&sort=price&limit=2` | `en` | `gzip` | **No**, differs on `Vary` language header |
| C | `category=books&sort=price&limit=2` | `vi` | `identity` | **No** for the gzip-encoded entry without a separate variant or valid transcoding |
| D | `category=music&sort=price&limit=2` | `vi` | `gzip` | **No**, different target URI/query |
| E | `category=books&sort=name&limit=2` | `vi` | `gzip` | **No**, different sort |
| F | `category=books&sort=price&limit=3` | `vi` | `gzip` | **No**, different item limit |

**Queries partition requested content**, while **`Vary` partitions variants of the same URI by request headers**. Actual cache hits also depend on method, freshness, `Cache-Control`, authorization, CDN policies, and other constraints.

### 4.1. What If Language Is Passed in the Query?

If the API changes to:

~~~http
GET /v1/catalog?category=books&lang=vi HTTP/1.1
~~~

then **`lang=vi` sits inside the URI** and participates in the primary key. When origin **ignores `Accept-Language`**, `Vary: Accept-Language` is generally unnecessary for that content. Avoid both putting locale in the URI and varying on `Accept-Language` needlessly—it multiplies identical cache entries.

Conversely, if **`lang`** is only an override and the server falls back to `Accept-Language` when `lang` is absent, separate the two cases:

- **`lang` present in query:** representation depends solely on `lang` per contract.
- **`lang` absent:** representation depends on `Accept-Language`, so the response needs `Vary: Accept-Language`.

The same applies when supporting **`currency`** via query and **`Accept-Currency`** or custom headers: document **precedence** cleanly and ensure cache keys never omit any factor origin actually reads.

### 4.2. Declare `Vary` Only When Truly Needed

If `/v1/catalog` always returns identical content regardless of `Accept-Language`, adding **`Vary: Accept-Language`** adds needless overhead. Browser headers vary widely:

~~~text
Accept-Language: vi-VN,vi;q=0.9,en;q=0.8
Accept-Language: vi,en;q=0.9
Accept-Language: vi
~~~

Origin maps all three to the same Vietnamese copy, yet caches may store three duplicate entries. **Normalizing chosen languages into a small explicit set** cuts fragmentation—for example via per-locale URIs or internal app caches keyed by resolved locale. When using HTTP `Vary` directly, respect standard matching rules and your actual infrastructure capabilities.

### 4.3. Keep Irrelevant Inputs Out of Keys

Headers like:

~~~http
X-Request-Id: 4c19b26d-9ad3-4e26-963d-77a3819758c7
Traceparent: 00-<trace-id>-<span-id>-01
~~~

are observability metadata, not data selectors. Including them in keys or `Vary` makes nearly every request unique, collapsing hit rates toward zero. **Never put request IDs, trace IDs, current timestamps, or nonces into keys** unless responses truly depend on them—and if they do, question whether the response should be cached at all.

## 5. `Cache-Control` Governs Storage, Sharing, and Reuse Timing

**Getting the key right is necessary, not sufficient.** Responses also need proper caching policies covering publicity, freshness duration, revalidation, and staleness. Matching keys still must not reuse entries barred from storage or past freshness without valid conditions.

### 5.1. Common HTTP Cache Directives

| Directive | Primary Meaning | Notes |
| --- | --- | --- |
| **`Cache-Control: public`** | Shared caches may store when eligible | Never slap onto personal or permissioned data |
| **`Cache-Control: private`** | Private caches only; shared caches must not store per HTTP semantics | Browsers may store unless barred by another directive |
| **`Cache-Control: no-store`** | Caches must not store request/response per HTTP rules | Helpful for sensitive data; does not purge external copies |
| **`Cache-Control: no-cache`** | May store, yet **must revalidate** with origin before reuse | Not synonymous with `no-store` |
| **`max-age=N`** | Maximum freshness lifetime for applicable caches | Fresh for N seconds does not mean origin stays unchanged |
| **`s-maxage=N`** | Freshness lifetime for shared caches | Has special HTTP implications; handle `Authorization` carefully |
| **`must-revalidate`** | Once stale, must not reuse without successful validation per rules | Does not bar storage |
| **`stale-while-revalidate=N`** | May serve stale within window while revalidating asynchronously | Risks stale reads; use only when business tolerates |
| **`stale-if-error=N`** | May serve stale within bounded window on qualifying errors | Unfit when stale data breaks critical decisions |

Example rarely changing public catalog:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, stale-while-revalidate=30
Vary: Accept-Language, Accept-Encoding
Content-Type: application/json
~~~

Caches can reuse while fresh per policy; supporting caches can serve stale within the `stale-while-revalidate` window while refreshing. **Not all HTTP caches or CDNs support extension directives identically**; test on your exact infrastructure.

### 5.2. Public vs. Personal Resources

Public product data might use:

~~~http
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
~~~

Whereas an account endpoint:

~~~http
GET /v1/me HTTP/1.1
Authorization: Bearer <access-token>
~~~

often needs:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
~~~

This is the conservative choice when personal data or changing permissions must never reside in caches. If browser caching is needed for personal info, carefully evaluate **`private`, TTLs, logout, cache clearing, permission changes, and shared devices**. Never assume omitting `public` guarantees zero storage everywhere.

**Important note on `Authorization`:** HTTP shared caching restricts responses to requests carrying `Authorization`, though certain directives permit shared reuse under specific conditions. Never assume "because `Authorization` is present, CDN will never cache," and never add `public`/`s-maxage` just to raise hit rates without proving the representation is **identical and shareable**.

### 5.3. Potentially Stale Data: Publish Boundaries

| Data | Consider Caching? | What Must Be Documented |
| --- | --- | --- |
| Slowly changing public catalog | Yes, suitable TTL | Update lag and invalidation mechanism |
| Versioned images/assets | Yes, long TTL if URL immutable | When URLs, versions, or fingerprints rotate |
| Public search results | Conditionally | Filters, locale, index lag, ordering |
| Sale prices, stock | Depends on domain | Display estimate vs. final transaction price; when re-verified |
| Payment status | Usually requires authoritative reads | Never finalize payments from stale cache |
| Permissions or roles | Extreme caution | Revocation latency, TTL, and invalidation |
| Per-tenant reports | Possibly private internal cache | Tenant, role, `as_of`, lifetime, sharing scope |

Even if a price is cached for 60 seconds and a client orders at second 59, **the server must verify actual transaction pricing per business rules** rather than treating cached catalog entries as payment authorization.

## 6. Revalidation: `ETag`/`304` Still Requires Accurate Keys and `Vary`

Once stale, caches revalidate via conditional requests. Example:

~~~http
GET /v1/catalog?category=books HTTP/1.1
Accept-Language: vi
If-None-Match: W/"books-vi-v7"
~~~

Origin can reply:

~~~http
HTTP/1.1 304 Not Modified
ETag: W/"books-vi-v7"
Cache-Control: public, max-age=60
Vary: Accept-Language
~~~

**`304 Not Modified`** carries no body; it confirms the conditional check passed per HTTP semantics so caches update stored entry metadata. It does **not** validate "every language or every query."

### 6.1. Validators Do Not Replace Cache Keys

**`ETag`** identifies a representation version per origin rules; **`If-None-Match`** supplies the validator to check. ETags never replace **`category`**, **`lang`**, or **`tenant`** in cache keys.

A classic mistake is issuing one global ETag `"catalog-v7"` for both English and Vietnamese despite differing bodies. Validators must mirror the selected representation and origin selection logic. Across content codings, **strong ETags must distinguish differing encoded byte representations**; weak ETags can span semantically equivalent variants per HTTP validator rules.

Example:

~~~text
GET /catalog?category=books + Accept-Language: vi
  -> Vary: Accept-Language
  -> ETag: W/"books-vi-v7"

GET /catalog?category=books + Accept-Language: en
  -> Vary: Accept-Language
  -> ETag: W/"books-en-v7"
~~~

Distinct ETags illustrate separate representations. **These are sample strings**, not mandatory ETag syntax; servers can use hashes or opaque version IDs rather than human-readable locales.

### 6.2. Changed Request Headers Must Not Get Wrong `304`s

Suppose a client cached the Vietnamese version and sends its `If-None-Match`, then switches to `Accept-Language: en`. Origin must evaluate the validator against the representation **selected for the current request**—never returning `304` just because "the Vietnamese version hasn't changed."

Similarly, switching **`page=1`** to **`page=2`** must never reuse page 1's body or metadata. `ETag`/`304` saves bandwidth; **it cannot repair broken representation keying**.

### 6.3. `Last-Modified` / `If-Modified-Since`

HTTP also supports time-based validators (`Last-Modified` / `If-Modified-Since`). Useful for rarely changing content despite coarser second-level resolution. Either way, ensure validators track **the exact resource and selected variant**—never use one database-wide update timestamp to claim every query and locale stayed unchanged.

## 7. Tenant, Identity, and Sensitive-Data Boundaries

A cross-tenant cache collision is a **security and privacy incident**, not just a performance bug.

Example:

~~~http
GET /v1/orders?status=paid HTTP/1.1
Authorization: Bearer <token-of-org-sun>
~~~

~~~http
GET /v1/orders?status=paid HTTP/1.1
Authorization: Bearer <token-of-org-moon>
~~~

Both share identical method and URI yet expect **completely different order sets**. If a CDN/shared cache stores the first and serves it to the second, organization A's entire order list leaks to organization B.

### 7.1. Cacheability Never Replaces Authorization

Separate approaches:

| Strategy | When Appropriate | Mandatory Conditions |
| --- | --- | --- |
| **Never store personal responses** | Sensitive data, dynamic permissions, sharing risk | `Cache-Control: no-store` and no accidental internal sharing |
| **Private browser cache** | Personal data allowed on device per policy | `private`, bounded TTL, logout cleanup; consider shared devices |
| **Tenant-scoped app cache** | Data reusable within one tenant | Key binds verified tenant; re-check permissions before returning |
| **Tenant + permission app cache** | Roles see differing rows/fields | Key includes role/scope, or filter neutral cached data per caller |
| **Shared public cache** | Identical representation for all callers | Proven free of personal/tenant data; safe shared-cache config |

An internal key like:

~~~text
orders:status=paid
~~~

is unsafe in multi-tenant systems. Better partitioning:

~~~text
orders:tenant=org_sun:status=paid:page=1
orders:tenant=org_moon:status=paid:page=1
~~~

Yet **tenant alone still falls short if users within one tenant hold different permissions** (e.g., staff see only their department while admins see all). Caches can hold **neutral entities** filtered by permissions afterward, or key accurately by permission scope—keeping revocation latency and invalidation bounded.

### 7.2. Client-Sent Tenant IDs Are Not Trust Boundaries

If an API accepts:

~~~http
X-Organization-Id: org_sun
~~~

the server must verify the caller **is permitted to act in `org_sun`**. Never let a client swap the header to `org_moon` and read `org_moon`'s cache. **Adding `Vary: X-Organization-Id` neither authenticates permissions nor stops header spoofing.**

When a trusted gateway injects tenant context after verifying identity, strip untrusted client headers at ingress and guard the gateway-to-backend trust boundary. For personal responses, disallowing shared caching remains simpler and safer than juggling header variants.

### 7.3. Cookies, `Authorization`, and `Vary: Cookie`

**Cookies** often carry session IDs. **`Vary: Cookie`** asks caches to partition by the `Cookie` header, yet:

- Cookies contain noisy values (analytics, A/B tests) causing **massive cache fragmentation**.
- Unrelated analytics cookies shouldn't split truly public responses.
- Even with session IDs in cookies, shared-caching user data still demands strict storage policies and permission boundaries.
- Clearing client cookies or logging out does not purge shared cache entries.

Therefore, **never rely solely on `Vary: Cookie` to protect session data**. Use `private`/`no-store` for sensitive endpoints; for public endpoints, ensure origin ignores unrelated cookies and configure CDNs not to accidentally cache user-specific outputs.

### 7.4. Never Put Tokens or PII in Query Strings

Avoid passing bearer tokens, session IDs, or secrets via:

~~~text
GET /v1/reports?access_token=<secret>
~~~

unless a specialized protocol mitigates all associated risks. Queries sit in URIs and leak into logs, browser histories, analytics, referrers, and telemetry. Putting secrets in cache keys fragments caches and leaks credentials into cache infrastructure. Use proper API authentication and response caching rules.

**Security conclusion:** Shared caching is acceptable only when **every caller receiving a given representation is authorized to see it**. When hard to prove, skip sharing rather than piling on fragile `Vary` rules.

## 8. CDN Configs: Including, Stripping, and Normalizing Query Parameters

CDNs and reverse proxies let operators configure:

- Whether query strings enter cache keys.
- Including **all** query parameters vs. an **allowlist**.
- Sorting query parameters deterministically.
- Which headers enter keys or forward to origin.
- Which cookies affect keys.
- Edge TTLs, `Cache-Control` overrides, and purge/invalidation rules.
- Which methods, statuses, sizes, and auth states get stored or bypassed.

**These defaults vary widely across CDNs.** Some honor `Vary` fully per HTTP caching; others require explicit key/header configs or restrict supported headers. **Never inspect origin's `Vary` header and assume the edge splits variants automatically.** Read vendor docs and test deployed behavior.

### 8.1. Three Query-Handling Strategies

| CDN Strategy | Pros | Risks |
| --- | --- | --- |
| **Include all query params** | Low risk of dropping content-affecting params | Cache fragmentation from tracking/noise params |
| **Include verified allowlist only** | Optimizes variants when contract is strict | Omitting a new or hidden param merges distinct outputs |
| **Ignore all query params** | Simple keys; fits rare query-free static assets | Dangerous for APIs with filters, paging, locale, or signed queries |

Example:

~~~text
Origin:
  GET /v1/catalog?category=books&sort=price&page=2
  GET /v1/catalog?category=books&sort=name&page=2

MISCONFIGURED CDN key:
  /v1/catalog

BETTER CDN key:
  /v1/catalog?category=books&page=2&sort=price
  /v1/catalog?category=books&page=2&sort=name
~~~

When canonicalizing by sorting query params, verify origin genuinely treats them as **order-independent**. Above all, **every parameter origin reads must participate in cache keying**, not merely be forwarded.

### 8.2. Forwarding to Origin vs. Keying Are Two Distinct Decisions

A CDN can:

1. **Forward a query/header** to origin so origin reads it.
2. **Exclude that query/header from the cache key**.

That combination is hazardous whenever origin alters bodies based on the input—e.g., forwarding `currency=USD` and `currency=VND` without keying on `currency`. The first USD response populates the cache, and VND users get USD prices.

Conversely, keying on a header **without forwarding** it splits entries unnecessarily even when origin returns identical bodies. Align **key rules, forwarding rules, and origin logic** together.

### 8.3. How a Contract Change Introduces a Cache Bug

Initially an endpoint supports only:

~~~text
GET /v1/catalog?category=books
~~~

The CDN allowlists only **`category`**. Later, a release adds:

~~~text
GET /v1/catalog?category=books&price_tier=wholesale
~~~

If the team updates origin without updating CDN rules, retail users can see **`wholesale`** prices or vice versa. If `price_tier` carries authorization rules, this becomes a severe **security and business** incident.

Whenever adding a representation-changing query parameter, release checklists must update **CDN keys, invalidation, TTLs, OpenAPI, and cross-variant tests**—or bypass shared caching until every tier aligns.

### 8.4. Prevent Unbounded Cache Entry Growth from Queries

An attacker or buggy client can send thousands of variants:

~~~text
?category=books&random=1
?category=books&random=2
?category=books&random=3
...
~~~

If origin ignores `random` while the CDN keys on it, one body gets duplicated across thousands of entries, crushing hit ratios and evicting hot entries. Defenses:

- Reject unsupported query parameters at the endpoint where contract allows.
- Canonicalize queries matching origin semantics.
- Strip only parameters proven **not to change representations**.
- Bound URI/query length, parameter count, and value sizes.
- Monitor distinct key cardinality, per-endpoint variants, and miss spikes.

Never cut key count by dropping meaningful filters like **`q`**, **`cursor`**, or **`category`**. When queries genuinely return distinct outputs, high cardinality reflects API semantics—either throttle expensive queries or **skip caching** rare combinations rather than colliding them.

## 9. Cache Poisoning, Cache Deception, and Semantic Mismatches

Faulty cache-key configurations let attackers store misleading responses and serve them to other users—commonly discussed as **web cache poisoning** and **web cache deception**.

### 9.1. Unkeyed Input: Origin Reads It, Cache Ignores It

Suppose origin chooses language from a custom header:

~~~http
GET /v1/catalog HTTP/1.1
X-Display-Language: en
~~~

If the CDN ignores **`X-Display-Language`** and origin lacks proper `Vary`/CDN config, English responses get served to Vietnamese callers. Worse, if the unkeyed input affects **prices, roles, or tenants**, it causes data leaks.

Detection rule:

> For every input origin uses to pick a representation, confirm whether it is reflected in key/matching, safely canonicalized identically, or whether shared caching must be disabled entirely.

"Inputs" go beyond queries: host, path, headers, cookies, localization, tenant context, and proxy-forwarded attributes all count.

### 9.2. Cache Key Confusion via Parsing Discrepancies

Example:

~~~text
CDN key:  /v1/orders?status=paid
Origin:   executes status=cancelled due to duplicate parameter
~~~

When edge and origin **disagree on duplicate parameters**, attackers can desync keys from actual responses. Mitigations:

- Share one **canonicalization contract** understood identically by edge and origin.
- Reject unsupported duplicate query keys.
- Never parse queries or build cache keys with ad-hoc string concatenation.
- Test percent-encoding variants, case sensitivity, trailing slashes, and path traversal quirks across edge and origin.
- Never let proxies overwrite headers after using them for cache keys.

Even "minor optimizations" like trimming characters or sorting queries must be tested across the full stack.

### 9.3. Cache Deception When Private Endpoints Resemble Static Files

If a CDN rule states "publicly cache every URL ending in **`.css`**" and an app's router serves private account data on a rewritten path carrying a fake suffix, personal responses get publicly cached. Exploitability depends on how routers, CDNs, and cache policies match paths.

Never classify publicity **solely by URI file extensions**. Base caching on **actual endpoint classification, auth headers, response `Cache-Control`, `Content-Type`, and explicit policies**, and test path-decoding mismatches between CDN and origin.

### 9.4. Preventing CORS Bugs Across Multiple Origins

APIs supporting CORS may emit:

~~~http
Access-Control-Allow-Origin: https://portal-a.example.test
Vary: Origin
~~~

when origin dynamically chooses `Access-Control-Allow-Origin` from the request's **`Origin`**. `Vary: Origin` prevents caches from serving portal A's CORS headers to portal B. However:

- Validate incoming `Origin` against a **trusted allowlist**, never blindly echoing arbitrary strings.
- `Vary: Origin` neither authenticates users nor replaces API authorization.
- For credentialed CORS, obey spec restrictions (never combine forbidden wildcards with credentials).
- Test preflights and actual responses through the CDN; proxies stripping `Vary` cause cross-origin failures or leaks.

**Here `Vary` protects CORS representation selection**, not API data access control—non-browser clients send HTTP requests directly, so authorization always lives on the server.

### 9.5. Error Responses Must Also Be Scoped Safely

Not only **`200 OK`** can be cached. Statuses like **`404 Not Found`** are cacheable under defaults or explicit freshness directives. If an unauthorized caller triggers `404` to hide resource existence and the CDN caches that `404` globally, legitimate owners later receive **false `404`s**.

Similarly, a client-specific **`429`** must never be cached and served to other clients as if everyone hit the quota. Permission-dependent **`403`**s and redirects also need care. Error policies must account for **cacheability, tenants, permissions, and TTLs**—not just status codes.

## 10. Invalidation and Freshness: Even Right Keys Can Serve Wrong Timestamps

Suppose caches store a list:

~~~text
/v1/orders?status=paid&sort=created_at&page=1
~~~

When an order transitions from `pending` to `paid`, **list membership changes**. Purging only **`/v1/orders/{id}`** leaves list queries serving stale results.

### 10.1. Strategies for Refreshing Data

| Strategy | Description | Considerations |
| --- | --- | --- |
| **Short TTL** | Entries expire quickly | Simple, yet leaves stale windows and raises origin load |
| **Revalidation** | ETag/`Last-Modified` + `304` when unchanged | Needs variant-accurate validators and freshness |
| **Purge by URL/key** | Delete known entry or set of entries | Filtered/sorted lists have too many keys to track easily |
| **Purge by tag / surrogate key** | Tag cached responses and purge by group, if CDN supports | Often vendor-specific, distinct from HTTP `Vary` |
| **Versioned URLs** | Rotate version/fingerprint in URI on content change | Great for immutable assets; awkward for dynamic queries |
| **`stale-while-revalidate`** | Serve stale briefly while refreshing | Only when lag is acceptable |
| **No cache** | Always hit authoritative source | Needed for payment states or sensitive authorization |

**Tag-based invalidation** manages entry groups; it **is not `Vary`**. `Vary` decides **which requests match a stored entry**, whereas tags/purges decide **which entries expire or delete**. Both are often needed when an edit spans multiple pages and locales.

### 10.2. All Variants Need Coordinated Updates

Renaming a product can affect:

~~~text
/v1/products/sku_101 + language vi
/v1/products/sku_101 + language en
/v1/catalog?category=books&page=1
/v1/catalog?category=books&sort=name&page=2
~~~

Purging one detail URL leaves lists and alternate languages stale. Use product/category tags or version keys if supported, paired with TTLs and revalidation. Since **purge events can still drop or lag**, critical business writes must verify authoritative source state rather than trusting cache freshness.

### 10.3. Permission Changes Must Handle Stored Entries

When permissions are revoked while private responses stay cached, risk depends on sharing scope, access path, and invalidation. Never cache authorization decisions with long TTLs lacking revocation paths. For fast-changing tokens, sessions, or roles, verify permissions **per call** before reading from app caches, then filter representations per policy.

Remember: browser HTTP caches, CDNs, and application caches have distinct boundaries and clearing paths. **Deleting a Redis key does not clear browser or CDN copies.** Contracts and runbooks must document acceptable lag and per-tier invalidation.

## 11. Building Application-Layer Cache Keys from Validated Inputs

In application caches, developers craft keys directly. Avoid concatenating **raw request queries** and **raw headers** assuming semantic equivalence. Instead, follow a disciplined pipeline:

1. Parse inputs strictly.
2. Reject or handle unsupported parameters per contract.
3. Validate types, enums, bounds, and permissions.
4. Apply documented defaults.
5. Normalize genuinely business-equivalent values.
6. Build keys from **representation-affecting fields** plus policy/key-schema version.
7. Cache only permitted representations with appropriate lifetimes.

### 11.1. TypeScript Example for a Public Catalog

Suppose a public catalog endpoint has parsed and validated inputs into:

~~~typescript
type CatalogQuery = {
  category: string;
  sort: "name" | "price";
  page: number;
  limit: number;
  locale: "vi" | "en";
};

function catalogCacheKey(q: CatalogQuery): string {
  if (!q.category || q.category.length > 100) {
    throw new Error("INVALID_CATEGORY");
  }
  if (!["name", "price"].includes(q.sort)) {
    throw new Error("INVALID_SORT");
  }
  if (!Number.isInteger(q.page) || q.page < 1) {
    throw new Error("INVALID_PAGE");
  }
  if (!Number.isInteger(q.limit) || q.limit < 1 || q.limit > 100) {
    throw new Error("INVALID_LIMIT");
  }
  if (q.locale !== "vi" && q.locale !== "en") {
    throw new Error("INVALID_LOCALE");
  }

  return JSON.stringify([
    "catalog",
    "key-schema-v3",
    q.category,
    q.sort,
    q.page,
    q.limit,
    q.locale
  ]);
}

const first = catalogCacheKey({
  category: "books", sort: "price", page: 1, limit: 25, locale: "vi"
});
const second = catalogCacheKey({
  category: "books", sort: "price", page: 2, limit: 25, locale: "vi"
});
// first !== second because page differs.
~~~

This snippet illustrates **building keys for parsed, normalized public catalog inputs**. `category, sort, page, limit, locale` must come from contract-compliant validation. Case/whitespace normalization of `category` must match how origin queries data—never lowercase a case-sensitive identifier.

Including **`key-schema-v3`** isolates caches when schemas or key meanings evolve. Versioned keys **do not replace purging** old entries, yet prevent old-format records from colliding with new code.

Here the internal cache stores uncompressed JSON, so **`Accept-Encoding` does not belong in the internal key**: HTTP compression happens later. Still, the HTTP response needs `Vary: Accept-Encoding` **if the HTTP layer stores encoding variants**. Keying always reflects **what is actually stored at that specific layer**.

### 11.2. Never Copy Public Key Code onto Private APIs

For authorized order lists, a key like:

~~~text
JSON.stringify(["orders", status, page, limit])
~~~

is **missing tenant and permission context**. Even adding `tenantId` is insufficient when users inside one tenant view different slices.

One clean architecture:

~~~text
Trusted tenant/actor context -> authorize request
                           -> read tenant-partitioned neutral cache data
                           -> filter rows/fields by current permissions
                           -> return private response with proper Cache-Control
~~~

Another option caches permission-filtered representations keyed by **actor or permission fingerprint** tracking policy versions and revocations—though more complex and prone to stale-auth risks. **Never trust client-supplied role headers as permission keys.** For sensitive endpoints, **not caching** may be best.

### 11.3. Avoid High-Cardinality Values in Keys Unless Justified

Free-text `q` filters, random cursors, or millisecond timestamps generate huge numbers of rarely reused cache entries. Cache only **common queries** and send rare ones straight to the source—**never merge distinct queries just to raise hit ratios**; choosing cache vs. bypass is a separate performance trade-off.

## 12. Measuring Cache Performance Without Sacrificing Correctness

Two standard metrics:

\[
\text{Hit ratio}=\frac{\text{Cache hits}}{\text{Cache hits}+\text{Cache misses}}
\]

\[
\text{Miss ratio}=1-\text{Hit ratio}
\]

In practice, compute hit/miss over **cache-eligible requests**, separating true lookup misses from **bypasses, stale revalidations, and cache errors**. A CDN reports **edge hits** while an app cache reports **Redis hits**—they have different denominators.

### 12.1. Example: Hit Ratio Alone Hides Bugs

Suppose 1,000 GETs hit an endpoint: 700 hit a valid cache and 300 hit origin—a **70%** hit ratio. Yet if 10 of those 700 hits served **the wrong language or tenant**, that is not "70% success"; it is a correctness and security failure to fix first.

| Metric | Question to Answer |
| --- | --- |
| **Hit ratio** | Share of eligible requests served from cache? |
| **Cache bypass rate** | Share intentionally uncached for security/policy? |
| **Origin request rate** | Is caching actually reducing origin load? |
| **p50/p95/p99 latency** | How much faster do clients see responses, especially in the tail? |
| **Variant count / cardinality** | How many variants does one URI create across queries, `Vary`, and custom keys? |
| **Cache storage / eviction** | Are entries evicting early due to key fragmentation? |
| **Stale response rate** | How often is stale served and within what bounds? |
| **Revalidation / `304` rate** | How many validations saved body transfers? |
| **Purge latency** | After updates, how long until all tiers stop serving old entries? |
| **Wrong-variant incidents** | Any locale, currency, tenant, permission, or page mismatches? |

**Higher hit ratio is not automatically better.** On personal endpoints using `no-store`, a hit ratio near 0% reflects **correct security compliance**. Conversely, low hit ratios on versioned static assets signal query/header fragmentation.

### 12.2. Test Real Multi-Tier Paths

When measuring latency, separate:

~~~text
Client -> CDN HIT
Client -> CDN MISS -> Origin HTTP cache HIT
Client -> CDN MISS -> Origin app cache HIT
Client -> CDN MISS -> Origin app cache MISS -> Database
~~~

CDN changes can boost edge hits while shifting internal cache usage; edge purges don't clear app caches. Measure at every boundary. Headers like **`Age`** or vendor metadata depend on infra and policies—never rely on one custom header as sole proof of correctness.

### 12.3. Never Let Caches Mask Authorization Bugs

Evaluate caching with both performance metrics and permission tests. A blazing-fast response leaking **forbidden fields** is a vulnerability regardless of p99. Standard load tests miss permission flaws unless you test with **two tenants, two roles, and two permission revisions**.

## 13. Test Matrix for Keys, Queries, `Vary`, and Access Control

Prepare at least two genuinely distinct values for every representation-changing input; verify **response bodies, response headers, cache hit/miss states, and post-mutation updates**.

| Test Case | Expectation |
| --- | --- |
| Same URI, `Accept-Language`, encoding, and fresh | Cache hit possible with accurate body |
| Same URI, switch `Accept-Language: vi` to `en` | Never serves Vietnamese body for English request |
| Same URI, switch `Accept-Encoding` | Never sends compressed bytes to non-supporting client |
| Same URI, switch `Accept` to another media type | Never serves mismatched `Content-Type`/body |
| Same path, switch `page=1` to `page=2` | Returns distinct page even when CDN warm |
| Same path, switch `sort=name` to `sort=price` | Never shares wrongly ordered entry |
| Switch `limit=25` to `limit=50` | Item count and metadata match limit |
| Add supported filters, `fields`, or `expand` | Never serves results from older un-parameterized key |
| Vary contractually ignored tracking parameter | Reuses entry only if whole stack agrees |
| Reorder truly equivalent query parameters | If canonicalized, boosts reuse without collisions |
| Duplicate query keys in different order | Server/CDN rejects or interprets identically per contract |
| Percent-encoded queries or `+` signs | Cache key and origin agree on request |
| New query param added at origin | CDN key updated before enabling shared caching |
| Header changes body yet missing from `Vary` | Test catches variant mismatch and enforces fix |
| Irrelevant header placed in `Vary` | Catches hit-ratio drop / variant explosion |
| `Vary: *` | Stored response never reused by standard match |
| Authenticated client gets personal data | Shared cache never serves data to another client |
| Two tenants share URI and query | Zero order, report, or metadata leaks across tenants |
| Two roles inside same tenant | Never exposes unauthorized fields or records |
| Permissions revoked while entry fresh | Authorization/update rules still protect data |
| CORS with two allowed `Origin`s | Accurate CORS headers per origin; `Vary: Origin` works |
| Analytics cookie changes on public body | Avoids needless fragmentation if allowed by policy |
| Sensitive body with `Cache-Control: no-store` | Compliant shared/private HTTP caches do not store |
| Permission-dependent `404` mis-cached | Never gives false `404` to authorized users or leaks existence |
| Per-client quota `429` | Never shared across other callers |
| `ETag`/`304` after changing locale or query | Never returns `304` for wrong representation |
| Expired entry revalidates cleanly | Uses variant-accurate body/metadata and updates freshness |
| Product update affecting multiple pages/filters | Purge/TTL refreshes all affected views within SLO |
| CDN vs. origin parsing mismatch | No cache poisoning via duplicates, paths, or encoding |
| Proxy forwards header absent from key | No collision when origin reads that header |
| Thousands of random noise queries | Caches do not thrash or overload origin unchecked |

### 13.1. Test Both Warm-Up Orders

Variant-collision tests should always run in **both orders**:

~~~text
1. Request A -> warm cache -> Request B -> assert body B
2. Clear/purge cache
3. Request B -> warm cache -> Request A -> assert body A
~~~

Testing only A then B can miss asymmetric bugs occurring when B warms the cache first. Repeat across **multiple edge regions or replicas** in distributed setups so hidden warm caches don't skew results.

### 13.2. Comparing Origin vs. Cache Responses

For any test request:

1. Call origin directly in an authorized test environment and record the baseline response.
2. Call through the CDN with identical method, URI, headers, and identity.
3. Compare **critical data fields**, not HTTP status alone.
4. Flip **one variable at a time**: query, locale, encoding, tenant, role, update timestamp.
5. Check hit/miss diagnostics where available rather than guessing whether cache served it.
6. Test fresh, stale, and post-purge states.

Never log bearer tokens or real customer PII into shared test logs. Security tests must use explicit synthetic data and isolated test tenants.

### 13.3. Performance Testing Must Preserve Accuracy

Load tests need both **repetitive workloads** (cache hits) and **diverse query workloads** (cache misses), asserting returned field accuracy throughout. Stripping queries from keys to make benchmarks look fast breaks correctness.

When users issue highly unique free-form filters, caching efficiency naturally drops on that endpoint—treat that as an architectural reality, **never an excuse to break query correctness**.

## 14. Process for Designing a New Endpoint's Cache Contract

Before enabling CDN or application caching, map **every input capable of altering representations**. Then decide which tier stores data, how keys are built, how long entries live, and who may receive them.

### 14.1. Input and Cache-Key Decision Table

Example for public **`GET /v1/products`**:

| Input | Affects Representation? | Planned Handling |
| --- | --- | --- |
| HTTP method | Yes | Follow HTTP caching semantics; cache eligible methods only |
| Scheme/host/path | Yes | Part of target URI; never collapse distinct hosts/paths |
| `category` query | Yes | Must stay in key |
| `sort` query | Yes | Must stay in key |
| `page`, `limit`, `cursor` queries | Yes | Must stay in key, including `cursor` |
| `q`, `filters` queries | Yes | Must stay in key, or skip caching rare queries |
| `utm_source` query | No per example contract | Strip only if proven unused by origin and verified by tests |
| `Accept-Language` | Yes, when not in URI | Origin emits `Vary`; CDN configured to honor |
| `Accept-Encoding` | Yes at HTTP coding layer | Origin/cache handle codings and `Vary` properly |
| Trace ID | No | Excluded from key |
| `Authorization` | Endpoint not personalized | Never public-cache permission-varying outputs |
| Analytics cookies | No per example contract | Exclude from key fragmentation if unused by origin |

For tenant/user-scoped **`GET /v1/orders`**, the table changes completely: **tenant context, permissions, and sensitive data** dominate, often requiring **no shared caching** despite identical URI paths.

### 14.2. Rollout Sequence

1. **Classify data and permissions:** public, tenant-internal, or personal? Contains secrets or PII?
2. **Inventory representation inputs:** method, URI/queries, request headers, locale, currency, actor/role, active policies.
3. **Select cache tiers:** browser, CDN, reverse proxy, or application cache—each with explicit keys and policies.
4. **Define query contract:** names, defaults, duplicate handling, ordering, encoding, limits, and canonicalization.
5. **Define `Vary`:** list only request headers genuinely altering HTTP representations.
6. **Define `Cache-Control`:** storable?, private/shared?, TTLs, revalidation, and stale rules.
7. **Configure CDN explicitly:** specify forwarded vs. keyed vs. ignored queries/headers rather than trusting unverified defaults.
8. **Design invalidation:** URL/tag purges, acceptable staleness, and permission-change handling.
9. **Run cross-variant tests:** queries, `Vary`, locales, encodings, two tenants, two roles, `304`, `404`, stale, and reversed warm-up orders.
10. **Monitor and roll out:** track hit ratio, key cardinality, origin load, latency, and wrong-variant errors, with fast bypass/purge controls ready.

### 14.3. Sample Cache Contracts for Two Endpoints

| Attribute | Public Product Catalog | Tenant Order List |
| --- | --- | --- |
| URI | **`GET /v1/products`** | **`GET /v1/orders`** |
| Queries | `category`, `sort`, `page`, `limit` | `status`, `page`, `limit`, `sort` |
| Representation depends on | Queries and chosen language | Queries, tenant, actor, and permissions |
| Example HTTP cache policy | `public, max-age=60` | `no-store` for private responses |
| Example `Vary` | `Accept-Language, Accept-Encoding` | Never use `Vary` instead of `no-store` |
| CDN | Cacheable after key verification | Bypass shared cache for private data |
| App cache | Key by query + locale | Only if tenant/permission-scoped or neutral data filtered later |
| Invalidation | By product/category and TTL | By tenant and data/permission changes, if cached internally |
| Primary risks | Wrong page, price, locale, or stale copy | Data leak, broken authz, stale state |

These are **illustrative templates**. Never copy TTLs, `Vary`, or policies into production without evaluating your own data and infrastructure.

## 15. Case Exercise: Cache "Optimization" Corrupts Order Data

A retail platform serves two endpoints:

**Endpoint A — Public catalog**

~~~http
GET /v1/catalog?category=books&page=1&sort=price HTTP/1.1
Accept-Language: vi
~~~

Origin returns:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Vary: Accept-Language
Content-Type: application/json
Content-Language: vi

{
  "data": [
    {"id": "sku_101", "name": "Sách A", "price": 100000}
  ],
  "meta": {"page": 1}
}
~~~

**Endpoint B — Private order list**

~~~http
GET /v1/orders?status=paid&page=1 HTTP/1.1
Authorization: Bearer <access-token-of-org-sun>
~~~

To raise hit ratios, operations changes the CDN:

- Keys solely by **path**, stripping **all query parameters**.
- Omits **`Accept-Language`** from cache keys despite origin returning `Vary`.
- Caches all successful GET responses for two minutes, including token-authenticated ones.
- Strips **`utm_source`** to cut variants without verifying whether origin reads it.

During peak hours, symptoms appear:

1. Users requesting **`page=2`** keep seeing **`page=1`** products.
2. English callers occasionally receive Vietnamese product titles.
3. Staff in tenant **`org_moon`** see order numbers belonging to **`org_sun`**.
4. After a product price update, some clients still see old prices even though the detail endpoint was purged.
5. Dashboard hit ratio climbs noticeably, yet customer support tickets spike.

### 15.1. Exercises

Analyze:

1. For each symptom, **which cache-key component or policy failed**?
2. Must **`page`, `category`, `sort`** stay in the key? Under what exact condition may **`utm_source`** be dropped?
3. What does **`Vary: Accept-Language`** achieve? Why isn't emitting `Vary` at origin enough if the CDN ignores it?
4. Why isn't **`Vary: Authorization`** a simple cure for the order endpoint's data leak?
5. When updating a product, which **lists, pages, sort orders, and languages** require invalidation?
6. If stale prices affect checkout decisions, what must the server re-verify at checkout time?
7. Design at least **eight test cases** covering differing queries, languages, two tenants, permission changes, `304`, and post-purge checks.
8. Why doesn't a higher cache hit ratio prove the new config is better?

### 15.2. Reference Guidance

**Symptom 1:** The CDN stripped pagination queries from keys, colliding `page=1` and `page=2`. Include **`page`** and all result/order-affecting queries in keys—or disable caching until fixed.

**Symptom 2:** Responses vary by **`Accept-Language`**, requiring `Vary` and CDN variant enforcement. If the CDN only keys on explicitly listed headers, add `Accept-Language` to its key policy and test both warm-up orders.

**Symptom 3:** Shared caching reused private data across tenants. Immediately **disable shared caching on private routes, purge affected entries, audit logs/exposure scope, and restore protection**. Private endpoints typically need `no-store` or verified private policies—never rely solely on token-keying as security. Server authorization remains mandatory.

**Symptom 4:** Purging only the detail endpoint leaves catalog lists stale. Apply TTLs/invalidation across affected **catalog listings, filters, pages, sort orders, and localized variants**; tag-based purges help if supported. Transaction prices still need authoritative verification at checkout.

**Symptom 5:** Hit ratio rose artificially because distinct requests collided onto wrong responses. Correctness and safety take priority; re-measure hit rates after fixing keys—hit rates may drop while outputs become accurate.

**On `utm_source`:** Strip it only after confirming origin, permissions, pricing, and representations never depend on it. If it drives backend analytics or side effects, evaluate the full contract rather than inspecting JSON bodies alone.

### 15.3. Quick Pre-Enablement Cache Checklist

| Question | If "Not Sure" |
| --- | --- |
| Can different queries produce different bodies? | Do not drop queries from key |
| Does origin pick representations by request headers? | Check `Vary` and CDN support |
| Does the CDN actually honor `Vary` here? | Test or configure explicit keying/bypass |
| Does data differ by user, tenant, or role? | Do not shared-cache without proven isolation |
| Is `Cache-Control` accurate (`private`/`public`/`no-store`)? | Do not enable shared storage yet |
| Does query normalization match origin parsing? | Do not canonicalize blindly |
| Can related pages, filters, and locales be invalidated? | Pick safe TTLs or skip caching |
| Do `ETag`/`304` respect each variant? | Never share invalid global validators |
| Were both cache warm-up orders tested? | Add tests before release |
| Are accuracy/freshness measured alongside hit ratio? | Never declare optimization successful yet |

## 16. Summary: Right Keys First, Speed Second

- **Cache keys** answer: "Which requests may share the same representation?" In HTTP caches, **method and target URI** form the foundation; queries are part of the URI.
- **Query parameters** such as filters, sort, page, limit, cursor, fields, and locale change data. Drop or normalize them only when **the entire stack treats them identically**.
- **`Vary`** is a **response header listing request headers** caches must inspect when selecting stored entries. It **does not declare query parameters** and **does not automatically configure CDNs or app caches**.
- **`Cache-Control`** governs storage scope and reuse conditions. **`Vary` never replaces `private`/`no-store` or authorization**.
- **`ETag`/`304`** revalidate matching representations—they cannot repair keys missing queries, locales, or tenant isolation.
- **CDN query policies, header forwarding, cache keys, and origin parsing** must agree; mismatches cause cache poisoning, wrong pages, or data leaks.
- **TTLs, purges, and versioning** govern freshness. Invalidate affected lists, locales, and variants—not just detail endpoints.
- **Evaluate performance alongside correctness:** a high hit ratio serving wrong data is a failure, not an improvement.

**Design principle:** Before caching any response, answer three questions: **(1) Who is authorized to receive it? (2) Which request inputs alter it? (3) How long does it stay fresh enough for use?** Only when all three have verified answers does caching genuinely make an API **faster without breaking its integration contract**.
