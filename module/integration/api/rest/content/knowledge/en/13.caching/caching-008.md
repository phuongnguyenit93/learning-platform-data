# Vary and Cache Keys for Multiple Representations

## 1. The Problem: Same URI Does Not Always Mean Same Content

A REST API exposes a product resource at `GET /products/p-42`. Depending on the request, the exact same URI can return:

- JSON or XML data based on `Accept`.
- Product name and description in Vietnamese or English based on `Accept-Language`.
- Gzip, Brotli, or uncompressed content based on `Accept-Encoding`.
- Different CORS headers depending on the allowed `Origin`.

If a cache stores responses solely by URL and serves them to every request with that URL, a user asking for Vietnamese might receive English; a client expecting JSON might receive XML; worse, a response built specifically for user A could accidentally be sent to user B.

In HTTP caching, **`Vary` describes which request fields influenced the selection of the response representation**. Caches use that information to decide whether a stored response can be reused for a subsequent request. However, `Vary` **does not replace cacheability, freshness, and security rules**, nor does it guarantee every CDN automatically folds every header into its cache key if the platform is configured otherwise.

This lesson belongs to the **Caching** chapter of the `INTEGRATION_API_REST` course: designing REST APIs from resources, URIs, HTTP methods, and status codes, combined with data contracts, pagination, caching, idempotency, OpenAPI, authentication/authorization, error handling, and testing with Java/Spring or equivalent stacks.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **resource**, **representation**, **primary cache key**, and **variant selection** via `Vary`.
2. Design `Vary` properly for `Accept`, `Accept-Language`, `Accept-Encoding`, and `Origin`.
3. Explain why missing `Vary`, `Vary: *`, or `Vary` on high-cardinality headers impacts correctness and hit rate.
4. Combine `Vary` with `Cache-Control`, `ETag`, `If-None-Match`, and `304 Not Modified`.
5. Avoid using shared caches for per-user responses merely by adding `Vary: Cookie` or `Vary: Authorization`.
6. Configure and test variants across browsers, reverse proxies, CDNs, and Java/Spring REST APIs.

## 2. Resource, Representation, and Representation Selectors

A **resource** is a concept identified by a URI, such as product `p-42`. A **representation** is the data/metadata a server sends to describe the resource's state at a point in time.

The following two responses can represent the same resource:

```http
GET /products/p-42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi-VN

HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi-VN
Vary: Accept, Accept-Language
Cache-Control: public, max-age=120

{"id":"p-42","name":"Bút máy"}
```

```http
GET /products/p-42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: en-US

HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: en-US
Vary: Accept, Accept-Language
Cache-Control: public, max-age=120

{"id":"p-42","name":"Fountain pen"}
```

The URI is identical, yet the byte sequences and languages differ. The response must tell caches **which request headers participated in selecting this representation**. Returning only `Cache-Control: public, max-age=120` without `Vary: Accept-Language` lets the cache treat the Vietnamese copy as valid for an English request.

### Four Concepts to Separate

| Concept | Function | Example |
|---|---|---|
| **Primary cache key** | Identifies target request to look up stored responses; normally based on HTTP method and target URI | `GET https://api.example.test/products/p-42` |
| **Variant / secondary matching** | Distinguishes responses sharing the primary key that were selected by different request headers | `Accept-Language: vi-VN` vs. `en-US` |
| **Freshness** | Indicates whether a stored response is new enough to use without asking origin | `Cache-Control: max-age=120`, `Age` |
| **Validation** | Checks whether an older response remains valid after expiry or upon client request | `ETag` / `If-None-Match`, `304` |

A response must be **eligible to store/reuse**, **match the variant**, and **be fresh or revalidated**. Having only one of these conditions is never enough.

## 3. How Does `Vary` Work?

HTTP `Vary` is a **response header** field listing the names of request headers the server used to select a representation. For example:

```http
Vary: Accept, Accept-Language, Accept-Encoding
```

Under the HTTP caching model (RFC 9111), caches use the listed fields to evaluate whether a stored response matches a new request. The cache compares relevant request header values against the **original request that produced the stored response**; caches may normalize/match according to each field's semantics where appropriate rather than blindly matching raw byte strings.

### Basic Processing Sequence

```mermaid
flowchart TD
    A["Client GET /products/p-42"] --> B["Cache looks up method + target URI"]
    B --> C{"Stored response with primary key?"}
    C -- "No" --> MISS["Forward request to origin"]
    C -- "Yes" --> D{"Vary request headers match?"}
    D -- "No" --> MISS
    D -- "Yes" --> E{"Reusable and still fresh?"}
    E -- "Yes" --> HIT["Return stored representation"]
    E -- "Needs revalidation" --> REVAL["Conditional request to origin"]
    E -- "Cannot be used" --> MISS
    REVAL --> F{"Origin returns 304?"}
    F -- "Yes" --> UPDATE["Update metadata and use stored body"]
    F -- "No" --> NEW["Receive new response and evaluate storage"]
    MISS --> NEW
```

Simplified diagram of cache hit/miss cases. Real rules also depend on method, status, response headers, freshness, stale controls, messages with `Authorization`, cache config, and other policies.

### Three Key Meanings

1. **`Vary` is not a list of response headers.** Names in `Vary` are **request headers** affecting response selection.
2. **`Vary` does not automatically generate multiple responses.** It supplies selection and reuse conditions; caches can store multiple variants or choose not to store per policy.
3. **`Vary` does not force every platform to build cache keys identically.** CDNs may have custom cache key configs and `Vary` support limits. Verify behavior at the actual cache tier.

## 4. What Does a Cache Key Typically Contain?

Conceptually:

```text
K0 = {HTTP method, target URI}

Stored response with Vary: H1, H2, ...
  => Reuse only when H1, H2, ... values on the new request
     match the original request per HTTP cache matching rules.
```

**Target URI** covers scheme, authority/host, path, and query string as the request identifies it. The following two URLs are generally not the same cache target:

```http
GET /products?category=pen&page=1
GET /products?category=pen&page=2
```

The `page` difference belongs to **URI/query**, not a field to add via `Vary`. Similarly, `/products/p-42` and `/products/p-43` already differ in path.

Reverse proxies/CDNs may customize query normalization, strip tracking parameters, or build cache keys from designated headers/cookies. **Normalize or strip a query parameter only when proven it does not affect the representation.** Mistakenly stripping `tenantId`, `currency`, `sort`, or `filter` from the key causes wrong content to be served.

### Classification Table of Variation Sources

| Varying Factor | Where Does It Live? | Typically Handled Via | Notes |
|---|---|---|---|
| Product ID | Path `/products/{id}` | Target URI | Does not need `Vary` |
| Filter/pagination | Query `?status=OPEN&cursor=...` | Target URI/query | Do not arbitrarily omit queries from key |
| JSON vs. XML | `Accept` header | `Vary: Accept` | Needs accurate `Content-Type` |
| Vietnamese vs. English | `Accept-Language` header | `Vary: Accept-Language` | Clear canonicalization/fallback |
| gzip vs. br/identity | `Accept-Encoding` header | `Vary: Accept-Encoding` | Needs matching `Content-Encoding` and validator |
| CORS header reflecting origin | `Origin` header | `Vary: Origin` when response changes by Origin | Does not mean response is safe for public caching |
| Custom pricing per customer | Identity/session, permissions, private data | `private` or `no-store` and cache scope design | **Never rely solely on `Vary: Cookie`** |
| Product state changing over time | Origin data | TTL, invalidation, validators | `Vary` does not solve stale data |

## 5. Missing `Vary`: Two Common Bugs

### 5.1. Serving the Wrong Language

1. Client A calls `GET /products/p-42` with `Accept-Language: vi-VN`.
2. Origin returns the Vietnamese product and `Cache-Control: public, max-age=600`, **forgetting `Vary`**.
3. CDN stores the response by URI.
4. Client B calls the same URI with `Accept-Language: en-US`.
5. CDN may immediately serve the fresh Vietnamese representation.

```mermaid
sequenceDiagram
    participant V as Client VI
    participant E as Client EN
    participant C as Shared cache
    participant O as Origin
    V->>C: GET /products/p-42, Accept-Language: vi
    C->>O: Cache miss
    O-->>C: 200, Vietnamese; missing Vary
    C-->>V: Bút máy
    E->>C: GET same URI, Accept-Language: en
    C-->>E: Cache hit: Bút máy (wrong variant)
```

Adding `Vary: Accept-Language` prevents HTTP-compliant caches from reusing the Vietnamese response for a non-matching English request. Still, verify the edge actually supports `Vary` in your configured setup.

### 5.2. Serving the Wrong Format

If the origin supports JSON and XML at the same URI without returning `Vary: Accept`:

```http
GET /products/p-42 HTTP/1.1
Accept: application/xml
```

A cache can return a stored `Content-Type: application/json` response from another request. The client XML parser fails or misreads it. This is a **content negotiation + cache** bug, not a client XML syntax error.

## 6. `Vary: Accept` for JSON, XML, and Versioned Media Types

When the server selects representations by `Accept`:

```http
GET /products/p-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
Cache-Control: public, max-age=180

{"id":"p-42","name":"Bút máy"}
```

For another client:

```http
GET /products/p-42 HTTP/1.1
Accept: application/xml

HTTP/1.1 200 OK
Content-Type: application/xml
Vary: Accept
Cache-Control: public, max-age=180

<product><id>p-42</id><name>Bút máy</name></product>
```

`Accept` can carry multiple media ranges and quality weights `q`:

```http
Accept: application/xml;q=0.5, application/json;q=0.9
```

The server may prefer JSON when other factors tie; clients/caches must follow contract and HTTP semantics rather than naively searching for the substring `json`. If no representation satisfies a strict negotiation request, the server can return **406 Not Acceptable**; this **differs from 415 Unsupported Media Type**, which concerns the uploaded request content.

### Versioned Media Types

If an API uses:

```http
Accept: application/vnd.example.product.v1+json
Accept: application/vnd.example.product.v2+json
```

JSON schemas can differ despite identical URIs. `Vary: Accept` separates representations by request header. When changing schema meaning, manage version contracts and cache lifetimes; `Vary` alone does not make v1 clients compatible with v2.

### Avoid Unnecessary Variants

If an endpoint produces **only one** JSON representation and ignores `Accept` when selecting data, do not automatically add `Vary: Accept` simply because clients send that header. Listing unnecessary headers hurts cache hit rates and complicates CDN behavior.

## 7. `Vary: Accept-Language` for Multiple Languages

One URI can return a language matching preference:

```http
GET /products/p-42 HTTP/1.1
Accept-Language: vi-VN,vi;q=0.9,en;q=0.6

HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi-VN
Vary: Accept-Language
Cache-Control: public, max-age=120

{"id":"p-42","name":"Bút máy"}
```

If a client omits `Accept-Language`, the server should apply and document a **default language**. `Content-Language` describes the actual language of the returned representation and does not have to echo the client's raw `Accept-Language` string verbatim.

### Cache Fragmentation

Two requests:

```http
Accept-Language: vi-VN,vi;q=0.9
Accept-Language: vi,en;q=0.5
```

may both yield the identical Vietnamese response. However, a default cache may encounter many distinct request header values. Having `Vary` evaluate all those differences can **reduce hit rate** when preference combinations proliferate. Never drop `Vary` just to increase hit rate while the origin still selects language from the header.

Controlled optimization strategies:

1. Support only a bounded set of languages, e.g., `vi` and `en`.
2. At a trusted routing layer, normalize the language preference into a finite selection key **before cache lookup**.
3. Ensure origin and cache **share the exact same language selection rule**; never let normalized names serve the wrong language when a client requests a more specific variant.
4. Or use explicit URIs such as `/vi/products/p-42`, `/en/products/p-42` if product architecture accepts variants in the URI.

Putting language in the path/query is a **different API design choice**: it moves part of the variant key into the target URI. Never alter published URL contracts solely for cache optimization.

## 8. `Vary: Accept-Encoding` for Compressed Content

The same semantic JSON representation can be transmitted in different **content codings**:

```http
GET /products/p-42 HTTP/1.1
Accept-Encoding: br, gzip

HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Vary: Accept-Encoding
```

A client supporting only gzip:

```http
GET /products/p-42 HTTP/1.1
Accept-Encoding: gzip

HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
```

Sending Brotli bytes to a client that handles only gzip/identity renders content unreadable. `Vary: Accept-Encoding` separates content encodings when responses vary by that request header. Many CDNs/reverse proxies handle compression specially—for example, storing one canonical form and compressing outbound traffic; verify actual headers and bodies at every hop.

**Do not confuse:**

- `Accept-Encoding`: which content codings the client accepts.
- `Content-Encoding`: which content coding the response representation uses.
- `Content-Type`: media type of the content, e.g., `application/json`.
- `Transfer-Encoding`: message framing/transport mechanism, distinct from content coding.

### Strong ETags and Compressed Variants

A **strong ETag** represents a validator for a representation and must reflect byte-level differences required for strong comparison. If a server/cache generates **two representations with different content codings**, avoid reusing the identical strong ETag across both gzip and identity as if their bytes were identical. A simple pattern:

```http
ETag: "product-p42-rev17-identity"

ETag: "product-p42-rev17-gzip"
```

These are **illustrative values**, not a mandatory naming format. Servers can also use a **weak ETag** under equivalence semantics where appropriate, though weak validators cannot replace strong validators for byte-range or strong-comparison operations. If a CDN compresses or decompresses automatically, inspect how it adjusts validators so it does not emit misleading signals.

## 9. `Vary: Origin` When CORS Varies by Caller Origin

If an API permits two specific web origins and returns `Access-Control-Allow-Origin` by **reflecting the approved origin**:

```http
GET /catalog HTTP/1.1
Origin: https://shop.example.test

HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://shop.example.test
Vary: Origin
Cache-Control: public, max-age=60
```

When a request arrives from `https://partner.example.test`, the server can return a different `Access-Control-Allow-Origin` value. If a cache fails to distinguish by `Origin`, it may return the previous origin's CORS header, causing browsers to block valid responses or misbehave.

**Remember:**

- `Vary: Origin` is necessary when **CORS responses/headers change based on request `Origin`**, even if the body stays identical.
- If a response genuinely uses static `Access-Control-Allow-Origin: *` for public resources without credentials, adding `Vary: Origin` **solely for CORS** is normally unnecessary.
- If cookies/credentials are used and responses carry personal data, **never use a public shared cache**; `Vary: Origin` does not partition by identity and cannot ensure privacy.
- For **OPTIONS preflight** responses, request headers `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers` can affect returned policies. If an HTTP cache layer stores such responses, handle all variants properly; browsers have a separate preflight cache with its own rules.

CORS is browser-enforced, not a substitute for authentication/authorization. Non-browser clients can still call endpoints; the server must check permissions independently.

## 10. Fields That Should Not Be Put into `Vary` Arbitrarily

| Request Header | Should Vary? | Reason |
|---|---|---|
| `Accept` | Yes, when origin picks media type by header | Distinguishes JSON/XML/versions |
| `Accept-Language` | Yes, when origin picks language by header | Preserves right content/labels |
| `Accept-Encoding` | Yes, when response content coding differs | Prevents sending wrong compressed bytes |
| `Origin` | Yes, when CORS responses/headers vary by Origin | Prevents returning prior origin's CORS policy |
| `User-Agent` | Only when strictly needed and weighed carefully | Huge value space, destroys hit rate; poor way to split mobile/desktop |
| `Cookie` | Do not use as primary defense for private data | High cardinality, sensitive cookies/sessions, depends on cache config |
| `Authorization` | Do not use to "legalize" shared caching of private data | Needs proper cache policy and authz to avoid leaks |
| `X-Request-Id` / `Traceparent` | Usually **no** | Almost every request differs, eliminating cache hits |
| `Date` | No, when referring to response timestamp | `Vary` lists request headers, not response metadata |

If a response varies based on a custom header like `X-Currency`, `Vary: X-Currency` may be needed **if that header genuinely selects the representation**. Restrict supported values and align CDN config. For currency, designing `?currency=VND` places the variant in the URI instead; pick one consistent pattern for the API.

### `Vary: *`

```http
Vary: *
```

The special value `*` states that representation selection depends on factors not expressible purely via individual request header names. Under HTTP caching rules, a stored response with `Vary: *` **cannot be used to satisfy subsequent requests under normal matching**. It does not mean "cache across all headers".

If the goal is preventing storage, use a directive such as `Cache-Control: no-store`; **never treat `Vary: *` as an equivalent privacy control**.

## 11. What Does `Cache-Control` Decide Differently from `Vary`?

`Vary` answers **"which response matches this request?"**. `Cache-Control` answers **"may it be stored, who may store it, how long is it fresh, and must it revalidate?"**

| Directive | Meaning to Know | Typical Use Case |
|---|---|---|
| `public` | Allows shared caches to store under normal cases, including some normally restricted cases | Public catalogs |
| `private` | Shared caches must not store full response; private caches may store if not otherwise forbidden | Per-user private content |
| `no-store` | Caches must not store request/response per corresponding HTTP rules | Sensitive or retention-restricted data |
| `no-cache` | May store, must not reuse without successful origin validation | Representations needing fresh verification |
| `max-age=120` | Freshness limit in seconds for caches per HTTP semantics | Moderately updated public data |
| `s-maxage=300` | Freshness for **shared caches**, with precedence rules | CDNs needing different TTL than browsers |
| `must-revalidate` | When stale, must not reuse without successful validation per directive semantics | Data where unauthorized stale reuse is disallowed |
| `stale-while-revalidate=30` | Permits serving stale within window while revalidating asynchronously if supported | Improves stability for public content |

Example:

```http
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Language
```

Browsers/private caches treat the representation as fresh for 60 seconds, while shared caches apply a 300-second bound when other conditions hold. Both cache types must still **match the language variant** before reuse.

### Do Not Confuse `no-cache` with `no-store`

`no-cache` **does not mean forbid storage**: caches can store it but must revalidate before reuse. `no-store` forbids cache storage under HTTP semantics. For highly sensitive data, also review application design, logs, browser history, and permissions rather than relying on a single cache header.

## 12. Personalized Responses: Risk of Data Leaks Through Shared Caches

Suppose an endpoint:

```http
GET /account/overview HTTP/1.1
Cookie: session=...
```

returns name, balance, and recent transactions. Two users call the **exact same URI**; responses differ by session. Configuring a CDN to publicly cache by URI creates a severe vulnerability.

Conservative approach:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"displayName":"Người dùng A","balanceMinorUnits":125000}
```

**Never assume adding `Vary: Cookie` or `Vary: Authorization` suffices.** Those headers take many values; many CDNs do not include cookies/auth in cache keys by default as expected. Furthermore, shared-cache reuse for requests carrying `Authorization` faces dedicated HTTP caching restrictions; adding `Vary` alone neither relaxes nor replaces them.

### Recommended Policies by Data Type

| Data | Policy Suggestion | Use Shared CDN Cache? |
|---|---|---|
| Product catalog prices and descriptions **public, identical for everyone** | `public` + TTL + `Vary` per selection factors | Yes, if policy and config are sound |
| Localized promotional content, no user data | `public` + `Vary: Accept-Language` | Possible |
| Cart, profile, personal orders | `private` or `no-store` per sensitivity | Avoid shared caching |
| Member-specific pricing, credit limits | `private, no-store` or private cache with strict isolation | Never use public shared caching |
| Public search results varying only by query | Query sits in URI, short TTL if needed | Possible |
| Search results restricted by role/tenant | Prefer private policy or proven key/isolation | Not public by default |

**Never test cache keys containing session tokens in production assuming safety** without fully verifying header handling, CDNs, proxies, and all purge/invalidation scenarios.

### Common Bad Example

```http
Cache-Control: public, max-age=600
Vary: Cookie
```

On an account response, this config can cause caches to accumulate huge per-cookie variants, leak data upon key misconfigurations, and drive up cost. The goal is not "more variants", but **preventing out-of-scope storage/reuse**.

## 13. `ETag` and `304 Not Modified` in Multi-Variant Systems

When a cache holds a stale stored response, the client/cache can send a **conditional request** with the appropriate validator:

```http
GET /products/p-42 HTTP/1.1
Accept-Language: vi-VN
Accept: application/json
If-None-Match: "p42-vi-json-rev7"
```

If the selected Vietnamese/JSON representation has not changed, the origin can return:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-vi-json-rev7"
Cache-Control: public, max-age=120
Vary: Accept, Accept-Language
```

`304` **has no response body**. It lets the cache update metadata and reuse the matching stored representation per caching rules. If the cache holds only the English copy while the request wants Vietnamese, you cannot use `304` or the English validator to claim the Vietnamese data matches.

### Validators per Representation

If Vietnamese and English differ in content:

```http
ETag: "p42-vi-json-rev7"
ETag: "p42-en-json-rev7"
```

Ensure strong ETags accurately reflect the selected representation. If payloads change by `Accept`, `Accept-Language`, or `Accept-Encoding`, your validator scheme must cover those variants. An ETag is opaque to clients: **language names are not required inside the ETag string**, only accurate validator logic.

### Why Must 304 Still Keep `Vary` Consistent?

In a `304` response, caching metadata—including `Vary` when applicable—must remain consistent with the validated representation. If the server emits `Vary: Accept-Language` on 200 yet omits it on 304, caches or integration layers may mishandle metadata or lose consistent behavior. Test **both 200 and 304 paths** for every variant.

`If-None-Match` validates the currently selected representation; it is not an independent cache key replacing `Vary`. Clients need not guess another language's ETag when querying the origin.

## 14. `Age`, Freshness Lifetime, and When to Revalidate

Suppose the origin returns:

```http
HTTP/1.1 200 OK
Date: Wed, 18 Nov 2026 11:00:00 GMT
Cache-Control: public, max-age=300
Vary: Accept-Language
```

When a cache later serves the response, it may add:

```http
Age: 120
```

A simple estimate is roughly `300 - 120 = 180` seconds of freshness left, all else equal. In reality, HTTP calculates **current age** and freshness from send/receive timestamps, Date, Age, resident time, and directives; never treat `Age` as the entire algorithm.

Once a response expires:

- Caches can **revalidate** with `If-None-Match` or `If-Modified-Since` when appropriate validators exist.
- Origin returns `304` if the representation still matches; cache retains old body and updates metadata.
- Origin returns `200` with a new representation if changed or unable to validate via 304.
- Serve stale only when HTTP/cache policies allow, such as directives with stale semantics not barred by stricter constraints.

Key point: before evaluating freshness, the cache must **select the right variant per `Vary`**. A fresh Vietnamese response cannot substitute for a stale English response merely because they share a URI.

## 15. Real Systems: Browser, Reverse Proxy, CDN, and Origin

A GET request can pass through multiple tiers:

```mermaid
flowchart LR
    B["Browser cache"] --> E["CDN edge cache"]
    E --> R["Reverse proxy / gateway cache"]
    R --> O["Origin REST API"]
    O --> DB[("Database")]
```

Each tier has its own implementation and configuration options. `Vary` is HTTP semantics, yet real-world CDNs may apply custom cache keys, ignore certain headers, or handle compression variants themselves. Thus, inspecting only origin responses cannot prove whole-system caching correctness.

### Per-Hop Checklist

| Layer | What to Verify |
|---|---|
| Browser | Does DevTools show memory/disk cache or network; are language/Accept headers sent as expected? |
| CDN | Does cache policy honor intended `Vary`, which headers are in the cache key, are there whitelist limits? |
| Reverse proxy | Does it normalize/strip `Accept-Language`, `Accept-Encoding`, or `Vary`? Does it unintentionally cache by Cookie/Authorization? |
| Application | Does it emit `Vary` on all 200/304 variants, with accurate `Content-Language` and `Content-Type`? |
| CDN compression | Does it adjust `Content-Encoding`, `Content-Length`, ETag, and related headers when transforming bodies? |
| Security | Are private-data responses ever marked `public` or routed through shared caches? |

### Do Not Confuse Custom Cache Keys with `Vary`

Some CDNs allow configuring:

```text
CDN custom cache key =
  scheme + host + path + query(normalized)
  + normalizedLanguage
  + compressionVariant
```

This is **application/platform configuration**, not HTTP `Vary` syntax. To collapse `Accept-Language` into two values `vi`/`en`, the normalization layer and origin must agree. If CDN config includes only `Accept-Encoding` in the key and **omits** language, the origin emitting `Vary: Accept-Language` may be **insufficient on a CDN that ignores that header**; test and fix actual configuration.

**Operational rule:** cache keys are part of both the performance *and* security contract. Changing key configs can also affect existing cached responses, requiring rollout, purge, and testing plans.

## 16. Java/Spring: Generating Localized Representations and Returning `Vary`

Suppose the Product API returns JSON with public descriptions localized by language. A simple controller:

```java
// Java 17+, Spring MVC 6+; imports and services abbreviated.
record ProductView(String id, String name, String description) {}

@RestController
@RequestMapping("/products")
class ProductController {
    private final ProductService products;
    private final LanguagePolicy languagePolicy;

    ProductController(ProductService products,
                      LanguagePolicy languagePolicy) {
        this.products = products;
        this.languagePolicy = languagePolicy;
    }

    @GetMapping(path = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<ProductView> get(
            @PathVariable String id,
            @RequestHeader(value = HttpHeaders.ACCEPT_LANGUAGE,
                           required = false) String acceptLanguage) {
        Locale chosen = languagePolicy.chooseSupportedLocale(acceptLanguage);
        ProductView representation = products.toPublicView(id, chosen);

        // Models validator for the selected localized representation.
        // Production must ensure strong ETags reflect actual bytes, even if
        // downstream layers alter content coding.
        String etag = products.strongEtagFor(id, chosen);

        return ResponseEntity.ok()
            .header(HttpHeaders.CONTENT_LANGUAGE, chosen.toLanguageTag())
            .varyBy(HttpHeaders.ACCEPT_LANGUAGE)
            .cacheControl(CacheControl.maxAge(Duration.ofSeconds(120))
                                      .cachePublic())
            .eTag(etag)
            .body(representation);
    }
}
```

This is a **design pattern**, not a standalone runnable application. `ProductService` and `LanguagePolicy` are project-defined. Important notes:

1. `chooseSupportedLocale` must handle missing headers, quality weights, unsupported languages, and fallbacks; never feed raw header strings directly as a locale.
2. `varyBy(HttpHeaders.ACCEPT_LANGUAGE)` makes language dependency clear. If the same URL also supports XML selected via `Accept`, emit `Vary: Accept` across all handlers as well.
3. If a gzip/Brotli layer after the controller adds `Content-Encoding`, that layer must ensure `Vary: Accept-Encoding` and compatible ETags.
4. `strongEtagFor` assumes reflection of the **actual final representation**. With differing byte serialization and compression, validators often need computation over final bytes or synchronized management at the transforming layer. Concatenating version alone while ignoring language/schema/compression may violate strong validator rules.
5. Never attach `public` if responses include account-specific pricing, permissions, or personal data.

### Private APIs: Different Policy from the Start

```java
@GetMapping(path = "/me/orders", produces = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<List<OrderDto>> myOrders(Authentication authentication) {
    List<OrderDto> result = orderService.findForUser(authentication);
    return ResponseEntity.ok()
        .cacheControl(CacheControl.noStore())
        .body(result);
}
```

This private snippet illustrates **disallowing HTTP cache storage** instead of hoping `Vary: Authorization` protects data. The endpoint must still authenticate and authorize; `no-store` does not replace security controls.

## 17. When Is `Vary: Accept` Needed in Spring?

Spring MVC can route handlers/converters based on `produces` and `Accept`. For example:

```java
@GetMapping(path = "/reports/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<ReportJsonView> json(@PathVariable String id) {
    return ResponseEntity.ok()
        .varyBy(HttpHeaders.ACCEPT)
        .cacheControl(CacheControl.maxAge(Duration.ofMinutes(2))
                                  .cachePublic())
        .body(reports.toJsonView(id));
}

@GetMapping(path = "/reports/{id}", produces = MediaType.APPLICATION_XML_VALUE)
ResponseEntity<String> xml(@PathVariable String id) {
    String xml = reports.toXml(id);
    return ResponseEntity.ok()
        .contentType(MediaType.APPLICATION_XML)
        .varyBy(HttpHeaders.ACCEPT)
        .cacheControl(CacheControl.maxAge(Duration.ofMinutes(2))
                                  .cachePublic())
        .body(xml);
}
```

This outlines two handlers and a hypothetical service. Crucially, **both responses** emit `Vary: Accept`, not just the JSON branch. Whether a client sends `Accept: application/xml` or `application/json` must select the proper response before caching.

If frameworks, filters, or CDNs also append `Vary`, inspect final output to prevent duplicates or accidental overwrites:

```http
Vary: Accept
Vary: Accept-Encoding
```

HTTP allows a field list across multiple header lines per header combination rules, though for operational clarity teams usually check the **final set of request header names** and avoid duplicates or erratic ordering. Never parse `Vary` in tests via a single exact string equality check.

## 18. Real Testing: Comparing Cache Variants

Testing that controllers return `Vary` is step one; also test **real cache behavior**. Use a staging environment with production-like CDN/reverse-proxy settings and send multiple requests to the same URI with different headers.

### Test Matrix

| Case | Request 1 | Request 2 | What Must Be Proven |
|---|---|---|---|
| Language | `Accept-Language: vi` | `Accept-Language: en` | Does not serve wrong body/Content-Language |
| Media type | `Accept: application/json` | `Accept: application/xml` | Does not swap JSON/XML |
| Content coding | `Accept-Encoding: gzip` | `Accept-Encoding: identity` | Does not send body with wrong compression |
| CORS origin | `Origin: https://shop.example.test` | `Origin: https://partner.example.test` | Does not serve prior origin's CORS header |
| Same variant | vi → vi | vi → vi | Can cache hit if response is storable and fresh |
| Revalidation | vi + old ETag | vi + `If-None-Match` | 304 for matching variant; accurate `Vary` metadata |
| Cross-user | User A calls `/me/orders` | User B calls same URL | Never leaks A's body through cache |
| Cookie | Two different sessions | Two different sessions | Private endpoints bypass shared cache |
| Query filter | `?status=OPEN` | `?status=CLOSED` | Key does not drop meaningful query |
| Vary wildcard | Response `Vary: *` | Identical follow-up request | Stored response not reused via normal matching |
| Language fallback | `Accept-Language: xx` | `Accept-Language` omitted | Content-Language/fallback matches contract |

### Illustrative cURL Commands

```bash
curl -si 'https://api.example.test/products/p-42' \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi-VN'

curl -si 'https://api.example.test/products/p-42' \
  -H 'Accept: application/json' \
  -H 'Accept-Language: en-US'

curl -si 'https://api.example.test/products/p-42' \
  -H 'Accept: application/xml'

curl -si 'https://api.example.test/products/p-42' \
  -H 'Accept-Encoding: gzip' --compressed
```

`--compressed` instructs cURL to negotiate and decode supported content codings; the last command also sets the header explicitly for illustration. When **comparing raw bytes** of gzip/br, inspect `Content-Encoding` and wire bytes directly with appropriate tools rather than reading decompressed output alone.

Observe `Content-Type`, `Content-Language`, `Content-Encoding`, `Vary`, `Cache-Control`, `Age`, `ETag`, and CDN cache status headers if exposed (names vary by provider). **Seeing `Age` does not prove the cache key is right**; send alternating variants and verify body content.

### MockMvc Controller Test

```java
// JUnit/MockMvc example; product fixtures and security provided by test.
@Test
void productVariesByLanguageAndKeepsStableMediaType() throws Exception {
    mockMvc.perform(get("/products/p-42")
            .header(HttpHeaders.ACCEPT_LANGUAGE, "vi-VN")
            .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andExpect(header().string(HttpHeaders.CONTENT_LANGUAGE, "vi-VN"))
        .andExpect(header().string(HttpHeaders.VARY,
                                  containsString("Accept-Language")))
        .andExpect(jsonPath("$.name").value("Bút máy"));

    mockMvc.perform(get("/products/p-42")
            .header(HttpHeaders.ACCEPT_LANGUAGE, "en-US")
            .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andExpect(header().string(HttpHeaders.CONTENT_LANGUAGE, "en-US"))
        .andExpect(jsonPath("$.name").value("Fountain pen"));
}
```

This test checks the **origin response** and does not prove the CDN looks up two separate cache keys. Add integration tests passing through a real proxy/cache, verifying miss/hit and negatively asserting response A never appears on request B.

### Testing 304 and ETag

1. GET Vietnamese variant, save ETag and body.
2. GET **same variant** with `If-None-Match`; if unchanged, expect 304 with accurate `Vary` metadata.
3. GET English variant with Vietnamese ETag: server must check against the **selected English representation**, never returning a false 304 merely for sharing product ID/revision.
4. Test after renaming the product: modified variant must never return 304 for old validators.

With strong ETags, verify carefully when proxies compress or transform bodies automatically.

## 19. Monitoring Cache Hit Rate Without Compromising Correctness

Useful metrics:

- **Cache hit/miss/pass/bypass** per route and policy, distinguishing browser/CDN/origin where available.
- **Hit rate per normalized variant** like language `vi`/`en`, media type, content coding; avoid raw high-cardinality `Accept-Language` strings as labels.
- **Origin request rate**, bandwidth, p50/p95/p99 latency, response size, and egress.
- **304 rate**, validation rate, `Age` distribution, and invalidation/purge events.
- **Error rate**, mismatched `Content-Type`, mismatched `Content-Language`, CORS errors, decompression failures.
- **Safety:** signals of shared caches serving personalized responses, auth mix-ups, tenant leaks. Never record tokens/cookies as metric labels.

A 99% hit rate **is meaningless** if the cache serves the wrong language or account info. Correctness and permission isolation precede hit-rate optimization.

### Controlling Variant Fragmentation

```text
2 languages × 2 media types × 3 content codings
= up to 12 representation combinations in a simple model
```

This is a theoretical combination ceiling, not a guaranteed stored object count: each cache tier may normalize, transform, omit, or skip storing some combinations. Adding `User-Agent` with thousands of values or per-session `Cookie` causes group counts to explode, tanking hit rates and inflating memory/costs. Keep only business-valuable variants, normalize safely, and omit needless ones.

## 20. Documenting Cache Behavior in OpenAPI

OpenAPI can describe relevant request/response headers, yet **cannot verify CDN cache keys automatically**. Abbreviated example:

```yaml
openapi: 3.0.3
info:
  title: Product Catalog API
  version: 1.0.0
paths:
  /products/{id}:
    get:
      summary: Return public product by language and media type
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string }
        - name: Accept-Language
          in: header
          required: false
          description: Preferred language; supports vi-VN and en-US with fallback
          schema: { type: string }
      responses:
        '200':
          description: Product representation
          headers:
            Vary:
              description: >
                Includes Accept-Language and Accept when server picks
                media type from Accept; Accept-Encoding handled by
                compression tier when compressed variants exist.
              schema: { type: string }
            Cache-Control:
              schema: { type: string }
            Content-Language:
              schema: { type: string }
            ETag:
              schema: { type: string }
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Product'
            application/xml:
              schema:
                type: string
                description: XML representation per API contract
        '304':
          description: Stored representation still valid; no body returned
        '406':
          description: No acceptable response media type available
components:
  schemas:
    Product:
      type: object
      required: [id, name]
      properties:
        id: { type: string }
        name: { type: string }
        description: { type: string }
```

This is a descriptive template omitting complete XML schemas, content negotiation mechanics, and security. In OpenAPI 3.0, avoid modeling multiple versions of the same-named header via separate parameters; explain selection rules in `description` with examples. Crucially, clients must know **responses change when request headers change**, while integration tests confirm it.

## 21. Comprehensive Practice: Multilingual Catalog Through CDN

You own `GET /catalog/items/{id}` on an e-commerce site. The API:

1. Returns `application/json` or `application/xml` per `Accept`.
2. Returns product name/description in `vi-VN` or `en-US` per `Accept-Language`.
3. Can return gzip, br, or identity per `Accept-Encoding` depending on client and edge support.
4. Returns `Access-Control-Allow-Origin` from an allowed origin list when `Origin` is present.
5. Catalog data is public; a separate `GET /me/prices` returns account-specific prices and must never enter shared caches.
6. Catalog can change every few minutes; CDN is allowed short-term caching and revalidation.

### Task A — Design Response Headers

Write 200 responses for Vietnamese JSON, English XML, and gzip JSON. Explain:

| Field | Purpose |
|---|---|
| `Content-Type` | Media type of actual body |
| `Content-Language` | Language of actual representation |
| `Content-Encoding` | Actual content coding, if any |
| `Vary` | Request headers influencing representation selection |
| `Cache-Control` | Cacheability and freshness |
| `ETag` | Representation validator |

Ensure `Vary: Accept, Accept-Language` at the origin if both select content; add `Accept-Encoding` at the compression tier if applicable. If CORS policy reflects allowed origins, explain why `Vary: Origin` is needed. Not every response always needs every header: match actual behavior.

### Task B — Build the Cache Variant Matrix

With 2 languages, 2 media types, and 3 content codings, calculate theoretical combinations. Then analyze:

- Which variants can collapse into one stored representation if the edge compresses dynamically?
- Which request values should be normalized to prevent excessive cache entries while preserving semantics?
- If `Vary: User-Agent` is added, what happens to hit rate?
- Why can session `Cookie` never serve as the primary mechanism for caching personalized prices?

### Task C — Spot the Misconfiguration

A CDN currently includes only URI and `Accept-Encoding` in its cache key. Origin sends:

```http
Cache-Control: public, max-age=600
Vary: Accept, Accept-Language, Accept-Encoding
```

State precisely **what to check on the CDN**. If it lacks full `Vary` support, adjust cache policy/keys or routing; never claim origin response headers alone fix every platform.

### Task D — ETag and Revalidation

Suppose Vietnamese JSON has strong ETag `"p42-vi-json-r7"`; English JSON has `"p42-en-json-r7"`.

1. Write the Vietnamese conditional GET and matching 304 response.
2. Send an English request carrying the Vietnamese ETag; explain why the server must compare against the **selected English representation** rather than returning 304 for matching resource ID.
3. If a proxy layer converts identity to gzip, state the requirement on strong validators.
4. Explain why `304` does not replace `Vary`.

### Task E — Protect Private Data

Design the `GET /me/prices` response for authenticated users. Explain why private policy or `no-store` should be used, authorization enforced, and shared caching bypassed. Write a negative test: user B **never** sees A's pricing body or identifiers even on the same URI.

### Task F — Multi-Tier Testing

Write at least eight tests: vi→en, JSON→XML, gzip→identity, Origin A→B, same-variant cache hit, conditional GET/304, different query filters, user A→B. Inspect HTTP status, body, `Content-*`, `Vary`, `Cache-Control`, origin responses, and CDN outcomes.

### Grading Rubric (100 Points)

| Topic | Points |
|---|---:|
| Distinguishing resource, representation, Vary, and cache key | 20 |
| Selecting right headers and variants (Accept/Language/Encoding/Origin) | 20 |
| Analyzing freshness, ETag, 304, and validators | 15 |
| Safe design for accounts and sensitive data | 20 |
| Java/Spring, OpenAPI, and testing through CDN | 15 |
| Performance, cost, and operational trade-offs | 10 |

## 22. Common Mistakes

1. **Caching by URL alone when origin selects language via request header:** risks returning wrong language.
2. **Forgetting `Vary: Accept` when returning XML and JSON from one URI:** client receives wrong media type.
3. **Putting response `Content-Type` into `Vary` instead of request `Accept`:** confuses selection inputs with output metadata.
4. **Ignoring `Accept-Encoding` when serving gzip/br:** clients fail to decode.
5. **Using the same strong ETag for compressed and uncompressed bytes:** validator fails to distinguish distinct representations.
6. **Testing only 200 responses, forgetting 304:** cache metadata and validators diverge.
7. **Assuming `Vary` makes a response cacheable:** still need `Cache-Control`, status, and storage checks.
8. **Assuming `Vary: Cookie` sufficiently protects user responses:** error-prone and fragments caches.
9. **Failing to check real CDN behavior:** many platforms enforce custom cache key rules.
10. **Adding `User-Agent` or request IDs to `Vary` unnecessarily:** severely degrades hit rates.
11. **Using `Vary: *` thinking it means "cache all combinations":** actually blocks reuse matching.
12. **Stripping content-affecting query parameters from cache keys:** serves wrong pages, filters, or tenant data.
13. **Reflecting `Origin` while forgetting `Vary: Origin`:** caches may reuse the wrong CORS header.
14. **Treating `Age` as the entire freshness algorithm:** overlooks Date, TTL, and other semantics.
15. **Measuring hit rate without checking permissions and content:** optimizes performance on a broken cache.

## 23. Self-Check Questions

1. Why might two GETs to the same URI require two distinct cache entries?
2. Does `Vary` live in requests or responses? Does it list request header names or response header names?
3. What does `Cache-Control: max-age=120` solve that `Vary: Accept-Language` does not?
4. When is `Vary: Accept` needed, and when does adding it only hurt efficiency?
5. If a browser sends `Accept-Language: vi-VN,vi;q=0.9`, how should the server set `Content-Language`?
6. Why are `Accept-Encoding` and `Content-Encoding` not the same?
7. If an API picks bodies by `Origin` or reflects CORS policies per origin, what must be considered for `Vary`?
8. Does `Vary: *` mean caches must store every request header?
9. Why does adding `Vary: Authorization` alone not guarantee safe shared caching for account responses?
10. What is the difference between `Cache-Control: no-cache` and `no-store`?
11. If a Vietnamese response is stale and has an ETag, how does the `If-None-Match`/`304` flow work?
12. Can the same strong ETag be used for Vietnamese JSON and English XML? Why or why not?
13. Why do `GET /products?category=A` and `GET /products?category=B` generally not need `Vary` to tell them apart?
14. If a CDN keys only by URI and `Accept-Encoding`, what must be checked when the origin emits `Vary: Accept-Language`?
15. When many `Accept-Language` values map to Vietnamese, how can you optimize cache hits while preserving accurate semantics?
16. Which test proves a browser/CDN does not serve an English response to a Vietnamese request?
17. Why must 304 responses preserve appropriate `Vary` metadata?
18. For a public catalog vs. a personal profile, how would your cache policies differ?

**Key takeaway:** `Vary` helps caches pick the right **representation** when one URI can yield different outputs by request headers; primary cache keys, matching conditions, cacheability, freshness, and validation are separate layers of responsibility. Use `Vary` properly for request headers that genuinely participate in selecting content or metadata, bound variant proliferation, protect private data with cache policies and authorization, and always test **through the real cache tier** rather than inspecting origin responses alone.
