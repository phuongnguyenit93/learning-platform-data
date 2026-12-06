# Vary and Designing Keys for Response Variants

## 1. One URL, Multiple Representations: Why HTTP Caches Easily Serve the Wrong Copy

In the **HTTP Caching** chapter of the **DATA_CACHING** module, we learn how to reduce latency and data source load while controlling **correctness, freshness, and capacity**. At the HTTP layer, a single resource URL can have multiple **response representations**: the same `GET /products/42` yet localized content, different compression encodings, or JSON vs. HTML formats depending on request headers.

Consider two users accessing the same URL:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi-VN
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept

{"id":42,"name":"Bàn phím"}
~~~

And:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept-Language: en-US
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: en
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept

{"id":42,"name":"Keyboard"}
~~~

If an intermediate cache keys solely by URL and returns the Vietnamese copy to an English request, the cache scores a **HIT yet serves wrong content**. The `Vary` response header indicates **which request headers participated in selecting the representation**, telling caches when a stored entry may be reused.

**Core idea:** good caching is not merely high hit rate; it must ensure **two requests share a cache entry only when their responses can safely substitute for one another**.

### 1.1. Learning Outcomes

After this lesson, you will be able to:

1. Explain `Vary` semantics and how caches match incoming requests against stored responses.
2. Distinguish an HTTP cache's primary key from **secondary keys / request-header dimensions** indicated by `Vary`.
3. Design variants across `Accept-Language`, `Accept-Encoding`, `Accept`, `Origin`, and other headers without causing unbounded key cardinality.
4. Choose between **header-based `Vary`** and **explicit variant URLs** (locale, format, currency).
5. Separate public caching from personalized responses using `Cookie`/`Authorization`, controlling data-leak risks.
6. Design `ETag`/`Last-Modified` and handle `304 Not Modified` accurately per variant.
7. Apply these in Spring MVC/Spring Boot, distinguish them from `@Cacheable`/Redis/Caffeine, and test with browsers/CDNs.
8. Measure per-variant hit rates, p95/p99, DB QPS, bytes, memory, and freshness.

## 2. What Is Vary and What Is It Not?

### 2.1. Definition Under HTTP Semantics

`Vary` is a **response header**. It lists the request header fields that influence **representation selection** for the response. When considering reusing a stored response, a cache must compare the request headers listed in `Vary` between the original request and the current request under applicable HTTP semantics.

~~~http
Vary: Accept-Language, Accept-Encoding
~~~

This means that when evaluating a stored response for a URL, the cache must also inspect `Accept-Language` and `Accept-Encoding` from the request that produced that response.

**It does NOT mean** Redis automatically creates multiple keys, Spring Cache adds parameters to SpEL, or CDNs automatically honor all variants regardless of configuration. `Vary` is a **representation selection/matching instruction at the HTTP cache layer**; every other cache system has its own key contract.

### 2.2. Primary Key and Secondary Selection

Simplified mental model:

~~~text
HTTP cache lookup:

  primary lookup:
      request method + target URI (matching scheme/host/path/query)
  secondary selection:
      compare request headers listed by the stored response's Vary

  Example:
      GET https://api.example.test/products/42
      + Accept-Language: vi-VN
      + Accept-Encoding: gzip

  -> matching response for variant vi-VN/gzip
~~~

This is a learning model; internal keys depend on the RFC and cache implementation. In particular, primary lookup + secondary selection is not necessarily **one concatenated header string**, and CDNs may apply custom cache keys per their configuration.

To evaluate a stored response, **that response's `Vary` value** dictates which request fields are compared. If a cache stores multiple responses for one URL, each response carries its own selection metadata; never assume the entire set shares one hardcoded key formula.

### 2.3. Matching Examples

| Request | URL | Accept-Language | Accept-Encoding | May reuse entry `vi-VN / gzip`? |
| --- | --- | --- | --- | --- |
| A | `/products/42` | `vi-VN` | `gzip` | Yes, if still fresh and other conditions pass |
| B | `/products/42` | `en-US` | `gzip` | No, language differs |
| C | `/products/42` | `vi-VN` | `br` | No, if stored value is gzip and cache cannot validly transform |
| D | `/products/43` | `vi-VN` | `gzip` | No, URI differs |
| E | `/products/42` | `vi-VN` | `gzip` | No, if response is stale and requires validation |

"May" does not mean guaranteed HIT: `Cache-Control`, freshness, authentication, status codes, revalidation, and cache policies still apply.

### 2.4. Vary Does Not Secure Content by Itself

A personalized response does not become safe for a shared CDN simply by adding:

~~~http
Vary: Cookie
~~~

Because cookies may contain session IDs, CDNs may not treat `Cookie` as a partitioning dimension or may misconfigure it, and header matching never replaces cache authorization. When a response contains user data, the first decision is **whether it may be shared-cached at all**, only then considering `Vary`.

## 3. Which HTTP Request Headers Belong in Vary?

List a request header in `Vary` only when the **server genuinely varies the response representation** by it or when distinguishing it is required for safe reuse.

| Request header | Variants produced | Needs `Vary`? | Risk |
| --- | --- | --- | --- |
| `Accept-Language` | Vietnamese/English/Japanese | Yes, when content actually differs by language | Many distinct preference strings |
| `Accept-Encoding` | gzip/br/identity | Yes, when response coding differs | Cache returns wrong `Content-Encoding`, breaking decoding |
| `Accept` | JSON/HTML/CSV | Yes, when content negotiation switches formats | Diverse media ranges, q-values, and wildcards |
| `Origin` | CORS response reflects allowlisted origin | Needed when `Access-Control-Allow-Origin` varies by Origin | Wrong CORS metadata across origins |
| `User-Agent` | Device-specific representation | Only when genuinely different and unavoidable | Huge cardinality, spoofing |
| Client Hints | Viewport/DPR/device variant | Only hints actually affecting responses | Combinatorial explosion, privacy |
| `Cookie` | Session/user-dependent content | Generally **unsuitable for shared caches** | Data leaks, cache fragmentation |
| `Authorization` | Permission-dependent content | Never use `Vary` instead of access control | Shared cache accidentally serves private data |
| Custom `X-...` | Tenant/channel/feature variant | Weigh carefully; only if trusted and forwarded | Poisoning, misses if edge strips header |

If a response **does not change** based on `Accept-Language`, do not add it to `Vary` just because clients send it: it fragments caches without helping correctness.

### 3.1. Header Field Names Are Case-Insensitive

~~~http
Vary: Accept-Language
~~~

does not require requests to match that exact casing; HTTP field names are case-insensitive. However, **field values** must be compared under each field's own semantics—never assume all values are case-insensitive or trim whitespace arbitrarily.

A standards-compliant cache may perform safe normalization (e.g., permissible whitespace) during comparison; never write `value.toLowerCase()` across every header and assume it is universally valid.

### 3.2. An Absent Header Is Also a State

Request A omitting `Accept-Language` and Request B sending `Accept-Language: vi-VN` may be handled differently by the server. When responses vary by that header, **do not equate absent with `vi-VN`** unless both response generation and the cache layer normalize validly.

### 3.3. Vary: * Is a Special Case

~~~http
Vary: *
~~~

`Vary: *` signals that selection depends on factors that cannot be captured by matching a fixed list of request headers. Under HTTP semantics, **a stored response with `Vary: *` cannot satisfy a subsequent request via standard `Vary` matching** (matching always fails).

Never use `Vary: *` as a universal trick for per-user caching. For data that must not be stored, use `Cache-Control: no-store`; for data storable only in private caches, consider `private` and explicit policies.

## 4. Accept-Language: Designing Language Variants

### 4.1. Same Data Entity, Different Display Labels

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi-VN,vi;q=0.9,en;q=0.5
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60
Vary: Accept-Language

{"id":42,"name":"Bàn phím"}
~~~

Another request:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept-Language: en-US,en;q=0.9
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: en
Cache-Control: public, max-age=60
Vary: Accept-Language

{"id":42,"name":"Keyboard"}
~~~

`Vary: Accept-Language` prevents caches from reusing the Vietnamese response for an English request when language differences must be preserved.

### 4.2. The Cardinality Trap

These strings **may all map to Vietnamese on the server**:

~~~text
Accept-Language: vi
Accept-Language: vi-VN
Accept-Language: vi-VN,vi;q=0.9,en;q=0.5
Accept-Language: vi;q=1.0,en;q=0.8
Accept-Language: vi-VN, en-US;q=0.7
~~~

If a cache partitions by the raw header string, the exact same Vietnamese output creates multiple variant entries. Across 10,000 products × 20 language preference strings × 3 encodings, potential combinations reach **600,000** before adding other dimensions; not all will be cached, yet fragmentation is obvious.

**Semantically valid `Vary` is not automatically capacity-optimal.** Pick one of these strategies:

1. Accept raw `Accept-Language` in `Vary` if traffic/patterns are simple enough.
2. Normalize to supported locales at the application/edge **and** ensure HTTP caches see the exact selection.
3. Put locale explicitly into the URL, e.g., `/vi/products/42` and `/en/products/42`.
4. Return language-neutral payloads and localize on the client, if business logic permits.

### 4.3. Putting Locale in the URL Is Often Easier to Control

~~~http
GET /vi/products/42 HTTP/1.1
Host: api.example.test
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60

{"id":42,"name":"Bàn phím"}
~~~

With this URL, **language is selected by path**. If the representation no longer changes based on `Accept-Language`, **`Vary: Accept-Language` is unnecessary**. Browsers/CDNs use distinct URIs as primary keys; keyspaces become easier to monitor, purge, and warm separately.

Switching to localized URLs requires canonical URLs, redirects, backward compatibility, and SEO considerations for websites. Do not apply it blindly if an API contract mandates `Accept-Language` content negotiation.

### 4.4. Only One Variant Needed When Responses Do Not Differ

If an endpoint returns raw IDs/status without localized text:

~~~json
{"id":42,"stockStatus":"IN_STOCK"}
~~~

then `Accept-Language` does not affect the value; omit it from `Vary` to prevent fragmentation. **Cache keys must reflect dimensions that genuinely alter the response, not a list of every request header.**

## 5. Accept-Encoding: Matching Content-Encoding Before Reusing Bodies

### 5.1. Same Logical Content, Different Bytes

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept-Encoding: gzip, br
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Vary: Accept-Encoding
Cache-Control: public, max-age=120

[Brotli-compressed binary bytes]
~~~

If a client supports only `gzip` or `identity` yet a cache returns raw `br` bytes, the client may fail to decode the response. `Vary: Accept-Encoding` tells caches that accepted request encodings are a representation selection dimension.

| Field | Role | Example |
| --- | --- | --- |
| `Accept-Encoding` | Codings accepted by client | `gzip, br` |
| `Content-Encoding` | Actual coding of response | `br` |
| `Accept` | Media type requested by client | `application/json` |
| `Content-Type` | Returned media type | `application/json` |
| `Vary` | Request fields to match on cache reuse | `Accept-Encoding` |

A response may need both together:

~~~http
Vary: Accept-Language, Accept-Encoding
~~~

However, **if Redis/Spring Cache stores uncompressed DTOs/JSON** while a reverse proxy/CDN handles HTTP compression, do not add `Accept-Encoding` to **Redis business keys**. Internal cache structures differ from on-wire representations.

### 5.2. Test Actual Codings

~~~bash
curl -i -H 'Accept-Encoding: gzip' https://api.example.test/products/42
curl -i -H 'Accept-Encoding: br' https://api.example.test/products/42
curl -i -H 'Accept-Encoding: identity' https://api.example.test/products/42
~~~

Inspect `Content-Encoding` and `Vary`, not just status 200. `curl --compressed` requests and decompresses codings supported by that curl build. Some CDNs normalize `Accept-Encoding` into a small canonical set, yet verify against actual config rather than assuming all CDNs behave identically.

### 5.3. Avoid Multiplying Variants Unnecessarily

If an app stores `gzip`, `br`, and `identity` separately for every product × every language × every format, potential entries grow by the product of all dimensions. Measure real request distributions and place compression cleanly at gateways and HTTP caches instead of storing every combination across all tiers.

## 6. Accept: JSON, HTML, and Media-Type Selection

### 6.1. One URI Can Return Two Formats

~~~http
GET /reports/7 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
Cache-Control: public, max-age=60

{"reportId":7,"state":"READY"}
~~~

Versus:

~~~http
GET /reports/7 HTTP/1.1
Accept: text/html
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
Vary: Accept
Cache-Control: public, max-age=60

<html><body>Report 7: READY</body></html>
~~~

If caches ignore `Accept`, JSON clients may receive HTML. When content negotiation changes representations, `Vary: Accept` is typically needed.

### 6.2. Do Not Concatenate Raw Accept and Treat It as Canonical

~~~text
Accept: application/json
Accept: application/*;q=0.8,text/html;q=0.3
Accept: */*
Accept: text/html;q=0.5,application/json;q=1.0
~~~

Media ranges, q-values, and wildcards carry semantics; requests with differing text strings can resolve to the same JSON. Hand-normalizing `Accept` by "taking the first token" or ignoring q-values breaks negotiation. If the server cannot produce an acceptable representation, return `406 Not Acceptable` clearly.

### 6.3. Format-Specific URIs Reduce Vary Dimensions

~~~text
/reports/7.json
/reports/7.html
/reports/7?format=csv
~~~

When the URI fully specifies format and the server no longer negotiates by `Accept`, `Vary: Accept` is unnecessary. However, CDN configuration **must keep format paths/queries distinct**; dropping the `format` query param could still return CSV to JSON clients.

Spring MVC `@GetMapping(produces="application/json")` routes handlers by media type, yet **does not configure CDN cache keys**. When multiple formats share an endpoint and depend on `Accept`, inspect real `Vary` headers through the proxy.

## 7. Origin and CORS: Header Variants Can Differ Even When Body Matches

### 7.1. When Access-Control-Allow-Origin Varies by Origin

~~~http
GET /public-products/42 HTTP/1.1
Host: api.example.test
Origin: https://store-a.example.test
~~~

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://store-a.example.test
Vary: Origin
Cache-Control: public, max-age=60
Content-Type: application/json

{"id":42,"name":"Keyboard"}
~~~

If `https://store-b.example.test` is also allowlisted, the server returns a different `Access-Control-Allow-Origin`. A cache returning Origin A's CORS metadata to a request from B causes the browser to block the response even though the JSON body matches. Whenever CORS headers **depend on `Origin`**, `Vary: Origin` is vital to prevent mis-reuse.

### 7.2. Vary Does Not Replace Allowlists or Authentication

CORS is a browser mechanism controlling whether scripts may read cross-origin responses, **not backend authorization**. Never reflect arbitrary `Origin` headers unconditionally just to silence CORS errors. With credentials, `Access-Control-Allow-Origin: *` must not be abused; enforce proper policies.

If the server always emits a valid `Access-Control-Allow-Origin: *` for public GETs and never varies by request `Origin`, CORS metadata does not vary on that header. Omit `Vary: Origin` when unused.

### 7.3. Preflight Differs from HTTP Response Cache

CORS preflight `OPTIONS` and `Access-Control-Max-Age` govern the **browser's separate preflight cache**. Do not equate `Access-Control-Max-Age` with `Cache-Control: max-age` for GET response caching. When Spring Web or reverse proxies handle CORS, inspect actual responses in browsers, origin, and CDN rather than reading source code alone.

## 8. Cookie, Authorization, and Private Data: Avoiding Cross-User Caching

### 8.1. First Decide Whether the Response May Be Shared

A public, non-personalized product:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Language, Accept-Encoding
Content-Type: application/json

{"id":42,"name":"Keyboard"}
~~~

can be a valid shared-cache candidate if content and access rules permit. `max-age` governs freshness lifetime; `s-maxage` applies to shared caches per HTTP semantics.

A private profile:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{"userId":"u42","shippingAddress":"..."}
~~~

is marked non-storable in HTTP caches via `no-store`; `private` declares it is not for shared caches. Relying on `Vary: Cookie` instead is risky and explodes key cardinality.

### 8.2. Distinguish Cache-Control Directives

| Directive | Brief meaning | Common mistake |
| --- | --- | --- |
| `public` | Allows shared caches to store/reuse when other conditions permit | Sending on personalized content |
| `private` | Shared caches must not store the response | Assuming private browser caches are forbidden too |
| `no-store` | Caches must not store the request/response | Confusing with `no-cache` |
| `no-cache` | Storable yet must validate before reuse | Assuming "do not write to cache" |
| `max-age=60` | Response fresh for 60 seconds per HTTP | Treating as proof DB hasn't changed |
| `s-maxage=300` | Freshness lifetime for shared caches | Expecting browsers to use it as private max-age |
| `must-revalidate` | Forces revalidation once stale per semantics | Assuming it guarantees read-after-write |
| `no-transform` | Restricts intermediaries from altering representation | Forgetting to check compression behavior |

### 8.3. Authorization Is Not Safe Relying Only on Vary

Under HTTP caching semantics, shared caches generally must not reuse responses to requests containing `Authorization` unless the response contains explicit directives permitting such shared reuse. Even sending:

~~~http
Vary: Authorization
~~~

**does not create a trustworthy authorization layer**. Security checks must execute before serving data, cache policies must restrict storage/reuse, and internal caches must scope keys by tenant/user.

If an API requires login to read private data, never add `Cache-Control: public` to responses containing identity, private pricing, entitlements, or tokens just to raise CDN hit rates.

### 8.4. Raw Cookies Have Huge Cardinality

~~~http
Cookie: session=abc123; cart=xy9; analytics=experimentA
~~~

`Vary: Cookie` fragments public products by session/cart/tracking cookies even when the body never changes. If the CDN ignores cookies or forwards only a subset, your code can also make wrong assumptions about cache isolation.

If a public A/B variant is genuinely needed:

1. Define a **finite** variant set (A, B, ...).
2. Resolve the variant from a trusted source without putting raw session tokens in keys.
3. Cache public representations by exact URL/edge key.
4. Use `private`/`no-store` for responses with user-specific data.
5. Test two distinct accounts through the same CDN, including login/logout flows.

### 8.5. Set-Cookie Alone Does Not Guarantee No Caching

A response containing `Set-Cookie` **is not automatically treated as `private`/`no-store` by every HTTP cache**. Never rely on cookie header presence to stop CDNs from storing responses. Separate cookie/session issuance from shared-cacheable public endpoints; for private responses, emit explicit directives and verify CDN rules.

### 8.6. Vary Cannot Patch Security Boundary Bugs

If a CDN drops a key dimension, or the backend shares keys across two tenants despite authorization differences, adding `Vary` later may not save you. Clearly partition what is **public shared-cacheable**, what is **private browser-cacheable**, what must **never be HTTP-cached**, and what is **internally cached with strict tenant/user scoping**.

## 9. Vary Alongside ETag, Last-Modified, and 304 Not Modified

### 9.1. Vary Picks the Variant, Validators Check Freshness

`Vary` and `ETag` answer two distinct questions:

- **Vary:** Which stored representation fits the current request?
- **ETag/Last-Modified:** Has the selected representation changed since last time?

A stored Vietnamese copy:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60
Vary: Accept-Language
ETag: "p42-vi-r10"

{"id":42,"name":"Bàn phím"}
~~~

When stale, the browser/cache can revalidate:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi-VN
If-None-Match: "p42-vi-r10"
~~~

If the **selected** Vietnamese representation is unchanged, origin can return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "p42-vi-r10"
Vary: Accept-Language
Cache-Control: public, max-age=60
Date: Sat, 05 Dec 2026 02:00:00 GMT
~~~

`304` carries no response body; caches update metadata per HTTP caching semantics and reuse the stored body. **Never reuse the Vietnamese ETag for the English representation** just because URL and product ID match.

### 9.2. Strong ETags Must Align with Representation Bytes

These copies differ despite sharing DB row revision 10:

~~~text
Product 42, revision 10:
  vi JSON identity
  en JSON identity
  vi JSON gzip
  vi HTML identity
~~~

**Strong ETags** assert byte-level representation equivalence per HTTP semantics. Never assign the same strong ETag to `gzip` and `identity` copies with different octets as if they were identical representations. Distinguish them:

~~~text
"p42-r10-vi-json-identity"
"p42-r10-en-json-identity"
"p42-r10-vi-json-gzip"
~~~

These strings are illustrative: production must guarantee validators align with actual representations, e.g., hashing post-generation/compression bytes. **Weak ETags** (`W/"..."`) express weak equivalence where appropriate and do not substitute for strong validators in byte-range/identity checks.

### 9.3. Template Changes Must Also Update Validators

If DB revision stays 10 yet a template, localizer, or output format changes, the representation changes. Deriving ETags solely from DB row revision can cause false `304`s, leaving clients on old translations/schemas.

### 9.4. Last-Modified and 304 Still Need Accurate Vary

`Last-Modified` and `If-Modified-Since` enable time-based conditional requests, yet **do not replace `Vary`**. The server still must select the exact representation, apply conditions, and emit `304` with consistent metadata. `304` metadata generally needs synchronized `ETag`, `Cache-Control`, `Vary`, and `Date` per semantics. Whenever origin changes `Vary` across versions, test intermediary behavior carefully.

**Test both `200` and `304` across multiple languages, formats, and encodings.** Checking only `200` bodies fails to verify HTTP caches do not reuse the wrong variant.

## 10. CDN Cache Keys and Vary: Origin Sending Headers Is Not Enough

### 10.1. A Request Can Pass Through Multiple Cache Tiers

~~~mermaid
flowchart TD
    U[Browser] --> B{Browser HTTP cache}
    B -- MISS --> E{CDN / edge cache}
    E -- MISS --> G[API gateway / reverse proxy]
    G --> O[Spring Boot origin]
    O --> R[(Internal Redis/Caffeine cache)]
    R -. MISS .-> D[(Database)]
~~~

Each tier has **its own storage, keys, TTLs, and invalidation**:

- Browser caches follow HTTP caching semantics and browser policies.
- CDNs can apply custom cache keys, header allowlists, and normalization.
- Reverse proxies can compress bodies, pick content encodings, or rewrite metadata.
- Spring `@Cacheable` caches method results by its own keys and **never reads `Vary` to build Redis keys**.

If a CDN ignores `Accept-Language` or `Origin` despite origin emitting `Vary`, wrong response reuse can occur depending on product and config. **Verify the CDN actually honors the required dimensions**, rather than stopping once `response.setHeader("Vary", ...)` is in code.

### 10.2. Desired Edge Cache Key Model

~~~text
{
  method: GET,
  scheme: https,
  host: api.example.test,
  path: /products/42,
  relevant_query_parameters: ...,
  resolved_public_locale: vi,
  format_variant: json,
  content_encoding: gzip
}
~~~

This is a **mental model**, not config syntax for any specific CDN. Answer:

1. Which request headers does the CDN forward to origin?
2. Which headers and query parameters enter the cache key?
3. How does the CDN normalize q-values, `Accept-Encoding`, and language preferences?
4. Does the CDN honor `Vary` fully, partially, or via custom rules?
5. Are requests with `Cookie`/`Authorization` safely bypassed or isolated?
6. Does purging a URL evict all stored variants?
7. What is multi-PoP/cluster propagation latency?
8. Does the CDN alter `Cache-Control`, `Set-Cookie`, `Vary`, or `Content-Encoding`?

### 10.3. Normalization Must Match Generated Representations

If the API supports only `vi`, `en`, and `ja`, these raw preferences all resolve to Vietnamese:

~~~text
Accept-Language: vi-VN,vi;q=0.9
Accept-Language: vi;q=1.0,en;q=0.5
Accept-Language: vi-VN
~~~

A CDN might **canonicalize** them to `vi` to cut cache fragmentation. Yet never normalize the cache key to `vi` while origin still varies responses by the raw request. Use matching safe negotiation rules across edge/origin and preserve `Vary` for downstream caches.

An easier-to-control alternative is URLs:

~~~text
/vi/products/42
/en/products/42
/ja/products/42
~~~

When path already fixes locale and responses no longer depend on `Accept-Language`, omit that header from secondary keys. If header negotiation remains required, test CDN normalization with real preference strings.

### 10.4. Age and X-Cache Help Diagnose Yet Do Not Prove Everything

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Vary: Accept-Language
Age: 37
X-Cache: HIT
~~~

`Age` is a standard HTTP response field describing cache age. `X-Cache` is a **provider-specific debug header** whose values, names, and layers vary. `Age: 0` does not prove the DB was just read: the CDN may have filled from Redis or validated at origin. Nor does `X-Cache: HIT` prove the representation is right and fresh.

Inspect **headers + CDN logs/metrics + origin traces + source QPS**, never a single indicator.

### 10.5. URL Purges May Affect Many or Few Variants

When a product updates, evict cached `vi`/`en`, `gzip`/`br`, and `HTML`/`JSON` copies that depend on old data. Each CDN's purge/normalization API differs. Check **purge by URL, cache tag/surrogate key, prefix, or variant selection** per provider; never assume one purge clears all variants—or only one variant.

Mass purges can trigger:

~~~text
CDN entries evicted
   -> surge of edge MISSes
   -> origin requests spike
   -> Redis/DB misses and loaders spike
   -> API p95/p99 and timeouts degrade
~~~

Mitigate with budgeted cache warming, rate limiting, provider request coalescing, single-flight at the source, and staged rollouts. **Serving accurate data and keeping sources stable** outranks instantly maximizing hit rates post-purge.

## 11. Spring MVC: Emitting Vary Matching the Returned Representation

### 11.1. Public Endpoint Selecting Content by Accept-Language

A public endpoint can return Vietnamese or English product names. Enforce a language policy with a **finite supported locale set** applied identically across all instances.

~~~java
@RestController
@RequestMapping("/public")
public class PublicProductController {

    private final PublicProductService productService;
    private final SupportedLocaleSelector localeSelector;

    public PublicProductController(
            PublicProductService productService,
            SupportedLocaleSelector localeSelector) {
        this.productService = productService;
        this.localeSelector = localeSelector;
    }

    @GetMapping(
        value = "/products/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<ProductDto> get(
            @PathVariable long id,
            @RequestHeader(
                name = HttpHeaders.ACCEPT_LANGUAGE,
                required = false
            ) String acceptLanguage) {

        String language = localeSelector.resolve(acceptLanguage);
        ProductDto dto = productService.getPublicProduct(id, language);

        return ResponseEntity.ok()
            .header(HttpHeaders.VARY, HttpHeaders.ACCEPT_LANGUAGE)
            .header(HttpHeaders.CONTENT_LANGUAGE, language)
            .header(
                HttpHeaders.CACHE_CONTROL,
                "public, max-age=60, s-maxage=120"
            )
            .body(dto);
    }
}
~~~

This is **skeleton code**, omitting imports, repository/service implementations, and exception handling. Mark `public` only when values are genuinely public and independent of user, session, or private tenant.

`Vary: Accept-Language` is needed because the response is selected from that request header. It is unnecessary to add `Vary: Accept` merely because Spring declares `produces = application/json` when the route always returns JSON with no `Accept`-based variation. If a gateway compresses based on `Accept-Encoding`, it must preserve or append `Vary: Accept-Encoding` without overwriting the application's `Vary` values.

### 11.2. Locale Normalization Respecting q-Values

~~~java
@Component
public class SupportedLocaleSelector {

    private static final List<Locale> SUPPORTED =
        List.of(
            Locale.forLanguageTag("vi"),
            Locale.forLanguageTag("en")
        );

    public String resolve(String rawHeader) {
        if (rawHeader == null || rawHeader.isBlank()) return "en";
        if (rawHeader.length() > 512) return "en";

        try {
            List<Locale.LanguageRange> ranges =
                Locale.LanguageRange.parse(rawHeader);

            Locale selected = Locale.lookup(ranges, SUPPORTED);
            return selected == null
                ? "en"
                : selected.toLanguageTag();
        } catch (IllegalArgumentException invalid) {
            return "en";
        }
    }
}
~~~

This is an **example policy**, not a mandatory localization algorithm. Applications may require exact `vi-VN`/`en-US` tags, different defaults, or Spring `LocaleResolver`. Crucially, never split raw headers on commas and ignore q-values arbitrarily, as you may pick the wrong preference.

### 11.3. Testing Real Responses

~~~bash
curl -i \
  -H 'Accept-Language: vi-VN,vi;q=0.9' \
  https://api.example.test/public/products/42

curl -i \
  -H 'Accept-Language: en-US,en;q=0.9' \
  https://api.example.test/public/products/42
~~~

Inspect body, `Content-Language`, `Vary`, `Cache-Control`, then compare behavior through the CDN. When the database updates a product name, both `vi` and `en` variants may require dependency-driven purging/invalidation.

### 11.4. Private Endpoints Must Have Separate Cache Policies

A user-dependent `/me/profile` endpoint can use:

~~~java
return ResponseEntity.ok()
    .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
    .body(profile);
~~~

Never put global public cache directives across all controllers and try to isolate profiles via `Vary: Cookie`. If internal caches store profiles, key them by trusted user/tenant scope with appropriate TTL/invalidation; the HTTP response can remain `no-store`.

## 12. HTTP Vary Differs from Redis/Spring Cache and Caffeine Keys

### 12.1. Vary Does Not Automatically Add Language to @Cacheable

Suppose the controller emits a proper `Vary: Accept-Language`, yet the internal service has:

~~~java
@Cacheable(
    cacheNames = "publicProduct",
    key = "#p0"
)
public ProductDto getPublicProduct(long productId, String language) {
    return repository.loadLocalized(productId, language);
}
~~~

Calling `getPublicProduct(42, "vi")` and `getPublicProduct(42, "en")` shares **`cache key = 42`**. Redis or Caffeine can return the Vietnamese `ProductDto` to an English request even when the CDN handles `Vary` accurately. This is a **mismatch between HTTP representation selection and service-layer cache keys**.

Fix:

~~~java
@Cacheable(
    cacheNames = "publicProduct",
    key = "#p0 + ':' + #p1"
)
public ProductDto getPublicProduct(long productId, String language) {
    return repository.loadLocalized(productId, language);
}
~~~

`language` must be canonicalized **before calling the method**; never let unbounded raw `Accept-Language` strings enter Redis keys. If values also depend on tenant, currency, or scope, include those in the key or split projections.

### 12.2. Four Tiers with Separate Key Contracts

| Tier | How entries are keyed | What is stored? |
| --- | --- | --- |
| Browser HTTP cache | URI + `Vary` metadata + HTTP cache conditions | HTTP response/representation |
| CDN cache | Effective edge key + provider `Vary`/cache policy | HTTP response at edge |
| Spring `RedisCacheManager` | Cache name, SpEL/`KeyGenerator`, prefix, serializer | Method DTO/result |
| Caffeine | Cache name, Java key/value inside JVM | Local object graph |

Redis `@Cacheable` does not inspect the `Vary` header emitted by Spring MVC. Conversely, the CDN does not inspect the service's SpEL `key = "#p0 + ':' + #p1"`. Both tiers must use **semantically compatible dimensions**, even if their representations differ.

### 12.3. When Can One Redis DTO Serve Multiple HTTP Variants?

If Redis stores **language-neutral business data**:

~~~java
record ProductBase(long id, String translationKey, long revision) {}
~~~

and the gateway/controller picks the language and translates `translationKey` when building the HTTP response, the Redis key can be just product ID (if the base DTO is locale-independent), while HTTP still needs `Vary: Accept-Language`. Not every HTTP header has to multiply Redis entries.

Conversely, if Redis stores `ProductLocalizedDto` containing Vietnamese/English `name`, Redis keys **must separate locales**. Design around the **point where content actually diverges**.

### 12.4. Mapping Examples

~~~text
Public localized product:
  HTTP URL = /products/42
  HTTP Vary = Accept-Language
  Redis result key = product:v4:id=42:lang=vi

Public product with locale in URL:
  HTTP URL = /vi/products/42
  HTTP Vary on Accept-Language = unnecessary if not negotiated
  Redis result key = product:v4:id=42:lang=vi

Public JSON and HTML:
  HTTP URL = /reports/7
  HTTP Vary = Accept
  Redis may store shared domain DTO; gateway renders JSON/HTML

Tenant-specific price:
  HTTP Cache-Control = private/no-store if private
  Redis key = tenant=t17:product=42:currency=VND
  Backend authorization/tenant scope must always be enforced
~~~

### 12.5. Multi-Tier TTL Does Not Simply Equal the Minimum TTL

Suppose:

~~~text
CDN: s-maxage = 120 seconds
Redis: TTL = 600 seconds
DB: Product updated at second 30
No invalidation sent to Redis or CDN
~~~

At second 120, the CDN expires and fetches origin. Origin can HIT stale Redis and return 200, **starting a new CDN freshness window over stale data**. Thus end-to-end freshness is not bounded by the CDN's 120s TTL.

Determine:

- After writer commits, which tiers need invalidation (Redis, Caffeine, CDN)?
- Do source/Redis carry revision checks preventing stale populates/serves?
- Can an old loader write after purge/eviction?
- When invalidation events are lost, is there an outbox/replay/bypass/version watermark?
- Is the freshness SLO measured from **DB commit time**, not just from when the HTTP response was cached?

For checkout pricing, access rights, or order-confirming inventory, consider bypassing caches and reading authoritative sources whenever consistency contracts cannot be met.

## 13. Designing Variant Keys: Deciding Between URL, Header, or Internal Key

### 13.1. A Practical Selection Workflow

For each field affecting responses, answer in order:

1. **Does it alter the body or reusable metadata?** If not, keep it out of `Vary`/keys.
2. **Does it carry private/authorization info?** If so, check whether the response must avoid shared caching before designing `Vary`.
3. **Does the variant have a small, stable finite set suited for the URL?** Locale/format often belong cleanly in paths/queries.
4. **If header negotiation is required, which `Vary` headers does origin emit?** List only request headers genuinely participating in selection.
5. **Does the CDN/cache honor `Vary` or an equivalent edge key?** Test against real caches.
6. **Can it be safely canonicalized?** Only when all requests with the same canonical value truly produce identical representations.
7. **Can all variants be invalidated/purged when the source changes?** Leave no stale copies stranded on rare edge keys.
8. **Are variant set size and hit rate reasonable?** Measure p95/p99, cache memory, and origin QPS.

### 13.2. Selection Matrix

| Data differs by | Preferred option when valid | `Vary` possibly needed | Warning |
| --- | --- | --- | --- |
| Public locale | URL locale or `Accept-Language` negotiation | `Accept-Language` if negotiated | Raw header cardinality |
| JSON/HTML/CSV | URL format or `Accept` negotiation | `Accept` if negotiated | Query/path stripped by CDN |
| Compression | Proxy/CDN content coding | `Accept-Encoding` | Never serve wrong coding bytes |
| CORS allowlisted origin | Explicit CORS policy | `Origin` if ACAO varies | Never use `Vary` instead of allowlist |
| Public currency | Canonical URL/query or explicit header policy | Header driving currency if used | Never mix prices/currencies |
| Device theme | URL/theme cookie policy or client rendering | Header if separate representation | `User-Agent`/Cookie cardinality |
| Tenant or user | **No public shared caching** if data is private | Never replaces `private/no-store` | Authorization, key scope |
| Role/entitlement | Backend auth and `private/no-store` | Only with isolated caches and safe policy | Severe permission leaks |
| Feature flag/experiment | Small public variant set, trusted edge key | Header only if genuinely affecting output | Untrusted header poisoning |
| Schema version | URL/API version or cache namespace | Not needed by default | Rolling deploys may mix DTOs |

### 13.3. Cardinality Grows by the Product of Dimensions

Suppose:

~~~text
20,000 public URLs
× 3 locales
× 2 media formats
× 3 content encodings
= 360,000 potential variant slots
~~~

Adding 100 uncontrolled `User-Agent` classes balloons that to 36 million. While not every combination gets cached, the **working set can grow rapidly**, cutting hit rates and raising storage/metadata/eviction pressure.

Include only dimensions creating genuine differences; canonicalize where valid; avoid raw `User-Agent`, cookies/session IDs, and overly granular client hints. Choose efficient cache keys without **merging two non-equivalent representations**.

### 13.4. Key Normalization Can Also Cause Collisions

For instance, blindly lowercasing all query/header values:

~~~text
Path=/files/Report.csv  -> /files/report.csv
Currency=USD            -> usd
ProductCode=Ab12        -> ab12
~~~

If resource IDs or casing carry meaning, such normalization merges distinct requests onto one entry. Normalize strictly per **verified rules for each field and API**. Case-insensitive HTTP field names do not mean URI paths, query values, or business tokens can be lowercased freely.

### 13.5. Never Let Unkeyed Headers Alter Output

A common cache poisoning pattern:

~~~text
CDN cache key: /products/42
Origin response changes by: X-Preview-Mode: true
CDN omits X-Preview-Mode from key
~~~

An attacker sending the untrusted header can cause the edge to cache a preview copy and serve it to normal requests (when policy/cacheability permit). The fix is **not simply adding every header to `Vary`**:

- Never allow untrusted headers to arbitrarily alter public representations.
- Use dedicated URLs/resources or headers injected by trusted gateways.
- Align cache keys/`Vary`/forwarding and ensure responses hold no secrets.
- Conduct security cache-poisoning tests before enabling public caching.

Headers like `X-Forwarded-Host` must never be trusted blindly to build links/redirects in public responses; configure trusted proxies and verify `Host` forwarding across infrastructure.

## 14. Monitoring Effectiveness and Correctness per Variant

### 14.1. Measure the Right Layers

| Group | Metric | Meaning |
| --- | --- | --- |
| CDN/edge | HIT/MISS/BYPASS per route and variant class | Which tier served the response |
| HTTP client | API p50/p95/p99, bytes, timeouts/5xx | Real request experience |
| Representation | `Content-Language`/`Type`/`Encoding`, `Vary` correctness | Did response match request? |
| Revalidation | `200`/`304` counts, ETag mismatch, validation latency | Are freshness/conditional GETs working? |
| Origin | Request QPS to Spring and DB QPS | Did CDN offload the source? |
| Redis/Caffeine | Cache HIT/MISS, memory, eviction, TTL | Are internal keys accurate and sized properly? |
| Security | Cross-tenant/cross-user failures, cache poisoning tests | No private data mis-reuse |
| Freshness | Commit-to-invalidation lag, stale-read violations | Not just HITs, also correct data |
| Cost | CDN storage, egress/network, Redis RAM/GC | Total economic efficiency |

Never put raw Cookies, Authorization headers, personal IPs, user IDs, full `Accept-Language` strings, or raw URLs with sensitive queries into metric labels; both cardinality and privacy suffer. Prefer finite label sets: **route templates**, normalized locales, cache outcomes, and formats.

### 14.2. Why Aggregate Hit Rates Hide Bugs

Suppose:

~~~text
Locale vi:  100,000 requests, 95% hit
Locale en:   10,000 requests, 30% hit
Locale ja:    2,000 requests,  5% hit
~~~

The global hit rate looks healthy because `vi` traffic dominates, hiding fragmentation or misconfiguration on `en`/`ja`. Track hit rates **per normalized variant** (without raw-header labels) to catch cache thrash.

Similarly, a 99% hit rate means nothing if a HIT serves the wrong language or leaks user data; correctness checks must be independent of performance metrics.

### 14.3. Distinguish Age, CDN Metadata, and Backend HITs

~~~http
HTTP/1.1 200 OK
Age: 45
Cache-Control: public, s-maxage=120
Vary: Accept-Language
X-Cache: HIT
~~~

`Age` and `X-Cache` help inspect the path yet cannot tell whether origin Redis HIT or MISSed earlier. A `304` from origin can refresh edge freshness while keeping a valid previously cached body. Combine distributed traces, CDN analytics, and Redis metrics to pinpoint which tier handled each request.

### 14.4. Comparing Multiple Strategies on the Same Workload

~~~text
A. No HTTP caching
B. URI-keyed CDN cache, variant-free public resources
C. CDN + accurate Vary on Accept-Language/Encoding
D. Canonical locale URLs + fewer CDN key dimensions
E. Redis/Caffeine internal cache + variant-aware CDN
~~~

Compare under identical traffic mixes, raw `Accept-Language` distributions, update rates, response sizes, edge location counts, and TTL/validation policies. Observe cold start, warm steady state, purge bursts, and template/ETag changes.

**Never assume the fewest-key strategy is best** if it conflates users or languages. Correctness and safety are hard constraints first; only then optimize hit rates, memory, and p99.

## 15. Testing Vary, HTTP Cache, and Redis Keys Together

### 15.1. One Successful GET 200 Does Not Prove Correct Caching

Test **two different requests on the same URL after one variant has been cached**. Sending `Accept-Language: vi-VN` once and seeing Vietnamese never checks whether the cache wrongly serves Vietnamese to an English request.

Suggested test matrix:

| Scenario | First request | Second request | Expected |
| --- | --- | --- | --- |
| Different languages | `vi-VN` | `en-US` | Body/`Content-Language` matches each request |
| Different encodings | `gzip` | `identity` | Never returns gzip bytes to identity-only client |
| Different media types | `Accept: application/json` | `Accept: text/html` | `Content-Type`/body match |
| Different Origin | Allowed Origin A | Allowed Origin B | ACAO matches Origin, `Vary: Origin` where needed |
| Disallowed Origin | Valid Origin A | Unknown Origin | Never reflects/allows unknown origin |
| Missing `Accept-Language` | Absent header | `vi-VN` | Default and selected language accurate |
| Raw headers sharing canonical language | `vi` | `vi-VN,vi;q=0.9` | No wrong output; observe fragmentation |
| Different query format | `?format=json` | `?format=csv` | Keys/responses never mixed |
| User A/B cookies | A's session | B's session | Private responses never shared-cached |
| User A/B Authorization | User A | User B | Private representations never served via CDN |
| `200` to `304` | `vi` ETag | Revalidate `vi` | `304` never misuses wrong ETag/body |
| ETag across languages | `vi` ETag | GET `en` with `vi` validator | Never treats `vi` and `en` as identical |
| DB update | Cached variants | Commit new rev and invalidate | No stale copies past freshness SLO |
| CDN purge | Both `vi`/`en` + `gzip`/`br` cached | Purge resource | Dependent variants handled properly |
| Separate Cache-Control | Public product | Private profile | Only product is shared-cached |
| High load/purge burst | Warm CDN | Broad purge | DB QPS/timeouts stay within budget |

### 15.2. Sequential curl Testing

Against a **test/staging CDN with real caching**:

~~~bash
# Populate and inspect Vietnamese copy.
curl -i \
  -H 'Accept-Language: vi-VN,vi;q=0.9' \
  https://api.example.test/public/products/42

# Populate or read English copy.
curl -i \
  -H 'Accept-Language: en-US,en;q=0.9' \
  https://api.example.test/public/products/42

# Re-read Vietnamese copy after English copy is cached.
curl -i \
  -H 'Accept-Language: vi-VN,vi;q=0.9' \
  https://api.example.test/public/products/42
~~~

Record body, `Content-Language`, `Vary`, `Cache-Control`, `ETag`, `Age`, and provider-specific cache diagnostic headers **if present**. Never rely solely on `X-Cache`: it may be absent or reflect multiple layers.

Repeat for `Accept-Encoding`, `Accept`, and `Origin`. For disallowed origins, status `200` alone is not necessarily a CORS bug: browsers may receive the HTTP response yet deny scripts read access. Check `Access-Control-Allow-Origin` alongside CORS policy.

### 15.3. Test Conditional GET per Variant

~~~bash
# Use ETag obtained from vi response, e.g. "p42-vi-r10".
curl -i \
  -H 'Accept-Language: vi-VN' \
  -H 'If-None-Match: "p42-vi-r10"' \
  https://api.example.test/public/products/42

# Never assume vi's ETag is also en's ETag.
curl -i \
  -H 'Accept-Language: en-US' \
  -H 'If-None-Match: "p42-vi-r10"' \
  https://api.example.test/public/products/42
~~~

Verify `304` is returned only when the conditional request **matches the selected representation** and validation succeeds. If the server falsely returns `304` to English based on the `vi` ETag, browsers/caches keep using the wrong body.

### 15.4. Spring MockMvc Tests Origin Headers, Not the CDN

Integration test skeleton:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class PublicProductHttpCacheTest {

    @Autowired MockMvc mockMvc;

    @Test
    void vietnameseVariantHasVaryAndLanguage() throws Exception {
        mockMvc.perform(get("/public/products/42")
                .header(HttpHeaders.ACCEPT_LANGUAGE, "vi-VN"))
            .andExpect(status().isOk())
            .andExpect(
                header().string(
                    HttpHeaders.VARY,
                    containsString(HttpHeaders.ACCEPT_LANGUAGE)))
            .andExpect(
                header().string(
                    HttpHeaders.CONTENT_LANGUAGE, "vi"))
            .andExpect(
                jsonPath("$.name").value("Bàn phím"));
    }
}
~~~

Imports/test beans omitted, assuming dataset product 42 has a Vietnamese translation. `MockMvc` tests Spring's HTTP response, **not whether the CDN honors `Vary`**. Add end-to-end tests through a real edge matching production cache-key/cookie normalization.

### 15.5. Test Spring @Cacheable Does Not Omit Locale

Beyond HTTP tests, test two service calls:

~~~java
ProductDto vi = productService.getPublicProduct(42, "vi");
ProductDto en = productService.getPublicProduct(42, "en");

assertNotEquals(vi.name(), en.name());
~~~

More importantly, verify repository cache miss counts and Redis key namespaces: two locales must use distinct keys when localized DTOs differ. If `@Cacheable` keys only on `productId`, testing through the Spring proxy catches `en` wrongly HITting `vi`. Testing a manually `new`-ed object bypasses the proxy and **fails to test cache integration**.

### 15.6. Never Use Random Sleeps to Test TTL and Invalidation

TTL/CDN propagation is time-dependent. In tests, use controlled clocks/test caches where available, or wait with bounded timeouts polling conditions rather than expecting exact timing from `Thread.sleep(100)`. For asynchronous invalidation events, assert **lag stays within the freshness bound**, not completion at an arbitrary millisecond unless the contract specifies it.

Bound test scopes cleanly: URL/variant counts, cache sizes, request concurrency, and source loads; never send attack-level traffic at production CDNs or scan all Redis keys to verify purges.

## 16. Comprehensive Lab and Variant Design Checklist

### 16.1. Context

A Spring Boot system serves public products and private user data:

~~~text
GET /products/{id}                public product
GET /reports/{id}                 JSON or HTML
GET /me/profile                   authenticated private
GET /categories/{id}/products     product list
PATCH /products/{id}/name         writer updates source
~~~

The system runs multiple JVMs with a backend Redis `CacheManager` and a CDN in front. Products are localized in `vi`/`en`; the gateway may compress HTTP responses to `gzip`/`br`. The database is the authoritative source; Redis is an internal cache, and the CDN caches public HTTP representations.

### 16.2. Design Tasks

1. **Trace data across tiers:** browser cache → CDN → gateway → Spring → Redis → database. Identify which tier builds representations vs. stores DTOs.
2. **Design product locale:** choose `Vary: Accept-Language` on `/products/{id}` or `/vi/products/{id}` URLs; justify migration/SEO/API compatibility.
3. **Normalize languages:** support finite `vi`/`en`, handle q-values and fallbacks. Ensure CDN/origin/Redis share canonical locale semantics.
4. **Formats:** check `Accept` for JSON/HTML on the same URL, or use `?format=`/extensions properly keyed in the CDN.
5. **Compression:** verify `Content-Encoding` and `Vary: Accept-Encoding` at the gateway so coded bytes are never served to incompatible clients.
6. **CORS:** if `Access-Control-Allow-Origin` varies across allowed Origins, add `Vary: Origin` and ensure unlisted origins are denied.
7. **Privacy:** `/me/profile` sends `private, no-store` and backend checks auth on every request; never rely on `Vary: Cookie` to shared-cache.
8. **Redis internal keys:** for localized `ProductDto`, use `productId:resolvedLocale`; for language-neutral `ProductBase`, explain why DTO keys omit locale.
9. **Freshness:** configure HTTP `max-age`/`s-maxage` and internal TTLs, post-DB-commit invalidation events, and variant-accurate `ETag`/`304`.
10. **Purge:** prove product updates cover all related HTTP variants across cache PoPs, with bounded post-purge source loads.
11. **Stale-fill:** simulate a race where loader fetches rev10, writer commits rev11 + evicts, and loader puts late; apply version/generation guards if required by contract.
12. **Security tests:** two accounts, tenants, Origins, and Cookies/Authorization never receive one another's private responses from the CDN.
13. **Load tests:** varied raw `Accept-Language` strings mapping to one canonical locale; measure variant entries, hit rate, CDN/origin QPS, Redis memory, and API p95/p99.
14. **Fault tests:** Redis timeouts, CDN bypasses, TTL bursts, invalidation lag, schema rollouts, and wrong `304`s; prevent cascading DB overload.
15. **Architecture report:** document finite key dimensions, cache policies, uncacheable cases, freshness bounds, rollback plan, and measurement evidence.

### 16.3. Comparison Table to Populate with Real Measurements

| Metric | No HTTP cache | CDN + header-based Vary | Canonical locale/format URLs |
| --- | --- | --- | --- |
| API p50/p95/p99 | Measure | Measure | Measure |
| HTTP request errors/timeouts | Measure | Measure | Measure |
| CDN HIT/MISS/BYPASS | N/A | Measure | Measure |
| Origin QPS and DB read QPS | Measure | Measure | Measure |
| Redis hit rate, memory/eviction | Measure | Measure | Measure |
| Retained HTTP variants | Measure | Measure | Measure |
| Payload bytes/egress | Measure | Measure | Measure |
| Conditional 304 rate | Measure | Measure | Measure |
| Invalidation/purge lag | Measure | Measure | Measure |
| Stale responses exceeding SLO | Measure | Measure | Measure |
| Cross-user/cross-language incidents | Measure | Measure | Measure |
| CDN storage/operational cost | Measure | Measure | Measure |

"Measure" cells are not pre-filled benchmark numbers. Measure cold caches, warm steady state, multiple edge locations, rolling deploys, update bursts, and large purges separately. Never draw conclusions from average latency or HIT counts without checking correctness.

### 16.4. Common Bugs Table

| Bug | Consequence | Fix |
| --- | --- | --- |
| Same URI, different bodies, missing `Vary` | Cache serves wrong language/format | Emit proper `Vary` and check CDN |
| Varying on unrelated headers | Cardinality explosion, low hit rate, high memory | Include only dimensions altering representation |
| Edge cache key drops `format` query | HTML/CSV/JSON mixed | Configure exact effective key |
| Origin uses `Accept-Language` yet Redis key uses ID only | Origin serves wrong translation despite valid HTTP `Vary` | Include resolved locale in Redis key |
| Compression without `Vary` | Clients receive wrong content-coding bytes | `Vary: Accept-Encoding` / edge policy |
| Reflected CORS `Origin` without `Vary` | Wrong CORS metadata across sites | `Vary: Origin` + allowlist |
| `Vary: Cookie` instead of private policy | Data leak or huge keyspace | `private`/`no-store` and authorization |
| Public response includes private `Set-Cookie` | Shared cache may leak cookies | Strip/separate cookies from public cached responses |
| Identical ETag across different representations | Broken `304`/range semantics | Per-variant validators |
| Purging only one variant | Old copies linger in CDN | Purge by resource / all dependencies |
| CDN cleared while Redis un-evicted | Origin refills stale data into CDN | Multi-tier invalidation/versioning |
| Wrong CDN key normalization | Cache collisions/cache poisoning | Trusted canonicalization and tests |
| `Vary: *` as a catch-all | Prevents intended reuse | Specific headers or `no-store`/`private` |
| Measuring only `X-Cache: HIT` | Blind to backend staleness/errors | CDN + origin + freshness metrics |
| Purging everything at once | Cache stampede and DB outage | Rate-limited warm-up and source budgets |

### 16.5. Self-Check Questions

- Is `Vary` a request header or a response header?
- How does `Vary` participate in selecting a **stored representation**?
- Why do two requests for the same URL not necessarily share one cache entry?
- With `Vary: Accept-Language`, which request fields are compared?
- Why does raw `Accept-Language` create unnecessary variants?
- When does putting locale in the URL reduce header dimensions?
- How do `Accept` and `Accept-Encoding` differ?
- Why must a gzipped body never be arbitrarily returned to an identity-only client?
- When must `Vary: Origin` be used with CORS?
- Why doesn't CORS `Vary` become authorization?
- What does `Vary: *` mean for reuse?
- Why doesn't `Vary: Cookie` replace `Cache-Control: private/no-store`?
- Does `no-cache` mean do not store the response?
- Does the `Set-Cookie` header alone guarantee a response will not be shared-cached?
- Can a strong ETag for gzipped JSON and identity JSON be shared as if bytes matched?
- On receiving `304`, how must caches select the exact variant?
- Do custom CDN cache keys automatically respect every `Vary` header?
- Why can a CDN HIT still be the wrong or stale HTTP response?
- When Redis uses `@Cacheable(key="#id")` for localized DTOs, can controller `Vary` fix the bug?
- Why doesn't a CDN TTL shorter than Redis's guarantee freshness after DB commit?
- Does a URL purge always clear all variants across every CDN?
- Which metrics accurately measure hit rate, cardinality, p99, and stale-read rate per variant?

**Conclusion:** In **HTTP Caching**, `Vary` tells caches **which request headers participate in representation selection**, preventing wrong-response reuse when one URL serves multiple languages, media types, content codings, or CORS metadata. However, `Vary` **does not configure custom CDN cache keys, add variants to Redis/Spring Cache, enforce authorization, or replace TTLs/invalidation**. Decide which variants belong in URLs, headers, or internal keys; normalize to safe value sets, protect private data with proper cache policies, and design validators/`304`/purges per representation. Measure **hit rates, variant cardinality, API p95/p99, origin/DB QPS, memory, and freshness** together so DATA_CACHING reduces latency and source load while preserving **correctness, freshness, and capacity**.
