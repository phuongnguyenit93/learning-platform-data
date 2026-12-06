# Cache Keys: Method, Target URI, and Selected Dimensions

Two users both call `GET /catalog`. The first requests Vietnamese, and the second requests English. If the server returns two different payloads yet the CDN keys solely by the path `/catalog`, the second user may receive the Vietnamese version by mistake. A more dangerous case: two users call `GET /account`, the server generates JSON per login session, yet a shared cache uses a single `/account` key. The cache can then serve User A's data to User B.

**The problem does not always lie in TTL or whether the cache stored properly. It can lie in the key used to *select* a stored response.**

In HTTP caching, the **cache key** represents the information used to look up and distinguish stored responses. Under the protocol model, the *primary cache key* is tied to **request method and target URI**; when a response declares `Vary`, **selected request header fields** also participate in distinguishing representations. A CDN can have custom cache keys and separate partitions, yet every optimization must preserve request semantics and security boundaries.

This lesson belongs to the **Caching** chapter, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. When studying the HTTP request–response journey, we read URL, method, headers, status, content, redirects, content negotiation, HTTP/1.1–HTTP/3, and connections together. This lesson dives into **“Cache keys: method, target URI, and selected dimensions”**: which key finds a response, when `Vary` adds selection dimensions, which normalization optimizations can corrupt data, and how to verify on a real system.

## 1. Objectives and conceptual model

After studying, you can:

1. State the **primary key** of an HTTP cache under the method + target URI model, and **secondary selection** driven by `Vary`.
2. Explain why **scheme, authority/host, port, path, and query** can all matter; URL fragments never reach the origin over HTTP.
3. Distinguish **storing a response** from **selecting the right stored response** and **deciding whether it may be reused**.
4. Analyze `Vary: Accept-Language`, `Vary: Accept-Encoding`, `Vary: Accept`, and `Vary: *`, along with content negotiation effects.
5. Evaluate custom cache keys: query parameter filtering/sorting, header allowlists, cookie/tenant partitions, path normalization, redirects, and cache poisoning.
6. Distinguish **beneficial hit-ratio improvement** from **improperly merging non-equivalent requests**.
7. Practice comparing response headers and ETag/conditional GETs with `curl` and a Java HTTP server simulating variants.
8. Use a checklist to investigate cache MISSes, wrong language/encoding, cross-user leaks, and unreduced origin load.

### 1.1. What is a cache key?

An HTTP response cache seeking to reuse content must answer three questions in order:

| Decision | Question | Key factors |
| --- | --- | --- |
| **Store eligibility** | Is this cache allowed to store the new response? | Method, status, `Cache-Control`, shared/private scope, `Authorization` |
| **Stored response selection** | Which entry/variant matches the new request? | Method, target URI, `Vary`, cache partition, and applicable policy |
| **Reuse eligibility** | May the located entry be used to satisfy the request right now? | Freshness, `Age`, `no-cache`, request directives, `ETag`/`304` validation, access control |

**Having a matching cache key is not enough to return a response.** A stored response may be stale or require validation; conversely, an entry that is still fresh yet has the **wrong key/variant** must not be used for a new request.

### 1.2. Primary key and secondary matching model

```mermaid
flowchart TD
    A["New request"] --> B["Determine method + target URI"]
    B --> C{"Candidate stored response exists?"}
    C -- "No" --> MISS["MISS: call upstream"]
    C -- "Yes" --> D["Match headers specified by Vary"]
    D --> E{"Matching variant exists?"}
    E -- "No" --> MISS
    E -- "Yes" --> F{"Reusable per freshness/directives?"}
    F -- "Fresh, valid" --> HIT["Cache HIT: return stored representation"]
    F -- "Needs validation" --> V["Conditional request / upstream handling"]
    V --> G{"Upstream response"}
    G -- "Valid 304" --> H["Keep old body + update metadata"]
    G -- "200/other" --> I["Evaluate storing new response"]
```

Example with the same URI:

```text
Primary candidate:
  method = GET
  target URI = https://api.example.com/catalog

Stored variants:
  Accept-Language: vi → Vietnamese
  Accept-Language: en → English

Reuse condition:
  right variant + fresh enough or properly revalidated
```

`Vary` does not necessarily cause every product's cache to construct an identical composite string key. It defines **stored response selection semantics**: if a field appears in the stored response's `Vary`, the new request must match according to rules before reuse.

### 1.3. Why should a key not be equated with “just any hash”?

Implementations can hash method/URL/header dimensions for efficient lookup. Yet **a hash value is merely an internal storage mechanism**. What determines correctness are:

- Which **inputs** are used to distinguish resources/representations?
- Which **inputs** are normalized or discarded?
- Whether an entry may be **reused across users/tenants**?
- Whether `Vary` and other HTTP caching constraints are respected?
- Whether a collision or flawed key normalization could return the **wrong body/status** to another request?

Do not call `ETag` a cache key. `ETag` is typically a **validator of a selected representation**, used in revalidation, not a replacement for method, URI, or `Vary` dimensions.

## 2. Primary cache key: method + target URI

### 2.1. Target URI is more than path

Under HTTP semantics, the **target URI** identifies the resource targeted by the request. An absolute URI can be visualized as:

```text
scheme://authority/path?query#fragment
  |        |       |    |      |
 https   host:port path query   fragment
```

In an HTTP request target, the `#fragment` **is not sent to the origin as part of the requested target URI**. By contrast, scheme, authority (host and port when present), path, and query can all affect the resource and representation.

| Component | Example | Why does it matter to caching? |
| --- | --- | --- |
| Scheme | `http` / `https` | Two URIs are not automatically the same resource; HTTPS also carries a trust boundary |
| Host/authority | `api.example.com` / `other.example.com` | Virtual hosts/tenants can return different content |
| Port | `443` / `8443` | Can locate a different origin/service |
| Path | `/catalog` / `/offers` | Typically selects a different resource/route |
| Query | `?page=1` / `?page=2` | Can alter filtering, sorting, identity, or signatures |
| Fragment | `#reviews` | Usually client navigation only; does not enter HTTP request target |

Example:

```http
GET /catalog?page=1 HTTP/1.1
Host: api.example.com

```

Must not be arbitrarily reused for:

```http
GET /catalog?page=2 HTTP/1.1
Host: api.example.com

```

because the application can return two different pages of data. **“Same path” does not mean “same target URI.”**

### 2.2. HTTP/1.1 and HTTP/2/HTTP/3 represent targets differently

In HTTP/1.1 origin-form, the request line usually carries path/query and `Host` supplies authority:

```http
GET /v1/products?sort=price HTTP/1.1
Host: shop.example.com

```

In HTTP/2 and HTTP/3, **pseudo-header fields** express those components as:

```text
:method: GET
:scheme: https
:authority: shop.example.com
:path: /v1/products?sort=price
```

Never take `:path` alone as a global key ignoring authority. Two hosts pointing to the same IP/CDN edge can still be two separate origins. Likewise, `:scheme`/`:authority` are wire-representation fields, **not ordinary HTTP headers an application can swap arbitrarily**.

HTTP/2 HPACK and HTTP/3 QPACK compress **header blocks** on the wire; they do not alter the semantics of target URI or HTTP cache keys.

### 2.3. Different methods must not be merged arbitrarily

`GET /orders/42` requests retrieval; `DELETE /orders/42` requests deletion per semantics. A cache looking only at URI and returning an old GET `200` to “satisfy” DELETE would **fail to execute the mutation**.

| Request method | Role in caching |
| --- | --- |
| **GET** | Most common retrieval and cached response reuse case |
| **HEAD** | Can use/evaluate cached metadata conditionally; response has no content |
| **POST** | Has HTTP caching conditions yet is not default-cacheable like GET; never use a GET response to fake a POST |
| **PUT/DELETE** | Unsafe methods; cache must apply invalidation and never return a GET body in place of a mutation |
| **PATCH** | Update semantics; cacheability does not exist merely because `200` is returned |
| **OPTIONS** | Own semantics; do not treat like GET to select representations |

Some HTTP caching implementations optimize GET/HEAD handling per rules, yet **must never drop method distinction unconditionally**.

### 2.4. Distinguishing key from request body

A common question: “Same `POST /search` with different query bodies—does the cache key automatically include the body?”

**Never assume a standard HTTP cache automatically uses a JSON request body as a primary key.** Primary lookup uses method and target URI; caching of POST has specific rules and requires explicit design. If using specialized caching for POST responses, a system may build a custom key from a canonicalized request body hash **within a controlled implementation**, yet that sits outside standard GET cache lookup. Never reuse a POST response from body A for body B just because the URL matches.

**If search filters need HTTP caching**, a GET API with well-defined query parameters can ensure matching more easily—though URL length, sensitive data in queries, semantics, and API policy must still be weighed.

## 3. Query string is part of resource identity

### 3.1. Queries affecting content must be in key distinction

Example:

```text
GET /products?category=phone&page=1
GET /products?category=phone&page=2
GET /products?category=laptop&page=1
GET /products?category=phone&page=1&sort=price
```

If the server uses those parameters to select data, **collapsing everything under `/products` returns wrong results**, even if hit ratio appears to climb.

### 3.2. Can tracking parameters be stripped from a custom key?

Sometimes a CDN allows stripping `utm_source`, `utm_campaign`, or analytics-only parameters from the **cache key**, letting multiple URL variants share one stored body.

This is **safe only when**:

1. The origin genuinely **never alters the representation** based on the stripped parameter.
2. The parameter does not affect authorization, locale, experiment assignment, redirects, rate-limiting logic, or signed URLs.
3. Query normalization/forwarding between CDN and origin is consistent; forwarded requests still cannot produce differing content variants.
4. Tests cover odd values, missing/repeated parameters, encoding, and ordering.
5. Cache policy is applied per endpoint, not via a global query-stripping rule.

**Do not rely on a guessed “tracking parameter” list** when a parameter actually affects response content or access rights.

### 3.3. Parameter ordering, repetition, and encoding

These URIs look “nearly identical” yet **can** be interpreted differently by an application:

```text
/search?tag=a&tag=b
/search?tag=b&tag=a
/search?tag=a
/search?tag=a&tag=a
/search?q=a+b
/search?q=a%20b
/search?q=%2F
/search?q=/
```

Some frameworks treat `tag` order as significant; some keep the first or last duplicate value; `+` and `%20` can be parsed differently depending on context. Percent-encoding, Unicode normalization, and case sensitivity also have their own edge cases.

**Do not sort, deduplicate, lowercase, or decode queries arbitrarily before building a cache key** unless the application contract confirms that normalized variants yield **the exact same representation** and access rights.

### 3.4. Signed URLs and tokens in query

A URL such as:

```text
/download?id=42&expires=...&signature=...
```

can contain parameters governing **read permission or expiration**. A CDN stripping `signature`/`expires` from the key carelessly can share the resource across non-equivalent requests.

Design requirements:

- Verify signatures/permissions before caching or before each reuse per contract.
- Restrict shared content scope and ensure TTL never exceeds access-permission constraints.
- Never log raw sensitive tokens/signed URLs verbatim into logs, dashboards, or learning materials.
- Maintain clear revocation/invalidation if permissions can be revoked.

**A custom key can be performant yet insecure.** Outcomes must be judged on both dimensions.

## 4. `Vary`: selection dimensions of the secondary cache key

Target URI alone is often insufficient to identify a **representation**. For the same `GET /catalog`, a server can return JSON vs. HTML, different languages, or differently compressed content. **`Vary`** is a response header announcing **which request header fields affect representation selection**, so a cache only uses a stored response for requests that match properly.

### 4.1. Language is an easy-to-observe example

First request:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language
ETag: "catalog-vi-v7"

{"title":"Danh mục"}
```

Subsequent request:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: en

```

If the cache holds only the vi variant, it **must not use it as a matching representation** for the en request per `Vary`. The cache can look for another en variant; if absent, it must handle MISS/forwarding per policy.

```mermaid
sequenceDiagram
    participant V as Browser vi
    participant E as CDN shared cache
    participant O as Origin
    participant N as Browser en
    V->>E: GET /catalog, Accept-Language: vi
    E->>O: MISS: GET vi
    O-->>E: 200 + Vary: Accept-Language + vi body
    E-->>V: 200 + vi body
    N->>E: GET /catalog, Accept-Language: en
    E->>E: Stored vi variant does not match
    E->>O: GET en
    O-->>E: 200 + en body + Vary
    E-->>N: 200 + en body
    V->>E: GET vi again
    E-->>V: Fresh HIT + vi body
```

The diagram assumes a CDN supporting storing both variants and keeping entries fresh; it does not mean all CDN implementations configure `Vary` identically in every scenario.

### 4.2. Headers commonly used as `Vary` dimensions

| Request header | Selection dimension | Response must match in principle |
| --- | --- | --- |
| `Accept-Encoding` | `gzip`, `br`, `identity` | Content coding accepted by the client |
| `Accept-Language` | `vi`, `en`, ... | Representation language |
| `Accept` | `application/json`, `text/html` | Representation media type |
| `User-Agent` (if origin truly selects by it) | Client-based variants | Must weigh extreme cardinality and safety policies |
| Custom request header per contract | Device type, API feature variant... | Use only if server clearly defines semantics, trust, and key behavior |
| `Authorization` or `Cookie` | Can affect body by identity | **Never use `Vary` alone as a substitute for blocking shared caching of private data** |

**Do not add `Vary` indiscriminately.** A high-cardinality field (like raw `User-Agent`) can explode variant counts and ruin hit ratio. Include a field in `Vary` only when it genuinely affects the representation or is required by contract.

### 4.3. `Vary` sits on the response to evaluate future requests

Response:

```http
Vary: Accept-Language, Accept-Encoding
```

This means the cache must compare those request fields on a new request against the request attached to the stored response when selecting a representation. It is **not** a requirement for the client to send a `Vary` header on its request, nor a statement that “the origin caches responses itself.”

Example with two variants:

```text
GET /article
  Accept-Language: vi
  Accept-Encoding: gzip
→ stored representation A

GET /article
  Accept-Language: en
  Accept-Encoding: br
→ stored representation B
```

Two requests share the same path yet differ on **two secondary matching dimensions**. A cache keyed solely by path risks returning the wrong language, or returning compressed bytes unsupported by the client.

### 4.4. `Vary: *` is a special case

```http
Vary: *
```

The `*` value indicates matching cannot be determined from a simple comparable list of request headers. Under HTTP caching, **a stored response with `Vary: *` must not be selected to satisfy a new request under normal selection**.

**Do not interpret `Vary: *` as “create a variant for every header” or “include the whole request body in the cache key.”** It does not replace `no-store` and does not instruct a CDN to bypass access checks.

### 4.5. Header matching must follow semantics, not raw byte strings

HTTP permits a cache to normalize request fields named in `Vary` **when it understands the semantics of that field**. For instance, list-valued fields may have equivalent order/whitespace differences; some token values are case-insensitive; other fields have specialized semantics.

**First mistake:** comparing `Accept-Language`/`Accept-Encoding` as raw strings and assuming every byte difference creates a distinct representation, fragmenting hit ratio.

**Second—more dangerous—mistake:** crudely lowercasing/sorting/stripping every field when semantics forbid it, merging non-equivalent requests and **returning wrong content**.

A dedicated cache implementation must follow HTTP `Vary` rules and semantics; a simple lab comparing a single illustrative value is **not** a full standard parser.

### 4.6. Missing header vs. empty header?

A request without `Accept-Language` and a request with `Accept-Language: en` cannot be assumed to be the same variant when `Vary: Accept-Language` applies. Where matching rules treat absence/empty differently, honor that distinction.

An application can pick a **default representation** for requests omitting a header, yet that choice must still be accurately reflected in cache key/variant handling, especially when some clients/SDKs omit content negotiation headers.

## 5. Content negotiation is inseparable from cache keys

### 5.1. `Accept`: JSON and HTML can be two representations of the same URI

Client A:

```http
GET /docs HTTP/1.1
Host: api.example.com
Accept: text/html

```

Client B:

```http
GET /docs HTTP/1.1
Host: api.example.com
Accept: application/json

```

If the origin actually picks HTML for A and JSON for B, the response usually needs:

```http
Vary: Accept
```

A cache keyed solely by URL `/docs` risks sending HTML to an API client expecting JSON. That can trigger a client parse error rather than an HTTP `406`.

**`406 Not Acceptable`** is a status the origin can choose when no representation satisfies negotiation; it differs from a cache picking the wrong variant and serving an unsuitable `200` response.

### 5.2. `Accept-Encoding` and content coding

```http
GET /api/items HTTP/1.1
Host: api.example.com
Accept-Encoding: gzip, br

```

Response might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Vary: Accept-Encoding
Cache-Control: public, max-age=300

...Brotli-encoded JSON bytes...
```

Another client supporting only gzip or identity must not receive the stored Brotli body if it does not accept that content coding.

**Distinguish clearly:**

- `Content-Encoding` describes **the body representation's coding**.
- `Accept-Encoding` is the request's preference/capability.
- `Vary: Accept-Encoding` enables selecting stored variants with the right coding.
- HTTP/2 **HPACK** and HTTP/3 **QPACK** compress **header blocks**, not the JSON body, and do not replace `Vary`.

A CDN may offer compression/transformation features per its own policy. If a CDN converts representations across gzip/br/identity, it must keep metadata, ETag/validation, and header semantics accurate; it cannot arbitrarily reuse one coding's `Content-Length` for another coding's bytes.

### 5.3. `Accept-Language` and fallback

`Accept-Language` can contain priority lists and quality weights, such as:

```http
Accept-Language: vi-VN, vi;q=0.9, en;q=0.5
```

The origin may select Vietnamese. A later request with just `Accept-Language: vi` might also receive Vietnamese, yet an HTTP cache must not assume they match unless normalization/selection under `Vary` and field semantics allow it.

**If a CDN wants to bucket language values** such as `vi` and `en`, there must be trusted normalization **before the origin builds the response**, or a proven-safe policy guaranteeing merged requests yield identical representations. Avoid a CDN bucketing `vi` while the origin arbitrarily returns different output for `vi-VN` vs. `vi`.

### 5.4. Not every request header belongs in `Vary`

Headers like `User-Agent`, `Referer`, `Cookie`, `Authorization`, and custom feature flags may appear on requests. **If they do not affect the representation**, do not automatically dump all of them into `Vary`; doing so creates excessive variants and wastes caching.

Yet if a field **truly affects the response**, omitting it from cache matching can corrupt data. In some cases it is better **not to use a shared HTTP cache at all** rather than adding a header to the key, such as bearer-token profiles or session-specific content.

### 5.5. Request `Content-Type` and response `Content-Type` are different issues

For POST/PUT, `Content-Type` describes the **request content type** the server receives; `415 Unsupported Media Type` occurs when the server does not support the submitted format. For GET, `Accept` typically concerns the desired **response type**. Both are HTTP headers, yet must not be confused with caching keys:

- Changing `Content-Type` on a POST may affect processing, **not turn POST into GET**.
- A response `Content-Type: application/json` does not create a secondary key by itself; `Vary` names request fields used by the server to pick the response.
- A `200` JSON or HTML response must still satisfy **storage and reuse conditions** before a cache returns it.

## 6. “Right key” is not enough: freshness, validation, and policy

After selecting a candidate matching method/URI/`Vary`, the cache must still decide whether it may **reuse** it.

### 6.1. Freshness per `Cache-Control`

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=300
Date: Sun, 29 Nov 2026 09:00:00 GMT
ETag: "catalog-vi-v7"
Vary: Accept-Language

{"title":"Danh mục"}
```

Under valid caching conditions:

- Browser/private cache checks `max-age=60`.
- CDN/shared cache can check `s-maxage=300` per shared-cache precedence semantics.
- `Age` and `Date` participate in computing **current age**; a response does not reset its age at each hop.
- `Expires` can set freshness lifetime when not overridden by a higher-precedence directive.
- Heuristic freshness is permitted in certain cases, **not a default TTL for every `200`**.

```http
Age: 90
```

If the CDN delivers a response with `Age: 90` and `max-age=60`, the browser can treat the entry as stale upon receipt even though the CDN is still fresh under `s-maxage=300`. This is not a bug of having two bodies, but **one representation subject to two freshness rules at two cache tiers**.

### 6.2. `no-store`, `private`, and `no-cache` affect different steps

| Response directive | Store eligibility | Reuse eligibility |
| --- | --- | --- |
| `no-store` | Must not be stored in compliant HTTP caches | No valid stored response to reuse |
| `private` | Private cache may store; shared cache must not store full response per rules | Private cache must still match/be fresh/validated |
| `public` | Eligible for shared caching when conditions match | Does not guarantee fresh or matching |
| `no-cache` | May store if other conditions allow | **Must validate successfully before reuse** |
| `max-age=N` | Usually explicit freshness metadata; does not override `no-store` | Helps decide fresh/stale by age |
| `s-maxage=N` | Shared-cache policy under matching conditions | Freshness for shared cache; does not apply to private caches like browsers |

**`no-cache` does not mean “do not store.”** A `public, no-cache, ETag: "v7"` response can still be stored, yet the cache must validate before serving it to a later request.

### 6.3. ETag is a validator, not a primary cache key

Suppose a cache stored the vi version of `GET /catalog` with:

```http
ETag: "catalog-vi-v7"
Vary: Accept-Language
```

If the entry needs revalidation, the cache can send:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi
If-None-Match: "catalog-vi-v7"

```

If the origin confirms the representation has not changed:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-vi-v7"
Cache-Control: public, max-age=60
Vary: Accept-Language
Date: Sun, 29 Nov 2026 09:02:00 GMT

```

`304` **carries no response content**. The cache updates metadata for the matching stored response and reuses the old body when conditions hold. **Never use the vi variant's ETag to claim the en variant is unchanged** just because both share the same URL path.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant O as Origin
    C->>K: GET /catalog, Accept-Language: vi
    K->>K: Vary match, yet entry stale
    K->>O: GET vi + If-None-Match: "catalog-vi-v7"
    O-->>K: 304 Not Modified
    K->>K: Revalidate matching stored response
    K-->>C: 200 + stored Vietnamese JSON
```

### 6.4. Weak and strong validators

`"catalog-v7"` is syntactically a strong ETag; `W/"catalog-v7"` is a weak ETag. `If-None-Match` uses weak comparison under HTTP validation rules. Yet cases requiring strict byte identity (e.g., `If-Range` with ETag) have separate rules; **never use a weak ETag as proof of identical binary bytes**.

When content codings differ, strong validators must respect that representations have different bytes semantically; if an origin/CDN transforms content, validators must be handled accurately. Never reuse one strong ETag to accidentally conflate distinct byte streams.

### 6.5. `304` can occur at a different hop from the client's response

The origin can return `304` to the CDN while the CDN **returns `200` with the cached body** to a browser lacking a stored copy. Or a browser holding a body receives `304` after a conditional GET. When inspecting logs, distinguish **upstream status** from **downstream status**.

A CDN with a fresh HIT can also answer a browser's conditional request from its own held representation when eligible; do not assume every `If-None-Match` reaches the origin.

### 6.6. Stale does not become valid just because the key matches

If an entry matches yet is stale, the cache must handle it per HTTP directives:

- `must-revalidate` restricts serving stale without successful validation.
- Request `Cache-Control: no-cache` can force validation for the current request.
- `stale-while-revalidate` and `stale-if-error` allow stale within limits when supported and not prohibited by policy.
- Never serve stale payment or authorization content unless a contract explicitly permits it.

**Key matching is the selection step; freshness and validation decide when it may be used.**

## 7. Custom cache keys in CDNs/proxies: verified optimization

Many CDNs and reverse proxies let operators **customize the cache key**, rather than mechanically using the entire raw URI/headers. They can pick specific query parameters, normalize host/path, create language or device buckets, add cache partitions, and ignore analytics-only parameters.

**That is an implementation capability, not a license to ignore HTTP semantics.** A cache may optimize its lookup structure, yet must not erase differences that change the response or change permission to use it.

### 7.1. Model before and after customization

Suppose an origin has the endpoint:

```text
GET /catalog?category=phone&page=2&utm_source=mail
GET /catalog?category=phone&page=2&utm_source=social
```

If `utm_source` serves only an analytics system **without altering response content, redirects, permissions, or policy**, the CDN can be configured to treat both requests as equivalent during lookup.

```text
Input request
   │
   ├── Validate hostname, route, credentials, and query
   ├── Identify dimensions that genuinely affect content
   ├── Normalize or drop dimensions proven not to affect output
   └── Candidate key = method + canonical URI + selected dimensions
                                           │
                              Select stored response per Vary/policy
                                           │
                              Check freshness and reuse eligibility
```

**Trap:** the CDN might strip `utm_source` from the key while still forwarding its value to the origin. If the origin renders a banner or alters prices by campaign, actual bodies **already differ** under the same key. That is a contract bug that must be fixed before enabling the rule.

### 7.2. Decision table for keeping or dropping dimensions

| Input | Can drop from key? | What must be proven |
| --- | --- | --- |
| `utm_source` used only for out-of-band analytics | **May** | Does not change body, status, key headers, redirects, or access policy |
| `page`, `sort`, `filter` | Usually **no** | If dropped, all values genuinely yield the same representation |
| `Accept-Language` | Usually must distinguish if choosing language | `Vary` or normalization per contract |
| `Accept-Encoding` | Must handle coding variants properly | Cache supports encoding variants or semantically sound transformation |
| User/tenant identity | Never merge across different privilege scopes | Verified auth, strict partition/eligibility; usually do not shared-cache |
| `Authorization`/session cookie | Never treat as “noise” | Identity-scoped data must be protected; prefer private/no-store when suitable |
| Signed URL `expires`/`signature` | **Do not drop arbitrarily** | Validation and TTL/revocation are not bypassed |
| `Host` / `:authority` | Do not merge arbitrarily | Virtual host, tenant, routing, and origin trust boundaries remain intact |
| `User-Agent` | May drop if body does not depend on it | If origin selects mobile/desktop, valid bucketing/variants are needed |
| Feature flag header | Depends on contract | Flag may change content, API version, or permission |
| `Origin` when CORS response varies by request | Must consider if headers/body vary by it | `Vary: Origin` or alternative response handling; never hand credentialed CORS response to the wrong origin |

**Choosing to drop a dimension is an assumption about the application.** Any origin code or config change can invalidate the old assumption; regression tests are mandatory.

### 7.3. Example key normalization for language

A website may support `vi` and `en` as its two actual languages, while request `Accept-Language` arrives in many strings:

```text
vi-VN,vi;q=0.9,en;q=0.5
vi;q=1.0
en-US,en;q=0.9
en;q=1.0
```

Controlled design approach:

1. At the edge or application, **normalize** into a trusted field/internal bucket `lang=vi` or `lang=en`.
2. Ensure the origin **selects representations solely from that bucket**, not from raw `Accept-Language` via a different algorithm.
3. Have the CDN cache under the **same canonical bucket**, while emitting `Content-Language` and `Vary`/cache policy consistent with how clients are served.
4. Test fallbacks and requests omitting `Accept-Language`.
5. Test regional locale differences if `vi-VN` and `vi` actually differ.

Never modify only the CDN cache key to `vi` while still forwarding the raw header so the origin generates distinct variants under one bucket.

### 7.4. Query sorting and parameter allowlists

If the origin confirms `/catalog?a=1&b=2` is equivalent to `/catalog?b=2&a=1`, the CDN **can** canonicalize order to curb fragmentation. However, **do not** do this when the origin depends on query order, allows duplicate names, or signed queries require original order/encoding.

For an allowlist—such as keeping only `category`, `page`, and `sort` in a custom key—test all remaining parameters. When a new `currency` parameter is introduced later to alter responses, an old allowlist rule can **return wrong currency prices** to clients.

### 7.5. Path normalization between proxy and app

The following paths can be interpreted differently depending on router, filesystem, and proxy:

```text
/a/b
/a//b
/a/./b
/a/%2e%2e/b
/a/%2F/b
/A/b
/a/b/
```

Do not assume they refer to the same resource. If the CDN canonicalizes differently from the origin, requests **collapsed into the same key** may route to different handlers at the origin. This is a family of risks leading to **cache deception** or **cache poisoning**.

Normalize **once and consistently**, testing actual routing; no “decode everything and lowercase” algorithm is safe for every application.

### 7.6. Invalidations must target the exact key/variants

A CDN can hold multiple stored entries for the same path due to `Vary`, host, query, device, or geography. When the origin updates:

- Purging only `/catalog?page=1` may **fail to delete** other language/variants.
- Purging one region may not affect other edge regions yet.
- A CDN purge cannot delete a fresh **private browser cache**.
- If cache-key construction changes, entries stored under the old key can persist until evicted/purged per platform.

A deploy/key-change plan must check purge scope, validator correctness, and post-change observability, not just update an edge rule.

## 8. Security risks when keys omit or mishandle dimensions

### 8.1. Cache poisoning via “unkeyed input”

An **unkeyed input** is an input that changes the response yet **is not distinguished properly by the cache key**. Example:

```text
CDN key: GET https://shop.example.com/home
Origin response: HTML containing absolute links built from X-Forwarded-Host
```

If the edge lets clients supply forwarded headers freely and the origin trusts them, one request can generate a body containing a bad host. The CDN stores that body under a shared key and serves it to other clients.

Defenses:

- Trust `Forwarded`/`X-Forwarded-Host` only from explicitly configured trusted proxies.
- Validate `Host`/`:authority` and route origin.
- Control inputs influencing responses while ensuring cache keys/`Vary` or cache bypass as needed.
- Test whether responses differ under headers/query inputs not distinguished by the cache.
- Never embed unvalidated/unsanitized raw user inputs into publicly cacheable content.

### 8.2. Cross-user leak: same URL, two identities

An endpoint:

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer <demo-user-a>

```

returns User A's JSON. If a shared CDN caches by `GET + https://api.example.com/v1/me` without obeying `private`/`no-store` and authorization constraints, User B can see A's data.

**This is a failure of both storage eligibility and entry selection**, not just “forgetting to add a header to the key.”

Mitigations:

- Private endpoints should emit `Cache-Control: private` or `no-store` depending on client retention needs.
- Shared caches must obey `Authorization` rules and response directives.
- Never enable `Cache-Control: public` on personal data to boost HITs.
- Never use `Vary: Authorization` as a **substitute for authentication/authorization**.
- Test two users, two tenants, two sessions, and logout—not just one user.
- On leak, halt the cached route/purge and investigate impact scope.

### 8.3. Cookies and `Set-Cookie`

Request `Cookie` can alter personalized HTML. Response `Set-Cookie` can accompany session management. **There is no universal HTTP rule forbidding caching for every response with `Set-Cookie`**, though many CDN implementations have cautious vendor defaults.

If a response is personal, **do not rely on vendor defaults**. Explicit `Cache-Control: no-store` or `private` and proper authorization must be applied.

**`Vary: Cookie`** can blow up key cardinality and still does not replace access control. When data depends on session, it is usually best **not to shared-cache the response**.

### 8.4. CORS, `Origin`, and cache keys

Some servers respond differently based on request `Origin`, e.g., changing `Access-Control-Allow-Origin` when the origin is on an allowlist. If a shared cache stores one response and returns the same CORS headers to another origin, it can cause CORS failures or wrong behavior.

When a server determines `Access-Control-Allow-Origin` **from request `Origin`**, a cacheable response usually needs `Vary: Origin` when applicable conditions hold. However:

- `Vary: Origin` **is not a security policy by itself**.
- CORS differs from backend authorization; `Access-Control-Allow-Origin` does not mean a user is authorized to read arbitrary data.
- `Access-Control-Allow-Credentials` and wildcards have specific browser rules; do not try to bypass them with cache key tricks.
- If the response contains per-user data, appropriate `private`/`no-store` is still mandatory.

### 8.5. Cache deception when paths are misclassified

An edge rule assumes URLs ending in `.css`, `.js`, or `.png` are public static files. Yet the application handles such a URL with a dynamic route returning per-user data.

**A static-looking path does not prove public content.** Route classification, path normalization, and response policies must align between edge and origin; test redirects, rewrites, and encoded paths.

### 8.6. Signed URLs and changing access permissions

Even for a previously authorized response, a URL's access right can expire or be revoked. Cache keys and freshness policies must ensure reuse **never outlives permission constraints**. Collapsing query tokens or holding a TTL longer than the effective authorization lifetime can cause leaks.

**Never put real bearer tokens, cookies, or signed URLs into learning materials, logs, or unprotected cache diagnostics.** The lab uses mock tokens; production requires proper logging/redaction and authorization policies.

## 9. Key width, hit ratio, and origin load

The more unnecessary dimensions a cache key has, the more **variants** exist, lowering reuse probability. Dropping meaningful dimensions raises HITs by **returning wrong responses**. Optimization must balance against **true equivalence of requests**.

### 9.1. Cardinality grows by the product of dimensions

Suppose a public endpoint has:

- 4 languages.
- 3 separately stored content codings.
- 2 media types.
- 10 `User-Agent` patterns, yet **the origin never changes the body by User-Agent**.

If the cache key accidentally includes all four dimensions, potential variants:

```text
4 × 3 × 2 × 10 = 240 variants
```

If `User-Agent` is proven not to affect the representation and dropped:

```text
4 × 3 × 2 = 24 variants
```

Reducing from 240 to 24 variants can improve storage efficiency and hit ratio. **Yet if User-Agent genuinely picks mobile vs. desktop bodies**, dropping it carelessly serves the wrong content. Merging variants is only valid when responses **truly are equivalent**.

### 9.2. High hit ratio with the wrong key is a failure

For example, a CDN achieves a 99.9% HIT rate by sharing key `/v1/me` across all users. This is **not a successful optimization**, it can be a critical vulnerability.

A performance metric is meaningful only after verifying:

1. The response is permitted to be **stored** at that cache tier.
2. The stored entry **matches the request** on method/URI/`Vary`/scope.
3. The response is permitted to be **reused** per freshness/directives/validation.
4. No **cross-user, cross-tenant, or content-coding leak** exists.

### 9.3. Origin offload differs from request hit ratio

If the browser cache HITs, the request may never reach the CDN. If the CDN cache HITs, the request still reaches the CDN yet not the origin. If the CDN revalidates and the origin returns `304`, origin response body bytes are lower, yet **an origin request still occurred**.

| Case | Request reaches CDN? | Request reaches origin? | Full body from origin? |
| --- | --- | --- | --- |
| Browser local fresh HIT | Usually no | No | No |
| Browser MISS, CDN fresh HIT | Yes | No | No |
| CDN stale, revalidation returns `304` | Yes | Yes | No |
| CDN MISS, origin returns `200` | Yes | Yes | Yes |
| Personalized `no-store` through CDN | Yes | Usually yes (barring other routing layer) | Yes when origin generates representation |

**High request hit ratio does not mean high byte hit ratio.** 900 2 KB icon HITs and 100 20 MB report MISSes give a 90% request hit ratio, while the origin still sends most bytes for the 100 large MISSes. Key optimization must track **hit ratio, byte offload, TTFB p50/p95/p99, error rate, and correctness**.

### 9.4. Analyzing MISS causes

| Symptom | Possible cause | Check |
| --- | --- | --- |
| One URL always MISSes | `no-store`, private, Authorization, vendor bypass, too-short TTL | Eligibility/policy and cache logs |
| Same path yet different query | Query in primary key creates many variants | Which query parameters truly affect content |
| Many MISSes by language | Broad `Vary: Accept-Language`, varied raw header values | Origin selection and normalization policy |
| Many MISSes by encoding | `Vary: Accept-Encoding`, differing capabilities | Content coding/edge transformations |
| Some clients get wrong language | Missing `Vary` or broken key normalization | Compare origin/edge responses under two request headers |
| CDN HIT yet users feel it's slow | Client–edge RTT, large file, slow network | TTFB vs. total download and bytes |
| HIT drops after deploy | Key rules changed, ETag/TTL/`Vary` changed, cold cache, purge | Compare headers/config before and after |
| Origin spike on TTL expiry | Stampede/revalidation burst | Request collapsing/refresh coordination |
| Response returned to wrong user | Shared-cache leak, missing partition, app data cache bug | Disable cached route, investigate permissions immediately |

### 9.5. When should dimensions be removed?

Only after proving merged requests are **equivalent across every consequential output**, including body, status, redirects, response headers like CORS/cookies, authorization, and freshness. Afterward:

- Design clear canonical inputs.
- Test normalization on edge cases.
- Ensure CDN and origin share the exact same understanding.
- Roll out gradually with logs and mismatch alerts.
- Prepare purge/rollback.
- Never optimize shared caching for private data just to reduce MISSes.

The goal is not **“the smallest key”** but **“the right key, stripping truly irrelevant dimensions.”**

## 10. Step-by-step key and entry selection in a real cache

This is a **reasoning checklist**, not a replica of one specific CDN's implementation.

### 10.1. Step 1 — build candidate primary lookup

1. Receive actual **method**; never turn POST/DELETE into GET just because the path matches.
2. Determine **target URI** including scheme, authority, path, and query.
3. Validate authority, host routing, and trusted forwarded headers.
4. Determine trusted cache partition/tenant context.
5. Apply custom canonicalization only when proven not to change representation or permissions.

### 10.2. Step 2 — match secondary dimensions

If a stored response exists for method/target URI, inspect `Vary` in the **stored response** and the selected request headers of both the original and current requests.

```text
Primary candidate:
  GET https://api.example.com/catalog?page=1

Stored variant A:
  Vary: Accept-Language, Accept-Encoding
  request headers: vi / gzip
  body: Vietnamese + gzip

Stored variant B:
  Vary: Accept-Language, Accept-Encoding
  request headers: en / gzip
  body: English + gzip

Current request: vi / gzip
→ A can match; B does not match.
```

If the current request accepts only `identity`, never arbitrarily return gzipped bytes from A/B. Another matching variant or upstream/transformation handling per rules is needed.

### 10.3. Step 3 — reuse eligibility

For the matching entry, evaluate `Cache-Control` in request/response, `current_age`, `max-age`/`s-maxage`, `no-cache`, `must-revalidate`, auth constraints, preconditions/Range, and stale exceptions. If validation is required, use the validator belonging to the **selected representation**, not an arbitrary ETag from another variant.

```mermaid
flowchart TD
    R["HTTP request"] --> P["Method + target URI + trusted partition"]
    P --> C{"Stored candidate exists?"}
    C -- "No" --> M["MISS / upstream"]
    C -- "Yes" --> V["Match fields in Vary"]
    V --> D{"Right variant?"}
    D -- "No" --> M
    D -- "Yes" --> F["Freshness + directives + access policy"]
    F --> E{"Directly reusable?"}
    E -- "Yes" --> H["HIT: use stored response"]
    E -- "No" --> K["Revalidate or fetch anew"]
    K --> N{"304 for selected entry?"}
    N -- "Yes" --> U["Update metadata, keep cached body"]
    N -- "No" --> S["Process new response and re-evaluate STORE"]
```

### 10.4. Step 4 — log the right data without leaking credentials

A cache can log:

```text
request_id, cache_tier, method
scheme, trusted_authority, normalized_path, redacted_query
vary_fields, selected_variant, freshness_state
store_policy, bypass_reason, hit_miss_or_revalidate
upstream_status, downstream_status, bytes, ttfb
```

Never log raw `Authorization`, session cookies, signed query tokens, or PII. To investigate per-user/tenant mismatches, use opaque identifiers/redacted fingerprints per security policy.

### 10.5. Step 5 — when upstream returns a new response

After a cache MISS or conditional GET that changes the representation, **re-evaluate store eligibility** based on method/status/directives rather than assuming the new response has the same cacheability as the old entry. `304` has no new body; metadata applies only to matching stored response(s) per rules. If the origin changes `Vary` or negotiation logic, test storing and variant selection afterward.

**Primary/secondary keys answer “which version”; freshness, directives, and authorization answer “allowed right now.”**

## 11. Java Lab: same URL, multiple representations via `Vary`

The lab implements an **origin HTTP server**, not an HTTP cache/CDN. It generates responses differing by `page` (query), `Accept-Language`, `Accept-Encoding`, and `Authorization`, emitting `Vary`/ETag for testing with `curl`.

Routes:

| Method + URL | Dimensions affecting body | Cache policy |
| --- | --- | --- |
| `GET /catalog?page=1` or `page=2` | Page query, language, content coding | `public, max-age=30, s-maxage=120` + `Vary` |
| `GET /account` | Mock Authorization token A/B | `private, max-age=20`; no shared-cache |
| Request method other than GET | By method | `405` + `no-store` |

Runs on localhost only with JDK 11+, with no TLS, real authentication, authorization, rate limits, or persistence. **`Bearer demo-a`/`demo-b` are demo strings only**. The server uses very basic parsing for `Accept-Language`, `Accept-Encoding`, and `ETag`; never copy into production.

### 11.1. Create `CacheKeyLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.Executors;
import java.util.zip.GZIPOutputStream;

public class CacheKeyLab {
    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8094), 0);
        server.createContext("/", CacheKeyLab::handle);
        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Lab: http://127.0.0.1:8094");
    }

    static void handle(HttpExchange x) throws IOException {
        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set("Cache-Control", "no-store");
                sendJson(x, 405, "{\"error\":\"use_get\"}");
                return;
            }
            String path = x.getRequestURI().getPath();
            if ("/catalog".equals(path)) {
                catalog(x);
            } else if ("/account".equals(path)) {
                account(x);
            } else {
                x.getResponseHeaders().set("Cache-Control", "no-store");
                sendJson(x, 404, "{\"error\":\"not_found\"}");
            }
        } finally {
            x.close();
        }
    }

    static void catalog(HttpExchange x) throws IOException {
        // Accept only two exact raw queries to simplify the lab.
        String rawQuery = x.getRequestURI().getRawQuery();
        int page;
        if ("page=1".equals(rawQuery)) page = 1;
        else if ("page=2".equals(rawQuery)) page = 2;
        else {
            x.getResponseHeaders().set("Cache-Control", "no-store");
            sendJson(x, 400, "{\"error\":\"use_page_1_or_2\"}");
            return;
        }

        String language = x.getRequestHeaders()
                .getFirst("Accept-Language");
        boolean vi = language != null
                && language.toLowerCase(Locale.ROOT).startsWith("vi");

        String encoding = x.getRequestHeaders()
                .getFirst("Accept-Encoding");
        boolean gzip = encoding != null
                && encoding.toLowerCase(Locale.ROOT).contains("gzip");

        String lang = vi ? "vi" : "en";
        String coding = gzip ? "gzip" : "identity";
        String etag = "\"cat-" + lang + "-p" + page
                + "-" + coding + "-v1\"";

        x.getResponseHeaders().set(
                "Cache-Control", "public, max-age=30, s-maxage=120");
        x.getResponseHeaders().set(
                "Vary", "Accept-Language, Accept-Encoding");
        x.getResponseHeaders().set("Content-Language", lang);
        x.getResponseHeaders().set("ETag", etag);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");

        if (etag.equals(x.getRequestHeaders()
                .getFirst("If-None-Match"))) {
            x.sendResponseHeaders(304, -1);
            System.out.println("304 " + x.getRequestURI()
                    + " " + lang + "/" + coding);
            return;
        }

        String json = "{\"page\":" + page + ",\"language\":\""
                + lang + "\",\"item\":\"demo\"}";
        byte[] body = json.getBytes(StandardCharsets.UTF_8);
        if (gzip) {
            body = compressGzip(body);
            x.getResponseHeaders().set("Content-Encoding", "gzip");
        }

        x.sendResponseHeaders(200, body.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(body);
        }
        System.out.println("200 " + x.getRequestURI()
                + " " + lang + "/" + coding);
    }

    static byte[] compressGzip(byte[] bytes) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try (GZIPOutputStream gz = new GZIPOutputStream(out)) {
            gz.write(bytes);
        }
        return out.toByteArray();
    }

    static void account(HttpExchange x) throws IOException {
        String token = x.getRequestHeaders().getFirst("Authorization");
        String user;
        if ("Bearer demo-a".equals(token)) user = "A";
        else if ("Bearer demo-b".equals(token)) user = "B";
        else {
            x.getResponseHeaders().set("Cache-Control", "no-store");
            sendJson(x, 401, "{\"error\":\"demo_auth_required\"}");
            return;
        }

        x.getResponseHeaders().set(
                "Cache-Control", "private, max-age=20");
        x.getResponseHeaders().set("Vary", "Authorization");
        sendJson(x, 200, "{\"user\":\"" + user + "\"}");
    }

    static void sendJson(HttpExchange x, int status, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(bytes);
        }
    }
}
```

### 11.2. Limitations of the Java example

- `Accept-Language` only checks the `vi` prefix; it does not fully parse `q` weights, fallbacks, or regional locales.
- `Accept-Encoding` uses a substring check for `"gzip"`, **not handling `gzip;q=0`, wildcards, or complex preferences**. Lab requests should use simple values.
- `If-None-Match` compares only one exact ETag string; production code must handle validator lists, weak comparison, `*`, and conditional precedence.
- The ETag distinguishes language, page, and coding in the demo; this clarifies that **ETag is a validator of the selected representation**, not a primary cache key.
- Compressed responses carry `Content-Encoding: gzip` and `Content-Length` computed from the **compressed bytes**.
- `Vary: Authorization` does not allow shared-caching the account page because the response carries `Cache-Control: private`; real authentication must use dedicated security mechanisms.
- The server does not implement cache lookup, stored entries, LRU, freshness calculation, or a proxy/CDN. Thus curl commands always reach the lab server.

### 11.3. Compile and run

```bash
javac CacheKeyLab.java
java CacheKeyLab
```

If a modular Java environment requires it, add `--add-modules jdk.httpserver` as needed. The server binds only `127.0.0.1:8094`; if the port is busy, change it in code and test URLs. Never deploy this lab server onto a public network.

## 12. Hands-on curl: distinguishing each cache-key dimension

The commands below assume the Java lab is running on `127.0.0.1:8094`. Use `curl.exe` on Windows PowerShell if `curl` is an alias. The lab **has no caching proxy**, so all HTTP requests in these exercises reach the Java origin.

### 12.1. Different query → different resource

```bash
curl -i -H 'Accept-Language: vi' -H 'Accept-Encoding: identity' \
  'http://127.0.0.1:8094/catalog?page=1'

curl -i -H 'Accept-Language: vi' -H 'Accept-Encoding: identity' \
  'http://127.0.0.1:8094/catalog?page=2'
```

Both return `200`, yet the `page` body and ETag differ:

```text
page=1, vi, identity → "cat-vi-p1-identity-v1"
page=2, vi, identity → "cat-vi-p2-identity-v1"
```

A CDN keyed only by `/catalog` risks returning page 1 for a page 2 request. **Same path does not mean same target URI.**

### 12.2. Same URL yet `Vary: Accept-Language`

```bash
curl -i -H 'Accept-Language: vi' -H 'Accept-Encoding: identity' \
  'http://127.0.0.1:8094/catalog?page=1'

curl -i -H 'Accept-Language: en' -H 'Accept-Encoding: identity' \
  'http://127.0.0.1:8094/catalog?page=1'
```

The responses include `Vary: Accept-Language, Accept-Encoding`, sharing the primary key yet having **different vi/en variants**. When stored responses exist, the cache must pick the matching variant.

### 12.3. Content coding gzip and identity

```bash
# Curl advertises supported encodings and decompresses for display.
curl --compressed -i -H 'Accept-Language: vi' \
  'http://127.0.0.1:8094/catalog?page=1'

# Request identity; demo server does not gzip the body.
curl -i -H 'Accept-Language: vi' -H 'Accept-Encoding: identity' \
  'http://127.0.0.1:8094/catalog?page=1'
```

With `--compressed`, curl may send a header containing `gzip`, and the lab server chooses gzip and emits:

```http
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
ETag: "cat-vi-p1-gzip-v1"
```

`curl --compressed` decompresses the body for readability; `Content-Length` if present still reflects **encoded bytes on the wire**, not necessarily the byte count of the decompressed displayed JSON. If curl version/advertised encodings differ, inspect the actual request to verify the server chose gzip.

### 12.4. ETag must match the selected representation

```bash
# ETag matches vi/page1/identity → 304 no body
curl -i -H 'Accept-Language: vi' -H 'Accept-Encoding: identity' \
  -H 'If-None-Match: "cat-vi-p1-identity-v1"' \
  'http://127.0.0.1:8094/catalog?page=1'

# vi validator mismatches en variant → 200 + en body
curl -i -H 'Accept-Language: en' -H 'Accept-Encoding: identity' \
  -H 'If-None-Match: "cat-vi-p1-identity-v1"' \
  'http://127.0.0.1:8094/catalog?page=1'
```

**`304 Not Modified` has no response body.** A proper HTTP cache holds the stored body and reuses it after successful validation; manual curl does not store bodies between calls.

### 12.5. Two users hitting the same `/account`

```bash
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8094/account

curl -i -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8094/account

curl -i http://127.0.0.1:8094/account
```

| Case | Status | Cache policy | Illustrative body |
| --- | --- | --- | --- |
| Bearer demo-a | `200` | `private, max-age=20` | `{"user":"A"}` |
| Bearer demo-b | `200` | `private, max-age=20` | `{"user":"B"}` |
| No bearer | `401` | `no-store` | Error JSON |

`Vary: Authorization` participates in variant matching when a private cache is allowed to store, **not making a private response valid for shared caching**. Lab tokens are not a real auth mechanism.

### 12.6. Windows PowerShell equivalents

```powershell
curl.exe -i -H "Accept-Language: vi" -H "Accept-Encoding: identity" "http://127.0.0.1:8094/catalog?page=1"
curl.exe -i -H "Accept-Language: en" -H "Accept-Encoding: identity" "http://127.0.0.1:8094/catalog?page=1"
curl.exe -i -H 'If-None-Match: "cat-vi-p1-identity-v1"' -H "Accept-Language: vi" -H "Accept-Encoding: identity" "http://127.0.0.1:8094/catalog?page=1"
curl.exe -i -H "Authorization: Bearer demo-a" "http://127.0.0.1:8094/account"
```

### 12.7. Measuring responses without inferring HIT from `200`

```bash
curl -sS -o /dev/null \
  -w 'http=%{http_version} status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  'http://127.0.0.1:8094/catalog?page=1'
```

**Two fast curl runs do not prove a cache HIT**; it could be connection reuse, a warm JVM, or local networking. To inspect browser HTTP caching, open DevTools Network and check “memory/disk cache” sources plus request headers; to inspect shared CDN/proxy cache HITs, use provider/cache telemetry. `Cache-Status` (when supported) and vendor fields like `X-Cache` can help, yet are not emitted identically across all systems.

### 12.8. Safe process for testing CDN custom keys

When you have a staging CDN:

1. Pick a **public** endpoint and build a table of request variants expected to have identical/different content.
2. Identify **must-distinguish dimensions**: method, scheme/host, path/query, and `Vary`.
3. Send each request twice and collect headers/cache logs, comparing against the origin.
4. Test risky variants: duplicate/reordered/percent-encoded queries, locale, encoding, authority, and mock credentials.
5. Measure after TTL expiry, after purge, after rule changes, and when the edge is cold.
6. If a key collision or data leak appears, **disable the cached route/purge** rather than raising TTL to mask symptoms.

Never test cache security on real customer data or unauthorized systems; use mock accounts/tenants in staging.

## 13. Case studies: key bugs causing wrong responses

### 13.1. Dropping `page` parameter to increase hit ratio

A CDN keys only on `/products`, stripping `?page=1`/`?page=2`. HIT counts climb, yet page 2 viewers receive page 1's body.

**Analysis:** Target URI was normalized improperly. Fix the key to distinguish parameters actually affecting content, invalidate wrong entries, and test URL variants. **Raising hit ratio by merging distinct resources is a failure.**

### 13.2. Reordering queries to merge while app handles duplicates differently

An app interprets `?tag=a&tag=b` in order, while the CDN sorts to `?tag=b&tag=a` on lookup.

**Analysis:** Query sorting is unsafe if order/duplicate values carry meaning. Base canonicalization on actual app behavior, not intuition that “query params are an unordered set.”

### 13.3. `Vary: Accept-Language` ignored

Origin returns Vietnamese for `vi` and English for `en`. The CDN keys by URL only and ignores response `Vary`.

**Analysis:** Returns the wrong language even while fresh. Fix vendor cache rules/variant selection, purge wrong entries, and test multiple `Accept-Language` values.

### 13.4. Language key buckets disagree with origin

CDN buckets `vi-VN` and `vi` into `vi`, while the origin formats prices/locales differently from the raw header.

**Analysis:** Cache key and representation selection do not share the same contract. Synchronize normalization upstream of the origin or keep distinct variants; never merge requests whose outputs still differ.

### 13.5. Gzip response returned to client not supporting gzip

Origin emits `Content-Encoding: gzip` without `Vary: Accept-Encoding`, or a CDN rule ignores this dimension.

**Analysis:** Broken secondary matching. Proper `Vary`/content-coding policy is needed; if the edge converts codings, verify `Content-Encoding`/`Content-Length`/ETag. Never cite HPACK/QPACK to justify sending a gzipped body to all clients.

### 13.6. `Vary: User-Agent` causes thousands of MISSes

The server delivers identical public CSS to all browsers yet declares `Vary: User-Agent`. The CDN creates massive numbers of variants.

**Analysis:** An unnecessary dimension inflates key cardinality. Once confirmed the response does not change with `User-Agent`, remove it from selection policy; if mobile/desktop actually differ, use consistent bucketing.

### 13.7. Cross-host collision from keying only on `:path`

The CDN receives `shop-a.example.com/home` and `shop-b.example.com/home` yet a custom key drops authority.

**Analysis:** Two virtual hosts are not equivalent by default. Restore host/authority in the identity and verify route/tenant trust. Sharing an IP or HTTP/3 connection provider does not merge two origins into one.

### 13.8. Cache poisoning via unkeyed forwarded header

An origin uses an unverified `X-Forwarded-Host` to render absolute URLs, while the CDN omits that input from the key.

**Analysis:** The response depends on an unkeyed untrusted input. Validate trusted proxy chains, authority, and influential inputs; do not shared-cache responses tainted by unvalidated inputs.

### 13.9. User B receives User A's cached profile

`/v1/me` is cached by URL at the CDN regardless of `private` or proper authorization policy.

**Analysis:** Security incident in **both storage eligibility and reuse eligibility**, not merely cache key. Halt route/purge, review affected data, fix access control, and test multiple principals/tenants. Never use `public` just to increase HITs.

### 13.10. Signed query stripped from key

A CDN drops `expires` and `signature` from a download URL's key even though read permission depends on them.

**Analysis:** Cache lookup can bypass access validation/TTL. Design proper authorization before reuse; never turn a signed URL into a public entry through query normalization.

### 13.11. CORS headers change per `Origin` with no variant

Backend adjusts `Access-Control-Allow-Origin` by request `Origin`, yet a shared cache picks the same response for different origins.

**Analysis:** Evaluate `Vary: Origin`/appropriate key policy and enforce CORS/credentials properly. `Vary` is still not backend authorization.

### 13.12. Cached `404` for a newly generated file

A client GETs a report before a worker finishes creating the file; a CDN stores `404` per policy. Once the job completes, the CDN keeps returning 404 for the same URI.

**Analysis:** Key is right, yet **freshness/invalidation** fails business needs. Use appropriate TTL, purge, or a job-status endpoint; do not fix by arbitrarily altering unrelated queries.

### 13.13. Cached redirect points to old destination

Origin previously emitted `308 Location: /old`, and the cache holds it fresh even after the origin switched to `/new`.

**Analysis:** Redirect responses are also selected by method/URI and follow cache semantics. Following a redirect issues a new request. Proper policy/invalidation is needed rather than misdiagnosing this as purely DNS or routing.

### 13.14. Retried payment POST confused with HTTP cache key

A client loses a POST response and retries with an identical body. The team assumes “same URL means the cache prevents duplicates.”

**Analysis:** **HTTP response caching does not replace business POST idempotency.** The server needs idempotency keys, transaction state, and retry contracts. Never answer a POST mutation with a cached GET representation.

### 13.15. Fast HTTP/3 despite `no-store`

A client hits the CDN over QUIC and gets an origin response quickly on a warm connection. The response carries `Cache-Control: no-store`.

**Analysis:** Transport optimization does not make a response cached; separate **connection reuse** from **response reuse**. `no-store` still applies under HTTP/3.

### 13.16. Purging only one variant or region

A catalog has vi/en variants and multiple edge regions. A deploy updates Vietnamese; an operator purges one key/edge while users elsewhere keep seeing the old copy.

**Analysis:** Invalidation must cover the exact **keys/variants/regions**. CDN purging does not clear fresh browser local caches; use proper TTL/ETag/versioning and rollout/rollback plans.

## 14. Self-check questions

### Q1. What is the primary cache key in the HTTP model?

**Method and target URI.** `Vary` also participates in secondary response selection; cache tiers may use partitions/custom keys yet must not violate semantics.

### Q2. Do two different hosts with the same `/catalog` automatically share a cached body?

**No.** Authority is part of the target URI and can identify a different resource/tenant.

### Q3. Does a URL fragment `#section` reach the origin as part of the request target?

**No.** Fragments are generally client-side; the origin does not use fragments in the HTTP request target to select representations.

### Q4. Is dropping the `page` query parameter from the key always safe?

**No.** If `page` affects content, that merges two distinct resources.

### Q5. Can all query parameters be sorted before key lookup?

**Not by default.** Order, duplicate parameters, percent-encoding, and signatures can carry meaning; verify application semantics first.

### Q6. What does `Vary: Accept-Language` do?

It requires the cache to match that request header field when selecting a stored representation, avoiding returning the wrong language.

### Q7. Does `Vary: *` mean the cache must store all headers as the key?

**No.** It prevents selecting a stored response as a normal matching variant.

### Q8. How do `Accept-Encoding` and `Content-Encoding` differ?

`Accept-Encoding` is the client's capability/preference; `Content-Encoding` describes the response body's coding. `Vary: Accept-Encoding` helps select the right variant.

### Q9. Do HTTP/2 HPACK and HTTP/3 QPACK replace `Vary: Accept-Encoding`?

**No.** HPACK/QPACK compress header fields on the wire without altering the representation's content coding.

### Q10. Is a stored response whose key matches and is fresh always reusable?

**No.** You must still check `no-cache`, authorization, request directives, preconditions, and other constraints.

### Q11. Is `ETag` a primary cache key?

**No.** It is a validator of the selected representation, aiding revalidation via `If-None-Match`/`304`.

### Q12. Does `304 Not Modified` carry a new JSON body?

**No.** The cache needs the matching old body to reuse after valid validation.

### Q13. Does `Cache-Control: no-cache` mean “do not store”?

**No.** It can usually be stored, yet requires successful validation before reuse.

### Q14. How do `Cache-Control: private` and `public` differ for shared caches?

`private` forbids shared caches from storing full responses per rules; `public` can allow shared caching under suitable conditions, **without verifying that the content is truly safe for public access**.

### Q15. With `Vary: Authorization`, can every profile be shared-cached?

**No.** `Vary` only aids matching; it does not replace authorization and shared-cache eligibility. Personal data usually belongs under `private`/`no-store`.

### Q16. Does a cache key automatically include a POST JSON body?

**Never assume** a standard HTTP cache automatically puts the request body into the primary key. POST caching has special conditions; POST retries need an idempotency contract, not an HTTP cache key.

### Q17. Does a response with `Age: 90` and `max-age=60` restart its TTL when the browser receives it?

**No.** Current age must include existing age, `Date`/`Age`, and transfer/residence time.

### Q18. Does a very high hit ratio prove the key is right?

**No.** A key improperly merging users/tenants can score high HITs while leaking data. Correct responses and access rights outweigh performance.

### Q19. Does a CDN HIT mean the browser uses no network?

**No.** The browser still calls the CDN and downloads the body; only a browser local HIT avoids network requests for that resource.

### Q20. Does sharing an HTTP/3 connection give two URLs the same cache key?

**No.** Connection transport does not alter resource identity or representation selection.

### Q21. Does `Set-Cookie` automatically forbid HTTP caching in all cases?

**There is no such absolute blanket HTTP rule.** Check vendor policies and session-dependent data, setting explicit appropriate response directives.

### Q22. Does purging a CDN delete every browser local cache?

**No.** Browser and CDN have separate lifecycles; immutable assets should use content-hashed URLs.

### Q23. When a cache holds a stored response yet `Vary` mismatches, can it use the body while TTL remains?

**No.** Freshness does not make the wrong variant valid.

### Q24. Why can `Vary: User-Agent` hurt hit ratio?

Because raw `User-Agent` has huge variety; if the origin does not vary content by it, creating unnecessary variants fragments the cache.

## 15. Cache-key design and troubleshooting checklist

### 15.1. Before enabling or changing a custom key

1. **Cache scope:** browser/private, CDN/shared, reverse proxy, or application cache? Is data permitted to be shared across users/tenants?
2. **Primary identity:** are method, scheme, authority/port, path, and query preserved accurately per target URI and routing contract?
3. **Query meaning:** which parameters affect body, status, redirects, permissions, signatures, experiment assignments, and API version?
4. **Canonicalization:** are sorting, lowercasing, percent-decoding, trailing-slash removal, and duplicate parameter handling truly equivalent at the origin?
5. **Selected dimensions:** does the response declare `Vary` for every request header used by the origin to select a representation?
6. **Representation correctness:** are `Accept`, `Accept-Language`, and `Accept-Encoding` handled accurately for media type/language/content coding?
7. **Key cardinality:** does an irrelevant field like raw `User-Agent` explode variants? Would dropping it merge distinct responses?
8. **Trust boundary:** are `Host`/`:authority`, forwarded headers, and tenant identity validated?
9. **Credentials:** does the request carry `Authorization`/`Cookie`, or the response carry `Set-Cookie`, PII, or session-specific data?
10. **Eligibility:** are `no-store`, `private`, `public`, `no-cache`, shared caching constraints, and method/status semantics honored?
11. **Freshness:** are `max-age`/`s-maxage`, `Date`/`Age`, validators, stale policies, and `304` handled accurately?
12. **Invalidation:** does purging target exact keys/variants/regions? Could browser local caches still be fresh?
13. **Observability:** can logs/`Cache-Status` distinguish browser HIT, CDN HIT, revalidation, MISS, and origin requests?
14. **Testing:** is there a test matrix covering multiple queries, languages, encodings, hosts, users, and status codes?
15. **Rollback:** if a key collision/data leak is discovered, can you quickly turn off the cached route, purge, and investigate blast radius?

### 15.2. Minimum test matrix for a public endpoint

| Request pair | Expected to share the same representation? | What to verify |
| --- | --- | --- |
| `/catalog?page=1` vs `page=2` | **No** if `page` alters body | Query included in identity |
| `/catalog` vi vs en | **No** when bodies differ | `Vary: Accept-Language`/selection |
| Same URL/language: gzip vs identity | Never serve wrong encoded bytes | `Vary: Accept-Encoding`/`Content-Encoding` |
| `?utm_source=a` vs `b` | May if origin output is identical | Parameter filtering is truly safe |
| Same path, host A vs host B | Not by default | Authority/virtual host boundary |
| Browser A token vs browser B token | Never shared-cache if personalized | `private/no-store`, authorization |
| Same response, fresh vs stale | Different immediate-reuse rights | `Age`/TTL/revalidation |
| Validator matches vs mismatches | `304` or new body per condition | ETag belongs to selected variant |
| `GET` vs `DELETE` same URI | Different operations | Method semantics/invalidation |
| CDN response vs direct origin | Must match within exact context | Cache key/policy alignment |

### 15.3. When seeing wrong responses from a cache

```mermaid
flowchart TD
    A["Symptom: wrong response"] --> B{"Wrong user/tenant or contains sensitive data?"}
    B -- "Yes" --> S["Security incident priority: bypass/purge, contain"]
    B -- "No" --> C["Compare direct origin with edge and browser"]
    C --> D{"Wrong at origin?"}
    D -- "Yes" --> E["Fix routing / content negotiation / authorization at origin"]
    D -- "No" --> F["Check method + URI + Vary + custom key"]
    F --> G{"Entry matches yet stale?"}
    G -- "Yes" --> H["Investigate freshness, validator, purge"]
    G -- "No" --> I["Investigate key collision, unkeyed input, transformations"]
    S --> J["Review scope, rollback, and regression tests"]
    E --> J
    H --> J
    I --> J
```

**Fix wrong data before optimizing hit ratio.** For leak incidents, follow internal incident reporting and impact assessment rather than just purging and calling it done.

### 15.4. When MISSes are high yet no wrong data is seen

Investigate in order:

1. Is the response allowed to be **stored**, and did the cache actually store it?
2. Does the primary key have too many query variants/URL versions?
3. Does `Vary` list dimensions that vary wildly even when content does not change?
4. Are entries fresh or already stale, revalidating on every request due to `no-cache`?
5. Does the browser have Disable cache/reload semantics, or does the CDN have a bypass policy?
6. Does the caching proxy hit limits on size, capacity, `Set-Cookie`, Authorization, or status?
7. Are HTTP/1.1–HTTP/3/connection reuse skewing measurements?
8. Is request collapsing active when hot keys expire TTL to avoid stampedes?
9. After fixes, do **request hit ratio, byte hit ratio, origin offload, and p95/p99** improve without new mismatches?

### 15.5. When changing cache keys in production

A cautious procedure:

- Document current key dimensions and proposed canonicalization.
- Use staging/traffic replay with non-sensitive data to compare **body/status/headers** across request pairs being merged.
- Add regression tests for query order, duplicate parameters, encoding, host, language, content coding, and mock tokens.
- Roll out partially by cache config/version and monitor mismatches/429/5xx/TTFB alongside origin request rate.
- Prepare to purge old keys, roll back new rules, and monitor multi-region propagation.
- Never let key changes depend on legacy edge configuration unknown to the origin team.

## 16. Summary: the right key matters more than a small key

**HTTP cache keys** start from **request method + target URI**. A URI includes scheme, authority, path, and query when present; URL fragments are not sent in the HTTP request target. When the origin produces multiple representations by request headers, `Vary` announces **the secondary matching dimensions** a cache must consider. A CDN can customize keys or normalize inputs, yet merged requests **must be genuinely equivalent and permitted to share responses**.

Points to remember:

- **Never key only by path if method, host, query, or representation dimensions change the result.**
- **`Vary: Accept-Language`, `Vary: Accept-Encoding`, and `Vary: Accept`** distinguish content by negotiated headers; `Vary: *` does not mean “cache everything.”
- **Key matching does not prove valid reuse**: freshness, request/response `Cache-Control`, authorization, `ETag`/`304`, and status semantics still apply.
- **`ETag` is a validator, not a primary cache key**; `304` sends no new response body.
- **`Content-Encoding` differs from HTTP/2 HPACK and HTTP/3 QPACK**; transport/framing do not change cache-key semantics.
- **Custom normalization requires proof of equivalence**: bad query sorting/stripping/decoding or header bucketing causes cache poisoning, cache deception, or wrong data.
- **Never use `Vary` alone to secure per-user data**. Sensitive responses require access control and appropriate `private/no-store`.
- **Dropping useless dimensions can raise hit ratio**, yet merging dimensions that genuinely affect responses causes security incidents.
- **Measure HIT/MISS/bytes/offload at the right cache tier**; curl sending a conditional request does not prove a cache HIT occurred.
- **Purges must target exact keys/variants/regions**, and do not clear fresh browser private caches.

When you see a request served from cache, ask in order: **“Do method and target URI match?”, “Do the selected `Vary` dimensions match?”, “Is the response permitted to be stored and reused for this caller right now?”**. Answering all three correctly helps you optimize HTTP caching to lower latency and load while preserving accurate client–server semantics.
